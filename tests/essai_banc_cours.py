"""Banc de cours : liste des éléments, copie brute, manifeste, figeage, estimation, configuration de test. Tourne partout.
    python tests/essai_banc_cours.py <racine du dépôt>"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import banc_cours, commun

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

HTML = open(os.path.join(sys.argv[1], "tests", "fixtures", "moodle_mini.html"), encoding="utf-8").read()
URL = "https://moodle.unil.ch/course/view.php?id=1"

# ── Liste des éléments ──
info = banc_cours.elements(HTML, URL)
el = info["elements"]
par_cmid = {e["cmid"]: e for e in el}
verif("cours reconnu", info["cours"]["id"] == "1" and info["cours"]["nom"] == "Cours Test 2026-2027", info["cours"])
verif("forum non téléchargeable", par_cmid["101"]["telechargeable"] is False)
verif("ressource téléchargeable", par_cmid["102"]["telechargeable"] is True)
verif("lien externe non téléchargeable", par_cmid["105"]["telechargeable"] is False)
verif("dossier téléchargeable", par_cmid["106"]["telechargeable"] is True)
verif("ordre croissant", [e["ordre"] for e in el] == sorted(e["ordre"] for e in el))
verif("section et date reprises", par_cmid["104"]["section"] == "Mardi 15 septembre 2026 : Introduction"
      and par_cmid["104"]["date_section"] == "15.09.2026", par_cmid["104"])

# ── Copie datée ──
racine = tempfile.mkdtemp()
c1 = banc_cours.dossier_copie(racine, "Cours Test 2026-2027", "2026-12-17 10h00")
c2 = banc_cours.dossier_copie(racine, "Cours Test 2026-2027", "2026-12-17 11h00")
verif("deux copies datées distinctes", c1 != c2 and os.path.isdir(c1) and os.path.isdir(c2))
try:
    banc_cours.dossier_copie(racine, "Cours Test 2026-2027", "2026-12-17 10h00"); verif("copie existante refusée", False)
except FileExistsError:
    verif("copie existante refusée", True)

# ── Enregistrement et manifeste ──
banc_cours.ecrire_structure(c1, info)
verif("structure.json écrit", json.load(open(os.path.join(c1, "structure.json"), encoding="utf-8"))["cours"]["id"] == "1")
e = dict(par_cmid["104"], nom_fichier="Slides.pdf")
l1 = banc_cours.enregistrer(c1, e, b"%PDF-1.4 un", "telecharge")
l2 = banc_cours.enregistrer(c1, dict(e, cmid="999"), b"%PDF-1.4 deux", "telecharge")
verif("même nom : deux fichiers", l1["fichier"] != l2["fichier"]
      and os.path.isfile(os.path.join(c1, l1["fichier"])) and os.path.isfile(os.path.join(c1, l2["fichier"])), (l1, l2))
verif("rangé par section", l1["fichier"].startswith("brut/01 "), l1["fichier"])
verif("empreinte et taille", len(l1["sha256"]) == 64 and l1["taille"] == len(b"%PDF-1.4 un"))
l3 = banc_cours.enregistrer(c1, par_cmid["101"], None, "non_telechargeable")
verif("non téléchargeable : ligne sans fichier", l3["statut"] == "non_telechargeable" and l3["fichier"] is None)
l4 = banc_cours.enregistrer(c1, par_cmid["102"], None, "echec")
verif("échec noté", l4["statut"] == "echec")
man = json.load(open(os.path.join(c1, "manifeste.json"), encoding="utf-8"))
verif("manifeste : 4 lignes", len(man["elements"]) == 4, len(man["elements"]))
verif("métadonnées Moodle gardées", man["elements"][0]["cmid"] == "104" and man["elements"][0]["url"].endswith("id=104"))
r = banc_cours.resume(c1)
verif("résumé de la copie", r == {"telecharges": 2, "non_telechargeables": 1, "echecs": 1}, r)

# ── Dossier Moodle en zip ──
import io, zipfile
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as zf:
    zf.writestr("Case Guidelines/a.pdf", b"%PDF A"); zf.writestr("Case Guidelines/b.docx", b"DOCX")
l5 = banc_cours.enregistrer(c1, dict(par_cmid["106"], nom_fichier="Case Guidelines.zip"), z.getvalue(), "telecharge")
verif("dossier décompressé", sorted(l5["contenu"]) == ["a.pdf", "b.docx"], l5)

# ── Figer ──
notes_vault = tempfile.mkdtemp()
os.makedirs(os.path.join(notes_vault, "Attachments - N1"))
open(os.path.join(notes_vault, "N1.md"), "w", encoding="utf-8").write("# N1\ntexte")
open(os.path.join(notes_vault, "Attachments - N1", "img.png"), "wb").write(b"PNG")
f = banc_cours.figer(c1, notes_vault)
verif("figer : notes copiées", os.path.isfile(os.path.join(c1, "notes", "N1.md"))
      and os.path.isfile(os.path.join(c1, "notes", "Attachments - N1", "img.png")))
verif("figer : empreintes", len(f["notes"]) == 2 and all(len(x["sha256"]) == 64 for x in f["notes"]), f)
try:
    banc_cours.figer(c1, notes_vault); verif("re-figer refusé", False)
except FileExistsError:
    verif("re-figer refusé", True)

# ── Estimation ──
arr = tempfile.mkdtemp()
verif("estimation sans suivi", banc_cours.estimer(arr, 10) == {"n": 10, "cout_moyen": 0.30, "total": 3.0})
open(os.path.join(arr, "suivi.csv"), "w", encoding="utf-8-sig").write("id;etat;cout_usd\na;placee;0.20\nb;placee;0.60\nc;erreur;\n")
open(os.path.join(arr, "suivi.csv"), "a", encoding="utf-8").write(
    "x;2026-12-01;pdf;7;False;https://m/x.pdf;prete;79;1.00;7;15;2357;277183;0;0\n")   # ligne au nouveau format (15 colonnes)
verif("estimation : formats mélangés lus", banc_cours.estimer(arr, 3) == {"n": 3, "cout_moyen": 0.6, "total": 1.8}, banc_cours.estimer(arr, 3))
open(os.path.join(arr, "suivi.csv"), "w", encoding="utf-8-sig").write("id;etat;cout_usd\na;placee;0.20\nb;placee;0.60\nc;erreur;\n")
verif("estimation depuis suivi.csv", banc_cours.estimer(arr, 10) == {"n": 10, "cout_moyen": 0.40, "total": 4.0}, banc_cours.estimer(arr, 10))

# ── Configuration de test ──
cfg_test = os.path.join(tempfile.mkdtemp(), "config.test.json")
json.dump({"vault": "/v/test", "arrivee": "/a/test"}, open(cfg_test, "w", encoding="utf-8"))
os.environ["SMARTEXPLORER_CONFIG"] = cfg_test
verif("config de test lue", commun.chemin_config() == cfg_test and commun.charger_config()["vault"] == "/v/test")
del os.environ["SMARTEXPLORER_CONFIG"]
verif("config réelle par défaut", commun.chemin_config() == os.path.join(commun.RACINE, "config.json"))

print(f"\n{sum(res)}/{len(res)} réussis")
sys.exit(0 if all(res) else 1)
