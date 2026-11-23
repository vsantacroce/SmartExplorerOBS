"""Essai du convertisseur PDF/PPTX → Obsidian (chantier 2A) : scripts de programme/skill/scripts."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "programme", "skill", "scripts"))

res = []
def verif(nom, cond, detail=""):
    res.append((nom, bool(cond)))
    print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

# ───────── Tâche 1 : rendu partagé d'un encadré de formule ─────────
import assemble
verif("nom présent", assemble.nom_verifie("Return on  Equity (ROE)", "LE PLAN\n**Return on Equity (ROE)**\nROE = …", "Formule") == "Return on Equity (ROE)")
verif("nom absent → défaut", assemble.nom_verifie("Formule de DuPont", "Return on Equity (ROE)", "Formule") == "Formule")
verif("nom vide → défaut", assemble.nom_verifie(None, "x", "Concept") == "Concept")
verif("nom : casse ignorée, nom nettoyé renvoyé", assemble.nom_verifie("**return on equity**", "Return  on Equity", "F") == "return on equity")
ORIG = "Net Income Sales Assets\nROE = ------- * ------ * ---------\nSales Assets Shareholders' Equity\n640 10'120 3'996\nROE = ---- * ------ * ------ = 22.5%\n10'120 3'996 2'886"
L1 = r"ROE = \frac{\text{Net Income}}{\text{Sales}} \times \frac{\text{Sales}}{\text{Assets}} \times \frac{\text{Assets}}{\text{Shareholders' Equity}}"
L2 = r"ROE = \frac{640}{10'120} \times \frac{10'120}{3'996} \times \frac{3'996}{2'886} = 22.5\%"
verif("lignes et délimiteurs", assemble.latex_lignes("$$" + L1 + "$$\n\n$$" + L2 + "$$") == [L1, L2])
verif("double antislash = saut de ligne", assemble.latex_lignes(r"$a = 1 \\ b = 2$") == ["a = 1", "b = 2"])
verif("latex vide", assemble.latex_lignes(None) == [] and assemble.latex_lignes(" \n ") == [])
verif("fidèle", assemble.latex_fidele([L1, L2], ORIG) == (True, ""))
verif("mot ajouté refusé", assemble.latex_fidele([L1.replace("Net Income", "Net Profit"), L2], ORIG)[0] is False)
verif("nombre oublié refusé", assemble.latex_fidele([L1], ORIG)[0] is False)
verif("nombre oublié : raison", "640" in assemble.latex_fidele([L1], ORIG)[1], assemble.latex_fidele([L1], ORIG)[1])
verif("nombre ajouté refusé", assemble.latex_fidele([L1, L2 + " + 7"], ORIG)[0] is False)
verif("séparateur de milliers toléré", assemble.latex_fidele([L1, L2.replace("10'120", "10{,}120")], ORIG)[0] is True)
verif("virgule ambiguë = milliers si la forme simple existe", assemble.latex_fidele(["x = 10,120"], "x = 10'120")[0] is True)
verif("point ambigu = milliers si la forme simple existe", assemble.latex_fidele(["x = 10.120"], "x = 10120")[0] is True)
verif("point ambigu = décimal sinon", assemble.latex_fidele(["x = 10.120"], "x = 10.120")[0] is True)
verif("décimal différent refusé", assemble.latex_fidele(["x = 10.120"], "x = 10.121")[0] is False)
verif("virgule décimale", assemble.latex_fidele(["x = 22,5"], "x = 22.5")[0] is True)
verif("lettres seules non vérifiées", assemble.latex_fidele(["E_{t} = V r"], "ROE =")[0] is True)
verif("commandes ignorées", assemble.latex_fidele([r"\left( \cdot \right) \%"], "rien %")[0] is True)
verif("casse ignorée pour les mots", assemble.latex_fidele([r"\text{NET income}"], "net Income")[0] is True)
f = {"lisible": True, "latex": L1 + "\n" + L2, "affichage": "bloc", "nom": None}
e, raison = assemble.encadre_formule("Return on Equity (ROE)", f, ORIG)
verif("encadré : LaTeX seul, deux lignes", e == "> [!success] Return on Equity (ROE)\n> $$" + L1 + "$$\n> $$" + L2 + "$$" and raison == "", (e, raison))
verif("texte d'origine absent de l'encadré", "-------" not in e)
verif("en ligne", assemble.encadre_formule("F", {"lisible": True, "latex": "x = 2", "affichage": "ligne"}, "x = 2")[0] == "> [!success] F\n> $x = 2$")
verif("non lisible sans capture", assemble.encadre_formule("F", {"lisible": False, "latex": None}, "abc")[0] is None)
verif("agent absent sans capture", assemble.encadre_formule("F", None, "abc")[0] is None)
verif("non lisible avec capture", assemble.encadre_formule("F", {"lisible": False, "latex": None}, "abc", "C_formule_p19_f01.png")[0] == "> [!success] F\n> ![[C_formule_p19_f01.png]]")
verif("infidèle : raison donnée", "Profit" in assemble.encadre_formule("F", {"lisible": True, "latex": r"ROE = \text{Net Profit}"}, "ROE = Net Income")[1])
verif("infidèle avec capture", assemble.encadre_formule("F", {"lisible": True, "latex": r"ROE = \text{Net Profit}"}, "ROE = Net Income", "c.png")[0] == "> [!success] F\n> ![[c.png]]")

# ───────── Tâche 1, correctifs : garde-fou renforcé ─────────
F = assemble.latex_fidele
verif("I1 original vide", F(["V=E+D"], "")[0] is False and "vide" in F(["V=E+D"], "")[1])
verif("I1 original None / traits seuls", F(["V=E"], None)[0] is False and F(["V=E"], "-----")[0] is False)
verif("I2 \\log ajouté refusé", F([r"y = \log x"], "y = x")[0] is False)
verif("I2 \\log présent accepté", F([r"y = \log x"], "y = log x")[0] is True)
verif("I2 \\sqrt sans racine refusé", F([r"y = \sqrt{x}"], "y = x")[0] is False)
verif("I2 \\sqrt avec √ accepté", F([r"prix = \sqrt{x}"], "prix = √x")[0] is True)
verif("I2 \\sum refusé puis accepté", F([r"total = \sum x"], "total = x")[0] is False and F([r"total = \sum x"], "total = ∑ x")[0] is True)
verif("I2 \\max refusé", F([r"y = \max x"], "y = x")[0] is False)
verif("I2 commande inconnue", "non vérifiable" in F([r"y = \foo x"], "y = foo x")[1], F([r"y = \foo x"], "y = foo x"))
verif("I2 \\{ refusé", F([r"y = \{x"], "y = x")[0] is False)
verif("I2 grec : lettre ou nom", F([r"\beta = 2"], "β = 2")[0] is True and F([r"\beta = 2"], "Beta = 2")[0] is True and F([r"\beta = 2"], "x = 2")[0] is False)
verif("I2 \\Delta", F([r"\Delta x = 2"], "Δ x = 2")[0] is True and F([r"\Delta x = 2"], "x = 2")[0] is False)
verif("I3 exposants", F(["x^{2} = 4"], "x² = 4")[0] is True and F(["x = 4"], "x² = 4")[0] is False and F(["x_{1} = 4"], "x₁ = 4")[0] is True)
verif("I4 % oublié", F(["x = 22.5"], "x = 22.5%")[0] is False)
verif("I4 % ajouté", F([r"x = 22.5\%"], "x = 22.5")[0] is False)
verif("I5 virgule/point échangés", F(["x = 1.500"], "x = 1,500")[0] is False and F(["x = 1,500"], "x = 1.500")[0] is False)
verif("I5 forme simple acceptée", F(["x = 1500"], "x = 1,500")[0] is True and F(["x = 1'500"], "x = 1,500")[0] is True and F([r"x = 1{,}500"], "x = 1,500")[0] is True)
verif("I5 même écriture", F(["x = 1,500"], "x = 1,500")[0] is True)
verif("multi-ensemble : nombre en trop", "(LaTeX 2, document 1)" in F(["x = 640 + 640"], "x = 640 +")[1], F(["x = 640 + 640"], "x = 640 +"))
verif("multi-ensemble : nombre en moins", F(["x = 640"], "x = 640 640")[0] is False)
verif("+ différents", F(["rate = tax + fee"], "rate = tax fee")[0] is False and "signes" in F(["rate = tax + fee"], "rate = tax fee")[1])
verif("= différents", F(["rate = tax"], "rate tax")[0] is False)
verif("traits et * non comptés", F(["rate = tax"], "rate = tax\n-----\n*")[0] is True)
verif("M1 f invalide", assemble.encadre_formule("F", "abc", "abc")[0] is None and assemble.encadre_formule("F", {"lisible": True, "latex": 5}, "abc")[0] is None
      and assemble.encadre_formule("F", {"lisible": True, "latex": ["a"]}, "abc")[1] != "")
verif("M2 nom vide", assemble.encadre_formule(None, {"lisible": True, "latex": "x = 2"}, "x = 2")[0] == "> [!success] Formule\n> $$x = 2$$"
      and assemble.encadre_formule("  ", {"lisible": True, "latex": "x = 2"}, "x = 2")[0].startswith("> [!success] Formule\n"))

ok = sum(1 for _, c in res if c)
print(f"\nOK {ok}/{len(res)}")
sys.exit(0 if ok == len(res) else 1)
