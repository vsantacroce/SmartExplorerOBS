"""Parties du bas de la leçon (Formules, Notions, Résumé) : lecture de la note, ancres, format exact.

Usage : python -W error tests/essai_resume.py .      (depuis la racine du dépôt)
"""
import os, re, sys

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, "..")
sys.path.insert(0, os.path.join(os.path.abspath(SRC), "programme"))
import resumer  # noqa: E402

res = []


def verif(nom, cond, detail=""):
    res.append(bool(cond))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))


# ───────────── fixtures ─────────────
DIAPOS = """---
type: document
titre: "Séance 10"
---

### Diapo 17 — PLANS FINANCIERS : LE CYCLE DE RENTABILITE

![[CSP_slide17.png]]

- **Rendement des fonds propres (ROE)**

> [!info] ROE
> **ROE = bénéfice net / fonds propres, dépend :**
>   - Rendement des ventes (return on sales)
>   - Ratio d’endettement

### Diapo 18 — LE PLAN (CYCLE) DE RENTABILITE

![[CSP_slide18.png]]

![[CSP_formule_p18_1.png]]

> [!abstract]- Graphiques et tableaux
> | a | b |
> | --- | --- |
> | 1 | 2 |

### Diapo 19 — LE PLAN (CYCLE) DE RENTABILITE

**Return on Equity (ROE)**

> [!success] Return on Equity (ROE)
> $$\\text{ROE} = \\frac{\\text{Net Income}}{\\text{Sales}}$$
> $$\\text{ROE} = 22.5\\%$$

Texte après la formule.
"""

DOCUMENT = """---
type: document
---

Avant-propos du document.

# Introduction

Texte d'introduction.

## Méthode

> [!success] Formule
> ![[X_formule_p2_1.png]]

> [!note]- Notes de l'orateur
> rien

## Conclusion

> [!quote] Note manuscrite
> à revoir
"""

VIDE = """### Diapo 1 — Titre

Rien de spécial.
"""

ANCRE = re.compile(r"^\^(formule|notion)-\d+$")


def corps_sans_ajouts(md):
    """Texte de la leçon sans les parties du bas ni les lignes d'ancre (et la ligne vide posée avant)."""
    md = md.split("%% smartexplorer:formules %%")[0]
    lignes = md.split("\n")
    garde = []
    for i, l in enumerate(lignes):
        if ANCRE.match(l):
            if garde and garde[-1] == "":
                garde.pop()
            continue
        garde.append(l)
    return "\n".join(garde).rstrip("\n")


# ───────────── sections ─────────────
s = resumer.sections(DIAPOS)
verif("sections diapositives : 3 sections", [x["source"] for x in s] == ["diapo 17", "diapo 18", "diapo 19"],
      [x["source"] for x in s])
verif("section diapo : numéro et titre", s[2]["numero"] == 19 and s[2]["titre"] == "LE PLAN (CYCLE) DE RENTABILITE", s[2])
lignes_d = DIAPOS.split("\n")
verif("section diapo : début sur le titre", lignes_d[s[0]["debut"]].startswith("### Diapo 17") and s[0]["fin"] == s[1]["debut"],
      s[0])
s = resumer.sections(DOCUMENT)
verif("sections document", [x["source"] for x in s] ==
      ["section « début du document »", "section « Introduction »", "section « Méthode »", "section « Conclusion »"],
      [x["source"] for x in s])
verif("section document : numéro absent", all(x["numero"] is None for x in s))

# ───────────── encadrés ─────────────
e = resumer.encadres(DIAPOS)
verif("encadrés diapositives : notion puis formule", [(x["type"], x["nom"], x["source"]) for x in e] ==
      [("notion", "ROE", "diapo 17"), ("formule", "Return on Equity (ROE)", "diapo 19")], e)
verif("encadré formule : lignes LaTeX identiques", e[1]["lignes"] ==
      ["> $$\\text{ROE} = \\frac{\\text{Net Income}}{\\text{Sales}}$$", "> $$\\text{ROE} = 22.5\\%$$"], e[1]["lignes"])
