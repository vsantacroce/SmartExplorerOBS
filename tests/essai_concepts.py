"""Essai du chantier 2C, tâche 2 : index des notions et formules (programme/concepts.py), hors vault."""
import json, os, re, shutil, sys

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
json.dump({"vault": VAULT, "arrivee": ARRIVEE, "squelette_auto": False}, open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8-sig"), ensure_ascii=False)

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

# ───────────── Tâche 4 : Placer alimente le Conceptual Vault ─────────────
import resumer
VAULT4 = os.path.join(BASE, "vault4")
ARR4 = os.path.join(BASE, "arrivee4")
os.makedirs(os.path.join(VAULT4, "MAS1_Test"))
os.makedirs(ARR4)
CFG4 = dict(CFG, vault=VAULT4, arrivee=ARR4)
DEPOT4 = os.path.join(VAULT4, "SmartExplorer")
CV4 = os.path.join(DEPOT4, "Conceptual Vault")
NOT4, FOR4 = os.path.join(CV4, "Notions"), os.path.join(CV4, "Formules")
INDEX4 = os.path.join(ARR4, "concepts", "index.json")
LIEN_WACC = "> [[SmartExplorer/Conceptual Vault/Notions/WACC|→ fiche de la notion]]"

LECON = """---
type: document
---

### Diapo 1 — Introduction

> [!info] @N1@
> Le coût moyen pondéré du capital.

### Diapo 2 — Suite

> [!info] @N2@
> Le rendement exigé par les investisseurs.

> [!success] Formule
> $$a+b$$

> [!success] CAPM
> $$r = r_f + \\beta (r_m - r_f)$$
"""


def lecon(n1="WACC", n2="Coût du capital", parties=True):
    md = LECON.replace("@N1@", n1).replace("@N2@", n2)
    if parties:
        md = resumer.poser_ancres(md, resumer.encadres(md))
        enc = resumer.encadres(md)
        md = resumer.ecrire_parties(md, resumer.partie_formules(enc), resumer.partie_notions(enc),
                                    resumer.partie_resume({}, "pret"))
    return md


_n4 = [0]
def fiche4(md, **champs):
    _n4[0] += 1
    ident = f"20261124-{100000 + _n4[0]:06d}-0001"
    os.makedirs(os.path.join(ARR4, ident, "livraison"))
    with open(os.path.join(ARR4, ident, "livraison", "Leçon.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write(md)
    commun.ecrire_fiche(CFG4, dict({"id": ident, "etat": "prete", "type": "pdf", "nom_fichier": "x.pdf", "essai": "e"}, **champs))
    return ident


def placee4(nom):
    with open(os.path.join(DEPOT4, nom + ".md"), encoding="utf-8") as fh:
        return fh.read()


def lire4(*chemin):
    if not os.path.isfile(os.path.join(*chemin)):
        return ""
    with open(os.path.join(*chemin), encoding="utf-8") as fh:
        return fh.read()


def placer4(md, nom, **champs):
    sans = champs.pop("sans_resume", False)
    ident = fiche4(md, **champs)
    try:
        return placer.placer(CFG4, ident, nom, "MAS1_Test", sans_resume=sans)
    except Exception as e:  # noqa: BLE001
        return {"exception": repr(e)}


def non_mis_a_jour(f):
    return any("Conceptual Vault non mis à jour" in r for r in f.get("remarques_placement") or [])


# fiche sans contenu_etat (note d'avant 2B) : rien sous Conceptual Vault, aucun lien
f0 = placer4(lecon(), "Leçon ancienne")
verif("2C placer : sans contenu_etat → placée", f0.get("etat") == "placee", f0)
verif("2C placer : sans contenu_etat → rien sous Conceptual Vault", not os.path.exists(CV4)
      and not os.path.exists(INDEX4), os.listdir(DEPOT4))
verif("2C placer : sans contenu_etat → aucun lien vers une fiche", "→ fiche de la" not in placee4("Leçon ancienne"))

# leçon avec résumé prêt : notes, liens, proposition de synonymes
SYN = [{"nom": "WACC", "meme_que": "Coût du capital", "indice": "diapo 12"}]
f1 = placer4(lecon(), "Leçon A", contenu_etat="pret",
             contenu={"reperes": {"seance": "3"}, "synonymes_proposes": SYN})
verif("2C placer : leçon placée", f1.get("etat") == "placee" and not non_mis_a_jour(f1), f1)
verif("2C placer : notes des notions", os.path.isfile(os.path.join(NOT4, "WACC.md"))
      and os.path.isfile(os.path.join(NOT4, "Coût du capital.md")), os.listdir(NOT4) if os.path.isdir(NOT4) else None)
verif("2C placer : note de formule nommée seulement", os.path.isdir(FOR4) and os.listdir(FOR4) == ["CAPM.md"],
      os.listdir(FOR4) if os.path.isdir(FOR4) else None)
pA = placee4("Leçon A")
basA = pA[pA.index(resumer.MARQUE_FORMULES):]
verif("2C placer : lien vers la fiche de la notion", "\n" + LIEN_WACC + "\n" in pA, basA)
verif("2C placer : lien vers la fiche de la formule",
      "\n> [[SmartExplorer/Conceptual Vault/Formules/CAPM|→ fiche de la formule]]\n" in pA, basA)
verif("2C placer : trois liens, tous dans les parties du bas, aucun pour « Formule »",
      pA.count("→ fiche de la") == 3 and basA.count("→ fiche de la") == 3, basA)
verif("2C placer : lien après la ligne « → dans la leçon »",
      re.search(r"\|→ dans la leçon\]\]\n" + re.escape(LIEN_WACC) + "\n", pA) is not None, basA)
wA = lire4(NOT4, "WACC.md") if os.path.isfile(os.path.join(NOT4, "WACC.md")) else ""
verif("2C placer : note de notion (séance retenue, lien vers la leçon)",
      "## MAS1_Test — Séance 3, diapo 1 · " in wA and "Leçon : [[SmartExplorer/Leçon A|Leçon A]]" in wA, wA)
idx4 = concepts.lire_index(CFG4)
verif("2C placer : une proposition de synonymes", idx4["propositions"] == [
    {"genre": "notions", "a": "wacc", "b": "coût du capital", "nom_a": "WACC", "nom_b": "Coût du capital", "indice": "diapo 12"}],
    idx4["propositions"])
verif("2C placer : fiche relue = fiche rendue", commun.lire_fiche(CFG4, f1["id"]) == f1 if "id" in f1 else False)

# seconde leçon : même notion (casse différente), même proposition, propositions écartées
idx4["refus"] = [{"genre": "notions", "a": "levier", "b": "coût du capital"}]
concepts.ecrire_index(CFG4, idx4)
SYN2 = SYN + [{"nom": "Coût du capital", "meme_que": "WACC", "indice": "diapo 3"},      # même paire, inversée
              {"nom": "Coût du capital", "meme_que": "Levier", "indice": "diapo 4"},   # paire refusée
              {"nom": "Levier", "meme_que": "Inconnu", "indice": "diapo 5"}]           # nom absent de l'index
f2 = placer4(lecon("wacc", "Levier"), "Leçon B", contenu_etat="pret", contenu={"synonymes_proposes": SYN2})
w2 = lire4(NOT4, "WACC.md")
verif("2C placer : seconde leçon → deux blocs, le sien en premier", f2.get("etat") == "placee" and w2.count("\n## ") == 2
      and 0 <= w2.find("[[SmartExplorer/Leçon B|") < w2.find("[[SmartExplorer/Leçon A|"), w2)
verif("2C placer : seconde leçon → lien vers la même fiche", "\n" + LIEN_WACC + "\n" in placee4("Leçon B"))
verif("2C placer : propositions sans doublon ni refusée ni inconnue", len(concepts.lire_index(CFG4)["propositions"]) == 1,
      concepts.lire_index(CFG4)["propositions"])

# WACC.md étranger : leçon placée, note non remplacée
open(os.path.join(NOT4, "WACC.md"), "wb").write("---\ntype: perso\n---\nà moi\n".encode("utf-8"))
f3 = placer4(lecon("WACC", "Bêta"), "Leçon C", contenu_etat="pret", contenu={})
verif("2C placer : WACC.md étranger → leçon placée, remarque « non remplacée »", f3.get("etat") == "placee"
      and any("non remplacée" in r for r in f3.get("remarques_placement") or [])
      and commun.lire_fiche(CFG4, f3["id"]).get("remarques_placement") == f3.get("remarques_placement"), f3)
verif("2C placer : WACC.md étranger intact, les autres écrites", open(os.path.join(NOT4, "WACC.md"), "rb").read()
      == "---\ntype: perso\n---\nà moi\n".encode("utf-8") and os.path.isfile(os.path.join(NOT4, "Bêta.md")))

# index illisible pendant le placement (remplacé par un dossier)
sauve = open(INDEX4, "rb").read()
os.remove(INDEX4)
os.makedirs(os.path.join(INDEX4, "x"))
f4 = placer4(lecon("Delta", "Gamma"), "Leçon D", contenu_etat="pret", contenu={})
verif("2C placer : index illisible → leçon placée, remarque", f4.get("etat") == "placee" and non_mis_a_jour(f4)
      and non_mis_a_jour(commun.lire_fiche(CFG4, f4["id"])), f4)
verif("2C placer : index illisible → journal erreurs_concepts",
      os.path.isfile(os.path.join(ARR4, "journal", "erreurs_concepts.log"))
      and f4.get("id", "?") in lire4(ARR4, "journal", "erreurs_concepts.log"))
verif("2C placer : index illisible → dossier intact, aucune note", os.path.isdir(os.path.join(INDEX4, "x"))
      and not os.path.exists(os.path.join(NOT4, "Delta.md")))
shutil.rmtree(INDEX4)

# index lisible mais mal formé (entrée sans « sources », alias null) : leçon placée, sans lien, remarque
open(INDEX4, "w", encoding="utf-8").write('{"notions": {"wacc": {"nom": "WACC", "alias": null}}, "formules": {}}')
f4b = placer4(lecon("WACC", "Thêta"), "Leçon D2", contenu_etat="pret", contenu={})
verif("2C placer : index mal formé → leçon placée, remarque", f4b.get("etat") == "placee" and non_mis_a_jour(f4b), f4b)
verif("2C placer : index mal formé → aucun lien dans la leçon",
      os.path.isfile(os.path.join(DEPOT4, "Leçon D2.md")) and "→ fiche de la" not in placee4("Leçon D2"))
verif("2C placer : index mal formé → journal erreurs_concepts (liens et alimentation)",
      lire4(ARR4, "journal", "erreurs_concepts.log").count("\n") >= 3
      and "liens non posés" in lire4(ARR4, "journal", "erreurs_concepts.log"))
open(INDEX4, "wb").write(sauve)

# Envoyer sans résumé (résumé en cours, note sans parties du bas) : les encadrés alimentent quand même
f5 = placer4(lecon("Epsilon", "Zêta", parties=False), "Leçon E", contenu_etat="en_cours", sans_resume=True)
verif("2C placer : sans résumé → notes écrites", f5.get("etat") == "placee" and os.path.isfile(os.path.join(NOT4, "Epsilon.md"))
      and os.path.isfile(os.path.join(NOT4, "Zêta.md")), f5)
verif("2C placer : sans résumé → liens", "> [[SmartExplorer/Conceptual Vault/Notions/Epsilon|→ fiche de la notion]]"
      in placee4("Leçon E"))

# liens : pas de second lien ; nom de fichier attribué comme l'index (collision dans la même leçon)
t6 = lecon("A/B", "A-B").replace("\r\n", "\n")
l6 = placer._liens_concepts(CFG4, t6)
verif("2C liens : collision dans la même leçon", "Notions/A-B|→" in l6 and "Notions/A-B (2)|→" in l6, l6[l6.index("%%"):])
verif("2C liens : idempotent", placer._liens_concepts(CFG4, l6) == l6)
verif("2C liens : corps de la leçon intact", l6[:l6.index(resumer.MARQUE_FORMULES)] == t6[:t6.index(resumer.MARQUE_FORMULES)])

# valider : synonymes_proposes
MD_V = "### Diapo 1 — X\n\nUn texte de la leçon assez long.\n"
rep = {"nature": "cours", "synonymes_proposes": [
    {"nom": "  WACC ", "meme_que": "Coût du\ncapital", "indice": "diapo 12", "autre": 1},
    {"nom": "A", "meme_que": " a ", "indice": "x"}, {"nom": "A", "meme_que": "B", "indice": ""},
    {"nom": "A", "meme_que": "B"}, {"nom": 3, "meme_que": "B", "indice": "x"}, "texte", {"nom": "", "meme_que": "B", "indice": "x"}]}
cv, rj = resumer.valider(json.dumps(rep), MD_V)
verif("2C valider : synonymes_proposes gardés et nettoyés",
      cv["synonymes_proposes"] == [{"nom": "WACC", "meme_que": "Coût du capital", "indice": "diapo 12"}], cv["synonymes_proposes"])
verif("2C valider : synonymes écartés notés", sum("synonyme" in r for r in rj) == 6, rj)

# ───────────── Tâche 5 : décision sur les synonymes proposés ─────────────
import relais
shutil.rmtree(CV4, ignore_errors=True)
if os.path.exists(INDEX4):
    os.remove(INDEX4)
LECON_SYN = [{"nom": "WACC", "meme_que": "Coût du capital", "indice": "diapo 12"}]
AUCUN = concepts.decider(CFG4, "x", "y", True)
verif("2C décider : paire inconnue", AUCUN.get("ok") is False and AUCUN.get("refus") == "proposition inconnue ou déjà traitée", AUCUN)

# refus : la paire n'est plus jamais reproposée
g1 = placer4(lecon("WACC", "Coût du capital"), "Leçon G1", contenu_etat="pret", contenu={"synonymes_proposes": LECON_SYN})
verif("2C décider : proposition lisible", concepts.propositions(CFG4) == [
    {"a": "wacc", "b": "coût du capital", "nom_a": "WACC", "nom_b": "Coût du capital", "indice": "diapo 12"}], concepts.propositions(CFG4))
r = concepts.decider(CFG4, "coût du capital", "wacc", False)            # ordre inversé : même paire
verif("2C décider : refus accepté", r == {"ok": True, "remarques": []}, r)
verif("2C décider : refus → plus de proposition, paire en refus", concepts.propositions(CFG4) == []
      and [concepts._paire(x) for x in concepts.lire_index(CFG4)["refus"]] == [frozenset(("wacc", "coût du capital"))])
placer4(lecon("WACC", "Coût du capital"), "Leçon G2", contenu_etat="pret", contenu={"synonymes_proposes": LECON_SYN})
verif("2C décider : refus → jamais reproposée", concepts.propositions(CFG4) == [], concepts.propositions(CFG4))
verif("2C décider : refus → rien n'est réuni", all(not e["renvoi"] for e in concepts.lire_index(CFG4)["notions"].values()))
r = concepts.decider(CFG4, "wacc", "coût du capital", False)
verif("2C décider : déjà traitée", r.get("ok") is False, r)

# réunion : WACC 1 source, Coût du capital 2 sources
shutil.rmtree(CV4, ignore_errors=True)
os.remove(INDEX4)
placer4(lecon("Gamma", "Coût du capital"), "Leçon H0", contenu_etat="pret", contenu={})
placer4(lecon("Levier", "Coût du capital"), "Leçon H2", contenu_etat="pret", contenu={})
placer4(lecon("WACC", "Delta"), "Leçon H1", contenu_etat="pret", contenu={"synonymes_proposes": LECON_SYN})
verif("2C décider : départ 1 + 2 sources", len(concepts.lire_index(CFG4)["notions"]["wacc"]["sources"]) == 1
      and len(concepts.lire_index(CFG4)["notions"]["coût du capital"]["sources"]) == 2)
r = concepts.decider(CFG4, "wacc", "coût du capital", True)
verif("2C décider : réunion acceptée", r == {"ok": True, "remarques": []}, r)
cc = lire4(NOT4, "Coût du capital.md")
verif("2C décider : cible = celle qui a le plus de sources, WACC en alias, trois blocs",
      "type: notion-smartexplorer" in cc and "aliases:" in cc and "WACC" in cc.split("---")[1] and cc.count("\n## ") == 3, cc)
wn = lire4(NOT4, "WACC.md")
verif("2C décider : WACC.md est une note de renvoi", "type: notion-smartexplorer" in wn and wn.count("\n## ") == 0
      and "[[SmartExplorer/Conceptual Vault/Notions/Coût du capital|Coût du capital]]" in wn, wn)
ix = concepts.lire_index(CFG4)
verif("2C décider : index après réunion", ix["propositions"] == [] and ix["refus"] == []
      and ix["notions"]["wacc"]["sources"] == [] and ix["notions"]["wacc"]["renvoi"] == "coût du capital"
      and len(ix["notions"]["coût du capital"]["sources"]) == 3
      and ix["notions"]["coût du capital"]["alias"] == ["WACC"], ix["notions"])
dates = [s["ajoute_le"] or "" for s in ix["notions"]["coût du capital"]["sources"]]
verif("2C décider : sources triées par ajoute_le décroissant", dates == sorted(dates, reverse=True), dates)
placer4(lecon("WACC", "Bêta"), "Leçon H3", contenu_etat="pret", contenu={})
ix = concepts.lire_index(CFG4)
verif("2C décider : leçon suivante sur « WACC » → source ajoutée à Coût du capital",
      len(ix["notions"]["coût du capital"]["sources"]) == 4 and ix["notions"]["wacc"]["sources"] == [], ix["notions"]["wacc"])
verif("2C décider : WACC.md reste une note de renvoi", lire4(NOT4, "WACC.md").count("\n## ") == 0
      and lire4(NOT4, "Coût du capital.md").count("\n## ") == 4)

# égalité : la cible est b ; doublon de conversion gardé une fois ; leçon rejouée après la réunion
def ent(nom, convs):
    return {"nom": nom, "fichier": nom, "alias": ["Ancien " + nom], "renvoi": None,
            "sources": [dict(src(c, 1, "d", "01.11.2026", "C/L.md", ["x"]), ajoute_le=f"2026-11-0{n}T10:00:00") for n, c in convs]}
ixe = {"notions": {"un": ent("Un", [(1, "c1"), (2, "c2")]), "deux": ent("Deux", [(3, "c2"), (4, "c4")])},
       "formules": {}, "propositions": [{"genre": "notions", "a": "un", "b": "deux", "nom_a": "Un", "nom_b": "Deux", "indice": ""}],
       "refus": []}
concepts.ecrire_index(CFG4, ixe)
r = concepts.decider(CFG4, "un", "deux", True)
ixe = concepts.lire_index(CFG4)
ds = [s["ajoute_le"] for s in ixe["notions"]["deux"]["sources"]]
verif("2C décider : égalité → b est la cible, doublon de conversion gardé une fois", r["ok"]
      and ixe["notions"]["un"]["renvoi"] == "deux" and ixe["notions"]["un"]["sources"] == []
      and sorted(s["conversion"] for s in ixe["notions"]["deux"]["sources"]) == ["c1", "c2", "c4"]
      and ds == sorted(ds, reverse=True), ixe["notions"])
verif("2C décider : alias de l'absorbée repris, sans doublon", ixe["notions"]["deux"]["alias"] == ["Ancien Deux", "Un", "Ancien Un"], ixe["notions"]["deux"]["alias"])
concepts.enregistrer_lecon(ixe, {"id": "c1", "chemin_vault": "C/L.md"},
                           {"notions": [{"nom": "Un", "source": "s", "lignes": ["z"]}], "formules": []}, None, "2026-11-09T10:00:00", {})
verif("2C décider : leçon rejouée → la source reste sur la cible", ixe["notions"]["un"]["sources"] == []
      and len(ixe["notions"]["deux"]["sources"]) == 3 and ixe["notions"]["deux"]["sources"][0]["lignes"] == ["z"])

# relais
verif("2C relais : action concepts_decider", "concepts_decider" in relais.ACTIONS)
verif("2C relais : plan_etat porte notions_a_reunir", relais.ACTIONS["plan_etat"](CFG4, {}).get("notions_a_reunir") == [])
for mauvais in ({"a": 1, "b": "x", "reunir": True}, {"a": "x", "b": "y", "reunir": "oui"}, {"a": "x"}):
    rr = relais.ACTIONS["concepts_decider"](CFG4, dict(mauvais, action="concepts_decider"))
    verif("2C relais : message invalide " + str(mauvais), rr.get("ok") is False and rr.get("refus"), rr)
rr = relais.ACTIONS["concepts_decider"](CFG4, {"action": "concepts_decider", "a": "x", "b": "y", "reunir": False})
verif("2C relais : paire inconnue → refus", rr.get("ok") is False and "inconnue" in rr.get("refus", ""), rr)

# ───────────── Vague finale ─────────────
import threading, time

# 1a. Même leçon, deux encadrés de même nom : deux sources, dans l'ordre de la leçon, la leçon en tête
ixd = concepts._vide()
concepts.enregistrer_lecon(ixd, {"id": "AUTRE", "chemin_vault": "C/A.md"}, {"notions": [notion("WACC", "Diapo 1")], "formules": []},
                           None, "2026-11-01T10:00:00", {})
DOUBLE = {"notions": [{"nom": "WACC", "source": "Diapo 5", "lignes": ["def 5"]}, {"nom": "Levier", "source": "Diapo 6", "lignes": ["lev"]},
                      {"nom": "wacc", "source": "Diapo 20", "lignes": ["def 20"]}], "formules": []}
for _ in range(2):                                   # rejouée : toujours deux sources pour cette leçon, pas quatre
    concepts.enregistrer_lecon(ixd, {"id": "Z", "chemin_vault": "C/Z.md"}, DOUBLE, None, "2026-11-24T10:00:00", {})
sd = ixd["notions"]["wacc"]["sources"]
verif("1a : deux encadrés de même nom → deux sources, ordre de la leçon, la leçon en tête",
      [(s["conversion"], s["source"]) for s in sd] == [("Z", "Diapo 5"), ("Z", "Diapo 20"), ("AUTRE", "Diapo 1")],
      [(s["conversion"], s["source"]) for s in sd])
td = concepts.texte_note("notions", ixd["notions"]["wacc"], {})
verif("1a : deux encadrés de même nom → deux blocs pour la leçon", td.count("\n## ") == 3
      and "> def 5" in td and "> def 20" in td and td.index("def 5") < td.index("def 20"), td)

# 1b. Réunion où les deux noms viennent de la même leçon : les deux définitions restent
shutil.rmtree(CV4, ignore_errors=True)
ixr = concepts._vide()
concepts.enregistrer_lecon(ixr, {"id": "m1", "chemin_vault": "C/M.md"},
                           {"notions": [{"nom": "Alpha", "source": "d1", "lignes": ["def alpha"]},
                                        {"nom": "Beta", "source": "d2", "lignes": ["def beta"]}], "formules": []},
                           None, "2026-11-10T10:00:00", {})
ixr["propositions"] = [{"genre": "notions", "a": "alpha", "b": "beta", "nom_a": "Alpha", "nom_b": "Beta", "indice": ""}]
concepts.ecrire_index(CFG4, ixr)
r = concepts.decider(CFG4, "alpha", "beta", True)
ixr = concepts.lire_index(CFG4)
verif("1b : réunion d'une même leçon → deux sources sur la cible", r.get("ok") and
      sorted(s["lignes"][0] for s in ixr["notions"]["beta"]["sources"]) == ["def alpha", "def beta"], (r, ixr["notions"]))
bt = lire4(NOT4, "Beta.md")
verif("1b : réunion d'une même leçon → deux blocs dans la note", bt.count("\n## ") == 2 and "def alpha" in bt and "def beta" in bt, bt)

# 2. Squelette fusionné et archivé (même `conversion:`) : le lien des notes vise la leçon
ident_s = fiche4(lecon("Sigma", "Tau"), contenu_etat="pret", contenu={},
                 squelette={"etat": "place", "chemin_vault": os.path.join("SmartExplorer", "Notes Sigma.md")})
CH_SQ = os.path.join(DEPOT4, "Notes Sigma.md")
with open(CH_SQ, "w", encoding="utf-8", newline="") as fh:
    fh.write(f'---\ntype: squelette\ntitre: "Notes Sigma"\nstatut: "notes en cours"\nconversion: "{ident_s}"\nsquelette: true\n---\n\n'
             "# Notes Sigma\n\n## Diapo 1 — Introduction\n\nMa note sur sigma.\n\n## Diapo 2 — Suite\n\n")
os.utime(CH_SQ, (time.time() - 120, time.time() - 120))
try:
    fsq = placer.placer(CFG4, ident_s, "Leçon Sigma", "MAS1_Test")
except Exception as ex:  # noqa: BLE001
    fsq = {"exception": repr(ex)}
sg = lire4(NOT4, "Sigma.md")
verif("2 : squelette fusionné puis archivé", fsq.get("etat") == "placee" and not os.path.exists(CH_SQ)
      and os.path.isfile(os.path.join(DEPOT4, "Archiver", "Notes Sigma (squelette).md")), fsq)
verif("2 : le lien de la note vise la leçon, pas le squelette archivé",
      "Leçon : [[SmartExplorer/Leçon Sigma|Leçon Sigma]]" in sg and "Archiver" not in sg, sg)
pS = placee4("Leçon Sigma") if os.path.isfile(os.path.join(DEPOT4, "Leçon Sigma.md")) else ""
verif("2 : après fusion, notes reprises et liens « → fiche » présents", "Ma note sur sigma." in pS
      and "\n> [[SmartExplorer/Conceptual Vault/Notions/Sigma|→ fiche de la notion]]\n" in pS
      and "\n> [[SmartExplorer/Conceptual Vault/Formules/CAPM|→ fiche de la formule]]\n" in pS, pS[-800:])
with open(os.path.join(VAULT4, "Squelette libre.md"), "w", encoding="utf-8") as fh:
    fh.write('---\ntype: squelette\nconversion: "c-sq"\nsquelette: true\n---\n')
with open(os.path.join(VAULT4, "Squelette marqué.md"), "w", encoding="utf-8") as fh:
    fh.write('---\nconversion: "c-sq2"\nsquelette: true\n---\n')
ch4 = concepts.chemins_conversions(CFG4)
verif("2 : en-têtes de squelette ignorés", "c-sq" not in ch4 and "c-sq2" not in ch4
      and ch4.get(ident_s) == "SmartExplorer/Leçon Sigma", ch4)

# 3. Verrou de l'index
VAULT6, ARR6 = os.path.join(BASE, "vault6"), os.path.join(BASE, "arrivee6")
os.makedirs(os.path.join(VAULT6, "SmartExplorer"))
os.makedirs(os.path.join(ARR6, "concepts"))
CFG6 = dict(CFG, vault=VAULT6, arrivee=ARR6)
INDEX6, VERROU6 = os.path.join(ARR6, "concepts", "index.json"), os.path.join(ARR6, "concepts", "index.lock")
NOT6 = os.path.join(VAULT6, "SmartExplorer", "Conceptual Vault", "Notions")
OCCUPE = "Conceptual Vault occupé : réessayez"


def fiche6(i):
    return {"id": i, "chemin_vault": f"SmartExplorer/{i}.md", "contenu_etat": "pret", "contenu": {},
            "place_le": f"2026-11-24T10:00:{i[-2:]}"}


if hasattr(concepts, "_ATTENTE_VERROU"):
    concepts._ATTENTE_VERROU = 0.5
open(VERROU6, "w").write("123")
t0 = time.time()
try:
    r6 = concepts.alimenter(CFG6, fiche6("L-01"), lecon("WACC", "Levier").encode("utf-8"), {"cours": "MAS1_Test"})
except Exception as ex:  # noqa: BLE001
    r6 = repr(ex)
verif("3 : verrou tenu → remarque « occupé », rien d'écrit", r6 == [OCCUPE] and not os.path.exists(INDEX6)
      and not os.path.exists(NOT6) and os.path.isfile(VERROU6), (r6, os.listdir(os.path.dirname(INDEX6))))
verif("3 : verrou tenu → attente bornée", time.time() - t0 < 5, time.time() - t0)
concepts.ecrire_index(CFG6, {"notions": {"a": {"nom": "A", "fichier": "A", "alias": [], "renvoi": None, "sources": []},
                                         "b": {"nom": "B", "fichier": "B", "alias": [], "renvoi": None, "sources": []}},
                             "formules": {}, "refus": [],
                             "propositions": [{"genre": "notions", "a": "a", "b": "b", "nom_a": "A", "nom_b": "B", "indice": ""}]})
try:
    rd6 = concepts.decider(CFG6, "a", "b", False)
except Exception as ex:  # noqa: BLE001
    rd6 = repr(ex)
verif("3 : verrou tenu → décision refusée, rien d'écrit", isinstance(rd6, dict) and rd6.get("ok") is False
      and rd6.get("refus") == OCCUPE and len(concepts.lire_index(CFG6)["propositions"]) == 1, rd6)
os.utime(VERROU6, (time.time() - 600, time.time() - 600))
try:
    r6 = concepts.alimenter(CFG6, fiche6("L-02"), lecon("WACC", "Levier").encode("utf-8"), {"cours": "MAS1_Test"})
except Exception as ex:  # noqa: BLE001
    r6 = repr(ex)
verif("3 : verrou périmé → retiré, mise à jour faite", r6 == [] and "wacc" in concepts.lire_index(CFG6)["notions"]
      and os.path.isfile(os.path.join(NOT6, "WACC.md")) and not os.path.exists(VERROU6), (r6, os.listdir(os.path.dirname(INDEX6))))
erreurs6 = []


def placement6(i):
    try:
        r = concepts.alimenter(CFG6, fiche6(i), lecon("WACC", "Levier").encode("utf-8"), {"cours": "MAS1_Test"})
        if r:
            erreurs6.append(r)
    except Exception as ex:  # noqa: BLE001
        erreurs6.append(repr(ex))


if hasattr(concepts, "_ATTENTE_VERROU"):
    concepts._ATTENTE_VERROU = 10
fils = [threading.Thread(target=placement6, args=(f"L-{n:02d}",)) for n in range(10, 16)]
for f_ in fils:
    f_.start()
for f_ in fils:
    f_.join()
convs6 = sorted(s["conversion"] for s in concepts.lire_index(CFG6)["notions"]["wacc"]["sources"])
verif("3 : placements simultanés → aucune mise à jour perdue", erreurs6 == []
      and convs6 == ["L-02"] + [f"L-{n:02d}" for n in range(10, 16)], (erreurs6, convs6))
verif("3 : placements simultanés → ni verrou ni provisoire restant",
      sorted(os.listdir(os.path.dirname(INDEX6))) == ["_a_placer", "cache_conversions.json", "index.json"]
      and os.listdir(os.path.join(ARR6, "concepts", "_a_placer")) == [], os.listdir(os.path.dirname(INDEX6)))

# 5. Index impossible à ouvrir : erreur, rien mis de côté ; JSON invalide : mis de côté
shutil.rmtree(os.path.join(ARR6, "concepts"))
os.makedirs(os.path.join(INDEX6, "x"))
try:
    concepts.lire_index(CFG6)
    leve = False
except OSError:
    leve = True
verif("5 : index impossible à ouvrir → erreur à la lecture", leve)
try:
    concepts.ecrire_index(CFG6, concepts._vide())
    leve = False
except OSError:
    leve = True
verif("5 : index impossible à ouvrir → erreur à l'écriture, rien mis de côté", leve and os.path.isdir(os.path.join(INDEX6, "x"))
      and not any(".illisible-" in f for f in os.listdir(os.path.dirname(INDEX6))), os.listdir(os.path.dirname(INDEX6)))
try:
    concepts.alimenter(CFG6, fiche6("L-03"), lecon("WACC", "Levier").encode("utf-8"), {"cours": "MAS1_Test"})
    leve = False
except OSError:
    leve = True
verif("5 : index impossible à ouvrir → alimenter lève, rien d'écrit", leve and os.path.isdir(os.path.join(INDEX6, "x"))
      and "L-03" not in lire4(NOT6, "WACC.md"))
verif("5 : index impossible à ouvrir → propositions vides (menu)", concepts.propositions(CFG6) == [])
shutil.rmtree(INDEX6) if os.path.isdir(INDEX6) else os.remove(INDEX6)
open(INDEX6, "w", encoding="utf-8").write("{pas du json")
concepts.ecrire_index(CFG6, concepts.lire_index(CFG6))
verif("5 : JSON invalide → mis de côté", any(f.startswith("index.json.illisible-") for f in os.listdir(os.path.dirname(INDEX6))),
      os.listdir(os.path.dirname(INDEX6)))

n = sum(1 for _, c in res if c)
print(f"\n{'OK' if n == len(res) else 'ÉCHEC'} {n}/{len(res)}")
sys.exit(0 if n == len(res) else 1)
