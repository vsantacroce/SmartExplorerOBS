"""plan_relais.py — actions du relais pour l'onglet Plan (carte Moodle). Aucune IA.

Chaque fonction prend (cfg, msg) et retourne la réponse au menu ; elles sont inscrites dans relais.ACTIONS.
  cartographier    → analyse la page de cours Moodle, met à jour la carte du cours (ou demande le cours du vault)
  plan_etat        → cours cartographiés : bilan, à envoyer, différences, ressemblances, note à mettre à jour
  rattacher        → relie une fiche à une ressource Moodle (cmid)
  mettre_a_jour    → génère « Moodle — <cours>.md » et la fait placer dans <vault>/<dépôt>/Plan
  dossier_fichiers → complète la liste des fichiers d'un dossier Moodle
"""
import hashlib
import json
import os
import re

import carte
import commun
import concepts
import moodle
import placer

PAS_MOODLE = "Cette page ne ressemble pas à une page de cours Moodle."
SANS_RESSOURCE = "La page n'a montré aucune ressource : rechargez la page du cours puis relancez Planifier."


def chiffres(v):
    """Identifiant Moodle (cmid, id de cours) sous forme de chaîne de chiffres, sinon None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        v = str(v)
    return v if isinstance(v, str) and re.fullmatch(r"[0-9]{1,12}", v) else None


def _attente(cfg, moodle_id):
    return os.path.join(cfg["arrivee"], "cours", "_attente", moodle_id + ".html")


def journal_cours(cfg, slug, texte):
    chemin = commun.dossier_cours(cfg, slug, "journal.log")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(f"{commun.maintenant()}\t{texte}\n")


def empreinte(md):
    """Empreinte du rendu, sans la ligne mise_a_jour (qui suit la date de la carte, pas son contenu)."""
    corps = "\n".join(l for l in md.split("\n") if not l.startswith("mise_a_jour:"))
    return hashlib.sha256(corps.encode("utf-8")).hexdigest()


def _etats(c):
    return json.dumps({k: r.get("etat") for k, r in c["ressources"].items()}, sort_keys=True, ensure_ascii=False)


def par_cmid(cfg, cmid):
    """Carte dont les ressources contiennent ce cmid (ressource ouverte sans identifiant de cours), sinon None."""
    return next((c for c in carte.toutes(cfg) if cmid in (c.get("ressources") or {})), None)


def _lier_fiches(cfg, fiches, moodle_id, slug, ressources):
    """Fiches reçues avant la carte du cours (fiche.moodle.cours vide) : on y pose le cours,
    si elles portent le même cours_id, ou si leur cmid est une ressource de cette carte."""
    for f in fiches:
        m = f.get("moodle")
        if isinstance(m, dict) and not m.get("cours") and (m.get("cours_id") == moodle_id or str(m.get("cmid")) in ressources):
            try:
                actuelle = commun.lire_fiche(cfg, f["id"])
            except (OSError, ValueError):
                continue
            if isinstance(actuelle.get("moodle"), dict):
                actuelle["moodle"]["cours"] = slug
                commun.ecrire_fiche(cfg, actuelle)
                f["moodle"] = actuelle["moodle"]


def _changer_liaison(cfg, cours_vault):
    return (" Pour changer de liaison, supprimez le dossier " + commun.dossier_cours(cfg, commun.nettoyer_nom(cours_vault))
            + " puis relancez Planifier.")


def cartographier(cfg, msg):
    html = msg.get("html")
    attente = None
    if html:
        try:
            analyse = moodle.analyser(html, msg.get("url") or "")
        except ValueError:
            return {"ok": False, "erreur": PAS_MOODLE}
    else:
        mid = chiffres(msg.get("moodle_id"))
        if not mid:
            return {"ok": False, "refus": "identifiant de cours Moodle invalide"}
        attente = _attente(cfg, mid)
        try:
            with open(attente, encoding="utf-8") as f:
                html = f.read()
        except OSError:
            return {"ok": False, "refus": "page Moodle en attente introuvable : relancez Planifier depuis la page du cours"}
        try:
            analyse = moodle.analyser(html, "")
        except ValueError:
            return {"ok": False, "erreur": PAS_MOODLE}
    moodle_id = chiffres(analyse["cours"].get("id"))
    if not moodle_id:
        return {"ok": False, "erreur": PAS_MOODLE}

    precedente = carte.par_moodle(cfg, moodle_id)
    if (precedente and not analyse["ressources"]
            and any(not r.get("disparue_le") for r in (precedente.get("ressources") or {}).values())):
        return {"ok": False, "refus": SANS_RESSOURCE}
    cours_vault = msg.get("cours_vault")
    if cours_vault:
        if cours_vault not in commun.liste_cours(cfg):
            return {"ok": False, "refus": "cours inconnu : " + str(cours_vault)}
        if commun.nettoyer_nom(cours_vault) != cours_vault:
            return {"ok": False, "refus": "le nom du dossier « " + cours_vault + " » contient des caractères interdits pour "
                                          "SmartExplorerOBS (\\ / : * ? \" < > | # ^ [ ]) : renommez le dossier du cours dans le vault."}
        if precedente and precedente.get("cours_vault") != cours_vault:
            return {"ok": False, "refus": "ce cours Moodle est déjà relié à « " + str(precedente.get("cours_vault")) + " »."
                    + _changer_liaison(cfg, precedente["cours_vault"])}
        try:
            slug = commun.nettoyer_nom(cours_vault)
            autre = carte.lire(cfg, slug)
        except ValueError:
            return {"ok": False, "refus": "nom de cours invalide : " + str(cours_vault)}
        if not precedente and autre and str(autre.get("cours_moodle", {}).get("id")) != moodle_id:
            return {"ok": False, "refus": "« " + cours_vault + " » est déjà relié à un autre cours Moodle ("
                                          + str(autre.get("cours_moodle", {}).get("nom")) + ")."
                    + _changer_liaison(cfg, slug)}
    elif precedente:
        cours_vault = precedente["cours_vault"]
    else:
        chemin = _attente(cfg, moodle_id)
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(html)
        return {"ok": True, "besoin_cours": True, "moodle_id": moodle_id, "cours_moodle": analyse["cours"],
                "cours_propose": commun.proposer_cours(cfg, {"cours_moodle": analyse["cours"].get("nom")})}

    slug = commun.nettoyer_nom(cours_vault)
    quand = commun.maintenant()
    nouvelle = carte.fusionner(precedente, analyse, cours_vault, quand)
    for k, v in (precedente or {}).items():           # derniere_note, empreinte_note… gardés d'une carte à l'autre
        nouvelle.setdefault(k, v)
    for cmid, r in nouvelle["ressources"].items():   # fichiers de dossier vus à l'ouverture : gardés
        anciens = ((precedente or {}).get("ressources", {}).get(cmid) or {}).get("fichiers") or []
        urls = {f.get("url") for f in r.get("fichiers") or [] if isinstance(f, dict)}
        manquants = [f for f in anciens if isinstance(f, dict) and f.get("url") not in urls]
        if manquants:
            r["fichiers"] = list(r.get("fichiers") or []) + manquants
    fiches = commun.toutes_les_fiches(cfg)
    _lier_fiches(cfg, fiches, moodle_id, slug, nouvelle["ressources"])
    bilan = carte.calculer_etats(cfg, nouvelle, fiches)
    carte.ecrire(cfg, nouvelle)
    diffs = nouvelle["differences"][len((precedente or {}).get("differences", [])):]   # ajoutées par cette carte
    journal_cours(cfg, slug, f"cartographie\t{bilan['total']}\t{len(diffs)}")
    for p in {attente, _attente(cfg, moodle_id)} - {None}:
        try:
            os.remove(p)
        except OSError:
            pass
    return {"ok": True, "slug": slug, "bilan": bilan, "differences_nouvelles": diffs}


def _resume_cours(cfg, c, fiches):
    slug = commun.nettoyer_nom(c["cours_vault"])
    avant = _etats(c)
    bilan = carte.calculer_etats(cfg, c, fiches)
    if _etats(c) != avant:
        carte.ecrire(cfg, c, historique=False)
    ress = c["ressources"]
    titres = {s["id"]: carte._titre_section(s) for s in c.get("sections", [])}
    a_envoyer = [{"cmid": k, "nom": ress[k].get("nom", ""), "url": ress[k].get("url", ""), "type": ress[k].get("type"),
                  "section": titres.get(ress[k].get("section"), "")} for k in bilan["a_envoyer"]]
    ressemblances = [{"cmid": k, "nom": r.get("nom", ""), "candidats": r["etat"]["ressemble"]}
                     for k, r in sorted(ress.items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0)
                     if not r.get("disparue_le") and (r.get("etat") or {}).get("ressemble")]
    note, toutes_diffs = c.get("derniere_note"), c.get("differences", [])
    vue = c.get("note_vue") or {}          # carte rendue par la dernière note : sûr même dans la même seconde
    if note and isinstance(vue.get("differences"), int):
        diffs = toutes_diffs[vue["differences"]:]
    elif note:
        diffs = [d for d in toutes_diffs if (d.get("date") or "") > note]
    else:
        diffs = [d for d in toutes_diffs if d.get("date") == c.get("derniere_carte")]

    def titre(sid, defaut="(sans section)"):
        return titres.get(sid) or defaut

    diffs = [dict(d, libelle=carte._libelle_diff(d, c, titre, carte._plat)) for d in diffs]   # texte brut pour le menu
    a_jour = (bool(note) and note >= (c.get("derniere_carte") or "")
              and os.path.isfile(os.path.join(cfg["vault"], cfg["dossier_depot"], "Plan", carte.nom_note(c)))
              and vue.get("cartes") == len(c.get("cartes") or [])
              and c.get("empreinte_note") == empreinte(carte.rendre(c, bilan, cfg)))
    return {"slug": slug, "cours_vault": c["cours_vault"], "cours_moodle": c.get("cours_moodle"),
            "derniere_carte": c.get("derniere_carte"), "derniere_note": note, "bilan": bilan, "a_envoyer": a_envoyer,
            "differences_nouvelles": diffs, "ressemblances": ressemblances, "a_mettre_a_jour": not a_jour}


def plan_etat(cfg, msg):
    fiches = commun.toutes_les_fiches(cfg)
    return {"ok": True, "cours": [_resume_cours(cfg, c, fiches) for c in carte.toutes(cfg)],
            "notions_a_reunir": concepts.propositions(cfg)}


def carte_du_cours(cfg, slug):
    """(carte, None) ou (None, message de refus)."""
    try:
        commun.dossier_cours(cfg, slug if isinstance(slug, str) else "")
    except ValueError:
        return None, "nom de cours invalide : " + str(slug)
    c = carte.lire(cfg, slug)
    if not c:
        return None, "cours pas encore cartographié : " + slug
    return c, None


def rattacher(cfg, msg):
    slug, cmid = msg.get("slug"), chiffres(msg.get("cmid"))
    c, refus = carte_du_cours(cfg, slug)
    if refus:
        return {"ok": False, "refus": refus}
    if not cmid or cmid not in c["ressources"]:
        return {"ok": False, "refus": "ressource Moodle inconnue dans ce cours"}
    try:
        fiche = commun.lire_fiche(cfg, msg.get("id"))
    except (OSError, ValueError):
        return {"ok": False, "refus": "document introuvable"}
    fiche["moodle"] = {"cmid": cmid, "cours": slug}
    commun.ecrire_fiche(cfg, fiche)
    journal_cours(cfg, slug, f"rattachement\t{cmid}\t{fiche['id']}")
    return {"ok": True}


def mettre_a_jour(cfg, msg):
    slug = msg.get("slug")
    c, refus = carte_du_cours(cfg, slug)
    if refus:
        return {"ok": False, "refus": refus}
    bilan = carte.calculer_etats(cfg, c, commun.toutes_les_fiches(cfg))
    md = carte.rendre(c, bilan, cfg)
    try:
        chemins = placer.placer_genere(cfg, slug, {carte.nom_note(c): md})
    except placer.Refus as e:
        return {"ok": False, "refus": str(e)}
    except ValueError as e:
        return {"ok": False, "refus": "nom de cours invalide : " + str(e)}
    c["derniere_note"] = commun.maintenant()
    c["empreinte_note"] = empreinte(md)
    c["note_vue"] = {"cartes": len(c.get("cartes") or []), "differences": len(c.get("differences", []))}
    carte.ecrire(cfg, c, historique=False)
    journal_cours(cfg, slug, "mise_a_jour\t" + " | ".join(chemins))
    return {"ok": True, "chemins": chemins, "lien": placer.lien_obsidian(cfg, {"chemin_vault": chemins[0]})}


def dossier_fichiers(cfg, msg):
    mid, cmid = chiffres(msg.get("moodle_id")), chiffres(msg.get("cmid"))
    c = carte.par_moodle(cfg, mid) if mid else None
    if not c:
        return {"ok": False, "refus": "cours Moodle pas encore cartographié"}
    r = c["ressources"].get(cmid or "")
    if not r:
        return {"ok": False, "refus": "ressource Moodle inconnue dans ce cours"}
    if r.get("type") != "folder":
        return {"ok": False, "refus": "cette ressource n'est pas un dossier Moodle"}
    connus = [f for f in r.get("fichiers") or [] if isinstance(f, dict)]
    urls = {f.get("url") for f in connus}
    ajout = 0
    for f in (msg.get("fichiers") or [])[:500]:
        if not isinstance(f, dict):
            continue
        url = str(f.get("url") or "").strip()
        if not re.match(r"https?://", url, flags=re.I) or url in urls or len(url) > 2000:
            continue
        nom = re.sub(r"[\s\x00-\x1f\x7f]+", " ", str(f.get("nom") or "")).strip()[:200] or url.rsplit("/", 1)[-1][:200]
        connus.append({"nom": nom, "url": url})
        urls.add(url)
        ajout += 1
    if ajout:
        r["fichiers"] = connus
        carte.calculer_etats(cfg, c, commun.toutes_les_fiches(cfg))
        carte.ecrire(cfg, c)
        journal_cours(cfg, commun.nettoyer_nom(c["cours_vault"]), f"dossier_fichiers\t{cmid}\t{ajout}")
    return {"ok": True, "nombre": len(connus)}
