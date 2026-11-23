# Chantier 2A — Formules et notions dans le convertisseur : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Le convertisseur écrit, dans le corps de chaque leçon, un encadré `[!success]` avec la formule en LaTeX pour chaque formule et un encadré `[!info]` pour chaque notion définie, en mode diapositive comme en mode document, sans jamais retirer ni modifier le texte d'origine.

**Architecture:** En mode diapositive, l'Agent Diapo (qui ne fait que désigner des blocs) reçoit deux rôles, `formule` et `concept` ; une nouvelle passe recadre chaque formule sur l'image de la diapositive et l'envoie à l'Agent Formules, qui n'avait encore jamais tourné. En mode document, une passe semblable part des zones que l'Agent Texte a marquées `formule`. Une seule fonction de rendu, partagée par les deux assembleurs, écrit l'encadré : le LaTeX seul, après vérification par script de sa fidélité au texte d'origine.

**Tech Stack:** Python 3 (PyMuPDF, Pillow, PyYAML, jsonschema : déjà utilisés par le skill), sous-agents Claude Code décrits dans `programme/skill/SKILL.md`.

**Spec:** `docs/superpowers/specs/2026-11-22-plan-moodle-design.md`, sections 7.0 (point 3), 7.6 et 7.7.

## Constats de la cartographie (23.11.2026) qui cadrent ce plan

1. **L'Agent Formules n'a jamais tourné** : aucun inventaire ne produit de zone `type: "formule"`, donc aucun lot `agent_formules` n'est créé (`preparer_agents.py:67-68`, `118-129`).
2. **L'Agent Diapo ne voit que certaines diapositives** : `besoin_structure()` (`assemble_slides.py:511-526`) ne retient que les diapositives à blocs côte à côte.
3. **Garde-fou « mêmes mots »** : `appliquer_structure()` (`assemble_slides.py:673-677`) rejette la structure d'une diapositive dont le rendu n'a pas exactement les mots des blocs.
4. Les blocs du mode diapositive (`b01`, `b02`…) sont recalculés par `contenu_diapos()` ; en PDF leur `bbox` est en points, l'image de l'unité en pixels (`ech = u["taille"][0] / page.rect.width`, l. 411).
5. `controle.py` (mode document) cherche le texte de chaque zone en suite contiguë ; il ignore la ligne de titre d'un encadré et le préfixe `>`. Du LaTeX placé **avant** le texte intact ne déclenche rien ; du LaTeX **à la place** du texte déclenche `texte_manquant`.

## Global Constraints

- **Forme d'un encadré de formule** (décision de Vincent du 23.11.2026, spec 7.7 point 3), identique dans les deux modes : **le LaTeX seul**, une ligne `$$…$$` par ligne de la formule ; le texte d'origine de la formule n'est plus dans la note.
  ```
  > [!success] <nom ou « Formule »>
  > $$<ligne 1>$$
  > $$<ligne 2>$$
  ```
  `affichage: ligne` → `$…$`.
