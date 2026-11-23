"""commun.py — configuration, fiches et journal, partagés par le relais, la conversion et Placer.

Organisation du dossier d'arrivée (hors du vault) :
    <arrivee>/<id>/fiche.json      état, propositions, choix, mesures
    <arrivee>/<id>/source/         fichier reçu de Brave (PDF, PPTX ou page HTML + images)
    <arrivee>/<id>/travail/        dossier de travail de la conversion
    <arrivee>/<id>/livraison/      note .md + dossier « Attachments - <nom> »
    <arrivee>/journal/*.log        envois, conversions, placements, signalements
    <arrivee>/suivi.csv            une ligne par conversion terminée (durée, coût, contrôle)
Un document placé reste dans son dossier : c'est l'archive.
"""
import csv
import datetime as dt
import json
import os
import re
import secrets
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
CONFIG = os.path.join(RACINE, "config.json")

ETATS = ("recu", "en_conversion", "prete", "erreur", "interrompue", "placee", "ecartee")

DELAI_SANS_DEMARRAGE = 10 * 60      # reçu mais jamais démarré (lancement raté) : interrompu après 10 min sans aucun fichier


def charger_config():
    with open(CONFIG, encoding="utf-8-sig") as f:      # -sig : PowerShell 5 écrit un BOM
        c = json.load(f)
    c.setdefault("dossier_depot", "SmartExplorer")
    c.setdefault("exclusions_cours", ["PASS", "(Pièces Jointes)", "VAULT CONCEPTS", "_MagnaTabula_test"])
    c.setdefault("skill", os.path.join(ICI, "skill"))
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
    os.replace(tmp, chemin)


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


# ── Conversions interrompues ────────────────────────────────────
# La conversion tourne dans un processus détaché (convertir.py) qui note son numéro (pid) dans la fiche.
# Si ce processus n'existe plus alors que la fiche dit « en conversion » (ordinateur éteint ou redémarré,
# processus tué), la conversion est interrompue : rien ne la terminera, Vincent peut la relancer.

def processus_vivant(pid):
    """Vrai si un processus de ce numéro existe encore."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            if not k32.GetExitCodeProcess(h, ctypes.byref(code)):
                return False
            return code.value == 259                       # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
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
    if fiche.get("etat") not in ("recu", "en_conversion"):
        return None
    pid = fiche.get("pid")
    if pid:
        if processus_vivant(pid):
            return None
        return "le programme de conversion s'est arrêté (ordinateur éteint ou redémarré ?)"
    t = maintenant_s if maintenant_s is not None else time.time()
    if t - dernier_signe_de_vie(cfg, fiche) > DELAI_SANS_DEMARRAGE:
        return "la conversion n'a jamais démarré"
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
