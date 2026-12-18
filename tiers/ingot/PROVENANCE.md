# Ingot — plugin tiers livré avec SmartExplorerOBS

Ingot ouvre les classeurs Excel (`.xlsx`) dans Obsidian, calcule leurs formules et trace d'où vient chaque chiffre (graphe des formules). SmartExplorerOBS le livre tel quel pour lire les Excel des cours sans conversion.

| | |
|---|---|
| Auteur | Brogan Kaczkofsky |
| Dépôt | https://github.com/bkaczko/ingot |
| Version | 0.2.0 (commit `29753c7`, 17.12.2026) |
| Licence | MIT (`LICENSE`). Bibliothèques embarquées : voir `THIRD-PARTY-NOTICES.md` |
| Fichiers | `main.js`, `manifest.json`, `styles.css`, copiés sans modification depuis la publication GitHub 0.2.0 |
| Empreintes | `empreintes.json` (contrôlées par `tests/essai_tiers.py`) |

## Revue du 18.12.2026

- Code source lu (129 fichiers TypeScript) et fichier distribué fouillé par motifs.
- Aucun appel réseau dans le code de l'auteur. Un `XMLHttpRequest` existe dans la bibliothèque echarts-gl (chargement de texture), non appelé par le plugin d'après la lecture.
- Accès aux fichiers uniquement par l'interface du vault d'Obsidian : modification du classeur ouvert, création d'un classeur. Aucun module système, aucune suppression.
- Un seul réglage d'Obsidian touché, après accord de l'utilisateur : `graph.json` (afficher les pièces jointes dans la vue graphe).
- Non fait : recompilation du source pour le comparer octet par octet au fichier distribué.
- Le répertoire d'Obsidian indique que ce plugin n'a pas été relu à la main par l'équipe d'Obsidian.

## À savoir

- Ingot enregistre chaque modification dans le classeur : travailler sur des copies.
- Pour ouvrir un classeur dans Excel : clic droit sur le fichier, « Ouvrir dans l'application par défaut ».

## Mettre à jour

1. Télécharger `main.js`, `manifest.json`, `styles.css` de la nouvelle publication.
2. Relire les changements du dépôt depuis la version livrée (réseau, fichiers, exécution dynamique).
3. Remplacer les fichiers, `LICENSE` et `THIRD-PARTY-NOTICES.md`, puis mettre à jour `empreintes.json` et ce fichier.
