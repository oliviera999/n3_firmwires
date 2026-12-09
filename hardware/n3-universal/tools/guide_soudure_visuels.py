#!/usr/bin/env python3
"""Visuels et listes des guides de soudure n3-universal (rev 0.3.0), par profil.

Une seule source pour la pose : `achats/inventaire.py` (`POP`, `VALUE_BY_PROFILE`,
`JUMPER_STATE`), la même que la liste d'achats et les vues Fritzing. Aucune liste de pièces
n'est tenue ici : les étapes sont une règle par famille de composants (empreinte), alignée sur
la liste d'étapes des guides rédigés (prompt 1, guide msp1 du 07/12/2026).

Deux parties :

1. Métadonnées (pur Python, sans KiCad, vérifiées en CI par `--check`) :
   `exports/guide-soudure/<profil>/etapes.json` et `etapes.csv` — par étape, références,
   valeurs (valeur posée du profil, pas la BOM brute : C2 = 100 µF sur msp1), quantités,
   polarité (pastille 1 et son net lus dans le .kicad_pcb), hauteur [estimé], pièces à poser
   avant une voisine plus haute, pièces qui touchent à l'alimentation, modèle 3D utilisé, et pour
   chaque résistance / condensateur : `classe` (PRÉCIS / TOLÉRANT), `plage`, `bagues` (résistances),
   lues dans generator/tolerances.py.
   `exports/guide-soudure/INDEX.md` : index lisible des images par étape.

2. Rendus (`--render`, KiCad 10 `kicad-cli pcb render`) : une copie du .kicad_pcb par état de
   pose (les pièces non posées perdent leur modèle 3D, leurs pastilles restent visibles), deux
   rendus de même caméra par étape (avec / sans les pièces de l'étape) ; leur différence donne
   la silhouette exacte des pièces de l'étape, gardées en couleur, le reste passe en gris.
   Repères dessinés par-dessus avec Pillow (références, cadre orange des pièces polarisées,
   marque de polarité). Plus : ouverture, « à reprendre » par étape (emplacements en
   pointillé), planche de polarité, contrôles, carte terminée (dessus + perspective) et un
   fichier 3D GLB par profil.

Modèles 3D : le .kicad_pcb source pointe vers `${KICAD8_3DMODEL_DIR}/….wrl` (absents de la
bibliothèque KiCad 10, qui ne livre que du .step) et vers un modèle de bornier qui n'existe dans
aucune bibliothèque KiCad. Le script corrige **dans sa copie seulement** (le PCB source, les
gerbers et la BOM ne bougent pas) : .step de la bibliothèque KiCad 10.0.8, bornier remplacé par
le Phoenix MKDS-1,5 au même pas (substitut, signalé), DevKit en modèle simplifié généré ici.
Les modèles viennent de `KICAD10_3DMODEL_DIR` s'il existe, sinon d'un cache téléchargé depuis
gitlab.com/kicad/libraries/kicad-packages3D (étiquette 10.0.8, licence CC-BY-SA 4.0 avec
exception d'usage dans les conceptions).

Usage :
    python3 tools/guide_soudure_visuels.py                 # métadonnées + index
    python3 tools/guide_soudure_visuels.py --check         # garde CI (rien n'est écrit)
    python3 tools/guide_soudure_visuels.py --render        # + images et GLB, 4 profils
    python3 tools/guide_soudure_visuels.py --render --profile msp1 --steps 1,7
    python3 tools/guide_soudure_visuels.py --reprendre msp1:R20   # vue d'une pièce à reprendre
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # hardware/n3-universal
sys.path.insert(0, str(HERE / "achats"))
sys.path.insert(0, str(HERE / "fritzing"))
import inventaire as inv                                  # noqa: E402
from kicad_pcb_geom import load_edge, load_footprints     # noqa: E402

PCB = HERE / "kicad" / "n3-universal.kicad_pcb"
OUT = HERE / "exports" / "guide-soudure"

# Dossiers de sortie (mêmes suffixes que les vues Fritzing)
PROFILE_DIR = OrderedDict([("msp1", "msp1"), ("n3pp", "n3pp"),
                           ("ffp_230", "ffp5cs-230v"), ("ffp_12v", "ffp5cs-12v")])
PROFILE_LABEL = {"msp1": "msp1", "n3pp": "n3pp", "ffp_230": "ffp5cs 230 V", "ffp_12v": "ffp5cs 12 V"}

# ------------------------------------------------------------------ étapes (liste commune)
# Liste du prompt 1 (guide msp1, 07/12/2026) : c'est elle qui numérote les images.
STEPS = OrderedDict([
    (1, ("resistances-diodes", "Résistances et diodes")),
    (2, ("condensateurs-ceramiques", "Condensateurs céramiques 100 nF")),
    (3, ("barrettes", "Barrettes, embases de cavaliers et supports femelles")),
    (4, ("q8-points-de-test", "Transistor Q8 et points de test")),
    (5, ("borniers", "Borniers à vis")),
    (6, ("to220", "Q7, Q12, U1 (boîtiers TO-220)")),
    (7, ("electrolytiques", "Condensateurs électrolytiques")),
    (8, ("devkit-cavaliers-entretoises", "Supports du DevKit, cavaliers, entretoises")),
])
# Pièces dont l'étape n'est pas fixée par le guide msp1 (absentes de msp1) : proposition.
STEP_PROPOSEE = {"LED5": "étape 4 proposée (petite pièce polarisée, avec Q8) — à trancher avec le prompt 1",
                 "J2": "étape 5 (avec les borniers) — à confirmer par les guides n3pp / ffp5cs 230 V"}


def fam(ref):
    return re.match(r"[A-Z]+", ref).group()


def step_of(ref):
    p, fp = fam(ref), inv.bom[ref]["fp"]
    if p in ("R", "D"):
        return 1
    if p == "C" and fp.startswith("C_Disc"):
        return 2
    if p == "JP" or (p == "J" and fp.startswith(("PinHeader", "PinSocket"))):
        return 3
    if p in ("TP", "LED") or ref == "Q8":
        return 4
    if p == "J":
        return 5
    if p in ("Q", "U"):
        return 6
    if p == "C":
        return 7
    if p in ("A", "H"):
        return 8
    raise KeyError(ref)


# ------------------------------------------------------------------ propriétés physiques
# Hauteur au-dessus de la carte, pièce posée à plat [estimé] (dessins des modèles KiCad et
# fiches usuelles ; à remplacer par des mesures quand Oliv aura les pièces).
def height_mm(ref):
    fp = inv.bom[ref]["fp"]
    table = [
        ("R_Axial", 2.5), ("D_DO-35", 2.0), ("D_DO-201AD", 5.5), ("D_DO-41_SOD81_P5.08mm_Vertical", 9.0),
        ("C_Disc", 7.0), ("TestPoint", 3.0), ("PinHeader", 8.5), ("PinSocket", 8.5),
        ("TO-92", 7.5), ("TO-220", 19.0), ("LED_D5.0mm", 8.6), ("CP_Radial_D5.0mm", 11.0),
        ("CP_Radial_D6.3mm", 11.0), ("CP_Radial_D8.0mm", 11.5), ("CP_Radial_D10.0mm", 16.0),
        ("TerminalBlock", 10.0), ("BarrelJack", 11.0), ("ESP32_DevKitC", 8.5), ("MountingHole", 0.0),
    ]
    for k, h in table:
        if fp.startswith(k):
            return h
    raise KeyError(fp)


def display_value(prof, ref):
    aid = inv.VALUE_BY_PROFILE.get((prof, ref))
    if aid:  # ex. C_100u16 -> 100u/16V
        m = re.fullmatch(r"C_(\d+)(u|n)(\d+)", aid)
        return f"{m.group(1)}{m.group(2)}/{m.group(3)}V" if m else aid
    return inv.bom[ref]["value"]


# Marque de polarité : pastille 1 du .kicad_pcb (nets vérifiés par `polarity_checks`).
def polarity(ref, fp):
    p, name = fam(ref), inv.bom[ref]["fp"]
    if p == "C" and name.startswith("CP_"):
        return dict(type="condensateur polarisé", pad1="+",
                    marque=f"bande « − » du boîtier côté pastille 2 (ronde) ; pastille 1 = + ({pad1_shape(ref)}, « + » sérigraphié)")
    if p == "D":
        return dict(type="diode", pad1="K",
                    marque=f"bague (cathode) côté pastille 1 ({pad1_shape(ref)}) ; repère K sérigraphié")
    if p == "LED":
        return dict(type="LED", pad1="K", marque=f"méplat et patte courte = cathode, côté pastille 1 ({pad1_shape(ref)})")
    if name.startswith("TO-92"):
        return dict(type="transistor TO-92", pad1="C", marque="face plate imprimée vers la sérigraphie ; broches C B E de gauche à droite")
    if name.startswith("TO-220"):
        pins = "GND OUT IN" if ref.startswith("U") else "G D S"
        return dict(type="boîtier TO-220", pad1=pins.split()[0],
                    marque=f"languette métallique du côté de la bande étroite du rectangle sérigraphié (double trait) ; broches {pins}")
    if name.startswith("TerminalBlock") or name.startswith("BarrelJack"):
        return dict(type="orientation", pad1="1", marque="entrée des fils vers le bord de la carte")
    if p == "A":
        return dict(type="orientation", pad1="1", marque="DevKit : antenne vers le haut, USB vers le bas (sérigraphie)")
    return None


ALIM_COMMUN = ({"R34", "R48", "R35", "R57", "D5", "D12", "JP1", "JP22", "Q8", "Q7", "Q12", "U1",
                "C1", "C11", "C12", "C14"} | {f"TP{i}" for i in range(1, 5)})
# Entrées et chaîne propre au profil (guide commun §8 du prompt 1 pour msp1 ; autres profils
# déduits du README / ALIMENTATION.md — [à valider par Oliv]).
ALIM_PROFIL = {"msp1": {"J1"}, "n3pp": {"J2"}, "ffp_230": {"J1", "J2"},
               "ffp_12v": {"J26", "J36", "J37", "Q11", "R40", "D9", "D8", "C5"}}
ALIM_NOTE = {"ffp_230": "J1 ou J2 : seulement celle des deux qui reçoit le bloc 5 V",
             "n3pp": "J2 (jack du chargeur) ; J1 seulement s'il sert d'entrée de secours"}


def model_status(ref):
    name = inv.bom[ref]["fp"]
    if name.startswith("TerminalBlock"):
        return "substitut : bornier Phoenix MKDS-1,5 au pas de 5,08 mm (aucun modèle KF301/KF128 dans KiCad) — forme approchée [à vérifier sur pièce]"
    if name.startswith("ESP32_DevKitC"):
        return "supports 1×19 de la bibliothèque KiCad ; DevKit en modèle simplifié (boîte) sur la vue finale"
    if name.startswith("D_DO-35_SOD-123"):
        return "variante traversante DO-35 (modèle D_DO-35_SOD27 de KiCad) ; la variante CMS SOD-123 n'est pas dessinée"
    if name.startswith(("TestPoint", "MountingHole")):
        return "aucun modèle (boucle de fil / trou)"
    if inv.bom[ref]["fp"] == "CP_Radial_D8.0mm_P3.50mm" and ref == "C2":
        return "bibliothèque KiCad 10.0.8 ; boîtier de 8 mm dessiné (la pièce de 100 µF est souvent plus petite) [à vérifier]"
    return "bibliothèque KiCad 10.0.8 (.step)"


# ------------------------------------------------------------------ géométrie, nets
_FPS = None


def fps():
    global _FPS
    if _FPS is None:
        _FPS = load_footprints(PCB)
    return _FPS


_PADS = None


def pads_info():
    """{ref: {pad: (forme, net)}} (première pastille traversante de chaque numéro)."""
    global _PADS
    if _PADS is not None:
        return _PADS
    s = PCB.read_text(encoding="utf-8")
    out = {}
    for part in re.split(r"\n\t\(footprint ", s)[1:]:
        m = re.search(r'\(property "Reference" "([^"]+)"', part)
        if not m:
            continue
        d = {}
        for num, kind, shape, net in re.findall(r'\(pad "([^"]*)" (\w+) (\w+).*?\(net (?:\d+ )?"([^"]*)"\)', part, re.S):
            if kind == "thru_hole":
                d.setdefault(num, (shape, net))
        out[m.group(1)] = d
    _PADS = out
    return out


def pad_nets():
    return {r: {k: v[1] for k, v in d.items()} for r, d in pads_info().items()}


SHAPE_FR = {"rect": "carrée", "roundrect": "carrée à coins arrondis", "circle": "ronde", "oval": "ovale"}


def pad1_shape(ref):
    return SHAPE_FR.get(pads_info().get(ref, {}).get("1", ("?",))[0], "?")


def box(ref):
    f = fps()[ref]
    return f["crt"] or f["bbox"]


def gap(a, b):
    ax0, ay0, ax1, ay1 = box(a)
    bx0, by0, bx1, by1 = box(b)
    dx = max(bx0 - ax1, ax0 - bx1, 0)
    dy = max(by0 - ay1, ay0 - by1, 0)
    return (dx * dx + dy * dy) ** 0.5


ACCESS_GAP = 3.0   # mm entre cours (courtyard) : sous cette distance, la panne du fer passe mal


def ordering(prof):
    """Pour chaque pièce basse, les voisines au moins deux fois plus hautes à moins de 3 mm :
    la pièce basse se pose avant elles (accès du fer). Écarts avec l'ordre des étapes signalés."""
    refs = sorted(inv.POP[prof], key=inv.natkey)
    before, conflicts = {r: [] for r in refs}, []
    for a in refs:
        ha = height_mm(a)
        if ha == 0:
            continue
        for b in refs:
            hb = height_mm(b)
            if a == b or hb < 2 * ha or hb - ha < 3:
                continue
            if gap(a, b) < ACCESS_GAP:
                before[a].append(b)
                if step_of(b) < step_of(a):
                    conflicts.append((a, b))
    return before, conflicts


