"""Plan du cours, partie données : <arrivee>/cours/<cours>/plan.json (hors vault) et validation des
propositions d'opérations de l'IA (spec 8.1 à 8.3).

Rien n'est appliqué ici sans décision de l'utilisateur : `valider` filtre la sortie de l'IA, `ajouter_propositions`
la range dans `propositions`, sous le verrou `plan.lock` du cours.
"""
import datetime as dt
import hashlib
import json
import os
import re
import tempfile

import carte
import commun
import concepts
import resumer

OCCUPE = "Plan du cours occupé : réessayez"
_ATTENTE_VERROU = 10.0

ROLES = ("support", "lecture", "complement", "exercice")
TYPES_LECTURE = ("sous_point", "repousse", "supprime", "autre")
MAX_OPERATIONS = 30
_REF = re.compile(r"n[0-9]+")
_NEW = re.compile(r"new:([^:]+):(n[0-9]+)")
_DATE = re.compile(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}")


# ───────────── Stockage ─────────────

def vide(cours_vault):
    return {"cours_vault": cours_vault, "parties": [], "seances": [], "journal": [], "propositions": [],
            "refus": [], "alias": {}, "compteur": 0, "derniere_note": None, "empreinte_note": None}


def lire(cfg, slug):
    """Plan du cours, ou None (pas de plan, nom invalide). Un plan.json illisible est mis de côté
    (plan.json.illisible-AAAAMMJJ-HHMMSS) et journalisé, au lieu d'être traité en silence comme absent.
    Un champ de premier niveau du mauvais type (listes, alias, compteur) rend le plan illisible.
    Un OSError à l'ouverture d'un fichier présent est relevé : jamais mis de côté."""
    try:
        chemin = commun.dossier_cours(cfg, slug, "plan.json")
    except ValueError:
        return None
    try:
        with open(chemin, encoding="utf-8") as f:
            p = json.load(f)
    except FileNotFoundError:
        return None
    except ValueError:
        p = None
    if isinstance(p, dict):
        for k, v in vide(p.get("cours_vault", slug)).items():
            p.setdefault(k, v)
        if _bien_type(p):
            return p
    _mettre_de_cote(chemin)
    return None


_LISTES = ("parties", "seances", "journal", "propositions", "refus")


def _bien_type(p):
    """Champs de premier niveau du bon type ; sinon le plan est traité comme illisible."""
    return (all(isinstance(p.get(k), list) for k in _LISTES) and isinstance(p.get("alias"), dict)
            and isinstance(p.get("compteur"), int) and not isinstance(p.get("compteur"), bool))


def _journal_cours(dossier, texte):
    try:
        with open(os.path.join(dossier, "journal.log"), "a", encoding="utf-8") as f:
            f.write(f"{commun.maintenant()}\t{texte}\n")
    except OSError:
        pass


def _mettre_de_cote(chemin):
    base = chemin + ".illisible-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    cible, n = base, 1
    while os.path.exists(cible):
        n += 1
        cible = f"{base}-{n}"
    try:
        os.replace(chemin, cible)
        texte = "plan illisible mis de côté\t" + os.path.basename(cible)
    except OSError as e:
        texte = "plan illisible (pas pu le mettre de côté : " + str(e) + ")"
    _journal_cours(os.path.dirname(chemin), texte)


def _ecrire_json(chemin, plan):
    """Écriture atomique : fichier temporaire unique dans le même dossier, puis os.replace."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(chemin), prefix=os.path.basename(chemin) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=1)
        os.replace(tmp, chemin)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def ecrire(cfg, slug, plan_):
    """Écrit plan.json (atomique) et en garde une copie datée dans historique\\plan-AAAAMMJJ-HHMMSS.json.
    La copie est faite au mieux : un échec est journalisé, jamais relevé une fois plan.json remplacé."""
    # le dossier vient toujours de `slug`, jamais de plan_["cours_vault"]
    dossier = commun.dossier_cours(cfg, slug)
    os.makedirs(dossier, exist_ok=True)
    _ecrire_json(os.path.join(dossier, "plan.json"), plan_)
    try:
        hist = os.path.join(dossier, "historique")
        os.makedirs(hist, exist_ok=True)
        base = "plan-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        chemin, n = os.path.join(hist, base + ".json"), 1
        while os.path.exists(chemin):
            n += 1
            chemin = os.path.join(hist, f"{base}-{n}.json")
        _ecrire_json(chemin, plan_)
    except OSError as e:
        _journal_cours(dossier, "historique du plan non écrit\t" + str(e))


def verrou(cfg, slug, _attente=None):
    """Verrou exclusif <cours>\\<slug>\\plan.lock autour de lecture → modification → écriture du plan.
    `_attente` remplace l'attente de 10 s (essais)."""
    chemin = commun.dossier_cours(cfg, slug, "plan.lock")
    return commun.verrou(chemin, OCCUPE, _ATTENTE_VERROU if _attente is None else _attente)


