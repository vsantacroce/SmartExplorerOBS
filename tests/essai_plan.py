"""Essai du chantier 1 (carte Moodle) : analyse d'une page de cours, sur une page de test sans donnée personnelle."""
import copy, json, os, re, shutil, sys

os.environ["SMARTEXPLORER_SANS_RECONCILIATION"] = "1"     # les essais ne lancent pas de vraie réconciliation

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]                                   # dossier SmartExplorerOBS
BASE = os.path.join(ICI, "bac_plan")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
sys.path.insert(0, os.path.join(INSTALL, "programme"))
VAULT = os.path.join(BASE, "vault")
ARRIVEE = os.path.join(BASE, "arrivee")
for d in ("MAS1_IA", "MAS1_Séminaire de restructuration"):
    os.makedirs(os.path.join(VAULT, d))
os.makedirs(ARRIVEE)
json.dump({"vault": VAULT, "arrivee": ARRIVEE, "squelette_auto": False}, open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8-sig"), ensure_ascii=False)

res = []
def verif(nom, cond, detail=""):
    res.append((nom, bool(cond)))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

import commun, moodle, carte
URL_MINI = "https://moodle.test/course/view.php?id=4242"
CFG = commun.charger_config()

html = open(os.path.join(ICI, "fixtures", "moodle_mini.html"), encoding="utf-8").read()
a = moodle.analyser(html, "https://moodle.test/course/view.php?id=4242")
verif("cours", a["cours"] == {"id": "4242", "nom": "Cours Test 2026-2027", "url": "https://moodle.test/course/view.php?id=4242", "annees": "2026-2027"}, a["cours"])
verif("3 sections ordonnées", [s["titre"] for s in a["sections"]] == ["Généralités", "Mardi 15 septembre 2026 : Introduction", "Session 2 12.10.2026 : Agentic Workflows"], [s["titre"] for s in a["sections"]])
verif("dates de section", [s["date_section"] for s in a["sections"]] == [None, "15.09.2026", "12.10.2026"])
verif("identifiants et ordre des sections", [(s["id"], s["ordre"]) for s in a["sections"]] == [("1", 0), ("2", 1), ("3", 2)])
verif("6 ressources, le label n'en est pas une", sorted(a["ressources"]) == ["101", "102", "104", "105", "106", "107"], sorted(a["ressources"]))
r = a["ressources"]["102"]
verif("ressource 102", r == {"cmid": "102", "type": "resource", "nom": "Syllabus", "url": "https://moodle.test/mod/resource/view.php?id=102",
                             "section": "1", "description": "", "dates": [], "fichiers": []}, r)
verif("noms sans accesshide, types", [(c, a["ressources"][c]["type"], a["ressources"][c]["nom"]) for c in ("101", "105", "106", "107")] ==
      [("101", "forum", "Annonces"), ("105", "url", "Class SharePoint"), ("106", "folder", "Case Guidelines"), ("107", "quiz", "Quiz 1")])
verif("description d'une ressource", a["ressources"]["105"]["description"] == "Espace partagé de la classe.", a["ressources"]["105"]["description"])
verif("lien du label dans la section", "https://exemple.test/coursepack" in a["sections"][0]["liens"], a["sections"][0])
verif("texte du label dans le résumé de section", "Acheter le coursepack" in a["sections"][0]["resume"])
verif("résumé de section", a["sections"][1]["resume"] == "Première séance du cours.", a["sections"][1]["resume"])
verif("l'index latéral est ignoré", a["ressources"]["104"]["section"] == "2" and a["ressources"]["101"]["section"] == "1")
verif("CONVERTIBLES", moodle.CONVERTIBLES == ("resource", "url", "folder", "page", "book"))
verif("date sans année", moodle.date_depuis_titre("Exercise Session - November 9", "2026-2027") == "09.11.2026")
verif("date sans année, mois de janvier", moodle.date_depuis_titre("Séance du 12 janvier", "2026-2027") == "12.01.2027")
verif("date sans année ni années de cours", moodle.date_depuis_titre("November 9", None) is None)
verif("date avec jour de semaine", moodle.date_depuis_titre("Mardi 15 septembre 2026 : Introduction", None) == "15.09.2026")
verif("date JJ.MM.AAAA", moodle.date_depuis_titre("Session 1 28.09.2026 : Introduction to AI", None) == "28.09.2026")
verif("titre sans date", moodle.date_depuis_titre("Généralités", "2026-2027") is None)
try:
    moodle.analyser("<html><body>Connexion</body></html>"); verif("refus page de connexion", False)
except ValueError as e:
    verif("refus page de connexion", "page de cours Moodle" in str(e))
try:
    moodle.analyser(html.replace("course/view.php?id=4242", "x"), ""); verif("refus sans identifiant de cours", False)
except ValueError as e:
    verif("refus sans identifiant de cours", "page de cours Moodle" in str(e))

# Carte : stockage et différences
a1 = moodle.analyser(html, URL_MINI)
c1 = carte.fusionner(None, a1, "MAS1_IA", "2026-11-23T10:00:00")
verif("première carte : tout nouveau", len(c1["differences"]) == 6 and all(d["type"] == "nouvelle" for d in c1["differences"]))
verif("première carte : champs", c1["cours_moodle"] == a1["cours"] and c1["derniere_carte"] == "2026-11-23T10:00:00"
      and c1["ressources"]["102"]["etat"] == {} and c1["ressources"]["102"]["disparue_le"] is None, c1["ressources"]["102"])
a2 = copy.deepcopy(a1)
a2["sections"][1]["titre"] = "Mardi 15 septembre 2026 : Introduction (mise à jour)"   # renommée, même data-id
del a2["ressources"]["107"]                                                              # quiz disparu
a2["ressources"]["104"]["section"] = "3"                                                 # slides déplacées
a2["ressources"]["108"] = {**a2["ressources"]["105"], "cmid": "108", "nom": "Corrigé", "url": "https://moodle.test/mod/resource/view.php?id=108", "type": "resource"}
c1["ressources"]["102"]["etat"] = {"recu": "x"}
c2 = carte.fusionner(c1, a2, "MAS1_IA", "2026-11-30T10:00:00")
nouvelles = [d for d in c2["differences"] if d["date"] == "2026-11-30T10:00:00"]
verif("différences de la 2e carte", sorted((d["type"], d["cmid"]) for d in nouvelles) == [("deplacee", "104"), ("disparue", "107"), ("nouvelle", "108")], nouvelles)
verif("anciennes différences conservées", len(c2["differences"]) == 9)
verif("section renommée sans fausse différence", not any(d["cmid"] == "102" for d in nouvelles))
verif("ressource disparue conservée", c2["ressources"]["107"]["disparue_le"] == "2026-11-30T10:00:00")
verif("premiere_vue conservée", c2["ressources"]["102"]["premiere_vue"] == "2026-11-23T10:00:00")
verif("etat repris de la carte précédente", c2["ressources"]["102"]["etat"] == {"recu": "x"})
c3 = carte.fusionner(c2, a2, "MAS1_IA", "2026-12-07T10:00:00")
verif("disparue une seule fois", not any(d["date"] == "2026-12-07T10:00:00" for d in c3["differences"]) and c3["ressources"]["107"]["disparue_le"] == "2026-11-30T10:00:00")
a4 = copy.deepcopy(a2); a4["ressources"]["101"]["nom"] = "Annonces 2"; a4["ressources"]["106"]["dates"] = ["Rendu le 1 décembre"]
c4 = carte.fusionner(c3, a4, "MAS1_IA", "2026-12-14T10:00:00")
verif("renommée et date_changee", sorted((d["type"], d["cmid"]) for d in c4["differences"] if d["date"] == "2026-12-14T10:00:00") == [("date_changee", "106"), ("renommee", "101")])
carte.ecrire(CFG, c2)
verif("carte relue et historique", carte.lire(CFG, "MAS1_IA")["cours_moodle"]["id"] == "4242" and len(os.listdir(commun.dossier_cours(CFG, "MAS1_IA", "historique"))) == 1)
carte.ecrire(CFG, c2)
verif("deux écritures dans la même seconde : rien d'écrasé", len(os.listdir(commun.dossier_cours(CFG, "MAS1_IA", "historique"))) == 2)
verif("retrouvée par identifiant Moodle", carte.par_moodle(CFG, "4242")["cours_vault"] == "MAS1_IA")
verif("toutes les cartes, inconnue absente", [c["cours_vault"] for c in carte.toutes(CFG)] == ["MAS1_IA"] and carte.lire(CFG, "MAS1_Séminaire de restructuration") is None and carte.par_moodle(CFG, "9") is None)
try:
    commun.dossier_cours(CFG, "../x"); verif("dossier_cours refuse un slug invalide", False)
except ValueError:
    verif("dossier_cours refuse un slug invalide", True)
verif("dossier_cours", commun.dossier_cours(CFG, "MAS1_IA", "historique") == os.path.join(ARRIVEE, "cours", "MAS1_IA", "historique"))

# Carte : état des ressources (reçue, placée, copie dans le vault)
def poser_fiche(ident, **champs):
    os.makedirs(commun.dossier(CFG, ident), exist_ok=True)
    commun.ecrire_fiche(CFG, {"id": ident, **champs})
poser_fiche("20261123-100000-a001", etat="placee", moodle={"cmid": "102", "cours": "MAS1_IA"}, chemin_vault="SmartExplorer/Syllabus.md", cours="MAS1_IA", nom="Syllabus", place_le="2026-11-18T14:30:00")
poser_fiche("20261123-100000-a002", etat="prete", url="https://moodle.test/mod/url/view.php?id=105", cours="MAS1_IA", nom="Class SharePoint")
poser_fiche("20261123-100000-a003", etat="placee", url="https://moodle.test/pluginfile.php/9/mod_resource/content/1/slides1.pdf", cours="MAS1_IA", nom="Slides séance 1 (v2)", chemin_vault="SmartExplorer/Slides 1 v2.md")
os.makedirs(os.path.join(VAULT, "MAS1_IA", "Mes notes"))
def ecrire_note(chemin, prop, val):
    with open(os.path.join(VAULT, *chemin), "w", encoding="utf-8") as f:
        f.write("---" + chr(10) + prop + ": " + chr(34) + val + chr(34) + chr(10) + "---" + chr(10) + "Corps")
ecrire_note(("MAS1_IA", "Mes notes", "Case.md"), "moodle", "106")
ecrire_note(("MAS1_IA", "Cours.md"), "source", "https://moodle.test/mod/resource/view.php?id=108")
idx = carte.index_vault(CFG)
verif("index du vault : moodle et source", idx["moodle"]["106"].endswith("Case.md") and idx["source"]["https://moodle.test/mod/resource/view.php?id=108"].endswith("Cours.md"), idx)
verif("index : chemins relatifs avec /", idx["moodle"]["106"] == "MAS1_IA/Mes notes/Case.md", idx["moodle"])
bilan = carte.calculer_etats(CFG, c2, commun.toutes_les_fiches(CFG))
r = c2["ressources"]
verif("102 reçue et placée par cmid", r["102"]["etat"]["recu"] == ["20261123-100000-a001"] and r["102"]["etat"]["place"] == ["SmartExplorer/Syllabus.md"], r["102"]["etat"])
verif("105 reçue par adresse", r["105"]["etat"]["recu"] and not r["105"]["etat"]["place"], r["105"]["etat"])
verif("104 pas reçue (pluginfile != view.php) mais ressemble", not r["104"]["etat"]["recu"] and r["104"]["etat"]["ressemble"][0]["nom"] == "Slides séance 1 (v2)", r["104"]["etat"])
verif("106 copie dans le vault", (r["106"]["etat"]["copie_vault"] or "").endswith("Case.md"), r["106"]["etat"])
verif("108 copie dans le vault par source", (r["108"]["etat"]["copie_vault"] or "").endswith("Cours.md"), r["108"]["etat"])
verif("à envoyer = 104 seulement (forum/quiz exclus, 107 disparue)", bilan["a_envoyer"] == ["104"] and bilan["total"] == 6 and bilan["recues"] == 2 and bilan["placees"] == 1, bilan)
verif("cache écrit", os.path.isfile(os.path.join(CFG["arrivee"], "cache_vault.json")))
os.remove(os.path.join(VAULT, "MAS1_IA", "Cours.md"))
idx = carte.index_vault(CFG)
verif("cache : fichier supprimé retiré de l'index", "https://moodle.test/mod/resource/view.php?id=108" not in idx["source"] and "MAS1_IA/Cours.md" not in json.load(open(os.path.join(CFG["arrivee"], "cache_vault.json"), encoding="utf-8")))


# Carte : rendu de la note
md = carte.rendre(c2, bilan, CFG)
verif("en-tête de la note", md.startswith("---\ntype: carte-moodle\n") and 'cours: "MAS1_IA"' in md)
verif("bilan", "> 6 ressources · 2 reçues · 1 placée · **1 à envoyer**" in md)
verif("à envoyer", "## À envoyer\n- [ ] [Slides séance 1](https://moodle.test/mod/resource/view.php?id=104)" in md)
verif("placée liée", "- [x] Syllabus → [[Syllabus]] · placée le 18.11.2026" in md)
verif("copie dans le vault liée", "[[Case]] · copie dans le vault" in md)
verif("forum non convertible", "*Annonces* — forum" in md)
verif("changements", "## Changements depuis la dernière carte (23.11.2026)" in md and "Disparue : « Quiz 1 »" in md and "Déplacée : « Slides séance 1 »" in md)
verif("reçue pas placée, ressemblance", "reçue, pas encore placée" in md and "ressemble à : Slides séance 1 (v2)" in md)
verif("mise à jour déterministe", 'mise_a_jour: "30.11.2026 10:00"' in md)
md1 = carte.rendre(c1, {"total": 6, "recues": 0, "placees": 0, "a_envoyer": []}, CFG)
verif("première carte", "## Changements depuis la dernière carte\nPremière carte du cours." in md1, md1[-200:])
verif("nom de la note", carte.nom_note(c2) == "Moodle — MAS1_IA.md")

# Rendu : corrections (échappement, 3e carte sans changement, fichiers de dossier)
verif("3e carte : cartes listées", c3["cartes"] == ["2026-11-23T10:00:00", "2026-11-30T10:00:00", "2026-12-07T10:00:00"], c3["cartes"])
md3 = carte.rendre(c3, bilan, CFG)
verif("3e carte sans changement : date de la 2e carte, Aucun", "## Changements depuis la dernière carte (30.11.2026)\n- " not in md3 and md3.rstrip().endswith("## Changements depuis la dernière carte (30.11.2026)\nAucun"), md3[-150:])
mal = copy.deepcopy(c2)
mal["ressources"]["104"]["nom"] = 'a]b|c"d\ne*f'
mal["ressources"]["104"]["url"] = "https://moodle.test/x y)z?id=104"
mal["sections"][2]["titre"] = "Titre\n## injecté"
mal["sections"][0]["titre"] = "  "
mdm = carte.rendre(mal, bilan, CFG)
tete = mdm.split("\n---\n", 1)[0].split("\n")
lignes_liste = [l for l in mdm.split("\n") if l.startswith("- ")]
verif("injection : exactement 5 titres ##", sum(1 for l in mdm.split("\n") if l.startswith("## ")) == 5, [l for l in mdm.split("\n") if l.startswith("## ")])
verif("injection : en-tête YAML valide", tete[0] == "---" and all(re.match(r'^(type: carte-moodle|cours: ".*"|source: ".*"|mise_a_jour: ".*")$', l) for l in tete[1:]) and len(tete) == 5, tete)
verif("injection : nom et adresse neutralisés", "- [ ] [a\\]b\\|c\"d e\\*f](https://moodle.test/x%20y%29z?id=104)" in mdm, [l for l in lignes_liste if "id=104" in l])
verif("injection : section sans titre", "## Section sans titre" in mdm and "## Titre ## injecté" in mdm)
verif("injection : aucune ligne de liste brisée", all(l.startswith(("- ", "  - ", "> ", "#", "---", "type:", "cours:", "source:", "mise_a_jour:", "Rien", "Aucun", "Première")) or not l for l in mdm.split("\n")))
fold = copy.deepcopy(c2)
fold["ressources"]["106"]["fichiers"] = [{"nom": "a.pdf", "url": "https://moodle.test/pluginfile.php/1/a.pdf"}, {"nom": "b.pdf", "url": "https://moodle.test/pluginfile.php/1/b.pdf"}]
poser_fiche("20261123-100000-a004", etat="prete", url="https://moodle.test/pluginfile.php/1/a.pdf", cours="MAS1_IA", nom="a")
fold["ressources"]["106"]["etat"] = {"recu": ["20261123-100000-a004"], "place": [], "copie_vault": None, "ressemble": []}
mdf = carte.rendre(fold, bilan, CFG)
verif("dossier : fichiers reçu / non reçu", "reçue, pas encore placée\n  - [x] a.pdf\n  - [ ] b.pdf" in mdf, mdf[mdf.find("Case Guidelines"):][:150])

# Placer : remplacement borné des notes générées
import placer
nom = "Moodle — MAS1_IA.md"
chem = placer.placer_genere(CFG, "MAS1_IA", {nom: md})
dest = os.path.join(VAULT, "SmartExplorer", "Plan", "MAS1_IA", nom)
verif("note générée écrite", chem == ["SmartExplorer\\Plan\\MAS1_IA\\" + nom] and open(dest, encoding="utf-8").read() == md, chem)
md2 = md.replace("**1 à envoyer**", "**0 à envoyer**")
placer.placer_genere(CFG, "MAS1_IA", {nom: md2})
verif("remplacement de la note générée", "**0 à envoyer**" in open(dest, encoding="utf-8").read())
verif("fichier d'attente retiré", not os.path.exists(os.path.join(ARRIVEE, "cours", "MAS1_IA", "_a_placer", nom)))
verif("journal places", "plan\tMAS1_IA\t" + nom in open(os.path.join(ARRIVEE, "journal", "places.log"), encoding="utf-8").read())
for cas, args in {"cours inconnu": ("Inventé", {nom: md}), "nom non autorisé": ("MAS1_IA", {"Autre.md": md}),
                  "contenu sans type": ("MAS1_IA", {nom: "# bonjour"}), "rien à placer": ("MAS1_IA", {})}.items():
    try: placer.placer_genere(CFG, *args); verif("refus : " + cas, False)
    except placer.Refus: verif("refus : " + cas, True)
etranger = os.path.join(VAULT, "SmartExplorer", "Plan", "MAS1_Séminaire de restructuration", "Moodle — MAS1_Séminaire de restructuration.md")
os.makedirs(os.path.dirname(etranger), exist_ok=True)
open(etranger, "w", encoding="utf-8").write("# Mes notes à moi\n")
try: placer.placer_genere(CFG, "MAS1_Séminaire de restructuration", {os.path.basename(etranger): md.replace("MAS1_IA", "MAS1_Séminaire de restructuration")}); verif("refus : fichier étranger", False)
except placer.Refus: verif("refus : fichier étranger", open(etranger, encoding="utf-8").read() == "# Mes notes à moi\n")
# type différent : une carte ne remplace pas un plan, et rien n'est écrit si un fichier est refusé
plan = md.replace("type: carte-moodle", "type: plan-cours")
nom_plan = "Plan — MAS1_IA.md"
dest_plan = os.path.join(VAULT, "SmartExplorer", "Plan", "MAS1_IA", nom_plan)
open(dest_plan, "w", encoding="utf-8").write(plan)
try: placer.placer_genere(CFG, "MAS1_IA", {nom_plan: md}); verif("refus : type différent", False)
except placer.Refus: verif("refus : type différent", open(dest_plan, encoding="utf-8").read() == plan)
avant = open(dest, encoding="utf-8").read()
try: placer.placer_genere(CFG, "MAS1_IA", {nom: md.replace("**0 à envoyer**", "**9 à envoyer**"), nom_plan: md}); verif("tout ou rien", False)
except placer.Refus: verif("tout ou rien", open(dest, encoding="utf-8").read() == avant)
# type: cherché dans l'en-tête YAML seulement, pas dans le corps
sans_entete = "# Mes notes\n\ntype: carte-moodle\n"
open(etranger, "w", encoding="utf-8").write(sans_entete)
try: placer.placer_genere(CFG, "MAS1_Séminaire de restructuration", {os.path.basename(etranger): md.replace("MAS1_IA", "MAS1_Séminaire de restructuration")}); verif("refus : type: dans le corps, sans en-tête", False)
except placer.Refus: verif("refus : type: dans le corps, sans en-tête", open(etranger, encoding="utf-8").read() == sans_entete)
# Plan\ en jonction vers un dossier hors de SmartExplorer : refusé, rien n'est écrit dehors
import _winapi
plan_dir = os.path.join(VAULT, "SmartExplorer", "Plan")
dehors = os.path.join(BASE, "dehors")
os.makedirs(dehors)
os.replace(plan_dir, plan_dir + "_reel")
try:
    _winapi.CreateJunction(dehors, plan_dir)
    try: placer.placer_genere(CFG, "MAS1_IA", {nom: md}); verif("refus : Plan en jonction hors du dépôt", False)
    except placer.Refus: verif("refus : Plan en jonction hors du dépôt", os.listdir(dehors) == [], os.listdir(dehors))
finally:
    if os.path.isdir(plan_dir):
        os.rmdir(plan_dir)                       # retire la jonction seulement
    os.replace(plan_dir + "_reel", plan_dir)
# Placer pose la propriété moodle: sur la note placée (spec 6.5)
def livrer(ident, texte, **champs):
    poser_fiche(ident, etat="prete", **champs)
    os.makedirs(commun.dossier(CFG, ident, "livraison"))
    open(commun.dossier(CFG, ident, "livraison", "note.md"), "w", encoding="utf-8").write(texte)
livrer("20261123-100000-a020", "---\ntitre: \"x\"\n---\n\n# x\n", url="https://moodle.test/pluginfile.php/9/a.pdf", moodle={"cmid": "104", "cours": "MAS1_IA"})
placer.placer(CFG, "20261123-100000-a020", "Note Moodle", "MAS1_IA")
texte_place = open(os.path.join(VAULT, "SmartExplorer", "Note Moodle.md"), encoding="utf-8").read()
verif("placer : propriété moodle posée", 'moodle: "104"' in placer.lire_proprietes(texte_place)[0], texte_place[:200])
livrer("20261123-100000-a021", "---\ntitre: \"y\"\n---\n\n# y\n")
placer.placer(CFG, "20261123-100000-a021", "Note sans Moodle", "MAS1_IA")
verif("placer : pas de propriété moodle sans ressource Moodle", "moodle:" not in open(os.path.join(VAULT, "SmartExplorer", "Note sans Moodle.md"), encoding="utf-8").read())

# Relais (fonctions) : fiches reçues avant la carte, rapprochées par cmid
import plan_relais
poser_fiche("20261123-100000-a030", etat="recu", moodle={"cmid": "102", "cours": None, "cours_id": None})
poser_fiche("20261123-100000-a031", etat="recu", moodle={"cmid": "999", "cours": None, "cours_id": None})
plan_relais._lier_fiches(CFG, commun.toutes_les_fiches(CFG), "4242", "MAS1_IA", c2["ressources"])
verif("rapprochement par cmid sans identifiant de cours", commun.lire_fiche(CFG, "20261123-100000-a030")["moodle"].get("cours") == "MAS1_IA"
      and commun.lire_fiche(CFG, "20261123-100000-a031")["moodle"].get("cours") is None)

# plan_etat : libellés en texte brut pour le menu, la note garde ses échappements
brut = copy.deepcopy(c2)
brut["ressources"]["104"]["nom"] = "Slides_1 [v2]"
lib = [d["libelle"] for d in plan_relais._resume_cours(CFG, brut, commun.toutes_les_fiches(CFG))["differences_nouvelles"] if d["cmid"] == "104"]
verif("plan_etat : libellé en texte brut", lib and "« Slides_1 [v2] »" in lib[0], lib)
verif("note : échappements gardés", "Slides\\_1 \\[v2\\]" in carte.rendre(brut, bilan, CFG))
carte.ecrire(CFG, c2, historique=False)

# Carte : carte.json illisible mis de côté et journalisé ; écriture sans fichier temporaire restant
d_sem = commun.dossier_cours(CFG, "MAS1_Séminaire de restructuration")
os.makedirs(d_sem, exist_ok=True)
open(os.path.join(d_sem, "carte.json"), "w", encoding="utf-8").write("{ pas du json")
verif("carte illisible : traitée comme absente", carte.lire(CFG, "MAS1_Séminaire de restructuration") is None)
verif("carte illisible : mise de côté", not os.path.exists(os.path.join(d_sem, "carte.json"))
      and any(n.startswith("carte.json.illisible-") for n in os.listdir(d_sem)), os.listdir(d_sem))
verif("carte illisible : journalisée", "illisible" in open(os.path.join(d_sem, "journal.log"), encoding="utf-8").read())
verif("écriture : aucun fichier temporaire restant", not [n for n in os.listdir(commun.dossier_cours(CFG, "MAS1_IA")) if n.endswith(".tmp")])

# Pages réelles (hors dépôt) : seulement si présentes
REEL = os.path.join(ICI, "moodle")
if os.path.isdir(REEL):
    attendu = {"afi": 7, "controle": 12, "ia": 3}
    for nom, n in attendu.items():
        chemin = os.path.join(REEL, nom + ".html")
        if os.path.exists(chemin):
            r = moodle.analyser(open(chemin, encoding="utf-8").read())
            verif(f"page réelle {nom} : {n} sections", len(r["sections"]) == n, len(r["sections"]))
            if nom == "ia":
                types = [x["type"] for x in r["ressources"].values()]
                verif("page réelle ia : un dossier, aucun label", "folder" in types and "label" not in types, sorted(set(types)))

# Relais : actions du plan, de bout en bout (second bac à sable, sans fiche, relais réel, faux Claude)
import base64, struct, subprocess, time
BASE2 = os.path.join(ICI, "bac_plan_relais")
if os.path.exists(BASE2):
    shutil.rmtree(BASE2)
INSTALL2 = os.path.join(BASE2, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL2, "programme"))
VAULT2 = os.path.join(BASE2, "vault")
ARRIVEE2 = os.path.join(BASE2, "arrivee")
for d in ("MAS1_IA", "MAS1_Séminaire de restructuration"):
    os.makedirs(os.path.join(VAULT2, d))
