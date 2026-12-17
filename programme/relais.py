"""relais.py — hôte « native messaging » appelé par l'extension Brave.

Protocole Chromium : chaque message = 4 octets de longueur (little-endian) + JSON UTF-8.
L'extension envoie un message, le relais répond une fois et se termine.

Actions :
  etat       → cours du vault, notes en cours / prêtes / en erreur, archive récente
  envoyer    → enregistre le fichier reçu et lance la conversion en arrière-plan
  placer     → appelle Placer (seul code qui écrit dans le vault)
  ecarter    → met une note de côté (rien n'est supprimé)
  relancer   → relance une conversion interrompue ou en erreur (essais précédents gardés dans essais/)
  signaler   → enregistre un défaut constaté sur un document
  ouvrir     → ouvre la note dans Obsidian, la source ou le dossier du document, ou la note « Plan — » (à défaut « Moodle — ») d'un cours
  cartographier, plan_etat, rattacher, mettre_a_jour, dossier_fichiers
             → onglet Plan (carte Moodle d'un cours), voir plan_relais.py
"""
import base64
import datetime
import json
import os
import struct
import secrets
import subprocess
import sys
import time
import traceback

import carte
import commun
import atelier
import banc_cours
import concepts
import doublons
import placer
import plan
import plan_relais
import reperes
import squelette
import tags

ICI = os.path.dirname(os.path.abspath(__file__))
TAILLE_MAX_REPONSE = 900_000          # Chromium refuse une réponse de plus de 1 Mo


def lire_message():
    brut = sys.stdin.buffer.read(4)
    if len(brut) < 4:
        return None
    n = struct.unpack("<I", brut)[0]
    return json.loads(sys.stdin.buffer.read(n).decode("utf-8"))


def repondre(obj):
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
    sys.stdout.buffer.flush()


# ── Actions ──────────────────────────────────────────────────────

def resume_fiche(f):
    cles = ("id", "etat", "type", "titre", "url", "nom_fichier", "nom_propose", "cours_propose", "nom", "cours",
            "recu_le", "termine_le", "place_le", "erreur", "interrompue_le", "relances", "alertes", "a_verifier", "resume", "mesures",
            "chemin_vault", "remarques_placement", "signalements", "etape", "pages", "scan", "debut_conversion",
            "squelette", "moodle", "date_proposee", "seance_proposee", "contenu", "contenu_etat", "contenu_erreur", "mesures_resume",
            "contenu_apres_placement", "plan_reconciliation", "atelier", "atelier_raisons", "nature_proposee")
    r = {k: f.get(k) for k in cles if f.get(k) is not None}
    if plan_relais.reconciliation_interrompue(r.get("plan_reconciliation")):   # affichage seulement : fiche intacte
        r["plan_reconciliation"] = dict(r["plan_reconciliation"], etat="interrompue")
    return r


def decrire_pdf(chemin):
    """Nombre de pages et PDF scanné ou non (peu de texte natif), pour l'estimation du temps."""
    try:
        import fitz
        with fitz.open(chemin) as doc:
            n = doc.page_count
            echantillon = [doc[i].get_text() for i in range(min(n, 10))]
        texte_moyen = sum(len(t.strip()) for t in echantillon) / max(1, len(echantillon))
        return n, texte_moyen < 80
    except Exception:
        return None, None


def reperes_manquants(f, cartes):
    """Repères à proposer pour une note reçue avant qu'on les calcule (ou sans cours connu à la réception) :
    cours, date et numéro de séance, tag, tirés de la carte Moodle du cours et du nom du document. Rien n'est écrit."""
    m = f.get("moodle") if isinstance(f.get("moodle"), dict) else {}
    cmid = str(m.get("cmid") or "")
    noms = (f.get("titre"), f.get("nom_fichier"))
    c = next((x for x in cartes if cmid and cmid in (x.get("ressources") or {})), None)
    cours = f.get("cours_propose") or m.get("cours")
    if not c and cours:
        c = next((x for x in cartes if x.get("cours_vault") == cours), None)
    if not c and not cours:                    # cours inconnu : le cours dont une ressource porte ce nom
        c = next((x for x in cartes if reperes.ressource_par_nom(x, noms)), None)
    if c and not cmid:
        cmid = reperes.ressource_par_nom(c, noms) or ""
    try:
        jour = datetime.date.fromisoformat(str(f.get("recu_le") or "")[:10])
    except ValueError:
        jour = datetime.date.today()
    p = reperes.proposer(c, cmid, noms, jour)
    sortie = {k: v for k, v in p.items() if not f.get(k)}
    if not f.get("cours_propose") and ((c or {}).get("cours_vault") or m.get("cours")):
        sortie["cours_propose"] = (c or {}).get("cours_vault") or m.get("cours")
    return sortie


