#!/usr/bin/env python3
"""Code des couleurs des résistances de la carte n3-universal : calcul, documents, garde.

Les bagues sont CALCULÉES à partir de la valeur (code CEI 60062), jamais saisies à la main.
Lit BOM.csv (valeurs et repères des résistances) et generator/tolerances.py (classe et plage de
chaque résistance, d'où les valeurs de remplacement de la série E12). Produit :

  COULEURS_RESISTANCES.md          tableau de lecture, mode d'emploi, valeurs de la carte
                                   (4 bagues 5 % et 5 bagues 1 %), valeurs de remplacement ;
  exports/couleurs-resistances.svg planche A4 imprimable : vraies couleurs ET noms écrits en
                                   toutes lettres (daltonisme, impression en gris) ;
  (et, via achats/classeur.py, la feuille « Code couleurs » de l'Excel d'achats).

Usage (depuis hardware/n3-universal) :
  python3 tools/couleurs_resistances.py           # régénère le .md et le .svg
  python3 tools/couleurs_resistances.py --check   # garde CI : décodage, colonne Bagues du BOM,
                                                  # documents à jour ; code 1 sinon

Le --check décode les bagues produites et retrouve la valeur d'origine pour toutes les valeurs
du BOM et toutes les valeurs E12 listées ; il échoue si une valeur du BOM n'est pas encodable
en 4 bagues, ou si le calcul s'écarte du tableau de référence ATTENDU (recopié de la demande
d'Oliv, indépendant du code de calcul).
"""
from __future__ import annotations

import csv
import re
import sys
import textwrap
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "generator"))
import tolerances as T  # noqa: E402

MD_OUT = ROOT / "COULEURS_RESISTANCES.md"
SVG_OUT = ROOT / "exports" / "couleurs-resistances.svg"

# ---------------------------------------------------------------- code des couleurs
# nom, chiffre (None si la couleur n'est pas un chiffre), exposant du multiplicateur,
# tolérance (texte, None si aucune), couleur d'affichage, texte lisible sur cette couleur.
COULEURS = [
    ("noir",    0,    0,  None,        "#161616", "#FFFFFF"),
    ("marron",  1,    1,  "±1 %",      "#7B4A1E", "#FFFFFF"),
    ("rouge",   2,    2,  "±2 %",      "#D62828", "#FFFFFF"),
    ("orange",  3,    3,  None,        "#F77F00", "#000000"),
    ("jaune",   4,    4,  None,        "#F4C300", "#000000"),
    ("vert",    5,    5,  "±0,5 %",    "#2E8B3E", "#FFFFFF"),
    ("bleu",    6,    6,  "±0,25 %",   "#1D4ED8", "#FFFFFF"),
    ("violet",  7,    7,  "±0,1 %",    "#7E3FA8", "#FFFFFF"),
    ("gris",    8,    8,  "±0,05 %",   "#8D8D8D", "#000000"),
    ("blanc",   9,    9,  None,        "#FFFFFF", "#000000"),
    ("or",      None, -1, "±5 %",      "#C9A227", "#000000"),
    ("argent",  None, -2, "±10 %",     "#C0C0C0", "#000000"),
]
NOM = [c[0] for c in COULEURS]
HEX = {c[0]: c[4] for c in COULEURS}
INK = {c[0]: c[5] for c in COULEURS}
DIGIT_COLOR = {c[1]: c[0] for c in COULEURS if c[1] is not None}
MULT_COLOR = {c[2]: c[0] for c in COULEURS}
TOL_COLOR = {c[3]: c[0] for c in COULEURS if c[3]}
DIGIT_OF = {c[0]: c[1] for c in COULEURS if c[1] is not None}
MULT_OF = {c[0]: c[2] for c in COULEURS}
TOL_OF = {c[0]: c[3] for c in COULEURS if c[3]}

TOL_4 = "±5 %"    # stock actuel : 1/4 W, 5 % -> 4 bagues, tolérance or
TOL_5 = "±1 %"    # résistance à 1 % -> 5 bagues, tolérance marron

E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)

