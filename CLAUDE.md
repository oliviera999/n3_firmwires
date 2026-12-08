# CLAUDE.md

Guide pour Claude Code (et tout agent) travaillant sur **n3_firmwires** — monorepo de
**firmwares ESP32 / ESP32-S3 / ESP32-CAM / Arduino** (PlatformIO) pour l'écosystème IoT
« salle aérée n³ » (serre/aquaponie, station météo, caméras, recyclage ludique).

> 📘 Le `README.md` reste la référence détaillée (build Windows, recovery PlatformIO, libs `shared/`).
> Ce fichier en donne la version opérationnelle pour Claude Code. Les firmwares envoient leurs
> données au serveur du dépôt **n3_serveur**.

## Où ce dépôt s'inscrit

- **Projet Claude Code** : « n³ IoT » (dépôts `n3_firmwires`, `n3_serveur`, `IOT_n3`) ; ses
  instructions s'ajoutent à ce fichier.
- **Projets de chat claude.ai** : « N³ » (projet pédagogique, documentation) et « Pcb » (carte
  universelle n³, électronique). Les choix matériels s'y discutent ; le code se fait ici.
- **Connecteur MCP `iot_olution`** : lecture de la prod iot.olution.info (mesures, santé, OTA).
- `IOT_n3` épingle ce dépôt comme sous-module : après une livraison, y mettre à jour le pointeur.

## Carte du dépôt (firmwares actifs)

| Firmware | Dossier | Carte | Envs PlatformIO | Version définie dans |
|----------|---------|-------|-----------------|----------------------|
| **n3pp** (serre/aquaponie) | `n3pp/` | ESP32 | `esp32dev`, `esp32dev_test` (HTTPS par défaut) | `include/n3pp_config.h` (`FIRMWARE_VERSION`) |
| **msp** (station météo) | `msp/` | ESP32 | `esp32dev`, `esp32dev_test` (HTTPS par défaut) | `include/msp_config.h` (`FIRMWARE_VERSION`) |
| **uploadphotosserver** (CAM unifié) | `uploadphotosserver/` | ESP32-CAM | `msp1`, `n3pp`, `ffp3` (esp32cam + HTTPS) | `include/config.h` (`FIRMWARE_VERSION`) |
| **ffp5cs** (aquaponie) | `ffp5cs/` | ESP32 WROOM / S3 | `wroom-prod`, `wroom-test`, `wroom-s3-*`… | `include/config.h` / `VERSION.md` |
| **poissonglouton** (recyclage) | `poissonglouton/` | ESP32-S3 | `pgl-s3-headless`, `pgl-s3-display` | `include/config.h` (`PGL_FIRMWARE_VERSION`) |
| **energie** (banc INA226) | `energie/` | ESP32-S3 | `s3-bench` (→ `/energie-test/`), `s3-bench-https`, `s3-prod` | `include/energie_config.h` (`FIRMWARE_VERSION`) |
| **rpi** (Raspberry Pi + BME280) | `rpi/` | Raspberry Pi (Python 3) | — (service systemd `n3-rpi-post`, `/rpi-test/` puis `/rpi/`) | `rpi/n3_rpi/__init__.py` (`__version__`) + `rpi/VERSION.md` |

Le catalogue machine de tous les firmwares (chemins, cartes, cibles OTA, source de version,
envs) est **`firmwares.manifest.json`** — le mettre à jour si on ajoute/déplace un firmware.
`rpi/` n'y figure pas : ce n'est ni un build PlatformIO ni une cible OTA (tests : `cd rpi && python3 -m unittest discover -s tests`).

> 🏷️ **Nomenclature `ffp3` / `ffp5cs`** : le firmware aquaponie s'appelle **`ffp5cs`**, mais le
> système supervisé **côté serveur** (tables `ffp3Data*`, routes `/post-data*`, cible OTA) s'appelle
> **`ffp3`** ; le firmware s'y identifie via le champ POST `sensor="ffp3"` (`ProjectConfig::SYSTEM_ID`),
> distinct de `BOARD_TYPE` (`esp32-wroom`/`esp32-s3`, clé OTA + `post_id`). Le mot « ffp3 » recouvre
> aussi la galerie caméra (`uploadphotosserver -e ffp3`), l'ancien dépôt serveur `ffp3` (abandonné, sans
> lien avec ce dépôt), et le contrat HMAC générique de `shared/n3_data`. Détails et chantiers différés : **`docs/NOMENCLATURE_FFP3.md`**.

