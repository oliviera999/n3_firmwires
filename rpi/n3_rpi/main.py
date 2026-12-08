"""Service n3-rpi-post : lit le BME280, poste au serveur n³ toutes les INTERVAL s, et
(optionnel) publie en MQTT avec découverte Home Assistant.

Configuration par variables d'environnement (fichier /etc/n3-rpi/config.env, chargé par systemd) :
voir rpi/config.env.example. Le secret API_SIG_SECRET n'est jamais affiché ni journalisé.
"""

from __future__ import annotations

import json
import logging
import os
import re
import signal
import socket
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import __version__, auth, diag
from .bme280 import BME280, find_sensor
from .store import Store

LOG = logging.getLogger("n3-rpi")
PLACEHOLDERS = {"", "A_REMPLACER", "CHANGE_ME"}

# Réponses du serveur (API_RPI.md § 2.3)
RETRY_CODES = {429}            # + 5xx : on garde la mesure et on réessaie
DROP_CODES = {400, 401, 405}   # pas de boucle : journaliser et abandonner la mesure

# Contrat 6.67.0 (API_RPI.md § 6)
DEVICE_RE = re.compile(r"^[A-Za-z0-9-]{1,30}$")
# Le serveur accepte measured_at jusqu'à 86 400 s ; on purge à 86 000 s pour garder une marge
# (au-delà, la mesure serait datée à la réception, donc fausse).
MAX_REPLAY_AGE = 86000
EX_CONFIG = 78                  # sysexits : configuration invalide (RestartPreventExitStatus=78)


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None or v.strip() == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "oui", "on")


@dataclass
class Config:
    url: str = "https://iot.olution.info/rpi-test/post-data"
    interval: int = 60
    nonce_required: bool = False
    secret: str = field(default="", repr=False)
    sensor: str = "rpi"
    device_field: str = ""          # "device" (serveur ≥ 6.67.0) ; vide = champ non envoyé
    device_id: str = ""             # vide = nom de la machine (raspN3-XXXX)
    measure_time_field: str = ""    # "measured_at" (serveur ≥ 6.67.0) ; vide = champ non envoyé
    i2c_bus: int = 1
    bme_address: int | None = None
    samples: int = 3
    timeout: float = 15.0
    queue_path: str = "/var/lib/n3-rpi/queue.jsonl"
    queue_max_age: int = MAX_REPLAY_AGE
    queue_flush_per_cycle: int = 10
    check_clock: bool = True
    mqtt_host: str = ""
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_pass: str = field(default="", repr=False)
    mqtt_base: str = "n3/bme280"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Config":
        e = os.environ if env is None else env
        addr = e.get("BME_ADDRESS", "").strip()
        return cls(
            url=e.get("N3_URL", cls.url).strip(),
            interval=max(10, int(e.get("INTERVAL", "60"))),
            nonce_required=_bool(e.get("NONCE_REQUIRED")),
            secret=e.get("API_SIG_SECRET", "").strip(),
            sensor=(e.get("SENSOR", "rpi").strip() or "rpi")[:30],
            device_field=e.get("DEVICE_FIELD", "").strip(),
            device_id=e.get("DEVICE_ID", "").strip() or socket.gethostname(),   # vérifié par validate()
            measure_time_field=e.get("MEASURE_TIME_FIELD", "").strip(),
            i2c_bus=int(e.get("I2C_BUS", "1")),
            bme_address=int(addr, 0) if addr else None,
            samples=max(1, int(e.get("SAMPLES", "3"))),
            timeout=float(e.get("HTTP_TIMEOUT", "15")),
            queue_path=os.path.join(e.get("STATE_DIRECTORY", "/var/lib/n3-rpi"), "queue.jsonl"),
            queue_max_age=min(int(e.get("QUEUE_MAX_AGE", str(MAX_REPLAY_AGE))), MAX_REPLAY_AGE),
            check_clock=_bool(e.get("CHECK_CLOCK"), True),
            mqtt_host=e.get("MQTT_HOST", "").strip(),
            mqtt_port=int(e.get("MQTT_PORT", "1883")),
            mqtt_user=e.get("MQTT_USER", "").strip(),
            mqtt_pass=e.get("MQTT_PASS", "").strip(),
            mqtt_base=e.get("MQTT_BASE", "n3/bme280").strip(),
        )

    @property
    def secret_ok(self) -> bool:
        return self.secret not in PLACEHOLDERS

    def validate(self) -> list[str]:
        """Erreurs de configuration bloquantes (le service refuse alors de démarrer)."""
        errors = []
        if self.device_field and not DEVICE_RE.match(self.device_id):
            errors.append(f"identifiant d'appareil invalide « {self.device_id} » : 1 à 30 caractères "
                          f"[A-Za-z0-9-] (DEVICE_ID, ou nom de la machine) — le serveur répondrait "
                          f"400 « device invalide » à chaque mesure")
        if self.device_field and self.device_field in ("sensor", "version", "timestamp", "signature"):
            errors.append(f"DEVICE_FIELD={self.device_field} écraserait un champ du contrat")
        return errors


