"""Conceptual Vault, partie données : index des notions et formules (hors vault).

Source de vérité : <arrivee>\\concepts\\index.json. Les notes du vault sont régénérées à partir de lui.
Entrée : {"nom", "fichier", "alias": [], "sources": [...], "renvoi": None}, sous "notions" ou "formules",
clé = cle(nom). Source : {"conversion", "cours", "seance", "source", "date", "ajoute_le", "lecon", "lignes", "exemples"}.
"""
import json, os, re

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
    """(index, lisible) : fichier absent → (vide, True) ; illisible ou mal formé → (vide, False) ;
    `propositions` / `refus` absents ou qui ne sont pas des listes sont ramenés à []."""
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            index = json.load(f)
    except FileNotFoundError:
        return _vide(), True
    except (OSError, ValueError):
        return _vide(), False
    if not isinstance(index, dict) or not all(isinstance(index.get(g), dict) for g in GENRES):
        return _vide(), False
    for k in ("propositions", "refus"):
        if not isinstance(index.get(k), list):
            index[k] = []
    return index, True


def lire_index(cfg):
    """Index lu ; absent, illisible ou mal formé → index vide (l'ancien fichier est mis de côté à l'écriture)."""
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
    prov = chemin + ".tmp"
    with open(prov, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    os.replace(prov, chemin)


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
    Retourne les (genre, clé) touchés."""
    reperes = reperes if isinstance(reperes, dict) else {}
    contenu = contenu if isinstance(contenu, dict) else {}
    exemples = {}
    for n in contenu.get("notions") if isinstance(contenu.get("notions"), list) else []:
        if isinstance(n, dict):
            exemples.setdefault(cle(n.get("nom")), [
                {"texte": e.get("texte", ""), "source": e.get("source", "")}
                for e in (n.get("exemples") if isinstance(n.get("exemples"), list) else []) if isinstance(e, dict)])
    touches = set()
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
            entree["sources"] = [s for s in entree["sources"] if s.get("conversion") != source["conversion"]]
            entree["sources"].insert(0, source)
            touches.add((genre, k))
    return touches
