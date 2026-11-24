"""Conceptual Vault, partie données : index des notions et formules (hors vault).

Source de vérité : <arrivee>\\concepts\\index.json. Les notes du vault sont régénérées à partir de lui.
Entrée : {"nom", "fichier", "alias": [], "sources": [...], "renvoi": None}, sous "notions" ou "formules",
clé = cle(nom). Source : {"conversion", "cours", "seance", "source", "date", "ajoute_le", "lecon", "lignes", "exemples"}.
"""
import contextlib, json, os, re, secrets, time

import commun
import placer  # noqa: F401  (R2 : concepts importe placer en tête ; placer importe concepts dans ses fonctions)
import resumer

GENRES = ("notions", "formules")
_INTERDITS = re.compile(r'[\\/:*?"<>|#^\[\]]')
_ENCADRE = re.compile(r"^>\s*\[!(success|info)\][-+]?\s*(.*?)\s*$", re.I)
_LIEN = re.compile(r"^>\s*\[\[[^\]]*\|→[^\]]*\]\]\s*$")


def _vide():
    return {"notions": {}, "formules": {}, "propositions": [], "refus": []}


# ───────────── Normalisation ─────────────

def cle(nom):
    """Même notion : noms identiques après casse et espaces normalisés, accents conservés."""
    return " ".join(str(nom or "").split()).casefold()


def nom_fichier(nom):
    """Nom de fichier de note : caractères interdits (ou gênants pour Obsidian) remplacés par `-`."""
    n = _INTERDITS.sub("-", str(nom or ""))
    n = " ".join(n.split())
    n = n[:120].rstrip(". ")
    return n or "Sans nom"


# ───────────── Index ─────────────

def _chemin(cfg):
    return os.path.join(cfg["arrivee"], "concepts", "index.json")


def _charger(chemin):
    """(index, lisible) : fichier absent → (vide, True) ; contenu invalide ou mal formé → (vide, False) ;
    `propositions` / `refus` absents ou qui ne sont pas des listes sont ramenés à [].
    Fichier présent mais impossible à ouvrir (dossier, fichier verrouillé…) : OSError, jamais « illisible »
    (un index sain ne doit pas être mis de côté pour une erreur passagère)."""
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            index = json.load(f)
    except FileNotFoundError:
        return _vide(), True
    except ValueError:
        return _vide(), False
    except OSError as e:
        raise OSError("index des notions illisible (" + (e.strerror or e.__class__.__name__) + ")") from e
    if not isinstance(index, dict) or not all(isinstance(index.get(g), dict) for g in GENRES):
        return _vide(), False
    for k in ("propositions", "refus"):
        if not isinstance(index.get(k), list):
            index[k] = []
    return index, True


def lire_index(cfg):
    """Index lu ; absent, invalide ou mal formé → index vide (l'ancien fichier est mis de côté à l'écriture).
    Lève OSError si le fichier existe mais ne peut être ouvert."""
    return _charger(_chemin(cfg))[0]


