# Changelog — plugin Obsidian « MagnaTabula » (anciennement « Relecture IA » jusqu'à la v0.2.1)

Format : [Keep a Changelog]. Versions en SemVer (MAJEUR.MINEUR.CORRECTIF). Chaque modification livrée a son entrée : quoi, pourquoi, fichiers touchés. Les décisions de conception restent dans `claude/programme/etat.md` du projet.

## [0.29.0] — 2026-12-16 · Plan de la matière (version 1)
Spec : `docs/superpowers/specs/2026-12-16-plan-de-la-matiere-design.md` ; plan : `docs/superpowers/plans/2026-12-16-plan-de-la-matiere.md`.
### Ajouté
- **Coffre — clés et modèles** : coffre des clés API chiffré par mot de passe (4 caractères au moins, ouvert une fois par session) avec sa propre page. En haut, une case par fournisseur (nom, début et fin de la clé, corbeille) puis « + Nouveau fournisseur », qui ne demande que la clé : Claude, OpenRouter, ChatGPT ou Mistral sont reconnus seuls. Les clés Claude et Mistral sont reprises à l'ouverture du coffre, une seule fois (une clé retirée ne revient pas) : Claude depuis le trousseau d'Obsidian de ce vault, sinon depuis celui d'un autre vault du PC (stockage local commun aux fenêtres, déchiffré par Obsidian, lecture seule) ; Mistral depuis le plugin d'enregistrement (`core/coffre.ts` : `reprendreCles`, `cleClaudeDesTrousseaux` ; réglage `clesReprises`).
- **Outils** (en bas de la page du coffre) : une case par outil, colonnes alignées — nom, fournisseur (seulement ceux du coffre, la liste suit le haut de la page), modèle ; listes de modèles chargées d'office chez chaque fournisseur ; fournisseurs compatibles OpenAI par leur API de chat avec réponse imposée par outil.
- **Banc d'essai des modèles** (commande, ou Réglages → Coffre) : les mêmes notes passent dans plusieurs modèles avec les mêmes consignes ; réponses côte à côte, cachées sous A, B, C jusqu'au choix ; puis nom, temps, changements, blocs reformulés, coût ; score par duel. Duels et prix dans la charte (`banc`) : Correcteur standard, Correcteur Extra, Guide des exercices (même message que le vrai guide grâce à `preparerGuide`, sorti de `guide()` ; nettoyage commun `nettoyerGuide` dans `core/guide.ts`). Morceaux choisis (`banc/morceaux.json` : vrais passages avec fautes, recopiés tels quels) ; lancement demandé par fichier (`banc/a-lancer.json`), exécuté une fois à l'ouverture du coffre puis renommé `lance-<date>.json`. Résultats dans `banc/resultats.json` du dossier du plugin (`core/banc.ts`, `banc.ts`, `vue-banc.ts`).
- **Plus de Haiku par défaut** (choix de l'utilisateur) : Correcteur, Découpeur, Vérificateur, Concepts et Atlas extracteur passent sur Sonnet 5.5 ; les réglages existants sont convertis une seule fois (`sansHaiku`, réglage `migrations`).
- **Onglet « Plan de la matière »** dans l'Arbre (bascule Moodle | Plan de la matière | Thèmes du cours) : le plan du cours en arbre, gris (prévu) puis noir (vu), ⚠ à vérifier, avancement, provenance de chaque partie, corrections à la main, « À rattacher », journal.
- **Mettre à jour — <section Moodle>** : une étape par section du déroulé (semaine 0 = le syllabus où qu'il soit dans Moodle et les Généralités) en quatre temps — choix des documents sur la structure Moodle reprise dans l'onglet Plan (documents proposés surlignés, case ✓ au plan / ? plus tard / ✕ écarté, repères S<n> ensuite), leçons analysées, analyse des manquantes (agent `plan_lecon`), proposition (agent `plan_etape`) avec une case par changement, puis Valider ; « Annuler la dernière étape ».
- `core/plan-matiere.ts` (format de la note), `core/plan-etapes.ts` (étapes depuis la note Moodle), `core/plan-operations.ts` (vérification des extraits, application, journal), `plan-matiere.ts` (service), `vue-plan-matiere.ts` (onglet) ; agents `plan_lecon`, `plan_etape`, schéma `plan_operations` (charte).
### Modifié
- **Thèmes du cours** : les chapitres du plan de la matière quand il existe.

## [0.28.0] — 2026-12-16 · Arbre du cours : un nom par cours, bascule à icônes
### Modifié
- **Liste des cours de l'Arbre** : chaque dossier de cours à la racine du coffre y figure, même si ses notes n'ont pas la propriété « cours » (MAS1_IA) ; les façons différentes d'écrire un même cours (« Contrôle stratégique », « Contrôle stratégique (MCCF…) ») sont ramenées à son dossier (`core/arbre.ts` : `dossiersDeCours`, `rattacherCours`, `coursDeNote`). Les notes ne sont pas modifiées.
- **Bascule Moodle / Thèmes du cours** : deux segments collés avec icône (globe, arborescence), le segment actif en couleur, aide au survol.

## [0.27.0] — 2026-12-16 · Logo « arbre et livre » au choix
### Ajouté
- **Logo de SmartExplorerOBS** (arbre rond qui pousse d'un livre) dans le ruban et sur le panneau Arbre du cours (`core/logo.ts`). Trois palettes (Obsidian, par défaut ; Obsidian nuit ; Papier + nuit) et deux formes (carré, rond), réglage Affichage ; prend effet au redémarrage. Mêmes palettes que SmartExplorerMoodle.

## [0.26.0] — 2026-12-11 · Étiquettes des encadrés, propriétés repliées, disque vert, titres « (Slide N) » (en test)
Pourquoi : avec le thème Primary les couleurs des encadrés se distinguent moins ; le rôle doit se lire dans le titre.
### Ajouté
- **Étiquette devant le titre des encadrés** : « Concept : » (info), « Formule : » (success, formule), « Point clé : » (danger). Affichage seulement, la note n'est pas modifiée ; pas d'étiquette si le titre la porte déjà (`core/etiquettes.ts`). Réglage Affichage.
- **Propriétés repliées à l'ouverture d'une note** (réglage Affichage), par l'éditeur de propriétés d'Obsidian (`metadataEditor.setCollapse`, non documenté : sans lui, rien ne se passe).
### Modifié
- **Arbre, vue Moodle** : disque vert ● pour une note dans le coffre (au lieu de ✓), ◐ orange pour « reçu ».
- **Titres de diapositive** : `extraireDiapos` lit « Titre (Slide N) » (nouvelle écriture du convertisseur) et l'ancien « Diapo N — Titre ».
### Vérifié
64 tests, vérificateur, tsc, build : verts. Rien vérifié à l'écran.

## [0.25.0] — 2026-12-11 · Bouton flottant ✍️ pour ajouter un bloc « Mes notes » (en test)
Pourquoi : écrire ses notes n'importe où dans une leçon sans taper la syntaxe de l'encadré.
### Ajouté
- **Bouton flottant ✍️ dans la marge gauche de l'éditeur** : il suit la souris ligne par ligne ; un clic insère `> [!mes-notes] ✍️ Mes notes` après la ligne survolée (après tout l'encadré si la ligne en fait partie), avec une ligne vide avant et après, et pose le curseur dans le bloc. Pas de bouton sur l'en-tête de propriétés, dans un bloc de code ou une formule en bloc. Rien n'est effacé.
### Vérifié
62 tests, vérificateur 42 fichiers, tsc, build : verts. Bouton non vérifié dans Obsidian.

## [0.24.0] — 2026-12-11 · Prompt libre = une question, plus une réécriture ; modifier la sélection depuis la Discussion (en test)
Pourquoi : la pastille « Prompt libre » doit répondre à une question, pas réécrire le texte ; et dans la Discussion, l'utilisateur veut pouvoir autoriser la modification du passage qu'il a sélectionné.
### Modifié
- **Prompt libre (pastille, palette)** : demande la question, puis l'envoie dans la Discussion avec toute la note et la sélection mise en évidence ; la réponse s'affiche dans le panneau. Plus aucune carte de réécriture.
### Ajouté
- **Case « ✏️ Modifier la sélection » dans la Discussion** : cochée, l'IA peut proposer un nouveau texte pour le passage sélectionné ; il s'affiche sous la réponse avec le bouton « Remplacer dans la note ». Rien n'est écrit sans ce clic ; si le passage a changé entre-temps ou apparaît plusieurs fois, rien n'est remplacé.
### Vérifié
61 tests, vérificateur 40 fichiers, tsc, build : verts. Aucun appel réel à l'IA ; panneau non vérifié dans Obsidian.

## [0.23.0] — 2026-12-11 · Discussion : note entière et passage mis en évidence, réponse à coller ; un modèle par appel (charte v22, en test)
Pourquoi : une question sur un cours doit voir tout le cours, pas ses 30 000 premiers caractères ; le mot ou la phrase sélectionnés doivent être signalés à l'IA ; une réponse collée dans une note doit se reconnaître.
### Modifié
- **Discussion** : la note ouverte part en entier avec la question (plafond 600 000 caractères, au-delà coupée et signalée), lue dans l'éditeur tel qu'il est. S'il y a une sélection dans l'éditeur, la note est renvoyée avec le passage entre ⟪ ⟫ et la question dit que le passage est mis en évidence ; la bulle de la question le rappelle (« 🔎 sur : … »).
- **Réglages → Modèles** : la liste couvre tous les appels à l'IA (elle suit la charte) — Discussion, Guide de résolution, Atlas compris — avec un modèle au choix pour chacun.
### Ajouté
- **Bouton « 📋 Copier » sous chaque réponse** : copie la réponse dans un encadré `> [!ia] 🤖 Réponse de l'IA · date` (violet, icône de robot), prêt à coller dans une note.
### Vérifié
60 tests, vérificateur 40 fichiers, tsc, build : verts. Aucun appel réel à l'IA ; panneau non vérifié dans Obsidian.

## [0.22.0] — 2026-12-11 · Corriger : tout un bloc « Mes notes » d'un clic, blocs deux fois plus grands (charte v21, en test)
Pourquoi : corriger l'orthographe de ses propres notes sans sélectionner le texte, et des blocs de correction moins petits.
### Ajouté
- **Bouton « Corriger l'orthographe » dans le titre de chaque bloc `[!mes-notes]`** (mode édition) et commande « Corriger l'orthographe de mon bloc « Mes notes » » (curseur dans le bloc) : tout le contenu du bloc part à l'option Corriger en une seule carte ; le titre du bloc n'est pas envoyé ; validation par carte comme d'habitude.
### Modifié
- **Corriger** : la taille maximale et la taille minimale des blocs sont multipliées par `blocs.facteur_correction` (2). Les autres options ne changent pas.
### Vérifié
57 tests, vérificateur 40 fichiers, tsc, build : verts. Bouton et cartes non vérifiés dans Obsidian.

## [0.21.0] — 2026-12-11 · Guide de résolution des exercices et document de règles du cours (charte v20, en test)
Pourquoi : pour un exercice, pas de résumé mais un guide — ce qui est demandé, les étapes pour le résoudre en arbre avec la formule à appliquer, et les points d'attention — écrit à partir des cours du coffre et de règles propres à chaque cours.
### Ajouté
- **Commande et clic droit « Guide de résolution »** sur une note d'exercice : un appel à l'agent `guide` (Sonnet), qui lit l'exercice, les notes de cours du même cours (celles du même chapitre d'abord, dans la limite d'un budget) et le document de règles. Aperçu, puis « Poser le guide » : bloc entre deux marques en bas de la note ; l'énoncé n'est pas touché.
- **Contenu du guide** : ce qui est demandé, domaine et chapitre ; données utiles ; pour chaque exercice un arbre d'étapes numérotées, avec sous chaque étape la formule (reprise du cours) et le renvoi `[[note de cours]] › diapositive` ; points d'attention ; « Non trouvé dans les cours » pour ce que les cours ne donnent pas. Aucun résultat chiffré.
- **Contrôles** : une source citée doit être une note de cours réellement envoyée (une relance, puis source retirée) ; le chapitre doit venir du plan ou des sections Moodle du cours.
- **En-tête de l'exercice** : `nature: exercice`, `demande`, `domaine`, `chapitre` (et `theme` s'il était vide, pour l'arbre du cours).
- **Document de règles du cours** : note « Règles — <cours> » à la racine du dossier du cours (commande « Règles du cours — créer / ouvrir »), lue à chaque guide : méthode imposée, conventions, vocabulaire, forme des réponses, erreurs classiques.
### Vérifié
56 tests (5 sur core/guide), vérificateur 40 fichiers, tsc, build : verts. Aucun appel réel à l'IA n'a été fait : la qualité des guides n'est pas vérifiée.

## [0.20.0] — 2026-12-11 · Gras surligné en jaune (en test)
Pourquoi : repérer d'un coup d'œil ce qui est important dans une leçon. La « deuxième passe » (bloc Notions importantes / manuscrites en bas de la note), essayée le même jour, est abandonnée à la demande de l'utilisateur et retirée.
### Ajouté
- **Tout texte en gras est surligné en jaune**, en lecture comme en édition, dans toutes les notes du coffre. C'est un style : rien n'est écrit dans les notes.
### Vérifié
51 tests, vérificateur 39 fichiers, tsc, build : verts. Affichage dans Obsidian non vérifié.

## [0.19.0] — 2026-12-11 · Arbre du cours : dossiers par thème, rangement à la main, noms modifiables (en test)
Pourquoi : demandes du 11.12 — pas de date devant les titres, pouvoir renommer une branche, déplacer une note mal rangée, classer les notes sans tag, et avoir des dossiers par thème liés au plan du cours.
### Ajouté
- **Vue Moodle** : la structure de Moodle telle quelle (titres avec leur date, une branche par section, icône 🌐) et, dans chaque section, tout ce que Moodle y liste dans son ordre : les notes du coffre et, en gris, les documents pas encore envoyés (○), reçus mais pas placés (●), les quiz et forums. Le titre affiche « notes dans le coffre / total ».
- **Icônes par type** sur chaque note et sur les branches (cours 📖, exercice 🧮, annexe 📄, quiz 🎯, syllabus 🧭, squelette 🚧, sans tag ❔, thème 📂).
- **Thèmes sans date dans la vue Cours** : « Mardi 15 septembre 2026 : Introduction » devient le thème « Introduction » ; deux sections de même thème sont réunies.
- **Vue Cours en dossiers par thème** : les parties de « Plan — <cours> » si elle existe, sinon les sections de Moodle sans date ; bouton « + Thème » pour en ajouter. Puis Cours non classés, Exercices, Annexes, Quiz, Syllabus, Squelettes, Sans tag.
- **Glisser-déposer** : déposer une note sur une branche la range (propriétés `section`, `theme`, `nature` de la note) ; la déposer sur une autre note la place juste avant (propriété `ordre`). Le corps des notes n'est jamais touché, aucune note ne change de dossier.
- **Clic droit sur un titre de branche** : renommer (nom d'affichage, gardé dans `arbre.json` du plugin), rétablir le nom d'origine, retirer un thème vide ajouté à la main.
- **Places à remplir (vue Moodle)** : une ligne grise est un document que Moodle liste et que le coffre n'a pas. Glisser une note dessus lui fait prendre cette place (propriété `moodle` = numéro du document) : ✓ vert, compteur « n/total » +1. Un clic sur une ligne grise ouvre le document sur Moodle. Les numéros viennent de l'index caché que SmartExplorerMoodle écrit dans la note « Moodle — <cours> » (quiz et documents reçus compris).
- **Bouton « Proposer les correspondances »** : compare les noms des notes de « Hors Moodle » aux lignes grises et propose les paires probables ; rien n'est écrit avant validation, ligne par ligne.
### Vérifié
51 tests (14 sur core/arbre), vérificateur 39 fichiers, tsc, build : verts. Affichage et glisser-déposer dans Obsidian non vérifiés.

## [0.18.0] — 2026-12-11 · Le plugin s'appelle SmartExplorerOBS (en test)
Pourquoi : décision du 11.12.2026 — il n'y a plus que deux programmes reliés : **SmartExplorerOBS** (plugin Obsidian, ex-MagnaTabula / Tabula) et **SmartExplorerMoodle** (extension Brave et son programme).
### Modifié
- Nom affiché partout dans Obsidian (liste des plugins, ruban, menus, commandes, messages) : SmartExplorerOBS.
- Inchangés pour ne rien perdre : l'identifiant technique `magna-tabula` (dossier du plugin, réglages, discussions, clé API) et la marque `genere_par: magna-tabula` des fichiers plan existants.

## [0.17.0] — 2026-12-11 · Panneau « Arbre du cours » (en test)
Pourquoi : voir les notes d'un cours en arbre dans Obsidian et basculer entre la structure de Moodle et une structure « du cours ».
### Ajouté
- **Panneau latéral « Arbre du cours »** (icône dans le ruban, commande « Arbre du cours — ouvrir le panneau ») : choix du cours, bascule **Moodle / Cours**, un clic ouvre la note. Lecture seule : aucune note n'est déplacée ni modifiée.
- **Vue Moodle** : les sections de la note « Moodle — <cours> » générée par SmartExplorer, dans leur ordre ; les notes du cours absentes de Moodle sont dans « Hors Moodle ».
- **Vue Cours** : les notes « cours » selon la note « Plan — <cours> » si elle existe, sinon par séance ; puis en bas Exercices, Annexes, Quiz, Syllabus, Squelettes, Sans tag (propriété `nature`).
- Style de l'encadré `[!mes-notes]` dans `styles.css`.
### Corrigé
- `styles.css` du dépôt remis au niveau de celui installé dans le Vault (styles du panneau Discussion et de la carte Plan, absents de la copie du 19.10). Le `main.js` installé est identique au build du dépôt.
### Vérifié
42 tests (5 nouveaux sur core/arbre), vérificateur 39 fichiers, tsc, build : verts. Banc navigateur non lancé ; affichage dans Obsidian non vérifié.

## [0.16.1] — 2026-10-19 · Discussion : deux défauts du premier test réel de l'Accès complet (charte v19)
Pourquoi : test réel de l'utilisateur (comparaison de deux notes IFRS 9) — plafond de consultations atteint, puis erreur API 400 « Invalid signature in thinking block ».
### Corrigé
- **Plafond de consultations en Accès complet** : 40 au lieu de 12 (`discussion.max_outils_complet`) — comparer deux notes longues paginées consomme vite ; le mode normal reste à 12. `converser()` prend désormais le plafond en paramètre.
- **Blocs de réflexion (thinking) de Sonnet 5.5** : le modèle en génère, le panneau les sauvegardait dans l'historique de la discussion, et l'API les refuse quand on les lui renvoie dès que l'historique a bougé (signatures liées à la conversation exacte). `nettoyerPensees()` : les blocs thinking/redacted_thinking sont retirés de l'historique à l'entrée de chaque appel ET avant toute sauvegarde — ils ne vivent que pendant la boucle d'outils d'un même tour. Les discussions déjà enregistrées avec ces blocs sont assainies au prochain message. Testé (37 tests).

## [0.16.0] — 2026-10-19 · Discussion « Accès complet », retrait des cartes au clic droit, Tentative Extra (charte v18)
Pourquoi : suite des demandes de l'utilisateur du 19.10 (itération commencée dans un autre fil, interrompue avant livraison, reprise ici depuis les sources à jour).
### Ajouté — panneau Discussion, mode « gros travaux »
- **Interrupteur « Accès complet »** (par discussion) : le plafond de lecture passe de 30 k à 100 k caractères PAR APPEL, et la consigne invite l'agent à explorer tout le vault. La fenêtre de contexte de l'API reste la borne dure — c'est la pagination qui couvre le reste, pas de la magie.
- **Pagination de `lire_note`** : paramètre `depuis` — une note tronquée dit explicitement « rappelle avec depuis=N », l'agent lit la suite en autant d'appels qu'il faut. Marche aussi en mode normal.
- **Outil `lister_vault`** : l'arborescence complète (tous les chemins de notes, quasi gratuit en tokens) — le bon premier geste avant d'explorer note par note, comme un agent sur une base de code.
- **Compteur de tokens** : sous chaque réponse, les tokens du tour (entrée/sortie) et le cumul de la discussion — le coût est visible, surtout en Accès complet. Cumul persisté avec la discussion, tracé au journal.
### Ajouté — cartes
- **Clic droit dans l'éditeur → « MagnaTabula : retirer les N cartes en attente »** (visible seulement quand il y en a) : changement d'avis après un lancement = tout se ferme d'un geste, rien n'est écrit. La commande palette « Fermer toutes les cartes de la note » reste.
- **« Tentative Extra »** sur les cartes du Correcteur (étapes suggestion, aucune, échec) : relance le même bloc avec l'agent `correcteur_extra` — modèle renforcé (Sonnet, réglable dans les options comme les autres) et ~1500 caractères de contexte de la note de chaque côté du bloc (lecture seule, jamais renvoyé). Mêmes contrôles (repères, liens, structure), la suggestion remplace celle de la carte avec l'alerte « Tentative Extra ». La tentative normale (Haiku) reste le défaut.
### Vérifié
36 tests (compteur de tokens couvert), banc 30/30, vérificateur 37 fichiers, tsc, build : verts.

## [0.15.0] — 2026-10-19 · Discussion : confort complet · Plans : menu clair et carte « avant → après » (charte v17)
Pourquoi : demandes de l'utilisateur du 18-19.10 — qualité de vie du panneau Discussion (longueur, modèle, indicateur, bulles, discussions par note) et lisibilité de l'option Plans (entrées du menu regroupées et explicites, carte qui ne montre que les titres qui changent).
### Ajouté — panneau Discussion
- **Discussions par note** : le menu en haut du panneau liste toutes les discussions de la note active (date + première question) ; on en sélectionne une pour la reprendre, « Nouvelle » en démarre une autre. Persistées dans `discussions.json` du plugin (jamais dans les notes), plafond par note dans la charte (20).
- **Bulles type messagerie** : questions à droite en bulles accent, réponses à gauche — et le texte des réponses est **sélectionnable** (copie possible), liens `[[ ]]` toujours cliquables.
- **Indicateur d'activité** : « ⟳ réflexion… » clignote dès l'envoi, remplacé par l'étape en cours (« cherche… », « lit… ») ; bouton Envoyer désactivé pendant le travail.
- **Longueur des réponses** : sélecteur Courte / Normale / Détaillée dans le panneau (consignes dans la charte), mémorisé par discussion.
- **Choix du modèle dans le panneau** : liste chargée depuis l'API (bouton ↻), « Modèle des réglages » par défaut, mémorisé par discussion.
### Modifié — option Plans
- **Menu clic droit** : les deux entrées sont collées et dans l'ordre d'usage — « Plan du cours — créer / mettre à jour le fichier _Tabula (à faire d'abord) » puis « Plan de la note — faire correspondre ses titres au plan du cours ». On comprend que la seconde dépend de la première.
- **Carte Plan** : ne montre plus tout le bloc réécrit, mais uniquement les changements — ancien titre barré, « → nouveau titre » dans un champ **éditable** (la modification réécrit le texte proposé), marques `%% plan: %%` en grisé. Le texte complet reste accessible dans un dépliant « Texte complet ». `src/core/diff.ts` (LCS pur, testé : rejouer le diff reconstruit le texte).
### Vérifié
36 tests, banc 30/30, vérificateur 37 fichiers, tsc, build : verts.

## [0.14.0] — 2026-10-18 · Option Discussion : questions sur les notes dans le panneau latéral droit (charte v16)
Pourquoi : demande de l'utilisateur — pouvoir poser des questions sur le contenu de ses notes dans la fenêtre de droite (comme les rétroliens), avec la note active comme source par défaut et, sur demande (« où se trouve X ? », « vérifie dans mes notes… »), une vraie navigation dans tout le vault qui renvoie l'emplacement.
### Ajouté
- **Panneau « MagnaTabula — Discussion »** (icône bulles dans le ruban, ou commande « Discussion — ouvrir le panneau ») dans la barre latérale droite : question → réponse rendue en Markdown, liens `[[ ]]` cliquables, bouton « Nouvelle » pour repartir à zéro. La note active est fournie à l'agent automatiquement (et réembarquée quand elle change).
- **Navigation du vault en LECTURE SEULE** par outils exécutés par le plugin : `chercher` (titres, aliases et contenus, accents/casse ignorés, extraits autour des occurrences), `lire_note` (par titre ou chemin, tronquée au-delà du plafond), `lister_notes` (dossier ou racine). L'agent les enchaîne librement ; chaque consultation s'affiche en direct (« ⟳ cherche “goodwill”… ») et le total apparaît sous la réponse. Plafond d'allers-retours (charte `discussion.max_outils`) ; jamais aucune écriture.
- Agent `discussion` (Sonnet, texte libre + outils, tool_choice auto) : emplacement = la réponse quand on demande « où », sources `[[ ]]` citées pour chaque affirmation, « je ne l'ai pas trouvé » plutôt qu'une invention. Modèle réglable dans les options comme les autres agents.
- `src/core/recherche.ts` (pur, testé) : normalisation accents/casse, extraits autour des occurrences tirés du texte d'origine. `converser()` dans `src/ia/api.ts` (boucle d'outils, erreurs d'outil renvoyées à l'agent, trace au journal) — 3 tests ajoutés (35 au total).
- Journal : un run `discussion` par question (outils utilisés, tokens, durées).
### Modifié
- Réglages : les dropdowns de modèle couvrent maintenant aussi Synthèse, Atlas (cartographe, extracteur) et Discussion — ils manquaient pour les trois premiers.
### Vérifié
35 tests, banc 30/30, vérificateur 36 fichiers, tsc, build : verts. Test réel piloté à faire.

## [0.13.2] — 2026-10-18 · Atlas au premier niveau du menu de l'explorateur
Pourquoi : demande de l'utilisateur — « Atlas » doit apparaître au même niveau que l'entrée « MagnaTabula » dans le clic droit, pas à l'intérieur de son sous-menu.
### Modifié
- `src/main.ts` (`menuExplorateur`) : l'entrée « Atlas — construire / densifier le second cerveau » (icône cerveau) est ajoutée directement au menu contextuel quand un dossier de cours est visé ; le sous-menu MagnaTabula garde Plan, Synthèse et les options par note.
### Vérifié
32 tests, banc 30/30, vérificateur, tsc, build : verts.

## [0.13.1] — 2026-10-18 · Atlas lit et crée les fiches concept dans VAULT CONCEPTS (charte v15)
Pourquoi : décision de l'utilisateur du 18.10 — VAULT CONCEPTS, les cours et Atlas Synaptique restent tous à la racine du vault ; pas de migration des fiches. Atlas va donc chercher et créer les fiches concept (et les fiches formules, déjà le cas via `formules.dossier`) dans **VAULT CONCEPTS/**, et seuls les Thèmes, le HUB et l'état incrémental restent dans `Atlas Synaptique/`.
### Modifié
- `skill/charte.yaml` v15 : `atlas.concepts: "VAULT CONCEPTS"` (racine/themes/hub/etat inchangés). Tout le code passait déjà par ce réglage (inventaire des fiches existantes, création, fiches formules) — aucune logique changée.
- Texte de la fenêtre de validation Atlas : « fiches concept dans VAULT CONCEPTS/, thèmes et HUB dans Atlas Synaptique/ ».
### Vérifié
32 tests, banc 30/30, vérificateur 34 fichiers, tsc, build : verts.

## [0.13.0] — 2026-10-18 · Option Atlas : le second cerveau Synapse intégré au plugin (charte v14)
Pourquoi : décision de l'utilisateur du 18.10 — le programme Synapse (Programme 3, spécifié en skill dans l'autre fil) devient l'option **Atlas** de MagnaTabula. Deux arbitrages actés : **foyer unique `Atlas Synaptique/`** (HUB, Thèmes/, Concepts/ — VAULT CONCEPTS a vocation à y migrer) et **formules par intégration** : la bande en haut d'une fiche concept est `![[X (formule)]]`, jamais une copie (une seule source de vérité, les deux modèles réconciliés).
### Ajouté
- **Clic droit sur le dossier d'un cours → « Atlas — construire / densifier le second cerveau »**. Pipeline conforme à la spec Synapse : inventaire gratuit (notes du cours, plan `_Tabula` réutilisé tel quel comme source des thèmes, `[[ ]]` relevés, état de l'Atlas) → **aperçu du coût** (notes, appels) à confirmer → **cartographe** (Sonnet, 1 appel : thèmes dérivés des plans et titres uniquement, un thème sans source réelle est rejeté par le code) → **carte des thèmes validée par l'utilisateur** → **extracteurs** (Haiku, 1 par note, 4 en parallèle, 1 relance) → contrôle copiste (chaque passage doit exister dans la note, espaces normalisés ; concept hors liste rejeté) → **validation bloc par bloc** (cases à cocher, rejets consultables) → écriture.
- **Fiches concept** au gabarit Synapse : YAML (type, cours, theme, aliases), bande formules avant le titre (intégration `![[X (formule)]]` ; la fiche formule est créée au besoin avec `source::`), zone de l'utilisateur (3 lignes), `## ⚡ Atlas` en callouts repliés (abstract/example/warning/question) avec `source:: [[note]] · date::` sur chaque bloc. **Contrôle « zone de l'utilisateur intacte »** : un ajout qui toucherait sa zone est refusé et compté. Anti-doublon rubrique+source. **Stubs** pour les concepts mentionnés sans contenu. Notes de thème (même gabarit) et HUB créés/complétés.
- **Incrémental** : `Atlas Synaptique/atlas-etat.json` retient les mtimes — une relance ne retraite que les notes nouvelles ou modifiées.
- Agents `cartographe` et `extracteur` repris de la charte Synapse ; `core/atlas.ts` pur et testé (contrôles, zones, ajout sûr, anti-doublon, latex).
### Vérifié
32 tests, banc 30/30, vérificateur, tsc, build : verts. Tests réels pilotés à faire (revue).

## [0.12.0] — 2026-10-18 · Synthèse : une note « Synthèse - <cours> » créée depuis l'arborescence (charte v13)
Pourquoi : demande de l'utilisateur — le résumé dans la note (Ctrl+A) n'est pas ce qu'il veut pour un cours entier ; il veut, par clic droit sur la note, une NOUVELLE note de synthèse à côté du cours.
### Ajouté
- **Clic droit sur une note → « Synthèse — créer la note de synthèse »** : l'agent `synthese` (Sonnet, note entière en un appel) rédige une synthèse de cours universitaire — structure du cours conservée en `##`, « L'essentiel » en tête (3-5 puces), définitions complètes et précises, chiffres/seuils/conditions/exceptions gardés, **toutes les formules `$$` recopiées à l'identique** (contrôle code + relance, formules manquantes citées), liens `[[concept]]` et `![[fiches]]` conservés (zones visibles pour cette action), exemples en une ligne, diapos de service supprimées, « À retenir » en fin, cible ~30 % du cours (contrôle de compression).
- **Validation avant écriture** : fenêtre avec la synthèse complète et son compte de mots ; Créer / Remplacer (si une synthèse existe, elle est remplacée, jamais dupliquée) / Annuler. La note de cours n'est jamais touchée ; le fichier créé est `Synthèse - <note>.md`, à côté, frontmatter `type: synthese` + lien vers la source.
- `core/synthese.ts` (pur, testé) : contrôle formules + compression, assemblage (repères résiduels nettoyés). Journal : run `synthese` complet.
### Vérifié
31 tests, banc 30/30, vérificateur, tsc, build : verts.

## [0.11.1] — 2026-10-16 · Fichier plan : cliquable, nommé _Tabula, classé en tête de dossier
Pourquoi : retours de l'utilisateur — depuis le plan il faut pouvoir SAUTER au cours d'un clic ; « Plan — X » est quelconque et se perd au milieu du dossier.
### Modifié
- **Entrée mappée = lien** : le titre de l'entrée est cliquable et ouvre le cours **à l'endroit exact de la marque** (ancre sur le titre au-dessus de `%% plan: ID %%`, `<small>` retiré de l'ancre) ; « couvert par » liste toutes les notes porteuses, cliquables aussi.
- **Nom du fichier : `_Tabula — <cours>.md`**, titre interne « Tabula — plan de <cours> » : le préfixe `_` classe le fichier tout en haut du dossier dans Obsidian, et « Tabula » le distingue des notes de cours. Les fichiers existants restent reconnus (détection par frontmatter, pas par nom) ; ceux du dossier de test sont régénérés sous le nouveau nom.
### Vérifié
30 tests (ancre de couverture, titre cliquable, aller-retour exact), banc 30/30, vérificateur, tsc, build : verts.

## [0.11.0] — 2026-10-16 · Résumés utiles sur petits blocs (charte v12)
Pourquoi : constat de l'utilisateur — les éléments clés réclamaient presque tous les mots du bloc, et sur un petit bloc le « résumé » sortait plus long que l'original. Causes croisées : prompt extractif (fragments verbatim), aucun plafond lié à la taille du bloc, aucun contrôle « plus court que la source », et le découpage par paragraphe donne des blocs trop petits pour un résumé.
### Modifié
- **Résumer se regroupe par taille** (`Option.decoupage: 'taille'`) : un paragraphe seul ne se résume pas, l'option retrouve des blocs d'une demi-page même en mode paragraphe. (`blocUnique` généralisé en `decoupage: 'unique' | 'taille'` ; Plans = 'unique'.)
- **Bloc < 50 mots → « bloc trop court »** au lieu d'un résumé plus long que le texte (seuil dans la charte).
- **Éléments clés : des notions, pas des extraits** — reformulées en 1 à 5 mots, orthographe corrigée, jamais une subordonnée ; **plafond = mots du bloc / 25 (min 3)**, annoncé à l'agent et coupé côté code (la liste validée par l'utilisateur n'est jamais coupée).
- **Résumé jamais plus long que la source** : règle dans le prompt (avec le nombre de mots source), contrôle avec relance, et alerte en évidence si l'écart persiste.
### Vérifié
30 tests, banc 30/30, vérificateur, tsc, build : verts. Sources consultées sur les bonnes pratiques de résumé : budget de mots explicite, abstraction plutôt qu'extraction, contrainte de compression énoncée.

## [0.10.0] — 2026-10-16 · Retours de l'utilisateur : blocs par paragraphe, plan en table des matières, lien manuel réparé (charte v11)
Pourquoi : retours après les premiers essais à la main.
### Corrigé
- **« Ajouter un concept » refusait toute sélection** (« passage introuvable ») : la recherche se faisait dans le texte protégé alors que la carte affiche le texte restauré. La sélection est maintenant cherchée dans le texte affiché, puis ramenée aux positions protégées via les zones. Un passage qui traverse un lien/image/formule est refusé avec un message qui le dit.
### Modifié
- **Découpage « par paragraphe » (nouveau défaut, réglable)** : une carte par paragraphe, sous le paragraphe, pour comparer à l'œil — au lieu d'un seul gros bloc en bas de note quand tout tenait sous la taille max (le cas du Ctrl+A). Vaut pour toutes les options (orthographe, concepts, formules, résumé…) ; Plans garde sa note entière. Paragraphes très courts fusionnés avec le suivant (seuil réglable, 25 mots). L'ancien comportement reste disponible (mode « taille »), et l'agent découpeur IA ne sert plus que dans ce mode.
- **Fichier plan : table des matières, plus de tableau** (décision de l'utilisateur) : entrées en liste numérotée en gras (`- **1.** Introduction générale \`C-1\` — à mapper`), détails en sous-points (couvert par, alias), entrées sans numéro dans une sous-section « à confirmer ». Lecture/écriture aller-retour testées ; les fichiers plan au format tableau de la 0.6–0.9 ne sont plus lisibles — ils sont régénérés.
### Vérifié
30 tests (dont mode paragraphe et sélection dans le texte restauré), banc 30/30, vérificateur, tsc, build : verts.

## [0.9.1] — 2026-10-16 · Trois corrections des tests réels pilotés
Pourquoi : première campagne de tests sur des copies de vraies notes (dossier `_MagnaTabula_test/Copie_CS`), télécommande. Trois défauts constatés.
### Corrigé
- **Plans découpait la note comme pour l'IA** : 29 blocs sur la Séance 10, 29 cartes « aucune », et les groupes à cheval sur deux blocs perdus. L'option est déterministe et doit voir la note entière : nouveau drapeau `Option.blocUnique`, posé sur Plans — un seul bloc, une seule carte.
- **La télécommande renvoyait les cartes des commandes précédentes** (rep-023 contenait celles de rep-021) : course entre son instantané « avant » et la restauration des cartes à l'ouverture de la note. `moteur.lancer` rend maintenant les identifiants des cartes créées et la réponse ne contient qu'elles.
- **Concepts reliait des notes de plan** (« S2 - Séances 3 et 4… » accrochée sur « objectifs ») : les fichiers `type: plan` sont exclus de l'index des concepts.
### Constaté, à trancher en revue (pas corrigé ici)
L'agent concepts accroche des concepts à du texte OCR méconnaissable (« Attention » ← « les atttens des actioannires ») : la validation humaine filtre, mais le prompt mérite d'être durci.
### Vérifié
29 tests, banc 30/30, vérificateur, tsc, build : verts.

## [0.9.0] — 2026-10-16 · Choix des modèles sans rien écrire
Pourquoi : demande de l'utilisateur — il ne veut pas taper un identifiant de modèle (il ne sait pas d'où ils viennent) ; le plugin doit récupérer la liste lui-même.
### Modifié
- Section « Modèles » des réglages : les champs texte deviennent des **listes déroulantes**. Bouton « Récupérer la liste » → `GET /v1/models` chez Anthropic avec la clé du coffre ; chaque agent se choisit dans la liste (noms lisibles, ex. « Claude Haiku 4.5 »). Les défauts de la charte restent proposés ; un réglage enregistré qui n'est plus dans la liste reste visible, marqué « (réglage actuel) ».
- `ia/api.ts` : `listerModeles()` ; corps de requête optionnel (GET) ; l'agent Formules apparaît dans la section Modèles.
### Vérifié
29 tests, banc 30/30, vérificateur 32 fichiers, tsc, build : verts.

## [0.8.0] — 2026-10-16 · Passage automatique (charte v10)
Pourquoi : demande de l'utilisateur du 16.10 — pendant la prise de notes, les passages terminés doivent partir tout seuls dans les passes choisies, sans aucune balise visible dans le texte.
### Ajouté
- **Passage automatique** (interrupteur dans les options, coupé par défaut) : surveille la frappe dans la **note active seulement**. Après un silence au clavier (réglable, 45 s par défaut), la partie **terminée** de la saisie part toute seule — coupe en fin de phrase ou de paragraphe, jamais une phrase en cours, jamais sous une carte existante, jamais en dessous d'une taille minimale (réglable).
- **Hiérarchie des passes, visible dans les options** : 1. Orthographe → 2. Formules → 3. Concepts, chacune débrayable. Une passe ne part que lorsque la précédente est **acceptée** (ou « aucune correction »), après un délai réglable entre passes. Annuler une carte arrête la chaîne de ce passage. Lancer formules et concepts strictement ensemble était possible mais créait deux cartes en conflit sur le même texte (accepter l'une périme l'autre) : l'enchaînement donne le même résultat sans le conflit.
- **Balises invisibles** : rien n'est écrit dans la note. L'état des passes voyage avec les cartes (`carte.auto.faites`, persisté avec elles dans data.json) ; les positions sont suivies par remappage CodeMirror et retrouvées par le texte si la note a bougé. **Rien n'est jamais accepté automatiquement** : chaque carte attend le clic.
- `moteur.lancer` accepte une plage explicite (sans toucher au curseur ni à la sélection de l'utilisateur) ; nouveau module `noyau/segments` (hiérarchie + coupe propre, pur et testé) ; `src/auto.ts` (application) ; fil de journal dédié `auto` (saisie envoyée, passe planifiée/lancée, chaîne arrêtée/finie, passage perdu).
### Vérifié
29 tests (hiérarchie, coupe propre), banc 30/30, vérificateur 32 fichiers, tsc, build : verts.

## [0.7.1] — 2026-10-16 · Le plan du prof en tableau est enfin lu
Pourquoi : test sur le vrai vault — le plan de Contrôle Stratégique numérote ses séances dans un tableau (`**1** · Introduction générale`) et en gras ; l'extracteur n'en tirait rien.
### Modifié
- `core/plan.ts` `entreesDepuisListe` : lit aussi les cellules `**N** · Titre`, retire gras/italique et wikiliens des titres, trie par numéro. Sur le vrai plan du prof : 28 séances extraites.
### Vérifié
28 tests, banc 30/30, build : verts.

## [0.7.0] — 2026-10-16 · Option Formules : fiches de formules, bloc vert, transclusion (charte v9)
Pourquoi : demande de l'utilisateur du 16.10. Les formules des cours doivent devenir des fiches « Nom (formule) » affichées en bloc vert dans les cours, cliquables, avec une seule source de vérité.
### Ajouté
- **Option Formules** (pastille, commande, clic droit, télécommande, lots) : l'agent `formules` (Sonnet 5.5) repère les formules du bloc — déjà en `$$…$$` **ou écrites en texte brut** (« ROI = bénéfice net / capitaux investis ») — et propose nom + LaTeX. Contrôle code : passage exact, hors titres et zones protégées, sans chevauchement, nom compatible Obsidian, doublons écartés — chaque rejet a son motif, affiché.
- **Validation par cases à cocher** : chaque formule proposée a sa case (décocher = rien), son **nom éditable** (c'est lui qui nomme la fiche) et sa formule affichée. Puis « Valider les formules » → aperçu du texte transformé + liste des fiches qui seront créées ou réutilisées. Rien n'est créé en masse : deux validations avant toute écriture.
- **À l'acceptation** : la formule est remplacée dans le cours par `![[Nom (formule)]]` (transclusion : le bloc vert complet s'affiche dans le cours, le clic ouvre la fiche), et la fiche est créée dans **VAULT CONCEPTS** si elle n'existe pas — sinon réutilisée telle quelle. La formule ne vit qu'à un seul endroit : corrigée dans la fiche, juste partout.
- Fiche : frontmatter `type: formule` + callout `[!formule]` (titre = lien vers la fiche, puis la formule en `$$`). Le callout est coloré **vert** par styles.css, pour tout le vault.
- Charte v9 : agent `formules` (consigne, schéma, modèle), section `formules` (dossier, suffixe, callout), zones `math_bloc`/`math_ligne` visibles pour cette seule action (`sauf_actions`), comme les wikiliens pour Corriger.
- Architecture : `Option.apresAccepter` (effets validés par la carte hors de la note — seule écriture de ce genre), `ContexteOption.noteExiste/creerNote` fournis par l'hôte, `Element.detail` (sous-texte) et nom éditable dans l'étape de validation.
### Vérifié
28 tests (dont contrôle des propositions, remplacement, fiche, noms refusés), banc 30/30, vérificateur 30 fichiers, tsc, build : verts.

## [0.6.0] — 2026-10-16 · Option Plans, première version (les deux déclencheurs du cadrage)
Pourquoi : option prévue au cadrage des 14-15.10 (`claude/programme/plans-cadrage.md`), demandée par l'utilisateur. « Nouveaux concepts » est abandonné (décision du 16.10).
### Ajouté
- **`core/plan.ts`** (pur, sans IA ni Obsidian) : format du fichier plan — template standard, contenu par cours — avec entrées à **ID stable** (ex. CS-10) séparé du numéro affiché, alias, état (à mapper / provisoire / mappé / retirée [date]), colonne « Couvert par » **reconstruite** en scannant les marques, jamais tenue à la main ; extraction des titres « Diapo N » ; détection par fiabilité décroissante (fichier plan existant du prof → titres numérotés → titres répétés ≥ 3, marqués provisoires) ; transformation des notes ; comparaison à ID stables (ajout, retrait daté jamais effacé, reformulation → alias).
- **Déclencheur cours** (clic droit sur le dossier du cours ou sur le fichier plan) : première exécution → propose la création du fichier plan (modal listant les entrées, provisoires signalés) ; exécutions suivantes → comparaison + couverture reconstruite, modal des changements avant réécriture. Seul le fichier plan est écrit, jamais les notes.
- **Déclencheur note** (pastille, commande, clic droit sur la note) : carte proposant la note transformée — `### Diapo 3 — 10. Titre` → `### 10. Titre <small>diapo 3</small>` + marque `%% plan: CS-10 %%` dessous ; ≥ 2 diapos consécutives du même titre correspondant à une entrée → titre de chapitre inséré au-dessus du groupe + marque. Numéro de diapo toujours visible ; idempotent (une diapo marquée n'est pas retouchée) ; déterministe, aucun appel IA ; Accepter écrit, Annuler ne touche rien.
- Repérage du fichier plan d'une note : le plan MagnaTabula (`genere_par: magna-tabula`) du dossier ancêtre le plus proche. Le fichier plan du prof (type: plan sans genere_par) n'est jamais réécrit : il sert de source.
- Télécommande : action `plans` acceptée (portée note).
### Hors v1 (consigné dans revue-options.md)
IA sur les reformulations de titres ; diapos AGENDA comme source séparée ; section « Structure personnelle » automatisée ; outil de retrait des insertions.
### Vérifié
27 tests (dont 1 complet sur core/plan : aller-retour de sérialisation, idempotence, couverture, comparaison), banc 30/30, vérificateur 28 fichiers, tsc, build : verts.

## [0.5.0] — 2026-10-16 · Branche explorateur (notes, dossiers, lots) et noms de profils choisis par l'utilisateur (charte v8)
Pourquoi : la deuxième branche prévue depuis le cadrage — lancer les options depuis le volet de gauche, sans ouvrir les notes — n'existait pas encore ; et l'utilisateur veut nommer les profils « Résumé Compréhensif » et « Résumé Fiche ».
### Ajouté
- **Clic droit dans l'explorateur** (une note, un dossier, ou une sélection multiple) → sous-menu **MagnaTabula** avec les mêmes entrées que la pastille (options actives seulement). Un dossier est parcouru récursivement (.md uniquement, doublons écartés).
- **`moteur.lancerSurTexte()`** : traite une note entière, ouverte ou non. Les cartes vont au store ; une note ouverte les affiche tout de suite, une note fermée les montrera à l'ouverture (mécanisme restaurer() existant). Refus motivés : option inconnue/désactivée, consigne manquante, note vide, cartes déjà en attente (pas de doublons).
- **Confirmation avant un lot** (> 1 note) : nombre de notes, mots totaux, blocs estimés et appels API minimum, notes sautées, rappel qu'aucune note n'est modifiée sans « Accepter ». Une note seule part sans modal, comme dans l'éditeur.
- Lot : exécution séquentielle note par note (les blocs d'une note restent parallélisés par la file existante), identifiant `lot-…` dans le journal de chaque run, Notice de fin avec traitées/sautées/refus.
- Prompt libre sur un lot : la consigne est demandée une fois et appliquée à chaque note.
### Modifié
- **Profils (charte v8)** : « Résumé Compréhensif » (mixte, ~40 %) et « Résumé Fiche » (puces, ~25 %). Migration douce étendue : remplace les profils enregistrés s'ils sont exactement les défauts v6 OU v7 jamais modifiés, sinon ne touche à rien.
- Titre de carte et menus : un profil dont le nom commence par « Résum… » s'affiche seul (« Résumé Fiche », pas « Résumé · Résumé Fiche »).
### Vérifié
26 tests (dont 1 nouveau sur lancerSurTexte), banc 30/30, vérificateur de dépendances, tsc, build : verts.

## [0.4.0] — 2026-10-16 · Deux profils de résumé, lien manuel dans la carte Concepts (charte v7)
Pourquoi : retours de l'utilisateur après les premiers tests réels. Trois profils de résumé dont deux sans prompt ne voulaient rien dire ; et dans la carte Concepts on pouvait retirer une proposition mais pas lier un passage que le programme n'avait pas vu.
### Modifié
- **Profils de résumé : 2 au lieu de 3** (`charte.yaml` v7). « Révision » (mixte, ~40 %, garde définitions/conditions/exceptions/chiffres et enchaînements) et « Fiche » (puces, ~25 %, uniquement l'essentiel à retenir, sans phrases de liaison). « Technique » supprimé ; les deux profils restants ont maintenant un vrai prompt chacun. Migration douce dans `main.ts` : les profils enregistrés ne sont remplacés que s'ils sont exactement les anciens défauts jamais modifiés.
### Ajouté
- **Bouton « Ajouter un concept » dans la carte Concepts** : sélectionner un passage dans l'aperçu puis cliquer crée un lien `[[passage]]` qui se comporte comme les propositions (clic pour retirer/remettre, validé par Accepter). `core/concepts.ts` : `ajouterLienManuel()` — première occurrence à bords de mots, hors titres et zones protégées, refus motivés (vide, multi-lignes, zone protégée, caractère interdit dans un titre Obsidian, introuvable) ; un concept déjà listé est réactivé au lieu d'être doublé ; un lien inactif qui chevauche est retiré, un actif bloque. `Lien.source` gagne `'manuel'` (souligné vert dans la carte). Journalisé (`lien_manuel` / `lien_manuel_refuse`).
- Les propositions restent bridées aux concepts existants du vault ; seul un lien manuel peut viser une note encore à créer (Obsidian la créera au premier clic). En-tête de `options/concepts.ts` mis à jour en conséquence.
### Vérifié
25 tests (dont 1 nouveau sur `ajouterLienManuel`), banc 30/30, vérificateur de dépendances, tsc, build : verts.

## [0.3.2] — 2026-10-16 · Le journal dit enfin pourquoi un appel API échoue
Pourquoi : premiers tests réels pilotés par la télécommande. Le journal affichait `{"etape":"api","statut":400,"agent":"elements_cles","modele":"claude-sonnet-5-5"}` sans un mot d'explication, alors que le run se terminait normalement. Impossible de savoir, à la lecture de la trace, si c'était un échec, un repli ou une clé invalide — il a fallu relire le code source pour comprendre. Exactement ce que les conventions d'ingénierie veulent éviter.
### Modifié
- `ia/api.ts` : toute réponse HTTP non-200 est journalisée avec `type_erreur` (champ `error.type` d'Anthropic) et `motif` (message d'erreur, tronqué à 300 caractères). Aucune clé ne circule dans ces champs.
- `ia/api.ts` : le repli « outil imposé refusé → `tool_choice: auto` » est journalisé en **info** (`etape: api`, `decision: mode_auto`) et non plus silencieusement. Au niveau `info`, la seconde tentative réussie était en `debug` donc invisible : le 400 orphelin donnait l'illusion d'un échec.
### Constaté en test réel
`claude-sonnet-5-5` refuse `tool_choice: {type: "tool"}` ; le repli automatique fonctionne et la réponse est correcte. Coût : un appel perdu par modèle et par session. Comportement conservé tel quel — il se corrige tout seul si Anthropic change d'avis.
### Vérifié
24 tests, banc 30/30, vérificateur de dépendances, tsc, build : verts.

## [0.3.1] — 2026-10-16 · Réglage de la clé API utilisable
Pourquoi : le panneau demandait d'abord un « identifiant de secret » (le nom sous lequel Obsidian range la clé dans son coffre) — jargon incompréhensible, et Obsidian refuse tout identifiant qui n'est pas en minuscules/chiffres/tirets, donc coller la clé ou écrire « Clé API » était rejeté sans explication. l'utilisateur est tombé dessus au premier essai.
### Modifié
- Section « Clé API Anthropic » refaite : une ligne d'état (« ✓ Clé enregistrée… » / « Aucune clé enregistrée »), un champ **« Coller la clé »** masqué (type password) avec bouton **Enregistrer** qui appelle `app.secretStorage.setSecret()` lui-même puis vide le champ, un bouton **Retirer la clé**, et l'identifiant du secret relégué en **avancé** avec sa règle écrite et une validation visuelle (bordure rouge, jamais enregistré s'il est refusé par Obsidian).
- Avertissement si la clé collée ne commence pas par `sk-ant-` (enregistrée quand même, mais signalée).
- `main.ts` : un secret vidé est traité comme absent (plus d'appel API avec une clé vide) ; lecture du coffre protégée par try/catch.
- `SecretComponent` abandonné au profit d'un champ texte : le composant d'Obsidian ne gère que l'identifiant, pas la saisie de la clé.
### Vérifié
API Obsidian relue dans `obsidian.d.ts` (`SecretStorage.setSecret/getSecret/listSecrets`, identifiant « lowercase alphanumeric with optional dashes », `app.secretStorage`). 24 tests, banc 30/30, vérificateur, tsc, build : verts.

## [0.3.0] — 2026-10-16 · Renommage en MagnaTabula (charte v6)
Pourquoi : « Relecture IA » ne décrivait plus que la première des options (Corriger). Le programme fait aussi Résumer, Concepts, Prompt libre, et bientôt Nouveaux concepts et Plans. Nom choisi par l'utilisateur : **MagnaTabula** (latin *magna tabula*, « la grande tablette »). Fait maintenant, avant les tests réels, pour ne perdre aucun réglage.
### Modifié (rupture : nouveau dossier à installer)
- `manifest.json` : id `relecture-ia` → **`magna-tabula`**, nom `Relecture IA` → **`MagnaTabula`**. L'ancien dossier `.obsidian/plugins/relecture-ia/` peut être supprimé (il n'avait jamais servi).
- Préfixe des classes CSS `ria-` → **`mtb-`** (styles.css, ui/cartes.ts, ui/pastille.ts, reglages.ts, main.ts, banc). `aria-label` préservé (vérifié).
- `userEvent` de l'édition : `input.relecture-ia` → `input.magna-tabula`.
- Titres et textes : charte (v6), ARCHITECTURE.md, TELECOMMANDE.md, CHANGELOG.md, étiquette de la pastille.
- Documents antérieurs du projet (`Pipeline_relecture-ia.md`, `LISEZMOI-PASSATION.md`, `Passation_correcteur_Obsidian.md`) gardent leur chemin et leur ancien titre : ils seront renommés quand ils seront retouchés, l'historique reste lisible.
### Vérifié
Aucun reste de `relecture-ia`, `Relecture IA` ni `ria-` dans les sources (contrôle par script). 24 tests unitaires, banc 30/30, vérificateur de dépendances, build : verts après renommage.

## [0.2.1] — 2026-10-15 · Télécommande pour les tests réels (charte v5)
Pourquoi : permettre à une session Claude de dérouler les tests réels (étapes 6-7) en pilotant le plugin par fichiers, pendant que l'utilisateur valide les cartes. Fonction visible avec interrupteur — pas une porte cachée.
### Ajouté
- **Télécommande** (`src/telecommande.ts` + `src/noyau/commande.ts`) : le plugin surveille `<plugin>/boite/` ; un fichier `cmd-<id>.json` ({action, note, selection?, profil?, consigne?}) est exécuté comme un clic (même moteur, mêmes contrôles, même journal) ; la réponse `rep-<id>.json` contient les cartes produites (étape, suggestion, alertes, éléments, liens) ; la commande traitée est déplacée dans `boite/traitees/`.
- Garde-fous : interrupteur dans les réglages, **désactivé par défaut et coupé à chaque redémarrage d'Obsidian** ; plafond de commandes par session (20, réglable) ; jamais d'« Accepter » automatique — la validation reste humaine ; protocole strict (champ inconnu = refus motivé).
- Réglages : section Télécommande (interrupteur + plafond). Charte v5 : section `telecommande`.
- 1 test unitaire (protocole de commande) — total 24. Protocole documenté dans TELECOMMANDE.md.
### Fichiers touchés
`src/telecommande.ts` (nouveau), `src/noyau/commande.ts` (nouveau), `src/main.ts`, `src/reglages.ts`, `src/noyau/reglages.ts`, `../skill/charte.yaml`, `test/noyau.test.ts`, `ARCHITECTURE.md`, `TELECOMMANDE.md` (nouveau), `manifest.json`, `package.json`.

## [0.2.0] — 2026-10-15 · Mise à niveau ingénierie (charte v4)
Pourquoi : conventions d'ingénierie du 15.10 (conventions-ingenierie.md) — pouvoir modifier ou supprimer une option sans rien casser, tracer tout ce qui se passe, garder une carte des modules vérifiée. Aucun changement de comportement visible pour l'utilisateur.
### Ajouté
- **Journal JSONL** (`src/noyau/journal.ts`) : un fichier par lancement dans `logs/` du plugin — décisions et raisons, relances et motifs, durées, tokens entrée/sortie par appel, versions du plugin et de la charte en entête ; niveaux debug/info/warn/error ; rotation (N runs conservés). Réglages : niveau + runs conservés.
- **Registre d'options** (`src/options/registre.ts`) : le menu de la pastille et les commandes Obsidian sont construits depuis le registre ; chaque option a un interrupteur dans les réglages. Supprimer une option = retirer son fichier + sa ligne du registre.
- **Contrat d'option** (`src/noyau/option.ts`) : le moteur ne connaît plus aucune option ; elles lui sont injectées par `main.ts` (et par le banc).
- **En-têtes de modules** (Rôle / Entrées / Sorties / Dépendances / Invariants) sur chaque fichier de `src/`.
- **ARCHITECTURE.md** : carte des modules et règles de dépendance, vérifiées par `outils/verifier_dependances.py` (le build échoue si le code et la carte divergent).
- 4 tests unitaires (journal, registre, réglages) — total 23.
### Modifié
- `src/actions/actions.ts` éclaté : préparation → `src/noyau/preparation.ts` ; réécriture → `src/noyau/reecriture.ts` ; chaque action → son fichier dans `src/options/` (`corriger.ts`, `resumer.ts`, `concepts.ts`, `prompt-libre.ts`).
- `Reglages` + valeurs par défaut déplacés dans `src/noyau/reglages.ts` (réexportés par `moteur.ts`).
- `src/ia/api.ts` : trace chaque appel, relance et écart persistant au journal (`ContexteIA.noter`).
- `charte.yaml` : `charte_version: 4` (loggée à chaque run) + section `journal` (niveau, rotation, dossier).
- `src/reglages.ts` : sections Options (interrupteurs) et Journal ; correction d'un type (`secretId` null).
- Fichiers touchés : `src/**`, `test/actions.test.ts`, `test/banc/banc.ts`, `test/noyau.test.ts` (nouveau), `manifest.json`, `package.json`, `../skill/charte.yaml`.

## [0.1.1] — 2026-10-13
### Modifié
- Corriger voit et corrige le contenu des liens `[[ ]]` (orthographe seulement, jamais un autre mot) ; contrôle par le code : même nombre de liens, même structure `| # ^`, écart ≤ 25 % par partie ; alerte si la note liée change. (`charte.yaml` v3, `core/controles.ts`, `core/protection.ts` (`sauf_actions`), agent correcteur.)
- 19 tests unitaires, banc 30/30 (non-régression).

## [0.1.0] — 2026-10-08
### Ajouté
- Première version construite : pastille ✦ sur sélection, menu Corriger · Résumer (profils) · Concepts · Prompt libre ; protection de 16 types de zones par repères ⟦Pn⟧ ; découpage (titres puis IA, repli par règles) ; cartes sous blocs (CodeMirror 6 StateField), indépendantes, 4 en parallèle ; contrôles par le code avec 1 relance max ; mémorisation data.json + suggestions orphelines ; clé API dans le coffre à secrets ; 18 tests unitaires + banc navigateur 30/30.
