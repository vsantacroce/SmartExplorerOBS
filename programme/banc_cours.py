"""banc_cours.py — copie figée d'un cours Moodle pour les bancs d'essai (spec 2026-12-17-environnement-test-cours).

Organisation d'une copie : <banc_cours>/<cours>/<AAAA-MM-JJ HHhMM>/
    structure.json   carte du cours (programme/moodle.py)
    manifeste.json   une ligne par élément : métadonnées Moodle, fichier, taille, empreinte, statut
    brut/<NN section>/  fichiers tels que reçus de Moodle (dossiers Moodle décompressés)
    notes/           notes converties, figées (empreintes dans manifeste.json « notes »)
Une copie ne se réécrit jamais : une nouvelle capture crée une nouvelle copie datée.
"""
import csv
import hashlib
import io
import json
import os
import shutil
import zipfile

import commun
import moodle

TELECHARGEABLES = ("resource", "folder", "page", "book")
COUT_PAR_DEFAUT = 0.30          # $ par document converti, sans historique


def elements(html, url):
    """Éléments du cours dans l'ordre de la page, avec leur section. Lève ValueError si ce n'est pas un cours."""
    a = moodle.analyser(html, url)
    sections = {s["id"]: s for s in a["sections"]}
    liste = []
    for r in a["ressources"].values():
        s = sections.get(r["section"]) or {"ordre": 999, "titre": "", "date_section": None}
        liste.append({
            "section_ordre": s["ordre"], "section": s["titre"], "date_section": s["date_section"],
            "titre": r["nom"], "type": r["type"], "cmid": r["cmid"], "url": r["url"],
            "telechargeable": r["type"] in TELECHARGEABLES,
        })
    liste.sort(key=lambda e: e["section_ordre"])          # tri stable : l'ordre de la page dans chaque section
    for i, e in enumerate(liste, 1):
        e["ordre"] = i
    return {"cours": a["cours"], "sections": a["sections"], "elements": liste}


def dossier_copie(racine, cours_nom, quand):
    """Crée et rend le dossier d'une nouvelle copie ; refuse une copie qui existe déjà."""
    d = os.path.join(racine, commun.nettoyer_nom(cours_nom) or "cours", commun.nettoyer_nom(quand))
    os.makedirs(d)                                          # FileExistsError si la copie existe
    return d


