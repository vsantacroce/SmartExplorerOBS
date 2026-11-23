#!/usr/bin/env python3
"""controle.py — Étape 5 : contrôle de la note assemblée (règles de type 1). Aucun LLM.

Vérifie, sans jamais corriger le contenu :
  1. complétude    : chaque zone de l'inventaire est dans la note ou dans rejets_final.json ;
  2. texte natif   : présent mot à mot et dans l'ordre ;
  3. texte scanné  : transcription de l'agent comparée à l'OCR (seconde lecture) ;
  4. chiffres      : chaque valeur d'un tableau transcrit par lecture d'image est relue par OCR
                     (deux passes, la seconde zoomée) ; une valeur introuvable reçoit un ⚠ dans le
                     callout replié — la valeur elle-même n'est jamais modifiée ;
                     les totaux sont recalculés : un écart est une incohérence de la source, signalée ;
  5. images        : toutes présentes, non vides, noms uniques ;
  6. forme         : YAML, types de callouts, plan du document repris tel quel.
  7. défauts connus : signatures des défauts déjà constatés (registre charte.yaml › defauts_connus) ;
                     une détection = ALERTE (stderr + controle.json › defauts_connus), rien n'est corrigé ici.
Écrit <travail>/livraison/controle.json et complète rapport.json. Si des chiffres restent douteux, prépare le lot
<travail>/lots/agent_verification_01 (relecture à l'image par un sous-agent), puis :
  python3 controle.py dossier_travail --appliquer   → ⚠ seulement sur les valeurs non confirmées, ZIP reconstruit.

Usage : python3 controle.py dossier_travail [charte.yaml]
"""
import json
import os
import re
import sys
import zipfile
from collections import Counter
from difflib import SequenceMatcher

import yaml
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from assemble import charger, texte_natif_md  # noqa: E402

CALLOUTS_PERMIS = {"info", "success", "quote", "danger", "note", "abstract"}


# ───────────────────────── outils texte ─────────────────────────
def nettoyer_md(md):
    """Markdown → texte brut comparable : liens, surlignage, gras, puces, titres, callouts retirés."""
    md = re.sub(r"^---\n.*?\n---\n", "", md, flags=re.S)                        # YAML
    md = re.sub(r"> \[!abstract\] Plan \(généré[^\n]*\n(>[^\n]*\n?)*", "", md)    # plan généré (copie des titres)
    md = re.sub(r"!\[\[[^\]]+\]\]", " ", md)                                      # images
    md = re.sub(r"\[\[[^\]|]*\|([^\]]+)\]\]", r"\1", md)                          # [[cible|texte]]
    md = re.sub(r"\[\[([^\]]+)\]\]", r"\1", md)
    md = re.sub(r"^>\s?\[![\w-]+\]-?.*$", " ", md, flags=re.M)                    # en-tête de callout
    md = re.sub(r"\s\^[\w-]+$", "", md, flags=re.M)                               # ancres de bloc
    md = re.sub(r"</?small>|==|\*\*|^#+ |^>\s?", " ", md, flags=re.M)
    return md


def mots(t):
    return re.findall(r"\w+", (t or "").lower())


def chercher(seq, sous, debut=0):
    """Position de la sous-suite contiguë `sous` dans `seq` à partir de `debut`, sinon -1."""
    n = len(sous)
    if not n:
        return debut
    premier = sous[0]
    for i in range(debut, len(seq) - n + 1):
        if seq[i] == premier and seq[i:i + n] == sous:
            return i
    return -1


# ───────────────────────── outils chiffres ─────────────────────────
NOMBRE = re.compile(r"\(?-?\$?\d[\d,.’' ]*\d%?\)?|\(?-?\d%?\)?")


def normaliser_nombre(t):
    neg = t.strip().startswith("(") and t.strip().endswith(")") or t.strip().startswith("-")
    chiffres = re.sub(r"[^\d.]", "", t.replace(",", ""))
    chiffres = chiffres.strip(".")
    return ("-" if neg else "") + chiffres if chiffres else None


def nombres(t):
    return [n for n in (normaliser_nombre(m.group(0)) for m in NOMBRE.finditer(t or "")) if n and len(n.lstrip("-")) >= 1]


PASSES_OCR = ((2, 6), (2, 4), (3, 6), (3, 4))      # (zoom, mode de page) ; image binarisée, chiffres seulement


def ocr_mots(img):
    """Lectures OCR successives de la capture (zoom ×2 et ×3, deux découpages de page).
    Renvoie les nombres lus (toutes passes confondues) et leurs boîtes pour l'arbitrage."""
    import cv2
    import numpy as np
    import pytesseract
    lus, boites = Counter(), []
    gris = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
    for facteur, psm in PASSES_OCR:
        g = cv2.resize(gris, None, fx=facteur, fy=facteur, interpolation=cv2.INTER_CUBIC)
        g = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        d = pytesseract.image_to_data(g, config=f"--psm {psm} -c tessedit_char_whitelist=0123456789,.()%$-",
                                      output_type=pytesseract.Output.DICT)
        for t, x, y, w, h in zip(d["text"], d["left"], d["top"], d["width"], d["height"]):
            for n in nombres(t):
                lus[n] += 1
                boites.append((n, [x / facteur, y / facteur, (x + w) / facteur, (y + h) / facteur]))
    return lus, boites