- **Une formule = un encadré** : toutes les lignes d'une même formule sur une diapositive (formule, exemple chiffré, lecture en mots) forment un seul élément `formule` et un seul encadré.
- **Fidélité vérifiée par script** : le LaTeX n'est accepté que si chaque nombre et chaque mot d'au moins 2 lettres du LaTeX (hors commandes comme `\frac`, `\text`, `\times`) figurent dans le texte d'origine, et si chaque nombre du texte d'origine figure dans le LaTeX. Nombres comparés sans séparateur de milliers (`10'120` = `10120` = `10{,}120`).
- **Formule refusée** (non lisible, LaTeX vide ou infidèle) : en mode diapositive, les blocs gardent leur rendu actuel mot pour mot, sans encadré, et le rapport la signale `a_verifier` ; en mode document, l'encadré contient la capture `![[<fichier>]]` de la zone (règle `doute: capture`).
- **Texte d'origine conservé hors de la note** : `rapport_slides.json › formules[*].texte_origine` (diapositives), `rapport.json › formules[*].texte_origine` (documents).
- **Le reste du texte reste intact** : tout bloc ou toute zone qui n'est pas une formule acceptée est recopié mot pour mot, comme aujourd'hui. Un encadré de notion entoure le texte d'origine sans le modifier.
- **Nom** : jamais inventé. Le nom proposé par un agent n'est gardé que s'il figure mot pour mot (casse et espaces normalisés) dans le texte de la diapositive ou de la zone ; sinon « Formule » ou « Concept ».
- **Encadré de notion** : `> [!info] <nom ou « Concept »>` autour du texte d'origine, mot pour mot.
- Les délimiteurs `$` éventuels dans la réponse de l'agent sont retirés ; un LaTeX sur plusieurs lignes (retours à la ligne, ou double antislash) donne une ligne `$$…$$` par ligne non vide.
- Une diapositive dont la structure est rejetée par le garde-fou retombe sur le rendu linéaire actuel : aucune perte de texte, aucun encadré.
- Fichiers du skill modifiés seulement dans `programme/skill/`. La copie de référence (artifact « Convertisseur Obsidian fichiers ») n'est publiée qu'à la tâche 8, avec l'accord de Vincent, selon la section « Maintenance du programme » de `SKILL.md`.
- Les PDF réels (`tests/pdf_reels/`) restent hors dépôt ; les tests committés fonctionnent sans eux et font les vérifications supplémentaires s'ils sont présents.
- Lancer les tests depuis la copie courte (le chemin du dépôt dépasse MAX_PATH) : `git archive HEAD | tar -x -C <scratchpad>/nr`, en y copiant `tests/pdf_reels/` à la main pour les essais réels.
- Commits avec `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.

## Review Focus

1. Formule dessinée en image, sans aucun bloc de texte (supports d'AFI) : l'Agent Diapo ne peut pas la désigner. Rien ne doit casser ; la diapositive garde son rendu actuel. Limite connue, notée dans la charte (tâche 7). Test en tâche 3 (diapositive sans élément `formule`).
2. L'Agent Diapo ou l'Agent Texte marque `formule` un bloc qui contient aussi une phrase ordinaire : la vérification de fidélité échoue (nombres ou mots manquants), le texte reste mot pour mot ou la capture le montre. Test en tâches 4 et 5.
3. L'Agent Formules renvoie `"$$ROE = …$$"`, ou un LaTeX sur trois lignes : délimiteurs retirés, trois lignes `$$…$$` dans un seul encadré. Test en tâches 1 et 4.
4. Nom proposé absent de la diapositive (« Formule de DuPont » alors que la diapositive écrit « Return on Equity (ROE) ») : titre « Formule ». Test en tâche 4.
5. Structure rejetée par le garde-fou des mots : la diapositive retombe sur le rendu linéaire, la note contient tous les mots, `structure_diapos.json` le signale. Test en tâche 3.

---

### Task 1: Banc d'essai du convertisseur et rendu partagé d'un encadré de formule

**Files:**
- Create: `tests/essai_convertisseur.py` (importe les scripts de `programme/skill/scripts` par `sys.path` ; style `verif(nom, cond, detail)`, bilan, code de sortie 1)
- Modify: `programme/skill/scripts/assemble.py` (à côté de `callout()`, l. 203-205)

**Interfaces:**
- Produces: `assemble.nom_verifie(nom: str | None, texte: str, defaut: str) -> str` : `nom` nettoyé (une ligne, 80 caractères au plus) s'il figure dans `texte` après normalisation (minuscules, espaces multiples réduits, gras `**` retiré) ; sinon `defaut`.
- Produces: `assemble.latex_lignes(latex: str | None) -> list[str]` : découpe sur les retours à la ligne et sur le double antislash, retire les délimiteurs `$`/`$$` de chaque ligne, retire les lignes vides.
- Produces: `assemble.latex_fidele(lignes: list[str], texte_origine: str) -> tuple[bool, str]` : la règle « Fidélité vérifiée par script » ; retourne `(True, "")` ou `(False, <raison courte : « mot absent du document : xxx », « nombre absent du LaTeX : 640 »>)`.
- Produces: `assemble.encadre_formule(nom: str, f: dict | None, texte_origine: str, capture: str | None = None) -> tuple[str | None, str]` : `f` = sortie de l'Agent Formules (`{"lisible", "latex", "affichage", "nom"}`) ou `None`. Retourne `(encadré, "")` si `f` est lisible et fidèle (LaTeX seul, forme des Global Constraints, via `callout("success", nom, corps)` existant) ; sinon `(encadré contenant la seule ligne "![[capture]]", raison)` si `capture` est donné ; sinon `(None, raison)` : l'appelant garde alors son rendu mot pour mot.

- [ ] **Step 1 : écrire les vérifications**

```python
import assemble
verif("nom présent", assemble.nom_verifie("Return on  Equity (ROE)", "LE PLAN\n**Return on Equity (ROE)**\nROE = …", "Formule") == "Return on Equity (ROE)")
verif("nom absent → défaut", assemble.nom_verifie("Formule de DuPont", "Return on Equity (ROE)", "Formule") == "Formule")
verif("nom vide → défaut", assemble.nom_verifie(None, "x", "Concept") == "Concept")
ORIG = "Net Income Sales Assets\nROE = ------- * ------ * ---------\nSales Assets Shareholders' Equity\n640 10'120 3'996\nROE = ---- * ------ * ------ = 22.5%\n10'120 3'996 2'886"
L1 = "ROE = \\frac{\\text{Net Income}}{\\text{Sales}} \\times \\frac{\\text{Sales}}{\\text{Assets}} \\times \\frac{\\text{Assets}}{\\text{Shareholders' Equity}}"
L2 = "ROE = \\frac{640}{10'120} \\times \\frac{10'120}{3'996} \\times \\frac{3'996}{2'886} = 22.5\\%"
verif("lignes et délimiteurs", assemble.latex_lignes("$$" + L1 + "$$\n\n$$" + L2 + "$$") == [L1, L2])
verif("fidèle", assemble.latex_fidele([L1, L2], ORIG) == (True, ""))
verif("mot ajouté refusé", assemble.latex_fidele([L1.replace("Net Income", "Net Profit"), L2], ORIG)[0] is False)
verif("nombre oublié refusé", assemble.latex_fidele([L1], ORIG)[0] is False)        # 640, 22.5… absents du LaTeX
verif("séparateur de milliers toléré", assemble.latex_fidele([L1, L2.replace("10'120", "10{,}120")], ORIG)[0] is True)
f = {"lisible": True, "latex": L1 + "\n" + L2, "affichage": "bloc", "nom": None}
e, raison = assemble.encadre_formule("Return on Equity (ROE)", f, ORIG)
verif("encadré : LaTeX seul, deux lignes", e == "> [!success] Return on Equity (ROE)\n> $$" + L1 + "$$\n> $$" + L2 + "$$" and raison == "")
verif("texte d'origine absent de l'encadré", "-------" not in e)
verif("en ligne", assemble.encadre_formule("F", {"lisible": True, "latex": "x = 2", "affichage": "ligne"}, "x = 2")[0] == "> [!success] F\n> $x = 2$")
verif("non lisible sans capture", assemble.encadre_formule("F", {"lisible": False, "latex": None}, "abc")[0] is None)
verif("non lisible avec capture", assemble.encadre_formule("F", {"lisible": False, "latex": None}, "abc", "C_formule_p19_f01.png")[0] == "> [!success] F\n> ![[C_formule_p19_f01.png]]")
verif("infidèle : raison donnée", "Profit" in assemble.encadre_formule("F", {"lisible": True, "latex": "ROE = \\text{Net Profit}"}, "ROE = Net Income")[1])
```

(Ajuster les attentes exactes à la forme réelle produite par `callout()` si elle ajoute une ligne vide finale : la lire d'abord, et garder la structure titre / lignes LaTeX.)

- [ ] **Step 2 : lancer, vérifier l'échec** — Run: `python tests/essai_convertisseur.py` — Expected: `AttributeError: module 'assemble' has no attribute 'nom_verifie'`.
- [ ] **Step 3 : implémenter les quatre fonctions dans `assemble.py`.**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Convertisseur : rendu partagé d'un encadré de formule ».

---

### Task 2: Rôles `formule` et `concept` de l'Agent Diapo (charte, consigne, validation)

**Files:**
- Modify: `programme/skill/charte.yaml` (schéma `agent_diapo`, l. 330-358 ; énumération des rôles l. 353)
- Modify: `programme/skill/agents/diapo.md`
- Modify: `programme/skill/scripts/valide_json.py` (bloc `agent_diapo`, l. 69-92)
- Test: `tests/essai_convertisseur.py`

**Interfaces:**
- Produces dans le schéma : `role` ∈ `[titre, sous_titre, paragraphe, liste, grille, retirer, formule, concept]` ; nouveau champ facultatif `nom: {type: [string, "null"], maxLength: 80}` sur un élément.
- Produces dans `valide_json.valider_lot` : un élément `formule` ou `concept` doit avoir `blocs` non vide ; `nom` n'est permis que sur ces deux rôles ; la règle « chaque bloc exactement une fois » compte leurs `blocs` (déjà le cas, à vérifier par le test).
- Produces dans `agents/diapo.md`, règle 3, deux rôles de plus et une règle 7 :
  - `formule` : les blocs qui forment **une** formule ou une égalité de calcul (numérateur, barre de fraction dessinée en tirets, dénominateur, signe `=`, résultat chiffré). **Un seul élément par formule** : la formule, son exemple chiffré et sa lecture en mots, quand ils se suivent sur la diapositive, vont dans le même élément, blocs dans l'ordre de lecture. N'y mets aucun bloc de phrase ordinaire. Dans le doute entre formule et simple phrase contenant un `=`, choisis `paragraphe`.
  - `concept` : les blocs où le document **définit** une notion (« X : … », « X désigne … », « Définition », terme suivi de sa définition). `nom` = le terme défini, **copié tel qu'écrit** dans un des blocs ou dans le titre ; `null` si aucun terme net.
  - Règle 7 : « `nom` est le seul texte que tu écris, et seulement pour `concept` : il doit figurer mot pour mot sur la diapositive. Pour `formule`, laisse `nom` à `null` : il sera lu par un autre agent. »

- [ ] **Step 1 : écrire les vérifications** — construire dans un dossier temporaire un lot `agent_diapo` minimal (`lot.json` avec `zones: ["p19"]`, `blocs: {"p19": ["t", "a", "b", "c"]}`, `sortie.json`) et appeler `valide_json.valider_lot(dossier, charte)` (lire sa signature et sa valeur de retour réelles avant d'écrire les attentes) :

```python
ok = {"zones": [{"zone": "p19", "elements": [{"role": "titre", "blocs": ["b01"]}, {"role": "formule", "blocs": ["b02", "b03"]}, {"role": "concept", "blocs": ["b04"], "nom": "ROE"}]}]}
verif("formule et concept acceptés", erreurs(ok) == [])
verif("formule sans blocs refusée", erreurs(remplacer(ok, 1, {"role": "formule", "blocs": []})) != [])
verif("nom sur un paragraphe refusé", erreurs(remplacer(ok, 2, {"role": "paragraphe", "blocs": ["b04"], "nom": "x"})) != [])
verif("bloc oublié toujours refusé", erreurs({"zones": [{"zone": "p19", "elements": [{"role": "formule", "blocs": ["b02"]}]}]}) != [])
```

- [ ] **Step 2 : lancer, vérifier l'échec** (rôle `formule` refusé par le schéma).
- [ ] **Step 3 : modifier la charte, la consigne et `valide_json.py`.**
- [ ] **Step 4 : lancer, vérifier la réussite ; vérifier que la charte se charge** — Run: `python -c "import yaml;yaml.safe_load(open('programme/skill/charte.yaml',encoding='utf-8'))"`.
- [ ] **Step 5 : commit** — « Agent Diapo : rôles formule et concept ».

---

### Task 3: L'Agent Diapo voit toutes les diapositives natives ; rendu des notions ; garde-fou

**Files:**
- Modify: `programme/skill/scripts/assemble_slides.py` (`besoin_structure` l. 511-526 ; `rendu_structure` l. 602-641 ; `appliquer_structure` l. 648-690)
- Test: `tests/essai_convertisseur.py`

**Interfaces:**
- Produces: `besoin_structure(d)` retient toute diapositive non scannée, non masquée, qui a au moins **2 blocs** (les autres conditions actuelles — blocs côte à côte, bloc court — ne sont plus nécessaires, mais restent suffisantes).
- Produces: `rendu_structure(elements, blocs, formules=None, titre_diapo="")` (deux paramètres facultatifs ; valeur de retour inchangée `(titre, corps, retires)`) :
  - `concept` : `callout("info", assemble.nom_verifie(e.get("nom"), <texte de tous les blocs de la diapositive + titre>, "Concept"), <texte des blocs de l'élément, dans l'ordre, mot pour mot>)` ;
  - `formule` : `encadre, raison = assemble.encadre_formule(<nom>, <f>, <texte des blocs>)` où `f = (formules or {}).get(<id de l'élément>)` (identifiant défini en tâche 4). Si `encadre` est `None` (pas de sortie d'agent, ou formule refusée) : les blocs sont rendus comme des `paragraphe`, mot pour mot, sans encadré ; sinon l'encadré remplace ces blocs. `rendu_structure` retourne un quatrième élément, la liste `[{"id", "blocs", "accepte": bool, "raison", "texte_origine"}]` des formules de la diapositive (adapter les appelants).
