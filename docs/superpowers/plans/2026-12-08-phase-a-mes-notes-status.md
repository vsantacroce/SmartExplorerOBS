# Phase A — Encadré « ✍️ Mes notes » et propriété `status` — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Le squelette porte un bloc `> [!mes-notes]` vide sous chaque diapositive, la note complète reprend les notes dans ce même type de bloc, les notes écrites par SmartExplorer utilisent `status` au lieu de `statut`, et un script migre les notes déjà dans le Vault.

**Architecture:** Tout se passe dans le relais Python (`programme/`). `squelette.py` écrit et relit le bloc ; la fusion déballe puis remballe une seule fois. Le nom de la propriété vient de la charte du convertisseur (`charte["yaml"][mode]`, lue par `assemble.py` et `assemble_slides.py`) et de trois chaînes écrites en dur. La migration est un script à part, à blanc par défaut.

**Tech Stack:** Python 3 (bibliothèque standard), PyMuPDF (`fitz`) pour `creer`, essais maison `tests/essai_*.py` (fonction `verif`).

**Spec:** `contrats/note.json` (version 2) et `tabula/docs/fusion-tabula-smartexplorer.md` § « Encadré ✍️ Mes notes ». Feuille de route : `docs/superpowers/plans/2026-12-08-feuille-de-route-fusion.md`.

## Global Constraints

