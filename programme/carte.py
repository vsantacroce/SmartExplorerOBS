"""Carte Moodle d'un cours : stockage par cours (carte.json + historique) et différences d'une carte à l'autre."""
import copy
import datetime as dt
import json
import os

import commun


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
