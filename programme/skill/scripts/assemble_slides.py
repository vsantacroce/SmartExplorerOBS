#!/usr/bin/env python3
"""assemble_slides.py — Mode « cours en diapositives » (PDF de slides ou PPTX). Aucun LLM.

Une section par diapositive, dans l'ordre du support :
    ### Diapo N — <titre de la diapositive>
    ![[<prefixe>_slideNN.png]]                         ← la diapositive entière, jamais découpée
    > [!abstract]- Graphiques et tableaux               ← seulement s'il y en a : description + données
    <texte de la diapositive, mot pour mot : sous-titres, puces, gras>
    > [!note]- Notes de l'orateur                       ← PPTX
Les plans du support (Outline, Agenda… un ou plusieurs, n'importe où) sont repérés par leur contenu :
une liste dont les intitulés se retrouvent dans les titres des diapositives suivantes. Leurs intitulés
deviennent des titres de partie posés avant la diapositive où chaque partie commence ; un plan situé
à l'intérieur d'une partie donne des sous-parties.

Entrées : inventaire.json, rejets.json, sorties de l'Agent Images (lots/agent_images_*), et pour les
diapositives scannées celles de l'Agent Texte. Le texte natif est relu directement dans le fichier.
Usage : python3 assemble_slides.py --detecter source.pdf|pptx      → {"diaporama": true|false}
        python3 assemble_slides.py --lots travail                     → ne garde que les lots utiles
        python3 assemble_slides.py --lots-diapo travail source [charte] → lots de l'Agent Diapo (après l'Agent Images)
        python3 assemble_slides.py --lots-formules travail source [charte] → lots de l'Agent Formules (après l'Agent Diapo)
        python3 assemble_slides.py travail source.pdf|source.pptx [--titre …] [--cours … --seance N --sigle … --deck …]
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import sys
import zipfile
from collections import Counter

import yaml
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import assemble  # noqa: E402
import preparer_agents  # noqa: E402
from assemble import PUCES, SYMBOLES, callout, charger  # noqa: E402

LARGEUR_PNG = 1600
NATURES_DONNEES = ("tableau", "graphique")            # leur texte va dans la description, pas dans le verbatim
NATURES_STRUCTURE = ("organigramme", "schema", "figure")   # arbre, schéma, processus : le texte des boîtes va dans la structure
MOTS_VIDES = {"the", "of", "and", "a", "an", "in", "on", "for", "to", "de", "des", "du", "la", "le", "les", "et", "en", "à"}


# ───────────────────────── détection ─────────────────────────
def est_diaporama(chemin):
    """PPTX, ou PDF dont toutes les pages sont en paysage et qui sort d'un logiciel de présentation."""
    if chemin.lower().endswith((".pptx", ".ppt")):
        return True
    import pymupdf
    d = pymupdf.open(chemin)
    prod = ((d.metadata or {}).get("producer", "") + " " + (d.metadata or {}).get("creator", "")).lower()
    paysage = all(p.rect.width / p.rect.height > 1.25 for p in d)
    return paysage and (any(k in prod for k in ("powerpoint", "keynote", "impress", "beamer", "google slides")) or len(d) >= 8)


# ───────────────────────── texte d'une diapositive ─────────────────────────
def gras(span):
    return bool(span.get("flags", 0) & 16) or "bold" in span.get("font", "").lower()


def separer_colonnes(blocs_bruts):
    """D20 : PyMuPDF réunit parfois dans un même bloc des lignes posées côte à côte (libellés de flèches,
    cases d'un schéma). Les lignes d'un bloc sont regroupées par recouvrement horizontal ; chaque groupe
    devient un bloc, dans l'ordre d'origine des lignes de chaque groupe."""
    sortie = []
    for b in blocs_bruts:
        if b["type"] != 0 or len(b["lines"]) < 2:
            sortie.append(b)
            continue
        groupes = []
        for l in b["lines"]:
            lx0, _, lx1, _ = l["bbox"]
            for g in groupes:
                gx0, gx1 = g["x"]
                if min(lx1, gx1) - max(lx0, gx0) > 0.2 * min(lx1 - lx0, gx1 - gx0):
                    g["lignes"].append(l)
                    g["x"] = [min(gx0, lx0), max(gx1, lx1)]
                    break
            else:
                groupes.append({"x": [lx0, lx1], "lignes": [l]})
        # une puce seule sur sa ligne (« • » posé à gauche du texte) reste avec le texte qu'elle précède
        def seul_symbole(g):
            return all("".join(sp["text"] for sp in l["spans"]).strip() in PUCES for l in g["lignes"])
        for g in [g for g in groupes if seul_symbole(g)]:
            droite = [h for h in groupes if h is not g and not seul_symbole(h) and h["x"][0] >= g["x"][0]]
            if droite:
                cible = min(droite, key=lambda h: h["x"][0] - g["x"][1])
                cible["lignes"] = [l for l in b["lines"] if any(l is x for x in cible["lignes"] + g["lignes"])]
                groupes.remove(g)
        if len(groupes) == 1:
            sortie.append(b)
            continue
        for g in groupes:
            bb = [min(l["bbox"][0] for l in g["lignes"]), min(l["bbox"][1] for l in g["lignes"]),
                  max(l["bbox"][2] for l in g["lignes"]), max(l["bbox"][3] for l in g["lignes"])]
            sortie.append({"type": 0, "bbox": bb, "lines": g["lignes"]})
    return sortie


def blocs_pdf(page, exclus_pts, repetes):
    """Blocs de texte natifs (lignes → spans), hors pied de page, éléments répétés et données de tableaux."""
    h = page.rect.height
    blocs = []
    for b in separer_colonnes(page.get_text("dict")["blocks"]):
        if b["type"] != 0:
            continue
        x0, y0, x1, y1 = b["bbox"]
        texte = " ".join(s["text"] for l in b["lines"] for s in l["spans"]).strip()
        if not texte:
            continue
        taille = max(s["size"] for l in b["lines"] for s in l["spans"])
        if y0 > 0.9 * h and (taille <= 12 or texte.isdigit()):
            continue                                   # pied de page : date, nom du cours, numéro
        # défaut D27 : le numéro de diapositive est parfois posé un peu plus haut que le pied de page
        # (coin inférieur droit d'un gabarit 4:3) : un bloc qui n'est qu'un nombre de 1 à 3 chiffres
        # dans le dernier sixième de la hauteur est un numéro, jamais du contenu
        if y0 > 0.84 * h and re.fullmatch(r"\d{1,3}", texte):
            continue
        if " ".join(texte.split()).lower() in repetes and taille <= 12:
            continue                                   # petit texte répété (en-tête discret) ; un titre répété reste
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(e[0] <= cx <= e[2] and e[1] <= cy <= e[3] for e in exclus_pts):
            continue                                   # cellule de tableau / étiquette de graphique
        lignes = [[{"texte": s["text"], "gras": gras(s), "taille": s["size"]} for s in l["spans"] if s["text"]]
                  for l in b["lines"]]
        blocs.append({"bbox": [x0, y0, x1, y1], "lignes": [l for l in lignes if l], "taille": taille,
                      "y_lignes": [(l["bbox"][1] + l["bbox"][3]) / 2 for l in b["lines"] if any(s["text"] for s in l["spans"])]})
    return blocs


