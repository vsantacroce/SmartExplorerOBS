"""Garde des contrats : quels fichiers chaque contrat couvre, quels côtés tester, règle du wiki, avis pendant le travail.
Tourne partout (aucun essai lancé ici, seulement les décisions de la garde).
    python tests/essai_garde.py <racine du dépôt>"""
import json, os, subprocess, sys
RACINE = sys.argv[1]
sys.path.insert(0, os.path.join(RACINE, "outils"))
import garde

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

cov = garde.couverture()
verif("couverture : un contrat par contrôle du vérificateur", {"relais", "dossiers", "note", "concept"} <= set(cov), sorted(cov))
verif("couverture : relais = relais.py et scripts de l'extension", "programme/relais.py" in cov["relais"] and any(f.startswith("extension/") for f in cov["relais"]), sorted(cov["relais"]))
verif("couverture : note = code du plugin et du relais", "tabula/plugin/src/core/plan.ts" in cov["note"] and "programme/squelette.py" in cov["note"], sorted(cov["note"]))
verif("couverture : le contrat lui-même", "contrats/note.json" in cov["note"] and "contrats/relais.json" in cov["relais"])

verif("contrats touchés : un fichier du plugin couvert", "note" in garde.contrats_touches(["tabula/plugin/src/core/plan.ts"], cov))
verif("contrats touchés : le contrat modifié", garde.contrats_touches(["contrats/concept.json"], cov) == {"concept"})
verif("contrats touchés : fichier hors contrat", garde.contrats_touches(["README.md", "docs/Workflow.md"], cov) == set())

verif("côtés à tester : note → plugin et relais", garde.cotes_a_tester({"note"}, cov) == {"plugin", "relais"}, garde.cotes_a_tester({"note"}, cov))
verif("côtés à tester : relais → relais et extension", garde.cotes_a_tester({"relais"}, cov) == {"relais", "extension"}, garde.cotes_a_tester({"relais"}, cov))
verif("côtés à tester : rien", garde.cotes_a_tester(set(), cov) == set())

verif("wiki : code sans wiki → refus", garde.regle_wiki(["programme/relais.py"], wiki_existe=True) is not None)
verif("wiki : contrat sans wiki → refus", garde.regle_wiki(["contrats/note.json"], wiki_existe=True) is not None)
verif("wiki : code et wiki → accepté", garde.regle_wiki(["programme/relais.py", "docs/wiki/Relais.md"], wiki_existe=True) is None)
verif("wiki : documentation seule → accepté", garde.regle_wiki(["docs/Workflow.md"], wiki_existe=True) is None)
verif("wiki : pas encore de wiki → accepté", garde.regle_wiki(["programme/relais.py"], wiki_existe=False) is None)

a = garde.avis_edition("contrats/note.json", cov, ruptures=[])
verif("pendant le travail : contrat modifié → rappel accord et deux côtés", a is not None and "accord" in a and "plugin" in a and "relais" in a, a)
a = garde.avis_edition("tabula/plugin/src/core/plan.ts", cov, ruptures=["note.marque — rupture"])
verif("pendant le travail : rupture renvoyée", a is not None and "note.marque" in a, a)
verif("pendant le travail : fichier couvert sans rupture → silence", garde.avis_edition("tabula/plugin/src/core/plan.ts", cov, ruptures=[]) is None)
verif("pendant le travail : fichier hors contrat → silence", garde.avis_edition("README.md", cov, ruptures=[]) is None)
verif("pendant le travail : chemin absolu ramené au dépôt", garde.relatif(os.path.join(RACINE, "contrats", "note.json")) == "contrats/note.json")
verif("chemin : le point d'un nom caché est gardé", garde.relatif("./.claude/settings.json") == ".claude/settings.json" and garde.relatif(".claude/x") == ".claude/x")

p = subprocess.run([sys.executable, os.path.join(RACINE, "outils", "garde.py"), "--claude"], input=json.dumps({"tool_input": {"file_path": os.path.join(RACINE, "README.md")}}),
                   capture_output=True, text=True)
verif("hook Claude : fichier hors contrat → code 0, rien d'affiché", p.returncode == 0 and not p.stderr.strip(), (p.returncode, p.stderr[:200]))
p = subprocess.run([sys.executable, os.path.join(RACINE, "outils", "garde.py"), "--claude"], input="pas du json", capture_output=True, text=True)
verif("hook Claude : entrée illisible → ne bloque pas", p.returncode == 0, (p.returncode, p.stderr[:200]))

print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
