#!/usr/bin/env python3
"""inventaire_pptx.py — Étape 2, branche PPTX (aucun LLM).

1. Rendu : PPTX → PDF par LibreOffice (diapositives masquées incluses), puis inventaire PDF habituel
   (mise en page, figures, carte d'ordre, retraits).
2. Enrichissement depuis le fichier PowerPoint lui-même, sans aucune lecture visuelle :
   - tableaux natifs → tableau Markdown exact (texte des cellules) ;
   - graphiques natifs → tableau des données (catégories × séries) ;
   - SmartArt → texte lu dans ppt/diagrams/dataN.xml ;
   - notes de l'orateur → zone « notes_orateur », recopiée telle quelle ;
   - diapositive masquée → signalée.

Usage : python3 inventaire_pptx.py presentation.pptx dossier_sortie [charte.yaml]
"""
import json
import os
import re
import shutil
import subprocess
import sys

from lxml import etree
from pptx import Presentation
from pptx.util import Emu

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import inventaire_pdf  # noqa: E402

NS_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def vers_pdf(pptx, dossier):
    os.makedirs(dossier, exist_ok=True)
    filtre = 'pdf:impress_pdf_Export:{"ExportHiddenSlides":{"type":"boolean","value":"true"},' \
             '"ExportNotesPages":{"type":"boolean","value":"false"}}'
    subprocess.run(["soffice", "--headless", "--convert-to", filtre, "--outdir", dossier, pptx],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    pdf = os.path.join(dossier, os.path.splitext(os.path.basename(pptx))[0] + ".pdf")
    if not os.path.exists(pdf):
        raise RuntimeError("conversion LibreOffice échouée")
    return pdf


def cellule(t):
    return " ".join(t.split()).replace("|", "\\|")


def tableau_md(lignes):
    if not lignes:
        return None
    n = max(len(l) for l in lignes)
    lignes = [l + [""] * (n - len(l)) for l in lignes]
    out = ["| " + " | ".join(lignes[0]) + " |", "|" + "---|" * n]
    out += ["| " + " | ".join(l) + " |" for l in lignes[1:]]
    return "\n".join(out)


def donnees_graphique(chart):
    try:
        plot = chart.plots[0]
        cats = [str(c) for c in plot.categories]
        series = list(plot.series)
        lignes = [[""] + [cellule(s.name or f"Série {i + 1}") for i, s in enumerate(series)]]
        for k, c in enumerate(cats):
            lignes.append([cellule(c)] + [("" if s.values[k] is None else f"{s.values[k]:g}") for s in series])
        titre = chart.chart_title.text_frame.text if chart.has_title else None
        return tableau_md(lignes), titre
    except Exception:          # graphique d'un type non lisible : la capture reste la référence
        return None, None


def texte_smartart(forme, diapo):
    """Le texte d'un SmartArt n'est pas dans la diapositive mais dans ppt/diagrams/dataN.xml."""
    xml = etree.tostring(forme._element).decode()
    m = re.search(r'r:dm="(rId\d+)"', xml)
    if not m:
        return None
    try:
        part = diapo.part.related_part(m.group(1))
        racine = etree.fromstring(part.blob)
        textes = ["".join(t.text or "" for t in p.iter(NS_A + "t")) for p in racine.iter(NS_A + "p")]
        return "\n".join(f"- {t.strip()}" for t in textes if t.strip()) or None
    except Exception:
        return None


NS_P = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
PLACEHOLDERS_RETIRES = ("SLIDE_NUMBER", "FOOTER", "DATE")


def cartes(zones):
    """Cartes répétées (chiffre clé + libellé + précision, côte à côte) : les formes empilées d'une même
    colonne sont une seule carte. On ne fusionne que si le même empilement se répète dans au moins
    deux colonnes, pour ne pas souder un intertitre à son paragraphe."""
    pres = lambda a, b, tol: abs(a - b) <= tol
    libres = [z for z in zones if z["type"] == "texte"]
    libres.sort(key=lambda z: (z["bbox"][0], z["bbox"][1]))
    piles, vus = [], set()
    for z in libres:
        if id(z) in vus:
            continue
        pile = [z]
        vus.add(id(z))
        for y in libres:
            d = pile[-1]["bbox"]
            h = max(1, d[3] - d[1])
            if id(y) not in vus and pres(y["bbox"][0], d[0], 4) and pres(y["bbox"][2], d[2], 4) \
                    and -4 <= y["bbox"][1] - d[3] <= 0.5 * h:
                pile.append(y)
                vus.add(id(y))
        if len(pile) >= 2:
            piles.append(pile)
    signature = lambda p: [round(z["bbox"][1] / 8) for z in p]
    gardees = [p for p in piles if sum(signature(q) == signature(p) for q in piles) >= 2]
    for pile in gardees:
        tete = pile[0]
        for z in pile[1:]:
            tete["lignes"] += z["lignes"]
            tete["bbox"] = [min(tete["bbox"][0], z["bbox"][0]), tete["bbox"][1], max(tete["bbox"][2], z["bbox"][2]), z["bbox"][3]]
            tete["taille_max"] = max(tete["taille_max"], z["taille_max"])
            zones.remove(z)
        tete["texte_natif"] = "\n".join("".join(sp["texte"] for sp in l) for l in tete["lignes"])
        tete["carte"] = True
    return zones


def zones_texte_pptx(diapo, ech, rejets, uid):
    """Texte lu directement dans les formes PowerPoint : une zone par forme, une ligne par paragraphe,
    gras et puces d'origine. Exact, sans passer par le rendu PDF."""
    zones = []

    def parcourir(formes):
        for f in formes:
            if f.shape_type is not None and "GROUP" in str(f.shape_type):
                continue                                   # un groupe est capturé comme figure
            if not getattr(f, "has_text_frame", False) or not f.has_text_frame or f.left is None:
                continue
            boite = [int(f.left * ech), int(f.top * ech), int((f.left + f.width) * ech), int((f.top + f.height) * ech)]
            if f.is_placeholder and any(k in str(f.placeholder_format.type) for k in PLACEHOLDERS_RETIRES):
                rejets.append({"unite": uid, "bbox": boite, "raison": "numero_pied_date", "texte": f.text_frame.text[:80]})
                continue
            lignes, taille_max = [], 0
            for para in f.text_frame.paragraphs:
                runs = [r for r in para.runs if r.text]
                if not runs:
                    continue
                ppr = para._p.pPr
                puce = ppr is not None and (ppr.find(NS_P + "buChar") is not None or ppr.find(NS_P + "buAutoNum") is not None)
                if puce:   # puce sur sa propre « ligne » : le moteur de rendu natif sait la traiter
                    lignes.append([{"texte": ("–" if para.level else "•"), "gras": False, "taille": 0}])
                spans = []
                for el in para._p:
                    if el.tag == NS_P + "br":                 # saut de ligne manuel dans le paragraphe
                        if spans:
                            lignes.append(spans)
                        spans = []
                        continue
                    if el.tag != NS_P + "r":
                        continue
                    r = next(x for x in runs + list(para.runs) if x._r is el) if any(x._r is el for x in para.runs) else None
                    if r is None or not r.text:
                        continue
                    taille = r.font.size.pt if r.font.size else 0
                    taille_max = max(taille_max, taille)
                    spans.append({"texte": r.text, "gras": bool(r.font.bold), "taille": taille})
                if spans:
                    lignes.append(spans)
            if not lignes:
                continue
            titre = f.is_placeholder and "TITLE" in str(f.placeholder_format.type)
            zones.append({"bbox": boite, "type": "titre" if titre else "texte", "lignes": lignes,
                          "taille_max": taille_max, "lignes_logiques": True,
                          "texte_natif": "\n".join("".join(sp["texte"] for sp in l) for l in lignes)})
    parcourir(diapo.shapes)
    zones = cartes(zones)
    # sans placeholder de titre : la plus grande police en haut de la diapositive est le titre
    if zones and not any(z["type"] == "titre" for z in zones):
        haut = [z for z in zones if z["bbox"][1] < 0.2 * max(zz["bbox"][3] for zz in zones)]
        if haut:
            max(haut, key=lambda z: z["taille_max"])["type"] = "titre"
    return zones


def zones_texte_pdf(page, echelle, exclues):
    """Blocs de texte de la page rendue, hors emprise des tableaux / graphiques / images natifs.
    Dans un PPTX, les rectangles colorés sont de la mise en forme, pas des figures : leur texte reste du texte."""
    zones, _ = inventaire_pdf.zones_natives(page, echelle)
    return [z for z in zones if not any(inventaire_pdf.dans(z, b, 0.5) for b in exclues)]


def main(pptx, sortie, chemin_charte=None):
    import pymupdf
    pdf = vers_pdf(pptx, os.path.join(sortie, "_rendu"))
    inventaire_pdf.main(pdf, sortie, chemin_charte)
    doc = pymupdf.open(pdf)
    chemin_inv = os.path.join(sortie, "inventaire.json")
    inv = json.load(open(chemin_inv, encoding="utf-8"))
    inv["source"] = os.path.basename(pptx)
    prs = Presentation(pptx)
    largeur_emu = prs.slide_width
    par_id = {u["id"]: u for u in inv["unites"]}
    rejets_pptx = []                 # le texte vient des formes : les retraits du rendu PDF ne s'appliquent pas
    enrich = {"tableaux_natifs": 0, "graphiques_natifs": 0, "smartart": 0, "notes": 0, "masquees": 0}

    for i, diapo in enumerate(prs.slides, 1):
        u = par_id.get(f"p{i:02d}")
        if not u:
            continue
        ech = u["taille"][0] / largeur_emu                  # EMU → pixels de l'image de l'unité
        if diapo._element.get("show") == "0":
            u["masquee"] = True
            enrich["masquees"] += 1
        nouvelles = []
        for forme in diapo.shapes:
            if forme.left is None or forme.width is None:
                continue
            boite = [int(forme.left * ech), int(forme.top * ech),
                     int((forme.left + forme.width) * ech), int((forme.top + forme.height) * ech)]
            zone = None
            if forme.has_table:
                lignes = [[cellule(c.text) for c in r.cells] for r in forme.table.rows]
                zone = {"bbox": boite, "type": "figure", "source_pptx": "tableau", "tableau_md_natif": tableau_md(lignes)}
                enrich["tableaux_natifs"] += 1
            elif getattr(forme, "has_chart", False) and forme.has_chart:
                md, titre = donnees_graphique(forme.chart)
                zone = {"bbox": boite, "type": "figure", "source_pptx": "graphique", "tableau_md_natif": md, "titre_natif": titre}
                enrich["graphiques_natifs"] += 1
            elif "dgm" in etree.tostring(forme._element).decode()[:4000]:
                zone = {"bbox": boite, "type": "figure", "source_pptx": "smartart", "texte_figure_natif": texte_smartart(forme, diapo)}
                enrich["smartart"] += 1
            if zone:
                nouvelles.append(zone)
        for forme in diapo.shapes:                    # images insérées (photos, schémas collés)
            if forme.shape_type is not None and "PICTURE" in str(forme.shape_type) and forme.width:
                nouvelles.append({"bbox": [int(forme.left * ech), int(forme.top * ech), int((forme.left + forme.width) * ech),
                                           int((forme.top + forme.height) * ech)], "type": "figure", "source_pptx": "image"})
            elif forme.shape_type is not None and "GROUP" in str(forme.shape_type) and forme.width:
                nouvelles.append({"bbox": [int(forme.left * ech), int(forme.top * ech), int((forme.left + forme.width) * ech),
                                           int((forme.top + forme.height) * ech)], "type": "figure", "source_pptx": "groupe"})
        # reconstruction : texte de la page rendue + figures natives (pas de détection vectorielle en PPTX)
        textes = zones_texte_pptx(diapo, ech, rejets_pptx, u["id"])
        textes = [z for z in textes if not any(inventaire_pdf.dans(z, n["bbox"], 0.5) for n in nouvelles)]
        zones = textes + nouvelles
        u["zones"] = []
        for k, z in enumerate(inventaire_pdf.ordonner(zones, u["taille"][0], rangs=True), 1):
            z["id"], z["ordre"] = f"{u['id']}-z{k:02d}", k
            u["zones"].append(z)
        if diapo.has_notes_slide:
            notes = diapo.notes_slide.notes_text_frame.text.strip()
            if notes:
                k = len(u["zones"]) + 1
                u["zones"].append({"id": f"{u['id']}-z{k:02d}", "ordre": k, "type": "notes_orateur",
                                   "bbox": [0, u["taille"][1], u["taille"][0], u["taille"][1]], "texte_natif": notes})
                enrich["notes"] += 1

    import imagehash
    for a_, b_ in zip(inv["unites"], inv["unites"][1:]):
        ta = inventaire_pdf.normaliser(" ".join(z.get("texte_natif", "") or "" for z in a_["zones"] if z["type"] != "notes_orateur"))
        tb = inventaire_pdf.normaliser(" ".join(z.get("texte_natif", "") or "" for z in b_["zones"] if z["type"] != "notes_orateur"))
        proche = imagehash.hex_to_hash(a_["phash"]) - imagehash.hex_to_hash(b_["phash"]) <= 12
        if ta and ta in tb and proche and not a_.get("fusionnee_dans"):
            a_["fusionnee_dans"] = b_["id"]
            enrich.setdefault("diapositives_fusionnees", []).append(f"{a_['id']}→{b_['id']}")
    inv["resume"]["pptx"] = enrich
    json.dump(inv, open(chemin_inv, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(rejets_pptx, open(os.path.join(sortie, "rejets.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    doc.close()
    shutil.rmtree(os.path.join(sortie, "_rendu"), ignore_errors=True)
    print(json.dumps(inv["resume"], ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
