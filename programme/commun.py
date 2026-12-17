"""commun.py — configuration, fiches et journal, partagés par le relais, la conversion et Placer.

Organisation du dossier d'arrivée (hors du vault) :
    <arrivee>/<id>/fiche.json      état, propositions, choix, mesures
    <arrivee>/<id>/source/         fichier reçu de Brave (PDF, PPTX ou page HTML + images)
    <arrivee>/<id>/travail/        dossier de travail de la conversion
    <arrivee>/<id>/livraison/      note .md + dossier « Attachments - <nom> »
    <arrivee>/journal/*.log        envois, conversions, placements, signalements
    <arrivee>/suivi.csv            une ligne par conversion terminée (durée, coût, contrôle)
    <arrivee>/suivi_resumes.csv    une ligne par résumé terminé (état, durée, coût, tokens, appels)
Un document placé reste dans son dossier : c'est l'archive.
"""
import contextlib
import csv
import datetime as dt
import json
import os
import re
import secrets
import time
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
CONFIG = os.path.join(RACINE, "config.json")

ETATS = ("recu", "en_conversion", "prete", "erreur", "interrompue", "placee", "ecartee")

DELAI_SANS_DEMARRAGE = 10 * 60      # reçu mais jamais démarré (lancement raté) : interrompu après 10 min sans aucun fichier
DELAI_MAX_SANS_PID = 3 * 3600 + 15 * 60   # en conversion sans pid (fiche ancienne) : au-delà du délai de convertir.py (3 h)


def chemin_config():
    """Configuration réelle (config.json), ou de test si SMARTEXPLORER_CONFIG la désigne (banc de cours)."""
    return os.environ.get("SMARTEXPLORER_CONFIG") or CONFIG


def charger_config():
    with open(chemin_config(), encoding="utf-8-sig") as f:      # -sig : PowerShell 5 écrit un BOM
        c = json.load(f)
    c.setdefault("dossier_depot", "SmartExplorer")
    c.setdefault("exclusions_cours", ["PASS", "(Pièces Jointes)", "VAULT CONCEPTS", "_MagnaTabula_test"])
    c.setdefault("skill", os.path.join(ICI, "skill"))
    c.setdefault("banc_cours", os.path.join(os.path.expanduser("~"), "Documents", "Banc cours"))
    return c


def maintenant():
    return dt.datetime.now().isoformat(timespec="seconds")


def nouvel_id():
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)


def dossier(cfg, ident, *sous):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{4}", ident or ""):
        raise ValueError("identifiant invalide")
    return os.path.join(cfg["arrivee"], ident, *sous)


def lire_fiche(cfg, ident):
    with open(dossier(cfg, ident, "fiche.json"), encoding="utf-8") as f:
        return json.load(f)


def ecrire_fiche(cfg, fiche):
    chemin = dossier(cfg, fiche["id"], "fiche.json")
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(fiche, f, ensure_ascii=False, indent=1)
    # Windows refuse de remplacer un fichier ouvert ailleurs (menu, réconciliation, résumé qui relisent la fiche) :
    # nouvel essai pendant 5 secondes au plus, au lieu de perdre l'écriture.
    fin = time.monotonic() + 5
    while True:
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if time.monotonic() >= fin:
                raise
            time.sleep(0.05)


def toutes_les_fiches(cfg):
    res = []
    if not os.path.isdir(cfg["arrivee"]):
        return res
    for nom in sorted(os.listdir(cfg["arrivee"]), reverse=True):
        p = os.path.join(cfg["arrivee"], nom, "fiche.json")
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8") as f:
                    res.append(json.load(f))
            except (OSError, ValueError):
                pass
    return res


def journal(cfg, nom, texte):
    d = os.path.join(cfg["arrivee"], "journal")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, nom + ".log"), "a", encoding="utf-8") as f:
        f.write(f"{maintenant()}\t{texte}\n")


