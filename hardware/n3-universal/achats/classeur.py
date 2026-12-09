"""Construit le classeur d'achats n3-universal (4 projets + global + prix) — appelé par build_achats.py."""
import sys
from collections import OrderedDict
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

sys.path.insert(0, str(Path(__file__).parent))
import inventaire as I
import catalogue as K
from prix import PRIX

from prix import DATE, DATE_REV03

F = "Arial"
f_base = Font(name=F, size=10)
f_bold = Font(name=F, size=10, bold=True)
f_title = Font(name=F, size=14, bold=True, color="1F3A5F")
f_sub = Font(name=F, size=10, italic=True, color="555555")
f_head = Font(name=F, size=10, bold=True, color="FFFFFF")
f_input = Font(name=F, size=10, color="0000FF")
f_link = Font(name=F, size=10, color="1F5FBF", underline="single")
f_link_sheet = Font(name=F, size=10, color="008000")
f_warn = Font(name=F, size=10, color="9C2A00")
fill_head = PatternFill("solid", fgColor="1F3A5F")
fill_tot = PatternFill("solid", fgColor="E8EEF5")
fill_cat = [PatternFill("solid", fgColor=c) for c in ("FFFFFF", "F4F6F9")]
fill_opt = PatternFill("solid", fgColor="FFF6E0")
fill_own = PatternFill("solid", fgColor="EAF5EA")
fill_imp = PatternFill("solid", fgColor="FBE9E7")
# Classe de tolérance : rouge pâle = PRÉCIS, vert pâle = TOLÉRANT (le texte dit aussi la classe).
fill_precis = PatternFill("solid", fgColor="F8D7D7")
fill_tolerant = PatternFill("solid", fgColor="D9F0D9")
thin = Side(style="thin", color="C9D1DC")
border = Border(bottom=thin)
wrap = Alignment(wrap_text=True, vertical="top")
top = Alignment(vertical="top")
MONEY = '#,##0.00;-#,##0.00;"-"'

A, O, P = I.A, I.O, I.P
T_PRECIS, T_TOL = I.TOL.PRECIS, I.TOL.TOLERANT

# ------------------------------------------------------------------ remarques d'usage carte
USE = {
    "ESP32_DEVKIT": "Enfiché sur ses supports, jamais soudé. 38 broches : support droit sur la rangée 25,4 mm ou 22,86 mm selon l'écart des rangées du module.",
    "D_1N5822": "D5, posée sur toutes les cartes : bague (cathode) côté repère K. Cavalier JP22 en parallèle : ÔTÉ = carte, ou carte + USB ; POSÉ = USB seul, jamais avec l'alimentation.",
    "C_220u16": "C14, réservoir du DevKit derrière D5 : respecter la polarité (+ sérigraphié).",
    "R_470": "Série des commandes de modules relais (R1-R4, R28, R31).",
    "LD1117": "Ce n'est pas un 78xx : 1=GND 2=OUT 3=IN (sérigraphié).",
    "IRF4905": "Respecter la sérigraphie G-D-S de chaque MOSFET.",
    "BC337": "Brochage C-B-E sérigraphié.",
    "TVS_6V8": "Protège le rail 5 V. Commander tôt chez LCSC (stock faible).",
    "VIS_M3": "",
}
CHECK_PINS = {"BARRETTE_F": "broches femelles utilisées", "BARRETTE_M": "broches mâles utilisées"}


def roles_text(lst, n=4):
    s = "; ".join(lst[:n])
    return s + (" ; …" if len(lst) > n else "")


def tol_cells(prof, ref):
    """(classe, plage texte, tag) d'un repère R/C posé, pour le profil ; ('', '', '') sinon."""
    t = I.tolerance(prof, ref)
    if not t:
        return "", "", ""
    plage = t["plage"] + (f" ({t['condition']})" if t["condition"] else "")
    return t["classe"], plage, t["tag"]


