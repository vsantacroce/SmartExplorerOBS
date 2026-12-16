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
verif("nom : casse ignorée, sous-chaîne du document renvoyée", assemble.nom_verifie("**return on equity**", "Return  on Equity", "F") == "Return on Equity")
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
verif("lettres seules non vérifiées", assemble.latex_fidele(["ROE E_{t} = V r"], "ROE =")[0] is True)
verif("commandes ignorées", assemble.latex_fidele([r"\left( \cdot \right) \text{rien} \%"], "rien %")[0] is True)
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
verif("N5 trait de fraction et mot composé ignorés", F([r"rate = \text{tax Log normal}"], "rate = tax\n-----\nLog-normal")[0] is True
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
verif("F1 puce de l'original comptée comme moins (refus sûr)", F([r"ROE = \frac{a}{b}"], "- ROE = a / b")[0] is False)
verif("B moins du LaTeX toujours compté", F([r"ROE = \text{Log-normal}"], "ROE = Log-normal")[0] is False)
verif("D % précédé de deux antislash", F([r"rate = 5 \\% tax"], "rate = 5 % tax")[0] is False and F([r"rate = 5 \\\% tax"], "rate = 5 % tax")[0] is True)

# ───────── Tâche 1, correctifs tour 4 : moins en début de ligne, U+2212, symboles Unicode ─────────
RC = "Résultat = Produits\n− Charges"
verif("F1 moins renvoyé à la ligne : \\times refusé", F([r"\text{Résultat} = \text{Produits} \times \text{Charges}"], RC)[0] is False)
verif("F1 moins renvoyé à la ligne (tiret ASCII) : refusé", F([r"\text{Résultat} = \text{Produits} \times \text{Charges}"], "Résultat = Produits\n- Charges")[0] is False)
verif("F1 moins renvoyé à la ligne (demi-cadratin) : refusé", F([r"\text{Résultat} = \text{Produits} \times \text{Charges}"], "Résultat = Produits\n– Charges")[0] is False)
verif("F1 moins renvoyé à la ligne : version fidèle acceptée", F([r"\text{Résultat} = \text{Produits} - \text{Charges}"], RC) == (True, ""))
verif("F2 U+2212 entre deux lettres = moins", F([r"rate = x \times y"], "rate = x−y")[0] is False and F(["rate = x - y"], "rate = x−y")[0] is True)
verif("F2 trait d'union ASCII et demi-cadratin entre lettres ignorés", F([r"\text{Log normal} = x"], "Log-normal = x")[0] is True
      and F([r"\text{Log normal} = x"], "Log–normal = x")[0] is True)
verif("F2 suite de tirets ignorée", F([r"rate = \frac{a}{b}"], "rate = a\n−−−\nb")[0] is True)
verif("F3 ⇔ tapé dans le LaTeX refusé", F(["rate a ⇔ b"], "rate a ⇔ b") == (False, "symbole non vérifiable dans le LaTeX : ⇔"))
verif("F3 autres symboles refusés", all(F([f"rate a {c} b"], f"rate a {c} b")[0] is False for c in "∀∃∈⊂∧←↔⟹∗∕⁄＋＝⁻°½—‐"))
verif("F3 × et · tapés acceptés", F(["rate = a × b"], "rate = a * b")[0] is True and F(["rate = a · b"], "rate = a b")[0] is True)
verif("F3 accents, €, £, $, % acceptés", F([r"\text{Coût} = 5 € + 3 £ + 2 \$ + 1 \%"], "Coût = 5 € + 3 £ + 2 $ + 1 %")[0] is True)
verif("F3 ∑ tapé : glyphe exigé dans l'original", F(["rate = ∑ x"], "rate = x")[0] is False and F(["rate = ∑ x"], "rate = Σ x")[0] is True)
verif("F3 lettre grecque tapée : glyphe ou nom exigé", F(["rate = α x"], "rate = β x")[0] is False
      and F(["rate = α x"], "rate = α x")[0] is True and F(["rate = α x"], "rate = alpha x")[0] is True)
verif("F3 relations tapées toujours comptées", F(["rate a ≤ b"], "rate a <= b")[0] is True)
# passe adverse
verif("Adv mot de l'original oublié refusé", F([r"\text{Prix} = \text{Coût} \times \text{Coût}"], "Prix = Coût × Marge")
      == (False, "mot absent du LaTeX : Marge"))
verif("Adv mot de l'original remplacé par des lettres seules refusé", F([r"R\!O\!E = 5"], "ROE = 5")[0] is False)
verif("Adv \\log compte pour le mot de l'original", F([r"rate = \log x"], "rate = log x")[0] is True)
verif("Adv \\beta compte pour le nom de l'original", F([r"rate = \beta x"], "rate = beta x")[0] is True)
verif("Adv tiret cadratin de l'original = moins", F([r"\text{Résultat} = \text{Produits} \times \text{Charges}"], "Résultat = Produits — Charges")[0] is False
      and F([r"\text{Résultat} = \text{Produits} - \text{Charges}"], "Résultat = Produits — Charges")[0] is True)
verif("Adv moins exposant de l'original compté", F(["rate = x^{-1}"], "rate = x⁻¹")[0] is True and F(["rate = x^{1}"], "rate = x⁻¹")[0] is False)
verif("Adv pour mille compté", F(["rate = 5"], "rate = 5 ‰")[0] is False and F(["rate = 5 ‰"], "rate = 5 ‰")[0] is True)
verif("Adv caractère combinant refusé", F(["rate = x̄"], "rate = x̄")[0] is False)
verif("Adv accents décomposés de l'original tolérés", F([r"\text{Écart} = 5"], "Écart = 5")[0] is True)
verif("Adv valeur absolue et factorielle comptées", F(["rate = |a|"], "rate = a")[0] is False and F(["rate = n!"], "rate = n")[0] is False
      and F(["rate = |a| n!"], "rate = |a| n!")[0] is True and F([r"rate = a\!b"], "rate = a b")[0] is True)
# ───────── Tâche 1, correctifs tour 5 : nom de l'encadré, liste blanche, tirets Pd de l'original ─────────
O19 = ("Return on Equity (ROE)\nNet Income Sales Assets\nROE = -------------- * --------- * ----------------------------\n"
       "Sales Assets Shareholders’ Equity\n640 10’120 3’996\nROE = -------------- * --------- * --------------- = 22.5%\n"
       "10’120 3’996 2’886\nROE = Profitability * Asset * Financial Leverage\nratio Turnover ratio ratio")
L19 = [L1, L2, r"ROE = \text{Profitability ratio} \times \text{Asset Turnover ratio} \times \text{Financial Leverage ratio}"]
verif("G1 diapositive 19 acceptée avec le nom", F(L19, O19, "Return on Equity (ROE)") == (True, ""), F(L19, O19, "Return on Equity (ROE)")[1])
verif("G1 diapositive 19 refusée sans le nom", F(L19, O19)[0] is False and "Return" in F(L19, O19)[1], F(L19, O19)[1])
verif("G1 nom normalisé (casse, espaces, gras)", F(L19, O19, "**return on  equity (roe)**")[0] is True)
verif("G1 nom par défaut n'excuse rien", F(L19, O19, "Formule")[0] is False and F(L19, O19, "Concept")[0] is False)
e19, r19 = assemble.encadre_formule("Return on Equity (ROE)", {"lisible": True, "latex": "\n".join(L19), "affichage": "bloc"}, O19)
verif("G1 encadré de la diapositive 19 : trois lignes", e19 == "> [!success] Return on Equity (ROE)\n" + "\n".join("> $$" + l + "$$" for l in L19) and r19 == "", r19)
verif("G1 nom ≠ ligne : mot oublié toujours refusé", F([r"\text{Prix} = \text{Coût} \times \text{Coût}"], "Prix = Coût × Marge", "Marge")[0] is False)
verif("G1 seule la ligne égale au nom est excusée", F([r"\text{Prix} = \text{Coût}"], "Marge\nPrix = Coût Marge", "Marge")[0] is False
      and F([r"\text{Prix} = \text{Coût}"], "Marge\nPrix = Coût", "Marge")[0] is True)
verif("G1 la ligne-titre reste comptée pour les nombres", F([r"\text{Prix} = 5"], "Marge 7\nPrix = 5", "Marge 7")[0] is False)
verif("G2 symboles hors liste blanche refusés", all(F([f"rate = n {c} 5"], f"rate = n {c} 5")[0] is False
      and F([f"rate = n {c} 5"], f"rate = n {c} 5")[1] == f"symbole non vérifiable dans le LaTeX : {c}" for c in "％﹪٪！⌊⌋⌈⌉†一ーˣ"))
verif("G2 accents, €, ’ toujours acceptés", F([r"\text{Bénéfice net} = 5 €"], "Bénéfice net = 5 €")[0] is True
      and F([r"\text{Shareholders’ Equity} = 5"], "Shareholders' Equity = 5")[0] is True)
verif("G3 tirets Pd isolés de l'original = moins", F(["rate = a b"], "rate = a ‐ b")[0] is False and F(["rate = a b"], "rate = a ― b")[0] is False
      and F(["rate = a b"], "rate = a ⸺ b")[0] is False and F(["rate = a - b"], "rate = a ‐ b")[0] is True)
verif("G3 trait d'union U+2011 entre lettres ignoré", F([r"\text{Log normal return} = x 2"], "Log‑normal return = x 2")[0] is True)
verif("Adv variation négative toujours acceptée", F([r"\text{Variation} = -3\ \%"], "Variation = -3 %")[0] is True)

# ───────── Tâche 2, correctifs : nom égal à une ligne de formule, lettres latines Lo ─────────
verif("C1 nom égal à une ligne de formule n'excuse rien", F([r"\text{ROE} = \text{Net Income}"], "ROE = Net Income / Equity", nom="ROE = Net Income / Equity")
      == (False, "mot absent du LaTeX : Equity"), str(F([r"\text{ROE} = \text{Net Income}"], "ROE = Net Income / Equity", nom="ROE = Net Income / Equity")))
verif("C1 ligne-titre sans chiffre ni opérateur toujours excusée", F(L19, O19, "Return on Equity (ROE)") == (True, ""))
verif("C2 lettres latines Lo refusées", all(F([f"rate = n {c}"], "rate = n")[0] is False for c in "ǃǀǂ"), str(F(["rate = n ǃ"], "rate = n")))
verif("C2 lettres latines accentuées toujours acceptées", F([r"\text{Écart} = 5"], "Écart = 5")[0] is True)

# ───────── Vague finale A : facteur omis (F1), milliers en espace (F3), nom du document (F4) ─────────
L1_OMIS = r"ROE = \frac{\text{Net Income}}{\text{Sales}} \times \frac{\text{Assets}}{\text{Shareholders' Equity}}"
verif("VA F1 facteur omis (diapositive 19) refusé", F([L1_OMIS, L2, L19[2]], O19, "Return on Equity (ROE)")[0] is False,
      str(F([L1_OMIS, L2, L19[2]], O19, "Return on Equity (ROE)")))
verif("VA F1 facteur omis : raison en nombre", "Sales" in F([L1_OMIS, L2, L19[2]], O19, "Return on Equity (ROE)")[1])
verif("VA F1 facteur omis (ORIG, deux lignes) refusé", F([L1_OMIS, L2], ORIG)[0] is False)
verif("VA F1 diapositive 19 complète acceptée", F(L19, O19, "Return on Equity (ROE)") == (True, ""), F(L19, O19, "Return on Equity (ROE)")[1])
verif("VA F1 mot répété en trop ou en moins refusé", F([r"\text{Prix} = \text{Coût} \times \text{Marge}"], "Prix = Coût × Marge Marge")[0] is False
      and F([r"\text{Prix} = \text{Coût} \times \text{Marge} \times \text{Marge}"], "Prix = Coût × Marge")[0] is False)
verif("VA F1 formules courantes toujours acceptées",
      F([r"WACC = \frac{E}{V} \times r_{E} + \frac{D}{V} \times r_{D} \times (1 - t)"], "WACC = E/V × rE + D/V × rD × (1 − t)")[0] is True
      and F([r"WACC = \frac{E}{V} \times r_{E} + \frac{D}{V} \times r_{D} \times (1 - t)"], "WACC = E/V × rE + D/V × rD × (1 – t)")[0] is True
      and F([r"WACC = \frac{E}{V} r_E + \frac{D}{V} r_D (1-t)"], "WACC = E/V × rE + D/V × rD × (1 − t)")[0] is True
      and F([r"E(R_{i}) = R_{f} + \beta_{i} (E(R_{m}) - R_{f})"], "E(Ri) = Rf + βi (E(Rm) − Rf)")[0] is True
      and F([r"\text{Écart} = (\text{Prix réel} - \text{Prix budgété}) \times \text{Quantité réelle}"], "Écart = (Prix réel − Prix budgété) × Quantité réelle")[0] is True
      and F([r"\text{Marge} = 22{,}5\ \%"], "Marge = 22,5 %")[0] is True
      and F([r"\text{Variation} = -3\ \%"], "Variation = -3 %")[0] is True)
verif("VA F3 10 fine 120 refusé contre « 10 120 » (espace ordinaire)", F([r"\text{Total} = 10\,120"], "Total = 10 120")[0] is False)
verif("VA F3 10 fine 120 accepté contre 10’120, 10'120 et 10120", F([r"\text{Total} = 10\,120"], "Total = 10’120")[0] is True
      and F([r"\text{Total} = 10\,120"], "Total = 10'120")[0] is True and F([r"\text{Total} = 10\,120"], "Total = 10120")[0] is True)
verif("VA F3 1 250 000 refusé en espace ordinaire, accepté en ’", F([r"\text{Total} = 1\,250\,000"], "Total = 1 250 000")[0] is False
      and F([r"\text{Total} = 1\,250\,000"], "Total = 1’250’000")[0] is True)
verif("VA F3 deux nombres fusionnés refusés", F([r"\frac{640\,120}{128\,240}"], "640 120\n128 240")[0] is False)
verif("VA F3 « 640 120 » : deux nombres distincts non fusionnés", F([r"\text{Total} = 640 \times 120"], "Total = 640 120")[0] is True
      and F([r"\text{Total} = 640 + 120"], "Total = 640 + 120")[0] is True and F([r"\text{Total} = 640120"], "Total = 640 + 120")[0] is False)
verif("VA F3 10\\,121 refusé contre « 10 120 »", F([r"\text{Total} = 10\,121"], "Total = 10 120")[0] is False)
verif("VA F3 groupe de 2 chiffres non fusionné", F([r"\text{Total} = 1012"], "Total = 10 12")[0] is False)
verif("VA F4 nom : sous-chaîne du document", assemble.nom_verifie("return on equity", "LE PLAN\n**Return on  Equity (ROE)**", "F") == "Return on Equity",
      assemble.nom_verifie("return on equity", "LE PLAN\n**Return on  Equity (ROE)**", "F"))
verif("VA F4 nom absent → défaut", assemble.nom_verifie("return of equity", "Return on Equity", "F") == "F")

# ───────── Tâche 2 : rôles formule et concept de l'Agent Diapo ─────────
import json, tempfile, yaml, valide_json
with open(os.path.join(ICI, "..", "programme", "skill", "charte.yaml"), encoding="utf-8") as f:
    CHARTE = yaml.safe_load(f)
def erreurs(sortie):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "lot.json"), "w", encoding="utf-8") as f:
            json.dump({"agent": "agent_diapo", "zones": ["p19"], "blocs": {"p19": ["t", "a", "b", "c"]}}, f)
        with open(os.path.join(d, "sortie.json"), "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False)
        return valide_json.valider_lot(d, CHARTE)
def remplacer(sortie, i, el):
    els = list(sortie["zones"][0]["elements"])
    els[i] = el
    return {"zones": [{"zone": "p19", "elements": els}]}
ok2 = {"zones": [{"zone": "p19", "elements": [{"role": "titre", "blocs": ["b01"]}, {"role": "formule", "blocs": ["b02", "b03"]}, {"role": "concept", "blocs": ["b04"], "nom": "ROE"}]}]}
verif("formule et concept acceptés", erreurs(ok2) == [], str(erreurs(ok2)))
verif("formule sans blocs refusée", erreurs(remplacer(ok2, 1, {"role": "formule", "blocs": []})) != [])
verif("concept sans blocs refusé", erreurs(remplacer(ok2, 2, {"role": "concept", "nom": "ROE"})) != [])
verif("nom sur un paragraphe refusé", erreurs(remplacer(ok2, 2, {"role": "paragraphe", "blocs": ["b04"], "nom": "x"})) != [])
verif("nom null sur une formule accepté", erreurs(remplacer(ok2, 1, {"role": "formule", "blocs": ["b02", "b03"], "nom": None})) == [])
verif("nom de plus de 80 caractères refusé", erreurs(remplacer(ok2, 2, {"role": "concept", "blocs": ["b04"], "nom": "x" * 81})) != [])
verif("bloc oublié toujours refusé", erreurs({"zones": [{"zone": "p19", "elements": [{"role": "formule", "blocs": ["b02"]}]}]}) != [])
verif("bloc en double refusé", erreurs(remplacer(ok2, 2, {"role": "concept", "blocs": ["b04", "b02"]})) != [])

# ───────── Tâche 3 : Agent Diapo sur toutes les diapositives natives ; notions ; garde-fou des mots ─────────
# Forme réelle : `rendu_structure` reçoit les blocs de `ids_blocs(d)` (identifiant → {"md", "titre", "taille", "bbox"}),
# et `besoin_structure` lit « scannée » / « masquée » dans d["u"] ; le brief donnait des textes nus et d["scannee"].
import copy, shutil
from collections import Counter
import assemble_slides
def B(md, titre=False, y=0):
    return {"md": md, "titre": titre, "taille": 20 if titre else 10, "bbox": [0, y, 100, y + 10]}
TX = {"b01": "LE PLAN (CYCLE) DE RENTABILITE", "b02": "**ROCE** : Bénéfice d'exploitation / Capitaux utilisés",
      "b03": "ROE =", "b04": "Net Income", "b05": "--------", "b06": "Sales"}
blocs = {k: B(v, k == "b01", 10 * n) for n, (k, v) in enumerate(TX.items())}
els = [{"role": "titre", "blocs": ["b01"]}, {"role": "concept", "blocs": ["b02"], "nom": "ROCE"},
       {"role": "formule", "blocs": ["b03", "b04", "b05", "b06"]}]
rs = assemble_slides.rendu_structure(els, blocs)
verif("rendu_structure : quatre valeurs", len(rs) == 4)
titre, corps, ret, finfo = rs if len(rs) == 4 else (None, [], [], [])
verif("notion en encadré bleu, texte intact", bool(corps) and corps[0] == "> [!info] ROCE\n> **ROCE** : Bénéfice d'exploitation / Capitaux utilisés", corps)
verif("formule sans sortie d'agent : texte mot pour mot, aucun encadré vert",
      not any("[!success]" in c for c in corps) and corps[1:] == ["ROE = Net Income -------- Sales"], corps)
verif("formule sans sortie : rendu identique à un paragraphe",
      corps[1:] == assemble_slides.rendu_structure(els[:2] + [dict(els[2], role="paragraphe")], blocs)[1][1:])
verif("formule sans sortie : signalée refusée", len(finfo) == 1 and finfo[0]["accepte"] is False and finfo[0]["blocs"] == ["b03", "b04", "b05", "b06"]
      and finfo[0]["texte_origine"] == "ROE =\nNet Income\n--------\nSales" and finfo[0]["nom"] == "Formule", finfo)
r4 = assemble_slides.rendu_structure(els, blocs, uid="p19")
verif("identifiant de formule <uid>-fNN", r4[3][0]["id"] == "p19-f01", r4[3])
els2 = copy.deepcopy(els)
els2[1]["nom"] = "Rentabilité économique"            # absent de la diapositive
verif("nom inventé → Concept", assemble_slides.rendu_structure(els2, blocs)[1][0].startswith("> [!info] Concept\n"))
els3 = copy.deepcopy(els)
els3[1]["nom"] = "Le plan"                           # présent dans le titre seulement
verif("nom pris dans le titre de la diapositive", assemble_slides.rendu_structure(els3, blocs)[1][0].startswith("> [!info] LE PLAN\n"))   # casse du document (F4)
verif("nom pris dans titre_diapo", assemble_slides.rendu_structure(
    [dict(els2[1], nom="Cycle de vie")], blocs, titre_diapo="Cycle de vie")[1][0].startswith("> [!info] Cycle de vie\n"))
FX = {"p19-f01": {"lisible": True, "latex": r"ROE = \frac{\text{Net Income}}{\text{Sales}}", "affichage": "bloc", "nom": "Le plan (cycle) de rentabilite"}}
t5, c5, _, f5 = assemble_slides.rendu_structure(els, blocs, FX, uid="p19")
verif("formule acceptée : encadré LaTeX seul à la place des blocs",
      c5[1:] == ["> [!success] LE PLAN (CYCLE) DE RENTABILITE\n" + r"> $$ROE = \frac{\text{Net Income}}{\text{Sales}}$$"], c5)
verif("formule acceptée : signalée", f5[0]["accepte"] is True and f5[0]["raison"] == "" and f5[0]["nom"] == "LE PLAN (CYCLE) DE RENTABILITE", f5)
FY = {"p19-f01": dict(FX["p19-f01"], latex=r"ROE = \frac{\text{Net Profit}}{\text{Sales}}", nom="Formule de DuPont")}
t6, c6, _, f6 = assemble_slides.rendu_structure(els, blocs, FY, uid="p19")
verif("formule refusée : blocs mot pour mot, sans encadré", c6 == corps and f6[0]["accepte"] is False and "Profit" in f6[0]["raison"], (c6, f6))
verif("formule refusée : nom inventé → Formule", f6[0]["nom"] == "Formule")
verif("formule : sortie d'agent invalide sans erreur", assemble_slides.rendu_structure(els, blocs, {"p19-f01": "abc"}, uid="p19")[1] == corps)
els7 = els + [{"role": "formule", "blocs": []}]
verif("deuxième formule : f02", [x["id"] for x in assemble_slides.rendu_structure(els7, blocs, uid="p3")[3]] == ["p3-f01", "p3-f02"])
verif("mots du rendu sans les lignes ajoutées", assemble_slides.mots_du_rendu(["> [!success] Mon nom\n> $$a = b$$", "> [!info] N\n> ROE = x"])
      == assemble_slides.mots_du_rendu(["ROE = x"]))
verif("mots du rendu : capture et LaTeX en ligne retirés", assemble_slides.mots_du_rendu(["> [!success] F\n> ![[c.png]]\n> $x = 2$"]) == Counter())
verif("mots du rendu : même découpage que le garde-fou", assemble_slides.mots_du_rendu(["**Net** income<br>Sales_x", "| a | b |"])
      == Counter(assemble_slides.mots_md("**Net** income<br>Sales_x | a | b |")))
verif("mots du rendu : texte hors encadré compté tel quel", assemble_slides.mots_du_rendu(["> $5 cash $"]) == Counter(["5", "cash"]))
def D(n, **u):
    return {"u": dict({"id": "p1"}, **u), "blocs": [B("T", True)] + [B(f"x{i}", y=20 * (i + 1)) for i in range(n - 1)], "dims": (100, 100)}
verif("diapositive linéaire à 2 blocs envoyée à l'agent", assemble_slides.besoin_structure(D(2, scannee=False)))
verif("diapositive à 1 bloc non envoyée", not assemble_slides.besoin_structure(D(1)))
verif("diapositive scannée non envoyée", not assemble_slides.besoin_structure(D(4, scannee=True)))
DML = D(4, masquee=True)
for b in DML["blocs"][1:]:
    b["md"] = "ligne de texte"            # masquée linéaire (sans bloc court) : non envoyée (F6, vague finale B)
verif("diapositive masquée non envoyée", not assemble_slides.besoin_structure(DML))

# appliquer_structure : lot écrit à la main
def diapo(uid, textes):
    bl = [B(t, i == 0, 10 * i) for i, t in enumerate(textes)]
    return {"u": {"id": uid, "page": 1}, "titre": textes[0], "corps": [b["md"] for b in bl[1:]], "blocs": bl,
            "listes": [], "dims": (100, 100)}
def appliquer(ds, sorties, formules=None):
    tr = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(tr, "lots", "agent_diapo_01"))
        with open(os.path.join(tr, "lots", "agent_diapo_01", "lot.json"), "w", encoding="utf-8") as f:
            json.dump({"agent": "agent_diapo", "zones": [d["u"]["id"] for d in ds],
                       "blocs": {d["u"]["id"]: [b["md"] for b in d["blocs"]] for d in ds}}, f, ensure_ascii=False)
        if formules is None:
            j = assemble_slides.appliquer_structure(ds, sorties, tr)
        else:
            j = assemble_slides.appliquer_structure(ds, sorties, tr, formules)
        chemin, fichier = os.path.join(tr, "structure_diapos.json"), None
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8") as f:
                fichier = json.load(f)
        return j, fichier
    finally:
        shutil.rmtree(tr)
