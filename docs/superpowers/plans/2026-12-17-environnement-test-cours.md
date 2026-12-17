# Environnement de test d'un cours — plan de mise en œuvre

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Copier un cours Moodle entier en un clic (fait par Claude dans le Brave de l'utilisateur), le convertir une fois en
mode test, le figer, puis générer les requêtes des bancs à partir de la copie figée.

**Architecture:** Deux boutons ajoutés dans la page `course/view.php` par l'extension (script de contenu). L'extension
reste mince : elle envoie le HTML de la page au relais, qui renvoie la liste des éléments (analyse Python existante
`programme/moodle.py`) ; l'extension télécharge chaque élément avec la session et l'envoie au relais, qui range la copie
brute et le manifeste. La conversion de test réutilise `convertir.py` avec une configuration à part choisie par une
variable d'environnement. Le figeage et la génération des requêtes tournent hors de Brave.

**Tech Stack:** Python 3 (relais, sans dépendance nouvelle), JavaScript MV3 (extension Brave), TypeScript + tsx (générateur
de requêtes, code du plugin).

**Spec:** `docs/superpowers/specs/2026-12-17-environnement-test-cours-design.md`

## Global Constraints

- Jamais d'écriture dans le vault réel `Obsidian_Cloud_UNIL-2` ni dans `config.json` réel ; le mode test lit
  `config.test.json` (vault `Obsidian_Vault_Test`, dossier d'arrivée à part).
- Racine des copies : `Documents\Banc cours\<cours>\` avec `brut\`, `structure.json`, `manifeste.json`, `notes\`.
- Toute action facturée : annonce du nombre de documents et du coût estimé, « oui » de l'utilisateur, budget total 20 $.
- Le contrat « relais » change (nouvelles actions) : mise à jour du contrat, puis verrouillage seulement avec l'accord
  de l'utilisateur ; wiki et essais des deux côtés dans le même commit (garde `outils/garde.py`).
- Noms de fichiers valides sous Windows (`commun.nettoyer_nom`), accents gardés.
- Aucune clé d'API manipulée par le code du banc de cours.
- Branche `go-0.7.0` ; enregistrement seulement après feu vert (série complète, accord de l'utilisateur).

## Review Focus

1. Deux éléments de même titre dans le cours (ex. deux « Instructions ») → deux fichiers distincts, aucun écrasé.
2. Élément non téléchargeable (quiz, forum, devoir, lien externe) ou réponse HTTP ≠ 200 → ligne du manifeste avec
   statut « non_telechargeable » ou « echec », la capture continue.
3. Dossier Moodle (`mod/folder`) → son contenu téléchargé en zip et décompressé dans la section.
4. Recapture d'un cours déjà copié → nouvelle version datée, l'ancienne copie figée intacte.
5. Conversion de test demandée deux fois → pas de seconde conversion payée pour un fichier déjà converti.

---

### Task 1: Noyau Python du banc de cours

**Files:**
- Create: `programme/banc_cours.py`
- Test: `tests/essai_banc_cours.py`

**Interfaces:**
- Consumes: `moodle.analyser(html, url) -> dict` (sections, ressources), `commun.nettoyer_nom(str) -> str`.
- Produces:
  - `dossier_copie(racine: str, cours_nom: str, quand: str) -> str` — `<racine>/<cours_nom>/<AAAA-MM-JJ HHhMM>/`
  - `elements(html: str, url: str) -> list[dict]` — chaque dict : `ordre, section, titre, type, cmid, url, telechargeable`
  - `enregistrer(copie: str, element: dict, octets: bytes | None, statut: str) -> dict` — écrit le fichier sous
    `brut/<NN section>/`, renvoie la ligne du manifeste (`fichier, taille, sha256, statut`) et l'ajoute à `manifeste.json`
  - `figer(copie: str, notes_vault: str) -> dict` — copie les `.md` et pièces jointes dans `notes/`, ajoute `sha256`
  - `estimer(arrivee_test: str, n: int) -> dict` — `{n, cout_moyen, total}` d'après `suivi.csv` (repli 0.30 $ par document)

- [ ] **Step 1: Write the failing tests** (`tests/essai_banc_cours.py`, style `verif(...)` des autres essais)
  - `elements` sur `tests/fixtures/moodle_mini.html` : quiz et forum `telechargeable == False` ; ressources `True` ; ordre croissant.
  - `enregistrer` deux fois avec le même titre dans la même section → deux fichiers, noms différents.
  - `enregistrer(..., None, "echec")` → ligne avec `statut == "echec"`, aucun fichier.
  - `dossier_copie` deux heures différentes → deux dossiers ; rien d'écrasé.
  - `figer` → chaque fichier de `notes/` a son `sha256` dans le manifeste ; re-figer refuse si `notes/` existe.
  - `estimer` sans `suivi.csv` → `cout_moyen == 0.30`.
- [ ] **Step 2: Run** `python tests/essai_banc_cours.py .` — Expected: ÉCHEC (module absent).
- [ ] **Step 3: Implement** `programme/banc_cours.py` (bibliothèque standard seulement ; `hashlib`, `json`, `shutil`, `zipfile`).
- [ ] **Step 4: Run** `python tests/essai_banc_cours.py .` — Expected: tous OK.

### Task 2: Configuration de test choisie par variable d'environnement

**Files:**
- Modify: `programme/commun.py` (`CONFIG`)
- Create: `config.test.exemple.json`
- Test: `tests/essai_banc_cours.py` (ajout)

**Interfaces:**
- Produces: `commun.CONFIG` = `os.environ.get("SMARTEXPLORER_CONFIG") or <RACINE>/config.json` ; clé nouvelle
  `banc_cours` (défaut `~/Documents/Banc cours`) dans `charger_config()`.

- [ ] **Step 1: Test** : avec `SMARTEXPLORER_CONFIG` pointant un fichier temporaire, `charger_config()["vault"]` est celui du fichier ; sans la variable, chemin `RACINE/config.json` inchangé.
- [ ] **Step 2: Run** — Expected: ÉCHEC.
- [ ] **Step 3: Implement** ; `config.test.exemple.json` : `vault` = `…\Documents\Obsidian_Vault_Test`, `arrivee` = `…\AppData\Local\EnvoyerObsidian\arrivee-test`.
- [ ] **Step 4: Run** — Expected: OK, et `python tests/essai_doublons.py .` toujours OK.

### Task 3: Actions du relais `banc_plan`, `banc_element`, `banc_fin`, `banc_convertir`

**Files:**
- Modify: `programme/relais.py` (table `ACTIONS`), `contrats/relais.json` (actions, version 4), `docs/wiki/` (page du relais)
- Test: `tests/essai_banc_relais.py`

**Interfaces:**
- Consumes: Task 1, Task 2.
- Produces (messages JSON, réponse `{ok, …}`) :
  - `banc_plan {html, url}` → `{ok, copie, elements: [...]}` (crée la copie datée, écrit `structure.json`)
  - `banc_element {copie, element, donnees?: base64, statut}` → `{ok, ligne}`
  - `banc_fin {copie}` → `{ok, resume: {telecharges, non_telechargeables, echecs}}`
  - `banc_convertir {copie, confirmer: bool}` → sans `confirmer` : `{ok, n, cout_moyen, total}` ; avec : crée une fiche
    par fichier brut non encore converti dans l'arrivée de test et lance `convertir.py` avec
    `SMARTEXPLORER_CONFIG=config.test.json` dans l'environnement du processus.

- [ ] **Step 1: Tests** (relais appelé en fonction, `lancer_conversion` remplacé par un enregistreur) : `banc_plan` sur `moodle_mini.html` renvoie les éléments de Task 1 ; `banc_convertir` sans `confirmer` ne crée aucune fiche ; avec `confirmer`, une fiche par fichier et l'environnement passé contient `SMARTEXPLORER_CONFIG` ; second appel → 0 nouvelle fiche (Review Focus 5).
- [ ] **Step 2: Run** `python tests/essai_banc_relais.py .` — Expected: ÉCHEC.
- [ ] **Step 3: Implement** ; mettre `contrats/relais.json` à jour (4 actions, version 4) ; `python contrats/verifier.py` doit montrer seulement `relais.verrou` à verrouiller → **demander l'accord de l'utilisateur avant `--accepter relais`**.
- [ ] **Step 4: Run** essai + `python outils/garde.py --tout` (sans Windows) — Expected: OK.

### Task 4: Boutons dans la page du cours (extension)

**Files:**
- Create: `extension/banc_page.js` (script de contenu : deux boutons, état affiché dans la page)
- Modify: `extension/manifest.json` (`content_scripts` sur `https://moodle.unil.ch/course/view.php*`), `extension/fond.js`
  (messages `banc_capturer`, `banc_estimer`, `banc_convertir`)

**Interfaces:**
- Consumes: actions de Task 3.
- Produces : bouton « Télécharger le cours pour le banc » (id `smx-banc-capturer`), bouton « Convertir la copie (mode
  test) » (id `smx-banc-convertir`) qui affiche d'abord l'estimation (`#smx-banc-etat`) puis un bouton « Confirmer »
  (`smx-banc-confirmer`). `fond.js` : `banc_plan` → pour chaque élément téléchargeable, `fetch(url + "&redirect=1",
  {credentials: "include"})` (dossier : `mod/folder/download_folder.php?id=<cmid>`) → `banc_element` un par un → `banc_fin`.

- [ ] **Step 1: Essai manuel décrit** (pas de banc JS) : recharger l'extension, ouvrir le cours 38075 dans Brave par
  Claude in Chrome, lire `#smx-banc-etat` après clic. Expected : « 34 téléchargés, N non téléchargeables, 0 échec ».
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Vérifier** dans le navigateur intégré que le nombre de fichiers et leurs sections correspondent à la page.

### Task 5: Figer, puis requêtes des bancs depuis la copie figée

**Files:**
- Create: `outils/banc_cours_figer.py` (appelle `banc_cours.figer`), `tabula/plugin/outils/banc/generer-cours.ts`
- Test: `tests/essai_banc_cours.py` (figer), `tabula/plugin/test/banc-cours.test.ts`

**Interfaces:**
- Consumes: Task 1 `figer` ; plugin `preparer`, `elementsCles`, `resumer` (requête capturée, aucun appel).
- Produces: `generer-cours.ts <copie> <sortie.json>` → requêtes `resume` (2 profils de la charte) et `elements_cles`
  par bloc, mêmes consignes que le plugin, format lu par `banc.py` existant.

- [ ] **Step 1: Test** : sur un dossier `notes/` d'essai (2 notes), le générateur produit `2 profils × blocs` requêtes `resume` et une `elements_cles` par bloc ; le message système de chaque requête est identique à `PROMPTS[agent].system`.
- [ ] **Step 2: Run** `npx tsx --test test/banc-cours.test.ts` — Expected: ÉCHEC.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** — Expected: PASS ; `npm test` toujours vert.

### Task 6: Mise en service sur Contrôle Stratégique

- [ ] Clic « Télécharger » (Claude) → contrôle du manifeste.
- [ ] Clic « Convertir » → annonce `n` et coût à l'utilisateur → « oui » → « Confirmer ». Arrêt si le total dépasse 20 $.
- [ ] Figer (`python outils/banc_cours_figer.py "<copie>"` dans le terminal de l'appareil).
- [ ] Générer les requêtes, annoncer le coût des bancs, lancement par le lanceur habituel.
- [ ] Feu vert : série complète sous la garde avec l'accord de l'utilisateur, puis commit local ; liste des fichiers avant tout envoi.