# Tableau de référence (demande d'Oliv, §5) — INDÉPENDANT du code de calcul : sert de test.
ATTENDU = {
    220: ("rouge-rouge-marron-or", "rouge-rouge-noir-noir-marron"),
    470: ("jaune-violet-marron-or", "jaune-violet-noir-noir-marron"),
    1000: ("marron-noir-rouge-or", "marron-noir-noir-marron-marron"),
    2000: ("rouge-noir-rouge-or", "rouge-noir-noir-marron-marron"),
    4700: ("jaune-violet-rouge-or", "jaune-violet-noir-marron-marron"),
    10000: ("marron-noir-orange-or", "marron-noir-noir-rouge-marron"),
    18000: ("marron-gris-orange-or", "marron-gris-noir-rouge-marron"),
    100000: ("marron-noir-jaune-or", "marron-noir-noir-orange-marron"),
}


def _frac(ohms) -> Fraction:
    return Fraction(str(ohms)) if not isinstance(ohms, Fraction) else ohms


def bagues(ohms, n: int = 4) -> list[str]:
    """Bagues (noms de couleurs, de gauche à droite) d'une résistance de `ohms` ohms.

    n = 4 : 2 chiffres, multiplicateur, tolérance or (±5 %).
    n = 5 : 3 chiffres, multiplicateur, tolérance marron (±1 %).
    Lève ValueError si la valeur n'est pas exactement représentable.
    """
    if n not in (4, 5):
        raise ValueError("n doit valoir 4 ou 5")
    nd = n - 2
    v = _frac(ohms)
    if v <= 0:
        raise ValueError(f"valeur non positive : {ohms}")
    for e in range(-2, 10):
        m = v / Fraction(10) ** e
        if m.denominator == 1 and 10 ** (nd - 1) <= m < 10 ** nd and e in MULT_COLOR:
            digits = [DIGIT_COLOR[int(c)] for c in str(int(m))]
            tol = "or" if n == 4 else "marron"
            return digits + [MULT_COLOR[e], tol]
    raise ValueError(f"{ohms} Ω n'est pas encodable en {n} bagues")


def decode(bands: list[str]) -> tuple[Fraction, str]:
    """(ohms, tolérance) lus sur une liste de 4 ou 5 bagues."""
    if len(bands) not in (4, 5):
        raise ValueError("4 ou 5 bagues attendues")
    *dig, mult, tol = bands
    m = int("".join(str(DIGIT_OF[c]) for c in dig))
    return Fraction(m) * Fraction(10) ** MULT_OF[mult], TOL_OF[tol]


def tiret(bands: list[str]) -> str:
    return "-".join(bands)


# ---------------------------------------------------------------- formats
def ohms_txt(v) -> str:
    """4700 -> '4,7 kΩ', 470 -> '470 Ω', 100000 -> '100 kΩ'."""
    v = float(v)
    for div, suf in ((1e6, "MΩ"), (1e3, "kΩ")):
        if v >= div:
            return f"{v / div:g}".replace(".", ",") + " " + suf
    return f"{v:g}".replace(".", ",") + " Ω"


def compress_refs(refs: list[str]) -> str:
    """['R1','R2','R3','R4','R28'] -> 'R1-R4, R28' (suites de 3 repères ou plus abrégées)."""
    def split(r):
        head = r.rstrip("0123456789")
        return head, int(r[len(head):])
    items = sorted(set(refs), key=split)
    out, i = [], 0
    while i < len(items):
        j = i
        while (j + 1 < len(items) and split(items[j + 1])[0] == split(items[i])[0]
               and split(items[j + 1])[1] == split(items[j])[1] + 1):
            j += 1
        if j - i >= 2:
            out.append(f"{items[i]}-{items[j]}")
        else:
            out += items[i:j + 1]
        i = j + 1
    return ", ".join(out)