def action_etat(cfg, msg):
    fiches = commun.toutes_les_fiches(cfg)
    actives = []
    for f in fiches:
        if f.get("etat") not in ("recu", "en_conversion", "prete", "erreur", "interrompue"):
            continue
        raison = commun.conversion_interrompue(cfg, f)
        if raison:                                   # rien ne terminera cette conversion : on le note
            f = marquer_interrompue(cfg, f["id"], raison) or f
        if (f.get("etat") == "prete" and f.get("contenu_etat") == "en_cours" and f.get("pid")
                and not commun.processus_vivant(f["pid"], f.get("pid_cree"))):
            f = marquer_resume_interrompu(cfg, f["id"]) or f
        r = resume_fiche(f)
        if f.get("etat") in ("recu", "en_conversion"):
            r["progression"] = commun.progression(cfg, f)
            r["estimation"] = commun.estimation(cfg, f, fiches)
        actives.append(r)
    # Notes prêtes déjà dans le vault (même fichier, même adresse Moodle) : signalées dans le menu, à écarter.
    pretes = [r for r in actives if r.get("etat") == "prete"]
    # Repères manquants (notes reçues avant le calcul des propositions) : proposés quand même dans le menu.
    if pretes:
        try:
            cartes = carte.toutes(cfg)
            for r in pretes:
                r.update(reperes_manquants(r, cartes))
        except (OSError, ValueError) as e:
            commun.journal(cfg, "erreurs_relais", f"reperes\t{e}")
    if pretes and os.path.isdir(cfg["vault"]):
        try:
            notes, empr = doublons.notes_du_vault(cfg), doublons.empreintes(cfg, fiches)
            par_id = {f["id"]: f for f in fiches}
            for r in pretes:
                f = par_id.get(r["id"], {})
                deja = doublons.deja_dans_le_vault(doublons.chercher(
                    cfg, ident=f.get("id"), url=f.get("url"), empreinte=empr.get(f.get("id")),
                    cmid=(f.get("moodle") or {}).get("cmid"), fiches=fiches, notes=notes, empr=empr))
                if deja:
                    r["deja_envoye"] = deja
        except OSError as e:                   # un contrôle manqué ne vide jamais le menu
            commun.journal(cfg, "erreurs_relais", f"doublons\t{e}")
    archive = [resume_fiche(f) for f in fiches if f.get("etat") == "placee"][: int(msg.get("archive_max", 40))]
    rep = {"ok": True, "cours": commun.liste_cours(cfg), "depot": cfg["dossier_depot"],
           "vault_ok": os.path.isdir(cfg["vault"]), "actives": actives, "archive": archive}
    while len(json.dumps(rep, ensure_ascii=False).encode("utf-8")) > TAILLE_MAX_REPONSE and rep["archive"]:
        rep["archive"] = rep["archive"][:-5]
    return rep


def marquer_resume_interrompu(cfg, ident):
    """Le processus de conversion est mort pendant le résumé : relit la fiche et, si elle est toujours « prête »
    avec un résumé « en_cours », passe contenu_etat en « erreur ». La note n'est pas touchée. Retourne la fiche
    écrite, ou None (fiche illisible ou changée entre-temps)."""
    try:
        actuelle = commun.lire_fiche(cfg, ident)
        if actuelle.get("etat") != "prete" or actuelle.get("contenu_etat") != "en_cours":
            return None
        actuelle.update(contenu_etat="erreur", contenu_erreur="résumé interrompu (programme arrêté)")
        commun.ecrire_fiche(cfg, actuelle)
    except (OSError, ValueError):
        return None
    commun.journal(cfg, "resumes", f"{ident}\terreur\trésumé interrompu (programme arrêté, pid {actuelle.get('pid')})")
    return actuelle


