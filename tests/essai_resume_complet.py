"""Résumé complet (résumé par partie, concepts, formules) et squelette placé d'office. Tourne partout.
    python tests/essai_resume_complet.py <racine du dépôt>"""
import json, os, sys, tempfile
import fitz
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import commun, placer, relais, resumer

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

# ───── résumé : validation et rendu ─────
MD = "---\ntype: document\n---\n\n### Diapo 1 — Introduction\n\nLa fusion réunit deux sociétés en une seule entité juridique.\n\n### Diapo 2 — Modes\n\nL'absorption est le cas le plus fréquent en pratique.\n"
src = [s["source"] for s in resumer.sections(MD)]
brut = {"nature": "cours", "question": "Q ?", "idee_centrale": "I.", "deroule": ["Introduction", "Modes"],
        "resume_parties": [{"partie": "Introduction", "texte": " La fusion réunit deux sociétés.\nElle crée une seule entité. ", "source": src[0]},
                           {"partie": "Modes", "texte": "L'absorption domine.", "source": "source inventée"},
                           {"partie": "", "texte": "sans titre"}, {"partie": "Vide", "texte": " "}, "pas un objet"],
        "points_cles": [{"texte": "La fusion réunit.", "source": src[0]}], "liens": []}
c, rejets = resumer.valider(json.dumps(brut), MD)
verif("parties gardées, texte nettoyé, source inconnue retirée (pas rejetée)", c["resume_parties"] == [
    {"partie": "Introduction", "texte": c["resume_parties"][0]["texte"], "source": src[0]}, {"partie": "Modes", "texte": "L'absorption domine.", "source": ""}]
    and "\n" not in resumer._une_ligne(c["resume_parties"][0]["texte"]), c["resume_parties"])
verif("parties vides rejetées et notées", sum(1 for r in rejets if r.startswith("résumé de partie vide")) == 3, rejets)
c0, _ = resumer.valider(json.dumps({k: v for k, v in brut.items() if k != "resume_parties"}), MD)
verif("ancienne réponse sans résumé par partie : acceptée", c0["resume_parties"] == [])
trop, rj = resumer.valider(json.dumps(dict(brut, resume_parties=[{"partie": f"P{i}", "texte": "t"} for i in range(25)])), MD)
verif("plafond du nombre de parties", len(trop["resume_parties"]) == resumer.PARTIES_MAX and any("au-delà" in r for r in rj))

p = resumer.partie_resume(c, "pret", notions=["Fusion", "Absorption", "Fusion", " "], formules=["Rapport d'échange"])
verif("rendu : résumé par partie, concepts et formules entre le déroulé et les points clés",
      "> **Déroulé :**\n> - Introduction\n> - Modes\n> **Résumé par partie :**\n> - **Introduction** — " in p
      and f"({src[0]})\n> - **Modes** — L'absorption domine.\n> **Concepts :** Fusion · Absorption — détail dans la partie Notions\n"
          "> **Formules :** Rapport d'échange — détail dans la partie Formules\n> **Points clés :**" in p, p)
verif("rendu : sans notion ni formule, pas de ligne vide", "Concepts" not in resumer.partie_resume(c, "pret") and "Formules :" not in resumer.partie_resume(c, "pret"))
p0 = resumer.partie_resume(c0, "pret", notions=["Fusion"], formules=["F"])
verif("rendu d'un ancien résumé : inchangé (ni résumé par partie, ni concepts, ni formules)",
      "Résumé par partie" not in p0 and "Concepts" not in p0 and "> **Déroulé :**\n> - Introduction\n> - Modes\n> **Points clés :**" in p0, p0)
verif("un lien écrit par l'IA dans une partie ne lie rien", "[[" not in resumer.partie_resume({"resume_parties": [{"partie": "[[A]]", "texte": "voir [[B]]", "source": ""}]}, "pret"))
verif("la consigne demande le résumé par partie", "resume_parties" in resumer._FORMAT and "resume_parties" in resumer._REGLES)
verif("modèle du résumé par défaut : opus", 'or "opus"' in open(os.path.join(sys.argv[1], "programme", "resumer.py"), encoding="utf-8").read())

# ───── squelette placé d'office ─────
base = tempfile.mkdtemp()
vault, arrivee = os.path.join(base, "Vault"), os.path.join(base, "Arrivée")
os.makedirs(os.path.join(vault, "MAS1_Cours")); os.makedirs(arrivee)
cfg = {"vault": vault, "arrivee": arrivee, "dossier_depot": "SmartExplorer", "exclusions_cours": []}
doc = fitz.open()
for t in ("Introduction", "Suite"):
    pg = doc.new_page(width=960, height=540); pg.insert_text((60, 90), t, fontsize=36)

def recevoir(ident, cours):
    os.makedirs(os.path.join(arrivee, ident, "source"), exist_ok=True)
    pdf = os.path.join(arrivee, ident, "source", "f.pdf"); doc.save(pdf)
    texte, _, lib = __import__("squelette").creer(pdf, ident, "Fusion", None)
    open(commun.dossier(cfg, ident, "squelette.md"), "w", encoding="utf-8").write(texte)
    fiche = {"id": ident, "etat": "recu", "type": "pdf", "cours_propose": cours, "date_proposee": "11.12.2026", "seance_proposee": "7",
             "squelette": {"etat": "pret", "nom_propose": "Fusion", "libelle": lib}}
    commun.ecrire_fiche(cfg, fiche)
    return fiche

f1 = recevoir("20261211-100000-aaaa", "MAS1_Cours")
verif("cours connu : squelette placé sans clic", relais.squelette_auto(cfg, f1, ouvrir=False) is True)
note = os.path.join(vault, "SmartExplorer", "Fusion.md")
t = open(note, encoding="utf-8").read() if os.path.isfile(note) else ""
verif("note dans le coffre, avec cours, date et séance proposés, bloc Mes notes", 'cours: "MAS1_Cours"' in t and 'date_seance: "11.12.2026"' in t
      and 'seance: "7"' in t and "> [!mes-notes] ✍️ Mes notes" in t and 'nature: "squelette"' in t, t[:400])
verif("fiche : squelette placé", commun.lire_fiche(cfg, f1["id"])["squelette"]["etat"] == "place")
f2 = recevoir("20261211-100100-bbbb", "MAS1_Cours")
verif("nom déjà pris : pas de placement d'office, squelette toujours à placer à la main", relais.squelette_auto(cfg, f2, ouvrir=False) is False
      and commun.lire_fiche(cfg, f2["id"])["squelette"]["etat"] == "pret" and open(note, encoding="utf-8").read() == t)
f3 = recevoir("20261211-100200-cccc", None)
verif("cours inconnu : rien", relais.squelette_auto(cfg, f3, ouvrir=False) is False)
f4 = recevoir("20261211-100300-dddd", "MAS1_Cours")
verif("réglage squelette_auto à faux : rien", relais.squelette_auto(dict(cfg, squelette_auto=False), f4, ouvrir=False) is False)
# Titres actuels « Titre (Slide N) » : mêmes sections que les anciens « Diapo N — Titre ».
S_N = resumer.sections("---\ntype: document\n---\n\n### Introduction (Slide 1)\n\nTexte.\n\n### (sans titre) (Slide 2)\n\nSuite.\n\n### Diapo 3 — Ancien\n\nFin.\n")
verif("sections : titres de diapositive dans les deux écritures", [(x["source"], x["numero"], x["titre"]) for x in S_N] == [("diapo 1", 1, "Introduction"), ("diapo 2", 2, "(sans titre)"), ("diapo 3", 3, "Ancien")], S_N)

print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