def profile_rows(prof, split=False):
    """Liste ordonnée de dicts : id, cat, article, refs, role, qty, statut, remarque.

    split=False : une ligne par article (photographie des quantités : build_achats --check).
    split=True  : les résistances et condensateurs d'un même article sont séparés par classe /
    plage de tolérance (feuilles du classeur : une ligne PRÉCIS et une ligne TOLÉRANT, par ex.,
    pour les 10k), avec les colonnes classe, plage et bagues. Les quantités totales par article
    sont inchangées."""
    rows = []
    board = I.board_items(prof)
    notes = I.POSE_NOTE.get(prof, {})
    for aid, e in board.items():
        if e["qty"] == 0:
            continue
        rem = USE.get(aid, "")
        if aid in CHECK_PINS:
            rem = f"{e['pins']} {CHECK_PINS[aid]} (+ pertes de coupe)." + (" " + rem if rem else "")
        if aid == "CAVALIER":
            rem = notes.get("JP", "")
        if aid == "VIS_M3" and "H" in notes:
            rem = notes["H"]
        if aid == "BORNIER_2P":
            rem = " ".join(x for x in (notes.get("J1", ""), notes.get("J25", "")) if x)
        if aid == "R_2k":
            rem = "R17-R19 : ponts écho HC-SR04, uniquement sur ffp5cs."
        if aid == "LED_V":
            rem = "LED5 posée (présence 5 V)."
        groups = [((("", "", ""), ""), e["refs"], e["roles"])]
        if split and aid[:2] in ("R_", "C_"):
            g = OrderedDict()
            for ref in e["refs"]:
                g.setdefault(tol_cells(prof, ref), []).append(ref)
            groups = []
            for (cl, pl, tg), refs in g.items():
                roles = []
                for ref in refs:
                    r = I.short(I.bom[ref]["desc"])
                    if r not in roles:
                        roles.append(r)
                groups.append((((cl, pl, tg), I.bagues(prof, refs[0])), refs, roles))
        for ((cl, pl, tg), bag), grefs, groles in groups:
            refs = ", ".join(grefs) if len(grefs) <= 14 else ", ".join(grefs[:14]) + ", …"
            row = dict(id=aid, refs=refs, role=roles_text(groles), qty=len(grefs) if split and aid[:2] in ("R_", "C_") else e["qty"],
                       statut=A, remarque=rem)
            if split:
                row.update(classe=cl, plage=(pl + " " + tg).strip(), bagues=bag)
            rows.append(row)
    for aid, q, st, role, rem in I.OFF[prof]:
        rows.append(dict(id=aid, refs="hors carte", role=role, qty=q, statut=st, remarque=rem,
                         **(dict(classe="", plage="", bagues="") if split else {})))
    for r in rows:
        ci, des, _ = K.CAT[r["id"]]
        r["cat"], r["article"], r["ci"] = K.CATS[ci], des, ci
    order = list(K.CAT)
    rows.sort(key=lambda r: (r["ci"], order.index(r["id"]), {A: 0, P: 1, O: 2}[r["statut"]]))
    return rows


CONSIGNES = {
    "msp1": [
        "Chaîne d'alimentation : panneau 6 V → TP4056 → 18650 → boost réglé à 5,2 V → J1 (bornier). Cavalier JP22 ÔTÉ.",
        "JP1 ôté (parqué en 2-3) : capteurs, OLED et servos coupés pendant le sommeil.",
        "JP12 en 2-3 (pont 1S 100k/100k) ; JP16-JP19 FERMÉS (LDR tracker) ; JP21 FERMÉ (DHT extérieur) ; JP13-JP15 et JP20 OUVERTS.",
        "NE PAS poser : LED5/R13, R17-R19, R27, les six canaux de commande de relais (R1-R8, R28-R32, J39-J44, JP5-JP10), section 12 V. C2 = 100 µF sur cette unité.",
        "Firmware : seuil de veille d'urgence à régler pour ≥ 3,3 V cellule. Cellule à l'ombre.",
    ],
    "n3pp": [
        "Chargeur 5 V 2 A → cordon court et épais → J2 (jack). Cavalier JP22 POSÉ sur cette unité (chargeur 5,0 V) : JAMAIS l'USB du DevKit en même temps que le chargeur.",
        "JP1 ôté (parqué en 2-3) ; JP12 en 2-3 ; JP20 FERMÉ (LDR) ; JP16-JP19 OUVERTS (sondes de sol) ; JP5 sans cavalier (AUTO).",
        "Un seul module relais, ACTIF A L'ÉTAT HAUT (KY-019) : pompe d'arrosage, sur J39 (S / 5V / GND), avec R1 470 Ω, R5 10 kΩ et JP5. Le 230 V ne passe que par le module.",
        "NE PAS poser : LED5/R13, R43-R46, R17-R19, les canaux K2 à K6 (R2-R4, R6-R8, R28-R32, J40-J44, JP6-JP10), servos et C2, section 12 V.",
        "J25 : relier J25-1 au +5V (J18-1) par un fil, sinon la mesure « batterie » lit 0 et le firmware se met en veille d'urgence (ou clé serveur 112 = 0). À vérifier au premier allumage.",
    ],
    "ffp_230": [
        "Bloc 5 V ≥ 2 A (mieux 3 A) → J2 (jack) ou J1 (bornier). Plus AUCUN 230 V sur la carte : il ne passe que par les modules relais, dans un coffret isolant fermé, protégé en amont (fusible ou disjoncteur, différentiel 30 mA), sous supervision adulte.",
        "Modules relais ACTIFS A L'ÉTAT HAUT sur J39-J44 (S / 5V / GND, 3 fils par module). JP1 FERMÉ 1-2 (rail permanent) ; JP13-JP15 FERMÉS (ponts écho) ; JP20 FERMÉ ; JP5-JP10 sans cavalier (AUTO).",
        "Cavalier JP22 : ÔTÉ si le bloc donne 5,2 V au connecteur ; POSÉ s'il ne dépasse pas 5,0 V (alors jamais d'USB en même temps). Ne jamais brancher un bloc 12 V sur J2.",
        "Flash USB : JP1 ôté (le pull-up 1-Wire sur GPIO2 bloque le bootloader). Carte alimentée permise si JP22 est ÔTÉ. Sinon OTA.",
        "NE PAS poser : J29-J34, R43-R47, section 12 V (J26, Q11, D8, D9, R40, C5, J36, J37).",
    ],
    "ffp_12v": [
        "Batterie AGM (bornes batterie, pas la sortie « charge » du PWM) → fusible lame 7,5-10 A → J26 → Q11/D8/D9 → J36 → buck réglé 5,2 V → J37. Cavalier JP22 ÔTÉ.",
        "JP1 FERMÉ ; JP12 en 1-2 (18k) ; JP13-JP15 FERMÉS ; JP20 FERMÉ ; JP5-JP10 sans cavalier (AUTO).",
        "Les pompes 12 V passent par les CONTACTS des modules relais (J39-J44 pour la commande), directement sur le bus ; diode de roue libre aux bornes de chaque pompe.",
        "Relais collés = poste dominant (≈ 10 Wh/jour par pompe maintenue) : cycles de pompe et chauffage interdit sur batterie (firmware).",
        "NE PAS poser : J29-J34, R43-R47.",
    ],
}