os.makedirs(ARRIVEE2)
cmd2 = os.path.join(ICI, "faux_claude_plan.cmd")
open(cmd2, "w").write(f'@echo off\r\n"{sys.executable}" "{os.path.join(ICI, "faux_claude.py")}"\r\n')
json.dump({"vault": VAULT2, "arrivee": ARRIVEE2, "squelette_auto": False, "claude": cmd2, "skill": os.path.join(INSTALL2, "programme", "skill")},
          open(os.path.join(INSTALL2, "config.json"), "w", encoding="utf-8-sig"), ensure_ascii=False)
RELAIS2 = os.path.join(INSTALL2, "programme", "relais.py")
PDF_B64 = base64.b64encode(b"%PDF-1.4\n" + b"0" * 500).decode()

def appel(msg):
    data = json.dumps(msg).encode()
    p = subprocess.run([sys.executable, "-u", RELAIS2, "chrome-extension://test/"], input=struct.pack("<I", len(data)) + data,
                       capture_output=True, timeout=60)
    n = struct.unpack("<I", p.stdout[:4])[0]
    return json.loads(p.stdout[4:4 + n].decode())

def attendre(ident):
    for _ in range(60):
        e = appel({"action": "etat"})
        f = next(x for x in e["actives"] + e["archive"] if x["id"] == ident)
        if f["etat"] in ("prete", "erreur"):
            return f
        time.sleep(1)
    raise SystemExit("conversion trop longue")

