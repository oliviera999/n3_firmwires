# Upload Photos — firmware ESP32-CAM unifié

Un seul code source pour trois cibles (galeries iot.olution.info). **Stack unique** pour tous les envs :

| Env    | Galerie     | Stack PlatformIO              | HTTPS | PSRAM |
|--------|-------------|-------------------------------|-------|-------|
| `msp1` | msp1gallery | espressif32@6.13 + `esp32cam` | oui   | oui (diagnostic `[DIAG]`) |
| `n3pp` | n3ppgallery | idem                          | oui   | oui |
| `ffp3` | ffp3gallery | idem                          | oui   | oui |

- **PSRAM** : `board = esp32cam` → `CONFIG_SPIRAM=y`, `psramFound()`, résolution **SXGA** si la puce répond (~4 Mo).
- **HTTPS** : `-DUSE_HTTPS_ENDPOINTS` dans `cam-base` → URLs `https://`, `WiFiClientSecure` (galerie, upload, sync). **OTA** en HTTPS également (rollback : `-DOTA_METADATA_HTTP_ROLLBACK`).
- Anciens envs `*-cam` et `msp1-https` supprimés (redondants depuis v2.54).

## Compilation

1. **Credentials** : copier `firmwires/credentials.h.example` vers `firmwires/credentials.h` et remplir `WIFI_LIST[]`. Ne pas versionner `credentials.h`.
2. Compiler : `pio run -e msp1` | `pio run -e n3pp` | `pio run -e ffp3`
3. Upload : `pio run -e <env> -t upload --upload-port COMx`
4. Monitor : `python tools/monitor_serial_cam.py COMx -s 120` (recommandé) ou `pio device monitor` (DTR/RTS désactivés dans `platformio.ini`)

### Moniteur série après deep sleep

Au réveil, les logs n’apparaissent que pendant le cycle actif (~30 s). Pour le debug :

- Script dédié : `python tools/monitor_serial_cam.py COMx -s 120` (DTR/RTS off, attente 120 s)
- Pause boot temporaire : dans `include/config.h`, mettre `SERIAL_BOOT_PAUSE_MS` à **3000–5000** (valeur prod : **0**)

## Configuration

- `include/config.h` : constantes communes et par cible (SERVER_PATH, deep sleep, SD, NTP, créneau photo, réglages d'image par défaut).
- Les build flags `-DTARGET_MSP1`, `-DTARGET_N3PP`, `-DTARGET_FFP3` sont définis par l’env PlatformIO.
- `FIRMWARE_VERSION` actuelle : voir `include/config.h` et `VERSION.md`.

### Modules

| Module | Rôle |
|--------|------|
| `camera_setup` | Init OV2640, warmup, exposition, diagnostics `[DIAG]` PSRAM et `[DIAG][SCCB]` |
| `camera_time` | Horloge offline-first (RTC conservée au deep sleep, NVS au cold boot), NTP confirmé, TZ POSIX UTC+1 |
| `camera_sleep` | Créneau photo : soleil ± 20 min (msp1, n3pp) ou 6h–22h (ffp3), fail-closed si horloge non fiable |
| `camera_image_settings.h` | Réglages d'image et bandes d'exposition : logique pure testée en natif |
| `camera_remote` | Config distante GET + POST version |
| `camera_uploader` | Upload multipart HTTPS (RAM ou streaming SD) |
| `camera_sync` | Backlog SD, drain hybride, sessions sync serveur |
| `camera_mail_events` | Mails transitions jour/nuit, OTA |

## Heure et créneau photo (v2.47+)

- Au réveil deep sleep, l'heure système est **conservée** par le timer RTC (ESP-IDF) ; l'epoch NVS ne
  sert qu'au démarrage à froid (ou s'il est plus récent) — **jamais** à reculer l'horloge (v2.77).