def marquer_interrompue(cfg, ident, raison):
    """Relit la fiche et la passe en « interrompue » si elle est toujours en conversion. Retourne la fiche écrite,
    ou None si elle n'a pas pu être lue ou écrite (fichier occupé : on réessaiera au prochain affichage)."""
    try:
        actuelle = commun.lire_fiche(cfg, ident)
        if actuelle.get("etat") not in ("recu", "en_conversion"):
            return actuelle
        if commun.conversion_interrompue(cfg, actuelle) is None:     # relue : elle a démarré entre-temps
            return actuelle
        actuelle.update(etat="interrompue", interrompue_le=commun.maintenant(), erreur="Conversion interrompue : " + raison)
        commun.ecrire_fiche(cfg, actuelle)
    except (OSError, ValueError):
        return None
    commun.journal(cfg, "conversions", f"{ident}\tinterrompue\t{raison}")
    return actuelle


REFUS_RANGEMENT = ("Impossible de ranger l'essai précédent : un fichier du document est ouvert ailleurs. "
                   "Fermez le dossier du document puis réessayez.")


def action_relancer(cfg, msg):
    """Relance la conversion d'un document interrompu ou en erreur. Les essais précédents sont gardés de côté."""
    fiche = commun.lire_fiche(cfg, msg["id"])
    if fiche.get("etat") not in ("interrompue", "erreur"):
        return {"ok": False, "refus": "seule une conversion interrompue ou en erreur peut être relancée"}
    if fiche.get("pid") and commun.processus_vivant(fiche["pid"], fiche.get("pid_cree")):
        return {"ok": False, "refus": "la conversion tourne encore : attendez qu'elle se termine"}
    base = commun.dossier(cfg, fiche["id"])
    racine_essais = os.path.join(base, "essais")
    horodatage = time.strftime("%Y%m%d-%H%M%S")
    rangement, n = os.path.join(racine_essais, horodatage), 1
    while os.path.exists(rangement):                 # un dossier par relance, même deux dans la même seconde
        n += 1
        rangement = os.path.join(racine_essais, f"{horodatage}-{n}")
    try:
        for nom in ("travail", "livraison", "conversion.log"):
            p = os.path.join(base, nom)
            if os.path.exists(p):
                os.makedirs(rangement, exist_ok=True)
                os.replace(p, os.path.join(rangement, nom))
    except OSError:
        try:
            os.rmdir(rangement)                      # rien n'a pu y être rangé : pas de dossier d'essai vide
        except OSError:
            pass
        return {"ok": False, "refus": REFUS_RANGEMENT}
    # La fiche « reçue » portant le nouveau jeton est écrite juste avant le lancement (le processus lancé la
    # relit aussitôt et s'arrête si elle n'est pas « reçue ») ; si le lancement échoue, l'ancienne fiche revient.
    avant = dict(fiche)
    for cle in ("erreur", "mesures", "termine_le", "interrompue_le", "pid", "pid_cree", "debut_conversion",
                "resume", "nom_propose", "alertes", "a_verifier"):
        fiche.pop(cle, None)
    fiche.update(etat="recu", essai=secrets.token_hex(8), relance_le=commun.maintenant(),
                 relances=int(fiche.get("relances") or 0) + 1)
    commun.ecrire_fiche(cfg, fiche)
    try:
        lancer_conversion(cfg, fiche["id"], fiche["essai"])
    except Exception as e:
        commun.ecrire_fiche(cfg, avant)
        return {"ok": False, "refus": f"La conversion n'a pas pu être relancée : {e}"}
    commun.journal(cfg, "conversions", f"{fiche['id']}\trelancée")
    return {"ok": True}