# Review Focus 1 : sans formule ni notion, même texte qu'avant (attendu vérifié sur le code d'avant la tâche 3)
dA = diapo("p2", ["Titre", "Intro", "Étape 1", "**Coûts**", "- a\n- b", "Source : X"])
elA = [{"role": "titre", "blocs": ["b01"]}, {"role": "paragraphe", "blocs": ["b02"]},
       {"role": "liste", "items": [["b03"], ["b04", "b05"]]}, {"role": "sous_titre", "blocs": ["b06"]}]
jA, _ = appliquer([dA], {"p2": {"elements": elA}})
verif("sans formule ni notion : texte inchangé", dA["titre"] == "Titre" and dA["corps"] == ["Intro", "- Étape 1\n- **Coûts**\n  - a\n  - b", "Source : X"]
      and dA["listes"] == [["Intro", "Étape 1", "Coûts", "a", "b", "Source : X"]]
      and jA == [{"diapo": "p2", "statut": "structuree", "retires": []}], (dA["corps"], dA["listes"], jA))
# Review Focus 5 : le garde-fou rejette une structure qui fait disparaître un mot (ligne `$…$` d'un bloc mise dans un encadré)
dB = diapo("p3", ["Titre", "$ROE$", "Texte"])
corpsB = list(dB["corps"])
jB, fB = appliquer([dB], {"p3": {"elements": [{"role": "titre", "blocs": ["b01"]}, {"role": "concept", "blocs": ["b02"], "nom": None},
                                             {"role": "paragraphe", "blocs": ["b03"]}]}})