ATTENTE = os.path.join(ARRIVEE2, "cours", "_attente")
def attente_vide():
    return not os.path.isdir(ATTENTE) or not os.listdir(ATTENTE)
r = appel({"action": "cartographier", "html": html, "url": URL_MINI, "titre": "Cours Test"})
verif("relais : cours à confirmer", r.get("ok") and r.get("besoin_cours") and r.get("moodle_id") == "4242"
      and r.get("cours_moodle", {}).get("nom") == "Cours Test 2026-2027" and "cours_propose" in r, r)
verif("relais : page gardée en attente", os.listdir(ATTENTE) == ["4242.html"] if os.path.isdir(ATTENTE) else False)
r = appel({"action": "cartographier", "moodle_id": "4242", "cours_vault": "Inventé"})
verif("relais : cours inconnu refusé", not r.get("ok") and "cours inconnu" in r.get("refus", ""), r)
r = appel({"action": "cartographier", "moodle_id": "../x", "cours_vault": "MAS1_IA"})
verif("relais : identifiant Moodle hors format refusé", not r.get("ok"), r)
r = appel({"action": "cartographier", "moodle_id": "4242", "cours_vault": "MAS1_IA"})
verif("relais : carte créée après confirmation", r.get("ok") and r.get("slug") == "MAS1_IA" and r.get("bilan", {}).get("total") == 6
      and len(r.get("differences_nouvelles", [])) == 6, r)