# ---------------------------------------------------------------- données depuis BOM + tolérances
def bom_resistances() -> dict[str, float]:
    """{repère: ohms} des résistances de BOM.csv."""
    res = {}
    with (ROOT / "BOM.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            for ref in row["Refs"].split():
                if re.fullmatch(r"R\d+", ref):
                    res[ref] = T.parse_ohms(row["Valeur"])
    return res


def valeurs_carte(res: dict[str, float]) -> list[dict]:
    """Une ligne par valeur du BOM : valeur, bagues 4 et 5, repères."""
    by_val: dict[float, list[str]] = {}
    for ref, v in res.items():
        by_val.setdefault(v, []).append(ref)
    rows = []
    for v in sorted(by_val):
        rows.append(dict(ohms=v, texte=ohms_txt(v), b4=bagues(v, 4), b5=bagues(v, 5),
                         refs=sorted(by_val[v], key=lambda r: int(r[1:]))))
    return rows


def e12_dans(lo: float, hi: float) -> list[float]:
    out = []
    for k in range(-1, 8):
        for b in E12:
            v = Fraction(b) * Fraction(10) ** k
            if Fraction(str(lo)) <= v <= Fraction(str(hi)):
                out.append(float(v))
    return sorted(set(out))


def remplacements(res: dict[str, float]) -> list[dict]:
    """Groupes (classe, plage) de résistances, avec les valeurs E12 de remplacement (TOLÉRANT)
    ou la seule valeur imposée (PRÉCIS). Variantes par profil dépliées."""
    groups: dict[tuple, dict] = {}
    for ref in sorted(res, key=lambda r: int(r[1:])):
        e = T.TOLERANCES[ref]
        variants = [(None, e)] if "classe" in e else list(e.items())
        for profs, ent in variants:
            key = (ent["classe"], ent["plage"], ent["condition"], res[ref], profs, ent["tag"],
                   tuple(ent["bornes"]) if ent["bornes"] else None)
            g = groups.setdefault(key, dict(classe=ent["classe"], plage=ent["plage"],
                                            condition=ent["condition"], nominal=res[ref],
                                            profs=profs, tag=ent["tag"], bornes=ent["bornes"],
                                            valeur=ent["valeur"], note=ent["note"], refs=[]))
            g["refs"].append(ref)
    out = list(groups.values())
    for g in out:
        if g["classe"] == T.TOLERANT and g["bornes"] and g["bornes"][1] < 1e8:
            g["liste"] = [(v, bagues(v, 4)) for v in e12_dans(*g["bornes"])]
        elif g["classe"] == T.TOLERANT:
            g["liste"] = None          # « toute valeur » : résistance hors circuit
        else:
            v = g["valeur"]
            g["liste"] = [(v, bagues(v, 4))]
            if "1 %" in g["plage"]:
                g["liste_1pc"] = [(v, bagues(v, 5))]
    out.sort(key=lambda g: (g["nominal"], g["classe"] != T.PRECIS, int(g["refs"][0][1:])))
    return out


# ---------------------------------------------------------------- Markdown
def build_md() -> str:
    res = bom_resistances()
    cartes = valeurs_carte(res)
    remp = remplacements(res)
    L: list[str] = []
    add = L.append
    add("# Code des couleurs des résistances — n3-universal rev 0.3.0")
    add("")
    add("> **Généré** par `tools/couleurs_resistances.py` à partir de `BOM.csv` et de "
        "`generator/tolerances.py` : ne pas éditer à la main (la garde `--check` de la CI échoue si ce "
        "fichier n'est pas à jour). Les bagues sont **[calculé]es** selon le code CEI 60062, jamais "
        "saisies. Planche imprimable : [`exports/couleurs-resistances.svg`](exports/couleurs-resistances.svg) "
        "(A4, vraies couleurs et noms écrits en toutes lettres). Même contenu dans l'Excel d'achats, "
        "feuille « Code couleurs ».")
    add("")
    add("## 1. Tableau de lecture")
    add("")
    add("| Couleur | Chiffre | Multiplicateur | Tolérance |")
    add("|---|---|---|---|")
    for nom, dig, e, tol, _, _ in COULEURS:
        mult = "×" + {-2: "0,01", -1: "0,1", 0: "1", 1: "10", 2: "100", 3: "1 k", 4: "10 k", 5: "100 k",
                      6: "1 M", 7: "10 M", 8: "100 M", 9: "1 G"}[e]
        add(f"| {nom} | {'—' if dig is None else dig} | {mult} | {tol or '—'} |")
    add("")
    add("## 2. Mode d'emploi en trois lignes")
    add("")
    add("1. Tenir la résistance avec la bague de **tolérance** (or, un peu plus écartée des autres) "
        "**à droite**, et lire de **gauche à droite**.")
    add("2. **4 bagues** = 2 chiffres, multiplicateur, tolérance. **5 bagues** = 3 chiffres, "
        "multiplicateur, tolérance. Le stock actuel (1/4 W, 5 %) a **4 bagues** ; les résistances "
        "à 1 % ont **5 bagues**.")
    add("3. **Vérification conseillée : mesurer au multimètre en mode ohm** avant de souder "
        "(marron et rouge, orange et rouge se confondent sous un mauvais éclairage).")
    add("")
    add("## 3. Valeurs de la carte")
    add("")
    add("Une ligne par valeur du BOM. 4 bagues = stock actuel (5 %) ; 5 bagues = résistance à 1 %.")
    add("")
    add("| Valeur | 4 bagues (5 %) | 5 bagues (1 %) | Références |")
    add("|---|---|---|---|")
    for r in cartes:
        add(f"| {r['texte']} | {tiret(r['b4'])} | {tiret(r['b5'])} | {compress_refs(r['refs'])} |")
    add("")
    add("## 4. Valeurs de remplacement")
    add("")
    add("Pour une résistance **TOLÉRANTE**, toutes les valeurs de la série **E12** de la plage "
        "conviennent (4 bagues, 5 %). Pour une résistance **PRÉCISE**, une seule valeur : celle "
        "imposée. Les plages sont **[estimé]es** sauf mention dans la colonne Tag ; classes et notes : "
        "`generator/tolerances.py`, colonne « Tolérance / plage » de `BOM.csv`.")
    add("")
    add("| Références | Posée | Classe et plage | Valeurs possibles (4 bagues, 5 %) | Tag |")
    add("|---|---|---|---|---|")
    for g in remp:
        refs = compress_refs(g["refs"])
        if g["profs"]:
            refs += f" ({T.profils_label(g['profs'])})"
        cl = f"**{g['classe']}** {g['plage']}" + (f" ({g['condition']})" if g["condition"] else "")
        if g["liste"] is None:
            vals = "n'importe laquelle : hors circuit sur ce profil"
        else:
            vals = "<br>".join(f"{ohms_txt(v)} : {tiret(b)}" for v, b in g["liste"])
            if g.get("liste_1pc"):
                vals += "<br>5 bagues (1 %) : " + " ; ".join(tiret(b) for v, b in g["liste_1pc"])
        add(f"| {refs} | {ohms_txt(g['nominal'])} | {cl} | {vals} | {g['tag']} |")
    add("")
    add("## 5. Condensateurs : rappels")
    add("")
    add("- Un condensateur **électrolytique** (C1, C2, C5, C11, C12, C14) a un sens de pose imposé : "
        "bande ou patte courte = moins, le + est sérigraphié sur la carte. Ce n'est pas une plage.")
    add("- Sur un condensateur céramique, « 104 » signifie 100 nF (10 × 10⁴ pF) **[à vérifier]** sur la "
        "pièce d'Oliv.")
    add("- Plages et conditions (tension minimale, diamètre, pas) des condensateurs : colonne "
        "« Tolérance / plage » de `BOM.csv`.")
    add("")
    return "\n".join(L)


# ---------------------------------------------------------------- SVG (A4 portrait, unités en mm)
W, H = 210, 297
FONT = "Arial, Helvetica, sans-serif"


def _t(x, y, s, size=3.2, anchor="start", weight="normal", fill="#000000", italic=False):
    st = ' font-style="italic"' if italic else ""
    return (f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size:g}" '
            f'text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"{st}>{escape(s)}</text>')


