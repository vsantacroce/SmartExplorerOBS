# Journal des versions — SmartExplorerOBS

Chaque version porte une étiquette Git (`v0.1.0`, `v0.2.0`…), visible sur GitHub dans l'onglet *Tags*. Pour chaque version : ce qu'elle apporte, ce qu'il faut pour la faire marcher, et ce qui reste limité.

La version de l'extension (champ `version` de `extension/manifest.json`) ne change que lorsque l'extension demande une nouvelle permission. Elle est donc distincte du numéro de version du programme.

---

## Ce qu'il faut, pour toutes les versions

| Élément | Détail |
|---|---|
| Système | Windows 10 ou 11, sans droits administrateur |
| Navigateur | Brave, avec le mode développeur activé dans `brave://extensions` |
| Python | 3.10 ou plus récent. L'installateur ajoute les modules `pymupdf`, `python-pptx`, `imagehash`, `opencv-python-headless`, `pytesseract`, `jsonschema`, `pyyaml`, `lxml`, `pillow` et `numpy` |
| Claude Code | Installé et connecté une fois (`claude` dans un terminal, connexion, puis `/exit`). La facturation passe par l'abonnement Claude ou par une clé API, à choisir avec `programme\saisir_cle_api.ps1`. La clé n'est jamais écrite dans un fichier du programme ni dans l'extension |
| Tesseract | Lecture des PDF scannés (OCR). Les données de langue sont dans `tessdata\` |
| Git | Nécessaire au skill du convertisseur |
| LibreOffice | Nécessaire seulement pour convertir des PowerPoint |
| Obsidian | Un vault. Le programme écrit uniquement dans le dossier `SmartExplorer` de ce vault |

**Réglages (`config.json` dans `%LOCALAPPDATA%\SmartExplorerOBS`) :**
- `vault` et `dossier_depot` désignent le vault et le dossier `SmartExplorer`.
- `arrivee` désigne `Documents\Obsidian-Arrivée`, où la conversion travaille, hors du vault.
- `exclusions_cours` liste les dossiers du vault qui ne sont pas des cours, par exemple `PASS`.
- `modele` impose un modèle pour la conversion. Sans valeur, c'est le modèle par défaut de Claude Code.
- `modele_resume` choisit le modèle du résumé : `sonnet` par défaut, `haiku` pour réduire le coût.
- `facturation` vaut `abonnement` ou `api`.

**Mise à jour depuis une version précédente :**
1. Sauvegardez `%LOCALAPPDATA%\SmartExplorerOBS`.
2. Relancez `Installer.cmd`, ou copiez `programme\`, `extension\` et `docs\`.
3. Dans `brave://extensions`, rechargez l'extension avec la flèche circulaire.

Vos documents, `Documents\Obsidian-Arrivée` et le vault ne sont jamais effacés par une mise à jour.

---

## v0.5.0 — Conceptual Vault (chantier 2C) · 24.11.2026

Branche `chantier2c-conceptual-vault`. Elle n'est pas encore fusionnée dans `main`. Elle est installée et en cours d'essai.

