#!/usr/bin/env python3
"""Garde des tolérances des résistances et condensateurs (generator/tolerances.py, source unique).

Vérifie, sans KiCad :
  1. BOM.csv : les 59 lignes R / C (une par repère) portent « PRÉCIS … | » ou « TOLÉRANT … | » en tête
     de description et la colonne « Tolérance / plage » ; aucune autre ligne n'a de préfixe, de
     bagues ni de tolérance ; les colonnes d'origine ne sont pas décalées (la nouvelle colonne est
     la dernière) ;
  2. chaque résistance / condensateur de la BOM a une entrée de tolérance, et chaque entrée vise un
     repère de la BOM (pas d'entrée orpheline) ;
  3. profil par profil (achats/inventaire.POP) : chaque pièce posée a une entrée pour ce profil,
     chaque variante par profil vise des profils où la pièce est réellement posée, et la valeur
     posée (C2 = 100 µF sur msp1) est cohérente avec la classe : dans la plage (TOLÉRANT) ou égale à
     la valeur imposée (PRÉCIS) ; le rapport R17-19 / R14-16 reste entre 1,2 et 2,0 ;
  4. les chiffres [calculé] des notes sont refaits ici (pont écho 3,33 V, 2,2k → 3,57 V, pont VBAT
     2,2 V, filtre ADC 1,6 kHz) : une note ne peut pas dériver de la physique ;
  5. COMPOSANTS_FFP5CS.csv : les lignes « Tolérance R/C » (une par résistance / condensateur posé
     sur un profil ffp5cs) suivent generator/tolerances.py.

Usage (depuis hardware/n3-universal) :
  python3 tools/check_tolerances.py           # garde (code 1 si un point échoue)
  python3 tools/check_tolerances.py --write   # réécrit les lignes « Tolérance R/C » du CSV ffp5cs
"""
from __future__ import annotations

import csv
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSANTS = ROOT / "COMPOSANTS_FFP5CS.csv"
CAT_TOL = "Tolérance R/C"
sys.path.insert(0, str(ROOT / "achats"))
import inventaire as I  # noqa: E402  (importe aussi generator/tolerances.py)

T = I.TOL

errs: list[str] = []


def composants_rows() -> list[list[str]]:
    """Lignes « Tolérance R/C » de COMPOSANTS_FFP5CS.csv : une par R / C posé sur ffp5cs (13 champs)."""
    out = []
    for ref in sorted((r for r in I.bom if T.is_rc(r) and (r in I.POP["ffp_230"] or r in I.POP["ffp_12v"])),
                      key=I.natkey):
        profs = [p for p in ("ffp_230", "ffp_12v") if ref in I.POP[p]]
        ents = [T.lookup(ref, p) for p in profs]
        if any(e != ents[0] for e in ents):
            raise SystemExit(f"{ref} : tolérances différentes entre profils ffp5cs, à détailler")
        e = ents[0]
        pose = "230 V et 12 V" if len(profs) == 2 else T.PROFIL_NOM[profs[0]] + " seulement"
        note = T.texte(e) + (f" — {e['note']}" if e["note"] else "")
        out.append([CAT_TOL, ref, I.posed_value(profs[0], ref), I.short(I.bom[ref]["desc"]),
                    "", "", "", "", "", "", "ffp5cs " + pose, "", note])
    return out


def composants_write() -> None:
    with COMPOSANTS.open(encoding="utf-8", newline="") as f:
        keep = [r for r in csv.reader(f, delimiter=";") if not r or r[0] != CAT_TOL]
    with COMPOSANTS.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerows(keep)
        w.writerows(composants_rows())
    print(f"écrit {COMPOSANTS.name} ({len(composants_rows())} lignes « {CAT_TOL} »)")


def err(msg: str) -> None:
    errs.append(msg)


if "--write" in sys.argv:
    composants_write()

# ---------------------------------------------------------------- 1. BOM.csv
with (ROOT / "BOM.csv").open(encoding="utf-8", newline="") as f:
    reader = csv.reader(f, delimiter=";")
    header = next(reader)
    rows = list(reader)
EXPECT_HEAD = ["Refs", "Qte", "Valeur", "Empreinte", "Description", "Source", "LCSC", "Note achat",
               "Bagues", "Tolérance / plage"]
if header != EXPECT_HEAD:
    err(f"BOM.csv : en-tête {header} ≠ {EXPECT_HEAD} (la colonne ajoutée doit rester la dernière)")
n_rc = 0
seen: set[str] = set()
for r in rows:
    if len(r) != len(EXPECT_HEAD):
        err(f"BOM.csv ligne {r[0]!r} : {len(r)} colonnes au lieu de {len(EXPECT_HEAD)}")
        continue
    refs = r[0].split()
    rc = [x for x in refs if T.is_rc(x)]
    desc, bag, col = r[4], r[8], r[9]
    prefixed = desc.startswith((T.PRECIS + " ", T.TOLERANT + " ")) and " | " in desc
    if rc:
        n_rc += 1
        seen.update(rc)
        if len(rc) != len(refs):
            err(f"BOM.csv {r[0]} : mélange de repères R/C et autres")
        if not prefixed:
            err(f"BOM.csv {r[0]} : la description ne commence pas par PRÉCIS / TOLÉRANT … | …")
        elif not desc.startswith(T.prefix(rc[0]) + " | "):
            err(f"BOM.csv {r[0]} : préfixe {desc.split(' | ')[0]!r} ≠ tolerances.py {T.prefix(rc[0])!r}")
        if col != T.column(rc[0]):
            err(f"BOM.csv {r[0]} : colonne « Tolérance / plage » ≠ tolerances.py")
        if refs[0].startswith("R") and not bag:
            err(f"BOM.csv {r[0]} : colonne Bagues vide")
        if refs[0].startswith("C") and bag:
            err(f"BOM.csv {r[0]} : bagues sur un condensateur")
    else:
        if prefixed or bag or col:
            err(f"BOM.csv {r[0]} : ligne ni résistance ni condensateur avec préfixe / bagues / tolérance")