def ecrire_index(cfg, index):
    chemin = _chemin(cfg)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    if os.path.exists(chemin) and not _charger(chemin)[1]:
        stamp = commun.maintenant().replace(":", "").replace("-", "")
        ancien = f"{chemin}.illisible-{stamp}"
        n = 1
        while os.path.exists(ancien):
            n += 1
            ancien = f"{chemin}.illisible-{stamp}-{n}"
        os.replace(chemin, ancien)
        commun.journal(cfg, "concepts", f"index illisible mis de côté : {os.path.basename(ancien)}")
    prov = _provisoire(chemin)
    with open(prov, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    os.replace(prov, chemin)


def _provisoire(chemin):
    """Nom provisoire unique (pid + jeton) : deux écritures simultanées ne partagent jamais leur fichier."""
    return f"{chemin}.{os.getpid()}-{secrets.token_hex(4)}.tmp"


# ───────────── Verrou de l'index ─────────────

OCCUPE = "Conceptual Vault occupé : réessayez"
_ATTENTE_VERROU = 10.0          # secondes d'essais avant d'abandonner
_VERROU_PERIME = 120.0          # un verrou plus vieux (programme arrêté en route) est retiré


class Occupe(Exception):
    """Le verrou de l'index est tenu par un autre placement ou une autre décision."""


@contextlib.contextmanager
def _verrou(cfg):
    """Verrou exclusif <arrivee>\\concepts\\index.lock autour de lecture → modification → écriture de l'index
    (et des notes qui en découlent). Nouvel essai court jusqu'à _ATTENTE_VERROU secondes, puis Occupe."""
    chemin = os.path.join(cfg["arrivee"], "concepts", "index.lock")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    fin = time.monotonic() + _ATTENTE_VERROU
    while True:
        try:
            fd = os.open(chemin, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except (FileExistsError, PermissionError):     # PermissionError : verrou en cours de retrait (Windows)
            if os.path.isdir(chemin):
                raise
            try:
                if time.time() - os.path.getmtime(chemin) > _VERROU_PERIME:
                    os.remove(chemin)
                    continue
            except FileNotFoundError:
                continue
            except OSError:
                pass
            if time.monotonic() >= fin:
                raise Occupe(OCCUPE) from None
            time.sleep(0.05)
    try:
        try:
            os.write(fd, f"{os.getpid()} {commun.maintenant()}".encode("utf-8"))
        finally:
            os.close(fd)
        yield
    finally:
        try:
            os.remove(chemin)
        except OSError:
            pass


# ───────────── Lecture des parties du bas d'une leçon ─────────────

def _encadres(lignes):
    out, cur = [], None
    for l in lignes:
        l = l.rstrip("\r")
        m = _ENCADRE.match(l)
        if m:
            titre = m.group(2)
            nom, sep, source = titre.rpartition(" — ")
            if not sep:
                nom, source = titre, ""
            cur = {"nom": nom.strip(), "source": source.strip(), "lignes": []}
            out.append(cur)
        elif cur is not None and l.startswith(">"):
            if _LIEN.match(l):
                continue
            cur["lignes"].append(l[2:] if l.startswith("> ") else l[1:])
        else:
            cur = None
    return out


def elements_du_bas(texte):
    """Formules et notions d'une note placée : {"formules": [{"nom", "source", "lignes"}], "notions": [...]}."""
    lignes = str(texte or "").split("\n")
    marques = {resumer.MARQUE_FORMULES: "formules", resumer.MARQUE_NOTIONS: "notions", resumer.MARQUE_RESUME: None}
    parties, genre = {"formules": [], "notions": []}, None
    for l in lignes:
        s = l.strip()
        if s in marques:
            genre = marques[s]
            continue
        if genre:
            parties[genre].append(l)
    return {g: _encadres(parties[g]) for g in ("formules", "notions")}


# ───────────── Enregistrement d'une leçon ─────────────

def _final(index, genre, nom):
    """Clé de l'entrée finale pour ce nom (clé, sinon alias ; renvois suivis), sinon None."""
    entrees = index[genre]
    k = cle(nom)
    if k not in entrees:
        k = next((c for c, e in entrees.items() if k in [cle(a) for a in e.get("alias", [])]), None)
    vus = set()
    while k in entrees and entrees[k].get("renvoi") and entrees[k]["renvoi"] in entrees and k not in vus:
        vus.add(k)
        k = entrees[k]["renvoi"]
    return k if k in entrees else None


def fichier_pour(index, genre, nom):
    """Nom de fichier (sans extension) : celui de l'entrée existante (clé, alias ou renvoi), sinon un nom libre."""
    k = _final(index, genre, nom)
    if k:
        return index[genre][k]["fichier"]
    pris = {str(e.get("fichier", "")).casefold() for e in index[genre].values()}
    base = nom_fichier(nom)
    fichier, n = base, 1
    while fichier.casefold() in pris:
        n += 1
        fichier = f"{base} ({n})"
    return fichier


def _date(quand):
    a, m, j = str(quand or "")[:10].split("-") if re.match(r"\d{4}-\d{2}-\d{2}", str(quand or "")) else ("", "", "")
    return f"{j}.{m}.{a}" if a else ""


def enregistrer_lecon(index, fiche, elements, contenu, quand, reperes):
    """Ajoute (ou remplace, même conversion) la source de chaque notion et formule nommée de la leçon.
    Deux encadrés de même nom dans la leçon : deux sources. Retourne les (genre, clé) touchés."""
    reperes = reperes if isinstance(reperes, dict) else {}
    contenu = contenu if isinstance(contenu, dict) else {}
    exemples = {}
    for n in contenu.get("notions") if isinstance(contenu.get("notions"), list) else []:
        if isinstance(n, dict):
            exemples.setdefault(cle(n.get("nom")), [
                {"texte": e.get("texte", ""), "source": e.get("source", "")}
                for e in (n.get("exemples") if isinstance(n.get("exemples"), list) else []) if isinstance(e, dict)])
    touches, poses = set(), {}                       # poses : (genre, clé) → sources de cette leçon déjà posées
    for genre in GENRES:
        for el in (elements or {}).get(genre, []):
            nom = " ".join(str(el.get("nom", "")).split())
            if not nom or (genre == "formules" and nom.casefold() == "formule"):
                continue
            k = _final(index, genre, nom)
            if k is None:
                k = cle(nom)
                index[genre][k] = {"nom": nom, "fichier": fichier_pour(index, genre, nom), "alias": [],
                                   "sources": [], "renvoi": None}
            source = {
                "conversion": fiche.get("id"), "cours": reperes.get("cours"), "seance": reperes.get("seance"),
                "source": el.get("source", ""), "date": reperes.get("date_seance") or _date(quand),
                "ajoute_le": quand, "lecon": fiche.get("chemin_vault"), "lignes": list(el.get("lignes", [])),
                "exemples": list(exemples.get(cle(nom), [])) if genre == "notions" else [],
            }
            entree = index[genre][k]
            n = poses.get((genre, k), 0)
            if not n:                                  # première fois dans cet appel : anciennes sources de la leçon retirées
                entree["sources"] = [s for s in entree["sources"] if s.get("conversion") != source["conversion"]]
            entree["sources"].insert(n, source)        # la leçon en tête, ses encadrés dans l'ordre de la leçon
            poses[(genre, k)] = n + 1
            touches.add((genre, k))
    return touches


# ───────────── Notes générées (Conceptual Vault) ─────────────

DOSSIER = "Conceptual Vault"
DOSSIERS = {"notions": "Notions", "formules": "Formules"}
TYPES = {"notions": "notion-smartexplorer", "formules": "formule-smartexplorer"}


def _ecrire_json(chemin, data):
    prov = _provisoire(chemin)
    with open(prov, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(prov, chemin)


_SQUELETTE = re.compile(r"""type\s*:\s*["']?squelette["']?|squelette\s*:\s*["']?true["']?""", re.I)


def _conversion_de(chemin):
    """Propriété `conversion:` de l'en-tête ; None pour un squelette (il porte la même `conversion:` que sa leçon)."""
    with open(chemin, "rb") as f:
        texte = f.read(2048).decode("utf-8", errors="replace")
    entete, _ = placer.lire_proprietes(texte)
    if any(_SQUELETTE.fullmatch(l.strip()) for l in entete):
        return None
    for ligne in entete:
        m = re.match(r"conversion\s*:\s*(.*?)\s*$", ligne)
        if m and m.group(1).strip("\"'"):
            return m.group(1).strip("\"'")
    return None


def chemins_conversions(cfg):
    """{conversion: chemin relatif au vault, sans « .md », en « / »} d'après l'en-tête des .md du vault
    (dossiers cachés, Conceptual Vault, Plan et Archiver du dépôt exclus, squelettes ignorés ; cache par mtime)."""
    chemin_cache = os.path.join(cfg["arrivee"], "concepts", "cache_conversions.json")
    try:
        with open(chemin_cache, encoding="utf-8") as f:
            ancien = json.load(f)
        if not isinstance(ancien, dict):
            ancien = {}
    except (OSError, ValueError):
        ancien = {}
    vault = cfg["vault"]
    depot = os.path.join(vault, cfg["dossier_depot"])
    exclus = {os.path.normcase(os.path.join(depot, d)) for d in (DOSSIER, "Plan", "Archiver")}
    cache = {}
    for base, dirs, fichiers in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".") and os.path.normcase(os.path.join(base, d)) not in exclus]
        for nom in fichiers:
            if not nom.lower().endswith(".md"):
                continue
            complet = os.path.join(base, nom)
            rel = os.path.relpath(complet, vault).replace(os.sep, "/")
            try:
                mtime = os.stat(complet).st_mtime_ns
                e = ancien.get(rel)
                if not (isinstance(e, dict) and e.get("mtime") == mtime and e.get("v") == 2):
                    e = {"mtime": mtime, "conversion": _conversion_de(complet), "v": 2}   # v2 : squelettes ignorés
            except OSError:
                continue
            cache[rel] = e
    try:
        os.makedirs(os.path.dirname(chemin_cache), exist_ok=True)
        _ecrire_json(chemin_cache, cache)
    except OSError:
        pass
    out = {}
    for rel, e in sorted(cache.items()):
        if e.get("conversion"):
            out.setdefault(str(e["conversion"]), rel[:-3])
    return out


def _sans_lien(texte):
    return resumer._sans_lien(" ".join(str(texte or "").split()))


def _chemin_lecon(source, conversions):
    chemin = conversions.get(source.get("conversion")) or str(source.get("lecon") or "").replace("\\", "/")
    if chemin.lower().endswith(".md"):
        chemin = chemin[:-3]
    return chemin


def _bloc(genre, source, conversions):
    seance = source.get("seance")
    seance = f"Séance {seance}, " if seance not in (None, "") else ""
    titre = f"## {_sans_lien(source.get('cours'))} — {seance}{_sans_lien(source.get('source'))} · {source.get('date') or ''}"
    lignes = [titre, "> [!info] Définition" if genre == "notions" else "> [!success] Formule"]
    lignes += ["> " + str(l) for l in source.get("lignes", [])]
    exemples = [e for e in source.get("exemples") or [] if isinstance(e, dict)]
    if exemples:
        lignes += ["", "**Exemples :**"]
        lignes += [f"- {_sans_lien(e.get('texte', ''))} ({_sans_lien(e.get('source', ''))})" for e in exemples]
    chemin = _chemin_lecon(source, conversions)
    lignes += ["", f"Leçon : [[{chemin}|{chemin.rsplit('/', 1)[-1]}]]"]
    return "\n".join(lignes)


def texte_note(genre, entree, conversions, cible=None, dossier_depot="SmartExplorer"):
    """Note complète d'une entrée de l'index. Entrée à `renvoi` : note de renvoi vers `cible` (entrée finale)."""
    entete = [f"type: {TYPES[genre]}"]
    if genre == "notions":
        placer.poser_liste(entete, "aliases", entree.get("alias") or [])
    haut = "---\n" + "\n".join(entete) + "\n---\n"
    titre = "# " + _sans_lien(entree.get("nom")) + "\n\n"
    if entree.get("renvoi") and cible is not None:
        chemin = "/".join([dossier_depot, DOSSIER, DOSSIERS[genre], str(cible.get("fichier"))])
        return haut + titre + f"Notion réunie avec [[{chemin}|{_sans_lien(cible.get('nom'))}]].\n"
    blocs = [_bloc(genre, s, conversions) for s in entree.get("sources", []) if isinstance(s, dict)]
    return haut + titre + "\n\n".join(blocs) + ("\n" if blocs else "")


def chemin_note(cfg, genre, entree):
    return os.path.join(cfg["vault"], cfg["dossier_depot"], DOSSIER, DOSSIERS[genre], entree["fichier"] + ".md")


def _cible(index, genre, entree):
    """Entrée finale d'un renvoi (suit les renvois), None si introuvable."""
    vus = set()
    while entree and entree.get("renvoi"):
        k = entree["renvoi"]
        if k in vus:
            return None
        vus.add(k)
        entree = index[genre].get(k)
    return entree


def ecrire_notes(cfg, index, touches):
    """Écrit (ou remplace) la note de chaque (genre, clé) touché ; retourne les remarques.
    Remplace seulement un fichier dont l'en-tête porte le bon `type:` ; sinon cette note seule est sautée.
    Lève placer.Refus si un dossier du Conceptual Vault sort du dépôt."""
    vault = os.path.realpath(cfg["vault"])
    depot = os.path.join(vault, cfg["dossier_depot"])
    conversions = chemins_conversions(cfg)
    remarques, prevus = [], []
    for genre, k in sorted(touches):
        entree = index.get(genre, {}).get(k)
        if not isinstance(entree, dict):
            continue
        dossier = os.path.join(depot, DOSSIER, DOSSIERS[genre])
        if not placer._dans(dossier, depot):
            raise placer.Refus("le dossier " + os.path.join(cfg["dossier_depot"], DOSSIER, DOSSIERS[genre])
                               + " sort du dépôt : rien n'est écrit")
        nom = str(entree.get("fichier", "")) + ".md"
        dest = os.path.join(dossier, nom)
        if nom == ".md" or nom_fichier(entree["fichier"]) != entree["fichier"] or not placer._dans(dest, dossier):
            remarques.append(f"« {nom} » : nom de fichier refusé, non écrite")
            continue
        if os.path.exists(dest):
            try:
                with open(dest, "rb") as f:
                    debut = f.read(8192).decode("utf-8", errors="replace")
            except OSError:
                debut = ""
            entete, _ = placer.lire_proprietes(debut)           # en-tête YAML seulement, jamais le corps
            if not any(re.fullmatch(r"type:\s*" + re.escape(TYPES[genre]) + r"\s*", l.strip()) for l in entete):
                remarques.append(f"« {nom} » existe déjà dans {DOSSIER} et n'est pas une note générée : non remplacée")
                continue
        cible = None
        if entree.get("renvoi"):
            cible = _cible(index, genre, entree)
            if cible is None:
                remarques.append(f"« {nom} » : notion de renvoi introuvable, non écrite")
                continue
        prevus.append((genre, entree, dest, cible))

    attente = os.path.join(cfg["arrivee"], "concepts", "_a_placer")
    n = 0
    for genre, entree, dest, cible in prevus:
        texte = texte_note(genre, entree, conversions, cible, cfg["dossier_depot"])
        try:
            os.makedirs(attente, exist_ok=True)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            prov = os.path.join(attente, f"{genre}-{os.getpid()}-{secrets.token_hex(4)}.md")
            with open(prov, "w", encoding="utf-8", newline="") as f:
                f.write(texte)
            os.replace(prov, dest)
            n += 1
        except OSError as e:
            remarques.append(f"« {os.path.basename(dest)} » non écrite : {e}")
    if n:
        commun.journal(cfg, "places", f"concepts\t{n} note(s)")
    return remarques


# ───────────── Décision de l'utilisateur sur les synonymes ─────────────

UNE_PROPOSITION_INCONNUE = "proposition inconnue ou déjà traitée"


def propositions(cfg):
    """Synonymes proposés, en attente de décision : [{"a", "b", "nom_a", "nom_b", "indice"}]."""
    try:
        index = lire_index(cfg)
    except OSError:                                    # index impossible à ouvrir : rien à proposer pour l'instant
        return []
    out = []
    for p in index["propositions"]:
        if isinstance(p, dict) and _paire(p) and p.get("genre", "notions") == "notions":
            out.append({"a": p["a"], "b": p["b"], "nom_a": str(p.get("nom_a") or p["a"]),
                        "nom_b": str(p.get("nom_b") or p["b"]), "indice": str(p.get("indice") or "")})
    return out


def _reunir(index, ka, kb):
    """Réunit deux notions de l'index (la cible : le plus de sources, égalité → kb) ; retourne (cible, absorbée)."""
    ea, eb = index["notions"][ka], index["notions"][kb]
    cible, absorbee = (ka, kb) if len(ea["sources"]) > len(eb["sources"]) else (kb, ka)
    t, o = index["notions"][cible], index["notions"][absorbee]
    def empreinte(s):
        return (s.get("conversion"), s.get("source"), tuple(str(x) for x in s.get("lignes") or []))
    deja = {empreinte(s) for s in t["sources"] if isinstance(s, dict)}
    for s in o["sources"]:                             # toutes les sources de l'absorbée, sauf un passage identique
        if isinstance(s, dict) and empreinte(s) not in deja:
            deja.add(empreinte(s))
            t["sources"].append(s)
    t["sources"].sort(key=lambda s: str(s.get("ajoute_le") or ""), reverse=True)   # tri stable
    vus = {cle(t.get("nom"))} | {cle(a) for a in t.get("alias", [])}
    for nom in [o.get("nom")] + list(o.get("alias") or []):
        if nom and cle(nom) not in vus:
            vus.add(cle(nom))
            t.setdefault("alias", []).append(" ".join(str(nom).split()))
    o["sources"], o["alias"], o["renvoi"] = [], [], cible
    # les autres propositions et refus qui nommaient l'absorbée visent désormais la cible
    paires = []
    for lst, est_prop in ((index["propositions"], True), (index["refus"], False)):
        neuf = []
        for p in lst:
            if isinstance(p, dict) and _paire(p) and absorbee in (p["a"], p["b"]):
                p = dict(p, a=cible if p["a"] == absorbee else p["a"], b=cible if p["b"] == absorbee else p["b"])
                if est_prop:
                    p["nom_a"] = index["notions"][p["a"]]["nom"]
                    p["nom_b"] = index["notions"][p["b"]]["nom"]
            neuf.append(p)
        lst[:] = neuf
    for lst in (index["propositions"], index["refus"]):
        vus_p, neuf = set(), []
        for p in lst:
            q = _paire(p)
            if isinstance(p, dict) and q and p["a"] == p["b"]:
                continue                                     # la paire s'est réduite à une seule notion
            if q is not None and q in vus_p:
                continue
            vus_p.add(q)
            neuf.append(p)
        lst[:] = neuf
    refusees = {_paire(x) for x in index["refus"]}
    index["propositions"] = [p for p in index["propositions"] if _paire(p) not in refusees]
    return cible, absorbee


def decider(cfg, a, b, reunir):
    """Décision de l'utilisateur sur une proposition de synonymes (paire non ordonnée de clés `a`, `b`).
    reunir=False : la paire est refusée, jamais reproposée. reunir=True : les deux notions sont réunies
    (l'absorbée devient une note de renvoi, rien n'est supprimé). Retourne {"ok": True, "remarques": [...]}
    ou {"ok": False, "refus": "…"} (« Conceptual Vault occupé : réessayez » si le verrou de l'index reste tenu).
    Lève placer.Refus si une note ne peut pas être écrite dans le dépôt."""
    try:
        with _verrou(cfg):
            return _decider(cfg, a, b, reunir)
    except Occupe:
        return {"ok": False, "refus": OCCUPE}


def _decider(cfg, a, b, reunir):
    index = lire_index(cfg)
    paire = frozenset((a, b))
    trouvees = [p for p in index["propositions"] if _paire(p) == paire]
    if not trouvees:
        return {"ok": False, "refus": UNE_PROPOSITION_INCONNUE}
    ka, kb = trouvees[0]["a"], trouvees[0]["b"]
    index["propositions"] = [p for p in index["propositions"] if _paire(p) != paire]
    if not reunir:
        index["refus"].append({"a": ka, "b": kb})
        ecrire_index(cfg, index)
        return {"ok": True, "remarques": []}
    entrees = index["notions"]
    if not all(isinstance(entrees.get(k), dict) and not entrees[k].get("renvoi") for k in (ka, kb)):
        ecrire_index(cfg, index)                             # proposition périmée : retirée, rien n'est réuni
        return {"ok": False, "refus": "une des deux notions n'existe plus ou est déjà réunie"}
    cible, absorbee = _reunir(index, ka, kb)
    ecrire_index(cfg, index)
    return {"ok": True, "remarques": ecrire_notes(cfg, index, {("notions", cible), ("notions", absorbee)})}


# ───────────── Placement d'une leçon (appelé par Placer) ─────────────

def _paire(p):
    """Paire non ordonnée d'une proposition ou d'un refus ({"a", "b"} ou [a, b]), sinon None."""
    if isinstance(p, dict):
        p = (p.get("a"), p.get("b"))
    if isinstance(p, (list, tuple)) and len(p) == 2 and all(isinstance(x, str) for x in p):
        return frozenset(p)
    return None


def proposer_synonymes(index, proposes):
    """Ajoute à index["propositions"] chaque synonyme proposé par l'IA dont les deux noms existent dans l'index
    (clé ou alias), désignent deux entrées finales différentes, et dont la paire (non ordonnée) n'est ni refusée
    ni déjà proposée. `a` / `b` : clés des entrées finales (`a` pour « nom », `b` pour « meme_que »)."""
    for p in proposes if isinstance(proposes, list) else []:
        if not isinstance(p, dict):
            continue
        a, b = _final(index, "notions", p.get("nom")), _final(index, "notions", p.get("meme_que"))
        if not a or not b or a == b:
            continue
        paires = {frozenset((a, b)), frozenset((cle(p.get("nom")), cle(p.get("meme_que"))))}
        if any(_paire(x) in paires for x in index["refus"] + index["propositions"]):
            continue
        index["propositions"].append({"genre": "notions", "a": a, "b": b, "nom_a": index["notions"][a]["nom"],
                                      "nom_b": index["notions"][b]["nom"],
                                      "indice": " ".join(str(p.get("indice") or "").split())})


def alimenter(cfg, fiche, octets, reperes):
    """Leçon placée → index puis notes du Conceptual Vault. `octets` : la leçon telle que copiée dans le vault ;
    `reperes` : {"cours", "seance", "date_seance"} retenus par Placer. Retourne les remarques ;
    lève une exception si l'index ne peut être lu ou écrit (Placer la transforme en remarque). Verrou de l'index
    tenu trop longtemps : remarque « Conceptual Vault occupé : réessayez », rien n'est écrit."""
    texte = octets.decode("utf-8").replace("\r\n", "\n") if isinstance(octets, bytes) else str(octets or "")
    contenu = fiche.get("contenu") if fiche.get("contenu_etat") == "pret" else None
    contenu = contenu if isinstance(contenu, dict) else None
    try:
        with _verrou(cfg):
            index = lire_index(cfg)
            touches = enregistrer_lecon(index, fiche, elements_du_bas(texte), contenu, fiche.get("place_le"), reperes)
            if contenu is not None:
                proposer_synonymes(index, contenu.get("synonymes_proposes"))
            ecrire_index(cfg, index)
            return ecrire_notes(cfg, index, touches)
    except Occupe:
        return [OCCUPE]
