"""Doublons : un document déjà envoyé (même fichier, même adresse Moodle, même ressource) est reconnu. Tourne partout.
    python tests/essai_doublons.py <racine du dépôt>"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import commun, doublons

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

U9 = "https://moodle.unil.ch/pluginfile.php/3979246/mod_resource/content/9/Assainissement%20-%20th%C3%A9orie.pdf"
U0 = "https://moodle.unil.ch/pluginfile.php/3979246/mod_resource/content/0/Assainissement - théorie.pdf?forcedownload=1"
verif("adresse : révision, paramètres et accents ignorés", doublons.cle_url(U9) == doublons.cle_url(U0), (doublons.cle_url(U9), doublons.cle_url(U0)))
verif("adresse : deux cours différents restent différents",
      doublons.cle_url("https://moodle.unil.ch/course/view.php?id=1") != doublons.cle_url("https://moodle.unil.ch/course/view.php?id=2"))
verif("adresse vide", doublons.cle_url(None) == "" and doublons.cle_url("") == "")

base = tempfile.mkdtemp(); vault = os.path.join(base, "Vault"); arrivee = os.path.join(base, "Arrivée")
os.makedirs(os.path.join(vault, "SmartExplorer", "Archiver")); os.makedirs(os.path.join(vault, "Cours"))
cfg = {"vault": vault, "arrivee": arrivee, "dossier_depot": "SmartExplorer"}
def fiche(ident, etat, url, pdf=b"%PDF-1.4 A" * 20, **x):
    os.makedirs(commun.dossier(cfg, ident, "source"), exist_ok=True)
    open(commun.dossier(cfg, ident, "source", "c.pdf"), "wb").write(pdf)
    f = {"id": ident, "etat": etat, "type": "pdf", "url": url, "nom_fichier": "c.pdf", "nom_propose": "N " + ident[-4:], **x}
    commun.ecrire_fiche(cfg, f); return f
def note(rel, texte):
    open(os.path.join(vault, rel), "w", encoding="utf-8").write(texte)

note("Cours/Topic 8.md", f'---\ntype: document\nsource: Assainissement - théorie.pdf\nconversion: "20261201-131715-431c"\nurl: "{U9}"\nmoodle: "2194942"\n---\n# T\n')
note("Cours/Ancienne.md", '---\ntype: seance\nsource: "https://moodle.unil.ch/pluginfile.php/1/mod_resource/content/2/Vieux.pdf"\n---\n')
note("Cours/Mock (squelette).md", '---\ntype: squelette\nconversion: "20261130-151621-c1d7"\nsquelette: true\nsource: "https://moodle.unil.ch/pluginfile.php/4132147/mod_resource/content/0/Mock.pdf"\n---\n')
note("SmartExplorer/Archiver/Topic 8 (squelette).md", f'---\ntype: squelette\nsource: "{U9}"\nsquelette: true\n---\n')
note("Cours/Moodle — C.md", '---\ntype: carte-moodle\nsource: "https://moodle.unil.ch/course/view.php?id=38075"\n---\n')
fiche("20261201-131715-431c", "placee", U9, chemin_vault="Cours/Topic 8.md")
attente = fiche("20261201-123103-79ec", "prete", U0)
autre = fiche("20261124-140448-7aaf", "prete", "https://moodle.unil.ch/pluginfile.php/4141956/mod_resource/content/0/Lambda.pdf", pdf=b"%PDF-1.4 L" * 20)
page = fiche("20261201-141505-f352", "prete", "https://moodle.unil.ch/course/view.php?id=38075", pdf=b"%PDF-1.4 P" * 20)

t = doublons.deja_dans_le_vault(doublons.chercher(cfg, ident=attente["id"], url=attente["url"], empreinte=doublons.empreinte_octets(b"%PDF-1.4 A" * 20)))
verif("note en attente déjà dans le vault : trouvée une fois, par le fichier et l'adresse", len(t) == 1 and t[0]["chemin"] == "Cours/Topic 8.md"
      and "même fichier" in t[0]["raison"] and "même adresse Moodle" in t[0]["raison"], t)
verif("phrase lisible", doublons.phrase(t).startswith("déjà dans Obsidian : Topic 8 ("), doublons.phrase(t))
verif("autre document : rien", doublons.chercher(cfg, ident=autre["id"], url=autre["url"]) == [])
verif("squelette archivé et carte Moodle ne comptent pas", doublons.deja_dans_le_vault(doublons.chercher(cfg, ident=page["id"], url=page["url"])) == [])
r = doublons.chercher(cfg, url="https://ailleurs.ch/copie.pdf", empreinte=doublons.empreinte_octets(b"%PDF-1.4 L" * 20))
verif("même PDF sous une autre adresse : vu par l'empreinte (en attente)", len(r) == 1 and r[0]["etat"] == "prete" and r[0]["id"] == autre["id"], r)
verif("même ressource Moodle (cmid)", len(doublons.chercher(cfg, cmid="77", fiches=[{"id": "x", "etat": "en_conversion", "moodle": {"cmid": "77"}}], notes=[], empr={})) == 1)
verif("fiche écartée ignorée", doublons.chercher(cfg, url=U9, fiches=[{"id": "y", "etat": "ecartee", "url": U9}], notes=[], empr={}) == [])
verif("note placée effacée du vault : plus comptée",
      doublons.chercher(cfg, url=U9, fiches=[{"id": "z", "etat": "placee", "url": U9, "chemin_vault": "Cours/Effacée.md"}], notes=[], empr={}) == [])
verif("même conversion (propriété conversion)", doublons.chercher(cfg, ident="20261201-131715-431c", fiches=[], empr={})[0]["raison"] == "même conversion")
note("Cours/Topic 8.md", '---\ntype: document\n---\nchangée\n')
os.utime(os.path.join(vault, "Cours/Topic 8.md"), (1, 1))
verif("note sans source après modification : plus comptée", doublons.chercher(cfg, url=U9, fiches=[], empr={}) == [])
note("Cours/Topic 8.md", f'---\ntype: document\nsource: Assainissement - théorie.pdf\nurl: "{U9}"\nmoodle: "2194942"\n---\n')
verif("note : adresse dans « url », ressource dans « moodle »", [t["raison"] for t in doublons.chercher(cfg, url=U0, cmid="2194942", fiches=[], empr={})] == ["même adresse Moodle, même ressource Moodle"])
verif("ancienne note : adresse dans « source »", len(doublons.chercher(cfg, url="https://moodle.unil.ch/pluginfile.php/1/mod_resource/content/0/Vieux.pdf", fiches=[], empr={})) == 1)
verif("squelette seul dans le vault : le document n'est pas « déjà envoyé »",
      doublons.chercher(cfg, ident="20261130-151621-c1d7", url="https://moodle.unil.ch/pluginfile.php/4132147/mod_resource/content/0/Mock.pdf", fiches=[], empr={}) == [])
verif("caches écrits hors du vault", os.path.isfile(os.path.join(arrivee, ".cache", "notes-vault.json")) and not os.path.exists(os.path.join(vault, ".cache")))
verif("dossier .cache non pris pour une fiche", all(f["id"] != ".cache" for f in commun.toutes_les_fiches(cfg)))

print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