def widths(ws, w):
    for i, x in enumerate(w, 1):
        ws.column_dimensions[get_column_letter(i)].width = x


def header(ws, row, names):
    for i, n in enumerate(names, 1):
        c = ws.cell(row=row, column=i, value=n)
        c.font, c.fill = f_head, fill_head
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[row].height = 30


def fill_for(statut, source=None):
    if statut == O:
        return fill_opt
    if statut == P:
        return fill_own
    if source == "Import LCSC":
        return fill_imp
    return None


def build_codes_couleurs(wb):
    """Feuille « Code couleurs » : lecture des bagues, valeurs de la carte, remplacements E12.
    Tout vient de tools/couleurs_resistances.py (bagues calculées) et generator/tolerances.py."""
    C = I.COUL
    ws = wb.create_sheet("Code couleurs")
    res = C.bom_resistances()

    def swatch(cell, nom):
        cell.value = nom
        cell.fill = PatternFill("solid", fgColor=C.HEX[nom].lstrip("#"))
        cell.font = Font(name=F, size=10, bold=True, color=C.INK[nom].lstrip("#"))
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws["A1"] = "Code des couleurs des résistances — n3-universal rev 0.3.0"
    ws["A1"].font = f_title
    ws["A2"] = ("Bagues CALCULÉES (code CEI 60062) par tools/couleurs_resistances.py à partir de la BOM ; plages de tolérance : "
                "generator/tolerances.py. Le nom de chaque couleur est écrit dans la cellule (daltonisme, impression en gris). "
                "Même contenu : COULEURS_RESISTANCES.md et exports/couleurs-resistances.svg.")
    ws["A2"].font = f_sub
    r = 4
    ws.cell(row=r, column=1, value="Tableau de lecture").font = f_bold
    r += 1
    header(ws, r, ["Couleur", "Chiffre", "Multiplicateur", "Tolérance"])
    mult = {-2: "×0,01", -1: "×0,1", 0: "×1", 1: "×10", 2: "×100", 3: "×1 k", 4: "×10 k", 5: "×100 k",
            6: "×1 M", 7: "×10 M", 8: "×100 M", 9: "×1 G"}
    for nom, dig, e, tol, _, _ in C.COULEURS:
        r += 1
        swatch(ws.cell(row=r, column=1), nom)
        for j, v in enumerate(("—" if dig is None else dig, mult[e], tol or "—"), 2):
            c = ws.cell(row=r, column=j, value=v)
            c.font, c.alignment, c.border = f_base, Alignment(horizontal="center"), border
    r += 2
    ws.cell(row=r, column=1, value="Mode d'emploi").font = f_bold
    for line in ("1. Tenir la résistance avec la bague de tolérance (or, un peu plus écartée) à droite ; lire de gauche à droite.",
                 "2. 4 bagues = 2 chiffres, multiplicateur, tolérance ; 5 bagues = 3 chiffres, multiplicateur, tolérance. "
                 "Stock actuel (1/4 W, 5 %) : 4 bagues ; résistances 1 % : 5 bagues.",
                 "3. Vérification conseillée : mesurer au multimètre en mode ohm (marron et rouge, orange et rouge se confondent sous un mauvais éclairage)."):
        r += 1
        ws.cell(row=r, column=1, value=line).font = f_base
    r += 2
    ws.cell(row=r, column=1, value="Valeurs de la carte (une ligne par valeur du BOM)").font = f_bold
    r += 1
    header(ws, r, ["Valeur", "4 bagues (5 %) : 1", "2", "3", "4", "5 bagues (1 %) : 1", "2", "3", "4", "5", "Références"])
    for row in C.valeurs_carte(res):
        r += 1
        ws.cell(row=r, column=1, value=row["texte"]).font = f_bold
        for k, nom in enumerate(row["b4"]):
            swatch(ws.cell(row=r, column=2 + k), nom)
        for k, nom in enumerate(row["b5"]):
            swatch(ws.cell(row=r, column=6 + k), nom)
        ws.cell(row=r, column=11, value=C.compress_refs(row["refs"])).font = f_base
        ws.row_dimensions[r].height = 20
    r += 2
    ws.cell(row=r, column=1, value="Valeurs de remplacement (série E12, 4 bagues, 5 %)").font = f_bold
    r += 1
    header(ws, r, ["Références", "Classe", "Valeur", "1", "2", "3", "4", "Plage"])
    for g in C.remplacements(res):
        refs = C.compress_refs(g["refs"]) + (f" ({I.TOL.profils_label(g['profs'])})" if g["profs"] else "")
        plage = g["plage"] + (f" ({g['condition']})" if g["condition"] else "") + " " + g["tag"]
        lignes = g["liste"] if g["liste"] is not None else [(None, None)]
        for v, bands in lignes:
            r += 1
            ws.cell(row=r, column=1, value=refs).font = f_base
            c = ws.cell(row=r, column=2, value=g["classe"])
            c.font = f_bold
            c.fill = fill_precis if g["classe"] == T_PRECIS else fill_tolerant
            ws.cell(row=r, column=3, value=C.ohms_txt(v) if v is not None else "toute valeur").font = f_bold
            for k, nom in enumerate(bands or []):
                swatch(ws.cell(row=r, column=4 + k), nom)
            ws.cell(row=r, column=8, value=plage).font = f_base
    r += 2
    ws.cell(row=r, column=1, value="Condensateurs : un électrolytique a un sens de pose imposé (+ sérigraphié). Sur un céramique, « 104 » = 100 nF "
                                   "(10 × 10⁴ pF) [à vérifier] sur la pièce d'Oliv.").font = f_sub
    widths(ws, [26, 12, 15, 11, 11, 13, 11, 11, 11, 11, 40])
    ws.freeze_panes = "A4"