# ───────────── Clé d'une opération ─────────────

def _norm(v):
    return " ".join(str(v if v is not None else "").casefold().split())


def _titre_new(ident_id, plan, lot):
    """Titre de la partie à ajouter désignée par « new:<fiche>:<ref> », ou None."""
    if ident_id in lot:
        return lot[ident_id]
    m = _NEW.fullmatch(ident_id)
    if m:
        for p in plan.get("propositions", []):
            if (p.get("op") == "ajouter_partie" and p.get("fiche") == m.group(1)
                    and p.get("ref") == m.group(2)):
                return p.get("args", {}).get("titre")
    reel = (plan.get("alias") or {}).get(ident_id)
    if reel:
        for p in plan.get("parties", []):
            if p.get("id") == reel:
                return p.get("titre")
    return None


def _cle(op, args, plan, lot):
    def ident(v):
        v = "" if v is None else str(v)
        if v.startswith("new:"):
            t = _titre_new(v, plan, lot)
            if t is not None:
                return _norm(t)
        return _norm(v)

    a = args or {}
    if op == "ajouter_partie":
        champs = [_norm(a.get("titre"))]
    elif op == "renommer_partie":
        champs = [ident(a.get("id")), _norm(a.get("titre"))]
    elif op == "deplacer_partie":
        champs = [ident(a.get("id")), _norm(a.get("ordre")), ident(a.get("parent"))]
    elif op == "marquer_fait":
        champs = [ident(a.get("id")), _norm(a.get("seance"))]
    elif op == "rattacher_ressource":
        champs = [ident(a.get("id")), _norm(a.get("ref")), _norm(a.get("role"))]
    elif op == "ajouter_seance":
        champs = [_norm(a.get("numero"))]
    elif op == "divergence":
        champs = [ident(a.get("id")), _norm(a.get("constat"))]
    else:
        champs = [_norm(json.dumps(a, ensure_ascii=False, sort_keys=True))]
    return op + "|" + "|".join(champs)


def cle(op, args, plan):
    """Signature d'une opération, pour les refus et les doublons. Un id « new:<fiche>:<ref> » entre dans la clé
    par le titre de la partie à ajouter correspondante (propositions en attente du plan)."""
    return _cle(op, args, plan, {})


# ───────────── Validation de la sortie de l'IA ─────────────

class _Rejet(Exception):
    pass


def _entier(v, nom):
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 99:
        raise _Rejet(f"{nom} invalide (entier de 1 à 99)")
    return v


def _texte(v, nom, limite, vide_ok=False):
    if not isinstance(v, str):
        raise _Rejet(f"{nom} invalide")
    t = resumer._une_ligne(v)
    if not t and not vide_ok:
        raise _Rejet(f"{nom} vide")
    if len(t) > limite:
        raise _Rejet(f"{nom} trop long (plus de {limite} caractères)")
    return t


