"""convertir.py <id> — lance Claude Code (claude -p) sur un document reçu, puis prépare la livraison.

Lancé en arrière-plan par le relais. Ne connaît pas le chemin du vault et ne le transmet jamais
à Claude Code : la conversion travaille uniquement dans <arrivee>/<id>/.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile

import commun
import atelier
import resumer

DUREE_MAX = 3 * 3600
DUREE_MAX_RESUME = 30 * 60

CONSIGNE_DOCUMENT = """Tu exécutes le programme « convertisseur-obsidian » en mode automatique : personne ne lit la conversation, ne pose aucune question.

Lis {skill}\\SKILL.md et suis-le pour convertir le fichier {source}, avec les adaptations suivantes, qui l'emportent sur le SKILL.md :

1. Étape 1 sautée : le programme est déjà installé. $SKILL = {skill} (lecture seule : ne modifie aucun fichier de ce dossier). Ne télécharge rien, ne lis aucun artifact.
2. Windows : la commande Python est `python` (pas `python3`) ; pas d'apt-get ni de sudo. Si un module Python manque : `python -m pip install --user <module>`. Tesseract est dans le PATH. Utilise l'outil shell disponible (Bash ou PowerShell) ; mets les chemins entre guillemets.
3. $F = {source} ; $W = {travail}.
4. Mode document (aucun cours n'est donné). Pas de liste de tâches, pas de message à l'utilisateur, pas d'envoi de fichier, pas de notification.
5. Étape 7 ter : corrige le document en cours, mais NE MODIFIE PAS le programme ($SKILL). Note seulement l'alerte dans le résumé (point 7).
6. Étape 8 : ne copie le ZIP nulle part ; laisse-le dans $W/livraison/.
7. À la fin, écris {travail}\\resume.json, et rien d'autre, au format :
   {{"zip": "<chemin du ZIP livré>", "titre": "<titre de la note>", "pages": <nombre>, "figures": <nombre>, "tableaux": <nombre>,
     "plan": "repris|généré", "controle": "<texte natif identique, ou zones en écart>", "a_verifier": <nombre de valeurs ⚠>,
     "alertes": ["<défaut connu détecté>", ...], "remarques": "<une ou deux phrases>"}}
8. Ne lis et n'écris jamais en dehors de {travail} et de $SKILL (lecture seule)."""

CONSIGNE_WEB = """Tu convertis une page web enregistrée en note Markdown pour Obsidian, en mode automatique : personne ne lit la conversation, ne pose aucune question.

Entrée : {source} (HTML complet de la page, adresse d'origine : {url}). Les images de la page déjà téléchargées sont dans {images} ; dans le HTML, leur attribut src a été remplacé par leur nom de fichier.

Règles (celles du convertisseur Obsidian, adaptées au HTML) :
1. Garde seulement le contenu principal de la page (article, cours, ressource). Retire menus, bandeaux, pieds de page, boutons, cookies, publicités.
2. Le texte est recopié MOT POUR MOT, dans l'ordre : jamais résumé, reformulé ni corrigé (fautes comprises).
3. Titres h1–h6 → # à ######. Listes → listes Markdown. Gras et italique de la source conservés, et seulement ceux-là. Liens → [texte](adresse absolue).
4. Tableaux HTML → tableaux Markdown, valeurs exactes.
5. Images utiles du contenu (pas les logos ni les icônes) : copie-les dans {travail}\\livraison\\Attachments - <titre>\\ et insère-les à leur place avec ![[nom_du_fichier]]. Ne renomme pas les fichiers.
6. Formules → LaTeX ($...$ ou $$...$$) si elles sont écrites en texte dans la page.
7. En-tête YAML de la note :
   ---
   type: document
   titre: "<titre>"
   date: "{date}"
   status: "à traiter"
   source: "{url}"
   ---
8. Écris la note dans {travail}\\livraison\\<titre>.md. <titre> = le titre principal de la page, sans caractères interdits dans un nom de fichier (\\ / : * ? " < > | # ^ [ ]).
9. À la fin, écris {travail}\\resume.json : {{"titre": "<titre>", "images": <nombre>, "tableaux": <nombre>, "remarques": "<une ou deux phrases : ce qui a été retiré, doutes>"}}
10. Ne lis et n'écris jamais en dehors de {travail} et de {dossier_source}."""


def cle_api_utilisateur():
    """Clé API lue dans les variables d'environnement de l'utilisateur Windows (registre),
    pour la trouver même si Brave a été lancé avant sa saisie. Jamais écrite dans un fichier."""
    cle = os.environ.get("ANTHROPIC_API_KEY")
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                cle = winreg.QueryValueEx(k, "ANTHROPIC_API_KEY")[0] or cle
        except OSError:
            pass
    return cle


def env_conversion(cfg):
    env = dict(os.environ)
    if cfg.get("facturation") == "api":          # facturé au token sur le compte API
        cle = cle_api_utilisateur()
        if not cle:
            raise RuntimeError("facturation « api » choisie mais aucune clé : lancez saisir_cle_api.ps1")
        env["ANTHROPIC_API_KEY"] = cle
    else:                                        # abonnement Claude : ne jamais basculer en facturation API par mégarde
        env.pop("ANTHROPIC_API_KEY", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    chemins = [p for p in (cfg.get("tesseract_dossier"), os.path.dirname(sys.executable),
                           os.path.join(os.path.dirname(sys.executable), "Scripts")) if p]
    env["PATH"] = os.pathsep.join(chemins + [env.get("PATH", "")])
    if cfg.get("tessdata") and os.path.isdir(cfg["tessdata"]):
        env["TESSDATA_PREFIX"] = cfg["tessdata"]
    return env


def appeler_claude(cfg, consigne, travail, dossiers_lecture, modele=None, outils=True):
    """outils=False (résumé) : aucun outil (`--tools ""`), aucun serveur MCP (`--strict-mcp-config` sans
    `--mcp-config`), aucun fichier de réglages (`--setting-sources ""` : ni réglages utilisateur, ni projet, ni
    locaux, donc ni hooks ni plugins), ni skills ni commandes, session non enregistrée, un seul tour ;
    trace claude_sortie_resume.txt.
    modele : remplace config.modele pour cet appel."""
    cmd = [cfg["claude"], "-p", "--output-format", "json"]
    if outils:
        cmd += ["--permission-mode", "acceptEdits", "--allowedTools", "Bash", "PowerShell", "Read", "Write", "Edit",
                "Glob", "Grep", "Task", "Agent", "TodoWrite"]
        for d in dossiers_lecture:
            cmd += ["--add-dir", d]
    else:
        cmd += ["--tools", "", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
                "--no-session-persistence", "--max-turns", "1"]
    modele = modele or cfg.get("modele")
    if modele:
        cmd += ["--model", modele]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    p = subprocess.run(cmd, input=consigne, cwd=travail, env=env_conversion(cfg), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=DUREE_MAX if outils else DUREE_MAX_RESUME,
                       creationflags=flags)
    with open(os.path.join(travail, "claude_sortie.txt" if outils else "claude_sortie_resume.txt"), "w",
              encoding="utf-8") as f:
        f.write(p.stdout + "\n\n--- stderr ---\n" + p.stderr)
    try:
        sortie = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    except ValueError:
        sortie = {}
    return p.returncode, sortie, p.stderr


def mesures_depuis(sortie, debut):
    u = sortie.get("usage") or {}
    return {
        "duree_s": round(time.time() - debut),
        "duree_claude_s": round((sortie.get("duration_ms") or 0) / 1000) or None,
        "cout_usd": sortie.get("total_cost_usd"),
        "tours": sortie.get("num_turns"),
        "tokens_entree": u.get("input_tokens"),
        "tokens_sortie": u.get("output_tokens"),
        "tokens_cache": (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) or None,
        "session": sortie.get("session_id"),
        "modeles": list((sortie.get("modelUsage") or {}).keys()) or None,
    }


def lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def livrer_document(travail, livraison, resume):
    """Décompresse le ZIP du skill dans livraison/."""
    zips = [resume.get("zip")] if resume.get("zip") else []
    zips = [z for z in zips if z and os.path.isfile(z)] or glob.glob(os.path.join(travail, "**", "livraison", "*.zip"), recursive=True)
    if not zips:
        raise RuntimeError("aucun ZIP livré par la conversion")
    zp = max(zips, key=os.path.getmtime)
    with zipfile.ZipFile(zp) as z:
        for info in z.infolist():
            cible = os.path.realpath(os.path.join(livraison, info.filename))
            if os.path.commonpath([cible, os.path.realpath(livraison)]) != os.path.realpath(livraison):
                raise RuntimeError("ZIP invalide (chemin hors du dossier)")
        z.extractall(livraison)
    shutil.copy2(zp, os.path.join(os.path.dirname(livraison), os.path.basename(zp)))
    for nom in ("rapport.json", "controle.json", "rapport_slides.json", "rejets_final.json"):
        trouves = glob.glob(os.path.join(travail, "**", nom), recursive=True)
        if trouves:
            shutil.copy2(max(trouves, key=os.path.getmtime), os.path.join(os.path.dirname(livraison), nom))


def livrer_web(travail, livraison):
    src = os.path.join(travail, "livraison")
    if not os.path.isdir(src) or not any(f.endswith(".md") for f in os.listdir(src)):
        raise RuntimeError("aucune note produite pour la page web")
    for nom in os.listdir(src):
        s = os.path.join(src, nom)
        (shutil.copytree if os.path.isdir(s) else shutil.copy2)(s, os.path.join(livraison, nom))


def main(ident, essai=None):
    """essai : jeton écrit dans la fiche par le relais au lancement. Un processus dont le jeton n'est plus
    celui de la fiche (relance faite entre-temps) n'écrit rien. Sans jeton (anciens lancements) : comme avant."""
    cfg = commun.charger_config()
    fiche = commun.lire_fiche(cfg, ident)
    if (essai and fiche.get("essai") != essai) or fiche.get("etat") != "recu":
        commun.journal(cfg, "conversions", f"{ident}\tlancement ignoré\tessai {essai} ; fiche {fiche.get('etat')}, "
                                           f"essai {fiche.get('essai')}")
        return
    debut = time.time()
    fiche.update(etat="en_conversion", debut_conversion=commun.maintenant(), pid=os.getpid(),
                 pid_cree=commun.creation_processus())
    commun.ecrire_fiche(cfg, fiche)

    base = commun.dossier(cfg, ident)
    source_dir = os.path.join(base, "source")
    travail = os.path.join(base, "travail")
    livraison = os.path.join(base, "livraison")
    os.makedirs(travail, exist_ok=True)
    os.makedirs(livraison, exist_ok=True)
    source = os.path.join(source_dir, fiche["nom_fichier"])

    try:
        if fiche["type"] == "web":
            consigne = CONSIGNE_WEB.format(source=source, url=fiche.get("url") or "", images=os.path.join(source_dir, "images"),
                                           travail=travail, date=time.strftime("%Y-%m-%d"), dossier_source=source_dir)
            code, sortie, err = appeler_claude(cfg, consigne, travail, [source_dir])
        else:
            consigne = CONSIGNE_DOCUMENT.format(skill=cfg["skill"], source=source, travail=travail)
            code, sortie, err = appeler_claude(cfg, consigne, travail, [cfg["skill"], source_dir])
        fiche["mesures"] = mesures_depuis(sortie, debut)
        if code != 0 or sortie.get("is_error"):
            raise RuntimeError("Claude Code a échoué (code " + str(code) + ") : "
                               + (sortie.get("result") or err or "voir travail/claude_sortie.txt")[-400:])
        resume = lire_json(os.path.join(travail, "resume.json"))
        if fiche["type"] == "web":
            livrer_web(travail, livraison)
        else:
            livrer_document(travail, livraison, resume)
        note = next(f for f in os.listdir(livraison) if f.endswith(".md"))
        fiche.update(etat="prete", termine_le=commun.maintenant(), resume=resume, nom_propose=note[:-3],
                     alertes=resume.get("alertes") or [], a_verifier=resume.get("a_verifier"),
                     contenu_etat="en_cours")    # le résumé (parties du bas) suit, dans ce même processus
        commun.journal(cfg, "conversions", f"{ident}\tprête\t{note}\t{fiche['mesures'].get('duree_s')} s\t"
                                           f"{fiche['mesures'].get('cout_usd')} USD")
    except Exception as e:
        fiche.setdefault("mesures", mesures_depuis({}, debut))
        fiche.update(etat="erreur", termine_le=commun.maintenant(), erreur=f"{e}"[:600])
        commun.journal(cfg, "conversions", f"{ident}\terreur\t{e}")
    # Pendant la conversion, la fiche a pu changer (squelette placé, signalement) : on la relit
    # et on n'y écrit que les champs de la conversion.
    actuelle = commun.lire_fiche(cfg, ident)
    if actuelle.get("essai") != essai:          # relancée entre-temps : la fiche appartient à l'autre essai
        commun.journal(cfg, "conversions", f"{ident}\tessai périmé\t{essai} (fiche : {actuelle.get('essai')}), "
                                           f"résultat {fiche['etat']} non enregistré")
        return
    for cle in ("etat", "termine_le", "resume", "nom_propose", "alertes", "a_verifier", "mesures", "erreur", "debut_conversion",
                "contenu_etat"):
        if cle in fiche:
            actuelle[cle] = fiche[cle]
    if fiche["etat"] == "prete":                # réussite : plus d'erreur ni d'interruption ni de résumé d'un essai précédent
        for cle in ("erreur", "interrompue_le", "contenu", "contenu_erreur", "mesures_resume", "contenu_apres_placement"):
            actuelle.pop(cle, None)
    if fiche["etat"] == "prete" and actuelle.get("alertes"):     # défaut connu : document mis de côté pour les essais
        try:
            atelier.garder(cfg, actuelle, "défaut connu")
        except Exception as e:  # noqa: BLE001 — ne change jamais le résultat de la conversion
            commun.journal(cfg, "atelier", f"{ident}\terreur\t{e}")
    commun.ecrire_fiche(cfg, actuelle)
    commun.ajouter_suivi(cfg, actuelle)
    if fiche["etat"] == "prete":
        enchainer_resume(cfg, ident, essai)


def enchainer_resume(cfg, ident, essai):
    """Parties du bas (Formules, Notions, Résumé) après une conversion réussie, avec le jeton d'essai de ce
    processus. Une panne ici ne change jamais l'état « prête » : elle est journalisée."""
    try:
        r = resumer.resumer(cfg, ident, essai=essai)
    except Exception as e:  # noqa: BLE001 — resumer ne lève pas, par précaution
        commun.journal(cfg, "resumes", f"{ident}\terreur inattendue\t{e}")
        return
    if not r.get("mesures_resume"):            # résumé jamais lancé (essai déjà périmé) : rien à noter
        return
    # Ligne bâtie sur le résultat du résumé, pas sur la fiche relue : même jeté (essai périmé à la fin),
    # l'argent dépensé est noté.
    try:
        commun.ajouter_suivi_resume(cfg, {"id": ident, "contenu_etat": r.get("contenu_etat"),
                                          "mesures_resume": r["mesures_resume"]})
    except Exception as e:  # noqa: BLE001
        commun.journal(cfg, "resumes", f"{ident}\tsuivi_resumes.csv non mis à jour\t{e}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
