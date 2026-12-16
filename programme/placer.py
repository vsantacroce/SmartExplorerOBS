"""placer.py — le SEUL code qui écrit dans le vault. Aucune IA.

Appelé par le relais quand l'utilisateur clique « Envoyer » dans le menu de l'extension.
Règles fixes :
  1. Toutes les retouches (nom, propriétés, images en conflit) se font dans le dossier
     d'arrivée, hors du vault.
  2. Destination unique : <vault>/<dossier_depot> (SmartExplorer), à plat.
  3. Ajout seulement : rien n'est remplacé, modifié ni supprimé dans le vault.
     Si un nom existe déjà, Placer s'arrête et le dit.
     Deux exceptions, bornées :
       a. Notes générées du Plan (placer_genere) : « Moodle — <cours>.md » et « Plan — <cours>.md »
          dans <vault>/<dossier_depot>/Plan/<cours>/, remplaçables seulement si le fichier existant porte
          la même propriété `type:` dans son en-tête YAML (carte-moodle ou plan-cours).
       b. Notes du Conceptual Vault (concepts.ecrire_notes, au clic Envoyer et au clic « Réunir ») :
          seulement sous <vault>/<dossier_depot>/Conceptual Vault/Notions et …/Formules, remplaçables
          seulement si l'en-tête porte `type: notion-smartexplorer` ou `type: formule-smartexplorer`.
  4. Chaque placement est journalisé.
"""
import datetime
import os
import re
import shutil
import time
import unicodedata
import urllib.parse

import commun
import resumer
import squelette
import tags

IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp")
LIEN = re.compile(r"!\[\[([^\]|#]+)([^\]]*)\]\]")


class Refus(Exception):
    """Placement refusé : rien n'a été copié."""


def _dans(chemin, parent):
    chemin, parent = os.path.realpath(chemin), os.path.realpath(parent)
    return os.path.commonpath([chemin, parent]) == parent


def trouver_note(livraison):
    notes = [f for f in os.listdir(livraison) if f.lower().endswith(".md")]
    if len(notes) != 1:
        raise Refus(f"la livraison doit contenir une seule note .md (trouvé : {len(notes)})")
    dossiers = [d for d in os.listdir(livraison) if os.path.isdir(os.path.join(livraison, d))]
    return notes[0], dossiers


def lire_proprietes(texte):
    """Sépare l'en-tête YAML (lignes) du corps. Sans en-tête : liste vide."""
    if texte.startswith("---"):
        fin = texte.find("\n---", 3)
        if fin != -1:
            entete = texte[3:fin].strip("\n").split("\n")
            corps = texte[fin + 4:].lstrip("\n")
            return entete, corps
    return [], texte


def poser_propriete(entete, cle, valeur):
    v = '"' + valeur.replace('"', "'") + '"'
    for i, ligne in enumerate(entete):
        if re.match(rf"{re.escape(cle)}\s*:", ligne):
            entete[i] = f"{cle}: {v}"
            return
    entete.append(f"{cle}: {v}")


def poser_liste(entete, cle, valeurs):
    """Propriété liste YAML (`cle:` puis `  - "valeur"`), à la place d'une éventuelle propriété existante
    (y compris ses lignes `  - …`). Valeurs aplaties sur une ligne, guillemets doubles remplacés par `'`,
    barres obliques inverses doublées (chaîne YAML entre guillemets), suites de `[` / `]` réduites à un seul
    (pas de lien, même `[[[x]]]`), caractères de contrôle retirés ; valeurs vides écartées. Liste vide : la propriété est retirée."""
    propres = [re.sub(r"\]{2,}", "]", re.sub(r"\[{2,}", "[", "".join(
        c for c in " ".join(str(v or "").split()) if unicodedata.category(c) != "Cc")))
               .replace('"', "'").replace("\\", "\\\\").strip() for v in valeurs]
    lignes = [f"{cle}:"] + [f'  - "{v}"' for v in propres if v]
    for i, ligne in enumerate(entete):
        if re.match(rf"{re.escape(cle)}\s*:", ligne):
            j = i + 1
            while j < len(entete) and (entete[j][:1] in (" ", "\t") or entete[j].startswith("-")):
                j += 1
            entete[i:j] = lignes if len(lignes) > 1 else []
            return
    if len(lignes) > 1:
        entete.extend(lignes)


