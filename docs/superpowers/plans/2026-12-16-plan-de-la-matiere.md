# Plan de la matière — plan de construction (version 1)

> **Pour les agents :** SOUS-SKILL REQUIS : superpowers:executing-plans (ou subagent-driven-development) pour suivre ce
> plan tâche par tâche. Les étapes utilisent des cases (`- [ ]`).

**Goal :** dans SmartExplorerOBS, un onglet « Plan de la matière » où le plan d'un cours se construit depuis le
syllabus puis avance section Moodle par section Moodle, chaque étape préparée par l'IA, montrée en aperçu et validée.

**Architecture :** le plan vit dans la note `SmartExplorer/Plan/<cours>/Plan — <cours>.md`, lue et écrite par des
fonctions pures (`core/plan-matiere.ts`). Les étapes viennent de la note « Moodle — <cours> » (`core/plan-etapes.ts`).
L'IA répond par des opérations vérifiées puis appliquées par `core/plan-operations.ts` (règles reprises de
`programme/plan.py` → `valider`). Un service (`src/plan-matiere.ts`) fait les lectures, les appels et les écritures ;
la vue (`src/vue-plan-matiere.ts`) s'affiche dans l'Arbre. Côté SmartExplorerMoodle : la réconciliation et l'écran des
propositions sont retirés.

**Tech Stack :** TypeScript (plugin Obsidian, esbuild, `npm test` = tsx --test), charte YAML compilée
(`scripts/build-charte.mjs`), Python 3 (relais), JavaScript (extension Brave).

**Spec :** `docs/superpowers/specs/2026-12-16-plan-de-la-matiere-design.md` (version 1 seulement ; la section 7.1,
analyse à l'envoi, est la version 2 et n'est pas dans ce plan).

## Global Constraints

- Feu vert : contrats d'abord, tests ciblés après chaque tâche, **aucun commit** avant le feu vert final avec l'accord
  de l'utilisateur ; à la place de chaque commit : `git stash store -m "<tâche>" "$(git stash create)"`.
- Les consignes des agents `plan_lecon` et `plan_etape` sont montrées à l'utilisateur avant le premier appel réel.
- Essais uniquement sur le Vault de test et le dossier d'arrivée de test.
- Couches du plugin respectées (`outils/verifier_dependances.py`) : `core/*` pur, sans Obsidian.
- Chemin de la note : `SmartExplorer/Plan/<cours>/Plan — <cours>.md`, `type: plan-cours`.
- Symboles : ○ prévu, ● vu, ⚠ à vérifier, ↪ repoussé, `~~titre~~` supprimé.
- Une partie modifiée à la main n'est jamais renommée ni déplacée par l'IA.
- Rien n'est écrit dans le plan sans « Valider » ; avant chaque écriture, copie de la version précédente dans
  `.obsidian/plugins/magna-tabula/plans/<cours>/plan-AAAAMMJJ-HHMMSS.md`.
- Textes visibles en français, phrases simples, sans jargon.

## Review Focus

1. Note du plan retouchée à la main (ligne cachée séparée de son titre, titre ajouté sans ligne cachée, titre
   renommé) : la lecture doit garder chaque partie et son identifiant → tests en tâche 2.
2. Bloc `> [!mes-notes]` sous une partie : conservé mot pour mot à chaque écriture → test en tâche 2.
3. Réponse de l'IA avec un extrait absent du texte, un identifiant inconnu, ou un extrait pris dans une
   « Description » écrite à la conversion : opération rejetée et comptée dans l'aperçu → tests en tâche 4.
4. Cours sans note « Moodle — <cours> », ou section ne contenant que des quiz et forums : message clair, la section
   n'est pas une étape → tests en tâche 3, message en tâche 7.
5. Document Moodle de l'étape absent du Vault, puis marqué « Pas grave » : il n'est plus demandé aux étapes suivantes
   et figure au journal → tests en tâche 3 (complétude) et tâche 4 (journal).

---

### Tâche 1 : Contrats