def apparier_numeros(blocs):
    """Défaut D19 (récidive 2026-10-20, Agenda UNIL/PwC) : colonne de numéros (« 1 … 8 ») posée à gauche d'une
    colonne d'intitulés, en deux blocs PDF distincts. Si chaque numéro est sur la même ligne qu'un intitulé,
    les deux blocs sont réunis ligne à ligne (« 1 Introduction ») : mots et ordre de lecture inchangés."""
    for a in list(blocs):
        textes = ["".join(s["texte"] for s in l).strip() for l in a["lignes"]]
        if len(textes) < 2 or not all(re.fullmatch(r"\d{1,2}[.)]?", t) for t in textes) or len(a.get("y_lignes", [])) != len(textes):
            continue
        for b in blocs:
            if b is a or b["bbox"][0] < a["bbox"][2] - 2 or b["bbox"][0] - a["bbox"][2] > 120 \
                    or len(b.get("y_lignes", [])) != len(b["lignes"]):
                continue
            hauteur = (a["bbox"][3] - a["bbox"][1]) / len(textes)
            paires = []
            for ya, la in zip(a["y_lignes"], a["lignes"]):
                k = next((k for k, yb in enumerate(b["y_lignes"]) if abs(yb - ya) <= 0.5 * hauteur), None)
                if k is None:
                    break
                paires.append(k)
            if len(paires) != len(textes) or paires != sorted(set(paires)):
                continue
            nouvelles, k0 = [], 0
            for la, k in zip(a["lignes"], paires):
                nouvelles += b["lignes"][k0:k]                 # ligne de suite d'un intitulé sur deux lignes
                nouvelles.append(la + [{"texte": " ", "gras": False, "taille": la[0]["taille"]}] + b["lignes"][k])
                k0 = k + 1
            nouvelles += b["lignes"][k0:]
            b["lignes"], b["y_lignes"] = nouvelles, []
            b["bbox"] = [min(a["bbox"][0], b["bbox"][0]), min(a["bbox"][1], b["bbox"][1]), b["bbox"][2], max(a["bbox"][3], b["bbox"][3])]
            b["liste_numerotee"] = True
            blocs.remove(a)
            break
    return blocs


def rendu_bloc(lignes, logiques=False):
    """Lignes d'un bloc → Markdown : une puce en début de ligne ouvre un item ; les autres lignes
    prolongent l'item ou le paragraphe en cours (retour à la ligne visuel), sauf en PPTX où chaque
    paragraphe reste une ligne. Le gras de la source est conservé."""
    items = []                                      # [niveau_puce, texte]
    # défaut D19 (récidive 2026-10-20) : une colonne d'intitulés courts sans puce (Agenda, sommaire) n'est pas
    # un paragraphe coupé en lignes visuelles : chaque ligne reste une ligne, sinon le plan n'est plus reconnu
    brutes = ["".join(sp["texte"] for sp in l).strip() for l in lignes]
    brutes = [t for t in brutes if t]
    intitules = len(brutes) >= 3 and all(len(t.split()) <= 7 and (t[0].isupper() or t[0].isdigit())
                                          and not re.search(r"[-,;:]$", t) for t in brutes) \
        and not any(t[0] in PUCES for t in brutes)
    logiques = logiques or intitules
    for ligne in lignes:
        spans = list(ligne)
        puce = None
        while spans and spans[0]["texte"].strip() == "":
            spans.pop(0)
        if spans:
            t0 = "".join(SYMBOLES.get(c, c) for c in spans[0]["texte"]).lstrip()
            if t0 and t0[0] in PUCES:
                puce = 2 if t0[0] in "–-" else 1
                reste = t0[1:].lstrip()
                spans[0] = dict(spans[0], texte=reste)
        morceaux = []
        for sp in spans:
            t = "".join(SYMBOLES.get(c, c) for c in sp["texte"])
            coeur = t.strip()
            if sp["gras"] and coeur and coeur not in PUCES:
                t = t[:len(t) - len(t.lstrip())] + f"**{coeur}**" + t[len(t.rstrip()):]
            morceaux.append(t)
        texte = re.sub(r"\*\*(\s*)\*\*", r"\1", "".join(morceaux)).strip()
        if puce:
            items.append([puce, texte])
        elif not texte:
            continue
        elif items and (not logiques or items[-1][1] == "" or re.fullmatch(r"(\d{1,2}|[ivxIVX]{1,4}|[a-z])[.)]", items[-1][1])):
            items[-1][1] = (items[-1][1] + " " + texte).strip()
        else:
            items.append([0, texte])
    out = []
    for niveau, t in items:
        t = re.sub(r"\s{2,}", " ", t).replace("** **", " ")
        out.append(("  " * (niveau - 1) + "- " + t) if niveau else t)
    return "\n".join(out)


def fusionner_blocs(blocs):
    """Le PDF exporté de PowerPoint coupe souvent une zone de texte en un bloc par ligne. Deux blocs qui se
    suivent verticalement (écart < 0,8 ligne), se recouvrent horizontalement et ont la même taille de police
    appartiennent à la même zone : on les réunit avant de fixer l'ordre de lecture."""
    blocs = sorted(blocs, key=lambda b: (b["bbox"][1], b["bbox"][0]))
    change = True
    while change:
        change = False
        for a in blocs:
            ax0, ay0, ax1, ay1 = a["bbox"]
            hauteur = (ay1 - ay0) / max(1, len(a["lignes"]))
            # défaut D26 : la boîte d'une ligne déborde souvent sur la suivante (interligne serré) ; un écart
            # légèrement négatif reste un enchaînement. Et parmi les blocs qui suivent, on réunit le plus
            # proche — sinon une ligne est sautée et le texte se mélange.
            candidats = []
            for b in blocs:
                if a is b:
                    continue
                bx0, by0, bx1, by1 = b["bbox"]
                recouvre = min(ax1, bx1) - max(ax0, bx0)
                if recouvre >= 0.3 * min(ax1 - ax0, bx1 - bx0) \
                        and -0.5 * hauteur <= by0 - ay1 <= 0.8 * hauteur \
                        and abs(a["taille"] - b["taille"]) <= 1.5:
                    candidats.append(b)
            if candidats:
                b = min(candidats, key=lambda b: (b["bbox"][1], b["bbox"][0]))
                bx0, by0, bx1, by1 = b["bbox"]
                a["lignes"] += b["lignes"]
                a["y_lignes"] = a.get("y_lignes", []) + b.get("y_lignes", [])
                a["bbox"] = [min(ax0, bx0), ay0, max(ax1, bx1), max(ay1, by1)]
                blocs.remove(b)
                change = True
                break
    return blocs


def ordre_lecture(blocs, largeur):
    """Zones réunies, puis haut → bas ; des zones côte à côte (même hauteur, à 15 pt près) se lisent de gauche à droite."""
    zones = sorted(apparier_numeros(fusionner_blocs(blocs)), key=lambda b: b["bbox"][1])
    rangs = []
    for z in zones:
        # défaut D26 : deux zones posées côte à côte ne commencent pas toujours à la même hauteur ;
        # elles sont du même rang dès qu'elles se recouvrent verticalement pour moitié
        h = max(1.0, z["bbox"][3] - z["bbox"][1])
        if rangs:
            y0 = min(x["bbox"][1] for x in rangs[-1]); y1 = max(x["bbox"][3] for x in rangs[-1])
            couvre = min(z["bbox"][3], y1) - max(z["bbox"][1], y0)
            meme_rang = abs(z["bbox"][1] - rangs[-1][0]["bbox"][1]) <= 15 or couvre >= 0.5 * min(h, y1 - y0)
        else:
            meme_rang = False
        if meme_rang:
            rangs[-1].append(z)
        else:
            rangs.append([z])
    return [z for r in rangs for z in sorted(r, key=lambda z: z["bbox"][0])]