def valider(brut, plan_, ident, texte_lecon):
    """Filtre les opérations proposées par l'IA (liste `operations`). Renvoie (propositions valides, rejets),
    les rejets sous la forme « raison\\télément abrégé ». Au plus 30 opérations par réponse.
    Un id de partie est l'id d'une partie du plan, la `ref` d'une partie ajoutée plus haut dans le lot, ou l'id
    « new:<fiche>:<ref> » d'une partie proposée par une autre leçon et pas encore acceptée (gardé tel quel)."""
    if not isinstance(brut, list):
        return [], ["operations n'est pas une liste\t" + resumer._abrege(brut)]
    parties = {p.get("id") for p in plan_.get("parties", []) if isinstance(p, dict)}
    corpus = resumer._normaliser(texte_lecon)
    refus = {r.get("cle") for r in plan_.get("refus", []) if isinstance(r, dict)}
    cles = {_cle(p.get("op"), p.get("args"), plan_, {}) for p in plan_.get("propositions", [])
            if isinstance(p, dict)}
    refs, titres = set(), {}          # refs vus dans le lot ; "new:<ident>:<ref>" → titre
    props, rejets = [], []

    def id_partie(v, nom):
        if not isinstance(v, str):
            raise _Rejet(f"{nom} invalide")
        v = v.strip()
        if v in parties:
            return v
        if _REF.fullmatch(v) and f"new:{ident}:{v}" in titres:
            return f"new:{ident}:{v}"
        if _ajout_en_attente(plan_, v) is not None:              # partie proposée par une autre leçon
            return v
        raise _Rejet(f"{nom} inconnu")

    def parent_ou_none(v):
        return None if v is None else id_partie(v, "parent")

    for i, el in enumerate(brut):
        if i >= MAX_OPERATIONS:
            rejets.append("au-delà de 30 opérations\t" + resumer._abrege(el))
            continue
        try:
            if not isinstance(el, dict):
                raise _Rejet("élément invalide")
            op, a = el.get("op"), el.get("args")
            if op not in ("ajouter_partie", "renommer_partie", "deplacer_partie", "marquer_fait",
                          "rattacher_ressource", "ajouter_seance", "divergence"):
                raise _Rejet("opération inconnue")
            if not isinstance(a, dict):
                raise _Rejet("args invalide")
            justif = _texte(el.get("justification"), "justification", 300)
            extrait = _texte(el.get("extrait"), "extrait", 100000)
            norm = resumer._normaliser(extrait)
            if len(norm.split()) < 3 or norm not in corpus:
                raise _Rejet("extrait absent de la leçon")
            prop = {"op": op, "justification": justif, "extrait": extrait, "fiche": ident}
            ref = None
            if op == "ajouter_partie":
                ref = el.get("ref")
                if not isinstance(ref, str) or not _REF.fullmatch(ref):
                    raise _Rejet("ref invalide")
                if ref in refs:
                    raise _Rejet("ref en double dans le lot")
                args = {"titre": _texte(a.get("titre"), "titre", 150), "ordre": _entier(a.get("ordre"), "ordre"),
                        "parent": parent_ou_none(a.get("parent"))}
                prevu = a.get("prevu")
                if not isinstance(prevu, list):
                    raise _Rejet("prevu invalide")
                args["prevu"] = [_entier(n, "prevu") for n in prevu]
                prop["ref"] = ref
            elif op == "renommer_partie":
                args = {"id": id_partie(a.get("id"), "id"), "titre": _texte(a.get("titre"), "titre", 150)}
            elif op == "deplacer_partie":
                args = {"id": id_partie(a.get("id"), "id"), "ordre": _entier(a.get("ordre"), "ordre"),
                        "parent": parent_ou_none(a.get("parent"))}
                if args["parent"] == args["id"]:
                    raise _Rejet("parent identique à la partie")
            elif op == "marquer_fait":
                termine = a.get("termine", True)
                if not isinstance(termine, bool):
                    raise _Rejet("termine invalide")
                args = {"id": id_partie(a.get("id"), "id"), "seance": _entier(a.get("seance"), "seance"),
                        "termine": termine}
            elif op == "rattacher_ressource":
                if a.get("role") not in ROLES:
                    raise _Rejet("role invalide")
                args = {"id": id_partie(a.get("id"), "id"), "ref": "fiche:" + ident, "role": a["role"],
                        "note": _texte(a.get("note", ""), "note", 300, vide_ok=True)}
            elif op == "ajouter_seance":
                date = a.get("date", "")
                if not isinstance(date, str) or (date != "" and not _DATE.fullmatch(date)):
                    raise _Rejet("date invalide")
                args = {"numero": _entier(a.get("numero"), "numero"), "date": date,
                        "titre": _texte(a.get("titre"), "titre", 150), "fiche": ident}
            else:                                                           # divergence
                lectures = a.get("lectures")
                if not isinstance(lectures, list) or not 1 <= len(lectures) <= 3:
                    raise _Rejet("lectures invalides (1 à 3)")
                sortie = []
                for l in lectures:
                    if not isinstance(l, dict) or l.get("type") not in TYPES_LECTURE:
                        raise _Rejet("lecture invalide")
                    detail = _texte(l.get("detail", ""), "detail", 300, vide_ok=l["type"] != "sous_point")
                    if l["type"] == "sous_point":
                        detail = id_partie(detail, "detail")
                    sortie.append({"type": l["type"], "detail": detail})
                prop_l = a.get("lecture_proposee")
                if not isinstance(prop_l, str) or prop_l not in {l["type"] for l in sortie}:
                    raise _Rejet("lecture_proposee invalide")
                args = {"id": id_partie(a.get("id"), "id"), "constat": _texte(a.get("constat"), "constat", 300),
                        "lectures": sortie, "lecture_proposee": a["lecture_proposee"]}
            prop["args"] = args
            k = _cle(op, args, plan_, titres)
            if k in refus:
                raise _Rejet("déjà refusée")
            if k in cles:
                raise _Rejet("en double")
            cles.add(k)
            if op == "ajouter_partie":
                refs.add(ref)
                titres[f"new:{ident}:{ref}"] = args["titre"]
            props.append(prop)
        except _Rejet as e:
            rejets.append(f"{e}\t{resumer._abrege(el)}")
        except (TypeError, AttributeError, KeyError, ValueError):     # élément mal formé : rejeté seul
            rejets.append(f"élément mal formé\t{resumer._abrege(el)}")
    return props, rejets