- Type de callout : `mes-notes`, écrit `> [!mes-notes] ✍️ Mes notes` (titres existants conservés : « ✍️ Mes notes générales », « Notes de la diapositive / page N »).
- Propriété de suivi : `status` remplace `statut` dans l'en-tête des notes ; valeurs inchangées (`à traiter | traité | révisé` ; squelette : `notes en cours`).
- Les `statut` internes (registre des défauts de la charte, journal d'`assemble_slides.py`, plan du cours) ne changent pas.
- Rien d'écrit par l'utilisateur ne se perd : `squelette.verifier()` doit rester vide après chaque fusion.
- Le relais ne touche jamais au Vault réel pendant les tests ; la migration réelle est lancée par l'utilisateur.
- Branche `go-0.7.0` ; commit auteur `Go <noreply@go.invalid>`, message en français, sans lignes de fin ; un seul commit au feu vert.

## Review Focus

1. Squelette créé avant la mise à jour (sans bloc) puis fusionné après : les notes écrites sous le titre sont reprises comme avant.
2. Notes écrites à la fois dans le bloc et sous le titre hors du bloc : les deux sont gardées, dans l'ordre, dans un seul encadré.
3. Bloc laissé vide : aucun encadré « Mes notes » vide dans la note complète.
4. Citation ou callout écrit dans le bloc (`> > texte`) : un seul niveau retiré, rendu identique après fusion, jamais d'encadré dans l'encadré.
5. Migration lancée deux fois, ou sur une note qui n'est pas de SmartExplorer, ou avec « statut » dans le corps du texte : rien d'autre que l'en-tête et les encadrés connus ne change.

Chaque point a son test dans la tâche qui possède le code (Tâches 2, 3 et 4).

---

### Task 1: Verrouiller le contrat `note` v2

**Files:**
- Modify: `contrats/verrou.json` (par l'outil)

- [ ] **Step 1:** Avec l'accord de l'utilisateur : `python contrats/verifier.py --accepter note`
- [ ] **Step 2:** `python contrats/verifier.py` → attendu : `0 rupture(s), 10 écart(s) connu(s)`, code de sortie 0.

### Task 2: Écrire et relire le bloc dans le squelette

**Files:**
- Modify: `programme/squelette.py` (`creer` l.41-57, `extraire_notes` l.76-92, `_encadre` l.95-96)
- Create: `tests/essai_mes_notes.py` (unitaire, sans relais, tourne sous Linux et Windows : `python tests/essai_mes_notes.py .`)

**Interfaces:**
- Produces: `CALLOUT_MES_NOTES = "> [!mes-notes]"`, `TITRE_MES_NOTES = "✍️ Mes notes"` ; `_encadre(lignes: list[str], titre: str = TITRE_MES_NOTES) -> list[str]` ; `_deballer(lignes: list[str]) -> list[str]` ; `extraire_notes(texte) -> (dict[int, list[str]], list[str])` (signature inchangée, lignes déballées).

- [ ] **Step 1: Tests qui échouent** dans `tests/essai_mes_notes.py` (importe `programme/squelette.py` via `sys.path`, PDF de 2 diapositives paysage créé avec `fitz` comme dans `essai_squelette.py`) :
  - `creer` : chaque `## Diapo N — …` est suivie de `""`, `"> [!mes-notes] ✍️ Mes notes"`, `">"`, `""` ; l'en-tête contient `status: "notes en cours"` et pas `statut:`.
  - `extraire_notes` sur le squelette non rempli → `({}, [])`.
  - bloc rempli `> [!mes-notes] ✍️ Mes notes` / `> absorption = cas fréquent` / `> - question 2025` → `{1: ["absorption = cas fréquent", "- question 2025"]}`.
  - ancien squelette (sans bloc, texte sous le titre) → mêmes notes qu'avant (Review Focus 1).
  - texte dans le bloc puis ligne hors bloc sous le même titre → les deux, dans l'ordre (Review Focus 2).
  - `> > citation` dans le bloc → note `["> citation"]` (Review Focus 4).
  - `_encadre(["a", "", "b"])` → `["> [!mes-notes] ✍️ Mes notes", "> a", ">", "> b"]`.
- [ ] **Step 2:** `python tests/essai_mes_notes.py .` → ÉCHEC sur les vérifications ci-dessus.
- [ ] **Step 3: Implémenter.** `creer` : `status:` et le bloc vide sous chaque titre. `_deballer` : une ligne commençant par `CALLOUT_MES_NOTES` ouvre un bloc et est retirée ; dans le bloc, `"> x"` → `"x"`, `">"` → `""` ; le bloc se ferme à la première ligne qui ne commence pas par `>`. `extraire_notes` applique `_deballer` aux lignes de chaque diapositive et aux notes générales avant `_nettoyer`. `_encadre` écrit `[!mes-notes]`.
- [ ] **Step 4:** `python tests/essai_mes_notes.py .` → toutes les vérifications OK.

### Task 3: Fusion dans `[!mes-notes]` sans perte

**Files:**
- Modify: `programme/squelette.py` (`fusionner` l.99-144, seulement via `_encadre`)
- Modify: `tests/essai_mes_notes.py`, `tests/essai_squelette.py` l.80-82 (chaînes attendues `[!note]` → `[!mes-notes]`)

**Interfaces:**
- Consumes: `extraire_notes`, `_encadre` (Tâche 2).

- [ ] **Step 1: Tests qui échouent** dans `essai_mes_notes.py` : note complète de 3 diapositives (texte fixe dans le test) fusionnée avec un squelette rempli →
  - la diapo 2 contient une seule fois `> [!mes-notes] ✍️ Mes notes` suivi des lignes de l'utilisateur, après le texte de la diapo ;
  - squelette au bloc vide → la note complète ne contient pas `Mes notes` (Review Focus 3) ;
  - `> > citation` → la note complète contient `> > citation` une fois et une seule ligne `[!mes-notes]` dans cette diapo (Review Focus 4) ;
  - `squelette.verifier(final, notes, generales) == []` dans tous les cas.
- [ ] **Step 2:** lancer → ÉCHEC (les encadrés sont encore `[!note]` tant que la Tâche 2 n'est pas faite ; si la Tâche 2 est faite, au moins les nouvelles vérifications de la Tâche 3 échouent avant la mise à jour de `essai_squelette.py`).
- [ ] **Step 3:** adapter `essai_squelette.py` l.80-82 au nouveau type ; aucun autre changement de `fusionner` n'est attendu, en ajouter seulement si un test l'exige.
- [ ] **Step 4:** `python tests/essai_mes_notes.py .` → OK ; sur le PC Windows : `python tests/essai_squelette.py .` → `N/N vérifications réussies`.

### Task 4: `status` partout où une note reçoit son en-tête

**Files:**
- Modify: `programme/skill/charte.yaml` l.41 et l.47 (clé `statut:` sous `yaml.cours` et `yaml.document` → `status:`)
- Modify: `programme/convertir.py` l.53 (consigne d'en-tête envoyée au convertisseur web)
- Modify: `programme/skill/scripts/xlsx_vers_md.py` l.15
- Modify: `contrats/note.json` (retirer les écarts `proprietes.cours`, `proprietes.document`, et `encadre_mes_notes` côté relais), puis re-verrouiller avec accord

- [ ] **Step 1:** `python contrats/verifier.py` après le changement de la charte → `note.proprietes.*` passent de « écart connu » à « conforme » ; s'il reste une rupture c'est que la valeur trouvée ne correspond plus à l'écart déclaré : retirer l'écart du contrat.
- [ ] **Step 2:** `grep -rn '"statut' programme/convertir.py programme/skill/scripts/xlsx_vers_md.py programme/squelette.py` → aucune ligne d'en-tête de note.
- [ ] **Step 3:** contrat `note` → `ecarts_connus` ne garde que `marque_plan` (relais) et `encadre_mes_notes` (tabula) ; `version` reste 2 ; `--accepter note` avec accord ; `python contrats/verifier.py` → `0 rupture(s), 7 écart(s) connu(s)` (6 de Tabula + marque de plan).

### Task 5: Script de migration des notes du Vault

**Files:**
- Create: `programme/migrer_notes.py`
- Create: `tests/essai_migration.py` (unitaire, Linux et Windows)

**Interfaces:**
- Produces: `migrer_texte(texte: str) -> tuple[str, int]` (texte migré, nombre de changements) ; `main(argv: list[str]) -> int`. Usage : `python programme/migrer_notes.py <vault>` (à blanc : liste des fichiers et du nombre de changements) ; `python programme/migrer_notes.py <vault> --appliquer --sauvegarde <dossier hors du Vault>`.
- Règles : seulement les notes dont l'en-tête a `type:` ∈ {`seance`, `document`, `squelette`} ; dans l'en-tête, une clé de premier niveau `statut:` devient `status:` ; dans le corps, une ligne exacte `> [!note] ✍️ Mes notes`, `> [!note] ✍️ Mes notes générales` ou `> [!note] Notes de la diapositive / page N` devient la même avec `[!mes-notes]`. Rien d'autre.

- [ ] **Step 1: Tests qui échouent** dans `essai_migration.py` :
  - note `type: seance` avec `statut: "à traiter"` et un encadré `[!note] ✍️ Mes notes` → `status: "à traiter"`, `[!mes-notes]`, 2 changements ;
  - deuxième passage sur le résultat → texte identique, 0 changement (Review Focus 5) ;
  - note sans `type` ou `type: concept` → inchangée, 0 ;
  - « le statut: juridique » dans le corps et `> [!note] Autre titre` → inchangés ;
  - `main([vault_temp])` sans `--appliquer` → aucun fichier modifié (comparaison du contenu avant/après) ;
  - `--appliquer` sans `--sauvegarde`, ou sauvegarde à l'intérieur du Vault → refus, code 1, aucun fichier modifié ;
  - `--appliquer --sauvegarde D` → fichiers migrés, copie d'origine de chacun sous `D/<chemin relatif>`.
- [ ] **Step 2:** `python tests/essai_migration.py .` → ÉCHEC (module absent).
- [ ] **Step 3:** implémenter `migrer_texte` et `main` (parcours `os.walk` en sautant les dossiers commençant par `.`, lecture/écriture UTF-8, fins de ligne conservées).
- [ ] **Step 4:** `python tests/essai_migration.py .` → OK.

### Task 6: Feu vert et enregistrement

- [ ] **Step 1:** Dire à l'utilisateur ce qui a changé, les tests ciblés passés, la durée de la série ; attendre son accord.
- [ ] **Step 2:** Série complète : `python contrats/verifier.py && python tests/essai_mes_notes.py . && python tests/essai_migration.py .` puis, sur le PC Windows, tous les `tests/essai*.py .` ; côté Tabula `npm test` (inchangé, doit rester 37/37).
- [ ] **Step 3:** Tout vert → un commit sur `go-0.7.0`, auteur `Go <noreply@go.invalid>`, message « SmartExplorer 0.7.0 : encadré [!mes-notes] dans le squelette et la note complète, propriété status, script de migration » ; CHANGELOG mis à jour dans le même commit.
- [ ] **Step 4:** Rappel à l'utilisateur : créer le type `mes-notes` dans Callout Manager ; lancer la migration à blanc sur son Vault, lire la liste, puis `--appliquer --sauvegarde`.
