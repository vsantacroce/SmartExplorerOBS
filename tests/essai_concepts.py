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

# ───────────── Tâche 3 : notes générées et écriture ─────────────
import placer, subprocess
CFG = commun.charger_config()
DEPOT = os.path.join(VAULT, CFG["dossier_depot"])
NOT = os.path.join(DEPOT, "Conceptual Vault", "Notions")
FOR = os.path.join(DEPOT, "Conceptual Vault", "Formules")

def src(conv, seance, source, date, lecon, lignes, exemples=()):
    return {"conversion": conv, "cours": "MAS1_Test", "seance": seance, "source": source, "date": date,
            "ajoute_le": "2026-11-23T10:00:00", "lecon": lecon, "lignes": lignes, "exemples": list(exemples)}
E2 = {"nom": "WACC", "fichier": "WACC", "alias": ["Coût moyen pondéré"], "renvoi": None, "sources": [
    src("c1", 5, "diapo 4", "23.11.2026", "Cours\\Ma leçon.md", ["Le coût moyen.", "", "Suite."], [{"texte": "ex un", "source": "diapo 6"}]),
    src("c2", None, "diapo 4", "20.11.2026", "Cours/Autre.md", ["Ancienne def."])]}
t = concepts.texte_note("notions", E2, {})
verif("note : en-tête", t.startswith("---\ntype: notion-smartexplorer\n"), t[:60])
verif("note : aliases", 'aliases:\n  - "Coût moyen pondéré"' in t, t[:200])
verif("note : titre", "\n# WACC\n" in t)
verif("note : deux titres", t.count("\n## ") == 2, t)
verif("note : titre avec séance", "## MAS1_Test — Séance 5, diapo 4 · 23.11.2026" in t)
verif("note : titre sans séance", "## MAS1_Test — diapo 4 · 20.11.2026" in t)
verif("note : plus récent d'abord", t.index("23.11.2026") < t.index("20.11.2026"))
verif("note : encadré définition", "> [!info] Définition\n> Le coût moyen.\n> \n> Suite.\n" in t, t)
verif("note : exemples", "**Exemples :**\n- ex un (diapo 6)\n" in t, t)
verif("note : lien sans conversion connue", "Leçon : [[Cours/Ma leçon|Ma leçon]]" in t and "Leçon : [[Cours/Autre|Autre]]" in t, t)
t2 = concepts.texte_note("notions", E2, {"c1": "Ailleurs/Ma leçon renommée"})
verif("note : lien suivi", "[[Ailleurs/Ma leçon renommée|Ma leçon renommée]]" in t2 and "[[Cours/Autre|Autre]]" in t2, t2)
F = {"nom": "CAPM", "fichier": "CAPM", "alias": [], "renvoi": None, "sources": [src("c1", 2, "diapo 1", "01.11.2026", "Cours/L.md", ["$$r=a$$"])]}
tf = concepts.texte_note("formules", F, {})
verif("formule : type et encadré", tf.startswith("---\ntype: formule-smartexplorer\n") and "> [!success] Formule\n> $$r=a$$" in tf and "aliases" not in tf, tf)
R = {"nom": "Vieux", "fichier": "Vieux", "alias": [], "renvoi": "wacc", "sources": []}
tr = concepts.texte_note("notions", R, {}, cible=E2, dossier_depot="SmartExplorer")
verif("renvoi : corps", tr.startswith("---\ntype: notion-smartexplorer\n") and tr.rstrip().endswith("Notion réunie avec [[SmartExplorer/Conceptual Vault/Notions/WACC|WACC]]."), tr)
verif("chemin_note", concepts.chemin_note(CFG, "notions", E2) == os.path.join(NOT, "WACC.md"), concepts.chemin_note(CFG, "notions", E2))

