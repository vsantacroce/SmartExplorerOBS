#!/usr/bin/env python3
"""inventaire_pdf.py — Étape 2 du pipeline, branche PDF (aucun LLM).

Produit, pour un PDF :
  <out>/unites/<id>.png   rendu redressé de chaque unité (page, ou demi-page d'un scan double)
  <out>/inventaire.json   unités, zones typées avec coordonnées, carte d'ordre, OCR caché, annotations
  <out>/rejets.json       tout ce qui est retiré (unités vides, éléments répétés), avec la raison

Coordonnées des zones : pixels de l'image de l'unité redressée (dpi indiqué dans le JSON).
Usage : python3 inventaire_pdf.py document.pdf dossier_sortie [charte.yaml]
"""
import json
import math
import os
import re
import sys
from collections import Counter
from difflib import SequenceMatcher

import cv2
import imagehash
import numpy as np
import pymupdf
import pytesseract
import yaml
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
ENUM_LIGNE = re.compile(r"^\s*(\d{1,2}[.)]|[a-zA-Z][.)]|\(\w{1,3}\)|[•▪◦●○■□·–\uf0b7\uf0a7])\s")   # début d'item de liste
LEGENDE = re.compile(r"^\W*(exhibit|figure|fig\.|table|tableau|annexe|graphique)(?![a-z])", re.I)   # « Exhibit1 » (OCR) compris


# ───────────────────────── utilitaires ─────────────────────────
def charger_charte(chemin=None):
    chemin = chemin or os.path.join(ICI, "..", "charte.yaml")
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f)


def rendu(page, dpi, clip=None):
    pix = page.get_pixmap(dpi=dpi, clip=clip)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def normaliser(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


# ───────────────────────── détection page scannée ─────────────────────────
def est_scannee(page, regle, diaporama=False):
    surface = abs(page.rect)
    couverture = max([abs(pymupdf.Rect(i["bbox"]) & page.rect) / surface for i in page.get_image_info()] or [0])
    trace = page.get_texttrace()
    n_tout = sum(len(t["chars"]) for t in trace)
    part_invisible = sum(len(t["chars"]) for t in trace if t["type"] == 3) / n_tout if n_tout else 0
    # défaut D7 : scan d'archive (JSTOR…) — image ~70 % de la page + bandeau de téléchargement en texte visible ;
    # le texte de la page est presque entièrement l'OCR caché sous l'image
    maj = regle.get("ocr_majoritaire") or {}
    if maj and couverture >= maj["couverture_image_min"] and part_invisible >= maj["part_texte_invisible_min"]:
        return True, couverture, True
    if couverture < regle["couverture_image_min"]:
        return False, couverture, False
    modes = {t["type"] for t in trace}
    invisible = 3 in modes and modes <= {3}
    peu_de_texte = len(page.get_text().strip()) <= regle["ou"][1]["caracteres_max"]
    # défaut D17 : diapositive à photo plein cadre (intercalaire, page de titre) avec son texte natif visible
    # par-dessus : ce n'est pas un scan ; seule une diapositive sans aucun texte visible est lue à l'image
    if diaporama and peu_de_texte and not invisible and any(t["type"] != 3 and t["chars"] for t in trace):
        return False, couverture, False
    return (invisible or peu_de_texte), couverture, invisible


# ───────────────────────── double page, vide, orientation ─────────────────────────
def trouver_reliure(img):
    """Colonne de la reliure : bande la plus sombre entre 40 % et 60 % de la largeur."""
    gris = np.asarray(img.convert("L"), dtype=np.float32)
    w = gris.shape[1]
    profil = np.convolve(gris.mean(axis=0), np.ones(9) / 9, mode="same")
    a, b = int(w * 0.40), int(w * 0.60)
    return a + int(np.argmin(profil[a:b]))


def est_vide(img):
    """Vide = quasi aucun pixel différent de la couleur dominante (couverture unie, verso blanc)."""
    arr = np.asarray(img.convert("RGB"), dtype=np.int16)
    h, w, _ = arr.shape
    coeur = arr[int(h * .15):int(h * .85), int(w * .15):int(w * .85)]   # ignore bords de scan et ombre de reliure
    mediane = np.median(coeur.reshape(-1, 3), axis=0)
    ecart = np.abs(coeur - mediane).sum(axis=2)
    return float((ecart > 120).mean()) < 0.01


def lisibilite(img):
    """Nombre de mots d'au moins 3 lettres lus avec confiance ≥ 60 sur une version réduite de l'image."""
    petite = img.copy()
    petite.thumbnail((1000, 1000))
    try:
        d = pytesseract.image_to_data(petite, output_type=pytesseract.Output.DICT, config="--psm 6")
    except pytesseract.TesseractError:
        return 0
    return sum(1 for m, c in zip(d["text"], d["conf"])
               if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", m)) >= 3 and float(c) >= 60)


def orientation(img):
    """Angle (0/90/180/270) dont il faut tourner l'image pour la remettre droite.
    Défaut D28 : l'OSD de Tesseract annonce souvent une rotation de 180° sur un scan dense alors que
    la page est droite ; la rotation proposée n'est retenue que si elle rend vraiment le texte plus lisible."""
    try:
        osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT, config="--psm 0")
        angle = int(osd.get("rotate", 0)) % 360 if float(osd.get("orientation_conf", 0)) >= 1.5 else 0
    except pytesseract.TesseractError:
        return 0
    if not angle:
        return 0
    droit = lisibilite(img)
    tourne = lisibilite(img.rotate(-angle, expand=True))
    return angle if tourne > max(5, 1.2 * droit) else 0


# ───────────────────────── zones d'une unité scannée ─────────────────────────
def zones_ocr(img, psm=1):
    """Blocs de texte de Tesseract (mise en page) sur l'image redressée. psm 4 = une seule colonne (relecture d'une colonne séparée)."""
    d = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT, config=f"--psm {psm}")
    blocs = {}
    for i, mot in enumerate(d["text"]):
        if not mot.strip() or float(d["conf"][i]) < 0:
            continue
        k = (d["block_num"][i], d["par_num"][i])         # paragraphe : sépare légende, tableau, notes
        x, y, w, h = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
        b = blocs.setdefault(k, {"mots": [], "x0": x, "y0": y, "x1": x + w, "y1": y + h, "hauteurs": [], "conf": []})
        b["mots"].append(mot)
        b["conf"].append(float(d["conf"][i]))
        b["hauteurs"].append(h)
        b["x0"], b["y0"] = min(b["x0"], x), min(b["y0"], y)
        b["x1"], b["y1"] = max(b["x1"], x + w), max(b["y1"], y + h)
    zones = []
    for b in blocs.values():
        zones.append({
            "bbox": [b["x0"], b["y0"], b["x1"], b["y1"]],
            "texte_ocr": " ".join(b["mots"]),
            "hauteur_ligne": float(np.median(b["hauteurs"])),
            "conf": float(np.mean(b["conf"])),          # confiance OCR moyenne : imprimé net vs écriture
        })
    return zones


