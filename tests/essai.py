"""Essai de bout en bout du relais, de la conversion (faux Claude) et de Placer, sur un vault de test."""
import base64, json, os, shutil, struct, subprocess, sys, time

os.environ["SMARTEXPLORER_SANS_RECONCILIATION"] = "1"     # les essais ne lancent pas de vraie réconciliation

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]                                   # dossier SmartExplorerOBS
BASE = os.path.join(ICI, "bac")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
VAULT = os.path.join(BASE, "Vault Test")
for d in ("MAS1_IA", "MAS1_Séminaire de restructuration", "PASS", ".obsidian", "VAULT CONCEPTS", "MAS1_IA/Séance 1"):
    os.makedirs(os.path.join(VAULT, d))
open(os.path.join(VAULT, "MAS1_IA", "Séance 1", "doublon.png"), "wb").write(b"x")
ARRIVEE = os.path.join(BASE, "Obsidian-Arrivée")
cmd = os.path.join(ICI, "faux_claude.cmd")
open(cmd, "w").write(f'@echo off\r\n"{sys.executable}" "{os.path.join(ICI, "faux_claude.py")}"\r\n')
json.dump({"vault": VAULT, "arrivee": ARRIVEE, "squelette_auto": False, "claude": cmd, "skill": os.path.join(INSTALL, "programme", "skill")},
          open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8-sig"), ensure_ascii=False)
RELAIS = os.path.join(INSTALL, "programme", "relais.py")

def appel(msg):
    data = json.dumps(msg).encode()
    p = subprocess.run([sys.executable, "-u", RELAIS, "chrome-extension://test/"], input=struct.pack("<I", len(data)) + data,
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

res = []
def verif(nom, cond, detail=""):
    res.append((nom, bool(cond)))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

print(appel({"action": "ping"}))
e = appel({"action": "etat"})
verif("liste des cours (PASS, .obsidian, VAULT CONCEPTS exclus)", e["cours"] == ["MAS1_IA", "MAS1_Séminaire de restructuration"], e["cours"])

r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "x.pdf", "donnees": base64.b64encode(b"<html>login</html>" * 20).decode()})
verif("refus d'un faux PDF (page de connexion)", not r["ok"] and "PDF" in r.get("erreur", ""), r)

pdf = b"%PDF-1.4\n" + b"0" * 500
r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "Evaluation - Theorie - Partie 2.pdf", "donnees": base64.b64encode(pdf).decode(),
           "titre": "Evaluation", "url": "https://moodle.example/pluginfile.php/1/x.pdf",
           "indices": {"cours_moodle": "Séminaire de restructuration MCCF"}})
verif("envoi PDF accepté", r["ok"], r)
f = attendre(r["id"])
verif("conversion PDF prête", f["etat"] == "prete", f.get("erreur"))
verif("nom proposé = titre de la note", f.get("nom_propose") == "Évaluation – Théorie partie 2", f.get("nom_propose"))
verif("cours proposé depuis les indices Moodle", f.get("cours_propose") == "MAS1_Séminaire de restructuration", f.get("cours_propose"))
verif("coût et durée mesurés", f["mesures"]["cout_usd"] == 0.4321 and f["mesures"]["duree_s"] is not None, f.get("mesures"))
ident = f["id"]

r = appel({"action": "placer", "id": ident, "nom": "Eval P2", "cours": "Inventé", "ouvrir": False})
verif("refus d'un cours hors liste", not r["ok"] and "cours inconnu" in r["refus"], r)
r = appel({"action": "placer", "id": ident, "nom": "Eval P2", "cours": "PASS", "ouvrir": False})
verif("refus du cours exclu PASS", not r["ok"], r)