def arbitrer(img, valeur_tab, boites):
    """Zoom ×4 sur chaque mot OCR proche de la valeur : la valeur du tableau est-elle lisible là ?"""
    import cv2
    import numpy as np
    import pytesseract
    for n, (x0, y0, x1, y1) in boites:
        if SequenceMatcher(None, valeur_tab, n).ratio() < 0.7:
            continue
        recadre = img.crop((max(0, x0 - 6), max(0, y0 - 6), min(img.width, x1 + 6), min(img.height, y1 + 6))).convert("L")
        g = cv2.resize(np.array(recadre), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        for im in (g, cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]):
            for psm in (7, 8):
                t = pytesseract.image_to_string(im, config=f"--psm {psm} -c tessedit_char_whitelist=0123456789,.()%$-")
                if valeur_tab.lstrip("-") in [v.lstrip("-") for v in nombres(t)]:
                    return True
    return False


def lignes_tableau(md):
    out = []
    for l in (md or "").split("\n"):
        l = l.strip()
        if not l.startswith("|") or (re.fullmatch(r"\|[\s:|-]+\|?", l) and "-" in l):   # ligne d'en-tête vide gardée (défaut D11)
            continue
        out.append([c.strip() for c in l.strip("|").split("|")])
    return out


def valeur(c):
    n = normaliser_nombre(c) if re.fullmatch(r"\(?-?\$?[\d,.’' ]+%?\)?", c or "") else None
    try:
        return float(n) if n else None
    except ValueError:
        return None


def decimales(c):
    m = re.search(r"[.,](\d+)\D*$", (c or "").replace(",", "") if "." in (c or "") else "")
    return len(m.group(1)) if m else 0


def juste(somme, v, cellules):
    """Égalité à l'arrondi près : chaque terme imprimé peut être arrondi d'une demi-unité."""
    unite = 10 ** -max([decimales(x) for x in cellules] + [0])
    return abs(somme - v) <= max(0.5 * unite * len(cellules), abs(v) * 1e-6)


def verifier_totaux(md):
    """Totaux recalculés. Colonne « Total » = somme des autres colonnes de la ligne (hors %).
    Ligne « Total… » = somme des lignes depuis le dernier intertitre sans chiffres ou le total précédent."""
    ecarts, confirmes = [], set()          # confirmes : valeurs dont la somme tombe juste (lecture confirmée)
    norm = lambda c: normaliser_nombre(c).lstrip("-") if c and valeur(c) is not None else None
    lignes = lignes_tableau(md)
    if len(lignes) < 3:
        return ecarts, confirmes
    entete = lignes[0]
    pct = lambda c: (c or "").strip().endswith("%")
    j_total = next((j for j, h in enumerate(entete) if j and re.fullmatch(r"\W*(total|somme)\W*", h, re.I)), None)
    debut, debuts = 1, [1]                   # bloc courant ; débuts possibles depuis le dernier total
    for i, l in enumerate(lignes[1:], 1):
        nums = [valeur(x) for x in l[1:]]
        if j_total is not None and j_total < len(l) and valeur(l[j_total]) is not None and not pct(l[j_total]):
            elems = [valeur(l[j]) for j in range(1, len(l)) if j != j_total and not pct(l[j]) and valeur(l[j]) is not None]
            cells = [l[j] for j in range(1, len(l)) if j != j_total and not pct(l[j]) and valeur(l[j]) is not None]
            ok = juste(sum(elems), valeur(l[j_total]), cells)
            if len(elems) >= 2 and ok:
                confirmes.update(norm(l[j]) for j in range(1, len(l)) if not pct(l[j]) and norm(l[j]))
            if len(elems) >= 2 and not ok:
                ecarts.append({"ligne": l[0], "colonne": entete[j_total], "imprime": l[j_total],
                               "somme_calculee": round(sum(elems), 4), "sens": "ligne"})
        if all(n is None for n in nums):          # intertitre (« Expenses: ») : nouveau bloc
            debut = i + 1
            debuts.append(i + 1)
            continue
        if not re.match(r"^\W*(total|sum|somme)\b", l[0], re.I):
            continue
        for j in range(1, len(l)):
            v = valeur(l[j])
            trouve = False
            for d in sorted(set(debuts), reverse=True):        # bloc seul, puis blocs précédents regroupés
                cells = [r[j] for r in lignes[d:i] if j < len(r) and valeur(r[j]) is not None]
                if v is None or len(cells) < 2:
                    continue
                if juste(sum(valeur(x) for x in cells), v, cells):
                    confirmes.update(norm(r[j]) for r in lignes[d:i + 1] if j < len(r) and norm(r[j]))
                    trouve = True
                    break
            cells = [r[j] for r in lignes[debut:i] if j < len(r) and valeur(r[j]) is not None]
            elems = [valeur(x) for x in cells]
            if v is None or len(elems) < 2 or trouve:
                continue
            else:
                ecarts.append({"ligne": l[0], "colonne": entete[j] if j < len(entete) else j, "imprime": l[j],
                               "somme_calculee": round(sum(elems), 4), "sens": "colonne"})
        debut, debuts = i + 1, [i + 1]
    return ecarts, confirmes


# ───────────────────────── défauts connus (registre : charte.yaml › defauts_connus) ─────────────────────────
# Chaque détecteur reconnaît la signature d'un défaut déjà constaté. Il ne corrige rien : il déclenche
# l'alerte, et le SKILL.md applique la procédure du registre (correction du document, puis du programme).
ENUMERATION = re.compile(r"^\s*(\(?\d{1,2}[.)]|[A-ZÀ-Ý][a-zà-ÿ]+ \d{1,2}\s?:)\s")


