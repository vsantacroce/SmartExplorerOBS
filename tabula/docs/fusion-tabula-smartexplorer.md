# Fusion MagnaTabula + SmartExplorerOBS — plan et décisions

Date : 03.12.2026. Statut : plan validé, fusion du code pas encore commencée. Étape 1 en cours : Tabula copié tel quel dans le dépôt SmartExplorerOBS.

## Constat

Les deux programmes ont chacun leur `charte.yaml` (chacune se dit « source unique »), leurs agents (formules, plan…), leur calcul des concepts (Conceptual Vault / index des concepts + Atlas) et leur appel à l'IA (`claude -p` en Python / API depuis le plugin TypeScript). La fusion consiste à n'avoir qu'un exemplaire de ces règles, pas à réécrire le code dans une seule langue.

## Décisions de Vincent (03.12.2026)

1. **Priorité au plugin Brave (SmartExplorer).** Le plugin Obsidian (Tabula) marque et travaille les notes.
2. **Résumer (bloc par bloc, cartes sous chaque passage) est retiré de Tabula.** Restent Synthèse (Tabula) et la partie « Résumé » ajoutée par `resumer.py` (SmartExplorer) — doublon à trancher.
3. **Concepts : SmartExplorer fait référence.** Atlas s'aligne sur le Conceptual Vault : un seul dossier, un seul format de fiche (aujourd'hui `SmartExplorer/Conceptual Vault` et `VAULT CONCEPTS` coexistent).
4. **Plan : SmartExplorer produit le plan du cours** (Moodle, syllabus, rattachement des leçons). **Tabula marque seulement les notes** à partir de ce plan (marques `%% plan: ID %%`).
5. Ces fusions ne se font pas tout de suite.

## Étapes

1. **Un seul dépôt (SmartExplorerOBS).** Cible : `partage/` (charte unique, agents, schémas JSON, conventions de notes), `obsidian/` (Tabula), `brave/` (extension), `relais/` (Python : convertir, placer, résumer, plan, carte), skill du convertisseur dans `partage/skill/`. Première étape : Tabula ajouté tel quel dans `tabula/` (plugin + skill), sans toucher au code existant de SmartExplorer.
2. **Charte unique** découpée par sections (nommage, conversion, correction, résumé, plan, concepts, IA). Le build de Tabula compile depuis `partage/`, le Python lit le même fichier. Agents en double fusionnés un par un.
3. **Contrats communs** : propriétés des notes (`cours`, `seance`, `date_seance`, `sujets`, `moodle`), ancres `^notion-N` / `^formule-N`, format du squelette, encadré « mes notes », format `Plan — <cours>` lu par Tabula ; propriétés de suivi `status` (raw/draft/reviewed/complete), `last_reviewed`, `next_review` (reprises d'Obsidian University Workflow, voir `inspiration-university-workflow.md`).
4. **Tests de contrat communs** : un dossier de notes d'exemple vérifié par `npm test` et par les essais Python.
5. **Clés API et modèle par action** : un fichier de réglages (quelle action → Claude ou ChatGPT) ; les clés restent dans le coffre de chaque côté.
6. **Fonctions demandées ensuite** : envoi automatique dans le squelette avec date du jour et tri du plus récent au plus ancien ; cours et manques depuis le plan ; prompt libre sur le document entier ; retranscription d'une slide depuis le Vault ; mise en évidence d'un passage avec son sens retrouvé ; aide aux révisions ; arbre du plan du cours en Canvas (`Plan — <cours>.canvas`, généré par SmartExplorer : une carte cliquable par séance, couleur selon l'état fait / à faire / manquant) ; dans la note `Plan — <cours>`, une page d'accueil du cours en tableaux Dataview : à réviser aujourd'hui, notes par état, séances, concepts, tâches ouvertes (reprise d'Obsidian University Workflow).
7. **Versions et livraison** : une version globale, un journal par partie, une seule chaîne de vérification avant chaque envoi, envoi sur branche avec liste des fichiers montrée d'abord.

Ordre : 1 (déplacer sans changer) → 2 et 3 → 4 → nouvelles fonctions.

## Point ouvert

La copie de Tabula dans ce projet date du 19.10 (v0.16.1). Si le plugin installé dans le Vault est plus récent, c'est lui qui fait foi : à vérifier quand l'ordinateur est joignable.
