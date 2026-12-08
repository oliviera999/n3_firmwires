# rpi — Raspberry Pi + BME280 → serveur n³ (famille `rpi`)

Service Python 3 qui lit un **BME280** (I²C) branché sur un Raspberry Pi et poste ses mesures
au serveur n³ (`https://iot.olution.info`) toutes les 60 s, avec les diagnostics du Pi.
Contrat serveur : **n3_serveur [`docs/API_RPI.md`](https://github.com/oliviera999/n3_serveur/blob/master/docs/API_RPI.md)** (serveur ≥ 6.66.0).

Ce n'est pas un firmware PlatformIO : pas d'OTA, pas d'entrée dans `firmwares.manifest.json`.
Version : `n3_rpi/__init__.py` (`__version__`, SemVer, envoyée dans le champ `version`) + `VERSION.md`.

| Champ envoyé | Source | Omis si… |
|---|---|---|
| `sensor`, `version` | config (`SENSOR`, défaut `rpi`) / `__version__` | jamais |
| `TempAir` °C, `Humidite` %, `Pression` hPa absolue | moyenne de 3 lectures BME280 | capteur absent ou 3 échecs (`Humidite` : BMP280) |
| `TempCpu` °C | `/sys/class/thermal/thermal_zone0/temp` | illisible |
| `ChargeCpu` | `os.getloadavg()[0]` | — |
| `Rssi` dBm | `/proc/net/wireless`, interface de la route par défaut | trafic en Ethernet |
| `I2cErreurs` | lectures BME280 en échec depuis le démarrage du service | jamais |
| `Uptime` s | `/proc/uptime` | illisible |

Jamais de 0 par défaut : un champ non mesuré est absent du POST.

## Authentification (API_RPI.md § 2.1)

Les deux modes sont envoyés ensemble, sans `api_key` :
- corps : `timestamp` + `signature = HMAC-SHA256(ts)` — ou `HMAC(ts|post_id)` + `post_id` si
  `NONCE_REQUIRED=1` ;
- en-têtes `X-Sig-Timestamp`, `X-Sig-Nonce`, `X-Sig-Hmac = HMAC(ts\nnonce\ncorps_exact)`.

Le serveur tolère ±300 s : **l'horloge doit être synchronisée** (`timedatectl` →
« System clock synchronized: yes »). Le service le vérifie et met la mesure en file sinon.

## Installation

```bash
git clone --depth 1 https://github.com/oliviera999/n3_firmwires && cd n3_firmwires/rpi
sudo bash install.sh            # utilisateur n3rpi (groupe i2c), /opt/n3-rpi/venv, service
sudo nano /etc/n3-rpi/config.env    # renseigner API_SIG_SECRET (jamais dans git)
sudo systemctl enable --now n3-rpi-post
```

Prérequis : I²C activé (`dtparam=i2c_arm=on`, `i2cdetect -y 1` → `76` ou `77`), NTP actif
(`sudo timedatectl set-ntp true`). `install.sh` est idempotent et ne remplace jamais une
configuration existante ; relancer pour mettre à jour le code.

Câblage BME280 : VIN → broche 1 (3,3 V), SDA → 3, SCL → 5, GND → 6.
⚠️ Un BME280 collé au Raspberry surestime la température de 1 à 3 °C (chaleur du SoC) :
l'éloigner d'au moins 10 cm sur des fils.

## Configuration (`/etc/n3-rpi/config.env`, root, chmod 600)

Voir `config.env.example`. Principaux réglages :

| Variable | Défaut | Rôle |
|---|---|---|
| `N3_URL` | `…/rpi-test/post-data` | `…/rpi/post-data` en prod |
| `INTERVAL` | 60 | secondes entre deux mesures |
| `API_SIG_SECRET` | `A_REMPLACER` | secret HMAC ; tant qu'il manque : lecture et MQTT seulement |
| `NONCE_REQUIRED` | 0 | 1 si le serveur exige `post_id` |
| `SENSOR` | `rpi` | valeur du champ `sensor` |
| `DEVICE_FIELD` / `DEVICE_ID` | vide / nom de la machine | identifiant par Pi, quand le serveur saura distinguer plusieurs Raspberry |
| `MEASURE_TIME_FIELD` | vide | horodatage des mesures rejouées, quand le serveur l'acceptera |
| `MQTT_HOST` … | vide | publication MQTT + découverte Home Assistant (sujets `n3/bme280/*`) |

## Robustesse

- Délai HTTP 15 s. Réseau en panne, 5xx ou 429 : mesure gardée dans `/var/lib/n3-rpi/queue.jsonl`
  (24 h, 1500 mesures max), **re-signée** à chaque renvoi, 10 mesures rejouées par cycle.
  Le fichier n'est écrit que pendant une panne (pas d'usure de la carte SD en temps normal).
- 400 / 401 / 405 : message clair avec la réponse du serveur, mesure abandonnée (pas de boucle).
- Journaux dans journald ; bilan toutes les heures ; avertissements limités (pas d'inondation).
- ⚠️ Limite du contrat actuel : le serveur date les mesures **à la réception** ; une mesure rejouée
  depuis la file est donc enregistrée à l'heure du renvoi (voir `MEASURE_TIME_FIELD`).

## Contrôle et dépannage

```bash
systemctl status n3-rpi-post
journalctl -u n3-rpi-post -f
cd /opt/n3-rpi/app && sudo -u n3rpi /opt/n3-rpi/venv/bin/python -m n3_rpi --read   # lecture seule
curl -s https://iot.olution.info/rpi-test/api/realtime/sensors/latest
curl -s https://iot.olution.info/rpi-test/api/realtime/system/health
```

| Symptôme | Cause probable |
|---|---|
| `HTTP 401 Signature incorrecte` | mauvais secret, horloge décalée (`timedatectl`) |
| `HTTP 401 post_id requis` | le serveur exige le nonce : `NONCE_REQUIRED=1` |
| `BME280 introuvable` | câblage, I²C désactivé, adresse (`i2cdetect -y 1`) |
| `secret non renseigné` | `API_SIG_SECRET` encore à `A_REMPLACER` |
| `horloge non synchronisée` | `sudo timedatectl set-ntp true` |

## Tests

```bash
cd rpi && python3 -m unittest discover -s tests -v
```

Signature vérifiée contre des vecteurs calculés avec `openssl dgst -sha256 -hmac` et le cas 2 de
la RFC 4231 ; compensation BME280 contre l'exemple de la fiche technique Bosch (25,08 °C,
100 653,27 Pa) ; file locale, codes de retour, champs omis.

Formules de compensation : fiche technique Bosch BME280 (BST-BME280-DS002, § 8.1, virgule flottante).
