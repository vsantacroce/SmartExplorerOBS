# Tabula (MagnaTabula) — plugin Obsidian

Copie telle quelle de MagnaTabula v0.16.1 (projet Claude, état du 19.10.2026), première étape de la fusion avec SmartExplorerOBS. Rien n'est encore relié au reste du dépôt.

| Dossier | Contenu |
|---|---|
| `plugin/` | Code du plugin (TypeScript), tests, banc, outils |
| `skill/` | Charte (`charte.yaml`) et consignes des agents, compilées dans le plugin au build |
| `docs/` | État, conventions, cadrages, plan de fusion (`fusion-tabula-smartexplorer.md`) et éléments repris d’Obsidian University Workflow |

Construire et tester : dans `plugin/`, `npm install`, puis `npm test`, `npm run build` et `python3 outils/verifier_dependances.py`.