# ------------------------------------------------------------------ métadonnées
def tolerance_fields(prof, ref):
    """Classe (PRÉCIS / TOLÉRANT), plage, bagues d'une résistance ou d'un condensateur, pour le
    profil — lues dans generator/tolerances.py (source unique), jamais saisies ici. Vide pour les
    autres pièces (les clés sont alors absentes)."""
    t = inv.tolerance(prof, ref)
    if not t:
        return []
    out = [("classe", t["classe"]), ("plage", t["plage"]), ("plage_condition", t["condition"]),
           ("plage_tag", t["tag"]), ("plage_note", t["note"])]
    if ref.startswith("R"):
        out.append(("bagues", inv.bagues(prof, ref)))
    return out


def build_meta(prof):
    nets = pad_nets()
    before, conflicts = ordering(prof)
    pop = sorted(inv.POP[prof], key=inv.natkey)
    pieces = []
    for ref in pop:
        b = inv.bom[ref]
        pol = polarity(ref, b["fp"])
        alim = ref in ALIM_COMMUN or ref in ALIM_PROFIL[prof]
        later = [x for x in before[ref] if step_of(x) > step_of(ref)]
        pieces.append(OrderedDict([
            ("ref", ref), ("etape", step_of(ref)), ("valeur", display_value(prof, ref)),
            ("empreinte", b["fp"]), ("role", inv.short(b["desc"])),
            ("polarise", bool(pol) and pol["type"] not in ("orientation",)),
            ("orientation", pol),
            ("nets_pastilles", nets.get(ref, {})),
            ("hauteur_mm_estimee", height_mm(ref)),
            ("poser_avant", before[ref]),
            ("reprise_genee_par", later),
            ("touche_alimentation", alim),
            ("modele_3d", model_status(ref)),
            ("remarque", STEP_PROPOSEE.get(ref, "")),
        ] + tolerance_fields(prof, ref)))
    steps = []
    for n, (slug, title) in STEPS.items():
        ps = [p for p in pieces if p["etape"] == n]
        groups = OrderedDict()
        for p in ps:
            key = (fam(p["ref"]), p["valeur"], p["empreinte"])
            groups.setdefault(key, []).append(p["ref"])
        lignes = [OrderedDict([("valeur", k[1]), ("empreinte", k[2]), ("quantite", len(v)), ("refs", v)])
                  for k, v in groups.items()]
        st = OrderedDict([
            ("etape", n), ("slug", slug), ("titre", title), ("quantite", len(ps)),
            ("refs", [p["ref"] for p in ps]), ("lignes", lignes),
            ("polarisees", [p["ref"] for p in ps if p["polarise"]]),
            ("touche_alimentation", [p["ref"] for p in ps if p["touche_alimentation"]]),
            ("images", image_names(n, slug, any(p["polarise"] for p in ps))),
        ])
        if n == 8:
            st["cavaliers"] = OrderedDict(sorted(inv.JUMPER_STATE[prof].items(), key=lambda kv: inv.natkey(kv[0])))
        steps.append(st)
    return OrderedDict([
        ("profil", prof), ("titre", inv.PROFILES[prof]), ("source", "achats/inventaire.py (POP, VALUE_BY_PROFILE, JUMPER_STATE) + kicad/n3-universal.kicad_pcb"),
        ("revision_carte", "0.3.0"), ("quantite_totale", len(pieces)),
        ("non_poses", sorted(set(inv.bom) - set(inv.POP[prof]), key=inv.natkey)),
        ("note_alimentation", ALIM_NOTE.get(prof, "")),
        ("ordre_a_verifier", [OrderedDict([("piece", a), ("voisine_plus_haute_posee_avant", b)]) for a, b in conflicts]),
        ("images_profil", OrderedDict([("ouverture", "etape-0-ouverture.png"), ("controles", "controles.png"),
                                       ("carte_terminee", "carte-terminee.png"), ("carte_terminee_dessus", "carte-terminee-dessus.png"),
                                       ("modele_3d", f"n3u-{PROFILE_DIR[prof]}.glb")])),
        ("etapes", steps), ("pieces", pieces),
    ])


