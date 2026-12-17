# Fournisseurs d'IA, coffre des clés, modèle par outil — conception (approuvée le 16.12.2026)

## Demande
Un seul endroit dans SmartExplorerOBS pour : mettre les clés API (coffre chiffré par mot de passe), ajouter des fournisseurs (Claude, Mistral, ChatGPT…) un par un, et choisir pour chaque outil son fournisseur puis son modèle, avec des listes de modèles qu'on peut mettre à jour. Les clés actuelles (Claude, Mistral) y sont transférées.

## Décidé avec l'utilisateur
- Les conversions de SmartExplorerMoodle restent sur Claude Code (abonnement), hors du tableau.
- Coffre chiffré par un mot de passe ; oublié = clés à recoller.

## Décisions de conception (les miennes, à corriger si besoin)
- **Coffre** : AES-GCM 256, clé dérivée du mot de passe par PBKDF2-SHA-256 (600 000 tours, sel aléatoire) ; seul le texte chiffré est écrit (data.json du plugin, `coffre`). Ouvert une fois par session d'Obsidian (invite au premier appel qui en a besoin, ou dans les réglages), fermé à la fermeture d'Obsidian ou par « Verrouiller ». Le mot de passe n'est jamais gardé : seulement la clé dérivée, en mémoire.
- **Fournisseurs** : Claude (Anthropic), Mistral, ChatGPT (OpenAI). « Ajouter un fournisseur » ouvre une case (fournisseur + clé) ; une case par fournisseur ; clé affichée masquée (…4 derniers caractères), remplaçable, retirable.
- **Transfert** : à la création du coffre, la clé Claude du coffre d'Obsidian y passe puis en est retirée ; bouton « Importer la clé Mistral du plugin d'enregistrement » (copie, le plugin d'enregistrement n'est pas modifié dans cette étape).
- **Tableau des outils** : une ligne par agent de la charte : fournisseur (parmi ceux du coffre) puis modèle (liste du fournisseur, « Mettre à jour les listes »). La Discussion reste sur Claude (conversation à outils propre à Claude).
- **Appels** : Mistral et ChatGPT par leur API de chat, réponse imposée par un outil (`tool_choice: required`), JSON validé par le même schéma que Claude ; repli sur le JSON du texte ; refus de `temperature` → nouvel essai sans, retenu pour la session.

## Plus tard
- Le plugin d'enregistrement lit sa clé dans le coffre (son code doit d'abord entrer dans le dépôt).
- Wiki : page « Fournisseurs et clés ».

## Corrections de l'utilisateur (16.12.2026)
- Mot de passe : 4 caractères au moins (pas 8).
- Aucun fournisseur imposé : on ajoute ce qu'on veut (ex. OpenRouter) avec un nom, un format d'API (Claude, ou compatible OpenAI) et une adresse ; les suggestions (Claude, OpenRouter, Mistral, ChatGPT) ne font que préremplir.
- Ouvrir le coffre ouvre sa propre page : les clés en haut, la liste de tous les outils (fournisseur puis modèle) en bas. Les réglages n'ont plus qu'une ligne « Coffre ».
