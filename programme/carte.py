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


# --- Rendu de la note « Moodle — <cours>.md » ---

_TYPES = {"resource": "PDF/Fichier", "url": "Lien", "folder": "Dossier", "page": "Page", "book": "Livre"}
_NATURES = {"forum": "forum", "quiz": "quiz", "assign": "devoir", "url": "lien externe"}


def nom_note(carte):
    return "Moodle — " + carte["cours_vault"] + ".md"


def _date(iso):
    try:
        return dt.datetime.fromisoformat(iso).strftime("%d.%m.%Y")
    except (TypeError, ValueError):
        return None


def _heure(iso):
    try:
        return dt.datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return ""


def _yaml(texte):
    return '"' + str(texte).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _lien(chemin):
    return "[[" + re.sub(r"\.md$", "", chemin.replace("\\", "/").rsplit("/", 1)[-1], flags=re.I) + "]]"


def _plur(n, mot):
    return f"{n} {mot}" + ("s" if n > 1 else "")


def _dates_texte(r):
    return " · ".join(str(d) for d in r.get("dates") or [])


def _ligne_ressource(r, fiches_par_id, cfg):
    nom, etat = r.get("nom", ""), r.get("etat") or {}
    if r.get("type") not in moodle.CONVERTIBLES:
        nature = _NATURES.get(r.get("type"), r.get("type") or "ressource")
        d = _dates_texte(r)
        return f"- [ ] *{nom}* — {nature}" + (f", {d}" if d else "")
    recu = etat.get("recu") if isinstance(etat.get("recu"), list) else []
    place = etat.get("place") or []
    copie = etat.get("copie_vault")
    if place:
        quand = None
        for i in recu:
            f = fiches_par_id(i)
            if f and f.get("chemin_vault") == place[0]:
                quand = _date(f.get("place_le"))
        ligne = f"- [x] {nom} → {_lien(place[0])} · placée" + (f" le {quand}" if quand else "")
    elif copie:
        ligne = f"- [x] {nom} → {_lien(copie)} · copie dans le vault"
    elif recu:
        ligne = f"- [ ] {nom} · reçue, pas encore placée"
    else:
        ligne = f"- [ ] {nom}"
        if etat.get("ressemble"):
            ligne += " · ressemble à : " + ", ".join(x.get("nom", "") for x in etat["ressemble"])
    if r.get("type") == "folder":
        for fic in r.get("fichiers") or []:
            nf = fic.get("nom") if isinstance(fic, dict) else str(fic)
            uf = fic.get("url") if isinstance(fic, dict) else fic
            ligne += "\n  - " + (nf or uf or "")
    return ligne


def _libelle_diff(d, carte, titre):
    ress = carte["ressources"].get(d.get("cmid")) or {}
    detail = d.get("detail", "")
    t = d.get("type")
    if t == "nouvelle":
        return f"Nouvelle : « {ress.get('nom', detail)} » en {titre(ress.get('section'))}"
    if t == "disparue":
        return f"Disparue : « {detail} »"
    if t == "deplacee":
        m = re.search(r"section (\S+) -> (\S+)$", detail)
        ancienne = titre(m.group(1), None) if m else None
        nouvelle = titre(ress.get("section"))
        nom = ress.get("nom", detail)
        return f"Déplacée : « {nom} » " + (f"de {ancienne} à {nouvelle}" if ancienne else f"vers {nouvelle}")
    if t == "renommee":
        a, _, b = detail.partition(" -> ")
        return f"Renommée : « {a} » en « {b} »"
    if t == "date_changee":
        d_ = _dates_texte(ress)
        return f"Dates changées : « {ress.get('nom', detail)} »" + (f" ({d_})" if d_ else "")
    return f"{t} : {detail}"


def rendre(carte, bilan, cfg):
    """Markdown de la note « Moodle — <cours> » (spec 6.4). Ne lit que les fiches utiles (dates de placement)."""
    cours = carte["cours_vault"]
    sections = sorted(carte.get("sections", []), key=lambda s: s.get("ordre", 0))
    titres = {s["id"]: s.get("titre", "") for s in sections}

    def titre(sid, defaut="(sans section)"):
        return titres.get(sid) or defaut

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


# --- Rendu de la note « Moodle — <cours>.md » ---

_TYPES = {"resource": "PDF/Fichier", "url": "Lien", "folder": "Dossier", "page": "Page", "book": "Livre"}
_NATURES = {"forum": "forum", "quiz": "quiz", "assign": "devoir", "url": "lien externe"}


def nom_note(carte):
    return "Moodle — " + carte["cours_vault"] + ".md"


def _date(iso):
    try:
        return dt.datetime.fromisoformat(iso).strftime("%d.%m.%Y")
    except (TypeError, ValueError):
        return None


def _heure(iso):
    try:
        return dt.datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return ""


def _yaml(texte):
    return '"' + str(texte).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _lien(chemin):
    return "[[" + re.sub(r"\.md$", "", chemin.replace("\\", "/").rsplit("/", 1)[-1], flags=re.I) + "]]"


def _plur(n, mot):
    return f"{n} {mot}" + ("s" if n > 1 else "")


def _dates_texte(r):
    return " · ".join(str(d) for d in r.get("dates") or [])