def regles_horizontales(img):
    """Filets horizontaux longs (≥ 30 % de la largeur) hors en-tête et pied de page : (x0, x1, y)."""
    import cv2
    import numpy as np
    gris = np.asarray(img.convert("L"))
    _, b = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = b.shape
    b = cv2.dilate(b, np.ones((5, 1), np.uint8))                     # tolère l'inclinaison du scan
    horiz = cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, w // 10), 1)))
    horiz = cv2.dilate(horiz, np.ones((15, 25), np.uint8))          # recolle un filet coupé en marches (scan incliné)
    n, _, st, _ = cv2.connectedComponentsWithStats(horiz)
    return [(int(x), int(x + bw), y + bh / 2) for x, y, bw, bh, _ in st[1:]
            if bw >= 0.3 * w and bh <= 45 and 0.12 * h < y < 0.88 * h]


def encadre(img):
    """La capture est-elle un encadré (filets verticaux sur les deux bords) ?"""
    import cv2
    import numpy as np
    gris = np.asarray(img.convert("L"))
    _, bw = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = bw.shape
    bw = cv2.dilate(bw, np.ones((1, 5), np.uint8))               # tolère l'inclinaison du scan
    vert = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(20, int(0.6 * h)))))
    cols = np.where(vert.any(axis=0))[0]
    return len(cols) > 0 and cols.min() < 0.1 * w and cols.max() > 0.9 * w


def normaliser(s):
    return " ".join(re.sub(r"[^\w ]", " ", s.lower()).split())


def dans_cellule(img, b):
    """Le bloc de texte est-il dans une case de tableau : un filet vertical juste à sa gauche (sur toute sa hauteur)
    et un filet horizontal juste au-dessus ? Défaut D2 bis (Citibank, fiches de score à colonne de commentaires)."""
    import cv2
    import numpy as np
    gris = np.asarray(img.convert("L"))
    _, bw = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = bw.shape
    ya, yb = max(0, b["y0"] - 5), min(h, b["y1"] + 5)
    if yb - ya < 10:
        return False
    # cas A : un filet vertical juste à gauche du bloc, sur toute sa hauteur (colonne de commentaires)
    if b["x0"] >= 0.08 * w:
        bande = cv2.dilate(bw[ya:yb, max(0, b["x0"] - int(0.12 * w)):b["x0"]], np.ones((1, 3), np.uint8))
        if bande.size:
            vert = cv2.morphologyEx(bande, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(8, int(0.8 * (yb - ya))))))
            if vert.any():
                return True
    # cas B : une ligne de tableau, filet horizontal large juste au-dessus et juste au-dessous du bloc
    marge = max(6, int(0.03 * h))
    horiz = cv2.morphologyEx(cv2.dilate(bw, np.ones((5, 25), np.uint8)), cv2.MORPH_OPEN,     # tolère l'inclinaison du scan, relie les segments d'un filet, pas les mots
                             cv2.getStructuringElement(cv2.MORPH_RECT, (max(20, int(0.3 * w)), 1)))
    rangs = np.where(horiz.any(axis=1))[0]
    lignes, debut = [], None                                   # un filet est mince (≤ 14 px dilaté) : une ligne de texte dilatée ne l'est pas
    for i, y in enumerate(rangs):
        if debut is None:
            debut = y
        if i + 1 == len(rangs) or rangs[i + 1] != y + 1:
            if y - debut <= 14:
                lignes.extend(range(debut, y + 1))
            debut = None
    jeu = int(0.4 * (b["y1"] - b["y0"]))                       # l'OCR déborde un peu sur un scan incliné
    dessus = any(b["y0"] - marge <= y <= b["y0"] + jeu for y in lignes)
    dessous = any(b["y1"] - jeu <= y <= b["y1"] + marge for y in lignes)
    return dessus and dessous


ECRITURE = re.compile(r"^\s*\S.*?\b(?:Dr|Cr)\b[^A-Za-z]*[\d][\d  \u00a0'’.,]*\s*$")


def detecter_tableau_aplati(md):
    """Défaut D34 : cellules de tableau rendues en lignes de prose au lieu d'un tableau Markdown."""
    hits, bloc, dans_tableau = [], [], False
    lignes = md.split("\n")
    for i, l in enumerate(lignes + [""]):
        nu = l.strip()
        dans_tableau = nu.startswith("|") or (dans_tableau and nu.startswith(">"))
        if dans_tableau or nu.startswith(">"):
            bloc = []
            continue
        if nu.count("|") >= 2:
            hits.append({"defaut": "D34_tableau_aplati", "zone": f"ligne {i + 1}",
                         "detail": "cellules séparées par des barres hors tableau : « " + nu[:70] + " »"})
            bloc = []
            continue
        if ECRITURE.match(nu):
            bloc.append((i + 1, nu))
            continue
        if len(bloc) >= 3:
            hits.append({"defaut": "D34_tableau_aplati", "zone": f"lignes {bloc[0][0]}-{bloc[-1][0]}",
                         "detail": f"{len(bloc)} lignes d'écriture Dr/Cr à la suite hors tableau : « {bloc[0][1][:60]} »"})
        bloc = []
    return hits