def lancer_conversion(cfg, ident, essai=None):
    """Processus détaché : la conversion survit à la fermeture du relais."""
    journal_conv = open(commun.dossier(cfg, ident, "conversion.log"), "ab")
    args = [sys.executable, os.path.join(ICI, "convertir.py"), ident] + ([essai] if essai else [])
    base = 0
    if os.name == "nt":
        base = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    try:
        for flags in ((base | 0x01000000), base):     # 0x01000000 = CREATE_BREAKAWAY_FROM_JOB
            try:
                subprocess.Popen(args, cwd=ICI, stdin=subprocess.DEVNULL, stdout=journal_conv, stderr=journal_conv,
                                 creationflags=flags, close_fds=True)
                return
            except OSError:
                continue
    finally:
        journal_conv.close()
    raise RuntimeError("impossible de lancer la conversion")


def lancer_reconciliation(cfg, ident):
    """Processus détaché : la réconciliation du plan survit à la fermeture du relais (journal plan.log de la fiche)."""
    journal_plan = open(commun.dossier(cfg, ident, "plan.log"), "ab")
    args = [sys.executable, os.path.join(ICI, "reconcilier.py"), ident]
    base = 0
    if os.name == "nt":
        base = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    try:
        for flags in ((base | 0x01000000), base):     # 0x01000000 = CREATE_BREAKAWAY_FROM_JOB
            try:
                subprocess.Popen(args, cwd=ICI, stdin=subprocess.DEVNULL, stdout=journal_plan, stderr=journal_plan,
                                 creationflags=flags, close_fds=True)
                return
            except OSError:
                continue
    finally:
        journal_plan.close()
    raise RuntimeError("impossible de lancer la réconciliation du plan")


def action_envoyer(cfg, msg):
    # Déjà envoyé (même fichier, même adresse Moodle, même ressource) : pas de deuxième conversion payée sans le savoir.
    empreinte = None
    if msg.get("type") in ("pdf", "pptx", "fichier") and msg.get("donnees"):
        try:
            empreinte = doublons.empreinte_octets(base64.b64decode(msg["donnees"]))
        except (ValueError, TypeError):
            empreinte = None
    if not msg.get("forcer"):
        cmid_ = plan_relais.chiffres((msg.get("moodle") or {}).get("cmid")) if isinstance(msg.get("moodle"), dict) else None
        trouves = doublons.chercher(cfg, url=msg.get("url"), empreinte=empreinte, cmid=cmid_)
        if trouves:
            commun.journal(cfg, "envois", f"-\tdoublon refusé\t{msg.get('url')}\t{doublons.phrase(trouves)}")
            return {"ok": False, "doublon": trouves, "refus": "Pas envoyé : " + doublons.phrase(trouves) + "."}
    ident = commun.nouvel_id()
    src = commun.dossier(cfg, ident, "source")
    os.makedirs(src)
    typ = msg.get("type")
    if typ in ("pdf", "pptx", "fichier"):
        nom = commun.nettoyer_nom(msg.get("nom_fichier") or "document.pdf") or "document.pdf"
        donnees = base64.b64decode(msg["donnees"])
        if len(donnees) < 100:
            raise ValueError("fichier vide ou illisible")
        if typ == "pdf" and not donnees.startswith(b"%PDF"):
            raise ValueError("le fichier reçu n'est pas un PDF (page de connexion ?)")
        if not os.path.splitext(nom)[1]:
            nom += ".pdf"
        with open(os.path.join(src, nom), "wb") as f:
            f.write(donnees)
    elif typ == "web":
        nom = "page.html"
        with open(os.path.join(src, nom), "w", encoding="utf-8") as f:
            f.write(msg.get("html") or "")
        if not (msg.get("html") or "").strip():
            raise ValueError("page vide")
        d_img = os.path.join(src, "images")
        os.makedirs(d_img)
        for img in msg.get("images", []):
            n = commun.nettoyer_nom(img.get("nom", ""))
            if n and img.get("donnees"):
                with open(os.path.join(d_img, n), "wb") as f:
                    f.write(base64.b64decode(img["donnees"]))
    else:
        raise ValueError("type inconnu : " + str(typ))

    indices = msg.get("indices") or {}
    pages, scan = decrire_pdf(os.path.join(src, nom)) if typ == "pdf" else (None, None)
    fiche = {"id": ident, "etat": "recu", "type": typ, "titre": msg.get("titre"), "url": msg.get("url"),
             "nom_fichier": nom, "indices": indices, "recu_le": commun.maintenant(), "pages": pages, "scan": scan,
             "essai": secrets.token_hex(8), "empreinte": empreinte,
             "cours_propose": commun.proposer_cours(cfg, {**indices, "titre": msg.get("titre"), "url": msg.get("url"),
                                                          "fichier": nom})}
    if typ == "pdf":                       # squelette « titres seulement » : prêt en quelques secondes
        try:
            nom_sq = commun.nettoyer_nom(os.path.splitext(msg.get("titre") or nom)[0]) or "Notes"
            texte, _, libelle = squelette.creer(os.path.join(src, nom), ident, nom_sq, msg.get("url"))
            with open(commun.dossier(cfg, ident, "squelette.md"), "w", encoding="utf-8") as f:
                f.write(texte)
            fiche["squelette"] = {"etat": "pret", "nom_propose": nom_sq, "libelle": libelle}
        except Exception as e:
            fiche["squelette"] = {"etat": "impossible", "erreur": str(e)[:200]}
    m = msg.get("moodle") if isinstance(msg.get("moodle"), dict) else {}
    cmid, cours_id = plan_relais.chiffres(m.get("cmid")), plan_relais.chiffres(m.get("cours_id"))
    if cmid:                               # ressource Moodle connue de l'extension (spec 6.5)
        c = carte.par_moodle(cfg, cours_id) if cours_id else None
        if not c:                          # ouverte depuis l'onglet Plan (pas d'ouvreur) : retrouvée par le cmid
            c = plan_relais.par_cmid(cfg, cmid)
        if c:
            fiche["moodle"] = {"cmid": cmid, "cours": commun.nettoyer_nom(c["cours_vault"])}
            fiche["cours_propose"] = fiche["cours_propose"] or c["cours_vault"]
        else:                              # cours pas encore cartographié : rapproché à la cartographie
            fiche["moodle"] = {"cmid": cmid, "cours": None, "cours_id": cours_id}
    # Repères préremplis dans le menu (modifiables) : date et numéro de séance ; cours du jour si rien ne l'a trouvé.
    try:
        import datetime
        jour = datetime.date.today()
        c_doc = (carte.par_moodle(cfg, cours_id) if cours_id else None) or (plan_relais.par_cmid(cfg, cmid) if cmid else None)
        fiche.update(reperes.proposer(c_doc, cmid, (msg.get("titre"), nom), jour))
        if not fiche.get("cours_propose"):
            fiche["cours_propose"] = (c_doc or {}).get("cours_vault") or reperes.cours_du_jour(carte.toutes(cfg), jour)
    except Exception:                      # une proposition manquée ne bloque jamais la réception
        pass
    commun.ecrire_fiche(cfg, fiche)
    commun.journal(cfg, "envois", f"{ident}\t{typ}\t{msg.get('url') or nom}")
    squelette_auto(cfg, fiche)
    lancer_conversion(cfg, ident, fiche["essai"])
    return {"ok": True, "id": ident}