verif("garde-fou : mot perdu → rendu linéaire gardé", dB["corps"] == corpsB and dB["titre"] == "Titre", dB)
verif("garde-fou : rejet journalisé", fB == [{"diapo": "p3", "statut": "ignoree", "raison": "mots différents après structure"}], fB)
# formule acceptée : ses mots sortent des deux côtés ; le reste est toujours comparé
dC = diapo("p19", list(TX.values()))
jC, _ = appliquer([dC], {"p19": {"elements": els}}, FX)
verif("formule acceptée : structure appliquée", jC and jC[0]["statut"] == "structuree" and dC["corps"] == [corps[0]] + c5[1:], (jC, dC["corps"]))
verif("formule acceptée : informations gardées sur la diapositive", [x["id"] for x in dC.get("formules", [])] == ["p19-f01"] and dC["formules"][0]["accepte"])
verif("listes de plan : ni titre d'encadré ni LaTeX", dC["listes"] == [], dC["listes"])
dD = diapo("p19", list(TX.values()))
jD, _ = appliquer([dD], {"p19": {"elements": els}}, FY)
verif("formules toutes refusées : rendu des paragraphes", dD["corps"] == corps and jD[0]["statut"] == "structuree", dD["corps"])
verif("listes de plan : texte de la notion sans le préfixe d'encadré",
      dD["listes"] == [["ROCE : Bénéfice d'exploitation / Capitaux utilisés", "ROE = Net Income -------- Sales"]], dD["listes"])
