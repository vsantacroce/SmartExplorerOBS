# Fusion MagnaTabula + SmartExplorerOBS — plan et décisions

Date : 03.12.2026. Statut : plan validé, fusion du code pas encore commencée. Étape 1 en cours : Tabula copié tel quel dans le dépôt SmartExplorerOBS.

## Constat

Les deux programmes ont chacun leur `charte.yaml` (chacune se dit « source unique »), leurs agents (formules, plan…), leur calcul des concepts (Conceptual Vault / index des concepts + Atlas) et leur appel à l'IA (`claude -p` en Python / API depuis le plugin TypeScript). La fusion consiste à n'avoir qu'un exemplaire de ces règles, pas à réécrire le code dans une seule langue.

## Décisions de l'utilisateur (03.12.2026)

1. **Priorité au plugin Brave (SmartExplorer).** Le plugin Obsidian (Tabula) marque et travaille les notes.
2. **Résumer (bloc par bloc, cartes sous chaque passage) est retiré de Tabula.** Restent Synthèse (Tabula) et la partie « Résumé » ajoutée par `resumer.py` (SmartExplorer) — doublon à trancher.
3. **Concepts : SmartExplorer fait référence.** Atlas s'aligne sur le Conceptual Vault : un seul dossier, un seul format de fiche (aujourd'hui `SmartExplorer/Conceptual Vault` et `VAULT CONCEPTS` coexistent).
4. **Plan : SmartExplorer produit le plan du cours** (Moodle, syllabus, rattachement des leçons). **Tabula marque seulement les notes** à partir de ce plan (marques `%% plan: ID %%`).
5. Ces fusions ne se font pas tout de suite.

## Noms (décision du 11.12.2026)

Il n'y a plus que deux programmes, reliés par les contrats de `contrats/` :
- **SmartExplorerOBS** : le plugin Obsidian (ex-MagnaTabula / Tabula). Dossier du dépôt : `tabula/` ; identifiant technique inchangé : `magna-tabula`.
- **SmartExplorerMoodle** : l'extension Brave et son programme (relais). Dossiers du dépôt : `extension/` et `programme/`.

## Étapes

1. **Un seul dépôt (SmartExplorerOBS).** Cible : `partage/` (charte unique, agents, schémas JSON, conventions de notes), `obsidian/` (Tabula), `brave/` (extension), `relais/` (Python : convertir, placer, résumer, plan, carte), skill du convertisseur dans `partage/skill/`. Première étape : Tabula ajouté tel quel dans `tabula/` (plugin + skill), sans toucher au code existant de SmartExplorer.
2. **Charte unique** découpée par sections (nommage, conversion, correction, résumé, plan, concepts, IA). Le build de Tabula compile depuis `partage/`, le Python lit le même fichier. Agents en double fusionnés un par un.
3. **Contrats communs** : propriétés des notes (`cours`, `seance`, `date_seance`, `sujets`, `moodle`), ancres `^notion-N` / `^formule-N`, format du squelette, encadré « mes notes », format `Plan — <cours>` lu par Tabula ; propriétés de suivi `status` (raw/draft/reviewed/complete), `last_reviewed`, `next_review` (reprises d'Obsidian University Workflow, voir `inspiration-university-workflow.md`).
4. **Tests de contrat communs** : un dossier de notes d'exemple vérifié par `npm test` et par les essais Python.
5. **Clés API et modèle par action** : un fichier de réglages (quelle action → Claude ou ChatGPT) ; les clés restent dans le coffre de chaque côté.
6. **Fonctions demandées ensuite** : envoi automatique dans le squelette avec date du jour et tri du plus récent au plus ancien ; cours et manques depuis le plan ; prompt libre sur le document entier ; retranscription d'une slide depuis le Vault ; mise en évidence d'un passage avec son sens retrouvé ; aide aux révisions ; arbre du plan du cours en Canvas (`Plan — <cours>.canvas`, généré par SmartExplorer : une carte cliquable par séance, couleur selon l'état fait / à faire / manquant) ; dans la note `Plan — <cours>`, une page d'accueil du cours en tableaux Dataview : à réviser aujourd'hui, notes par état, séances, concepts, tâches ouvertes (reprise d'Obsidian University Workflow).
   **Encadré « ✍️ Mes notes » (08.12.2026)** : callout `> [!mes-notes]`, apparence définie par notre fichier CSS `theme/snippets/mes-notes.css` (11.12.2026, à la place de Callout Manager ; à terme dans le `styles.css` de Tabula, contrat `note`). À la conversion, le squelette porte un bloc vide sous chaque diapositive ; la fusion le reprend à la même place dans la note complète. Dans Tabula : un bouton flottant dans la marge gauche suit la souris et insère un bloc « ✍️ Mes notes » à la ligne survolée, prêt à écrire ; un bouton dans chaque bloc envoie tout le bloc à la correction d'orthographe seule (le texte n'est pas réécrit). Propriété de suivi : `status` remplace `statut`.
   **Squelette allégé (08.12.2026)** : beaucoup de diapositives portent le même titre et n'apportent rien au squelette. Une fois le plan du cours fait (début de semestre) et les pages numérotées, regrouper les diapositives consécutives de même titre sous un seul titre (« Diapo 4–7 · <titre> »), au lieu d'un titre par diapo. Contrainte : la fusion retrouve vos notes par le numéro de diapo (`Diapo N` dans le titre) ; un regroupement doit garder les numéros de début et de fin pour que les notes restent rattachées à la bonne diapo. À décider : regrouper seulement les titres identiques consécutifs, ou aussi les diapos sans texte utile.
   **Précisions des demandes (08.12.2026)** :
   - SmartExplorer affiche en haut de sa fenêtre le cours de la page ouverte, et ce qui manque dans le Vault pour ce cours.
   - Prompt libre : tout le document (cours ou paper) est envoyé, le passage surligné est mis en évidence, la question porte sur l'ensemble.
   - Plusieurs clés API (Claude et ChatGPT) et un modèle par action : ChatGPT pour les résumés de texte (avec la structure des résumés) ; comparer la correction de ChatGPT et de Claude avant de choisir.
   - Aide aux révisions et aux exercices : panneau interactif (tableaux en fenêtre, termes d'une formule colorés comme les cellules du tableau, étapes cliquables), panneau ou note spéciale à décider ; une façon de réviser par famille de matières.
   - Thème Primary 2.10.0 figé dans `theme/` ; nos réglages visuels vont dans notre propre CSS, jamais dans `theme.css`.
7. **Versions et livraison** : une version globale, un journal par partie, une seule chaîne de vérification avant chaque envoi, envoi sur branche avec liste des fichiers montrée d'abord.

Ordre : 1 (déplacer sans changer) → 2 et 3 → 4 → nouvelles fonctions.

## Point ouvert

La copie de Tabula dans ce projet date du 19.10 (v0.16.1). Si le plugin installé dans le Vault est plus récent, c'est lui qui fait foi : à vérifier quand l'ordinateur est joignable.
