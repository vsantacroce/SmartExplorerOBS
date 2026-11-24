"""Plan du cours, partie données : <arrivee>/cours/<cours>/plan.json (hors vault) et validation des
propositions d'opérations de l'IA (spec 8.1 à 8.3).

Rien n'est appliqué ici sans décision de Vincent : `valider` filtre la sortie de l'IA, `ajouter_propositions`
la range dans `propositions`, sous le verrou `plan.lock` du cours.
"""
import datetime as dt
import json
import os
import re
import tempfile

import commun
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
        return p
    _mettre_de_cote(chemin)
    return None


def _mettre_de_cote(chemin):
    dossier = os.path.dirname(chemin)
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
    try:
        with open(os.path.join(dossier, "journal.log"), "a", encoding="utf-8") as f:
            f.write(f"{commun.maintenant()}\t{texte}\n")
    except OSError:
        pass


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
    """Écrit plan.json (atomique) et en garde une copie datée dans historique\\plan-AAAAMMJJ-HHMMSS.json."""
    # le dossier vient toujours de `slug`, jamais de plan_["cours_vault"]
    dossier = commun.dossier_cours(cfg, slug)
    hist = os.path.join(dossier, "historique")
    os.makedirs(hist, exist_ok=True)
    _ecrire_json(os.path.join(dossier, "plan.json"), plan_)
    base = "plan-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    chemin, n = os.path.join(hist, base + ".json"), 1
    while os.path.exists(chemin):
        n += 1
        chemin = os.path.join(hist, f"{base}-{n}.json")
    _ecrire_json(chemin, plan_)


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
    les rejets sous la forme « raison\\télément abrégé ». Au plus 30 opérations par réponse."""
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
    reste (pid « op-<compteur> »), écrit, et renvoie le nombre ajouté. Rien n'est écrit si rien n'est ajouté."""
    with verrou(cfg, slug, _attente):
        p = lire(cfg, slug) or vide(cours_vault)
        refus = {r.get("cle") for r in p["refus"]}
        cles = {cle(q.get("op"), q.get("args"), p) for q in p["propositions"]}
        ajoutees = 0
        for prop in props:
            k = cle(prop["op"], prop["args"], p)
            if k in refus or k in cles:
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
