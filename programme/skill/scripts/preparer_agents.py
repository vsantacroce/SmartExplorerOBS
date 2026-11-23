#!/usr/bin/env python3
"""preparer_agents.py — Étape 3 (préparation). Aucun LLM.

À partir de l'inventaire, découpe le travail en lots pour chaque agent et écrit, par lot :
  <travail>/lots/<agent>_<nn>/consigne.md   instructions de l'agent + schéma + liste des zones
  <travail>/lots/<agent>_<nn>/lot.json      la même liste, lisible par les scripts
  <travail>/lots/<agent>_<nn>/img/…png      recadrages des zones (et images d'unités pour le manuscrit)
Le sous-agent lit consigne.md, regarde les images, écrit <lot>/sortie.json.

Usage : python3 preparer_agents.py dossier_travail [charte.yaml]
        python3 preparer_agents.py --formules dossier_travail [charte.yaml]
          (mode document, après validation de l'Agent Texte : un lot `agent_formules` par groupe de 12 zones
           marquées `callout: formule` ; les anciens lots `agent_formules` sont remplacés)
"""
import glob
import json
import os
import shutil
import sys

import yaml
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.join(ICI, "..")

LOTS = {                       # taille des lots : nombre d'unités (pages) ou de zones par sous-agent
    "agent_texte": {"par": "unite", "taille": 2, "taille_natif": 10},   # natif : structure seulement, lots plus gros
    "agent_manuscrit": {"par": "unite", "taille": 3},
    "agent_images": {"par": "zone", "taille": 12},
    "agent_formules": {"par": "zone", "taille": 12},
}


def recadrer(img, bbox, chemin, marge=8):
    x0, y0, x1, y1 = bbox
    img.crop((max(0, x0 - marge), max(0, y0 - marge), min(img.width, x1 + marge), min(img.height, y1 + marge))).save(chemin)


