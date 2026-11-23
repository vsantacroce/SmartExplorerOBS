#!/usr/bin/env python3
"""controle_amont.py — Étape 3 bis (contrôle avant les agents). Aucun LLM.

Relit `inventaire.json` et refuse de laisser partir les agents si le découpage est manifestement mauvais.
Né du 2026-10-19 : deux séries de sous-agents avaient été lancées sur un inventaire cassé (pages
retournées à 180°, puis blocs OCR qui se chevauchent) — le défaut avait été découvert par les agents,
après coup, alors que l'inventaire portait déjà le signal.

Contrôles, par unité scannée :
  ocr_illisible        confiance OCR médiane < 40 — page retournée, à l'envers ou trop dégradée
  zones_chevauchantes  ≥ 3 paires de zones texte dont l'intersection couvre 30 % de la plus petite
  zones_fragmentees    ≥ 3 zones texte de moins de 4 mots collées horizontalement à une voisine
  zones_vides          zone texte sans aucun texte OCR

Écrit `<travail>/controle_amont.json` et une planche de vignettes par unité en alerte
(`<travail>/controle_amont/<unite>.png`) pour pouvoir regarder au lieu de supposer.
Sort en code 1 s'il y a au moins une alerte : dans ce cas, ne pas lancer les agents, corriger d'abord.

Usage : python3 controle_amont.py dossier_travail [--planches]
"""
import json
import os
import sys

import numpy as np
from PIL import Image

CONF_MIN = 40.0          # confiance OCR médiane en dessous de laquelle une unité est jugée illisible
RECOUVREMENT = 0.30      # part de la plus petite zone couverte par l'intersection
PAIRES_MAX = 2           # au-delà, le découpage de l'unité est considéré comme cassé
FRAGMENTS_MAX = 2


def aire(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def intersection(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def controler(unite):
    textes = [z for z in unite["zones"] if z["type"] in ("texte", "marge")]
    alertes = {}
    vides = [z["id"] for z in textes
             if not (z.get("texte_ocr") or "").strip() and not (z.get("texte_natif") or "").strip()]
    if vides:
        alertes["zones_vides"] = vides[:12]
    if not unite.get("scannee"):
        return alertes            # les défauts visés sont propres à l'OCR ; une page native a sa géométrie

    confs = [z["conf"] for z in textes if z.get("conf") is not None]
    if confs and float(np.median(confs)) < CONF_MIN:
        alertes["ocr_illisible"] = round(float(np.median(confs)), 1)

    paires = []
    for i, a in enumerate(textes):
        for b in textes[i + 1:]:
            petit = min(aire(a["bbox"]), aire(b["bbox"])) or 1
            if intersection(a["bbox"], b["bbox"]) / petit >= RECOUVREMENT:
                paires.append([a["id"], b["id"]])
    if len(paires) > PAIRES_MAX:
        alertes["zones_chevauchantes"] = paires[:12]

    fragments = []
    for a in textes:
        mots = (a.get("texte_ocr") or "").split()
        if len(mots) >= 4:
            continue
        h = a.get("hauteur_ligne") or 18
        for b in textes:
            if b is a:
                continue
            recouvre_y = min(a["bbox"][3], b["bbox"][3]) - max(a["bbox"][1], b["bbox"][1])
            ecart = max(a["bbox"][0] - b["bbox"][2], b["bbox"][0] - a["bbox"][2])
            if recouvre_y >= 0.6 * (a["bbox"][3] - a["bbox"][1]) and 0 <= ecart <= 2 * h:
                fragments.append(a["id"])
                break
    if len(fragments) > FRAGMENTS_MAX:
        alertes["zones_fragmentees"] = fragments[:12]

    return alertes


def planche(travail, unite, sortie):
    """Vignette de l'unité et des six premières zones texte : de quoi voir le problème en un coup d'œil."""
    chemin = os.path.join(travail, unite["image"])
    if not os.path.exists(chemin):
        return
    img = Image.open(chemin).convert("RGB")
    page = img.copy()
    page.thumbnail((700, 700))
    crops = []
    for z in [x for x in unite["zones"] if x["type"] == "texte"][:6]:
        c = img.crop([int(v) for v in z["bbox"]])
        if c.width < 5 or c.height < 5:
            continue
        c.thumbnail((640, 160))
        crops.append(c)
    largeur = max([page.width] + [c.width for c in crops]) + 20
    hauteur = page.height + sum(c.height + 10 for c in crops) + 20
    feuille = Image.new("RGB", (largeur, hauteur), "white")
    feuille.paste(page, (10, 10))
    y = page.height + 20
    for c in crops:
        feuille.paste(c, (10, y))
        y += c.height + 10
    feuille.save(sortie)


def main(travail, planches=False):
    inv = json.load(open(os.path.join(travail, "inventaire.json"), encoding="utf-8"))
    rapport, touchees = {}, []
    for u in inv["unites"]:
        a = controler(u)
        if a:
            rapport[u["id"]] = a
            touchees.append(u)
    if planches and touchees:
        dossier = os.path.join(travail, "controle_amont")
        os.makedirs(dossier, exist_ok=True)
        for u in touchees[:12]:
            planche(travail, u, os.path.join(dossier, u["id"] + ".png"))
    resume = {"unites": len(inv["unites"]), "unites_en_alerte": len(rapport),
              "motifs": sorted({m for a in rapport.values() for m in a}),
              "detail": rapport, "ok": not rapport}
    json.dump(resume, open(os.path.join(travail, "controle_amont.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in resume.items() if k != "detail"}, ensure_ascii=False))
    sys.exit(0 if resume["ok"] else 1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], "--planches" in sys.argv)