dif = (appel({"action": "plan_etat"}).get("cours") or [{}])[0].get("differences_nouvelles", [])
verif("relais : plan_etat, une différence porte un libellé lisible", len(dif) == 6 and all(d.get("libelle") for d in dif), dif)
verif("relais : fichier d'attente supprimé", attente_vide())
verif("relais : carte et journal du cours", os.path.isfile(os.path.join(ARRIVEE2, "cours", "MAS1_IA", "carte.json"))
      and "\tcartographie\t6\t6" in open(os.path.join(ARRIVEE2, "cours", "MAS1_IA", "journal.log"), encoding="utf-8").read())
r = appel({"action": "cartographier", "html": "<html>Connexion</html>", "url": URL_MINI})
verif("relais : refus page non Moodle", not r.get("ok") and "page de cours Moodle" in r.get("erreur", "") and attente_vide(), r)
time.sleep(1)     # cartes à des secondes différentes, comme en vrai (sinon la note liste les 6 « nouvelles » de la 1re)
r = appel({"action": "cartographier", "html": html, "url": URL_MINI, "titre": "Cours Test"})
verif("relais : seconde carte directe (cours déjà relié)", r.get("ok") and r.get("slug") == "MAS1_IA" and r.get("differences_nouvelles") == []
      and attente_vide(), r)