# --------------------------------------------------------------------------- mesures

def average_readings(read, samples: int, pause: float = 1.0) -> tuple[dict[str, float] | None, int]:
    """Moyenne de `samples` lectures réussies. Renvoie (moyenne ou None, nombre d'échecs)."""
    ok: list[dict[str, float]] = []
    errors = 0
    for i in range(samples):
        try:
            ok.append(read())
        except OSError as ex:
            errors += 1
            LOG.debug("lecture BME280 en échec : %s", ex)
        if i < samples - 1:
            time.sleep(pause)
    if not ok:
        return None, errors
    keys = set.intersection(*(set(r) for r in ok))
    return {k: sum(r[k] for r in ok) / len(ok) for k in keys}, errors


def build_fields(cfg: Config, bme: dict[str, float] | None, i2c_errors: int,
                 cpu_temp: float | None, load: float | None, rssi: int | None,
                 uptime: int | None) -> dict[str, str]:
    """Champs de données du POST. Un champ non mesuré est OMIS (jamais de 0 par défaut)."""
    f: dict[str, str] = {"sensor": cfg.sensor, "version": __version__}
    if cfg.device_field:
        f[cfg.device_field] = cfg.device_id
    if bme:
        if "temperature" in bme:
            f["TempAir"] = f"{bme['temperature']:.2f}"
        if "humidity" in bme:
            f["Humidite"] = f"{bme['humidity']:.1f}"
        if "pressure" in bme:
            f["Pression"] = f"{bme['pressure']:.2f}"
    if cpu_temp is not None:
        f["TempCpu"] = f"{cpu_temp:.1f}"
    if load is not None:
        f["ChargeCpu"] = f"{load:.2f}"
    if rssi is not None:
        f["Rssi"] = str(int(rssi))
    f["I2cErreurs"] = str(int(i2c_errors))
    if uptime is not None:
        f["Uptime"] = str(int(uptime))
    return f


# --------------------------------------------------------------------------- envoi

@dataclass
class SendResult:
    status: int | None      # None = erreur réseau
    body: str

    @property
    def ok(self) -> bool:
        return self.status == 200

    @property
    def retry(self) -> bool:
        return self.status is None or self.status in RETRY_CODES or (self.status or 0) >= 500