def consigne(agent, charte, entrees, dossier):
    with open(os.path.join(RACINE, charte["agents"][agent]["instructions"]), encoding="utf-8") as f:
        regles = f.read()
    schema = json.dumps(charte["agents"][agent]["schema"], ensure_ascii=False, indent=1)
    lignes = [regles, "", "## Entrée de ce lot", ""]
    for e in entrees:
        lignes.append("- " + json.dumps(e, ensure_ascii=False))
    lignes += ["", "Les chemins d'images sont relatifs à ce dossier : " + os.path.abspath(dossier),
               "", "## Schéma de sortie (JSON Schema)", "", "```json", schema, "```", "",
               f"Écris ta réponse, et rien d'autre, dans : {os.path.abspath(os.path.join(dossier, 'sortie.json'))}"]
    with open(os.path.join(dossier, "consigne.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))


def main(travail, chemin_charte=None):
    with open(chemin_charte or os.path.join(RACINE, "charte.yaml"), encoding="utf-8") as f:
        charte = yaml.safe_load(f)
    with open(os.path.join(travail, "inventaire.json"), encoding="utf-8") as f:
        inv = json.load(f)
    unites = [u for u in inv["unites"] if not u.get("fusionnee_dans")]

    # répartition des zones par agent
    texte, images, formules, manuscrit = [], [], [], []
    for u in unites:
        img = Image.open(os.path.join(travail, u["image"]))
        for z in u["zones"]:
            if z["type"] in ("titre", "texte"):
                texte.append((u, img, z))
            elif z["type"] in ("figure", "tableau"):
                if z.get("source_pptx") in ("tableau", "graphique", "smartart"):
                    continue                 # données lues dans le PowerPoint : aucun jugement nécessaire
                images.append((u, img, z))
            elif z["type"] == "formule":
                formules.append((u, img, z))
        if u["scannee"]:
            manuscrit.append(u)        # toute page scannée peut porter des marques au stylo

    os.makedirs(os.path.join(travail, "lots"), exist_ok=True)
    index = []

    def nouveau_lot(agent, n):
        d = os.path.join(travail, "lots", f"{agent}_{n:02d}")
        os.makedirs(os.path.join(d, "img"), exist_ok=True)
        return d

    # Agent Texte : par lots d'unités
    par_unite = {}
    for u, img, z in texte:
        par_unite.setdefault(u["id"], []).append((u, img, z))
    ids = list(par_unite)
    groupes, courant = [], []
    for uid in ids:                  # lots homogènes : pages scannées par 2, pages natives par 10
        scan = par_unite[uid][0][0]["scannee"]
        limite = LOTS["agent_texte"]["taille"] if scan else LOTS["agent_texte"]["taille_natif"]
        if courant and (len(courant) >= limite or par_unite[courant[0]][0][0]["scannee"] != scan):
            groupes.append(courant)
            courant = []
        courant.append(uid)
    if courant:
        groupes.append(courant)
    for n, groupe in enumerate(groupes, 1):
        d = nouveau_lot("agent_texte", n)
        entrees = []
        for uid in groupe:
            u0 = par_unite[uid][0][0]
            if not u0["scannee"]:        # natif : une vue de la page entière suffit pour juger la hiérarchie
                vue = f"img/{uid}.png"
                Image.open(os.path.join(travail, u0["image"])).save(os.path.join(d, vue))
                entrees.append({"page": uid, "vue_de_la_page": vue})
            for u, img, z in par_unite[uid]:
                if u["scannee"]:
                    crop = f"img/{z['id']}.png"
                    recadrer(img, z["bbox"], os.path.join(d, crop))
                    entrees.append({"zone": z["id"], "source": "vision", "image": crop,
                                    "indice_ocr": (z.get("texte_ocr") or "")[:400]})   # aide de lecture, pas une source
                else:
                    entrees.append({"zone": z["id"], "source": "natif", "texte_natif": z.get("texte_natif"),
                                    "taille_police_max": max((sp["taille"] for l in z.get("lignes", []) for sp in l), default=None)})
        consigne("agent_texte", charte, entrees, d)
        json.dump({"agent": "agent_texte", "zones": [e["zone"] for e in entrees if "zone" in e]}, open(os.path.join(d, "lot.json"), "w"), ensure_ascii=False)
        index.append(d)

    # Agents Images et Formules : par lots de zones
    for agent, liste in (("agent_images", images), ("agent_formules", formules)):
        t = LOTS[agent]["taille"]
        for n, debut in enumerate(range(0, len(liste), t), 1):
            d = nouveau_lot(agent, n)
            entrees = []
            for u, img, z in liste[debut:debut + t]:
                crop = f"img/{z['id']}.png"
                recadrer(img, z["bbox"], os.path.join(d, crop), marge=0)
                entrees.append({"zone": z["id"], "image": crop})
            consigne(agent, charte, entrees, d)
            json.dump({"agent": agent, "zones": [e["zone"] for e in entrees]}, open(os.path.join(d, "lot.json"), "w"), ensure_ascii=False)
            index.append(d)

    # Agent Manuscrit : page entière + zones de texte voisines (pour désigner la cible)
    t = LOTS["agent_manuscrit"]["taille"]
    for n, debut in enumerate(range(0, len(manuscrit), t), 1):
        d = nouveau_lot("agent_manuscrit", n)
        entrees, unites_lot = [], []
        for u in manuscrit[debut:debut + t]:
            chemin = f"img/{u['id']}.png"
            Image.open(os.path.join(travail, u["image"])).save(os.path.join(d, chemin))
            entrees.append({"unite": u["id"], "image_page": chemin,
                            "zones_texte": [{"zone": z["id"], "bbox": z["bbox"], "indice_ocr": (z.get("texte_ocr") or "")[:160]}
                                            for z in u["zones"] if z["type"] in ("texte", "titre")],
                            "indices_marge": [{"bbox": z["bbox"], "ocr": z.get("texte_ocr")} for z in u["zones"] if z["type"] == "marge"]})
            unites_lot.append(u["id"])
        consigne("agent_manuscrit", charte, entrees, d)
        json.dump({"agent": "agent_manuscrit", "unites": unites_lot}, open(os.path.join(d, "lot.json"), "w"), ensure_ascii=False)
        index.append(d)

    with open(os.path.join(travail, "lots", "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print(json.dumps({os.path.basename(d): len(json.load(open(os.path.join(d, "lot.json"))).get("zones") or
                                               json.load(open(os.path.join(d, "lot.json")))["unites"]) for d in index}, ensure_ascii=False))


