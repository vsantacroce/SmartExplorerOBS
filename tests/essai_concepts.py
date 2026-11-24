"""Essai du chantier 2C, tâche 2 : index des notions et formules (programme/concepts.py), hors vault."""
import json, os, shutil, sys

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]                                   # dossier SmartExplorerOBS
BASE = os.path.join(ICI, "bac_concepts")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
sys.path.insert(0, os.path.join(INSTALL, "programme"))
VAULT = os.path.join(BASE, "vault")
ARRIVEE = os.path.join(BASE, "arrivee")
os.makedirs(VAULT)
os.makedirs(ARRIVEE)
json.dump({"vault": VAULT, "arrivee": ARRIVEE}, open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8-sig"), ensure_ascii=False)

res = []
def verif(nom, cond, detail=""):
    res.append((nom, bool(cond)))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

import commun, concepts
CFG = commun.charger_config()

# Normalisation
verif("cle", concepts.cle("  Coût   du Capital ") == "coût du capital")
verif("cle garde les accents", concepts.cle("Coût") != concepts.cle("Cout"))
verif("nom_fichier : deux-points", concepts.nom_fichier("ROE : définition") == "ROE - définition", concepts.nom_fichier("ROE : définition"))
verif("nom_fichier : barre", concepts.nom_fichier("A/B") == "A-B")
verif("nom_fichier : points seuls", concepts.nom_fichier("...") == "Sans nom")
verif("nom_fichier : vide", concepts.nom_fichier("  ") == "Sans nom")
verif("nom_fichier : interdits", concepts.nom_fichier('a\\b*c?d"e<f>g|h#i^j[k]l') == "a-b-c-d-e-f-g-h-i-j-k-l", concepts.nom_fichier('a\\b*c?d"e<f>g|h#i^j[k]l'))
verif("nom_fichier : 120 caractères", len(concepts.nom_fichier("x" * 300)) == 120)

# Lecture des parties du bas
NOTE = """---
conversion: c1
---
# Leçon

> [!info] Corps
> hors parties

%% smartexplorer:formules %%
## Formules
> [!success] Formule — Diapo 3
> $$a+b$$

> [!success] WACC — Diapo 5
> $$E/V r_e + D/V r_d$$
> (après impôt)
> [[#^formule-2|→ dans la leçon]]

%% smartexplorer:notions %%
## Notions
> [!info] Coût du capital — Diapo 2
> Le rendement exigé par les apporteurs de fonds.
>
> Deuxième paragraphe.
> [[#^notion-1|→ dans la leçon]]

> [!info] Levier — Diapo 4
> Usage de la dette.

%% smartexplorer:resume %%
## Résumé
> [!info] Faux — Diapo 9
> hors des parties
"""
el = concepts.elements_du_bas(NOTE)
verif("2 notions", [n["nom"] for n in el["notions"]] == ["Coût du capital", "Levier"], el["notions"])
verif("2 formules", [f["nom"] for f in el["formules"]] == ["Formule", "WACC"], el["formules"])
verif("source découpée sur le dernier séparateur", el["notions"][0]["source"] == "Diapo 2", el["notions"][0])
verif("lignes sans le lien ni le '> '", el["notions"][0]["lignes"] == ["Le rendement exigé par les apporteurs de fonds.", "", "Deuxième paragraphe."], el["notions"][0]["lignes"])
verif("lignes d'une formule", el["formules"][1]["lignes"] == ["$$E/V r_e + D/V r_d$$", "(après impôt)"], el["formules"][1]["lignes"])
verif("nom avec tiret long : coupe sur le dernier", concepts.elements_du_bas("%% smartexplorer:notions %%\n> [!info] A — B — Diapo 1\n> x\n")["notions"][0]["nom"] == "A — B")
vide = ("%% smartexplorer:formules %%\n## Formules\nAucune formule dans cette leçon.\n\n%% smartexplorer:notions %%\n"
        "## Notions\nAucune notion définie dans cette leçon.\n\n%% smartexplorer:resume %%\n## Résumé\nx\n")
verif("parties vides", concepts.elements_du_bas(vide) == {"formules": [], "notions": []})
verif("note sans parties", concepts.elements_du_bas("# Titre\ntexte") == {"formules": [], "notions": []})

# Index : lecture, écriture
verif("index absent : vide", concepts.lire_index(CFG) == {"notions": {}, "formules": {}, "propositions": [], "refus": []})
def fiche(i, chemin="Cours/Leçon.md"):
    return {"id": i, "chemin_vault": chemin}
def reperes(date=None, seance=None):
    return {"cours": "MAS1_IA", "seance": seance, "date_seance": date}
def notion(nom, source="Diapo 1"):
    return {"nom": nom, "source": source, "lignes": [f"def de {nom}"]}

idx = concepts.lire_index(CFG)
contenu = {"notions": [{"nom": "wacc", "definition": "d", "source": "Diapo 1", "exemples": [{"texte": "ex un", "source": "Diapo 2"}]}]}
t = concepts.enregistrer_lecon(idx, fiche("A"), {"notions": [notion("WACC")], "formules": []}, contenu, "2026-11-24T10:00:00", reperes("12.10.2026", 3))
verif("retour : touchés", t == {("notions", "wacc")}, t)
e = idx["notions"]["wacc"]
verif("entrée : champs", e["nom"] == "WACC" and e["fichier"] == "WACC" and e["alias"] == [] and e["renvoi"] is None, e)
s = e["sources"][0]
verif("source : champs", s == {"conversion": "A", "cours": "MAS1_IA", "seance": 3, "source": "Diapo 1", "date": "12.10.2026",
                               "ajoute_le": "2026-11-24T10:00:00", "lecon": "Cours/Leçon.md", "lignes": ["def de WACC"],
                               "exemples": [{"texte": "ex un", "source": "Diapo 2"}]}, s)
concepts.enregistrer_lecon(idx, fiche("B", "Cours/Autre.md"), {"notions": [notion("wacc")], "formules": []}, None, "2026-11-25T08:00:00", reperes())
e = idx["notions"]["wacc"]
verif("même notion : une entrée, deux sources", len(idx["notions"]) == 1 and len(e["sources"]) == 2, list(idx["notions"]))
verif("la plus récente en tête", [x["conversion"] for x in e["sources"]] == ["B", "A"])
verif("date depuis quand", e["sources"][0]["date"] == "25.11.2026", e["sources"][0]["date"])
concepts.enregistrer_lecon(idx, fiche("A"), {"notions": [notion("WACC", "Diapo 7")], "formules": []}, None, "2026-11-26T08:00:00", reperes())
verif("rejeu : remplacement", len(e["sources"]) == 2 and [x["conversion"] for x in e["sources"]] == ["A", "B"] and e["sources"][0]["source"] == "Diapo 7",
      [(x["conversion"], x["source"]) for x in e["sources"]])

# Formules
t = concepts.enregistrer_lecon(idx, fiche("A"), {"notions": [], "formules": [{"nom": "Formule", "source": "D1", "lignes": ["$$x$$"]}, {"nom": "formule", "source": "D1", "lignes": ["$$y$$"]}]},
                               None, "2026-11-26T08:00:00", reperes())
verif("formule sans nom : aucune entrée", idx["formules"] == {} and t == set(), idx["formules"])
t = concepts.enregistrer_lecon(idx, fiche("A"), {"notions": [], "formules": [{"nom": "CAPM", "source": "D1", "lignes": ["$$x$$"]}]}, None, "2026-11-26T08:00:00", reperes())
verif("formule nommée", t == {("formules", "capm")} and idx["formules"]["capm"]["sources"][0]["lignes"] == ["$$x$$"])

# Fichiers, alias, renvoi
concepts.enregistrer_lecon(idx, fiche("C"), {"notions": [notion("A/B")], "formules": []}, None, "2026-11-26T08:00:00", reperes())
concepts.enregistrer_lecon(idx, fiche("C"), {"notions": [notion("A-B")], "formules": []}, None, "2026-11-26T08:00:00", reperes())
verif("fichiers sans collision", idx["notions"]["a/b"]["fichier"] == "A-B" and idx["notions"]["a-b"]["fichier"] == "A-B (2)",
      (idx["notions"]["a/b"]["fichier"], idx["notions"]["a-b"]["fichier"]))
verif("fichier_pour : existant", concepts.fichier_pour(idx, "notions", "A-B") == "A-B (2)")
verif("fichier_pour : nouveau", concepts.fichier_pour(idx, "notions", "Neuf") == "Neuf")
verif("fichier_pour : nouveau sans collision", concepts.fichier_pour(idx, "notions", "a_b") == "a_b")
idx["notions"]["wacc"]["alias"].append("Coût moyen pondéré")
t = concepts.enregistrer_lecon(idx, fiche("D"), {"notions": [notion("coût  moyen pondéré")], "formules": []}, None, "2026-11-27T08:00:00", reperes())
verif("alias : va à l'entrée finale", t == {("notions", "wacc")} and "coût moyen pondéré" not in idx["notions"] and idx["notions"]["wacc"]["sources"][0]["conversion"] == "D", t)
idx["notions"]["a-b"]["renvoi"] = "wacc"
t = concepts.enregistrer_lecon(idx, fiche("E"), {"notions": [notion("A-B")], "formules": []}, None, "2026-11-28T08:00:00", reperes())
verif("renvoi : va à l'entrée finale", t == {("notions", "wacc")} and idx["notions"]["wacc"]["sources"][0]["conversion"] == "E"
      and [x["conversion"] for x in idx["notions"]["a-b"]["sources"]] == ["C"], t)
verif("fichier_pour : alias", concepts.fichier_pour(idx, "notions", "Coût moyen pondéré") == "WACC")
verif("fichier_pour : renvoi", concepts.fichier_pour(idx, "notions", "A-B") == "WACC")

# Écriture atomique et relecture
concepts.ecrire_index(CFG, idx)
chemin = os.path.join(ARRIVEE, "concepts", "index.json")
verif("index écrit", os.path.isfile(chemin) and concepts.lire_index(CFG) == idx)
verif("pas de provisoire", os.listdir(os.path.dirname(chemin)) == ["index.json"], os.listdir(os.path.dirname(chemin)))

# Index illisible
open(chemin, "w", encoding="utf-8").write("{")
verif("illisible : index vide", concepts.lire_index(CFG) == {"notions": {}, "formules": {}, "propositions": [], "refus": []})
concepts.ecrire_index(CFG, concepts.lire_index(CFG))
verif("illisible : ancien fichier conservé", any(f.startswith("index.json.illisible-") for f in os.listdir(os.path.dirname(chemin))), os.listdir(os.path.dirname(chemin)))
verif("illisible : nouvel index lisible", concepts.lire_index(CFG)["notions"] == {})

# Index valide en JSON mais mal formé
dossier = os.path.dirname(chemin)
for f in os.listdir(dossier):
    os.remove(os.path.join(dossier, f))
open(chemin, "w", encoding="utf-8").write('{"notions": []}')
verif("mal formé : index vide", concepts.lire_index(CFG) == {"notions": {}, "formules": {}, "propositions": [], "refus": []})
concepts.ecrire_index(CFG, concepts.lire_index(CFG))
verif("mal formé : ancien fichier mis de côté", any(f.startswith("index.json.illisible-") for f in os.listdir(dossier)), os.listdir(dossier))
open(chemin, "w", encoding="utf-8").write("[]")
verif("liste en tête : index vide", concepts.lire_index(CFG)["notions"] == {})
open(chemin, "w", encoding="utf-8").write('{"notions": {}, "formules": {}, "propositions": null, "refus": []}')
verif("propositions null : ramené à []", concepts.lire_index(CFG)["propositions"] == [])
n0 = len(os.listdir(dossier))
concepts.ecrire_index(CFG, concepts.lire_index(CFG))
verif("propositions null : pas de mise de côté", len(os.listdir(dossier)) == n0, os.listdir(dossier))

n = sum(1 for _, c in res if c)
print(f"\n{'OK' if n == len(res) else 'ÉCHEC'} {n}/{len(res)}")
sys.exit(0 if n == len(res) else 1)