def squelette_auto(cfg, fiche, ouvrir=True):
    """Place le squelette tout de suite, sans clic, quand le cours est connu (réglage `squelette_auto`, vrai par défaut) :
    on peut prendre des notes pendant que la conversion tourne. Cours inconnu ou nom déjà pris : le squelette reste
    à placer à la main dans le menu. Ne lève jamais : un placement manqué ne bloque pas la conversion."""
    sq = fiche.get("squelette") or {}
    if not cfg.get("squelette_auto", True) or sq.get("etat") != "pret" or not fiche.get("cours_propose"):
        return False
    try:                                   # document déjà dans le vault (envoi forcé) : pas de deuxième squelette d'office
        if doublons.deja_dans_le_vault(doublons.chercher(cfg, ident=fiche["id"], url=fiche.get("url"),
                                                         empreinte=fiche.get("empreinte"), cmid=(fiche.get("moodle") or {}).get("cmid"))):
            commun.journal(cfg, "envois", f"{fiche['id']}\tsquelette non placé d'office\tdocument déjà dans le vault")
            return False
    except (OSError, ValueError):
        pass
    try:
        reperes_ = {"date_seance": fiche.get("date_proposee"), "seance": fiche.get("seance_proposee")}
        placee = placer.placer_squelette(cfg, fiche["id"], sq.get("nom_propose") or "Notes", fiche["cours_propose"], reperes_)
    except (placer.Refus, OSError, ValueError) as e:
        commun.journal(cfg, "envois", f"{fiche['id']}\tsquelette non placé d'office\t{e}")
        return False
    commun.journal(cfg, "envois", f"{fiche['id']}\tsquelette placé d'office\t{placee['squelette'].get('chemin_vault')}")
    if ouvrir:
        try:
            os.startfile(placer.lien_obsidian(cfg, {"chemin_vault": placee["squelette"]["chemin_vault"]}))
        except (OSError, AttributeError):
            pass
    return True


