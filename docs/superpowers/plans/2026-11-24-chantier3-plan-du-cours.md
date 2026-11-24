# Chantier 3 — plan du cours : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tenir, par cours, un `plan.json` hors du vault que l'IA ne réécrit jamais. L'IA propose des opérations après chaque leçon envoyée, Vincent les accepte ou les refuse dans le menu, et « Mettre à jour » génère la note « Plan — <cours>.md » dans `SmartExplorer\Plan\<cours>\`.

**Architecture :**
- `plan.py` (nouveau, sans IA) porte toute la donnée du plan :
  - la lecture et l'écriture de `plan.json` sous verrou ;
  - la validation des opérations proposées par l'IA ;
  - l'application d'une décision ;
  - le rendu de la note.
- `reconcilier.py` (nouveau) est un processus détaché, lancé par le relais après un placement réussi. Il attend le résumé, appelle `claude -p` sans outils, valide la réponse avec `plan.py` et range les propositions.
- Le menu montre une carte par proposition. L'action `plan_decider` applique la décision.
- `placer_genere` écrit désormais dans un sous-dossier par cours.

**Tech Stack :** Python 3.10+ (bibliothèque standard seulement), extension Brave Manifest V3 (JavaScript sans bundler), `claude -p` (sortie JSON).

**Spec :** `docs/superpowers/specs/2026-11-22-plan-moodle-design.md`, section 8. Lire aussi :
- § 3 et § 9, pour les règles d'écriture et le coût ;
- § 6.7, pour la règle de remplacement ;
- § 7.1, pour le champ `sujets` ;
- § 11, point 5 (choix du concepteur) ;
- § 8.4, pour la décision du 23.11.2026 : un dossier par cours, et des liens retrouvés par la propriété `conversion:`.

## Global Constraints