- Produces: le garde-fou de `appliquer_structure` compare les mots des blocs non retirés **et hors formule acceptée** aux mots du rendu **débarrassé** des lignes de titre d'encadré (`> [!…] …`), des lignes LaTeX (`> $…$`, `> $$…$$`), des lignes de capture (`> ![[…]]`) et du préfixe `>`. Écrire pour cela `mots_du_rendu(corps: list[str]) -> Counter` et l'utiliser à la place du calcul actuel.

- [ ] **Step 1 : écrire les vérifications** (blocs faits à la main, format `{"md", "titre", "taille", "bbox"}` ; lire `ids_blocs` et la forme exacte attendue par `rendu_structure` avant d'écrire) :

```python
blocs = {"b01": "LE PLAN (CYCLE) DE RENTABILITE", "b02": "**ROCE** : Bénéfice d'exploitation / Capitaux utilisés", "b03": "ROE =", "b04": "Net Income", "b05": "--------", "b06": "Sales"}
els = [{"role": "titre", "blocs": ["b01"]}, {"role": "concept", "blocs": ["b02"], "nom": "ROCE"}, {"role": "formule", "blocs": ["b03", "b04", "b05", "b06"]}]
titre, corps, ret = assemble_slides.rendu_structure(els, blocs)
verif("notion en encadré bleu, texte intact", corps[0].startswith("> [!info] ROCE\n> **ROCE** : Bénéfice d'exploitation / Capitaux utilisés"))
verif("formule sans sortie d'agent : texte mot pour mot, aucun encadré vert", not any("[!success]" in c for c in corps) and all(any(m in c for c in corps) for m in ("ROE =", "Net Income", "--------", "Sales")))
els[1]["nom"] = "Rentabilité économique"            # absent de la diapositive
verif("nom inventé → Concept", assemble_slides.rendu_structure(els, blocs)[1][0].startswith("> [!info] Concept\n"))
verif("mots du rendu sans les lignes ajoutées", assemble_slides.mots_du_rendu(["> [!success] Mon nom\n> $$a = b$$", "> [!info] N\n> ROE = x"]) == assemble_slides.mots_du_rendu(["ROE = x"]))
d = {"scannee": False, "blocs": [{"md": "T", "titre": True, "taille": 20, "bbox": [0, 0, 10, 10]}, {"md": "x", "titre": False, "taille": 10, "bbox": [0, 20, 10, 30]}]}
verif("diapositive linéaire à 2 blocs envoyée à l'agent", assemble_slides.besoin_structure(d))
```

Plus un essai de `appliquer_structure` avec une structure qui oublie un mot (garde-fou) : la diapositive garde son `corps` linéaire et `structure_diapos.json` porte le rejet (Review Focus 5) ; et une diapositive sans élément `formule` ni `concept` rend exactement le même texte qu'avant la modification (Review Focus 1).

- [ ] **Step 2 : lancer, vérifier l'échec.**
- [ ] **Step 3 : implémenter.**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Diapositives : notions en encadré, garde-fou des mots adapté ».

---

### Task 4: Passe « formules » du mode diapositive

**Files:**
- Modify: `programme/skill/scripts/assemble_slides.py` (nouvelle fonction `lots_formules` et commande `--lots-formules`, à côté de `lots_diapo` l. 529-573 et de l'analyse des arguments l. 847-848 ; `main()` l. 762-814 ; rapport l. 759-761)
- Modify: `programme/skill/agents/formules.md`
- Test: `tests/essai_convertisseur.py`

**Interfaces:**
- Consumes: sorties validées de l'Agent Diapo (`charger()` → `s["agent_diapo"][uid]`), `contenu_diapos()`, `preparer_agents.recadrer(img, bbox, chemin, marge)` et `preparer_agents.consigne(agent, charte, entrees, dossier)` (importés comme `assemble`).
- Produces: identifiant d'une formule de diapositive : `<uid>-f<NN>` (rang de l'élément `formule` dans la diapositive, à partir de 01), par exemple `p19-f01`.
- Produces: `lots_formules(travail, source, chemin_charte) -> int` (commande `python assemble_slides.py --lots-formules $W "$F"`) : retire de `lots/index.json` et du disque les anciens lots `agent_formules` ; pour chaque élément `formule` d'une structure **acceptée**, calcule l'union des `bbox` de ses blocs, la convertit en pixels (× `ech` en PDF, telle quelle en PPTX), l'agrandit de 15 % de sa hauteur (16 px au moins) en haut et en bas et de 2 % de la largeur de la diapositive à gauche et à droite, bornée à l'image ; recadre l'image de l'unité vers `lots/agent_formules_NN/img/<id>.png` ; lots de 12 ; entrée `{"zone": id, "image": "img/<id>.png", "texte": <texte des blocs>, "contexte": <titre de la diapositive et sous-titres>}` ; `lot.json = {"agent": "agent_formules", "zones": [ids]}`. Retourne le nombre de formules. Écrit aussi `<travail>/formules_diapos.json` : `{id: {"uid", "blocs": [...], "bbox_px": [...]}}`.
- Produces dans `main()` : `rendu_structure(..., formules=s["agent_formules"], titre_diapo=…)` ; nom = `assemble.nom_verifie(f.get("nom"), <texte de la diapositive>, "Formule")`. Aucune capture en mode diapositive : une formule refusée garde ses blocs mot pour mot (l'image de la diapositive est déjà dans la note).
- Produces dans `rapport_slides.json` : `"formules": [{"id", "diapo", "accepte", "a_verifier": <raison ou "">, "nom", "texte_origine"}]`, `"concepts": <nombre>`.
- Produces dans `agents/formules.md` : l'entrée contient maintenant `texte` (texte extrait) et `contexte` (titre de la diapositive ou de la section) ; règle 4 complétée : « `nom` : seulement s'il est écrit dans `texte` ou dans `contexte`, copié tel quel. » ; règle 6 nouvelle : « Une fraction dessinée avec une ligne de tirets est une fraction : écris `\frac{…}{…}`. Les libellés en mots restent des mots : `\text{Net Income}`. Ne calcule rien, ne simplifie rien, n'ajoute aucun mot ni aucun nombre. » ; règle 7 nouvelle : « Si l'image contient plusieurs lignes de la même formule (formule, exemple chiffré, lecture en mots), écris une ligne de LaTeX par ligne, séparées par un retour à la ligne, dans l'ordre. »

- [ ] **Step 1 : écrire les vérifications** — essai de bout en bout sans IA sur `tests/pdf_reels/cs_seance10.pdf` (sauté avec un message si le fichier est absent) : lancer les étapes scriptées de `SKILL.md` étape 2 bis dans un dossier de travail temporaire (inventaire, `preparer_agents.py`, `--lots`, `--lots-diapo`), écrire soi-même le `sortie.json` de chaque lot (pour les lots `agent_diapo` : chaque diapositive en `titre` + un `paragraphe` par bloc, sauf la diapositive 19 où tous les blocs des trois égalités « ROE = … » forment un seul élément `formule` ; pour tout autre lot de l'index : une sortie minimale valide), puis :

```python
n = assemble_slides.lots_formules(W, PDF, CHARTE)
verif("une formule trouvée", n == 1 and os.path.isfile(os.path.join(W, "lots", "agent_formules_01", "img", "p19-f01.png")))
im = Image.open(...); verif("recadrage plus large que haut, dans la diapositive", im.width > im.height and im.width <= 1700)
ecrire_sortie("agent_formules_01", {"zones": [{"zone": "p19-f01", "lisible": True, "latex": L1 + "\n" + L2 + "\n" + L3, "affichage": "bloc", "nom": "Return on Equity (ROE)"}]})   # L1, L2 de la tâche 1 ; L3 = lecture en trois ratios, mots de la diapositive
# valide_json puis assemblage complet
note = lire_note_du_zip()
verif("un seul encadré vert, nommé d'après la diapositive, trois lignes", note.count("[!success]") == 1 and "> [!success] Return on Equity (ROE)\n> $$" + L1 + "$$\n> $$" + L2 + "$$\n> $$" + L3 + "$$" in note)
verif("plus de tirets sur la diapositive 19", "------" not in section_diapo_19)
verif("le reste de la diapositive 19 est intact", "LE PLAN (CYCLE) DE RENTABILITE" in section_diapo_19)
verif("aucune autre diapositive n'a changé", sections_hors_19_avant == sections_hors_19_apres)
verif("rapport", rapport["formules"][0]["id"] == "p19-f01" and rapport["formules"][0]["accepte"] is True and "640" in rapport["formules"][0]["texte_origine"])
```

Puis trois variantes : `nom: "Formule de DuPont"` → titre « Formule » (Review Focus 4) ; `lisible: false` → aucun encadré, les blocs de la diapositive 19 mot pour mot comme avant la modification, `rapport["formules"][0]["accepte"] is False` ; LaTeX avec un nombre faux (`641` au lieu de `640`) → même repli, `a_verifier` cite le nombre (Review Focus 2).

- [ ] **Step 2 : lancer, vérifier l'échec** (`lots_formules` inexistant).
- [ ] **Step 3 : implémenter `lots_formules`, la commande, le rendu dans `main()`, le rapport et la consigne.**
- [ ] **Step 4 : lancer, vérifier la réussite ; relancer `--lots-formules` une seconde fois et vérifier que l'index ne contient pas de lot en double.**
- [ ] **Step 5 : commit** — « Diapositives : passe formules et encadrés LaTeX ».

---

### Task 5: Mode document — lots de formules et encadré LaTeX

**Files:**
- Modify: `programme/skill/scripts/preparer_agents.py` (nouvelle commande `--formules`, à côté de la boucle l. 118-129)
- Modify: `programme/skill/scripts/assemble.py` (l. 503-509)
- Test: `tests/essai_convertisseur.py`

**Interfaces:**
- Produces: `python preparer_agents.py --formules $W` : lit les sorties validées de l'Agent Texte ; pour chaque zone dont un bloc porte `callout.type == "formule"`, recadre `z["bbox"]` (marge 8) et crée des lots `agent_formules` (12 par lot, identifiant = identifiant de la zone, entrée `{"zone", "image", "texte": z["texte_natif"] ou texte de l'agent, "contexte": titre de section le plus proche s'il est connu, sinon ""}`) ; retire d'abord les anciens lots `agent_formules` de l'index. Imprime le nombre de formules.
- Produces dans `assemble.py` l. 503-509 : pour `callout.type == "formule"`, `f = s["agent_formules"].get(zid)` ; nom = `nom_verifie(f["nom"], t, <titre actuel de l'Agent Texte après la règle du titre générique>)` si `f` existe, sinon comportement actuel ; écriture par `encadre_formule(nom, f, t, capture)` avec `capture` = recadrage de la zone enregistré sous `{prefixe}_formule_p{page}_{n}.png` dans le dossier d'images (fichier créé et référencé seulement si la formule est refusée). Sans sortie d'Agent Formules pour la zone : comportement actuel inchangé (encadré avec le texte brut). Les encadrés `concept` et `point_cle` ne changent pas.
- Produces: `rapport.json › formules: [{"zone", "page", "accepte", "a_verifier", "nom", "texte_origine"}]`. `controle.py` (boucle du texte mot à mot, l. 513-552) saute les zones listées dans `rapport["formules"]` qui ont un encadré LaTeX ou une capture, et vérifie à la place que la capture éventuelle existe et est référencée une fois.
- Modify aussi : `programme/skill/scripts/controle.py`.

- [ ] **Step 1 : écrire les vérifications** — essai sur un dossier de travail fabriqué : un `inventaire.json` minimal d'une unité avec deux zones texte (une phrase, puis « WACC = E/V × rE + D/V × rD × (1 − t) »), une image d'unité blanche, des sorties `agent_texte` marquant la seconde zone `callout: {type: "formule", titre: "WACC"}` (lire le schéma `agent_texte` de la charte pour la forme exacte), puis :

```python
verif("lot de formule créé", lots_formules_document(W) == 1 and os.path.isfile(<crop>))
ecrire_sortie(..., {"zones": [{"zone": zid, "lisible": True, "latex": "WACC = \\frac{E}{V} r_E + \\frac{D}{V} r_D (1-t)", "affichage": "bloc", "nom": "WACC"}]})
note = assembler(W)
verif("LaTeX seul dans l'encadré", "> [!success] WACC\n> $$WACC = \\frac{E}{V} r_E + \\frac{D}{V} r_D (1-t)$$" in note and "E/V × rE" not in note)
verif("contrôle : aucun texte manquant pour la zone de formule", "texte_manquant" not in json.dumps(controle(W)))
verif("texte d'origine dans le rapport", "E/V" in rapport["formules"][0]["texte_origine"])
```

et sans sortie d'Agent Formules : la note est identique à celle d'avant la modification (non-régression). Formule refusée (LaTeX infidèle) : l'encadré contient `![[…_formule_p1_1.png]]`, le fichier existe, il est référencé une fois. Review Focus 2 : la zone marquée `formule` contient aussi une phrase avec un nombre que le LaTeX ne reprend pas → refus, capture, et `a_verifier` dans le rapport.

- [ ] **Step 2 : lancer, vérifier l'échec.**
- [ ] **Step 3 : implémenter.**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Mode document : passe formules et encadré LaTeX ».

---

### Task 6: `SKILL.md`, charte (règles et défaut D39)

**Files:**
- Modify: `programme/skill/SKILL.md` (étape 2 bis l. 64-83 ; étapes 4-5 ; listes de fichiers l. 25-40 et 208)
- Modify: `programme/skill/charte.yaml` (`callouts` l. 148-154, `formules` l. 168-171, `diaporama` l. 365-387, registre des défauts)

- [ ] **Step 1 : `SKILL.md`, mode diapositive** — entre l'étape Agent Diapo (l. 77) et l'assemblage (l. 78) : `python assemble_slides.py --lots-formules $W "$F"` ; s'il imprime un nombre > 0, lancer les sous-agents sur les lots `agent_formules` (même phrase de lancement que les autres lots), puis `valide_json.py`.
- [ ] **Step 2 : `SKILL.md`, mode document** — après la validation de l'Agent Texte (étape 5) : `python preparer_agents.py --formules $W`, sous-agents, `valide_json.py`, avant l'étape 6.
- [ ] **Step 3 : `SKILL.md`, listes de fichiers** — ajouter `agents/diapo.md` aux fichiers lus à l'étape 1 (source A et source B) et corriger les comptes (« 8 consignes », « 19 fichiers »).
- [ ] **Step 4 : charte** — `formules:` : ajouter `forme_encadre: "LaTeX seul, une ligne par ligne de la formule ; texte d'origine conservé dans le rapport ; fidélité vérifiée par script (mots et nombres)"`, `nom: "seulement s'il figure sur la diapositive ou dans la zone, vérifié par script ; sinon « Formule »"`, `limite_connue: "formule dessinée en image sans bloc de texte : non détectée en mode diapositive"` ; `diaporama.regles` : une ligne sur les rôles `formule` et `concept` et sur l'envoi de toutes les diapositives natives d'au moins 2 blocs à l'Agent Diapo.
- [ ] **Step 5 : défaut D39** — entrée `D39_formules_et_notions_absentes_des_diapositives` au format des entrées D37/D38 (`constate` : « 2026-11-23 — CS_2026 Séance 10, diapositive 19 : la décomposition du ROE sort en lignes de tirets, aucun encadré ; l'Agent Formules n'a jamais été lancé dans aucun mode », `statut: "corrige"`, `corrige_le`, `signature: "sans détecteur (controle.py ne tourne pas en mode diapositive) ; rapport_slides.json › formules et concepts"`, `correctif_document`, `correctif_programme` listant les fonctions touchées). Vérifier d'abord dans la référence publiée que D39 est libre (tâche 8).
- [ ] **Step 6 : vérifier** — la charte se charge ; `python tests/essai_convertisseur.py` passe ; commit « Convertisseur : étapes formules dans SKILL.md, charte et défaut D39 ».

---

### Task 7: Non-régression de SmartExplorerOBS et installation

**Files:**
- Modify: `tests/faux_claude.py` seulement si une suite échoue à cause des nouvelles étapes.

- [ ] **Step 1 : toutes les suites depuis la copie courte** — `tests/essai.py .`, `tests/essai_squelette.py .`, `tests/essai_progression.py programme`, `tests/essai_plan.py .`, `tests/essai_convertisseur.py` — Expected: tous OK.
- [ ] **Step 2 : copier `programme/skill/` dans `%LOCALAPPDATA%\EnvoyerObsidian\programme\skill\`** (fichiers modifiés seulement) et vérifier par somme de contrôle que la copie est identique.
- [ ] **Step 3 : commit** s'il y a eu une retouche de test.

---

### Task 8: Essai réel, puis publication de la référence (contrôleur, avec Vincent)

- [ ] **Step 1 : conversion réelle de `CS_2026 Séance 10 Planification financière.pdf`** par le vrai convertisseur (depuis Brave ou en lançant `convertir.py` sur une fiche) ; relever durée et coût, à comparer aux conversions précédentes de ce type.
- [ ] **Step 2 : vérifier dans la note** : diapositives 17, 18 et 19 (un encadré vert par formule, LaTeX lisible dans Obsidian, plus de lignes de tirets, noms corrects ; formules refusées listées dans `rapport_slides.json › formules` avec leur raison) ; diapositive 9 (encadré bleu de la définition) ; aucune diapositive n'a perdu de texte (`structure_diapos.json` : nombre de structures rejetées) ; `rapport_slides.json › formules`.
- [ ] **Step 3 : montrer le résultat à Vincent** et corriger la consigne de l'Agent Diapo ou de l'Agent Formules si des formules sont manquées ou sur-détectées.
- [ ] **Step 4 : publication** — avec l'accord explicite de Vincent : suivre « Maintenance du programme » de `SKILL.md` (relire la référence, comparer, rebaser si elle a bougé, vérifier le numéro D39, publier l'artifact). Les documents du projet claude.ai (`claude/skill/`, `claude/Pipeline_conversion_Obsidian.md`) ne sont pas accessibles depuis cette session : donner à Vincent la liste exacte des fichiers à y reporter.
- [ ] **Step 5 : second essai sur un support d'AFI** fourni par Vincent, pour mesurer la limite connue (formules en image) et décider de la suite.
