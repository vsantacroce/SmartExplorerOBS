# Envoyer vers Obsidian — MVP 0.1

Extension Brave + relais local (Windows) qui envoie un PDF ou une page web au convertisseur Obsidian (skill `convertisseur-obsidian`, exécuté par Claude Code), puis place la note dans le vault sur un clic.

```
Brave (extension) ──native messaging──▶ relais.py ──▶ convertir.py ──▶ claude -p + skill
                                            │                              │
                                            │                    Documents/Obsidian-Arrivée/<id>/
                                            ▼
                                   placer.py (sans IA, sur clic) ──▶ <vault>/SmartExplorer/
```

| Dossier | Contenu |
|---|---|
| `extension/` | Extension Brave (Manifest V3) : menu, capture PDF / page web, notes prêtes, archive, signalement |
| `programme/` | Relais native messaging, conversion, Placer, squelette de prise de notes, skill du convertisseur |
| `tests/` | Essais de bout en bout avec un faux Claude Code et un vault de test : `python tests/essai.py .` |
| `docs/` | Workflow théorique et feuille de route (tests de faisabilité F1–F15) |

Envoie le PDF ou la page web ouverte dans Brave au convertisseur Obsidian (Claude Code), puis place la note dans le dossier `SmartExplorer` du vault, sur un clic.

## Installer

1. Double-cliquez sur `Installer.cmd`. L'installateur :
   - vérifie Python et installe les modules du convertisseur ;
   - propose d'installer Tesseract (OCR des scans), Git, LibreOffice (PowerPoint seulement) et Claude Code s'ils manquent ;
   - trouve votre vault Obsidian ;
   - copie le programme dans `%LOCALAPPDATA%\EnvoyerObsidian` et le relie à Brave.
2. Dans Brave : `brave://extensions` → « Mode développeur » → « Charger l'extension non empaquetée » → collez le chemin affiché (déjà copié).
3. Épinglez l'icône (pièce de puzzle → épingle).

Si Claude Code n'a jamais été utilisé sur cet ordinateur, connectez-le une fois : ouvrez un terminal, tapez `claude`, connectez-vous, puis `/exit`.

## Utiliser

1. Ouvrez un PDF ou une page dans Brave, cliquez l'icône (ou Alt+Maj+O), puis **Convertir cette page**.
2. La conversion tourne en arrière-plan (quelques minutes à plus d'une demi-heure selon le document). Le badge de l'icône indique le nombre de notes prêtes.
3. Rouvrez le menu : corrigez le **nom**, choisissez le **cours**, cliquez **Envoyer**. La note et son dossier `Attachments - <nom>` sont copiés dans `SmartExplorer`, puis la note s'ouvre dans Obsidian.
4. Onglet **Archive** : tous les documents placés ; **Signaler un défaut** à tout moment.

## Ce qui écrit où

| Partie | Écrit dans |
|---|---|
| Conversion (Claude Code) | `Documents\Obsidian-Arrivée\<id>\` seulement ; elle ne connaît pas le chemin du vault |
| Placer (sans IA, sur votre clic) | `<vault>\SmartExplorer\` seulement ; ajoute, ne remplace jamais |

Chaque document garde son dossier `Documents\Obsidian-Arrivée\<id>\` : source, travail, livraison, `fiche.json` (état, durée, coût, défauts signalés). `suivi.csv` liste durée et coût de chaque conversion ; `journal\` garde envois, conversions, placements et signalements.

## Limites connues du MVP

- Pages web : conversion par Claude selon les règles de la charte, sans les contrôles par script du convertisseur PDF (branche « page web » du skill à construire).
- Le coût affiché est l'équivalent au tarif de l'API indiqué par Claude Code.
- La conversion tourne avec le modèle par défaut de Claude Code ; `modele` dans `config.json` permet d'en imposer un.
- Tests de fiabilité F1 à F15 : voir `docs\Feuille_de_route.md` (prévus après le MVP).

## Désinstaller

`desinstaller.ps1` retire la liaison avec Brave et, si vous le confirmez, le programme. Vos documents et le vault ne sont jamais touchés.