# ecrire_notes
idx = {"notions": {"wacc": E2, "vieux": R}, "formules": {"capm": F}, "propositions": [], "refus": []}
E2["sources"][0]["exemples"] = [{"texte": "voir [[X]]\net suite", "source": "diapo [[Y]]"}]
rem = concepts.ecrire_notes(CFG, idx, {("notions", "wacc"), ("formules", "capm"), ("notions", "vieux")})
verif("écriture : notion", os.path.isfile(os.path.join(NOT, "WACC.md")) and rem == [], rem)
verif("écriture : formule", os.path.isfile(os.path.join(FOR, "CAPM.md")))
verif("écriture : renvoi", "Notion réunie avec [[SmartExplorer/Conceptual Vault/Notions/WACC|WACC]]." in open(os.path.join(NOT, "Vieux.md"), encoding="utf-8").read())
_w = open(os.path.join(NOT, "WACC.md"), encoding="utf-8").read()
verif("exemple : écrit, sans lien, sur une ligne", "\n- voir \\[\\[X]] et suite (diapo \\[\\[Y]])\n" in _w and "[[X]]" not in _w.replace("\\[\\[X]]", ""), _w)
verif("écriture : journal", "concepts\t3 note(s)" in open(os.path.join(ARRIVEE, "journal", "places.log"), encoding="utf-8").read())
att = os.path.join(ARRIVEE, "concepts", "_a_placer")
verif("écriture : pas de provisoire", not os.path.isdir(att) or os.listdir(att) == [])
E2["sources"][0]["lignes"] = ["Nouvelle définition."]
concepts.ecrire_notes(CFG, idx, {("notions", "wacc")})
verif("remplacement", "Nouvelle définition." in open(os.path.join(NOT, "WACC.md"), encoding="utf-8").read())

# Fichier préexistant sans bon type
AUTRE = os.path.join(NOT, "Levier.md")
open(AUTRE, "wb").write("---\ntype: autre\n---\nmon texte\n".encode("utf-8"))
avant = open(AUTRE, "rb").read()
idx["notions"]["levier"] = {"nom": "Levier", "fichier": "Levier", "alias": [], "renvoi": None, "sources": [src("c3", 1, "d1", "01.11.2026", "C/L.md", ["x"])]}
E2["sources"][0]["lignes"] = ["Troisième définition."]
rem = concepts.ecrire_notes(CFG, idx, {("notions", "levier"), ("notions", "wacc")})
verif("non générée : octets identiques", open(AUTRE, "rb").read() == avant)
verif("non générée : remarque", rem == ["« Levier.md » existe déjà dans Conceptual Vault et n'est pas une note générée : non remplacée"], rem)
verif("non générée : les autres écrites", "Troisième définition." in open(os.path.join(NOT, "WACC.md"), encoding="utf-8").read())

# Jonction hors du dépôt
HORS = os.path.join(BASE, "hors"); os.makedirs(HORS)
shutil.rmtree(FOR)
lien_ok = False
try:
    os.symlink(HORS, FOR, target_is_directory=True); lien_ok = True
except (OSError, NotImplementedError):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", FOR, HORS], capture_output=True)
    lien_ok = r.returncode == 0
if lien_ok:
    try:
        concepts.ecrire_notes(CFG, idx, {("formules", "capm")})
        refus = False
    except placer.Refus:
        refus = True
    verif("jonction hors du dépôt : refus", refus and os.listdir(HORS) == [], os.listdir(HORS))
    try:
        os.rmdir(FOR)
    except OSError:
        os.unlink(FOR)
else:
    print("SAUTÉ  jonction hors du dépôt (création de lien impossible ici)")

# chemins_conversions
os.makedirs(os.path.join(VAULT, "Ailleurs", "Sous"))
os.makedirs(os.path.join(VAULT, ".cache"))
open(os.path.join(VAULT, "Ailleurs", "Sous", "Leçon déplacée.md"), "w", encoding="utf-8").write('---\nconversion: "c9"\n---\n# x\n')
open(os.path.join(VAULT, ".cache", "Cachée.md"), "w", encoding="utf-8").write('---\nconversion: "c8"\n---\n')
open(os.path.join(NOT, "Piège.md"), "w", encoding="utf-8").write('---\nconversion: "c7"\n---\n')
ch = concepts.chemins_conversions(CFG)
verif("conversions : leçon déplacée", ch.get("c9") == "Ailleurs/Sous/Leçon déplacée", ch)
verif("conversions : caché et Conceptual Vault exclus", "c8" not in ch and "c7" not in ch, ch)
verif("conversions : cache écrit", os.path.isfile(os.path.join(ARRIVEE, "concepts", "cache_conversions.json")))
os.remove(os.path.join(VAULT, "Ailleurs", "Sous", "Leçon déplacée.md"))
open(os.path.join(VAULT, "Neuve.md"), "w", encoding="utf-8").write('---\nconversion: c10\n---\n')
ch = concepts.chemins_conversions(CFG)
verif("conversions : mise à jour", "c9" not in ch and ch.get("c10") == "Neuve", ch)

n = sum(1 for _, c in res if c)
print(f"\n{'OK' if n == len(res) else 'ÉCHEC'} {n}/{len(res)}")
sys.exit(0 if n == len(res) else 1)