if n_rc != 59:
    err(f"BOM.csv : {n_rc} lignes R / C au lieu de 59 (si la carte a changé, mettre ce garde à jour)")

# ---------------------------------------------------------------- 2. complétude
bom_rc = {x for x in I.bom if T.is_rc(x)}
for x in sorted(bom_rc - set(T.TOLERANCES), key=I.natkey):
    err(f"{x} : dans la BOM, sans entrée dans generator/tolerances.py")
for x in sorted(set(T.TOLERANCES) - bom_rc, key=I.natkey):
    err(f"{x} : entrée de tolérance orpheline (absente de la BOM)")

# ---------------------------------------------------------------- 3. par profil


def value_of(prof: str, ref: str) -> float:
    v = I.posed_value(prof, ref)
    return T.parse_uf(v) if ref.startswith("C") else T.parse_ohms(v)


for prof in T.PROFILS:
    for ref in sorted(I.POP[prof], key=I.natkey):
        if not T.is_rc(ref) or ref not in T.TOLERANCES:
            continue
        e = T.lookup(ref, prof)
        if e is None:
            err(f"{ref} posé sur {prof} : aucune entrée de tolérance pour ce profil")
            continue
        v = value_of(prof, ref)
        if e["classe"] == T.TOLERANT:
            lo, hi = e["bornes"]
            if not (lo <= v <= hi):
                err(f"{ref} sur {prof} : valeur posée {I.posed_value(prof, ref)} hors de la plage {e['plage']}")
        else:
            if not math.isclose(v, e["valeur"], rel_tol=1e-9):
                err(f"{ref} sur {prof} : valeur posée {I.posed_value(prof, ref)} ≠ valeur imposée {e['valeur']}")
for ref, v in T.TOLERANCES.items():
    if "classe" in v:
        continue
    seen_profs: set[str] = set()
    for profs in v:
        for p in profs:
            if p in seen_profs:
                err(f"{ref} : profil {p} dans deux variantes")
            seen_profs.add(p)
            if ref not in I.POP[p]:
                err(f"{ref} : variante pour {p} où la pièce n'est pas posée")
    for p in T.PROFILS:
        if ref in I.POP[p] and p not in seen_profs:
            err(f"{ref} : profil {p} sans variante")
# rapport du pont d'écho HC-SR04 (R17-19 sur R14-16) : entre 1,2 et 2,0
for prof in ("ffp_230", "ffp_12v"):
    for hi, lo in (("R14", "R17"), ("R15", "R18"), ("R16", "R19")):
        ratio = value_of(prof, lo) / value_of(prof, hi)
        if not 1.2 <= ratio <= 2.0:
            err(f"{lo}/{hi} = {ratio:.2f} sur {prof} : hors de 1,2–2,0")

# ---------------------------------------------------------------- 4. chiffres [calculé] des notes
def near(a: float, b: float, tol: float, what: str) -> None:
    if abs(a - b) > tol:
        err(f"chiffre de note faux : {what} = {a:.3f}, la note dit {b}")


near(5.0 * 2000 / (1000 + 2000), 3.33, 0.01, "pont écho 1k/2k sous 5 V")
near(5.2 * 2200 / (1000 + 2200), 3.57, 0.01, "pont écho 1k/2,2k sous 5,2 V")
near(14.5 * 18000 / (100000 + 18000), 2.2, 0.02, "pont VBAT 100k/18k à 14,5 V")
near(1 / (2 * math.pi * 1000 * 100e-9) / 1000, 1.6, 0.05, "coupure 1k + 100 nF (kHz)")

# ---------------------------------------------------------------- 5. COMPOSANTS_FFP5CS.csv
with COMPOSANTS.open(encoding="utf-8", newline="") as f:
    got = [r for r in csv.reader(f, delimiter=";") if r and r[0] == CAT_TOL]
want = composants_rows()
if got != want:
    gm, wm = {r[1]: r for r in got}, {r[1]: r for r in want}
    bad = sorted((set(gm) ^ set(wm)) | {k for k in gm if k in wm and gm[k] != wm[k]}, key=I.natkey)
    err(f"COMPOSANTS_FFP5CS.csv : lignes « {CAT_TOL} » pas à jour ({', '.join(bad[:8])}…) : "
        "lancer python3 tools/check_tolerances.py --write")

if errs:
    print("ECHEC tolérances R / C :")
    for e in errs:
        print(" -", e)
    sys.exit(1)
print(f"OK : tolérances R / C ({n_rc} lignes de BOM, {len(bom_rc)} repères, {len(T.PROFILS)} profils, "
      "valeurs posées et chiffres des notes cohérents)")