# ───────────── Ajout sous verrou ─────────────

def ajouter_propositions(cfg, slug, cours_vault, props, _attente=None):
    """Sous verrou : relit plan.json (vide si absent), écarte les clés refusées ou déjà en attente, ajoute le
    reste (pid « op-<compteur> »), écrit, et renvoie le nombre ajouté. Rien n'est écrit si rien n'est ajouté.
    Une proposition dont un id « new:… » ne désigne plus ni une partie à ajouter en attente ni un alias (partie du
    lot écartée en double ou refusée, ou refusée entre-temps) est écartée aussi ; un lot vient parents d'abord."""
    with verrou(cfg, slug, _attente):
        p = lire(cfg, slug) or vide(cours_vault)
        refus = {r.get("cle") for r in p["refus"]}
        cles = {cle(q.get("op"), q.get("args"), p) for q in p["propositions"]}
        ajoutees = 0
        for prop in props:
            orphelin = any(i.startswith("new:") and i not in p["alias"] and _ajout_en_attente(p, i) is None
                           for i in _ids_partie(prop))
            k = cle(prop["op"], prop["args"], p)
            if orphelin or k in refus or k in cles:
                continue
            cles.add(k)
            p["compteur"] += 1
            nouvelle = {"pid": f"op-{p['compteur']}", "op": prop["op"], "args": prop["args"],
                        "justification": prop.get("justification", ""), "extrait": prop.get("extrait", ""),
                        "fiche": prop.get("fiche"), "cree_le": commun.maintenant()}
            if prop.get("ref"):
                nouvelle["ref"] = prop["ref"]
            p["propositions"].append(nouvelle)
            ajoutees += 1
        if ajoutees:
            ecrire(cfg, slug, p)
        return ajoutees


# ───────────── Décision de l'utilisateur sur une proposition (spec 8.3) ─────────────

_SANS_OBJET = "sans objet"
_CYCLE = "déplacement impossible : la partie deviendrait sa propre sous-partie"


def _aujourdhui():
    return dt.date.today().strftime("%d.%m.%Y")


def _partie(plan_, ident):
    for p in plan_.get("parties", []):
        if p.get("id") == ident:
            return p
    return None


def _ajout_en_attente(plan_, ident):
    """Proposition ajouter_partie en attente désignée par « new:<fiche>:<ref> », ou None."""
    m = _NEW.fullmatch(ident) if isinstance(ident, str) else None
    if not m:
        return None
    for p in plan_.get("propositions", []):
        if p.get("op") == "ajouter_partie" and p.get("fiche") == m.group(1) and p.get("ref") == m.group(2):
            return p
    return None


def _titre(plan_, ident):
    """Titre d'une partie (existante, alias, ou ajout en attente) ; l'id brut si inconnu."""
    reel = (plan_.get("alias") or {}).get(ident, ident)
    p = _partie(plan_, reel)
    if p:
        return p.get("titre", "")
    a = _ajout_en_attente(plan_, ident)
    if a:
        return a.get("args", {}).get("titre", ident)
    return "" if ident is None else str(ident)


def libelle(prop, plan_):
    """Phrase en clair (texte brut) d'une proposition."""
    a, op = prop.get("args") or {}, prop.get("op")
    t = lambda i: f"« {_titre(plan_, i)} »"
    if op == "ajouter_partie":
        return f"Ajouter la partie « {a.get('titre')} » (ordre {a.get('ordre')})"
    if op == "renommer_partie":
        return f"Renommer {t(a.get('id'))} en « {a.get('titre')} »"
    if op == "deplacer_partie":
        cible = f"sous {t(a['parent'])}" if a.get("parent") else "à la racine"
        return f"Déplacer {t(a.get('id'))} {cible} (ordre {a.get('ordre')})"
    if op == "marquer_fait":
        etat = "faite" if a.get("termine", True) else "commencée"
        return f"Marquer {t(a.get('id'))} comme {etat} en séance {a.get('seance')}"
    if op == "rattacher_ressource":
        return f"Rattacher cette leçon à la partie {t(a.get('id'))} ({a.get('role')})"
    if op == "ajouter_seance":
        return f"Ajouter la séance {a.get('numero')} : {a.get('titre')}"
    if op == "divergence":
        return f"Divergence sur {t(a.get('id'))} : {a.get('constat')}"
    return str(op)