# ───────────── Résumé (chantier 2B) : partie Résumé, ligne Repères, propriétés ─────────────

REPERES = "> **Repères :**"


def _debut_resume(lignes):
    """Indice de la marque de la partie Résumé, sinon None."""
    return next((i for i, l in enumerate(lignes) if l.strip() == resumer.MARQUE_RESUME), None)


def parties_par_script(texte, etat, raison=""):
    """Trois parties écrites par script (ancres, Formules et Notions des encadrés, Résumé « non attendu » ou
    « indisponible : raison »), à la place des parties éventuellement présentes. Texte en fins de ligne LF."""
    texte = resumer.poser_ancres(texte, resumer.encadres(texte))
    enc = resumer.encadres(texte)
    return resumer.ecrire_parties(texte, resumer.partie_formules(enc), resumer.partie_notions(enc),
                                  resumer.partie_resume(None, etat, raison))


def resume_non_attendu(texte):
    """« Envoyer sans résumé » : la partie Résumé est remplacée par « Résumé non attendu ». Sans parties du bas,
    les trois parties sont écrites (Formules et Notions par script, ancres comprises). Texte en fins de ligne LF."""
    lignes = texte.split("\n")
    i = _debut_resume(lignes)
    if i is None:
        return parties_par_script(texte, "non_attendu")
    partie = resumer.partie_resume({}, "non_attendu")
    return "\n".join(lignes[:i] + partie.split("\n") + [""])


def etiquettes_du_resume(contenu, etiquettes):
    """Valeurs retenues pour nature, séance, date de séance et sujets : celles du menu (`etiquettes`) d'abord,
    sinon celles du résumé. Une valeur invalide est ignorée ; sujets None = rien à poser."""
    contenu = contenu if isinstance(contenu, dict) else {}
    etiquettes = etiquettes if isinstance(etiquettes, dict) else {}
    reperes = contenu.get("reperes") if isinstance(contenu.get("reperes"), dict) else {}

    def premier(forme, *valeurs):
        """Première valeur valide, mise en forme (forme(v) → valeur ou None)."""
        for v in valeurs:
            v = str(v).strip() if isinstance(v, (str, int)) and not isinstance(v, bool) else ""
            v = forme(v) if v else None
            if v:
                return v
        return None

    def date_reelle(v):
        try:
            if re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", v):
                datetime.datetime.strptime(v, "%d.%m.%Y")
                return v
        except ValueError:
            pass
        return None

    nature = premier(tags.tag, etiquettes.get("nature"), contenu.get("nature"))   # tag canonique (tags.TAGS)
    seance = premier(lambda v: v if re.fullmatch(r"[0-9]{1,4}", v) else None,
                     etiquettes.get("seance"), reperes.get("seance"))
    date = premier(date_reelle, etiquettes.get("date_seance"), reperes.get("date"))
    if isinstance(etiquettes.get("sujets"), list):
        sujets = [s for s in etiquettes["sujets"] if isinstance(s, str)]
    elif isinstance(contenu.get("sujets"), list):
        sujets = [s.get("titre") for s in contenu["sujets"] if isinstance(s, dict) and isinstance(s.get("titre"), str)]
    else:
        sujets = None
    return nature, seance, date, sujets


def completer_reperes(corps, cours, nature, seance, date):
    """Ligne « Repères » de la partie Résumé (seulement là) : cours · séance n · date · nature, éléments absents omis."""
    lignes = corps.split("\n")
    i = _debut_resume(lignes)
    if i is None:
        return corps
    morceaux = [cours, f"séance {seance}" if seance else "", date or "", nature or ""]
    texte = " · ".join(" ".join(m.split()) for m in morceaux if m and m.strip())
    for j in range(i + 1, len(lignes)):
        if lignes[j].startswith(REPERES):
            lignes[j] = f"{REPERES} {texte}"
            break
    return "\n".join(lignes)


# ───────────── Conceptual Vault (chantier 2C) ─────────────

FICHE_DE = {"notions": "→ fiche de la notion", "formules": "→ fiche de la formule"}


