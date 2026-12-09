"""Tolérances des résistances et condensateurs de la carte n3-universal : SOURCE UNIQUE.

Pour chaque résistance et chaque condensateur de la BOM, dit si la valeur est imposée
(PRÉCIS) ou si une plage convient (TOLÉRANT). Lu par :
  - generator/generate.py          -> BOM.csv (préfixe de la description + colonnes
                                      « Bagues » et « Tolérance / plage ») ;
  - achats/ (classeur Excel)        -> colonnes Classe / Plage par profil ;
  - tools/guide_soudure_visuels.py  -> classe, plage, bagues dans etapes.json / etapes.csv ;
  - tools/couleurs_resistances.py   -> valeurs de remplacement (série E12) ;
  - tools/check_tolerances.py       -> garde (complétude, cohérence avec la valeur posée).
Aucune seconde liste ne doit être tenue à la main ailleurs.

Deux classes seulement :
  PRÉCIS      la valeur (ou le rapport entre deux résistances) est imposée par le firmware,
              la sécurité ou le comportement mesuré ;
  TOLÉRANT    n'importe quelle valeur de la plage convient (condition éventuelle ajoutée).

Une entrée = {classe, plage, condition, tag, note, bornes, valeur}. `bornes` (TOLÉRANT) et
`valeur` (PRÉCIS) sont numériques (ohms pour une résistance, µF pour un condensateur) :
elles servent aux gardes et à la liste des valeurs de remplacement, le texte `plage` est
celui qu'on affiche. `tag` qualifie la plage elle-même ; les chiffres de la `note` portent
leur propre tag. Tags : [mesuré] [simulé] [estimé] [calculé] [à vérifier].

Variantes par profil : la clé d'une entrée est « * » (tous les profils) ou un tuple de
profils parmi PROFILS. La pose réelle par profil (POP) vit dans achats/inventaire.py ; la
garde tools/check_tolerances.py vérifie que chaque pièce posée a une entrée dans chaque
profil où elle est posée.

Le sens de pose d'un condensateur polarisé (électrolytique) reste imposé : ce n'est pas
une plage (rappelé dans la note de chaque électrolytique).
"""
from __future__ import annotations

import re

PRECIS = "PRÉCIS"
TOLERANT = "TOLÉRANT"
CLASSES = (PRECIS, TOLERANT)
TAGS = ("[mesuré]", "[simulé]", "[estimé]", "[calculé]", "[à vérifier]")

PROFILS = ("msp1", "n3pp", "ffp_230", "ffp_12v")
PROFIL_NOM = {"msp1": "msp1", "n3pp": "n3pp", "ffp_230": "ffp5cs 230 V", "ffp_12v": "ffp5cs 12 V"}

POLARITE = "Sens de pose imposé (polarité, + sérigraphié)."


# ---------------------------------------------------------------- formats
def fmt_ohms(v: float) -> str:
    """470 -> '470', 4700 -> '4,7k', 100000 -> '100k', 1e6 -> '1M'."""
    for div, suf in ((1e6, "M"), (1e3, "k")):
        if v >= div:
            x = v / div
            s = f"{x:g}".replace(".", ",")
            return s + suf
    return f"{v:g}".replace(".", ",")


def parse_ohms(s: str) -> float:
    """'4.7k' -> 4700.0 ; '470' -> 470.0 ; '1M' -> 1e6 (valeurs de la BOM)."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([kKmM]?)\s*", s)
    if not m:
        raise ValueError(f"valeur de résistance illisible : {s!r}")
    return float(m.group(1).replace(",", ".")) * {"": 1, "k": 1e3, "m": 1e6}[m.group(2).lower()]


def parse_uf(s: str) -> float:
    """'470u/16V' -> 470.0 ; '100n' -> 0.1 (µF)."""
    m = re.match(r"\s*(\d+(?:[.,]\d+)?)\s*([unp])", s)
    if not m:
        raise ValueError(f"valeur de condensateur illisible : {s!r}")
    return float(m.group(1).replace(",", ".")) * {"u": 1.0, "n": 1e-3, "p": 1e-6}[m.group(2)]


def plage_ohms(lo: float, hi: float) -> str:
    """Texte d'une plage de résistances : '330–560 Ω', '4,7k–22k', '470 Ω–4,7k'."""
    a, b = fmt_ohms(lo), fmt_ohms(hi)
    if hi < 1e3:
        return f"{a}–{b} Ω"
    if lo < 1e3:
        return f"{a} Ω–{b}"
    return f"{a}–{b}"


