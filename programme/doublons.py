"""doublons.py — un document déjà envoyé ne repart pas une deuxième fois sans qu'on le sache.

Chaque conversion reçoit son propre identifiant (date-heure-code) : le même PDF envoyé deux fois a donc deux
identifiants différents, et l'identifiant seul ne voit pas le doublon. On compare plutôt ce qui reste pareil :
  - l'empreinte du fichier reçu (SHA-256) : le même PDF, quelle que soit son adresse ;
  - l'adresse Moodle, sans le numéro de révision (…/content/9/… = …/content/0/…) ni les paramètres ;
  - la ressource Moodle (cmid) quand l'extension l'a vue ;
  - dans le vault, les notes de cours (type document ou seance) dont la propriété `url` (ou `source`, si c'est une
    adresse) est la même adresse, dont la propriété `moodle` est la même ressource, ou dont la propriété `conversion`
    est l'identifiant de la fiche.
Les squelettes, les notes rangées dans Archiver et les notes générées (carte Moodle, plan) ne comptent pas.

Utilisé par le relais : avant de convertir (action envoyer), sur chaque note prête (action etat),
avant de placer (action placer) et avant le squelette placé d'office.
Caches (pour ne pas tout relire à chaque ouverture du menu) : <arrivée>/.cache/empreintes.json et notes-vault.json.
"""
import hashlib
import json
import os
import re
from urllib.parse import urlsplit, unquote

import commun

TYPES_NOTE = {"document", "seance"}
ETATS_IGNORES = {"ecartee", "erreur", "interrompue"}


def cle_url(url):
    """Adresse comparable : sans paramètres ni ancre, hôte en minuscules, révision Moodle retirée, accents décodés."""
    if not url:
        return ""
    try:
        u = urlsplit(url.strip())
    except ValueError:
        return url.strip()
    chemin = re.sub(r"/content/\d+/", "/content/", unquote(u.path))
    requete = u.query if "view.php" in chemin else ""       # view.php?id=… : l'identifiant fait partie de l'adresse
    return f"{u.netloc.lower()}{chemin}" + (f"?{requete}" if requete else "")


def empreinte_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def empreinte_octets(donnees):
    return hashlib.sha256(donnees).hexdigest()


def _cache(cfg, nom):
    return os.path.join(cfg["arrivee"], ".cache", nom)


def _lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _ecrire_json(chemin, donnees):
    try:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        tmp = chemin + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False)
        os.replace(tmp, chemin)
    except OSError:
        pass                                                   # un cache perdu se refait au prochain appel


def empreintes(cfg, fiches):
    """{id: empreinte du fichier reçu} pour les fiches de PDF ou de fichier (cache par taille et date du fichier)."""
    chemin = _cache(cfg, "empreintes.json")
    cache, res, change = _lire_json(chemin), {}, False
    for f in fiches:
        if f.get("empreinte"):
            res[f["id"]] = f["empreinte"]
            continue
        if f.get("type") == "web" or not f.get("nom_fichier"):
            continue
        try:
            p = commun.dossier(cfg, f["id"], "source", f["nom_fichier"])
            st = os.stat(p)
        except (OSError, ValueError):
            continue
        signe = f"{st.st_size}:{int(st.st_mtime)}"
        c = cache.get(f["id"])
        if not c or c.get("signe") != signe:
            try:
                c = {"signe": signe, "empreinte": empreinte_fichier(p)}
            except OSError:
                continue
            cache[f["id"]], change = c, True
        res[f["id"]] = c["empreinte"]
    if change:
        _ecrire_json(chemin, cache)
    return res