verif("encadré : ligne du titre", lignes_d[e[1]["ligne"]] == "> [!success] Return on Equity (ROE)")
e_doc = resumer.encadres(DOCUMENT)
verif("encadrés document : seule la formule (capture), section Méthode",
      [(x["type"], x["nom"], x["source"], x["lignes"]) for x in e_doc] ==
      [("formule", "Formule", "section « Méthode »", ["> ![[X_formule_p2_1.png]]"])], e_doc)

# ───────────── ancres ─────────────
avec = resumer.poser_ancres(DIAPOS, e)
verif("ancre de notion posée", "> [!info] ROE\n> **ROE = bénéfice net / fonds propres, dépend :**\n>   - Rendement des ventes "
      "(return on sales)\n>   - Ratio d’endettement\n\n^notion-1\n\n### Diapo 18" in avec)
verif("ancre de formule posée", "> $$\\text{ROE} = 22.5\\%$$\n\n^formule-1\n\nTexte après" in avec)
verif("ancres posées une seule fois", avec.count("^formule-") == 1 and avec.count("^notion-") == 1)
deux = resumer.poser_ancres(avec, resumer.encadres(avec))
verif("idempotence des ancres", deux == avec)
verif("corps inchangé hormis les ancres", corps_sans_ajouts(avec) == DIAPOS.rstrip("\n"))
doc_anc = resumer.poser_ancres(DOCUMENT, e_doc)
verif("ancre document", "> ![[X_formule_p2_1.png]]\n\n^formule-1\n\n> [!note]-" in doc_anc)

# ───────────── parties ─────────────
e2 = resumer.encadres(avec)
pf = resumer.partie_formules(e2)
attendu_f = ("%% smartexplorer:formules %%\n"
             "## Formules\n"
             "> [!success] Return on Equity (ROE) — diapo 19\n"
             "> $$\\text{ROE} = \\frac{\\text{Net Income}}{\\text{Sales}}$$\n"
             "> $$\\text{ROE} = 22.5\\%$$\n"
             "> [[#^formule-1|→ dans la leçon]]")
verif("partie Formules au format exact", pf == attendu_f, pf)
pn = resumer.partie_notions(e2)
attendu_n = ("%% smartexplorer:notions %%\n"
             "## Notions\n"
             "> [!info] ROE — diapo 17\n"
             "> **ROE = bénéfice net / fonds propres, dépend :**\n"
             ">   - Rendement des ventes (return on sales)\n"
             ">   - Ratio d’endettement\n"
             "> [[#^notion-1|→ dans la leçon]]")
verif("partie Notions au format exact", pn == attendu_n, pn)
pf_doc = resumer.partie_formules(resumer.encadres(doc_anc))
verif("partie Formules document : capture recopiée",
      pf_doc == "%% smartexplorer:formules %%\n## Formules\n> [!success] Formule — section « Méthode »\n"
                "> ![[X_formule_p2_1.png]]\n> [[#^formule-1|→ dans la leçon]]", pf_doc)

# plusieurs formules : séparées par une ligne vide, numérotées dans l'ordre
DEUX_F = DIAPOS + "\n### Diapo 20 — Suite\n\n> [!success] Formule\n> $$a=b$$\n"
e3 = resumer.encadres(DEUX_F)
a3 = resumer.poser_ancres(DEUX_F, e3)
pf3 = resumer.partie_formules(resumer.encadres(a3))
verif("deux formules : numérotation et séparation",
      "> [[#^formule-1|→ dans la leçon]]\n\n> [!success] Formule — diapo 20\n> $$a=b$$\n> [[#^formule-2|→ dans la leçon]]" in pf3,
      pf3)
verif("deux formules : ancre en fin de note", a3.endswith("> $$a=b$$\n\n^formule-2\n"), a3[-60:])

# note sans encadré
ev = resumer.encadres(VIDE)
verif("note sans encadré : Formules",
      resumer.partie_formules(ev) == "%% smartexplorer:formules %%\n## Formules\nAucune formule dans cette leçon.")
verif("note sans encadré : Notions",
      resumer.partie_notions(ev) == "%% smartexplorer:notions %%\n## Notions\nAucune notion définie dans cette leçon.")
verif("note sans encadré : ancres inchangées", resumer.poser_ancres(VIDE, ev) == VIDE)