def detecter_phrase_coupee(md):
    """Défaut D37 : une phrase du document coupée en deux par le retour à la ligne de la source.

    La diapositive imprime une phrase sur deux lignes ; l'agent recopie le saut de ligne, et
    l'assemblage en fait une puce tronquée suivie d'un fragment orphelin. Signature : une puce
    (ou une ligne de texte) qui finit sans ponctuation forte, puis une ligne qui commence par une
    minuscule ou par une conjonction, sans tiret de liste.
    """
    hits = []
    lignes = md.split("\n")
    debut = 0
    if lignes and lignes[0].strip() == "---":                  # l'entête YAML n'est pas de la prose
        for k in range(1, len(lignes)):
            if lignes[k].strip() == "---":
                debut = k + 1
                break
    for i, l in enumerate(lignes):
        if i < debut:
            continue
        nu = l.strip()
        if not nu or nu.startswith(("|", ">", "#", "!", "```")):
            continue
        tete = re.match(r"^[-*+]\s+(.*)$", nu)
        corps = (tete.group(1) if tete else nu).replace("**", "").strip()
        if not corps or corps[-1] in ".!?:;»)" or len(corps) < 25:
            continue
        for j in range(i + 1, min(i + 3, len(lignes))):
            suite = lignes[j].strip().replace("**", "")
            if not suite:
                continue
            if suite.startswith(("|", ">", "#", "!", "-", "*", "+", "```")):
                break
            if re.match(r"^(?:[a-zà-öø-ÿ]|et\b|ou\b|que\b|qui\b|dont\b)", suite):
                hits.append({"defaut": "D37_phrase_coupee", "zone": f"lignes {i + 1}-{j + 1}",
                             "detail": "« …" + corps[-45:] + " » / « " + suite[:45] + "… »"})
            break
    return hits