def _liens_concepts(cfg, texte):
    """Sous chaque encadré des parties Formules (nommées seulement) et Notions, une ligne de lien vers la note du
    concept (`> [[<dépôt>/Conceptual Vault/<Notions|Formules>/<fichier>|→ fiche de la …]]`), après la ligne
    « → dans la leçon » éventuelle. Nom de fichier : celui que l'index lui donnera (même calcul qu'à
    l'enregistrement). Un encadré qui a déjà son lien n'en reçoit pas un second. Texte en fins de ligne LF.
    Toute erreur (index mal formé…) : texte inchangé, sans lien, et journal erreurs_concepts — jamais de refus."""
    try:
        return _poser_liens_concepts(cfg, texte)
    except Exception as e:  # noqa: BLE001 — pas de lien plutôt qu'un placement refusé
        try:
            commun.journal(cfg, "erreurs_concepts", "liens non posés\t"
                           + (" ".join(str(e).split()) or e.__class__.__name__))
        except OSError:
            pass
        return texte


def _poser_liens_concepts(cfg, texte):
    import copy
    import concepts                                   # R2 : import local (concepts importe placer)
    index = concepts.lire_index(cfg)
    elements = concepts.elements_du_bas(texte)
    simule = copy.deepcopy(index)                     # attribution des noms comme enregistrer_lecon, dans l'ordre
    concepts.enregistrer_lecon(simule, {}, elements, None, None, {})
    depot = str(cfg["dossier_depot"]).replace("\\", "/")
    marques = {resumer.MARQUE_FORMULES: "formules", resumer.MARQUE_NOTIONS: "notions", resumer.MARQUE_RESUME: None}
    lignes, out, genre, i = texte.split("\n"), [], None, 0
    while i < len(lignes):
        l = lignes[i]
        if l.strip() in marques:
            genre = marques[l.strip()]
        m = concepts._ENCADRE.match(l) if genre else None
        if not m:
            out.append(l)
            i += 1
            continue
        j = i + 1
        while j < len(lignes) and lignes[j].startswith(">") and not concepts._ENCADRE.match(lignes[j]):
            j += 1
        bloc = lignes[i:j]
        nom, sep, _ = m.group(2).rpartition(" — ")
        nom = " ".join((nom if sep else m.group(2)).split())
        deja = any(FICHE_DE[genre] in b for b in bloc[1:])
        if nom and not deja and not (genre == "formules" and nom.casefold() == "formule"):
            fichier = concepts.fichier_pour(simule, genre, nom)
            bloc.append(f"> [[{depot}/{concepts.DOSSIER}/{concepts.DOSSIERS[genre]}/{fichier}|{FICHE_DE[genre]}]]")
        out += bloc
        i = j
    return "\n".join(out)


def _alimenter_concepts(cfg, ident, fiche, placee, octets, cours, etiquettes):
    """Après le placement : index et notes du Conceptual Vault. Un échec ne touche jamais la leçon placée :
    remarque « Conceptual Vault non mis à jour : … » et journal erreurs_concepts. Retourne la fiche à jour."""
    pret = fiche.get("contenu_etat") == "pret"
    try:
        import concepts                               # R2 : import local
        _, seance, date, _ = etiquettes_du_resume(fiche.get("contenu") if pret else None, etiquettes)
        # Résumé tel que preparer l'a vu (il a pu arriver pendant le placement, sans entrer dans la leçon).
        vue = dict(placee, contenu_etat=fiche.get("contenu_etat"), contenu=fiche.get("contenu"))
        remarques = concepts.alimenter(cfg, vue, octets, {"cours": cours, "seance": seance, "date_seance": date})
    except Exception as e:  # noqa: BLE001 — la leçon reste placée
        raison = " ".join(str(e).split()) or e.__class__.__name__
        remarques = ["Conceptual Vault non mis à jour : " + raison]
        try:
            commun.journal(cfg, "erreurs_concepts", f"{ident}\t{raison}")
        except OSError:
            pass
    if not remarques:
        return placee
    try:
        actuelle = commun.lire_fiche(cfg, ident)
        actuelle["remarques_placement"] = list(actuelle.get("remarques_placement") or []) + remarques
        commun.ecrire_fiche(cfg, actuelle)
        return actuelle
    except (OSError, ValueError):
        placee["remarques_placement"] = list(placee.get("remarques_placement") or []) + remarques
        return placee


def images_du_vault(vault):
    noms = set()
    for base, dirs, fichiers in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in fichiers:
            if f.lower().endswith(IMAGES):
                noms.add(f.casefold())
    return noms