**Fichiers :**
- Modifier : `contrats/note.json` (format de la note du plan), `contrats/relais.json` (retrait de `plan_decider`)
- Modifier : `contrats/README.md` si une rubrique change

**Interfaces :**
- Produit : le format de la note du plan décrit dans `note.json` (rubrique `plan_cours`) : propriétés `type`,
  `cours`, `semaine_validee` (entier ou absent), `ignores` (liste de chaînes), `mise_a_jour` ; ligne cachée
  `%% plan: <id> · <etat> [· prévu S1,S2] [· vu S3] [· à vérifier] [· main] [· repoussé: <texte>] %%` ; rubriques
  réservées `## Séances` et `## Journal`.

- [ ] **Étape 1 :** écrire les deux changements dans les contrats (version +1 chacun).
- [ ] **Étape 2 :** `python contrats/verifier.py` → les ruptures attendues sont listées (verrou).
- [ ] **Étape 3 :** montrer le différentiel à l'utilisateur ; avec son accord seulement :
  `python contrats/verifier.py --accepter note` puis `--accepter relais` → « 0 rupture(s) ».
- [ ] **Étape 4 :** sauvegarde de sécurité.

### Tâche 2 : Lire et écrire la note du plan

**Fichiers :**
- Créer : `tabula/plugin/src/core/plan-matiere.ts`
- Test : `tabula/plugin/test/plan-matiere.test.ts`

**Interfaces :**
- Produit :
  ```ts
  export type EtatPartie = 'prevu' | 'vu' | 'repousse' | 'supprime';
  export interface PartiePlan { id: string; titre: string; niveau: 1 | 2 | 3; parent: string | null; etat: EtatPartie;
    prevu: number[]; vu: number[]; aVerifier: boolean; main: boolean; repousseA: string | null;
    notes: string[]; mesNotes: string[] }
  export interface SeancePlan { numero: number; date: string; titre: string; document: string }
  export interface EntreeJournal { etape: string; date: string; lignes: string[] }
  export interface PlanMatiere { cours: string; etapeValidee: number | null; ignores: string[];
    parties: PartiePlan[]; seances: SeancePlan[]; journal: EntreeJournal[] }
  export function planVide(cours: string): PlanMatiere
  export function lirePlan(texte: string): PlanMatiere
  export function ecrirePlan(p: PlanMatiere, miseAJour: string): string
  export function nouvelId(p: PlanMatiere): string          // « p » + (plus grand numéro + 1)
  export function titrePropre(titreLu: string): string       // sans symbole ni numérotation ni ~~
  export function pasVue(p: PartiePlan, plan: PlanMatiere): boolean   // prévue, et toutes ses séances prévues ≤ étape validée
  ```
- Règles : `##` = niveau 1, `###` = 2, `####` = 3 ; parent = dernier titre de niveau inférieur ; numérotation
  recalculée à l'écriture (`1.`, `1.1`, `1.1.1`) ; la ligne cachée est rattachée au titre le plus proche au-dessus ;
  un titre sans ligne cachée reçoit `nouvelId` et `main: true` ; `- Notes : [[a]], [[b|alias]]` → `notes: ['a','b']` ;
  les lignes d'un bloc `> [!mes-notes]` sous une partie vont dans `mesNotes` et sont réécrites telles quelles ;
  journal : `### <etape> — validée le <date>` puis lignes `- …`, plus récent en haut.

