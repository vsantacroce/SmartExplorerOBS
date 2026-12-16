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
    json.dump({"vault": VAULT, "arrivee": ARRIVEE, "squelette_auto": False, "claude": cmd,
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
verif("relance : jeton d'essai écrit", len(f.get("essai") or "") == 16, f.get("essai"))
verif("relance réussie : erreur et interruption effacées", "erreur" not in f and "interrompue_le" not in f, f)
verif("relance : date de création du processus notée", os.name != "nt" or isinstance(f.get("pid_cree"), int), f.get("pid_cree"))

# 5. Numéro de processus réutilisé, doute → vivant
import ctypes  # noqa: E402
import convertir  # noqa: E402
import relais  # noqa: E402

if os.name == "nt":
    moi = commun.creation_processus()
    verif("date de création du processus courant lue", isinstance(moi, int) and moi > 0, moi)
    verif("date de création par pid = processus courant", commun.creation_processus(os.getpid()) == moi)
    verif("pid vivant, bonne date de création → vivant", commun.processus_vivant(os.getpid(), moi))
    verif("pid vivant, date de création voisine (< 2 s) → vivant", commun.processus_vivant(os.getpid(), moi + 10_000_000))
    verif("pid réutilisé (autre date de création) → mort", not commun.processus_vivant(os.getpid(), moi - 3600 * 10_000_000))
    f_reutilise = fiche_en_conversion("20261124-100000-a005", pid=os.getpid(), pid_cree=moi - 3600 * 10_000_000)
    verif("pid réutilisé → interrompue", "arrêté" in (commun.conversion_interrompue(CFG, f_reutilise) or ""))

    class FauxKernel:
        """OpenProcess / GetExitCodeProcess qui échouent comme Windows le ferait."""
        def __init__(self, erreur=0, ouvre=False, code=None):
            self.erreur, self.ouvre, self.code = erreur, ouvre, code

        def OpenProcess(self, *a):
            ctypes.set_last_error(self.erreur)
            return 1 if self.ouvre else 0

        def GetExitCodeProcess(self, h, code):
            if self.code is None:
                return 0
            code._obj.value = self.code
            return 1

        def CloseHandle(self, h):
            return 1

    vrai_k32 = commun._K32
    try:
        commun._K32 = FauxKernel(erreur=5)
        verif("OpenProcess : accès refusé (5) → vivant", commun.processus_vivant(1234))
        commun._K32 = FauxKernel(erreur=87)
        verif("OpenProcess : paramètre invalide (87) → mort", not commun.processus_vivant(1234))
        commun._K32 = FauxKernel(ouvre=True)
        verif("GetExitCodeProcess en échec → vivant", commun.processus_vivant(1234))
        commun._K32 = FauxKernel(ouvre=True, code=0)
        verif("code de sortie ≠ 259 → mort", not commun.processus_vivant(1234))
    finally:
        commun._K32 = vrai_k32
else:
    import errno
    vrai_kill = os.kill
    try:
        def kill_refuse(pid, sig):
            raise PermissionError(errno.EPERM, "refusé")
        os.kill = kill_refuse
        verif("os.kill : accès refusé → vivant", commun.processus_vivant(1234))
    finally:
        os.kill = vrai_kill

# 6. Fiche en conversion sans pid (d'avant le suivi des processus) : seul le délai maximal tranche
f_ancienne = fiche_en_conversion("20261124-100000-a006")
verif("ancienne en conversion, sans progrès depuis 11 min → en cours",
      commun.conversion_interrompue(CFG, f_ancienne, maintenant_s=time.time() + 11 * 60) is None)
verif("ancienne en conversion depuis 3 h → en cours",
      commun.conversion_interrompue(CFG, f_ancienne, maintenant_s=time.time() + 3 * 3600) is None)
verif("ancienne en conversion depuis 3 h 20 → interrompue",
      commun.conversion_interrompue(CFG, f_ancienne, maintenant_s=time.time() + 3 * 3600 + 20 * 60) is not None)
appel({"action": "etat"})
verif("etat : ancienne en conversion récente inchangée", lire("20261124-100000-a006")["etat"] == "en_conversion")
verif("marquer_interrompue : fiche illisible → None", relais.marquer_interrompue(CFG, "pas-un-id", "x") is None)


# 7. Jeton d'essai : un processus périmé n'écrit rien ; une réussite efface l'erreur précédente
def fiche_recue(ident, **champs):
    fiche = fiche_en_conversion(ident, etat="recu", type="web", nom_fichier="page.html", **champs)
    fiche.pop("debut_conversion", None)
    commun.ecrire_fiche(CFG, fiche)
    return fiche


def octets_fiche(ident):
    with open(commun.dossier(CFG, ident, "fiche.json"), "rb") as fh:
        return fh.read()


def faux_appel_reussi(cfg, consigne, travail, dossiers):
    os.makedirs(os.path.join(travail, "livraison"), exist_ok=True)
    with open(os.path.join(travail, "livraison", "Note.md"), "w", encoding="utf-8") as fh:
        fh.write("# Note\n")
    with open(os.path.join(travail, "resume.json"), "w", encoding="utf-8") as fh:
        fh.write("{}")
    return 0, {}, ""


vrai_appel = convertir.appeler_claude
try:
    fiche_recue("20261124-100000-a007", essai="nouveau")
    avant = octets_fiche("20261124-100000-a007")
    convertir.main("20261124-100000-a007", essai="ancien")
    verif("processus au jeton périmé : fiche inchangée au démarrage", octets_fiche("20261124-100000-a007") == avant)
    fiche_recue("20261124-100000-a008", essai="nouveau", erreur="ancienne erreur")
    fiche_bis = lire("20261124-100000-a008")
    fiche_bis.update(etat="en_conversion")
    commun.ecrire_fiche(CFG, fiche_bis)
    avant = octets_fiche("20261124-100000-a008")
    convertir.main("20261124-100000-a008", essai="nouveau")
    verif("fiche déjà en conversion : second processus n'écrit rien", octets_fiche("20261124-100000-a008") == avant)

    def faux_appel_puis_relance(cfg, consigne, travail, dossiers):
        autre = lire("20261124-100000-a009")
        autre.update(etat="recu", essai="relance")          # relancée pendant la conversion
        for cle in ("pid", "pid_cree", "debut_conversion"):
            autre.pop(cle, None)
        commun.ecrire_fiche(CFG, autre)
        return faux_appel_reussi(cfg, consigne, travail, dossiers)
    convertir.appeler_claude = faux_appel_puis_relance
    fiche_recue("20261124-100000-a009", essai="premier")
    convertir.main("20261124-100000-a009", essai="premier")
    f9 = lire("20261124-100000-a009")
    verif("jeton changé pendant la conversion : résultat non écrit", f9["etat"] == "recu" and f9["essai"] == "relance", f9)

    convertir.appeler_claude = faux_appel_reussi
    fiche_recue("20261124-100000-a010", essai="bon", erreur="Conversion interrompue : x", interrompue_le="2026-11-24T10:00:00")
    convertir.main("20261124-100000-a010", essai="bon")
    f10 = lire("20261124-100000-a010")
    verif("réussite : prête", f10["etat"] == "prete", f10.get("erreur"))
    verif("réussite : erreur et interruption précédentes effacées", "erreur" not in f10 and "interrompue_le" not in f10, f10)
    verif("pid et date de création notés", f10.get("pid") == os.getpid()
          and (os.name != "nt" or f10.get("pid_cree") == commun.creation_processus()))

    def faux_appel_rate(cfg, consigne, travail, dossiers):
        return 1, {}, "panne"
    convertir.appeler_claude = faux_appel_rate
    fiche_recue("20261124-100000-a011", essai="bon")
    convertir.main("20261124-100000-a011", essai="bon")
    verif("échec : erreur gardée", lire("20261124-100000-a011")["etat"] == "erreur" and "panne" in lire("20261124-100000-a011")["erreur"])

    convertir.appeler_claude = faux_appel_reussi
    fiche_recue("20261124-100000-a012")                    # ancienne fiche, lancée sans jeton
    convertir.main("20261124-100000-a012")
    verif("sans jeton (anciens lancements) : comme avant", lire("20261124-100000-a012")["etat"] == "prete")
finally:
    convertir.appeler_claude = vrai_appel

# 8. Relance : rangement impossible, lancement impossible
if os.name == "nt":
    fiche_en_conversion("20261124-100000-a013", etat="interrompue", erreur="Conversion interrompue : x")
    occupe = open(os.path.join(ARRIVEE, "20261124-100000-a013", "travail", "inventaire.json"), "rb")
    try:
        r = appel({"action": "relancer", "id": "20261124-100000-a013"})
    finally:
        occupe.close()
    verif("fichier ouvert dans travail/ : refus en français", not r.get("ok")
          and (r.get("refus") or "").startswith("Impossible de ranger l'essai précédent"), r)
    verif("fichier ouvert : fiche toujours interrompue", lire("20261124-100000-a013")["etat"] == "interrompue")
    r = appel({"action": "relancer", "id": "20261124-100000-a013"})
    verif("fichier refermé : relance acceptée", r.get("ok"), r)
    for _ in range(60):
        if lire("20261124-100000-a013")["etat"] in ("prete", "erreur"):
            break
        time.sleep(1)
    d13 = os.path.join(ARRIVEE, "20261124-100000-a013", "essais")
    verif("un dossier d'essai par relance", len(os.listdir(d13)) == 1, os.listdir(d13))

fiche_en_conversion("20261124-100000-a014", etat="erreur", erreur="panne")
vrai_lancer = relais.lancer_conversion
try:
    def lancer_rate(cfg, ident, essai=None):
        raise RuntimeError("impossible de lancer la conversion")
    relais.lancer_conversion = lancer_rate
    r = relais.action_relancer(CFG, {"id": "20261124-100000-a014"})
finally:
    relais.lancer_conversion = vrai_lancer
f14 = lire("20261124-100000-a014")
verif("lancement impossible : refus", not r.get("ok") and "relancée" in (r.get("refus") or ""), r)
verif("lancement impossible : état précédent rétabli", f14["etat"] == "erreur" and f14.get("erreur") == "panne", f14)

print(f"\nOK {sum(res)}/{len(res)}")
sys.exit(0 if all(res) else 1)