def en_octets(texte):
    """Texte en fins de ligne LF → octets UTF-8 en fins de ligne du système (comme une écriture en mode texte)."""
    return texte.replace("\n", os.linesep).encode("utf-8")


def preparer(cfg, fiche, nom, cours, etiquettes=None, sans_resume=False):
    """Retouches dans le dossier d'arrivée. Retourne (note, dossier_images, remarques, octets) : `octets` est
    la note préparée, telle qu'elle sera copiée dans le vault (jamais relue sur disque : le résumé peut y écrire).
    etiquettes : {"nature", "seance", "sujets": [..]} du menu, prioritaires sur le résumé.
    sans_resume : « Envoyer sans résumé » — si le résumé n'est pas prêt, partie Résumé « Résumé non attendu »."""
    livraison = commun.dossier(cfg, fiche["id"], "livraison")
    note, dossiers = trouver_note(livraison)
    remarques = []
    ancien = note[:-3]

    # 1. Nom
    if nom != ancien:
        os.replace(os.path.join(livraison, note), os.path.join(livraison, nom + ".md"))
        note = nom + ".md"
    att = None
    if dossiers:
        att = next((d for d in dossiers if d == f"Attachments - {ancien}"), dossiers[0])
        voulu = f"Attachments - {nom}"
        if att != voulu:
            os.replace(os.path.join(livraison, att), os.path.join(livraison, voulu))
            att = voulu
        if len(dossiers) > 1:
            remarques.append("plusieurs dossiers dans la livraison : seul « " + att + " » est placé")

    chemin_note = os.path.join(livraison, note)
    with open(chemin_note, encoding="utf-8") as f:
        texte = f.read()

    # 2. Images déjà présentes ailleurs dans le vault : renommées ici, liens mis à jour
    if att:
        existantes = images_du_vault(cfg["vault"])
        dossier_att = os.path.join(livraison, att)
        for img in sorted(os.listdir(dossier_att)):
            if img.casefold() not in existantes:
                continue
            base, ext = os.path.splitext(img)
            n = 2
            while f"{base}-{n}{ext}".casefold() in existantes or os.path.exists(os.path.join(dossier_att, f"{base}-{n}{ext}")):
                n += 1
            neuf = f"{base}-{n}{ext}"
            os.replace(os.path.join(dossier_att, img), os.path.join(dossier_att, neuf))
            texte = re.sub(r"(!\[\[)" + re.escape(img) + r"(?=[\]|#])", lambda m: m.group(1) + neuf, texte)
            remarques.append(f"image renommée (nom déjà pris dans le vault) : {img} → {neuf}")

    # 3. Partie Résumé (« Envoyer sans résumé »), propriétés, ligne Repères.
    #    Le texte est lu en fins de ligne universelles : chaque ligne écrite ici prend la fin de ligne de la note
    #    réécrite ci-dessous, comme toutes les autres.
    #    Résumé interrompu ou planté avant d'écrire (pas de partie Résumé) : les trois parties sont écrites ici,
    #    « Résumé indisponible » (ou « non attendu » avec Envoyer sans résumé) — Formules et Notions toujours présentes.
    pret = fiche.get("contenu_etat") == "pret"
    if fiche.get("contenu_etat") and _debut_resume(texte.split("\n")) is None:   # sans contenu_etat : d'avant 2B
        texte = parties_par_script(texte, "non_attendu" if sans_resume else "erreur",
                                   str(fiche.get("contenu_erreur") or "") or "résumé interrompu")
    elif sans_resume and not pret and fiche.get("contenu_etat"):
        texte = resume_non_attendu(texte)
    if fiche.get("contenu_etat"):                                     # liens vers le Conceptual Vault (2C)
        texte = _liens_concepts(cfg, texte)
    entete, corps = lire_proprietes(texte)
    poser_propriete(entete, "cours", cours)
    poser_propriete(entete, "conversion", fiche["id"])
    if any(re.match(r"titre\s*:", l) for l in entete) and nom != ancien:
        poser_propriete(entete, "titre", nom)
    if fiche.get("url"):
        if not any(re.match(r"url\s*:", l) for l in entete):
            poser_propriete(entete, "url", fiche["url"])
    m = fiche.get("moodle")
    cmid = str(m.get("cmid") or "") if isinstance(m, dict) else ""
    if re.fullmatch(r"[0-9]{1,12}", cmid):                       # ressource Moodle d'origine (spec 6.5)
        poser_propriete(entete, "moodle", cmid)
    if fiche.get("contenu_etat"):                                     # note d'avant 2B : placée comme avant
        nature, seance, date, sujets = etiquettes_du_resume(fiche.get("contenu") if pret else None, etiquettes)
        for cle, valeur in (("nature", nature), ("seance", seance), ("date_seance", date)):
            if valeur:
                poser_propriete(entete, cle, valeur)
        if sujets is not None:
            poser_liste(entete, "sujets", sujets)
        corps = completer_reperes(corps, cours, nature, seance, date)
    texte ="---\n" + "\n".join(entete) + "\n---\n\n" + corps
    octets = en_octets(texte)
    with open(chemin_note, "wb") as f:
        f.write(octets)

    # 4. Liens d'images : chacun doit pointer vers un fichier livré
    livres = set()
    if att:
        livres = {f.casefold() for f in os.listdir(os.path.join(livraison, att))}
    manquants = [m.group(1).strip() for m in LIEN.finditer(texte)
                 if m.group(1).strip().lower().endswith(IMAGES) and m.group(1).strip().casefold() not in livres]
    if manquants:
        raise Refus("liens d'images sans fichier : " + ", ".join(sorted(set(manquants))[:5]))
    return note, att, remarques, octets


