# n3-universal — étude de faisabilité (étape 0)

Projet : **une carte porteuse commune** aux trois systèmes (msp station météo,
n3pp serre/élevage, ffp5cs aquaponie), bi-module (site A1 WROOM DevKitC 38 broches /
site A2 ESP32-S3-DevKitC-1 — rev 0.2.3), 12/24 V, avec :
- rail capteurs commuté `+3V3_SW` (rev 0.2 : **LDO dédié U1 LD1117V33** derrière le
  P-FET Q7 IRF4905, **jumper bypass JP1 fermé par défaut** — ffp5cs, toujours alimenté,
  ne pilote pas le gate) et pont diviseur VBAT **permanent** (R38 + JP12 18k/100k — 22k jusqu'à la 0.2.1) ;
- bloc solaire TP4056 + 18650 en option de peuplement (msp/n3pp) ;
- RTC **DS3231** : VCC du module sur **`+3V3_SW`** (coupé en veille — PAS de rail
  permanent nécessaire) : le chip bascule nativement sur sa **pile bouton** et
  continue de compter (~3 µA, compensation température maintenue, CR2032 ≈ 8 ans) ;
  l'I2C est inaccessible sous VPF par conception (pas de fuite vers le rail éteint,
  pull-ups déjà sur `+3V3_SW`). Au réveil le firmware relit l'heure et resynchronise
  l'horloge interne (dérive deep sleep de l'ESP32 : minutes/jour → DS3231 ±2 ppm).
  Peuplement modules ZS-042 : **neutraliser le circuit de charge** (diode+200 Ω prévus
  LIR2032 — dessouder, monter une CR2032) et retirer la LED d'alim du module.
- slot **microSD unique** câblé aux deux sites : natif côté S3, et côté WROOM sur des
  nets inutilisés par msp/n3pp (CS=14/US3, CLK=23/AUX1, MOSI=25/AUX2, MISO=12 sans
  pull-up) — **msp et n3pp ont la SD sans rien sacrifier** ; seul ffp5cs-sur-WROOM
  arbitre par env de build (futur env `wroom-sd`, à créer au besoin : SD contre US_POTA+AUX), RTC **DS3231** et **3 INA226**
  sur I2C (INA alimentés par `+3V3_SW`) ;
- **rev 0.3 : plus de 230 V, plus de relais, plus d'étage transistor sur la carte.** Six borniers
  S / 5V / GND (J39-J44) commandent des **modules relais du commerce actifs à l'état haut** ; le
  profil 230 V s'alimente par un bloc 5 V externe (section « Rev 0.3 » ci-dessous,
  [`MODULES_RELAIS.md`](MODULES_RELAIS.md)). Jusqu'à la rev 0.2.3, le 230 V était sur la carte
  (PS1 Hi-Link + F1 + RV1 dans un coin isolé par des fentes) — → remplacé en rev 0.3. La carte
  `ffp5cs-wroom-prod-230v` reste gelée, comme les deux autres cartes dédiées.