- **Pas de dépendance :** bibliothèque standard Python seulement, aucun module à installer.
- **Vault en écriture :** seul Placer écrit dans le vault, et seulement sous `<vault>\<dossier_depot>`. La réconciliation, `plan.py` et le relais n'écrivent jamais dans le vault. `reconcilier.py` ne reçoit jamais le chemin du vault : il lit uniquement `<arrivee>\<id>\` et `<arrivee>\cours\<slug>\`.
- **Vault en lecture :** le relais lit seulement les en-têtes YAML des notes, par `concepts.chemins_conversions`, jamais leur corps.
- **Notes remplaçables :** seulement `Moodle — <cours>.md` et `Plan — <cours>.md` dans `<vault>\<dossier_depot>\Plan\<cours>\`, et seulement si le fichier existant porte `type: carte-moodle` ou `type: plan-cours`. Tout autre fichier existant est refusé avec un message, sans rien écrire.
- **Rien sans clic :** rien n'est appliqué au plan sans un clic de Vincent. L'IA produit des propositions, jamais le plan.
- **Refus définitif :** une proposition refusée n'est jamais reproposée. Le script l'écarte, même si l'IA la renvoie.
- **Contrôle de l'extrait :** chaque proposition porte une justification d'une phrase et un extrait du document. Le script vérifie que l'extrait figure mot pour mot dans la leçon (espaces et typographie normalisés comme `resumer._normaliser`). Sinon, la proposition est rejetée et journalisée.
- **Sans plan, pas de note :** sans `plan.json` et sans `structure_annoncee` dans le résumé, la réconciliation est sautée, et le menu affiche exactement « Plan : en attente d'un syllabus ou d'une première séance ». Sans aucune partie dans `plan.json`, aucune note « Plan — » n'est générée.
- **Modèle :** `cfg.get("modele_plan") or cfg.get("modele")`. `None` laisse le modèle par défaut de Claude Code.
- **Appel :** `convertir.appeler_claude(..., outils=False)`, comme le résumé.
- **Coût :** une ligne par réconciliation dans `<arrivee>\suivi_plans.csv`, avec le séparateur `;` et un BOM à la création. Les colonnes sont `id;date;etat;duree_s;cout_usd;tokens_entree;tokens_sortie;propositions;rejets`.
- **Statuts d'une partie :** `prevu`, `en_cours`, `fait`, `repousse`, `supprime`. Rôles d'une ressource : `support`, `lecture`, `complement`, `exercice`.
- **Format :** dates en `JJ.MM.AAAA`, textes en français.
- **Texte de l'IA :** il ne crée jamais de lien Obsidian. Il est affiché en texte échappé (fonction `carte._md`, plus `resumer._sans_lien` pour les textes longs).
- **Tests Windows :** ils tournent depuis une copie courte, à cause de la limite MAX_PATH :
  - `git archive HEAD | tar -x -C $D`, puis copier `tests/moodle/*.html` ;
  - lancer `PYTHONUTF8=1 "$LOCALAPPDATA/Python/pythoncore-3.14-64/python.exe" -W error $D/tests/<essai>.py $D`.

## Review Focus

1. **IA désordonnée :** l'IA renvoie du JSON valide mais mal formé (champ manquant, `id` de partie inconnu, `seance` en texte, opération en double). Chaque opération fautive est rejetée seule, les autres passent, et rien ne plante. Test : Tâche 1, `operations_melangees`.
2. **Partie refusée :** une partie nouvelle est refusée alors que d'autres propositions dépendent d'elle. Les dépendantes deviennent « sans objet », sans rester orphelines. Accepter une dépendante avant la partie est refusé avec un message clair. Test : Tâche 2, `dependances`.
3. **Deux réconciliations en même temps :** deux leçons du même cours sont envoyées coup sur coup. Les deux lots de propositions sont gardés, sans écrasement. Test : Tâche 1, `deux_lots_sous_verrou`.
4. **`plan.json` illisible :** il est mis de côté (`plan.json.illisible-<horodatage>`), jamais traité en silence comme vide puis écrasé. Test : Tâche 1, `plan_illisible`.
5. **Note personnelle :** un fichier personnel `Plan — <cours>.md`, sans `type: plan-cours`, existe déjà dans le sous-dossier. Mettre à jour refuse sans rien écrire, y compris la note Moodle du même appel. Test : Tâche 4, `refus_note_etrangere`.

---

### Task 1: Données du plan, validation des propositions, verrou partagé

**Files :**
- Create: `programme/plan.py`
- Modify: `programme/commun.py` (ajout de `verrou`, `Occupe`, `ajouter_suivi_plan`)
- Modify: `programme/concepts.py:96-140` (`_verrou` délègue à `commun.verrou`, le message `OCCUPE` est inchangé)
- Test: `tests/essai_plan_cours.py` (nouveau, même style `verif()` que `tests/essai_plan.py`, bac `tests/bac_plan_cours`)

**Interfaces :**
- Produces :
  - `commun.Occupe(Exception)`.
  - `commun.verrou(chemin, message, attente=10.0, perime=120.0)` : gestionnaire de contexte. Même algorithme que `concepts._verrou` aujourd'hui (O_EXCL, essais toutes les 0.05 s, verrou de plus de `perime` secondes retiré). Lève `commun.Occupe(message)` à l'échéance. `concepts.Occupe` devient un alias de `commun.Occupe`.
  - `commun.ajouter_suivi_plan(cfg, fiche)` : écrit une ligne dans `suivi_plans.csv`, depuis `fiche["plan_reconciliation"]`.
  - `plan.OCCUPE = "Plan du cours occupé : réessayez"`.
  - `plan.vide(cours_vault) -> dict` : un plan vide, structure ci-dessous.
  - `plan.lire(cfg, slug) -> dict | None` : renvoie `None` si le fichier est absent. Un fichier illisible est mis de côté, journalisé dans `cours\<slug>\journal.log`, et la fonction renvoie `None`. Un `OSError` à l'ouverture d'un fichier présent est relevé, jamais mis de côté.
  - `plan.ecrire(cfg, plan)` : écriture atomique, avec une copie datée dans `historique\plan-AAAAMMJJ-HHMMSS.json`.
  - `plan.verrou(cfg, slug)` : `commun.verrou(<cours>\<slug>\plan.lock, OCCUPE)`.
  - `plan.cle(op, args, plan) -> str` : signature d'une opération, utilisée pour les refus et les doublons.
  - `plan.valider(brut, plan_, ident, texte_lecon) -> (list[dict], list[str])` : renvoie les propositions valides et les rejets, sous la forme « raison\télément abrégé ».
  - `plan.ajouter_propositions(cfg, slug, cours_vault, props) -> int` : sous verrou, relit `plan.json` (le crée vide si absent), écarte les clés refusées ou déjà en attente, ajoute le reste, écrit, et renvoie le nombre ajouté.

**Structure de `plan.json` :** spec 8.1, plus les champs techniques.

```json
{"cours_vault": "…", "parties": [{"id": "p1", "ordre": 1, "titre": "…", "parent": null, "prevu": [1], "fait": [],
  "statut": "prevu", "ressources": [{"ref": "fiche:<id>", "role": "support", "note": ""}],
  "source_annonce": "fiche:<id> (<extrait abrégé à 80>)", "repousse_a": ""}],
 "seances": [{"numero": 1, "date": "15.09.2025", "titre": "…", "fiche": "<id>"}],
 "journal": [{"date": "JJ.MM.AAAA", "texte": "…", "source": "fiche:<id>", "decision": "acceptée|refusée|ignorée|sans objet"}],
 "propositions": [{"pid": "op-7", "op": "ajouter_partie", "args": {…}, "justification": "…", "extrait": "…",
                   "fiche": "<id>", "cree_le": "<iso>", "ref": "n1"}],
 "refus": [{"cle": "…", "date": "<iso>"}], "alias": {"new:<id>:n1": "p3"}, "compteur": 7,
 "derniere_note": null, "empreinte_note": null}
```

**Opérations acceptées par `valider` :** au plus 30 par réponse. `brut` est la liste `operations` de l'IA. Chaque élément a la forme `{"op", "args", "justification", "extrait"}`, plus `ref` pour `ajouter_partie`.

| op | args (types exigés) | contrôle |
|---|---|---|
| `ajouter_partie` | `titre` str, `ordre` int ≥ 1, `parent` id ou null, `prevu` list[int] | `ref` : chaîne `n<chiffres>` unique dans le lot |
| `renommer_partie` | `id`, `titre` | — |
| `deplacer_partie` | `id`, `ordre` int ≥ 1, `parent` id ou null | `parent` différent de `id` |
| `marquer_fait` | `id`, `seance` int, `termine` bool (défaut true) | — |
| `rattacher_ressource` | `id`, `role` ∈ rôles, `note` str (défaut "") | `ref` toujours forcé à `fiche:<ident>` |
| `ajouter_seance` | `numero` int, `date` « JJ.MM.AAAA » ou "", `titre` str | `fiche` forcé à `ident` |
| `divergence` | `id`, `constat` str, `lectures` 1 à 3 de `{type ∈ sous_point, repousse, supprime, autre ; detail str}`, `lecture_proposee` ∈ types des lectures | `sous_point` : `detail` doit être un id de partie |

**Règles de validation :**
- **Identifiants de partie :** un `id`, un `parent` ou un `detail` désigne soit un id existant de `plan_["parties"]`, soit un `ref` d'un `ajouter_partie` précédent du même lot. Ce dernier est réécrit en `new:<ident>:<ref>`.
- **Nombres :** tout entier vaut de 1 à 99. Les booléens ne comptent pas comme des entiers.
- **Titres et textes :** ils sont réduits à une ligne (`resumer._une_ligne`). Un titre fait 150 caractères au plus, `justification` et `constat` 300 au plus. Un champ vide est rejeté.
- **Extrait :** `extrait` doit compter au moins 3 mots et se trouver dans `texte_lecon` après normalisation (`resumer._normaliser` des deux côtés, recherche de sous-chaîne). Sinon le rejet est « extrait absent de la leçon ».
- **Clé d'une opération :** `cle` = `op` + `|` + valeurs normalisées (`casefold`, espaces réduits) des champs significatifs :
  - `ajouter_partie` : titre ;
  - `renommer_partie` : id et titre ;
  - `deplacer_partie` : id, ordre et parent ;
  - `marquer_fait` : id et seance ;
  - `rattacher_ressource` : id, ref et role ;
  - `ajouter_seance` : numero ;
  - `divergence` : id et constat.

  Un id `new:…` entre dans la clé par le titre de sa partie à ajouter, pour qu'un refus survive à un nouveau lot.
- **Propositions écartées :** une clé déjà présente dans `plan_["refus"]` donne le rejet « déjà refusée ». Une clé déjà en attente dans `propositions`, ou en double dans le lot, donne le rejet « en double ».

- [ ] **Step 1 : écrire les tests qui échouent.** Ils vont dans `tests/essai_plan_cours.py`. Le bac crée un vault avec le cours `MAS1_Test`, un dossier d'arrivée, `config.json` et une leçon de test, `LECON = "# Diapo 1 — Plan du cours\nLe cours comporte trois parties : principes, impôt sur le revenu et TVA.\n# Diapo 2 — Principes\nLes principes de l'impôt sont la légalité et l'égalité."`. Vérifications :
  - `plan_vide` : `plan.lire(CFG, "MAS1_Test") is None`. Après `ajouter_propositions` d'une liste valide, `plan.json` existe et `cours_vault == "MAS1_Test"`.
  - `operations_melangees` : on passe à `valider` un lot de 6 éléments.
    - Les 2 valides sont gardés : un `ajouter_partie` avec `ref` « n1 » et un `rattacher_ressource` sur « n1 ».
    - Les 4 autres sont rejetés : `id` « p9 » inconnu, `seance` « deux », opération inconnue « supprimer_tout », extrait « inventé de toutes pièces ».
    - Résultat attendu : `len(props) == 2`, `len(rejets) == 4`, `props[1]["args"]["id"] == "new:<ident>:n1"`, `props[1]["args"]["ref"] == "fiche:<ident>"`.
  - `extrait_normalise` : un extrait aux espaces doublées et aux apostrophes typographiques est accepté.
  - `refus_memorise` : après qu'une clé est placée dans `refus`, la même opération est rejetée par `valider` avec « déjà refusée ». C'est aussi le cas pour un `ajouter_partie` de même titre avec une casse différente.
  - `deux_lots_sous_verrou` : deux threads appellent `ajouter_propositions` en même temps, avec des titres différents. Résultat attendu : 2 propositions, `compteur == 2`, `pid` distincts.
  - `verrou_occupe` : quand `plan.lock` est tenu, `ajouter_propositions` avec `attente` courte lève `commun.Occupe` et le message vaut « Plan du cours occupé : réessayez ». Le test passe une `attente` de 0.2 s par un paramètre optionnel `_attente` de `plan.verrou`.
  - `plan_illisible` : `plan.json` contenant « {pas du json » donne `lire is None`, et un fichier `plan.json.illisible-*` existe.
  - `concepts_inchange` : `concepts.OCCUPE == "Conceptual Vault occupé : réessayez"` et `concepts.Occupe is commun.Occupe`.

- [ ] **Step 2 : vérifier l'échec.** Lancer `essai_plan_cours.py`. Résultat attendu : `ModuleNotFoundError: plan`.
- [ ] **Step 3 : implémenter** `commun.verrou`, `commun.Occupe`, `commun.ajouter_suivi_plan`, la délégation dans `concepts._verrou`, puis les fonctions de `plan.py` listées dans *Interfaces*.
  - Les `pid` sont `op-<compteur>`.
  - Le dossier `plan.json` réutilise `commun.dossier_cours`.
  - Le JSON est écrit avec `indent=1, ensure_ascii=False`.
- [ ] **Step 4 :** relancer `essai_plan_cours.py` (tout OK) et `essai_concepts.py` (147/147).
- [ ] **Step 5 : commit.** Message : « Plan du cours : plan.json, validation des propositions, verrou partagé ».

### Task 2: Appliquer une décision

**Files :**
- Modify: `programme/plan.py`
- Test: `tests/essai_plan_cours.py`

**Interfaces :**
- Consumes : Tâche 1.
- Produces :
  - `plan.libelle(prop, plan_) -> str` : phrase en clair d'une proposition, en texte brut. Exemples :
    - « Ajouter la partie « TVA » (ordre 3) » ;
    - « Rattacher cette leçon à la partie « Principes » (support) » ;
    - « Marquer « Principes » comme faite en séance 2 » ;
    - « Divergence sur « TVA » : <constat> ».
  - `plan.choix_possibles(prop) -> list[{"valeur", "libelle"}]` :
    - pour une opération ordinaire : `[{"accepter","Accepter"},{"refuser","Refuser"}]` ;
    - pour une `divergence` : une entrée par lecture, avec les libellés « Sous-point de « <titre> » », « Repoussée », « Supprimée » et « Autre : <detail> », puis `{"ignorer","Ignorer pour l'instant"}`. La lecture proposée vient en premier.
  - `plan.decider(cfg, slug, pid, choix) -> {"ok": True, "texte": str}` ou `{"ok": False, "refus": str}`. Elle travaille sous verrou et relit le plan.

**Effets de `decider` :**
- **accepter :**
  - `ajouter_partie` : nouvel id `p<n>`, avec n le plus petit entier libre. La partie est insérée à `ordre` parmi ses sœurs, et les sœurs dont l'ordre est supérieur ou égal sont décalées de 1. `statut` vaut `prevu`, et `alias["new:<fiche>:<ref>"]` reçoit l'id.
  - `renommer_partie` : change le titre.
  - `deplacer_partie` : change le parent et l'ordre. Un parent qui serait un descendant de la partie est refusé avec « déplacement impossible : la partie deviendrait sa propre sous-partie ».
  - `marquer_fait` : ajoute la séance à `fait`, sans doublon et en ordre trié. `statut` devient `fait`, ou `en_cours` si `termine` vaut false.
  - `rattacher_ressource` : remplace l'entrée qui a le même `ref`, sinon en ajoute une.
  - `ajouter_seance` : remplace la séance de même numéro, sinon en ajoute une, puis trie les séances par numéro.
- **divergence avec une lecture :**
  - `sous_point` : `parent` = `detail`, résolu par les alias ;
  - `repousse` : `statut` = `repousse` et `repousse_a` = `detail` ;
  - `supprime` : `statut` = `supprime` ;
  - `autre` : aucun changement dans les parties, seulement une ligne de journal.
- **Dans tous les cas acceptés :** une ligne de journal `{date du jour, texte = libelle, source = "fiche:<id>", decision = "acceptée"}`, et la proposition est retirée de la liste.
- **refuser :** la clé va dans `refus` et le journal reçoit la décision « refusée ». Si c'est un `ajouter_partie`, chaque proposition en attente qui le désigne par `new:<fiche>:<ref>` est retirée, avec la décision « sans objet » au journal.
- **ignorer** (divergence seulement) : la proposition est retirée et le journal reçoit « ignorée ». La clé n'entre pas dans `refus`.
- **Proposition dont un id `new:…` n'a pas encore d'alias :** si l'`ajouter_partie` correspondant est encore en attente, la réponse est le refus « acceptez d'abord la partie « <titre> » », sans rien changer.
- **Proposition dont la partie n'existe plus :** décision « sans objet » au journal, et la proposition est retirée.
- **`pid` inconnu :** refus « proposition inconnue ou déjà traitée ». Un choix hors de `choix_possibles` est refusé avec « choix invalide ».

- [ ] **Step 1 : tests qui échouent.**
  - `application_de_chaque_type` : on part d'un plan avec p1 « Principes » et p2 « TVA », puis on accepte une proposition de chaque type, dans cet ordre : ajouter « Impôt sur le revenu » à l'ordre 2, renommer p2 en « TVA et droits », déplacer p2 sous p1, marquer_fait p1 en séance 2 avec `termine` false, rattacher, ajouter_seance 2. On vérifie après chaque acceptation :
    - l'ordre p1, p3, p2 avant le déplacement ;
    - `p2.parent == "p1"` ;
    - `p1.statut == "en_cours"` et `fait == [2]` ;
    - la ressource `fiche:<id>` (support) ;
    - `seances[0]["numero"] == 2` ;
    - 6 lignes de journal « acceptée ».
  - `cycle_refuse` : déplacer p1 sous p2, quand p2 est enfant de p1, donne `ok` False et laisse le plan inchangé.
  - `dependances` : un lot contient `ajouter_partie` n1 et `rattacher_ressource` sur n1.
    - Accepter le rattachement d'abord est refusé avec « acceptez d'abord la partie ».
    - Refuser la partie ensuite retire le rattachement avec la décision « sans objet ».
    - Un nouveau lot qui propose la même partie, avec une casse différente, est rejeté par `valider` avec « déjà refusée ».
  - `divergence_trois_lectures` : sur trois copies du même plan, appliquer `sous_point` (detail p1) puis `repousse` (detail « séance 9 ») puis `supprime` à p2 donne respectivement `parent == "p1"`, `statut == "repousse"` avec `repousse_a == "séance 9"`, et `statut == "supprime"`. `ignorer` laisse les parties inchangées et ne crée aucun refus. `choix_possibles` d'une divergence se termine par `ignorer`.
  - `choix_invalide` : `decider(..., "accepter")` sur une divergence donne `ok` False avec « choix invalide ».
- [ ] **Step 2 :** lancer l'essai. Résultat attendu : ÉCHEC, faute de `decider`.
- [ ] **Step 3 : implémenter** `libelle`, `choix_possibles` et `decider` dans `plan.py`.
- [ ] **Step 4 :** relancer l'essai, tout doit être OK.
- [ ] **Step 5 : commit.** Message : « Plan du cours : application des décisions, refus mémorisés, dépendances ».

### Task 3: Réconciliation après l'envoi

**Files :**
- Create: `programme/reconcilier.py`
- Modify: `programme/relais.py` (`lancer_reconciliation`, appel dans `action_placer`, `resume_fiche` + `plan_reconciliation`)
- Modify: `tests/faux_claude.py` (branche « RÉCONCILIATION DU PLAN »)
- Test: `tests/essai_plan_cours.py`

**Interfaces :**
- Consumes : `plan.lire`, `plan.valider`, `plan.ajouter_propositions`, `commun.ajouter_suivi_plan`, `convertir.appeler_claude`, `convertir.mesures_depuis`, `resumer.texte_pour_ia`, `resumer._extraire_json`, `placer.lire_proprietes`.
- Produces :
  - `reconcilier.REPERE = "RÉCONCILIATION DU PLAN"`.
  - `reconcilier.consigne_plan(plan_, contenu, reperes, texte, refus_libelles) -> str`. Délimiteurs `=====DEBUT_PLAN=====`/`=====FIN_PLAN=====`, `=====DEBUT_RESUME=====`/`=====FIN_RESUME=====` et `=====DEBUT_LECON=====`/`=====FIN_LECON=====`, neutralisés dans la donnée comme `resumer._neutraliser`. Le texte de la leçon est tronqué à 30'000 caractères, avec la mention « (texte tronqué) ».
  - `reconcilier.reconcilier(cfg, ident, attente_max=2700, pas=5) -> dict` : ne lève jamais d'exception et écrit `fiche["plan_reconciliation"]`.
  - `relais.lancer_reconciliation(cfg, ident)` : processus détaché, mêmes options que `lancer_conversion`, journal `<id>\plan.log`.

**Déroulement de `reconcilier` :**
1. **Lire la fiche.** Si elle n'a pas de `cours`, ou si elle n'est pas `placee`, rien n'est fait et la fonction renvoie `{"etat": None}`.
2. **Annoncer le travail.** Écrire `plan_reconciliation = {"etat": "en_cours", "pid": os.getpid(), "debut": iso}`. Chaque écriture de la fiche est précédée d'une relecture, et seul le champ `plan_reconciliation` change.
3. **Attendre le résumé.** Tant que `contenu_etat == "en_cours"`, attendre `pas` secondes, sans dépasser `attente_max`. Si `contenu_etat` ne vaut pas `pret` à la fin, l'état devient `saute` avec la raison « résumé indisponible ».
4. **Vérifier le point de départ.** Avec `plan_ = plan.lire(...)`, si le plan est absent ou n'a aucune partie, et que `contenu["structure_annoncee"]` est vide, l'état devient `saute` avec la raison « en attente d'un syllabus ou d'une première séance ». Aucun appel n'est fait.
5. **Préparer la consigne.** Les repères `seance`, `date_seance` et `nature` sont lus dans l'en-tête de la note de `livraison\`, que Placer y a posé. La consigne reçoit aussi les libellés des 50 derniers refus, à partir de `refus[].cle`.
6. **Appeler l'IA.** `appeler_claude(cfg, consigne, travail, [], modele=cfg.get("modele_plan") or cfg.get("modele"), outils=False)`. La réponse attendue est un objet JSON `{"operations": [...]}`.
7. **Valider et ranger.** `plan.valider(operations, plan_ or plan.vide(cours), ident, texte complet de la leçon)`, puis `ajouter_propositions`. Les rejets vont au journal `plans`.
8. **Clore.**
   - En cas de réussite, `plan_reconciliation` reçoit `{"etat": "pret", "propositions": n, "rejets": k, "mesures": {...}, "fin": iso}`.
   - En cas d'échec de l'IA ou de JSON absent : `etat` vaut `erreur`, avec `raison` abrégée à 200 caractères.
   - Si le verrou est occupé, un nouvel essai a lieu 3 fois à 5 s d'intervalle, puis `erreur` avec « Plan du cours occupé ».
   - Dans tous les cas, `commun.ajouter_suivi_plan` est appelé.

**Lancement depuis le relais :** dans `action_placer`, après un placement réussi, si `fiche["cours"]` est rempli et que `fiche.get("contenu_etat") in ("pret", "en_cours")`, appeler `lancer_reconciliation`. Un échec de lancement est journalisé dans `erreurs_relais` et n'empêche jamais la réponse `ok`.

**Faux Claude :** la consigne contient « RÉCONCILIATION DU PLAN ». La variable d'environnement `FAUX_PLAN` choisit le mode :
- **vide ou `normal`** : renvoie `ajouter_partie` n1 « Principes » (ordre 1, prevu [1]), `rattacher_ressource` sur n1 (support), `ajouter_seance` 1 et `marquer_fait` n1 en séance 1. L'extrait est la première ligne de la leçon qui compte au moins 3 mots.
- **`divergence`** : une divergence sur le premier id du plan, avec les 3 lectures.
- **`invente`** : un extrait absent de la leçon.
- **`erreur`** : code 1.

Le faux Claude note ses arguments dans `faux_plan_args.txt`.

- [ ] **Step 1 : tests qui échouent.** Fiche placée dans le bac, avec `livraison\Leçon.md` contenant `LECON` et un en-tête `seance: "1"`, `contenu_etat` « pret » et `contenu.structure_annoncee` `["principes","impôt","TVA"]`.
  - `premiere_reconciliation` : `reconcilier.reconcilier(CFG, id)` donne `etat` « pret » et 4 propositions dans `plan.json`. Une ligne apparaît dans `suivi_plans.csv`, et `faux_plan_args.txt` contient `--tools`.
  - `saute_sans_syllabus` : sans `structure_annoncee` et sans plan, `etat` vaut « saute » et la raison vaut « en attente d'un syllabus ou d'une première séance ». Le faux Claude n'est pas appelé.
  - `attend_le_resume` : avec `contenu_etat` « en_cours », un thread passe à « pret » après 1 s. `reconcilier(..., pas=0.2)` donne `etat` « pret ».
  - `resume_en_erreur` : `contenu_etat` « erreur » donne `saute` avec « résumé indisponible ».
  - `ia_en_panne` : `FAUX_PLAN=erreur` donne `etat` « erreur » et laisse `plan.json` inchangé.
  - `extrait_invente` : `FAUX_PLAN=invente` donne `etat` « pret », 0 proposition et au moins 1 rejet, avec une ligne au journal `plans`.
  - `consigne_neutralisee` : une leçon qui contient « =====FIN_LECON===== » ne ferme pas le bloc. Il n'y a qu'une seule occurrence exacte de la marque, la vraie.
  - `relais_lance` : `relais.action_placer` sur une fiche prête lance la réconciliation. Le test remplace `relais.lancer_reconciliation` par une fonction qui enregistre l'appel. Une fiche sans `contenu_etat` ne lance rien.
- [ ] **Step 2 :** lancer l'essai, il doit être en ÉCHEC.
- [ ] **Step 3 : implémenter** `reconcilier.py`, le faux Claude, et le lancement dans `relais.py`.
  - `reconcilier.py` se lance aussi en `python reconcilier.py <id>`.
  - Ajouter `"plan_reconciliation"` aux clés de `resume_fiche`.
- [ ] **Step 4 :** relancer l'essai, puis `essai.py` et `essai_resume.py`. Tout doit être OK.
- [ ] **Step 5 : commit.** Message : « Réconciliation du plan après l'envoi, propositions vérifiées par script ».

### Task 4: Note « Plan — <cours> », dossier par cours, Mettre à jour

**Files :**
- Modify: `programme/plan.py` (`rendre`, `nom_note`, `empreinte`)
- Modify: `programme/placer.py:593-640` (`placer_genere` vers `Plan\<slug>\`)
- Modify: `programme/plan_relais.py` (`mettre_a_jour`, `plan_etat`, `_resume_cours` : chemin du sous-dossier)
- Modify: `tests/essai_plan.py` (chemins attendus dans `Plan\<cours>\`)
- Test: `tests/essai_plan_cours.py`

**Interfaces :**
- Consumes : `concepts.chemins_conversions(cfg)` (`{conversion: chemin relatif sans .md}`), `carte._md`, `carte._yaml`, `carte._heure`, `resumer._sans_lien`, `commun.lire_fiche`.
- Produces :
  - `plan.nom_note(plan_) -> "Plan — <cours_vault>.md"`.
  - `plan.rendre(cfg, plan_) -> str`.
  - `plan_relais.plan_etat` renvoie en plus `"plans": [{"slug", "cours_vault", "statut": "attente"|"actif", "message", "propositions": [{"pid", "texte", "justification", "extrait", "choix"}], "reconciliations_en_cours": int, "a_mettre_a_jour": bool, "ancienne_note": str|None}]`. Il y a une entrée par cours qui a une carte ou un `plan.json`. Les autres clés sont inchangées.
  - `plan_relais.mettre_a_jour` génère la note « Moodle — » si une carte existe, et la note « Plan — » si le plan a au moins une partie. Elle refuse « rien à mettre à jour pour ce cours » si aucune des deux n'est à générer. Les deux notes sont placées en un seul appel à `placer_genere`. En cas de réussite, la fonction écrit `derniere_note` et `empreinte_note` dans le plan, sous verrou.

**Rendu :** spec 8.4, à reproduire exactement pour les lignes ci-dessous.
- **En-tête :**
  ```
  ---
  type: plan-cours
  cours: "<cours>"
  mise_a_jour: "JJ.MM.AAAA HH:MM"
  ---
  # Plan — <cours>
  ```
- **Ligne de bilan :** `> {n} parties · {f} faites · {e} en cours · {r} repoussée(s) · {k} propositions en attente dans SmartExplorerOBS`. Les parties supprimées ne sont pas comptées, et chaque compteur à zéro est omis, sauf le nombre de parties.
- **Parties de premier niveau :** dans l'ordre, sous la forme `## {i}. {titre}` suivie du suffixe de statut : ` ✅` (fait), ` ⏳` (en cours), ` ↪ repoussée` + ` à {repousse_a}` si renseigné, ` ✖ supprimée`. Une partie prévue n'a pas de suffixe.
- **Sous-parties :** `### {i}.{j} {titre}`, sur un seul niveau. Un niveau plus profond est rendu comme `###` et numéroté à la suite.
- **Lignes de détail :** elles commencent par `> `, et une ligne est omise si elle est vide.
  - `**Prévu :** séance(s) a, b et c.` suivi de ` **Fait :** séances …` ;
  - `**Supports :**`, `**Lectures :**`, `**Compléments :**` et `**Exercices :**` : liens séparés par `, `, avec la `note` entre parenthèses ;
  - `**Résumé :**` : `idee_centrale` du premier support placé, passée par `_sans_lien`, ou rien.
- **Liens vers les leçons :** une ressource `fiche:<id>` devient `[[<chemin>|<nom>]]`, où `<chemin>` vient de `chemins_conversions()[id]`. Sinon, c'est `<nom> (non placée)`, avec le nom de la fiche échappé.
- **Section séances :** `## Séances`, puis le tableau `| N° | Date | Titre | Support | Parties traitées |` (parties traitées : numéros des parties dont `fait` contient la séance). Sans séance : « Aucune séance enregistrée. ».
- **Section changements :** `## Changements de structure`, puis `- JJ.MM.AAAA — <texte> (<source en lien si placée>). <Décision avec majuscule>.`, dans l'ordre du journal. Sans changement : « Aucun changement. ».

**Dossier par cours :**
- `placer_genere` écrit dans `<vault>\<dossier_depot>\Plan\<slug>\`. Elle vérifie que ce chemin est dans le dossier `Plan` et dans le dépôt (`_dans`), et le crée s'il manque. La règle de type est inchangée.
- **Ancienne note :** `plan_etat` signale l'ancienne note `Plan\Moodle — <cours>.md`, posée à la racine de `Plan\` par le chantier 1, dans `ancienne_note` (chemin relatif au vault), si elle existe. Le menu affiche « Ancienne note à supprimer à la main : <chemin> ». Placer ne la supprime jamais.
- **Note à jour :** `a_mettre_a_jour` vaut vrai si la note Moodle est en retard (règle actuelle, chemin du sous-dossier), ou si l'`empreinte` du rendu du plan diffère de `empreinte_note`, ou si le fichier « Plan — » manque alors que le plan a des parties.

- [ ] **Step 1 : tests qui échouent.**
  - `rendu_reference` : un plan à 3 parties. p1 est faite en séances 1 et 2, avec un support placé dont `conversion` est connu (faux index via une note du vault `MAS1_Test/S01.md` avec `conversion: "<id>"`) et une lecture non placée. p2 est en cours, p3 est repoussée « à la séance 9 », et il y a 2 propositions en attente. Vérifications :
    - la ligne de bilan exacte : `> 3 parties · 1 faite · 1 en cours · 1 repoussée · 2 propositions en attente dans SmartExplorerOBS` (singulier « faite » quand f = 1) ;
    - `## 1. Principes ✅` et `## 3. TVA ↪ repoussée à la séance 9` ;
    - le lien `[[MAS1_Test/S01|S01]]` ;
    - « (non placée) » ;
    - une ligne du tableau des séances ;
    - une ligne « Acceptée. ».
  - `titre_ia_echappe` : un titre « [[Piège]] » est rendu sans `[[`.
  - `mettre_a_jour_deux_notes` : un cours avec une carte et un plan. Les fichiers `Plan/MAS1_Test/Moodle — MAS1_Test.md` et `Plan/MAS1_Test/Plan — MAS1_Test.md` existent, et le second commence par `---\ntype: plan-cours\n`. `a_mettre_a_jour` devient False, puis redevient True après une acceptation.
  - `refus_note_etrangere` : un `Plan — MAS1_Test.md` personnel (sans `type`) dans le sous-dossier donne un refus, et la note Moodle n'est pas écrite non plus.
  - `ancienne_note_signalee` : une note `Plan/Moodle — MAS1_Test.md` à la racine apparaît dans `ancienne_note`.
  - `attente_syllabus` : un cours cartographié sans plan a `statut` « attente » et le message « Plan : en attente d'un syllabus ou d'une première séance ».
  - Dans `essai_plan.py`, adapter les chemins attendus à `Plan/<cours>/` sans changer le reste. Le total doit rester 132.
- [ ] **Step 2 :** lancer les deux essais, ils doivent être en ÉCHEC.
- [ ] **Step 3 : implémenter.**
- [ ] **Step 4 :** relancer `essai_plan_cours.py`, `essai_plan.py` (132/132), `essai_concepts.py` et `essai.py`. Tout doit être OK.
- [ ] **Step 5 : commit.** Message : « Note Plan du cours générée, un dossier par cours dans SmartExplorer\Plan ».

### Task 5: Menu — propositions, décisions et coût

**Files :**
- Modify: `programme/relais.py` (action `plan_decider`)
- Modify: `extension/menu.html` (modèle `modele-plan-cours`), `extension/menu.js` (onglet Plan, Historique), `extension/menu.css` si un style manque
- Test: `tests/essai_plan_cours.py` (action relais) ; `node --check extension/*.js`

**Interfaces :**
- Consumes : `plan.decider`, `plan_etat()["plans"]`, `resume_fiche` (`plan_reconciliation`).
- Produces : action relais `{"action": "plan_decider", "slug", "pid", "choix"}`. Elle renvoie la réponse de `plan.decider`, ou `{"ok": False, "refus": "Plan du cours occupé : réessayez"}` sur `commun.Occupe`. Elle refuse « décision invalide » si l'un des trois champs n'est pas une chaîne.

**Menu, onglet Plan de cours :**
- **Bloc par cours :** pour chaque entrée de `plans`, un bloc « Plan du cours — <cours_vault> », placé sous la carte Moodle du même cours, ou seul si le cours n'a pas de carte. Il contient :
  - le `message` du statut ;
  - « Réconciliation en cours… » si `reconciliations_en_cours` est supérieur à 0 ;
  - l'ancienne note à supprimer, si elle est signalée ;
  - une carte par proposition : `texte` en gras, `justification`, `extrait` entre guillemets en petit, et un bouton par entrée de `choix` (le premier en style principal) ;
  - un bouton **Mettre à jour**, si le cours n'a pas de carte Moodle et que `a_mettre_a_jour` est vrai. Sinon, c'est le bouton existant de la carte Moodle qui sert.
- **Clic sur un choix :** il désactive les boutons de la carte, envoie `plan_decider`, affiche le statut renvoyé, puis lance `chargerPlan()`. Sur refus, les boutons sont réactivés.
- **Textes :** tout texte venant du relais passe par `textContent`, jamais par `innerHTML`.
- **Compteur de l'onglet :** il ajoute le nombre total de propositions en attente.
- **Historique :** à côté de « Résumé : X USD », afficher « Plan : X USD » si `plan_reconciliation.mesures.cout_usd` est renseigné, « Plan : en cours » si `etat == "en_cours"`, « Plan : <raison> » si l'état est `saute` ou `erreur`.

- [ ] **Step 1 : test qui échoue.** `relais_plan_decider` : `relais.ACTIONS["plan_decider"](CFG, {...})` accepte une proposition du bac, puis le même `pid` donne `ok` False. Le message `{"slug": 3}` donne « décision invalide ».
- [ ] **Step 2 :** lancer l'essai, il doit être en ÉCHEC.
- [ ] **Step 3 : implémenter.** D'abord l'action relais, puis `menu.html`, puis `menu.js`, dans le style des blocs existants « Notions à réunir » (`menu.js:550-590`).
- [ ] **Step 4 :** relancer l'essai, qui doit être OK, puis `node --check extension/menu.js extension/fond.js`.
- [ ] **Step 5 : commit.** Message : « Menu : propositions du plan, décisions, coût de la réconciliation ».

### Task 6: Vocabulaire du plan dans les sujets du résumé

**Files :**
- Modify: `programme/resumer.py` (`consigne_resume`, `consigne_synthese`, `valider`, `_resumer`)
- Test: `tests/essai_resume.py`

**Interfaces :**
- Consumes : `plan.lire`, `commun.nettoyer_nom`.
- Produces : `resumer.sujets_connus(cfg, fiche) -> list[str]`. Elle renvoie les titres des parties non supprimées de `plan.json` du cours `fiche["cours_propose"]`, ou `[]` si le cours est absent, si le plan est absent, ou si la lecture lève une erreur (jamais d'exception). `consigne_resume(texte, sources, sujets=())` et `consigne_synthese(..., sujets=())` ajoutent, si `sujets` n'est pas vide, un bloc `SUJETS CONNUS` (un titre par ligne) et la règle « Pour `sujets`, reprends tel quel un titre de SUJETS CONNUS quand il convient ». `valider(reponse, md, sujets=())` pose `connu: true` sur un sujet dont le titre est égal à un sujet connu, sans tenir compte de la casse ni des espaces.

- [ ] **Step 1 : test qui échoue.** Dans `essai_resume.py`, `sujets_du_plan` : une fiche avec `cours_propose` et un `plan.json` qui contient « TVA ». La consigne contient « SUJETS CONNUS » et « TVA », et un sujet « tva » renvoyé par le faux Claude ressort avec `connu: true`. Sans plan, la consigne ne contient pas « SUJETS CONNUS ».
- [ ] **Step 2 :** lancer l'essai, il doit être en ÉCHEC.
- [ ] **Step 3 : implémenter.** `_resumer` lit `sujets_connus(cfg, fiche)` une fois et les transmet aux consignes et à `valider`.
- [ ] **Step 4 :** `essai_resume.py`, tout doit être OK, avec le nouveau total affiché.
- [ ] **Step 5 : commit.** Message : « Résumé : sujets repris du vocabulaire du plan du cours ».

### Task 7: Documentation

**Files :**
- Modify: `docs/Workflow.md` (nouvelle section « 6 quater. Plan du cours (chantier 3) », placée après la § 6 ter, et § 4 Dossiers : `cours\<slug>\plan.json`, `suivi_plans.csv`)
- Modify: `README.md` (étape « Plan du cours » dans *Utiliser*, lignes « Réconciliation » et « Placer (Mettre à jour) » dans *Ce qui écrit où*, limites, réglage `modele_plan`)
- Modify: `programme/placer.py` (docstring, exception a : le sous-dossier `Plan\<cours>\`)

- [ ] **Step 1 : écrire les sections.** Elles disent :
  - quand la réconciliation part ;
  - ce qu'elle coûte et où le voir ;
  - qu'aucune proposition n'est appliquée sans clic, et que les refus ne reviennent pas ;
  - le dossier par cours, et que l'ancienne note à la racine de `Plan\` est à supprimer à la main ;
  - le message d'attente du syllabus.
- [ ] **Step 2 :** relire à la recherche des chemins `SmartExplorer\Plan\Moodle — ` restés sans sous-dossier :
  ```
  grep -rn "Plan\\\\Moodle\|Plan/Moodle" docs README.md programme
  ```
  Ce qui reste ne doit être que des mentions de l'ancienne note.
- [ ] **Step 3 : commit.** Message : « Documentation du plan du cours (chantier 3) ».