**Matériel** : `hardware/n3-universal/` = carte porteuse universelle des trois firmwares msp / n3pp / ffp5cs
(générateur KiCad `generator/generate.py` = source de vérité, gardes `tools/`, simulations SPICE `simulation/`,
liste d'achats `achats/`, vues de câblage `fritzing/`, visuels des guides de soudure `exports/guide-soudure/` par `tools/guide_soudure_visuels.py`) ; CI dédiée `.github/workflows/hardware-ci.yml`.

> ⚠️ **Ne pas utiliser** `archive/` (code legacy, ex. anciennes caméras → remplacées par
> `uploadphotosserver/` unifié) ni `à voir/` (prototypes non maintenus : `LVGL_Widgets`, `ratata`).

## Branches Git

- **Branche de travail unique** : `master` — ne pas créer ni utiliser la branche `pio-build` (supprimée,
  contenu intégré dans `master`). Pas de développement parallèle durable hors `master`.
- **Si `pio-build` existe encore** (locale ou `origin/pio-build`) : fusionner **systématiquement** dans
  `master` (`git checkout master && git pull && git merge pio-build && git push origin master`), puis
  supprimer `pio-build` en local et sur `origin`. Ne jamais laisser de travail uniquement sur `pio-build`.
- **Ne pas confondre** : `C:\pio-builds\` sur Windows = **répertoire d'artefacts** PlatformIO (redirection
  build), **pas** une branche Git (voir `README.md`, section build Windows).
- Branches éphémères `claude/…` ou PR : rebaser sur `origin/master` avant merge ; une fois fusionné, supprimer
  la branche locale.

## Compiler / flasher / monitorer

Chaque firmware se construit **depuis son propre dossier** :

```bash
cd n3pp                    # ou msp, poissonglouton, uploadphotosserver, ffp5cs, energie
pio run                    # build env par défaut
pio run -e esp32dev_test   # build d'un env précis
pio run -e esp32dev -t upload
pio device monitor -e esp32dev          # 115200 bauds
```

- **uploadphotosserver** (multi-galeries) : choisir l'env cible — `pio run -e msp1` / `-e n3pp` / `-e ffp3`.
  Moniteur CAM : `python tools/monitor_serial_cam.py COMx -s 120` (DTR/RTS désactivés).
- Adapter `upload_port` / `monitor_port` dans le `platformio.ini` du projet selon la machine.
- **Tests natifs (Unity)** — ce que vérifie la CI, lançable en local :
  ```bash
  cd shared/tests_native && pio test -c platformio-native.ini -e native -f test_hmac
  cd ffp5cs && pio test -c platformio-native.ini -e native -f test_nvs
  ```

## Secrets — OBLIGATOIRE avant compilation

La compilation **échoue** sans le fichier de secrets correspondant (jamais versionné) :

- **n3pp, msp, uploadphotosserver, energie** : un seul fichier partagé `credentials.h` à la racine du dépôt
  → copier depuis `credentials.h.example` (WiFi, SMTP `SMTP_*`, `API_KEY`, optionnel `API_SIG_SECRET`).
- **ffp5cs** : `include/secrets.h` (WiFi/SMTP, copier l'exemple) et
  `include/secrets_config.h` (`API_KEY`, destinataire, HMAC — copier l'exemple).
- **poissonglouton** : `include/secrets.h` (`PGL_WIFI_*`, `PGL_API_KEY` — copier l'exemple).

En CI, ces fichiers sont provisionnés depuis les `.example` (placeholders).

## Bibliothèques partagées (`shared/`)

Code commun à n3pp / msp / ffp5cs, sous forme de modules PlatformIO (`library.json` + `src/`).
**Réutiliser ces libs plutôt que dupliquer** : `n3_wifi` (scan RSSI multi-réseaux), `n3_data`
(POST URL-encoded + HMAC, remplace `n3_http` déprécié), `n3_hmac` (HMAC-SHA256), `n3_mail` (SMTP),
`n3_time`, `n3_sleep` (deep sleep), `n3_display` (OLED), `n3_analog_sensors`, `n3_battery`,
`n3_tracker` (logique pure du tracker solaire msp, testée en natif), `n3_power` (driver INA226,
intégration Wh/Ah, SoC plomb/AGM, alerte batterie — logique pure testée en natif), et
`n3_common` (**OTA** `n3_ota` avec vérif **sha256 + ECDSA P-521** (secp521r1), `n3_defaults.h`, `n3_outputs_json`,
anneau d'événements persistant `n3_event_ring.h`, diagnostic de boot `n3_boot_diag.h`, accroches OTA
`n3_ota_hooks.h`, correction d'horloge au réveil `n3_sleep_clock.h`). **Perte de contact** : `n3_data/n3_contact_diag` (journal de bord NVS, réveils sans
contact sain → mode sans échec, rapport `/ota-report`, décalage d'horloge `X-Server-Ts`) pour n3pp / msp ;
`n3_time` applique l'heure serveur sans NTP (`n3TimeApplyServerEpoch`) — ffp5cs a son
`include/contact_diag.h`. Réf : `docs/DIAGNOSTIC_PERTE_CONTACT_FIRMWARE.md`.

## Versionnage firmware — à faire à chaque modification

Voir le skill [`bump-firmware-version`](.claude/skills/bump-firmware-version/SKILL.md). Pour chaque
firmware modifié :
1. Incrémenter la **version** dans sa source (`include/*config.h` → `FIRMWARE_VERSION` /
   `PGL_FIRMWARE_VERSION`, ou `VERSION.md` pour ffp5cs) — voir `versionSource` dans `firmwares.manifest.json`.
2. Documenter dans le `VERSION.md` du firmware (historique).
3. Garder l'alignement avec le serveur quand un contrat d'API/OTA change (cf. `docs/`).

## OTA & toolchain

- **OTA** : cible par firmware (`otaTarget` dans `firmwares.manifest.json`), via le serveur n3_serveur ;
  binaire vérifié sha256 + ECDSA P-521 (`n3_common/n3_ota`). Réf : `docs/WIFI_OTA_REFERENCE.md`.
- **Toolchain** : framework Arduino. WROOM (n3pp/msp/ffp5cs) et poissonglouton (S3) = **pioarduino 55.03.37**
  (arduino-esp32 3.3.7, ESP-IDF 5.5.2) ; ffp5cs `wroom-s3-*`, energie (S3) et uploadphotosserver (ESP32-CAM)
  = `platformio/espressif32@6.13.0` (arduino-esp32 2.0.17, ESP-IDF 4.4.7). Détails et pièges
  Windows (chemins longs `C:\pio-builds`, recovery PlatformIO) dans le `README.md`.

## CI

`.github/workflows/firmware-ci.yml` (sur push `master` / PR) : **tests natifs Unity**
(`shared/` + `ffp5cs`, suite par suite) puis **builds matriciels** (n3pp, msp, variantes `*-https`,
ffp5cs `wroom-test`, poissonglouton headless/display, energie `s3-bench`, uploadphotosserver `msp1`). Les secrets sont
provisionnés depuis les `.example`. Avant de pousser : compiler localement le firmware touché +
lancer ses tests natifs (skills [`build-firmware`](.claude/skills/build-firmware/SKILL.md) et
[`firmware-native-tests`](.claude/skills/firmware-native-tests/SKILL.md)).

> 📌 **PlatformIO est épinglé à 6.1.19** (CI + déploiement OTA) : la 6.2.0 casse les builds ffp5cs WROOM
> pioarduino (`ModuleNotFoundError: SCons.Tool.FortranCommon`). Utiliser la même version en local :
> `pip install "platformio==6.1.19"`.

## Règles

- ❌ Ne jamais committer `credentials.h`, `ffp5cs/include/secrets.h`, `secrets_config.h` (secrets).
- ❌ Ne pas modifier `archive/` ni `à voir/` (legacy / prototypes).
- ✅ Mutualiser le code dans `shared/` ; mettre à jour `firmwares.manifest.json` si la topologie change.
- ✅ Bumper la version du firmware touché (+ `VERSION.md`).
- ✅ Libre de s'inspirer de dépôts GitHub connus / bibliothèques éprouvées — **en citant la source** (voir ci-dessous).
- ✅ **Tout changement se répercute partout où il est lié** (code, circuit, composants, brochage, prix…) —
  voir la section suivante. Obligatoire, dans le même commit / la même PR.

## Propagation des changements — OBLIGATOIRE

Un changement n'est **terminé** que lorsque tout ce qui en dépend a suivi : code, schéma, PCB, BOM,
liste d'achats, documentation, simulations, firmwares, serveur. Pas de « je mettrai à jour plus tard ».

**Méthode, à chaque changement :**
1. **Chercher l'ancienne valeur partout** (`grep -rn` sur la référence, la valeur, le nom de net, le
   GPIO, la clé JSON…) et mettre à jour chaque occurrence **vivante**. Les archives datées restent telles
   quelles : `AUDIT-*.md`, sections « Rev x.y » passées des README, `VERSION.md` (historique), `archive/`.
   Dans une section historique, ajouter au besoin « → remplacé en rev x.y ».
2. **Suivre la table ci-dessous**, puis **lancer les gardes** listées : elles doivent toutes passer.
3. **Si un lien n'a pas de garde automatique**, en ajouter une quand c'est simple (photographie
   versionnée + `--check` en CI, comme `achats/quantites.csv`).
4. **Dire dans le message de commit** ce qui a été répercuté (et ce qui reste éventuellement en suspens).

| Changement | À répercuter (même commit / même PR) | Gardes |
|---|---|---|
| **Composant, valeur, empreinte ou pose** de la carte n3-universal | `generator/generate.py` (source) → `python3 generator/generate.py` (schéma, `BOM.csv`, `kicad/n3u_sim.lib`) → PCB (reroutage si le cuivre change ; `tools/sync_pcb_sim_fields.py`, `tools/annotate_pcb_roles.py`) → `generator/export_fab.py` (gerbers, PDF, BOM/CPL) ; `achats/` (`inventaire.py` pose par profil, `prix.py`, puis `python3 achats/build_achats.py`) ; `fritzing/` (`python3 fritzing/generate_fritzing.py`, `WIRING` si un bornier ou un périphérique change) ; guides de soudure (`python3 tools/guide_soudure_visuels.py`, et `--render` avec KiCad 10 si la pose, une empreinte ou une position change) ; `COMMANDE.md` (colis LCSC, fichier à commander) ; `COMPOSANTS_FFP5CS.csv` ; `ALIMENTATION.md` ; `README.md` (cavaliers, section de la révision) ; `simulation/` si la pièce y est modélisée | `hardware-ci.yml` : générateur idempotent, `tools/check_*.py`, `achats/build_achats.py --check`, `fritzing/generate_fritzing.py --check`, `tools/guide_soudure_visuels.py --check`, banc SPICE, ERC, DRC avec parité |
| **Brochage / GPIO / net** (carte ou firmware) | `pinmap_universel_propose.json`, `generate.py`, sections `PINMAP_UNIVERSAL` de msp / n3pp / ffp5cs, `COMPOSANTS_FFP5CS.csv`, `ETUDE_PINMAP.md`, consignes de `achats/` | `tools/check_pinmap_vs_firmware.py`, `tools/check_fet_orientation.py` |
| **Capteur, module ou actionneur** ajouté / retiré d'un projet | firmware concerné, `achats/inventaire.py` (`OFF`, consignes), `fritzing/generate_fritzing.py` (`WIRING`, régénérer), pose sur la carte, `ALIMENTATION.md` si la consommation change | `achats --check`, `fritzing --check`, Firmware CI |
| **Profil d'alimentation** (source, régulateur, batterie) | `ALIMENTATION.md`, consignes `achats/inventaire.py` (`JUMPER_STATE`, `OFF`) + `achats/classeur.py`, `fritzing/` (chaîne d'alimentation dessinée), `README.md`, simulations d'alimentation, seuils firmware (veille d'urgence, délestage) | `achats --check`, `fritzing --check`, simulations |
| **Code d'un firmware** | version + `VERSION.md` (skill `bump-firmware-version`), `shared/` si mutualisable, `firmwares.manifest.json` si la topologie change, brochage carte si une broche bouge (ligne ci-dessus) | Firmware CI, tests natifs |
| **Contrat API / OTA / HMAC** (clés JSON, routes, signature) | firmware(s) + **n3_serveur** + `docs/` (garder l'alignement des deux dépôts) | tests natifs `shared/` |
| **Prix ou fournisseur** | `achats/prix.py` (et sa `DATE`), puis `python3 achats/build_achats.py` | — |
| **Toolchain / version PlatformIO / KiCad** | `CLAUDE.md`, `README.md`, workflows CI, `firmwares.manifest.json` | CI |

## Inspiration — bonnes pratiques externes (encouragé, avec citation)

Voir le skill [`external-inspiration`](.claude/skills/external-inspiration/SKILL.md).

Tu es **libre de t'inspirer d'excellentes pratiques** décrites dans des dépôts GitHub connus et
accessibles ou des bibliothèques éprouvées (ex. patterns arduino-esp32/ESP-IDF, libs Arduino
reconnues, projets OTA/HMAC de référence…). C'est une source d'inspiration précieuse pour la
qualité, la robustesse et la sécurité du code embarqué.

**Conditions obligatoires :**

1. **Citer la source** dès que tu t'inspires d'un projet ou reprends une approche/du code : nom du
   projet ou de la bibliothèque **+ lien** (et version/commit si pertinent). La citation va dans le
   **message de commit / la description de PR**, et — si l'emprunt est localisé — en **commentaire de
   code** au-dessus du passage concerné.
2. **Respecter les licences** : ne pas copier-coller du code sous licence incompatible ; adapter/réécrire,
   et mentionner licence + origine. En cas de doute sur la compatibilité, demander avant d'intégrer.
3. **Adapter, ne pas plaquer** : rester cohérent avec les conventions du dépôt (libs `shared/`,
   toolchain, style) plutôt que dupliquer un pattern externe tel quel.

## Cohérence inter-PR — anti-conflit de merge (OBLIGATOIRE)

> Le bump de version d'un firmware touche **toujours les mêmes lignes** (`FIRMWARE_VERSION` /
> `PGL_FIRMWARE_VERSION` dans `include/*config.h`, ou `VERSION.md`, + parfois `firmwares.manifest.json`).
> Deux PR ouvertes qui modifient **le même firmware** bumpent la même ligne → **conflit de merge garanti**.
> Cette règle l'évite en imposant une vérification croisée à **chaque publication ou mise à jour d'une PR**.

**À chaque fois que tu ouvres, mets à jour (push) ou réactualises une PR de ce dépôt :**

1. **Lister les autres PR ouvertes** du dépôt (`mcp__github__list_pull_requests`, state `open`) et
   repérer celles qui touchent les **sources de version** (voir `versionSource` de
   `firmwares.manifest.json`) — surtout si elles concernent **le même firmware** que ta PR :
   - `n3pp/include/n3pp_config.h`, `msp/include/msp_config.h`, `uploadphotosserver/include/config.h`,
     `poissonglouton/include/config.h`, `energie/include/energie_config.h`
     (`FIRMWARE_VERSION` / `PGL_FIRMWARE_VERSION`)
   - `ffp5cs/VERSION.md` et les `VERSION.md` des autres firmwares
   - `firmwares.manifest.json` (topologie / cibles OTA)
2. **Détecter les collisions** : même firmware bumpé vers le même numéro, même ligne de `VERSION.md`,
   ou même clé modifiée dans `firmwares.manifest.json`.
3. **Résoudre AVANT de (re)pousser** :
   - Rebaser la branche sur le dernier `master` (`git fetch origin master && git rebase origin/master`).
   - Prendre le **numéro de version suivant encore libre** pour ce firmware (pas celui d'une autre PR
     ouverte) et re-bumper via le skill [`bump-firmware-version`](.claude/skills/bump-firmware-version/SKILL.md).
   - Ajouter l'entrée `VERSION.md` en **nouvelle ligne d'historique** (ne pas écraser celle d'une autre PR).
4. **Ne fusionner qu'une PR versionnante par firmware à la fois** ; après un merge, rebaser/rebumper les autres.

> 💡 Bumper la version **le plus tard possible** dans la vie d'une PR (juste avant merge) réduit
> la fenêtre de conflit. Deux PR touchant des firmwares **différents** ne se marchent pas dessus.
