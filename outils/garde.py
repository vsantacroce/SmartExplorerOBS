"""Garde des contrats : avant un commit, et pendant le travail d'une session Claude.

    python outils/garde.py --commit    hook Git pre-commit (outils/hooks/pre-commit)
    python outils/garde.py --claude    hook Claude Code après l'écriture d'un fichier (JSON du hook sur l'entrée standard)
    python outils/garde.py --tout      vérificateur + essais de tous les côtés (série complète hors Windows)

Un contrat couvre les fichiers que lit son contrôle dans contrats/verifier.py (relevés en lançant ce contrôle : jamais en
retard sur le vérificateur) et le contrat lui-même. Toucher l'un d'eux impose : vérificateur sans rupture et contrats
verrouillés, essais des deux côtés du contrat, wiki mis à jour dans le même commit. Le verrouillage reste manuel, avec
l'accord de l'utilisateur (python contrats/verifier.py --accepter <nom>).
"""
import importlib.util
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = "docs/wiki/"
# Essais du relais qui tournent partout (les autres demandent Windows : faux Claude en .cmd).
ESSAIS_RELAIS = ("essai_atelier", "essai_doublons", "essai_reperes", "essai_mes_notes", "essai_migration", "essai_tags",
                 "essai_structure", "essai_resume_complet", "essai_concepts", "essai_convertisseur",
                 "essai_banc_cours", "essai_banc_relais")
CODE = ("tabula/plugin/src/", "tabula/skill/", "programme/", "extension/", "contrats/", "outils/")


def relatif(chemin):
    """Chemin rapporté au dépôt, séparateurs « / »."""
    c = (os.path.relpath(os.path.abspath(chemin), RACINE) if os.path.isabs(chemin) else chemin).replace(os.sep, "/")
    return c[2:] if c.startswith("./") else c


