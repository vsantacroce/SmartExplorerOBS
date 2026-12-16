"""Atelier : un document qui pose problème est mis de côté (rapport, fiche, source, note) avec son identifiant. Tourne partout.
    python tests/essai_atelier.py <racine du dépôt>"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import atelier, commun

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

base = tempfile.mkdtemp(); arrivee = os.path.join(base, "Arrivée-Test")
cfg = {"arrivee": arrivee}
ident = "20261216-101500-abcd"
os.makedirs(commun.dossier(cfg, ident, "source")); os.makedirs(commun.dossier(cfg, ident, "livraison", "Attachments - X"))
open(commun.dossier(cfg, ident, "source", "cours.pdf"), "wb").write(b"%PDF-1.4 essai")
open(commun.dossier(cfg, ident, "livraison", "Topic 8.md"), "w", encoding="utf-8").write("# Topic 8\n")
open(commun.dossier(cfg, ident, "livraison", "Attachments - X", "i.png"), "wb").write(b"png")
fiche = {"id": ident, "titre": "Topic 8 - Assainissement.pdf", "nom_propose": "Topic 8", "cours_propose": "Séminaire",
         "recu_le": "2026-12-16T10:15:00", "termine_le": "2026-12-16T10:25:00", "a_verifier": 2,
         "alertes": ["Proche de D20 : diapos 17, 18 et 19, numéros mal placés."], "resume": {"remarques": "Deux tableaux redessinés."}}
commun.ecrire_fiche(cfg, fiche) if os.path.isdir(commun.dossier(cfg, ident)) else None

d = atelier.garder(cfg, fiche, "défaut connu")
verif("dossier à côté de l'arrivée, nommé par l'identifiant", d == os.path.join(base, "Arrivée-Test-Atelier", ident), d)
verif("source copiée", open(os.path.join(d, "source", "cours.pdf"), "rb").read() == b"%PDF-1.4 essai")
verif("note et images copiées", os.path.isfile(os.path.join(d, "note", "Topic 8.md")) and os.path.isfile(os.path.join(d, "note", "Attachments - X", "i.png")))
r = open(os.path.join(d, "rapport.md"), encoding="utf-8").read()
verif("rapport : identifiant, défaut, valeurs, remarques", ident in r and "diapos 17, 18 et 19" in r and "2 valeur(s)" in r and "Deux tableaux" in r, r)
verif("fiche : chemin et raison notés", fiche["atelier"] == d and fiche["atelier_raisons"] == ["défaut connu"])
verif("fiche copiée", json.load(open(os.path.join(d, "fiche.json"), encoding="utf-8"))["id"] == ident)
idx = json.load(open(os.path.join(base, "Arrivée-Test-Atelier", "index.json"), encoding="utf-8"))
verif("index : une entrée à traiter", len(idx) == 1 and idx[0]["id"] == ident and idx[0]["statut"] == "a_traiter" and idx[0]["defauts"] == 1, idx)

# deuxième fois : signalement ajouté → rapport et index mis à jour, une seule entrée, source pas recopiée
open(commun.dossier(cfg, ident, "source", "cours.pdf"), "wb").write(b"autre")
fiche["signalements"] = [{"le": "2026-12-16T11:00:00", "page": "17", "type": "texte_desordre", "texte": "numéros décalés", "statut": "a_traiter"}]
atelier.garder(cfg, fiche, "signalement")
r = open(os.path.join(d, "rapport.md"), encoding="utf-8").read()
idx = json.load(open(os.path.join(base, "Arrivée-Test-Atelier", "index.json"), encoding="utf-8"))
verif("deuxième garde : signalement dans le rapport", "numéros décalés" in r and "page 17" in r, r)
verif("deuxième garde : raisons cumulées, une seule entrée", len(idx) == 1 and idx[0]["raisons"] == ["défaut connu", "signalement"] and idx[0]["signalements"] == 1, idx)
verif("source jamais écrasée", open(os.path.join(d, "source", "cours.pdf"), "rb").read() == b"%PDF-1.4 essai")
verif("réglage « atelier » respecté", atelier.dossier_atelier({"arrivee": arrivee, "atelier": "X:/Atelier"}) == "X:/Atelier")
verif("document sans source ni note : rapport quand même", os.path.isfile(os.path.join(atelier.garder(cfg, {"id": "20261216-101501-abce", "titre": "t"}, "rapport ouvert"), "rapport.md")))

print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
