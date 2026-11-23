# Chantier 2C — Conceptual Vault : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** au clic Envoyer, chaque notion et chaque formule nommée de la leçon alimente une note par concept dans `SmartExplorer\Conceptual Vault\`, la plus récente source en haut, et le menu propose de réunir les synonymes.

**Architecture:** un nouveau module `programme/concepts.py` tient l'index hors du vault (`<arrivee>\concepts\index.json`, source de vérité), en déduit les notes générées et les écrit dans le vault sous la règle de remplacement 6.7 étendue. Placer l'appelle après la copie de la leçon ; un échec du Conceptual Vault n'annule jamais le placement de la leçon (remarque + journal). Le relais expose une action de décision sur les synonymes, affichée dans l'onglet « Plan de cours ».

**Tech Stack:** Python 3 stdlib (relais, Placer), extension Chromium MV3 (JS sans bibliothèque), tests en scripts `tests/essai_*.py`.

**Spec:** `docs/superpowers/specs/2026-11-22-plan-moodle-design.md`, sections 7.0 (points 5 à 7), 7.5 et 7.6.

## Global Constraints

- Le vault n'est écrit que par Placer, au clic Envoyer. Hors de la leçon (ajout seulement), Placer n'écrit que sous `<dossier_depot>\Conceptual Vault\Notions\` et `<dossier_depot>\Conceptual Vault\Formules\`, et ne remplace un fichier existant que si son en-tête YAML porte `type: notion-smartexplorer` ou `type: formule-smartexplorer`.
- Source de vérité : `<arrivee>\concepts\index.json`. Les notes du vault sont régénérées à partir de lui ; elles ne sont jamais relues pour leur corps (en-tête seulement, pour la règle de remplacement).
- Même notion : noms identiques après normalisation casse + espaces (`" ".join(nom.split()).casefold()`), accents conservés.
- Note de notion : en-tête `type: notion-smartexplorer` et `aliases: […]` ; un bloc par source, le plus récent en haut, titre `## <cours> — Séance N, <source> · JJ.MM.AAAA` (sans « Séance N, » si la séance est inconnue), encadré `> [!info] Définition` (citation exacte), exemples avec leur source, lien vers la leçon.
- Note de formule : en-tête `type: formule-smartexplorer` ; même bloc, encadré `> [!success] Formule` avec le LaTeX identique. Une formule titrée « Formule » (sans nom) n'a pas de note.
- Lien vers la leçon : retrouvée par sa propriété `conversion:` dans tout le vault (renommages et déplacements suivis), à défaut par `chemin_vault` de la fiche. Lien depuis la partie Notions / Formules de la leçon vers la note du concept : chemin complet depuis la racine du vault.
- Synonymes : réunis seulement sur accord de Vincent ; une proposition refusée n'est jamais reproposée. Réunis : l'autre nom devient alias, l'ancienne note devient une courte note de renvoi (`type: notion-smartexplorer`), rien n'est supprimé.
- Texte venant de l'IA (noms, sujets) : ne crée jamais de lien Obsidian (`[[`).
- Messages et textes visibles en français, comme le reste du programme.
- Python : stdlib seulement. Écritures dans le vault par fichier provisoire dans le dossier d'arrivée puis `os.replace` (comme `placer.placer_genere`).

## Review Focus

1. Un nom de notion avec des caractères interdits dans un nom de fichier Windows (`Coût/bénéfice`, `ROE : définition`, `A?`) : le fichier est créé avec un nom nettoyé, le lien de la leçon pointe bien vers lui.
2. Deux noms différents qui donnent le même nom de fichier (`A/B` et `A-B`) : deux notes distinctes (`A-B.md`, `A-B (2).md`), jamais l'une écrasant l'autre.
3. Une note personnelle de Vincent déjà nommée `Conceptual Vault\Notions\WACC.md` sans le bon `type:` : rien n'est remplacé, la leçon est quand même placée, une remarque le dit.
4. La leçon renommée ou déplacée par Vincent après placement : à la régénération suivante de la note du concept, le lien suit la propriété `conversion:`.
5. Une leçon placée sans résumé (Envoyer sans résumé) ou d'avant 2B : les encadrés du corps alimentent quand même le Conceptual Vault (2B) ; une note d'avant 2B (sans `contenu_etat`) n'alimente rien.