def ecrire_structure(copie, info, html=None):
    with open(os.path.join(copie, "structure.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    if html is not None:                   # page du cours telle que vue : sert à la carte du cours en mode test
        with open(os.path.join(copie, "page.html"), "w", encoding="utf-8") as f:
            f.write(html)


def _manifeste(copie):
    p = os.path.join(copie, "manifeste.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {"elements": [], "notes": []}


def _ecrire_manifeste(copie, m):
    p = os.path.join(copie, "manifeste.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def _libre(dossier, nom):
    """Nom de fichier libre dans le dossier : « nom », sinon « nom (2) », « nom (3) »…"""
    base, ext = os.path.splitext(nom)
    n, candidat = 2, nom
    while os.path.exists(os.path.join(dossier, candidat)):
        candidat, n = f"{base} ({n}){ext}", n + 1
    return candidat


def _sha(octets):
    return hashlib.sha256(octets).hexdigest()


def enregistrer(copie, element, octets, statut):
    """Range un élément (ou note son absence) et ajoute sa ligne au manifeste. Rend la ligne."""
    ligne = {k: element.get(k) for k in ("ordre", "section_ordre", "section", "date_section", "titre", "type", "cmid", "url", "url_fichier")}
    ligne.update({"statut": statut, "fichier": None, "taille": None, "sha256": None})
    if octets is not None:
        sec = f"{int(element.get('section_ordre') or 0):02d} " + (commun.nettoyer_nom(element.get("section") or "") or "Section")
        dossier = os.path.join(copie, "brut", sec[:120].strip())
        os.makedirs(dossier, exist_ok=True)
        nom = commun.nettoyer_nom(element.get("nom_fichier") or element.get("titre") or "document") or "document"
        if element.get("type") == "folder" and octets[:2] == b"PK":
            cible = os.path.join(dossier, _libre(dossier, os.path.splitext(nom)[0]))
            os.makedirs(cible)
            contenu = []
            with zipfile.ZipFile(io.BytesIO(octets)) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    n = commun.nettoyer_nom(os.path.basename(info.filename))
                    if not n:
                        continue
                    n = _libre(cible, n)
                    with open(os.path.join(cible, n), "wb") as f:
                        f.write(z.read(info))
                    contenu.append(n)
            ligne["contenu"] = sorted(contenu)
            chemin = cible
        else:
            chemin = os.path.join(dossier, _libre(dossier, nom))
            with open(chemin, "wb") as f:
                f.write(octets)
        ligne.update({"fichier": os.path.relpath(chemin, copie).replace(os.sep, "/"),
                      "taille": len(octets), "sha256": _sha(octets)})
    m = _manifeste(copie)
    m["elements"].append(ligne)
    _ecrire_manifeste(copie, m)
    return ligne


def resume(copie):
    s = {"telecharges": 0, "non_telechargeables": 0, "echecs": 0}
    for e in _manifeste(copie)["elements"]:
        s[{"telecharge": "telecharges", "non_telechargeable": "non_telechargeables"}.get(e["statut"], "echecs")] += 1
    return s


def figer(copie, notes_vault):
    """Copie les notes converties dans <copie>/notes avec leur empreinte. Refuse de re-figer."""
    cible = os.path.join(copie, "notes")
    if os.path.exists(cible):
        raise FileExistsError(cible)
    shutil.copytree(notes_vault, cible)
    notes = []
    for racine, _, fichiers in os.walk(cible):
        for n in sorted(fichiers):
            p = os.path.join(racine, n)
            with open(p, "rb") as f:
                notes.append({"fichier": os.path.relpath(p, copie).replace(os.sep, "/"), "sha256": _sha(f.read())})
    m = _manifeste(copie)
    m["notes"] = notes
    _ecrire_manifeste(copie, m)
    return {"notes": notes}


def estimer(arrivee, n):
    """Coût estimé de n conversions : moyenne des conversions passées (suivi.csv), sinon COUT_PAR_DEFAUT.
    Le suivi mélange deux formats (13 colonnes, puis 15 avec « pages » et « scan ») sous un seul en-tête :
    chaque ligne est lue selon son propre nombre de colonnes."""
    couts = []
    p = os.path.join(arrivee, "suivi.csv")
    if os.path.isfile(p):
        with open(p, encoding="utf-8-sig", newline="") as f:
            lignes = list(csv.reader(f, delimiter=";"))
        if lignes:
            entete, nouveau = lignes[0], ["id", "date", "type", "pages", "scan", "source", "etat", "duree_s", "cout_usd"]
            for l in lignes[1:]:
                noms = entete if len(l) == len(entete) else (nouveau if len(l) >= len(nouveau) else entete)
                try:
                    couts.append(float(l[noms.index("cout_usd")]))
                except (ValueError, IndexError):
                    pass
    moyen = round(sum(couts) / len(couts), 2) if couts else COUT_PAR_DEFAUT
    return {"n": n, "cout_moyen": moyen, "total": round(moyen * n, 2)}


# ── Conversion de test ─────────────────────────────────────────────

CONVERTIBLES = {".pdf": "pdf", ".pptx": "pptx"}
ETATS_EN_COURS = ("recu", "en_conversion")


def a_convertir(copie):
    """Fichiers de la copie brute que le convertisseur sait traiter, avec leurs métadonnées Moodle.
    Si la copie contient selection.json ({"cmid": [...]}), seuls ces éléments sont gardés."""
    sortie, choix = [], None
    p = os.path.join(copie, "selection.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            choix = {str(c) for c in json.load(f).get("cmid", [])}
    for e in _manifeste(copie)["elements"]:
        if e["statut"] != "telecharge" or not e["fichier"]:
            continue
        if choix is not None and str(e["cmid"]) not in choix:
            continue
        chemins = ([f"{e['fichier']}/{n}" for n in e.get("contenu", [])] if e.get("contenu") is not None else [e["fichier"]])
        for rel in chemins:
            typ = CONVERTIBLES.get(os.path.splitext(rel)[1].lower())
            if typ:
                sortie.append({"chemin": os.path.join(copie, rel), "type": typ, "element": e})
    return sortie


def message_envoi(doc, cours_id):
    """Message « envoyer » du relais pour un fichier de la copie (mêmes champs que l'extension)."""
    import base64
    with open(doc["chemin"], "rb") as f:
        donnees = base64.b64encode(f.read()).decode("ascii")
    e = doc["element"]
    return {"action": "envoyer", "type": doc["type"], "nom_fichier": os.path.basename(doc["chemin"]), "donnees": donnees,
            "titre": e["titre"], "url": e["url"], "indices": {"cours_moodle": None, "banc": True},
            "moodle": {"cmid": str(e["cmid"]), "cours_id": str(cours_id)}}


def preparer_carte(copie, cfg, cartographier):
    """Carte du cours dans la configuration de test, avant la conversion : crée le dossier du cours dans le vault de
    test (nom du cours Moodle) puis relie le cours Moodle à ce dossier. Rend la réponse de cartographier."""
    with open(os.path.join(copie, "structure.json"), encoding="utf-8") as f:
        cours = json.load(f)["cours"]
    with open(os.path.join(copie, "page.html"), encoding="utf-8") as f:
        html = f.read()
    nom = commun.nettoyer_nom(cours["nom"])
    os.makedirs(os.path.join(cfg["vault"], nom), exist_ok=True)
    return cartographier(cfg, {"html": html, "url": cours["url"], "cours_vault": nom})


INACTIF_MAX = 15 * 60      # une conversion qui n'écrit plus rien depuis 15 min est tenue pour bloquée (coupure réseau)


def derniere_activite(dossier):
    """Date (epoch) du dernier fichier écrit dans le dossier d'une conversion."""
    t = os.path.getmtime(dossier)
    for racine, _, fichiers in os.walk(dossier):
        for n in fichiers:
            try:
                t = max(t, os.path.getmtime(os.path.join(racine, n)))
            except OSError:
                pass
    return t


def reprendre(fiches, vivant, inactif, tuer, marquer, relancer):
    """Reprise après une coupure. fiches : [{id, etat, pid}] ; vivant(fiche) ; inactif(fiche) -> secondes sans écriture ;
    tuer(pid) ; marquer(id) -> passe « interrompue » ; relancer(id) -> réponse du relais. Rend les id relancés."""
    relances = []
    for f in fiches:
        etat = f.get("etat")
        if etat in ETATS_EN_COURS:
            if vivant(f):
                if inactif(f) < INACTIF_MAX:
                    continue                      # tourne normalement
                tuer(f["pid"])
            marquer(f["id"])
            etat = "interrompue"
        if etat in ("interrompue", "erreur"):
            if relancer(f["id"]).get("ok"):
                relances.append(f["id"])
    return relances


def convertir_copie(copie, envoyer, etat_de, parallele=3, attendre=None, pause=20, en_cours=()):
    """Envoie les fichiers un par un au convertisseur, au plus `parallele` conversions à la fois.
    envoyer(msg) -> réponse du relais ; etat_de(id) -> état de la fiche. Rend le bilan."""
    import time
    attendre = attendre or time.sleep
    with open(os.path.join(copie, "structure.json"), encoding="utf-8") as f:
        cours_id = json.load(f)["cours"]["id"]
    en_cours, bilan = list(en_cours), {"lances": [], "doublons": [], "refus": [], "relances": list(en_cours)}
    for doc in a_convertir(copie):
        while len(en_cours) >= parallele:
            en_cours = [i for i in en_cours if etat_de(i) in ETATS_EN_COURS]
            if len(en_cours) >= parallele:
                attendre(pause)
        rep = envoyer(message_envoi(doc, cours_id))
        if rep.get("ok"):
            en_cours.append(rep["id"]); bilan["lances"].append(rep["id"])
        elif rep.get("doublon"):
            bilan["doublons"].append(os.path.basename(doc["chemin"]))
        else:
            bilan["refus"].append(f"{os.path.basename(doc['chemin'])} : {rep.get('erreur') or rep.get('refus')}")
    return bilan


if __name__ == "__main__":                 # python banc_cours.py convertir <copie>  (lancé par le relais, config de test)
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "convertir":
        import relais, plan_relais
        cfg = commun.charger_config()
        import subprocess, time
        carte_rep = preparer_carte(sys.argv[2], cfg, plan_relais.cartographier)
        if not carte_rep.get("ok"):
            raise SystemExit("carte du cours impossible : " + json.dumps(carte_rep, ensure_ascii=False))
        relances = reprendre(
            commun.toutes_les_fiches(cfg),
            lambda f: bool(f.get("pid")) and commun.processus_vivant(f["pid"], f.get("pid_cree")),
            lambda f: time.time() - derniere_activite(commun.dossier(cfg, f["id"])),
            lambda pid: (subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True), time.sleep(3)),
            lambda i: relais.marquer_interrompue(cfg, i, "bloquée ou arrêtée (reprise du banc)"),
            lambda i: relais.action_relancer(cfg, {"id": i}))
        b = convertir_copie(sys.argv[2], lambda m: relais.action_envoyer(cfg, m),
                            lambda i: (commun.lire_fiche(cfg, i) or {}).get("etat"), en_cours=relances)
        with open(os.path.join(sys.argv[2], "conversion.json"), "w", encoding="utf-8") as f:
            json.dump(b, f, ensure_ascii=False, indent=1)
