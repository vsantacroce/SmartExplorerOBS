# Plan de la matière — conception

Date : 16.12.2026. Remplace les sections 8.1 à 8.3 de `2026-11-22-plan-moodle-design.md` (plan stocké à part,
propositions validées une par une dans Brave). La section 8.4 (une note par cours dans `SmartExplorer/Plan/<cours>/`)
reste.

## 1. Intention

L'utilisateur veut, pour chaque matière, un **plan en arbre** (chapitres, sous-parties) qui se construit **semaine
après semaine** à partir des documents du cours, qu'il fait avancer et valide lui-même dans Obsidian. À la fin de
l'année, ce plan est la structure de la matière ; pendant l'année, il montre où en est le cours et où ranger chaque
note.

Pourquoi maintenant : le système actuel n'a jamais abouti. Chaque leçon produisait des propositions à accepter une par
une dans Brave ; personne ne les valide : Contrôle stratégique a un plan vide et 9 propositions en attente, les deux
autres cours n'ont aucun plan. L'onglet « Thèmes du cours » se rabat donc sur les sections Moodle.

## 2. Ce que l'utilisateur a décidé (16.12.2026)

- **Point de départ : le syllabus.** Au début on n'a souvent que lui : le premier plan en vient, écrit d'un coup.
- **Gris puis noir.** Ce qui vient du syllabus est **gris** (prévu). Une partie devient **noire** quand les cours la
  confirment. Exemple : le syllabus donne 10 semaines ; les cours des 3 premières semaines suivent le syllabus → les
  3 premières semaines passent au noir.
- **Les cas à traiter quand un cours montre un plan :** plan identique → on confirme ; plan entier avec la séance du
  jour mise en évidence → on confirme et on note que ce cours traite cette partie ; fragment → on note que cette partie
  correspond à ce cours ; plan différent → on cherche si ça s'emboîte (sous-parties, ordre changé, partie repoussée).
- **Après chaque leçon, SmartExplorerMoodle compare** le plan de la leçon au plan du cours avec l'IA et **écrit une
  recommandation**, sans rien changer au plan.
- **On avance semaine par semaine, dans Obsidian** : dans l'onglet du plan, un bouton « Mettre à jour — semaine N »
  regroupe tout ce qui concerne la semaine (documents des cours de la semaine, informations Moodle, recommandations
  des leçons) et prépare la mise à jour. **L'utilisateur voit ce qui change et valide** ; une fois validé, c'est écrit
  dans le plan et le bouton passe à la semaine suivante.
- **Un journal dans le plan** : d'où vient chaque partie, quand elle est passée au noir, ce qui a changé et pourquoi.
- **Le plan vit dans le Vault** (note « Plan — <cours> ») et dans un onglet **« Plan de la matière »** de l'Arbre,
  où on peut le voir et le modifier ; **« Thèmes du cours »** est à côté et rattaché au plan.
- **Approche : la 1** (section 5), « une fusion des deux recommandations ».
- **Déroulé d'une semaine** (précisé ensuite) : vérifier dans le plan de Moodle qu'on a tout (sinon compléter, ou dire
  « pas grave ») ; s'assurer que chaque document de la semaine a été analysé (à l'envoi par SmartExplorerMoodle, sinon
  sur le moment) ; puis proposer le plan ou sa mise à jour.
- **Premier essai :** un cours déjà suivi (Contrôle stratégique), repris semaine par semaine.

## 3. Objectifs, non-objectifs, anti-objectifs

Objectifs
- Un plan par cours, construit depuis le syllabus puis précisé semaine après semaine, chaque semaine validée.
- Chaque changement tracé (journal) et réversible (version précédente gardée).
- Un onglet Obsidian pour lire le plan en arbre, voir la progression, avancer d'une semaine et corriger à la main.
- Chaque note de cours rattachée à sa partie ; les notes sans partie listées « À rattacher ».
- Pouvoir reprendre un cours terminé depuis la semaine 0 pour reconstruire son plan.