def _entete(texte):
    if not texte.startswith("---"):
        return {}
    fin = texte.find("\n---", 3)
    if fin == -1:
        return {}
    props = {}
    for ligne in texte[3:fin].splitlines():
        m = re.match(r"^([A-Za-z_]+):\s*(.*?)\s*$", ligne)
        if m:
            props[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return props


def notes_du_vault(cfg):
    """Notes de cours du vault : [{chemin, url, moodle, conversion}] (cache par date de modification)."""
    vault = os.path.realpath(cfg["vault"])
    archive = os.path.join(vault, cfg.get("dossier_depot", "SmartExplorer"), "Archiver")
    chemin_cache = _cache(cfg, "notes-vault.json")
    cache = _lire_json(chemin_cache)
    nouveau, res = {}, []
    for base, dirs, fichiers in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".") and os.path.join(base, d) != archive]
        for nom in fichiers:
            if not nom.endswith(".md"):
                continue
            p = os.path.join(base, nom)
            rel = os.path.relpath(p, vault).replace("\\", "/")
            try:
                mt = int(os.path.getmtime(p))
            except OSError:
                continue
            c = cache.get(rel)
            if not c or c.get("mt") != mt or "url" not in c:
                try:
                    with open(p, encoding="utf-8") as h:
                        props = _entete(h.read(4000))
                except (OSError, UnicodeDecodeError):
                    props = {}
                src = props.get("source", "")
                c = {"mt": mt, "type": props.get("type", ""), "url": props.get("url") or (src if src.startswith("http") else ""),
                     "moodle": props.get("moodle", ""), "conversion": props.get("conversion", ""),
                     "squelette": props.get("squelette", "") == "true"}
            nouveau[rel] = c
            if c["type"] in TYPES_NOTE and not c["squelette"]:
                res.append({"chemin": rel, "url": c.get("url", ""), "moodle": c.get("moodle", ""), "conversion": c["conversion"]})
    if nouveau != cache:
        _ecrire_json(chemin_cache, nouveau)
    return res


def chercher(cfg, *, ident=None, url=None, empreinte=None, cmid=None, fiches=None, notes=None, empr=None):
    """Envois déjà faits du même document : [{chemin|id, raison, etat}], le plus sûr d'abord.
    `fiches`, `notes`, `empr` : déjà lus par l'appelant (plusieurs recherches d'affilée), sinon lus ici."""
    fiches = commun.toutes_les_fiches(cfg) if fiches is None else fiches
    notes = notes_du_vault(cfg) if notes is None else notes
    empr = empreintes(cfg, fiches) if empr is None else empr
    vault = os.path.realpath(cfg["vault"])
    cle = cle_url(url)
    trouves, vus = [], set()

    def ajouter(cle_vue, entree):
        if cle_vue not in vus:
            vus.add(cle_vue)
            trouves.append(entree)

    for g in fiches:
        if g.get("id") == ident or g.get("etat") in ETATS_IGNORES:
            continue
        raisons = []
        if empreinte and empr.get(g["id"]) == empreinte:
            raisons.append("même fichier")
        if cle and cle_url(g.get("url")) == cle:
            raisons.append("même adresse Moodle")
        if cmid and str((g.get("moodle") or {}).get("cmid") or "") == str(cmid):
            raisons.append("même ressource Moodle")
        if not raisons:
            continue
        chemin = g.get("chemin_vault")
        if g.get("etat") == "placee" and chemin and os.path.isfile(os.path.join(vault, chemin)):
            ajouter(chemin.replace("\\", "/"), {"chemin": chemin.replace("\\", "/"), "id": g["id"], "etat": "placee",
                                                "raison": ", ".join(raisons)})
        elif g.get("etat") != "placee":
            ajouter("fiche:" + g["id"], {"id": g["id"], "etat": g.get("etat"), "raison": ", ".join(raisons),
                                         "nom": g.get("nom_propose") or g.get("titre") or g["id"]})
    for n in notes:
        raisons = []
        if ident and n["conversion"] == ident:
            raisons.append("même conversion")
        if cle and cle_url(n.get("url")) == cle:
            raisons.append("même adresse Moodle")
        if cmid and str(n.get("moodle") or "") == str(cmid):
            raisons.append("même ressource Moodle")
        if raisons:
            ajouter(n["chemin"], {"chemin": n["chemin"], "etat": "placee", "raison": ", ".join(raisons)})
    return trouves


def deja_dans_le_vault(trouves):
    return [t for t in trouves if t.get("etat") == "placee"]


def phrase(trouves):
    """Une phrase lisible pour la fenêtre : où le document est déjà."""
    t = trouves[0]
    if t.get("etat") == "placee":
        quoi = f"déjà dans Obsidian : {os.path.splitext(os.path.basename(t['chemin']))[0]}"
    elif t.get("etat") == "prete":
        quoi = f"déjà converti, en attente d'envoi : {t.get('nom')}"
    else:
        quoi = f"déjà en conversion : {t.get('nom')}"
    return quoi + f" ({t['raison']})" + (f" — et {len(trouves) - 1} autre(s)" if len(trouves) > 1 else "")