r = appel({"action": "cartographier", "html": html, "url": URL_MINI, "cours_vault": "MAS1_Séminaire de restructuration"})
verif("relais : cours Moodle déjà relié à un autre cours refusé", not r.get("ok") and "MAS1_IA" in r.get("refus", ""), r)
r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "s1.pdf", "donnees": PDF_B64, "titre": "Slides séance 1",
           "url": "https://moodle.test/pluginfile.php/9/x/slides1.pdf", "moodle": {"cmid": "104", "cours_id": "4242"}})
verif("relais : envoi avec moodle", r.get("ok"), r)
f = attendre(r["id"])
verif("relais : fiche.moodle et cours proposé", f.get("moodle") == {"cmid": "104", "cours": "MAS1_IA"} and f.get("cours_propose") == "MAS1_IA", f)
e = appel({"action": "plan_etat"})
c = e["cours"][0] if e.get("ok") and e.get("cours") else {}
verif("relais : plan_etat, 104 reçue, à mettre à jour", c.get("slug") == "MAS1_IA" and "104" not in [x["cmid"] for x in c.get("a_envoyer", [])]
      and c.get("a_mettre_a_jour") and c.get("derniere_note") is None and c.get("bilan", {}).get("recues") == 1, e)
verif("relais : plan_etat, champs de « à envoyer »", c.get("a_envoyer") and set(c["a_envoyer"][0]) == {"cmid", "nom", "url", "type", "section"}, c.get("a_envoyer"))
n_hist = len(os.listdir(os.path.join(ARRIVEE2, "cours", "MAS1_IA", "historique")))
appel({"action": "plan_etat"})
verif("relais : plan_etat sans changement n'ajoute pas d'historique", len(os.listdir(os.path.join(ARRIVEE2, "cours", "MAS1_IA", "historique"))) == n_hist)
r = appel({"action": "rattacher", "slug": "MAS1_IA", "cmid": "105", "id": f["id"]})
verif("relais : rattacher", r.get("ok") and appel({"action": "etat"})["actives"][0]["moodle"]["cmid"] == "105", r)
r = appel({"action": "rattacher", "slug": "MAS1_IA", "cmid": "999", "id": f["id"]})
verif("relais : rattacher à une ressource inconnue refusé", not r.get("ok"), r)
r = appel({"action": "dossier_fichiers", "moodle_id": "4242", "cmid": "106", "fichiers": [{"nom": "a.pdf", "url": "https://moodle.test/pluginfile.php/1/a.pdf"}]})
verif("relais : fichiers du dossier", r.get("ok") and r.get("nombre") == 1, r)
r = appel({"action": "dossier_fichiers", "moodle_id": "4242", "cmid": "106", "fichiers": [{"nom": "a.pdf", "url": "https://moodle.test/pluginfile.php/1/a.pdf"}, {"nom": "b", "url": "javascript:alert(1)"}]})
verif("relais : fichiers du dossier sans doublon ni adresse douteuse", r.get("ok") and r.get("nombre") == 1, r)
r = appel({"action": "mettre_a_jour", "slug": "MAS1_IA"})
dest2 = os.path.join(VAULT2, "SmartExplorer", "Plan", "MAS1_IA", "Moodle — MAS1_IA.md")
verif("relais : note écrite par Mettre à jour", r.get("ok") and os.path.isfile(dest2) and r.get("lien", "").startswith("obsidian://"), r)
verif("relais : note avec fichier de dossier", "  - [ ] a.pdf" in open(dest2, encoding="utf-8").read() if os.path.isfile(dest2) else False)
e = appel({"action": "plan_etat"})
verif("relais : plus rien à mettre à jour", e.get("ok") and not e["cours"][0]["a_mettre_a_jour"] and e["cours"][0]["derniere_note"], e)
r = appel({"action": "cartographier", "html": html, "url": URL_MINI})
c = appel({"action": "plan_etat"})["cours"][0]
verif("relais : nouvelle carte sans changement, Mettre à jour actif", r.get("ok") and c["a_mettre_a_jour"] and c["differences_nouvelles"] == [], c)
r = appel({"action": "mettre_a_jour", "slug": "MAS1_IA"})
verif("relais : note après la nouvelle carte, changements « Aucun »", r.get("ok") and
      open(dest2, encoding="utf-8").read().rstrip().endswith(chr(10) + "Aucun"), open(dest2, encoding="utf-8").read()[-200:])