Non-objectifs (pour ce chantier)
- Le bilan hebdomadaire de tous les cours (chantier suivant).
- **Les notes « perdues »** (anciennes notes sans lien Moodle, sans cours ou dans le mauvais cours) : un outil à part,
  demandé par l'utilisateur, ira chercher dans le plan de Moodle où chacune devrait être et proposera de la replacer et
  de corriger ses tags et métadonnées (chantier suivant).
- Toucher à la vue Moodle de l'Arbre ou à la carte Moodle.

Anti-objectifs (échec même si « ça marche »)
- Un plan qui change sans validation, sans trace ou sans retour possible.
- Une correction faite à la main dans Obsidian écrasée par une mise à jour.
- Un plan calqué sur les sections Moodle : le plan suit le professeur (décision du 23.11.2026).
- Une partie qui passe au noir sans document qui la confirme (extrait vérifié).

## 4. Contraintes

- Règle feu vert : contrats d'abord (`contrats/note.json`, `contrats/relais.json`), tests ciblés, pas de commit sans
  accord, rien sur GitHub sans accord.
- Les consignes envoyées au modèle changent (recommandation par leçon, construction depuis le syllabus, mise à jour de
  la semaine) : **l'approbation de ce document vaut accord** ; leur texte exact est montré à l'utilisateur avant le
  premier appel réel.
- Pendant les essais : Vault de test et dossier d'arrivée de test seulement.
- Coût : un appel par leçon côté Moodle (modèle `modele_plan` de `config.json`), un appel par semaine côté Obsidian
  (modèle réglable dans SmartExplorerOBS, comme les autres options) ; le coût de l'appel est affiché avec le résultat.
- Le processus détaché de la recommandation (`reconcilier.py`) ne reçoit ni n'ouvre le chemin du Vault (règle
  existante).

## 5. Approches envisagées

1. **Recommandation par leçon dans SmartExplorerMoodle, mise à jour par semaine dans SmartExplorerOBS — choisie.**
   Le relais garde sa comparaison après chaque leçon, mais n'écrit plus qu'une recommandation. Le bouton de la semaine
   vit dans Obsidian : il lit les notes, la note Moodle, les recommandations et le plan, appelle l'IA avec la clé du
   plugin, montre le résultat, et n'écrit qu'à la validation. Les règles de vérification des changements (extrait
   réel du document) sont reprises dans le plugin.
2. Mise à jour automatique après chaque document, sans validation — écartée par l'utilisateur : il veut avancer et
   valider semaine par semaine.
3. Bouton dans Obsidian, calcul de la semaine dans SmartExplorerMoodle (Obsidian lancerait le programme Python) —
   écartée : pont fragile entre deux programmes, dépendant de l'endroit d'installation, pour une seule action.

**Découpage en deux versions (accord du 16.12.2026).** Pour ne pas écrire la même analyse deux fois (Python et
TypeScript) :
- **Version 1** : toutes les analyses de leçons se font dans SmartExplorerOBS, à l'étape 3 de la semaine (7.3). Rien
  ne change côté SmartExplorerMoodle, sauf le retrait de l'ancien écran de propositions.
- **Version 2** : l'analyse à l'envoi (7.1) côté SmartExplorerMoodle, comme gain de temps, avec **une seule consigne
  partagée** (un fichier lu par les deux programmes) et les mêmes règles de vérification.

## 6. Le plan

### 6.1 Ce qu'il contient

- **Parties** en arbre : chapitres (niveau 1), sous-parties (niveaux 2 et 3). Chaque partie : identifiant stable
  (`p1`, `p2`…), titre, place (parent, ordre), séances prévues, séances où elle a été vue, état, notes rattachées.