- [ ] **Étape 1 : tests qui échouent** (`plan-matiere.test.ts`) :
  - `aller-retour` : `lirePlan(ecrirePlan(p, d))` deep-equal `p` pour un plan de 3 parties (niveaux 1, 2, 1), une
    vue avec `vu: [3]`, une `repousse` avec `repousseA: 'séance 9'`, une `supprime`, 2 séances, 2 entrées de journal.
  - `symboles` : la sortie contient `## ● 1.`, `### ○ 1.1`, `## ⚠ 2.` (vu + aVerifier), `↪` et `~~…~~`.
  - `ligne cachée séparée` : un texte où une ligne vide sépare `## ○ 1. Intro` de `%% plan: p1 · prevu %%` → partie
    `p1`, titre `Intro`.
  - `titre ajouté à la main` : `### Nouvelle partie` sans ligne cachée sous `p1` → id `p2`, `main: true`, parent `p1`.
  - `mes notes gardées` : un bloc `> [!mes-notes] ✍️ Mes notes\n> à revoir` sous `p1` ressort identique après
    `ecrirePlan(lirePlan(x))`.
  - `propriétés` : `semaine_validee: 3` → `etapeValidee: 3` ; absente → `null` ; `ignores: ["2194942"]` relu.
  - `pas vue` : partie `prevu` avec `prevu: [2, 3]` et `etapeValidee: 3` → vrai ; `etapeValidee: 2` → faux ; partie
    `vu` → faux ; `prevu: []` → faux.
- [ ] **Étape 2 :** `npx tsx --test test/plan-matiere.test.ts` → échec (module absent).
- [ ] **Étape 3 :** écrire `core/plan-matiere.ts`.
- [ ] **Étape 4 :** même commande → tous verts ; `python3 outils/verifier_dependances.py` → conforme.
- [ ] **Étape 5 :** sauvegarde de sécurité.

### Tâche 3 : Étapes depuis la note Moodle, complétude

**Fichiers :**
- Créer : `tabula/plugin/src/core/plan-etapes.ts`
- Test : `tabula/plugin/test/plan-etapes.test.ts`

**Interfaces :**
- Consomme : `SectionMoodle`, `ElementMoodle`, `elementsMoodle(texte)` de `core/arbre.ts`.
- Produit :
  ```ts
  export interface EtapePlan { numero: number; titre: string; elements: ElementMoodle[] }
  export function etapesDepuisMoodle(sections: SectionMoodle[]): { etapes: EtapePlan[]; horsDeroule: SectionMoodle[] }
  export function cleElement(e: ElementMoodle): string            // cmid, sinon nom
  export function manquants(etape: EtapePlan, ignores: string[]): ElementMoodle[]
  export function libelleBouton(etape: EtapePlan | null): string  // « Mettre à jour — <titre> » ; null → « Construire le plan depuis le syllabus »
  ```
- Règles : une section est hors du déroulé si son titre commence par Généralités, Informations, Annonces, Forum,
  Présentation du cours (sans accents ni casse) ou si elle ne contient aucun document (`genre === null`) ; les étapes
  sont numérotées à partir de 1 dans l'ordre ; `manquants` = documents (`genre === null`) d'état `recue` ou
  `a_envoyer` dont `cleElement` n'est pas dans `ignores`.

- [ ] **Étape 1 : tests qui échouent** :
  - `étapes` : sections [« Généralités » (syllabus), « Semaine 1 : Intro » (2 documents), « Quiz » (1 quiz),
    « Topic 2 — Fusion » (1 document)] → 2 étapes numérotées 1 et 2, titres exacts ; `horsDeroule` = Généralités et
    Quiz.
  - `manquants` : étape avec un document `placee`, un `a_envoyer` (cmid 11), un `recue` (cmid 12), un quiz
    `a_envoyer` → `[11, 12]` ; avec `ignores: ['12']` → `[11]`.
  - `libellé` : `libelleBouton({numero:2,titre:'Topic 2 — Fusion',elements:[]})` = `Mettre à jour — Topic 2 — Fusion`.
- [ ] **Étape 2 :** test → échec. **Étape 3 :** écrire le module. **Étape 4 :** test → vert.
- [ ] **Étape 5 :** sauvegarde de sécurité.

### Tâche 4 : Opérations : vérifier, appliquer, journal

**Fichiers :**
- Créer : `tabula/plugin/src/core/plan-operations.ts`
- Test : `tabula/plugin/test/plan-operations.test.ts`