def choix_possibles(prop, plan_=None):
    """Choix offerts pour une proposition. Pour une divergence : une entrée par lecture (la proposée d'abord),
    puis « ignorer ». `plan_` (facultatif) sert à nommer le parent d'un sous-point."""
    if prop.get("op") != "divergence":
        return [{"valeur": "accepter", "libelle": "Accepter"}, {"valeur": "refuser", "libelle": "Refuser"}]
    a = prop.get("args") or {}
    lectures = sorted(a.get("lectures", []), key=lambda l: l.get("type") != a.get("lecture_proposee"))
    sortie = []
    for l in lectures:
        typ, detail = l.get("type"), l.get("detail", "")
        if typ == "sous_point":
            nom = f"Sous-point de « {_titre(plan_, detail) if plan_ is not None else detail} »"
        elif typ == "repousse":
            nom = "Repoussée"
        elif typ == "supprime":
            nom = "Supprimée"
        else:
            nom = f"Autre : {detail}"
        sortie.append({"valeur": typ, "libelle": nom})
    sortie.append({"valeur": "ignorer", "libelle": "Ignorer pour l'instant"})
    return sortie


def _ids_utilises(prop, choix):
    """Ids de parties dont l'application de la proposition dépend."""
    a, op = prop.get("args") or {}, prop.get("op")
    if op in ("ajouter_partie",):
        return [a.get("parent")]
    if op == "deplacer_partie":
        return [a.get("id"), a.get("parent")]
    if op == "divergence":
        ids = [a.get("id")]
        if choix == "sous_point":
            ids += [l.get("detail") for l in a.get("lectures", []) if l.get("type") == "sous_point"][:1]
        return ids
    if op in ("renommer_partie", "marquer_fait", "rattacher_ressource"):
        return [a.get("id")]
    return []


def _ids_partie(prop):
    """Ids de parties cités par une proposition : id, parent, detail des lectures sous_point."""
    a = prop.get("args") or {}
    ids = [a.get("id"), a.get("parent")]
    ids += [l.get("detail") for l in a.get("lectures") or [] if isinstance(l, dict) and l.get("type") == "sous_point"]
    return [i for i in ids if isinstance(i, str)]


def ajouts_en_attente(plan_):
    """Parties proposées (ajouter_partie en attente), désignées par leur id « new:<fiche>:<ref> »."""
    sortie = []
    for p in plan_.get("propositions", []):
        if isinstance(p, dict) and p.get("op") == "ajouter_partie" and p.get("ref"):
            a = p.get("args") or {}
            sortie.append({"id": f"new:{p.get('fiche')}:{p['ref']}", "titre": a.get("titre"), "ordre": a.get("ordre"),
                           "parent": a.get("parent"), "prevu": a.get("prevu"),
                           "statut": "proposée, pas encore acceptée"})
    return sortie


def _mentionne(prop, ident):
    def vu(v):
        if isinstance(v, str):
            return v == ident
        if isinstance(v, dict):
            return any(vu(x) for x in v.values())
        if isinstance(v, list):
            return any(vu(x) for x in v)
        return False
    return vu(prop.get("args"))


def _freres(plan_, parent):
    return sorted((p for p in plan_["parties"] if p.get("parent") == parent), key=lambda p: p.get("ordre", 0))


def _renumeroter(plan_, parent):
    for i, p in enumerate(_freres(plan_, parent), 1):
        p["ordre"] = i


def _descend_de(plan_, ident, ancetre):
    """Vrai si `ident` est `ancetre` ou l'un de ses descendants."""
    vus = set()
    while ident is not None and ident not in vus:
        if ident == ancetre:
            return True
        vus.add(ident)
        p = _partie(plan_, ident)
        ident = p.get("parent") if p else None
    return False


def _placer(plan_, p, parent, ordre):
    """Place la partie `p` sous `parent` à `ordre` (frères suivants décalés), ordres 1..n recontigus."""
    ancien = p.get("parent")
    p["parent"] = "<détachée>"                      # hors de toute fratrie le temps de renuméroter
    _renumeroter(plan_, ancien)
    p["parent"] = parent
    for s in _freres(plan_, parent):
        if s is not p and s.get("ordre", 0) >= ordre:
            s["ordre"] += 1
    p["ordre"] = ordre
    _renumeroter(plan_, parent)


def _id_libre(plan_):
    pris = {p.get("id") for p in plan_["parties"]}
    n = 1
    while f"p{n}" in pris:
        n += 1
    return f"p{n}"