def _resistor(x, y, bands: list[str], n: int) -> list[str]:
    """Dessin d'une résistance à n bagues ; (x, y) = centre-gauche des fils. Longueur 62 mm."""
    out = []
    body_x, body_w, body_h = x + 11, 40, 11
    out.append(f'<line x1="{x:g}" y1="{y:g}" x2="{x + 62:g}" y2="{y:g}" stroke="#777777" stroke-width="1.1"/>')
    out.append(f'<rect x="{body_x:g}" y="{y - body_h / 2:g}" width="{body_w:g}" height="{body_h:g}" rx="4" '
               f'fill="#E3C79A" stroke="#8A6B3A" stroke-width="0.4"/>')
    # positions des bagues : chiffres + multiplicateur groupés à gauche, tolérance écartée à droite
    k = n - 1   # nombre de bagues du groupe de gauche
    step = 5.0 if n == 5 else 5.6
    start = body_x + 6
    xs = [start + i * step for i in range(k)] + [body_x + body_w - 7]
    for i, (c, bx) in enumerate(zip(bands, xs)):
        edge = "#555555" if c in ("blanc", "argent", "or") else "none"
        out.append(f'<rect x="{bx:g}" y="{y - body_h / 2:g}" width="2.6" height="{body_h:g}" fill="{HEX[c]}" '
                   f'stroke="{edge}" stroke-width="0.25"/>')
        out.append(_t(bx + 1.3, y - body_h / 2 - 1.1, str(i + 1), 2.4, "middle", "bold", "#444444"))
    return out


