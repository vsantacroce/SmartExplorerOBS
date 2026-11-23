"""Carte Moodle d'un cours : stockage par cours (carte.json + historique) et différences d'une carte à l'autre."""
import copy
import datetime as dt
import json
import os
import re

import commun
import moodle
import placer


def _slug(nom):
    return commun.nettoyer_nom(nom)


def lire(cfg, slug):
    try:
        with open(commun.dossier_cours(cfg, slug, "carte.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _ecrire_json(chemin, carte):
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(carte, f, ensure_ascii=False, indent=1)
    os.replace(tmp, chemin)


def ecrire(cfg, carte):
    slug = _slug(carte["cours_vault"])
    dossier = commun.dossier_cours(cfg, slug)
    hist = os.path.join(dossier, "historique")
    os.makedirs(hist, exist_ok=True)
    _ecrire_json(os.path.join(dossier, "carte.json"), carte)
    base = "carte-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    chemin, n = os.path.join(hist, base + ".json"), 1
    while os.path.exists(chemin):
        n += 1
        chemin = os.path.join(hist, f"{base}-{n}.json")
    _ecrire_json(chemin, carte)


def toutes(cfg):
    racine = os.path.join(cfg["arrivee"], "cours")
    res = []
    try:
        noms = sorted(os.listdir(racine), key=str.casefold)
    except OSError:
        return res
    for nom in noms:
        try:
            c = lire(cfg, nom)
        except ValueError:
            continue
        if c:
            res.append(c)
    return res


def par_moodle(cfg, moodle_id):
    for c in toutes(cfg):
        if str(c.get("cours_moodle", {}).get("id")) == str(moodle_id):
            return c
    return None


def fusionner(precedente, analyse, cours_vault, quand):
    prec = precedente or {}
    anciennes = prec.get("ressources", {})
    diffs = list(prec.get("differences", []))

    def diff(type_, cmid, detail):
        diffs.append({"date": quand, "type": type_, "cmid": cmid, "detail": detail})

    ressources = {}
    for cmid, r in analyse["ressources"].items():
        nouv = copy.deepcopy(r)
        ancienne = anciennes.get(cmid)
        if ancienne is None:
            nouv.update(premiere_vue=quand, derniere_vue=quand, disparue_le=None, etat={})
            diff("nouvelle", cmid, r["nom"])
        else:
            nouv.update(premiere_vue=ancienne.get("premiere_vue", quand), derniere_vue=quand,
                        disparue_le=None, etat=ancienne.get("etat") or {})
            if ancienne.get("section") != r.get("section"):
                diff("deplacee", cmid, f"{r['nom']} : section {ancienne.get('section')} -> {r.get('section')}")
            if ancienne.get("nom") != r.get("nom"):
                diff("renommee", cmid, f"{ancienne.get('nom')} -> {r['nom']}")
            if ancienne.get("dates") != r.get("dates"):
                diff("date_changee", cmid, f"{r['nom']} : {ancienne.get('dates')} -> {r.get('dates')}")
        ressources[cmid] = nouv
    for cmid, ancienne in anciennes.items():
        if cmid in ressources:
            continue
        gardee = copy.deepcopy(ancienne)
        if not gardee.get("disparue_le"):
            gardee["disparue_le"] = quand
            diff("disparue", cmid, ancienne.get("nom", ""))
        ressources[cmid] = gardee
    return {"cours_moodle": copy.deepcopy(analyse["cours"]), "cours_vault": cours_vault, "derniere_carte": quand,
            "sections": copy.deepcopy(analyse["sections"]), "ressources": ressources, "differences": diffs}


# --- État des ressources : reçue, placée, copie dans le vault ---

def _valeur(entete, cles):
    """Première valeur trouvée (sans guillemets) parmi les propriétés `cles` d'un en-tête YAML."""
    for cle in cles:
        for ligne in entete:
            m = re.match(rf"{cle}\s*:\s*(.*?)\s*$", ligne)
            if m and m.group(1).strip("\"'"):
                return m.group(1).strip("\"'")
    return None


def _lire_entete(chemin):
    with open(chemin, "rb") as f:
        texte = f.read(2048).decode("utf-8", errors="replace")
    entete, _ = placer.lire_proprietes(texte)
    return {"source": _valeur(entete, ("source", "url")), "moodle": _valeur(entete, ("moodle",))}


def index_vault(cfg):
    """{"source": {url: chemin}, "moodle": {cmid: chemin}} d'après l'en-tête des .md du vault (cache par mtime)."""
    chemin_cache = os.path.join(cfg["arrivee"], "cache_vault.json")
    try:
        with open(chemin_cache, encoding="utf-8") as f:
            ancien = json.load(f)
        if not isinstance(ancien, dict):
            ancien = {}
    except (OSError, ValueError):
        ancien = {}
    vault, depot = cfg["vault"], cfg["dossier_depot"]
    cache = {}
    for base, dirs, fichiers in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        if base == vault:
            dirs[:] = [d for d in dirs if d != depot]
        for nom in fichiers:
            if not nom.lower().endswith(".md"):
                continue
            complet = os.path.join(base, nom)
            rel = os.path.relpath(complet, vault).replace(os.sep, "/")
            try:
                mtime = os.stat(complet).st_mtime_ns
                e = ancien.get(rel)
                if not (isinstance(e, dict) and e.get("mtime") == mtime):
                    e = {"mtime": mtime, **_lire_entete(complet)}
            except OSError:
                continue
            cache[rel] = e
    try:
        os.makedirs(cfg["arrivee"], exist_ok=True)
        _ecrire_json(chemin_cache, cache)
    except OSError:
        pass
    idx = {"source": {}, "moodle": {}}
    for rel, e in sorted(cache.items()):
        if e.get("source"):
            idx["source"].setdefault(e["source"], rel)
        if e.get("moodle"):
            idx["moodle"].setdefault(str(e["moodle"]), rel)
    return idx


def _adresses(r):
    urls = {r.get("url")} if r.get("url") else set()
    for f in r.get("fichiers") or []:
        u = f.get("url") if isinstance(f, dict) else f
        if u:
            urls.add(u)
    return urls


def _ressemble(a, b):
    if not a or not b:
        return False
    return len(a & b) / min(len(a), len(b)) >= 0.5


def calculer_etats(cfg, carte, fiches):
    """Remplit ressources[cmid].etat et retourne {"total", "recues", "placees", "a_envoyer"}."""
    idx = index_vault(cfg)
    ordre = {s["id"]: s.get("ordre", 0) for s in carte.get("sections", [])}
    ress = carte["ressources"]
    recus = {}
    for cmid, r in ress.items():
        adr = _adresses(r)
        ids = []
        for f in fiches:
            m = f.get("moodle") or {}
            if str(m.get("cmid") or "") == cmid or (f.get("url") and f["url"] in adr):
                ids.append(f)
        recus[cmid] = ids
    deja = {f["id"] for lst in recus.values() for f in lst}
    cours = carte.get("cours_vault")
    for cmid, r in ress.items():
        mots = commun._mots(r.get("nom"))
        copie = idx["moodle"].get(cmid) or next((idx["source"][u] for u in sorted(_adresses(r)) if u in idx["source"]), None)
        ressemble = []
        if not recus[cmid]:
            for f in fiches:
                if f["id"] not in deja and f.get("etat") == "placee" and f.get("cours") == cours                         and _ressemble(mots, commun._mots(f.get("nom"))):
                    ressemble.append({"id": f["id"], "nom": f.get("nom", "")})
        r["etat"] = {"recu": [f["id"] for f in recus[cmid]],
                     "place": [f["chemin_vault"] for f in recus[cmid] if f.get("etat") == "placee" and f.get("chemin_vault")],
                     "copie_vault": copie, "ressemble": ressemble}
    vivantes = {c: r for c, r in ress.items() if not r.get("disparue_le")}
    a_envoyer = [c for c, r in vivantes.items()
                 if r.get("type") in moodle.CONVERTIBLES and not r["etat"]["recu"] and not r["etat"]["copie_vault"]]
    a_envoyer.sort(key=lambda c: (ordre.get(vivantes[c].get("section"), 0), int(c) if c.isdigit() else 0))
    return {"total": len(vivantes), "recues": sum(1 for r in vivantes.values() if r["etat"]["recu"]),
            "placees": sum(1 for r in vivantes.values() if r["etat"]["place"]), "a_envoyer": a_envoyer}