**Interfaces :**
- Consomme : types et `nouvelId` de la tâche 2.
- Produit :
  ```ts
  export type NomOperation = 'ajouter_partie' | 'renommer_partie' | 'deplacer_partie' | 'marquer_fait'
    | 'rattacher_ressource' | 'ajouter_seance' | 'divergence';
  export interface OperationPlan { op: NomOperation; args: Record<string, unknown>; justification: string;
    extrait: string; source: string; ref?: string }
  export function texteCitable(md: string): string[]
  export function citationTrouvee(extrait: string, segments: string[]): boolean
  export function verifierOperations(brut: unknown, plan: PlanMatiere, corpus: Record<string, string[]>):
    { ok: OperationPlan[]; rejets: string[] }
  export function appliquerOperations(plan: PlanMatiere, ops: OperationPlan[], etape: string, date: string):
    { plan: PlanMatiere; journal: string[] }
  export type ActionMain = { quoi: 'renommer'; id: string; titre: string } | { quoi: 'deplacer'; id: string; parent: string | null; ordre: number }
    | { quoi: 'ajouter'; parent: string | null; titre: string } | { quoi: 'marquer'; id: string; etat: EtatPartie }
    | { quoi: 'supprimer'; id: string } | { quoi: 'verifie'; id: string } | { quoi: 'rattacher'; id: string; note: string };
  export function modifierALaMain(plan: PlanMatiere, a: ActionMain, date: string): { plan: PlanMatiere; journal: string[] }
  export function journalEtape(etape: string, date: string, lignes: string[], manquants: string[], ignores: string[]): EntreeJournal
  ```
- Règles reprises de `programme/plan.py` → `valider` : au plus 30 opérations ; `source` doit être une clé de
  `corpus` ; extrait d'au moins 3 mots trouvé dans un segment de sa source (comparaison normalisée comme
  `resumer._carte` : marques de liste et de citation, `*` `_`, apostrophes typographiques, espaces) ; ids connus ou
  `ref` (`n1`, `n2`…) d'un `ajouter_partie` plus haut dans le lot ; doublons rejetés ; un rejet = `"<raison>\t<op>"`.
- `texteCitable` : comme `resumer._texte_citable`, **sauf** que les encadrés `[!abstract]` dont le titre commence par
  « Transcription », « Texte de l'image » ou « Texte de la figure » sont citables ; les autres `[!abstract]`
  (Description, Structure, Graphiques et tableaux) coupent le texte et ne sont pas citables.
- Application : `marquer_fait {id, seance}` → `etat: 'vu'`, `seance` ajoutée à `vu` ; `rattacher_ressource {id}` →
  `source` ajouté à `notes` ; `divergence` → lecture proposée appliquée (`sous_point` : parent = detail ;
  `repousse` : `etat 'repousse'`, `repousseA = detail` ; `supprime` : `etat 'supprime'` ; `autre` : rien) et
  `aVerifier = true` ; `renommer_partie` / `deplacer_partie` sur une partie `main` → ignorée, ligne de journal « gardé
  tel que modifié à la main » ; sur une partie `vu` → appliquée et `aVerifier = true` ; `ajouter_partie` → nouvel id,
  `etat: 'prevu'`, `prevu` des args. Chaque opération appliquée donne une ligne de journal en clair avec la source en
  lien `[[source]]` et l'extrait entre guillemets ; une transcription est signalée « d'après la transcription ».
- `modifierALaMain` : pose `main: true` sur la partie touchée, journal « modifié à la main : … ».

- [ ] **Étape 1 : tests qui échouent** :
  - `citable` : un texte avec `> [!abstract]- Transcription du tableau\n> | S3 | 29.09 | Planification |` et
    `> [!abstract]- Description\n> Un tableau de dates` → « S3 29.09 Planification » citable, « Un tableau de dates »
    non.
  - `vérifier` : 4 opérations — une valide, une avec extrait absent (« extrait absent de la leçon »), une avec id
    `p99` (« id inconnu »), une avec source inconnue → `ok.length === 1`, 3 rejets avec ces raisons.
  - `ref dans le lot` : `ajouter_partie` ref `n1` puis `rattacher_ressource` id `n1` → 2 ok.
  - `appliquer` : sur un plan (p1 vu, p2 prévu `main`, p3 prévu) : `marquer_fait p3 S4` → p3 vu `[4]` ;
    `renommer_partie p2` → titre inchangé + journal « gardé tel que modifié à la main » ; `renommer_partie p1` →
    renommée, `aVerifier` ; `divergence p3 repousse 'séance 9'` → repoussée, `aVerifier`.
  - `journal de l'étape` (Review Focus 5) : `journalEtape('Semaine 4', '16.12.2026', ['a'], ['Exercice 4'], ['Quiz 4'])`
    → `{ etape: 'Semaine 4', date: '16.12.2026', lignes: ['a', 'Manquait : Exercice 4', 'Pas grave : Quiz 4'] }`.
  - `à la main` : `modifierALaMain({quoi:'renommer', id:'p3', titre:'X'})` → titre X, `main: true`, journal.
