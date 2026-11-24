"""Essai du chantier 3, tâche 1 : plan.json du cours, validation des propositions, verrou partagé (programme/plan.py)."""
import copy, json, os, shutil, sys, threading

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1]                                   # dossier SmartExplorerOBS
BASE = os.path.join(ICI, "bac_plan_cours")
if os.path.exists(BASE):
    shutil.rmtree(BASE)
INSTALL = os.path.join(BASE, "install")
shutil.copytree(os.path.join(SRC, "programme"), os.path.join(INSTALL, "programme"))
sys.path.insert(0, os.path.join(INSTALL, "programme"))
VAULT = os.path.join(BASE, "vault")
ARRIVEE = os.path.join(BASE, "arrivee")
os.makedirs(os.path.join(VAULT, "MAS1_Test"))
os.makedirs(ARRIVEE)
with open(os.path.join(INSTALL, "config.json"), "w", encoding="utf-8-sig") as f:
    json.dump({"vault": VAULT, "arrivee": ARRIVEE}, f, ensure_ascii=False)

def lit(chemin, mode="r"):
    with open(chemin, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()

res = []
def verif(nom, cond, detail=""):
    res.append((nom, bool(cond)))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

import commun, concepts, plan
CFG = commun.charger_config()
SLUG = "MAS1_Test"
IDENT = "20261124-101500-ab12"
LECON = ("# Diapo 1 — Plan du cours\nLe cours comporte trois parties : principes, impôt sur le revenu et TVA.\n"
         "# Diapo 2 — Principes\nLes principes de l'impôt sont la légalité et l'égalité.")
EXTRAIT = "Le cours comporte trois parties"
CHEMIN = commun.dossier_cours(CFG, SLUG, "plan.json")

def op_partie(titre, ref, **kw):
    return {"op": "ajouter_partie", "ref": ref, "args": {"titre": titre, "ordre": 1, "parent": None, "prevu": [1]},
            "justification": "Annoncée au début du cours", "extrait": EXTRAIT, **kw}

# plan_vide
verif("plan_vide : lire → None", plan.lire(CFG, SLUG) is None)
props, rejets = plan.valider([op_partie("Principes", "n1")], plan.vide(SLUG), IDENT, LECON)
verif("plan_vide : une proposition valide", len(props) == 1 and not rejets, (props, rejets))
verif("plan_vide : ajouter_propositions → 1", plan.ajouter_propositions(CFG, SLUG, SLUG, props) == 1)
p = plan.lire(CFG, SLUG)
verif("plan_vide : plan.json créé, cours_vault", os.path.isfile(CHEMIN) and p["cours_vault"] == SLUG)
verif("plan_vide : pid, fiche, cree_le, ref, compteur",
      p["propositions"][0]["pid"] == "op-1" and p["propositions"][0]["fiche"] == IDENT and p["propositions"][0]["cree_le"]
      and p["propositions"][0]["ref"] == "n1" and p["compteur"] == 1, p)
verif("plan_vide : copie datée dans historique",
      any(f.startswith("plan-") for f in os.listdir(commun.dossier_cours(CFG, SLUG, "historique"))))
verif("plan_vide : JSON indenté", lit(CHEMIN).startswith('{\n "cours_vault"'))
verif("plan_vide : ajout identique → 0 (doublon en attente)", plan.ajouter_propositions(CFG, SLUG, SLUG, props) == 0)
os.remove(CHEMIN)

# operations_melangees
base = plan.vide(SLUG)
base["parties"] = [{"id": "p1", "ordre": 1, "titre": "Intro", "parent": None, "prevu": [1], "fait": [],
                    "statut": "prevu", "ressources": [], "source_annonce": "", "repousse_a": ""}]
lot = [
    op_partie("Impôt sur le revenu", "n1"),
    {"op": "rattacher_ressource", "args": {"id": "n1", "role": "support"},
     "justification": "Support de la partie", "extrait": EXTRAIT},
    {"op": "rattacher_ressource", "args": {"id": "p9", "role": "support"},
     "justification": "x", "extrait": EXTRAIT},
    {"op": "marquer_fait", "args": {"id": "p1", "seance": "deux"}, "justification": "x", "extrait": EXTRAIT},
    {"op": "supprimer_tout", "args": {}, "justification": "x", "extrait": EXTRAIT},
    {"op": "renommer_partie", "args": {"id": "p1", "titre": "Introduction"},
     "justification": "x", "extrait": "inventé de toutes pièces"},
]
props, rejets = plan.valider(lot, base, IDENT, LECON)
verif("operations_melangees : 2 gardées, 4 rejetées", len(props) == 2 and len(rejets) == 4, (len(props), rejets))
verif("operations_melangees : id réécrit en new:", props[1]["args"]["id"] == f"new:{IDENT}:n1", props[1]["args"])
verif("operations_melangees : ref forcé", props[1]["args"]["ref"] == f"fiche:{IDENT}", props[1]["args"])
verif("operations_melangees : rejets raison + tab + élément", all("\t" in r for r in rejets), rejets)
verif("operations_melangees : extrait inventé", any(r.startswith("extrait absent de la leçon\t") for r in rejets), rejets)

# validations diverses
def une(op, args, **kw):
    return plan.valider([{"op": op, "args": args, "justification": "j", "extrait": EXTRAIT, **kw}], base, IDENT, LECON)
verif("bool refusé comme entier", not une("marquer_fait", {"id": "p1", "seance": True})[0])
verif("entier hors 1..99 refusé", not une("marquer_fait", {"id": "p1", "seance": 100})[0] and not une("marquer_fait", {"id": "p1", "seance": 0})[0])
verif("marquer_fait : termine par défaut true", une("marquer_fait", {"id": "p1", "seance": 2})[0][0]["args"]["termine"] is True)
verif("titre de plus de 150 refusé", not une("renommer_partie", {"id": "p1", "titre": "x" * 151})[0])
verif("titre vide refusé", not une("renommer_partie", {"id": "p1", "titre": "  "})[0])
verif("titre réduit à une ligne", une("renommer_partie", {"id": "p1", "titre": "a\n  b"})[0][0]["args"]["titre"] == "a b")
verif("extrait de moins de 3 mots refusé", not plan.valider([{"op": "renommer_partie", "args": {"id": "p1", "titre": "T"}, "justification": "j", "extrait": "Le cours"}], base, IDENT, LECON)[0])
verif("deplacer : parent = id refusé", not une("deplacer_partie", {"id": "p1", "ordre": 2, "parent": "p1"})[0])
verif("deplacer valide", len(une("deplacer_partie", {"id": "p1", "ordre": 2, "parent": None})[0]) == 1)
verif("rôle inconnu refusé", not une("rattacher_ressource", {"id": "p1", "role": "autre"})[0])
verif("ajouter_seance : date invalide refusée", not une("ajouter_seance", {"numero": 1, "date": "2025-09-15", "titre": "T"})[0])
s = une("ajouter_seance", {"numero": 1, "date": "15.09.2025", "titre": "T", "fiche": "autre"})[0]
verif("ajouter_seance : fiche forcée à ident", s and s[0]["args"]["fiche"] == IDENT, s)
verif("ref invalide refusée", not une("ajouter_partie", {"titre": "T", "ordre": 1, "parent": None, "prevu": []}, ref="x1")[0])
dup = plan.valider([op_partie("A", "n1"), op_partie("B", "n1")], base, IDENT, LECON)
verif("ref en double dans le lot refusée", len(dup[0]) == 1 and len(dup[1]) == 1, dup)
div = {"id": "p1", "constat": "Déplacé", "lectures": [{"type": "sous_point", "detail": "p1"}, {"type": "repousse", "detail": "séance 9"}],
       "lecture_proposee": "repousse"}
verif("divergence valide", len(une("divergence", div)[0]) == 1)
verif("divergence : lecture_proposee hors lectures refusée", not une("divergence", {**div, "lecture_proposee": "supprime"})[0])
verif("divergence : sous_point avec detail non-id refusé", not une("divergence", {**div, "lectures": [{"type": "sous_point", "detail": "p9"}], "lecture_proposee": "sous_point"})[0])
verif("divergence : 4 lectures refusées", not une("divergence", {**div, "lectures": [{"type": "autre", "detail": "x"}] * 4, "lecture_proposee": "autre"})[0])
trente = [op_partie(f"T{i}", f"n{i}") for i in range(1, 33)]
pr, rj = plan.valider(trente, base, IDENT, LECON)
verif("plus de 30 opérations : le surplus est rejeté", len(pr) == 30 and len(rj) == 2, (len(pr), len(rj)))
verif("liste invalide", plan.valider("x", base, IDENT, LECON)[0] == [])

# extrait_normalise
ex = "Les  principes de l’impôt   sont la légalité"
verif("extrait_normalise", len(plan.valider([{"op": "renommer_partie", "args": {"id": "p1", "titre": "T"}, "justification": "j", "extrait": ex}], base, IDENT, LECON)[0]) == 1)

# refus_memorise
avec_refus = copy.deepcopy(base)
avec_refus["refus"].append({"cle": plan.cle("ajouter_partie", {"titre": "TVA"}, avec_refus), "date": commun.maintenant()})
pr, rj = plan.valider([op_partie("TVA", "n1")], avec_refus, IDENT, LECON)
verif("refus_memorise : déjà refusée", not pr and rj and rj[0].startswith("déjà refusée\t"), rj)
pr, rj = plan.valider([op_partie("tva", "n1")], avec_refus, IDENT, LECON)
verif("refus_memorise : casse différente", not pr and rj and rj[0].startswith("déjà refusée\t"), rj)
pr, rj = plan.valider([op_partie("TVA ", "n1")], avec_refus, IDENT, LECON)
verif("refus_memorise : espaces", not pr and rj, rj)
# refus d'un rattachement à une partie nouvelle : survit à un nouveau lot (clé par le titre)
refus2 = plan.vide(SLUG)
refus2["propositions"] = [{"pid": "op-1", "op": "ajouter_partie", "fiche": IDENT, "ref": "n1",
                           "args": {"titre": "Impôt sur le revenu", "ordre": 1, "parent": None, "prevu": []}}]
k = plan.cle("rattacher_ressource", {"id": f"new:{IDENT}:n1", "ref": f"fiche:{IDENT}", "role": "support"}, refus2)
verif("cle : id new: remplacé par le titre", "impôt sur le revenu" in k and "new:" not in k, k)
refus3 = plan.vide(SLUG)
refus3["refus"] = [{"cle": k, "date": commun.maintenant()}]
pr, rj = plan.valider(lot[:2], refus3, IDENT, LECON)
verif("refus_memorise : survit à un nouveau lot", len(pr) == 1 and any(r.startswith("déjà refusée") for r in rj), (pr, rj))
# doublon avec une proposition en attente
en_attente = plan.vide(SLUG)
en_attente["propositions"] = [{"pid": "op-1", "op": "ajouter_partie", "fiche": "x", "ref": "n1",
                               "args": {"titre": "Principes", "ordre": 1, "parent": None, "prevu": []}}]
pr, rj = plan.valider([op_partie("principes", "n1")], en_attente, IDENT, LECON)
verif("doublon avec une proposition en attente", not pr and rj[0].startswith("en double\t"), rj)
pr, rj = plan.valider([op_partie("Principes", "n1"), op_partie("Principes", "n2")], base, IDENT, LECON)
verif("doublon dans le lot", len(pr) == 1 and rj[0].startswith("en double\t"), (pr, rj))

# refus récent écarté sous verrou même si valider ne l'a pas vu
plan.ecrire(CFG, SLUG, avec_refus)
pr_x = [{"op": "ajouter_partie", "ref": "n1", "args": {"titre": "tva", "ordre": 1, "parent": None, "prevu": []}, "fiche": IDENT,
         "justification": "j", "extrait": EXTRAIT}]
verif("ajouter_propositions : écarte une clé refusée", plan.ajouter_propositions(CFG, SLUG, SLUG, pr_x) == 0)
os.remove(CHEMIN)

# robustesse : chaque opération mal formée est rejetée seule
ok_op = op_partie("Valide", "n1")
def mal(el):
    pr, rj = plan.valider([el, ok_op], base, IDENT, LECON)
    return len(pr) == 1 and pr[0]["args"]["titre"] == "Valide" and len(rj) == 1
def divg(**kw):
    return {"op": "divergence", "args": {**div, **kw}, "justification": "j", "extrait": EXTRAIT}
verif("robuste : lecture_proposee = []", mal(divg(lecture_proposee=[])))
verif("robuste : lecture_proposee = {}", mal(divg(lecture_proposee={})))
verif("robuste : type de lecture = liste", mal(divg(lectures=[{"type": ["autre"], "detail": "x"}])))
verif("robuste : detail de lecture = liste", mal(divg(lectures=[{"type": "autre", "detail": ["x"]}], lecture_proposee="autre")))
verif("robuste : detail sous_point = liste", mal(divg(lectures=[{"type": "sous_point", "detail": ["p1"]}], lecture_proposee="sous_point")))
verif("robuste : args = chaîne", mal({"op": "renommer_partie", "args": "p1", "justification": "j", "extrait": EXTRAIT}))
verif("robuste : args = liste", mal({"op": "marquer_fait", "args": [1], "justification": "j", "extrait": EXTRAIT}))
verif("robuste : id = liste", mal({"op": "renommer_partie", "args": {"id": ["p1"], "titre": "T"}, "justification": "j", "extrait": EXTRAIT}))
verif("robuste : op = liste", mal({"op": ["divergence"], "args": {}, "justification": "j", "extrait": EXTRAIT}))
verif("robuste : élément = chaîne", mal("n'importe quoi"))
verif("robuste : élément = None", mal(None))

# plan.ecrire : le dossier vient du slug, pas de cours_vault
autre = plan.vide("Nom du vault différent")
autre["compteur"] = 5
plan.ecrire(CFG, SLUG, autre)
verif("ecrire : écrit dans le dossier du slug", plan.lire(CFG, SLUG)["compteur"] == 5
      and not os.path.exists(commun.dossier_cours(CFG, "Nom du vault différent")), os.listdir(os.path.join(ARRIVEE, "cours")))
os.remove(CHEMIN)

# deux_lots_sous_verrou
def lot_de(titre):
    return plan.valider([op_partie(titre, "n1")], plan.vide(SLUG), IDENT, LECON)[0]
out = []
ths = [threading.Thread(target=lambda t=t: out.append(plan.ajouter_propositions(CFG, SLUG, SLUG, lot_de(t)))) for t in ("Alpha", "Beta")]
for t in ths: t.start()
for t in ths: t.join()
p = plan.lire(CFG, SLUG)
verif("deux_lots_sous_verrou", len(p["propositions"]) == 2 and p["compteur"] == 2
      and len({q["pid"] for q in p["propositions"]}) == 2 and out == [1, 1], (p["propositions"], out))
verif("verrou libéré", not os.path.exists(commun.dossier_cours(CFG, SLUG, "plan.lock")))

# verrou_occupe
verrou_chemin = commun.dossier_cours(CFG, SLUG, "plan.lock")
with open(verrou_chemin, "w"):
    pass
try:
    plan.ajouter_propositions(CFG, SLUG, SLUG, lot_de("Gamma"), _attente=0.2)
    msg, exc = None, None
except commun.Occupe as e:
    msg, exc = str(e), e
verif("verrou_occupe", exc is not None and msg == "Plan du cours occupé : réessayez" and plan.OCCUPE == msg, msg)
verif("verrou_occupe : plan inchangé", len(plan.lire(CFG, SLUG)["propositions"]) == 2)
os.remove(verrou_chemin)

# plan_illisible
with open(CHEMIN, "w", encoding="utf-8") as f:
    f.write("{pas du json")
verif("plan_illisible : lire → None", plan.lire(CFG, SLUG) is None)
dossier = commun.dossier_cours(CFG, SLUG)
verif("plan_illisible : mis de côté", any(f.startswith("plan.json.illisible-") for f in os.listdir(dossier)) and not os.path.exists(CHEMIN), os.listdir(dossier))
verif("plan_illisible : journalisé", "plan illisible mis de côté" in lit(os.path.join(dossier, "journal.log")))
# OSError sur un fichier présent : relevé, pas mis de côté
os.makedirs(CHEMIN)
try:
    plan.lire(CFG, SLUG)
    leve = False
except OSError:
    leve = True
verif("plan_illisible : OSError relevé, rien mis de côté", leve and os.path.isdir(CHEMIN))
os.rmdir(CHEMIN)
verif("lire : nom de cours invalide → None", plan.lire(CFG, "a/b") is None)

# concepts_inchange
verif("concepts_inchange", concepts.OCCUPE == "Conceptual Vault occupé : réessayez" and concepts.Occupe is commun.Occupe)

# suivi_plans.csv
commun.ajouter_suivi_plan(CFG, {"id": IDENT, "plan_reconciliation": {"etat": "ok", "propositions": 2}})
commun.ajouter_suivi_plan(CFG, {"id": IDENT})
csv_ = os.path.join(ARRIVEE, "suivi_plans.csv")
brut = lit(csv_, "rb")
lignes = lit(csv_).lstrip("﻿").splitlines()
verif("suivi_plans.csv : en-tête exact", lignes[0] == "id;date;etat;duree_s;cout_usd;tokens_entree;tokens_sortie;propositions;rejets", lignes[0])
c = lignes[1].split(";")
verif("suivi_plans.csv : une ligne", len(c) == 9 and c[0] == IDENT and c[2] == "ok" and c[7] == "2", lignes[1])
verif("suivi_plans.csv : BOM, point-virgule, 2 lignes", brut.startswith(b"\xef\xbb\xbf") and brut.count(b"\n") == 3 and b";" in brut, brut[:200])

n = sum(1 for _, c in res if c)
print(f"\n{'OK' if n == len(res) else 'ÉCHEC'} {n}/{len(res)}")
sys.exit(0 if n == len(res) else 1)
