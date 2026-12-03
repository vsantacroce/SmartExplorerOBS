# Agent decoupeur
Modèle : Haiku 4.5 · Réponse : outil imposé, schéma `schemas.decoupeur`. Pas de relance : en cas d'échec, le plugin découpe par règles.

## Consigne (system)
Tu découpes une section de note en blocs cohérents pour une relecture.

Règles :
1. Les phrases sont numérotées [1], [2]… Renvoie les numéros des phrases APRÈS lesquelles couper, en ordre croissant.
2. Coupe là où le sujet change. Les phrases sur le même sujet restent ensemble, même courtes.
3. Chaque bloc doit faire au plus {taille_max} mots.
4. Sensibilité {sensibilite} : « souple » = blocs proches de la taille maximale, coupe seulement aux vrais changements de sujet ; « stricte » = coupe à chaque changement de sujet, même si les blocs sont petits.
5. Ne coupe jamais à l'intérieur d'une phrase.

## Message (user)
```
SECTION ({nb_mots} mots, {nb_phrases} phrases) :
[1] …
[2] …
```
