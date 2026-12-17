---
type: document
titre: "Décisions et travail restant — SmartExplorerOBS et SmartExplorerMoodle"
date: 2026-12-17
---

# Décisions et travail restant

État au 17.12.2026, branche `go-0.7.0`. Ce document résume ce qui a été décidé pendant les sessions du 16 et du
17 décembre, et ce qu'il reste à faire, dans l'ordre.

## 1. Décisions prises

### Modèles (plugin Obsidian, charte `tabula/skill/charte.yaml`)

| Outil | Modèle retenu | Base de la décision |
|---|---|---|
| Correcteur standard | GPT-6 Luna (OpenRouter) | Choix de l'utilisateur après le banc |
| Correcteur Extra | GPT-6.2 Sol (OpenRouter) | Choisi 4 fois sur 6 au banc (série 1) |
| Guide des exercices | GPT-6.2 Sol (OpenRouter) | Choix de l'utilisateur ; Opus et Astra testés ensuite |
| Formules | Claude Sonnet 5.5 | Banc formules |
| Éléments clés | Claude Sonnet 5.5 | Banc éléments clés |
| Discussion avec les notes | Claude (inchangé) | ChatGPT demandé, mais la boucle d'outils n'existe qu'au format Claude |
| Autres outils (Découpeur, Vérificateur, Concepts, Atlas…) | Sonnet 5.5 | Plus de Haiku par défaut |
| Plan de leçon / Plan d'étape | Opus 5.5 | À tester (voir section 2) |

- Les choix OpenRouter passent par `choix_preferes` : appliqués une fois, dès qu'un fournisseur OpenRouter est dans
  le coffre ; un changement manuel ultérieur reste respecté.
- Équivalences de gamme : Haiku 5.5 ↔ GPT-6 Luna ; Sonnet 5.5 ↔ GPT-6.2 Sol ; Opus 5.5 ↔ GPT-6 Astra.

### Coffre et fournisseurs

- Page du coffre simplifiée : une carte par fournisseur (clé masquée), « Nouveau fournisseur » qui reconnaît la clé
  seule, une carte par outil (fournisseur, modèle).
- Reprise automatique des clés existantes (Mistral, Claude d'un autre vault du même PC).
- Les clés ne sont jamais manipulées par l'assistant : les programmes du banc lisent la clé eux-mêmes (fichier ou
  saisie), au lancement par l'utilisateur.

### Banc d'essai

- Même message exact du plugin envoyé à chaque modèle ; réponses comparées à l'aveugle (A, B, C), noms révélés après
  le choix ; coût et temps mesurés.
- Les maquettes n'utilisent jamais de vrais noms de modèles : seuls les résultats réels portent un nom.
- Formules LaTeX affichées mises en forme dans les pages de comparaison (KaTeX intégré).

### Éléments clés : consigne

- Nouvelle consigne testée (balayage du texte de haut en bas, 3 à 6 mots, pas de quota, essentiel / secondaire) :
  exhaustive, mais trop d'éléments (19 à 24 sur un passage dense, 50 à 60 % du texte), presque tout « essentiel »,
  doublons règle / article. **Non adoptée** : l'ancienne consigne reste en service.

### Environnement de test d'un cours (spec `docs/superpowers/specs/2026-12-17-environnement-test-cours-design.md`)

- Copie figée d'un cours Moodle dans `Documents\Banc cours\<cours>\<date>\` : `brut\` (fichiers par section),
  `structure.json`, `page.html`, `manifeste.json` (identifiant Moodle, adresse, taille, empreinte, statut).
- Mode débogage seulement : les boutons n'apparaissent que si l'adresse du cours finit par `#smx-banc` ; rien n'est
  ajouté à une page ordinaire.
- Conversion de test avec `config.test.json` : vault dont le nom contient « test », arrivée à part, carte du cours
  faite automatiquement, 3 conversions à la fois, reprise après coupure, aucune ouverture dans Obsidian.
- Budget des appels facturés fixé par l'utilisateur pour chaque tâche ; annonce du nombre et du coût avant confirmation.
- Premier cours : Contrôle Stratégique 2026-2027 — 32 fichiers copiés ; 11 diapositives de cours converties
  (Opus 5.5, 16,79 $) et figées dans `notes\` avec empreintes.
- Coût réel d'une conversion : 1,46 $ en moyenne (15 pages, 12 tours, ~600 000 jetons relus, Opus 5.5).

### Contrats

- `note` v11 (note Plan du cours) et `relais` v4 (actions `banc_plan`, `banc_element`, `banc_fin`, `banc_convertir`)
  verrouillés avec l'accord de l'utilisateur.

## 2. À faire, dans l'ordre

1. **Banc du Plan de la matière** sur la copie figée de Contrôle Stratégique : étape 0 depuis le Syllabus (thèmes,
   planning des 28 séances), puis séance après séance. Programme qui enchaîne les étapes (applique les opérations
   validées, passe à la suivante). Opus 5.5 contre GPT-6 Astra. Sert aussi à valider les consignes `plan_lecon` et
   `plan_etape`, qui attendent l'accord de l'utilisateur.
2. **Bancs Résumés** (deux profils) **et Éléments clés** sur les 11 notes figées.
3. **Éléments clés, version 3 de la consigne** si on la reprend : une ligne de la note = un élément au plus, règle et
   article dans le même élément, environ un tiers d'essentiels, 6 mots maximum.
4. **Discussion en ChatGPT** : écrire la boucle d'outils au format OpenAI dans `ia/api.ts` (`converser`), avec essais,
   avant de pouvoir choisir Sol pour la Discussion.
5. **Extension 0.7.3** : à recharger dans Brave (correction des accents des noms de fichiers du banc).
6. **Interrupteur du mode banc** dans les options de l'extension (proposé, pas encore demandé).
7. **Conversion** : réfléchir au coût (modèle fixé à Opus faute de réglage ; Sonnet environ deux fois moins cher).
8. Reste de la liste précédente : wiki `docs/wiki/`, hooks dans un clone, système d'images, fiche des diapositives,
   lien des enregistrements.