- [ ] **Étape 2 :** test → échec. **Étape 3 :** écrire le module. **Étape 4 :** test → vert ; vérificateur des
  dépendances → conforme.
- [ ] **Étape 5 :** sauvegarde de sécurité.

### Tâche 5 : Agents `plan_lecon` et `plan_etape`

**Fichiers :**
- Créer : `tabula/skill/agents/plan_lecon.md`, `tabula/skill/agents/plan_etape.md`
- Modifier : `tabula/skill/charte.yaml` (`modeles.plan_lecon`, `modeles.plan_etape` : `claude-opus-5-5`,
  `max_tokens: 8000` ; `schemas.plan_operations` ; section `plan_matiere:` avec `max_caracteres_lecon: 120000`,
  `max_caracteres_etape: 200000`, `max_operations: 30`), `tabula/plugin/src/charte.ts` (`NomAgent` +
  `'plan_lecon' | 'plan_etape'`)
- Test : `tabula/plugin/test/plan-operations.test.ts` (ajout)

**Interfaces :**
- Produit : schéma `plan_operations` = `{ synthese: string, operations: [{ op, args, justification, extrait, source,
  ref? }] }` (même vocabulaire que la tâche 4) ; les deux agents l'utilisent.
- `plan_lecon` reçoit : PLAN ACTUEL (sortie de `ecrirePlan`), LEÇON (nom + texte) ; consigne : les quatre cas de la
  spec section 2 (identique, plan entier avec séance mise en évidence, fragment, plan différent), un plan montré en
  entier ne marque rien comme fait, chaque opération cite un extrait recopié de la leçon et `source` = nom de la
  leçon.
- `plan_etape` reçoit : PLAN ACTUEL, ÉTAPE (numéro, titre de la section Moodle, documents listés par Moodle),
  ANALYSES DES LEÇONS (synthèse + opérations), TEXTES DES LEÇONS ; consigne : combiner en une seule liste cohérente,
  marquer fait ce que l'étape traite, rattacher exercices, annexes et quiz sans changer la structure ; étape 0 : bâtir
  le plan depuis les syllabus (toutes les parties en prévu, séances avec dates).

- [ ] **Étape 1 :** test qui échoue : `CHARTE.schemas.plan_operations` existe et `CHARTE.modeles.plan_lecon.id`
  commence par `claude-`.
- [ ] **Étape 2 :** écrire les deux agents et la charte ; `npm run build` (compile la charte) ; test → vert.
- [ ] **Étape 3 :** **montrer à l'utilisateur le texte des deux consignes** ; attendre son accord avant la tâche 9.
- [ ] **Étape 4 :** sauvegarde de sécurité.

### Tâche 6 : Service du plan (lectures, analyses, proposition, validation, annulation)

**Fichiers :**
- Créer : `tabula/plugin/src/plan-matiere.ts`
- Modifier : `tabula/plugin/ARCHITECTURE.md` (fichier ajouté à la couche `app`)
- Test : `tabula/plugin/test/plan-matiere.test.ts` (ajout : fonction pure `regrouperEtape`)

**Interfaces :**
- Consomme : tâches 2, 3, 4, 5 ; `appelerAgent` (`src/ia/api.ts`) ; `coursDeNote`, `dossiersDeCours`,
  `elementsMoodle` (`core/arbre.ts`).
