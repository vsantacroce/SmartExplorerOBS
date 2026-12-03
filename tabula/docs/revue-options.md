# Revue des options — protocole et verdicts

But : passer chaque option du programme au crible, une par une, et décider : **garder / modifier / retirer**. Rien n'est « fini » tant que sa ligne n'a pas de verdict.

## Méthode (la même pour chaque option)

1. **Tests pilotés** — Claude envoie des commandes par la télécommande, lit les réponses (`boite/rep-*.json`) et les journaux (`logs/*.jsonl`). Vérifie : résultat correct, refus motivés, trace lisible.
2. **Tests à la main** — Vincent utilise l'option sur de vraies notes de cours (pas seulement `_MagnaTabula_test`). Vérifie : utile, clair, pas de friction.
3. **Constats** — ce qui marche, ce qui agace, ce qui manque. Notés ici au fur et à mesure.
4. **Verdict** — garder / modifier (quoi exactement) / retirer. Toute modification décidée entre dans le CHANGELOG à la version suivante.

Règle : une seule option en revue à la fois, dans l'ordre ci-dessous. On ne passe à la suivante qu'après verdict.

## Ordre de passage et état

| # | Option / élément | Tests pilotés | Tests à la main | Verdict |
|---|---|---|---|---|
| 1 | Corriger | ✅ 16.10 (cmd-001 synthétique + cmd-023 vrai texte OCR : corrections propres) | validation des cartes à faire | — |
| 2 | Concepts (+ « Ajouter un concept ») | ✅ 16.10 (cmd-006 et cmd-021 réel) ; **constat : l'IA accroche des concepts à du texte OCR illisible** (« Attention » ← « les atttens des actioannires ») ; notes type: plan exclues de l'index en 0.9.1 ; bouton manuel non testé en réel | à faire | — |
| 3 | Résumé Compréhensif | partiel (cmd-002 : 9 éléments proposés, qualité moyenne — extraits bruts avec fautes) | à faire, avec validation des éléments puis résumé complet | — |
| 4 | Résumé Fiche | à faire | à faire | — |
| 5 | Prompt libre | ✅ 16.10 (cmd-003 : reformulation une phrase) | à faire | — |
| 6 | Branche explorateur (note / dossier / lot) | à faire (note fermée, dossier, modal de lot, notes sautées) | à faire | — |
| 7 | Télécommande + journal | ✅ 16.10 (protocole complet, refus précis ; bug du 400 muet corrigé en 0.3.2) | — | — |
| 8 | Réglages (clé API, profils, interrupteurs) | — | clé posée 16.10 ; profils v8 à vérifier après Ctrl+R | — |
| 9 | Plans — portée note (carte de transformation) | ✅ 16.10 (cmd-011 : titres + chapitre + marques exacts) ; cmd-022 réel a révélé le découpage parasite → bloc unique en 0.9.1, à rejouer | à faire | — |
| 10 | Plans — portée cours (création puis mise à jour du fichier plan) | — (modal, pas pilotable) | à faire : clic droit sur le dossier d'un cours | — |
| 11 | Atlas (second cerveau) | — (modals, pas pilotable) | ✅ 18.10 : construction sur un cours, fiches dans VAULT CONCEPTS, entrée au premier niveau du menu — « c'est bon » | garder (revoir après plusieurs cours) |
| 12 | Discussion (panneau latéral droit) | ✅ 18.10 (tests unitaires de la boucle d'outils) | à faire : question sur la note active, puis question « où se trouve… » | — |

## Demandes en attente (à traiter à la prochaine itération)

- **Plans — hiérarchie à 3 niveaux** (demandé le 19.10) : Vincent aime la structure titre / sous-titre / sous-sous-titre (# / ## / ###) et la voudrait partout ; tous les cours ne l'ont pas. À cadrer : étendre « Plan de la note » pour normaliser les titres en 3 niveaux (chapitre du plan en #, séances en ##, points en ###), avec la carte « avant → après » pour valider. Décision à prendre avec lui avant de toucher à la transformation.
- Traités le 19.10 (v0.15.0) : longueur des réponses, choix du modèle dans le panneau, indicateur d'activité, discussions par note en bulles, menu Plans regroupé, carte Plan en diff de titres.
- Traités le 19.10 (v0.16.0) : mode « Accès complet » de la Discussion (lire_note paginé `depuis`, plafond 100 k/appel, outil lister_vault, compteur de tokens affiché et persisté), clic droit « retirer les cartes en attente », bouton « Tentative Extra » du Correcteur (agent correcteur_extra, Sonnet + contexte de la note).

## Constats déjà enregistrés (à retraiter au passage de l'option)

- **Formules** : détection validée (VAN en $$, ROI en texte brut, ROE dans l'OCR sale, variantes illisibles ignorées) ; le circuit complet validation → Accepter → fiche créée reste à faire à la main.
- **Résumé** : les éléments clés sont des extraits verbatim, fautes comprises, et incluent des subordonnées sans valeur (« lorsque celle ci est disponible »). À trancher en revue #3 : resserrer le prompt `elements_cles` (notions reformulées courtes plutôt qu'extraits bruts ?) — attention, le contrôle « éléments présents dans le résumé » repose sur la correspondance de termes, pas sur l'extrait exact.
- **Concepts** : « Ajouter un concept » repose sur la sélection de texte dans une carte au milieu de l'éditeur — comportement navigateur non testable au banc. Si la sélection ne survit pas au clic, plan B prêt : champ de saisie dans la carte.
- **Explorateur** : sous-menu via `setSubmenu` (API non documentée mais stable) ; repli en liste plate « MagnaTabula : … » sinon. Vérifier lequel apparaît chez Vincent.
- **Lot** : estimation « blocs ≈ mots / tailleMax » est grossière (ignore titres et découpage réel). Suffisant pour l'ordre de grandeur ; à affiner seulement si les chiffres trompent.
- **Journal** : `version_plugin` reflète le manifeste chargé — un vrai Ctrl+R est nécessaire après chaque mise à jour, désactiver/réactiver le plugin ne recharge pas le manifeste.
- **Discussion** : le panneau s'ouvre par la palette de commandes (« Discussion — ouvrir le panneau ») ou l'icône bulles du ruban ; l'icône du ruban est invisible si la barre de ruban est masquée — point d'ergonomie à surveiller.

## Hors périmètre de cette revue

Option Nouveaux concepts (pas construite), gestionnaire de concepts (skill), étape 7 « contrôle par erreurs injectées » — qui suivra la revue, option par option.