- **États d'une partie** :
  - `prevu` — **gris** : annoncé (syllabus ou plan d'un cours), pas encore traité ;
  - `vu` — **noir** : traité dans une semaine validée (séance et document notés) ;
  - `repousse` — gris, « ↪ repoussée à … » ;
  - `supprime` — barré, gardé pour l'historique ;
  - **« à vérifier »** — repère orange ajouté quand un cours contredit le plan ;
  - **« pas vue »** — calculé à l'affichage : partie grise dont toutes les séances prévues appartiennent à des
    étapes déjà validées. *Appel du concepteur.*
- Un plan montré en entier par un cours **confirme la structure sans rien noircir** ; une partie ne passe au noir que
  dans la semaine où elle est traitée.
- **Séances** : numéro, date, titre, document de la séance.
- **Étapes** : une par section Moodle du déroulé (7.3 bis) ; dernière étape validée.
- **Journal** : une entrée par changement — semaine, date, document source (lien), changement en clair, extrait,
  justification ; ou « modifié à la main ».

### 6.2 La note « Plan — <cours> » (source unique)

Chemin : `SmartExplorer/Plan/<cours>/Plan — <cours>.md` (inchangé). Lisible sans plugin, modifiable à la main.
*Appel du concepteur pour le format :*

```
---
type: plan-cours
cours: "MAS1_Contrôle-Stratégique"
debut: "15.09.2026"
semaine_validee: 3
mise_a_jour: "16.12.2026 18:02"
---
# Plan — MAS1_Contrôle-Stratégique

> 9 parties · 3 vues · 1 à vérifier · semaine 3 validée

## ● 1. Introduction au contrôle stratégique
%% plan: p1 · vu · prévu S1 · vu S1 %%
- Notes : [[CS_2026 Séance 1 Introduction]]

### ○ 1.1 Les leviers de contrôle
%% plan: p2 · prevu · prévu S2 %%

## ⚠ 2. Planification financière
%% plan: p3 · vu · prévu S3 · vu S10 · à vérifier %%

## Séances
| N° | Date | Titre | Document |
|---|---|---|---|

## Journal
### Semaine 3 — validée le 16.12.2026
- « Planification financière » vue en séance 3 — d'après [[…]] : « … extrait … ».
### Semaine 0 — validée le 16.12.2026
- Plan construit depuis [[Syllabus 2026]] : 9 parties prévues.
```

- Symboles lisibles sans plugin : ○ prévu, ● vu, ⚠ à vérifier, ↪ repoussé, ~~barré~~ supprimé.
- La ligne cachée `%% plan: … %%` porte l'identifiant et l'état (même convention que les marques `%% plan: ID %%`
  déjà posées dans les leçons). Elle n'apparaît pas en lecture.
- Lecture tolérante : une ligne cachée est rattachée au titre le plus proche au-dessus d'elle ; un titre sans ligne
  cachée devient une partie ajoutée à la main (nouvel identifiant), pas une erreur. Tests sur ces cas.
- Gardé tel quel à chaque écriture : les titres et l'ordre modifiés à la main, et tout bloc `> [!mes-notes]` sous une
  partie. Le reste du corps d'une partie (lignes « Notes : ») est réécrit.
- Seul SmartExplorerOBS écrit cette note (validation d'une semaine, corrections dans l'onglet). Avant chaque écriture,
  la version précédente est copiée dans `.obsidian/plugins/magna-tabula/plans/<cours>/plan-AAAAMMJJ-HHMMSS.md`
  (hors des notes) pour « Annuler la dernière semaine ».
- `plan.json` disparaît ; les 9 propositions en attente de Contrôle stratégique sont abandonnées.

## 7. Comment le plan avance

### 7.1 Recommandation après chaque leçon (SmartExplorerMoodle) — version 2

- Déclenchée après l'envoi dans le Vault d'une note **Cours** ou **Syllabus** (déclencheur existant de
  `reconcilier.py`, après le résumé).
- L'IA reçoit le plan actuel (copie de la note faite par le relais au lancement) et la leçon ; elle répond par des
  opérations (vocabulaire existant : `ajouter_partie`, `renommer_partie`, `deplacer_partie`, `marquer_fait`,
  `rattacher_ressource`, `ajouter_seance`, `divergence`), chacune avec un extrait réel de la leçon, vérifiées par
  `plan.valider`, plus une phrase de synthèse (« plan identique au syllabus, séance 3 mise en évidence »).
- Rien n'est appliqué. La recommandation est écrite dans `<arrivée>/cours/<cours>/recommandations/<id>.json`, puis
  publiée par le relais (à sa prochaine action) dans le Vault :
  `SmartExplorer/Plan/<cours>/.recommandations/<id>.json` (dossier caché d'Obsidian ; seuls de nouveaux fichiers y
  sont écrits). *Appel du concepteur.*

### 7.2 Semaine 0 : construction depuis le syllabus (SmartExplorerOBS)

- Bouton « Construire le plan depuis le syllabus » quand le cours n'a pas de plan.
- Entrée : les notes taguées Syllabus du cours (toutes, le plus récent l'emporte en cas de contradiction), les titres
  et dates des sections de « Moodle — <cours> ». Sortie : parties et séances prévues, chacune avec son extrait.
- Affiché comme une semaine (7.3) ; à la validation : tout le plan en gris, `semaine_validee: 0`.
- Pas de syllabus : bouton « Commencer sans syllabus » ; le plan se construit à partir des cours de la semaine 1.

### 7.3 Mettre à jour — semaine N (SmartExplorerOBS)

Précisé par l'utilisateur le 16.12.2026 : quatre étapes, dans cet ordre, affichées l'une après l'autre dans l'onglet.

1. **Tout est-il là ?** Le programme lit dans « Moodle — <cours> » les documents de la section de l'étape N et
   vérifie qu'ils sont dans le Vault. S'il en manque, il les liste (○ à envoyer, ◐ reçu pas placé) avec,
   pour chacun : **Ouvrir sur Moodle** (pour l'envoyer depuis Brave) ou **Pas grave** (ignoré pour le plan ; noté dans
   le journal, il ne sera plus demandé). On ne passe à l'étape 2 que quand chaque document manquant est soit arrivé,
   soit marqué « pas grave » ; « Continuer quand même » est possible, et ce qui manque est noté dans le journal.
2. **Chaque document de la semaine est-il analysé ?** Pour chaque note de la semaine (Cours et Syllabus), on cherche
   sa recommandation (7.1). La liste montre « analysé à l'envoi » ou « à analyser ».
3. **Analyses manquantes faites sur le moment.** Pour chaque note sans recommandation (envoyée avant ce chantier, ou
   analyse échouée), SmartExplorerOBS fait la même analyse que SmartExplorerMoodle (même consigne, mêmes opérations,
   même vérification d'extrait), un appel par note, et la range au même endroit que les autres. Le nombre d'appels et
   le coût estimé sont annoncés avant.
4. **Proposition.** Un appel à l'IA combine les analyses de la semaine, les sections Moodle de la semaine et le plan
   actuel, et propose : en semaine 0 (ou sans plan) **le plan**, ensuite **la mise à jour** de la semaine. Les
   opérations sont vérifiées par les règles reprises de `plan.valider` (extrait réel d'une des notes de la semaine).

- **Aperçu** : le plan avec les changements en évidence (parties qui passent au noir, ajouts, déplacements,
  « à vérifier »), chaque changement avec sa source et son extrait. Une case par changement permet d'en écarter un.
  Boutons **Valider la semaine N**, **Refaire**, **Abandonner**.
- **Valider** : écrit le plan, le journal (section « Semaine N — validée le … », avec ce qui manquait et ce qui a été
  marqué « pas grave »), rattache les notes, passe `semaine_validee` à N ; le bouton devient
  « Mettre à jour — semaine N+1 ».
- Notes d'un cours : même règle que l'Arbre (propriété « cours » ramenée au dossier du cours, sinon le dossier de la
  note) ; documents de l'étape : 7.3 bis.
- Une partie modifiée à la main n'est ni renommée ni déplacée par l'IA (« gardé tel que modifié à la main »).
- Semaine sans aucun document : proposée quand même (« aucun cours cette semaine »), validée en un clic.

### 7.3 bis Quels documents dans quelle étape : la structure Moodle

Décision de l'utilisateur (16.12.2026) : le plan avance **section Moodle par section Moodle**. La semaine N, c'est la
N-ième section de la note « Moodle — <cours> », dans l'ordre de Moodle ; on ne devine pas la semaine par des dates.

- **Documents d'une étape** : les éléments que Moodle liste dans cette section (cours, exercices, lectures…), reliés à
  leur note du Vault par la ressource Moodle (propriété `moodle:` de la note, liens `→ [[note]]` de la note Moodle).
  Le **tag** de chaque note (Cours, Exercice, Syllabus…) dit ce qu'on en fait : Cours et Syllabus peuvent changer le
  plan, les autres sont rattachés.
- **Nom du bouton** : le titre de la section (« Mettre à jour — Semaine 4 : Planification financière », « Mettre à
  jour — Topic 8 — Assainissement »).
- **Sections hors du déroulé** (« Généralités », « Informations », sections sans aucun document) : leurs documents
  (syllabus, modalités) servent à la semaine 0 ; la section n'est pas une étape. *Appel du concepteur.*
- **Notes de cours qui ne sont reliées à aucun élément Moodle** : elles ne sont pas prises dans les étapes ; l'onglet
  les liste dans « À rattacher ». Les replacer est le rôle d'un **autre outil** (chantier suivant, voir 3).

### 7.3 ter Texte citable pour le plan

Toutes les notes sont converties en Markdown, mais les tableaux et les images y sont transcrits dans des encadrés
`[!abstract]` (« Transcription du tableau », « Texte de l'image », « Texte de la figure »), que le résumé exclut des
citations. Un syllabus dont le calendrier est un tableau ne serait donc pas citable. Pour le plan :
- les **transcriptions** (texte recopié du document) sont citables ; l'entrée de journal précise « d'après la
  transcription du tableau » ;
- les **descriptions** écrites à la conversion (« Description », « Structure », « Graphiques et tableaux ») restent
  exclues : ce n'est pas le texte du document.

### 7.4 Reprendre un cours terminé (premier essai)

- Pour un cours déjà suivi, on part de la semaine 0 et on avance avec le même bouton, semaine par semaine, en
  regardant chaque aperçu. Rien de spécial à construire : c'est le fonctionnement normal sur des semaines passées.
- Les leçons envoyées avant ce chantier n'ont pas de recommandation : l'étape 3 les analyse sur le moment.
- Premier essai : **Contrôle stratégique**, Vault de test.

## 8. Dans Obsidian : onglet « Plan de la matière »

Bascule de l'Arbre à trois segments : **Moodle | Plan de la matière | Thèmes du cours**.

- **En haut** : barre d'avancement (parties vues / total), « semaine N validée », bouton
  **« Mettre à jour — semaine N+1 »** (ou « Construire le plan depuis le syllabus »), « Annuler la dernière semaine ».
- **Arbre du plan** : chapitres et sous-parties en **gris** (prévu), **noir** (vu), repère **orange** (à vérifier),
  barré (supprimé), « pas vue » en italique ; séance(s) et date ; notes rattachées (dépliables, cliquables).
- **Provenance** : clic sur une partie → ses entrées de journal (d'où elle vient, quand elle est passée au noir,
  extraits).
- **Corrections à la main** (écrites dans la note, journalisées « modifié à la main ») : renommer, glisser pour
  réordonner ou changer de parent, ajouter, marquer vue / prévue, supprimer, effacer « à vérifier ».
- **À rattacher** (en bas) : notes du cours sans partie ; glisser sur une partie les y rattache.

**Thèmes du cours** : les chapitres (niveau 1) du plan, avec leurs notes ; sans plan, comportement actuel.

Brave : l'onglet Plan perd l'écran des propositions ; il garde « Mettre à jour » (carte Moodle) et gagne « Ouvrir le
plan dans Obsidian ».

## 9. Ce qui change dans le code (pour le constructeur)

- `programme/reconcilier.py` : consigne de comparaison (les quatre cas), sortie = recommandation (opérations
  vérifiées + synthèse) dans `recommandations/<id>.json` ; lit une copie de la note du plan au lieu de `plan.json`.
- `programme/plan.py` : `valider` gardé ; file de propositions, `decider`, `rendre` et `plan.json` retirés ; lecture
  de la note du plan (copie).
- `programme/relais.py` : copie de la note du plan pour la recommandation ; publication des recommandations dans le
  Vault ; `plan_decider` retiré.
- `tabula/plugin` : `core/plan-matiere.ts` (lecture/écriture pure du format 6.2, application des opérations, règles de
  vérification reprises de `plan.valider`, regroupement d'une semaine, complétude de la semaine face à Moodle),
  agent « analyse d'une leçon » (même consigne que `reconcilier.py`) pour l'étape 3, vue « Plan de la matière » dans `vue-arbre.ts`,
  agent « semaine » dans la charte (consigne et schéma de réponse), thèmes tirés du plan.
- `extension/menu.js` : onglet Plan simplifié.
- Tests : format de la note (aller-retour, blocs « Mes notes » gardés), application et vérification des opérations,
  regroupement d'une semaine, avec un faux modèle ; côté relais, recommandation et publication.
- Contrats : `note.json` (format de la note du plan, recommandations), `relais.json` (actions) — mis à jour et
  montrés avant le code.

## 10. Laissé au constructeur

- Le découpage du parseur de la note et les messages d'erreur.
- Le texte précis des consignes (montré à l'utilisateur avant le premier appel réel).
- La présentation fine de l'onglet et de l'aperçu, dans le style déjà en place.

## 11. Appels du concepteur (à relire)

1. État « pas vue » calculé pour une partie grise dont les semaines sont validées sans qu'elle ait été traitée.
2. Format de la note (symboles ○ ● ⚠ ↪, ligne cachée `%% plan: … %%`, journal par semaine, blocs « Mes notes »
   gardés).
3. Exercices, annexes et quiz : pas de recommandation par leçon ni de changement de structure ; la semaine les
   rattache.
4. Une partie modifiée à la main n'est plus renommée ni déplacée par l'IA.
5. `plan.json` et les propositions en attente abandonnés.
6. Recommandations publiées dans un dossier caché du Vault (`.recommandations/`) ; versions de la note gardées dans le
   dossier du plugin.
7. Étape = section Moodle, dans l'ordre de Moodle ; « semaine N » = N-ième section du déroulé.
8. Une case par changement dans l'aperçu pour en écarter un sans tout refaire.
9. Sections « Généralités » et sections sans document : pas des étapes ; leurs documents servent à la semaine 0.
10. Un document marqué « Pas grave » n'est plus demandé pour ce plan ; c'est noté dans le journal.
11. Transcriptions de tableaux et d'images citables pour le plan ; descriptions exclues (7.3 ter).
12. Lecture tolérante de la note du plan (ligne cachée rattachée au titre au-dessus, titre sans identifiant = partie ajoutée à la main).

## Complément du 16.12.2026 — documents montrés et choisis à chaque étape (approuvé)

Constat sur Contrôle stratégique : la semaine 0 prenait toutes les notes étiquetées « syllabus » (ici trois fiches de consignes de novembre-décembre) et le vrai syllabus, dans la section « Mardi 15 septembre », n'était pas pris.

- **Semaine 0 — Syllabus** : le document Moodle dont le nom dit « syllabus » (ou plan / programme du cours), où qu'il soit dans Moodle, et les documents des sections d'information (Généralités…). Si le syllabus est dans la semaine 1, seul lui est pris, pas les autres documents de la semaine 1. Sans syllabus nommé : on montre ce qu'on peut (documents de la première section et notes étiquetées syllabus rattachées à aucun document Moodle), décochés, à choisir. Ce n'est pas grave de ne pas tout trouver d'un coup : les étapes passent ensuite par toutes les sections.
- **Premier panneau d'une étape = la liste des documents utilisés**, chacun avec son état (dans le coffre / reçu, pas placé / à envoyer, « Ouvrir sur Moodle ») et une case cochée d'office. Seuls les documents cochés sont analysés et donnés à l'IA. Quiz et forums non listés.
- **Décocher** propose « Plus tard » (choix par défaut : le document revient coché à l'étape suivante) ou « Ne plus proposer ». Remplace « Pas grave ». Un document coché mais absent du coffre revient lui aussi à l'étape suivante.
- **Déjà utilisé** : un document pris dans une étape validée revient décoché, avec « déjà utilisé ».
- **Mémoire** : propriétés de la note du plan `ignores` (ne plus proposer), `plus_tard`, `utilises` ; écrites seulement à la validation (Abandonner ne garde rien, « Annuler la dernière étape » les remet).
- **Sans note** : une étape sans aucun document du coffre se valide sans appel à l'IA ; la semaine 0 demande au moins un document du coffre.

## Complément 2 du 16.12.2026 — l'étape se fait dans l'onglet Moodle (maquette approuvée)

Remplace le panneau « documents utilisés » du complément précédent (trop de texte, pas relié à l'onglet Moodle).

- **Démarrer une étape** (bouton de l'onglet Plan) bascule sur l'onglet Moodle. Un bandeau en haut : « <étape> · N au plan · M plus tard · K écarté », Continuer, Abandonner.
- **Les lignes de l'étape** (documents de la section, syllabus et Généralités pour la semaine 0, documents repris « plus tard ») reçoivent une case à gauche qui change à chaque clic : ✓ vert (au plan) → ? orange (plus tard) → ✕ noir (écarté) → ✓. À droite, un repère : « S<n> », « plus tard » ou « écarté ». Les autres lignes ne changent pas.
- **Continuer** revient à l'onglet Plan, aux panneaux analyses et mise à jour ; la semaine 0 demande au moins un document coché dans le coffre (sinon un message, pas de bouton grisé).
- **Après validation**, dans l'onglet Moodle : document utilisé → point vert, texte grisé, repère « S<n> » ; écarté → point noir, texte grisé, repère « écarté » ; plus tard → pas de couleur, repère « plus tard ».
- **Déjà utilisé** : un document utilisé à une étape validée ne reçoit plus de case.
- **Mémoire** : `utilises` garde l'étape (`S<n>:<document>`), `ignores` = écartés, `plus_tard`.
- Les lignes « <section> : aucun document » disparaissent (l'onglet Moodle les montre déjà).

## Complément 3 du 16.12.2026 — correction : rien dans l'onglet Moodle (maquette approuvée)

Le complément 2 avait mis l'étape dans l'onglet Moodle : ce n'était pas la demande. L'onglet Moodle reste tel qu'avant.
- On reste dans l'onglet Plan. Le choix des documents se fait sur **la même structure que l'onglet Moodle**, reprise dans l'onglet Plan : sections fermées sauf celles qui portent un document proposé ; documents proposés **surlignés**, avec la case ✓ / ? / ✕ et le repère ; pas de bandeau ; Continuer / Abandonner en bas.
- Les repères après validation (point vert S<n>, point noir écarté, plus tard) s'affichent dans cette même structure de l'onglet Plan, aux étapes suivantes.