# nom avec ] et |
BIZARRE = "### Diapo 3 — Test\n\n> [!success] Coût [moyen] | pondéré\n> $$x$$\n"
eb = resumer.encadres(BIZARRE)
pb = resumer.partie_formules(resumer.encadres(resumer.poser_ancres(BIZARRE, eb)))
lb = pb.split("\n")
verif("nom avec ] et | : une seule ligne de titre, lien intact",
      lb[2] == "> [!success] Coût [moyen] | pondéré — diapo 3" and lb[3] == "> $$x$$"
      and lb[4] == "> [[#^formule-1|→ dans la leçon]]" and len(lb) == 5, pb)

# notions ajoutées (Task 2 fournira ces entrées vérifiées)
pa = resumer.partie_notions(e2, [{"nom": "Plan\nfinancier", "definition": "L’expression quantitative.\nSuite.",
                                  "source": "diapo 4"}])
verif("notion ajoutée : titre sur une ligne, définition citée",
      pa.endswith("> [[#^notion-1|→ dans la leçon]]\n\n> [!info] Plan financier — diapo 4\n> L’expression quantitative.\n> Suite."),
      pa)

# ───────────── écriture des parties ─────────────
resume = "%% smartexplorer:resume %%\n## Résumé\n> [!abstract] Résumé de la leçon\n> **Repères :** à compléter à l'envoi"
note = resumer.ecrire_parties(avec, pf, pn, resume)
verif("parties à la fin, dans l'ordre, séparées par une ligne vide",
      note == avec.rstrip("\n") + "\n\n" + pf + "\n\n" + pn + "\n\n" + resume + "\n", note[-400:])
verif("note : un seul saut de ligne final", note.endswith("\n") and not note.endswith("\n\n"))
note2 = resumer.ecrire_parties(note, pf, pn, resume)
verif("réécriture : parties remplacées, pas doublées", note2 == note and note2.count("%% smartexplorer:formules %%") == 1)
verif("après écriture : encadrés des parties ignorés", len(resumer.encadres(note)) == 2)
verif("après écriture : ancres toujours idempotentes", resumer.poser_ancres(note, resumer.encadres(note)) == note)
verif("après écriture : corps de la leçon inchangé", corps_sans_ajouts(note) == DIAPOS.rstrip("\n"))
verif("sections ignorent les parties du bas", [x["source"] for x in resumer.sections(note)] == ["diapo 17", "diapo 18", "diapo 19"])

# ───────────── correctifs (relecture 1) ─────────────
# I1 : une ancre déjà numérotée n'est jamais attribuée deux fois
DEJA = "### Diapo 1 — A\n\n> [!info] A\n> déf A\n\n^notion-2\n\n### Diapo 2 — B\n\n> [!info] B\n> déf B\n"
ed = resumer.encadres(DEJA)
verif("ancre existante gardée, nouvelle = plus petit numéro libre",
      [(x["nom"], x["ancre"]) for x in ed] == [("A", "notion-2"), ("B", "notion-1")], ed)
ad = resumer.poser_ancres(DEJA, ed)
verif("pas d'identifiant de bloc en double", ad.count("^notion-2") == 1 and ad.count("^notion-1") == 1
      and "> déf B\n\n^notion-1\n" in ad, ad)
pd = resumer.partie_notions(resumer.encadres(ad))
verif("liens vers la bonne ancre", "> déf A\n> [[#^notion-2|" in pd and "> déf B\n> [[#^notion-1|" in pd, pd)
verif("ancres existantes : second passage identique", resumer.poser_ancres(ad, resumer.encadres(ad)) == ad)
TROIS = "> [!success] X\n> $$x$$\n\n^formule-1\n\n> [!success] Y\n> $$y$$\n\n> [!success] Z\n> $$z$$\n\n^formule-3\n"
verif("numéros libres en trou", [x["ancre"] for x in resumer.encadres(TROIS)] == ["formule-1", "formule-2", "formule-3"])

# M1 : note en CRLF, aucune fin de ligne mélangée
CRLF = DIAPOS.replace("\n", "\r\n")
ec = resumer.encadres(CRLF)
ac = resumer.poser_ancres(CRLF, ec)
nc = resumer.ecrire_parties(ac, resumer.partie_formules(resumer.encadres(ac)),
                            resumer.partie_notions(resumer.encadres(ac)), resume)


