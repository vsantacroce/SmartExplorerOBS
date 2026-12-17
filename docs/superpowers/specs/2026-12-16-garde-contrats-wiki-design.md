# Garde des contrats, wiki, images — conception (approuvée le 16.12.2026)

## Pourquoi
Un changement d'un côté (plugin, relais, extension) ne doit plus casser l'autre en silence, et l'usage de tout le programme doit être écrit à un seul endroit, à jour.

## Ordre des chantiers (approuvé)
1. Contrats et hooks (ce document, partie 1).
2. Wiki d'usage `docs/wiki/`.
3. Images : un dossier par note, nommé par son numéro de conversion.
4. Fiche des diapos.
5. Vault Propre (procédure `Vault Propre - Procédure.md`).

## 1. Garde des contrats
- `outils/garde.py` : connaît, pour chaque contrat, les fichiers qu'il couvre — ceux que lit son contrôle dans `contrats/verifier.py` (relevés en lançant le vérificateur, donc jamais en retard) plus le contrat lui-même.
- **Avant chaque commit** (hook Git `outils/hooks/pre-commit`, activé par `sh outils/installer_hooks.sh`) : si un fichier couvert ou un contrat est dans le commit, le vérificateur doit passer (aucune rupture, contrats verrouillés), puis les essais **des deux côtés** de chaque contrat touché : plugin (`tsc` + `npm test`), relais (essais qui tournent partout), extension (lecture de chaque script par `node --check`). Le commit est refusé au premier échec.
- **Wiki dans le même commit** : un commit qui change du code ou un contrat sans toucher `docs/wiki/` est refusé (dès que le wiki existe).
- **Pendant le travail** (hook Claude Code `.claude/settings.json`, après chaque écriture de fichier) : un fichier couvert modifié → vérificateur ; une rupture est renvoyée à la session qui l'a causée ; un contrat modifié → rappel : verrouillage seulement avec l'accord de l'utilisateur, essais des deux côtés.
- Le verrouillage reste manuel (`verifier.py --accepter`), avec accord.

## 3. Images (décidé)
- Dossier `<cours>/Fichiers/<conversion>/` (numéro de conversion, qui ne change jamais), noms d'images uniques ; propriété `fichiers` de la note = chemin de ce dossier ; dossier masqué dans l'explorateur par le plugin (pas de dossier « . » : Obsidian l'ignorerait et les images ne s'afficheraient plus). Inscrit au contrat de la note.

## 4. Fiche des diapos (décidé en partie)
- Aucun regroupement à l'envoi ni dans le squelette : il se fera plus tard sur le cours entier. À l'envoi, on garde pour chaque diapo : numéro, titre d'origine, titre court, mini-résumé, « suite de la diapo N ». Dossier caché par cours, inscrit au contrat. À décider : qui écrit titres courts et mini-résumés (Claude ou ChatGPT).