- Produit :
  ```ts
  export interface AnalyseLecon { cle: string; note: string; synthese: string; operations: OperationPlan[];
    rejets: string[]; date: string }
  export interface PropositionEtape { numero: number; titre: string; manquants: ElementMoodle[];
    analysees: string[]; aAnalyser: string[]; operations: OperationPlan[]; rejets: string[]; synthese: string;
    cout: number | null }
  export class PlanMatiereService {
    constructor(app: App, ia: () => ContexteIA, dossierPlugin: string)
    cheminNote(cours: string): string
    lire(cours: string): Promise<PlanMatiere | null>
    etapes(cours: string): Promise<{ etapes: EtapePlan[]; horsDeroule: SectionMoodle[] } | null>   // null : pas de note Moodle
    preparer(cours: string, numero: number): Promise<PropositionEtape>          // étapes 1 et 2, sans appel
    analyserManquantes(cours: string, p: PropositionEtape, plan: PlanMatiere): Promise<PropositionEtape>  // étape 3
    proposer(cours: string, p: PropositionEtape, plan: PlanMatiere): Promise<PropositionEtape>             // étape 4
    ignorer(cours: string, e: ElementMoodle): Promise<void>
    valider(cours: string, p: PropositionEtape, ecartees: Set<number>): Promise<PlanMatiere>
    corriger(cours: string, a: ActionMain): Promise<PlanMatiere>
    annuler(cours: string): Promise<boolean>
  }
  ```
- Règles : documents de l'étape = notes liées aux éléments de sa section (lien `→ [[note]]` résolu, sinon propriété
  `moodle:` = cmid) ; étape 0 = notes taguées Syllabus du cours + notes des sections hors déroulé ; analyses rangées
  dans `SmartExplorer/Plan/<cours>/.recommandations/<conversion ou nom>.json` (adaptateur du coffre, dossier caché) ;
  une note déjà analysée n'est pas réanalysée ; textes limités par `plan_matiere.max_caracteres_*` (note trop longue
  : refus clair) ; `valider` copie la version précédente (Global Constraints), écrit le plan, ajoute l'entrée de
  journal construite par `journalEtape` (tâche 4), passe `etapeValidee` au numéro ; `annuler` restaure la dernière copie et la retire.
- Fonction pure exportée et testée : `regrouperEtape(etape: EtapePlan, notes: { chemin: string; nom: string;
  moodle: string | null; conversion: string | null; nature: string | null }[], resoudre: (lien: string) => string | null):
  { chemins: string[]; sansNote: ElementMoodle[] }`.

- [ ] **Étape 1 : test qui échoue** `regrouper` : étape de 3 éléments (un lien résolu, un retrouvé par cmid, un sans
  note) → 2 chemins, 1 `sansNote`.
- [ ] **Étape 2 :** test → échec. **Étape 3 :** écrire le service. **Étape 4 :** test → vert ; `npx tsc --noEmit`
  → sans erreur ; vérificateur des dépendances → conforme (ARCHITECTURE.md mis à jour).
- [ ] **Étape 5 :** sauvegarde de sécurité.

### Tâche 7 : Onglet « Plan de la matière »

**Fichiers :**
- Créer : `tabula/plugin/src/vue-plan-matiere.ts`
- Modifier : `tabula/plugin/src/vue-arbre.ts` (bascule à trois segments : Moodle | Plan de la matière | Thèmes du
  cours ; mode `'plan'` → `dessinerPlanMatiere`), `tabula/plugin/src/main.ts` (création du service),
  `tabula/plugin/styles.css`, `tabula/plugin/ARCHITECTURE.md`

**Interfaces :**
- Consomme : `PlanMatiereService` (tâche 6), `libelleBouton` (tâche 3).
- Produit : `export function dessinerPlanMatiere(conteneur: HTMLElement, cours: string, service: PlanMatiereService,
  rafraichir: () => void): Promise<void>`.