def image_names(n, slug, has_pol):
    d = OrderedDict([("etape", f"etape-{n}-{slug}.png"), ("a_reprendre", f"etape-{n}-a-reprendre.png")])
    if has_pol:
        d["polarite"] = f"etape-{n}-polarite.png"
    return d


def meta_csv(meta):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["etape", "titre", "ref", "valeur", "empreinte", "polarise", "marque", "touche_alimentation",
                "hauteur_mm_estimee", "poser_avant", "reprise_genee_par", "modele_3d", "role",
                "classe", "plage", "plage_condition", "plage_tag", "bagues"])
    titles = {s["etape"]: s["titre"] for s in meta["etapes"]}
    for p in sorted(meta["pieces"], key=lambda p: (p["etape"], inv.natkey(p["ref"]))):
        o = p["orientation"] or {}
        w.writerow([p["etape"], titles[p["etape"]], p["ref"], p["valeur"], p["empreinte"],
                    "oui" if p["polarise"] else "non", o.get("marque", ""),
                    "oui" if p["touche_alimentation"] else "non", str(p["hauteur_mm_estimee"]).replace(".", ","),
                    " ".join(p["poser_avant"]), " ".join(p["reprise_genee_par"]), p["modele_3d"], p["role"],
                    p.get("classe", ""), p.get("plage", ""), p.get("plage_condition", ""),
                    p.get("plage_tag", ""), p.get("bagues", "")])
    return buf.getvalue()


def index_md(metas):
    L = ["# Guides de soudure n3-universal rev 0.3.0 — index des images",
         "",
         "Généré par `tools/guide_soudure_visuels.py` (ne pas éditer à la main). Listes de pièces : "
         "`<profil>/etapes.json` / `etapes.csv`, tirées de `achats/inventaire.py` (`POP`). Les numéros "
         "d'étape sont ceux des guides (repères `[IMAGE étape N]`).",
         "",
         "Légende des images : pièces de l'étape en couleur, le reste de la carte en gris ; cadre orange "
         "= pièce polarisée (marque dessinée) ; « à reprendre » = emplacements de l'étape en pointillé. "
         "Modèles 3D : bibliothèque KiCad 10.0.8, sauf borniers (substitut Phoenix MKDS-1,5, forme "
         "approchée [à vérifier]) et DevKit (modèle simplifié).",
         ""]
    for prof, meta in metas.items():
        d = PROFILE_DIR[prof]
        L += [f"## {PROFILE_LABEL[prof]} — {meta['quantite_totale']} repères (`{d}/`)", "",
              "| Étape | Contenu | Pièces | Image | À reprendre | Polarité |", "|---|---|---|---|---|---|",
              f"| 0 | Ouverture : posé en couleur, vide en gris | {meta['quantite_totale']} | "
              f"[{meta['images_profil']['ouverture']}]({d}/{meta['images_profil']['ouverture']}) | — | — |"]
        for s in meta["etapes"]:
            im = s["images"]
            pol = f"[{im['polarite']}]({d}/{im['polarite']})" if "polarite" in im else "—"
            L.append(f"| {s['etape']} | {s['titre']} | {s['quantite']} | [{im['etape']}]({d}/{im['etape']}) | "
                     f"[{im['a_reprendre']}]({d}/{im['a_reprendre']}) | {pol} |")
        ip = meta["images_profil"]
        L += [f"| — | Contrôles avant mise sous tension | — | [{ip['controles']}]({d}/{ip['controles']}) | — | — |",
              f"| — | Carte terminée | — | [{ip['carte_terminee']}]({d}/{ip['carte_terminee']}), "
              f"[{ip['carte_terminee_dessus']}]({d}/{ip['carte_terminee_dessus']}) | — | — |",
              f"| — | Modèle 3D (GLB) | — | [{ip['modele_3d']}]({d}/{ip['modele_3d']}) | — | — |", ""]
        if meta["ordre_a_verifier"]:
            L.append("Ordre à vérifier (pièce basse à moins de 3 mm d'une voisine plus haute posée à une étape antérieure) : "
                     + ", ".join(f"{c['piece']} après {c['voisine_plus_haute_posee_avant']}" for c in meta["ordre_a_verifier"]) + ".")
            L.append("")
    return "\n".join(L) + "\n"


def polarity_checks():
    """La pastille 1 lue dans le PCB porte bien le net attendu par le rôle (contrôle de polarité)."""
    nets = pad_nets()
    expect = {  # ref: (pad 1 = net attendu)
        "D5": "VIN_5V", "D12": "+5V", "D8": "VBAT12_PROT", "D9": "VBAT12_PROT", "D11": "+3V3",
        "LED5": "GND", "C1": "+5V", "C2": "LDO_IN", "C5": "VBAT12_PROT", "C11": "LDO_IN",
        "C12": "+3V3_SW", "C14": "VIN_5V", "U1": "GND", "Q8": "GATE_G",
    }
    errs = [f"{r} : pastille 1 sur {nets[r].get('1')} (attendu {n})" for r, n in expect.items() if nets[r].get("1") != n]
    return errs


