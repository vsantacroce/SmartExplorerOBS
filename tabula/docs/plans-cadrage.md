# Option « Plans » — cadrage (brainstorm des 14-15.10.2026)

Option du programme (au même titre que Corriger, Résumer, Concepts) : mapping des notes de cours sur les plans des professeurs. Conçue sur la base du vault réel (Obsidian_Cloud_UNIL-2, cours Contrôle Stratégique et Séminaire de restructuration). Pas encore construite.

Vocabulaire (décision de Vincent, 15.10) : « le programme » désigne l'ensemble (correction, résumé, concepts, plans…) ; « Plans » en est une **option**. Ne pas parler de « programme Plans ».

## Constats du vault (14.10.2026)
- Contrôle Stratégique a déjà un fichier plan structuré (`Plan des séances/Contrôle stratégique - Plan du cours.md`, type: plan) : calendrier 28 séances, articles A1-A15, cas, supports, fil thématique.
- Séminaire de restructuration : aucun fichier plan, trois structures concurrentes (Descriptif de cours 14 séances ; Présentation du cours Diapo 6 « Contenu » ; dossiers personnels Topic 1/2/3 qui ne suivent ni l'un ni l'autre).
- Les notes sont des suites plates de `### Diapo N — TITRE` : titres répétés (25× « Principales méthodes d'évaluation »), « (sans titre) », titres-paragraphes.
- Le plan du prof est souvent dans les titres de diapos (« Diapo 3 — 10. Le taux de capitalisation ») ; la numérotation continue entre les Parties d'un même cours. Diapos AGENDA en début de deck.
- Le convertisseur génère déjà un callout « Plan (généré : absent du document) ».

## Les deux déclencheurs (décision du 15.10)
L'option Plans vit dans les deux branches du plugin, avec deux portées selon ce qui est cliqué :
- **Clic droit sur le dossier principal du cours, ou sur le fichier plan** → mapping complet du cours : va chercher les plans dans toutes les sources (syllabus/descriptif, decks, agendas), CRÉE le fichier plan à la première exécution, le RECONSTRUIT/MET À JOUR les fois suivantes (comparaison, changements classés, validation).
- **Lancement sur une note de cours** (pastille dans la note, ou clic droit sur la note) → seulement cette note : propose les titres de chapitre du plan à insérer au-dessus des groupes de diapos, les transformations de titres « Diapo N », et les marques `%% plan: ID %%`, selon les règles ci-dessous. Ne touche pas au fichier plan au-delà de la couverture reconstruite.

## Architecture décidée
1. **Fichier plan par cours, à partir d'un template standard.** Le template (sections, colonnes, ordre) est dérivé de la FORME du fichier plan de Contrôle Stratégique, vidé de tout contenu, plus les identifiants stables et la colonne « couvert par ». Chaque cours remplit le template avec ses propres sources (descriptif, decks, agendas) ; aucun cours ne sert de référence pour le contenu d'un autre. Entrées avec identifiant stable (ex. EVAL-10) séparé du numéro affiché. Tous les plans du cours y coexistent avec provenance et date ; table d'équivalence entre plans ; un plan « actif ». Ne liste jamais de diapos.
2. **Colonne « couvert par »** à trois états : à mapper / provisoire (deviné par script, non validé) / mappé (reconstruite en scannant les marques du vault à chaque lancement, jamais tenue à la main).
3. **Détection** par ordre de fiabilité : numéros dans les titres de diapos (script) ; diapos AGENDA / « Contenu » ; descriptif ou syllabus ; répétition d'un même titre. IA sur les titres seuls pour les reformulations.
4. **Dans les notes** : titres de chapitre insérés au-dessus des groupes de diapos + marque `%% plan: ID %%` invisible en lecture. Retirer les insertions redonne la note d'origine à l'identique.
5. **Structure personnelle** (dossiers Topic, etc.) : section à part du fichier plan ; rattachements proposés et validés ; statut « hors plan » légitime (ex. séminaire PwC) ; douteux → rapport « à rattacher ».
6. **Changements en cours d'année** : comparaison à chaque relance ; renumérotation = numéro affiché change, ID stable tient, marques intactes ; reformulation = alias ; suppression = marquée « retirée le [date] », jamais effacée ; anciennes versions du plan gardées datées. Rapport des changements, appliqués après validation.

## Décisions de Vincent
- 2026-10-14 Lecture seule du vault pour la conception ; le système n'écrit jamais sans validation.
- 2026-10-14 Les titres « Diapo N — … » générés par le convertisseur peuvent être transformés par l'option Plans (avec validation) : l'information utile monte dans le titre, les groupes répétitifs passent sous un titre de chapitre inséré.
- 2026-10-14 Le numéro de diapo est conservé visible dans le titre transformé, en `<small>` (ex. `### 11. Les principales méthodes d'évaluation <small>diapo 9</small>`), jamais perdu.
- 2026-10-14 Le fichier plan ne contient jamais de « liste idiote de diapos » : entrées de plan seulement, couverture par note/section.
- 2026-10-14 Plans existants repris tels quels au premier lancement (le contenu du fichier de Contrôle Stratégique ne sert qu'à ce cours).
- 2026-10-15 Plans = option du programme, pas un programme à part.
- 2026-10-15 Mapping provisoire : tout est montré, trié — les sûrs d'abord, les douteux marqués comme tels ; aucun seuil qui cache des propositions.
- 2026-10-15 Template standard, contenu par cours (voir Architecture, point 1).
- 2026-10-15 Deux déclencheurs : dossier principal ou fichier plan → mapping complet (création puis mise à jour du fichier plan) ; note de cours → mapping de cette note seulement (titres proposés selon le plan).

## À trancher
- Le contenu exact du template vide (sections retenues de la forme CS, sections ajoutées).
