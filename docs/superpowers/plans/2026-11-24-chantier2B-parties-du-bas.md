# Chantier 2B — Parties Formules, Notions et Résumé en bas de chaque leçon : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chaque leçon convertie reçoit en bas trois parties à format fixe — Formules et Notions recopiées par script depuis les encadrés, Résumé en six rubriques rédigé par l'IA avec citations vérifiées — avant d'être envoyée dans le vault, avec les propriétés `nature`, `seance`, `date_seance`, `sujets`.

**Architecture:** Un module `programme/resumer.py` lit la note livrée (dans le dossier d'arrivée, jamais dans le vault), en extrait les encadrés et leur source (diapositive ou section), écrit les parties Formules et Notions, appelle `claude -p` sans outils pour le résumé, vérifie chaque citation, puis écrit la partie Résumé. `convertir.py` l'enchaîne dans le même processus détaché, après avoir marqué la note prête. Placer complète la ligne « Repères » et les propriétés au clic Envoyer.

**Tech Stack:** Python 3 stdlib, Claude Code CLI (`claude -p`), extension Chromium MV3 (menu), tests par script.

**Spec:** `docs/superpowers/specs/2026-11-22-plan-moodle-design.md`, sections 7.0 à 7.4 et 7.6 (le Conceptual Vault, 7.5, est le chantier 2C).

## Ce que le chantier 2A a changé (à respecter)

- Un encadré de formule contient **seulement du LaTeX** (`> [!success] <nom>` puis une ligne `> $$…$$` par ligne de formule) ; son nom est déjà le nom écrit dans le document ou « Formule » (`assemble.nom_verifie`). Le point de 7.6 « reprendre le nom depuis la première ligne de l'encadré » ne s'applique plus.
- Une formule refusée par le garde-fou n'a pas d'encadré (mode diapositive) ou a un encadré avec la capture `![[…_formule_p…png]]` (mode document) : la partie Formules recopie aussi ces captures.
- Un encadré de notion est `> [!info] <nom>` autour du texte d'origine.
- Sources : en mode diapositive, chaque section commence par `## Diapo N — titre` ou `### Diapo N — titre` (niveau variable) ; en mode document et pour une page web, ce sont les titres du document.

## Global Constraints

- **Le texte de la leçon n'est jamais modifié**, sauf l'ajout d'une ligne d'ancre `^formule-N` / `^notion-N` juste sous l'encadré d'origine (ligne seule, précédée d'une ligne vide, format de bloc Obsidian). Les trois parties s'ajoutent après la dernière ligne de la note, chacune précédée de sa marque `%% smartexplorer:formules %%`, `%% smartexplorer:notions %%`, `%% smartexplorer:resume %%`, dans cet ordre, au format exact de la spec 7.1.
- Une partie vide s'écrit quand même : « Aucune formule dans cette leçon. », « Aucune notion définie dans cette leçon. ».
- **Rien d'inventé** : tout élément produit par l'IA (notion ajoutée, exemple, point clé) cite sa source (`diapo N`, ou `section « titre »` en mode document) ; un script garde l'élément seulement si la source existe dans la note et, pour une notion ou un exemple, si la citation figure mot pour mot (espaces et apostrophes typographiques normalisés) dans le texte de cette source. Élément rejeté → journal, jamais dans la note.
- L'IA ne voit que le texte de la note (sans en-tête YAML ni lignes d'images), jamais le vault ; appel `claude -p` sans outils, `--max-turns 1`, modèle `config.modele_resume` (défaut `"sonnet"`).
- Documents longs : au-delà de 60'000 caractères, un appel par grande section (titres de niveau 1, ou paquets de diapositives de 60'000 caractères au plus), puis un appel de synthèse qui produit les six rubriques à partir des résumés partiels.
- La ligne « Repères » n'est écrite qu'au clic Envoyer (cours choisi, séance, date, nature) ; avant, elle contient `**Repères :** à compléter à l'envoi`.
- Une erreur de résumé ne bloque jamais la note : `contenu_etat = "erreur"`, partie Résumé « Résumé indisponible : <raison courte> », Formules et Notions présentes.
- Seul Placer écrit dans le vault, ajout seulement ; un résumé arrivé après un envoi n'est jamais ajouté à la note placée.
- Nouveaux champs de fiche : `contenu_etat` (`"en_cours" | "pret" | "erreur"`), `contenu_erreur`, `mesures_resume`, `contenu` (le JSON validé), `contenu_apres_placement`. Le champ existant `fiche.resume` (sortie du skill de conversion) garde son sens.
- Tests lancés depuis une copie courte (le chemin du dépôt dépasse MAX_PATH) : `git archive HEAD | tar -x -C <scratchpad>/nr…`.
- Commits avec `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, identité `vsantacroce`.

## Review Focus

1. Une note sans aucune formule ni notion, ou une page web sans titres : les trois parties sont écrites, avec les phrases « Aucune… », et le résumé cite des sections qui existent. Test en tâches 1 et 2.
2. L'IA cite une diapositive qui n'existe pas, ou une citation légèrement reformulée (un mot changé) : l'élément est retiré, la note n'en garde aucune trace, le journal le note. Test en tâche 2.
3. Une note déjà passée par ce traitement (relance d'une conversion, ou deuxième passage) : les parties ne sont pas dupliquées, les ancres non plus. Test en tâche 1.
4. Vincent envoie pendant « Résumé en cours… » avec « Envoyer sans résumé » : la note placée a Formules, Notions, et « Résumé non attendu » ; le résumé qui arrive ensuite n'écrit rien dans le vault. Test en tâche 4.
5. Une formule dont le nom contient « ] » ou « | » : le lien `[[#^formule-1|→ dans la leçon]]` et le titre restent valides. Test en tâche 1.

---

### Task 1: Lecture de la note et parties Formules / Notions par script (`resumer.py`, partie script)

**Files:**
- Create: `programme/resumer.py`
- Create: `tests/essai_resume.py` (style `verif`, bilan, code de sortie 1 ; fixtures de note écrites dans le test)

**Interfaces:**
- Produces: `resumer.sections(md: str) -> list[dict]` : une entrée par section de la note, dans l'ordre : `{"source": "diapo 19" | "section « Titre »", "numero": int | None, "titre": str, "debut": int, "fin": int}` (lignes). Une section de diapositive = un titre `#{1,4} Diapo N — …` ; sinon un titre Markdown quelconque ; le texte avant le premier titre forme une section `section « début du document »`.
- Produces: `resumer.encadres(md: str) -> list[dict]` : chaque encadré `[!success]` et `[!info]` du corps (hors parties du bas déjà présentes) : `{"type": "formule" | "notion", "nom": str, "lignes": [str], "source": str, "ligne": int}`.
- Produces: `resumer.poser_ancres(md: str, encadres) -> str` : ajoute sous chaque encadré une ligne vide puis `^formule-N` / `^notion-N` (numérotation par type dans l'ordre) ; ne fait rien si l'ancre est déjà là (idempotent).
- Produces: `resumer.partie_formules(encadres) -> str`, `resumer.partie_notions(encadres, ajoutees=()) -> str` : format exact de la spec 7.1. Titre `> [!success] <nom> — <source>`, puis les lignes de l'encadré d'origine (LaTeX ou capture) recopiées à l'identique, puis `> [[#^formule-N|→ dans la leçon]]`. Nom et source échappés pour le lien (`]`, `|` retirés du texte affiché du titre seulement si nécessaire pour la validité ; le lien utilise l'ancre, pas le nom).
- Produces: `resumer.ecrire_parties(md: str, formules: str, notions: str, resume: str) -> str` : retire d'éventuelles parties déjà présentes (de la première marque `%% smartexplorer:formules %%` à la fin) puis ajoute les trois parties, séparées par une ligne vide, à la fin.

- [ ] **Step 1 : tests** — deux fixtures dans le test : une note de diapositives (3 sections `### Diapo N — …`, un encadré de formule LaTeX nommé « Return on Equity (ROE) » en diapo 19, un encadré de notion « ROE » en diapo 17, une formule refusée sans encadré) et une note de document (titres `#`/`##`, un encadré de formule avec capture `![[X_formule_p2_1.png]]`). Vérifier : sources « diapo 19 » / « section « Méthode » » ; ancres posées une fois, idempotence (deux passages = même texte) ; parties au format exact (comparer à une chaîne attendue écrite dans le test) ; note sans encadré → phrases « Aucune… » ; nom avec `]` et `|` → note toujours valide (une seule ligne de titre, lien intact) ; le corps de la leçon est identique avant/après hormis les lignes d'ancre (comparer après suppression des lignes `^formule-N` / `^notion-N` et des parties).
- [ ] **Step 2 : lancer, vérifier l'échec** — `python tests/essai_resume.py .` → `ModuleNotFoundError: resumer`.
- [ ] **Step 3 : implémenter.**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Résumé : parties Formules et Notions par script ».

---

### Task 2: Résumé par l'IA, vérifications et partie Résumé (`resumer.py`, partie IA)

**Files:**
- Modify: `programme/resumer.py`
- Modify: `programme/convertir.py` (`appeler_claude` : paramètres `modele=None, outils=True` ; sans outils : ni `--permission-mode`, ni `--allowedTools`, ni `--add-dir`, plus `--max-turns 1`, trace `claude_sortie_resume.txt`)
- Modify: `tests/faux_claude.py`
- Test: `tests/essai_resume.py`

**Interfaces:**
- Produces: `resumer.texte_pour_ia(md) -> str` (sans en-tête YAML, sans lignes `![[…]]`, sans les parties du bas) ; `resumer.morceaux(md, limite=60000) -> list[str]` (un seul morceau si court ; sinon découpage par sections, jamais au milieu d'une section sauf section seule plus longue que la limite).
- Produces: `resumer.consigne_resume(texte, sources: list[str]) -> str` et `resumer.consigne_synthese(resumes_partiels, sources) -> str` : demandent UNIQUEMENT le JSON de la spec 7.2 (champs `nature`, `question`, `idee_centrale`, `deroule`, `points_cles[{texte, source}]`, `liens`, `notions[{nom, definition, source, exemples[{texte, source}]}]`, `synonymes_proposes`, `sujets`, `structure_annoncee`, `position`, `divergences`), avec la liste exacte des sources autorisées (« diapo 12 », « section « Méthode » »), la règle « `definition` et `exemples.texte` sont des citations exactes, copiées sans changer un mot », « 3 à 7 points clés », « n'invente rien », et la ligne repère `RÉSUMÉ DE CONTENU` (le faux Claude s'en sert).
- Produces: `resumer.valider(reponse_texte, md) -> tuple[dict, list[str]]` : extrait le JSON (y compris dans un bloc ```json), normalise (nature hors liste → `autre`, listes absentes → `[]`), retire chaque point clé dont la source n'existe pas, chaque notion/exemple dont la citation n'est pas dans le texte de sa source (normalisation : espaces multiples, apostrophes ’→', retours à la ligne) ou dont le nom est déjà une notion d'encadré ; retourne `(contenu_valide, rejets)` ; lève `ValueError` si aucun JSON.
- Produces: `resumer.partie_resume(contenu, etat: "pret" | "erreur" | "non_attendu", raison="") -> str` : format 7.1, `**Repères :** à compléter à l'envoi` en première ligne ; points clés `texte (diapo 12)` ; `etat="erreur"` → « Résumé indisponible : <raison> » ; `"non_attendu"` → « Résumé non attendu ».
- Produces: `resumer.resumer(cfg, ident) -> dict` : lit la note de `livraison\`, calcule encadrés et ancres, appelle l'IA (un appel par morceau puis synthèse si plusieurs), valide, ajoute les notions vérifiées à la partie Notions (titre `> [!info] <nom> — <source>`, citation, pas d'ancre : lien `[[#<titre de la section>|→ dans la leçon]]`), écrit les trois parties dans la note de `livraison\` (et met à jour le ZIP de livraison s'il existe), écrit `travail\resume_contenu.json`, puis relit la fiche et n'y écrit que `contenu`, `contenu_etat`, `contenu_erreur`, `mesures_resume` (somme des appels), `contenu_apres_placement` (`True` si `etat == "placee"` à ce moment : dans ce cas, NE PAS toucher la note). Toute exception → `contenu_etat = "erreur"`, partie Résumé « Résumé indisponible », Formules et Notions écrites quand même.
- Produces dans `faux_claude.py` : si la consigne contient `RÉSUMÉ DE CONTENU`, imprimer le JSON de sortie habituel avec `"result"` = un JSON 7.2 bâti à partir des sources listées dans la consigne (premier point clé sur la première source, une notion dont la citation est copiée de la consigne), `total_cost_usd` 0.0123 ; si la variable d'environnement `FAUX_RESUME` vaut `erreur`, code de sortie 1 ; si elle vaut `invente`, une notion à citation inventée et un point clé sur « diapo 99 ».

- [ ] **Step 1 : tests** — fonctions pures sur les fixtures de la tâche 1 : `morceaux` (court → 1 ; note de 130'000 caractères en 6 sections → 3 morceaux, aucune section coupée) ; `valider` (citation exacte gardée ; un mot changé → rejet ; « diapo 99 » → rejet ; nature inconnue → `autre` ; JSON dans un bloc ```json accepté ; pas de JSON → ValueError) ; `partie_resume` aux trois états (chaînes exactes). Puis `resumer.resumer` dans un bac à sable avec le faux Claude : note livrée enrichie des trois parties, `resume_contenu.json` écrit, fiche `contenu_etat == "pret"`, `mesures_resume.cout_usd == 0.0123` ; `FAUX_RESUME=invente` → les éléments inventés absents de la note, présents dans le journal ; `FAUX_RESUME=erreur` → « Résumé indisponible », Formules/Notions présentes, `contenu_etat == "erreur"` ; fiche `placee` → note inchangée, `contenu_apres_placement == True` ; deux passages → parties non dupliquées.
- [ ] **Step 2 : lancer, vérifier l'échec.**
- [ ] **Step 3 : implémenter (`appeler_claude` étendu, fonctions de `resumer.py`, faux Claude).**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Résumé : six rubriques par l'IA, citations vérifiées ».

---

### Task 3: Enchaînement après la conversion et suivi des coûts

**Files:**
- Modify: `programme/convertir.py` (`main`, après l'écriture de la fiche `prete`)
- Modify: `programme/commun.py` (`ajouter_suivi_resume`)
- Modify: `programme/relais.py` (`resume_fiche` expose les nouveaux champs)
- Test: `tests/essai_resume.py` (relais réel, comme `tests/essai.py`)

**Interfaces:**
- Produces dans `convertir.main` : la fiche passe `prete` avec `contenu_etat = "en_cours"` dans la même écriture ; puis `resumer.resumer(cfg, ident)` (exception attrapée et journalisée, n'affecte jamais l'état `prete`), puis `commun.ajouter_suivi_resume`. Le jeton d'essai (`essai`) des conversions relancées est respecté : si la fiche a changé d'essai entre-temps, ne rien écrire.
- Produces: `commun.ajouter_suivi_resume(cfg, fiche)` : une ligne dans `<arrivee>\suivi_resumes.csv` (`;`, BOM à la création) : `id`, `date`, `etat`, `duree_s`, `cout_usd`, `tokens_entree`, `tokens_sortie`, `appels`.

- [ ] **Step 1 : tests** — envoyer un PDF par le relais (faux Claude), attendre `etat == "prete"` puis `contenu_etat` final ; vérifier que la note livrée a les trois parties, que `suivi_resumes.csv` a une ligne, que `etat` reste `prete` quand `FAUX_RESUME=erreur`, et que `appel({"action": "etat"})` expose `contenu_etat`.
- [ ] **Step 2 : lancer, vérifier l'échec.**
- [ ] **Step 3 : implémenter.**
- [ ] **Step 4 : toutes les suites depuis la copie courte** (`essai.py`, `essai_squelette.py`, `essai_progression.py programme`, `essai_plan.py`, `essai_reprise.py`, `essai_resume.py`).
- [ ] **Step 5 : commit** — « Résumé : enchaîné après chaque conversion ».

---

### Task 4: Placer — Repères, propriétés et envoi sans résumé

**Files:**
- Modify: `programme/placer.py` (`preparer`, `placer` ; ajouter `poser_liste`)
- Modify: `programme/relais.py` (`action_placer` : `etiquettes`, `sans_resume`)
- Test: `tests/essai_resume.py`

**Interfaces:**
- Produces: `placer.poser_liste(entete, cle, valeurs)` : propriété liste YAML (`cle:` puis `  - "valeur"`), remplace une éventuelle propriété existante (y compris ses lignes `  - …`), liste vide → propriété retirée ; guillemets doubles remplacés par `'`, retours à la ligne aplatis.
- Produces: `placer.placer(cfg, ident, nom, cours, ignorer_squelette=False, etiquettes=None, sans_resume=False)` et `preparer(..., etiquettes=None, sans_resume=False)` :
  - refus si `contenu_etat == "en_cours"` et `sans_resume` faux : « Le résumé est en cours : attendez-le ou cliquez Envoyer sans résumé. » ;
  - `sans_resume` vrai et résumé pas prêt : la partie Résumé de la note (dans le dossier d'arrivée) est remplacée par celle de `partie_resume({}, "non_attendu")` ;
  - ligne « Repères » remplacée par `**Repères :** <cours> · séance <n> · <date> · <nature>` (éléments absents omis) ;
  - propriétés posées si une valeur existe : `nature`, `seance` (chiffres), `date_seance` (`JJ.MM.AAAA`), `sujets` (liste) ; `etiquettes = {"nature", "seance", "sujets": [..]}` envoyé par le menu remplace les valeurs du résumé (nature hors liste ignorée).
- Produces dans `action_placer` : transmet `msg.get("etiquettes")` (dict ou ignoré) et `bool(msg.get("sans_resume"))`.

- [ ] **Step 1 : tests** — placer une note au résumé prêt avec `etiquettes={"nature": "cas", "seance": "4", "sujets": ['A "x"', "B: y", " ", "C"]}` : en-tête YAML valide, `nature: "cas"`, `seance: "4"`, `sujets` en liste de 3, ligne Repères complète dans la note placée ; placer pendant `en_cours` sans `sans_resume` → refus ; avec `sans_resume` → note placée avec « Résumé non attendu », puis faire arriver le résumé (`resumer.resumer`) → le vault n'a pas changé et `contenu_apres_placement == True`.
- [ ] **Step 2 : lancer, vérifier l'échec.**
- [ ] **Step 3 : implémenter.**
- [ ] **Step 4 : toutes les suites depuis la copie courte.**
- [ ] **Step 5 : commit** — « Placer : Repères, propriétés du résumé, envoi sans résumé ».

---

### Task 5: Menu — carte prête et Historique

**Files:**
- Modify: `extension/menu.html` (template `#modele-prete`), `extension/menu.js` (`cartePrete`, `afficherActives`, boucle de 5 s, `afficherArchive`), `extension/menu.css`

**Interfaces:**
- Consumes: champs de la tâche 3 dans `etat.actives[]` / `etat.archive[]` ; `placer` accepte `etiquettes` et `sans_resume`.
- Produces dans la carte prête :
  - `contenu_etat === "en_cours"` : ligne « Résumé en cours… », bouton **Envoyer** inactif, bouton **Envoyer sans résumé** actif ;
  - `"erreur"` : « Résumé indisponible : <contenu_erreur> », Envoyer actif ;
  - `"pret"` : la question traitée et l'idée centrale (2 lignes), puis trois champs pré-remplis : **Nature** (`<select>` des 8 natures), **Séance**, **Sujets** (séparés par des virgules) ; Envoyer joint `etiquettes`.
  - Saisies conservées au rafraîchissement (comme nom et cours).
- Produces : la boucle de 5 s recharge aussi tant qu'une fiche prête a `contenu_etat === "en_cours"`.
- Produces dans l'Historique : coût du résumé ajouté à la ligne des mesures (« Résumé : 0.05 USD ») et « résumé arrivé après l'envoi » quand `contenu_apres_placement`.
- Toute donnée via `textContent`.

- [ ] **Step 1 : HTML/CSS du bloc résumé.**
- [ ] **Step 2 : `menu.js`.**
- [ ] **Step 3 : `node --check extension/menu.js`.**
- [ ] **Step 4 : commit** — « Menu : résumé, nature, séance, sujets, envoi sans résumé ».

---

### Task 6: Configuration, documentation, installation et essai réel

**Files:**
- Modify: `installer.ps1` (valeur par défaut `modele_resume = "sonnet"`, sans écraser une valeur existante), `README.md`, `docs/Workflow.md`

- [ ] **Step 1 : installateur, README (« Utiliser » : parties du bas, attente du résumé, Envoyer sans résumé ; « Limites » : résumé arrivé après l'envoi non ajouté), Workflow (étape résumé, `suivi_resumes.csv`).**
- [ ] **Step 2 : toutes les suites depuis la copie courte, `node --check`.**
- [ ] **Step 3 : commit** — « Chantier 2B : documentation ».
- [ ] **Step 4 (contrôleur, avec Vincent)** : vérifier qu'aucune conversion ne tourne, sauvegarder puis copier `programme\*.py` et `extension\*` dans `%LOCALAPPDATA%\EnvoyerObsidian`, ajouter `"modele_resume": "sonnet"` à `config.json` s'il manque ; Vincent recharge l'extension et convertit une leçon (diapositives) puis un article ; relever durée et coût dans `suivi_resumes.csv` ; vérifier dans Obsidian les trois parties, les liens `→ dans la leçon`, la ligne Repères et les propriétés. Si le coût du résumé dépasse 0.15 USD par leçon, proposer `"haiku"`.