def action_placer_squelette(cfg, msg):
    try:
        fiche = placer.placer_squelette(cfg, msg["id"], msg.get("nom", ""), msg.get("cours", ""))
    except placer.Refus as e:
        return {"ok": False, "refus": str(e)}
    sq = fiche["squelette"]
    lien = placer.lien_obsidian(cfg, {"chemin_vault": sq["chemin_vault"]})
    if msg.get("ouvrir", True):
        try:
            os.startfile(lien)
        except OSError:
            pass
    return {"ok": True, "fiche": resume_fiche(fiche), "lien": lien}


def action_placer(cfg, msg):
    if not msg.get("forcer"):              # même document déjà dans le vault : confirmation demandée dans le menu
        f0 = commun.lire_fiche(cfg, msg["id"])
        deja = doublons.deja_dans_le_vault(doublons.chercher(cfg, ident=f0["id"], url=f0.get("url"), empreinte=f0.get("empreinte"),
                                                             cmid=(f0.get("moodle") or {}).get("cmid")))
        if deja:
            return {"ok": False, "doublon": deja, "refus": doublons.phrase(deja)}
    try:
        etiquettes = msg.get("etiquettes") if isinstance(msg.get("etiquettes"), dict) else None
        fiche = placer.placer(cfg, msg["id"], msg.get("nom", ""), msg.get("cours", ""),
                              ignorer_squelette=bool(msg.get("ignorer_squelette")),
                              etiquettes=etiquettes, sans_resume=bool(msg.get("sans_resume")))
    except placer.Refus as e:
        return {"ok": False, "refus": str(e)}
    # Plus de réconciliation du plan après l'envoi (16.12.2026) : le plan de la matière se construit et avance dans
    # SmartExplorerOBS, étape par étape (docs/superpowers/specs/2026-12-16-plan-de-la-matiere-design.md).
    lien = placer.lien_obsidian(cfg, fiche)
    if msg.get("ouvrir", True):
        try:
            os.startfile(lien)
        except OSError:
            pass
    return {"ok": True, "fiche": resume_fiche(fiche), "lien": lien}


def action_ecarter(cfg, msg):
    fiche = commun.lire_fiche(cfg, msg["id"])
    if fiche.get("etat") == "placee":
        return {"ok": False, "refus": "document déjà placé"}
    fiche["etat"] = "ecartee"
    fiche["ecarte_le"] = commun.maintenant()
    commun.ecrire_fiche(cfg, fiche)
    commun.journal(cfg, "envois", f"{msg['id']}\técartée")
    return {"ok": True}


def action_signaler(cfg, msg):
    fiche = commun.lire_fiche(cfg, msg["id"])
    s = {"le": commun.maintenant(), "page": str(msg.get("page") or "")[:40],
         "type": str(msg.get("type_defaut") or "autre")[:40], "texte": str(msg.get("texte") or "")[:2000],
         "statut": "a_traiter"}
    if not s["texte"].strip():
        return {"ok": False, "refus": "décrivez le défaut en une phrase"}
    fiche.setdefault("signalements", []).append(s)
    try:
        atelier.garder(cfg, fiche, "signalement")         # document mis de côté pour les essais
    except Exception as e:  # noqa: BLE001 — le signalement est enregistré quoi qu'il arrive
        commun.journal(cfg, "atelier", f"{msg['id']}\terreur\t{e}")
    commun.ecrire_fiche(cfg, fiche)
    commun.journal(cfg, "signalements", f"{msg['id']}\t{fiche.get('nom') or fiche.get('nom_propose')}\t"
                                        f"p.{s['page']}\t{s['type']}\t{s['texte']}")
    return {"ok": True, "nombre": len(fiche["signalements"])}