verif("relais : fichiers du dossier gardés après la nouvelle carte", "  - [ ] a.pdf" in open(dest2, encoding="utf-8").read())
verif("relais : de nouveau à jour", not appel({"action": "plan_etat"})["cours"][0]["a_mettre_a_jour"])
os.remove(dest2)
verif("relais : note supprimée du vault, à mettre à jour", appel({"action": "plan_etat"})["cours"][0]["a_mettre_a_jour"])
r = appel({"action": "mettre_a_jour", "slug": "MAS1_IA"})
verif("relais : note réécrite, plus rien à mettre à jour", r.get("ok") and os.path.isfile(dest2)
      and not appel({"action": "plan_etat"})["cours"][0]["a_mettre_a_jour"], r)
r = appel({"action": "cartographier", "html": html, "url": URL_MINI, "cours_vault": "MAS1_Séminaire de restructuration"})
verif("relais : refus de liaison avec la marche à suivre", not r.get("ok") and os.path.join(ARRIVEE2, "cours", "MAS1_IA") in r.get("refus", "")
      and "relancez Planifier" in r.get("refus", ""), r)
appel({"action": "rattacher", "slug": "MAS1_IA", "cmid": "104", "id": f["id"]})
verif("relais : à mettre à jour après un rattachement", appel({"action": "plan_etat"})["cours"][0]["a_mettre_a_jour"])
r = appel({"action": "mettre_a_jour", "slug": "MAS1_Séminaire de restructuration"})
verif("relais : mettre à jour un cours sans carte refusé", not r.get("ok") and r.get("refus"), r)
r = appel({"action": "mettre_a_jour", "slug": "../x"})
verif("relais : mettre à jour, nom de cours invalide refusé", not r.get("ok") and r.get("refus"), r)
r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "s2.pdf", "donnees": PDF_B64, "titre": "Autre",
           "url": "https://moodle.test/pluginfile.php/9/x/s2.pdf", "moodle": {"cmid": "777", "cours_id": "9999"}})