def all_metas():
    return OrderedDict((p, build_meta(p)) for p in PROFILE_DIR)


def write_or_check(check):
    metas = all_metas()
    files = {OUT / "INDEX.md": index_md(metas)}
    for prof, meta in metas.items():
        d = OUT / PROFILE_DIR[prof]
        files[d / "etapes.json"] = json.dumps(meta, ensure_ascii=False, indent=1) + "\n"
        files[d / "etapes.csv"] = meta_csv(meta)
    errs = polarity_checks()
    for prof, meta in metas.items():   # couverture : chaque pièce posée dans une seule étape
        refs = [r for s in meta["etapes"] for r in s["refs"]]
        if sorted(refs) != sorted(inv.POP[prof]) or len(refs) != len(set(refs)):
            errs.append(f"{prof} : étapes ≠ POP")
    if check:
        for f, txt in files.items():
            if not f.exists() or f.read_text(encoding="utf-8") != txt:
                errs.append(f"{f.relative_to(HERE)} pas à jour (relancer tools/guide_soudure_visuels.py)")
        for prof, meta in metas.items():    # images référencées présentes
            d = OUT / PROFILE_DIR[prof]
            names = list(meta["images_profil"].values()) + [v for s in meta["etapes"] for v in s["images"].values()]
            missing = [n for n in names if not (d / n).exists()]
            if missing:
                errs.append(f"{prof} : {len(missing)} image(s) absente(s), ex. {missing[:3]} (relancer avec --render)")
    else:
        for f, txt in files.items():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(txt, encoding="utf-8")
    return metas, errs


# ================================================================== rendu (KiCad 10)
LIB_TAG = "10.0.8"
GITLAB = "https://gitlab.com/api/v4/projects/kicad%2Flibraries%2Fkicad-packages3D/repository/files/{}/raw?ref=" + LIB_TAG
DEVKIT_WRL = "n3u_devkitc_38_simplifie.wrl"


def model_for(ref, fpname, final=False):
    """[(chemin relatif bibliothèque, offset xyz, rotation xyz)] pour la pièce posée."""
    n = fpname.split(":")[-1]
    m = re.match(r"TerminalBlock_bornier-(\d)_P5\.08mm", n)
    if m:
        k = m.group(1)
        return [(f"TerminalBlock_Phoenix.3dshapes/TerminalBlock_Phoenix_MKDS-1,5-{k}-5.08_1x0{k}_P5.08mm_Horizontal.step", (0, 0, 0), (0, 0, 0))]
    if n.startswith("ESP32_DevKitC_38pin"):
        out = [("Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x19_P2.54mm_Vertical.step", (0, 0, 0), (0, 0, 0)),
               ("Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x19_P2.54mm_Vertical.step", (25.4, 0, 0), (0, 0, 0))]
        if final:
            out.append((DEVKIT_WRL, (0, 0, 0), (0, 0, 0)))
        return out
    if n.startswith("D_DO-35_SOD-123_Dual"):
        return [("Diode_THT.3dshapes/D_DO-35_SOD27_P7.62mm_Horizontal.step", (0, 0, 0), (0, 0, 0))]
    if n.startswith(("TestPoint", "MountingHole", "ESP32_S3")):
        return []
    lib = None
    for pre, l in (("R_Axial", "Resistor_THT"), ("C_Disc", "Capacitor_THT"), ("CP_Radial", "Capacitor_THT"),
                   ("D_", "Diode_THT"), ("PinHeader", "Connector_PinHeader_2.54mm"),
                   ("PinSocket", "Connector_PinSocket_2.54mm"), ("LED_", "LED_THT"),
                   ("BarrelJack", "Connector_BarrelJack"), ("TO-", "Package_TO_SOT_THT")):
        if n.startswith(pre):
            lib = l
            break
    if lib is None:
        raise KeyError(n)
    base = re.sub(r"_(GDS|LDO|CBE)$", "", n)          # variantes de brochage n3u -> modèle KiCad
    return [(f"{lib}.3dshapes/{base}.step", (0, 0, 0), (0, 0, 0))]


def devkit_wrl(path: Path):
    """DevKitC 38 broches simplifié [estimé] : carte 28,3 × 54,4 mm posée sur les supports
    (8,5 mm) + broches mâles, module WROOM blindé, prise USB. Origine = broche 1 (haut gauche)."""
    def boxw(cx, cy, cz, sx, sy, sz, rgb):
        # IndexedFaceSet (le lecteur VRML de KiCad ne prend pas le nœud Box)
        x0, x1, y0, y1, z0, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2
        pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        faces = "0,3,2,1,-1,4,5,6,7,-1,0,1,5,4,-1,1,2,6,5,-1,2,3,7,6,-1,3,0,4,7,-1"
        coords = ",".join(f"{a:.4f} {b:.4f} {c:.4f}" for a, b, c in pts)
        return ("Shape {\n  appearance Appearance { material Material { diffuseColor " + rgb + " } }\n"
                "  geometry IndexedFaceSet {\n    coord Coordinate { point [" + coords + "] }\n"
                "    coordIndex [" + faces + "]\n  }\n}\n")
    # unités VRML KiCad : 1 = 0,1 pouce (2,54 mm) ; y vers le haut de l'écran = -y KiCad
    u = 1 / 2.54
    w, h, z0 = 28.3, 54.4, 8.5 + 2.5
    cx, cy = 12.7, -(45.72 / 2)          # centre entre les rangées 0 et 25,4 mm, milieu des 19 broches
    s = "#VRML V2.0 utf8\n"
    s += boxw(cx * u, cy * u, (z0 + 0.8) * u, w * u, h * u, 1.6 * u, "0.08 0.12 0.10")
    s += boxw(cx * u, (cy + 14) * u, (z0 + 1.6 + 1.6) * u, 18 * u, 25.5 * u, 3.2 * u, "0.75 0.76 0.78")   # WROOM
    s += boxw(cx * u, (cy - 26) * u, (z0 + 1.6 + 1.5) * u, 8 * u, 6 * u, 3 * u, "0.80 0.80 0.82")          # USB
    path.write_text(s, encoding="ascii")


def models_dir(fetch=True):
    env = os.environ.get("KICAD10_3DMODEL_DIR")
    if env and Path(env, "Resistor_THT.3dshapes").is_dir():
        return Path(env)
    cache = Path(os.environ.get("N3U_3D_CACHE", Path.home() / ".cache" / "n3u-kicad3d" / LIB_TAG))
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def ensure_model(mdir: Path, rel: str):
    p = mdir / rel
    if rel == DEVKIT_WRL:
        devkit_wrl(p)
        return p
    if p.exists() and p.stat().st_size > 0:
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    url = GITLAB.format(urllib.parse.quote(rel, safe=""))
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    if len(data) < 1000:
        raise RuntimeError(f"modèle introuvable : {rel}")
    p.write_bytes(data)
    return p


_MODEL_RE = re.compile(r"\n\t\t\(model ")


def strip_models(part):
    """Retire tous les blocs (model …) d'une empreinte (texte)."""
    while True:
        m = _MODEL_RE.search(part)
        if not m:
            return part
        i, depth = m.start() + 3, 0
        for j in range(i, len(part)):
            if part[j] == "(":
                depth += 1
            elif part[j] == ")":
                depth -= 1
                if depth == 0:
                    part = part[:m.start()] + part[j + 1:]
                    break


