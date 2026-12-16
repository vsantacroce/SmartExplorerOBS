"""plan_relais.py — actions du relais pour l'onglet Plan (carte Moodle). Aucune IA.

Chaque fonction prend (cfg, msg) et retourne la réponse au menu ; elles sont inscrites dans relais.ACTIONS.
  cartographier    → analyse la page de cours Moodle, met à jour la carte du cours (ou demande le cours du vault)
  plan_etat        → cours cartographiés : bilan, à envoyer, différences, ressemblances, note à mettre à jour
  rattacher        → relie une fiche à une ressource Moodle (cmid)
  mettre_a_jour    → génère « Moodle — <cours>.md » et « Plan — <cours>.md », les fait placer dans <vault>/<dépôt>/Plan/<cours>
  dossier_fichiers → complète la liste des fichiers d'un dossier Moodle
"""
import json
import os
import re

import carte
import commun
import concepts
import moodle
import placer
import plan
import tags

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
    return plan.empreinte(md)


def chemin_note(cfg, slug, nom):
    """Chemin complet d'une note générée : <vault>\\<dépôt>\\Plan\\<cours>\\<nom>."""
    return os.path.join(cfg["vault"], placer.dossier_plan(cfg, slug), nom)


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
                                          "SmartExplorerMoodle (\\ / : * ? \" < > | # ^ [ ]) : renommez le dossier du cours dans le vault."}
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


def structure(c, a_envoyer=(), cfg=None):
    """Structure Moodle du cours pour le menu : les sections dans l'ordre, et pour chacune ses ressources
    (non disparues) avec leur état : "placee" (dans le vault), "recue" (convertie, pas encore placée),
    "a_envoyer" (convertible, pas encore reçue) ou "autre" (forum, quiz… rien à convertir).
    "nouveau": True sur une ressource apparue à la dernière planification du cours.
    Avec `cfg`, une ressource dans le vault porte aussi "chemin" (sa note) et "nature" (le tag lu dans la note)."""
    manquantes = set(a_envoyer)
    # Nouveau = vu pour la première fois à la dernière planification (jamais à la toute première : tout y serait nouveau).
    derniere = c.get("derniere_carte") if len(c.get("cartes") or []) >= 2 else None
    sortie = []
    for s in sorted(c.get("sections", []), key=lambda x: x.get("ordre", 0)):
        ress = []
        for cmid, r in sorted(c.get("ressources", {}).items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0):
            if r.get("section") != s["id"] or r.get("disparue_le"):
                continue
            e = r.get("etat") or {}
            etat = ("placee" if e.get("place") or e.get("copie_vault") else "recue" if e.get("recu")
                    else "a_envoyer" if cmid in manquantes else "autre")
            ligne = {"cmid": cmid, "nom": r.get("nom", ""), "url": r.get("url", ""), "type": r.get("type"), "etat": etat}
            if derniere and r.get("premiere_vue") == derniere:
                ligne["nouveau"] = True
            chemin = (e.get("place") or [None])[0] or e.get("copie_vault")
            if cfg and etat == "placee" and chemin:
                ligne["chemin"] = chemin.replace("\\", "/")
                ligne["nature"] = tags.lire(cfg, chemin)
            ress.append(ligne)
        sortie.append({"titre": carte._titre_section(s), "ressources": ress})
    return sortie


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
              and os.path.isfile(chemin_note(cfg, slug, carte.nom_note(c)))
              and vue.get("cartes") == len(c.get("cartes") or [])
              and c.get("empreinte_note") == empreinte(carte.rendre(c, bilan, cfg)))
    return {"slug": slug, "cours_vault": c["cours_vault"], "cours_moodle": c.get("cours_moodle"),
            "derniere_carte": c.get("derniere_carte"), "derniere_note": note, "bilan": bilan, "a_envoyer": a_envoyer,
            "differences_nouvelles": diffs, "ressemblances": ressemblances, "a_mettre_a_jour": not a_jour,
            "structure": structure(c, bilan["a_envoyer"], cfg)}


def _cours_du_plan(cfg):
    """[(slug, carte ou None, plan ou None)] : un cours par dossier ayant une carte ou un plan.json."""
    racine = os.path.join(cfg["arrivee"], "cours")
    try:
        noms = sorted(os.listdir(racine), key=str.casefold)
    except OSError:
        return []
    res = []
    for nom in noms:
        try:
            c, p = carte.lire(cfg, nom), plan.lire(cfg, nom)
        except ValueError:
            continue
        if c or p:
            res.append((nom, c, p))
    return res


def _ancienne_note(cfg, cours_vault):
    """Note « Moodle — <cours>.md » posée à la racine de Plan\\ par le chantier 1 (chemin relatif au vault), sinon None."""
    rel = os.path.join(cfg["dossier_depot"], "Plan", "Moodle — " + cours_vault + ".md")
    return rel if os.path.isfile(os.path.join(cfg["vault"], rel)) else None


def reconciliation_interrompue(rec):
    """Vrai pour une réconciliation « en_cours » dont le processus (pid) n'existe plus : tuée en route.
    Sans pid, on ne conclut pas (dans le doute, en cours). Rien n'est écrit : seul l'affichage en tient compte."""
    return (isinstance(rec, dict) and rec.get("etat") == "en_cours" and rec.get("pid") is not None
            and not commun.processus_vivant(rec["pid"]))


