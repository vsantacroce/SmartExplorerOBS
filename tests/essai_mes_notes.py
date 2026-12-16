"""Encadré « ✍️ Mes notes » : bloc vide dans le squelette, relecture, fusion. Sans relais : tourne partout.
    python tests/essai_mes_notes.py <racine du dépôt>"""
import os, sys, tempfile
import fitz

sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import squelette

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

BLOC = "> [!mes-notes] ✍️ Mes notes"
doc = fitz.open()
for t in ("Introduction", "Les modes de fusion"):
    p = doc.new_page(width=960, height=540)
    p.insert_text((60, 90), t, fontsize=36)
pdf = os.path.join(tempfile.mkdtemp(), "f.pdf")
doc.save(pdf)

# ───── creer ─────
sq, n, lib = squelette.creer(pdf, "id1", "Fusion")
verif("2 diapositives", n == 2 and lib == "Diapo")
verif("bloc vide sous chaque diapo", sq.count("\n\n" + BLOC + "\n>\n") == 2 and "## Introduction (Slide 1)\n\n" + BLOC + "\n>\n" in sq, sq)
verif("status dans l'en-tête, plus de statut", 'status: "notes en cours"' in sq and "statut:" not in sq, sq[:200])
verif("squelette non rempli → aucune note", squelette.extraire_notes(sq) == ({}, []), squelette.extraire_notes(sq))

# ───── extraire_notes ─────
rempli = sq.replace("## Introduction (Slide 1)\n\n" + BLOC + "\n>\n", "## Introduction (Slide 1)\n\n" + BLOC + "\n> absorption = cas fréquent\n> - question 2025\n")
verif("notes écrites dans le bloc", squelette.extraire_notes(rempli)[0] == {1: ["absorption = cas fréquent", "- question 2025"]}, squelette.extraire_notes(rempli))
ancien = "---\ntype: squelette\n---\n\n# Fusion\n\n## Diapo 1 — Introduction\nnote libre\n- point\n\n## Diapo 2 — Les modes de fusion\n\n"
verif("ancien squelette sans bloc", squelette.extraire_notes(ancien) == ({1: ["note libre", "- point"]}, []), squelette.extraire_notes(ancien))
mixte = "## Diapo 1 — A\n\n" + BLOC + "\n> dans le bloc\n\nhors du bloc\n"
verif("bloc + texte hors bloc, dans l'ordre", squelette.extraire_notes(mixte)[0] == {1: ["dans le bloc", "", "hors du bloc"]}, squelette.extraire_notes(mixte))
cit = "## Diapo 1 — A\n\n" + BLOC + "\n> > citation\n"
verif("citation dans le bloc : un seul niveau retiré", squelette.extraire_notes(cit)[0] == {1: ["> citation"]}, squelette.extraire_notes(cit))
gen = "# Fusion\n\n" + BLOC + "\n> salle 2034\n\n## Diapo 1 — A\n"
verif("bloc dans les notes générales", squelette.extraire_notes(gen) == ({}, ["salle 2034"]), squelette.extraire_notes(gen))
verif("_encadre", squelette._encadre(["a", "", "b"]) == [BLOC, "> a", ">", "> b"], squelette._encadre(["a", "", "b"]))

# ───── fusionner ─────
FINAL = "---\ntype: seance\n---\n\n# Fusion\n\n## Diapo 1 — Introduction\n\nTexte un.\n\n## Diapo 2 — Les modes de fusion\n\nTexte deux.\n\n## Diapo 3 — Conclusion\n\nTexte trois.\n"
def fusion(sq_txt):
    notes, generales = squelette.extraire_notes(sq_txt)
    texte, nb, non = squelette.fusionner(FINAL, notes, generales)
    return texte, notes, generales
sq2 = "# Fusion\n\n## Diapo 1 — Introduction\n\n" + BLOC + "\n>\n\n## Diapo 2 — Les modes de fusion\n\n" + BLOC + "\n> le prof insiste\n> > citation\n\nhors bloc\n"
texte, notes, generales = fusion(sq2)
d2 = texte[texte.index("## Diapo 2"):texte.index("## Diapo 3")]
verif("un seul encadré mes-notes sous la diapo 2, après son texte", d2.count("[!mes-notes]") == 1 and d2.index("Texte deux.") < d2.index(BLOC) and BLOC + "\n> le prof insiste\n> > citation\n>\n> hors bloc" in d2, d2)
verif("bloc vide → pas d'encadré sous la diapo 1", "Mes notes" not in texte[:texte.index("## Diapo 2")], texte)
verif("plus aucun [!note]", "[!note]" not in texte)
verif("rien de perdu", squelette.verifier(texte, notes, generales) == [], squelette.verifier(texte, notes, generales))
texte, notes, generales = fusion(sq)
verif("squelette vide → note complète inchangée", texte == FINAL, texte)

# Titres actuels : le numéro à la fin, « Titre (Slide N) » ; les anciens « Diapo N — Titre » restent lus.
verif("titre : numéro à la fin, sans titre géré", squelette.titre_tete(2, "Diapo", 3, "Bilan") == "## Bilan (Slide 3)" and squelette.titre_tete(3, "Page", 4, "") == "### (sans titre) (Page 4)")
verif("tete : les deux écritures", squelette.tete("## Bilan (Slide 3)") == (2, 3) and squelette.tete("### Diapo 12 — Bilan") == (3, 12) and squelette.tete("## Bilan (Page 4)") == (2, 4)
      and squelette.tete("## Bilan (voir slide 3)") is None and squelette.tete("Bilan (Slide 3)") is None)
SQ_N = "# Fusion\n\n## Introduction (Slide 1)\n\n" + BLOC + "\n> un\n\n## Les modes de fusion (Slide 2)\n\n" + BLOC + "\n> deux\n"
FINAL_N = "---\ntype: seance\n---\n\n# Fusion\n\n### Introduction (Slide 1)\n\nTexte un.\n\n### Les modes de fusion (Slide 2)\n\nTexte deux.\n"
n_, g_ = squelette.extraire_notes(SQ_N)
verif("notes lues sous les titres actuels", n_ == {1: ["un"], 2: ["deux"]} and g_ == [], (n_, g_))
for nom, final in (("note complète aux titres actuels", FINAL_N), ("note complète aux anciens titres", FINAL)):
    t_, annotees, non = squelette.fusionner(final, n_, g_)
    verif("fusion : squelette actuel → " + nom, annotees == 2 and not non and t_.index("Texte un.") < t_.index("> un") < t_.index("Texte deux.") < t_.index("> deux"), t_)
t_, annotees, non = squelette.fusionner(FINAL_N, *squelette.extraire_notes(sq2))
verif("fusion : ancien squelette → note complète aux titres actuels", annotees == 1 and not non and t_.index("Texte deux.") < t_.index("le prof insiste"), t_)

print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
