#!/usr/bin/env python3
"""plan.py — repère le plan du document et prépare le lot de l'Agent Plan. Aucun LLM.

À lancer après la validation des sorties de l'Agent Texte (il faut connaître les titres).
Usage : python3 plan.py dossier_travail [charte.yaml]
Écrit <travail>/lots/agent_plan_01/{consigne.md, lot.json} si un plan est trouvé, sinon ne fait rien.
"""
import json
import os
import re
import sys

import yaml

ICI = os.path.dirname(os.path.abspath(__file__))
MOTS_PLAN = re.compile(r"^\W*(agenda|plan|sommaire|table des mati[eè]res|outline|contents|programme)\b", re.I)


def main(travail, chemin_charte=None):
    charte = yaml.safe_load(open(chemin_charte or os.path.join(ICI, "..", "charte.yaml"), encoding="utf-8"))
    inv = json.load(open(os.path.join(travail, "inventaire.json"), encoding="utf-8"))
    sorties = {}
    for d in json.load(open(os.path.join(travail, "lots", "index.json"), encoding="utf-8")):
        d = os.path.join(travail, "lots", os.path.basename(d))
        lot = json.load(open(os.path.join(d, "lot.json"), encoding="utf-8"))
        if lot["agent"] == "agent_texte" and os.path.exists(os.path.join(d, "sortie.json")):
            for z in json.load(open(os.path.join(d, "sortie.json"), encoding="utf-8"))["zones"]:
                sorties[z["zone"]] = z

    def texte(z):
        r = sorties.get(z["id"], {})
        return r.get("texte") or z.get("texte_natif") or ""

    unites = [u for u in inv["unites"] if not u.get("fusionnee_dans")]

    def lignes_de(zones):
        """Intitulés de premier niveau ; les sous-points (« – ») et les lignes coupées sont rattachés au précédent."""
        items, sous = [], False
        for y in zones:
            for l in texte(y).replace("*", "").split("\n"):
                brut = l.strip()
                if not brut:
                    continue
                if brut in "•▪◦●○■□·":
                    sous = False
                    continue
                if brut in "–-":
                    sous = True
                    continue
                if brut[:1] in "–-" and brut[1:2] == " ":
                    sous = True
                    continue
                if brut[:1] in "•▪◦●○■□·":
                    sous = False
                net = re.sub(r"^[\s•▪◦●○■□·\d.)]+", "", brut).strip()
                if sous or not net:
                    continue
                if items and net[:1].islower():
                    items[-1] += " " + net           # ligne visuelle coupée
                else:
                    items.append(net)
        return items

    # 1. par le contenu : zones marquées « plan » par l'Agent Texte (quel que soit le titre de la page)
    occurrences = []                        # (index d'unité, zones du plan) ; la 1re fait foi
    for i, u in enumerate(unites):
        zp = [z for z in u["zones"] if sorties.get(z["id"], {}).get("role") == "plan"]
        if zp:
            occurrences.append((i, zp))
    candidats, rappels = [], []             # plans différents → l'Agent Plan choisit ; plan identique répété → rappel
    for i, zp in occurrences:
        items = lignes_de(zp)
        if len(items) < 2:
            continue                 # une seule ligne (ex. « §4.1 | §4.2 | §4.4 » sous un titre) n'est pas un plan du document
        deja = next((c for c in candidats if [x.lower() for x in c["items"]] == [x.lower() for x in items]), None)
        if deja:
            rappels.append(unites[i]["id"])
        else:
            candidats.append({"page": unites[i]["id"], "index_unite": i, "items": items})
    plan, unite_plan, source = None, None, None
    if candidats:
        plan, unite_plan, source = candidats[0]["items"], candidats[0]["index_unite"], "contenu (Agent Texte)"
    # 2. secours : un titre de la liste de mots-clés suivi d'une liste, dans le premier quart
    if not plan:
        quart = max(1, len(unites) // 4)
        for i, u in enumerate(unites[:quart + 1]):
            zones = [z for z in u["zones"] if z["type"] in ("titre", "texte")]
            for j, z in enumerate(zones):
                if MOTS_PLAN.match(texte(z).replace("*", "")) and lignes_de(zones[j + 1:]):
                    plan, unite_plan, source = lignes_de(zones[j + 1:]), i, "mot-clé (secours)"
                    candidats = [{"page": u["id"], "index_unite": i, "items": plan}]
                    break
            if plan:
                break
    if not plan:
        print(json.dumps({"plan": None}))
        return
    # les lignes du PDF coupées en deux (« Impératif …, obstacles et tensions » / « organisationnelles … ») sont recollées
    fusion = plan
    derniere = max(c["index_unite"] for c in candidats)
    titres = [{"zone": z["id"], "texte": " ".join(texte(z).replace("*", "").split())}
              for u in unites[derniere + 1:] for z in u["zones"]
              if sorties.get(z["id"], {}).get("role") == "titre"]
    d = os.path.join(travail, "lots", "agent_plan_01")
    os.makedirs(d, exist_ok=True)
    schema = json.dumps(charte["agents"]["agent_plan"]["schema"], ensure_ascii=False, indent=1)
    regles = open(os.path.join(ICI, "..", charte["agents"]["agent_plan"]["instructions"]), encoding="utf-8").read()
    with open(os.path.join(d, "consigne.md"), "w", encoding="utf-8") as f:
        f.write(regles + "\n## Plans candidats\n\n" +
                "\n\n".join(f"### Candidat {k} (page {c['page']})\n" + "\n".join(f"- {p}" for p in c["items"]) for k, c in enumerate(candidats)) +
                (f"\n\nLe plan est répété aux pages : {', '.join(rappels)} (une partie commence souvent juste après une répétition)." if rappels else "") +
                "\n\n## Titres du document (dans l'ordre)\n\n" + "\n".join(f"- {t['zone']} : {t['texte']}" for t in titres) +
                f"\n\n## Schéma de sortie\n\n```json\n{schema}\n```\n\nÉcris ta réponse, et rien d'autre, dans : {os.path.abspath(os.path.join(d, 'sortie.json'))}\n")
    json.dump({"agent": "agent_plan", "candidats": [c["items"] for c in candidats], "titres": [t["zone"] for t in titres]},
              open(os.path.join(d, "lot.json"), "w"), ensure_ascii=False)
    index = json.load(open(os.path.join(travail, "lots", "index.json")))
    if d not in index:
        index.append(d)
        json.dump(index, open(os.path.join(travail, "lots", "index.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"candidats": [(c["page"], c["items"]) for c in candidats], "source": source, "rappels": rappels,
                      "titres_candidats": len(titres)}, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