- [ ] **Étape 1 :** en-tête : barre d'avancement (parties vues / total hors supprimées), « <étape> validée »,
  bouton `libelleBouton(prochaine étape)`, « Annuler la dernière étape » ; sans note Moodle : « Planifiez d'abord le
  cours dans SmartExplorerMoodle » et pas de bouton.
- [ ] **Étape 2 :** déroulé du bouton en quatre panneaux successifs (spec 7.3) : manquants (Ouvrir sur Moodle /
  Pas grave / Continuer quand même) → liste analysée / à analyser → « Analyser N leçons (coût estimé) » → aperçu
  (changements en évidence, une case par opération, rejets comptés, Valider / Refaire / Abandonner).
- [ ] **Étape 3 :** arbre du plan : gris / noir / orange / barré / « pas vue » en italique ; séances ; notes
  dépliables et cliquables ; clic sur une partie → ses lignes de journal ; menu clic droit = actions `ActionMain` ;
  glisser une partie = `deplacer` ; « À rattacher » en bas (notes du cours sans partie), glisser sur une partie =
  `rattacher`.
- [ ] **Étape 4 :** `npx tsc --noEmit`, `npm test`, `npm run build`, vérificateur → tous verts.
- [ ] **Étape 5 :** sauvegarde de sécurité.

### Tâche 8 : Thèmes du cours tirés du plan

**Fichiers :**
- Modifier : `tabula/plugin/src/core/arbre.ts` (`export function sectionsDuPlan(p: PlanMatiere, resoudre: (n: string) => string | null): Section[]`),
  `tabula/plugin/src/vue-arbre.ts` (si la note du plan existe, `arbreCours` reçoit `sectionsDuPlan`)
- Test : `tabula/plugin/test/arbre.test.ts` (ajout)

- [ ] **Étape 1 : test qui échoue** : plan de 2 chapitres (p1 avec sous-partie p2 portant une note, p3 supprimée) →
  1 section « Intro » (titre propre, sans symbole) contenant la note de p2 ; p3 absente.
- [ ] **Étape 2 :** test → échec. **Étape 3 :** écrire. **Étape 4 :** tests → verts.
- [ ] **Étape 5 :** sauvegarde de sécurité.

### Tâche 9 : SmartExplorerMoodle sans réconciliation ni propositions

**Fichiers :**
- Modifier : `programme/relais.py` (plus d'appel à `lancer_reconciliation` après `placer` ; action `plan_decider`
  retirée de `ACTIONS`), `extension/menu.js` et `extension/menu.css` (bloc des propositions retiré de
  `blocPlanCours` ; bouton « Ouvrir le plan dans Obsidian » → `relais({action:'ouvrir', quoi:'plan', slug})`),
  `tests/essai_plan_cours.py` (attendus)

- [ ] **Étape 1 :** essais concernés lancés avant changement (`essai_plan_cours.py`, `essai_structure.py`) → notés.
- [ ] **Étape 2 :** changer ; `node --check extension/menu.js` ; `python contrats/verifier.py` → 0 rupture.
- [ ] **Étape 3 :** essais ciblés → verts (attendus mis à jour seulement pour le retrait de `plan_decider`).
- [ ] **Étape 4 :** sauvegarde de sécurité.

### Tâche 10 : Documentation, version, feu vert, premier essai

**Fichiers :**
- Modifier : `docs/FONCTIONS.md`, `CHANGELOG.md`, `tabula/plugin/CHANGELOG.md`, `tabula/plugin/manifest.json`
  (0.29.0)

- [ ] **Étape 1 :** fiche des fonctions et journaux des versions à jour ; `python contrats/verifier.py` → fiche OK.
- [ ] **Étape 2 :** demander le feu vert à l'utilisateur (ce qui a changé, tests passés, durée) ; avec son accord :
  série complète (plugin : tsc, tests, build, vérificateur ; relais : essais Linux) → tout vert.
- [ ] **Étape 3 :** installer sur le Vault de test (`plugins/magna-tabula` et extension), comme d'habitude.
- [ ] **Étape 4 :** premier essai avec l'utilisateur sur **Contrôle stratégique** : semaine 0 puis étapes suivantes,
  coût annoncé avant chaque appel ; les défauts trouvés vont dans l'atelier.