def lf_seuls(t):
    return t.count("\n") - t.count("\r\n")


verif("CRLF : aucune fin de ligne LF seule", lf_seuls(ac) == 0 and lf_seuls(nc) == 0 and nc.endswith("\r\n")
      and not nc.endswith("\r\n\r\n"), (lf_seuls(ac), lf_seuls(nc)))
verif("CRLF : même texte que la note LF, en CRLF", nc == note.replace("\n", "\r\n"))
verif("CRLF : idempotence", resumer.poser_ancres(nc, resumer.encadres(nc)) == nc
      and resumer.ecrire_parties(nc, resumer.partie_formules(resumer.encadres(nc)),
                                 resumer.partie_notions(resumer.encadres(nc)), resume) == nc)
verif("CRLF : aucun \\r dans les lignes recopiées", all(not l.endswith("\r") for x in ec for l in x["lignes"]))
SANS_FIN = "### Diapo 1 — T\r\n\r\n> [!success] F\r\n> $$f$$"
asf = resumer.poser_ancres(SANS_FIN, resumer.encadres(SANS_FIN))
verif("CRLF : encadré en dernière ligne sans fin de ligne", asf == SANS_FIN + "\r\n\r\n^formule-1", repr(asf))

# M2 : type d'encadré sans casse, ligne d'origine intacte
MAJ = "### Diapo 2 — M\n\n> [!INFO]- Marge\n> déf\n\n> [!Success] Taux\n> $$t$$\n"
em = resumer.encadres(MAJ)
verif("encadrés en majuscules reconnus", [(x["type"], x["nom"]) for x in em] == [("notion", "Marge"), ("formule", "Taux")], em)
am = resumer.poser_ancres(MAJ, em)
verif("encadrés en majuscules : lignes d'origine intactes", "> [!INFO]- Marge\n> déf\n\n^notion-1\n" in am
      and "> [!Success] Taux\n> $$t$$\n\n^formule-1\n" in am, am)

# M3 : ligne non vide juste après l'encadré → pas d'ancre, pas de lien
PARESSE = "### Diapo 3 — P\n\n> [!info] Paresse\n> déf\nsuite paresseuse\n\n> [!success] Bloc\n> $$b$$\n^autre-id\n"
ep = resumer.encadres(PARESSE)
verif("ligne de continuation / autre id : pas d'ancre", [x["ancre"] for x in ep] == [None, None], ep)
verif("ligne de continuation / autre id : note inchangée", resumer.poser_ancres(PARESSE, ep) == PARESSE)
verif("entrée sans lien (notion)", resumer.partie_notions(ep) ==
      "%% smartexplorer:notions %%\n## Notions\n> [!info] Paresse — diapo 3\n> déf")
verif("entrée sans lien (formule)", resumer.partie_formules(ep) ==
      "%% smartexplorer:formules %%\n## Formules\n> [!success] Bloc — diapo 3\n> $$b$$")
COLLEE = "> [!info] C\n> déf\n^notion-4\n"
verif("ancre collée sous l'encadré : gardée", [(x["ancre"], x["ancre_existante"]) for x in resumer.encadres(COLLEE)]
      == [("notion-4", True)] and resumer.poser_ancres(COLLEE, resumer.encadres(COLLEE)) == COLLEE)

# ═════════════ Tâche 2 : résumé par l'IA ═════════════
# ───────────── texte pour l'IA, morceaux ─────────────
tia = resumer.texte_pour_ia(note)
verif("texte pour l'IA : sans en-tête, images ni parties du bas",
      "titre:" not in tia and "![[" not in tia and "smartexplorer" not in tia and tia.startswith("### Diapo 17")
      and "> $$\\text{ROE} = 22.5\\%$$" in tia, tia[:200])
verif("texte pour l'IA : CRLF ramené à LF", resumer.texte_pour_ia(nc) == tia)
verif("morceaux : note courte → un seul", resumer.morceaux(note) == [tia])


def section_longue(k, taille):
    corps, j = [f"# Partie {k}", ""], 0
    while len("\n".join(corps)) < taille:
        corps += [f"Phrase {j} de la partie {k}, recopiée mot pour mot depuis le document source.", ""]
        j += 1
    return "\n".join(corps)


