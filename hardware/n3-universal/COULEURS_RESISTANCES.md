# Code des couleurs des résistances — n3-universal rev 0.3.0

> **Généré** par `tools/couleurs_resistances.py` à partir de `BOM.csv` et de `generator/tolerances.py` : ne pas éditer à la main (la garde `--check` de la CI échoue si ce fichier n'est pas à jour). Les bagues sont **[calculé]es** selon le code CEI 60062, jamais saisies. Planche imprimable : [`exports/couleurs-resistances.svg`](exports/couleurs-resistances.svg) (A4, vraies couleurs et noms écrits en toutes lettres). Même contenu dans l'Excel d'achats, feuille « Code couleurs ».

## 1. Tableau de lecture

| Couleur | Chiffre | Multiplicateur | Tolérance |
|---|---|---|---|
| noir | 0 | ×1 | — |
| marron | 1 | ×10 | ±1 % |
| rouge | 2 | ×100 | ±2 % |
| orange | 3 | ×1 k | — |
| jaune | 4 | ×10 k | — |
| vert | 5 | ×100 k | ±0,5 % |
| bleu | 6 | ×1 M | ±0,25 % |
| violet | 7 | ×10 M | ±0,1 % |
| gris | 8 | ×100 M | ±0,05 % |
| blanc | 9 | ×1 G | — |
| or | — | ×0,1 | ±5 % |
| argent | — | ×0,01 | ±10 % |

## 2. Mode d'emploi en trois lignes

1. Tenir la résistance avec la bague de **tolérance** (or, un peu plus écartée des autres) **à droite**, et lire de **gauche à droite**.
2. **4 bagues** = 2 chiffres, multiplicateur, tolérance. **5 bagues** = 3 chiffres, multiplicateur, tolérance. Le stock actuel (1/4 W, 5 %) a **4 bagues** ; les résistances à 1 % ont **5 bagues**.
3. **Vérification conseillée : mesurer au multimètre en mode ohm** avant de souder (marron et rouge, orange et rouge se confondent sous un mauvais éclairage).

## 3. Valeurs de la carte

Une ligne par valeur du BOM. 4 bagues = stock actuel (5 %) ; 5 bagues = résistance à 1 %.

| Valeur | 4 bagues (5 %) | 5 bagues (1 %) | Références |
|---|---|---|---|
| 220 Ω | rouge-rouge-marron-or | rouge-rouge-noir-noir-marron | R20, R21 |
| 470 Ω | jaune-violet-marron-or | jaune-violet-noir-noir-marron | R1-R4, R28, R31 |
| 1 kΩ | marron-noir-rouge-or | marron-noir-noir-marron-marron | R13-R16, R34, R49-R54 |
| 2 kΩ | rouge-noir-rouge-or | rouge-noir-noir-marron-marron | R17-R19 |
| 4,7 kΩ | jaune-violet-rouge-or | jaune-violet-noir-marron-marron | R24-R26 |
| 10 kΩ | marron-noir-orange-or | marron-noir-noir-rouge-marron | R5-R8, R23, R27, R29, R32, R43-R48 |
| 18 kΩ | marron-gris-orange-or | marron-gris-noir-rouge-marron | R39 |
| 100 kΩ | marron-noir-jaune-or | marron-noir-noir-orange-marron | R35, R38, R40, R57, R58 |

## 4. Valeurs de remplacement

Pour une résistance **TOLÉRANTE**, toutes les valeurs de la série **E12** de la plage conviennent (4 bagues, 5 %). Pour une résistance **PRÉCISE**, une seule valeur : celle imposée. Les plages sont **[estimé]es** sauf mention dans la colonne Tag ; classes et notes : `generator/tolerances.py`, colonne « Tolérance / plage » de `BOM.csv`.

| Références | Posée | Classe et plage | Valeurs possibles (4 bagues, 5 %) | Tag |
|---|---|---|---|---|
| R20, R21 | 220 Ω | **TOLÉRANT** 100–470 Ω | 100 Ω : marron-noir-marron-or<br>120 Ω : marron-rouge-marron-or<br>150 Ω : marron-vert-marron-or<br>180 Ω : marron-gris-marron-or<br>220 Ω : rouge-rouge-marron-or<br>270 Ω : rouge-violet-marron-or<br>330 Ω : orange-orange-marron-or<br>390 Ω : orange-blanc-marron-or<br>470 Ω : jaune-violet-marron-or | [estimé] |
| R1-R4, R28, R31 | 470 Ω | **TOLÉRANT** 330–560 Ω (jamais ≥ 1k) | 330 Ω : orange-orange-marron-or<br>390 Ω : orange-blanc-marron-or<br>470 Ω : jaune-violet-marron-or<br>560 Ω : vert-bleu-marron-or | [estimé] |
| R14-R16 | 1 kΩ | **PRÉCIS** rapport R17-19 / R14-16 entre 1,2 et 2,0 | 1 kΩ : marron-noir-rouge-or | [calculé] |
| R13, R49-R54 | 1 kΩ | **TOLÉRANT** 470 Ω–2,2k | 470 Ω : jaune-violet-marron-or<br>560 Ω : vert-bleu-marron-or<br>680 Ω : bleu-gris-marron-or<br>820 Ω : gris-rouge-marron-or<br>1 kΩ : marron-noir-rouge-or<br>1,2 kΩ : marron-rouge-rouge-or<br>1,5 kΩ : marron-vert-rouge-or<br>1,8 kΩ : marron-gris-rouge-or<br>2,2 kΩ : rouge-rouge-rouge-or | [estimé] |
| R34 | 1 kΩ | **TOLÉRANT** 470 Ω–4,7k | 470 Ω : jaune-violet-marron-or<br>560 Ω : vert-bleu-marron-or<br>680 Ω : bleu-gris-marron-or<br>820 Ω : gris-rouge-marron-or<br>1 kΩ : marron-noir-rouge-or<br>1,2 kΩ : marron-rouge-rouge-or<br>1,5 kΩ : marron-vert-rouge-or<br>1,8 kΩ : marron-gris-rouge-or<br>2,2 kΩ : rouge-rouge-rouge-or<br>2,7 kΩ : rouge-violet-rouge-or<br>3,3 kΩ : orange-orange-rouge-or<br>3,9 kΩ : orange-blanc-rouge-or<br>4,7 kΩ : jaune-violet-rouge-or | [estimé] |
| R17-R19 | 2 kΩ | **PRÉCIS** 2k (pas 2,2k) | 2 kΩ : rouge-noir-rouge-or | [calculé] |
| R24 | 4,7 kΩ | **TOLÉRANT** 2,2k–4,7k | 2,2 kΩ : rouge-rouge-rouge-or<br>2,7 kΩ : rouge-violet-rouge-or<br>3,3 kΩ : orange-orange-rouge-or<br>3,9 kΩ : orange-blanc-rouge-or<br>4,7 kΩ : jaune-violet-rouge-or | [estimé] |
| R25, R26 | 4,7 kΩ | **TOLÉRANT** 2,2k–10k (ne pas descendre sous 2,2k) | 2,2 kΩ : rouge-rouge-rouge-or<br>2,7 kΩ : rouge-violet-rouge-or<br>3,3 kΩ : orange-orange-rouge-or<br>3,9 kΩ : orange-blanc-rouge-or<br>4,7 kΩ : jaune-violet-rouge-or<br>5,6 kΩ : vert-bleu-rouge-or<br>6,8 kΩ : bleu-gris-rouge-or<br>8,2 kΩ : gris-rouge-rouge-or<br>10 kΩ : marron-noir-orange-or | [estimé] |
| R27, R43-R46 | 10 kΩ | **PRÉCIS** 10k (5 % suffit) | 10 kΩ : marron-noir-orange-or | [à vérifier] |
| R5-R8, R29, R32 | 10 kΩ | **TOLÉRANT** 4,7k–22k | 4,7 kΩ : jaune-violet-rouge-or<br>5,6 kΩ : vert-bleu-rouge-or<br>6,8 kΩ : bleu-gris-rouge-or<br>8,2 kΩ : gris-rouge-rouge-or<br>10 kΩ : marron-noir-orange-or<br>12 kΩ : marron-rouge-orange-or<br>15 kΩ : marron-vert-orange-or<br>18 kΩ : marron-gris-orange-or<br>22 kΩ : rouge-rouge-orange-or | [estimé] |
| R23, R47 | 10 kΩ | **TOLÉRANT** 4,7k–10k | 4,7 kΩ : jaune-violet-rouge-or<br>5,6 kΩ : vert-bleu-rouge-or<br>6,8 kΩ : bleu-gris-rouge-or<br>8,2 kΩ : gris-rouge-rouge-or<br>10 kΩ : marron-noir-orange-or | [estimé] |
| R48 | 10 kΩ | **TOLÉRANT** 4,7k–47k | 4,7 kΩ : jaune-violet-rouge-or<br>5,6 kΩ : vert-bleu-rouge-or<br>6,8 kΩ : bleu-gris-rouge-or<br>8,2 kΩ : gris-rouge-rouge-or<br>10 kΩ : marron-noir-orange-or<br>12 kΩ : marron-rouge-orange-or<br>15 kΩ : marron-vert-orange-or<br>18 kΩ : marron-gris-orange-or<br>22 kΩ : rouge-rouge-orange-or<br>27 kΩ : rouge-violet-orange-or<br>33 kΩ : orange-orange-orange-or<br>39 kΩ : orange-blanc-orange-or<br>47 kΩ : jaune-violet-orange-or | [estimé] |
| R39 (ffp5cs 12 V) | 18 kΩ | **PRÉCIS** 18k ±1 % (jamais plus que 18k) | 18 kΩ : marron-gris-orange-or<br>5 bagues (1 %) : marron-gris-noir-rouge-marron | [calculé] |
| R39 (msp1 / n3pp) | 18 kΩ | **TOLÉRANT** toute valeur, hors circuit (JP12 en 2-3) | n'importe laquelle : hors circuit sur ce profil | [calculé] |
| R38 | 100 kΩ | **PRÉCIS** 100k ±1 % conseillé | 100 kΩ : marron-noir-jaune-or<br>5 bagues (1 %) : marron-noir-noir-orange-marron | [calculé] |
| R58 (msp1 / n3pp) | 100 kΩ | **PRÉCIS** 100k ±1 % conseillé (JP12 en 2-3) | 100 kΩ : marron-noir-jaune-or<br>5 bagues (1 %) : marron-noir-noir-orange-marron | [calculé] |
| R35, R40 | 100 kΩ | **TOLÉRANT** 47k–220k | 47 kΩ : jaune-violet-orange-or<br>56 kΩ : vert-bleu-orange-or<br>68 kΩ : bleu-gris-orange-or<br>82 kΩ : gris-rouge-orange-or<br>100 kΩ : marron-noir-jaune-or<br>120 kΩ : marron-rouge-jaune-or<br>150 kΩ : marron-vert-jaune-or<br>180 kΩ : marron-gris-jaune-or<br>220 kΩ : rouge-rouge-jaune-or | [estimé] |
| R57 | 100 kΩ | **TOLÉRANT** 47k–470k | 47 kΩ : jaune-violet-orange-or<br>56 kΩ : vert-bleu-orange-or<br>68 kΩ : bleu-gris-orange-or<br>82 kΩ : gris-rouge-orange-or<br>100 kΩ : marron-noir-jaune-or<br>120 kΩ : marron-rouge-jaune-or<br>150 kΩ : marron-vert-jaune-or<br>180 kΩ : marron-gris-jaune-or<br>220 kΩ : rouge-rouge-jaune-or<br>270 kΩ : rouge-violet-jaune-or<br>330 kΩ : orange-orange-jaune-or<br>390 kΩ : orange-blanc-jaune-or<br>470 kΩ : jaune-violet-jaune-or | [estimé] |
| R58 (ffp5cs 12 V) | 100 kΩ | **TOLÉRANT** toute valeur, hors circuit (JP12 en 1-2) | n'importe laquelle : hors circuit sur ce profil | [calculé] |

## 5. Condensateurs : rappels

- Un condensateur **électrolytique** (C1, C2, C5, C11, C12, C14) a un sens de pose imposé : bande ou patte courte = moins, le + est sérigraphié sur la carte. Ce n'est pas une plage.
- Sur un condensateur céramique, « 104 » signifie 100 nF (10 × 10⁴ pF) **[à vérifier]** sur la pièce d'Oliv.
- Plages et conditions (tension minimale, diamètre, pas) des condensateurs : colonne « Tolérance / plage » de `BOM.csv`.