def build(OUT):
    wb = Workbook()

    # ================================================================== feuille Prix
    wp = wb.active
    wp.title = "Prix"
    wp["A1"] = "Catalogue des prix — fournisseurs marocains"
    wp["A1"].font = f_title
    wp["A2"] = (f"Relevé le {DATE} sur les pages produits, prix en DH tels qu'affichés (TTC). Cellules bleues = à mettre à jour ; "
                "toutes les autres feuilles se recalculent depuis celle-ci.")
    wp["A2"].font = f_sub
    PH = ["ID", "Article", "Fournisseur", "Prix du lot (DH)", "Taille du lot", "Unité de vente", "Prix unitaire (DH)",
          "Source", "Lien", "Remarque achat", "Relevé le"]
    header(wp, 4, PH)
    ids = list(K.CAT) + [s[0] for s in K.SHARED]
    names = {**{k: v[1] for k, v in K.CAT.items()}, **{s[0]: s[1] for s in K.SHARED}}
    for i, aid in enumerate(ids):
        r = 5 + i
        four, lot, n, unite, url, src, rem = PRIX[aid]
        vals = [aid, names[aid], four, lot, n, unite, f'=IF(D{r}="","",D{r}/E{r})', src, "lien" if url else "", rem, DATE]
        for j, v in enumerate(vals, 1):
            c = wp.cell(row=r, column=j, value=v)
            c.font = f_base
            c.alignment = wrap if j in (2, 10) else top
            c.border = border
        for j in (4, 5):
            wp.cell(row=r, column=j).font = f_input
        wp.cell(row=r, column=4).number_format = MONEY
        wp.cell(row=r, column=7).number_format = MONEY
        if url:
            wp.cell(row=r, column=9).hyperlink = url
            wp.cell(row=r, column=9).font = f_link
        if src == "Import LCSC":
            for j in range(1, 12):
                wp.cell(row=r, column=j).fill = fill_imp
    PLAST = 4 + len(ids)
    widths(wp, [16, 44, 20, 12, 9, 16, 12, 12, 7, 60, 11])
    wp.freeze_panes = "C5"
    wp.auto_filter.ref = f"A4:K{PLAST}"
    PR = f"Prix!$A$5:$A${PLAST}"


    def look(col, r):
        return f"INDEX(Prix!${col}$5:${col}${PLAST},MATCH($A{r},{PR},0))"


    # ================================================================== feuilles projet
    PCOLS = ["ID", "Catégorie", "Article", "Réf. carte", "Rôle", "Qté", "Statut", "Fournisseur", "Prix unitaire (DH)",
             "Coût (DH)", "Remarques", "Lien", "Classe", "Plage ou valeur imposée", "Bagues (4, 5 %)"]
    proj_total_cells = {}
    proj_rows = {}
    for prof, title in I.PROFILES.items():
        ws = wb.create_sheet(I.SHEET[prof])
        rows = profile_rows(prof, split=True)
        proj_rows[prof] = rows
        ws["A1"] = title
        ws["A1"].font = f_title
        ws["A2"] = (f"Carte n3-universal rev 0.3.0 — composants à poser et à acheter pour UNE unité. Prix du {DATE} "
                    "(feuille Prix). Les quantités (bleu) sont modifiables ; l'achat groupé arrondi aux lots est dans « Global ».")
        ws["A2"].font = f_sub
        r = 4
        ws.cell(row=r, column=1, value="Consignes de pose de ce profil").font = f_bold
        for line in CONSIGNES[prof]:
            r += 1
            c = ws.cell(row=r, column=2, value="• " + line)
            c.font = f_base
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=11)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[r].height = 27 if len(line) > 130 else 15
        r += 2
        sum_row = r
        hdr = sum_row + 6
        first, last = hdr + 1, hdr + len(rows)
        J = f"J{first}:J{last}"
        G = f"G{first}:G{last}"
        I_ = f"I{first}:I{last}"
        labels = [
            ("Total à acheter, une unité (DH)", f'=SUMIFS({J},{G},"{A}")'),
            ("Options (DH)", f'=SUMIFS({J},{G},"{O}")'),
            ("Déjà possédé — valeur indicative (DH)", f'=SUMIFS({J},{G},"{P}")'),
            ("Articles à acheter sans prix en ligne (import LCSC, quincaillerie, PCB)",
             f'=SUMPRODUCT(({G}="{A}")*({I_}=""))'),
        ]
        for k, (lab, fml) in enumerate(labels):
            rr = sum_row + k
            a = ws.cell(row=rr, column=3, value=lab)
            a.font = f_bold
            a.fill = fill_tot
            v = ws.cell(row=rr, column=10, value=fml)
            v.font = f_bold
            v.fill = fill_tot
            v.number_format = MONEY if k < 3 else "0"
            for j in range(4, 10):
                ws.cell(row=rr, column=j).fill = fill_tot
        proj_total_cells[prof] = (f"J{sum_row}", f"J{sum_row + 1}")
        header(ws, hdr, PCOLS)
        prev, band = None, 0
        for i, row in enumerate(rows):
            rr = first + i
            if row["cat"] != prev:
                band ^= 1
                prev = row["cat"]
            src = PRIX[row["id"]][5]
            rem = row["remarque"]
            vals = [row["id"], row["cat"], row["article"], row["refs"], row["role"], row["qty"], row["statut"],
                    f"={look('C', rr)}", f'=IFERROR({look("G", rr)},"")', f'=IF(I{rr}="","",F{rr}*I{rr})', rem,
                    "lien" if PRIX[row["id"]][4] else ""]
            fl = fill_for(row["statut"], src) or fill_cat[band]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=rr, column=j, value=v)
                c.font = f_base
                c.alignment = wrap if j in (3, 4, 5, 11) else top
                c.border = border
                c.fill = fl
            # classe de tolérance (R et C seulement) : couleur ET texte
            for j, v in ((13, row["classe"]), (14, row["plage"]), (15, row["bagues"])):
                c = ws.cell(row=rr, column=j, value=v)
                c.font = f_bold if j == 13 else f_base
                c.alignment = wrap
                c.border = border
                c.fill = {T_PRECIS: fill_precis, T_TOL: fill_tolerant}.get(row["classe"], fl)
            ws.cell(row=rr, column=1).font = Font(name=F, size=8, color="888888")
            ws.cell(row=rr, column=6).font = f_input
            ws.cell(row=rr, column=8).font = f_link_sheet
            ws.cell(row=rr, column=9).font = f_link_sheet
            ws.cell(row=rr, column=9).number_format = MONEY
            ws.cell(row=rr, column=10).number_format = MONEY
            if PRIX[row["id"]][4]:
                ws.cell(row=rr, column=12).hyperlink = PRIX[row["id"]][4]
                ws.cell(row=rr, column=12).font = f_link
            if rem and any(w in rem for w in ("NE PAS", "OBLIGATOIRE", "JAMAIS", "ATTENTION", "INTERDIT")):
                ws.cell(row=rr, column=11).font = f_warn
        widths(ws, [13, 22, 34, 22, 40, 6, 12, 15, 11, 11, 58, 6, 11, 40, 24])
        ws.freeze_panes = ws.cell(row=hdr + 1, column=4)
        ws.auto_filter.ref = f"A{hdr}:O{last}"
        ws.sheet_view.zoomScale = 90

    # ================================================================== feuille Global
    wg = wb.create_sheet("Global", 0)
    wg["A1"] = "Liste globale d'achats — 4 unités n3-universal (msp1, n3pp, ffp5cs 230 V, ffp5cs 12 V)"
    wg["A1"].font = f_title
    wg["A2"] = ("Quantités tirées des feuilles projet (formules) + rechange conseillée (bleu, modifiable), arrondies aux lots "
                f"vendus par les boutiques. Prix du {DATE}, feuille Prix.")
    wg["A2"].font = f_sub
    GCOLS = ["ID", "Catégorie", "Article", "Statut", "msp1", "n3pp", "ffp5cs 230V", "ffp5cs 12V", "Total 4 unités",
             "Rechange", "Qté à acheter", "Taille du lot", "Nb de lots", "Prix du lot (DH)", "Coût (DH)", "Fournisseur",
             "Source", "Remarque achat", "Lien"]
    # lignes globales : (id, statut) présents dans au moins un profil
    keys = []
    for prof in I.PROFILES:
        for row in proj_rows[prof]:
            k = (row["id"], row["statut"])
            if k not in keys:
                keys.append(k)
    order = list(K.CAT)
    keys.sort(key=lambda k: (K.CAT[k[0]][0], order.index(k[0]), {A: 0, P: 1, O: 2}[k[1]]))
    sum_row = 4
    hdr = 14
    first = hdr + 1
    last = hdr + len(keys)
    shared_hdr = last + 3
    shared_first = shared_hdr + 1
    shared_last = shared_first + len(K.SHARED) - 1
    O_ = f"O{first}:O{last}"
    D_ = f"D{first}:D{last}"
    N_ = f"N{first}:N{last}"
    K_ = f"K{first}:K{last}"
    glabels = [
        ("Total à acheter, 4 unités, arrondi aux lots (DH)", f'=SUMIFS({O_},{D_},"{A}")+SUM(O{shared_first}:O{shared_last})'),
        ("  dont outillage et consommables partagés (DH)", f"=SUM(O{shared_first}:O{shared_last})"),
        ("Options, si toutes prises (DH)", f'=SUMIFS({O_},{D_},"{O}")'),
        ("Déjà possédé — valeur indicative (DH)", f'=SUMIFS({O_},{D_},"{P}")'),
        ("Lignes à acheter sans prix en ligne (import LCSC, quincaillerie, PCB)",
         f'=SUMPRODUCT(({D_}="{A}")*({K_}>0)*({N_}=""))'),
    ]
    for k, (lab, fml) in enumerate(glabels):
        rr = sum_row + k
        a = wg.cell(row=rr, column=3, value=lab)
        a.font = f_bold
        for j in range(3, 16):
            wg.cell(row=rr, column=j).fill = fill_tot
        v = wg.cell(row=rr, column=15, value=fml)
        v.font = f_bold
        v.number_format = MONEY if k < 4 else "0"
    # coût par unité (somme des feuilles projet, sans arrondi aux lots)
    rr = sum_row + 6
    wg.cell(row=rr, column=3, value="Coût d'UNE unité (à l'unité, sans arrondi aux lots)").font = f_bold
    for j, prof in enumerate(I.PROFILES):
        wg.cell(row=rr, column=5 + j, value=I.SHEET[prof]).font = f_bold
        c = wg.cell(row=rr + 1, column=5 + j, value=f"='{I.SHEET[prof]}'!{proj_total_cells[prof][0]}")
        c.font = f_link_sheet
        c.number_format = MONEY
        c2 = wg.cell(row=rr + 2, column=5 + j, value=f"='{I.SHEET[prof]}'!{proj_total_cells[prof][1]}")
        c2.font = f_link_sheet
        c2.number_format = MONEY
    wg.cell(row=rr + 1, column=3, value="À acheter (DH)").font = f_base
    wg.cell(row=rr + 2, column=3, value="Options (DH)").font = f_base

    header(wg, hdr, GCOLS)
    prev, band = None, 0
    for i, (aid, st) in enumerate(keys):
        r = first + i
        ci, des, spare = K.CAT[aid]
        if K.CATS[ci] != prev:
            band ^= 1
            prev = K.CATS[ci]
        qf = []
        for prof in I.PROFILES:
            s = I.SHEET[prof]
            qf.append(f"=SUMIFS('{s}'!$F:$F,'{s}'!$A:$A,$A{r},'{s}'!$G:$G,$D{r})")
        if st != A:
            spare = 0
        vals = [aid, K.CATS[ci], des, st, *qf, f"=SUM(E{r}:H{r})", spare,
                f"=IF(I{r}=0,0,I{r}+J{r})", f"={look('E', r)}", f"=IF(K{r}=0,0,ROUNDUP(K{r}/L{r},0))",
                f'=IF({look("D", r)}="","",{look("D", r)})', f'=IF(N{r}="","",M{r}*N{r})', f"={look('C', r)}",
                f"={look('H', r)}", PRIX[aid][6], "lien" if PRIX[aid][4] else ""]
        fl = fill_for(st, PRIX[aid][5]) or fill_cat[band]
        for j, v in enumerate(vals, 1):
            c = wg.cell(row=r, column=j, value=v)
            c.font = f_base
            c.alignment = wrap if j in (3, 18) else top
            c.border = border
            c.fill = fl
        wg.cell(row=r, column=1).font = Font(name=F, size=8, color="888888")
        for j in range(5, 9):
            wg.cell(row=r, column=j).font = f_link_sheet
        wg.cell(row=r, column=9).font = f_bold
        wg.cell(row=r, column=10).font = f_input
        wg.cell(row=r, column=14).number_format = MONEY
        wg.cell(row=r, column=15).number_format = MONEY
        if PRIX[aid][4]:
            wg.cell(row=r, column=19).hyperlink = PRIX[aid][4]
            wg.cell(row=r, column=19).font = f_link

    wg.cell(row=shared_hdr - 1, column=1, value="Outillage et consommables partagés (une fois pour les 4 unités)").font = f_bold
    header(wg, shared_hdr, GCOLS)
    for i, (aid, des, rem) in enumerate(K.SHARED):
        r = shared_first + i
        vals = [aid, "Outillage partagé", des, A, "", "", "", "", 4 if aid == "DUPONT" else 1, 0, f"=I{r}+J{r}", f"={look('E', r)}",
                f"=ROUNDUP(K{r}/L{r},0)", f'=IF({look("D", r)}="","",{look("D", r)})', f'=IF(N{r}="","",M{r}*N{r})',
                f"={look('C', r)}", f"={look('H', r)}", rem + " " + PRIX[aid][6], "lien" if PRIX[aid][4] else ""]
        for j, v in enumerate(vals, 1):
            c = wg.cell(row=r, column=j, value=v)
            c.font = f_base
            c.alignment = wrap if j in (3, 18) else top
            c.border = border
        wg.cell(row=r, column=9).font = f_input
        wg.cell(row=r, column=1).font = Font(name=F, size=8, color="888888")
        wg.cell(row=r, column=14).number_format = MONEY
        wg.cell(row=r, column=15).number_format = MONEY
        if PRIX[aid][4]:
            wg.cell(row=r, column=19).hyperlink = PRIX[aid][4]
            wg.cell(row=r, column=19).font = f_link
    widths(wg, [13, 22, 38, 12, 10, 10, 11, 11, 9, 9, 9, 7, 7, 10, 11, 15, 11, 52, 6])
    wg.freeze_panes = wg.cell(row=hdr + 1, column=4)
    wg.auto_filter.ref = f"A{hdr}:S{last}"
    wg.sheet_view.zoomScale = 90

    # ================================================================== Lisez-moi
    wl = wb.create_sheet("Lisez-moi", 0)
    L = [
        ("Achats n3-universal — 4 projets", f_title),
        (f"Carte universelle rev 0.3.0 (hardware/n3-universal). Prix relevés le {DATE} chez les boutiques marocaines en ligne ; modules relais relevés le {DATE_REV03}.", f_sub),
        ("", None),
        ("Feuilles", f_bold),
        ("Global — tout ce qu'il faut acheter pour les 4 unités, rechange comprise, arrondi aux lots vendus, avec le coût total.", f_base),
        ("msp1, n3pp, ffp5cs 230V, ffp5cs 12V — une feuille par projet : consignes de pose, composants à poser sur la carte et ce qui se branche autour, coût d'une unité.", f_base),
        ("Prix — catalogue unique (fournisseur, prix, lien). Changer un prix ici met tout le classeur à jour.", f_base),
        ("Code couleurs — lecture des bagues des résistances, bagues de chaque valeur de la carte, valeurs de remplacement (série E12).", f_base),
        ("", None),
        ("Cellules modifiables (texte bleu)", f_bold),
        ("Qté dans les feuilles projet ; Rechange dans Global ; Prix du lot et Taille du lot dans Prix. Le reste est calculé.", f_base),
        ("", None),
        ("Statuts et couleurs", f_bold),
        ("À acheter — compté dans les totaux. Fond rose = introuvable au Maroc, à mettre dans le colis LCSC combiné avec la commande JLCPCB (COMMANDE.md §2).", f_base),
        ("Option — fond jaune : utile mais pas indispensable (BME280, INA226 supplémentaires, microSD). Total séparé.", f_base),
        ("Déjà possédé — fond vert : TP4056, batterie AGM, régulateur PWM, panneau 12 V. Valeur indicative, hors total.", f_base),
        ("Résistances et condensateurs (colonnes Classe, Plage, Bagues, à droite des feuilles projet) : PRÉCIS (cellule rouge pâle) = valeur ou rapport imposé ; "
         "TOLÉRANT (cellule verte pâle) = toute valeur de la plage convient. La classe est aussi écrite en toutes lettres. Source : generator/tolerances.py. "
         "Le sens de pose d'un condensateur polarisé reste imposé.", f_base),
        ("", None),
        ("Points à retenir avant d'acheter", f_bold),
        ("1. Trois pièces ne se trouvent pas au Maroc : les deux TVS (1.5KE6.8A, 1.5KE18A) → LCSC ; prévoir aussi le PCB (JLCPCB). Les ajouter au même colis.", f_warn),
        ("2. Boîtiers : la carte mesure 278 × 91 mm → coffret d'au moins 300 mm de long ; sur ffp5cs, prévoir la place des modules relais au-dessus de la carte.", f_base),
        ("3. Borniers KF301 vendus « pas 5,0 mm » : ils entrent dans les trous 5,08 en 2 et 3 pôles ; en 4 pôles, présenter avant de souder.", f_base),
        ("4. Modules I2C (OLED, DS3231, BME280, INA226) : vérifier l'ordre des broches avant d'enficher (supports = GND-VCC-SCL-SDA), sinon fils Dupont.", f_warn),
        ("5. Lecteur microSD « pour Arduino » : type Catalex (régulateur + tampon) = ne convient pas. Chercher un module 3,3 V direct.", f_base),
        ("6. Modules relais : ACTIFS A L'ÉTAT HAUT uniquement (KY-019). Essai sur table avant d'en acheter plusieurs (collage franc en 3,3 V à travers 1 kΩ) et regarder le dessous : pas d'écart visible entre 230 V et basse tension = pas d'achat.", f_warn),
        ("7. Pas de panneau 6 V 5 W au Maroc : 6 V 3,8 W retenu (marge ×3 en hiver selon ALIMENTATION.md).", f_base),
        ("8. Presse-étoupes, porte-fusible lame et fil unipolaire : pas en ligne, quincaillerie / électricien / accessoires auto.", f_base),
        ("9. Cavalier JP22 (en parallèle de la diode D5). ÔTÉ : carte seule, ou carte + USB du DevKit, sans risque ; la source doit donner 5,2 V. POSÉ : USB seul (établi), ou source à 5,0 V ; alors JAMAIS l'USB et l'alimentation ensemble.", f_warn),
        ("10. Prix non relevés au 22/11/2026 : 1N5822, 220 µF, bloc 5 V 3 A, protection amont. À compléter dans la feuille Prix.", f_base),
        ("", None),
        ("Mise à jour", f_bold),
        ("Classeur généré depuis la BOM : `python3 achats/build_achats.py` (dossier hardware/n3-universal). Prix : achats/prix.py ; "
         "pose par profil : achats/inventaire.py. La CI échoue si la BOM change sans que cette liste suive.", f_base),
        ("", None),
        ("Limites", f_bold),
        ("Prix tels qu'affichés au relevé ; stocks variables (plusieurs articles en rupture, signalés). Certains prix viennent d'une fourchette de variantes "
         "(bas de fourchette retenu) : à confirmer au panier. Les quantités de câble et de presse-étoupes sont des estimations à ajuster à l'installation.", f_base),
    ]
    for i, (t, fnt) in enumerate(L, 1):
        c = wl.cell(row=i, column=1, value=t)
        if fnt:
            c.font = fnt
        c.alignment = Alignment(wrap_text=True, vertical="top")
    wl.column_dimensions["A"].width = 140
    for i, (t, _) in enumerate(L, 1):
        if len(t) > 150:
            wl.row_dimensions[i].height = 30

    build_codes_couleurs(wb)

    for ws in wb.worksheets:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_options.gridLines = False
    wb.calculation.fullCalcOnLoad = True
    wb.save(OUT)
    return len(keys)