def _verificateur():
    spec = importlib.util.spec_from_file_location("verifier_contrats", os.path.join(RACINE, "contrats", "verifier.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def couverture():
    """Contrat → fichiers couverts (lus par son contrôle, plus le contrat lui-même)."""
    v = _verificateur()
    lire0, cov = v.lire, {}
    for nom in v.CONTRATS + ("fiche",):
        lus = set()
        def lire(*chemin, _lus=lus):
            _lus.add("/".join(chemin))
            return lire0(*chemin)
        v.lire = lire
        try:
            with redirect_stdout(io.StringIO()):
                getattr(v, "verifier_" + nom)(v.Rapport())
        except LookupError:
            pass
        finally:
            v.lire = lire0
        if nom != "fiche":
            lus.add(f"contrats/{nom}.json")
        cov[nom] = lus
    return cov


def contrats_touches(fichiers, cov):
    f = {relatif(x) for x in fichiers}
    return {nom for nom, couverts in cov.items() if f & couverts}


def cote(fichier):
    if fichier.startswith("tabula/"):
        return "plugin"
    if fichier.startswith("programme/"):
        return "relais"
    if fichier.startswith("extension/"):
        return "extension"
    return None


def cotes_a_tester(contrats, cov):
    """Les côtés de chaque contrat touché : tous ceux dont il couvre un fichier (« l'autre côté » compris)."""
    return {c for nom in contrats for c in map(cote, cov.get(nom, ())) if c}


def regle_wiki(fichiers, wiki_existe=None):
    """Refus (texte) si le commit change du code ou un contrat sans toucher le wiki ; None sinon."""
    if wiki_existe is None:
        wiki_existe = os.path.isdir(os.path.join(RACINE, WIKI))
    f = [relatif(x) for x in fichiers]
    if not wiki_existe or any(x.startswith(WIKI) for x in f):
        return None
    code = [x for x in f if x.startswith(CODE)]
    if not code:
        return None
    return ("Wiki non mis à jour : ce commit change " + ", ".join(code[:5]) + ("…" if len(code) > 5 else "")
            + f" sans toucher {WIKI}. Mettre à jour les pages concernées dans le même commit.")


def avis_edition(fichier, cov, ruptures):
    """Message pour la session qui vient d'écrire `fichier` ; None si rien à dire."""
    f = relatif(fichier)
    touches = contrats_touches([f], cov)
    if not touches:
        return None
    lignes = []
    if ruptures:
        lignes.append("Rupture de contrat après cette modification :")
        lignes += ["  " + r for r in ruptures]
        lignes.append("Corriger le code ou mettre d'abord à jour le contrat (python contrats/verifier.py).")
    if f.startswith("contrats/") and f.endswith(".json"):
        cotes = sorted(cotes_a_tester(touches, cov))
        lignes.append(f"Contrat {', '.join(sorted(touches))} modifié : montrer le changement à l'utilisateur, verrouiller seulement avec son accord "
                      f"(python contrats/verifier.py --accepter <nom>), adapter et tester les deux côtés ({', '.join(cotes)}), mettre à jour {WIKI}.")
    return "\n".join(lignes) if lignes else None


def lancer_verificateur():
    p = subprocess.run([sys.executable, os.path.join(RACINE, "contrats", "verifier.py")], capture_output=True, text=True, cwd=RACINE)
    ruptures = [l.strip() for l in p.stdout.splitlines() if "RUPTURE" in l]
    return p.returncode, ruptures, p.stdout


def commandes_essais(cote_):
    plugin = os.path.join(RACINE, "tabula", "plugin")
    if cote_ == "plugin":
        return [(["npx", "tsc", "--noEmit", "-p", "."], plugin), (["npm", "test", "--silent"], plugin),
                ([sys.executable, os.path.join(plugin, "outils", "verifier_dependances.py")], plugin)]
    if cote_ == "relais":
        return [([sys.executable, os.path.join(RACINE, "tests", e + ".py"), RACINE], RACINE) for e in ESSAIS_RELAIS]
    if cote_ == "extension":
        d = os.path.join(RACINE, "extension")
        return [(["node", "--check", os.path.join(d, f)], RACINE) for f in sorted(os.listdir(d)) if f.endswith(".js")]
    return []


def lancer_essais(cotes):
    """Arrêt au premier échec. Renvoie (réussi, compte rendu)."""
    lignes = []
    for c in sorted(cotes):
        for cmd, ou in commandes_essais(c):
            p = subprocess.run(cmd, capture_output=True, text=True, cwd=ou)
            nom = os.path.basename(cmd[1]) if cmd[0] == sys.executable else " ".join(cmd[:3])
            if p.returncode != 0:
                lignes.append(f"ÉCHEC [{c}] {nom}\n" + (p.stdout + p.stderr)[-1500:])
                return False, "\n".join(lignes)
            lignes.append(f"ok [{c}] {nom}")
    return True, "\n".join(lignes)


def fichiers_du_commit():
    p = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMRD"], capture_output=True, text=True, cwd=RACINE)
    return [l for l in p.stdout.splitlines() if l]


def mode_commit():
    fichiers = fichiers_du_commit()
    refus = regle_wiki(fichiers)
    if refus:
        print("garde : " + refus, file=sys.stderr)
        return 1
    cov = couverture()
    touches = contrats_touches(fichiers, cov)
    if not touches:
        return 0
    code, ruptures, sortie = lancer_verificateur()
    if code:
        print("garde : vérificateur des contrats en échec — commit refusé.\n" + sortie, file=sys.stderr)
        return 1
    ok, cr = lancer_essais(cotes_a_tester(touches, cov))
    print(f"garde : contrats touchés {', '.join(sorted(touches))}\n{cr}", file=sys.stderr)
    return 0 if ok else 1


def mode_claude():
    try:
        donnees = json.loads(sys.stdin.read() or "{}")
        fichier = (donnees.get("tool_input") or {}).get("file_path") or ""
    except (ValueError, AttributeError):
        return 0
    if not fichier:
        return 0
    cov = couverture()
    if not contrats_touches([relatif(fichier)], cov):
        return 0
    _, ruptures, _ = lancer_verificateur()
    touches, f = contrats_touches([relatif(fichier)], cov), relatif(fichier)
    # seulement les ruptures des contrats touchés ; « verrou » (contrat en attente d'accord) seulement si on écrit le contrat
    concernees = [r for r in ruptures if any(r.lstrip("✗ ").startswith(n + ".") for n in touches) and ("verrou" not in r or f.startswith("contrats/"))]
    avis = avis_edition(fichier, cov, concernees)
    if avis:
        print(avis, file=sys.stderr)
        return 2                                    # code 2 : le message est renvoyé à la session qui a écrit
    return 0


def mode_tout():
    code, _, sortie = lancer_verificateur()
    print(sortie)
    ok, cr = lancer_essais({"plugin", "relais", "extension"})
    print(cr)
    return 0 if (ok and code == 0) else 1


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"--commit": mode_commit, "--claude": mode_claude, "--tout": mode_tout}.get(arg, lambda: (print(__doc__), 2)[1])())