dE = diapo("p19", list(TX.values()))
dP = diapo("p19", list(TX.values()))
appliquer([dE], {"p19": {"elements": [els[0], {"role": "paragraphe", "blocs": ["b02"]}, els[2]]}})
appliquer([dP], {"p19": {"elements": [els[0], {"role": "paragraphe", "blocs": ["b02"]}, dict(els[2], role="paragraphe")]}})
verif("formule sans sortie = paragraphe (titre, corps, listes)", (dE["titre"], dE["corps"], dE["listes"]) == (dP["titre"], dP["corps"], dP["listes"]))
dF = diapo("p19", list(TX.values()))
jF, fF = appliquer([dF], {"p19": {"elements": [els[0], {"role": "concept", "blocs": ["b02"], "nom": "ROCE"},
                                               {"role": "formule", "blocs": ["b03", "b04", "b05"]}, {"role": "retirer", "blocs": ["b06"], "raison": "x"}]}},
                   {"p19-f01": {"lisible": True, "latex": r"ROE = \text{Net Income}", "affichage": "bloc"}})
verif("formule acceptée et bloc retiré : garde-fou passé", jF[0]["statut"] == "structuree" and dF["corps"][1].startswith("> [!success] Formule"), (jF, dF["corps"]))
dG = diapo("p19", list(TX.values()))
jG, _ = appliquer([dG], {"p19": {"elements": [els[0], {"role": "concept", "blocs": ["b02", "b06"], "nom": "ROCE"},
                                               {"role": "formule", "blocs": ["b03", "b04", "b05"]}]}},
                   {"p19-f01": {"lisible": True, "latex": r"ROE = \text{Net Income}", "affichage": "bloc"}})
verif("formule acceptée : le reste du texte toujours comparé", jG[0]["statut"] == "structuree" and "Sales" in dG["corps"][0], dG["corps"])

# vrai support : toutes les diapositives natives à 2 blocs ou plus vont à l'Agent Diapo
PDF = os.path.join(ICI, "pdf_reels", "cs_seance10.pdf")
if os.path.exists(PDF):
    import subprocess
    tr = tempfile.mkdtemp()
    try:
        subprocess.run([sys.executable, os.path.join(ICI, "..", "programme", "skill", "scripts", "inventaire_pdf.py"), PDF, tr],
                       check=True, stdout=subprocess.DEVNULL)
        with open(os.path.join(tr, "inventaire.json"), encoding="utf-8") as f:
            inv = json.load(f)
        with open(os.path.join(tr, "rejets.json"), encoding="utf-8") as f:
            rej = json.load(f)
        so = {"agent_texte": {}, "agent_images": {}}               # aucune sortie d'agent (comme `charger` sans lot)
        ds, _, doc = assemble_slides.contenu_diapos(inv, rej, so, PDF, False)
        doc.close()
        avant = [(d["titre"], list(d["corps"])) for d in ds]
        verif("réel : 29 diapositives, toutes envoyées à l'Agent Diapo (13 avant)", len(ds) == 29 and sum(map(assemble_slides.besoin_structure, ds)) == 29,
              [d["u"]["page"] for d in ds if not assemble_slides.besoin_structure(d)])
        verif("réel : sans sortie d'Agent Diapo, texte inchangé", assemble_slides.appliquer_structure(ds, {}, tr) == []
              and [(d["titre"], d["corps"]) for d in ds] == avant)
        ecarts = []
        for d in ds:
            ib = assemble_slides.ids_blocs(d)
            t = next((i for i, b in ib.items() if b["titre"]), None)
            def structure(role):
                return [{"role": "titre", "blocs": [t]}] * bool(t) + [{"role": role, "blocs": [i]} for i in ib if i != t]
            dF_, dN_, dP_ = copy.deepcopy(d), copy.deepcopy(d), copy.deepcopy(d)
            appliquer([dF_], {d["u"]["id"]: {"elements": structure("formule")}})
            appliquer([dN_], {d["u"]["id"]: {"elements": structure("concept")}})
            appliquer([dP_], {d["u"]["id"]: {"elements": structure("paragraphe")}})
            if (dF_["titre"], dF_["corps"], dF_["listes"]) != (dP_["titre"], dP_["corps"], dP_["listes"]):
                ecarts.append((d["u"]["page"], "formule"))
            if len(ib) > 1 + bool(t) and not any(c.startswith("> [!info]") for c in dN_["corps"]):
                ecarts.append((d["u"]["page"], "concept rejeté"))
        verif("réel : formules sans sortie = paragraphes ; notions acceptées par le garde-fou", ecarts == [], ecarts)
    finally:
        shutil.rmtree(tr, ignore_errors=True)
else:
    print("(cs_seance10.pdf absent : essais réels de la tâche 3 sautés)")

# ───────── Tâche 4 : passe « formules » du mode diapositive ─────────
# Formules d'une diapositive dont la structure est rejetée par le garde-fou : listées, refusées
dR = diapo("p3", ["Titre", "$ROE$", "Texte"])
jR, _ = appliquer([dR], {"p3": {"elements": [{"role": "titre", "blocs": ["b01"]}, {"role": "concept", "blocs": ["b02"], "nom": None},
                                             {"role": "formule", "blocs": ["b03"]}]}})
verif("structure rejetée : formules gardées, refusées", jR[0]["statut"] == "ignoree" and [(f["id"], f["accepte"], f["raison"]) for f in dR.get("formules", [])]
      == [("p3-f01", False, "structure de la diapositive rejetée")], dR.get("formules"))