LONG = "---\ntype: document\n---\n\n" + "\n".join(section_longue(k, 21650) for k in range(1, 7)) + "\n"
tl = resumer.texte_pour_ia(LONG)
ml = resumer.morceaux(LONG)
verif("note longue : ~130'000 caractères", 129000 <= len(tl) <= 131500, len(tl))
verif("note longue : 3 morceaux de 60'000 au plus", len(ml) == 3 and all(len(m) <= 60000 for m in ml), [len(m) for m in ml])
verif("note longue : aucune section coupée", "\n".join(ml) == tl and all(m.startswith("# Partie") for m in ml)
      and all(sum(f"# Partie {k}\n" in m for m in ml) == 1 for k in range(1, 7)))
GEANT = section_longue("géante", 150000)
mg = resumer.morceaux(GEANT)
paras = [p for p in GEANT.split("\n") if p.startswith("Phrase")]
verif("section seule trop longue : coupée aux lignes vides, titre repris",
      len(mg) == 3 and all(len(m) <= 60000 and m.startswith("# Partie géante\n\n") for m in mg)
      and sum(m.count("\nPhrase ") for m in mg) == len(paras)
      and all(p in "\n".join(mg).split("\n") for p in paras[:: 97]), [len(m) for m in mg])

# ───────────── consignes ─────────────
c2 = resumer.consigne_resume("### Diapo 1 — A\n\nTexte.", ["diapo 1", "section « Méthode »"])
verif("consigne : repère, sources exactes, règles",
      c2.startswith("RÉSUMÉ DE CONTENU\n") and "SOURCES AUTORISÉES\n- diapo 1\n- section « Méthode »\nFIN DES SOURCES" in c2
      and "citations exactes, copiées sans changer un mot" in c2 and "3 à 7 points clés" in c2
      and "N'invente rien" in c2 and "TEXTE DE LA LEÇON\n<<<\n### Diapo 1 — A\n\nTexte.\n>>>" in c2
      and all(f'"{k}"' in c2 for k in ("nature", "question", "idee_centrale", "deroule", "points_cles", "liens",
                                         "notions", "synonymes_proposes", "sujets", "structure_annoncee", "position",
                                         "divergences", "exemples", "definition")))
cs = resumer.consigne_synthese([{"question": "Q1"}], ["diapo 1"])
verif("consigne de synthèse : repère, partiels, sources", cs.startswith("RÉSUMÉ DE CONTENU — SYNTHÈSE\n")
      and '"question": "Q1"' in cs and "- diapo 1\nFIN DES SOURCES" in cs and "3 à 7 points clés" in cs)

# ───────────── valider ─────────────
import json  # noqa: E402

REPONSE = {
    "nature": "roman", "question": " Comment ? ", "idee_centrale": "Le ROE.", "deroule": ["A", "", "B"],
    "points_cles": [{"texte": "Le ROE dépend des ventes.", "source": "diapo 17"},
                    {"texte": "Point inventé.", "source": "diapo 99"},
                    {"texte": "Graphiques.", "source": "diapo 18"}],
    "notions": [
        {"nom": "Phrase finale", "definition": "Texte après la formule.", "source": "diapo 19",
         "exemples": [{"texte": "ROE = bénéfice net / fonds propres", "source": "diapo 17"},
                      {"texte": "exemple inventé de toutes pièces", "source": "diapo 17"}]},
        {"nom": "Mot changé", "definition": "Texte avant la formule.", "source": "diapo 19"},
        {"nom": "Mauvaise source", "definition": "Texte après la formule.", "source": "diapo 17"},
        {"nom": "Endettement", "definition": "(return on sales)\nRatio d'endettement", "source": "diapo 17"},
        {"nom": "Trop court", "definition": "Ratio d’endettement", "source": "diapo 17"},
        {"nom": "roe", "definition": "Rendement des ventes (return on sales)", "source": "diapo 17"},
        {"nom": "Emphase", "definition": "**Rendement des fonds propres (ROE)**", "source": "diapo 17"},
    ],
}
cv, rj = resumer.valider("Voici :\n```json\n" + json.dumps(REPONSE, ensure_ascii=False) + "\n```\nFin.", DIAPOS)
verif("valider : JSON dans un bloc ```json accepté", isinstance(cv, dict))
verif("valider : nature inconnue → autre", cv["nature"] == "autre")
verif("valider : listes absentes → []", all(cv[k] == [] for k in ("liens", "synonymes_proposes", "sujets",
                                                                   "structure_annoncee", "divergences")))