def _ligne_ressource(r, fiches_par_id, cfg):
    nom, etat = r.get("nom", ""), r.get("etat") or {}
    if r.get("type") not in moodle.CONVERTIBLES:
        nature = _NATURES.get(r.get("type"), r.get("type") or "ressource")
        d = _dates_texte(r)
        return f"- [ ] *{nom}* — {nature}" + (f", {d}" if d else "")
    recu = etat.get("recu") if isinstance(etat.get("recu"), list) else []
    place = etat.get("place") or []
    copie = etat.get("copie_vault")
    if place:
        quand = None
        for i in recu:
            f = fiches_par_id(i)
            if f and f.get("chemin_vault") == place[0]:
                quand = _date(f.get("place_le"))
        ligne = f"- [x] {nom} → {_lien(place[0])} · placée" + (f" le {quand}" if quand else "")
    elif copie:
        ligne = f"- [x] {nom} → {_lien(copie)} · copie dans le vault"
    elif recu:
        ligne = f"- [ ] {nom} · reçue, pas encore placée"
    else:
        ligne = f"- [ ] {nom}"
        if etat.get("ressemble"):
            ligne += " · ressemble à : " + ", ".join(x.get("nom", "") for x in etat["ressemble"])
    if r.get("type") == "folder":
        for fic in r.get("fichiers") or []:
            nf = fic.get("nom") if isinstance(fic, dict) else str(fic)
            uf = fic.get("url") if isinstance(fic, dict) else fic
            ligne += "\n  - " + (nf or uf or "")
    return ligne


def _libelle_diff(d, carte, titre):
    ress = carte["ressources"].get(d.get("cmid")) or {}
    detail = d.get("detail", "")
    t = d.get("type")
    if t == "nouvelle":
        return f"Nouvelle : « {ress.get('nom', detail)} » en {titre(ress.get('section'))}"
    if t == "disparue":
        return f"Disparue : « {detail} »"
    if t == "deplacee":
        m = re.search(r"section (\S+) -> (\S+)$", detail)
        ancienne = titre(m.group(1), None) if m else None
        nouvelle = titre(ress.get("section"))
        nom = ress.get("nom", detail)
        return f"Déplacée : « {nom} » " + (f"de {ancienne} à {nouvelle}" if ancienne else f"vers {nouvelle}")
    if t == "renommee":
        a, _, b = detail.partition(" -> ")
        return f"Renommée : « {a} » en « {b} »"
    if t == "date_changee":
        d_ = _dates_texte(ress)
        return f"Dates changées : « {ress.get('nom', detail)} »" + (f" ({d_})" if d_ else "")
    return f"{t} : {detail}"


def rendre(carte, bilan, cfg):
    """Markdown de la note « Moodle — <cours> » (spec 6.4). Ne lit que les fiches utiles (dates de placement)."""
    cours = carte["cours_vault"]
    sections = sorted(carte.get("sections", []), key=lambda s: s.get("ordre", 0))
    titres = {s["id"]: s.get("titre", "") for s in sections}

    def titre(sid, defaut=""):
        t = titres.get(sid)
        return t if t else (defaut if defaut is not None else None) if t is None and defaut is None else (t or defaut or "(sans section)")

    cache = {}

    def fiche(i):
        if i not in cache:
            try:
                cache[i] = commun.lire_fiche(cfg, i)
            except (OSError, ValueError, TypeError):
                cache[i] = None
        return cache[i]

    ress = carte["ressources"]
    vivantes = {c: r for c, r in ress.items() if not r.get("disparue_le")}
    L = ["---", "type: carte-moodle", "cours: " + _yaml(cours), "source: " + _yaml(carte.get("cours_moodle", {}).get("url", "")),
         "mise_a_jour: " + _yaml(_heure(carte.get("derniere_carte"))), "---", "# Moodle — " + cours, ""]
    n_a = len(bilan["a_envoyer"])
    L += [f"> {_plur(bilan['total'], 'ressource')} · {_plur(bilan['recues'], 'reçue')} · {_plur(bilan['placees'], 'placée')} · **{n_a} à envoyer**", ""]
    L.append("## À envoyer")
    if bilan["a_envoyer"]:
        for c in bilan["a_envoyer"]:
            r = ress[c]
            L.append(f"- [ ] [{r.get('nom', '')}]({r.get('url', '')}) — {titre(r.get('section'))}, {_TYPES.get(r.get('type'), r.get('type'))}")
    else:
        L.append("Rien à envoyer.")
    L.append("")
    for s in sections:
        L.append("## " + s.get("titre", ""))
        lignes = [_ligne_ressource(r, fiche, cfg) for c, r in sorted(vivantes.items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0)
                  if r.get("section") == s["id"]]
        L += lignes or ["Rien pour l'instant."]
        L.append("")
    dernier = carte.get("derniere_carte")
    diffs = carte.get("differences", [])
    avant = sorted({d["date"] for d in diffs if d.get("date") and d["date"] < (dernier or "")})
    if avant:
        L.append(f"## Changements depuis la dernière carte ({_date(avant[-1])})")
        courantes = [d for d in diffs if d.get("date") == dernier]
        L += ["- " + _libelle_diff(d, carte, titre) for d in courantes] or ["Aucun"]
    else:
        L += ["## Changements depuis la dernière carte", "Première carte du cours."]
    return "\n".join(L) + "\n"