def _deplacer(plan_, ident, parent, ordre):
    if parent is not None and _descend_de(plan_, parent, ident):
        return _CYCLE
    _placer(plan_, _partie(plan_, ident), parent, ordre)
    return None


def _appliquer(plan_, prop, choix, rv):
    """Modifie les parties selon la proposition acceptée. Renvoie un refus (texte) ou None.
    `rv(id)` résout un id par les alias."""
    a, op = prop.get("args") or {}, prop.get("op")
    if op == "ajouter_partie":
        parent = rv(a.get("parent")) if a.get("parent") else None
        p = {"id": _id_libre(plan_), "ordre": 0, "titre": a.get("titre", ""), "parent": parent,
             "prevu": list(a.get("prevu", [])), "fait": [], "statut": "prevu", "ressources": [],
             "source_annonce": prop.get("fiche") or "", "repousse_a": ""}
        plan_["parties"].append(p)
        _placer(plan_, p, parent, a.get("ordre", 1))
        if prop.get("ref"):
            plan_["alias"][f"new:{prop.get('fiche')}:{prop['ref']}"] = p["id"]
    elif op == "renommer_partie":
        _partie(plan_, rv(a["id"]))["titre"] = a.get("titre", "")
    elif op == "deplacer_partie":
        return _deplacer(plan_, rv(a["id"]), rv(a["parent"]) if a.get("parent") else None, a.get("ordre", 1))
    elif op == "marquer_fait":
        p = _partie(plan_, rv(a["id"]))
        p["fait"] = sorted(set(p.get("fait", [])) | {a.get("seance")})
        p["statut"] = "fait" if a.get("termine", True) else "en_cours"
    elif op == "rattacher_ressource":
        p = _partie(plan_, rv(a["id"]))
        res = {"ref": a.get("ref"), "role": a.get("role"), "note": a.get("note", "")}
        p["ressources"] = [r for r in p.get("ressources", []) if r.get("ref") != res["ref"]] + [res]
    elif op == "ajouter_seance":
        s = {"numero": a.get("numero"), "date": a.get("date", ""), "titre": a.get("titre", ""),
             "fiche": a.get("fiche", prop.get("fiche"))}
        plan_["seances"] = sorted([x for x in plan_["seances"] if x.get("numero") != s["numero"]] + [s],
                                  key=lambda x: x["numero"])
    elif op == "divergence":
        lecture = next((l for l in a.get("lectures", []) if l.get("type") == choix), {})
        p = _partie(plan_, rv(a["id"]))
        if choix == "sous_point":
            parent = rv(lecture.get("detail"))
            return _deplacer(plan_, p["id"], parent, len(_freres(plan_, parent)) + 1)
        if choix == "repousse":
            p["statut"], p["repousse_a"] = "repousse", lecture.get("detail", "")
        elif choix == "supprime":
            p["statut"] = "supprime"
    return None


def decider(cfg, slug, pid, choix, _attente=None):
    """Applique la décision de l'utilisateur sur la proposition `pid`, sous verrou, après relecture du plan.
    Renvoie {"ok": True, "texte"} ou {"ok": False, "refus"}. Rien n'est écrit en cas de refus."""
    try:
        with verrou(cfg, slug, _attente):
            plan_ = lire(cfg, slug)
            prop = next((p for p in (plan_ or {}).get("propositions", []) if p.get("pid") == pid), None)
            if prop is None:
                return {"ok": False, "refus": "proposition inconnue ou déjà traitée"}
            if choix not in {c["valeur"] for c in choix_possibles(prop)}:
                return {"ok": False, "refus": "choix invalide"}
            source = "fiche:" + str(prop.get("fiche"))

            def journal(texte, decision, source=source):
                plan_["journal"].append({"date": _aujourdhui(), "texte": texte, "source": source,
                                         "decision": decision})

            def retirer(p):
                plan_["propositions"] = [q for q in plan_["propositions"] if q is not p]

            texte = libelle(prop, plan_)
            if choix == "ignorer":
                retirer(prop)
                journal(texte, "ignorée")
                msg = "Ignorée pour l'instant : " + texte
            elif choix == "refuser":
                plan_["refus"].append({"cle": cle(prop["op"], prop["args"], plan_), "date": commun.maintenant()})
                avant = dict(plan_, propositions=list(plan_["propositions"]))   # titres des parties retirées
                retirer(prop)
                journal(texte, "refusée")
                if prop["op"] == "ajouter_partie" and prop.get("ref"):
                    a_retirer = [f"new:{prop.get('fiche')}:{prop['ref']}"]
                    while a_retirer:                     # cascade : les propositions qui en dépendent (toute leçon)
                        nid = a_retirer.pop()
                        for q in [q for q in plan_["propositions"] if _mentionne(q, nid)]:
                            journal(libelle(q, avant), _SANS_OBJET, "fiche:" + str(q.get("fiche")))
                            retirer(q)
                            if q["op"] == "ajouter_partie" and q.get("ref"):
                                a_retirer.append(f"new:{q.get('fiche')}:{q['ref']}")
                msg = "Refusée : " + texte
            else:
                alias = plan_.get("alias") or {}
                ids = [i for i in _ids_utilises(prop, choix) if i]
                for i in ids:
                    if i.startswith("new:") and i not in alias and _ajout_en_attente(plan_, i):
                        return {"ok": False, "refus": f"acceptez d'abord la partie « {_titre(plan_, i)} »"}
                rv = lambda i: alias.get(i, i)
                if any(_partie(plan_, rv(i)) is None for i in ids):
                    retirer(prop)
                    journal(texte, _SANS_OBJET)
                    msg = "Sans objet : une partie concernée n'existe plus"
                else:
                    refus = _appliquer(plan_, prop, choix, rv)
                    if refus:
                        return {"ok": False, "refus": refus}
                    retirer(prop)
                    journal(texte, "acceptée")
                    msg = "Acceptée : " + texte
            ecrire(cfg, slug, plan_)
            return {"ok": True, "texte": msg}
    except commun.Occupe:
        return {"ok": False, "refus": OCCUPE}