def _verifier_nom_cours(cfg, nom, cours):
    nom = commun.nettoyer_nom(nom)
    if not nom:
        raise Refus("le nom est vide")
    if cours not in commun.liste_cours(cfg):
        raise Refus("cours inconnu dans le vault : " + str(cours))
    vault = os.path.realpath(cfg["vault"])
    depot = os.path.join(vault, cfg["dossier_depot"])
    return nom, vault, depot


def placer_squelette(cfg, ident, nom, cours, reperes=None):
    """Place la note « titres seulement » dans SmartExplorer, pour prendre des notes. Ajout seulement."""
    fiche = commun.lire_fiche(cfg, ident)
    sq = fiche.get("squelette") or {}
    if sq.get("etat") != "pret":
        raise Refus("pas de squelette à placer pour ce document")
    nom, vault, depot = _verifier_nom_cours(cfg, nom, cours)
    dest = os.path.join(depot, nom + ".md")
    if not _dans(dest, depot):
        raise Refus("destination hors du dossier " + cfg["dossier_depot"])
    if os.path.exists(dest):
        raise Refus(f"une note « {nom} » existe déjà dans {cfg['dossier_depot']} : choisissez un autre nom")
    with open(commun.dossier(cfg, ident, "squelette.md"), encoding="utf-8") as f:
        texte = f.read()
    entete, corps = lire_proprietes(texte)
    poser_propriete(entete, "titre", nom)
    poser_propriete(entete, "cours", cours)
    for cle, valeur in ((reperes or {}).items()):                      # date et numéro de séance proposés à la réception
        if cle in ("date_seance", "seance") and isinstance(valeur, str) and valeur.strip():
            poser_propriete(entete, cle, valeur.strip())
    corps = re.sub(r"^# .*$", lambda m: "# " + nom, corps, count=1, flags=re.M)
    os.makedirs(depot, exist_ok=True)
    with open(dest, "x", encoding="utf-8") as f:                       # « x » : jamais d'écrasement
        f.write("---\n" + "\n".join(entete) + "\n---\n\n" + corps)
    sq.update(etat="place", nom=nom, cours=cours, chemin_vault=os.path.relpath(dest, vault), place_le=commun.maintenant())
    fiche["squelette"] = sq
    commun.ecrire_fiche(cfg, fiche)
    commun.journal(cfg, "places", f"{ident}\tsquelette\t{nom}\t{cours}\t{dest}")
    return fiche