def pcb_for(present, mdir, final=False):
    """Texte .kicad_pcb où seules les pièces de `present` ont un modèle 3D (chemins absolus)."""
    s = PCB.read_text(encoding="utf-8")
    head, *parts = re.split(r"\n\t\(footprint ", s)
    out = [head]
    for part in parts:
        # la dernière empreinte est suivie du reste du fichier (pistes, zones) : on la borne
        depth, end = 1, None
        for i, ch in enumerate(part):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        part, tail = part[:end + 1], part[end + 1:]
        ref = re.search(r'\(property "Reference" "([^"]+)"', part).group(1)
        fpname = re.match(r'"([^"]+)"', part).group(1)
        part = strip_models(part)
        if ref in present:
            blocks = ""
            for rel, off, rot in model_for(ref, fpname, final):
                path = ensure_model(mdir, rel).as_posix()
                blocks += (f'\n\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz {off[0]} {off[1]} {off[2]})\n\t\t\t)'
                           f'\n\t\t\t(scale\n\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz {rot[0]} {rot[1]} {rot[2]})\n\t\t\t)\n\t\t)')
            # le bloc model se place avant la parenthèse fermante de l'empreinte
            k = part.rfind("\n\t)")
            part = part[:k] + blocks + part[k:]
        out.append(part + tail)
    return "\n\t(footprint ".join(out)


RENDER_CACHE = Path(os.environ.get("N3U_RENDER_CACHE", Path.home() / ".cache" / "n3u-guide-rendus"))


class Renderer:
    W, H, ZOOM = 3200, 1100, 3.05     # ~11 px/mm sur 278 mm

    def __init__(self, workdir: Path, mdir: Path, quality="high"):
        self.work, self.mdir, self.quality = workdir, mdir, quality
        shutil.copy(HERE / "kicad" / "n3-universal.kicad_pro", workdir / "n3u.kicad_pro")
        self.n = 0
        self.cache = {}

    def render(self, present, final=False, **kw):
        key = (frozenset(present), final, tuple(sorted(kw.items())))
        if key in self.cache:
            return self.cache[key]
        from PIL import Image
        import hashlib
        text = pcb_for(present, self.mdir, final)
        # cache disque : même PCB, mêmes réglages -> même image (retouches des repères sans rendu)
        h = hashlib.sha256((text + repr(sorted(kw.items())) + self.quality + str((self.W, self.H, self.ZOOM))).encode()).hexdigest()[:20]
        cached = RENDER_CACHE / f"{h}.png"
        if cached.exists():
            im = Image.open(cached).convert("RGBA")
            self.cache[key] = im
            return im
        self.n += 1
        pcb = self.work / "n3u.kicad_pcb"
        pcb.write_text(text, encoding="utf-8")
        png = self.work / f"r{self.n}.png"
        cmd = ["kicad-cli", "pcb", "render", "--side", kw.get("side", "top"), "--background", "transparent",
               "--quality", self.quality, "--zoom", str(kw.get("zoom", self.ZOOM)),
               "-w", str(kw.get("w", self.W)), "-h", str(kw.get("h", self.H)), "-o", str(png), str(pcb)]
        if kw.get("rotate"):
            cmd[3:3] = ["--rotate", kw["rotate"]]
        if kw.get("perspective"):
            cmd.insert(3, "--perspective")
        if kw.get("floor"):
            cmd.insert(3, "--floor")
        for essai in range(3):        # kicad-cli rend parfois 3 sans cause reproductible : on réessaie
            r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if r.returncode == 0 and png.exists():
                break
        else:
            raise RuntimeError(f"kicad-cli pcb render : code {r.returncode}\n{r.stderr[-2000:]}")
        RENDER_CACHE.mkdir(parents=True, exist_ok=True)
        shutil.copy(png, cached)
        im = Image.open(png).convert("RGBA")
        self.cache[key] = im
        return im


# ------------------------------------------------------------------ composition (Pillow)
ORANGE = (255, 120, 0, 255)
INK = (20, 20, 20, 255)
# Couleurs des valeurs de résistances (pas d'orange : réservé aux pièces polarisées)
PALETTE = [(230, 25, 75), (60, 140, 230), (0, 160, 90), (145, 30, 180), (120, 80, 20), (0, 150, 160),
           (240, 50, 230), (110, 110, 110), (128, 0, 0), (40, 40, 160)]


def ohms(v):
    """'4.7k' -> '4,7 kΩ' ; '220' -> '220 Ω'."""
    m = re.fullmatch(r"([\d.]+)([kM]?)", v)
    if not m:
        return v
    return f"{m.group(1).replace('.', ',')} {m.group(2)}Ω"



def font(size, bold=False):
    from PIL import ImageFont
    for f in (["DejaVuSans-Bold.ttf", "DejaVuSans.ttf"] if bold else ["DejaVuSans.ttf"]):
        for d in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts", "/Library/Fonts"):
            p = Path(d, f)
            if p.exists():
                return ImageFont.truetype(str(p), size)
    for f in ("arialbd.ttf" if bold else "arial.ttf",):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


class Mapper:
    """mm (repère KiCad) -> pixels, calé sur le contour de la carte dans un rendu sans modèle."""

    def __init__(self, bare_img):
        segs = load_edge(PCB)
        xs = [p[0] for s in segs for p in s]
        ys = [p[1] for s in segs for p in s]
        self.x0, self.y0, self.x1, self.y1 = min(xs), min(ys), max(xs), max(ys)
        a = bare_img.getchannel("A").point(lambda v: 255 if v > 200 else 0)
        self.px0, self.py0, self.px1, self.py1 = a.getbbox()
        self.sx = (self.px1 - self.px0) / (self.x1 - self.x0)
        self.sy = (self.py1 - self.py0) / (self.y1 - self.y0)

    def pt(self, x, y):
        return (self.px0 + (x - self.x0) * self.sx, self.py0 + (y - self.y0) * self.sy)

    def rect(self, b, pad=0.0):
        x0, y0 = self.pt(b[0] - pad, b[1] - pad)
        x1, y1 = self.pt(b[2] + pad, b[3] + pad)
        return (x0, y0, x1, y1)


def without(full_img, before_img, mask):
    """Carte terminée où la silhouette `mask` reprend les pixels de `before_img` (pièces ôtées)."""
    out = full_img.copy()
    out.paste(before_img, (0, 0), mask)
    return out


def grey(im, fade=0.45):
    from PIL import Image, ImageOps
    g = ImageOps.grayscale(im.convert("RGB")).convert("RGB")
    g = Image.blend(g, Image.new("RGB", g.size, (255, 255, 255)), fade)
    out = g.convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