def fusionner_zones_ocr(img, zones):
    """Défaut D29 : sur un scan dégradé, l'analyse de mise en page de Tesseract rend des « paragraphes »
    qui se chevauchent et coupent les lignes en plein milieu — le même passage arrive alors deux fois,
    en morceaux. Deux blocs dont l'intersection couvre la moitié du plus petit sont le même morceau de
    page : on les réunit et on relit le bloc entier (psm 6, un pavé de texte)."""
    cadres = [{"bbox": list(z["bbox"]), "zones": [z], "interligne": z.get("hauteur_ligne") or 18.0} for z in zones]
    change = True
    while change:
        change = False
        for i in range(len(cadres)):
            for j in range(len(cadres) - 1, i, -1):
                a, b = cadres[i]["bbox"], cadres[j]["bbox"]
                inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
                petit = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
                # même pavé : ou bien les deux boîtes se recouvrent, ou bien elles sont deux morceaux
                # des mêmes lignes posés côte à côte (recouvrement vertical, écart < 2 interlignes —
                # la gouttière d'une vraie mise en page à deux colonnes est bien plus large)
                haut = min(a[3], b[3]) - max(a[1], b[1])
                ecart = max(a[0] - b[2], b[0] - a[2])
                interligne = max(8.0, cadres[i]["interligne"], cadres[j]["interligne"])
                morceaux = (haut >= 0.6 * min(a[3] - a[1], b[3] - b[1]) and 0 <= ecart <= 2 * interligne)
                if inter / petit >= 0.5 or morceaux:
                    cadres[i]["bbox"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    cadres[i]["zones"] += cadres[j]["zones"]
                    cadres[i]["interligne"] = max(cadres[i]["interligne"], cadres[j]["interligne"])
                    cadres.pop(j)
                    change = True
        if change:
            continue
    sortie = []
    for c in cadres:
        if len(c["zones"]) == 1:
            sortie.append(c["zones"][0])
            continue
        x0, y0, x1, y1 = [int(v) for v in c["bbox"]]
        try:
            texte = pytesseract.image_to_string(img.crop((x0, y0, x1, y1)), config="--psm 6")
        except pytesseract.TesseractError:
            texte = " ".join(z.get("texte_ocr") or "" for z in c["zones"])
        sortie.append({"bbox": [x0, y0, x1, y1],
                       "texte_ocr": " ".join(texte.split()),
                       "hauteur_ligne": float(np.median([z["hauteur_ligne"] for z in c["zones"]])),
                       "conf": float(np.mean([z["conf"] for z in c["zones"]]))})
    return sorted(sortie, key=lambda z: (z["bbox"][1], z["bbox"][0]))


def separer_colonnes(img, zones):
    """Défaut D21 : sous une figure pleine largeur, Tesseract (psm 1) prend parfois deux colonnes de texte pour un
    seul bloc — lignes gauche+droite collées, « paragraphes » qui se chevauchent. On repère une gouttière blanche
    au milieu d'un pavé de prose large (≥ 5 lignes) et on relit chaque colonne séparément (psm 4).
    Garde-fous : pas de pavé court (titre, 2 lignes alignées par hasard), pas de bloc sans phrase (organigramme),
    et retour arrière si une des deux colonnes relues est presque vide."""
    W, H = img.size
    gris = np.asarray(img.convert("L"))
    larges = sorted([z for z in zones if z["bbox"][2] - z["bbox"][0] > 0.55 * W and est_prose(z.get("texte_ocr"))],
                    key=lambda z: z["bbox"][1])
    regions = []
    for z in larges:
        x0, y0, x1, y1 = z["bbox"]
        if regions and y0 <= regions[-1][3] + 5:
            r = regions[-1]
            regions[-1] = [min(r[0], x0), min(r[1], y0), max(r[2], x1), max(r[3], y1)]
        else:
            regions.append([x0, y0, x1, y1])
    for r in regions:
        # la région s'étend aux lignes voisines du même pavé (ligne isolée juste au-dessus ou au-dessous)
        change = True
        while change:
            change = False
            for z in zones:
                if "texte_ocr" not in z:
                    continue
                zx0, zy0, zx1, zy1 = z["bbox"]
                hl = z.get("hauteur_ligne") or 20
                recouvre = min(zx1, r[2]) - max(zx0, r[0])     # la ligne peut déborder un peu (bruit de reliure à gauche)
                if recouvre >= 0.8 * (zx1 - zx0) and (zy0 < r[1] or zy1 > r[3]) \
                        and zy0 <= r[3] + 1.5 * hl and zy1 >= r[1] - 1.5 * hl and zx1 - zx0 > 0.25 * W:
                    r[1], r[3] = min(r[1], zy0), max(r[3], zy1)
                    change = True
    fusion = []                                                # régions qui se recouvrent après extension : une seule
    for r in sorted(regions, key=lambda r: r[1]):
        if fusion and r[1] <= fusion[-1][3]:
            f = fusion[-1]
            fusion[-1] = [min(f[0], r[0]), min(f[1], r[1]), max(f[2], r[2]), max(f[3], r[3])]
        else:
            fusion.append(list(r))
    out = list(zones)
    for r in fusion:
        x0, y0, x1, y1 = [int(v) for v in r]
        membres = [z for z in out if "texte_ocr" in z
                   and y0 - 5 <= (z["bbox"][1] + z["bbox"][3]) / 2 <= y1 + 5 and x0 - 5 <= (z["bbox"][0] + z["bbox"][2]) / 2 <= x1 + 5]
        if len(membres) < 2:
            continue
        hl = float(np.median([z.get("hauteur_ligne") or 20 for z in membres]))
        if y1 - y0 < 5 * hl or x1 - x0 < 0.55 * W:
            continue                                           # pavé trop court : titre, deux lignes alignées par hasard
        bande = gris[y0:y1, x0:x1]
        blanc = (bande > 230).mean(axis=0) >= 0.97             # colonnes de pixels blanches sur toute la hauteur
        w = x1 - x0
        meilleur = None
        debut = None
        for x in range(w + 1):
            if x < w and blanc[x]:
                debut = x if debut is None else debut
            elif debut is not None:
                if 12 <= x - debut <= 0.15 * w and 0.3 * w <= (debut + x) / 2 <= 0.7 * w \
                        and (meilleur is None or x - debut > meilleur[1] - meilleur[0]):
                    meilleur = (debut, x)
                debut = None
        if meilleur is None:
            continue
        gx = x0 + (meilleur[0] + meilleur[1]) // 2
        moities = []
        for col, (a, b) in enumerate(((x0, gx), (gx, x1))):
            nouv = []
            for z in zones_ocr(img.crop((a, y0, b, y1)), psm=4):
                z["bbox"] = [z["bbox"][0] + a, z["bbox"][1] + y0, z["bbox"][2] + a, z["bbox"][3] + y0]
                z["colonne_separee"] = True
                z["colonne"] = col                             # carte d'ordre : colonne connue, jamais « à cheval »
                nouv.append(z)
            garde = []
            for z in nouv:                                     # Tesseract rend parfois une ligne à part, à l'intérieur de son bloc :
                bz = z["bbox"]                                 # la capture du bloc la contient déjà, la zone à part doublerait le texte
                aire = max(1, (bz[2] - bz[0]) * (bz[3] - bz[1]))
                conteneur = next((o for o in nouv if o is not z
                                  and (min(bz[2], o["bbox"][2]) - max(bz[0], o["bbox"][0])) * (min(bz[3], o["bbox"][3]) - max(bz[1], o["bbox"][1])) >= 0.8 * aire
                                  and (o["bbox"][2] - o["bbox"][0]) * (o["bbox"][3] - o["bbox"][1]) > aire), None)
                if conteneur is None:
                    garde.append(z)
                elif normaliser(z["texte_ocr"])[:30] not in normaliser(conteneur["texte_ocr"]):
                    conteneur["texte_ocr"] += " " + z["texte_ocr"]   # le bloc garde les mots de la ligne pour le contrôle
            moities.append(garde)
        if any(sum(len(z["texte_ocr"]) for z in m) < 80 or sum((z["bbox"][3] - z["bbox"][1]) for z in m) < 3 * hl for m in moities):
            continue                                           # une « colonne » presque vide : ce n'était pas deux colonnes
        for m in membres:
            out.remove(m)
        for m in moities:
            out.extend(m)
    return out


def est_prose(t, long_seulement=False):
    """Bloc de prose : peu de chiffres et une vraie phrase — au moins 15 mots avec une fin de phrase, ou une
    phrase d'au moins 6 mots qui se termine (« Planners project … as follows: »). Pas des libellés de tableau."""
    mots = (t or "").split()
    if len(mots) < 6:
        return False
    chiffres = sum(bool(re.search(r"[\d$%]", m)) for m in mots) / len(mots)
    if chiffres >= 0.2:
        return False
    if len(mots) >= 15:
        return bool(re.search(r"[a-zà-ÿ]{3,}[.!?](\s|$)", t) or re.search(r"[a-zà-ÿ]{3,}:\W*$", t.strip()))
    if long_seulement:                                   # une cellule de tableau peut être une courte phrase
        return False
    return bool(re.search(r"[a-zà-ÿ]{3,}[.!?:]\W*$", t.strip()))


def filets_horizontaux(img, frac=0.25):
    """Filets horizontaux longs (≥ frac de la largeur) : [x0, x1, y]."""
    gris = np.asarray(img.convert("L"))
    _, b = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = b.shape
    b = cv2.dilate(b, np.ones((3, 1), np.uint8))                    # tolère l'inclinaison du scan
    horiz = cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, w // 12), 1)))
    horiz = cv2.dilate(horiz, np.ones((7, 31), np.uint8))           # recolle un filet coupé en marches
    n, _, st, _ = cv2.connectedComponentsWithStats(horiz)
    return sorted([[int(x), int(x + bw), int(y + bh / 2)] for x, y, bw, bh, _ in st[1:]
                   if bw >= frac * w and bh <= 40], key=lambda r: r[2])


def filets_verticaux(img, long_min=40):
    """Filets verticaux (séparateurs de colonnes d'un tableau) : [x, y0, y1]."""
    gris = np.asarray(img.convert("L"))
    _, b = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    b = cv2.dilate(b, np.ones((1, 3), np.uint8))                    # tolère l'inclinaison du scan
    vert = cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, long_min)))
    vert = cv2.dilate(vert, np.ones((15, 3), np.uint8))             # recolle un filet coupé
    n, _, st, _ = cv2.connectedComponentsWithStats(vert)
    return [[int(x + bw / 2), int(y), int(y + bh)] for x, y, bw, bh, _ in st[1:] if bw <= 25 and bh >= long_min]