def trouver_squelette(cfg, fiche):
    """Chemin du squelette dans le vault : là où il a été placé, sinon recherché par sa propriété conversion."""
    vault = os.path.realpath(cfg["vault"])
    sq = fiche.get("squelette") or {}
    if sq.get("chemin_vault"):
        p = os.path.join(vault, sq["chemin_vault"])
        if os.path.isfile(p):
            return p
    marque = f'conversion: "{fiche["id"]}"'
    archive = os.path.join(vault, cfg["dossier_depot"], "Archiver")
    for base, dirs, fichiers in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".") and os.path.join(base, d) != archive]
        for f in fichiers:
            if f.endswith(".md"):
                p = os.path.join(base, f)
                try:
                    with open(p, encoding="utf-8") as h:
                        debut = h.read(2000)
                except OSError:
                    continue
                if marque in debut and "squelette: true" in debut:
                    return p
    return None


def placer(cfg, ident, nom, cours, ignorer_squelette=False, etiquettes=None, sans_resume=False):
    fiche = commun.lire_fiche(cfg, ident)
    if fiche.get("etat") != "prete":
        raise Refus("cette note n'est pas prête (état : " + str(fiche.get("etat")) + ")")
    nom, vault, depot = _verifier_nom_cours(cfg, nom, cours)

    # Squelette déjà placé : vos notes sont reprises, puis le squelette est rangé dans SmartExplorer/Archiver
    sq = fiche.get("squelette") or {}
    chemin_sq = None
    if sq.get("etat") == "place" and not ignorer_squelette:
        chemin_sq = trouver_squelette(cfg, fiche)
        if not chemin_sq:
            raise Refus("squelette introuvable dans le vault (déplacé ou supprimé ?) : placez la note sans fusion")
        if time.time() - os.path.getmtime(chemin_sq) < 20:
            raise Refus("le squelette vient d'être modifié : terminez votre phrase, attendez 20 secondes, puis recliquez")

    dest_note = os.path.join(depot, nom + ".md")
    dest_att = os.path.join(depot, f"Attachments - {nom}")
    for p in (dest_note, dest_att):
        if not _dans(p, depot):
            raise Refus("destination hors du dossier " + cfg["dossier_depot"])
    meme_place = chemin_sq and os.path.normcase(os.path.realpath(chemin_sq)) == os.path.normcase(os.path.realpath(dest_note))
    if os.path.exists(dest_note) and not meme_place:
        raise Refus(f"une note « {nom} » existe déjà dans {cfg['dossier_depot']} : choisissez un autre nom")
    if os.path.exists(dest_att):
        raise Refus(f"un dossier « Attachments - {nom} » existe déjà dans {cfg['dossier_depot']} : choisissez un autre nom")
    if fiche.get("contenu_etat") == "en_cours" and not sans_resume:
        raise Refus("Le résumé est en cours : attendez-le ou cliquez Envoyer sans résumé.")

    # Placement en cours : le résumé qui arrive maintenant ne touche plus la note (ni livraison, ni ZIP).
    _marquer_placement(cfg, ident, True)
    try:
        placee, octets = _placer_suite(cfg, ident, fiche, nom, cours, vault, depot, dest_note, dest_att, chemin_sq,
                                       sq, etiquettes, sans_resume)
    except BaseException:
        try:
            _marquer_placement(cfg, ident, False)
        except Exception:  # noqa: BLE001 — l'erreur d'origine compte davantage
            pass
        raise
    # Conceptual Vault : seulement pour une note du chantier 2B ou après (contenu_etat posé) ; la leçon reste placée.
    if fiche.get("contenu_etat"):
        placee = _alimenter_concepts(cfg, ident, fiche, placee, octets, cours, etiquettes)
    return placee


def _marquer_placement(cfg, ident, oui):
    """Pose ou retire `placement_en_cours` sur la fiche relue (sans écraser les champs écrits entre-temps)."""
    actuelle = commun.lire_fiche(cfg, ident)
    if oui:
        actuelle["placement_en_cours"] = True
    elif actuelle.pop("placement_en_cours", None) is None:
        return
    commun.ecrire_fiche(cfg, actuelle)