- [ ] **Étape 5 :** enregistrement et envoi sur GitHub seulement avec l'accord explicite de l'utilisateur.

---

## Complément du 16.12.2026 (spec : « Complément du 16.12.2026 »)

### Task 11: documents d'une étape (core)
**Files:** Modify `src/core/plan-etapes.ts`, `src/core/plan-matiere.ts`, `src/core/plan-operations.ts`, `contrats/note.json` · Test `test/plan-etapes.test.ts`, `test/plan-matiere.test.ts`, `test/plan-operations.test.ts`
**Produces:** `DocEtape {cle, nom, etat: 'coffre'|'recue'|'a_envoyer', url, chemin, coche, motif}`, `Decision = 'plus_tard'|'ignorer'`, `ChoixDocs {ignores, plusTard, utilises}`, `documentsEtape(numero, st, notes, resoudre, choix): DocEtape[]`, `apresValidation(docs, selection, decisions, choix): {choix: ChoixDocs; lignes: string[]}` ; `PlanMatiere.plusTard/utilises` (propriétés `plus_tard`, `utilises`) ; `journalEtape(etape, date, lignes, lignesDocs)`. `manquants` et `regrouperEtape` retirés.
- Tests : semaine 0 (syllabus pris dans la semaine 1 sans le reste ; Généralités montrées) ; sans syllabus (première section et notes syllabus non rattachées, décochées ; une note syllabus rattachée à une section n'y est pas) ; étape (repris plus tard d'abord, déjà utilisé décoché, ne plus proposer absent) ; après validation (utilisés, manquants repris, plus tard par défaut, ne plus proposer, lignes du journal) ; lecture/écriture des deux propriétés.
Run: `npm test` · Expected: tout passe.

### Task 12: service et onglet
**Files:** Modify `src/plan-matiere.ts`, `src/vue-plan-matiere.ts`, `styles.css`
- `PropositionEtape` : `documents`, `selection`, `decisions` à la place de `manquants`/`ignoresEtape` ; `selectionner(cours, p)` (sans appel) ; `proposer` donne les documents cochés ; `valider` passe par `apresValidation` ; `ignorer` retiré.
- Panneau 1 : liste à cases, Plus tard / Ne plus proposer, « Continuer avec N document(s) » ; étape sans note : « Valider l'étape sans changement » (aucun appel).
Run: `npx tsc --noEmit && npm test && npm run build && python3 outils/verifier_dependances.py` · Expected: propre.

### Task 13: documentation, installation sur le Vault de test
Run: `python3 ../../contrats/verifier.py` · Expected: seuls les verrous `note` et `relais` en attente d'accord.

## Complément 2 du 16.12.2026 (spec : « Complément 2 »)

### Task 14: repères et cases (core)
**Files:** `src/core/arbre.ts` (`cleElement` déplacée ici, `Ligne.cle`), `src/core/plan-etapes.ts`, `src/core/plan-matiere.ts`, `contrats/note.json` · Tests `test/arbre.test.ts`, `test/plan-etapes.test.ts`, `test/plan-matiere.test.ts`
**Produces:** `EtatCase = 'plan'|'plus_tard'|'ecarte'`, `caseSuivante(e)`, `marqueDocument(cle, choix): {texte, couleur: 'vert'|'noir'|null, grise} | null`, `ChoixDocs.utilises: Record<string, number>`, `apresValidation(docs, selection, decisions, choix, numero)`, lignes de `arbreMoodleComplet` avec `cle`.
Run: `npm test` · Expected: tout passe.

### Task 15: l'étape dans l'onglet Moodle
**Files:** `src/vue-arbre.ts`, `src/vue-plan-matiere.ts`, `src/plan-matiere.ts`, `styles.css`
Run: `npx tsc --noEmit && npm test && npm run build && python3 outils/verifier_dependances.py` · Expected: propre ; puis installation sur le Vault de test.