verif("valider : textes nettoyés", cv["question"] == "Comment ?" and cv["deroule"] == ["A", "B"] and cv["position"] == "")
verif("valider : point clé sur diapo 99 rejeté, les autres gardés",
      [p["source"] for p in cv["points_cles"]] == ["diapo 17", "diapo 18"], cv["points_cles"])
noms_v = [n["nom"] for n in cv["notions"]]
verif("valider : citation exacte gardée (apostrophe, retour à la ligne, emphase normalisés)",
      noms_v == ["Phrase finale", "Endettement", "Emphase"], noms_v)
verif("valider : citation gardée telle quelle", cv["notions"][1]["definition"] == "(return on sales)\nRatio d'endettement")
verif("valider : exemple inventé retiré, exemple exact gardé",
      cv["notions"][0]["exemples"] == [{"texte": "ROE = bénéfice net / fonds propres", "source": "diapo 17"}],
      cv["notions"][0]["exemples"])
raisons = "\n".join(rj)
verif("valider : rejets motivés", len(rj) == 6 and "point clé : source inconnue (diapo 99)\tPoint inventé." in rj
      and "citation absente de diapo 19\tTexte avant la formule." in raisons
      and "citation absente de diapo 17\tTexte après la formule." in raisons
      and "citation trop courte" in raisons and "notion déjà présente (encadré)\troe" in rj
      and "exemple de « Phrase finale » : citation absente de diapo 17" in raisons, rj)
try:
    resumer.valider("Désolé, je ne peux pas.", DIAPOS)
    verif("valider : pas de JSON → ValueError", False)
except ValueError:
    verif("valider : pas de JSON → ValueError", True)
cd_, rd_ = resumer.valider(json.dumps({"points_cles": [{"texte": "Méthode exposée.", "source": "section « Méthode »"}]}),
                           DOCUMENT)
verif("valider : source de section (mode document)", cd_["points_cles"] == [{"texte": "Méthode exposée.",
                                                                             "source": "section « Méthode »"}] and not rd_)

# ───────────── partie Résumé ─────────────
pr = resumer.partie_resume({"question": "Comment financer la croissance ?", "idee_centrale": "Le ROE.",
                            "deroule": ["Cycle de rentabilité", "Plan"],
                            "points_cles": [{"texte": "Le ROE dépend des ventes.", "source": "diapo 17"},
                                            {"texte": "Méthode.", "source": "section « Méthode »"}],
                            "liens": []}, "pret")
verif("partie Résumé prête au format exact", pr ==
      "%% smartexplorer:resume %%\n## Résumé\n> [!abstract] Résumé de la leçon\n"
      "> **Repères :** à compléter à l'envoi\n"
      "> **Question traitée :** Comment financer la croissance ?\n"
      "> **Idée centrale :** Le ROE.\n"
      "> **Déroulé :**\n> - Cycle de rentabilité\n> - Plan\n"
      "> **Points clés :**\n> - Le ROE dépend des ventes. (diapo 17)\n> - Méthode. (section « Méthode »)\n"
      "> **Liens :** —", pr)
verif("partie Résumé en erreur", resumer.partie_resume(None, "erreur", "Claude Code a échoué (code 1)") ==
      "%% smartexplorer:resume %%\n## Résumé\n> [!abstract] Résumé de la leçon\n"
      "> **Repères :** à compléter à l'envoi\n> Résumé indisponible : Claude Code a échoué (code 1)")
verif("partie Résumé non attendue", resumer.partie_resume(None, "non_attendu") ==
      "%% smartexplorer:resume %%\n## Résumé\n> [!abstract] Résumé de la leçon\n"
      "> **Repères :** à compléter à l'envoi\n> Résumé non attendu")

print(f"\nBilan : OK {sum(res)}/{len(res)}")
sys.exit(0 if all(res) else 1)