def ajouter_suivi(cfg, fiche):
    chemin = os.path.join(cfg["arrivee"], "suivi.csv")
    m = fiche.get("mesures", {})
    ligne = {
        "id": fiche["id"], "date": fiche.get("recu_le"), "type": fiche.get("type"),
        "pages": fiche.get("pages"), "scan": fiche.get("scan"),
        "source": fiche.get("url") or fiche.get("nom_fichier"), "etat": fiche.get("etat"),
        "duree_s": m.get("duree_s"), "cout_usd": m.get("cout_usd"), "tours": m.get("tours"),
        "tokens_entree": m.get("tokens_entree"), "tokens_sortie": m.get("tokens_sortie"),
        "tokens_cache": m.get("tokens_cache"), "alertes": len(fiche.get("alertes", [])),
        "a_verifier": fiche.get("a_verifier"),
    }
    neuf = not os.path.isfile(chemin)
    with open(chemin, "a", encoding="utf-8-sig" if neuf else "utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ligne), delimiter=";")
        if neuf:
            w.writeheader()
        w.writerow(ligne)


def ajouter_suivi_resume(cfg, fiche):
    """Une ligne par résumé terminé dans <arrivee>/suivi_resumes.csv (`;`, BOM à la création) :
    etat = contenu_etat, mesures depuis mesures_resume."""
    chemin = os.path.join(cfg["arrivee"], "suivi_resumes.csv")
    m = fiche.get("mesures_resume") or {}
    ligne = {"id": fiche["id"], "date": maintenant(), "etat": fiche.get("contenu_etat"),
             "duree_s": m.get("duree_s"), "cout_usd": m.get("cout_usd"), "tokens_entree": m.get("tokens_entree"),
             "tokens_sortie": m.get("tokens_sortie"), "appels": m.get("appels")}
    neuf = not os.path.isfile(chemin)
    with open(chemin, "a", encoding="utf-8-sig" if neuf else "utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ligne), delimiter=";")
        if neuf:
            w.writeheader()
        w.writerow(ligne)


def ajouter_suivi_plan(cfg, fiche):
    """Une ligne par réconciliation terminée dans <arrivee>/suivi_plans.csv (`;`, BOM à la création),
    depuis fiche["plan_reconciliation"]."""
    chemin = os.path.join(cfg["arrivee"], "suivi_plans.csv")
    r = fiche.get("plan_reconciliation") or {}
    ligne = {"id": fiche["id"], "date": maintenant(), "etat": r.get("etat"), "duree_s": r.get("duree_s"),
             "cout_usd": r.get("cout_usd"), "tokens_entree": r.get("tokens_entree"),
             "tokens_sortie": r.get("tokens_sortie"), "propositions": r.get("propositions"),
             "rejets": r.get("rejets")}
    neuf = not os.path.isfile(chemin)
    with open(chemin, "a", encoding="utf-8-sig" if neuf else "utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ligne), delimiter=";")
        if neuf:
            w.writeheader()
        w.writerow(ligne)


# ── Verrou de fichier partagé ───────────────────────────────────

class Occupe(Exception):
    """Un verrou de fichier est tenu par un autre placement, une autre décision ou une autre réconciliation."""


@contextlib.contextmanager
def verrou(chemin, message, attente=10.0, perime=120.0):
    """Verrou exclusif par fichier (O_EXCL) autour de lecture → modification → écriture. Nouvel essai toutes les
    0,05 s jusqu'à `attente` secondes, puis Occupe(message). Un verrou de plus de `perime` secondes
    (programme arrêté en route) est retiré."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    fin = time.monotonic() + attente
    while True:
        try:
            fd = os.open(chemin, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except (FileExistsError, PermissionError):     # PermissionError : verrou en cours de retrait (Windows)
            if os.path.isdir(chemin):
                raise
            try:
                if time.time() - os.path.getmtime(chemin) > perime:
                    os.remove(chemin)
                    continue
            except FileNotFoundError:
                continue
            except OSError:
                pass
            if time.monotonic() >= fin:
                raise Occupe(message) from None
            time.sleep(0.05)
    try:
        try:
            os.write(fd, f"{os.getpid()} {maintenant()}".encode("utf-8"))
        finally:
            os.close(fd)
        yield
    finally:
        try:
            os.remove(chemin)
        except OSError:
            pass


# ── Conversions interrompues ────────────────────────────────────
# La conversion tourne dans un processus détaché (convertir.py) qui note son numéro (pid) dans la fiche.
# Si ce processus n'existe plus alors que la fiche dit « en conversion » (ordinateur éteint ou redémarré,
# processus tué), la conversion est interrompue : rien ne la terminera, l'utilisateur peut la relancer.

_K32 = None
STILL_ACTIVE = 259
ECART_CREATION = 2 * 10_000_000     # 2 s en unités FILETIME (100 ns)


def _kernel32():
    """kernel32 privé (use_last_error, prototypes déclarés) : ne dépend pas de ctypes.windll partagé."""
    global _K32
    if _K32 is None:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.OpenProcess.restype = wintypes.HANDLE
        k.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k.GetExitCodeProcess.restype = wintypes.BOOL
        k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
        k.GetProcessTimes.restype = wintypes.BOOL
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        k.CloseHandle.restype = wintypes.BOOL
        k.GetCurrentProcess.argtypes = ()
        k.GetCurrentProcess.restype = wintypes.HANDLE
        _K32 = k
    return _K32


def _creation_handle(k, h):
    """Date de création (FILETIME entier) du processus de ce handle, ou None."""
    from ctypes import byref
    from ctypes import wintypes
    c, e, ke, u = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    if not k.GetProcessTimes(h, byref(c), byref(e), byref(ke), byref(u)):
        return None
    return (c.dwHighDateTime << 32) | c.dwLowDateTime


def creation_processus(pid=None):
    """Date de création du processus (FILETIME entier, Windows) ; pid None = processus courant. None si inconnue."""
    if os.name != "nt":
        return None
    try:
        k = _kernel32()
        if pid is None:
            return _creation_handle(k, k.GetCurrentProcess())     # pseudo-handle : pas de CloseHandle
        h = k.OpenProcess(0x1000, False, int(pid))
        if not h:
            return None
        try:
            return _creation_handle(k, h)
        finally:
            k.CloseHandle(h)
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def processus_vivant(pid, cree=None):
    """Vrai si le processus de ce numéro existe encore (et, si `cree` est donné, est bien celui créé à cette date).

    Dans le doute, on répond « vivant » : déclarer interrompue une conversion qui tourne coûterait une
    deuxième conversion facturée et deux processus écrivant la même fiche."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k = _kernel32()
        h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            err = ctypes.get_last_error()
            return err != 87                           # 87 = paramètre invalide : aucun processus ; 5 (accès refusé) et autres : vivant
        try:
            code = wintypes.DWORD()
            if not k.GetExitCodeProcess(h, ctypes.byref(code)):
                return True
            if code.value != STILL_ACTIVE:
                return False
            if cree:
                c = _creation_handle(k, h)
                if c is not None and abs(c - int(cree)) > ECART_CREATION:
                    return False                       # numéro réutilisé par un autre processus
            return True
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def dernier_signe_de_vie(cfg, fiche):
    """Date (secondes) du fichier le plus récent du dossier du document."""
    import glob
    base = dossier(cfg, fiche["id"])
    dates = [os.path.getmtime(p) for p in glob.glob(os.path.join(base, "**", "*"), recursive=True) if os.path.isfile(p)]
    return max(dates) if dates else 0.0


def conversion_interrompue(cfg, fiche, maintenant_s=None):
    """Raison de l'interruption, ou None si la conversion est en cours (ou n'est pas en conversion)."""
    import time
    etat = fiche.get("etat")
    if etat not in ("recu", "en_conversion"):
        return None
    t = maintenant_s if maintenant_s is not None else time.time()
    pid = fiche.get("pid")
    if pid:
        if processus_vivant(pid, fiche.get("pid_cree")):
            return None
        return "le programme de conversion s'est arrêté (ordinateur éteint ou redémarré ?)"
    if etat == "recu":
        if t - dernier_signe_de_vie(cfg, fiche) > DELAI_SANS_DEMARRAGE:
            return "la conversion n'a jamais démarré"
        return None
    # en conversion sans pid : fiche d'avant le suivi des processus ; seul le délai maximal tranche
    try:
        debut = dt.datetime.fromisoformat(fiche.get("debut_conversion") or "").timestamp()
    except (TypeError, ValueError):
        return None
    if t - debut > DELAI_MAX_SANS_PID:
        return "la conversion a dépassé sa durée maximale"
    return None


# ── Avancement et temps estimé ──────────────────────────────────
# L'avancement n'est pas deviné : il est lu dans le dossier de travail, où chaque étape du
# convertisseur laisse un fichier (inventaire.json, lots, sorties d'agents, ZIP, contrôle, résumé).
# Le temps estimé vient des conversions déjà terminées : médiane des secondes par page, par type.

MIN_HISTORIQUE = 3


def _existe(base, *motifs):
    import glob
    return any(glob.glob(os.path.join(base, "**", m), recursive=True) for m in motifs)


def progression(cfg, fiche):
    import glob
    travail = dossier(cfg, fiche["id"], "travail")
    if fiche.get("type") == "web":
        etapes = [(_existe(travail, "resume.json"), 95, "Finalisation"),
                  (_existe(travail, "*.md"), 80, "Note écrite, copie des images"),
                  (True, 10, "Lecture de la page")]
        for ok, pct, lib in etapes:
            if ok:
                return {"pct": pct, "etape": lib}
    if _existe(travail, "resume.json"):
        return {"pct": 97, "etape": "Finalisation"}
    if _existe(travail, "controle.json"):
        return {"pct": 92, "etape": "Contrôle terminé, vérifications finales"}
    if glob.glob(os.path.join(travail, "**", "livraison", "*.zip"), recursive=True):
        return {"pct": 82, "etape": "Note assemblée, contrôle du texte et des chiffres"}
    lots = [d for d in glob.glob(os.path.join(travail, "**", "lots", "*"), recursive=True)
            if os.path.isfile(os.path.join(d, "consigne.md"))]
    if lots:
        faits = sum(os.path.isfile(os.path.join(d, "sortie.json")) for d in lots)
        return {"pct": 22 + round(55 * faits / len(lots)), "etape": f"Lecture par les agents : {faits} / {len(lots)} lots"}
    if _existe(travail, "inventaire.json"):
        return {"pct": 18, "etape": "Inventaire terminé, préparation des agents"}
    return {"pct": 5, "etape": "Inventaire des pages (OCR des scans)"}


def _type_de_reference(fiche):
    if fiche.get("type") == "web":
        return "web"
    return "scan" if fiche.get("scan") else "pdf"


def estimation(cfg, fiche, fiches):
    """Temps total estimé (s) et nombre de conversions de référence, ou None si l'historique est trop court."""
    ref = _type_de_reference(fiche)
    taux = []
    for f in fiches:
        m = f.get("mesures") or {}
        if f is fiche or f.get("etat") not in ("prete", "placee") or not m.get("duree_s"):
            continue
        if _type_de_reference(f) != ref:
            continue
        if ref == "web":
            taux.append(m["duree_s"])
        elif f.get("pages"):
            taux.append(m["duree_s"] / f["pages"])
    if len(taux) < MIN_HISTORIQUE:
        return {"total_s": None, "references": len(taux), "minimum": MIN_HISTORIQUE}
    taux.sort()
    mediane = taux[len(taux) // 2]
    total = mediane if ref == "web" else mediane * (fiche.get("pages") or 1)
    return {"total_s": round(total), "references": len(taux), "minimum": MIN_HISTORIQUE}


# ── Noms et cours ───────────────────────────────────────────────

INTERDITS = r'[\\/:*?"<>|#^\[\]\x00-\x1f]'


def nettoyer_nom(nom):
    nom = re.sub(INTERDITS, " ", nom or "")
    nom = re.sub(r"\s+", " ", nom).strip(" .")
    return nom[:150]


def dossier_cours(cfg, slug, *sous):
    """Dossier de travail d'un cours : arrivee/cours/<slug>/..."""
    if not slug or slug != nettoyer_nom(slug):
        raise ValueError("nom de cours invalide")
    return os.path.join(cfg["arrivee"], "cours", slug, *sous)


def liste_cours(cfg):
    vault = cfg["vault"]
    exclus = {e.casefold() for e in cfg["exclusions_cours"]} | {cfg["dossier_depot"].casefold()}
    try:
        noms = os.listdir(vault)
    except OSError:
        return []
    return sorted((n for n in noms
                   if os.path.isdir(os.path.join(vault, n)) and not n.startswith(".")
                   and n.casefold() not in exclus), key=str.casefold)


def _mots(texte):
    t = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode().lower()
    vides = {"mas1", "de", "la", "le", "les", "du", "des", "et", "for", "the", "of", "and", "cours", "course", "a", "l", "d"}
    return {m for m in re.split(r"[^a-z0-9]+", t) if len(m) > 1 and m not in vides and not m.isdigit()}


def proposer_cours(cfg, indices):
    """Retourne le cours dont les mots recouvrent le mieux les indices, ou None si rien de net."""
    texte = " ".join(str(v) for v in (indices or {}).values() if v)
    mi = _mots(texte)
    meilleur, score_max, second = None, 0.0, 0.0
    for c in liste_cours(cfg):
        mc = _mots(c)
        if not mc:
            continue
        s = len(mc & mi) / len(mc)
        if s > score_max:
            meilleur, second, score_max = c, score_max, s
        elif s > second:
            second = s
    if score_max >= 0.5 and score_max > second:
        return meilleur
    return None
