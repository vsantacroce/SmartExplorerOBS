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
verif("virgule décimale", assemble.latex_fidele(["x = 22,5"], "x = 22,5")[0] is True)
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
verif("I2 grec : lettre ou nom", F([r"\beta = 2"], "β = 2")[0] is True and F([r"\beta = 2"], "beta = 2")[0] is True and F([r"\beta = 2"], "x = 2")[0] is False)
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

# ───────── Tâche 1, correctifs tour 2 : relations, %, virgule décimale, grec, moins ─────────
verif("N1 \\leq contre ≥ refusé", F([r"rate = a \leq b"], "rate = a ≥ b")[0] is False)
verif("N1 \\leq avec ≤ ou <= accepté", F([r"rate = a \leq b"], "rate = a ≤ b")[0] is True and F([r"rate \leq b"], "rate <= b")[0] is True)
verif("N1 \\geq / \\neq / \\approx", F([r"rate \geq b"], "rate >= b")[0] is True and F([r"rate \neq b"], "rate = b")[0] is False
      and F([r"rate \neq b"], "rate ≠ b")[0] is True and F([r"rate \approx b"], "rate = b")[0] is False and F([r"rate \approx b"], "rate ≈ b")[0] is True)
verif("N1 \\pm \\div \\to \\Rightarrow", F([r"rate \pm b"], "rate ± b")[0] is True and F([r"rate \pm b"], "rate b")[0] is False
      and F([r"rate \div b"], "rate b")[0] is False and F([r"rate \to b"], "rate -> b")[0] is True and F([r"rate \to b"], "rate b")[0] is False
      and F([r"rate \Rightarrow b"], "rate => b")[0] is True and F([r"rate \Rightarrow b"], "rate b")[0] is False)
verif("N1 < et > nus", F(["rate < tax"], "rate < tax")[0] is True and F(["rate < tax"], "rate > tax")[0] is False and F(["rate < tax"], "rate tax")[0] is False)
verif("N2 % non échappé", F([r"rate = 5 % tax"], "rate = 5 % tax")[0] is False and "non échappé" in F([r"x = 5 % tax"], "x = 5 % tax")[1]
      and F([r"rate = 5\% tax"], "rate = 5 % tax")[0] is True)
verif("N3 virgule décimale française", F([r"rate = 22{,}5\%"], "rate = 22,5 %")[0] is True and F(["rate = 22,5"], "rate = 22,5")[0] is True)
verif("N3 virgule ≠ point", F(["rate = 22,5"], "rate = 22.5")[0] is False and F(["rate = 22.5"], "rate = 22,5")[0] is False and F([r"rate = 22{,}5"], "rate = 22.5")[0] is False)
verif("N4 \\pi / \\Pi", F([r"rate = \pi"], "rate = π")[0] is True and F([r"rate = \pi"], "rate = pi")[0] is True and F([r"rate = \pi"], "rate = Pi")[0] is False
      and F([r"rate = \Pi"], "rate = Π")[0] is True and F([r"rate = \Pi"], "rate = Pi")[0] is True and F([r"rate = \Pi"], "rate = pi")[0] is False
      and F([r"rate = \Pi"], "rate = π")[0] is False)
verif("N4 \\delta / \\Delta", F([r"rate = \delta"], "rate = Delta")[0] is False and F([r"rate = \Delta"], "rate = delta")[0] is False
      and F([r"rate = \Delta"], "rate = Delta")[0] is True and F([r"rate = \delta"], "rate = δ")[0] is True)
verif("N5 moins", F(["rate = a - b"], "rate = a b")[0] is False and "signes −" in F(["rate = a - b"], "rate = a b")[1]
      and F(["rate = a - b"], "rate = a − b")[0] is True and F(["rate = a - b"], "rate = a – b")[0] is True and F(["rate = a b"], "rate = a - b")[0] is False)
verif("N5 trait de fraction et mot composé ignorés", F(["rate = tax"], "rate = tax\n-----\nLog-normal")[0] is True
      and F(["rate = tax"], "rate = ------ tax")[0] is True)
verif("N5 WACC", F([r"WACC = \frac{E}{V} \times r_{E} + \frac{D}{V} \times r_{D} \times (1 - t)"],
                   "WACC = E/V × rE + D/V × rD × (1 − t)")[0] is True)
verif("N6 indice à plusieurs chiffres", F([r"rate = r_{10}"], "rate = r₁₀")[0] is True and F([r"rate = r_{1} 0"], "rate = r₁₀")[0] is False)

# ───────── Tâche 1, correctifs tour 3 : relations comptées, tirets ASCII ─────────
verif("E WACC avec tiret demi-cadratin", F([r"WACC = \frac{E}{V} \times r_{E} + \frac{D}{V} \times r_{D} \times (1 - t)"],
                                            "WACC = E/V × rE + D/V × rD × (1 – t)")[0] is True)
verif("E CAPM", F([r"E(R_{i}) = R_{f} + \beta_{i} (E(R_{m}) - R_{f})"], "E(Ri) = Rf + βi (E(Rm) − Rf)")[0] is True)
verif("E écart", F([r"\text{Écart} = (\text{Prix réel} - \text{Prix budgété}) \times \text{Quantité réelle}"],
                   "Écart = (Prix réel − Prix budgété) × Quantité réelle")[0] is True)
verif("E marge", F([r"\text{Marge} = 22{,}5\ \%"], "Marge = 22,5 %")[0] is True)
verif("A moins collé refusé", F(["rate = x-y"], "rate = x y")[0] is False)
verif("A -- refusé", F(["rate = a -- b"], "rate = a b")[0] is False and "ASCII" in F(["rate = a -- b"], "rate = a b")[1])
verif("A <= dans le LaTeX refusé", F(["rate a <= b"], "rate a b")[0] is False and F(["rate a <= b"], "rate a <= b")[0] is False)
verif("A -> et => et != dans le LaTeX refusés", all(F([f"rate a {x} b"], f"rate a {x} b")[0] is False for x in ("->", "=>", "!=", "<>", ">=", "+-", "+/-")))
verif("C \\leq deux fois contre ≤ et ≥", F([r"rate a \leq b, c \leq d"], "rate a ≤ b, c ≥ d")[0] is False
      and "relation ≤ : LaTeX 2, document 1" in F([r"rate a \leq b, c \leq d"], "rate a ≤ b, c ≥ d")[1])
verif("C \\leq contre <=", F([r"rate a \leq b"], "rate a <= b")[0] is True)
verif("C relation en trop dans l'original", F(["rate a b"], "rate a ≤ b")[0] is False)
verif("C ≤ tapé dans le LaTeX compté", F(["rate a ≤ b"], "rate a <= b")[0] is True and F(["rate a ≤ b"], "rate a b")[0] is False)
verif("C flèche ASCII -> comptée", F([r"rate a \to b"], "rate a --> b")[0] is True and F([r"rate a \to b"], "rate a <- b")[0] is False)
verif("B puce de l'original ignorée", F([r"ROE = \frac{a}{b}"], "- ROE = a / b")[0] is True)
verif("B moins du LaTeX toujours compté", F([r"ROE = \text{Log-normal}"], "ROE = Log-normal")[0] is False)
verif("D % précédé de deux antislash", F([r"rate = 5 \\% tax"], "rate = 5 % tax")[0] is False and F([r"rate = 5 \\\% tax"], "rate = 5 % tax")[0] is True)

ok = sum(1 for _, c in res if c)
print(f"\nOK {ok}/{len(res)}")
sys.exit(0 if ok == len(res) else 1)
