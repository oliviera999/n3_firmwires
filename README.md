# Firmwires – Projets ESP32 et Arduino (PlatformIO)

*Contexte : [salle aérée n³](https://n3.olution.info) · Données : [iot.olution.info](https://iot.olution.info). Voir [README racine](../README.md), [RECOMMANDATIONS_IOT](../RECOMMANDATIONS_IOT.md), [inventaire des appareils](../docs/inventaire_appareils.md).*

Dépôt regroupant **plusieurs firmwares** : deux projets principaux ESP32 (serre/aquaponie, station météo), trois projets ESP32-CAM d’envoi de photos vers un serveur web, et le kit **ratata** (ZYC0108-EN) avec exemples Arduino UNO et ESP32-CAM. Chaque projet (ou environnement) est compilable avec **PlatformIO**.

## Projets

| Projet | Dossier | Carte | Description |
|--------|---------|-------|-------------|
| **N3PhasmesProto (n3pp)** | `n3pp/` | ESP32 dev | Contrôle serre / aquaponie : température/humidité air, 4 capteurs humidité sol, pompe, luminosité, mails d’alerte, serveur web, NTP, OLED, deep sleep. |
| **MeteoStationPrototype (msp)** | `msp/` | ESP32 dev | Station météo + tracker solaire : 2× DHT, humidité sol, pluie, DS18B20, 4 LDR, 2 servos, relais, mail, serveur web, NTP, OLED. |
| **Upload Photos (unifié)** | `uploadphotosserver/` | ESP32-CAM | Un seul code, trois envs : **msp1** (msp1gallery, OTA distant HTTP, deep sleep 600 s, version courante `2.39`), **n3pp** (n3ppgallery, deep sleep 600 s, SD), **ffp3** (ffp3gallery, deep sleep 600 s). Upload et contrôle distant au réveil avec `X-Api-Key` (GET état outputs + POST version firmware, aligné serveur ≥ 5.0.306), retries de connexion, vérification du code HTTP retour. Tables `UploadPhoto*Outputs` (boards 5/6/7). Notifications mail SMTP (credentials partagés) : **une fois** au premier démarrage réel (hors réveil deep sleep, flag NVS `upcam/fb_mail`), démarrage/fin OTA, transitions matin/soir du créneau photo. `pio run -e msp1` / `-e n3pp` / `-e ffp3`. |
| **Upload Photos legacy** | `archive/uploadphotosserver_legacy/` | ESP32-CAM | Historique (`uploadphotosserver_*`) conservé en archive ; utiliser uniquement `uploadphotosserver/`. |
| **FFP5CS (aquaponie)** | `ffp5cs/` | ESP32 / ESP32-S3 | Contrôleur aquaponie (WROOM/S3), modulaire, API FFP3, réseau offline-first. Depuis v14.24, la sync distante WROOM utilise un document JSON dédié 2048 o pour absorber le payload `outputs/state` étendu (GPIO 118-123). Build WROOM plus complexe que n3pp/msp (pioarduino 2 passes) — voir [ffp5cs/docs/technical/COMPILATION_WROOM_PIOARDUINO_ET_ENVS.md](ffp5cs/docs/technical/COMPILATION_WROOM_PIOARDUINO_ET_ENVS.md). |
| **Poissonglouton (recyclage)** | `poissonglouton/` | ESP32-S3 | Compteur de bouteilles pour poubelle ludique : détection IR + ultrason (simple ou tandem), feedback audio I2S JC4827W543 (sortie speak), mode écran tactile ou headless, upload batch vers `/pgl/post-data`, heartbeat `/pgl/heartbeat` (flag `PGL_ENABLE_SERVER_HEARTBEAT`), deep sleep solaire. |
| **Banc énergie (INA226)** | `energie/` | ESP32-S3 | Banc d'essai des moniteurs de puissance INA226 du futur module d'aquaponie autonome (carte n3-universal) : panneau solaire / batterie plomb-AGM 12 V / consommation, mesure 1 Hz, POST 10 s vers `/energie-test/post-data` (famille serveur `energie`), SoC + alerte mail batterie basse, console série de calibration. Brique partagée `shared/n3_power`. Voir [energie/README.md](energie/README.md). |
| **Raspberry Pi + BME280 (rpi)** | `rpi/` | Raspberry Pi | Service Python 3 (pas PlatformIO, pas d'OTA) : moyenne de 3 lectures BME280 I²C + diagnostics du Pi, POST HMAC (corps + en-têtes `X-Sig-*`) toutes les 60 s vers `/rpi-test/post-data` puis `/rpi/post-data` (famille serveur `rpi`, contrat n3_serveur `docs/API_RPI.md`), file locale 24 h, MQTT/Home Assistant optionnel, service systemd `n3-rpi-post`. Voir [rpi/README.md](rpi/README.md). |
| **LVGL_Widgets** | `à voir/LVGL_Widgets/` | ESP32-S3 | Interface écran tactile ; pas de serveur dédié. Dossier `à voir/` (prototype non maintenu en production). |
| **Ratata (ZYC0108-EN)** | `à voir/ratata/` | 7× UNO, 1× ESP32-CAM | Huit exemples : déplacement, servo, ultrason, évitement, suivi de ligne, voiture caméra WiFi. Dossier `à voir/`. |

## Prérequis

- [PlatformIO](https://platformio.org/) (CLI ou extension VSCode/Cursor) — **Core 6.1.19** (version épinglée en CI) :
  `pip install "platformio==6.1.19"`. PlatformIO **6.2.0** casse les builds ffp5cs WROOM pioarduino
  (`ModuleNotFoundError: SCons.Tool.FortranCommon` : tool-scons 4.8.1 remplacé par 4.11.1 en plein build).
- Selon le projet : carte **ESP32** (esp32dev), **ESP32-CAM** (esp32cam), ou **Arduino UNO** (uno)

## Compilation et upload

Chaque projet se compile et s’upload depuis **son dossier** :

```bash
# N3PhasmesProto (n3pp)
cd n3pp
pio run
pio run -t upload
pio device monitor

# MeteoStation (msp)
cd msp
pio run
pio run -t upload
pio device monitor

# Upload photos (ESP32-CAM unifié) – cible msp1, n3pp ou ffp3
cd uploadphotosserver
pio run -e msp1
pio run -e msp1 -t upload
pio device monitor -e msp1
# Ou : -e n3pp, -e ffp3 selon la galerie cible.

# Poissonglouton (ESP32-S3)
cd poissonglouton
pio run -e pgl-s3-headless
pio run -e pgl-s3-display
pio run -e pgl-s3-jc3248
pio run -e pgl-s3-headless -t upload

# Ratata – compiler un environnement (ex. 1_auto_move ou 6_1_esp32_car)
cd ratata
pio run -e 1_auto_move
pio run -e 1_auto_move -t upload
pio device monitor -e 1_auto_move
```

Adapter `upload_port` et `monitor_port` dans chaque `platformio.ini` (ex. `COM3`, `COM4`, `/dev/ttyUSB0`) selon ta machine.

## Build Windows : chemins courts, redirection et nettoyage

- **Redirection des artefacts** : les projets qui incluent `firmwires/scripts/pio_redirect_build_dir.py` (**ffp5cs**, **n3pp**, **msp**, **uploadphotosserver**, dossiers **test psram s3***) placent les binaires sous `C:\pio-builds\<slug-projet>\<env>\` sur Windows par défaut (évite chemins longs et soucis d’espaces dans le clone). **Linux / CI** : pas de redirection sauf si la variable d’environnement `N3_PIO_BUILD_ROOT` est définie — les artefacts restent alors sous `.pio/build/<env>/` (comportement GitHub Actions inchangé).
- **Désactiver la redirection** : `N3_PIO_BUILD_REDIRECT=0` (PowerShell : `$env:N3_PIO_BUILD_REDIRECT='0'`). **Autre racine** : `N3_PIO_BUILD_ROOT=D:\mes-builds`.
- **Chemins côté scripts** : `firmwires/scripts/Get-PioBuildHelpers.ps1` (fonctions `Get-N3PioFirmwareBin`, etc.) — utilisé par `IOT_n3/scripts/publish_ota.ps1` pour trouver `firmware.bin` / `littlefs.bin` que le build soit sous `C:\pio-builds` ou dans `.pio/build`.
- **Audit build (taille, duree, anomalies)** : `firmwires/scripts/Invoke-PioBuildAudit.ps1` pour mesurer les deltas avant/apres compilation (`BUILD_DIR`, `.pio/libdeps/<env>`, artefacts `firmware.bin`/`firmware.elf`), signaler les anomalies (taille, temps, chemins longs, espace disque) et ecrire un rapport texte.
- **Nettoyage global** : depuis la racine **IOT_n3**, `.\scripts\clean-firmware-builds.ps1` (ajouter `-WhatIf` pour simulation). Options : `-SyncPioBuilds` (purge aussi `C:\pio-builds\<slug>`), `-IncludeLegacyFfp5Mirror` pour `C:\ffp5cs_build`. **Alternance n3pp/ffp5cs** : ne pas nettoyer entre chaque build — utiliser `.\firmwires\scripts\Invoke-PioBuildFast.ps1`.
- **Cache compilation ffp5cs** : `build_cache_dir = C:/pio-builds/.pio-cache/ffp5cs` dans `ffp5cs/platformio.ini`.
- **S3 + espaces dans le chemin** : `ffp5cs/run_s3_build_from_safe_path.bat` (miroir sous `C:\pio-builds\ffp5cs-space-mirror` par défaut) ou `run_s3_fix_via_subst.bat` (lecteur `P:`).
- **Toolchain GCC 14 (Xtensa) + Arduino-ESP32 3.3.x** : erreur de link `undefined reference to __atomic_fetch_add_4` (libstdc++ / `shared_ptr` dans Network, FS, SD) — fichier `src/gcc_atomic_compat.c` dans **n3pp**, **msp** et **uploadphotosserver**. **ESP Mail Client** sur partition SPIFFS uniquement : script `firmwires/scripts/pio_patch_esp_mail_fs_spiffs.py` (référencé par **n3pp**, **msp** et **uploadphotosserver**), qui patche une fois `ESP_Mail_FS.h` dans `.pio/libdeps` (idempotent).

Les projets **legacy** caméra (`uploadphotosserver_*` hors dépôt unifié) ou exemples sans `platformio.ini` à la racine peuvent encore compiler uniquement sous `.pio/build/` : ajouter la même ligne `pre:../scripts/pio_redirect_build_dir.py` si besoin.

Exemple (depuis la racine `firmwires/`, build + audit sur `uploadphotosserver` env `msp1`) :

```powershell
.\scripts\Invoke-PioBuildAudit.ps1 `
  -ProjectRoot .\uploadphotosserver `
  -Environment msp1 `
  -PioArguments run,-e,msp1 `
  -MaxDurationSeconds 900 `
  -MaxBuildGrowthPercent 250
```

## Scripts de monitoring et erase-flash

### Référence FFP5CS (workflow complet)

Le projet **ffp5cs** définit le workflow de validation de référence, aligné sur les règles cœur de projet (offline-first, robustesse, vérification après modification) :

- **Workflow complet** : erase flash → flash firmware (+ LittleFS sauf prod) → monitoring N min → analyse du log. Script principal : `ffp5cs/erase_flash_fs_monitor_5min_analyze.ps1` (options `-Port`, `-Environment`, `-DurationMinutes`, `-SkipBuild`, `-NoPrompt`). Pour **ESP32-S3**, utiliser `-Environment wroom-s3-test` ou `-Environment wroom-s3-prod` ; scripts dédiés : `ffp5cs/run_s3_validation.ps1`, `ffp5cs/run_s3_psram_validation.ps1`, `ffp5cs/run_wroom_s3_prod_workflow.ps1`.
- **Monitoring** : `ffp5cs/monitor_5min.ps1` — capture série N secondes. Les logs et rapports d'analyse sont écrits dans le dossier dédié `ffp5cs/logs/` (plus à la racine du projet).
- **Monitoring crash/reboot** : `ffp5cs/monitor_until_crash.ps1` (wrapper PowerShell) appelle `ffp5cs/tools/monitor/monitor_until_crash.py` pour capturer jusqu'au crash/reboot, puis générer un rapport.
- **Analyse des logs** : `ffp5cs/analyze_log.ps1` (détaillée, spécifique FFP5CS/FFP3) et `ffp5cs/analyze_log_exhaustive.ps1` (crashes, WDT, heap, réseau, reboots). Rapport diagnostic : `ffp5cs/generate_diagnostic_report.ps1`. Toutes les sorties (fichiers .log, _analysis.txt, rapports .md) sont dans `ffp5cs/logs/`.

Pour tout travail sur **ffp5cs**, utiliser ces scripts depuis le dossier `ffp5cs/`. Voir aussi `ffp5cs/.cursor/rules/` et `ffp5cs/docs/INVENTAIRE_SCRIPTS_FFP5CS.md` pour l'inventaire des scripts.

- **Compilation de tous les envs** (évite les builds WROOM pioarduino en parallèle, qui peuvent corrompre le cache) : `ffp5cs/scripts/build_all_envs.ps1`.
- **Guide compilation FFP5CS WROOM** (pioarduino phase 2, secours `wroom-prod-pio6`, flash cohérent, vs n3pp/msp) : [ffp5cs/docs/technical/COMPILATION_WROOM_PIOARDUINO_ET_ENVS.md](ffp5cs/docs/technical/COMPILATION_WROOM_PIOARDUINO_ET_ENVS.md).
- **wroom-beta-local** (build, flash CP210x, tests Docker) : [ffp5cs/docs/technical/WROOM_BETA_LOCAL_BUILD_FLASH_TEST.md](ffp5cs/docs/technical/WROOM_BETA_LOCAL_BUILD_FLASH_TEST.md).
- **Compilation de tous les envs + beta-local** : `ffp5cs/scripts/build_all_envs.ps1 -IncludeBetaLocal`.
- **Build + upload + monitor beta-local** : `ffp5cs/build_upload_monitor_wroom_beta_local.ps1 -Port COM5` (raccourci COM4 : `build_upload_monitor_wroom_beta_local_com4.ps1`). Guide : [WROOM_BETA_LOCAL_BUILD_FLASH_TEST.md](ffp5cs/docs/technical/WROOM_BETA_LOCAL_BUILD_FLASH_TEST.md).
- **Tests unitaires natifs (Unity)** : `pio test -c platformio-native.ini -e native` depuis `ffp5cs/`, ou `ffp5cs/scripts/test_unit_all.ps1` (suites `test_config`, `test_nvs`, `test_server_url`).
- **Tests beta-local sur cible** : `ffp5cs/scripts/test_wroom_beta_local_serial.ps1` (upload + monitor + assertions logs).
- **Tests integration locale Docker + appareil** : `ffp5cs/scripts/test_wroom_beta_local_docker_integration.ps1` (stack docker, override URL LAN local, verification BDD).
- **Batterie de tests beta-local** : `ffp5cs/scripts/run_wroom_beta_local_test_suite.ps1` (secrets optionnels : copier `ffp5cs/scripts/.beta-local-test.env.example` vers `ffp5cs/scripts/.beta-local-test.env`).

### Scripts racine firmwires (multi-projets)

- `firmwires/scripts/analyze_log_generic.ps1` est **versionné** (Phase 5 audit 2026-05) : utilisable pour n3pp, msp, uploadphotosserver. Il prend `-LogFile <chemin>` et produit un rapport texte synthétique (crashes, WDT, heap, réseau).
- Les wrappers `firmwires/monitor_Nmin.ps1` et `firmwires/erase_flash_monitor.ps1` ne sont pas encore présents : utiliser `pio device monitor` / `pio run -t upload` depuis chaque dossier de firmware, ou s'inspirer du workflow ffp5cs.

| Emplacement | Rôle |
|-------------|------|
| `ffp5cs/scripts/Release-ComPort.ps1` | Libération du port COM (processus moniteur). |

**Exemples (référence ffp5cs, depuis `ffp5cs/`) :**

```powershell
# Workflow complet : erase, flash, LittleFS (sauf prod), monitor, analyse
.\erase_flash_fs_monitor_5min_analyze.ps1 -Environment wroom-test -Port COM4

# Monitoring seul
.\monitor_5min.ps1 -Port COM4
```

### Uploadphotosserver — build multi-env

Le firmware caméra unifié dispose d'un script de build multi-env : `uploadphotosserver/scripts/build_all_envs.ps1`.
Commandes directes possibles depuis `uploadphotosserver/` :

- `pio run -e msp1`
- `pio run -e n3pp`
- `pio run -e ffp3`
- **ESP32-CAM (uploadphotosserver)** : `pio run -e msp1` / `-e n3pp` / `-e ffp3` — **platformio/espressif32@6.13.0** + **`board = esp32cam`** (PSRAM + **HTTPS** par défaut depuis v2.54). Broches dans `uploadphotosserver/include/config.h`.
- **Monitoring 1–2 min** (série fiable sous Windows : DTR/RTS désactivés) : depuis `uploadphotosserver/`, `python tools/monitor_serial_cam.py COM5 -s 120` — fermer tout autre moniteur / outil sur le même COM ; dépendance : `pip install pyserial`.
- **Erase + flash + monitor** (camera) : `uploadphotosserver/scripts/erase_flash_monitor.ps1 -Environment msp1 -Port COM5 -DurationSeconds 300`.

## Stack ESP-IDF et plateforme

Tous les firmwares utilisent le **framework Arduino**. La chaîne de build est : plateforme → arduino-esp32 → ESP-IDF (sous-jacent).

**Versions arduino-ESP32 par type d'env :**
- **WROOM** (ffp5cs wroom-prod/test/beta, msp, n3pp) et **poissonglouton** (S3) : **arduino-esp32 3.3.7** (ESP-IDF 5.5.2) via la **plateforme pioarduino** ([pioarduino/platform-espressif32](https://github.com/pioarduino/platform-espressif32) release 55.03.37). Choix : stack IDF 5.x et alignement avec tous les firmwares WROOM du dépôt (uploadphotosserver, ESP32-CAM, reste en 6.13 : ci-dessous).
- **FFP5CS prod secours** : env **`wroom-prod-pio6`** = `espressif32@6.13.0` + Arduino **2.0.17** (build **1 passe**, sans pioarduino) si la phase 2 de `wroom-prod` échoue — détails et tutoriel : [COMPILATION_WROOM_PIOARDUINO_ET_ENVS.md](ffp5cs/docs/technical/COMPILATION_WROOM_PIOARDUINO_ET_ENVS.md).
- **uploadphotosserver** (ESP32-CAM) : envs **`msp1` / `n3pp` / `ffp3`** uniquement — **espressif32@6.13** + **`esp32cam`** + **HTTPS** (`USE_HTTPS_ENDPOINTS`) + diagnostic PSRAM au boot. Anciens envs `*-cam` et `msp1-https` supprimés (v2.54). Voir `uploadphotosserver/README.md` et `docs/HTTPS_MIGRATION.md`.
- **S3** (ffp5cs `wroom-s3-*`, y compris les envs PSRAM `wroom-s3-test-psram*` / `-devkit`, et **energie**) : **plateforme platformio/espressif32@6.13.0**, arduino-esp32 2.0.17 (bundlé, ESP-IDF 4.4.7). Alignement pioarduino possible à terme (erreur linker « gap » à résoudre).

Le **premier build** des projets WROOM télécharge la plateforme pioarduino (~500 Mo) ; en cas d'erreur de verrouillage de fichier (WinError 32/183), fermer les processus PlatformIO/IDE puis relancer.

### Recovery PlatformIO Windows (WROOM / esp32cam)

En cas d'erreur intermittente du type `TypeError: _path_exists ... NoneType` ou `FRAMEWORK_DIR None` :

1. Fermer Cursor/VSCode, tout moniteur série et tous les terminaux qui compilent/flashing.
2. Depuis `firmwires/`, lancer un build de warmup sur un firmware WROOM stable :
   - `cd n3pp`
   - `pio run -e esp32dev`
3. Revenir au firmware cible et relancer le build :
   - `cd ../uploadphotosserver`
   - `pio run -e msp1` (ou `-e n3pp`, `-e ffp3`)
4. Si l'erreur persiste : nettoyer le cache/framework PlatformIO local puis relancer la séquence warmup + build cible.
5. Sous Windows, éviter les builds parallèles pioarduino sur plusieurs projets en même temps.

Détails et APIs ESP-IDF utilisées en direct (ffp5cs) : [RECOMMANDATIONS_IOT.md § 2.9](../RECOMMANDATIONS_IOT.md#29-stack-esp-idf-et-conventions).

## Configuration des ports série

Chaque `platformio.ini` définit `upload_port` et `monitor_port` (souvent `COM3` par défaut). Pour une machine donnée, modifier ces valeurs dans le fichier du projet concerné. Selon l’environnement, il est possible d’utiliser des variables d’environnement (ex. `UPLOAD_PORT`, `MONITOR_PORT`) si votre configuration PlatformIO ou vos scripts les prennent en charge ; à défaut, adapter directement les lignes dans le `platformio.ini` du projet.

**ESP32-CAM (`uploadphotosserver`) — moniteur vide :** le projet définit **`monitor_rts = 0`** et **`monitor_dtr = 0`** pour que l’IDE ne force pas la carte en reset / bootloader via les lignes DTR/RTS du convertisseur USB–TTL (comportement fréquent sinon : aucune sortie série). Vérifier aussi **115200** bauds, TX/RX croisés et masse commune ; si besoin, appuyer sur **EN** après ouverture du moniteur. Pour un terminal externe (PuTTY, etc.), désactiver le contrôle de flux matériel et éviter de piloter DTR/RTS de la même façon.

**Flash / esptool « No serial data received » (CH340, env `ffp3`) :** l’environnement **`ffp3`** utilise **`upload_flags = --before=no_reset`** pour ne pas envoyer de séquence DTR/RTS au début (certains adaptateurs ne câblent pas l’auto-bootloader). Procédure : lancer `pio run -e ffp3 -t upload --upload-port COMx`, puis dès que la ligne **Connecting…** apparaît, maintenir **BOOT** (GPIO0), appuyer sur **RST**, relâcher **RST**, relâcher **BOOT** ; ou laisser IO0 à la masse au reset si vous utilisez un FTDI sur UART0.

**Deep sleep :** entre deux réveils le module **n’émet plus rien** sur l’UART. Ouvrir le moniteur puis appuyer sur **EN** (ou attendre le timer, ex. **15 s**). Le firmware affiche une ligne **`[N3][ROM]`** via la ROM (UART0) avant `Serial` : si cette ligne n’apparaît jamais, le souci est câblage / mauvais port COM / adaptateur. Pour laisser le temps d’ouvrir le port au boot, définir **`SERIAL_BOOT_PAUSE_MS`** (ms) dans `uploadphotosserver/include/config.h` (ex. `4000`), recompiler et flasher.

**Diagnostic matériel :** au boot, le firmware unifié émet un bloc **`[DIAG]`** (modèle de puce, taille flash, RAM interne, **tas SPIRAM total / libre / plus grand bloc**, `psramFound()`, seuils SXGA et message d’interprétation). Utile pour trancher **PSRAM absente vs fragmentée vs OK** avant d’incriminer la nappe caméra ou l’alim.

## WiFi (ESP32-CAM unifié et projets legacy)

Le firmware **uploadphotosserver** (unifié) et les projets **uploadphotosserver_msp1** / **uploadphotosserver_n3pp_1_6_deppsleep** utilisent une logique WiFi alignée sur ffp5cs (simplifiée) :

- **Credentials** : **un seul fichier partagé** : `firmwires/credentials.h` (copier `firmwires/credentials.h.example`). Utilisé par n3pp, msp et uploadphotosserver (msp1, n3pp, ffp3), y compris les identifiants SMTP (`SMTP_HOST_ADDR`, `SMTP_PORT_NUM`, `SMTP_EMAIL`, `SMTP_PASSWORD`, `SMTP_DEST`) pour les notifications mail caméra. **ffp5cs** utilise son propre `include/secrets.h` (copier `include/secrets.h.example`). Sans le fichier de secrets correspondant, la compilation échoue.
- **Comportement** : au démarrage, scan des réseaux, association des credentials aux AP visibles, tri par RSSI (meilleur signal en premier), puis tentatives de connexion avec BSSID et canal si le réseau est visible (timeout 5 s par tentative, une retry sans BSSID en cas d’échec). Délai 250 ms entre chaque réseau. Pas d’AP de secours.
- **MSP1** : en cas de déconnexion, tentative de reconnexion périodique (toutes les 60 s) dans `loop()`.
- **N3PP** : deep sleep à chaque cycle ; au réveil, `Wificonnect()` est rappelé dans `setup()`.

## Bibliothèques partagées (n3pp, msp, ffp5cs)

Les firmwares **n3pp** et **msp** (et `ffp5cs` pour certaines libs) utilisent des libs communes dans `shared/`. Chaque lib est un module PlatformIO (dossier avec `library.json` + `src/`). Les secrets sont dans `credentials.h` à la racine de `firmwires/` (copier `credentials.h.example`).

| Lib | Rôle |
|-----|------|
| `n3_analog_sensors` | Lecture ADC filtrée (luminosité, pont diviseur, humidité sol) : multi-échantillons, médiane/moyenne, rejet outliers. Utilisée par ffp5cs, n3pp, msp. |
| `n3_battery` | Lecture batterie pont diviseur (délègue à `n3_analog_sensors`). Compatible API n3pp/msp. |
| `n3_wifi` | Connexion WiFi multi-réseaux (timeout, callbacks affichage/échec) |
| `n3_http` | GET / POST HTTP minimal — **déprécié** depuis 1.1 (préférer `n3_data`). |
| `n3_data` | POST/GET URL-encoded, timeout 5 s, HMAC, logs Verdict + stats reseau (`N3NetStatsSnapshot`, v1.2.0). |
| `n3_mail` | SMTP + rapport mail reseau periodique (`n3MailBuildNetReportBody`, v1.1.0). |
| `n3_hmac` | HMAC-SHA256 (helper `n3HmacSha256` + intégration HTTPClient). |
| `n3_mail` | Envoi email SMTP (ESP Mail Client). |
| `n3_time` | Sauvegarde/restauration heure en flash, raison de réveil. |
| `n3_common` | Noyau partagé : OTA (`n3_ota` avec vérif sha256 + ECDSA P-256 depuis 1.3), constantes (`n3_defaults.h`), parsing JSON outputs (`n3_outputs_json` depuis 1.4). |
| `n3_sleep` | Configuration et démarrage du deep sleep ESP32. |
| `n3_display` | Initialisation OLED SSD1306 (helper commun). |

## Structure

```
firmwires/
├── .gitignore
├── README.md
├── credentials.h.example       # Template (copier en credentials.h, ne pas versionner)
├── docs/archive/               # Rapports d'audit archivés (RECOMMANDATIONS, RAPPORT_ANALYSE, AUDIT_*)
├── scripts/
│   ├── Get-PioBuildHelpers.ps1         # Résolution des artefacts (.pio/build ou C:\pio-builds)
│   ├── pio_redirect_build_dir.py       # Redirection build Windows vers C:\pio-builds
│   ├── pio_repair_build_junction.py    # Repare jonction .pio/build apres clean
│   ├── Invoke-PioBuildFast.ps1         # Build sans clean (alternance projets)
│   ├── Invoke-PioBuildAudit.ps1        # Audit build (taille, durée, anomalies)
│   ├── analyze_log_generic.ps1         # Analyse log générique (n3pp/msp/cam)
│   ├── clean-pio-builds-all.ps1        # Nettoyage des builds C:\pio-builds
│   ├── Release-ComPort.ps1             # Libération du port COM
│   ├── upload_esp32_otadata_reset.py   # Reset otadata avant flash USB
│   └── pio_patch_esp_mail_fs_spiffs.py # Patch ESP Mail pour firmwares WROOM/cam
├── shared/                     # Bibliothèques partagées n3 (n3pp, msp, ffp5cs)
│   ├── n3_analog_sensors/      # ADC filtré (luminosité, pont, humidité sol)
│   ├── n3_battery/             # Batterie pont diviseur (délègue à n3_analog_sensors)
│   ├── n3_wifi/                # WiFi multi-réseaux (scan RSSI + BSSID)
│   ├── n3_data/                # POST x-www-form-urlencoded + HMAC body
│   ├── n3_hmac/                # HMAC-SHA256 (X-Signature)
│   ├── n3_mail/                # Email SMTP (ESP Mail Client)
│   ├── n3_time/                # Heure NVS + raison de réveil
│   ├── n3_sleep/              # Deep sleep (timer + GPIO ext0)
│   ├── n3_display/           # OLED SSD1306
│   └── n3_common/             # OTA (sha256+ECDSA), n3_defaults.h, n3_outputs_json
├── rpi/                     # Raspberry Pi + BME280 → serveur (Python, service systemd)
├── n3pp/                    # N3PhasmesProto (ESP32)
│   ├── platformio.ini
│   ├── include/n3pp_config.h   # FIRMWARE_VERSION
│   ├── src/main.cpp + modules (n3pp_globals/automation/display/network/sensors.cpp)
│   └── VERSION.md
├── msp/                     # MeteoStationPrototype (ESP32)
│   ├── platformio.ini
│   ├── include/msp_config.h    # FIRMWARE_VERSION
│   ├── src/main.cpp + modules (msp_automation/display/network/sensors.cpp)
│   └── VERSION.md
├── uploadphotosserver/         # ESP32-CAM unifié (envs msp1, n3pp, ffp3)
│   ├── platformio.ini
│   ├── include/config.h
│   ├── src/main.cpp
│   ├── tools/pio_ensure_credentials.py
│   └── logs/ (creé automatiquement par monitor_Nmin.ps1)
├── poissonglouton/              # ESP32-S3 recyclage (display + headless)
│   ├── platformio.ini
│   ├── include/config.h
│   ├── src/main.cpp
│   └── VERSION.md
├── energie/                   # ESP32-S3 banc d'essai INA226 (panneau / batterie / conso)
│   ├── platformio.ini
│   ├── include/energie_config.h
│   ├── src/main.cpp + modules (energie_board/sensors/network/display/console.cpp)
│   └── VERSION.md
├── ffp5cs/                    # Contrôleur aquaponie (WROOM/S3) (dossier ordinaire, sans sous-module)
├── archive/                    # Code historique — ne plus utiliser (utiliser uploadphotosserver/ unifié)
│   ├── uploadphotosserver_legacy/          # Historique caméra
│   ├── uploadphotosserver_msp1/            # ESP32-CAM → msp1 (legacy, archivé 2026-06)
│   ├── uploadphotosserver_n3pp_1_6_deppsleep/  # ESP32-CAM → n3pp deep sleep (archivé 2026-06)
│   └── uploadphotosserver_ffp3_1_5_deppsleep/  # ESP32-CAM → ffp3 deep sleep (archivé 2026-06)
└── à voir/                     # Prototypes / projets annexes non maintenus en production
    ├── LVGL_Widgets/           # ESP32-S3 + écran LVGL (pas de serveur dédié)
    └── ratata/                 # Kit ZYC0108-EN (UNO + ESP32-CAM)
        ├── platformio.ini      # 8 environnements
        ├── README.md
        └── src/
            └── 1_Auto_move/, 2_servo_Angle/, … , 6_1_ESP32_Car/, 6_2_Arduino_UNO/, test/  (chaque sous-dossier : main.cpp)
```

Les firmwares sont indépendants ; un partage de code commun pourra être ajouté plus tard si besoin. **ffp5cs** est un dossier ordinaire dans firmwires (voir [RECOMMANDATIONS_IOT.md](../RECOMMANDATIONS_IOT.md)).