def _placer_suite(cfg, ident, fiche, nom, cours, vault, depot, dest_note, dest_att, chemin_sq, sq, etiquettes,
                  sans_resume):
    note, att, remarques, octets = preparer(cfg, fiche, nom, cours, etiquettes=etiquettes, sans_resume=sans_resume)
    livraison = commun.dossier(cfg, ident, "livraison")

    # Fusion des notes (dans le dossier d'arrivée, hors vault), puis vérification ligne à ligne
    if chemin_sq:
        with open(chemin_sq, encoding="utf-8") as f:
            texte_sq = f.read()
        shutil.copy2(chemin_sq, commun.dossier(cfg, ident, "squelette_avec_notes.md"))   # copie de sécurité
        notes, generales = squelette.extraire_notes(texte_sq)
        chemin_note = os.path.join(livraison, note)
        final = octets.decode("utf-8").replace("\r\n", "\n")
        # Seul le corps de la leçon est fusionné ; les parties du bas (dès la marque Formules) suivent, inchangées.
        lignes_f = final.split("\n")
        i_bas = next((k for k, l in enumerate(lignes_f) if l.strip() == resumer.MARQUE_FORMULES), None)
        bas = "" if i_bas is None else "\n".join(lignes_f[i_bas:])
        if i_bas is not None:
            final = "\n".join(lignes_f[:i_bas])
        final, annotees, non_rattachees = squelette.fusionner(final, notes, generales)
        if bas:
            final = final.rstrip("\n") + "\n\n" + bas
        manquantes = squelette.verifier(final, notes, generales)
        if manquantes:
            raise Refus("fusion incomplète, rien n'a été placé. Lignes non retrouvées : " + " | ".join(manquantes[:3]))
        octets = en_octets(final)
        with open(chemin_note, "wb") as f:
            f.write(octets)
        remarques.append(f"vos notes reprises : {annotees} diapositive(s)"
                         + (", plus vos notes générales" if generales else "")
                         + (f" ; non rattachées (en fin de note) : {non_rattachees}" if non_rattachees else ""))

    # Rangement du squelette : SmartExplorer/Archiver, sans jamais écraser
    archive_sq = None
    if chemin_sq:
        dossier_archive = os.path.join(depot, "Archiver")
        os.makedirs(dossier_archive, exist_ok=True)
        base = os.path.splitext(os.path.basename(chemin_sq))[0] + " (squelette)"
        archive_sq = os.path.join(dossier_archive, base + ".md")
        n = 2
        while os.path.exists(archive_sq):
            archive_sq = os.path.join(dossier_archive, f"{base} {n}.md")
            n += 1
        os.replace(chemin_sq, archive_sq)
        remarques.append("squelette rangé dans " + os.path.relpath(archive_sq, vault))

    # Copie : images d'abord, note ensuite. Ajout seulement.
    os.makedirs(depot, exist_ok=True)
    copies = []
    try:
        if att:
            # Le dossier d'images est d'abord copié complet hors du vault, puis déplacé d'un seul coup
            # dans le vault. Copier 50 images une à une directement dans le vault fait perdre à Obsidian
            # une partie des avis de création de fichiers (il ne « voit » alors pas toutes les images).
            attente = commun.dossier(cfg, ident, "_a_placer")
            if os.path.exists(attente):
                shutil.rmtree(attente)
            os.makedirs(attente)
            shutil.copytree(os.path.join(livraison, att), os.path.join(attente, att))
            if os.path.exists(dest_att):
                raise Refus(f"un dossier « Attachments - {nom} » existe déjà")
            shutil.move(os.path.join(attente, att), dest_att)       # même disque : un simple renommage
            shutil.rmtree(attente, ignore_errors=True)
            copies.append(dest_att)
            time.sleep(1)                                            # laisser Obsidian lire le dossier avant la note
        # La note préparée (octets en mémoire), jamais relue sur disque. « x » : échoue si le fichier existe.
        with open(dest_note, "xb") as dst:
            dst.write(octets)
        copies.append(dest_note)
    except Exception:
        if archive_sq and not os.path.exists(chemin_sq):              # remettre le squelette en place
            os.replace(archive_sq, chemin_sq)
        raise

    # Relecture
    if os.path.getsize(dest_note) != len(octets):
        raise Refus("la copie de la note est incomplète : vérifiez " + dest_note)

    # Fiche relue juste avant l'écriture : seuls les champs du placement changent (le résumé a pu écrire les siens).
    actuelle = commun.lire_fiche(cfg, ident)
    if chemin_sq:
        sq.update(etat="archive", archive_vault=os.path.relpath(archive_sq, vault))
        actuelle["squelette"] = sq
    actuelle.pop("placement_en_cours", None)
    actuelle.update(etat="placee", nom=nom, cours=cours, place_le=commun.maintenant(),
                    chemin_vault=os.path.relpath(dest_note, vault), remarques_placement=remarques)
    commun.ecrire_fiche(cfg, actuelle)
    commun.journal(cfg, "places", f"{ident}\t{nom}\t{cours}\t" + " | ".join(copies)
                   + (f"\tsquelette archivé : {archive_sq}" if archive_sq else ""))
    return actuelle, octets