ROLES_SANS_ENCADRE = ("titre", "grille", "note_bas_de_page", "liste", "plan", "legende")   # rendus avant l'encadré dans assemble.py


def lots_formules(travail, chemin_charte=None):
    """Mode document : lots de l'Agent Formules à partir des sorties de l'Agent Texte (lues comme `assemble.charger`).
    Une entrée par zone dont la sortie porte `callout.type == "formule"` : recadrage de la zone (marge 8), texte natif
    de la zone (ou texte lu par l'Agent Texte sur une page scannée), titre le plus proche avant elle comme contexte.
    Identifiant = identifiant de la zone. Retourne le nombre de formules."""
    from assemble import charger              # import tardif : assemble_slides importe ce module
    with open(chemin_charte or os.path.join(RACINE, "charte.yaml"), encoding="utf-8") as f:
        charte = yaml.safe_load(f)
    index_chemin = os.path.join(travail, "lots", "index.json")
    with open(index_chemin, encoding="utf-8") as f:
        index = [x for x in json.load(f) if not os.path.basename(x).startswith("agent_formules")]
    with open(index_chemin, "w", encoding="utf-8") as f:       # index filtré écrit avant de supprimer les dossiers
        json.dump(index, f, ensure_ascii=False, indent=1)
    for ancien in glob.glob(os.path.join(travail, "lots", "agent_formules_*")):   # relance : anciens lots remplacés
        shutil.rmtree(ancien)
    inv, _, s = charger(travail)
    a_faire, contexte = [], ""                                   # (unité, zone, texte, contexte)
    for u in inv["unites"]:
        if u.get("fusionnee_dans"):
            continue
        for z in u["zones"]:
            r = s["agent_texte"].get(z["id"]) if z["type"] in ("titre", "texte") else None
            if not r or r["role"] == "retirer":
                continue
            texte = (r.get("texte") if r["source"] == "vision" else z.get("texte_natif")) or ""
            if r["role"] == "titre":
                contexte = " ".join(texte.replace("**", "").split())
            elif (r.get("callout") or {}).get("type") == "formule" and r["role"] not in ROLES_SANS_ENCADRE:
                a_faire.append((u, z, texte, contexte))
    t = LOTS["agent_formules"]["taille"]
    for n, debut in enumerate(range(0, len(a_faire), t), 1):
        d = os.path.join(travail, "lots", f"agent_formules_{n:02d}")
        os.makedirs(os.path.join(d, "img"), exist_ok=True)
        entrees = []
        for u, z, texte, ctx in a_faire[debut:debut + t]:
            crop = f"img/{z['id']}.png"
            with Image.open(os.path.join(travail, u["image"])) as img:
                recadrer(img, z["bbox"], os.path.join(d, crop))
            entrees.append({"zone": z["id"], "image": crop, "texte": texte, "contexte": ctx})
        consigne("agent_formules", charte, entrees, d)
        with open(os.path.join(d, "lot.json"), "w", encoding="utf-8") as f:
            json.dump({"agent": "agent_formules", "zones": [e["zone"] for e in entrees]}, f, ensure_ascii=False)
        index.append(d)
    with open(index_chemin, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print(json.dumps({"formules": len(a_faire), "lots_formules": (len(a_faire) + t - 1) // t}, ensure_ascii=False))
    return len(a_faire)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == "--formules":
        if len(sys.argv) < 3:
            sys.exit(__doc__)
        lots_formules(*sys.argv[2:4])
    else:
        main(*sys.argv[1:3])
