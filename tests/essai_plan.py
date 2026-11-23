"""Essai du chantier 1 (carte Moodle) : analyse d'une page de cours, sur une page de test sans donnée personnelle."""
import os, shutil, sys

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]                                   # dossier SmartExplorerOBS
BASE = os.path.join(ICI, "bac_plan")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
sys.path.insert(0, os.path.join(INSTALL, "programme"))

res = []
def verif(nom, cond, detail=""):
    res.append((nom, bool(cond)))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

import moodle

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

ok = sum(1 for _, c in res if c)
print(f"\nOK {ok}/{len(res)}")
sys.exit(0 if ok == len(res) else 1)
