"""Plugins tiers livrés avec le paquet : fichiers présents, empreintes inchangées, licence jointe.

    python tests/essai_tiers.py
"""
import hashlib
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIERS = os.path.join(RACINE, "tiers")
echecs = []


def verifier(condition, message):
    print(("  ok   " if condition else "  ECHEC ") + message)
    if not condition:
        echecs.append(message)


for nom in sorted(os.listdir(TIERS)):
    dossier = os.path.join(TIERS, nom)
    if not os.path.isdir(dossier):
        continue
    print(nom)
    chemin = os.path.join(dossier, "empreintes.json")
    verifier(os.path.isfile(chemin), "empreintes.json présent")
    if not os.path.isfile(chemin):
        continue
    with open(chemin, encoding="utf-8") as f:
        attendu = json.load(f)
    for fichier in ("LICENSE", "THIRD-PARTY-NOTICES.md", "PROVENANCE.md"):
        verifier(os.path.isfile(os.path.join(dossier, fichier)), fichier + " présent")
    verifier(set(attendu["sha256"]) >= {"main.js", "manifest.json"}, "main.js et manifest.json ont une empreinte")
    for fichier, empreinte in attendu["sha256"].items():
        cible = os.path.join(dossier, fichier)
        reel = hashlib.sha256(open(cible, "rb").read()).hexdigest() if os.path.isfile(cible) else None
        verifier(reel == empreinte, fichier + " : empreinte inchangée")
    with open(os.path.join(dossier, "manifest.json"), encoding="utf-8") as f:
        manifeste = json.load(f)
    verifier(manifeste["id"] == attendu["plugin"] == nom, "identifiant du plugin = nom du dossier")
    verifier(manifeste["version"] == attendu["version"], "version du manifeste = version notée")

print("\n%d échec(s)" % len(echecs))
sys.exit(1 if echecs else 0)