def build_svg() -> str:
    res = bom_resistances()
    cartes = valeurs_carte(res)
    o: list[str] = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">')
    o.append(f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>')
    o.append(_t(10, 14, "Code des couleurs des résistances — carte n3-universal rev 0.3.0", 5.2, weight="bold"))
    sous_titre = ("Planche à imprimer. Les noms des couleurs sont écrits en toutes lettres : ne pas se fier à la "
                  "couleur seule (daltonisme, impression en gris). Généré par tools/couleurs_resistances.py.")
    for k, ln in enumerate(textwrap.wrap(sous_titre, 125)):
        o.append(_t(10, 19.5 + k * 3.6, ln, 2.7, fill="#444444"))
    # --- tableau de lecture : 12 colonnes
    x0, y0, cw = 10, 31, 190 / 12
    o.append(_t(10, y0 - 1.5, "Tableau de lecture", 3.8, weight="bold"))
    mult_txt = {-2: "×0,01", -1: "×0,1", 0: "×1", 1: "×10", 2: "×100", 3: "×1 k", 4: "×10 k", 5: "×100 k",
                6: "×1 M", 7: "×10 M", 8: "×100 M", 9: "×1 G"}
    for i, (nom, dig, e, tol, _, _) in enumerate(COULEURS):
        cx = x0 + i * cw
        o.append(f'<rect x="{cx:g}" y="{y0:g}" width="{cw - 0.8:g}" height="9" fill="{HEX[nom]}" '
                 f'stroke="#555555" stroke-width="0.25"/>')
        o.append(_t(cx + (cw - 0.8) / 2, y0 + 5.7, nom, 3.1, "middle", "bold", INK[nom]))
        for j, txt in enumerate(("—" if dig is None else str(dig), mult_txt[e], tol or "—")):
            o.append(f'<rect x="{cx:g}" y="{y0 + 9.4 + j * 5.2:g}" width="{cw - 0.8:g}" height="5" '
                     f'fill="none" stroke="#999999" stroke-width="0.2"/>')
            o.append(_t(cx + (cw - 0.8) / 2, y0 + 13.1 + j * 5.2, txt, 2.9, "middle"))
    o.append(_t(10, y0 + 27.6, "Lignes sous les couleurs : chiffre · multiplicateur · tolérance.", 2.5,
                fill="#444444", italic=True))
    # --- mode d'emploi
    yy = y0 + 34
    o.append(_t(10, yy, "Mode d'emploi", 3.8, weight="bold"))
    ligne = 0
    for texte in (
        "1. Tenir la résistance avec la bague de tolérance (or, un peu plus écartée) à droite ; lire de gauche à droite.",
        "2. 4 bagues = 2 chiffres, multiplicateur, tolérance. 5 bagues = 3 chiffres, multiplicateur, tolérance. "
        "Stock actuel (1/4 W, 5 %) : 4 bagues ; résistances à 1 % : 5 bagues.",
        "3. Vérification conseillée : mesurer au multimètre en mode ohm (marron et rouge, orange et rouge se "
        "confondent sous un mauvais éclairage).",
    ):
        for k, ln in enumerate(textwrap.wrap(texte, 118, subsequent_indent="    ")):
            o.append(_t(10, yy + 5 + ligne * 4.2, ln, 2.9))
            ligne += 1
    # --- valeurs de la carte
    yv = yy + 29
    o.append(_t(10, yv, "Valeurs de la carte (une ligne par valeur du BOM)", 3.8, weight="bold"))
    o.append(_t(60, yv + 6.3, "4 bagues — stock actuel (5 %)", 3.0, weight="bold"))
    o.append(_t(138, yv + 6.3, "5 bagues — résistance à 1 %", 3.0, weight="bold"))
    row_h = (H - 12 - (yv + 9)) / len(cartes)
    for i, r in enumerate(cartes):
        ytop = yv + 9 + i * row_h
        o.append(f'<line x1="10" y1="{ytop:g}" x2="200" y2="{ytop:g}" stroke="#BBBBBB" stroke-width="0.2"/>')
        o.append(_t(10, ytop + 7.5, r["texte"], 5.6, weight="bold"))
        refs = compress_refs(r["refs"])
        # retour à la ligne des repères (≈ 24 caractères par ligne)
        words, line, lines = refs.split(", "), "", []
        for w in words:
            if len(line) + len(w) + 2 > 24:
                lines.append(line.rstrip(", "))
                line = ""
            line += w + ", "
        lines.append(line.rstrip(", "))
        for k, ln in enumerate(lines[:4]):
            o.append(_t(10, ytop + 11.6 + k * 3.1, ln, 2.4, fill="#444444"))
        cy = ytop + row_h * 0.42
        for xdraw, bands, n in ((50, r["b4"], 4), (128, r["b5"], 5)):
            o += _resistor(xdraw, cy, bands, n)
            o.append(_t(xdraw + 31, cy + 10.4, " · ".join(bands), 2.9, "middle", "bold"))
    o.append(f'<line x1="10" y1="{H - 12:g}" x2="200" y2="{H - 12:g}" stroke="#BBBBBB" stroke-width="0.2"/>')
    o.append(_t(10, H - 7, "Les chiffres 1 à 4 (ou 5) au-dessus des bagues donnent l'ordre de lecture. "
                "Valeurs de remplacement (série E12) : COULEURS_RESISTANCES.md §4.", 2.5, fill="#444444"))
    o.append("</svg>")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------- garde
def check() -> list[str]:
    errs: list[str] = []
    res = bom_resistances()
    # 1. toutes les valeurs du BOM sont encodables en 4 bagues et se relisent
    vals = set(res.values())
    for v in sorted(vals):
        try:
            for n, tolx in ((4, TOL_4), (5, TOL_5)):
                b = bagues(v, n)
                back, tol = decode(b)
                if back != _frac(v) or tol != tolx:
                    errs.append(f"{ohms_txt(v)} : {n} bagues {tiret(b)} se relit {back} Ω {tol}")
        except ValueError as ex:
            errs.append(f"valeur du BOM non encodable : {ex}")
    # 2. valeurs E12 de remplacement : aller-retour, et dans la plage
    for g in remplacements(res):
        for v, b in (g["liste"] or []):
            back, _ = decode(b)
            if back != _frac(v):
                errs.append(f"E12 {ohms_txt(v)} : {tiret(b)} se relit {back} Ω")
            if g["bornes"] and not (g["bornes"][0] <= v <= g["bornes"][1]):
                errs.append(f"E12 {ohms_txt(v)} hors de la plage {g['plage']}")
        if g["classe"] == T.TOLERANT and g["liste"] is not None and not g["liste"]:
            errs.append(f"plage {g['plage']} : aucune valeur E12")
    # 3. tableau de référence (recopié de la demande, indépendant du calcul)
    for v, (a4, a5) in ATTENDU.items():
        if tiret(bagues(v, 4)) != a4 or tiret(bagues(v, 5)) != a5:
            errs.append(f"{ohms_txt(v)} : calcul {tiret(bagues(v, 4))} / {tiret(bagues(v, 5))} ≠ attendu {a4} / {a5}")
    missing = sorted(set(ATTENDU) - vals)
    extra = sorted(vals - set(ATTENDU))
    if missing or extra:
        errs.append(f"valeurs du BOM ≠ tableau de référence : manquantes {missing}, en plus {extra} "
                    "(compléter ATTENDU dans couleurs_resistances.py)")
    # 4. colonne « Bagues » de BOM.csv
    with (ROOT / "BOM.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            for ref in row["Refs"].split():
                if re.fullmatch(r"R\d+", ref):
                    want = tiret(bagues(T.parse_ohms(row["Valeur"]), 4))
                    if row.get("Bagues") != want:
                        errs.append(f"BOM.csv {ref} : colonne Bagues {row.get('Bagues')!r} ≠ {want!r}")
                elif re.fullmatch(r"C\d+", ref) and row.get("Bagues"):
                    errs.append(f"BOM.csv {ref} : un condensateur n'a pas de bagues")
    # 5. documents à jour
    for path, txt in ((MD_OUT, build_md()), (SVG_OUT, build_svg())):
        if not path.exists() or path.read_text(encoding="utf-8") != txt:
            errs.append(f"{path.relative_to(ROOT)} pas à jour (relancer tools/couleurs_resistances.py)")
    return errs


def main() -> int:
    if "--check" in sys.argv:
        errs = check()
        if errs:
            print("ECHEC code des couleurs :")
            for e in errs:
                print(" -", e)
            return 1
        res = bom_resistances()
        print(f"OK : code des couleurs ({len(set(res.values()))} valeurs du BOM en 4 et 5 bagues, "
              f"{sum(len(g['liste'] or []) for g in remplacements(res))} valeurs E12 relues, documents à jour)")
        return 0
    MD_OUT.write_text(build_md(), encoding="utf-8")
    SVG_OUT.parent.mkdir(parents=True, exist_ok=True)
    SVG_OUT.write_text(build_svg(), encoding="utf-8")
    print(f"écrit {MD_OUT.name} et {SVG_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