TYPES_GENERES = ("carte-moodle", "plan-cours")
DEBUTS_GENERES = {t: "---\ntype: " + t + "\n" for t in TYPES_GENERES}


def _type_genere(texte):
    """Type (carte-moodle / plan-cours) annoncé par le début du texte, sinon None."""
    for t, debut in DEBUTS_GENERES.items():
        if texte.startswith(debut):
            return t
    return None


def dossier_plan(cfg, slug):
    """Dossier des notes générées d'un cours, relatif au vault : <dépôt>/Plan/<cours>."""
    return os.path.join(cfg["dossier_depot"], "Plan", slug)


def placer_genere(cfg, slug, textes):
    """Place (ou remplace) les notes générées d'un cours dans <vault>/<dossier_depot>/Plan/<cours>.

    Seule exception à « ajout seulement » : un fichier « Moodle — <cours>.md » ou « Plan — <cours>.md »
    déjà présent est remplacé s'il porte le même `type:` que le nouveau contenu. Tout est vérifié
    avant la première écriture. Retourne les chemins relatifs au vault."""
    if not textes:
        raise Refus("aucune note à placer")
    if slug not in commun.liste_cours(cfg):
        raise Refus("cours inconnu dans le vault : " + str(slug))
    autorises = {"Moodle — " + slug + ".md", "Plan — " + slug + ".md"}
    vault = os.path.realpath(cfg["vault"])
    depot = os.path.join(vault, cfg["dossier_depot"])
    racine_plan = os.path.join(depot, "Plan")
    dossier = os.path.join(vault, dossier_plan(cfg, slug))
    if not _dans(dossier, racine_plan) or not _dans(dossier, depot):      # Plan\ en jonction vers ailleurs : refusé
        raise Refus("destination hors du dossier " + os.path.join(cfg["dossier_depot"], "Plan"))
    prevus = []
    for nom, texte in textes.items():
        if nom not in autorises:
            raise Refus("nom non autorisé : " + str(nom))
        type_ = _type_genere(texte)
        if not type_:
            raise Refus("« " + nom + " » n'est pas une note générée (type: carte-moodle ou plan-cours attendu)")
        dest = os.path.join(dossier, nom)
        if not _dans(dest, dossier) or not _dans(dest, depot):
            raise Refus("destination hors du dossier " + os.path.join(cfg["dossier_depot"], "Plan"))
        if os.path.exists(dest):
            try:
                with open(dest, "rb") as f:
                    debut = f.read(8192).decode("utf-8", errors="replace")
            except OSError as e:
                raise Refus("« " + nom + " » existe déjà et n'est pas lisible : " + str(e))
            entete, _ = lire_proprietes(debut)                       # en-tête YAML seulement, jamais le corps
            if not any(re.fullmatch(r"type:\s*" + re.escape(type_) + r"\s*", l) for l in entete):
                raise Refus("« " + nom + " » existe déjà dans " + os.path.join(cfg["dossier_depot"], "Plan")
                            + " et n'est pas une note générée du même type : rien n'est remplacé")
        prevus.append((nom, texte, dest))

    attente = commun.dossier_cours(cfg, slug, "_a_placer")
    os.makedirs(attente, exist_ok=True)
    os.makedirs(dossier, exist_ok=True)
    chemins = []
    for nom, texte, dest in prevus:
        prov = os.path.join(attente, nom)
        with open(prov, "w", encoding="utf-8", newline="") as f:
            f.write(texte)
        os.replace(prov, dest)
        chemins.append(os.path.relpath(dest, vault))
    commun.journal(cfg, "places", "plan\t" + slug + "\t" + " | ".join(n for n, _, _ in prevus))
    return chemins


def lien_obsidian(cfg, fiche):
    vault_nom = os.path.basename(os.path.normpath(cfg["vault"]))
    fichier = fiche["chemin_vault"].replace("\\", "/")
    return "obsidian://open?vault=" + urllib.parse.quote(vault_nom) + "&file=" + urllib.parse.quote(fichier)