# ───────────── Note générée « Plan — <cours>.md » (spec 8.4) ─────────────

_SUFFIXES = {"fait": " ✅", "en_cours": " ⏳", "supprime": " ✖ supprimée"}
_ROLES_TITRES = (("support", "Supports"), ("lecture", "Lectures"), ("complement", "Compléments"),
                 ("exercice", "Exercices"))


def nom_note(plan_):
    return "Plan — " + plan_["cours_vault"] + ".md"


def empreinte(md):
    """Empreinte du rendu, sans la ligne mise_a_jour (qui suit l'heure du rendu, pas son contenu)."""
    corps = "\n".join(l for l in md.split("\n") if not l.startswith("mise_a_jour:"))
    return hashlib.sha256(corps.encode("utf-8")).hexdigest()


def _seances_texte(numeros):
    n = [str(x) for x in numeros]
    if len(n) == 1:
        return "séance " + n[0]
    return "séances " + ", ".join(n[:-1]) + " et " + n[-1]


def _suffixe(p):
    if p.get("statut") == "repousse":
        quand = carte._plat(p.get("repousse_a"))
        if quand:
            quand = " à " + ("la " if quand.casefold().startswith("séance") else "") + carte._md(quand)
        return " ↪ repoussée" + quand
    return _SUFFIXES.get(p.get("statut"), "")


def _arbre(plan_):
    """[(numéro affiché, partie, niveau de titre 2|3)] dans l'ordre du plan. Sous un premier niveau : une seule
    numérotation i.j ; les niveaux plus profonds sont rendus comme des sous-parties, numérotés à la suite."""
    parties = [p for p in plan_.get("parties", []) if isinstance(p, dict)]
    vus = set()

    def enfants(parent):
        return sorted((p for p in parties if p.get("parent") == parent and id(p) not in vus),
                      key=lambda p: p.get("ordre", 0))

    sortie = []
    for i, p in enumerate(enfants(None), 1):
        vus.add(id(p))
        sortie.append((str(i), p, 2))
        j = 0

        def descendre(parent):
            nonlocal j
            for q in enfants(parent.get("id")):
                vus.add(id(q))
                j += 1
                sortie.append((f"{i}.{j}", q, 3))
                descendre(q)
        descendre(p)
    return sortie