f2 = attendre(r["id"])
verif("relais : envoi d'un cours non cartographié, cmid gardé", f2.get("moodle") == {"cmid": "777", "cours": None, "cours_id": "9999"}, f2.get("moodle"))
r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "s3.pdf", "donnees": PDF_B64, "titre": "Autre",
           "url": "https://moodle.test/pluginfile.php/9/x/s3.pdf", "moodle": {"cmid": "../1", "cours_id": "4242"}})
f3 = attendre(r["id"])
verif("relais : cmid hors format ignoré", "moodle" not in f3, f3.get("moodle"))
# Ressource ouverte depuis l'onglet Plan : pas d'identifiant de cours, le cours est retrouvé par le cmid
for cas, m in (("sans identifiant de cours", {"cmid": "102"}), ("identifiant de cours inconnu", {"cmid": "102", "cours_id": "5555"})):
    r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "s4.pdf", "donnees": PDF_B64, "titre": "Syllabus",
               "url": "https://moodle.test/pluginfile.php/9/x/s4.pdf", "moodle": m})
    f4 = attendre(r["id"])
    verif("relais : cours retrouvé par cmid, " + cas, f4.get("moodle") == {"cmid": "102", "cours": "MAS1_IA"} and f4.get("cours_propose") == "MAS1_IA", f4)
