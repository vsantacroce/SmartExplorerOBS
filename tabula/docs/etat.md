# Programme : Plugin Obsidian « MagnaTabula » (Programme 0)
Nom : **MagnaTabula** (latin *magna tabula*, « la grande tablette »), choisi par Vincent le 16.10.2026. S'appelait « Relecture IA » jusqu'à la v0.2.1 — ce nom ne décrivait plus qu'une option sur cinq. Identifiant du plugin : `magna-tabula` ; classes CSS : `mtb-`.
Objectif : un plugin Obsidian relié à Claude (API), avec deux manières de l'utiliser : 1) sélection de texte dans la note (pastille ✦) ; 2) menu contextuel des fichiers et dossiers dans l'explorateur. Dans les deux cas, chaque bloc reçoit une suggestion dans une carte avec Accepter / Annuler / Modifier puis accepter / Prompt.
Entrées : chemin 1 = sélection (petit bout → tout via Ctrl+A) ; chemin 2 = note entière ou dossier (chaque note traitée comme un Ctrl+A) · Sortie : texte remplacé bloc par bloc, uniquement sur acceptation.
Actions (les mêmes sur les deux chemins) : 1) Corriger (orthographe + grammaire, liens [[ ]] compris) ; 2) Résumer (profils paramétrables) ; 3) Concepts existants (liens [[ ]] vers les concepts déjà présents dans le vault) ; 4) Nouveaux concepts (repère les notions importantes du cours non encore liées, propose une liste à cocher, pose les [[ ]] après acceptation) ; Prompt libre. À venir aussi : option Plans (cadrage dans claude/programme/plans-cadrage.md).
Ne fait pas : mobile ; notes manuscrites ; ne modifie jamais une note sans acceptation explicite ; ne touche jamais aux formules, au code ni au Markdown (y compris en résumé) ; dans Corriger, ne remplace jamais le mot d'un lien [[ ]] (orthographe seulement) ; pas de lexique à alimenter ; Résumer ne lit pas les titres de notes du vault ; Concepts existants ne crée jamais de nouveau concept ; Nouveaux concepts ne crée jamais de fiche (rôle du gestionnaire de concepts) et ne pose rien sans acceptation.
Principe : plugin léger, rapide, bon et pas cher — peu d'appels IA, contrôles faits par le code (gratuits), 1 relance auto max. Conventions d'ingénierie : claude/programme/conventions-ingenierie.md (journal JSONL, registre d'options, CHANGELOG, ARCHITECTURE.md + vérificateur).
Phase : chemin 1 : 5 Construction (faite, v0.3.0) → 6 Tests réels pilotés · chemin 2 (fichiers/dossiers) : 1 Cadrage · « Nouveaux concepts » : 1 Cadrage · option Plans : 1 Cadrage fait (plans-cadrage.md), pipeline à faire · Statut : construction
Prochaine action : tests réels pilotés — Vincent installe MagnaTabula-0.3.0.zip (dossier `magna-tabula` dans .obsidian/plugins/), crée sa clé API (console.anthropic.com), met le journal en debug, active « Télécommande » dans les réglages et connecte le dossier du vault à une session Claude ; la session dépose les commandes dans boite/ (protocole : claude/skill/plugin/TELECOMMANDE.md), Vincent valide les cartes.
Décisions de Vincent :
- 2026-10-07 Plugin Obsidian appelant l'API Anthropic avec une clé API payée à l'usage.
- 2026-10-07 Priorité : plugin, pastille, affichage.
- 2026-10-07 Correcteur : orthographe + grammaire.
- 2026-10-07 Taille de bloc par défaut ≈ demi-page A4 (≈ 250-300 mots), réglable dans les options.
- 2026-10-07 Découpage en processus : 1) sélection sous la taille max → un seul bloc ; 2) sinon découpe aux titres existants (toujours respectés) ; 3) section encore trop longue → l'IA découpe par sujet (jamais au milieu d'une phrase).
- 2026-10-07 Une carte par bloc, chacune indépendante ; blocs validés terminés, les autres attendent.
- 2026-10-07 Pas d'affichage barré/rouge : seule la suggestion du nouveau texte.
- 2026-10-07 Protection du Markdown, des codes et des formules : priorité haute.
- 2026-10-07 Affichage A (carte sous le bloc), cartes en attente gardées dans le fichier du plugin, petites sections gardées séparées.
- 2026-10-07 Pipeline v1 accepté ; sélection d'un seul mot : corrigé seul, phrase autour en contexte.
- 2026-10-07 Action Résumer paramétrable : prompt général, style de langage, style de résumé (académique / laconique / technique), puces ou reformulation, taille.
- 2026-10-07 Barrières Résumé : intouchables, marques gras/surligné obligatoires, validation des éléments clés (l'IA propose, Vincent accepte/modifie/ajoute, elle repropose), liste de ce qui a été retiré. Lexique : non. Apprentissage : abandonné. Titres des notes du vault : non.
- 2026-10-07 Version légère (budget d'appels) acceptée.
- 2026-10-07 Résumé : carte insérée sous le bloc ; Accepter remplace la partie sélectionnée. Par bloc.
- 2026-10-07 Pas d'Opus. Rapide, bon, pas cher : Haiku pour le correcteur, Sonnet pour les agents du résumé.
- 2026-10-07 Pas de mobile : plugin ordinateur uniquement.
- 2026-10-08 Concepts = action séparée ; uniquement les concepts existants du vault, aucun nouveau ; lien à la première apparition par bloc ; source = tout nom déjà mis entre [[ ]] + aliases + textes affichés ; pluriels/élisions tolérés ; synonymes par l'IA bridée à la liste.
- 2026-10-08 « vas-y » → construction du chemin 1.
- 2026-10-13 Corriger peut corriger le contenu des [[ ]] (orthographe seulement, jamais changer le mot).
- 2026-10-13 Notes manuscrites abandonnées.
- 2026-10-14 Le programme a DEUX manières d'utilisation : sélection dans la note ET menu contextuel des fichiers/dossiers, avec les mêmes options. Le chemin 2 n'est pas construit : à cadrer puis construire.
- 2026-10-14 DEUX actions Concepts, disponibles sur les deux chemins : « Concepts existants » (l'actuelle) et « Nouveaux concepts » (Sonnet repère les notions importantes non encore liées, liste à cocher avec passage et raison ; Accepter pose les [[ ]] ; déduplication contre l'index ; jamais de fiche créée — rôle du gestionnaire).
- 2026-10-14 Validation avant écriture conservée partout, y compris pour le gestionnaire de concepts (remplace l'application directe du 30.09). Le gestionnaire reprend du plugin : contrôle code + 1 relance, repères ⟦Pn⟧, normalise, définition élargie d'un concept, charte unique + consignes, Haiku/Sonnet.
- 2026-10-14 Mémorisation data.json conservée telle quelle ; sert aussi au chemin 2 et aux lancements sur notes fermées.
- 2026-10-15 Conventions d'ingénierie adoptées (conventions-ingenierie.md) ; Python pour l'outillage côté IA/vérification, TypeScript pour le plugin ; « vas-y » → chantier de mise au niveau AVANT les nouvelles options.
- 2026-10-15 Télécommande pour les tests réels (« backdoor » demandée par Vincent, construite comme fonction VISIBLE) : pilotage par fichiers cmd-*.json dans boite/, réponses rep-*.json ; interrupteur désactivé par défaut et coupé à chaque redémarrage ; plafond 20 commandes/session (réglable) ; jamais d'Accepter automatique.
- 2026-10-16 Renommage : le programme s'appelle **MagnaTabula** (identifiant `magna-tabula`, classes `mtb-`). Motif : « Relecture IA » ne couvrait plus qu'une option. Candidats écartés : Scriptorium (recommandé par Claude), Zibaldone, Studium, Postilla, Marginalia, Apparat, Codex, Glose. Les documents antérieurs (Pipeline_relecture-ia.md, LISEZMOI-PASSATION.md, Passation_correcteur_Obsidian.md) gardent leur chemin et leur ancien titre jusqu'à leur prochaine retouche.
Questions ouvertes (cadrage du chemin 2 et de « Nouveaux concepts ») :
- Confirmation avant envoi : afficher nombre de notes, de blocs et coût estimé ?
- Dossier : toutes les notes d'un coup ou file d'attente note par note ? Sous-dossiers inclus ?
- Notes qui ont déjà des cartes en attente : ignorer, remplacer, demander ?
- Résumer sans note ouverte : où se fait la validation des éléments clés ?
- Nouveaux concepts sur un dossier : liste globale ou note par note ? Critères d'« important » et plafond de propositions par bloc ?
- Télécommande : mode test avec acceptation automatique dans un dossier de notes de test dédié — oui ou non ?
Recherche (2026-10-07) : Proofreader, Track Changes, AI Refiner, InlineAI, Editor AI Daemons · Haiku 4.5 1$/5$, Sonnet 5.5 2$/10$ · widgets de bloc CM6 via StateField · requestUrl sans streaming · clé dans SecretStorage (≥ 1.11.4) · casse Markdown/LaTeX fréquente → protection par repères.
Tests réalisés :
- charte.yaml : 16 zones protégées testées ; « 5$ » et « #2024 » ignorés ; regex URL corrigée.
- 2026-10-08 v0.1.0 : 18 tests unitaires OK ; banc navigateur 30/30 ; plugin chargé avec Obsidian simulé (6 commandes).
- 2026-10-13 v0.1.1 : liens [[ ]] corrigeables dans Corriger ; 19 tests unitaires OK ; banc 30/30 (non-régression).
- 2026-10-15 v0.2.0 (mise à niveau ingénierie, charte v4) : journal JSONL ; registre d'options + interrupteurs ; src/actions éclaté en noyau/ + options/ ; en-têtes standard ; CHANGELOG.md ; ARCHITECTURE.md + verifier_dependances.py (violation injectée : détectée) ; tsc propre. 23 tests OK, banc 30/30, build OK.
- 2026-10-15 v0.2.1 (télécommande, charte v5) : protocole de commande testé (valides, 8 refus motivés) ; 24 tests OK ; banc 30/30 ; vérificateur 26 fichiers ; build OK.
- 2026-10-16 v0.3.0 (renommage MagnaTabula, charte v6) : renommage par script avec protection de `aria-label` ; contrôle « aucun reste » sur les sources ET sur le bundle livré (main.js) ; 24 tests OK, banc 30/30, vérificateur OK, tsc propre, build OK. Toujours non testé en réel : appels API, coffre à secrets, index des concepts réel, télécommande dans le vrai Obsidian → étape 6.
Livrables : MagnaTabula-0.3.0.zip (plugin installable, dossier `magna-tabula`) · MagnaTabula-export-0.3.0.zip (projet complet : skill/, plugin-sources/, plugin-installable/) · carte interactive (artifact « Carte Relecture IA », màj 14.10 — à renommer à sa prochaine mise à jour).
Fichiers : claude/Pipeline_relecture-ia.md (v5) · claude/skill/charte.yaml (v6) · claude/skill/agents/*.md (7) · claude/skill/plugin/ (src/noyau/, src/options/, src/telecommande.ts, CHANGELOG.md, ARCHITECTURE.md, TELECOMMANDE.md, outils/verifier_dependances.py) · claude/programme/conventions-ingenierie.md · claude/programme/architecture-optimisation.md · claude/programme/plans-cadrage.md · claude/archive/ · claude/LISEZMOI-PASSATION.md · claude/Passation_correcteur_Obsidian.md