if os.path.exists(PDF):
    import contextlib, io, re, subprocess, zipfile
    from PIL import Image
    SCR = os.path.join(ICI, "..", "programme", "skill", "scripts")
    CH = os.path.join(ICI, "..", "programme", "skill", "charte.yaml")
    L3 = r"ROE = \text{Profitability ratio} \times \text{Asset Turnover ratio} \times \text{Financial Leverage ratio}"
    W = tempfile.mkdtemp()
    def lancer(*args):
        return subprocess.run([sys.executable, *args], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    def ecrire_sortie(lot, sortie):
        with open(os.path.join(W, "lots", lot, "sortie.json"), "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False)
    def index():
        with open(os.path.join(W, "lots", "index.json"), encoding="utf-8") as f:
            return [os.path.basename(x) for x in json.load(f)]
    def assembler():
        """valide_json puis assemblage complet → (note, sections {page: texte}, rapport)."""
        v = lancer(os.path.join(SCR, "valide_json.py"), W, CH)
        r = lancer(os.path.join(SCR, "assemble_slides.py"), W, PDF)
        if v.returncode or r.returncode:
            return "", {}, {"erreur": (v.returncode, r.returncode, r.stderr[-800:])}
        with open(os.path.join(W, "livraison", "rapport_slides.json"), encoding="utf-8") as f:
            rap = json.load(f)
        with zipfile.ZipFile(os.path.join(W, "livraison", rap["zip"])) as z:
            note = z.read(rap["note"]).decode("utf-8").replace("\r\n", "\n")   # note écrite en mode texte : CRLF sous Windows
        secs, cle = {}, None
        for l in note.split("\n"):
            m = re.search(r"^#+ .*\(Slide (\d+)\)$", l)
            if m:
                cle = int(m.group(1))
            elif re.match(r"^#+ ", l):
                cle = None                                   # titre de partie : hors section
            if cle is not None:
                secs[cle] = secs.get(cle, "") + l + "\n"
        return note, secs, rap
    try:
        for args in ([os.path.join(SCR, "inventaire_pdf.py"), PDF, W, CH], [os.path.join(SCR, "preparer_agents.py"), W, CH],
                     [os.path.join(SCR, "assemble_slides.py"), "--lots", W]):
            lancer(*args).check_returncode()
        for lot in index():                                  # Agent Images : sortie minimale valide
            with open(os.path.join(W, "lots", lot, "lot.json"), encoding="utf-8") as f:
                zs = json.load(f)["zones"]
            ecrire_sortie(lot, {"zones": [{"zone": z, "classe": "decorative", "nature": "photo", "legende": None, "transcription": None} for z in zs]})
        lancer(os.path.join(SCR, "valide_json.py"), W, CH).check_returncode()
        lancer(os.path.join(SCR, "assemble_slides.py"), "--lots-diapo", W, PDF).check_returncode()
        inv_, rej_, s_ = assemble.charger(W)
        ds, _, doc = assemble_slides.contenu_diapos(inv_, rej_, s_, PDF, False)
        doc.close()
        titres = {d["u"]["id"]: next((i for i, b in assemble_slides.ids_blocs(d).items() if b["titre"]), None) for d in ds}
        bl19 = None
        for lot in index():                                  # Agent Diapo : titre + un paragraphe par bloc ; p19 : une formule
            with open(os.path.join(W, "lots", lot, "lot.json"), encoding="utf-8") as f:
                lj = json.load(f)
            if lj["agent"] != "agent_diapo":
                continue
            zones = []
            for uid in lj["zones"]:
                ids = [f"b{i + 1:02d}" for i in range(len(lj["blocs"][uid]))]
                if uid == "p19":
                    bl19 = lj["blocs"][uid]
                    els_ = [{"role": "titre", "blocs": ["b01"]}, {"role": "sous_titre", "blocs": ["b02"]},
                            {"role": "formule", "blocs": ids[2:], "nom": None}]
                else:
                    t = titres.get(uid)
                    els_ = [{"role": "titre", "blocs": [t]}] * bool(t) + [{"role": "paragraphe", "blocs": [i]} for i in ids if i != t]
                zones.append({"zone": uid, "elements": els_})
            ecrire_sortie(lot, {"zones": zones})
        verif("réel : blocs de la diapositive 19 (titre, nom, trois égalités)", bl19 is not None and len(bl19) == 8 and "RENTABILITE" in bl19[0]
              and "Return on Equity (ROE)" in bl19[1] and bl19[2].startswith("**Net Income ROE =") and "Leverage" in bl19[7], bl19)
        _, avant, rap0 = assembler()
        verif("réel : assemblage sans sortie d'Agent Formules", 19 in avant and "------" in avant[19]
              and [(f["id"], f["accepte"]) for f in rap0.get("formules", [])] == [("p19-f01", False)], rap0)
        with contextlib.redirect_stdout(io.StringIO()):
            n = assemble_slides.lots_formules(W, PDF, CH)
        img19 = os.path.join(W, "lots", "agent_formules_01", "img", "p19-f01.png")
        verif("une formule trouvée", n == 1 and os.path.isfile(img19), n)
        if os.path.isfile(img19):
            with Image.open(img19) as im:
                # forme réelle : l'image de l'unité fait 2200 × 1700 px et les trois égalités en couvrent presque toute la
                # largeur ; « ≤ 1700 » du brief supposait une diapositive de 1600 px → borne = taille de l'image de l'unité
                verif("recadrage plus large que haut, dans la diapositive", im.width > im.height and im.width <= 2200 and im.height < 1700
                      and im.size != (2200, 1700), im.size)
        with open(os.path.join(W, "lots", "agent_formules_01", "lot.json"), encoding="utf-8") as f:
            verif("lot.json de l'Agent Formules", json.load(f) == {"agent": "agent_formules", "zones": ["p19-f01"]})
        with open(os.path.join(W, "lots", "agent_formules_01", "consigne.md"), encoding="utf-8") as f:
            cons = f.read()
        entree = next((json.loads(l[2:]) for l in cons.split("\n") if l.startswith("- {")), {})
        verif("entrée : image, texte des blocs, contexte", entree.get("zone") == "p19-f01" and entree.get("image") == "img/p19-f01.png"
              and entree.get("texte") == "\n".join(bl19[2:]) and "RENTABILITE" in entree.get("contexte", "")
              and "Return on Equity (ROE)" in entree.get("contexte", ""), entree)
        with open(os.path.join(W, "formules_diapos.json"), encoding="utf-8") as f:
            fd = json.load(f)
        verif("formules_diapos.json", list(fd) == ["p19-f01"] and fd["p19-f01"]["uid"] == "p19" and fd["p19-f01"]["blocs"] == ["b03", "b04", "b05", "b06", "b07", "b08"]
              and len(fd["p19-f01"]["bbox_px"]) == 4, fd)
        with contextlib.redirect_stdout(io.StringIO()):
            n2 = assemble_slides.lots_formules(W, PDF, CH)
        ix = index()
        verif("relance de --lots-formules : aucun lot en double", n2 == 1 and len(ix) == len(set(ix)) and [x for x in ix if "agent_formules" in x] == ["agent_formules_01"], ix)
        verif("commande --lots-formules", lancer(os.path.join(SCR, "assemble_slides.py"), "--lots-formules", W, PDF).returncode == 0
              and [x for x in index() if "agent_formules" in x] == ["agent_formules_01"], index())
        Z = {"zone": "p19-f01", "lisible": True, "latex": L1 + "\n" + L2 + "\n" + L3, "affichage": "bloc", "nom": "Return on Equity (ROE)"}
        ecrire_sortie("agent_formules_01", {"zones": [Z]})
        note, apres, rap = assembler()
        s19 = apres.get(19, "")
        verif("un seul encadré vert, nommé d'après la diapositive, trois lignes", note.count("[!success]") == 1
              and "> [!success] Return on Equity (ROE)\n> $$" + L1 + "$$\n> $$" + L2 + "$$\n> $$" + L3 + "$$" in note, s19 or rap)
        verif("plus de tirets sur la diapositive 19", s19 and "------" not in s19, s19)
        verif("le reste de la diapositive 19 est intact", "LE PLAN (CYCLE) DE RENTABILITE" in s19 and "**Return on Equity (ROE)**" in s19, s19)
        verif("aucune autre diapositive n'a changé", {k: v for k, v in avant.items() if k != 19} == {k: v for k, v in apres.items() if k != 19})
        f0 = (rap.get("formules") or [{}])[0]
        verif("rapport", f0.get("id") == "p19-f01" and f0.get("accepte") is True and f0.get("a_verifier") == "" and f0.get("diapo") == 19
              and f0.get("nom") == "Return on Equity (ROE)" and "640" in f0.get("texte_origine", ""), rap.get("formules"))
        verif("rapport : concepts", rap.get("concepts") == 0, rap.get("concepts"))
        # Review Focus 4 : nom absent de la diapositive → « Formule »
        ecrire_sortie("agent_formules_01", {"zones": [dict(Z, nom="Formule de DuPont")]})
        note, _, rap = assembler()
        verif("nom inventé → Formule", "> [!success] Formule\n> $$" + L1 + "$$" in note and "DuPont" not in note
              and rap["formules"][0]["nom"] == "Formule", rap.get("formules"))
        # illisible → aucun encadré, blocs mot pour mot comme avant
        ecrire_sortie("agent_formules_01", {"zones": [dict(Z, lisible=False, latex=None)]})
        note, apres, rap = assembler()
        verif("illisible : repli sur les blocs", "[!success]" not in note and apres == avant and rap["formules"][0]["accepte"] is False
              and rap["formules"][0]["a_verifier"] != "", rap.get("formules"))
        # Review Focus 2 : nombre faux → même repli, a_verifier cite le nombre
        ecrire_sortie("agent_formules_01", {"zones": [dict(Z, latex=L1 + "\n" + L2.replace("640", "641") + "\n" + L3)]})
        note, apres, rap = assembler()
        verif("nombre faux : repli, nombre cité", "[!success]" not in note and apres == avant and rap["formules"][0]["accepte"] is False
              and "641" in rap["formules"][0]["a_verifier"], rap.get("formules"))
    finally:
        shutil.rmtree(W, ignore_errors=True)
else:
    print("(cs_seance10.pdf absent : essais réels de la tâche 4 sautés)")

# ───────── Tâche 5 : mode document, passe formules et encadré LaTeX ─────────
# Dossier de travail fabriqué à la main : une unité native, deux zones texte, image blanche ; vraie chaîne de scripts
# (preparer_agents → valide_json → assemble → controle), sans PDF.
import subprocess
from PIL import Image
SCR5 = os.path.join(ICI, "..", "programme", "skill", "scripts")
CH5 = os.path.join(ICI, "..", "programme", "skill", "charte.yaml")
PHRASE5 = "Le coût du capital pondère les sources de financement."
WACC5 = "WACC = E/V × rE + D/V × rD × (1 − t)"
LATEX5 = r"WACC = \frac{E}{V} r_E + \frac{D}{V} r_D (1-t)"


def lancer5(*args):
    return subprocess.run([sys.executable, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")


def fabriquer5(lignes_formule):
    """inventaire d'une unité (phrase, puis zone de formule), Agent Texte : seconde zone `callout: formule « WACC »`."""
    W = tempfile.mkdtemp()
    os.makedirs(os.path.join(W, "pages"))
    Image.new("RGB", (1000, 800), "white").save(os.path.join(W, "pages", "p01.png"))
    def zone(i, y, lignes):
        return {"id": f"p01-z0{i}", "type": "texte", "bbox": [100, y, 900, y + 40 * len(lignes)],
                "lignes": [[{"texte": l, "gras": False, "taille": 11.0}] for l in lignes], "texte_natif": "\n".join(lignes)}
    inv = {"source": "essai.pdf", "unites": [{"id": "p01", "page": 1, "cote": None, "scannee": False, "image": "pages/p01.png",
                                              "taille": [1000, 800], "zones": [zone(1, 100, [PHRASE5]), zone(2, 300, lignes_formule)]}]}
    for nom, contenu in (("inventaire.json", inv), ("rejets.json", [])):
        with open(os.path.join(W, nom), "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False)
    lancer5(os.path.join(SCR5, "preparer_agents.py"), W, CH5).check_returncode()
    ecrire5(W, "agent_texte_01", {"zones": [
        {"zone": "p01-z01", "role": "paragraphe", "niveau": None, "source": "natif", "texte": None, "callout": None},
        {"zone": "p01-z02", "role": "paragraphe", "niveau": None, "source": "natif", "texte": None, "callout": {"type": "formule", "titre": "WACC"}}]})
    return W


def ecrire5(W, lot, sortie):
    os.makedirs(os.path.join(W, "lots", lot), exist_ok=True)       # lot absent (passe non faite) : sortie ignorée par l'index
    with open(os.path.join(W, "lots", lot, "sortie.json"), "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False)


def index5(W):
    with open(os.path.join(W, "lots", "index.json"), encoding="utf-8") as f:
        return [os.path.basename(x) for x in json.load(f)]


def assembler5(W):
    """valide_json + assemble.py + controle.py → (note, rapport, controle, dossier d'images) ; note "" si échec."""
    v = lancer5(os.path.join(SCR5, "valide_json.py"), W, CH5)
    a_ = lancer5(os.path.join(SCR5, "assemble.py"), W, "--titre", "Cout du capital", "--sigle", "FIN", "--date", "2026-11-23")
    if v.returncode or a_.returncode:
        return "", {"erreur": (v.stdout[-500:], a_.stderr[-800:])}, {}, ""
    k = lancer5(os.path.join(SCR5, "controle.py"), W, CH5)
    liv = os.path.join(W, "livraison")
    with open(os.path.join(liv, "rapport.json"), encoding="utf-8") as f:
        rap = json.load(f)
    with open(os.path.join(liv, rap["dossier"], rap["note"]), encoding="utf-8") as f:
        note = f.read()
    ctl = {"erreur": k.stderr[-800:]}
    if not k.returncode:
        with open(os.path.join(liv, "controle.json"), encoding="utf-8") as f:
            ctl = json.load(f)
    return note, rap, ctl, os.path.join(liv, rap["dossier"], rap["dossier_images"])


def formules5(W):
    r = lancer5(os.path.join(SCR5, "preparer_agents.py"), "--formules", W, CH5)
    return r.returncode, r.stdout, [x for x in index5(W) if x.startswith("agent_formules")]


# note produite par le code d'avant la tâche 5 (encadré avec le texte brut)
NOTE5_AVANT = ('---\ntype: document\ntitre: "Cout du capital"\ndate: 2026-11-23\nstatus: à traiter\nsource: essai.pdf\n---\n\n'
               + PHRASE5 + "\n\n> [!success] Formule\n> " + WACC5 + "\n")
W5 = fabriquer5([WACC5])
W6 = None
try:
    note, rap, ctl, dimg = assembler5(W5)
    verif("T5 sans sortie d'Agent Formules : note identique à avant", note == NOTE5_AVANT, (note, rap))
    verif("T5 sans sortie d'Agent Formules : rapport sans formules, contrôle OK", "formules" not in rap and ctl.get("ok") is True, (rap, ctl))
    code, sortie, lots = formules5(W5)
    crop5 = os.path.join(W5, "lots", "agent_formules_01", "img", "p01-z02.png")
    verif("T5 lot de formule créé", code == 0 and lots == ["agent_formules_01"] and os.path.isfile(crop5), (code, sortie, lots))
    if os.path.isfile(crop5):
        with Image.open(crop5) as im:
            verif("T5 recadrage = zone + marge 8", im.size == (800 + 16, 40 + 16), im.size)
    try:
        with open(os.path.join(W5, "lots", "agent_formules_01", "lot.json"), encoding="utf-8") as f:
            lj5 = json.load(f)
        with open(os.path.join(W5, "lots", "agent_formules_01", "consigne.md"), encoding="utf-8") as f:
            e5 = next((json.loads(l[2:]) for l in f.read().split("\n") if l.startswith("- {")), {})
    except OSError:
        lj5, e5 = {}, {}
    verif("T5 lot.json et entrée", lj5 == {"agent": "agent_formules", "zones": ["p01-z02"]}
          and e5 == {"zone": "p01-z02", "image": "img/p01-z02.png", "texte": WACC5, "contexte": ""}, (lj5, e5))
    code, sortie, lots = formules5(W5)
    verif("T5 relance de --formules : aucun lot en double", code == 0 and lots == ["agent_formules_01"]
          and len(index5(W5)) == len(set(index5(W5))) and "1" in sortie, (sortie, index5(W5)))
    F5 = {"zone": "p01-z02", "lisible": True, "latex": LATEX5, "affichage": "bloc", "nom": "WACC"}
    if lots:
        ecrire5(W5, "agent_formules_01", {"zones": [F5]})
    note, rap, ctl, dimg = assembler5(W5)
    verif("T5 LaTeX seul dans l'encadré", "> [!success] WACC\n> $$" + LATEX5 + "$$" in note and "E/V × rE" not in note
          and PHRASE5 in note, note or rap)
    verif("T5 contrôle : aucun texte manquant pour la zone de formule", ctl.get("texte_manquant") == [] and ctl.get("ok") is True, ctl)
    f5 = (rap.get("formules") or [{}])[0]
    verif("T5 rapport : formule acceptée, texte d'origine", f5.get("zone") == "p01-z02" and f5.get("page") == 1 and f5.get("accepte") is True
          and f5.get("a_verifier") == "" and f5.get("nom") == "WACC" and "E/V" in f5.get("texte_origine", "") and f5.get("capture") is None,
          rap.get("formules"))
    verif("T5 acceptée : aucune capture dans le dossier d'images", os.path.isdir(dimg) and os.listdir(dimg) == [], dimg and os.listdir(dimg))
    # formule refusée (nombre faux) → capture de la zone dans l'encadré
    ecrire5(W5, "agent_formules_01", {"zones": [dict(F5, latex=LATEX5.replace("1-t", "2-t"))]})
    note, rap, ctl, dimg = assembler5(W5)
    cap5 = "FIN_formule_p1_1.png"
    verif("T5 refusée : encadré = capture", "> [!success] WACC\n> ![[" + cap5 + "]]\n" in note and note.count(cap5) == 1
          and "$$" not in note and "E/V × rE" not in note, note or rap)
    verif("T5 refusée : fichier de capture créé", os.path.isfile(os.path.join(dimg, cap5)), dimg and os.listdir(dimg))
    f5 = (rap.get("formules") or [{}])[0]
    verif("T5 refusée : rapport", f5.get("accepte") is False and "2" in f5.get("a_verifier", "") and f5.get("capture") == cap5
          and f5.get("nom") == "WACC" and "E/V" in f5.get("texte_origine", ""), rap.get("formules"))
    verif("T5 refusée : contrôle OK (texte sauté, capture référencée une fois)", ctl.get("ok") is True and ctl.get("texte_manquant") == [], ctl)
    # capture effacée après l'assemblage → anomalie claire du contrôle
    os.remove(os.path.join(dimg, cap5))
    k5 = lancer5(os.path.join(SCR5, "controle.py"), W5, CH5)
    with open(os.path.join(W5, "livraison", "controle.json"), encoding="utf-8") as f:
        ctl = json.load(f)
    verif("T5 contrôle : capture absente signalée", ctl.get("ok") is False
          and any(cap5 in x and "capture de formule" in x for x in ctl.get("images", [])), ctl.get("images"))
    # de nouveau acceptée : l'ancienne capture ne reste pas dans le dossier d'images
    ecrire5(W5, "agent_formules_01", {"zones": [dict(F5, latex=LATEX5.replace("1-t", "2-t"))]})
    assembler5(W5)
    ecrire5(W5, "agent_formules_01", {"zones": [F5]})
    note, rap, ctl, dimg = assembler5(W5)
    verif("T5 réacceptée : ancienne capture retirée, contrôle OK", os.listdir(dimg) == [] and ctl.get("ok") is True, (os.listdir(dimg), ctl))
    # Review Focus 2 : la zone de formule porte aussi une phrase avec un nombre que le LaTeX ne reprend pas
    W6 = fabriquer5([WACC5, "Avec un taux d'impôt de 25 %, le coût de la dette baisse."])
    code, _, lots = formules5(W6)
    if lots:
        ecrire5(W6, "agent_formules_01", {"zones": [F5]})
    note, rap, ctl, dimg = assembler5(W6)
    f6 = (rap.get("formules") or [{}])[0]
    verif("T5 Focus 2 : phrase avec nombre → refus et capture", "![[FIN_formule_p1_1.png]]" in note and "$$" not in note
          and os.path.isfile(os.path.join(dimg, "FIN_formule_p1_1.png")) and f6.get("accepte") is False and f6.get("a_verifier"), (note, rap))
    verif("T5 Focus 2 : texte d'origine complet dans le rapport, contrôle OK", "25 %" in f6.get("texte_origine", "") and ctl.get("ok") is True, (f6, ctl))
finally:
    shutil.rmtree(W5, ignore_errors=True)
    if W6:
        shutil.rmtree(W6, ignore_errors=True)

# ───────── Tâche 6 : corrections après relecture (lots, consignes, surlignage, OCR, UTF-8) ─────────
import contextlib, io
# B1 : --lots-diapo retire aussi les lots de l'Agent Formules (en aval), index filtré écrit avant les suppressions
W7 = tempfile.mkdtemp()
_orig7 = (assemble_slides.charger, assemble_slides.contenu_diapos, shutil.rmtree)
try:
    lots7 = os.path.join(W7, "lots")
    noms7 = ["agent_texte_01", "agent_diapo_01", "agent_formules_01", "agent_formules_02"]
    for n in noms7:
        os.makedirs(os.path.join(lots7, n))
    with open(os.path.join(lots7, "index.json"), "w", encoding="utf-8") as f:
        json.dump([os.path.join(lots7, n) for n in noms7], f)
    vus7 = []                                       # (dossier supprimé, index au moment de la suppression)
    def rm7(p, *a, **k):
        vus7.append((os.path.basename(p), index5(W7)))
        _orig7[2](p, *a, **k)
    assemble_slides.charger = lambda t: (None, None, {})
    assemble_slides.contenu_diapos = lambda *a: ([], None, None)
    shutil.rmtree = rm7
    with contextlib.redirect_stdout(io.StringIO()):
        assemble_slides.lots_diapo(W7, "essai.pdf", CH5)
    shutil.rmtree = _orig7[2]
    verif("T6 B1 --lots-diapo : lots agent_diapo et agent_formules retirés de l'index", index5(W7) == ["agent_texte_01"], index5(W7))
    verif("T6 B1 --lots-diapo : dossiers retirés du disque", sorted(os.listdir(lots7)) == ["agent_texte_01", "index.json"], os.listdir(lots7))
    verif("T6 B1 index filtré écrit avant chaque suppression", len(vus7) == 3 and all(n not in idx for n, idx in vus7), vus7)
finally:
    assemble_slides.charger, assemble_slides.contenu_diapos, shutil.rmtree = _orig7
    shutil.rmtree(W7, ignore_errors=True)

# B2 : séparateur de milliers en espace fine accepté ; consigne de l'Agent Formules
for o7 in ("Total = 10’120", "Total = 10'120"):
    verif(f"T6 B2 10\\,120 fidèle à « {o7} »", assemble.latex_fidele([r"\text{Total} = 10\,120"], o7) == (True, ""),
          assemble.latex_fidele([r"\text{Total} = 10\,120"], o7))
verif("T6 B2 10\\,121 refusé", assemble.latex_fidele([r"\text{Total} = 10\,121"], "Total = 10’120")[0] is False)
with open(os.path.join(ICI, "..", "programme", "skill", "agents", "formules.md"), encoding="utf-8") as f:
    cons7 = f.read()
verif("T6 B2 consigne : nom en une phrase, capture (mode document), milliers", cons7.count("`nom`") == 1
      and "copié tel quel ; sinon null." in cons7 and "capture (mode document)" in cons7 and r"`10\,120`" in cons7, cons7)


def manuscrit7(W, cible_texte):
    """Lot de l'Agent Manuscrit écrit à la main : un soulignement « appui » sur la zone de formule."""
    d = os.path.join(W, "lots", "agent_manuscrit_01")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "lot.json"), "w", encoding="utf-8") as f:
        json.dump({"agent": "agent_manuscrit", "unites": ["p01"]}, f)
    ecrire5(W, "agent_manuscrit_01", {"marques": [{"zone": "p01-z02", "type": "soulignement", "lisible": True, "texte": None,
                                                   "role": "appui", "cible_zone": "p01-z02", "cible_texte": cible_texte, "important": False}]})
    with open(os.path.join(W, "lots", "index.json"), encoding="utf-8") as f:
        idx = json.load(f)
    with open(os.path.join(W, "lots", "index.json"), "w", encoding="utf-8") as f:
        json.dump(idx + [d], f)


W8 = fabriquer5([WACC5])
W9 = None
try:
    # B5 : rejets_final.json en UTF-8 (caractères hors cp1252 compris)
    with open(os.path.join(W8, "rejets.json"), "w", encoding="utf-8") as f:
        json.dump([{"zone": "p01-z09", "raison": "filigrane", "texte": "Coût − confidentiel ≥ 2"}], f, ensure_ascii=False)
    note, rap, ctl, dimg = assembler5(W8)
    try:
        with open(os.path.join(W8, "livraison", "rejets_final.json"), encoding="utf-8") as f:
            rj8 = json.load(f)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        rj8 = repr(e)
    verif("T6 B5 rejets_final.json lisible en UTF-8", isinstance(rj8, list) and any(r.get("texte") == "Coût − confidentiel ≥ 2" for r in rj8), (rj8, rap))
    # B3 : surlignage manuscrit sur la zone de formule → LaTeX refusé, capture
    code, _, lots = formules5(W8)
    if lots:
        ecrire5(W8, "agent_formules_01", {"zones": [{"zone": "p01-z02", "lisible": True, "latex": LATEX5, "affichage": "bloc", "nom": "WACC"}]})
    note, rap, ctl, dimg = assembler5(W8)
    verif("T6 B3 sans surlignage : LaTeX accepté", "$$" + LATEX5 + "$$" in note, note or rap)
    manuscrit7(W8, "WACC")
    note, rap, ctl, dimg = assembler5(W8)
    f8 = (rap.get("formules") or [{}])[0]
    verif("T6 B3 surlignage sur la formule : capture, pas de LaTeX", "> [!success] WACC\n> ![[FIN_formule_p1_1.png]]" in note and "$$" not in note
          and os.path.isfile(os.path.join(dimg, "FIN_formule_p1_1.png")), note or rap)
    verif("T6 B3 rapport : refusée, « surlignage manuscrit sur la formule »", f8.get("accepte") is False
          and f8.get("a_verifier") == "surlignage manuscrit sur la formule" and f8.get("capture") == "FIN_formule_p1_1.png", rap.get("formules"))
    verif("T6 B3 contrôle OK", ctl.get("ok") is True, ctl)
    # B4 : zone de formule d'une page scannée → la divergence OCR reste contrôlée
    W9 = fabriquer5([WACC5])
    with open(os.path.join(W9, "inventaire.json"), encoding="utf-8") as f:
        inv9 = json.load(f)
    inv9["unites"][0]["scannee"] = True
    for z in inv9["unites"][0]["zones"]:
        z["texte_ocr"] = z.pop("texte_natif")
    inv9["unites"][0]["zones"][1]["texte_ocr"] = "Lorem ipsum dolor sit amet consectetur adipiscing elit sed"
    with open(os.path.join(W9, "inventaire.json"), "w", encoding="utf-8") as f:
        json.dump(inv9, f, ensure_ascii=False)
    ecrire5(W9, "agent_texte_01", {"zones": [
        {"zone": "p01-z01", "role": "paragraphe", "niveau": None, "source": "vision", "texte": PHRASE5, "callout": None},
        {"zone": "p01-z02", "role": "paragraphe", "niveau": None, "source": "vision", "texte": WACC5, "callout": {"type": "formule", "titre": "WACC"}}]})
    code, _, lots = formules5(W9)
    if lots:
        ecrire5(W9, "agent_formules_01", {"zones": [{"zone": "p01-z02", "lisible": True, "latex": LATEX5, "affichage": "bloc", "nom": "WACC"}]})
    note, rap, ctl, dimg = assembler5(W9)
    verif("T6 B4 scan : formule acceptée", "$$" + LATEX5 + "$$" in note and (rap.get("formules") or [{}])[0].get("accepte") is True, note or rap)
    verif("T6 B4 scan : divergence OCR de la zone de formule signalée, pas la zone fidèle",
          ctl.get("divergences_scan") == ["p01-z02"] and ctl.get("texte_manquant") == [], ctl)
finally:
    shutil.rmtree(W8, ignore_errors=True)
    if W9:
        shutil.rmtree(W9, ignore_errors=True)

# ───────── Vague finale B : raison sans sortie (F5), masquées (F6), charger (F7), blocs absents (F8) ─────────
import json, os, shutil, tempfile
import assemble, assemble_slides
verif("VB F5 sans sortie d'agent : raison dédiée", assemble.encadre_formule("F", None, "x = 2") == (None, "pas de sortie de l'Agent Formules"))
verif("VB F5 non lisible : raison inchangée", assemble.encadre_formule("F", {"lisible": False}, "x = 2")[1] == "formule non lisible")
def BB(md, x0=0, y=0, titre=False):
    return {"md": md, "titre": titre, "taille": 10, "bbox": [x0, y, x0 + 30, y + 10]}
def DM(blocs, **u):
    return {"u": dict({"id": "p1"}, **u), "blocs": blocs, "dims": (100, 100)}
lin = [BB("Titre", titre=True), BB("ligne un", y=20), BB("ligne deux", y=40)]
cote = [BB("Titre", titre=True), BB("gauche", 0, 40), BB("droite", 50, 40)]
etape = [BB("Titre", titre=True), BB("1", y=20), BB("texte étape", y=40)]
verif("VB F6 masquée linéaire non envoyée", not assemble_slides.besoin_structure(DM(lin, masquee=True)))
verif("VB F6 masquée côte à côte envoyée", assemble_slides.besoin_structure(DM(cote, masquee=True)))
verif("VB F6 masquée à bloc court envoyée", assemble_slides.besoin_structure(DM(etape, masquee=True)))
verif("VB F6 masquée à 2 blocs non envoyée", not assemble_slides.besoin_structure(DM(cote[:2], masquee=True)))
verif("VB F6 non masquée linéaire : règle de la tâche 3", assemble_slides.besoin_structure(DM(lin[:2])))
verif("VB F6 scannée côte à côte non envoyée", not assemble_slides.besoin_structure(DM(cote, scannee=True, masquee=True)))
WB = tempfile.mkdtemp()
try:
    for n, v in (("inventaire.json", {"unites": []}), ("rejets.json", [])):
        with open(os.path.join(WB, n), "w", encoding="utf-8") as f:
            json.dump(v, f)
    os.makedirs(os.path.join(WB, "lots"))
    lots_b = {"agent_formules_01": ("```json\n" + json.dumps({"zones": [{"zone": "p01-z02", "lisible": True, "latex": "x = 2"}]}) + "\n```", "agent_formules"),
              "agent_texte_01": ("{pas du json", "agent_texte"),
              "agent_texte_02": (json.dumps({"autre": []}), "agent_texte"),
              "agent_plan_01": (json.dumps({"debuts": [{"item": "A"}]}), "agent_plan")}
    for nom, (brut, agent) in lots_b.items():
        os.makedirs(os.path.join(WB, "lots", nom))
        with open(os.path.join(WB, "lots", nom, "lot.json"), "w", encoding="utf-8") as f:
            json.dump({"agent": agent}, f)
        with open(os.path.join(WB, "lots", nom, "sortie.json"), "w", encoding="utf-8") as f:
            f.write(brut)
    with open(os.path.join(WB, "lots", "index.json"), "w", encoding="utf-8") as f:
        json.dump([os.path.join("lots", n) for n in lots_b], f)
    try:
        _, _, sb = assemble.charger(WB)
        verif("VB F7 clôture ```json retirée", sb["agent_formules"].get("p01-z02", {}).get("latex") == "x = 2", sb)
        verif("VB F7 sorties illisibles ignorées et notées", sorted(x["lot"] for x in sb["illisibles"]) == ["agent_texte_01", "agent_texte_02"]
              and sb["agent_texte"] == {} and sb["agent_plan"] == [{"item": "A"}], sb)
    except Exception as e:
        verif("VB F7 charger sans plantage", False, repr(e))
finally:
    shutil.rmtree(WB, ignore_errors=True)
blocs_b = {"b01": BB("Titre", titre=True), "b02": BB("Coût moyen", y=20)}
try:
    rb = assemble_slides.rendu_structure([{"role": "titre", "blocs": ["b01"]}, {"role": "concept", "nom": "Coût"},
                                          {"role": "formule"}, {"role": "formule", "blocs": None}], blocs_b, uid="p2")
    verif("VB F8 formule et concept sans blocs : pas d'erreur", [x["id"] for x in rb[3]] == ["p2-f01", "p2-f02"] and all(x["blocs"] == [] for x in rb[3]), rb)
except Exception as e:
    verif("VB F8 formule et concept sans blocs : pas d'erreur", False, repr(e))

ok = sum(1 for _, c in res if c)
print(f"\nOK {ok}/{len(res)}")
sys.exit(0 if ok == len(res) else 1)
