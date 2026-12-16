"""Structure Moodle envoyée au menu (plan_relais.structure). Tourne partout.
    python tests/essai_structure.py <racine du dépôt>"""
import os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import plan_relais

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

c = {"sections": [{"id": "2", "ordre": 2, "titre": "Séance 2"}, {"id": "1", "ordre": 1, "titre": "Séance 1"}, {"id": "3", "ordre": 3, "titre": ""}],
     "ressources": {
         "10": {"nom": "Slides 1", "url": "u10", "type": "resource", "section": "1", "etat": {"recu": ["a"], "place": ["x.md"], "copie_vault": None}},
         "9": {"nom": "Forum", "url": "u9", "type": "forum", "section": "1", "etat": {"recu": [], "place": [], "copie_vault": None}},
         "11": {"nom": "Slides 2", "url": "u11", "type": "resource", "section": "2", "etat": {"recu": ["b"], "place": [], "copie_vault": None}},
         "12": {"nom": "Cas", "url": "u12", "type": "resource", "section": "2", "etat": {"recu": [], "place": [], "copie_vault": None}},
         "13": {"nom": "Déjà là", "url": "u13", "type": "resource", "section": "2", "etat": {"recu": [], "place": [], "copie_vault": "y.md"}},
         "14": {"nom": "Retirée", "url": "u14", "type": "resource", "section": "2", "disparue_le": "2026-11-01", "etat": {}},
         "15": {"nom": "Sans état", "url": "u15", "type": "quiz", "section": "2"}}}
s = plan_relais.structure(c, ["12"])
verif("sections dans l'ordre, titre par défaut", [x["titre"] for x in s] == ["Séance 1", "Séance 2", "Section sans titre"], s)
verif("section 1 : ressources par numéro, états", [(r["cmid"], r["etat"]) for r in s[0]["ressources"]] == [("9", "autre"), ("10", "placee")], s[0])
verif("section 2 : reçue, à envoyer, copie du vault, disparue écartée, sans état",
      [(r["cmid"], r["etat"]) for r in s[1]["ressources"]] == [("11", "recue"), ("12", "a_envoyer"), ("13", "placee"), ("15", "autre")], s[1])
verif("ressource complète", s[1]["ressources"][1] == {"cmid": "12", "nom": "Cas", "url": "u12", "type": "resource", "etat": "a_envoyer"}, s[1]["ressources"][1])
verif("section vide gardée", s[2]["ressources"] == [])
verif("carte vide", plan_relais.structure({}) == [])
c2 = {"cartes": ["2026-12-01T10:00:00", "2026-12-11T09:00:00"], "derniere_carte": "2026-12-11T09:00:00", "sections": [{"id": "1", "ordre": 1, "titre": "S"}],
      "ressources": {"1": {"nom": "Ancien", "section": "1", "type": "resource", "premiere_vue": "2026-12-01T10:00:00"},
                     "2": {"nom": "Neuf", "section": "1", "type": "resource", "premiere_vue": "2026-12-11T09:00:00"}}}
verif("nouveau : seulement ce qui est apparu à la dernière planification", [r.get("nouveau") for r in plan_relais.structure(c2)[0]["ressources"]] == [None, True])
c1 = dict(c2, cartes=["2026-12-11T09:00:00"])
verif("première planification : rien n'est marqué nouveau", all("nouveau" not in r for r in plan_relais.structure(c1)[0]["ressources"]))
print(f"\n{sum(res)}/{len(res)} vérifications réussies")
if not all(res): sys.exit(1)

# ───── titres de section : thème annoncé sur Moodle ─────
import carte
res = []
T = lambda titre, resume: carte._titre_section({"titre": titre, "resume": resume})
verif("thème ajouté au titre générique", T("Topic 3", "Thème : la fusion Théorie du cours : Cas Fusion #1 - Rhodania Ciments SA") == "Topic 3 — La fusion", T("Topic 3", "Thème : la fusion Théorie du cours : Cas Fusion #1"))
verif("thème long, « suite théorie »", T("Topic 2", "Thème : l'évaluation suite théorie du cours dès point 10 (slide 36) Cas Evaluation #1") == "Topic 2 — L'évaluation"
      and T("Topic 4", "Thème : la scission et le transfert de patrimoine Théorie du cours : Cas Q") == "Topic 4 — La scission et le transfert de patrimoine")
verif("« Thème: » sans espace, arrêt avant Présentation", T("Topic 5", "Thème: Fiscalité Présentation fiscalité du 17 novembre 2026") == "Topic 5 — Fiscalité")
verif("thème seul jusqu'à la fin", T("Topic 9", "Thème : le concordat et la liquidation") == "Topic 9 — Le concordat et la liquidation")
verif("pas de thème : titre tel quel", T("Topic 1", "Présentation du cours Descriptif de cours") == "Topic 1" and T("Mardi 15 septembre 2026 : Introduction", "") == "Mardi 15 septembre 2026 : Introduction"
      and T("", "Séminaire 2026") == "Section sans titre" and T("Examen en blanc", None) == "Examen en blanc")
verif("thème déjà dans le titre : pas de doublon", T("La fusion", "Thème : la fusion Théorie du cours") == "La fusion")
print(f"{sum(res)}/{len(res)} vérifications réussies (titres de section)")
sys.exit(0 if all(res) else 1)
