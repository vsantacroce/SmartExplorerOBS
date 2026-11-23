#!/usr/bin/env python3
"""valide_json.py — validation des sorties d'agents (règles de type 2). Aucun LLM.

Pour chaque lot : sortie.json existe, est du JSON, respecte le schéma de la charte,
et couvre exactement les zones (ou unités) du lot. Écrit <lot>/validation.json.
Code de sortie 0 si tous les lots sont valides, 1 sinon (les lots à relancer sont listés).

Usage : python3 valide_json.py dossier_travail [charte.yaml]
"""
import json
import os
import sys

import jsonschema
import yaml

ICI = os.path.dirname(os.path.abspath(__file__))


def valider_lot(d, charte):
    with open(os.path.join(d, "lot.json"), encoding="utf-8") as f:
        lot = json.load(f)
    agent = lot["agent"]
    erreurs = []
    chemin = os.path.join(d, "sortie.json")
    if not os.path.exists(chemin):
        return ["sortie.json absent"]
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = f.read().strip()
        if brut.startswith("```"):                       # tolère un bloc de code autour du JSON
            brut = brut.split("\n", 1)[1].rsplit("```", 1)[0]
        sortie = json.loads(brut)
    except json.JSONDecodeError as e:
        return [f"JSON invalide : {e}"]
    v = jsonschema.Draft202012Validator(charte["agents"][agent]["schema"])
    erreurs += [f"{'/'.join(map(str, e.path))} : {e.message}" for e in v.iter_errors(sortie)]
    if erreurs:
        return erreurs[:20]
    if agent == "agent_plan":
        if not 0 <= sortie["plan_choisi"] < len(lot["candidats"]):
            return ["plan_choisi hors des candidats"]
        if [d["item"] for d in sortie["debuts"]] != lot["candidats"][sortie["plan_choisi"]]:
            erreurs.append("les intitulés ne sont pas recopiés tels quels ou pas dans l'ordre du plan")
        positions = [lot["titres"].index(d["zone_debut"]) for d in sortie["debuts"] if d["zone_debut"] in lot["titres"]]
        if any(d["zone_debut"] and d["zone_debut"] not in lot["titres"] for d in sortie["debuts"]):
            erreurs.append("zone_debut inconnue")
        if positions != sorted(set(positions)):
            erreurs.append("débuts pas strictement croissants")
        return erreurs
    if agent == "agent_verification":
        attendues = sorted(map(tuple, lot["valeurs"]))
        recues = sorted((v["fichier"], v["valeur"]) for v in sortie["valeurs"])
        if recues != attendues:
            erreurs.append(f"valeurs manquantes {sorted(set(attendues) - set(recues))} / en trop {sorted(set(recues) - set(attendues))}")
        return erreurs
    if agent == "agent_manuscrit":
        attendues = set(lot["unites"])
        for m in sortie["marques"]:
            if not any(m["zone"].startswith(u) for u in attendues):
                erreurs.append(f"marque hors lot : {m['zone']}")
            if m["lisible"] and m["type"] in ("note_marge", "annotation") and not m["texte"]:
                erreurs.append(f"{m['zone']} : note lisible sans texte")
    else:
        recues = [z["zone"] for z in sortie["zones"]]
        attendues = lot["zones"]
        if sorted(recues) != sorted(attendues):
            manque = sorted(set(attendues) - set(recues))
            enplus = sorted(set(recues) - set(attendues))
            erreurs.append(f"zones manquantes {manque} / en trop {enplus}")
        if agent == "agent_diapo":
            for z in sortie["zones"]:
                attendus = [f"b{i + 1:02d}" for i in range(len(lot["blocs"].get(z["zone"], [])))]
                utilises = []
                for e in z["elements"]:
                    utilises += e.get("blocs") or []
                    utilises += [i for it in (e.get("items") or []) for i in it]
                    utilises += [i for c in (e.get("entete") or []) for i in c]
                    utilises += [i for l in (e.get("lignes") or []) for c in l for i in c]
                    if e["role"] == "retirer":
                        for i in e.get("blocs") or []:
                            if i in attendus and len("".join(lot["blocs"][z["zone"]][attendus.index(i)].split()).replace("*", "")) > 3:
                                erreurs.append(f"{z['zone']} : {i} retiré alors qu'il fait plus de 3 caractères")
                    if e["role"] == "grille" and not e.get("lignes"):
                        erreurs.append(f"{z['zone']} : grille sans lignes")
                    if e["role"] in ("formule", "concept") and not e.get("blocs"):
                        erreurs.append(f"{z['zone']} : {e['role']} sans blocs")
                    if e.get("nom") is not None and e["role"] not in ("formule", "concept"):
                        erreurs.append(f"{z['zone']} : nom sur un élément {e['role']} (réservé à formule et concept)")
                    if e["role"] == "liste" and not e.get("items"):
                        erreurs.append(f"{z['zone']} : liste sans items")
                if sum(e["role"] == "titre" for e in z["elements"]) > 1:
                    erreurs.append(f"{z['zone']} : plus d'un titre")
                if sorted(utilises) != sorted(attendus):
                    manque = sorted(set(attendus) - set(utilises))
                    double = sorted({i for i in utilises if utilises.count(i) > 1})
                    inconnu = sorted(set(utilises) - set(attendus))
                    erreurs.append(f"{z['zone']} : blocs manquants {manque} / en double {double} / inconnus {inconnu}")
        if agent == "agent_texte":
            for z in sortie["zones"]:
                if z["source"] == "vision" and z["role"] not in ("retirer", "grille") and not z["texte"]:
                    erreurs.append(f"{z['zone']} : zone vision sans texte")
                if z["role"] == "grille":
                    lignes = z.get("lignes") or []
                    if not lignes:
                        erreurs.append(f"{z['zone']} : grille sans lignes")
                    elif len({len(l) for l in lignes} | ({len(z["entete"])} if z.get("entete") else set())) > 1:
                        erreurs.append(f"{z['zone']} : grille à rangées inégales")
                    if z["texte"]:
                        erreurs.append(f"{z['zone']} : grille avec texte (les cellules vont dans lignes)")
                if z["source"] == "natif" and z["texte"] is not None:
                    erreurs.append(f"{z['zone']} : texte natif réécrit par l'agent (interdit)")
    return erreurs


def main(travail, chemin_charte=None):
    with open(chemin_charte or os.path.join(ICI, "..", "charte.yaml"), encoding="utf-8") as f:
        charte = yaml.safe_load(f)
    index = [os.path.join(travail, "lots", os.path.basename(d)) for d in json.load(open(os.path.join(travail, "lots", "index.json"), encoding="utf-8"))]
    verif = os.path.join(travail, "lots", "agent_verification_01")
    if os.path.exists(os.path.join(verif, "lot.json")) and verif not in index:
        index.append(verif)                       # lot créé par controle.py, hors index
    a_relancer = {}
    for d in index:
        e = valider_lot(d, charte)
        json.dump({"valide": not e, "erreurs": e}, open(os.path.join(d, "validation.json"), "w"), ensure_ascii=False, indent=1)
        if e:
            a_relancer[os.path.basename(d)] = e
    print(json.dumps({"lots": len(index), "a_relancer": a_relancer}, ensure_ascii=False, indent=1))
    sys.exit(1 if a_relancer else 0)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
