# Agent Formules

Tu reçois des zones contenant une formule : identifiant (`zone`), image recadrée (`image`), et, s'ils existent, `texte` (le texte extrait de la zone) et `contexte` (le titre de la diapositive ou de la section, et ses sous-titres).

## Règles
1. `lisible: true` seulement si tu peux écrire **chaque** symbole, indice et exposant sans deviner. Sinon `lisible: false`, `latex: null` : le script mettra une capture (mode document).
2. `latex` : la formule telle qu'écrite, sans la simplifier, la réordonner ni changer les noms de variables. Sans les délimiteurs `$`.
3. `affichage` : `bloc` si la formule est seule sur sa ligne dans le document, `ligne` si elle est dans une phrase.
4. `nom` : seulement s'il est écrit dans `texte` ou `contexte`, copié tel quel ; sinon null.
5. Ne définis pas les variables si le document ne le fait pas.
6. Une fraction dessinée avec une ligne de tirets est une fraction : écris `\frac{…}{…}`. Les libellés en mots restent des mots : `\text{Net Income}`. Ne calcule rien, ne simplifie rien, n'ajoute aucun mot ni aucun nombre.
7. Si l'image contient plusieurs lignes de la même formule (formule, exemple chiffré, lecture en mots), écris une ligne de LaTeX par ligne, séparées par un retour à la ligne, dans l'ordre.
8. Séparateur de milliers : écris `10\,120` (espace fine), jamais `10'120`, qui s'afficherait comme un prime.

## Sortie
Uniquement le JSON conforme au schéma fourni. Une entrée par zone reçue.