def post(cfg: Config, fields: dict[str, str], measured_at: float | None = None) -> SendResult:
    data = dict(fields)
    if cfg.measure_time_field and measured_at is not None:
        data[cfg.measure_time_field] = str(int(measured_at))   # heure de LECTURE, gardée au renvoi
    body, headers = auth.sign_request(data, cfg.secret, int(time.time()), cfg.nonce_required)
    headers["User-Agent"] = f"n3-rpi/{__version__}"
    req = urllib.request.Request(cfg.url, data=body.encode("ascii"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=cfg.timeout) as r:
            return SendResult(r.status, r.read(500).decode("utf-8", "replace").strip())
    except urllib.error.HTTPError as ex:
        try:
            text = ex.read(500).decode("utf-8", "replace").strip()
        except Exception:  # noqa: BLE001
            text = ""
        return SendResult(ex.code, text)
    except (urllib.error.URLError, OSError, TimeoutError) as ex:
        return SendResult(None, str(getattr(ex, "reason", ex)))


def clock_synchronized() -> bool:
    """systemd-timesyncd crée ce fichier une fois l'horloge synchronisée."""
    if os.path.exists("/run/systemd/timesync/synchronized"):
        return True
    return not os.path.isdir("/run/systemd/timesync")   # pas de timesyncd : on ne peut pas savoir


# --------------------------------------------------------------------------- MQTT (optionnel)

class Mqtt:
    """Publie les mesures sur MQTT avec les MÊMES sujets et unique_id que l'ancien bme2mqtt,
    pour que les entités Home Assistant existantes continuent sans changement."""

    SENSORS = {
        "temperature": ("Température", "temperature", "°C"),
        "humidity": ("Humidité", "humidity", "%"),
        "pressure": ("Pression", "atmospheric_pressure", "hPa"),
    }

    def __init__(self, cfg: Config):
        import paho.mqtt.client as mqtt  # dépendance optionnelle

        self.base = cfg.mqtt_base
        self.avail, self.state = f"{self.base}/status", f"{self.base}/state"
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"n3-rpi-{cfg.device_id}")
        if cfg.mqtt_user:
            self.client.username_pw_set(cfg.mqtt_user, cfg.mqtt_pass or None)
        self.client.will_set(self.avail, "offline", retain=True)
        self.has_humidity = True
        self.client.on_connect = lambda c, *a, **k: self._announce()
        self.client.connect_async(cfg.mqtt_host, cfg.mqtt_port, keepalive=120)
        self.client.loop_start()

    def _announce(self) -> None:
        device = {"identifiers": ["n3_bme280"], "name": "BME280 raspN3",
                  "manufacturer": "Bosch", "model": "BME280 (I2C)", "sw_version": f"n3-rpi {__version__}"}
        for key, (name, dc, unit) in self.SENSORS.items():
            if key == "humidity" and not self.has_humidity:
                continue
            cfg = {"name": name, "unique_id": f"n3_bme280_{key}", "device_class": dc,
                   "unit_of_measurement": unit, "state_class": "measurement",
                   "state_topic": self.state, "value_template": f"{{{{ value_json.{key} }}}}",
                   "availability_topic": self.avail, "device": device}
            self.client.publish(f"homeassistant/sensor/n3_bme280_{key}/config", json.dumps(cfg), retain=True)
        self.client.publish(self.avail, "online", retain=True)

    def publish(self, bme: dict[str, float] | None) -> None:
        if not self.client.is_connected():
            return
        if bme is None:
            self.client.publish(self.avail, "offline", retain=True)
            return
        payload = {"temperature": round(bme["temperature"], 2)}
        if "pressure" in bme:
            payload["pressure"] = round(bme["pressure"], 1)
        if "humidity" in bme:
            payload["humidity"] = round(bme["humidity"], 1)
        self.client.publish(self.avail, "online", retain=True)
        self.client.publish(self.state, json.dumps(payload), retain=True)

    def close(self) -> None:
        self.client.publish(self.avail, "offline", retain=True)
        self.client.loop_stop()
        self.client.disconnect()


# --------------------------------------------------------------------------- boucle