> 🟢 **Rev 0.3.0 (2026-11-22) = version proposée à la commande** : carte **278 × 91 mm**, sans
> 230 V, sans relais, sans transistor de commande ; firmwares inchangés. Fichier :
> `exports/gerbers-n3-universal-v0.3.0.zip`. **Avant de payer** : essai sur table d'un module
> relais ([`MODULES_RELAIS.md`](MODULES_RELAIS.md) §8) et JLCDFM sur le nouveau zip
> ([`COMMANDE.md`](COMMANDE.md) §0). La 0.2.3 reste commandable (son zip est conservé) tant que la
> 0.3 n'est pas validée.
>
> 🟢 **Rev 0.2 (2026-10-07)** (→ remplacée par la 0.2.2 puis la 0.2.3) — régénérée de bout en bout (schéma,
> placement, routage, gerbers 2 oz) après la contre-vérification de la 0.1.2 (audit §13 :
> repères de sérigraphie décalés, J29/J30 sous le DevKit, Q7 NDP6020P introuvable). Ce qui
> change et pourquoi : tableau « 0.1.2 → 0.2 » ci-dessous ; contrôles : audit §14 ;
> dossier de fabrication : `exports/gerbers-n3-universal-v0.2.zip`.
>
> 📋 **Avant de commander** : lire **[`COMMANDE.md`](COMMANDE.md)** (options exactes du
> formulaire JLCPCB, devis du 2026-10-30, pourquoi pas de colis LCSC vers le Maroc, et procédure
> de devis PCB Maroc) et **[`AUDIT-2026-08-28.md`](AUDIT-2026-08-28.md)** (contre-vérification
> pré-commande : verdict, constats retenus, check-list rev 0.2). Fichiers d'assemblage
> éventuel : [`exports/pcba/`](exports/pcba/).
>
> 🟢 **Rev 0.2.3 (2026-10-31) = version à commander** (→ remplacée en rev 0.3, zip conservé) : site A1 en **ESP32 DevKitC 38 broches**,
> rangées droites d'A1 et A2 doublées 25,4 / 22,86 mm, carte reroutée (section « Rev 0.2.3 »
> ci-dessous). Fichier : `exports/gerbers-n3-universal-v0.2.3.zip` ; le zip 0.2.2 est périmé.
>
> 🔶 **Cuivre 1 oz depuis le 2026-10-30** (ex-2 oz, −58 $ sur 10 cartes) : les charges réelles
> (pompes, chauffage d'aquarium ≤ 300 W) sont loin de la limite des pistes contacts 2,5 mm en
> 1 oz (≈ 4,5 A à +10 °C). Règle d'usage : **≤ 1 kW résistif / 3 A moteur par canal**
> (`COMMANDE.md` §1 et §5). Empilage 1 oz porté par le `gbrjob` du zip. Résultats JLCDFM
> (v0.2.3) et lignes attendues dans `COMMANDE.md` §0.
>
> ⏸️ **Avant de commander (2026-11-18)** (→ arbitré le 2026-11-19, réalisé en rev 0.3 : sans
> l'étage à transistor non plus, voir `SIMPLIFICATION_PROPOSEE.md` §11) : une simplification est à l'étude —
> [`SIMPLIFICATION_PROPOSEE.md`](SIMPLIFICATION_PROPOSEE.md) : sortir de la carte l'alimentation
> 230 V et les relais (module relais du commerce piloté par l'étage à transistor conservé),
> carte ≈ 278 × 90 mm, plus aucun 230 V sur le PCB. **Proposition en attente d'arbitrage** : rien
> n'est modifié, la 0.2.3 reste la seule version commandable. Le header **J38** de la 0.2.3 permet
> déjà de piloter un module relais externe actif à l'état bas (collecteurs + GND + 5 V).
> Prompt de lancement du chantier : [`PROMPT_REV_0.3.md`](PROMPT_REV_0.3.md).
>
> 🧭 [`EVOLUTIONS_PROPOSEES.md`](EVOLUTIONS_PROPOSEES.md) : l'étude du sélecteur AUTO / ON,
> du retour d'état et de la connectique — **décisions actées le 2026-10-06 et appliquées
> en 0.2** (encadré en tête du document).
>
> ⛔ **Rev 0.2.2 (2026-10-17) — NE PAS COMMANDER la 0.2** : la simulation SPICE
> ([`simulation/SIMULATION.md`](simulation/SIMULATION.md)) a montré que **Q7 (IRF4905, rail
> capteurs) était câblé à l'envers** (drain sur +5V, source sur LDO_IN : la diode interne
> alimente le LDO en permanence, le rail ne se coupe jamais sur les profils msp/n3pp).
> Corrigé dans `generate.py` (source = +5V, drain = LDO_IN), schéma + BOM régénérés, garde
> `tools/check_fet_orientation.py`, champs `Sim.*` (schéma simulable dans KiCad). **Le PCB
> routé n'est pas encore à jour** : voir « Rev 0.2.1 » ci-dessous.

## Rev 0.3 — sans 230 V, sans relais, sans étage transistor (2026-11-22) : carte reroutée

Arbitrages du 2026-11-19 ([`SIMPLIFICATION_PROPOSEE.md`](SIMPLIFICATION_PROPOSEE.md) §11) :
l'alimentation 230 V, les six relais et leur étage de commande quittent la carte. **Firmwares
inchangés** : même GPIO, même sens (broche haute = relais collé) ; `pinmap_universel_propose.json`
n'est pas modifié. Mode d'emploi, câblage par profil et essai sur table :
[`MODULES_RELAIS.md`](MODULES_RELAIS.md).

| Changement | Pourquoi | Conséquence d'usage |
|---|---|---|
| **Bloc 230 V retiré** : PS1, F1, RV1, J27, H5, pistes secteur, 19 fentes, règles `Mains`, zone d'exclusion du plan GND, vis nylon | plus aucun 230 V sur le circuit imprimé | ffp5cs 230 V s'alimente par un **bloc 5 V ≥ 2 A** sur J2 ou J1 ; le 230 V ne touche que les modules relais |
| **Relais K1-K6 et borniers de charge J3-J6, J23, J24 retirés** ; header J38 retiré | relais du commerce, remplaçables, hors carte | modules **actifs à l'état haut** (type KY-019) |
| **Étage transistor retiré** (Q1-Q6, diodes D1-D4/D6/D7, LED1-4/6/7 et leurs résistances) | le module porte déjà transistor, diode et LED | commande directe : GPIO → **Rs 470 Ω** (R1-R4, R28, R31) → borne S ; rappel **10 kΩ** (R5-R8, R29, R32) |
| **Six borniers 3 points 5,08 mm J39-J44 : S / 5V / GND**, un par canal, en bord haut | trois fils par module, sans répartiteur | sérigraphie « S 5V GND » au-dessus de chaque bornier |
| **JP5-JP10 reliés directement** : broche 1 = +3V3 (ON), 2 = ligne, 3 = GND (OFF) | plus de résistance de forçage à prévoir : Rs limite le courant | sans cavalier = AUTO ; **JP7 (chauffage) et JP10 (GPIO45 du S3) sans position ON** |
| **D5 = 1N5822 sur toutes les cartes** + **JP22** (2 broches, « USB SEUL ») en parallèle | l'USB du DevKit et la source de la carte peuvent coexister | **source à 5,2 V, JP22 ôté** ; n3pp sur chargeur 5,0 V : JP22 posé, jamais d'USB en même temps |
| **C14 220 µF sur VIN_5V** (derrière D5) | tient le DevKit pendant le creux de fermeture de Q7 (SIMULATION §13.4) | posé sur toutes les cartes |
| Contour **278 × 91 mm** (135 mm en 0.2.3), 6 trous M3 (H1-H4, H6, H7), J21/J22 déplacés en haut à droite | la bande haute ne porte plus que les borniers de commande | coffret plus petit ; plus de vis nylon imposée |

Écarts par rapport au cahier des charges du chantier (`PROMPT_REV_0.3.md`), tous arbitrés ou
signalés : hauteur 91 mm au lieu de 85-90 (sérigraphie des borniers) ; six borniers 3 points au
lieu d'un bornier 8 points (choix B du 2026-11-19) ; JP10 sans ON ; C14 ajouté ; H5 supprimé et
H2 déplacé au coin haut droit ; C2 = 100 µF proposé sur msp (à confirmer → validé le 07/12/2026 : **PRÉCIS 100 µF** sur msp1, voir « Tolérances » ci-dessous).

**Routage 0.3** : parti du **cuivre validé de la 0.2.3** (`route_universal.py --seed`) : 2 368
éléments repris, 362 retirés avec les nets disparus, 22 hors du nouveau contour, 62 en conflit
avec les nouveaux composants ; le reste routé par freerouting 2.1.0 (0 net non routé) ; 86 bouts
morts retirés, 14 vias de couture. Bilan : 2 244 segments, 151 vias, 12,7 m de piste.

| Contrôle (KiCad 10.0.8 Linux, 2026-11-22) | Rev 0.3.0 |
|---|---|
| Générateur idempotent | schéma, `BOM.csv`, `n3u_sim.lib` identiques après régénération ✅ |
| ERC | 0 erreur |
| DRC + parité schéma | **0 erreur, 0 non connecté, 0 écart de parité** ; 26 avertissements de sérigraphie (23 recouvrements de textes, 3 contours d'A2 et J2 qui dépassent le bord, comme en 0.2.3) |
| Gardes | `check_fet_orientation` ✅ ; `check_pinmap_vs_firmware` ✅ (six canaux Rs / rappel / bornier / cavalier, D5, JP22, C14 encodés) ; `check_silk_refs` ✅ ; `check_pcb_clearance` ✅ ; `annotate_pcb_roles --check` ✅ ; `sync_pcb_sim_fields --check` ✅ ; `check_jlcpcb_caps` ✅ ; `tidy_silkscreen` : 0 déplacement ; `achats --check` ✅ ; `fritzing --check` ✅ |
| Banc SPICE sur la netlist KiCad | rail capteurs 0 V / 3,30 V ✅ |
| Simulations | sim1 à sim7 relancées (SIMULATION §13) ; assertions de la CI ✅ |
| `exports/` | **gerbers v0.3.0** (`export_fab.py --rev 0.3.0`, DRC bloquant passé), `schema.pdf`, SVG, vue 3D, BOM/CPL régénérés ; **zip 0.2.3 conservé** |

Non fait par le dépôt, à faire avant de payer : JLCDFM sur le zip 0.3.0, essai sur table d'un
module relais, devis PCB Maroc (`COMMANDE.md` §0 et §4).

### Tolérances des résistances et condensateurs, bagues de couleur (2026-12-09)

Pour acheter ou poser une résistance ou un condensateur sans hésiter, chacune des **59 lignes R / C**
de `BOM.csv` dit d'un coup d'œil si la valeur est imposée ou si une plage convient. **Aucune valeur,
empreinte, quantité, référence LCSC, aucun schéma ni PCB ne change** ; `bom-jlcpcb.csv` et
`exports/pcba/` sont identiques octet pour octet.

- **PRÉCIS** : la valeur (ou le rapport entre deux résistances) est imposée par le firmware, la
  sécurité ou le comportement mesuré. **TOLÉRANT a–b** : n'importe quelle valeur de la plage convient
  (tension minimale et taille ajoutées en condition). Les plages sont **[estimé]es** sauf mention.
- La classe et la plage sont **en tête de la description** (`PRÉCIS 18k ±1 % | Bas du pont VBAT…`),
  la colonne `Tolérance / plage` (dernière de `BOM.csv`) donne le détail et les notes, la colonne
  `Bagues` les 4 bagues (5 %) des résistances. Une pièce qui diffère selon le profil porte les deux
  variantes (C2 : **PRÉCIS 100 µF sur msp1**, ne pas augmenter [simulé] — la sérigraphie dit
  « 470u/16V » —, **TOLÉRANT 220–680 µF** sur ffp5cs ; R39 / R58 : hors circuit selon la position
  de JP12, donc TOLÉRANT sur le profil où elles ne servent pas).
- **Valeur imposée** (à ne pas confondre) : R14-R16 / R17-R19 (pont d'écho 1k + **2k, pas 2,2k** :
  rapport entre 1,2 et 2,0), R27 et R43-R46 (**10k**, seuils du firmware [à vérifier]), R38 et R58
  (**100k**, 1 % conseillé), R39 (**18k ±1 %**, jamais plus), C2 sur msp1. Le sens de pose d'un
  condensateur polarisé reste imposé : ce n'est pas une plage.
- **Source unique** : `generator/tolerances.py` (classe, plage, condition, tag, note, variantes par
  profil) ; elle alimente `BOM.csv`, l'Excel d'achats (colonnes `Classe` rouge pâle / verte pâle **et**
  texte, `Plage`, `Bagues`, par profil), `exports/guide-soudure/<profil>/etapes.json` et `etapes.csv`
  (`classe`, `plage`, `bagues`), `COMPOSANTS_FFP5CS.csv` (lignes « Tolérance R/C ») et
  `achats/tolerances_par_profil.csv` (photographie versionnée).
- **Bagues de couleur** : [`COULEURS_RESISTANCES.md`](COULEURS_RESISTANCES.md) (tableau de lecture, mode
  d'emploi, bagues 4 et 5 pour chaque valeur de la carte, valeurs de remplacement de la série E12),
  planche A4 imprimable `exports/couleurs-resistances.svg` (vraies couleurs **et** noms en toutes
  lettres), feuille « Code couleurs » de l'Excel. Les bagues sont calculées par
  `tools/couleurs_resistances.py`, jamais saisies. Mesurer au multimètre avant de souder.
- **Gardes (CI matérielle)** : `tools/check_tolerances.py` (59 lignes préfixées, valeurs posées dans leur
  plage, chiffres des notes refaits) ; `tools/couleurs_resistances.py --check` (décodage des bagues,
  colonne `Bagues`, documents à jour) ; `achats/build_achats.py --check` (compare aussi
  `tolerances_par_profil.csv`) ; `tools/guide_soudure_visuels.py --check`.

## Rev 0.2.3 — site A1 en DevKitC 38 broches (2026-10-31) : carte reroutée

Les modules WROOM disponibles sont des **ESP32 DevKitC 38 broches** (rangées mesurées à **25,4 mm**
d'axe en axe), plus un clone S3 DevKitC-1 double USB-C. Le site A1 de la 0.2.2 (DevKit V1
30 broches) ne les acceptait pas. Firmwares inchangés : chaque fonction garde son GPIO, seules les
positions physiques des pastilles changent (garde `check_pinmap_vs_firmware` étendue).

| Changement | Pourquoi | Conséquence d'usage |
|---|---|---|
| **A1 = empreinte `ESP32_DevKitC_38pin`** (2 × 19, pas 2,54) : rangée gauche x 100, **rangée droite doublée** à 25,4 mm (principale) **et** 22,86 mm (secours), pontées pastille à pastille | 25,4 mm mesuré sur les modules ; 22,86 mm = autre largeur courante des clones 38 broches | barrettes femelles 1×19 : la gauche, et la droite dans la rangée qui correspond au module (25,4 par défaut) ; **ne jamais garnir les deux rangées droites** |
| **A2 (S3 DevKitC-1, 2 × 22)** : rangée droite aussi doublée 25,4 / 22,86 | les clones S3 existent dans les deux largeurs | idem : une seule rangée droite garnie |
| Brochage A1 (DevKitC) : GPIO 6-11 (flash) et GPIO0 **non câblés** ; EN, 3V3, 5V, GND aux positions DevKitC | broches flash interdites ; GPIO0 = boot | garde : `WROOM_FORBIDDEN`, `WROOM_POWER`, rangées doublées sur le même net (`DUP_MISMATCH`) |
| A1 replacé (100 ; 108,46), A2 (257 ; 129,2), zone interdite d'antenne A1 recalculée | dégagement d'enfichage et d'antenne | `check_pcb_clearance` (couloirs d'enfichage) ✅ |
| Notes de profil au dos raccourcies (≤ 21 caractères) et recentrées entre les rangées d'A1 | la rangée de secours à 22,86 mm passe sous les anciennes notes | lecture inchangée (« JP1 + JP13-15 fermes »…) |

**Routage 0.2.3** : reroutage complet à blanc (freerouting 2.5.0, ponts des rangées doublées posés
avant routage) : **0 net non routé** dès la passe 11 ; secteur, vias de couture et thermals régénérés
par `route_universal.py`. 7 étranglements de freerouting (0,20-0,24 mm) relevés à 0,25 mm et un
tronçon VBAT_DIV rerouté sous JP12 (écart au pad 3). Bilan : 2 603 segments, 146 vias, 14,1 m de
piste (0.2.2 : 121 vias, 14,2 m). `tidy_silkscreen` : exception explicite `KEEP_ON_VIAS` (l'étiquette
« 3V3 » de TP4 reste sur deux vias EN tentés, sinon elle prenait la place du repère TP4).

| Contrôle (KiCad 10.0.8 Linux, 2026-10-31) | Rev 0.2.3 |
|---|---|
| ERC | 0 erreur |
| DRC + parité schéma | **0 erreur, 0 non connecté, 0 écart de parité**, 64 avertissements de sérigraphie (62 en 0.2.2 : textes contre des vias tentés) |
| `check_mains_gap` / plan GND ↔ secteur | 0 écart < 3 mm ; plans à 6,50 mm |
| Gardes | `check_fet_orientation` ✅ ; `check_pinmap_vs_firmware` ✅ (tables DevKitC 38, GPIO flash, rangées doublées) ; `check_silk_refs` ✅ ; `check_pcb_clearance` ✅ ; `annotate_pcb_roles --check` ✅ ; `sync_pcb_sim_fields --check` ✅ ; `check_jlcpcb_caps` ✅ ; `tidy_silkscreen` : 0 déplacement ; générateur idempotent ✅ ; `achats --check` ✅ ; `fritzing --check` ✅ |
| Banc SPICE sur la netlist KiCad | rail capteurs 0 V / 3,30 V ✅ |
| `exports/` | **gerbers v0.2.3** (`export_fab.py --rev 0.2.3`, DRC bloquant passé), PDF/SVG, BOM/CPL ; zip 0.2.2 retiré |
| Contre-vérification du 2026-11-18 (KiCad 10.0.8, DRC relancé sur le PCB commité, sans la bibliothèque d'empreintes) | **0 erreur, 0 non connecté, 0 écart de parité** ; 63 avertissements de sérigraphie et 1 « piste à extrémité libre » : un tronçon `EN` de 3,5 mm sur F.Cu, de la pastille 2 d'A1 (100 ; 111) vers (96,5 ; 111), reste du routage — sans conséquence électrique, à retirer au prochain reroutage. `exports/pcb-3d-dessus.png` régénéré (il datait de la rev 0.2). |

## Rev 0.2.2 — décisions d'alimentation (2026-10-17) : carte reroutée

Après [`ALIMENTATION.md`](ALIMENTATION.md) (sobriété et robustesse des quatre profils, une seule
commande JLCPCB), quatre changements sur la 0.2.1, carte **régénérée et reroutée** par la chaîne
habituelle (`generate.py --regen-pcb` → `route_universal.py` / freerouting 2.1 → tidy →
contrôles → `export_fab.py`) puis revalidée (tableau de contrôles ci-dessous) :

| Changement | Pourquoi | Conséquence d'usage |
|---|---|---|
| **Servos sur `LDO_IN`** (J15/J16 pin 2, C2) : le 5 V **commuté par Q7** | deux SG90 sans signal tirent ~10 mA pendant le deep sleep (1,2 Wh/j sur msp1) ; Q7 (20 mΩ) encaisse un SG90 bloqué sans effet sur +3V3_SW (SPICE) | JP1 ôté (msp/n3pp) : servos coupés avec les capteurs, position reprise au réveil ; JP1 fermé (ffp5cs) : permanents. Gros servo ou câblage en étoile : +5V du servo directement sur la source, J15/J16 pin 2 vide |
| **D5 = pont de fil** (valeur `FIL`, empreinte DO-201 conservée) | +0,35 V de marge pour l'AMS1117 du DevKit (chaîne 5 V → DevKit) | ⚠️ **ne JAMAIS brancher l'USB du DevKit carte sous tension** (plus d'anti-retour) : flasher hors tension, ou OTA. Une 1N5822 se repose si ce besoin revient |
| **R39 = 18k** (pont VBAT profil 12 V, JP12 en 1-2) | 14,5 V mesurés en sortie du PWM (absorption AGM) tombaient en zone comprimée de l'ADC avec 22k | 14,7 V → 2,24 V, pleine échelle 20,3 V ; aucun firmware ne lit ADC_VBAT sur ce profil aujourd'hui (INA226) — ratio 118/18 le jour venu |
| **LED5 non posée** sur msp/n3pp (étoilée en BOM) | 3 mA permanents = 0,4 Wh/j | posée sur ffp5cs |

Une première 0.2.2 avec un second P-FET (Q13) et son cavalier pour les servos a été abandonnée :
placés dans le seul couloir de pistes du bas de carte, ils laissaient 7 nets non routés.

**Routage 0.2.2** : un reroutage à blanc (carte vide) laissait encore 2 nets non routés (ADC_D, EN
vers le site A1) ; la carte a donc été reroutée **en partant du cuivre validé de la 0.2.1 comme
amorce** (pads re-nettés, pistes obsolètes retirées, secteur/ponts/vias de couture régénérés par
`route_universal.py`) : 0 net non routé, score freerouting 965,9 (meilleur des trois passes).

| Contrôle (KiCad 10.0.7 Linux, 2026-10-17) | Rev 0.2.2 |
|---|---|
| ERC | 0 erreur |
| DRC + parité schéma | **0 erreur, 0 non connecté, 0 écart de parité**, 62 avertissements de sérigraphie (identiques à la 0.2) |
| `check_mains_gap` / plan GND ↔ secteur | 0 écart < 3 mm ; plans à 6,50 mm |
| Gardes | `check_fet_orientation` ✅ ; `check_pinmap_vs_firmware` ✅ (J15/J16/C2 sur LDO_IN encodés) ; `check_silk_refs` ✅ ; `check_pcb_clearance` ✅ ; `annotate_pcb_roles --check` ✅ ; `sync_pcb_sim_fields --check` ✅ ; `check_jlcpcb_caps` ✅ (avertissement libellés 0,8 mm) ; `tidy_silkscreen` : 0 déplacement |
| Banc SPICE sur la netlist KiCad | rail capteurs 0 V / 3,30 V ✅ ; servo à travers Q7 : +3V3_SW 3,30 V jusqu'à 2,5 A |
| `exports/` | **gerbers v0.2.2** (`export_fab.py --rev 0.2.2`, DRC bloquant passé), PDF/SVG, BOM/CPL ; zips 0.2 et 0.2.1 retirés |

## Rev 0.2.1 — correctif Q7 (2026-10-17)

| | État |
|---|---|
| `generator/generate.py` | Q7 `nets={"1": "GATE_G", "2": "LDO_IN", "3": "+5V"}` ; `REV = "0.2.1"` ; champs `Sim.*` (`sim_fields()`), `kicad/n3u_sim.lib` généré depuis `simulation/models.lib` |
| `kicad/n3-universal.kicad_sch`, `BOM.csv` | régénérés (seul changement électrique : étiquettes des broches 2/3 de Q7) ; ERC KiCad 8.0.9 : 0 erreur |
| `kicad/n3-universal.kicad_pcb` | **retouché localement** (édition du fichier, pas de reroutage global) : pads 2 → LDO_IN, 3 → +5V ; 5 pistes supprimées, 14 ajoutées autour de Q7 (voir ci-dessous) ; Description de Q7 ; texte « v0.2.1 » au dos ; zones remplies (pcbnew 10.0.7) ; champs `Sim.*` propagés aux 98 empreintes simulables (`tools/sync_pcb_sim_fields.py`). **DRC KiCad 10.0.7 : 0 erreur, 0 non connecté, 0 écart de parité**, 62 avertissements de sérigraphie (identiques à la 0.2) ; écart secteur 3 mm : 0 ; plans ≥ 6,50 mm |
| Gardes | `tools/check_fet_orientation.py` ✅ (échoue sur le schéma 0.2) ; `check_pinmap_vs_firmware.py` ✅ (topologie Q7 mise à jour) ; `check_silk_refs.py` ✅ ; `check_pcb_clearance.py` ✅ ; `annotate_pcb_roles.py --check` ✅ ; `sync_pcb_sim_fields.py --check` ✅ ; `check_jlcpcb_caps.py` ✅ (2 oz : piste 0,4 / via 0,35-0,7 / anneau 0,25 / trou-trou 0,65 / fentes 1 mm / cuivre 0,07 mm dans le job) ; `tidy_silkscreen.py --dry-run` : 0 déplacement ; `simulation/bench_kicad_netlist.py` ✅ ; gerbers v0.2 vs v0.2.1 comparés au pixel (gerbv) : différences confinées au coin Q7 et au texte de version |
| CI | `.github/workflows/hardware-ci.yml` : gardes Python + simulations à chaque push touchant `hardware/`, puis job KiCad 10 (ERC, DRC + parité, Sim.*, JLCPCB, export) |
| `exports/` | gerbers **v0.2.1** (`export_fab.py --rev 0.2.1`, DRC bloquant passé), PDF/SVG, BOM/CPL régénérés |

**Retouche PCB appliquée** (autour de Q7 (196 ; 122), à relire dans pcbnew) :

- `+5V` : JP1-1 (208 ; 120) → (203.08 ; 120) → **pad 3** en F.Cu (1,2 mm) ; en B.Cu, pad 3 →
  (201.08 ; 121.08) → (198.54 ; 118.54) rejoint l'ancienne piste vers R35-1 (196 ; 116).
- `LDO_IN` : depuis la piste existante (205.81 ; 122) [vers JP1-2], contournement **sous** le pad 3 en
  F.Cu 0,8 mm : (205.81 ; 122.9) → (205.01 ; 123.7) → (199.6 ; 123.7) → (198.54 ; 122.64) → **pad 2**.
- `ADC_E` (signal 0,4 mm, F.Cu) : décalée de y = 123.81 à y = 124.6 entre x = 196.5 et 206.8 pour
  laisser passer LDO_IN (écart 0,3 mm de part et d'autre ; JP1-3 et ADC_VBAT inchangés à 0,22 / 1,3 mm).
- Supprimées : `+5V` F.Cu (208 ; 120) → (200.54 ; 120) → ex-pad 2, `+5V` B.Cu ex-pad 2 → (198.54 ; 118.54),
  `LDO_IN` F.Cu ex-pad 3 → (205.81 ; 122), `ADC_E` F.Cu (194.09 ; 123.81) → (209.33 ; 123.81).

**Contrôles passés sur cet état** (KiCad 10.0.7 Linux, 2026-10-17) : zones remplies, DRC avec
parité schéma 0 / 0 / 0, `check_mains_gap` 0 écart, plans à 6,50 mm, gardes ci-dessus, gerbers
v0.2.1 exportés par `export_fab.py` (DRC bloquant inclus). Avant de commander : relire le coin Q7
dans pcbnew (vue 3D), puis [`COMMANDE.md`](COMMANDE.md). Les champs `Sim.*` doivent suivre le
schéma : après toute régénération, `python3 tools/sync_pcb_sim_fields.py` (Python de KiCad),
sinon le DRC de parité signale 98 champs manquants.

**Règles d'alimentation issues de la simulation** (décisions du 2026-10-17, carte inchangée) — analyse
complète des quatre profils (fuites en sommeil, budgets, robustesse, conséquences pour la commande
unique) dans **[`ALIMENTATION.md`](ALIMENTATION.md)** :

1. **Source 5 V ferme, pas de chargeur USB.** La chaîne Q12 (IRF4905, non logic-level) + D5 +
   AMS1117 du DevKit ne laisse que ~0,2 V de marge avec D5 en 1N5822 (le pont de fil de la
   0.2.2 en rend 0,35) : il faut **≥ 5,0 V en charge** sur J1/J2
   (Hi-Link 20M05, ou buck réglé **5,1–5,2 V**, câble court). Un bloc à 4,75 V sous charge
   provoque des redémarrages pendant le Wi-Fi. Candidat rev 0.3 si besoin : canal P logic-level
   pour Q12/Q7. Depuis la 0.2.2, D5 est un pont de fil (tableau ci-dessus) : la protection USB
   n'existe plus, d'où la règle « jamais d'USB carte sous tension »
   ([`ALIMENTATION.md`](ALIMENTATION.md) §10).
2. **Servos : SG90 pour commencer** (~0,65 A bloqué ; MG90S ~1 A ; MG996R ~2,5 A). Sur le rail
   de la carte avec une source ferme : SG90 OK (3V3 DevKit ≥ 3,14 V), deux SG90 simultanés
   limite (3,02 V) → **décaler les démarrages de ~100 ms** dans le firmware. Mieux : **câble en
   Y depuis le bloc** vers les servos (J15/J16 = signal + masse seulement) → 3,29 V, car le
   courant du servo ne traverse plus le câble commun, Q12 ni le rail. **MG996R jamais sur le
   jack 5 V/2,5 A.** Rev 0.3 : bornier `+5V_SERVO` raccordé avant Q12.
3. **Pont VBAT 100k/22k** (profil 12 V) : 14,4–14,7 V (absorption AGM) tombe dans la zone
   comprimée de l'ADC (> 2,45 V) — précision 1–2 % avec `esp_adc_cal`. Option sans changement
   de PCB : R39 = **18k** (14,7 V → 2,24 V en zone linéaire, pleine échelle 20,3 V) **avec le
   ratio ajusté dans le firmware ffp5cs** — à décider avec le délestage. → **Décidé en 0.2.2 : R39 = 18k.**

## Rev 0.2 — ce qui change par rapport à la 0.1.2 (2026-10-07)

Périmètre : **GPIO et firmwares strictement inchangés** (la garde
`tools/check_pinmap_vs_firmware.py` passe sans modification des trois `PINMAP_UNIVERSAL`),
zone 230 V conservée (relais, Hi-Link, fentes), tout en **traversant** (un seul pad CMS
optionnel : la variante SOD-123 de D11). Objectif : une carte qui se monte sans piège et
se répare avec ce qu'on trouve au Maroc / en Afrique (tournevis plat, résistances 1/4 W,
borniers KF301, TO-220 courants).

| Sujet | 0.1.2 | 0.2 | Pourquoi |
|---|---|---|---|
| Rail capteurs `+3V3_SW` | NDP6020P (logic-level, épuisé) commuté par le 3V3 du module | **Q7 IRF4905** (VGS = −5 V) + **U1 LD1117V33** (LDO TO-220, 800 mA) ; `JP1` = bypass | pièce courante, rail capteurs indépendant de l'AMS1117 du DevKit (DS18B20 + INA226 + RTC + SD) |
| Coupure du pont VBAT (Q9/Q10, BS250) | GPIO `ADC_VBAT_EN` | **supprimée** : pont permanent R38 100k + `JP12` (1-2 = 18k bus 12 V depuis la 0.2.2, 22k avant, 2-3 = 100k 1S) + R49/C13 + clamp **D11** | 60 µA en permanence < consommation de veille du module ; 4 pièces de moins |
| Entrée 5 V (J1/J2) | diode D5 seule | **Q12 IRF4905 anti-inversion** (chute ≈ 0,05 V) + **D12 TVS 1.5KE6.8A** | inversion de polarité et surtensions de blocs secteur bas de gamme |
| TVS 12 V D8 | P6KE18A | **1.5KE18A** (1500 W) | bus solaire 12 V exposé |
| Forçage manuel des relais | — | **JP5-JP10** (1×03 : 1 = +3V3 via R61-R66, 2 = base du transistor, 3 = GND) : **sans cavalier = AUTO**, 1-2 = ON forcé, 2-3 = OFF forcé ; **JP7 (chauffage) sans broche ON** | dépannage sur site sans PC ; chauffage jamais forcé |
| Retour d'état commandes | — (PCF8574 DNP envisagé) | **J38 « CMD SENSE »** 1×08 : REL1-6_SW (0/5 V) + 5V + GND | lisible au multimètre, extensible, rien à poser |
| Connectique signal | JST-XH (HC-SR04, DHT) + borniers 5,08 | **borniers à vis 5,08 partout** (bornier-4 pour les HC-SR04, ordre `5V TRIG ECHO GND`) | un seul type, approvisionnement local, fils 0,2-2,5 mm² |
| Repères de sérigraphie | décalés d'une rangée (K1-K3) | chaque repère **dans le corps de son composant**, garde `tools/check_silk_refs.py` en CI | montage par des élèves, pas d'erreur de canal |
| J29/J30 | sous le DevKit V1 | rangée basse, couloirs USB des modules libres (`check_pcb_clearance.py`, `offset`) | — |
| Transistors TO-92 | pas 1,27 (perçage 0,75) | **pas 2,54 en ligne**, perçage 1,0, brochage `C B E` sérigraphié | soudure facile, BC337/2N2222/S8050 |
| Fusible F1 | clips 5×20 seuls | **empreinte universelle** : clips (pas 22,5-22,6) **ou** porte-fusible à capot BLX-A (pas 22,0) sur fentes 3 mm | capot = pas de 230 V accessible |
| Isolement 230 V | plan GND à 6,5 mm, clearance 3 mm | idem + **règle `mains_creepage` 6,4 mm** (DRU, moteur creepage KiCad 10) + mini-fentes COM allongées à y83 | ligne de fuite mesurée, plus estimée |
| Fabrication | 2 oz à cocher à la main | 2 oz **porté par l'empilage** (`gbrjob`) ; HAL sans plomb (→ **1 oz** depuis le 2026-10-30) | le fabricant lit l'épaisseur dans le job |
| Mécanique | 5 trous M3, 278 × 120 | **7 trous M3** (H1/H5 nylon), **278 × 135 mm**, points de test TP1-TP4 (3V3, 3V3_SW, 5V, GND) | montage sur plaque, mesure au multimètre |
| Carte D11 | BAT85 DO-35 | **empreinte double** DO-35 **ou** SOD-123 (BAT43W C19167) | BAT85 traversant épuisé chez LCSC |

### Cavaliers et profils (livraison : tout en position par défaut ; les cavaliers de forçage se rangent dans le sachet — rev 0.3 : plus de header J38)

| Cavalier | Fonction | Défaut | Autre position |
|---|---|---|---|
| JP1 | bypass du gate rail capteurs (header 1×03, broche 3 = parking) | **1-2 fermé** (ffp5cs : rail permanent) | parqué en 2-3 : rail coupé par GPIO (msp/n3pp) |
| JP2 / JP3 / JP4 | SD CS / CLK / MOSI | **1-2 = S3** | 2-3 = WROOM (env `wroom-sd`) |
| JP11 | SD MISO | **1-2 = S3** | 2-3 = WROOM |
| JP5…JP10 | forçage des modules relais K1…K6 (rev 0.3 : direct, 1 = +3V3, 3 = GND) | **sans cavalier = AUTO** (GPIO) | 1-2 = ON forcé ; 2-3 = OFF forcé (**JP7 et JP10 : OFF seulement**) |
| JP22 | court-circuite la diode D5 (rev 0.3), repère « USB SEUL » | **ôté** : source à 5,2 V, USB du DevKit permis en même temps | posé : USB seul (établi), ou source à 5,0 V (n3pp) — alors jamais USB et source ensemble |
| JP12 | diviseur VBAT | **1-2 = 18k** (bus 12 V, rev 0.2.2) | 2-3 = 100k (1S Li-ion) |
| JP13 / JP14 / JP15 | diviseurs ECHO HC-SR04 (5 V → 3,3 V) | **fermé** (HC-SR04 5 V) | ôté : capteur 3,3 V / sortie open-collector |
| JP16…JP19 | bas de pont 10k des entrées ADC A…D (R43…R46 vers GND) | **ôté** : capteur à sortie en tension ≤ 3,3 V (sonde sol n3pp) | fermé : capteur résistif entre 3V3 et SIG (LDR du tracker msp) |
| JP20 | bas de pont 10k de ADC_E (R27 vers GND) | **ôté** : module à sortie AO ≤ 3,3 V (msp HumiditeSol) | fermé : LDR (n3pp, ffp5cs) |

⚠️ JP16…JP20 **ne divisent pas une tension** : fermés, ils ajoutent seulement 10k entre l'entrée
et la masse. Un signal 0-5 V arriverait presque intact sur le GPIO (seule la 1k série
s'interpose, max absolu ESP32 3,6 V) : ces entrées n'acceptent que des capteurs alimentés en
3,3 V. (Correction du 2026-11-18 : ce tableau annonçait à tort « fermé : signal 0-5 V » ; la
sérigraphie et la BOM étaient justes.)
| JP21 | pull-up DHT externe | **ôté** | fermé : DHT sur bornier J30 sans pull-up |

Profils d'alimentation (par peuplement) : (a) 5 V jack/bornier via Q12 ;
(b) 1S solaire : boost externe sur J1/J2 ; (c) bus 12 V : J26 → Q11/D8/D9 → buck externe
J36/J37 → J1 ; (d) installation 230 V : **bloc 5 V externe** sur J2/J1, comme (a) (rev 0.3 ;
jusqu'à la 0.2.3 : PS1 Hi-Link + F1 + RV1 sur la carte).

## Réalisation (rev 0.2 — KiCad 10, chaîne régénérée)

```
generator/generate.py        Source de vérité : composants, nets, placement, schéma, BOM,
                             empreintes locales, règles (.kicad_dru), fp-lib-table, libellés
                             (SCH_TEXTS / PCB_TEXTS), approvisionnement (SOURCING).
                             --regen-pcb réécrit le PCB (non routé)
generator/route_universal.py Routage (rev 0.3) : --seed reprend le cuivre d'une carte validée
                             (conflits retirés d'après le DRC), freerouting 2.1 pour le reste,
                             ponts A/A' du DevKit, zones GND, vias de couture, bouts morts retirés.
                             Plus de secteur : check_mains_* n'existent plus
generator/tidy_silkscreen.py Écarte libellés puis repères des pads, fentes, contours ET des
                             courtyards des autres composants
generator/export_fab.py      DRC bloquant (parité schéma comprise) puis gerbers 7 couches +
                             perçages + gbrjob (empilage 1 oz) + PDF/SVG
generator/export_assembly_preview.py  BOM/CPL JLCPCB + NextPCB (prévisualisation PCBA)
generator/finalize_board.py  ⛔ obsolète (retouches 0.1 → 0.1.2), conservé pour l'historique
tools/check_pinmap_vs_firmware.py  Garde anti-dérive : 3 firmwares x 2 sites + topologies
tools/check_pcb_clearance.py       Corps 3D (courtyards) + couloirs d'insertion (USB, borniers)
tools/check_silk_refs.py           Chaque repère/valeur dans le corps de SON composant
tools/check_fet_orientation.py     Rev 0.2.1 : orientation D/S de chaque P-MOSFET selon son rôle
                                   (switch : source amont ; reverse : drain amont) — générateur ET .kicad_sch
tools/annotate_pcb_roles.py        Rôle par firmware dans le champ Description des empreintes
tools/sync_pcb_sim_fields.py       Rev 0.2.1 : champs Sim.* du schéma recopiés sur les empreintes (parité DRC)
                                   — Python de KiCad ; --check en CI
tools/check_jlcpcb_caps.py         Rev 0.2.1 : minima JLCPCB 1 oz (pistes, vias, anneaux, trou à trou, fentes,
                                   sérigraphie, épaisseur de cuivre du .gbrjob) — Python de KiCad
simulation/                        Banc SPICE ngspice (models.lib, sim1-7, bench_kicad_netlist.py,
                                   SIMULATION.md) ; kicad/n3u_sim.lib généré pour le simulateur KiCad
kicad/n3-universal.*         Projet KiCad 10 (.kicad_dru vide depuis la rev 0.3 : plus de règles
                             secteur ; fp-lib-table : lib locale n3u)
```

Chaîne complète (Linux : `python3` + Python de KiCad `/usr/bin/python3.12` ; Windows :
`"C:\Program Files\KiCad\10.0\bin\python.exe"`), `freerouting-2.1.0.jar` requis :

```
cd generator
python3 generate.py --regen-pcb                  # schéma + BOM + PCB non routé + .kicad_dru
<python KiCad> route_universal.py --jar ~/freerouting.jar --seed <carte validée>.kicad_pcb   # routage + zones + DRC
<python KiCad> tidy_silkscreen.py                # libellés / repères hors pads, fentes, corps voisins
python3 ../tools/check_pinmap_vs_firmware.py ; python3 ../tools/check_pcb_clearance.py
python3 ../tools/check_silk_refs.py ; python3 ../tools/annotate_pcb_roles.py --check
python3 ../tools/check_fet_orientation.py       # rev 0.2.1 : orientation des P-MOSFET
<python KiCad> ../tools/sync_pcb_sim_fields.py   # rev 0.2.1 : champs Sim.* sur les empreintes (parité)
python3 export_fab.py --rev 0.3.0                # DRC (0 erreur exigée) puis gerbers v0.3.0
python3 export_assembly_preview.py
```

État rev 0.2 (2026-10-07, KiCad 10.0.6 / freerouting 2.1.0, Linux) : ERC **0 erreur** ; DRC
**0 erreur, 0 non connecté, 0 écart de parité schéma/PCB** avec les règles clearance 3 mm,
creepage 6,4 mm et plans 6,5 mm ; écart secteur/logique mesuré 3 mm : 0 violation, plan GND
à 6,50 mm du secteur ; 62 avertissements de sérigraphie (contours des relais sur
les fentes, textes serrés), sans effet électrique. Détail et tableau : audit §14.

- **Rev 0.3 : carte 278 × 91 mm, 1 oz, sans zone secteur** — bande haute = six borniers de commande
  S / 5V / GND, logique en dessous, rangée de borniers en bande basse. Le point suivant décrit les
  rev 0.2.x (→ remplacé en rev 0.3).
- **Carte 278 × 135 mm, 1 oz** (≤ 1 kW résistif / 3 A moteur par canal) — zone secteur en bande haute (6 relais + coin PSU
  Hi-Link, fentes fraisées), logique en dessous, rangée de borniers en bande basse.
  La frontière fraisée **y71-73 n'existe qu'au coin PSU** : dans la bande relais les
  broches de contact 230 V descendent jusqu'à y79,5, et c'est le plan GND repoussé à
  **y86** (rev 0.1.1, `SEC-CRP-01`) + les mini-fentes autour de chaque COM qui tiennent
  l'isolement (écart cuivre mains ↔ logique mesuré : 3,45 mm ; mains ↔ bord des plans
  coulés ≥ 6,50 mm, même couche — règle `.kicad_dru` + `check_mains_plane_gap`).
- **Sites A1 (WROOM DevKitC 2×19) / A2 (S3-DevKitC-1 2×22)** — un seul module peuplé ;
  antennes dégagées (keepouts). Rev 0.2.3 : **rangée droite doublée** sur les deux sites,
  **25,4 mm** (modules mesurés : ESP32 38 broches, clone S3 à double USB-C) **ou 22,86 mm**
  (38 broches étroits, S3-DevKitC-1 officiel) — souder le support droit là où tombent les
  broches. **Ordre des broches à VERIFIER sur l'exemplaire réel** (comparer les étiquettes
  du module à celles de la carte). Le DevKit V1 30 broches n'est plus accepté (rev ≤ 0.2.2).
- **Firmwares** : sections `PINMAP_UNIVERSAL` (msp 2.75, n3pp 4.72, ffp5cs 15.29),
  envs `esp32dev_universal_test` / `wroom-universal-test` / `wroom-s3-universal-test`
  (tous en CI). Garde anti-dérive machine sur les 4 combinaisons.
  **OTA** : ces envs lisent leurs **propres** métadonnées (ffp5cs 15.31, n3pp 4.74,
  msp 2.77), jamais le canal des cartes historiques — cf. `docs/WIFI_OTA_REFERENCE.md`,
  « OTA par câblage ». Bancs flashés avant ces versions : reflasher en USB.
- **microSD** : slot unique — S3 natif par défaut (JP2/3/4 **et JP11** en 1-2), WROOM via
  le futur env `wroom-sd` (JP en 2-3 ; constantes SD déjà en place dans `pins.h`) ; depuis la
  0.2 le MISO passe aussi par un cavalier (JP11) : plus de ligne partagée entre les deux sites.
- **Profils d'alim par peuplement** : (a) 5 V jack/bornier ; (b) solaire 1S
  (TP4056+18650 hors carte, gate JP1 ôté, diviseur 100k/100k) ; (c) bus 12 V
  (J26 + P-FET + TVS + buck externe via J36/J37, diviseur 100k/18k depuis la 0.2.2) ;
  (d) installation 230 V : bloc 5 V externe sur J2/J1 (rev 0.3 ; Hi-Link embarqué jusqu'à la 0.2.3).
  ⚠️ **Profil (b) : injecter le 5 V par J1/J2 via un module boost — JAMAIS la
  batterie 1S brute** (3,0-4,2 V) : la carte n'a pas d'entrée 3V3 (J19 est en aval
  de U1), et l'AMS1117 du DevKit comme le LD1117 passeraient en dropout → brownouts.
  Mesure de tension batterie sur J25, pas sur l'entrée d'alim. Depuis la 0.2 l'entrée
  5 V traverse Q12 (IRF4905, chute ≈ 50 mV sous 1 A) : une inversion de polarité
  sur J1/J2 ne fait rien, une surtension est écrêtée par D12 (1.5KE6.8A, 10,5 V).

## Contenu

- `etude_pinmap.py` — **source de vérité** : union des connecteurs, nets partagés
  entre rôles (firmwares disjoints), affectations proposées WROOM + S3, et
  vérification machine (ADC1, entrée-seule, strapping, doublons, complétude).
- `ETUDE_PINMAP.md` — rapport généré (verdict + précautions par broche).
- `pinmap_universel_propose.json` — affectations proposées, consommables par un
  futur générateur et par les sections `PINMAP_UNIVERSAL` des trois firmwares.
- `COMPOSANTS_FFP5CS.csv` — tableau annoté du **rôle ffp5cs** (connecteurs,
  GPIO WROOM/S3, constantes `Pins::`, clés serveur, pose / DNP ; en fin de fichier, une ligne
  « Tolérance R/C » par résistance / condensateur posé : classe et plage, tenues par
  `tools/check_tolerances.py --write`).
- `generator/tolerances.py` — **tolérances des R et C** (PRÉCIS / TOLÉRANT, plage, tag, variantes
  par profil), source unique de la colonne `Tolérance / plage` de `BOM.csv`, de l'Excel d'achats et
  des guides de soudure. `COULEURS_RESISTANCES.md` et `exports/couleurs-resistances.svg` : code des
  couleurs (`tools/couleurs_resistances.py`).
- `MODULES_RELAIS.md` — **rev 0.3** : quel module relais acheter, câblage par profil, cavalier
  JP22, sécurité 230 V, fiche d'essai sur table à faire avant de payer.
- `achats/` — **liste d'achats des 4 projets** (msp1, n3pp, ffp5cs 230 V, ffp5cs 12 V) :
  `achats-n3-universal.xlsx` (feuilles Global, Prix, une par projet avec consignes de pose,
  prix des boutiques marocaines et liens), générée depuis `BOM.csv` par
  `python3 achats/build_achats.py` ; `quantites.csv` en est la photographie texte, comparée en
  CI (`--check`) : la CI échoue si la BOM change sans que la liste d'achats suive.
- `fritzing/` — **vues de câblage Fritzing, une par profil** (msp1, n3pp, ffp5cs 230 V,
  ffp5cs 12 V) : carte à l'échelle depuis le PCB routé (posé / non posé, cavaliers, modules relais)
  + périphériques et alimentation du profil reliés aux bons borniers ; aperçus PNG ;
  `python3 fritzing/generate_fritzing.py` (`--check` en CI). Voir `fritzing/README.md`.
- `exports/guide-soudure/` — **visuels des guides de soudure, par profil** (2026-12-07) : une image
  3D par étape (pièces de l'étape en couleur, le reste en gris, cadre orange et marque des pièces
  polarisées), une vue « à reprendre » par étape (emplacements en pointillé), planches de polarité,
  ouverture, contrôles, carte terminée, modèle 3D GLB ; listes de pièces par étape `etapes.json` /
  `etapes.csv` tirées de `achats/inventaire.py` (`POP`), index `INDEX.md`, vignettes d'Olu (`olu/`).
  Généré par `python3 tools/guide_soudure_visuels.py` (`--render` : KiCad 10 ; `--check` en CI).
  Les modèles 3D sont corrigés dans la copie du script seulement (voir l'en-tête du script) : le
  PCB source garde ses liens `${KICAD8_3DMODEL_DIR}/….wrl`, que KiCad 10 seul ne résout pas.

### Propagation des changements (règle)

Tout changement de composant, de valeur, de brochage ou de pose se répercute **dans le même
commit** sur tout ce qui en dépend — voir la table « Propagation des changements » du
`CLAUDE.md` à la racine du dépôt. Pour cette carte : `generator/generate.py` (source) →
schéma, PCB (reroutage si le cuivre change), `BOM.csv`, `kicad/n3u_sim.lib`, champs Sim du PCB,
gerbers/exports, `achats/` (inventaire, prix, classeur), `fritzing/` (vues de câblage), `COMMANDE.md` (colis LCSC),
`COMPOSANTS_FFP5CS.csv`, `ALIMENTATION.md`, `simulation/`, `pinmap_universel_propose.json` et
les sections `PINMAP_UNIVERSAL` des firmwares ; puis les gardes (`tools/`, `achats --check`, `fritzing --check`).
Une résistance ou un condensateur ajouté, retiré ou changé de valeur exige aussi son entrée dans
`generator/tolerances.py` (le générateur refuse de continuer sans elle).

### Connaître le rôle d'un composant depuis KiCad

Le champ **Description** de chaque composant porte sa description générique **+ son rôle
dans les trois firmwares** (`ROLES` de `generator/generate.py`, recopié de
`COMPOSANTS_FFP5CS.csv` et des blocs `PINMAP_UNIVERSAL` de msp/n3pp) :

```
J7 : HC-SR04 AQUA (1=5V 2=TRIG 3=ECHO 4=GND)
     — ROLE ffp5cs : HC-SR04 niveau aquarium (ULTRASON_AQUA)
       (msp : net US1 = PLUIE côté msp — poser J29, pas J7 ; n3pp : non utilisé)
```

- **Schéma (eeschema)** : double-clic sur le symbole → le champ apparaît dans la grille ;
  vue d'ensemble par *Édition → Modifier les champs des symboles*.
- **PCB (pcbnew)** : double-clic sur l'empreinte → onglet des champs. Les 131 empreintes
  sont renseignées ; avant, seule la description générique de la bibliothèque KiCad
  (« Resistor, Axial_DIN0207 series… ») était visible.
- Après avoir modifié `ROLES` : régénérer le schéma (`gen_schematic()` seul) puis
  `python3 tools/annotate_pcb_roles.py` — le PCB **routé** n'est pas régénéré, seule la
  ligne `Description` de chaque empreinte est réécrite. `--check` (en CI) refuse la dérive.

## Verdict (2026-08-27)

- **WROOM (A1) : ✅ tient**, 22 nets, 1 broche libre (GPIO12), 2 précautions
  bénignes (GPIO2 OneWire, GPIO15 DHT — situations déjà pratiquées aujourd'hui).
- **S3 (A2) : ✅ tient en politique pragmatique**, 26 nets (dont microSD), 0 libre,
  4 broches à précaution : GPIO3 (gate du rail capteurs, R35 → rail OFF au boot), GPIO38/48 (LED RGB,
  scintillement cosmétique), **GPIO45 (AUX2 breakout : ne jamais y raccorder un
  module qui tire haut au boot)**. Variante « zéro précaution risquée » : ne pas
  embarquer AUX2 côté S3 (breakout seulement) → le caveat GPIO45 disparaît.
- La politique S3 **stricte** échoue exactement sur ces 4 broches : c'est la
  frontière du compromis, connue et documentée.

## Suite proposée (si go)

1. Sections `PINMAP_UNIVERSAL` dans les trois firmwares (mécanisme
   `PINMAP_S3_CARRIER` déjà en place ; envs `*-universal-test` en CI).
2. Générateur `generate.py` fusionné (blocs des générateurs existants),
   ~240×110 mm 1 oz, checker 3 firmwares × 2 sites.
3. Routage/validation/livrables via le pipeline habituel (seed tracks,
   via-blocks, tidy, export_fab).

## Profil d'alimentation « bus 12 V solaire » (ffp5cs)

Cas analysé : source solaire 12 V nominal (**10,5–15,5 V** réels, 14,5 V en charge)
alimentant pompes/chauffage/lumière, l'ESP et tous les périphériques.

- **Charges de puissance sur le bus 12 V en direct**, commutées par les *contacts*
  des relais (SRD **Form C : 7 A / 28 VDC résistif et 3 A inductif réels** — le 10 A
  du catalogue ne vaut qu'en 125 VAC ou pour un Form A sans contact NC ; pompes 12 V
  OK, borniers NO/COM/NC inchangés).
- **Buck 12→5 V socketé (XL4015 5 A conseillé, LM2596 3 A mini)** pour l'électronique
  (~0,7 A continu, pics servos ~2,5 A). Option : bobines **SRD-12VDC** (même
  empreinte, variante BOM) sur le bus → le buck ne porte plus que logique+servos.
- **Bloc d'entrée obligatoire** : fusible lame 7,5–10 A, anti-inversion P-MOSFET,
  TVS 18 V, réservoir. (~4 composants, ~25×40 mm de surface.)
- **Instrumentation** : diviseur `ADC_VBAT` au ratio 12 V (**100k/18k** depuis la 0.2.2 — même net que
  msp/n3pp, seules les valeurs changent ; pleine échelle ~20,3 V, absorption AGM 14,4-14,7 V
  en zone linéaire de l'ADC ; 100k/22k de la 0.1 à la 0.2.1, 100k/27k avant : saturait à ~14,6 V) ; **3 × INA226** (VBUS ≤ 36 V :
  OK panneau à vide ~22-25 V ; INA219 26 V déconseillé), voies panneau (0x40) /
  batterie (0x41) / charges (0x44). Pleine échelle shunt INA226 = **81,92 mV** :
  module R100 (0,1 Ω) = 0,82 A, R010 = 8,2 A, 5 mΩ = 16,4 A → **shunts externes
  5-10 mΩ sur les 3 voies** (panneau 50-80 Wc ≈ 3-5 A : 10 mΩ ; batterie / charges
  derrière fusible 7,5-10 A : 5 mΩ, ≥ 1 W), fils de mesure **Kelvin**, R100 du module
  dessoudé. À valider sur le banc `energie/` (commandes `scan` / `dump` / `cal`).
- **Délestage firmware** (profil 12 V uniquement) : échelle unique ci-dessous
  (« Délestage AGM »), **pompe aquarium coupée en dernier** (support de vie).
- **Dimensionnement réel (batterie AGM 12 V / 12 Ah ≈ 144 Wh — capacité paramétrable,
  cf. `ENERGIE_BAT_CAPACITY_AH` du banc —, tout discontinu, light sleep
  ffp5cs — `PowerManager::goToLightSleep` + modem-sleep)** : plancher électronique
  ~0,25 W (dominé par le buck + AMS1117/LED du DevKit, PAS par l'ESP → choisir un
  buck à faible Iq, ex. MP1584 ~0,1 mA, plutôt que LM2596/XL4015 ~5-10 mA) ;
  budget ~22-42 Wh/j sans chauffage → ~15-30 % de décharge/jour (durée de vie AGM
  correcte), ~1,7-3,3 j sans soleil jusqu'à 50 % de décharge, **panneau 50-80 Wc
  suffisant** (hiver).
  **Chauffage interdit sur batterie** (50 Wh/j pour 25 W×2 h) : autorisé uniquement
  en surplus solaire (bus > ~13,3 V). Délestage AGM proposé (tensions **sous
  charge**, seuils plomb génériques) : 12,4 V pré-alerte, 12,2 V alerte + chauffage
  interdit, 11,9 V lumière + duty pompe réduit, 11,5 V duty minimal vital (poissons),
  LVD régulateur ~11 V (au repos, 11,8 V ≈ 0 % sur la table OCV AGM de `n3_power`). Un INA226 batterie permet
  un compteur de coulombs (état de charge réel, mieux que les seuils de tension).
  ⚠️ **AGM : absorption 14,4-14,7 V (selon fabricant, compensée en température),
  float 13,5-13,8 V** — régler le profil **AGM / SEALED** du régulateur (jamais
  d'égalisation « FLOODED », qui dessèche une AGM). Régulateur pas encore choisi :
  exiger ce profil.

Le bloc alim de la carte universelle a donc **trois profils de peuplement** sur les
mêmes empreintes : (a) 5 V direct, (b) solaire 1S TP4056+18650 (msp/n3pp),
(c) bus 12 V (ffp5cs solaire). Aucun impact sur le budget GPIO.

## Spécification finale gelée (2026-08-27) — attente du feu vert

Décisions actées avec l'utilisateur :
1. **230 V intégré** : les **6 canaux relais** sont construits au **standard de la
   carte 230 V** (zone secteur dédiée, fentes d'isolement fraisées, cuivre Mains
   ≥ 3 mm — règle `.kicad_dru` + contrôle géométrique indépendant —, pistes 2,5 mm
   / **2 oz**, routage secteur tracé en dur, sérigraphie DANGER). Un contact au
   standard 230 V commute aussi bien 12/24 V : les rôles solaires utilisent les
   mêmes relais sans jamais amener le secteur sur la carte.
2. **Alim secteur embarquée en option** : module **Hi-Link HLK-20M05 (5 V/3,6 A)
   socketé** + fusible + varistance sur carte — un seul cordon 220 V. Profils
   d'alim finaux (mêmes empreintes, peuplement par rôle) : (a) 5 V externe,
   (b) solaire 1S TP4056+18650 + `+3V3_SW`, (c) bus 12 V (fusible/P-FET/TVS/buck
   faible Iq), (d) secteur Hi-Link. Pas de fusible sur les circuits COMMUTÉS
   (protection au tableau + différentiel 30 mA), fusible sur l'entrée secteur
   de la carte elle-même.
3. **La carte remplace à terme les 3 cartes existantes** (qui restent gelées et
   commandables) — la maintenance converge sur n3-universal.

Notes de conception issues des décisions :
- Sur S3, K5/K6 reprennent les nets AUX (GPIO 48/45) : la topologie de commande
  relais (1 k base + pull-down 10 k) rend ces broches **sûres au boot** (comme
  GPIO2/15 sur les cartes actuelles) — les caveats LED/strapping s'adoucissent
  (LED RGB = simple recopie d'état du relais K5).
- Option SD-sur-WROOM (futur env ffp5cs `wroom-sd`) : sacrifie désormais US3 + K5/K6.
  ⚠️ Avant d'utiliser cette option, **dépeupler R28 et R31** (bases de Q5/Q6) ou
  débrancher toute charge des borniers K5/K6 : SD_CLK et SD_MOSI restent câblés aux
  drivers des relais, et le trafic SPI ferait claquer K5/K6 pendant chaque accès SD.
- Estimation : **~260×130 mm, 2 oz**, ~40-60 $ les 5 chez JLCPCB.
- Contexte élèves : zone secteur assemblée/raccordée sous supervision adulte,
  boîtier + presse-étoupes obligatoires à l'installation.

## Audit final rev 0.1 (2026-08-27) — corrections et consignes de pose

Un audit exhaustif (netlist, strapping, géométrie secteur, contrats serveur) a
corrigé la carte et les firmwares AVANT toute commande :

**Corrections carte (intégrées au PCB routé + générateur) :**
- **J2 (jack 5,5/2,1)** : rotation 270° pointait l'ouverture vers J1 (enfichage
  bloqué). Passé à **0°** — ouverture au bord gauche, lèvre ~6 mm hors carte ;
  pad TIP/+5 V inchangé (48, 116). Polarité centre-positif inchangée.
  Le défaut est désormais couvert par `tools/check_pcb_clearance.py` (corps 3D +
  couloirs d'enfichage, en CI) : le garde-fou du générateur ne comparait que les
  **pads** et ne pouvait pas le voir — cf. `GEN-08`.
- **Q11 (anti-inversion 12 V)** était câblé au brochage BS250 (D-G-S) : l'entrée
  12 V arrivait sur la **grille** du NDP6020P (TO-220 : 1=G 2=D 3=S) — profil bus
  12 V inopérant. Recâblé comme Q7 (G/D/S), entrée sur le drain.
  **Rev 0.1.2** : le NDP6020P (VGS max ±8 V) y aurait vu VGS = −VBAT (−12 à −14,7 V) ;
  Q11 devient un **IRF4905PBF** (55 V, VGS ±20 V, même brochage G-D-S) et la zener
  **D9 1N4744A** (15 V, cathode = source, anode = grille, R40 limite son courant) borne
  VGS face aux transitoires du bus. Q7 reste un NDP6020P (logic-level requis à 3,3 V).
  *(Historique rev 0.1.2. Depuis la rev 0.2, Q7 est un IRF4905 commandé par Q8, VGS = −5 V.)*
- **Rev 0.1.2** : **RV1** passe sur sa vraie empreinte (disque 10 mm, pas 7,5 mm,
  perçage 1,0 mm) au lieu d'un électrolytique au pas 5 mm (`GEN-04`) ; trou **H5**
  (vis nylon) ajouté entre les pistes N et L du coin secteur (`GEN-05`).
- **Coin PSU 230 V re-routé** : l'ancien tracé faisait passer L à 0,75 mm du pad
  neutre de J27 et N ∥ LF à 1,5 mm. Nouveau tracé : écarts L↔N↔LF ≥ 3 mm hors
  pas propre des composants ; **J27 devient 1=N / 2=L** (repères sérigraphiés).
- **Plan GND exclu du coin PSU** (246..318 × 40..73) : il coulait sous les
  pistes/pads 230 V (à 3,0 mm même couche, recouvrement en projection). Le
  contrôle indépendant `check_mains_gap` intègre désormais les **zones remplies**.
- **H1 = VIS NYLON obligatoire** (marquage sérigraphié) : le trou du coin relais
  est enclavé par K1, une tête métal serait à ~4,3 mm du 230 V ; le plan GND est
  écarté sous la tête (keepout). *(→ remplacé en rev 0.3 : plus de 230 V sur la carte, plus de
  vis nylon imposée, H5 supprimé.)*

**Consignes de pose par profil (résistances étoilées `*` de la BOM) :**
- **R17/R18/R19 (2k, ponts écho HC-SR04)** : à poser **uniquement sur les unités
  ffp5cs**. Sur une unité msp, elles verrouillaient PLUIE (US1) à « mouillé » et
  rendaient le DHT externe (US2) illisible (niveau haut ~0,55 V). R19 absent
  aussi si option `wroom-sd` (sinon SD_CS reste tiré bas pendant un reset).
- **R27 (10k, bas de pont ADC_E)** : à poser pour une **LDR** (n3pp/ffp5cs) ;
  **absent** pour un module à sortie AO (msp HumiditeSol — atténuation ~50 %
  sinon). Module AO 3 fils : prendre le GND sur un bornier voisin (J12 n'a que
  3V3_SW/ADC_E).
- **JP1 en 1-2** = rail `+3V3_SW` permanent (unités ffp5cs) ; ôté = rail commuté
  par GPIO13 (msp/n3pp). La broche 3 de JP1 n'est pas câblée.
- **C2 (réservoir des servos, sur `LDO_IN`)** — *proposition du 2026-11-18 ; rev 0.3 : reportée
  dans `achats/inventaire.py` (100 µF sur msp, `VALUE_BY_PROFILE`) et recalculée avec D5 et C14
  (`SIMULATION.md` §13.4) — reste à confirmer* : **470 µF sur ffp5cs** (JP1 fermé,
  C2 n'est jamais commuté), **100 µF sur msp**, **non posé sur n3pp** (pas de servo). Sur une
  unité à rail commuté, Q7 se ferme à chaque réveil sur un C2 déchargé : avec 470 µF et une
  source faible (boost 1S, bloc USB médiocre), le +5V s'effondre ~1 ms et le 3V3 du DevKit
  descend à 2,6-2,8 V ; avec 100 µF il reste ≥ 3,06 V sur le boost (2,85 V dans le pire cas
  d'un bloc faible) (`simulation/SIMULATION.md` §12).
- **D5, rev 0.3** : 1N5822 sur **toutes** les cartes, cavalier **JP22** en parallèle ; source à
  5,2 V, JP22 ôté (`MODULES_RELAIS.md` §5, `ALIMENTATION.md` §10). Le point suivant décrit la
  rev 0.2.3 (→ remplacé en rev 0.3).
- **D5 sur l'unité d'établi** : y poser une **1N5822** au lieu du pont de fil, pour pouvoir
  brancher l'USB du DevKit (moniteur série) carte alimentée ; alimenter cette unité en 5,1 V
  ferme (la diode reprend 0,35 V). Les unités déployées gardent le pont de fil et la règle
  « jamais d'USB carte sous tension ». Les trois cas (alimentation seule, USB seul, les deux)
  sont détaillés dans [`ALIMENTATION.md`](ALIMENTATION.md) §10.
- **ffp5cs sur batterie, coupure en veille** — *évolution envisagée le 2026-11-18, non décidée* :
  JP1 retiré et firmware pilotant `GATE` (GPIO13 WROOM / GPIO3 S3) pour couper capteurs et
  servos pendant la veille légère ; HC-SR04 alimentés depuis `LDO_IN` (broche centrale de
  J15/J16 ou broche 2 de JP1) au lieu de la borne « 5V » de J7-J9. Carte inchangée, firmware
  à écrire : `ALIMENTATION.md` §9.9.

**microSD et strapping GPIO12/MTDI (WROOM)** — le slot est sans risque sur une
unité **S3** (site A1 vide). Sur une unité **WROOM** : module **3,3 V direct,
sans régulateur ni tampon 74LVC125** (PAS de module « Catalex »), et **griller
d'abord l'efuse** `espefuse.py set_flash_voltage 3.3V` (sinon une carte SD
insérée peut tirer MTDI haut au boot → strap flash 1,8 V, démarrage impossible).
À flasher par USB sur une unité ffp5cs-WROOM, **ôter JP1** (le pull-up OneWire
R24 sur GPIO2, alimenté par +3V3_SW permanent, bloque sinon l'entrée en
bootloader UART).

**Contrats serveur (corrigés côté firmwares)** : clés JSON des actionneurs
découplées des broches physiques — n3pp v4.72 (`POMPE_OUTPUT_KEY="12"`),
ffp5cs v15.29 (clés Ffp3GpioMap 16/18/2/15/23/25 restaurées dans
`gpio_mapping.h`). Sans cela, la carte universelle croisait pompe/UV/chauffage.

**Marges connues (acceptées, documentées)** : TVS D8 P6KE18A (Vrwm 15,3 V) au
ras du haut de plage bus 12 V (15,5 V) — acceptable car la batterie plomb tient
le bus ; en cas d'égalisation > 15 V fréquente, monter une P6KE20A (et C5 35 V).
Le net `+3V3` amont (0,4 mm) est court et ne porte que le courant du rail
capteurs (~0,2 Ω en 1 oz, quelques mV) ; les modules socketés embarquent leur découplage.