# ───────────────────────── plans ─────────────────────────
def mots(t):
    t = re.sub(r"^\W*((\d+\.)+\d*|\d{1,2}(?=\s)|[ivxIVX]+\.|[a-z]\))\s*", "", t or "")   # D19 : « 1 Introduction »
    return {m for m in re.findall(r"[a-zà-ÿ0-9&]+", t.lower()) if m not in MOTS_VIDES}


def correspond(item, titre):
    a, b = mots(item), mots(titre)
    if not a or not b:
        return False
    commun = len(a & b)
    # intitulé contenu dans le titre, ou titre (d'au moins 2 mots) contenu dans l'intitulé
    return commun >= 1 and (commun / len(a) >= 0.8 or (len(b) >= 2 and commun / len(b) >= 0.8))


def meme_numero(item, titre):
    """« 4. Relevant Standards… » et « 1.4. Definition of Financial Instruments » : même numéro de partie."""
    m, t = re.match(r"^\W*(\d+)[.)]\s", item or ""), re.match(r"^\W*\d+\.(\d+)\.?\s", titre or "")
    return bool(m and t and m.group(1) == t.group(1))


def plans(diapos):
    """Une liste est un plan si au moins 2 de ses intitulés se retrouvent, dans l'ordre, dans les titres des
    diapositives suivantes. Les répétitions d'un même plan (rappel d'avancement) ne comptent qu'une fois."""
    trouves, vus = [], set()
    for i, d in enumerate(diapos):
        for items in d["listes"]:
            items = [x for x in items if mots(x) and not x.strip().isdigit()]
            if len(items) > 2 and re.match(r"^\W*[IVX]{1,4}\.", items[0]) and re.match(r"^\W*\d", items[1]):
                items = items[1:]                      # « II. Financial Assets » coiffe le plan : ce n'est pas une partie
            if len(items) < 3 or any(len(x.split()) > 9 for x in items):
                continue                               # un plan est une liste d'intitulés courts
            cle = tuple(" ".join(mots(x)) for x in items)
            if cle in vus:
                continue
            debuts, k = [], i + 1
            for item in items:
                j = next((j for j in range(k, len(diapos)) if meme_numero(item, diapos[j]["titre"])
                          or correspond(item, diapos[j]["titre"])), None)
                debuts.append(j)
                if j is not None:
                    k = j + 1
            n = sum(j is not None for j in debuts)
            # défaut D19 : un schéma à nombreux libellés courts (ex. « drivers of value ») n'est pas un plan :
            # au moins la moitié des intitulés doivent se retrouver dans les titres des diapositives suivantes
            if n >= 2 and n >= 0.5 * len(items) and len({j for j in debuts if j is not None}) == n:
                vus.add(cle)
                trouves.append({"diapo": i, "items": items, "debuts": debuts})
    # niveau : un plan posé à l'intérieur d'une partie d'un autre plan en détaille cette partie
    for p in trouves:
        p["niveau"] = 1
    for p in trouves:
        for q in trouves:
            if q is not p and q["niveau"] == 1 and any(j is not None and j <= p["diapo"] for j in q["debuts"]) \
                    and q["diapo"] < p["diapo"]:
                p["niveau"] = 2
    # deux plans de même niveau qui se chevauchent : on garde celui qui retrouve le plus de parties
    garde = []
    for p in sorted(trouves, key=lambda p: -sum(j is not None for j in p["debuts"])):
        if p["niveau"] == 1 and any(q["niveau"] == 1 for q in garde):
            continue
        garde.append(p)
    return sorted(garde, key=lambda p: p["diapo"])


def jetons(t):
    return re.findall(r"[^\W_]+", (t or "").lower())


def mots_natifs_figure(page, bbox_px, ech):
    """Mots du texte natif du PDF dont le centre tombe dans la figure (coordonnées de l'image → points)."""
    import pymupdf
    r = pymupdf.Rect(*[v / ech for v in bbox_px])
    return [j for w in page.get_text("words", clip=r) if r.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))
            for j in jetons(w[4])]