def action_ouvrir(cfg, msg):
    if msg.get("quoi") == "plan":
        rel, refus = plan_relais.note_a_ouvrir(cfg, msg.get("slug"))     # note Plan, sinon note Moodle
        if refus:
            return {"ok": False, "refus": refus}
        os.startfile(placer.lien_obsidian(cfg, {"chemin_vault": rel}))
        return {"ok": True}
    fiche = commun.lire_fiche(cfg, msg["id"])
    quoi = msg.get("quoi", "note")
    if quoi == "atelier":                                 # rapport du document, gardé dans l'atelier s'il ne l'est pas encore
        d = atelier.garder(cfg, fiche, "rapport ouvert")
        commun.ecrire_fiche(cfg, fiche)
        os.startfile(os.path.join(d, "rapport.md"))
        return {"ok": True, "atelier": d}
    if quoi == "squelette":
        p = placer.trouver_squelette(cfg, fiche)
        if not p:
            return {"ok": False, "refus": "squelette introuvable dans le vault"}
        cible = placer.lien_obsidian(cfg, {"chemin_vault": os.path.relpath(p, os.path.realpath(cfg["vault"]))})
    elif quoi == "note" and fiche.get("chemin_vault"):
        cible = placer.lien_obsidian(cfg, fiche)
    elif quoi == "note":
        liv = commun.dossier(cfg, fiche["id"], "livraison")
        notes = [f for f in os.listdir(liv) if f.endswith(".md")] if os.path.isdir(liv) else []
        if not notes:
            return {"ok": False, "refus": "pas encore de note"}
        cible = os.path.join(liv, notes[0])
    elif quoi == "source":
        cible = commun.dossier(cfg, fiche["id"], "source", fiche["nom_fichier"])
    else:
        cible = commun.dossier(cfg, fiche["id"])
    os.startfile(cible)
    return {"ok": True}


def action_concepts_decider(cfg, msg):
    a, b, reunir = msg.get("a"), msg.get("b"), msg.get("reunir")
    if not (isinstance(a, str) and isinstance(b, str) and isinstance(reunir, bool)):
        return {"ok": False, "refus": "décision invalide"}
    try:
        return concepts.decider(cfg, a, b, reunir)
    except placer.Refus as e:
        return {"ok": False, "refus": str(e)}



# ── Banc de cours (spec 2026-12-17-environnement-test-cours) ──────────────────

def _copie_sure(cfg, copie):
    """La copie doit être sous le dossier des copies (banc_cours) : jamais ailleurs sur le disque."""
    racine = os.path.realpath(cfg["banc_cours"])
    c = os.path.realpath(copie or "")
    if not c.startswith(racine + os.sep) or not os.path.isdir(c):
        raise ValueError("copie inconnue : " + str(copie))
    return c


def action_banc_plan(cfg, msg):
    import datetime
    info = banc_cours.elements(msg.get("html") or "", msg.get("url") or "")
    copie = banc_cours.dossier_copie(cfg["banc_cours"], info["cours"]["nom"], datetime.datetime.now().strftime("%Y-%m-%d %Hh%M"))
    banc_cours.ecrire_structure(copie, info, msg.get("html") or "")
    commun.journal(cfg, "banc", f"copie\t{copie}\t{len(info['elements'])} éléments")
    return {"ok": True, "copie": copie, "cours": info["cours"], "elements": info["elements"]}


def action_banc_element(cfg, msg):
    copie = _copie_sure(cfg, msg.get("copie"))
    donnees = base64.b64decode(msg["donnees"]) if msg.get("donnees") else None
    statut = msg.get("statut") or ("telecharge" if donnees else "echec")
    return {"ok": True, "ligne": banc_cours.enregistrer(copie, msg.get("element") or {}, donnees, statut)}


def action_banc_fin(cfg, msg):
    copie = _copie_sure(cfg, msg.get("copie"))
    return {"ok": True, "copie": copie, "resume": banc_cours.resume(copie)}