def rendre(cfg, plan_):
    """Markdown de la note « Plan — <cours> » (spec 8.4). Aucun texte venant de l'IA n'y crée de lien."""
    cours = plan_["cours_vault"]
    chemins = concepts.chemins_conversions(cfg)
    cache = {}

    def fiche(ident):
        if ident not in cache:
            try:
                cache[ident] = commun.lire_fiche(cfg, ident)
            except (OSError, ValueError, TypeError):
                cache[ident] = None
        return cache[ident]

    def nom_fiche(ident):
        f = fiche(ident) or {}
        return carte._plat(f.get("nom") or f.get("titre") or f.get("nom_fichier") or ident)

    def lien(ident, cellule=False):
        """Lien vers la leçon, ou « nom (non placée) ». Dans une cellule de tableau, la barre de l'alias est échappée."""
        chemin = chemins.get(ident)
        if chemin and not re.search(r"[\[\]|]", chemin):
            return "[[" + chemin + ("\\|" if cellule else "|") + re.sub(r"[\[\]|]", "", nom_fiche(ident)) + "]]"
        return carte._md(nom_fiche(ident)) + " (non placée)"

    def ident_de(ref):
        return ref[len("fiche:"):] if isinstance(ref, str) and ref.startswith("fiche:") else None

    arbre = _arbre(plan_)
    actives = [p for _, p, _ in arbre if p.get("statut") != "supprime"]
    n_fait = sum(1 for p in actives if p.get("statut") == "fait")
    n_cours = sum(1 for p in actives if p.get("statut") == "en_cours")
    n_repousse = sum(1 for p in actives if p.get("statut") == "repousse")
    n_prop = len(plan_.get("propositions", []))
    bilan = [carte._plur(len(actives), "partie")]
    if n_fait:
        bilan.append(carte._plur(n_fait, "faite"))
    if n_cours:
        bilan.append(f"{n_cours} en cours")
    if n_repousse:
        bilan.append(carte._plur(n_repousse, "repoussée"))
    if n_prop:
        bilan.append(carte._plur(n_prop, "proposition") + " en attente dans SmartExplorerMoodle")

    L = ["---", "type: plan-cours", "cours: " + carte._yaml(cours),
         "mise_a_jour: " + carte._yaml(carte._heure(commun.maintenant())), "---",
         "# Plan — " + carte._plat(cours), "", "> " + " · ".join(bilan), ""]
    numeros = {}
    for num, p, niveau in arbre:
        numeros[p.get("id")] = num
        L.append("#" * niveau + " " + num + ("." if niveau == 2 else "") + " " + carte._md(p.get("titre"))
                 + _suffixe(p))
        details = []
        prevu = [x for x in p.get("prevu") or [] if x not in (None, "")]
        fait = [x for x in p.get("fait") or [] if x not in (None, "")]
        ligne = ""
        if prevu:
            ligne = "**Prévu :** " + _seances_texte(prevu) + "."
        if fait:
            ligne += (" " if ligne else "") + "**Fait :** " + _seances_texte(fait) \
                + (", en cours" if p.get("statut") == "en_cours" else "") + "."
        if ligne:
            details.append(ligne)
        ressources = [r for r in p.get("ressources") or [] if isinstance(r, dict) and ident_de(r.get("ref"))]
        for role, titre in _ROLES_TITRES:
            liens = []
            for r in (r for r in ressources if r.get("role") == role):
                note = carte._md(r.get("note"))
                liens.append(lien(ident_de(r["ref"])) + (f" ({note})" if note else ""))
            if liens:
                details.append(f"**{titre} :** " + ", ".join(liens))
        resume = ""
        for r in ressources:
            ident = ident_de(r["ref"])
            if r.get("role") == "support" and chemins.get(ident):
                f = fiche(ident) or {}
                contenu = f.get("contenu") if f.get("contenu_etat") == "pret" else None
                resume = carte._plat(contenu.get("idee_centrale") if isinstance(contenu, dict) else "")
                break
        if resume:
            details.append("**Résumé :** " + resumer._sans_lien(resume))
        L += ["> " + d for d in details] + [""]

    L.append("## Séances")
    seances = [s for s in plan_.get("seances", []) if isinstance(s, dict)]
    if seances:
        L += ["| N° | Date | Titre | Support | Parties traitées |", "|---|---|---|---|---|"]
        for s in sorted(seances, key=lambda s: s.get("numero", 0)):
            traitees = [numeros[p["id"]] for _, p, _ in arbre if s.get("numero") in (p.get("fait") or [])]
            support = lien(s["fiche"], True) if s.get("fiche") else ""
            L.append(f"| {carte._md(s.get('numero'))} | {carte._md(s.get('date'))} | {carte._md(s.get('titre'))} "
                     f"| {support} | {', '.join(traitees)} |")
    else:
        L.append("Aucune séance enregistrée.")
    L += ["", "## Changements de structure"]
    journal = [j for j in plan_.get("journal", []) if isinstance(j, dict)]
    if journal:
        for j in journal:
            source = j.get("source")
            ident = ident_de(source)
            origine = lien(ident) if ident else carte._md(source)
            decision = carte._plat(j.get("decision"))
            L.append(f"- {carte._md(j.get('date'))} — {carte._md(j.get('texte'))}"
                     + (f" ({origine})" if origine else "") + "."
                     + (" " + decision[:1].upper() + decision[1:] + "." if decision else ""))
    else:
        L.append("Aucun changement.")
    return "\n".join(L) + "\n"