def sans_accent(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def mots_ocr_figure(chemin_image, bbox_px):
    """Mots lus par OCR dans la figure (deux passes, image agrandie), sans accents : libellés dessinés, absents du texte PDF."""
    try:
        import pytesseract
        from PIL import Image, ImageOps
        im = Image.open(chemin_image).convert("L").crop([int(v) for v in bbox_px])
        im = ImageOps.autocontrast(im.resize((im.width * 2, im.height * 2), Image.LANCZOS))
        lus = set()
        for psm in (11, 6):
            lus |= set(jetons(sans_accent(pytesseract.image_to_string(im, config=f"--psm {psm}"))))
        return lus
    except Exception:
        return set()


def controle_structure(natifs, structure):
    """Contrôle C (libellés) : chaque mot natif de la figure, autant de fois qu'il est imprimé, figure dans la structure
    décrite par l'agent, et la structure ne contient pas de mot absent du PDF. Jamais de correction."""
    from collections import Counter
    n, st = Counter(natifs), Counter(jetons(structure))
    return {"manquants": sorted((n - st).elements()), "en_trop": sorted((st - n).elements())}


def contenu_diapos(inv, rejets, s, source, pptx):
    """Blocs de texte de chaque diapositive, dans l'ordre de lecture du script, titre repéré, figures retenues."""
    doc = None
    if not pptx:
        import pymupdf
        doc = pymupdf.open(source)
    repetes = {" ".join((r.get("texte") or "").split()).lower() for r in rejets if r.get("raison") in ("repetee", "numero_pied_date")}
    bandeau = set()
    if doc is not None and len(doc) >= 4:
        # défaut D19 : bandeau de navigation (onglets des parties, petit texte en haut de chaque diapositive) :
        # même texte ≤ 12 pt dans les 10 % supérieurs d'au moins 30 % des diapositives → exclu comme répété
        compte = {}
        for pg in doc:
            vus = set()
            for b in pg.get_text("dict")["blocks"]:
                if b["type"] != 0 or b["bbox"][1] >= 0.1 * pg.rect.height:
                    continue
                spans = [s for l in b["lines"] for s in l["spans"] if s["text"].strip()]
                if spans and max(s["size"] for s in spans) <= 12:
                    vus.add(" ".join(" ".join(s["text"] for l in b["lines"] for s in l["spans"]).split()).lower())
            for t in vus:
                compte[t] = compte.get(t, 0) + 1
        bandeau = {t for t, n in compte.items() if n >= 0.3 * len(doc)}
        repetes |= bandeau

    # 1. contenu de chaque diapositive
    diapos = []
    for u in inv["unites"]:
        if u.get("fusionnee_dans") and doc:
            cible = next((v for v in inv["unites"] if v["id"] == u["fusionnee_dans"]), None)
            mw = lambda pg: set(re.findall(r"\w+", doc[pg - 1].get_text().lower()))
            if cible and mw(u["page"]) <= mw(cible["page"]):
                continue                                   # étape d'animation : la diapositive complète suit (texte repris tel quel)
        elif u.get("fusionnee_dans"):
            continue
        ech = u["taille"][0] / (doc[u["page"] - 1].rect.width if doc else u["taille"][0])
        figures = []
        for z in u["zones"]:
            if z["type"] not in ("figure", "tableau"):
                continue
            r = s["agent_images"].get(z["id"]) or {}
            if z.get("source_pptx") in ("tableau", "graphique", "smartart"):
                r = {"classe": "informative", "nature": z["source_pptx"], "legende": z.get("titre_natif"),
                     "tableau_md": z.get("tableau_md_natif"), "texte_figure": z.get("texte_figure_natif")}
            if r.get("classe") == "decorative" or not r:
                continue
            figures.append({"zone": z, "r": r})
        # défaut D19 : une figure contenue (≥ 80 % de sa surface) dans une autre figure retenue de la même
        # diapositive est déjà décrite par celle-ci : on ne la décrit pas une seconde fois
        def surface(b):
            return max(0, b[2] - b[0]) * max(0, b[3] - b[1])

        def dedans(a, b):
            i = [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]
            return surface(a) > 0 and surface(i) >= 0.8 * surface(a)
        gardees = []
        for f in sorted(figures, key=lambda f: -surface(f["zone"]["bbox"])):
            if not any(dedans(f["zone"]["bbox"], g["zone"]["bbox"]) for g in gardees):
                gardees.append(f)
        figures = [f for f in figures if any(f is g for g in gardees)]
        for f in figures:                                  # structure d'organigramme / schéma : contrôle des libellés
            r = f["r"]
            f["structure"] = False
            if doc is not None and not pptx and not u.get("scannee") and r.get("nature") in NATURES_STRUCTURE and (r.get("texte_figure") or "").strip():
                natifs = mots_natifs_figure(doc[u["page"] - 1], f["zone"]["bbox"], ech)
                natifs = [j for j in natifs if j != str(u["page"])]  # numéro de diapo
                if natifs:
                    f["structure"] = True
                    f["ctrl"] = controle_structure(natifs, r["texte_figure"])
        exclus = [[v / ech for v in f["zone"]["bbox"]] for f in figures
                  if f["r"].get("nature") in NATURES_DONNEES or (f["structure"] and not f["ctrl"]["manquants"])]
        blocs = []
        if u.get("scannee"):                               # diapositive scannée : texte lu par l'Agent Texte
            for z in u["zones"]:
                r = s["agent_texte"].get(z["id"])
                if r and r["role"] != "retirer" and r.get("texte"):
                    blocs.append({"md": r["texte"], "titre": r["role"] == "titre", "taille": 0, "bbox": z["bbox"]})
        elif pptx:
            for z in u["zones"]:
                if z["type"] in ("titre", "texte") and not any(z["bbox"][0] >= e[0] * ech - 2 and z["bbox"][2] <= e[2] * ech + 2
                                                               and z["bbox"][1] >= e[1] * ech - 2 and z["bbox"][3] <= e[3] * ech + 2 for e in exclus):
                    blocs.append({"md": rendu_bloc(z["lignes"], logiques=True), "titre": z["type"] == "titre",
                                  "taille": z.get("taille_max", 0), "bbox": z["bbox"]})
        else:
            page = doc[u["page"] - 1]
            for b in ordre_lecture(blocs_pdf(page, exclus, repetes), page.rect.width):
                blocs.append({"md": rendu_bloc(b["lignes"]), "titre": False, "taille": b["taille"], "bbox": b["bbox"]})
            hauts = [b for b in blocs if b["bbox"][1] < 0.25 * page.rect.height
                     and len(re.findall(r"[A-Za-zÀ-ÿ]", b["md"])) >= 2]   # D19 : « .1 » d'un numéro de partie n'est pas un titre
            if hauts:                                      # titre = plus grande police du haut de la diapositive
                max(hauts, key=lambda b: b["taille"])["titre"] = True
            else:
                # défaut D19 : intercalaire (photo plein cadre, titre de partie en bas) : rien dans le quart
                # supérieur → le titre est le bloc écrit (≥ 2 lettres) de plus grande police, s'il est en ≥ 20 pt
                ecrits = [b for b in blocs if len(re.findall(r"[A-Za-zÀ-ÿ]", b["md"])) >= 2]
                if ecrits and max(b["taille"] for b in ecrits) >= 20:
                    max(ecrits, key=lambda b: b["taille"])["titre"] = True
        titre_b = next((b for b in blocs if b["titre"]), None)
        titre = " ".join(re.sub(r"\*\*", "", titre_b["md"]).split()) if titre_b else ""
        if not titre and doc is not None and not pptx and not u.get("scannee"):
            # défaut D19 (récidive 2026-10-20, diapo 21 UNIL/PwC) : le titre est dans une figure dont le texte
            # est rendu dans le callout ; il reste le titre de la diapositive (titre seulement, corps inchangé)
            page = doc[u["page"] - 1]
            hauts = [b for b in blocs_pdf(page, [], repetes) if b["bbox"][1] < 0.25 * page.rect.height
                     and len(re.findall(r"[A-Za-zÀ-ÿ]", " ".join(s["texte"] for l in b["lignes"] for s in l))) >= 2]
            if hauts:
                t = max(hauts, key=lambda b: b["taille"])
                titre = " ".join(re.sub(r"\*\*", "", rendu_bloc(t["lignes"])).split())
        corps = [b["md"] for b in blocs if b is not titre_b and b["md"].strip()]
        listes = []                                        # candidats « plan » : lignes de la diapositive
        lignes_txt = [re.sub(r"^\s*-\s*|\*\*", "", l).strip() for c in corps for l in c.split("\n") if l.strip()]
        if len(lignes_txt) >= 2:
            listes.append(lignes_txt)
        notes = next((z.get("texte_natif") for z in u["zones"] if z["type"] == "notes_orateur"), None)
        if doc is not None:
            dims = (doc[u["page"] - 1].rect.width, doc[u["page"] - 1].rect.height)
        else:
            dims = tuple(u["taille"])
        diapos.append({"u": u, "titre": titre, "corps": corps, "figures": figures, "listes": listes, "notes": notes,
                       "blocs": blocs, "dims": dims})

    return diapos, bandeau, doc


# ───────────────────────── structure de lecture (Agent Diapo) ─────────────────────────
# Le script lit une diapositive de haut en bas ; une mise en page en cartes, colonnes, étapes ou flèches se lit
# autrement. L'Agent Diapo regarde la diapositive et renvoie seulement l'ordre, les regroupements et le rôle des
# blocs (par leur identifiant) : il ne recopie jamais le texte, qui reste celui du fichier.
LOT_DIAPO = 6                                         # diapositives par lot


def ids_blocs(d):
    return {f"b{i + 1:02d}": b for i, b in enumerate(d["blocs"])}


def non_lineaire(d):
    """Mise en page non linéaire : au moins deux blocs côte à côte (même hauteur, à 3 % près, sans recouvrement
    horizontal), ou un bloc de 3 caractères au plus (numéro d'étape, de cercle). Diapositive de 3 blocs au moins."""
    if len(d["blocs"]) < 3:
        return False
    w, h = d["dims"]
    blocs = [b for b in d["blocs"] if b["md"].strip()]
    if any(len(re.sub(r"[\s*]", "", b["md"])) <= 3 and not b["titre"] for b in blocs):
        return True
    for a in blocs:
        for b in blocs:
            if a is b or a["titre"] or b["titre"]:
                continue
            if abs(a["bbox"][1] - b["bbox"][1]) <= 0.03 * h and (a["bbox"][2] <= b["bbox"][0] or b["bbox"][2] <= a["bbox"][0]):
                return True
    return False


def besoin_structure(d):
    """Diapositive envoyée à l'Agent Diapo : toute diapositive native non masquée d'au moins deux blocs ; l'agent
    y repère aussi les formules et les notions définies (chantier 2A). Une diapositive masquée n'y va que si sa
    mise en page est non linéaire (ancien déclencheur, pour ne pas faire revenir D26). Jamais une scannée."""
    if d["u"].get("scannee"):
        return False
    if d["u"].get("masquee"):
        return non_lineaire(d)
    return len(d["blocs"]) >= 2


def lots_diapo(travail, source, chemin_charte):
    """Crée les lots de l'Agent Diapo (après l'Agent Images : les cellules de tableaux en sont exclues)."""
    with open(chemin_charte, encoding="utf-8") as f:
        charte = yaml.safe_load(f)
    index_chemin = os.path.join(travail, "lots", "index.json")
    # relance : anciens lots remplacés ; les lots de l'Agent Formules dépendent de la sortie de l'Agent Diapo,
    # ils partent aussi (index filtré écrit avant de supprimer les dossiers)
    aval = ("agent_diapo", "agent_formules")
    with open(index_chemin, encoding="utf-8") as f:
        index = [x for x in json.load(f) if not os.path.basename(x).startswith(aval)]
    with open(index_chemin, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    for prefixe in aval:
        for ancien in glob.glob(os.path.join(travail, "lots", prefixe + "_*")):
            shutil.rmtree(ancien)
    inv, rejets, s = charger(travail)
    pptx = source.lower().endswith((".pptx", ".ppt"))
    diapos, _, _ = contenu_diapos(inv, rejets, s, source, pptx)
    choisies = [d for d in diapos if besoin_structure(d)]
    with open(os.path.join(ICI, "..", charte["agents"]["agent_diapo"]["instructions"]), encoding="utf-8") as f:
        regles = f.read()
    schema = json.dumps(charte["agents"]["agent_diapo"]["schema"], ensure_ascii=False, indent=1)
    for k in range(0, len(choisies), LOT_DIAPO):
        dossier = os.path.join(travail, "lots", f"agent_diapo_{k // LOT_DIAPO + 1:02d}")
        os.makedirs(os.path.join(dossier, "img"), exist_ok=True)
        entrees, blocs_lot = [], {}
        for d in choisies[k:k + LOT_DIAPO]:
            u, (w, h) = d["u"], d["dims"]
            img = Image.open(os.path.join(travail, u["image"]))
            if img.width > LARGEUR_PNG:
                img = img.resize((LARGEUR_PNG, round(img.height * LARGEUR_PNG / img.width)), Image.LANCZOS)
            img.convert("RGB").save(os.path.join(dossier, "img", f"{u['id']}.png"))
            liste = []
            for bid, b in ids_blocs(d).items():
                x0, y0, x1, y1 = b["bbox"]
                liste.append({"id": bid, "texte": b["md"], "position": f"x {100 * x0 / w:.0f}–{100 * x1 / w:.0f} %, y {100 * y0 / h:.0f}–{100 * y1 / h:.0f} %",
                              "taille": round(b["taille"], 1), "titre_probable": b["titre"]})
            blocs_lot[u["id"]] = [x["texte"] for x in liste]
            entrees.append((u["id"], u["page"], liste))
        lignes = [regles, "", "## Entrée de ce lot", ""]
        for uid, page, liste in entrees:
            lignes += [f"### Diapositive {uid} (page {page}) — image : img/{uid}.png", ""]
            lignes += ["- " + json.dumps(x, ensure_ascii=False) for x in liste] + [""]
        lignes += ["Les chemins d'images sont relatifs à ce dossier : " + os.path.abspath(dossier), "",
                   "## Schéma de sortie (JSON Schema)", "", "```json", schema, "```", "",
                   f"Écris ta réponse, et rien d'autre, dans : {os.path.abspath(os.path.join(dossier, 'sortie.json'))}"]
        with open(os.path.join(dossier, "consigne.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lignes))
        with open(os.path.join(dossier, "lot.json"), "w", encoding="utf-8") as f:
            json.dump({"agent": "agent_diapo", "zones": [e[0] for e in entrees], "blocs": blocs_lot}, f, ensure_ascii=False, indent=1)
        index.append(dossier)
    with open(index_chemin, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print(json.dumps({"diapositives_a_structurer": [d["u"]["page"] for d in choisies],
                      "lots_diapo": (len(choisies) + LOT_DIAPO - 1) // LOT_DIAPO}, ensure_ascii=False))


LOT_FORMULES = 12                                     # formules par lot


def lots_formules(travail, source, chemin_charte):
    """Crée les lots de l'Agent Formules (après l'Agent Diapo) : un recadrage par élément `formule` d'une structure
    acceptée, identifié `<uid>-fNN`. Les blocs sont ceux de l'assemblage (mêmes fonctions), donc les mêmes
    identifiants. Écrit aussi `formules_diapos.json`. Retourne le nombre de formules."""
    with open(chemin_charte, encoding="utf-8") as f:
        charte = yaml.safe_load(f)
    index_chemin = os.path.join(travail, "lots", "index.json")
    with open(index_chemin, encoding="utf-8") as f:
        index = [x for x in json.load(f) if "agent_formules" not in os.path.basename(x)]
    with open(index_chemin, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    for ancien in glob.glob(os.path.join(travail, "lots", "agent_formules_*")):   # relance : anciens lots remplacés
        shutil.rmtree(ancien)
    inv, rejets, s = charger(travail)
    pptx = source.lower().endswith((".pptx", ".ppt"))
    diapos, _, doc = contenu_diapos(inv, rejets, s, source, pptx)
    sorties = s.get("agent_diapo", {})
    # structure acceptée par le garde-fou des mots ; sans sortie de l'Agent Formules, chaque formule est rendue comme
    # un paragraphe : une structure acceptée ainsi l'est aussi avec des formules acceptées (leurs blocs sortent des deux côtés)
    journal = appliquer_structure(diapos, sorties, travail)
    acceptees = {j["diapo"] for j in journal if j["statut"] == "structuree"}
    a_faire = []                                          # (diapositive, info de formule)
    for d in diapos:
        if d["u"]["id"] in acceptees:
            a_faire += [(d, f) for f in d.get("formules", []) if f["blocs"]]
    infos = {}
    for k in range(0, len(a_faire), LOT_FORMULES):
        dossier = os.path.join(travail, "lots", f"agent_formules_{k // LOT_FORMULES + 1:02d}")
        os.makedirs(os.path.join(dossier, "img"), exist_ok=True)
        entrees = []
        for d, f in a_faire[k:k + LOT_FORMULES]:
            u, blocs = d["u"], ids_blocs(d)
            x0 = min(blocs[i]["bbox"][0] for i in f["blocs"]); y0 = min(blocs[i]["bbox"][1] for i in f["blocs"])
            x1 = max(blocs[i]["bbox"][2] for i in f["blocs"]); y1 = max(blocs[i]["bbox"][3] for i in f["blocs"])
            ech = 1.0 if pptx else u["taille"][0] / doc[u["page"] - 1].rect.width
            x0, y0, x1, y1 = x0 * ech, y0 * ech, x1 * ech, y1 * ech
            with Image.open(os.path.join(travail, u["image"])) as img:
                dy, dx = max(0.15 * (y1 - y0), 16), 0.02 * img.width
                bbox = [max(0, round(x0 - dx)), max(0, round(y0 - dy)), min(img.width, round(x1 + dx)), min(img.height, round(y1 + dy))]
                preparer_agents.recadrer(img, bbox, os.path.join(dossier, "img", f"{f['id']}.png"), marge=0)
            r = sorties[u["id"]]
            sous_titres = [re.sub(r"\*\*", "", une_ligne(blocs[i]["md"])) for e in r["elements"] if e["role"] == "sous_titre"
                           for i in e.get("blocs") or []]
            entrees.append({"zone": f["id"], "image": f"img/{f['id']}.png", "texte": f["texte_origine"],
                            "contexte": "\n".join(x for x in [d["titre"]] + sous_titres if x)})
            infos[f["id"]] = {"uid": u["id"], "blocs": f["blocs"], "bbox_px": bbox}
        preparer_agents.consigne("agent_formules", charte, entrees, dossier)
        with open(os.path.join(dossier, "lot.json"), "w", encoding="utf-8") as fl:
            json.dump({"agent": "agent_formules", "zones": [e["zone"] for e in entrees]}, fl, ensure_ascii=False, indent=1)
        index.append(dossier)
    if doc is not None:
        doc.close()
    with open(index_chemin, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    with open(os.path.join(travail, "formules_diapos.json"), "w", encoding="utf-8") as f:
        json.dump(infos, f, ensure_ascii=False, indent=1)
    print(json.dumps({"formules": list(infos), "lots_formules": (len(a_faire) + LOT_FORMULES - 1) // LOT_FORMULES}, ensure_ascii=False))
    return len(a_faire)


def une_ligne(md):
    """Texte d'un bloc sur une seule ligne (cellule, item) : puces et retours à la ligne fondus, mots inchangés."""
    return " ".join(re.sub(r"^\s*-\s+", "", l).strip() for l in md.split("\n") if l.strip())


def lignes_cellule(md):
    """Bloc → lignes d'une cellule : chaque puce reste un élément (« • »), les lignes d'un même paragraphe sont jointes."""
    out = []
    for l in md.split("\n"):
        if not l.strip():
            continue
        m = re.match(r"^(\s*)-\s+(.*)$", l)
        if m:
            out.append(("◦ " if len(m.group(1)) >= 2 else "• ") + m.group(2).strip())
        elif out and not out[-1].startswith(("• ", "◦ ")):
            out[-1] += " " + l.strip()
        else:
            out.append(l.strip())
    return out


def cellule(ids, blocs):
    t = "<br>".join(x for i in ids for x in lignes_cellule(blocs[i]["md"]))
    return t.replace("|", "\\|")


def paragraphe(ids, blocs):
    """Blocs d'un même texte, dans l'ordre, mots inchangés : sur une ligne s'ils sont simples, sinon un par ligne."""
    mds = [blocs[i]["md"] for i in ids]
    simples = all("\n" not in m and not m.lstrip().startswith("- ") for m in mds)
    return " ".join(m.strip() for m in mds) if simples else "\n".join(mds)


def rendu_structure(elements, blocs, formules=None, titre_diapo="", uid=""):
    """Éléments de l'Agent Diapo → (titre, [paragraphes Markdown], [blocs retirés], [formules]).
    `formules` : sorties de l'Agent Formules par identifiant `<uid>-fNN` (rang de l'élément `formule` dans la
    diapositive). Une formule acceptée devient un encadré `[!success]` (LaTeX seul) ; refusée ou sans sortie,
    ses blocs sont rendus comme un `paragraphe`. Une notion (`concept`) entoure son texte d'un encadré `[!info]`."""
    titre, sortie, retires, infos = None, [], [], []
    texte_diapo = "\n".join([titre_diapo or ""] + [b["md"] for b in blocs.values()])
    for e in elements:
        r = e["role"]
        if r == "titre":
            titre = " ".join(re.sub(r"\*\*", "", une_ligne(blocs[i]["md"])) for i in e["blocs"])
        elif r == "retirer":
            retires += [{"bloc": i, "texte": blocs[i]["md"], "raison": e.get("raison")} for i in e["blocs"]]
        elif r in ("sous_titre", "paragraphe"):
            sortie.append(paragraphe(e["blocs"], blocs))
        elif r == "concept":
            nom = assemble.nom_verifie(e.get("nom"), texte_diapo, "Concept")
            sortie.append(callout("info", nom, paragraphe(e.get("blocs") or [], blocs)))
        elif r == "formule":
            fid = f"{uid}-f{len(infos) + 1:02d}"
            f = (formules or {}).get(fid)
            fb = e.get("blocs") or []
            origine = "\n".join(blocs[i]["md"] for i in fb)
            nom = assemble.nom_verifie(f.get("nom") if isinstance(f, dict) else None, texte_diapo, "Formule")
            encadre, raison = assemble.encadre_formule(nom, f, origine)
            infos.append({"id": fid, "blocs": list(fb), "accepte": encadre is not None, "raison": raison,
                          "nom": nom, "texte_origine": origine})
            if encadre is not None:
                sortie.append(encadre)
            elif fb:
                sortie.append(paragraphe(fb, blocs))
        elif r == "liste":
            # un item = tête (blocs d'une ligne) + sous-points (puces des blocs à plusieurs lignes), mots inchangés
            lignes = []
            for item in e["items"]:
                tete, sous = [], []
                for i in item:
                    ls = lignes_cellule(blocs[i]["md"])
                    if len(ls) == 1 and not ls[0].startswith(("• ", "◦ ")) and not sous:
                        tete.append(ls[0])
                    else:
                        sous += [re.sub(r"^[•◦] ", "", x) for x in ls]
                if tete:
                    lignes.append("- " + " ".join(tete))
                    lignes += ["  - " + x for x in sous]
                else:
                    lignes += ["- " + x for x in sous]
            sortie.append("\n".join(lignes))
        elif r == "grille":
            lignes = e["lignes"]
            n = max([len(l) for l in lignes] + [len(e.get("entete") or [])])
            entete = (e.get("entete") or []) + [[]] * (n - len(e.get("entete") or []))
            t = ["| " + " | ".join(cellule(c, blocs) for c in entete) + " |", "|" + "---|" * n]
            for l in lignes:
                l = l + [[]] * (n - len(l))
                t.append("| " + " | ".join(cellule(c, blocs) for c in l) + " |")
            sortie.append("\n".join(t))
    return titre, sortie, retires, infos


def mots_md(t):
    return sorted(re.findall(r"[^\W_]+", re.sub(r"<br>|\*\*", " ", t).lower()))


ENCADRE = re.compile(r"^> \[![\w-]+\]")
LIGNE_AJOUTEE = re.compile(r"^>\s*(\$\$.*\$\$|\$.*\$|!\[\[.*\]\])\s*$")


def texte_du_rendu(c):
    """Texte d'origine d'un paragraphe du rendu : pour un encadré ajouté (notion, formule), sans sa ligne de titre,
    sans les lignes LaTeX ou de capture et sans le préfixe `>` ; tout autre paragraphe est rendu tel quel."""
    if not ENCADRE.match(c):
        return c
    return "\n".join(re.sub(r"^>\s?", "", l) for l in c.split("\n")[1:] if not LIGNE_AJOUTEE.match(l))


def mots_du_rendu(corps):
    """Mots (multiensemble) du texte d'origine présent dans le rendu, découpés comme dans `mots_md`."""
    return Counter(mots_md(" ".join(texte_du_rendu(c) for c in corps)))


def appliquer_structure(diapos, sorties, travail, formules=None):
    """Remplace l'ordre du script par la structure de l'Agent Diapo quand elle est valable :
    mêmes blocs que le lot, chacun une fois, et mêmes mots (multiensemble) que les blocs non retirés.
    Les blocs d'une formule acceptée (remplacés par son LaTeX) sortent des deux côtés de la comparaison."""
    lots = {}
    for d in glob.glob(os.path.join(travail, "lots", "agent_diapo_*", "lot.json")):
        with open(d, encoding="utf-8") as f:
            lots.update(json.load(f)["blocs"])
    journal = []
    for d in diapos:
        uid = d["u"]["id"]
        r = sorties.get(uid)
        if not r:
            continue
        blocs = ids_blocs(d)
        if lots.get(uid) != [b["md"] for b in blocs.values()]:
            journal.append({"diapo": uid, "statut": "ignoree", "raison": "blocs différents de ceux du lot"})
            continue
        utilises = [i for e in r["elements"] for i in (e.get("blocs") or [])] \
            + [i for e in r["elements"] for it in (e.get("items") or []) for i in it] \
            + [i for e in r["elements"] for c in (e.get("entete") or []) for i in c] \
            + [i for e in r["elements"] for l in (e.get("lignes") or []) for c in l for i in c]
        if sorted(utilises) != sorted(blocs):
            journal.append({"diapo": uid, "statut": "ignoree", "raison": "blocs manquants ou en double"})
            continue
        titre, corps, retires, infos = rendu_structure(r["elements"], blocs, formules, d["titre"], uid)
        hors = {x["bloc"] for x in retires} | {i for f in infos if f["accepte"] for i in f["blocs"]}
        attendu = Counter(mots_md(" ".join(b["md"] for i, b in blocs.items() if i not in hors)))
        obtenu = mots_du_rendu(corps) + Counter(mots_md(titre or ""))
        if attendu != obtenu:
            journal.append({"diapo": uid, "statut": "ignoree", "raison": "mots différents après structure"})
            if infos:                                     # rendu linéaire gardé : ses formules restent à vérifier
                d["formules"] = [dict(f, accepte=False, raison="structure de la diapositive rejetée") for f in infos]
                journal[-1]["formules"] = d["formules"]
            continue
        if titre is None:                                 # pas de titre désigné : celui du script, retiré du corps
            tb = next((b for b in blocs.values() if b["titre"]), None)
            titre = d["titre"]
            if tb is not None:
                corps = [c for c in corps if c.strip() != tb["md"].strip()]
        d["titre"], d["corps"], d["formules"] = titre, corps, infos
        lignes_txt = [re.sub(r"^\s*-\s*|\*\*", "", l).strip() for c in corps for l in texte_du_rendu(c).split("\n")
                      if l.strip() and not l.startswith("|")]
        d["listes"] = [lignes_txt] if len(lignes_txt) >= 2 else []
        journal.append({"diapo": uid, "statut": "structuree", "retires": retires})
        if infos:
            journal[-1]["formules"] = infos
    if journal:
        with open(os.path.join(travail, "structure_diapos.json"), "w", encoding="utf-8") as f:
            json.dump(journal, f, ensure_ascii=False, indent=1)
    return journal


# ───────────────────────── programme principal ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("travail")
    ap.add_argument("source")
    ap.add_argument("--cours")
    ap.add_argument("--seance", type=int, default=1)
    ap.add_argument("--sigle")
    ap.add_argument("--deck", default="")
    ap.add_argument("--titre")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--semestre", default="A2026")
    ap.add_argument("--charte", default=os.path.join(ICI, "..", "charte.yaml"))
    a = ap.parse_args()
    charte = yaml.safe_load(open(a.charte, encoding="utf-8"))
    inv, rejets, s = charger(a.travail)
    pptx = a.source.lower().endswith((".pptx", ".ppt"))
    diapos, bandeau, doc = contenu_diapos(inv, rejets, s, a.source, pptx)
    appliquer_structure(diapos, s.get("agent_diapo", {}), a.travail, s.get("agent_formules", {}))

    # 2. nommage
    titre_doc = a.titre or next((d["titre"] for d in diapos if d["titre"]), None) or os.path.splitext(inv["source"])[0]
    titre_doc = re.sub(r'[\\/:*?"<>|#^\[\]]', "", titre_doc).strip()[:80]
    titre_yaml, titre_fic = titre_doc, titre_doc.rstrip(". ")
    sigle = a.sigle or "".join(m[0] for m in re.findall(r"[A-Za-zÀ-ÿ]+", titre_fic) if m[0].isupper())[:6] or "DOC"
    mode = "cours" if a.cours else "document"
    n = charte["nommage"][mode]
    champs = {"cours": a.cours, "nn": f"{a.seance:02d}", "titre": titre_fic, "sigle": sigle, "deck": a.deck}
    nom_note = n["note"].format(**champs)
    dossier_img = n["dossier_images"].format(**champs)
    prefixe = n["prefixe"].format(**champs).strip("-")
    racine = os.path.join(a.travail, "livraison", n["dossier"].format(**champs))
    os.makedirs(os.path.join(racine, dossier_img), exist_ok=True)

    # 3. plans → titres de parties
    les_plans = plans(diapos)
    parties = {}                                           # index de diapositive → [(niveau, intitulé)]
    def niveau_item(p, item):
        """D19 : dans un plan qui mêle intitulés sans numéro et intitulés numérotés (« 1 Enterprise value »),
        les intitulés numérotés sont les sous-parties de l'intitulé sans numéro qui les précède."""
        num = re.compile(r"^\W*\d+[.)]?\s")
        mixte = any(num.match(x) for x in p["items"]) and not num.match(p["items"][0])
        return p["niveau"] + (1 if mixte and num.match(item) else 0)

    for p in les_plans:
        for item, j in zip(p["items"], p["debuts"]):
            if j is not None:
                parties.setdefault(j, []).append((niveau_item(p, item), " ".join(item.split())))
    profondeur = max([niveau_item(p, x) for p in les_plans for x in p["items"]], default=0)
    niveau_partie = 0                                     # D19 : la diapo se place juste sous la partie en cours

    # 4. écriture
    yml = {k: (v.format(cours=a.cours, titre=titre_yaml, date_iso=a.date, semestre=a.semestre,
                        nom_fichier_source=re.sub(r"^[0-9a-f]{8}-", "", inv["source"])) if isinstance(v, str) else v)
           for k, v in charte["yaml"][mode].items()}
    md = ["---"] + [f"{k}: {v}" for k, v in yml.items()] + ["---", ""]
    if les_plans:
        lignes_plan = []
        for p in les_plans:
            for item, j in zip(p["items"], p["debuts"]):
                cible = " ".join(item.split())
                ancre = re.sub(r"[#|^\[\]]", "", cible)
                lignes_plan.append("  " * (niveau_item(p, item) - 1) + (f"- [[#{ancre}|{cible}]]" if j is not None
                                                                else f"- {cible} *(pas dans ce support)*"))
        sources = ", ".join(f"diapo {diapos[p['diapo']]['u']['page']}" for p in les_plans)
        md += [callout("abstract", f"Plan du support ({sources})", "\n".join(lignes_plan)), ""]
    rapport = {"diapositives": len(diapos), "plans": [{"diapo": diapos[p["diapo"]]["u"]["page"], "items": p["items"],
               "debuts": [diapos[j]["u"]["page"] if j is not None else None for j in p["debuts"]]} for p in les_plans],
               "figures_decrites": 0, "notes_orateur": 0, "masquees": 0, "bandeau_repete": sorted(bandeau), "controle_structure": [],
               "sorties_illisibles": s.get("illisibles", []),
               "formules": [{"id": f["id"], "diapo": d["u"]["page"], "accepte": f["accepte"], "a_verifier": f["raison"] or "",
                             "nom": f["nom"], "texte_origine": f["texte_origine"]} for d in diapos for f in d.get("formules", [])],
               "concepts": sum(c.startswith("> [!info] ") for d in diapos for c in d["corps"])}
    for i, d in enumerate(diapos):
        u = d["u"]
        for niv, intitule in parties.get(i, []):
            md += ["#" * niv + " " + intitule, ""]
            niveau_partie = niv
        niveau_diapo = "#" * (niveau_partie + 1 if niveau_partie else (2 if profondeur else 3))
        md += [f"{niveau_diapo} Diapo {u['page']} — {d['titre'] or '(sans titre)'}", ""]
        if u.get("masquee"):
            md += ["*(Diapositive masquée dans la présentation)*", ""]
        nom = f"{prefixe}_slide{u['page']:02d}.png"
        img = Image.open(os.path.join(a.travail, u["image"]))
        if img.width > LARGEUR_PNG:
            img = img.resize((LARGEUR_PNG, round(img.height * LARGEUR_PNG / img.width)), Image.LANCZOS)
        img.convert("RGB").save(os.path.join(racine, dossier_img, nom), optimize=True)
        md += [f"![[{nom}]]", ""]
        desc = []
        for f in d["figures"]:
            r, z = f["r"], f["zone"]
            nature = r.get("nature") or "figure"
            texte_natif_dedans = not pptx and not u.get("scannee") and nature not in NATURES_DONNEES and any(
                b for b in doc[u["page"] - 1].get_text("blocks", clip=[v / (u["taille"][0] / doc[u["page"] - 1].rect.width) for v in z["bbox"]]) if b[4].strip())
            if nature == "image_texte" and texte_natif_dedans:
                continue                                   # bandeau de texte : déjà dans le verbatim
            # un seul callout : « Description » en haut, puis la structure (arbre, schéma), le tableau ou le texte
            legende = " — ".join(x for x in (r.get("titre_document"), r.get("legende")) if x) or nature.capitalize().replace("_", " ")
            partie = [f"**Description** — {legende}"]
            if r.get("tableau_md"):
                partie += ["", "**Tableau**", "", r["tableau_md"]]
            if r.get("texte_figure") and (f.get("structure") or (not texte_natif_dedans and nature != "graphique")):   # graduations d'axes : bruit
                partie += ["", "**Structure**", "", r["texte_figure"]]
            if r.get("transcription") and not texte_natif_dedans:
                partie += ["", "**Texte**", "", r["transcription"]]
            if f.get("structure"):                       # contrôle C : libellés du PDF = libellés de la structure
                c = f["ctrl"]
                if c["en_trop"]:                       # mot dessiné dans l'image (pas du texte PDF) : confirmé par OCR → pas d'alerte
                    lus = mots_ocr_figure(os.path.join(a.travail, u["image"]), z["bbox"])
                    c["en_trop_ocr"] = [m for m in c["en_trop"] if sans_accent(m) in lus]
                    c["en_trop"] = [m for m in c["en_trop"] if sans_accent(m) not in lus]
                rapport["controle_structure"].append({"diapo": u["page"], "zone": z["id"], "manquants": c["manquants"], "en_trop": c["en_trop"], "lus_ocr": c.get("en_trop_ocr", [])})
                if c["manquants"]:
                    partie += ["", "⚠ À vérifier sur l'image : mots du PDF absents de la structure : " + ", ".join(sorted(set(c["manquants"])))]
                if c["en_trop"]:
                    partie += ["", "⚠ À vérifier sur l'image : mots de la structure absents du PDF : " + ", ".join(sorted(set(c["en_trop"])))]
            desc.append("\n".join(partie))
        if desc:
            titre_c = "Graphiques et tableaux" + (" (lus dans le PowerPoint)" if pptx else "")
            md += [callout("abstract", titre_c, "\n\n".join(desc)).replace("> [!abstract]", "> [!abstract]-", 1), ""]
            rapport["figures_decrites"] += len(desc)
        for c in d["corps"]:
            md += [c, ""]
        if d["notes"]:
            md += [callout("note", "Notes de l'orateur", d["notes"]).replace("> [!note]", "> [!note]-", 1), ""]
            rapport["notes_orateur"] += 1
    texte = re.sub(r"\n{3,}", "\n\n", "\n".join(md)).rstrip() + "\n"
    open(os.path.join(racine, nom_note), "w", encoding="utf-8").write(texte)
    chemin_zip = os.path.join(a.travail, "livraison", os.path.splitext(nom_note)[0] + ".zip")
    with zipfile.ZipFile(chemin_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, _, fichiers in os.walk(racine):
            for fi in fichiers:
                p = os.path.join(base, fi)
                zf.write(p, os.path.relpath(p, racine))   # note et dossier d'images à la racine du ZIP
    rapport.update({"note": nom_note, "dossier": os.path.basename(racine), "dossier_images": dossier_img, "zip": os.path.basename(chemin_zip)})
    json.dump(rapport, open(os.path.join(a.travail, "livraison", "rapport_slides.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in rapport.items() if k != "plans"}, ensure_ascii=False))
    for p in rapport["plans"]:
        print("plan diapo", p["diapo"], list(zip(p["items"], p["debuts"])))


def garder_lots(travail):
    """Mode diapositives : seuls les lots utiles restent dans lots/index.json — Agent Images toujours,
    Agent Texte et Agent Manuscrit seulement pour des diapositives scannées."""
    inv = json.load(open(os.path.join(travail, "inventaire.json"), encoding="utf-8"))
    scan = any(u.get("scannee") for u in inv["unites"])
    chemin = os.path.join(travail, "lots", "index.json")
    index = json.load(open(chemin, encoding="utf-8"))
    garde = [d for d in index if "agent_images" in d or (scan and ("agent_texte" in d or "agent_manuscrit" in d))]
    json.dump(garde, open(chemin, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"lots_a_lancer": [os.path.basename(d) for d in garde]}, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--detecter":
        print(json.dumps({"diaporama": est_diaporama(sys.argv[2])}))
    elif len(sys.argv) >= 2 and sys.argv[1] == "--lots":
        garder_lots(sys.argv[2])
    elif len(sys.argv) >= 2 and sys.argv[1] == "--lots-diapo":
        lots_diapo(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else os.path.join(ICI, "..", "charte.yaml"))
    elif len(sys.argv) >= 2 and sys.argv[1] == "--lots-formules":
        lots_formules(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else os.path.join(ICI, "..", "charte.yaml"))
    else:
        main()