def diff_mask(a, b, mapper, refs, pad=1.5):
    """Silhouette des pièces présentes dans `a` et pas dans `b`, limitée à leurs cours."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    d = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L")
    da = ImageChops.difference(a.getchannel("A"), b.getchannel("A"))
    d = ImageChops.lighter(d, da).point(lambda v: 255 if v > 28 else 0)
    zone = Image.new("L", a.size, 0)
    zd = ImageDraw.Draw(zone)
    for r in refs:
        zd.rectangle(mapper.rect(box(r), pad), fill=255)
    m = ImageChops.multiply(d, zone)
    m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    return m.filter(ImageFilter.GaussianBlur(1.2))


def dashed_rect(draw, r, color, width=3, dash=12):
    x0, y0, x1, y1 = r
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        L = max(abs(bx - ax), abs(by - ay))
        n = max(1, int(L // dash))
        for i in range(0, n, 2):
            t0, t1 = i / n, min(1, (i + 1) / n)
            draw.line((ax + (bx - ax) * t0, ay + (by - ay) * t0, ax + (bx - ax) * t1, ay + (by - ay) * t1), fill=color, width=width)


def badge(draw, xy, text, fg=(255, 255, 255, 255), bg=ORANGE, size=22):
    f = font(size, True)
    x, y = xy
    tb = draw.textbbox((0, 0), text, font=f)
    w, h = tb[2] - tb[0] + 10, tb[3] - tb[1] + 8
    draw.rounded_rectangle((x - w / 2, y - h / 2, x + w / 2, y + h / 2), radius=6, fill=bg, outline=(255, 255, 255, 255), width=2)
    draw.text((x - (tb[2] - tb[0]) / 2 - tb[0], y - (tb[3] - tb[1]) / 2 - tb[1]), text, font=f, fill=fg)


def label(draw, xy, text, size=19, fill=INK, bg=(255, 255, 255, 215), anchor="mm"):
    f = font(size, True)
    tb = draw.textbbox(xy, text, font=f, anchor=anchor)
    draw.rectangle((tb[0] - 3, tb[1] - 2, tb[2] + 3, tb[3] + 2), fill=bg)
    draw.text(xy, text, font=f, fill=fill, anchor=anchor)


def polarity_marks(draw, mapper, ref, scale=1.0):
    """Marque de polarité dessinée sur la pastille 1 (et repère opposé) de la pièce."""
    f = fps()[ref]
    pads = f["pads"]
    pol = polarity(ref, inv.bom[ref]["fp"])
    if not pol or "1" not in pads:
        return
    p1 = mapper.pt(*pads["1"])
    # badge décalé hors de la pastille, vers l'extérieur de la pièce (la pastille reste visible)
    if "2" in pads and pol["type"] in ("condensateur polarisé", "diode", "LED"):
        p2 = mapper.pt(*pads["2"])
        dx, dy = p1[0] - p2[0], p1[1] - p2[1]
        L = max(1e-6, (dx * dx + dy * dy) ** 0.5)
        k = 2.3 * mapper.sx
        if pol["type"] == "condensateur polarisé":   # pastilles proches : décalage perpendiculaire (au-dessus)
            p1 = (p1[0], p1[1] - k)
            off2 = (0, -k)
        else:
            p1 = (p1[0] + dx / L * k, p1[1] + dy / L * k - 0.2 * k)
            off2 = (0, 0)
    else:
        off2 = (0, 0)
    s = int(22 * scale)
    t = pol["type"]
    if t == "condensateur polarisé":
        badge(draw, (p1[0], p1[1]), "+", size=s)
        if "2" in pads:
            q = mapper.pt(*pads["2"])
            badge(draw, (q[0] + off2[0], q[1] + off2[1]), "−", bg=(40, 40, 40, 255), size=s)
    elif t in ("diode", "LED"):
        badge(draw, (p1[0], p1[1]), "K", size=s)
    elif t.startswith("transistor") or t.startswith("boîtier"):
        names = pol["marque"].split("broches ")[-1].split()
        bottom = mapper.rect(box(ref))[3]
        for i, nm in enumerate(names, start=1):
            if str(i) in pads:
                x, y = mapper.pt(*pads[str(i)])
                yy = bottom + s * (0.9 + 1.25 * ((i - 1) % 2))      # quinconce : noms lisibles au pas de 2,54 mm
                draw.line((x, y, x, yy), fill=ORANGE if i == 1 else (40, 40, 40, 255), width=2)
                badge(draw, (x, yy), nm, size=int(s * 0.75), bg=ORANGE if i == 1 else (40, 40, 40, 255))


def draw_jumpers(draw, mapper, prof, labels=True):
    """Cavaliers posés du profil (JUMPER_STATE) : capuchon dessiné sur les deux broches."""
    for jp, pos in inv.JUMPER_STATE[prof].items():
        pads = fps()[jp]["pads"]
        a, b = pos.split("-")
        if a not in pads or b not in pads:
            continue
        (x0, y0), (x1, y1) = mapper.pt(*pads[a]), mapper.pt(*pads[b])
        r = 1.3 * mapper.sx
        draw.rounded_rectangle((min(x0, x1) - r, min(y0, y1) - r, max(x0, x1) + r, max(y0, y1) + r),
                               radius=int(r * 0.6), fill=(25, 60, 160, 235), outline=(255, 255, 255, 255), width=2)
        if labels:
            label(draw, ((x0 + x1) / 2, max(y0, y1) + r + 14), f"{jp} {pos}", size=16, fill=(25, 60, 160, 255))


def header(img, title, subtitle, legend=None):
    """Bandeau de titre au-dessus et légende en dessous ; fond blanc."""
    from PIL import Image, ImageDraw
    W = img.width
    top, bottom = 90, 70 if legend else 20
    out = Image.new("RGBA", (W, img.height + top + bottom), (255, 255, 255, 255))
    out.alpha_composite(img, (0, top))
    d = ImageDraw.Draw(out)
    d.text((30, 14), title, font=font(38, True), fill=INK)
    d.text((32, 58), subtitle, font=font(22), fill=(70, 70, 70, 255))
    if legend:
        x, y = 30, img.height + top + 18
        for color, text, kind in legend:
            if kind == "frame":
                d.rectangle((x, y, x + 34, y + 30), outline=color, width=5)
            elif kind == "dash":
                dashed_rect(d, (x, y, x + 34, y + 30), color, 4, 8)
            else:
                d.rectangle((x, y, x + 34, y + 30), fill=color)
            d.text((x + 44, y + 2), text, font=font(22), fill=INK)
            x += 44 + d.textlength(text, font=font(22)) + 40
    return out


def crop_board(img, mapper, margin=6):
    """Rogne au contour de la carte (plus une marge en mm)."""
    x0, y0, x1, y1 = mapper.rect((mapper.x0, mapper.y0, mapper.x1, mapper.y1), margin)
    return img.crop((max(0, int(x0)), max(0, int(y0)), min(img.width, int(x1)), min(img.height, int(y1)))), (max(0, int(x0)), max(0, int(y0)))


def save_png(img, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    rgb = img.convert("RGB")
    q = rgb.quantize(colors=256, method=2, dither=0)
    q.save(path, optimize=True)


# ------------------------------------------------------------------ images d'un profil
def states(prof):
    pop = inv.POP[prof]
    S = {0: set()}
    for n in STEPS:
        S[n] = S[n - 1] | {r for r in pop if step_of(r) == n}
    return S


def render_profile(prof, R: Renderer, only_steps=None, outdir=None, glb=True):
    from PIL import ImageDraw
    meta = build_meta(prof)
    d = outdir or (OUT / PROFILE_DIR[prof])
    S = states(prof)
    full = S[max(STEPS)]
    mapper = Mapper(R.render(set()))
    lab = PROFILE_LABEL[prof]
    steps = [s for s in meta["etapes"] if not only_steps or s["etape"] in only_steps]
    if only_steps == {0}:          # --steps 0 : images de profil seulement
        steps, only_steps = [], None
    for st in steps:
        n, refs = st["etape"], st["refs"]
        a, b = R.render(S[n]), R.render(S[n - 1])
        m = diff_mask(a, b, mapper, refs)
        img = grey(a)
        img.paste(a, (0, 0), m)
        dr = ImageDraw.Draw(img)
        legend = []
        if n == 1:   # couleur par valeur (résistances), orange = diodes polarisées
            vals = OrderedDict()
            for r in refs:
                if fam(r) == "R":
                    vals.setdefault(display_value(prof, r), PALETTE[len(vals) % len(PALETTE)])
            for v, c in vals.items():
                legend.append((c + (255,), ohms(v), "frame"))
        for r in refs:
            rect = mapper.rect(box(r), 0.6)
            pol = r in st["polarisees"]
            if pol:
                col = ORANGE
            elif n == 1 and fam(r) == "R":
                col = vals[display_value(prof, r)] + (255,)
            else:
                col = (30, 110, 220, 255)
            dr.rectangle(rect, outline=col, width=5 if pol else 3)
        for r in refs:
            if r in st["polarisees"]:
                polarity_marks(dr, mapper, r)
        for r in refs:
            rect = mapper.rect(box(r), 0.6)
            label(dr, ((rect[0] + rect[2]) / 2, rect[1] - 12), r, size=18)
        if n == max(STEPS):
            draw_jumpers(dr, mapper, prof)
            legend.append(((25, 60, 160, 255), "cavalier posé (broches indiquées) ; embase sans capuchon = laissée libre", "fill"))
        if st["polarisees"]:
            kinds = {polarity(r, inv.bom[r]["fp"])["type"] for r in st["polarisees"]}
            what = []
            if "diode" in kinds or "LED" in kinds:
                what.append("K = cathode (bague, méplat)")
            if "condensateur polarisé" in kinds:
                what.append("+ = pastille positive, − = bande du boîtier")
            if any(k.startswith(("transistor", "boîtier")) for k in kinds):
                what.append("broche 1 en orange")
            legend.append((ORANGE, "pièce polarisée, sens imposé : " + " ; ".join(what), "frame"))
        if not legend:
            legend.append(((30, 110, 220, 255), "pièces de cette étape", "frame"))
        img, _ = crop_board(img, mapper)
        img = header(img, f"Étape {n} — {st['titre']}", f"n3-universal rev 0.3 · profil {lab} · {st['quantite']} pièce(s) en couleur, le reste en gris", legend)
        save_png(img, d / st["images"]["etape"])
        # à reprendre : carte terminée sans les pièces de l'étape (pixels de l'état sans elles,
        # recollés dans la carte terminée), emplacements en pointillé
        img = grey(without(R.render(full), b, m), 0.25)
        dr = ImageDraw.Draw(img)
        for r in refs:
            rect = mapper.rect(box(r), 0.8)
            dashed_rect(dr, rect, (220, 30, 30, 255), 4, 14)
            label(dr, ((rect[0] + rect[2]) / 2, rect[1] - 12), r, size=18, fill=(200, 20, 20, 255))
        img, _ = crop_board(img, mapper)
        img = header(img, f"Étape {n} à reprendre — {st['titre']}",
                     f"profil {lab} · carte terminée sans les pièces de l'étape {n} : chaque emplacement en pointillé attend sa pièce",
                     [((220, 30, 30, 255), "emplacement à reprendre (pièce pas encore reçue)", "dash")])
        save_png(img, d / st["images"]["a_reprendre"])
        if "polarite" in st["images"]:
            save_png(polarity_sheet(prof, st, R, mapper), d / st["images"]["polarite"])
    if only_steps:
        return
    # ouverture : posé en couleur, vide en gris
    f = R.render(full)
    img = f.copy()
    dr = ImageDraw.Draw(img, "RGBA")
    for r in meta["non_poses"]:
        if r in fps():
            rect = mapper.rect(box(r), 0.3)
            dr.rectangle(rect, fill=(120, 120, 120, 150))
            dashed_rect(dr, rect, (90, 90, 90, 255), 2, 8)
            label(dr, ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2), r, size=15, fill=(80, 80, 80, 255), bg=(235, 235, 235, 200))
    img, _ = crop_board(img, mapper)
    img = header(img, f"Ouverture — ce que tu poses sur {lab}",
                 f"{meta['quantite_totale']} repères en couleur ; les emplacements grisés restent vides sur ce profil",
                 [((120, 120, 120, 255), "emplacement laissé vide", "fill")])
    save_png(img, d / "etape-0-ouverture.png")
    save_png(controls_image(prof, R, mapper, full), d / "controles.png")
    # carte terminée, DevKit enfiché
    fin = R.render(full, final=True).copy()
    draw_jumpers(ImageDraw.Draw(fin), mapper, prof, labels=False)
    img, _ = crop_board(fin, mapper)
    save_png(header(img, f"Carte terminée — {lab}", "DevKit enfiché dans ses supports (modèle simplifié) ; cavaliers du profil en bleu"), d / "carte-terminee-dessus.png")
    iso = R.render(full, final=True, rotate="-50,0,0", perspective=True, zoom=1.4, w=2400, h=1100)
    bb = iso.getchannel("A").getbbox()
    iso = iso.crop((max(0, bb[0] - 30), max(0, bb[1] - 30), min(iso.width, bb[2] + 30), min(iso.height, bb[3] + 30)))
    save_png(header(iso, f"Carte terminée — {lab}", "vue en perspective ; DevKit en modèle simplifié"), d / "carte-terminee.png")
    if glb:
        import hashlib
        text = pcb_for(full, R.mdir, final=True)
        mark = RENDER_CACHE / ("glb-" + hashlib.sha256(text.encode()).hexdigest()[:20])
        if mark.exists() and (d / f"n3u-{PROFILE_DIR[prof]}.glb").exists():
            return          # même PCB : GLB inchangé (l'export n'est pas reproductible octet pour octet)
        pcb = R.work / "glb.kicad_pcb"
        pcb.write_text(text, encoding="utf-8")
        # sérigraphie et vernis gardés (repères lisibles) ; pistes et pastilles omises : 7,6 Mo
        # au lieu de 27 Mo pour msp1 [mesuré]. kicad-cli rend 2 sur un simple avertissement.
        glb = d / f"n3u-{PROFILE_DIR[prof]}.glb"
        subprocess.run(["kicad-cli", "pcb", "export", "glb", "--force", "--include-silkscreen", "--include-soldermask",
                        "-o", str(glb), str(pcb)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not glb.exists() or glb.stat().st_size < 100_000:
            raise RuntimeError(f"export GLB raté : {glb}")
        RENDER_CACHE.mkdir(parents=True, exist_ok=True)
        mark.touch()


def polarity_sheet(prof, st, R, mapper):
    """Planche : chaque pièce polarisée de l'étape agrandie, marque dessinée (sans Olu).
    Rendu ×2 de la carte terminée, fait une fois par profil ; même caméra, échelle ×2."""
    from PIL import Image, ImageDraw
    zoom = 2.0
    hi = R.render(states(prof)[max(STEPS)], w=int(R.W * zoom), h=int(R.H * zoom))   # échelle ∝ zoom × taille
    mh = Mapper.__new__(Mapper)
    mh.__dict__.update(mapper.__dict__)
    for k in ("px0", "py0", "px1", "py1", "sx", "sy"):
        setattr(mh, k, getattr(mapper, k) * zoom)
    tiles = []
    for r in st["polarisees"]:
        b = box(r)
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        half = max(b[2] - b[0], b[3] - b[1]) / 2 + 4
        rect = mh.rect((cx - half, cy - half, cx + half, cy + half))
        t = hi.crop(tuple(int(v) for v in rect)).copy()
        dr = ImageDraw.Draw(t)
        sub = Mapper.__new__(Mapper)
        sub.__dict__.update(mh.__dict__)
        sub.px0 -= rect[0]
        sub.py0 -= rect[1]
        polarity_marks(dr, sub, r, scale=1.4)
        t = t.resize((360, 360))
        pol = polarity(r, inv.bom[r]["fp"])
        tiles.append((r, display_value(prof, r), pol["marque"], t))
    cols = min(4, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    W, H = cols * 400 + 40, rows * 520 + 110
    out = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    dr = ImageDraw.Draw(out)
    dr.text((24, 16), f"Étape {st['etape']} — sens des pièces polarisées ({PROFILE_LABEL[prof]})", font=font(32, True), fill=INK)
    dr.text((26, 58), "Orange = pastille 1 (K cathode, + positif, première broche). Vérifie sur la carte ET sur la pièce.", font=font(19), fill=(70, 70, 70, 255))
    for i, (r, v, mq, t) in enumerate(tiles):
        x, y = 20 + (i % cols) * 400, 100 + (i // cols) * 520
        out.alpha_composite(Image.new("RGBA", (372, 372), (40, 40, 40, 255)), (x + 6, y))
        out.alpha_composite(t.convert("RGBA"), (x + 12, y + 6))
        dr.text((x + 8, y + 380), f"{r} — {v}", font=font(24, True), fill=INK)
        words, line, yy = mq.split(), "", y + 414
        for w_ in words:
            if dr.textlength(line + " " + w_, font=font(17)) > 370:
                dr.text((x + 8, yy), line.strip(), font=font(17), fill=(60, 60, 60, 255))
                line, yy = "", yy + 22
            line += " " + w_
        dr.text((x + 8, yy), line.strip(), font=font(17), fill=(60, 60, 60, 255))
    return out


def controls_image(prof, R, mapper, full):
    """Contrôles : TP1-TP4 et JP22 agrandis (pointes du multimètre)."""
    from PIL import Image, ImageDraw
    f = R.render(full)
    zones = [("TP1 à TP4 (GND, +5V, +3V3_SW, +3V3)", ["TP1", "TP2", "TP3", "TP4"]),
             ("JP22 « USB SEUL » et D5", ["JP22", "D5"])]
    tiles = []
    for title, refs in zones:
        bs = [box(r) for r in refs]
        b = (min(x[0] for x in bs) - 4, min(x[1] for x in bs) - 6, max(x[2] for x in bs) + 4, max(x[3] for x in bs) + 4)
        t = f.crop(tuple(int(v) for v in mapper.rect(b))).copy()
        dr = ImageDraw.Draw(t)
        for r in refs:
            rr = mapper.rect(box(r), 0.4)
            rr = (rr[0] - mapper.rect(b)[0], rr[1] - mapper.rect(b)[1], rr[2] - mapper.rect(b)[0], rr[3] - mapper.rect(b)[1])
            dr.rectangle(rr, outline=(30, 110, 220, 255), width=3)
        k = 900 / t.width
        tiles.append((title, t.resize((900, int(t.height * k)))))
    H = max(t.height for _, t in tiles) + 150
    out = Image.new("RGBA", (len(tiles) * 940 + 20, H), (255, 255, 255, 255))
    dr = ImageDraw.Draw(out)
    dr.text((24, 14), f"Contrôles avant mise sous tension — {PROFILE_LABEL[prof]}", font=font(32, True), fill=INK)
    for i, (title, t) in enumerate(tiles):
        out.alpha_composite(t.convert("RGBA"), (20 + i * 940, 110))
        dr.text((20 + i * 940, 70), title, font=font(24, True), fill=INK)
    return out


def reprendre_one(prof, ref, R, outdir):
    from PIL import ImageDraw
    full = states(prof)[max(STEPS)]
    if ref not in full:
        raise SystemExit(f"{ref} n'est pas posé sur {prof}")
    mapper = Mapper(R.render(set()))
    S = states(prof)
    n = step_of(ref)
    m = diff_mask(R.render(S[n]), R.render(S[n - 1]), mapper, [ref])
    img = grey(without(R.render(full), R.render(S[n - 1]), m), 0.25)
    dr = ImageDraw.Draw(img)
    rect = mapper.rect(box(ref), 0.8)
    dashed_rect(dr, rect, (220, 30, 30, 255), 5, 14)
    label(dr, ((rect[0] + rect[2]) / 2, rect[1] - 14), f"{ref} à reprendre", size=22, fill=(200, 20, 20, 255))
    img, _ = crop_board(img, mapper)
    img = header(img, f"{ref} à reprendre — {PROFILE_LABEL[prof]}", f"étape {step_of(ref)} · {display_value(prof, ref)} · {inv.short(inv.bom[ref]['desc'])}")
    p = outdir / f"reprendre-{ref}.png"
    save_png(img, p)
    return p


# ================================================================== vignettes d'Olu
# Pack « Olu — pack unifié » de ForêtMap (PNG 256 × 256, fond transparent), adresse publique.
# Une image par pose citée dans les guides (« Olu [pose : …] »), choisie pour être distincte
# des autres (planche du 07/12/2026 : alert_00, talk_00, happy_00, point_00 se ressemblent).
# Olu n'apparaît qu'en vignette d'encadré, jamais sur les images de polarité.
OLU_URL = ("https://foretmap.olution.info/api/visit/mascot-packs/0eb6d1b1-fb25-4a8a-9c72-3e2c8e4f1c18/"
           "assets/olu_{}.png")
OLU_POSES = OrderedDict([
    ("alert", "alert_02"),          # patte levée : attention, danger, interdit
    ("build", "build_02"),          # marteau : à toi de souder
    ("celebrate", "celebrate_01"),  # bras levés : étape finie
    ("examine", "examine_00"),      # penché sur un champignon : regarde de près
    ("point", "point_02"),          # montre du doigt : repère sur la carte
    ("eureka", "eureka_02"),        # ampoule : le savais-tu ?
    ("inspect", "inspect_01"),      # loupe : vérifie (hors images de polarité)
    ("wave", "wave_01"),            # salut : ouverture d'un guide
])


def fetch_olu():
    d = OUT / "olu"
    d.mkdir(parents=True, exist_ok=True)
    for pose, name in OLU_POSES.items():
        with urllib.request.urlopen(OLU_URL.format(name), timeout=60) as r:
            data = r.read()
        if not data.startswith(b"\x89PNG"):
            raise RuntimeError(f"olu_{name}.png : pas une image PNG")
        (d / f"olu-{pose}.png").write_bytes(data)
    print("vignettes d'Olu :", ", ".join(f"olu-{p}.png" for p in OLU_POSES))


# ================================================================== main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="garde CI : métadonnées à jour, images présentes")
    ap.add_argument("--render", action="store_true", help="produit aussi les images et les GLB (KiCad 10)")
    ap.add_argument("--profile", choices=list(PROFILE_DIR), action="append")
    ap.add_argument("--steps", help="étapes à rendre (ex. 1,7) ; images de profil sautées ; 0 = images de profil seulement")
    ap.add_argument("--out", type=Path, help="dossier de sortie des images (défaut exports/guide-soudure)")
    ap.add_argument("--quality", default="high", choices=["basic", "high"])
    ap.add_argument("--no-glb", action="store_true")
    ap.add_argument("--reprendre", help="profil:REF, ex. msp1:R20")
    ap.add_argument("--olu", action="store_true", help="télécharge les vignettes d'Olu (ForêtMap) dans exports/guide-soudure/olu")
    a = ap.parse_args()
    if a.olu:
        fetch_olu()

    metas, errs = write_or_check(a.check)
    if a.check:
        if errs:
            print("guide_soudure_visuels --check : ÉCHEC")
            for e in errs:
                print("  -", e)
            sys.exit(1)
        n = sum(m["quantite_totale"] for m in metas.values())
        print(f"guide_soudure_visuels --check : OK ({len(metas)} profils, {n} poses, polarités PCB conformes)")
        return
    if errs:
        for e in errs:
            print("ATTENTION :", e)
    if not (a.render or a.reprendre):
        print("métadonnées écrites dans", OUT.relative_to(HERE))
        return
    if not shutil.which("kicad-cli"):
        sys.exit("kicad-cli introuvable (KiCad 10 requis pour --render)")
    mdir = models_dir()
    with tempfile.TemporaryDirectory(prefix="n3u-guide-") as tmp:
        R = Renderer(Path(tmp), mdir, a.quality)
        if a.reprendre:
            prof, ref = a.reprendre.split(":")
            print(reprendre_one(prof, ref, R, a.out or (OUT / PROFILE_DIR[prof])))
            return
        only = {int(x) for x in a.steps.split(",")} if a.steps else None
        for prof in a.profile or PROFILE_DIR:
            outdir = (a.out / PROFILE_DIR[prof]) if a.out else None
            render_profile(prof, R, only, outdir, glb=not a.no_glb)
            R.cache.clear()
            print("rendu :", prof, f"({R.n} rendus KiCad au total)")


if __name__ == "__main__":
    main()