def config_test():
    """Configuration du mode test : config.test.json à la racine ; le vault doit être un vault de test, l'arrivée distincte."""
    chemin = os.path.join(commun.RACINE, "config.test.json")
    if not os.path.isfile(chemin):
        raise ValueError("config.test.json absent (copier config.test.exemple.json)")
    os.environ["SMARTEXPLORER_CONFIG"] = chemin
    try:
        test = commun.charger_config()
    finally:
        del os.environ["SMARTEXPLORER_CONFIG"]
    if "test" not in os.path.basename(os.path.normpath(test["vault"])).lower():
        raise ValueError("config.test.json doit viser un vault de test (« test » dans son nom) : refusé")
    reel = commun.charger_config()
    if os.path.realpath(test["arrivee"]) == os.path.realpath(reel["arrivee"]):
        raise ValueError("config.test.json doit avoir son propre dossier d'arrivée : refusé")
    return chemin, test


def action_banc_convertir(cfg, msg):
    copie = _copie_sure(cfg, msg.get("copie"))
    docs = banc_cours.a_convertir(copie)
    est = banc_cours.estimer(cfg["arrivee"], len(docs))
    if not msg.get("confirmer"):
        return {"ok": True, **est}
    chemin, test = config_test()
    os.makedirs(test["arrivee"], exist_ok=True)
    lancer_banc(chemin, copie)
    commun.journal(cfg, "banc", f"conversion\t{copie}\t{len(docs)} documents\t~{est['total']} $")
    return {"ok": True, "lance": True, **est}


def lancer_banc(chemin_config, copie):
    """Processus détaché, configuration de test : conversions une à une (3 à la fois au plus)."""
    env = dict(os.environ, SMARTEXPLORER_CONFIG=chemin_config)
    journal_b = open(os.path.join(copie, "conversion.log"), "ab")
    args = [sys.executable, os.path.join(ICI, "banc_cours.py"), "convertir", copie]
    base = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW) if os.name == "nt" else 0
    try:
        for flags in ((base | 0x01000000), base):
            try:
                subprocess.Popen(args, cwd=ICI, env=env, stdin=subprocess.DEVNULL, stdout=journal_b, stderr=journal_b,
                                 creationflags=flags, close_fds=True)
                return
            except OSError:
                continue
    finally:
        journal_b.close()
    raise RuntimeError("impossible de lancer la conversion du banc")

ACTIONS = {"etat": action_etat, "envoyer": action_envoyer, "placer": action_placer, "ecarter": action_ecarter,
           "relancer": action_relancer,
           "placer_squelette": action_placer_squelette,
           "signaler": action_signaler, "ouvrir": action_ouvrir,
           "cartographier": plan_relais.cartographier, "plan_etat": plan_relais.plan_etat, "concepts_decider": action_concepts_decider,
           "rattacher": plan_relais.rattacher, "mettre_a_jour": plan_relais.mettre_a_jour,
           "dossier_fichiers": plan_relais.dossier_fichiers, "changer_nature": tags.action_changer, "ping": lambda c, m: {"ok": True, "pong": True},
           "banc_plan": action_banc_plan, "banc_element": action_banc_element, "banc_fin": action_banc_fin,
           "banc_convertir": action_banc_convertir}


def main():
    msg = lire_message()
    if msg is None:
        return
    try:
        cfg = commun.charger_config()
        os.makedirs(cfg["arrivee"], exist_ok=True)
        fn = ACTIONS.get(msg.get("action"))
        rep = fn(cfg, msg) if fn else {"ok": False, "erreur": "action inconnue"}
    except Exception as e:                       # le menu affiche l'erreur au lieu de rester muet
        try:
            commun.journal(commun.charger_config(), "erreurs_relais", traceback.format_exc().replace("\n", " | "))
        except Exception:
            pass
        rep = {"ok": False, "erreur": f"{type(e).__name__}: {e}"}
    repondre(rep)


if __name__ == "__main__":
    if "--test" in sys.argv:                      # contrôle par l'installateur, hors de Brave
        cfg = commun.charger_config()
        os.makedirs(cfg["arrivee"], exist_ok=True)
        r = action_etat(cfg, {"archive_max": 0})
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps({"ok": r["ok"], "vault_ok": r["vault_ok"], "cours": r["cours"]}, ensure_ascii=False))
    else:
        main()
