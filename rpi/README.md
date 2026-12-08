# rpi — Raspberry Pi + BME280 → serveur n³ (famille `rpi`)

Service Python 3 qui lit un **BME280** (I²C) branché sur un Raspberry Pi et poste ses mesures
au serveur n³ (`https://iot.olution.info`) toutes les 60 s, avec les diagnostics du Pi.
Contrat serveur : **n3_serveur [`docs/API_RPI.md`](https://github.com/oliviera999/n3_serveur/blob/master/docs/API_RPI.md)**
(serveur ≥ 6.66.0 ; `device` et `measured_at` : serveur ≥ 6.67.0, § 6) et `contracts/rpi.json`.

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
| `device` | `DEVICE_ID`, sinon nom de la machine (`raspN3-XXXX`) | `DEVICE_FIELD` vide |
| `measured_at` | heure de la **lecture** (epoch, s), gardée lors des renvois | `MEASURE_TIME_FIELD` vide, ou horloge non synchronisée à la lecture |
| `Uptime` s | `/proc/uptime` | illisible |

Jamais de 0 par défaut : un champ non mesuré est absent du POST.

## Authentification (API_RPI.md § 2.1)

Les deux modes sont envoyés ensemble, sans `api_key` :
- corps : `timestamp` + `signature = HMAC-SHA256(ts)` — ou `HMAC(ts|post_id)` + `post_id` si
  `NONCE_REQUIRED=1` ;
- en-têtes `X-Sig-Timestamp`, `X-Sig-Nonce`, `X-Sig-Hmac = HMAC(ts\nnonce\ncorps_exact)`.

Seul le mode body (en-têtes `X-Sig-*`) couvre `device` et `measured_at` par le HMAC (le mode legacy
ne signe que `timestamp`) : il est donc toujours envoyé.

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
| `DEVICE_FIELD` | `device` | nom du champ d'identifiant ; vide = non envoyé (client 1.0.0) |
| `DEVICE_ID` | nom de la machine | identifiant du Pi, `^[A-Za-z0-9-]{1,30}$` vérifié au démarrage : s'il est invalide, le service s'arrête (code 78, pas de relance en boucle) au lieu d'envoyer des 400 |
| `MEASURE_TIME_FIELD` | `measured_at` | heure de lecture ; vide = non envoyé |
| `QUEUE_MAX_AGE` | 86000 | durée de vie max d'une mesure en file (plafonnée à 86000 s) |
| `MQTT_HOST` … | vide | publication MQTT + découverte Home Assistant (sujets `n3/bme280/*`) |

## Robustesse

- Délai HTTP 15 s. Réseau en panne, 5xx ou 429 : mesure gardée dans `/var/lib/n3-rpi/queue.jsonl`
  (86000 s, 1500 mesures max), **re-signée** à chaque renvoi (`timestamp`, nonce et HMAC recalculés,
  `measured_at` d'origine conservé), 10 mesures rejouées par cycle. Au-delà de 86000 s la mesure est
  purgée : le serveur ignorerait son `measured_at` (fenêtre de 24 h) et la daterait à la réception.
- Horloge non synchronisée à la lecture : mesure mise en file et renvoyée plus tard **sans** `measured_at`.
  Le fichier n'est écrit que pendant une panne (pas d'usure de la carte SD en temps normal).
- 400 / 401 / 405 : message clair avec la réponse du serveur, mesure abandonnée (pas de boucle).
- Journaux dans journald ; bilan toutes les heures ; avertissements limités (pas d'inondation).
- Pas de déduplication côté serveur : si une réponse 200 se perd, la mesure renvoyée est enregistrée deux fois.

## Installer un autre Raspberry Pi

Chaque Pi garde **son propre nom de machine** `raspN3-XXXX` (fin du numéro de série), qui sert
d'identifiant `device` : ne pas renseigner `DEVICE_ID` en dur dans une configuration copiée.
- Carte clonée depuis un Pi existant : au premier démarrage sur un autre Pi, `n3-identite` régénère
  le nom (raspN3-XXXX), vide la file locale n3-rpi et oublie le nœud Tailscale. Vérifier ensuite
  `hostname` et le journal (`journalctl -u n3-rpi-post | head`, ligne `device=raspN3-XXXX`).
- Installation neuve : `install.sh`, puis secret dans `/etc/n3-rpi/config.env` (`DEVICE_FIELD=device`
  et `MEASURE_TIME_FIELD=measured_at` sont déjà les valeurs par défaut).
- Côté serveur : le nouveau Pi apparaît « non déclaré » dans `/supervision` → tableau « Raspberry Pi
  connus » → bouton **Déclarer** (libellé, lieu). Ses mesures sont enregistrées même avant.

## Contrôle et dépannage

```bash
systemctl status n3-rpi-post
journalctl -u n3-rpi-post -f
cd /opt/n3-rpi/app && sudo -u n3rpi /opt/n3-rpi/venv/bin/python -m n3_rpi --read   # lecture seule
curl -s https://iot.olution.info/rpi-test/api/realtime/devices
curl -s "https://iot.olution.info/rpi-test/api/realtime/system/health?device=$(hostname)"
curl -s "https://iot.olution.info/rpi-test/api/realtime/sensors/latest?device=$(hostname)"
# mise au point : une mesure rejouée datée de 10 min plus tôt (lit le secret dans config.env)
sudo bash -c 'set -a; . /etc/n3-rpi/config.env; cd /opt/n3-rpi/app; /opt/n3-rpi/venv/bin/python -m n3_rpi --replay-test 600'
```

| Symptôme | Cause probable |
|---|---|
| `HTTP 401 Signature incorrecte` | mauvais secret, horloge décalée (`timedatectl`) |
| `HTTP 401 post_id requis` | le serveur exige le nonce : `NONCE_REQUIRED=1` |
| `BME280 introuvable` | câblage, I²C désactivé, adresse (`i2cdetect -y 1`) |
| `secret non renseigné` | `API_SIG_SECRET` encore à `A_REMPLACER` |
| `horloge non synchronisée` | `sudo timedatectl set-ntp true` |
| `HTTP 400 device invalide` / service arrêté avec « identifiant d'appareil invalide » | `DEVICE_ID` ou nom de machine hors `[A-Za-z0-9-]{1,30}` |

## Tests

```bash
cd rpi && python3 -m unittest discover -s tests -v
```

Signature vérifiée contre des vecteurs calculés avec `openssl dgst -sha256 -hmac` et le cas 2 de
la RFC 4231 ; compensation BME280 contre l'exemple de la fiche technique Bosch (25,08 °C,
100 653,27 Pa) ; file locale, codes de retour, champs omis.

Formules de compensation : fiche technique Bosch BME280 (BST-BME280-DS002, § 8.1, virgule flottante).
