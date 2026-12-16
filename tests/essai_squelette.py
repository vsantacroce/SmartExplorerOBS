"""Squelette → notes dans le vault → note complète avec les notes → squelette archivé."""
import base64, json, os, shutil, struct, subprocess, sys, time
import fitz

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]
BASE = os.path.join(ICI, "bac_sq")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
VAULT = os.path.join(BASE, "Vault Test")
os.makedirs(os.path.join(VAULT, "MAS1_Séminaire de restructuration"))
ARRIVEE = os.path.join(BASE, "Arrivée")
cmd = os.path.join(ICI, "faux_claude_slides.cmd")
open(cmd, "w").write(f'@echo off\r\n"{sys.executable}" "{os.path.join(ICI, "faux_claude_slides.py")}"\r\n')
json.dump({"vault": VAULT, "arrivee": ARRIVEE, "squelette_auto": False, "claude": cmd}, open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8"), ensure_ascii=False)
RELAIS = os.path.join(INSTALL, "programme", "relais.py")

def appel(msg):
    data = json.dumps(msg).encode()
    p = subprocess.run([sys.executable, "-u", RELAIS, "x"], input=struct.pack("<I", len(data)) + data, capture_output=True, timeout=60)
    n = struct.unpack("<I", p.stdout[:4])[0]
    return json.loads(p.stdout[4:4 + n].decode())

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

# PDF de 3 diapositives (paysage), titre en grand en haut
doc = fitz.open()
for t in ("Introduction", "Les modes de fusion", "Conclusion"):
    p = doc.new_page(width=960, height=540)
    p.insert_text((60, 90), t, fontsize=36)
    p.insert_text((60, 200), "Texte de la diapositive " + t, fontsize=18)
pdf = doc.tobytes()

r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "Fusion - Theorie.pdf", "donnees": base64.b64encode(pdf).decode(),
           "titre": "Fusion - Théorie.pdf", "url": "https://moodle.example/f.pdf", "indices": {"cours_moodle": "Séminaire de restructuration"}})
ident = r["id"]
f = json.load(open(os.path.join(ARRIVEE, ident, "fiche.json"), encoding="utf-8"))
verif("squelette créé à la réception", f["squelette"]["etat"] == "pret" and f["squelette"]["libelle"] == "Diapo", f.get("squelette"))
sq_txt = open(os.path.join(ARRIVEE, ident, "squelette.md"), encoding="utf-8").read()
verif("titres des diapositives lus dans le PDF", "## Diapo 2 — Les modes de fusion" in sq_txt and "## Diapo 3 — Conclusion" in sq_txt, sq_txt)
verif("pages comptées", f.get("pages") == 3)

r = appel({"action": "placer_squelette", "id": ident, "nom": "Fusion - Théorie", "cours": "MAS1_Séminaire de restructuration", "ouvrir": False})
verif("squelette placé", r["ok"], r)
chemin_sq = os.path.join(VAULT, "SmartExplorer", "Fusion - Théorie.md")
verif("squelette dans SmartExplorer", os.path.isfile(chemin_sq))
r = appel({"action": "placer_squelette", "id": ident, "nom": "Fusion - Théorie", "cours": "MAS1_Séminaire de restructuration", "ouvrir": False})
verif("pas de second placement du squelette", not r["ok"], r)

# l'utilisateur écrit ses notes dans Obsidian
t = open(chemin_sq, encoding="utf-8").read()
t = t.replace("## Diapo 2 — Les modes de fusion\n", "## Diapo 2 — Les modes de fusion\nle prof insiste : absorption = cas le + fréquent\n- question d'examen 2025\n")
t = t.replace("## Diapo 1 — Introduction\n", "Cours du 17.11, salle 2034\n## Diapo 1 — Introduction\n") if False else t
t = t.replace("# Fusion - Théorie\n", "# Fusion - Théorie\n\nCours du 17.11, salle 2034\n", 1)
t = t.rstrip() + "\n\n## Diapo 9 — ajoutée par moi\nnote sur une diapo absente\n"
open(chemin_sq, "w", encoding="utf-8").write(t)
original = t

for _ in range(30):
    f = json.load(open(os.path.join(ARRIVEE, ident, "fiche.json"), encoding="utf-8"))
    if f["etat"] in ("prete", "erreur"):
        break
    time.sleep(1)
verif("note complète prête", f["etat"] == "prete", f.get("erreur"))

r = appel({"action": "placer", "id": ident, "nom": "Fusion - Théorie", "cours": "MAS1_Séminaire de restructuration", "ouvrir": False})
verif("refus pendant l'écriture (squelette modifié il y a < 20 s)", not r["ok"] and "20 secondes" in r["refus"], r)
os.utime(chemin_sq, (time.time() - 60, time.time() - 60))

r = appel({"action": "placer", "id": ident, "nom": "Fusion - Théorie", "cours": "MAS1_Séminaire de restructuration", "ouvrir": False})
verif("note complète placée avec les notes", r["ok"], r)
final = open(chemin_sq, encoding="utf-8").read()
i2, i3 = final.index("## Diapo 2"), final.index("## Diapo 3")
bloc2 = final[i2:i3]
verif("notes de la diapo 2 sous la diapo 2, après son texte",
      "> [!mes-notes] ✍️ Mes notes\n> le prof insiste : absorption = cas le + fréquent\n> - question d'examen 2025" in bloc2
      and bloc2.index("Fusion par combinaison") < bloc2.index("Mes notes"), bloc2)
verif("notes générales en tête", "> [!mes-notes] ✍️ Mes notes générales\n> Cours du 17.11, salle 2034" in final.split("## Diapo 1")[0], final[:600])
verif("note d'une diapo absente gardée en fin de note", "## ✍️ Notes non rattachées" in final and "> note sur une diapo absente" in final)
verif("images de la note complète copiées", os.path.isfile(os.path.join(VAULT, "SmartExplorer", "Attachments - Fusion - Théorie", "FT_fig02_p02.png")))
archive = os.path.join(VAULT, "SmartExplorer", "Archiver", "Fusion - Théorie (squelette).md")
verif("squelette rangé dans SmartExplorer/Archiver, contenu intact", os.path.isfile(archive) and open(archive, encoding="utf-8").read() == original)
verif("copie de sécurité dans le dossier d'arrivée", os.path.isfile(os.path.join(ARRIVEE, ident, "squelette_avec_notes.md")))
print(r["fiche"].get("remarques_placement"))
print(f"\n{sum(res)}/{len(res)} vérifications réussies")