# ---------------------------------------------------------------- constructeurs
def _e(classe, plage, condition="", tag="[estimé]", note="", bornes=None, valeur=None):
    assert classe in CLASSES and tag in TAGS, (classe, tag)
    return dict(classe=classe, plage=plage, condition=condition, tag=tag, note=note,
                bornes=bornes, valeur=valeur)


def tol_r(lo, hi, condition="", tag="[estimé]", note=""):
    """Résistance TOLÉRANTE : toute valeur de lo à hi (ohms)."""
    return _e(TOLERANT, plage_ohms(lo, hi), condition, tag, note, bornes=(lo, hi))


def precis_r(valeur, plage, condition="", tag="[calculé]", note=""):
    """Résistance PRÉCISE : `valeur` (ohms) imposée ; `plage` est le texte affiché."""
    return _e(PRECIS, plage, condition, tag, note, valeur=valeur)


def tol_c(lo, hi, plage, condition="", tag="[estimé]", note=""):
    """Condensateur TOLÉRANT : toute valeur de lo à hi (µF) ; `plage` est le texte affiché."""
    return _e(TOLERANT, plage, condition, tag, note, bornes=(lo, hi))


def precis_c(valeur, plage, condition="", tag="[estimé]", note=""):
    return _e(PRECIS, plage, condition, tag, note, valeur=valeur)


def _many(refs: str, entry) -> dict:
    """'R1-R4 R28' -> {'R1': entry, ..., 'R28': entry} (plages « R49-R54 » dépliées)."""
    out = {}
    for tok in refs.split():
        m = re.fullmatch(r"([A-Z]+)(\d+)-\1?(\d+)", tok)
        if m:
            for n in range(int(m.group(2)), int(m.group(3)) + 1):
                out[f"{m.group(1)}{n}"] = entry
        else:
            out[tok] = entry
    return out


# ---------------------------------------------------------------- données
# Résistances du stock actuel : 1/4 W, 5 %.
_R: dict[str, dict] = {}
for _refs, _entry in [
    ("R1-R4 R28 R31", tol_r(330, 560, "jamais ≥ 1k",
                            note="470 Ω retenu d'après la simulation [simulé] ; à partir de 1k le transistor du "
                                 "module relais ne sature plus [simulé]")),
    ("R5-R8 R29 R32", tol_r(4700, 22000)),
    ("R48", tol_r(4700, 47000)),
    ("R35", tol_r(47000, 220000)),
    ("R57", tol_r(47000, 470000, note="rôle de Q12 non relu [à vérifier]")),
    ("R40", tol_r(47000, 220000)),
    ("R34", tol_r(470, 4700)),
    ("R13", tol_r(470, 2200, note="fixe la luminosité de la LED5")),
    ("R20 R21", tol_r(100, 470)),
    ("R23 R47", tol_r(4700, 10000)),
    ("R24", tol_r(2200, 4700)),
    ("R25 R26", tol_r(2200, 10000, "ne pas descendre sous 2,2k",
                      note="plusieurs modules I2C en parallèle chargent le bus")),
    ("R49-R54", tol_r(470, 2200)),
    # --- valeur ou rapport imposé ---------------------------------------------------
    ("R14-R16", precis_r(1000, "rapport R17-19 / R14-16 entre 1,2 et 2,0",
                         note="1k + 2k = 3,33 V pour 5 V [calculé] ; montage vérifié dans generator/generate.py "
                              "(us_channel) : R14-16 en série sur l'écho, R17-19 vers la masse par JP13-15")),
    ("R17-R19", precis_r(2000, "2k (pas 2,2k)",
                         note="2,2k donnerait ≈ 3,57 V à 5,2 V [calculé]")),
    ("R27 R43-R46", precis_r(10000, "10k", "5 % suffit", tag="[à vérifier]",
                             note="seuils du firmware [à vérifier côté firmware]")),
    ("R38", precis_r(100000, "100k ±1 % conseillé",
                     note="rapport du pont VBAT fixé par le firmware [calculé]")),
]:
    _R.update(_many(_refs, _entry))