def tables_par_filets(img, zones_texte):
    """Défaut D1 : une suite de filets horizontaux alignés (recouvrement ≥ 60 %, écart ≤ 40 % de la page)
    délimite un tableau même sans filet vertical. Une chaîne s'arrête sur un bloc de prose (défaut D2) :
    deux tableaux séparés par un paragraphe restent deux captures, et le paragraphe reste du texte."""
    h, w = img.height, img.width
    filets = [f for f in filets_horizontaux(img) if 0.04 * h < f[2] < 0.96 * h]
    prose = [z for z in zones_texte if est_prose(z.get("texte_ocr"), long_seulement=True)]
    verticaux = filets_verticaux(img)
    chaines, courante = [], []
    for f in filets:
        if courante:
            p = courante[-1]
            recouvre = min(p[1], f[1]) - max(p[0], f[0]) >= 0.6 * min(p[1] - p[0], f[1] - f[0])
            # défaut D1 bis (2026-10-19, Picker ch. 7, Tables 7.8 et 7.10) : une case de tableau peut contenir
            # de la prose ; si un filet vertical (séparateur de colonnes) relie les deux filets horizontaux,
            # la prose est dans une case et ne coupe pas la chaîne
            case = any(max(p[0], f[0]) + 20 < v[0] < min(p[1], f[1]) - 20 and v[1] <= p[2] + 15 and v[2] >= f[2] - 15
                       for v in verticaux)
            coupe = not case and any(p[2] - 5 <= (z["bbox"][1] + z["bbox"][3]) / 2 <= f[2] + 5 and
                        min(z["bbox"][2], f[1]) - max(z["bbox"][0], f[0]) > 0.3 * (z["bbox"][2] - z["bbox"][0]) for z in prose)
            if not recouvre or f[2] - p[2] > 0.8 * h or coupe:
                chaines.append(courante)
                courante = []
        courante.append(f)
    if courante:
        chaines.append(courante)
    boites = []
    for c in chaines:
        if len(c) < 2 or c[-1][2] - c[0][2] < 30:
            continue                                     # un filet seul (en-tête, notes) n'est pas un tableau
        x0, x1 = min(f[0] for f in c), max(f[1] for f in c)
        if len(c) == 2:                                  # deux filets seulement : un tableau a des chiffres ou des colonnes
            dedans = [z for z in zones_texte if c[0][2] <= (z["bbox"][1] + z["bbox"][3]) / 2 <= c[1][2]]
            chiffres = any(sum(bool(re.search(r"\d", m)) for m in (z.get("texte_ocr") or "").split()) >= 2 for z in dedans)
            colonnes_ = any(a is not b and min(a["bbox"][3], b["bbox"][3]) > max(a["bbox"][1], b["bbox"][1])
                            and (a["bbox"][2] < b["bbox"][0] or b["bbox"][2] < a["bbox"][0]) for a in dedans for b in dedans)
            if not (chiffres or colonnes_):
                continue                                 # bandeau de titre entre deux filets : pas un tableau
        y0, y1 = c[0][2] - 6, c[-1][2] + 6
        # lignes du tableau juste au-dessus du 1er filet (en-têtes de colonnes) ou sous le dernier : absorbées si non-prose
        for z in zones_texte:
            zx0, zy0, zx1, zy1 = z["bbox"]
            if min(zx1, x1) - max(zx0, x0) <= 0.5 * (zx1 - zx0) or est_prose(z.get("texte_ocr")) or LEGENDE.match(z.get("texte_ocr") or ""):
                continue
            fin_de_paragraphe = any(est_prose(p.get("texte_ocr")) and 0 <= zy0 - p["bbox"][3] <= 40 and abs(zx0 - p["bbox"][0]) <= 80
                                    for p in zones_texte)   # « follows: » = dernière ligne du paragraphe au-dessus
            if y0 - 60 <= zy1 <= y0 + 10 and zy0 >= y0 - 120 and len((z.get("texte_ocr") or "").split()) <= 12 and not fin_de_paragraphe:
                y0 = min(y0, zy0 - 6)
            if y1 - 10 <= zy0 <= y1 + 25 and zy1 <= y1 + 90 and len((z.get("texte_ocr") or "").split()) <= 12:
                y1 = max(y1, zy1 + 6)
        boites.append([int(x0), int(max(0, y0)), int(x1), int(min(h, y1))])
    return boites