def detecter_defauts(travail, inv, s, md, rejets, rapport, c):
    import pytesseract
    hits = []
    rejetes = {r.get("zone"): r for r in rejets if r.get("zone")}
    marques = s.get("agent_manuscrit", [])
    for u in inv["unites"]:
        if u.get("fusionnee_dans") or not u.get("scannee"):
            continue
        img = Image.open(os.path.join(travail, u["image"]))
        w, h = img.size
        figs = [z for z in u["zones"] if z["type"] in ("figure", "tableau")]
        textes = [z for z in u["zones"] if z["type"] in ("texte", "titre")]
        # D1 : tableau à filets horizontaux seulement, resté en texte
        regles = [r for r in regles_horizontales(img)
                  if not any(f["bbox"][0] - 20 <= (r[0] + r[1]) / 2 <= f["bbox"][2] + 20 and f["bbox"][1] - 20 <= r[2] <= f["bbox"][3] + 20 for f in figs)]
        regles.sort(key=lambda r: r[2])
        for r1, r2 in zip(regles, regles[1:]):
            recouvre = min(r1[1], r2[1]) - max(r1[0], r2[0])
            if recouvre < 0.6 * min(r1[1] - r1[0], r2[1] - r2[0]) or not 40 <= r2[2] - r1[2] <= 0.4 * h:
                continue
            dedans = [z["id"] for z in textes if r1[2] - 10 <= (z["bbox"][1] + z["bbox"][3]) / 2 <= r2[2] + 10
                      and max(r1[0], r2[0]) - 20 <= (z["bbox"][0] + z["bbox"][2]) / 2 <= min(r1[1], r2[1]) + 20]
            if dedans:
                hits.append({"defaut": "D1_tableau_filets_horizontaux", "zone": ", ".join(dedans),
                             "detail": f"texte entre deux filets horizontaux (y {int(r1[2])}–{int(r2[2])}) non capturé"})
        # D21 : deux colonnes lues comme un bloc — zones texte qui se chevauchent (fenêtres glissantes de Tesseract)
        paires, fortes = [], []
        for i, a in enumerate(textes):
            for b in textes[i + 1:]:
                ax0, ay0, ax1, ay1 = a["bbox"]
                bx0, by0, bx1, by1 = b["bbox"]
                inter = max(0, min(ax1, bx1) - max(ax0, bx0)) * max(0, min(ay1, by1) - max(ay0, by0))
                petite = min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0))
                if petite > 0 and (ay1 - ay0) > 20 and (by1 - by0) > 20:
                    ta, tb = normaliser(a.get("texte_ocr") or ""), normaliser(b.get("texte_ocr") or "")
                    if inter >= 0.8 * petite and ((ta[:30] and ta[:30] in tb) or (tb[:30] and tb[:30] in ta)):
                        fortes.append((a["id"], b["id"]))      # zone contenue dans une autre, et son texte aussi : vrai doublon
                    elif inter >= 0.35 * petite and (ax1 - ax0) > 0.55 * w and (bx1 - bx0) > 0.55 * w:
                        paires.append((a["id"], b["id"]))      # fenêtres glissantes larges (deux colonnes lues en bloc) ;
                                                               # deux notes de bas de page dont les boîtes se mordent : non
        if fortes or len(paires) >= 3:                         # une fenêtre glissante en produit toute une chaîne
            for a, b in fortes + (paires if len(paires) >= 3 else []):
                hits.append({"defaut": "D21_deux_colonnes_lues_en_bloc", "zone": f"{a}, {b}",
                             "detail": "zones texte larges qui se chevauchent en chaîne (fenêtres glissantes), ou zone contenue dans une autre avec le même texte"})
        # D2 : paragraphe de texte englobé en haut d'une capture
        for f in figs:
            x0, y0, x1, y1 = [int(v) for v in f["bbox"]]
            if encadre(img.crop((x0, y0, x1, y1))):
                continue                                   # texte dans un cadre (« Figure 2. Mission ») : figure de texte, pas une fuite de prose
            crop = img.crop((x0, y0, x1, y1))
            d = pytesseract.image_to_data(crop, output_type=pytesseract.Output.DICT, config="--psm 1")
            blocs = {}
            for i, m in enumerate(d["text"]):
                if m.strip() and float(d["conf"][i]) >= 0:
                    b = blocs.setdefault((d["block_num"][i], d["par_num"][i]), {"mots": [], "y1": 0, "y0": 10 ** 9, "x0": 10 ** 9})
                    b["mots"].append(m)
                    b["y1"] = max(b["y1"], d["top"][i] + d["height"][i])
                    b["y0"] = min(b["y0"], d["top"][i])
                    b["x0"] = min(b["x0"], d["left"][i])
            for b in blocs.values():
                chiffres = sum(bool(re.search(r"\d", m)) for m in b["mots"]) / len(b["mots"])
                phrase = re.search(r"[a-z]{3,}[.!?](\s|$)", " ".join(b["mots"]))   # de la prose, pas des libellés de lignes
                if len(b["mots"]) >= 15 and chiffres < 0.2 and phrase and b["y1"] <= 0.35 * (y1 - y0) \
                        and not dans_cellule(crop, b):   # une phrase dans une case de tableau (colonne « commentaires ») n'est pas une fuite
                    hits.append({"defaut": "D2_paragraphe_dans_capture", "zone": f["id"],
                                 "detail": "prose en haut de la capture : « " + " ".join(b["mots"][:8]) + " … »"})
                    break
        # D3 : titre imprimé court classé note de marge et retiré
        for z in u["zones"]:
            if z["type"] != "marge" or z["id"] not in rejetes:
                continue
            if any(m["zone"] == z["id"] or m.get("cible_zone") == z["id"] for m in marques):
                continue                                   # vraie marque manuscrite
            x0, y0, x1, y1 = [int(v) for v in z["bbox"]]
            if x0 < 0.08 * w or x1 > 0.9 * w:
                continue                                   # dans la marge de la feuille
            d = pytesseract.image_to_data(img.crop((max(0, x0 - 5), max(0, y0 - 5), x1 + 5, y1 + 5)),
                                          output_type=pytesseract.Output.DICT, config="--psm 7")
            mots_, conf = [m for m in d["text"] if m.strip()], [float(k) for k, m in zip(d["conf"], d["text"]) if m.strip()]
            t = " ".join(mots_)
            if conf and sum(conf) / len(conf) >= 80 and re.fullmatch(r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’-]{2,}( [A-Za-zÀ-ÿ0-9'’.-]+){0,3}\s?:?", t):
                hits.append({"defaut": "D3_titre_classe_marge", "zone": z["id"], "detail": f"« {t} » imprimé, retiré comme note de marge"})
        # D8 : paragraphe entier (souvent la 2e colonne) classé note de marge et retiré
        for z in u["zones"]:
            if z["type"] == "marge" and z["id"] in rejetes and len((z.get("texte_ocr") or "").split()) >= 12:
                hits.append({"defaut": "D8_colonne_classee_marge", "zone": z["id"],
                             "detail": "« " + " ".join((z.get("texte_ocr") or "").split()[:8]) + " … » retiré comme note de marge"})
    # D7 : page native dont le seul contenu est une capture pleine page (scan non reconnu)
    for u in inv["unites"]:
        if u.get("fusionnee_dans") or u.get("scannee"):
            continue
        w, h = u["taille"]
        if len(u["zones"]) == 1 and u["zones"][0]["type"] == "figure":
            x0, y0, x1, y1 = u["zones"][0]["bbox"]
            if (x1 - x0) * (y1 - y0) >= 0.8 * w * h:
                hits.append({"defaut": "D7_scan_non_reconnu", "zone": u["zones"][0]["id"], "detail": "page entière capturée comme une image, aucun texte"})
    # D9 : une page pivotée coupée en deux demi-pages (même rotation des deux moitiés)
    par_page = {}
    for u in inv["unites"]:
        if u.get("cote") in ("h", "b"):
            par_page.setdefault(u["page"], []).append(u)
    for page, us in par_page.items():
        if len(us) == 2 and us[0].get("rotation") and us[0].get("rotation") == us[1].get("rotation"):
            hits.append({"defaut": "D9_page_pivotee_coupee", "zone": f"p{page:02d}", "detail": "page pivotée coupée en haut / bas"})
    # D4 : partie énumérée (« 4. … », « Situation 1 : … ») collée au paragraphe précédent
    for u in inv["unites"]:
        if u.get("fusionnee_dans"):
            continue
        for z in u["zones"]:
            r = s["agent_texte"].get(z["id"])
            if not r or r["role"] in ("retirer", "titre"):
                continue
            t = r["texte"] if r["source"] == "vision" else z.get("texte_natif")
            if not t or not ENUMERATION.match(t):
                continue
            debut = re.findall(r"\w+", t)[:6]
            if len(debut) < 3:
                continue
            motif = re.compile(r"\W+".join(map(re.escape, debut)))
            positions = [m.start() for m in motif.finditer(md)]
            ok = any(re.fullmatch(r"[#>\s*=\-]*(<\w+>)?[\s*]*[(\[]?", md[md.rfind("\n", 0, p) + 1:p]) for p in positions)   # la parenthèse de « (1) » appartient à l'énumération   # une note de bas de page commence par <small>
            if positions and not ok:
                p = positions[0]
                hits.append({"defaut": "D4_paragraphe_colle", "zone": z["id"],
                             "detail": "« …" + md[max(md.rfind("\n", 0, p) + 1, p - 30):p + 25].replace("\n", " ") + "… »"})
    # D5 : lignes de texte présentes à la fois dans le corps de la note et dans une transcription de capture
    corps = {" ".join(re.sub(r"^[\s>*=-]+", "", l).replace("**", "").split()).lower()
             for l in md.split("\n") if l.strip() and not l.lstrip().startswith(">")
             and not re.match(r"^#{1,6}\s", l.lstrip())}   # un titre de section n'est pas une prose dupliquée :
                                                            # il reprend légitimement un libellé du schéma qu'il annonce
    for f in rapport.get("figures", []):
        r = s["agent_images"].get(f["zone"]) or {}
        norm_ = lambda t: " ".join(re.sub(r"[^\w]", " ", t or "").lower().split())
        for champ in ("transcription", "texte_figure"):
            if champ == "transcription" and r.get("titre_document") and norm_(r.get(champ)) == norm_(r["titre_document"]):
                continue                 # bandeau de titre : assemble ne pose que la légende, pas la transcription (2026-10-19)
            for l in (r.get(champ) or "").split("\n"):
                n = " ".join(re.sub(r"^[\s>#*=-]+", "", l).replace("**", "").split()).lower()
                if len(n) >= 15 and n in corps:
                    hits.append({"defaut": "D5_texte_en_double", "zone": f["zone"], "detail": f"« {n[:60]} » dans le texte et dans la capture"})
                    break
    # D34 : tableau du corps aplati en lignes (rôle grille non utilisé par l'Agent Texte)
    hits += detecter_tableau_aplati(md)
    # D37 : phrase coupée en deux par le retour à la ligne de la diapositive
    hits += detecter_phrase_coupee(md)
    c["defauts_connus"] = hits
    for hit in hits:
        print(f"ALERTE défaut connu {hit['defaut']} — {hit['zone']} : {hit['detail']}", file=sys.stderr)


# ───────────────────────── programme principal ─────────────────────────
def main(travail, chemin_charte=None):
    charte = yaml.safe_load(open(chemin_charte or os.path.join(ICI, "..", "charte.yaml"), encoding="utf-8"))
    inv, _, s = charger(travail)
    liv = os.path.join(travail, "livraison")
    rapport = json.load(open(os.path.join(liv, "rapport.json"), encoding="utf-8"))
    rejets = json.load(open(os.path.join(liv, "rejets_final.json"), encoding="utf-8"))
    racine = os.path.join(liv, rapport["dossier"])
    chemin_note = os.path.join(racine, rapport["note"])
    md = open(chemin_note, encoding="utf-8").read()
    note_mots = mots(nettoyer_md(md))
    rejetees = {r.get("zone") for r in rejets}
    c = {"texte_manquant": [], "texte_desordre": [], "divergences_scan": [], "zones_absentes": [],
         "chiffres_a_verifier": [], "incoherences_source": [], "images": [], "forme": []}

    # 1-3. texte : natif mot à mot et dans l'ordre ; vision comparé à l'OCR
    # zones de formule passées par l'Agent Formules : LaTeX seul ou capture à la place du texte (vérifiées en 5) ;
    # présence et divergence OCR vérifiées comme les autres, seule la comparaison mot à mot avec la note est sautée
    formules = {f["zone"] for f in rapport.get("formules", [])}
    curseur = 0
    for u in inv["unites"]:
        if u.get("fusionnee_dans"):
            continue
        for z in u["zones"]:
            zid = z["id"]
            if z["type"] == "notes_orateur":
                attendu = mots(z["texte_natif"])
            elif z["type"] in ("titre", "texte"):
                r = s["agent_texte"].get(zid)
                if not r or r["role"] == "retirer" or zid in rejetees:
                    if not r and zid not in rejetees:
                        c["zones_absentes"].append(zid)
                    continue
                if r["source"] == "vision":
                    ocr = " ".join(mots(z.get("texte_ocr")))
                    if ocr and SequenceMatcher(None, " ".join(mots(r["texte"])), ocr).ratio() < 1 - charte["controle"]["texte_scan"]["seuil_divergence"]:
                        c["divergences_scan"].append(zid)
                    attendu = mots(r["texte"])
                else:
                    attendu = mots(texte_natif_md(z, u["taille"][1]))
            else:
                continue
            if zid in formules:              # divergence OCR déjà vérifiée ; seule la comparaison mot à mot est sautée
                continue
            if not attendu:
                continue
            differe = z["type"] == "notes_orateur" or (z["type"] in ("titre", "texte") and r["role"] == "note_bas_de_page")
            if differe:                      # posé après le paragraphe complet ou en fin de diapositive : présence seule
                if chercher(note_mots, attendu) < 0:
                    c["texte_manquant"].append({"zone": zid, "mots_absents": [m for m in attendu if m not in set(note_mots)][:8]})
                continue
            pos = chercher(note_mots, attendu, curseur)
            if pos >= 0:
                curseur = pos + len(attendu)
            elif chercher(note_mots, attendu) >= 0:
                c["texte_desordre"].append(zid)
            else:
                # absent tel quel : on cherche les mots qui manquent (au plus 8 affichés)
                manque = [m for m in attendu if m not in set(note_mots[max(0, curseur - 50):curseur + len(attendu) * 3 + 50])]
                c["texte_manquant"].append({"zone": zid, "mots_absents": manque[:8]})

    # 4. chiffres des tableaux lus sur image + totaux
    images_dir = os.path.join(racine, rapport["dossier_images"])
    ajouts = {}
    for f in rapport.get("figures", []):
        r = s["agent_images"].get(f["zone"])
        md_tab = (r or {}).get("tableau_md")
        if f["natif"]:                       # tableau lu dans le PowerPoint : valeurs exactes, seuls les totaux sont vérifiés
            z = next((z for u in inv["unites"] for z in u["zones"] if z["id"] == f["zone"]), {})
            md_tab = z.get("tableau_md_natif")
        if not md_tab:
            continue
        ecarts, confirmes = verifier_totaux(md_tab)
        for e in ecarts:
            c["incoherences_source"].append({"zone": f["zone"], **e})
        if f["natif"]:
            continue
        if not os.path.exists(os.path.join(images_dir, f["fichier"])):
            continue                         # signalé plus bas (images)
        img = Image.open(os.path.join(images_dir, f["fichier"]))
        lus, boites = ocr_mots(img)
        doutes = []
        for v in dict.fromkeys(nombres(md_tab)):
            if len(re.sub(r"\D", "", v)) < 3 or v in lus or v.lstrip("-") in lus or ("-" + v) in lus:
                continue                     # moins de 3 chiffres : l'OCR n'est pas fiable, pas de seconde lecture
            if v.lstrip("-") in confirmes or arbitrer(img, v, boites):   # somme juste, ou lisible au zoom
                continue
            proches = [o for o in lus if len(o) >= 2 and SequenceMatcher(None, v, o).ratio() >= 0.8]
            imprime = next((m.group(0).strip(" ()$") for m in NOMBRE.finditer(md_tab) if normaliser_nombre(m.group(0)) == v), v)
            lisible = lambda o: f"{int(o):,}" if o.lstrip("-").isdigit() and len(o) > 3 else o
            doutes.append({"valeur": imprime, "ocr": [lisible(o) for o in proches[:2]]})
        if doutes:
            c["chiffres_a_verifier"].append({"zone": f["zone"], "fichier": f["fichier"], "valeurs": doutes})
            ajouts[f["fichier"]] = doutes

    # les doutes de l'OCR ne vont pas directement dans la note : l'Agent Vérification relit d'abord l'image
    if ajouts:
        preparer_verification(travail, charte, images_dir, ajouts)

    # 5. images
    refs = re.findall(r"!\[\[([^\]|]+)\]\]", md)
    for nom, k in Counter(refs).items():
        p = os.path.join(images_dir, nom)
        if k > 1:
            c["images"].append(f"{nom} : insérée {k} fois")
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            c["images"].append(f"{nom} : fichier absent ou vide")
    for nom in os.listdir(images_dir):
        if nom not in refs:
            c["images"].append(f"{nom} : fichier non référencé dans la note")
    for f in rapport.get("formules", []):           # formule refusée : sa capture remplace le texte, présente une fois
        if f.get("capture") and (not os.path.exists(os.path.join(images_dir, f["capture"])) or refs.count(f["capture"]) != 1):
            c["images"].append(f"{f['capture']} : capture de formule de la zone {f['zone']} absente du dossier d'images "
                               f"ou insérée {refs.count(f['capture'])} fois (attendu : 1)")

    # 6. forme
    if not md.startswith("---\n") or "\n---\n" not in md[4:]:
        c["forme"].append("YAML absent")
    else:
        try:
            yaml.safe_load(md[4:md.index("\n---\n", 4)])
        except yaml.YAMLError as e:
            c["forme"].append(f"YAML invalide : {e}")
    for t in set(re.findall(r"^> \[!([\w-]+)\]", md, re.M)) - CALLOUTS_PERMIS:
        c["forme"].append(f"callout non déclaré : {t}")
    plan = rapport.get("plan_document") or []
    if plan:
        h1 = [l[2:].strip() for l in md.split("\n") if l.startswith("# ")]
        attendus = [" ".join(p.split()) for p in plan]
        if [h for h in h1 if h in attendus] != [p for p in attendus if p in h1]:
            c["forme"].append("parties du plan dans le désordre")
        absents = [p for p in attendus if p not in h1]
        if absents:
            c["forme"].append(f"parties du plan sans début trouvé : {absents}")

    # 7. défauts connus : alerte (registre dans charte.yaml › defauts_connus)
    detecter_defauts(travail, inv, s, md, rejets, rapport, c)
    registre = charte.get("defauts_connus") or {}
    for hit in c["defauts_connus"]:
        hit["statut"] = (registre.get(hit["defaut"]) or {}).get("statut", "inconnu du registre")

    c["ok"] = not any(v for k, v in c.items() if k not in ("incoherences_source",))
    json.dump(c, open(os.path.join(liv, "controle.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rapport["controle"] = {k: (v if isinstance(v, bool) else len(v)) for k, v in c.items()}
    json.dump(rapport, open(os.path.join(liv, "rapport.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if ajouts:
        rapport["controle"]["verification_a_lancer"] = os.path.join(travail, "lots", "agent_verification_01")
    print(json.dumps(rapport["controle"], ensure_ascii=False))


# ───────────────────────── Agent Vérification ─────────────────────────
def preparer_verification(travail, charte, images_dir, ajouts):
    import shutil
    d = os.path.join(travail, "lots", "agent_verification_01")
    os.makedirs(os.path.join(d, "img"), exist_ok=True)
    entrees = []
    for fichier, doutes in ajouts.items():
        shutil.copy(os.path.join(images_dir, fichier), os.path.join(d, "img", fichier))
        for x in doutes:
            entrees.append({"fichier": fichier, "image": f"img/{fichier}", "valeur": x["valeur"], "lecture_ocr": x["ocr"]})
    regles = open(os.path.join(ICI, "..", charte["agents"]["agent_verification"]["instructions"]), encoding="utf-8").read()
    schema = json.dumps(charte["agents"]["agent_verification"]["schema"], ensure_ascii=False, indent=1)
    lignes = [regles, "", "## Entrée de ce lot", ""] + ["- " + json.dumps(e, ensure_ascii=False) for e in entrees]
    lignes += ["", "Les chemins d'images sont relatifs à ce dossier : " + os.path.abspath(d),
               "", "## Schéma de sortie (JSON Schema)", "", "```json", schema, "```", "",
               f"Écris ta réponse, et rien d'autre, dans : {os.path.abspath(os.path.join(d, 'sortie.json'))}"]
    open(os.path.join(d, "consigne.md"), "w", encoding="utf-8").write("\n".join(lignes))
    json.dump({"agent": "agent_verification", "valeurs": [[e["fichier"], e["valeur"]] for e in entrees]},
              open(os.path.join(d, "lot.json"), "w"), ensure_ascii=False)


def appliquer_verification(travail):
    """Pose ⚠ uniquement sur les valeurs que l'Agent Vérification n'a pas confirmées. Sans sortie : ⚠ sur toutes."""
    liv = os.path.join(travail, "livraison")
    c = json.load(open(os.path.join(liv, "controle.json"), encoding="utf-8"))
    rapport = json.load(open(os.path.join(liv, "rapport.json"), encoding="utf-8"))
    racine = os.path.join(liv, rapport["dossier"])
    chemin_note = os.path.join(racine, rapport["note"])
    md = open(chemin_note, encoding="utf-8").read()
    sortie = os.path.join(travail, "lots", "agent_verification_01", "sortie.json")
    lu = {}
    if os.path.exists(sortie):
        for v in json.load(open(sortie, encoding="utf-8"))["valeurs"]:
            lu[(v["fichier"], v["valeur"])] = v
    restants, confirmes = [], 0
    for f in c["chiffres_a_verifier"]:
        if any(isinstance(x, str) for x in f["valeurs"]):
            restants.append(f)                                 # ⚠ déjà posé par un passage précédent : on n'y retouche pas
            continue
        doutes = []
        for x in f["valeurs"]:
            v = lu.get((f["fichier"], x["valeur"]))
            if v and v["conforme"]:
                confirmes += 1
                continue
            lecture = v["lu"] if v and v.get("lu") else None
            doutes.append(x["valeur"] + (f" (lu sur l'image : {lecture})" if lecture else
                                         f" (relu : {', '.join(x['ocr'])})" if x["ocr"] else ""))
        if not doutes:
            continue
        restants.append({"zone": f["zone"], "fichier": f["fichier"], "valeurs": doutes})
        motif = re.compile(r"(!\[\[" + re.escape(f["fichier"]) + r"\]\][^\n]*\n(?:[^\n]+\n)*?\n> \[!abstract\]-[^\n]*\n(?:>[^\n]*\n?)*)")
        md, n = motif.subn(lambda m: m.group(1).rstrip("\n") + f"\n>\n> ⚠ À vérifier sur l'image : {'; '.join(doutes)}\n", md, count=1)
        if not n:
            c["forme"].append(f"⚠ non posé pour {f['fichier']}")
    c["chiffres_a_verifier"] = restants
    c["chiffres_confirmes_par_agent"] = confirmes
    if restants:
        open(chemin_note, "w", encoding="utf-8").write(md)
        chemin_zip = os.path.join(liv, os.path.splitext(rapport["note"])[0] + ".zip")
        with zipfile.ZipFile(chemin_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for base, _, fichiers in os.walk(racine):
                for fi in fichiers:
                    p = os.path.join(base, fi)
                    zf.write(p, os.path.relpath(p, racine))   # note et dossier d'images à la racine du ZIP
    c["ok"] = not any(v for k, v in c.items() if k not in ("incoherences_source", "chiffres_confirmes_par_agent", "ok"))
    json.dump(c, open(os.path.join(liv, "controle.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rapport["controle"] = {k: (v if isinstance(v, (bool, int)) else len(v)) for k, v in c.items()}
    json.dump(rapport, open(os.path.join(liv, "rapport.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rapport["controle"], ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if "--appliquer" in sys.argv:
        appliquer_verification(sys.argv[1])
    else:
        main(*[a for a in sys.argv[1:3] if a != "--appliquer"])