class Service:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.i2c_errors = 0
        self.sensor: BME280 | None = None
        self.bus = None
        self.store = Store(cfg.queue_path, cfg.queue_max_age)
        self.mqtt: Mqtt | None = None
        self.stop = False
        self.sent = 0
        self.last_summary = time.monotonic()
        self.warned: dict[str, float] = {}

    def warn_once_per(self, key: str, period: float, msg: str, *args) -> None:
        now = time.monotonic()
        if now - self.warned.get(key, -1e9) >= period:
            self.warned[key] = now
            LOG.warning(msg, *args)

    def open_bus(self) -> None:
        from smbus2 import SMBus
        self.bus = SMBus(self.cfg.i2c_bus)

    def read_bme(self) -> dict[str, float] | None:
        if self.sensor is None:
            self.sensor = find_sensor(self.bus, self.cfg.bme_address)
            if self.sensor is None:
                self.i2c_errors += 1
                self.warn_once_per("absent", 3600, "BME280 introuvable (0x76/0x77) sur /dev/i2c-%d",
                                   self.cfg.i2c_bus)
                return None
            LOG.info("capteur %s trouvé en 0x%02x", self.sensor.model, self.sensor.address)
            if self.mqtt:
                self.mqtt.has_humidity = self.sensor.has_humidity
        values, errors = average_readings(self.sensor.read, self.cfg.samples)
        self.i2c_errors += errors
        if values is None:
            LOG.warning("BME280 : %d lectures en échec, capteur débranché ? (total %d)", errors, self.i2c_errors)
            self.sensor = None
        return values

    def handle_result(self, res: SendResult, what: str) -> None:
        if res.ok:
            return
        if res.status in DROP_CODES:
            hint = {401: "vérifier API_SIG_SECRET, l'horloge (NTP) et NONCE_REQUIRED",
                    400: "vérifier les champs envoyés (DEVICE_ID / nom de la machine : [A-Za-z0-9-]{1,30})",
                    405: "vérifier N3_URL"}.get(res.status, "vérifier la configuration")
            LOG.error("%s refusée par le serveur (HTTP %s) : %s — mesure abandonnée, %s",
                      what, res.status, res.body, hint)
        elif res.status is None:
            self.warn_once_per("net", 600, "%s : serveur injoignable (%s), mise en file", what, res.body)
        else:
            self.warn_once_per(f"http{res.status}", 600, "%s : HTTP %s (%s), mise en file",
                               what, res.status, res.body)

    def cycle(self) -> None:
        cfg = self.cfg
        bme = self.read_bme()
        t = int(time.time())                       # heure de la LECTURE (measured_at)
        synced = clock_synchronized() if cfg.check_clock else True
        if self.mqtt:
            self.mqtt.publish(bme)
        fields = build_fields(cfg, bme, self.i2c_errors, diag.cpu_temperature(), diag.load_1min(),
                              diag.wifi_rssi(), diag.uptime_seconds())

        if not cfg.secret_ok:
            self.warn_once_per("secret", 3600, "API_SIG_SECRET non renseigné dans /etc/n3-rpi/config.env : "
                               "aucun envoi au serveur (lecture et MQTT actifs)")
            return
        if not synced:
            # pas de measured_at (heure douteuse) ; HMAC refusé tant que l'horloge est fausse
            self.warn_once_per("clock", 600, "horloge non synchronisée (NTP) : mesure mise en file, "
                               "sans measured_at")
            self.store.push(fields, t, synced=False)
            return

        res = post(cfg, fields, t)
        self.handle_result(res, "mesure")
        if res.ok:
            self.sent += 1
            if self.sent == 1:
                LOG.info("première mesure acceptée par %s", cfg.url)
            self.flush_queue()
        elif res.retry:
            self.store.push(fields, t, synced=True)

        dropped = self.store.prune()
        if dropped:
            LOG.warning("file locale : %d mesure(s) de plus de %d s abandonnée(s)", dropped, cfg.queue_max_age)
        if time.monotonic() - self.last_summary >= 3600:
            LOG.info("bilan : %d mesure(s) envoyée(s) depuis le démarrage, %d en file, %d échec(s) I2C",
                     self.sent, len(self.store), self.i2c_errors)
            self.last_summary = time.monotonic()

    def flush_queue(self) -> None:
        dropped = self.store.prune()               # rien de plus vieux que MAX_REPLAY_AGE
        if dropped:
            LOG.warning("file locale : %d mesure(s) trop anciennes abandonnée(s)", dropped)
        for _ in range(self.cfg.queue_flush_per_cycle):
            item = self.store.peek()
            if item is None:
                return
            # nouvelle signature (timestamp, nonce) à chaque renvoi ; measured_at d'origine gardé,
            # sauf si la mesure a été prise avant la synchronisation de l'horloge
            res = post(self.cfg, item["f"], item.get("t") if item.get("s", True) else None)
            if res.ok:
                self.store.pop()
                self.sent += 1
            elif res.retry:
                return                      # on réessaiera au prochain cycle
            else:
                self.handle_result(res, "mesure en file")
                self.store.pop()            # 400/401 : ne pas boucler dessus
        if len(self.store):
            LOG.info("file locale : %d mesure(s) restantes", len(self.store))

    def run(self) -> None:
        cfg = self.cfg
        LOG.info("n3-rpi %s : %s toutes les %d s, sensor=%s, %s, %s, nonce=%s, secret %s, MQTT %s, file %d",
                 __version__, cfg.url, cfg.interval, cfg.sensor,
                 f"{cfg.device_field}={cfg.device_id}" if cfg.device_field else "sans device",
                 f"{cfg.measure_time_field} actif" if cfg.measure_time_field else "sans measured_at",
                 "oui" if cfg.nonce_required else "non",
                 "présent" if cfg.secret_ok else "ABSENT", cfg.mqtt_host or "désactivé", len(self.store))
        self.open_bus()
        if cfg.mqtt_host:
            try:
                self.mqtt = Mqtt(cfg)
            except Exception as ex:  # noqa: BLE001 — MQTT ne doit jamais bloquer l'envoi au serveur
                LOG.warning("MQTT désactivé : %s", ex)
        next_t = time.monotonic()
        while not self.stop:
            try:
                self.cycle()
            except Exception:  # noqa: BLE001
                LOG.exception("erreur inattendue dans le cycle (on continue)")
            next_t += cfg.interval
            delay = next_t - time.monotonic()
            if delay < 0:
                next_t, delay = time.monotonic(), 0
            while delay > 0 and not self.stop:
                time.sleep(min(delay, 1.0))
                delay = next_t - time.monotonic()
        if self.mqtt:
            self.mqtt.close()
        LOG.info("arrêt propre")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(levelname)s %(message)s",
                        stream=sys.stdout)
    cfg = Config.from_env()
    errors = cfg.validate()
    if errors:
        for err in errors:
            LOG.error("configuration refusée : %s", err)
        LOG.error("arrêt : corriger /etc/n3-rpi/config.env puis « systemctl restart n3-rpi-post »")
        return EX_CONFIG
    if "--once" in argv:                      # une mesure + un envoi, pour la mise au point
        svc = Service(cfg)
        svc.open_bus()
        svc.cycle()
        LOG.info("envoyées : %d, en file : %d", svc.sent, len(svc.store))
        return 0 if (svc.sent or not cfg.secret_ok) else 1
    if "--replay-test" in argv:               # mise au point : une mesure rejouée, datée de N s plus tôt
        i = argv.index("--replay-test")
        age = int(argv[i + 1]) if len(argv) > i + 1 else 600
        if not cfg.secret_ok:
            LOG.error("API_SIG_SECRET non renseigné")
            return 1
        svc = Service(cfg)
        svc.open_bus()
        bme = svc.read_bme()
        fields = build_fields(cfg, bme, svc.i2c_errors, diag.cpu_temperature(), diag.load_1min(),
                              diag.wifi_rssi(), diag.uptime_seconds())
        measured_at = int(time.time()) - age
        res = post(cfg, fields, measured_at)
        print(json.dumps({"status": res.status, "body": res.body, "measured_at": measured_at,
                          "device": fields.get(cfg.device_field) if cfg.device_field else None,
                          "TempAir": fields.get("TempAir")}, ensure_ascii=False))
        return 0 if res.ok else 1
    if "--read" in argv:                      # lecture locale seule, rien n'est envoyé
        svc = Service(cfg)
        svc.open_bus()
        bme = svc.read_bme()
        print(json.dumps(build_fields(cfg, bme, svc.i2c_errors, diag.cpu_temperature(), diag.load_1min(),
                                      diag.wifi_rssi(), diag.uptime_seconds()), ensure_ascii=False))
        return 0 if bme else 1
    svc = Service(cfg)
    signal.signal(signal.SIGTERM, lambda *a: setattr(svc, "stop", True))
    signal.signal(signal.SIGINT, lambda *a: setattr(svc, "stop", True))
    svc.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