r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "s5.pdf", "donnees": PDF_B64, "titre": "Autre",
           "url": "https://moodle.test/pluginfile.php/9/x/s5.pdf", "moodle": {"cmid": "888"}})
f5 = attendre(r["id"])
verif("relais : cmid inconnu sans identifiant de cours, gardé", f5.get("moodle") == {"cmid": "888", "cours": None, "cours_id": None}, f5.get("moodle"))
# Page lue sans aucune ressource alors que la carte en a : refus, carte inchangée
carte_avant = open(os.path.join(ARRIVEE2, "cours", "MAS1_IA", "carte.json"), encoding="utf-8").read()
vide = re.sub(r'<li class="activity.*?</li>', "", html, flags=re.S)
r = appel({"action": "cartographier", "html": vide, "url": URL_MINI})
verif("relais : page sans ressource refusée", not r.get("ok") and "aucune ressource" in r.get("refus", "")
      and open(os.path.join(ARRIVEE2, "cours", "MAS1_IA", "carte.json"), encoding="utf-8").read() == carte_avant, r)
# Nom de dossier de cours avec un caractère interdit : refus clair
os.makedirs(os.path.join(VAULT2, "Cours #2"))
r = appel({"action": "cartographier", "html": html.replace("id=4242", "id=4343"), "url": URL_MINI.replace("4242", "4343"), "cours_vault": "Cours #2"})
verif("relais : nom de dossier de cours interdit refusé", not r.get("ok") and "caractères interdits" in r.get("refus", "")
      and not os.path.exists(os.path.join(ARRIVEE2, "cours", "Cours 2")), r)

ok = sum(1 for _, c in res if c)
print(f"\nOK {ok}/{len(res)}")
sys.exit(0 if ok == len(res) else 1)