# R39 / R58 : les deux bas de pont VBAT, un seul est en circuit selon JP12.
_R["R39"] = {
    ("ffp_12v",): precis_r(18000, "18k ±1 %", "jamais plus que 18k",
                           note="14,5 V → ≈ 2,2 V sur l'ADC [calculé] ; 22k sortirait de la zone linéaire "
                                "de l'ADC [calculé]"),
    ("msp1", "n3pp"): _e(TOLERANT, "toute valeur, hors circuit", "JP12 en 2-3", "[calculé]",
                         note="seul R58 compte quand JP12 est en 2-3 ; si JP12 passe en 1-2, 18k ±1 % devient "
                              "obligatoire", bornes=(1.0, 1e9)),
}
_R["R58"] = {
    ("msp1", "n3pp"): precis_r(100000, "100k ±1 % conseillé", "JP12 en 2-3",
                               note="pont VBAT 1S 100k/100k, ratio fixé par le firmware [calculé]"),
    ("ffp_12v",): _e(TOLERANT, "toute valeur, hors circuit", "JP12 en 1-2", "[calculé]",
                     note="seul R39 compte quand JP12 est en 1-2 ; si JP12 passe en 2-3, 100k ±1 % devient "
                          "obligatoire", bornes=(1.0, 1e9)),
}

_C: dict[str, dict] = {}
for _refs, _entry in [
    ("C1", tol_c(470, 1000, "470–1000 µF", "≥ 16 V, Ø 10 mm max, pas 5 mm", note=POLARITE)),
    ("C14", tol_c(100, 470, "100–470 µF", "≥ 16 V, Ø 8 mm, pas 3,5 mm",
                  note="écartement des pattes à confirmer sur la pièce réelle [à vérifier]. " + POLARITE)),
    ("C5", tol_c(220, 1000, "220–1000 µF, ≥ 25 V obligatoire", "Ø 10 mm, pas 5 mm", note=POLARITE)),
    ("C11", tol_c(10, 100, "10–100 µF", "≥ 10 V, Ø 5 mm, pas 2,5 mm", note=POLARITE)),
    ("C12", tol_c(22, 470, "22–470 µF, ≥ 10 µF imposé", "≥ 10 V, Ø 6,3 mm, électrolytique ou tantale",
                  note="stabilité du LD1117 (≥ 10 µF en sortie). " + POLARITE)),
    ("C3 C4", tol_c(0.047, 1, "47 nF–1 µF", "≥ 16 V, pas 5 mm")),
    ("C6-C10 C13", tol_c(0.1, 0.47, "100–470 nF", "≥ 16 V, pas 5 mm",
                         note="filtre ADC : 100 nF + 1k → coupure ≈ 1,6 kHz [calculé]")),
]:
    _C.update(_many(_refs, _entry))

