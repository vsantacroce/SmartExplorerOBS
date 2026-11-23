"""Conversions interrompues : détection et relance (relais réel, faux Claude Code, vault de test).

Usage : python tests/essai_reprise.py .      (depuis la racine du dépôt, chemin court sous Windows)
"""
import base64, json, os, shutil, struct, subprocess, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]
BASE = os.path.join(ICI, "bac_reprise")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
VAULT = os.path.join(BASE, "Vault Test")
os.makedirs(os.path.join(VAULT, "MAS1_IA"))
ARRIVEE = os.path.join(BASE, "Obsidian-Arrivée")
os.makedirs(ARRIVEE)
cmd = os.path.join(ICI, "faux_claude.cmd")
with open(cmd, "w") as f:
    f.write(f'@echo off\r\n"{sys.executable}" "{os.path.join(ICI, "faux_claude.py")}"\r\n')
with open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8-sig") as f:
    json.dump({"vault": VAULT, "arrivee": ARRIVEE, "claude": cmd,
               "skill": os.path.join(INSTALL, "programme", "skill")}, f, ensure_ascii=False)
RELAIS = os.path.join(INSTALL, "programme", "relais.py")
sys.path.insert(0, os.path.join(INSTALL, "programme"))
import commun  # noqa: E402

CFG = commun.charger_config()
res = []


def verif(nom, cond, detail=""):
    res.append(bool(cond))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))


def appel(msg):
    data = json.dumps(msg).encode()
    p = subprocess.run([sys.executable, "-u", RELAIS, "chrome-extension://test/"],
                       input=struct.pack("<I", len(data)) + data, capture_output=True, timeout=60)
    n = struct.unpack("<I", p.stdout[:4])[0]
    return json.loads(p.stdout[4:4 + n].decode())


def pid_mort():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def fiche_en_conversion(ident, **champs):
    d = os.path.join(ARRIVEE, ident)
    os.makedirs(os.path.join(d, "source"))
    with open(os.path.join(d, "source", "cours.pdf"), "wb") as f:
        f.write(b"%PDF-1.4\n" + b"0" * 500)
    os.makedirs(os.path.join(d, "travail"))
    with open(os.path.join(d, "travail", "inventaire.json"), "w") as f:
        f.write("{}")
    fiche = {"id": ident, "etat": "en_conversion", "type": "pdf", "nom_fichier": "cours.pdf", "titre": "Cours",
             "recu_le": commun.maintenant(), "debut_conversion": commun.maintenant()}
    fiche.update(champs)
    commun.ecrire_fiche(CFG, fiche)
    return fiche


def lire(ident):
    return commun.lire_fiche(CFG, ident)


# 1. Détection, sans relais
verif("processus vivant reconnu", commun.processus_vivant(os.getpid()))
verif("processus mort reconnu", not commun.processus_vivant(pid_mort()))
verif("pid absurde", not commun.processus_vivant(None) and not commun.processus_vivant("x") and not commun.processus_vivant(-5))

f_mort = fiche_en_conversion("20261124-100000-a001", pid=pid_mort())
verif("pid mort → interrompue", "arrêté" in (commun.conversion_interrompue(CFG, f_mort) or ""))
f_vivant = fiche_en_conversion("20261124-100000-a002", pid=os.getpid())
verif("pid vivant → en cours, même sans progrès depuis longtemps",
      commun.conversion_interrompue(CFG, f_vivant, maintenant_s=time.time() + 5 * 3600) is None)
f_sans_pid = fiche_en_conversion("20261124-100000-a003", etat="recu")
verif("reçue sans pid, récente → en cours", commun.conversion_interrompue(CFG, f_sans_pid) is None)
verif("reçue sans pid, rien depuis 11 min → interrompue",
      "jamais démarré" in (commun.conversion_interrompue(CFG, f_sans_pid, maintenant_s=time.time() + 11 * 60) or ""))
verif("fiche prête jamais interrompue", commun.conversion_interrompue(CFG, dict(f_mort, etat="prete")) is None)

# 2. Relais : l'état marque la fiche, sans toucher aux autres
e = appel({"action": "etat"})
par_id = {x["id"]: x for x in e["actives"]}
verif("etat : fiche au pid mort affichée interrompue", par_id["20261124-100000-a001"]["etat"] == "interrompue", par_id.get("20261124-100000-a001"))
verif("etat : raison lisible", "Conversion interrompue" in (par_id["20261124-100000-a001"].get("erreur") or ""))
verif("etat : fiche enregistrée interrompue", lire("20261124-100000-a001")["etat"] == "interrompue")
verif("etat : conversion vivante inchangée", lire("20261124-100000-a002")["etat"] == "en_conversion")
verif("etat : reçue récente inchangée", lire("20261124-100000-a003")["etat"] == "recu")

# 3. Relances refusées
verif("relance refusée pour une conversion en cours",
      not appel({"action": "relancer", "id": "20261124-100000-a002"})["ok"])
f_erreur_vivante = fiche_en_conversion("20261124-100000-a004", etat="erreur", pid=os.getpid())
verif("relance refusée si le processus tourne encore",
      "tourne encore" in (appel({"action": "relancer", "id": "20261124-100000-a004"}).get("refus") or ""))

# 4. Relance d'une conversion interrompue : elle aboutit, l'essai précédent est gardé
r = appel({"action": "relancer", "id": "20261124-100000-a001"})
verif("relance acceptée", r.get("ok"), r)
for _ in range(60):
    f = lire("20261124-100000-a001")
    if f["etat"] in ("prete", "erreur"):
        break
    time.sleep(1)
verif("conversion relancée prête", f["etat"] == "prete", f.get("erreur"))
verif("compteur de relances", f.get("relances") == 1)
verif("nouveau pid enregistré", f.get("pid") and f["pid"] != f_mort["pid"])
essais = os.path.join(ARRIVEE, "20261124-100000-a001", "essais")
verif("essai précédent gardé dans essais/", os.path.isdir(essais)
      and any(os.path.isfile(os.path.join(essais, x, "travail", "inventaire.json")) for x in os.listdir(essais)))
verif("note livrée", any(n.endswith(".md") for n in os.listdir(os.path.join(ARRIVEE, "20261124-100000-a001", "livraison"))))
verif("relance d'une note prête refusée", not appel({"action": "relancer", "id": "20261124-100000-a001"})["ok"])

print(f"\nOK {sum(res)}/{len(res)}")
sys.exit(0 if all(res) else 1)