---

### Task 1: Corrections parquées du chantier 2B

**Files:**
- Modify: `programme/resumer.py` (`partie_notions`)
- Modify: `programme/placer.py` (`poser_liste`)
- Test: `tests/essai_resume.py`

**Interfaces:**
- Produces: aucune nouvelle signature.

- [ ] **Step 1: Tests qui échouent** — dans `tests/essai_resume.py`, ajouter :
  - `partie_notions([], [{"nom": "X [[Note]]", "definition": "une définition assez longue", "source": "diapo 2"}])` contient `X \[\[Note]]` et ne contient pas `X [[Note]]`.
  - `poser_liste(e, "sujets", ["Voir [[Note]] ici"])` avec `e = []` donne `['sujets:', '  - "Voir [Note] ici"']`.
- [ ] **Step 2:** lancer `python tests/essai_resume.py .` — les deux nouvelles vérifications échouent.
- [ ] **Step 3:** dans `partie_notions`, passer le nom des notions ajoutées par `_sans_lien`. Dans `poser_liste`, remplacer `[[` par `[` et `]]` par `]` dans chaque valeur (une chaîne YAML entre guillemets n'accepte pas `\[`).
- [ ] **Step 4:** `python tests/essai_resume.py .` → `Bilan : OK N/N`.
- [ ] **Step 5:** commit « Noms de notions et sujets de l'IA sans lien Obsidian ».

### Task 2: Index des concepts (`concepts.py`, partie données)

**Files:**
- Create: `programme/concepts.py`
- Test: `tests/essai_concepts.py` (nouveau, même harnais que `essai_plan.py` : copie de `programme/` dans `tests/bac_concepts/`, vault et arrivée de test, `config.json` écrit par le test ; usage `python tests/essai_concepts.py .`)

**Interfaces:**
- Produces:
  - `cle(nom: str) -> str` — normalisation casse + espaces.
  - `nom_fichier(nom: str) -> str` — retire `\ / : * ? " < > | # ^ [ ]` (remplacés par `-`), espaces multiples réduits, points et espaces de fin retirés, 120 caractères au plus ; vide → `"Sans nom"`.
  - `lire_index(cfg) -> dict` / `ecrire_index(cfg, index) -> None` — fichier `<arrivee>\concepts\index.json`, écriture atomique (provisoire + `os.replace`) ; absent ou illisible → `{"notions": {}, "formules": {}, "propositions": [], "refus": []}` (illisible : l'ancien fichier est renommé `index.json.illisible-<horodatage>` avant toute écriture).
  - Entrée d'index (sous `notions` ou `formules`, clé = `cle(nom)`) : `{"nom", "fichier", "alias": [], "sources": [...], "renvoi": None}` ; `renvoi` = clé de la notion qui l'a absorbée.
  - Source : `{"conversion", "cours", "seance", "source", "date", "ajoute_le", "lecon", "lignes": [...], "exemples": [{"texte", "source"}]}` — `lignes` = lignes `>` du corps de l'encadré, sans le `> ` de tête ; `lecon` = `chemin_vault` de la fiche au placement.
  - `elements_du_bas(texte: str) -> dict` — lit les parties Formules et Notions de la note placée (entre `resumer.MARQUE_FORMULES` / `MARQUE_NOTIONS` / `MARQUE_RESUME`) : `{"formules": [{"nom", "source", "lignes"}], "notions": [...]}`. Titre d'encadré `> [!type] <nom> — <source>` découpé sur le dernier ` — `. Les lignes `> [[…|→ …]]` (liens ajoutés) ne font pas partie de `lignes`.
  - `enregistrer_lecon(index, fiche: dict, elements: dict, contenu: dict|None, quand: str) -> set[tuple[str, str]]` — ajoute ou remplace (même `conversion`) la source de chaque notion et de chaque formule nommée (`nom` différent de « Formule » sans casse) ; les exemples viennent de `contenu["notions"]` au nom égal par `cle` ; un nom qui est l'alias d'une entrée, ou une entrée à `renvoi`, va à l'entrée finale. Retourne les `(genre, cle)` touchés (`genre` = `"notions"` ou `"formules"`). `fichier` d'une nouvelle entrée : `nom_fichier(nom)`, suffixé ` (2)`, ` (3)`… si un autre `fichier` du même genre l'occupe déjà (comparaison sans casse).
  - `seance`, `date` de la source : `etiquettes` retenues par Placer (`placer.etiquettes_du_resume`) ; `date` = date de séance si connue, sinon `quand` au format JJ.MM.AAAA.

- [ ] **Step 1: Tests qui échouent** dans `tests/essai_concepts.py` :
  - `cle("  Coût   du Capital ") == "coût du capital"` ; `cle("Coût") != cle("Cout")`.
  - `nom_fichier("ROE : définition") == "ROE - définition"` ; `nom_fichier("A/B") == "A-B"` ; `nom_fichier("...") == "Sans nom"`.
  - `elements_du_bas` sur une note fixture à deux notions (une avec lien `→ dans la leçon`) et une formule « Formule » + une formule « WACC » : 2 notions, 2 formules, `lignes` sans la ligne de lien.
  - `enregistrer_lecon` deux fois pour deux conversions différentes avec la notion « WACC » puis « wacc » : une seule entrée, deux sources, la seconde en tête de `sources`.
  - rejouer la même conversion : toujours deux sources (remplacement, pas d'ajout).
  - formule « Formule » : aucune entrée sous `formules`.
  - « A/B » puis « A-B » : fichiers `A-B` et `A-B (2)`.
  - index illisible (`{` seul) : `lire_index` rend l'index vide et le fichier `index.json.illisible-*` existe après `ecrire_index`.
- [ ] **Step 2:** `python tests/essai_concepts.py .` → échec (module absent).
- [ ] **Step 3:** écrire les fonctions ci-dessus dans `programme/concepts.py`.
- [ ] **Step 4:** `python tests/essai_concepts.py .` → `OK N/N`.
- [ ] **Step 5:** commit « Conceptual Vault : index des notions et formules ».

### Task 3: Notes générées et écriture dans le vault

**Files:**
- Modify: `programme/concepts.py`
- Test: `tests/essai_concepts.py`

**Interfaces:**
- Consumes: Task 2.
- Produces:
  - `chemins_conversions(cfg) -> dict[str, str]` — `{conversion: chemin relatif au vault sans « .md », en « / »}` d'après l'en-tête (2048 premiers octets, `placer.lire_proprietes`) de tous les `.md` du vault, dossiers cachés exclus, `Conceptual Vault` et `Plan` du dépôt exclus ; cache par mtime dans `<arrivee>\concepts\cache_conversions.json` (même principe que `carte.index_vault`).
  - `texte_note(genre: str, entree: dict, conversions: dict) -> str` — note complète (formats de la section Global Constraints). Lien de chaque source : `[[<chemin>|<nom de la leçon>]]` avec `chemin = conversions.get(conversion) or lecon sans .md`, nom = dernier segment du chemin. Aliases en liste YAML via `placer.poser_liste`. Entrée à `renvoi` : note de renvoi `type: notion-smartexplorer`, corps « Notion réunie avec [[<chemin de la note cible>|<nom cible>]]. »
  - `chemin_note(cfg, genre, entree) -> str` — `<vault>\<dossier_depot>\Conceptual Vault\Notions|Formules\<fichier>.md`.
  - `ecrire_notes(cfg, index, touches) -> list[str]` — remarques ; pour chaque `(genre, cle)` touché, vérifie d'abord TOUTES les destinations (dans le bon dossier, `_dans` du dépôt, fichier existant au bon `type:` sinon remarque « « X.md » existe déjà dans Conceptual Vault et n'est pas une note générée : non remplacée » et cette note seule est sautée), puis écrit via `<arrivee>\concepts\_a_placer\` et `os.replace`. Journal `places` : `concepts\t<n> note(s)`.

- [ ] **Step 1: Tests qui échouent** :
  - `texte_note("notions", entree_a_deux_sources, {})` commence par `---\ntype: notion-smartexplorer\n`, contient deux titres `## `, le plus récent d'abord, `## MAS1_Test — Séance 5, diapo 4 · 23.11.2026` pour une source à séance, `## MAS1_Test — diapo 4 · 23.11.2026` sans séance, et `> [!info] Définition`.
  - lien vers la leçon : avec `conversions={"c1": "Ailleurs/Ma leçon renommée"}` → `[[Ailleurs/Ma leçon renommée|Ma leçon renommée]]` ; sans → chemin de `lecon`.
  - `ecrire_notes` crée `Conceptual Vault/Notions/WACC.md` ; un second appel le remplace (contenu différent).
  - un fichier `WACC.md` préexistant sans `type: notion-smartexplorer` : non modifié (octets identiques), remarque retournée, les autres notes touchées sont écrites.
  - `Conceptual Vault\Notions` en jonction hors du dépôt (si `os.symlink`/jonction impossible dans l'environnement, test sauté avec mention) : refus, rien écrit.
  - `chemins_conversions` retrouve une leçon déplacée dans un sous-dossier du vault hors `SmartExplorer`.
- [ ] **Step 2:** lancer → échecs.
- [ ] **Step 3:** implémenter.
- [ ] **Step 4:** `python tests/essai_concepts.py .` → `OK N/N`.
- [ ] **Step 5:** commit « Conceptual Vault : notes générées et règle de remplacement ».

### Task 4: Placer alimente le Conceptual Vault

**Files:**
- Modify: `programme/placer.py` (`preparer`, `placer`)
- Modify: `programme/resumer.py` (`valider` : `synonymes_proposes`)
- Test: `tests/essai_concepts.py` (placement complet sur un bac, comme les essais de Placer de `tests/essai_resume.py`)

**Interfaces:**
- Consumes: Tasks 2 et 3.
- Produces:
  - Dans la note placée, sous chaque encadré des parties Formules (nommées seulement) et Notions, une ligne `> [[<dossier_depot>/Conceptual Vault/Notions/<fichier>|→ fiche de la notion]]` (ou `Formules/…|→ fiche de la formule`), ajoutée par `preparer` après la ligne `→ dans la leçon` éventuelle. Le `fichier` vient de l'index (entrée existante, alias compris) ou de la règle d'attribution de Task 2 — même calcul que `enregistrer_lecon` (fonction partagée `fichier_pour(index, genre, nom) -> str`).
  - Après `_placer_suite` réussi et seulement si la fiche a `contenu_etat` : `concepts.alimenter(cfg, fiche_placee, octets_places, etiquettes_retenues) -> list[str]` (lire l'index, `elements_du_bas`, `enregistrer_lecon`, propositions de synonymes, `ecrire_index`, `ecrire_notes`). Ses remarques s'ajoutent à `remarques_placement` (fiche relue puis réécrite). Toute exception : remarque « Conceptual Vault non mis à jour : <raison> », journal `erreurs_concepts`, la leçon reste placée.
  - `valider` garde `synonymes_proposes` sous la forme `[{"nom", "meme_que", "indice"}]` (chaînes d'une ligne, non vides, `nom` et `meme_que` différents par `cle`).
  - Propositions dans l'index : `{"genre": "notions", "a": cle, "b": cle, "nom_a", "nom_b", "indice"}` ajoutée seulement si les deux noms existent dans l'index (directement ou par alias), désignent deux entrées finales différentes, et si la paire (non ordonnée) n'est ni dans `refus` ni déjà proposée.

- [ ] **Step 1: Tests qui échouent** :
  - placer une leçon de bac (fiche `prete`, `contenu_etat: "pret"`, encadrés « WACC » et « Coût du capital ») : `Conceptual Vault/Notions/WACC.md` et `Coût du capital.md` existent ; la leçon placée contient `[[SmartExplorer/Conceptual Vault/Notions/WACC|→ fiche de la notion]]`.
  - seconde leçon avec « wacc » : `WACC.md` a deux blocs, celui de la seconde leçon en premier.
  - `WACC.md` étranger préexistant : la leçon est placée (`etat == "placee"`), `remarques_placement` contient « non remplacée ».
  - index rendu illisible pendant le placement (fichier remplacé par un dossier) : leçon placée, remarque « Conceptual Vault non mis à jour ».
  - fiche sans `contenu_etat` : aucun fichier sous `Conceptual Vault`.
  - Envoyer sans résumé (`contenu_etat: "en_cours"`, `sans_resume=True`) : les encadrés alimentent quand même le Conceptual Vault.
  - `synonymes_proposes: [{"nom": "WACC", "meme_que": "Coût du capital", "indice": "diapo 12"}]` : une proposition dans l'index ; replacer une autre leçon avec la même proposition n'en ajoute pas une seconde.
- [ ] **Step 2:** lancer → échecs.
- [ ] **Step 3:** implémenter.
- [ ] **Step 4:** `python tests/essai_concepts.py .` et `python tests/essai_resume.py .` → tout OK.
- [ ] **Step 5:** commit « Placer alimente le Conceptual Vault ».

### Task 5: Réunir les synonymes (relais et menu)

**Files:**
- Modify: `programme/concepts.py`
- Modify: `programme/plan_relais.py` (`plan_etat`), `programme/relais.py` (`ACTIONS`)
- Modify: `extension/menu.js`, `extension/menu.css`
- Test: `tests/essai_concepts.py`

**Interfaces:**
- Consumes: Tasks 2 à 4.
- Produces:
  - `decider(cfg, a: str, b: str, reunir: bool) -> dict` — retire la proposition ; `reunir=False` : paire ajoutée à `refus`. `reunir=True` : la cible est l'entrée qui a le plus de sources (égalité : `b`, le nom `meme_que` proposé par l'IA) ; l'autre lui donne son nom et ses alias en `alias`, ses sources (fusion, tri par `ajoute_le` décroissant), et reçoit `renvoi = cible` ; les deux notes sont régénérées (`ecrire_notes`). Retourne `{"ok": True, "remarques": [...]}` ou `{"ok": False, "refus": "…"}` (proposition inconnue).
  - `propositions(cfg) -> list[dict]` — `[{"a", "b", "nom_a", "nom_b", "indice"}]`.
  - `plan_etat` renvoie en plus `"notions_a_reunir": concepts.propositions(cfg)`.
  - Action relais `"concepts_decider"` : message `{"action": "concepts_decider", "a", "b", "reunir": bool}`.
  - Menu, onglet « Plan de cours » : bloc titré « Notions à réunir » au-dessus des cours, une ligne par proposition « <nom_a> et <nom_b> (<indice>) » avec les boutons « Réunir » et « Garder séparées » ; après décision, `chargerPlan()`. Absent s'il n'y a aucune proposition. Le compteur de l'onglet inclut les propositions. Données posées uniquement par `textContent`.

- [ ] **Step 1: Tests qui échouent** :
  - `decider(..., reunir=False)` puis replacer une leçon avec la même proposition : `propositions(cfg) == []`.
  - `decider(..., reunir=True)` (WACC 1 source, Coût du capital 2 sources) : `Coût du capital.md` porte `aliases` avec « WACC » et trois blocs ; `WACC.md` est une note de renvoi `type: notion-smartexplorer` qui lie vers `Coût du capital`.
  - après réunion, une leçon avec la notion « WACC » ajoute sa source à « Coût du capital ».
  - `decider` sur une paire inconnue : `{"ok": False, …}`.
  - `relais.ACTIONS["concepts_decider"]` existe ; `plan_etat` contient la clé `notions_a_reunir`.
- [ ] **Step 2:** lancer → échecs.
- [ ] **Step 3:** implémenter (Python puis menu).
- [ ] **Step 4:** `python tests/essai_concepts.py .` → OK ; `node --check extension/menu.js` sans erreur.
- [ ] **Step 5:** commit « Notions à réunir : décision dans le menu ».

### Task 6: Documentation et suite complète

**Files:**
- Modify: `README.md`, `docs/Workflow.md`

- [ ] **Step 1:** décrire le Conceptual Vault (où, quand il est écrit, notes en lecture seule pour Vincent, règle de remplacement, « Notions à réunir ») dans `docs/Workflow.md` ; une ligne dans `README.md`.
- [ ] **Step 2:** suite complète depuis une copie courte (`git archive HEAD | tar -x`, `tests/moodle/*.html` copiés, `PYTHONUTF8=1`) : `essai`, `essai_convertisseur`, `essai_plan`, `essai_reprise`, `essai_resume`, `essai_squelette`, `essai_progression` (argument `<copie>/programme`), `essai_concepts` — tous OK.
- [ ] **Step 3:** commit « Documentation du Conceptual Vault ».