def figures_graphiques(img, zones_texte, colonnes):
    """Schéma ou figure d'un scan (cadres, flèches, formes) : l'encre qui reste quand on retire les mots
    reconnus forme des groupes ; un groupe assez grand, dans la colonne de texte, avec des libellés, est une figure."""
    gris = np.asarray(img.convert("L"))
    _, b = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = b.shape
    d = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT, config="--psm 11")
    for i, m in enumerate(d["text"]):
        if m.strip() and float(d["conf"][i]) >= 50:
            x, y, bw, bh = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
            b[max(0, y - 3):y + bh + 3, max(0, x - 3):x + bw + 3] = 0
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))   # poussière du scan
    groupes = cv2.dilate(b, np.ones((45, 45), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(groupes)
    boites = []
    for x, y, bw, bh, _ in st[1:]:
        if bw * bh < 0.03 * w * h or bh < 0.08 * h or bw < 0.15 * w:
            continue
        if x < 0.04 * w or x + bw > 0.96 * w or y < 0.03 * h or y + bh > 0.97 * h:
            continue                                      # bord de scan, ombre de reliure
        if colonnes:
            g_, d_ = min(c[0] for c in colonnes) - 20, max(c[1] for c in colonnes) + 20
            if min(x + bw, d_) - max(x, g_) < 0.9 * bw:
                continue                                  # hors du bloc de texte : marge annotée, pas une figure
        encre = (b[y:y + bh, x:x + bw] > 0).mean()
        if encre < 0.01:
            continue
        libelles = [z for z in zones_texte if z["bbox"][0] >= x - 10 and z["bbox"][2] <= x + bw + 10
                    and z["bbox"][1] >= y - 10 and z["bbox"][3] <= y + bh + 10 and not est_prose(z.get("texte_ocr"))]
        if len(libelles) < 2 or float(np.median([len((z.get("texte_ocr") or "").split()) for z in libelles])) > 4:
            continue                                      # libellés courts (schéma) ; un titre orné n'est pas une figure
        boites.append([int(x), int(y), int(x + bw), int(y + bh)])
    return boites


def sortir_legende(boite, img, sorties):
    """Défaut D16 : la légende imprimée (« Figure 1. … ») collée sous ou sur un schéma entre dans la capture
    et n'est plus du texte. Une ligne qui commence par Figure/Table/Exhibit N dans le quart haut ou bas
    de la capture (ou juste à côté) en est sortie, avec ses lignes de suite, et redevient une zone de texte."""
    bx0, by0, bx1, by1 = [int(v) for v in boite]
    # la ligne de légende peut être juste hors de la capture, et « Figure 2. » déborder à gauche
    x0, y0, x1, y1 = max(0, bx0 - 250), max(0, by0 - 60), min(img.width, bx1 + 250), min(img.height, by1 + 60)
    d = pytesseract.image_to_data(img.crop((x0, y0, x1, y1)), output_type=pytesseract.Output.DICT, config="--psm 6")
    lignes = {}
    for i, m in enumerate(d["text"]):
        if m.strip() and float(d["conf"][i]) >= 0:
            k = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
            lignes.setdefault(k, []).append((d["left"][i], d["top"][i], d["left"][i] + d["width"][i], d["top"][i] + d["height"][i], m))
    segments = []                                        # une ligne OCR coupée aux grands blancs : colonnes voisines séparées
    for mots in lignes.values():
        mots.sort()
        courant = [mots[0]]
        for w in mots[1:]:
            if w[0] - courant[-1][2] > 45:
                segments.append(courant)
                courant = []
            courant.append(w)
        segments.append(courant)
    seg = lambda c: {"x0": min(w[0] for w in c), "y0": min(w[1] for w in c), "x1": max(w[2] for w in c),
                     "y1": max(w[3] for w in c), "t": " ".join(w[4] for w in c), "n": len(c)}
    segments = sorted((seg(c) for c in segments), key=lambda l: (l["y0"], l["x0"]))
    h = y1 - y0
    for l in segments:
        if l["n"] < 2 or not re.match(r"^\W*(exhibit|figure|fig\.|table|tableau|annexe)\s*\d+\s*[.:—-]", l["t"], re.I):
            continue
        haut_l = l["y1"] - l["y0"]
        bas, gx, dx, textes = l["y1"], l["x0"], l["x1"], [l["t"]]
        for m in segments:                               # lignes de suite, dans l'emprise horizontale de la légende
            if m is l or m["y0"] <= l["y0"] or m["y0"] - bas > 0.8 * haut_l:
                continue
            if min(m["x1"], max(dx, bx1)) - max(m["x0"], min(gx, bx0)) <= 0.5 * (m["x1"] - m["x0"]):
                continue
            textes.append(m["t"])
            bas, gx, dx = m["y1"], min(gx, m["x0"]), max(dx, m["x1"])
        zone = {"bbox": [x0 + gx - 4, y0 + l["y0"] - 4, x0 + dx + 4, y0 + bas + 4], "texte_ocr": " ".join(textes),
                "hauteur_ligne": float(haut_l)}
        haut, fin = y0 + l["y0"], y0 + bas              # position absolue de la légende
        if l["y0"] >= 0.75 * h:                          # légende sous la figure
            sorties.append(zone)
            return boite if haut >= by1 - 5 else [bx0, by0, bx1, max(by0 + 10, haut - 8)]
        if bas <= 0.25 * h:                              # légende au-dessus
            sorties.append(zone)
            return boite if fin <= by0 + 5 else [bx0, min(by1 - 10, fin + 8), bx1, by1]
    return boite


def traverse_le_centre(img):
    """Une ligne de texte franchit-elle le milieu de l'image ? Oui : une seule page (pas deux pages côte à côte)."""
    d = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT, config="--psm 1")
    w = img.width
    lignes = {}
    for i, m in enumerate(d["text"]):
        if m.strip() and float(d["conf"][i]) >= 60:
            k = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
            x0, x1 = d["left"][i], d["left"][i] + d["width"][i]
            l = lignes.setdefault(k, [x0, x1, 0])
            l[0], l[1], l[2] = min(l[0], x0), max(l[1], x1), l[2] + 1
    return sum(1 for x0, x1, n in lignes.values() if n >= 3 and x0 < 0.42 * w and x1 > 0.58 * w) >= 1


def candidats_figures(img, zones_texte):
    """Régions d'encre hors texte (traits de tableau, schémas, cadres). Coordonnées calculées, jamais devinées."""
    gris = np.asarray(img.convert("L"))
    _, bin_ = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = bin_.shape
    # lignes horizontales/verticales longues = filets de tableaux, cadres d'organigramme
    horiz = cv2.morphologyEx(bin_, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, w // 25), 1)))
    vert = cv2.morphologyEx(bin_, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(40, h // 25))))
    traits = cv2.dilate(cv2.bitwise_or(horiz, vert), np.ones((25, 25), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(traits)
    cands = []
    bord = 0.03
    for i in range(1, n):
        x, y, bw, bh, aire = stats[i]
        if bw * bh < 0.02 * w * h or bh < 0.04 * h:      # un simple filet de séparation n'est pas une figure
            continue
        if x < bord * w or y < bord * h or x + bw > (1 - bord) * w or y + bh > (1 - bord) * h:
            continue                                      # bord de feuille / cadre du scanner, pas une figure
        # absorbe les blocs de texte contenus ou chevauchants (contenu du tableau / de l'organigramme)
        x0, y0, x1, y1 = x, y, x + bw, y + bh
        for z in zones_texte:
            if LEGENDE.match(z.get("texte_ocr") or "") or est_prose(z.get("texte_ocr")):
                continue                                  # défaut D2 : une légende ou un paragraphe n'entre pas dans la capture
            zx0, zy0, zx1, zy1 = z["bbox"]
            if zx0 < x1 and zx1 > x0 and zy0 < y1 and zy1 > y0:
                x0, y0, x1, y1 = min(x0, zx0), min(y0, zy0), max(x1, zx1), max(y1, zy1)
        cands.append([int(x0), int(y0), int(x1), int(y1)])
    return fusionner_boites(cands)


def fusionner_boites(boites):
    """Défaut D25 : fusion transitive — deux boîtes qui se recouvrent n'en font qu'une, quel que soit
    leur ordre (l'ancienne version ne comparait qu'à la dernière boîte retenue et laissait des doublons)."""
    out = [list(b) for b in sorted(boites)]
    change = True
    while change:
        change = False
        for i in range(len(out)):
            for j in range(len(out) - 1, i, -1):
                a, b = out[i], out[j]
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    out[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    out.pop(j)
                    change = True
    return sorted(out)


def colonnes_de(corps, largeur):
    """Colonnes du corps de texte : [(gauche, droite)] — une ou deux selon la position des blocs larges."""
    cols = []
    for groupe in ([z for z in corps if (z["bbox"][0] + z["bbox"][2]) / 2 < largeur / 2 and z["bbox"][2] - z["bbox"][0] < 0.6 * largeur],
                   [z for z in corps if (z["bbox"][0] + z["bbox"][2]) / 2 >= largeur / 2 and z["bbox"][2] - z["bbox"][0] < 0.6 * largeur],
                   [z for z in corps if z["bbox"][2] - z["bbox"][0] >= 0.6 * largeur]):
        if groupe:
            cols.append((float(np.median([z["bbox"][0] for z in groupe])), float(np.median([z["bbox"][2] for z in groupe]))))
    return cols


def touche(r, barrieres):
    return any(r[0] < b[2] and r[2] > b[0] and r[1] < b[3] and r[3] > b[1] for b in barrieres)


def etendre_jusquau_blanc(boite, img, barrieres=(), blanc=25, pas=5, max_frac=0.15):
    """Agrandit la boîte côté par côté tant que de l'encre la touche : arrêt sur une bande blanche
    ou sur une barrière (élément retiré, légende)."""
    gris = np.asarray(img.convert("L"))
    encre = gris < 160
    h, w = encre.shape
    x0, y0, x1, y1 = boite
    for _ in range(int(max(w, h) * max_frac / pas)):
        bouge = False
        if x0 > blanc and encre[y0:y1, x0 - blanc:x0].mean() > 0.002 and not touche([x0 - pas, y0, x0, y1], barrieres):
            x0 -= pas; bouge = True
        if x1 < w - blanc and encre[y0:y1, x1:x1 + blanc].mean() > 0.002 and not touche([x1, y0, x1 + pas, y1], barrieres):
            x1 += pas; bouge = True
        if y0 > blanc and encre[y0 - blanc:y0, x0:x1].mean() > 0.002 and not touche([x0, y0 - pas, x1, y0], barrieres):
            y0 -= pas; bouge = True
        if y1 < h - blanc and encre[y1:y1 + blanc, x0:x1].mean() > 0.002 and not touche([x0, y1, x1, y1 + pas], barrieres):
            y1 += pas; bouge = True
        if not bouge:
            break
    return [max(0, x0), max(0, y0), min(w, x1), min(h, y1)]


def degager(boite, barrieres):
    """Retire du haut/bas de la capture une légende ou un élément retiré qui y serait entré."""
    x0, y0, x1, y1 = boite
    hauteur = y1 - y0
    for b in barrieres:
        if b[0] < x1 and b[2] > x0 and b[1] < y1 and b[3] > y0:
            if b[3] <= y0 + 0.2 * hauteur:
                y0 = max(y0, b[3] + 5)
            elif b[1] >= y1 - 0.2 * hauteur:
                y1 = min(y1, b[1] - 5)
    return [x0, y0, x1, y1]


def rogner(boite, img, ecart_min=80, pied_max=130):
    """Nettoie une capture de scan : retire au bord la bande sombre de reliure (colonnes presque noires),
    puis, en bas et en haut, ce qui est séparé du contenu par un grand blanc et reste mince
    (trait de pied de page, numéro de page, filigrane)."""
    x0, y0, x1, y1 = [int(v) for v in boite]
    encre = np.asarray(img.convert("L"))[y0:y1, x0:x1] < 160
    if encre.size == 0:
        return boite
    col = encre.mean(axis=0)
    g, d = 0, encre.shape[1]
    while g < d - 1 and col[g] > 0.5:
        g += 1
    while d > g + 1 and col[d - 1] > 0.5:
        d -= 1
    sans_verticales = encre[:, g:d][:, col[g:d] <= 0.3]   # filets verticaux et reliure ignorés pour le profil
    rang = sans_verticales.mean(axis=1) if sans_verticales.size else encre[:, g:d].mean(axis=1)
    h_, b_ = 0, len(rang)
    while h_ < b_ - 1 and rang[h_] > 0.5:               # bord noir du scan en haut / en bas
        h_ += 1
    while b_ > h_ + 1 and rang[b_ - 1] > 0.5:
        b_ -= 1
    if h_ > 0:
        h_ = min(len(rang), h_ + 40)                    # dégradé sombre au bord du scan
    if b_ < len(rang):
        b_ = max(0, b_ - 40)
    lignes = rang > 0.008                               # au-dessous : poussière et grain du scan
    lignes[:h_] = False
    lignes[b_:] = False
    for _ in range(3):                                   # bas : bloc mince isolé sous un grand blanc
        ys = np.where(lignes)[0]
        if len(ys) < 2:
            break
        trous = np.where(np.diff(ys) > ecart_min)[0]      # positions des grands blancs entre lignes d'encre
        if not len(trous):
            break
        k = trous[-1]
        if ys[-1] - ys[k + 1] <= pied_max:
            lignes[ys[k + 1]:] = False
        else:
            break
    ys = np.where(lignes)[0]
    if len(ys) == 0:
        return boite
    return [int(x0 + g), int(y0 + max(0, ys[0] - 8)), int(x0 + d), int(y0 + min(encre.shape[0], ys[-1] + 9))]


def dans(z, boite, marge=0.6):
    """La zone z est-elle majoritairement dans la boîte ?"""
    x0, y0, x1, y1 = z["bbox"]
    ix = max(0, min(x1, boite[2]) - max(x0, boite[0]))
    iy = max(0, min(y1, boite[3]) - max(y0, boite[1]))
    aire = max(1, (x1 - x0) * (y1 - y0))
    return ix * iy / aire >= marge


# ───────────────────────── zones d'une page native ─────────────────────────
def figures_vectorielles(page, echelle, res=4):
    """Schémas, graphiques et formes dessinés en vectoriel : on projette les tracés sur un masque,
    on les regroupe par proximité, et chaque groupe assez grand devient une figure.
    Exclus : le cadre de la diapositive, les filets pleine largeur (soulignement du titre), et
    (défaut D7 bis) un bandeau de fond coloré qui couvre surtout du texte de corps natif : un
    schéma ne contient que quelques libellés courts, jamais l'essentiel du texte de la page."""
    W, H = page.rect.width, page.rect.height
    car_page = [(pymupdf.Rect(b["bbox"]), sum(len(sp["text"]) for l in b["lines"] for sp in l["spans"]), len(b["lines"]))
                for b in page.get_text("dict")["blocks"] if b["type"] == 0]
    n_car_page = sum(n for _, n, _ in car_page) or 1
    masque = np.zeros((int(H / res) + 1, int(W / res) + 1), np.uint8)
    for dr in page.get_drawings():
        r = dr["rect"]
        if abs(r) > 0.85 * abs(page.rect):
            continue                                   # cadre de la page
        if r.height < 3 and r.width > 0.8 * W:
            continue                                   # filet sous le titre
        car_dedans = sum(n for bb, n, _ in car_page if abs(bb) > 0 and abs(bb & r) / abs(bb) > 0.5)
        dessus = [(n, nl) for bb, n, nl in car_page if abs(bb) > 0 and abs(bb & r) / abs(bb) > 0.5]
        prose_dedans = any(n >= 120 and nl >= 3 for n, nl in dessus) \
            or sum(1 for n, _ in dessus if n >= 40) >= 3   # un vrai paragraphe, ou les blocs d'une diapositive
        if prose_dedans and car_dedans >= 0.3 * n_car_page and car_dedans >= 150:
            continue                                   # bandeau de fond sur du texte de corps, pas un schéma
        x0, y0, x1, y1 = [int(v / res) for v in (r.x0, r.y0, r.x1, r.y1)]
        masque[max(0, y0):y1 + 1, max(0, x0):x1 + 1] = 255
    masque = cv2.dilate(masque, np.ones((5, 5), np.uint8))   # ~20 pt : relie les formes d'un même schéma
    n, _, stats, _ = cv2.connectedComponentsWithStats(masque)
    boites = []
    for i in range(1, n):
        x, y, w, h, _ = stats[i]
        if w * h * res * res < 0.03 * abs(page.rect) or h * res < 0.08 * H:
            continue                                   # puce, trait isolé, petit pictogramme
        boites.append([x * res * echelle, y * res * echelle, (x + w) * res * echelle, (y + h) * res * echelle])
    return boites



def est_tableau(f, tableaux):
    """Défaut D25 : la capture f recouvre (≥ 90 %) un tableau à filets détecté par PyMuPDF."""
    for t in tableaux:
        aire = max(1.0, (t[2] - t[0]) * (t[3] - t[1]))
        inter = max(0.0, min(f[2], t[2]) - max(f[0], t[0])) * max(0.0, min(f[3], t[3]) - max(f[1], t[1]))
        if inter / aire >= 0.9:
            return True
    return False


def zones_natives(page, echelle):
    d = page.get_text("dict")
    tailles = [s["size"] for b in d["blocks"] if b["type"] == 0 for l in b["lines"] for s in l["spans"] if s["text"].strip()]
    corps = float(np.median(tailles)) if tailles else 10.0
    zones, figures = [], []
    # défaut D24 : blocs de prose native de la page, pour ne pas prendre une image de fond pleine page
    # (mise en page de magazine, fond de couverture) pour une figure qui absorberait tout le texte
    prose_page = [(pymupdf.Rect(b["bbox"]), sum(len(sp["text"]) for l in b["lines"] for sp in l["spans"]), len(b["lines"]))
                  for b in d["blocks"] if b["type"] == 0]
    n_car_page = sum(n for _, n, _ in prose_page) or 1
    tableaux = [[v * echelle for v in t.bbox] for t in page.find_tables().tables]
    # défaut D25 bis : PyMuPDF rend parfois toute la page comme un « tableau » (cadre de diapositive,
    # grille de mise en page) ; une boîte qui couvre la page et contient le texte courant n'est pas un tableau
    aire_page = abs(page.rect) * echelle * echelle
    def fausse_table(t):
        if (t[2] - t[0]) * (t[3] - t[1]) < 0.8 * aire_page:
            return False
        r = pymupdf.Rect([v / echelle for v in t])
        dessus = [(n, nl) for bb, n, nl in prose_page if abs(bb) > 0 and abs(bb & r) / abs(bb) > 0.5]
        return any(n >= 120 and nl >= 3 for n, nl in dessus) or sum(1 for n, _ in dessus if n >= 40) >= 3
    tableaux = [t for t in tableaux if not fausse_table(t)]
    figures += [list(t) for t in tableaux]
    figures += figures_vectorielles(page, echelle)
    for b in d["blocks"]:
        bbox = [v * echelle for v in b["bbox"]]
        if b["type"] == 1:
            # défaut D18 : PyMuPDF rend parfois la boîte d'une image retournée (matrice miroir) à l'envers
            # (y1 < y0) : boîte remise à l'endroit, bornée à la page ; une image de moins de 4 pt est ignorée
            r = pymupdf.Rect(b["bbox"]).normalize() & page.rect
            if r.is_empty or r.width < 4 or r.height < 4:
                continue
            if abs(r) > 0.8 * abs(page.rect):                  # défaut D24 : image de fond pleine page
                car_dedans = sum(n for bb, n, _ in prose_page if abs(bb) > 0 and abs(bb & r) / abs(bb) > 0.5)
                dessus = [(n, nl) for bb, n, nl in prose_page if abs(bb) > 0 and abs(bb & r) / abs(bb) > 0.5]
                # défaut D24 ter : sur une diapositive, le texte est découpé en petits blocs (titre, puces) :
                # trois blocs écrits par-dessus valent un paragraphe pour reconnaître un fond de page
                vraie_prose = any(n >= 120 and nl >= 3 for n, nl in dessus) \
                    or sum(1 for n, _ in dessus if n >= 40) >= 3
                if vraie_prose and car_dedans >= 0.3 * n_car_page and car_dedans >= 150:
                    continue                                   # du texte de corps par-dessus : fond de page, pas une figure
            figures.append([v * echelle for v in r])
            continue
        # défaut D15 : un bloc PyMuPDF peut réunir plusieurs paragraphes (titre, intertitre en gras, items de liste) :
        # on le coupe en paragraphes — grand interligne, item énuméré, changement de taille, ligne tout en gras
        paquets, courant, prec = [], [], None
        for l in b["lines"]:
            spans = [{"texte": s["text"], "gras": bool(s["flags"] & 16), "taille": round(s["size"], 1)} for s in l["spans"]]
            texte_l = "".join(s["texte"] for s in spans)
            if not texte_l.strip():
                continue
            pleins = [s for s in spans if s["texte"].strip()]
            info = {"bbox": l["bbox"], "taille": max(s["taille"] for s in pleins),
                    "gras": all(s["gras"] for s in pleins), "texte": texte_l}
            if courant and prec:
                h = max(1.0, prec["bbox"][3] - prec["bbox"][1])
                coupe = (info["bbox"][1] - prec["bbox"][3] > 0.5 * h
                         or ENUM_LIGNE.match(texte_l)
                         or abs(info["taille"] - prec["taille"]) > 1
                         or info["gras"] != prec["gras"])
                if coupe:
                    paquets.append(courant)
                    courant = []
            courant.append((spans, info))
            prec = info
        if courant:
            paquets.append(courant)
        for paquet in paquets:
            lignes = [sp for sp, _ in paquet]
            taille_max = max(s["taille"] for l in lignes for s in l)
            x0 = min(i["bbox"][0] for _, i in paquet); y0 = min(i["bbox"][1] for _, i in paquet)
            x1 = max(i["bbox"][2] for _, i in paquet); y1 = max(i["bbox"][3] for _, i in paquet)
            zones.append({
                "bbox": [x0 * echelle, y0 * echelle, x1 * echelle, y1 * echelle],
                "type": "titre" if taille_max >= corps * 1.25 else "texte",
                "lignes": lignes,
                "texte_natif": "\n".join("".join(s["texte"] for s in l) for l in lignes),
            })
    figures = fusionner_boites([[int(v) for v in f] for f in figures])
    # étiquettes autour d'un schéma (axes, libellés hors des formes) : absorbées dans la capture,
    # sauf le titre de la diapositive (haut de page) et les paragraphes de prose
    H = page.rect.height * echelle
    marge = 14 * echelle
    change = True
    while change and figures:
        change = False
        for z in zones:
            x0, y0, x1, y1 = z["bbox"]
            prose = len(z["texte_natif"].split()) > 30
            titre_haut = z["type"] == "titre" and y1 < 0.18 * H
            hors_figure = re.match(r"^\s*(\d{1,3}\s*)?(source|sources)\s*:", z["texte_natif"], re.I) or \
                re.fullmatch(r"\s*\d{1,3}\s*", z["texte_natif"])       # n° de page, ligne « Source : … »
            if prose or titre_haut or hors_figure:
                continue
            for f in figures:
                # défaut D25 : une capture de tableau à filets a des bords explicites ; un titre ou une ligne
                # de texte posée juste au-dessus ou au-dessous n'en fait pas partie et reste du texte
                if est_tableau(f, tableaux) and not (x0 < f[2] and x1 > f[0] and y0 < f[3] and y1 > f[1]):
                    continue
                if x0 < f[2] + marge and x1 > f[0] - marge and y0 < f[3] + marge and y1 > f[1] - marge and not dans(z, f, 0.95):
                    f[0], f[1], f[2], f[3] = min(f[0], x0), min(f[1], y0), max(f[2], x1), max(f[3], y1)
                    change = True
        # défaut D32 : arrondi vers l'extérieur — int() tronquait le bord droit / bas d'une boîte qui venait
        # d'absorber une ligne (« continued... », y1 = 1531,7 → 1531) : la ligne ressortait de 95 % de la
        # capture, était réabsorbée au tour suivant, et la boucle ne finissait jamais
        figures = fusionner_boites([[math.floor(f[0]), math.floor(f[1]), math.ceil(f[2]), math.ceil(f[3])] for f in figures])
    # défaut D24 bis : une grande capture (schéma pleine page d'un magazine, formée de centaines de petits
    # dessins) ne doit pas recouvrir les paragraphes de corps imprimés au-dessus ou au-dessous : on la coupe
    # à la limite de la prose plutôt que d'absorber le texte.
    W_page, H_page = page.rect.width * echelle, page.rect.height * echelle
    proses = [z for z in zones if len(z["texte_natif"].split()) >= 25 and len(z["lignes"]) >= 3]
    coupees = []
    for f in figures:
        if (f[2] - f[0]) * (f[3] - f[1]) < 0.5 * W_page * H_page:
            continue
        coupees.append(f)
        for z in proses:
            x0, y0, x1, y1 = z["bbox"]
            if x1 <= f[0] or x0 >= f[2] or y1 <= f[1] or y0 >= f[3]:
                continue
            milieu = (f[1] + f[3]) / 2
            if y0 >= milieu and f[3] > y0 - 6:
                f[3] = y0 - 6                                  # prose en bas : la capture s'arrête au-dessus
            elif y1 <= milieu and f[1] < y1 + 6:
                f[1] = y1 + 6                                  # prose en haut : la capture commence en dessous
    figures = [f for f in figures if not any(f is c for c in coupees)
               or (f[3] - f[1] > 0.04 * H_page and f[2] - f[0] > 0.04 * W_page)]
    # défaut D25 : une capture qui n'est qu'un tableau à filets est ramenée aux bords du tableau (plus 10 px) ;
    # le halo laissé par la dilatation des traits déborderait sinon sur le titre de la section suivante
    for f in figures:
        dedans = [t for t in tableaux if min(f[2], t[2]) - max(f[0], t[0]) > 0
                  and min(f[3], t[3]) - max(f[1], t[1]) > 0
                  and (min(f[2], t[2]) - max(f[0], t[0])) * (min(f[3], t[3]) - max(f[1], t[1]))
                  >= 0.9 * (t[2] - t[0]) * (t[3] - t[1])]
        if not dedans:
            continue
        u = [min(t[0] for t in dedans) - 10, min(t[1] for t in dedans) - 10,
             max(t[2] for t in dedans) + 10, max(t[3] for t in dedans) + 10]
        if (f[2] - f[0]) * (f[3] - f[1]) <= 1.6 * (u[2] - u[0]) * (u[3] - u[1]):
            f[0], f[1], f[2], f[3] = max(f[0], u[0]), max(f[1], u[1]), min(f[2], u[2]), min(f[3], u[3])
    return zones, figures, tableaux


# ───────────────────────── carte d'ordre ─────────────────────────
def ordonner(zones, largeur, rangs=False):
    """Colonnes de gauche à droite, puis haut → bas ; une zone pleine largeur coupe les colonnes.
    rangs=True (PPTX) : au moins trois zones de même hauteur alignées en haut (rangée de cartes)
    se lisent de gauche à droite et coupent les colonnes comme une zone pleine largeur."""
    milieu = largeur / 2
    if rangs:
        groupes, reste = [], list(zones)
        for z in sorted(zones, key=lambda z: z["bbox"][1]):
            if z not in reste:
                continue
            h = z["bbox"][3] - z["bbox"][1]
            rang = [y for y in reste if abs(y["bbox"][1] - z["bbox"][1]) <= 6
                    and abs((y["bbox"][3] - y["bbox"][1]) - h) <= 0.25 * max(h, 1)]
            if len(rang) >= 3:
                rang.sort(key=lambda y: y["bbox"][0])
                for y in rang:
                    reste.remove(y)
                groupes.append({"bbox": [rang[0]["bbox"][0], min(y["bbox"][1] for y in rang),
                                         rang[-1]["bbox"][2], max(y["bbox"][3] for y in rang)], "_rang": rang})
        zones = reste + groupes
    zones = sorted(zones, key=lambda z: (z["bbox"][1], z["bbox"][0]))
    ordre, bande = [], []

    def vider():
        bande.sort(key=lambda z: (z.get("colonne", 0 if (z["bbox"][0] + z["bbox"][2]) / 2 < milieu else 1), z["bbox"][1], z["bbox"][0]))
        ordre.extend(bande)
        bande.clear()

    def a_cheval(z):
        """Défaut D15 : une zone qui franchit le milieu (titre centré, item de liste) n'est dans aucune colonne :
        elle coupe les colonnes comme une zone pleine largeur."""
        return "colonne" not in z and z["bbox"][0] < 0.45 * largeur and z["bbox"][2] > 0.55 * largeur   # D21 : colonne relue = colonne connue

    for z in zones:
        if z["bbox"][2] - z["bbox"][0] > 0.6 * largeur or "_rang" in z or a_cheval(z):
            vider()
            ordre.append(z)
        else:
            bande.append(z)
    vider()
    return [y for z in ordre for y in (z["_rang"] if "_rang" in z else [z])]


# ───────────────────────── programme principal ─────────────────────────
def main(pdf, sortie, chemin_charte=None):
    charte = charger_charte(chemin_charte)
    dpi = charte["images"]["dpi"]
    echelle = dpi / 72
    os.makedirs(os.path.join(sortie, "unites"), exist_ok=True)
    doc = pymupdf.open(pdf)
    unites, rejets = [], []
    # défaut D17 : support de diapositives (toutes les pages en paysage) → jamais coupé en deux demi-pages
    regle_d = charte["detection_page_scannee"].get("diaporama") or {}
    prod = ((doc.metadata or {}).get("producer", "") + " " + (doc.metadata or {}).get("creator", "")).lower()
    diaporama = bool(regle_d) and len(doc) > 0 and all(p.rect.width / p.rect.height > regle_d["ratio_min"] for p in doc) \
        and (len(doc) >= regle_d["pages_min"] or any(k in prod for k in ("powerpoint", "keynote", "impress", "beamer", "google slides"))) \
        and sum(any(t["type"] != 3 and len(t["chars"]) > 0 for t in p.get_texttrace()) for p in doc) >= 0.5 * len(doc)

    # défaut D23 : un scan de livre ouvert a presque toutes ses pages en paysage ; quelques pages paysage
    # isolées dans un document à pages portrait sont des pages de figure ou de tableau pivotées, jamais une double page
    paysage = sum(1 for p in doc if p.rect.width / p.rect.height > 1.2)
    livre_ouvert = len(doc) > 0 and paysage >= 0.5 * len(doc)

    # 1. unités : page entière, ou deux demi-pages pour un scan de livre ouvert
    for page in doc:
        scan, couverture, ocr_invisible = est_scannee(page, charte["detection_page_scannee"], diaporama)
        img = rendu(page, dpi)
        moities = [("", pymupdf.Rect(page.rect), img)]
        if scan and not diaporama and livre_ouvert and img.width / img.height > 1.2:   # livre ouvert scanné à plat : gauche | droite
            x = trouver_reliure(img)
            moities = [("g", pymupdf.Rect(0, 0, x / echelle, page.rect.y1), img.crop((0, 0, x, img.height))),
                       ("d", pymupdf.Rect(x / echelle, 0, page.rect.x1, page.rect.y1), img.crop((x, 0, img.width, img.height)))]
        elif scan and img.height / img.width > 1.2:         # double page scannée de travers : haut / bas
            y = img.height // 2
            haut, bas = img.crop((0, 0, img.width, y)), img.crop((0, y, img.width, img.height))
            o_h, o_b = orientation(haut), orientation(bas)
            if o_h or o_b:
                # défaut D9 : une seule page imprimée en paysage (tableau pivoté) a ses deux moitiés tournées pareil
                # et ses lignes de texte, une fois redressée, franchissent le milieu : on ne la coupe pas
                o_p = orientation(img)
                une_page = o_h == o_b and o_p and traverse_le_centre(img.rotate(-o_p, expand=True))
                if not une_page:
                    moities = [("h", pymupdf.Rect(0, 0, page.rect.x1, y / echelle), haut),
                               ("b", pymupdf.Rect(0, y / echelle, page.rect.x1, page.rect.y1), bas)]
        for cote, rect, im in moities:
            uid = f"p{page.number + 1:02d}{cote}"
            if scan and est_vide(im):
                rejets.append({"unite": uid, "raison": "moitie_vide"})
                continue
            rot = orientation(im) if scan else 0
            if rot:
                im = im.rotate(-rot, expand=True)
            chemin_img = os.path.join(sortie, "unites", f"{uid}.png")
            im.save(chemin_img)
            u = {"id": uid, "page": page.number + 1, "cote": cote or None, "scannee": scan,
                 "ocr_cache_present": ocr_invisible, "rotation": rot, "image": os.path.relpath(chemin_img, sortie),
                 "taille": [im.width, im.height],
                 "ocr_cache": page.get_text(clip=rect) if scan else None,
                 "annotations_pdf": [{"type": a.type[1], "rect": [v * echelle for v in a.rect], "contenu": a.info.get("content", "")}
                                     for a in page.annots()]}
            if scan:
                texte = separer_colonnes(im, zones_ocr(im))     # défaut D21 : deux colonnes lues comme un bloc
                texte = fusionner_zones_ocr(im, texte)         # défaut D29 : blocs qui se chevauchent
                figs = candidats_figures(im, texte) + tables_par_filets(im, texte)
                larges = [z for z in texte if z["bbox"][2] - z["bbox"][0] > 0.3 * im.width and est_prose(z.get("texte_ocr"))]
                figs += figures_graphiques(im, texte, colonnes_de(larges, im.width))
                figs = fusionner_boites(figs)
                u["zones_brutes"] = [dict(z, type="texte") for z in texte if not any(dans(z, f) for f in figs)]
                u["zones_brutes"] += [{"bbox": f, "type": "figure"} for f in figs]
            else:
                texte, figs, tableaux = zones_natives(page, echelle)
                u["zones_brutes"] = [z for z in texte if not any(dans(z, f) for f in figs)]
                # défaut D25 : « filets » marque une capture de tableau à bords explicites, qui n'absorbe
                # pas le titre de section posé juste au-dessus ou au-dessous
                u["zones_brutes"] += [{"bbox": f, "type": "figure", "filets": est_tableau(f, tableaux)} for f in figs]
            unites.append(u)

    # 2. éléments répétés (filigranes, en-têtes, pieds) : texte quasi identique sur ≥ ratio des unités.
    #    Comparaison floue : l'OCR lit « 2026 », « 202 », « 2028 »… pour le même filigrane.
    ratio = charte["retraits"]["repetition_min_pages"]
    textes = [(u["id"], i, normaliser(z.get("texte_ocr") or z.get("texte_natif") or ""))
              for u in unites for i, z in enumerate(u["zones_brutes"])]
    a_retirer = set()
    page_de = {u["id"]: u["page"] for u in unites}
    position = {(u["id"], i): (z["bbox"][1] + z["bbox"][3]) / 2 / u["taille"][1] for u in unites for i, z in enumerate(u["zones_brutes"])}
    for uid, i, t in textes:
        if len(t) < 12:
            continue
        en_marge = not 0.12 < position[(uid, i)] < 0.88            # en-tête / pied de page uniquement
        if not en_marge:
            continue                       # un titre répété en milieu de page (titre du cas, d'un exhibit) n'est pas un filigrane
        seuil = 0.6
        mots_t = set(t.split())

        def semblable(t2):           # ordre des mots indifférent : « 190-053 ACS » à gauche, « ACS 190-053 » à droite
            m2 = set(t2.split())
            if len(mots_t & m2) / max(1, len(mots_t | m2)) >= 0.6:
                return True
            # défaut D31 : sur un long document natif (164 pages, notes de bas de page longues), ratio() sur
            # toutes les paires prend des dizaines de minutes ; les bornes supérieures rapides écartent d'abord
            # les paires impossibles — résultat identique (ratio ≤ quick_ratio ≤ real_quick_ratio)
            sm = SequenceMatcher(None, t, t2)
            return sm.real_quick_ratio() >= seuil and sm.quick_ratio() >= seuil and sm.ratio() >= seuil
        unites_semblables = {u2 for u2, j, t2 in textes
                             if u2 != uid and t2 and not 0.12 < position[(u2, j)] < 0.88 and semblable(t2)}
        if len(unites) > 1 and (len(unites_semblables) + 1) / len(unites) >= ratio:
            a_retirer.add((uid, i))
            continue
        # titre courant alterné (« 178 R. Simons » pages paires, titre de l'article pages impaires) : même parité
        parite = page_de[uid] % 2
        meme = [x for x in unites if page_de[x["id"]] % 2 == parite]
        if len(meme) >= 3 and (len({u2 for u2 in unites_semblables if page_de[u2] % 2 == parite}) + 1) / len(meme) >= max(ratio, 0.6):
            a_retirer.add((uid, i))
    def filets_en_tete_pied(u):
        """Filet d'en-tête ou de pied : long, dans la bande haute ou basse, et isolé (pas le 1er filet d'un tableau)."""
        h_ = u["taille"][1]
        tous = [f for f in filets_horizontaux(Image.open(os.path.join(sortie, u["image"])), frac=0.6)
                if 0.03 * h_ < f[2] < 0.97 * h_]           # le bord noir du scan n'est pas un filet
        isole = lambda f: not any(g is not f and 20 < abs(g[2] - f[2]) <= 0.3 * h_ and
                                  min(g[1], f[1]) - max(g[0], f[0]) >= 0.6 * min(g[1] - g[0], f[1] - f[0]) for g in tous)
        return [f for f in tous if (f[2] < 0.15 * h_ or f[2] > 0.85 * h_) and isole(f)]
    filets_unite = {u["id"]: filets_en_tete_pied(u) for u in unites if u["scannee"]}
    for u in unites:
        largeur, hauteur = u["taille"]
        gardees = []
        for i, z in enumerate(u["zones_brutes"]):
            x0, y0, x1, y1 = z["bbox"]
            t = z.get("texte_ocr") or z.get("texte_natif") or ""
            raison = None
            if (u["id"], i) in a_retirer:
                raison = "repetee"
            elif re.fullmatch(r"\s*-?\s*\d{1,3}\s*-?\s*", t) and not 0.12 < (y0 + y1) / 2 / hauteur < 0.88:
                raison = "numero_de_page"
            elif u["scannee"] and any((f[2] < 0.15 * hauteur and y1 <= f[2] + 3) or (f[2] > 0.85 * hauteur and y0 >= f[2] - 3)
                                      for f in filets_unite.get(u["id"], [])):
                raison = "en_tete_pied_filet"              # défaut D12 : bloc au-dessus du filet d'en-tête / sous le filet de pied
            elif u["scannee"] and (y1 < 0.03 * hauteur or y0 > 0.96 * hauteur):
                raison = "bord_de_scan"                    # bruit du scanner sur le bord de la feuille
            elif u["scannee"] and (x1 - x0) < 0.05 * largeur and (y1 - y0) > 0.15 * hauteur and (x1 < 0.12 * largeur or x0 > 0.88 * largeur):
                raison = "texte_vertical_marge"            # filigrane imprimé verticalement dans la marge
            if raison:
                rejets.append({"unite": u["id"], "bbox": z["bbox"], "raison": raison, "texte": t[:200]})
            else:
                gardees.append(z)
        u["zones_brutes"] = gardees

    # 2b. typage fin des zones scannées : marges manuscrites, tableaux sans filets
    for u in [u for u in unites if u["scannee"]]:
        corps = [z for z in u["zones_brutes"] if z["type"] == "texte" and z["bbox"][2] - z["bbox"][0] > 0.3 * u["taille"][0]]
        if corps:
            colonnes = colonnes_de(corps, u["taille"][0])   # défaut D8 : une page à deux colonnes a deux colonnes de corps
            for z in u["zones_brutes"]:
                t = (z.get("texte_ocr") or "").strip()
                # défaut D3 : intertitre imprimé court (« France », « Case 1 », « Required: ») gardé en texte
                imprime = z.get("conf", 0) >= 80 and re.fullmatch(r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’-]{2,}( [A-Za-zÀ-ÿ0-9'’.-]+){0,3}\s?:?", t)
                # dernière ligne d'un paragraphe (« follows: ») juste sous un bloc de la colonne, même alignement
                suite = z.get("conf", 0) >= 70 and any(
                    y is not z and 0 <= z["bbox"][1] - y["bbox"][3] <= 2 * max(18, y.get("hauteur_ligne", 18))
                    and abs(z["bbox"][0] - y["bbox"][0]) <= 60 and y["bbox"][2] - y["bbox"][0] > 0.3 * u["taille"][0]
                    for y in corps)
                hors = not any(z["bbox"][0] <= d_ - 5 and z["bbox"][2] >= g_ + 5 for g_, d_ in colonnes)
                petit = (len(t.split()) <= 3 and z["bbox"][2] - z["bbox"][0] < 0.08 * u["taille"][0])
                if z["type"] == "texte" and (hors or petit) and not imprime and not suite:
                    z["type"] = "marge"                    # hors colonne ou fragment : candidat note manuscrite
        for z in u["zones_brutes"]:
            mots = (z.get("texte_ocr") or "").split()
            chiffres = sum(bool(re.search(r"[\d$%]", m)) for m in mots)
            annees = sum(bool(re.fullmatch(r"\(?(19|20)\d\d[a-z]?\)?[.,;:]?", m)) for m in mots)
            citation = re.search(r"(^|\s)(pp?\.|vol\.|no\.|n°|eds?\.|chap\.)(\s|$)", z.get("texte_ocr") or "", re.I)   # D22 : référence bibliographique, pied de revue
            if (z["type"] == "texte" and len(mots) >= 8 and chiffres / len(mots) >= 0.3 and (z.get("texte_ocr") or "").count(";") < 2
                    and annees < 0.5 * chiffres and not (citation and annees >= 1)   # références, dates (« 1987b, 1990 ») : du texte, pas un tableau
                    and not ((z.get("texte_ocr") or "").strip().endswith(".") and sum(len(re.sub(r"\W", "", m)) >= 4 and not re.search(r"\d", m) for m in mots) >= 5)):
                z["type"] = "tableau"                      # tableau sans filets : colonnes de chiffres
        # exhibit sans filets : sous une légende « Exhibit N », un bloc de libellés + colonnes de chiffres
        # (les chiffres, étroits, ont pu être pris pour des notes de marge) est un tableau, capturé en entier
        legendes = sorted([z for z in u["zones_brutes"] if LEGENDE.match(z.get("texte_ocr") or "")], key=lambda z: z["bbox"][1])
        for k, leg in enumerate(legendes):
            fin = legendes[k + 1]["bbox"][1] if k + 1 < len(legendes) else u["taille"][1]
            bloc = [z for z in u["zones_brutes"] if z is not leg and z["type"] in ("texte", "marge", "tableau")
                    and leg["bbox"][3] - 5 <= z["bbox"][1] < fin]
            def chiffre(z):
                m = (z.get("texte_ocr") or "").split()
                return bool(m) and sum(bool(re.search(r"\d", x)) for x in m) / len(m) >= 0.5
            phrases = sum(len(re.findall(r"[a-z]{3,}[.!?] [A-Z]", z.get("texte_ocr") or "")) for z in bloc)
            deja = any(z["type"] in ("figure", "tableau") and leg["bbox"][3] - 5 <= z["bbox"][1] < fin
                       for z in u["zones_brutes"] if z not in bloc)   # exhibit déjà repéré (filets, schéma) : rien à faire
            if not deja and len(bloc) >= 3 and sum(map(chiffre, bloc)) >= max(2, 0.3 * len(bloc)) and phrases <= 1:
                for z in bloc:
                    z["type"] = "tableau"
        # texte collé à une figure (≤ 30 px) ou pris entre deux figures = contenu de la figure (organigramme, tableau)
        changement = True
        while changement:
            changement = False
            figs = [z for z in u["zones_brutes"] if z["type"] in ("figure", "tableau")]
            for z in u["zones_brutes"]:
                mots_z = (z.get("texte_ocr") or "").split()
                prose = len(mots_z) > 6 and sum(bool(re.search(r"[\d$%]", m)) for m in mots_z) / len(mots_z) < 0.2
                if z["type"] != "texte" or LEGENDE.match(z.get("texte_ocr") or ""):
                    continue                               # une légende « Exhibit 3 … » reste du texte
                if any(y is not z and est_prose(y.get("texte_ocr")) and 0 <= z["bbox"][1] - y["bbox"][3] <= 40
                       and abs(z["bbox"][0] - y["bbox"][0]) <= 80 for y in u["zones_brutes"] if y["type"] == "texte"):
                    continue                               # dernière ligne d'un paragraphe (« follows: »), pas une cellule
                for f in figs:
                    if f.get("filets") and not (z["bbox"][0] < f["bbox"][2] and z["bbox"][2] > f["bbox"][0]
                                                and z["bbox"][1] < f["bbox"][3] and z["bbox"][3] > f["bbox"][1]):
                        continue                           # défaut D25 : tableau à filets, bords explicites
                    recouvre_x = min(z["bbox"][2], f["bbox"][2]) - max(z["bbox"][0], f["bbox"][0]) >= 0.5 * (z["bbox"][2] - z["bbox"][0])
                    ecart = max(f["bbox"][1] - z["bbox"][3], z["bbox"][1] - f["bbox"][3])
                    entre = any(g is not f and min(f["bbox"][3], g["bbox"][3]) <= z["bbox"][1] and z["bbox"][3] <= max(f["bbox"][1], g["bbox"][1]) for g in figs)
                    if recouvre_x and not prose and (entre or ecart <= max(45, 2.5 * z.get("hauteur_ligne", 18))):
                        z["type"] = "tableau"
                        changement = True
                        break
        # une figure et un tableau qui se touchent forment une seule capture
        figs = [z for z in u["zones_brutes"] if z["type"] in ("figure", "tableau")]
        if figs:
            marge = 70                                     # morceaux d'un même exhibit séparés par un blanc
            boites = fusionner_boites([[b - marge if k < 2 else b + marge for k, b in enumerate(z["bbox"])] for z in figs])
            boites = [[b[0] + marge, b[1] + marge, b[2] - marge, b[3] - marge] for b in boites]
            img_u = Image.open(os.path.join(sortie, u["image"]))
            barrieres = [r["bbox"] for r in rejets if r.get("unite") == u["id"] and "bbox" in r]
            barrieres += [z["bbox"] for z in u["zones_brutes"] if LEGENDE.match(z.get("texte_ocr") or "")]
            barrieres += [z["bbox"] for z in u["zones_brutes"] if z["type"] in ("texte", "marge") and est_prose(z.get("texte_ocr"))]
            boites = [etendre_jusquau_blanc([int(v) for v in b], img_u, barrieres) for b in boites]
            boites = [degager(b, barrieres) for b in boites]
            while True:                                    # après extension, des captures proches (< 45 px) n'en font qu'une
                ecart = 22
                fusion = fusionner_boites([[b[0] - ecart, b[1] - ecart, b[2] + ecart, b[3] + ecart] for b in boites])
                fusion = [[b[0] + ecart, b[1] + ecart, b[2] - ecart, b[3] - ecart] for b in fusion]
                if len(fusion) == len(boites):
                    break
                boites = fusion
            legendes_sorties = []                       # avant le rognage, qui couperait la légende comme un pied de page
            boites = [sortir_legende(b, img_u, legendes_sorties) for b in boites]
            boites = [rogner(b, img_u) for b in boites]
            u["zones_brutes"] = [z for z in u["zones_brutes"] if z["type"] not in ("figure", "tableau")]
            u["zones_brutes"] += [{"bbox": b, "type": "figure"} for b in boites]
            u["zones_brutes"] = [z for z in u["zones_brutes"] if z["type"] == "figure" or not any(dans(z, b) for b in boites)]
            for leg in legendes_sorties:                # la légende sortie de la capture et sa fin restée en texte : une zone
                lx0, ly0, lx1, ly1 = leg["bbox"]
                voisins = [z for z in u["zones_brutes"] if z["type"] in ("texte", "marge")
                           and min(z["bbox"][3], ly1) - max(z["bbox"][1], ly0) > 0.5 * min(ly1 - ly0, z["bbox"][3] - z["bbox"][1])
                           and z["bbox"][0] <= lx1 + 40 and z["bbox"][2] >= lx0 - 40          # même ligne, pas l'autre colonne
                           and z["bbox"][3] - z["bbox"][1] <= 2.5 * (ly1 - ly0)]
                if any(LEGENDE.match(z.get("texte_ocr") or "") and z["bbox"][0] <= lx0 + 20 and z["bbox"][2] >= lx1 - 20 for z in voisins):
                    continue                                # la légende est déjà une zone de texte entière
                for z in voisins:
                    u["zones_brutes"].remove(z)
                tous = sorted([leg] + voisins, key=lambda z: z["bbox"][0])
                u["zones_brutes"].append({"bbox": [min(z["bbox"][0] for z in tous), min(z["bbox"][1] for z in tous),
                                                   max(z["bbox"][2] for z in tous), max(z["bbox"][3] for z in tous)],
                                          "type": "texte", "texte_ocr": " ".join(z.get("texte_ocr") or "" for z in tous),
                                          "hauteur_ligne": leg["hauteur_ligne"], "conf": 90})

    # 2c. zones de texte d'un scan : l'étiquette en retrait (« a) », « 2. ») que l'OCR a laissée hors du bloc est reprise
    for u in [u for u in unites if u["scannee"]]:
        encre = np.asarray(Image.open(os.path.join(sortie, u["image"])).convert("L")) < 150
        for z in u["zones_brutes"]:
            if z["type"] != "texte":
                continue
            x0, y0, x1, y1 = [int(v) for v in z["bbox"]]
            hl = int(z.get("hauteur_ligne", 25)) + 6
            fen = encre[y0:min(y0 + hl, y1), max(0, x0 - 90):max(0, x0 - 4)]
            if fen.size and fen.mean() > 0.01:
                cols = np.where(fen.mean(axis=0) > 0.02)[0]
                nx0 = max(0, x0 - 90) + int(cols[0]) - 6 if len(cols) else x0
                autres = [y for y in u["zones_brutes"] if y is not z and y["type"] != "marge" and y["bbox"][2] > nx0 and y["bbox"][2] <= x0
                          and y["bbox"][1] < y1 and y["bbox"][3] > y0]
                if not autres and nx0 > 0.04 * u["taille"][0]:
                    z["bbox"] = [nx0, y0, x1, y1]

    # 3. carte d'ordre et identifiants
    for u in unites:
        for i, z in enumerate(ordonner(u.pop("zones_brutes"), u["taille"][0]), 1):
            z["id"] = f"{u['id']}-z{i:02d}"
            z["ordre"] = i
            u.setdefault("zones", []).append(z)
        u.setdefault("zones", [])
        u["phash"] = str(imagehash.phash(Image.open(os.path.join(sortie, u["image"]))))

    # 4. animations progressives (pages natives consécutives)
    for a, b in zip(unites, unites[1:]):
        if a["scannee"] or b["scannee"]:
            continue
        ta = normaliser(" ".join(z.get("texte_natif", "") for z in a["zones"]))
        tb = normaliser(" ".join(z.get("texte_natif", "") for z in b["zones"]))
        proche = imagehash.hex_to_hash(a["phash"]) - imagehash.hex_to_hash(b["phash"]) <= 12
        if ta and ta in tb and proche:
            a["fusionnee_dans"] = b["id"]
            rejets.append({"unite": a["id"], "raison": "animation_progressive", "remplacee_par": b["id"]})

    inventaire = {"source": os.path.basename(pdf), "dpi": dpi, "unites": unites,
                  "resume": {"pages": doc.page_count, "unites": len(unites),
                             "scannees": sum(u["scannee"] for u in unites),
                             "zones": sum(len(u["zones"]) for u in unites), "rejets": len(rejets)}}
    with open(os.path.join(sortie, "inventaire.json"), "w", encoding="utf-8") as f:
        json.dump(inventaire, f, ensure_ascii=False, indent=1)
    with open(os.path.join(sortie, "rejets.json"), "w", encoding="utf-8") as f:
        json.dump(rejets, f, ensure_ascii=False, indent=1)
    print(json.dumps(inventaire["resume"], ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
