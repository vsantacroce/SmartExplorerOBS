"""Repères proposés à la réception d'un document (cours, date, séance). Tourne partout.
    python tests/essai_reperes.py <racine du dépôt>"""
import datetime, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import reperes

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

N = reperes.numero_seance
verif("numéro de séance dans le nom", [N("CS_2026 Séance 23 Systèmes"), N("CS 2026 Séances 07-08 Instructions"), N("CS_2026 S22 QMSC"), N("seance_5.pdf"), N("Séance 019")] == ["23", "7", "22", "5", "19"],
      [N("CS_2026 Séance 23 Systèmes"), N("CS 2026 Séances 07-08 Instructions"), N("CS_2026 S22 QMSC"), N("seance_5.pdf"), N("Séance 019")])
verif("pas de faux numéro", [N("Cas Alpina Robotics SA"), N("CS 2026 Citibank"), N("Topics 12"), N("Class 3"), N(None), N("")] == [None] * 6,
      [N("Cas Alpina Robotics SA"), N("CS 2026 Citibank"), N("Topics 12"), N("Class 3")])
verif("premier texte qui en a un", N("Sans numéro", "Séance 4") == "4")

CS = {"cours_vault": "CS", "sections": [{"id": "1", "titre": "Généralités", "date_section": None}, {"id": "2", "titre": "Mardi 15 septembre 2026 : Introduction", "date_section": "15.09.2026"},
                                        {"id": "3", "titre": "Séance 9 : suite", "date_section": "31.02.2026"}],
      "ressources": {"10": {"section": "2", "nom": "Slides"}, "11": {"section": "1"}, "12": {"section": "3"}}}
SEM = {"cours_vault": "SEM", "sections": [{"id": "1", "titre": "Topic 1", "date_section": None}], "ressources": {"20": {"section": "1"}}}
J = datetime.date(2026, 12, 11)                                   # un vendredi
verif("date de la section Moodle, séance du nom", reperes.proposer(CS, "10", ("CS_2026 Séance 02 Intro", "f.pdf"), J) == {"date_proposee": "15.09.2026", "seance_proposee": "2"})
verif("section sans date : date du jour", reperes.proposer(CS, "11", ("Syllabus",), J) == {"date_proposee": "11.12.2026"})
verif("date de section impossible : date du jour ; séance lue dans le titre de la section", reperes.proposer(CS, "12", ("Doc",), J) == {"date_proposee": "11.12.2026", "seance_proposee": "9"})
verif("document hors Moodle : date du jour", reperes.proposer(None, None, ("Article", None), J) == {"date_proposee": "11.12.2026"}
      and reperes.proposer(CS, "999", ("x",), J) == {"date_proposee": "11.12.2026"})

AFI = {"cours_vault": "AFI", "sections": [{"id": "1", "date_section": "17.09.2026"}]}                       # un jeudi
verif("cours du jour : date exacte", reperes.cours_du_jour([CS, SEM, AFI], datetime.date(2026, 9, 15)) == "CS")
verif("cours du jour : même jour de la semaine, un seul cours", reperes.cours_du_jour([CS, SEM, AFI], datetime.date(2026, 12, 8)) == "CS"
      and reperes.cours_du_jour([CS, SEM, AFI], datetime.date(2026, 12, 10)) == "AFI")
verif("cours du jour : aucun ou plusieurs → rien", reperes.cours_du_jour([CS, SEM, AFI], J) is None
      and reperes.cours_du_jour([CS, dict(AFI, sections=[{"id": "1", "date_section": "22.09.2026"}])], datetime.date(2026, 12, 8)) is None
      and reperes.cours_du_jour([], J) is None)
print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