**Ce qu'elle apporte :**
- **Une note par notion et par formule nommée**, tous cours confondus. Les notes sont dans `SmartExplorer\Conceptual Vault\Notions\` et `\Formules\`, et la source la plus récente est en haut. Chaque source porte le cours, la séance, la diapositive ou la section, la date, la définition recopiée telle quelle (ou la formule en LaTeX) et un lien vers la leçon. Ce lien suit les renommages, grâce à la propriété `conversion:`.
- **Liens depuis la leçon :** en bas de la leçon, chaque notion et chaque formule nommée reçoit une ligne « → fiche de la notion » ou « → fiche de la formule ».
- **Notions à réunir :** quand deux noms semblent désigner la même notion, un bloc apparaît dans l'onglet *Plan de cours*.
  - « Réunir » fusionne les deux notes : l'autre nom devient un alias, et l'ancienne note devient un renvoi.
  - « Garder séparées » écarte la proposition une fois pour toutes.
- **Index hors du vault :** l'index des notions et formules est dans `Documents\Obsidian-Arrivée\concepts\index.json`. Un index illisible est mis de côté et non effacé. Un verrou empêche deux envois simultanés de se marcher dessus.
- **Placement jamais bloqué :** si le Conceptual Vault échoue, la leçon est placée quand même. La remarque « Conceptual Vault non mis à jour : … » le signale.
- **Texte de l'IA sans lien :** les noms de notions, les sujets et les exemples proposés par l'IA ne créent plus jamais de lien Obsidian involontaire.

**Ce qu'il faut :**
- Rechargez l'extension après l'installation. Aucune nouvelle permission n'est demandée : le manifest reste en 0.2.0.
- Ne modifiez pas les notes du Conceptual Vault à la main. Elles sont régénérées, et seules les notes portant `type: notion-smartexplorer` ou `type: formule-smartexplorer` sont remplacées. Une note personnelle du même nom n'est jamais touchée.

**Limites connues :**
- Quatre cas rares autour du verrou restent ouverts : un retrait simultané d'un verrou périmé, un traitement de plus de 120 s, un fichier bloqué durablement affiché comme « occupé », et l'ordre des définitions dans une même leçon après une réunion. Dans le pire cas, une mise à jour se perd, mais rien n'est abîmé.
- Le premier parcours d'un gros vault synchronisé par OneDrive peut être lent.

**Tests :** essai 32, convertisseur 226, plan 132, reprise 54, résumé 183, squelette 15, progression OK, concepts 147.

---

## v0.4.0 — Parties Formules, Notions et Résumé (chantier 2B) · 23.11.2026

Commit `fda620b` sur `main`.

**Ce qu'elle apporte :**
- **Trois parties en bas de chaque leçon,** ajoutées par `resumer.py` après la conversion :
  - **Formules :** toutes les formules, avec un lien « → dans la leçon ».
  - **Notions :** les notions définies dans un encadré, puis celles que l'IA a relevées, citées mot pour mot avec leur source.
  - **Résumé :** la question traitée, l'idée centrale, le déroulé et les points clés. Chaque point clé porte sa source, vérifiée par script.
- **Carte du menu :** elle affiche « Résumé en cours… », propose « Envoyer sans résumé », et permet de modifier la nature, la séance, la date et les sujets. Les sujets sont séparés par « ; ».
- **Nouvelles propriétés :** `nature`, `seance`, `date_seance` et `sujets`, plus une ligne « Repères ».
- **Suivi du coût :** le coût de chaque résumé figure dans `suivi_resumes.csv` et dans l'historique.

**Ce qu'il faut :** l'installateur ajoute `modele_resume` à `config.json` s'il manque. Il vaut `sonnet` par défaut.

**Essai réel :** le résumé prend 11 s et coûte 0.04 USD avec `sonnet`.

**Limites :** un résumé qui arrive après l'envoi n'est pas ajouté à la note du vault, qui reste en ajout seulement. L'historique l'indique.

---

## v0.3.0 — Formules en LaTeX, notions encadrées, reprise des conversions · 23.11.2026

Commit `1c8f5e4` sur `main`.

**Ce qu'elle apporte :**
- **Formules dans le convertisseur :** en mode diapositive, les formules sont écrites en LaTeX seul, après un contrôle de fidélité par script (`latex_fidele`). Le défaut D39 est corrigé.
- **Notions dans le convertisseur :** elles sont placées dans un encadré.
- **Conversions interrompues :** elles sont détectées, et un bouton **Relancer** apparaît dans le menu.
- **Copie du convertisseur :** la copie installée du skill a été remise à la version de référence 30. L'ancienne copie avait perdu des caractères spéciaux.

**Essai réel :** la séance 10 a été convertie pour 1.90 USD.

**Limites, par choix :** les retraits des diapositives simples restent aplatis, et les formules sur plusieurs lignes ne sont pas alignées.

---

## v0.2.0 — Carte Moodle, option Plan (chantier 1) · 23.11.2026

Commit `1c3cb2f` sur `main`.

**Ce qu'elle apporte :**
- **Onglets du menu :** « Envoyer une leçon », « Plan de cours » et « Historique ».
- **Planifier ce cours :** sur une page Moodle, ce bouton lit la page sans IA et tient une carte du cours, avec son historique, dans `Documents\Obsidian-Arrivée\cours\<cours>\`.
- **Suivi des ressources :** pour chaque ressource, la carte indique si elle a été reçue, placée, ou déjà copiée dans votre partie du vault.
- **Propriété `moodle:` :** elle est posée sur chaque note qui vient d'une ressource Moodle.
- **Mettre à jour :** ce bouton écrit `SmartExplorer\Plan\Moodle — <cours>.md`.
- **Nouveau nom :** le projet s'appelle désormais SmartExplorerOBS. Il s'appelait « Envoyer vers Obsidian ».

**Ce qu'il faut :** l'extension passe en version 0.2.0 et demande la permission `webNavigation`. Brave la fait accepter au rechargement.

**Limites :** les dates des ressources sont lues dans les titres de section. Les fichiers d'un dossier Moodle ne sont connus qu'à sa première ouverture dans Brave.

---

## v0.1.0 — MVP · 22.11.2026

Commit `5b4682e` sur `main`.

**Ce qu'elle apporte :**
- **Extension Brave :** elle envoie le PDF ou la page web ouverte au relais Python local, par native messaging.
- **Conversion :** `claude -p` lance le skill `convertisseur-obsidian`. La conversion écrit seulement dans `Documents\Obsidian-Arrivée\<id>\` et ne connaît pas le chemin du vault.
- **Placer :** ce programme, sans IA et sur votre clic, copie la note et ses pièces jointes dans `SmartExplorer`. Il ajoute toujours et ne remplace jamais.
- **Suivi et signalement :** chaque document est archivé avec sa fiche (état, durée, coût). `suivi.csv` cumule les conversions, et un bouton permet de signaler un défaut.
- **Installation :** un installateur en un double-clic (`Installer.cmd`) et un désinstallateur (`desinstaller.ps1`).

**Limites :** les pages web sont converties sans les contrôles par script du convertisseur PDF.

---

## À venir

- **Chantier 3 :** le plan du cours, avec une note par cours, les thèmes en titres et les leçons dessous.
- **Tests de faisabilité F1 à F15 :** voir `docs/Feuille_de_route.md`.