r = appel({"action": "placer", "id": ident, "nom": "Eval: P2 / révisée", "cours": "MAS1_Séminaire de restructuration", "ouvrir": False})
verif("placement accepté", r["ok"], r)
depot = os.path.join(VAULT, "SmartExplorer")
note = os.path.join(depot, "Eval P2 révisée.md")
verif("note copiée à plat dans SmartExplorer, nom nettoyé", os.path.isfile(note), os.listdir(depot) if os.path.isdir(depot) else None)
att = os.path.join(depot, "Attachments - Eval P2 révisée")
verif("dossier d'images renommé et copié", os.path.isdir(att) and "EVT_fig01_p01.png" in os.listdir(att), os.listdir(depot))
texte = open(note, encoding="utf-8").read()
verif("propriété cours", 'cours: "MAS1_Séminaire de restructuration"' in texte, texte[:300])
verif("propriété conversion", f'conversion: "{ident}"' in texte)
verif("propriété titre mise à jour", 'titre: "Eval P2 révisée"' in texte)
verif("image en double dans le vault renommée + lien mis à jour",
      "![[doublon-2.png]]" in texte and "doublon-2.png" in os.listdir(att) and "doublon.png" not in os.listdir(att), os.listdir(att))
verif("le vault d'origine n'est pas modifié ailleurs", open(os.path.join(VAULT, "MAS1_IA", "Séance 1", "doublon.png"), "rb").read() == b"x")
verif("lien obsidian://", r["lien"].startswith("obsidian://open?vault=Vault%20Test&file=SmartExplorer/Eval%20P2"), r["lien"])

r = appel({"action": "placer", "id": ident, "nom": "Eval P2 révisée", "cours": "MAS1_IA", "ouvrir": False})
verif("pas de second placement du même document", not r["ok"], r)

# second document, même nom → refus de doublon
r = appel({"action": "envoyer", "type": "web", "html": "<html><body><h1>T</h1></body></html>", "titre": "Page", "url": "https://ex.org/a",
           "images": [{"nom": "img01.png", "donnees": base64.b64encode(b"png").decode()}]})
f2 = attendre(r["id"])
verif("conversion page web prête", f2["etat"] == "prete", f2.get("erreur"))
r = appel({"action": "placer", "id": f2["id"], "nom": "Eval P2 révisée", "cours": "MAS1_IA", "ouvrir": False})
verif("refus si une note du même nom existe", not r["ok"] and "existe déjà" in r["refus"], r)
r = appel({"action": "placer", "id": f2["id"], "nom": "Page web test", "cours": "MAS1_IA", "ouvrir": False})
verif("placement page web avec un autre nom", r["ok"], r)
t2 = open(os.path.join(depot, "Page web test.md"), encoding="utf-8").read()
verif("page web : doublon déjà placé renommé en -3", "![[doublon-3.png]]" in t2, t2)
verif("page web : propriété url ajoutée", 'url: "https://ex.org/a"' in t2)

r = appel({"action": "signaler", "id": ident, "page": "3", "type_defaut": "tableau_faux", "texte": "Tableau p3 coupé en deux."})
verif("signalement enregistré", r["ok"] and r["nombre"] == 1, r)
r = appel({"action": "signaler", "id": ident, "texte": "  "})
verif("signalement vide refusé", not r["ok"], r)
r = appel({"action": "ecarter", "id": ident})
verif("impossible d'écarter un document placé", not r["ok"], r)
e = appel({"action": "etat"})
verif("archive : 2 documents placés, signalement visible",
      len(e["archive"]) == 2 and any(len(x.get("signalements", [])) == 1 for x in e["archive"]), [x.get("nom") for x in e["archive"]])
suivi = open(os.path.join(ARRIVEE, "suivi.csv"), encoding="utf-8-sig").read().splitlines()
verif("suivi.csv : une ligne par conversion", len(suivi) == 3, suivi)
places_log = open(os.path.join(ARRIVEE, "journal", "places.log"), encoding="utf-8").read().splitlines()
verif("journal des placements (hors notes du Conceptual Vault)",
      len([l for l in places_log if l.split("\t")[1:2] != ["concepts"]]) == 2, places_log)
r = appel({"action": "placer", "id": "../../x", "nom": "a", "cours": "MAS1_IA"})
verif("identifiant hors format refusé", not r["ok"], r)
contenu_depot = sorted(x for x in os.listdir(depot) if x != "Conceptual Vault")   # 2C : notes des concepts à part
verif("SmartExplorer ne contient que les 2 notes et leurs images (et le Conceptual Vault)", len(contenu_depot) == 4, contenu_depot)

print()
print(f"{sum(ok for _, ok in res)}/{len(res)} vérifications réussies")