- Sync NTP (`pool.ntp.org`) **confirmée** par le statut SNTP (`n3TimeSyncNtpConfirmed`) : avant v2.77,
  le « NTP ok » était immédiat dès que l'horloge était plausible et l'epoch NVS restait figé.
- Fuseau POSIX `"<+01>-1"` (UTC+1, cf. `config.h`) : le créneau photo est en heure locale marocaine.
- Si l’horloge n’est pas fiable, **aucune capture** (fail-closed) ; le drain backlog SD reste possible si WiFi OK (v2.48+).

## Réglages d'image (v2.83+)

Appliqués après chaque init du capteur (le pilote réimpose ses valeurs à l'init). Défauts dans `config.h`,
remplaçables sans reflasher depuis `https://iot.olution.info/gallery/<slug>/control` (pris en compte au réveil suivant).

| Clé `outputs_state` | Réglage | Valeurs | Défaut |
|---|---|---|---|
| `109` | Exposition (`ae_level`) | −2 (sombre) à 2 (clair) | msp1 −1, n3pp −2, ffp3 −1 |
| `110` | Luminosité | −2 à 2 | 0 |
| `111` | Contraste | −2 à 2 | 0 |
| `112` | Balance des blancs | 0 auto, 1 soleil, 2 nuageux, 3 bureau, 4 intérieur | 0 |
| `113` / `114` | Début / fin du créneau (heures, les deux ensemble) | 0–23 / 1–24 | voir `camera_sleep` |

- Clé absente, vide, « auto » ou hors bornes → défaut de la caméra.
- Régler **l'exposition d'abord** : luminosité et contraste agissent après la capture et ne récupèrent pas un blanc saturé.
- Balance des blancs fixe : couleurs stables d'une photo à l'autre, mais teinte fausse si la lumière change de nature.
- L'OV2640 ne gère ni la netteté ni le débruitage (le pilote renvoie −1). La saturation n'est pas exposée :
  dans ce pilote, l'activer désactive luminosité et contraste.

## Synchronisation backlog SD (v2.40+, optimisé v2.48+)

- Chaque photo est numérotée et écrite sur SD ; un curseur NVS mémorise la dernière confirmée serveur.
- **Stratégie hybride** : max 10 photos/réveil par défaut ; vidage complet si backlog > 25.
- **v2.48** : drain possible **hors créneau photo** (nuit) si WiFi + SD OK — sans initialiser la caméra.
- **v2.49** : upload backlog par **streaming** depuis la SD (chunks 4096 o), sans charger le JPEG entier en RAM.
- **v2.53+** : pause entre uploads backlog (rate-limit serveur), retry HTTP 429.
- **v2.77** : file bornée à `]up_cursor, pic_count]` (les fichiers d'une autre vie de la carte ne sont
  plus envoyés) ; réconciliation compteurs/carte au démarrage à froid (carte réutilisée, NVS effacée,
  écriture interrompue) ; une photo rejetée (fichier SD vide, 400/413/415) est sautée après
  `SYNC_ITEM_MAX_REJECTS` réveils au lieu de bloquer toute la file ; énumération SD sans ouvrir
  chaque fichier (`getNextFileName`).
- **v2.77** : un échec caméra (init/capture) ne coupe plus le réveil (drain SD maintenu) et déclenche
  une alerte mail P2 après `CAM_FAIL_ALERT_THRESHOLD` échecs consécutifs.
- **v2.81** : qualité JPEG `CAM_JPEG_QUALITY` (10, ex-4 en dur). Le driver esp32-camera alloue
  largeur×hauteur/5 octets par trame JPEG (262 144 en SXGA) et jette sans log une trame plus grosse
  (`fb_get` nul) : à qualité 4, une scène détaillée et ensoleillée (n3pp) saturait ce plafond. Si
  `fb_get` rend nul, la capture est retentée en dégradant la qualité ; le log `[CAM] trame … = N% du
  tampon JPEG` donne la marge restante.

## Contrôle distant (GET + POST version)

À chaque réveil, après connexion WiFi, le firmware :

1. récupère les paramètres distants via `n3_data` (`GET` HTTPS),
2. poste sa version firmware et un diagnostic court (`sd`, `lost`, `camfail`, `rssi`, `reset`, `ae`, `wb`) (`POST` HTTPS),
3. applique les paramètres runtime (mail, notifications, `forceWakeUp`, `sleepTime`, `resetMode`, réglages d'image, créneau photo).

`sd` vaut -1 (inconnu), 0 (absente ou illisible), 1 (montée) ou 2 (montée, mais la dernière photo n'a pas été
enregistrée : carte pleine, protégée ou défectueuse ; v2.85+). `lost` compte les photos non livrées depuis la mise
sous tension. Les photos envoyées restent sur la carte : la vider quand elle est pleine.

Sans réponse du serveur (WiFi ou GET en échec), la caméra garde la dernière cadence reçue pendant 5 réveils, puis
passe à 600 s ; avec une carte SD utilisable, elle garde toujours sa cadence (v2.84+).

Endpoints par env (board / sensor) :

- `msp1` : `/msp1gallery/...` (board 6)
- `n3pp` : `/n3ppgallery/...` (board 7)
- `ffp3` : `/ffp3gallery/...` (board 5) — GET sans préfixe `/ffp3/` (301 Apache)

Carte : ESP32-CAM AI Thinker (OV2640).

## Diagnostic PSRAM (boot `[DIAG]`)

| Log | Signification |
|-----|----------------|
| `CONFIG_SPIRAM=y` + `chip_size≈4194304` + `spiram_heap total>0` | PSRAM **présente et utilisable** |
| `CONFIG_SPIRAM=y` + `chip_size=0` | Build OK mais **puce absente** ou non détectée (clone sans PSRAM) |
| `psramFound()=true` + critères SXGA OK | Tentative **SXGA** au prochain `esp_camera_init` |

## Diagnostic SCCB (`[DIAG][SCCB]`)

Sonde I2C (GPIO 26/27) avant `esp_camera_init` : ping **0x30**, PID **0x2642**, scan bus.

- **NACK** + échec caméra → nappe FFC, alim 5 V.
- **NACK** mais **SXGA/psram OK** → faux négatif possible (sonde `Wire` vs `esp_camera`).

Depuis la v2.86, le mail « Camera en echec » reprend cette sonde et l'erreur du pilote :

| Dans le mail | Piste |
|---|---|
| `sonde capteur: muet` + `0x105 capteur non detecte` | nappe mal enfichée, capteur non alimenté ou hors service |
| `sonde capteur: repond` + `0x105` | contact ou alimentation instable (le capteur a répondu, puis plus) |
| `sonde capteur: repond, id 0x2642 (OV2640)` + autre erreur | capteur joignable : regarder l'erreur (mémoire, configuration) |
| `init: ok` | capteur initialisé, c'est la capture qui échoue |

## OTA

- Metadata : `https://iot.olution.info/ota/cam/metadata.json`
- Vérification sha256 + signature ECDSA P-521 ; périodique toutes les 2 h (cycles deep sleep).

## HTTPS

TLS activé par défaut sur tous les envs (`USE_HTTPS_ENDPOINTS` dans `platformio.ini`). `setInsecure()` : chiffrement sans épinglement certificat.

### Validation terrain (2026-07-03, env `msp1`, firmware 2.52+)

Module AI-Thinker (MAC `08:3a:f2:aa:42:74`) : PSRAM ~4 Mo, SXGA, GET/POST/upload **HTTPS 200**, heap min ~106 Ko. Détails : `docs/HTTPS_MIGRATION.md`.

### Rollback HTTP

Retirer `-DUSE_HTTPS_ENDPOINTS` de `[env:cam-base]` dans `platformio.ini`, recompiler et flasher.