def note_a_ouvrir(cfg, slug):
    """Note générée d'un cours à ouvrir, relative au vault : « Plan — » si elle existe, sinon « Moodle — ».
    Renvoie (chemin relatif, None) ou (None, refus)."""
    try:
        commun.dossier_cours(cfg, slug if isinstance(slug, str) else "")
    except ValueError:
        return None, "nom de cours invalide : " + str(slug)
    c, p = carte.lire(cfg, slug), plan.lire(cfg, slug)
    if not c and not p:
        return None, "cours sans carte ni plan : " + slug
    noms = ([plan.nom_note(p)] if p else []) + ([carte.nom_note(c)] if c else [])
    for nom in noms:
        rel = os.path.join(placer.dossier_plan(cfg, slug), nom)
        if os.path.isfile(os.path.join(cfg["vault"], rel)):
            return rel, None
    return None, "note pas encore écrite : cliquez Mettre à jour"


def _resume_plan(cfg, slug, c, p, fiches, moodle_en_retard):
    cours_vault = (c or {}).get("cours_vault") or (p or {}).get("cours_vault") or slug
    parties = bool(p and p.get("parties"))
    props = [{"pid": q.get("pid"), "texte": plan.libelle(q, p), "justification": q.get("justification", ""),
              "extrait": q.get("extrait", ""), "choix": plan.choix_possibles(q, p)}
             for q in (p or {}).get("propositions", [])]
    en_retard = bool(moodle_en_retard)
    if parties:
        en_retard = (en_retard or not os.path.isfile(chemin_note(cfg, slug, plan.nom_note(p)))
                     or p.get("empreinte_note") != plan.empreinte(plan.rendre(cfg, p)))
    message = (carte._plur(len(props), "proposition") + " en attente" if parties or props
               else "Plan : en attente d'un syllabus ou d'une première séance")
    reconciliations = sum(1 for f in fiches if f.get("cours") == slug
                          and isinstance(f.get("plan_reconciliation"), dict)
                          and f["plan_reconciliation"].get("etat") == "en_cours"
                          and not reconciliation_interrompue(f["plan_reconciliation"]))
    return {"slug": slug, "cours_vault": cours_vault, "statut": "actif" if parties else "attente",
            "message": message, "propositions": props, "reconciliations_en_cours": reconciliations,
            "a_mettre_a_jour": en_retard, "ancienne_note": _ancienne_note(cfg, cours_vault)}


def plan_etat(cfg, msg):
    fiches = commun.toutes_les_fiches(cfg)
    cours = [_resume_cours(cfg, c, fiches) for c in carte.toutes(cfg)]
    en_retard = {r["slug"]: r["a_mettre_a_jour"] for r in cours}
    plans = [_resume_plan(cfg, slug, c, p, fiches, en_retard.get(slug)) for slug, c, p in _cours_du_plan(cfg)]
    retard_plan = {x["slug"]: x["a_mettre_a_jour"] for x in plans}
    for r in cours:                                  # le bouton et le badge de la carte couvrent aussi la note Plan
        r["a_mettre_a_jour"] = bool(r["a_mettre_a_jour"] or retard_plan.get(r["slug"]))
    return {"ok": True, "cours": cours, "plans": plans, "notions_a_reunir": concepts.propositions(cfg)}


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
    try:
        commun.dossier_cours(cfg, slug if isinstance(slug, str) else "")
    except ValueError:
        return {"ok": False, "refus": "nom de cours invalide : " + str(slug)}
    c, p = carte.lire(cfg, slug), plan.lire(cfg, slug)
    textes = {}
    if c:
        bilan = carte.calculer_etats(cfg, c, commun.toutes_les_fiches(cfg))
        textes[carte.nom_note(c)] = carte.rendre(c, bilan, cfg)
    if p and p.get("parties"):
        textes[plan.nom_note(p)] = plan.rendre(cfg, p)
    if not textes:
        return {"ok": False, "refus": "rien à mettre à jour pour ce cours"}
    try:
        chemins = placer.placer_genere(cfg, slug, textes)
    except placer.Refus as e:
        return {"ok": False, "refus": str(e)}
    except ValueError as e:
        return {"ok": False, "refus": "nom de cours invalide : " + str(e)}
    if c:
        c["derniere_note"] = commun.maintenant()
        c["empreinte_note"] = empreinte(textes[carte.nom_note(c)])
        c["note_vue"] = {"cartes": len(c.get("cartes") or []), "differences": len(c.get("differences", []))}
        carte.ecrire(cfg, c, historique=False)
    if p and plan.nom_note(p) in textes:
        try:
            with plan.verrou(cfg, slug):                 # relu sous verrou : une décision a pu passer entre-temps
                actuel = plan.lire(cfg, slug)
                if actuel:
                    actuel["derniere_note"] = commun.maintenant()
                    actuel["empreinte_note"] = plan.empreinte(textes[plan.nom_note(p)])
                    plan.ecrire(cfg, slug, actuel)
        except commun.Occupe:
            journal_cours(cfg, slug, "mise_a_jour\tempreinte du plan non enregistrée (plan occupé)")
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