_C["C2"] = {
    ("msp1",): precis_c(100, "100 µF", "ne pas augmenter", "[simulé]",
                        note="validé le 07/12/2026 : Q7 se ferme sur C2 vide à chaque réveil, 3V3 du DevKit à "
                             "3,30 V avec 100 µF contre 2,9 V avec 470 µF [simulé] ; la sérigraphie dit "
                             "« 470u/16V » sur msp1 : poser 100 µF quand même. " + POLARITE),
    ("ffp_230", "ffp_12v"): tol_c(220, 680, "220–680 µF", "≥ 16 V, Ø 8 mm, pas 3,5 mm",
                                  note="écartement des pattes à confirmer sur la pièce réelle [à vérifier]. "
                                       + POLARITE),
}

TOLERANCES: dict[str, dict] = {**_R, **_C}


# ---------------------------------------------------------------- accès
def _variants(ref: str) -> list[tuple[tuple[str, ...] | None, dict]]:
    """[(profils ou None pour « tous », entrée), …] ; None si la pièce n'est ni R ni C."""
    v = TOLERANCES[ref]
    if "classe" in v:
        return [(None, v)]
    return list(v.items())


def has_entry(ref: str) -> bool:
    return ref in TOLERANCES


def is_rc(ref: str) -> bool:
    return bool(re.fullmatch(r"[RC]\d+", ref))


def lookup(ref: str, prof: str | None = None) -> dict | None:
    """Entrée de `ref` pour le profil `prof` ; sans profil : la plus prudente (PRÉCIS d'abord)."""
    if ref not in TOLERANCES:
        return None
    vs = _variants(ref)
    if prof is None:
        return prudent(ref)
    for profs, e in vs:
        if profs is None or prof in profs:
            return e
    return None


def prudent(ref: str) -> dict:
    """Variante la plus contraignante (PRÉCIS avant TOLÉRANT), à ordre de déclaration égal."""
    vs = _variants(ref)
    for profs, e in vs:
        if e["classe"] == PRECIS:
            return e
    return vs[0][1]


def profils_label(profs) -> str:
    if profs is None:
        return ""
    if set(profs) == {"ffp_230", "ffp_12v"}:
        return "ffp5cs"
    return " / ".join(PROFIL_NOM[p] for p in profs)


def prefix(ref: str) -> str:
    """Préfixe de la description du BOM : « PRÉCIS 18k ±1 % » ou « TOLÉRANT 4,7k–22k ».

    Pour une pièce à variantes par profil, la plus prudente en tête, puis les autres.
    """
    vs = _variants(ref)
    if len(vs) == 1:
        e = vs[0][1]
        return f"{e['classe']} {e['plage']}"
    head = prudent(ref)
    ordered = sorted(vs, key=lambda pe: 0 if pe[1] is head else 1)
    return " · ".join(f"{e['classe']} {e['plage']} ({profils_label(p)})" for p, e in ordered)


def texte(e: dict) -> str:
    """Texte complet d'une entrée : classe, plage, (condition), [tag]."""
    s = f"{e['classe']} {e['plage']}"
    if e["condition"]:
        s += f" ({e['condition']})"
    return f"{s} {e['tag']}"


def column(ref: str) -> str:
    """Colonne « Tolérance / plage » de BOM.csv (variantes par profil : une par profil)."""
    vs = _variants(ref)
    if len(vs) == 1:
        e = vs[0][1]
        return texte(e) + (f" — {e['note']}" if e["note"] else "")
    head = prudent(ref)
    ordered = sorted(vs, key=lambda pe: 0 if pe[1] is head else 1)
    parts = []
    for p, e in ordered:
        parts.append(f"{profils_label(p)} : {texte(e)}" + (f" — {e['note']}" if e["note"] else ""))
    return " ‖ ".join(parts) + " ‖ fiche par profil : achats/tolerances_par_profil.csv"


def check_complete(refs) -> list[str]:
    """Repères R/C de `refs` sans entrée de tolérance (le générateur refuse de continuer)."""
    return sorted((r for r in refs if is_rc(r) and r not in TOLERANCES),
                  key=lambda r: (r[0], int(r[1:])))
