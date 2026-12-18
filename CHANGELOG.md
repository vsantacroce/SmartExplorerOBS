# Journal des versions — SmartExplorerOBS

Chaque version porte une étiquette Git (`v0.1.0`, `v0.2.0`…), visible sur GitHub dans l'onglet *Tags*. Pour chaque version : ce qu'elle apporte, ce qu'il faut pour la faire marcher, et ce qui reste limité.

Depuis la 0.7.0, la version de l'extension (champ `version` de `extension/manifest.json`) suit le numéro de version du programme SmartExplorerMoodle (décision du 16.12.2026) : Brave affiche le même numéro que ce journal.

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

## v0.7.4 — Plugin Ingot livré avec le paquet · 18.12.2026 (en test)

- **Classeurs Excel dans Obsidian** : le plugin tiers Ingot 0.2.0 (MIT, `tiers/ingot/`) est livré avec le paquet. Il ouvre
  les `.xlsx` dans Obsidian, calcule les formules et trace d'où vient chaque chiffre. Les Excel des cours restent tels
  quels dans le vault, sans conversion.
- **Installateur** : étape « 8 bis » qui propose de copier Ingot dans `.obsidian\plugins\ingot` du vault et de l'activer.
- **Provenance et revue** : `tiers/ingot/PROVENANCE.md` (version, licence, revue du code, mise à jour) ; empreintes des
  fichiers contrôlées par `tests/essai_tiers.py`.

## v0.7.3 — Banc de cours (mode débogage) · 17.12.2026 (en test)

- Copie complète d'un cours Moodle pour les bancs d'essai : page du cours ouverte avec `#smx-banc` → boutons
  « Télécharger le cours pour le banc » et « Convertir la copie (mode test) » ; rien n'est ajouté à une page ordinaire.
- Copie datée dans `Documents\Banc cours\<cours>\` : fichiers par section, `structure.json`, `manifeste.json`
  (identifiant Moodle, taille, empreinte, statut). Conversion de test avec `config.test.json` (vault de test obligatoire,
  arrivée à part), 3 conversions à la fois au plus, estimation du coût avant confirmation.
- Relais : actions `banc_plan`, `banc_element`, `banc_fin`, `banc_convertir` (contrat relais v4).

## v0.7.0 — Encadré « ✍️ Mes notes » et propriété `status` · 11.12.2026 (en test, pas encore étiquetée)

- **Squelette** : un bloc `> [!mes-notes] ✍️ Mes notes` vide sous chaque diapositive ou page. Les notes écrites dedans, ou sous le titre comme avant, sont reprises.
- **Note complète** : les notes arrivent sous la même diapositive dans un seul encadré `[!mes-notes]` (avant : `[!note]`). Un bloc laissé vide ne crée rien. Le type `mes-notes` se colore avec le plugin Callout Manager.
- **En-tête des notes** : `status` remplace `statut` (mêmes valeurs).
- **`programme/migrer_notes.py`** : met les notes existantes au nouveau format, à blanc par défaut, avec copie des originaux hors du vault.
- **Contrats** (`contrats/`) : quatre contrats entre l'extension, le relais et Tabula, vérifiés par `python contrats/verifier.py`.
- **Plan de cours** : structure Moodle du cours de la page en haut (pastilles ✓ ● ○ ·, clic = ouvrir sur Moodle), autres cours repliés ; pastille rouge « new » sur ce qui est apparu depuis la planification précédente ; titre de section complété par le thème annoncé (« Topic 3 — La fusion ») ; index caché des documents dans la note « Moodle — <cours> ».
- **Tags** : Cours, Exercice, Syllabus, Annexe, Quiz, Squelette (`programme/tags.py`) ; changement du tag depuis la structure (action `changer_nature`), écrit dans l'en-tête de la note.
- **Plan de la matière (version 1)** : le plan se construit dans Obsidian (SmartExplorerOBS 0.29.0) ; SmartExplorerMoodle ne lance plus la réconciliation du plan après chaque envoi, l'écran des propositions est retiré (action `plan_decider` supprimée), « Mettre à jour » ne réécrit plus la note du plan ; bouton « Ouvrir le plan dans Obsidian ».
- **Champs préremplis pour toutes les notes prêtes**, même reçues avant : cours, séance (« Séance 10 », « Topic 8 », titre de la section Moodle), date de la section Moodle (sinon jour de réception) et tag lu dans le nom (« théorie » → Cours, « Solution » → Exercice, « Plan du cours » → Syllabus), qui passe avant le tag deviné par le résumé. La ressource Moodle est retrouvée par son nom quand l'extension ne l'a pas vue.
- **Note déjà dans Obsidian** : pastille orange « Déjà dans Obsidian » à la place de « Prête à envoyer », la note existante en petit, « Écarter (déjà envoyée) » en bouton principal et « Envoyer quand même » à côté.
- **Contrôle des doublons** (`programme/doublons.py`) : un document déjà envoyé est reconnu par son fichier, son adresse Moodle ou sa ressource Moodle (l'identifiant de conversion change à chaque envoi, il ne suffit pas). La conversion est refusée avec un bouton « Convertir quand même » ; une note prête déjà dans Obsidian est marquée et s'écarte d'un clic ; placer un doublon demande confirmation.
- **Atelier des défauts** (`programme/atelier.py`) : chaque document qui pose problème (défaut connu à la conversion, défaut signalé, rapport ouvert) est copié avec son identifiant dans `<arrivée>-Atelier/<id>/` — rapport en clair, fiche, PDF source, note convertie — et listé dans `index.json`, pour les essais et les réparations futurs.
- **Annonce d'un défaut connu** : une ligne cliquable au lieu du long texte ; le détail et « Ouvrir le rapport » se déplient au clic.
- **Logo « arbre et livre »** pour les deux programmes : trois palettes (Obsidian par défaut, Obsidian nuit, Papier + nuit) et deux formes, au choix dans la nouvelle page Réglages de l'extension (⚙ en bas de la fenêtre) et dans SmartExplorerOBS (Réglages → Affichage). Icônes fabriquées par `extension/icones/generer.py`.
- **« Envoyer une leçon »** : titre du document sur chaque carte, deux groupes (« En cours de conversion », « Prêtes à envoyer dans Obsidian »), bloc « Derniers envoyés » avec l'accès à l'historique.
- **Version de l'extension** alignée sur celle du programme (0.7.0).
- **Fenêtre Brave, direction « Tableau de bord »** : couleurs neutres, compteur « faits / total » et barre d'avancement par cours, compteur par section, pastilles d'état dessinées, tags en couleur, cours repliés avec leur compteur.
- **« Envoyer une leçon » allégée** : tag, séance et date sur une ligne ; « ⚠ valeurs à vérifier » en évidence ; question, idée centrale, sujets, durée et coût repliés dans « Résumé et détails » ; carte de conversion sur trois lignes (étape, %, minutes restantes).
- **Titres de diapositive « Titre (Slide N) »** : le numéro à la fin, dans le squelette et la note convertie (`assemble_slides.py`, `squelette.py`) ; les anciens titres restent lus (`squelette.tete`, `resumer._diapo`) ; `migrer_notes.py` convertit les notes existantes.
- **Structure Moodle** : disque vert ● quand la note est dans le vault, ◐ reçue, ○ à envoyer.
- **Squelette placé d'office** quand le cours est connu (réglage `squelette_auto`), avec cours, date et séance proposés ; ouvert dans Obsidian.
- **Résumé complet** : nouvelle rubrique « Résumé par partie » (consigne du résumé complétée), noms des concepts et des formules ; modèle du résumé par défaut : Opus.
- **Repères préremplis** (`programme/reperes.py`) : cours, date et numéro de séance proposés à la réception, modifiables.
- **Noms** : l'extension et son programme s'appellent SmartExplorerMoodle ; le plugin Obsidian, SmartExplorerOBS.
- **Fiche des fonctions** : `docs/FONCTIONS.md`, tenue à jour par le vérificateur des contrats.
- Essais : `essai_mes_notes.py` (15), `essai_tags.py` (15), `essai_structure.py` (14), `essai_reperes.py` (10), `essai_resume_complet.py` (16), `essai_migration.py` (13), `essai_convertisseur.py` (226), `essai_concepts.py` (147).

## v0.6.1 — Plan du cours : leçon lue en entier · 24.11.2026

**Correction :** la comparaison d'une leçon avec le plan du cours lit maintenant tout le document. Une leçon longue est découpée en morceaux de 60'000 caractères au plus, aux titres de section, comme pour le résumé. Chaque morceau voit les parties déjà proposées par les morceaux précédents et ne les répète pas. Le coût affiché additionne tous les appels.

**Correction :** une fiche ouverte par un autre programme au moment de son écriture (Windows refuse alors le remplacement) est réécrite après un nouvel essai de 5 secondes au plus. La fin d'un résumé n'est plus perdue.

**Ce qu'il faut :** rien, sauf recharger l'extension si elle est ouverte.

---

## v0.6.0 — Plan du cours (chantier 3) · 24.11.2026

**Ce qu'elle apporte :**
- **Plan de chaque cours tenu hors du vault :** il est dans `Documents\Obsidian-Arrivée\cours\<cours>\plan.json`, avec une copie datée à chaque changement. L'IA ne réécrit jamais ce plan : elle ne fait que des propositions.
- **Réconciliation après chaque Envoyer :** pour une leçon qui a un cours et un résumé, un processus en arrière-plan attend le résumé, compare la leçon au plan et propose des opérations : ajouter, renommer ou déplacer une partie, la marquer comme faite, rattacher la leçon, ajouter une séance, signaler une divergence. Chaque proposition porte une justification et un extrait de la leçon, et un script vérifie que l'extrait y figure mot pour mot.
- **Leçons envoyées avant vos décisions :** elles se rattachent aux parties encore en attente, par exemple un syllabus puis la séance 1 avant que vous ayez ouvert le menu.
- **Décisions dans l'onglet Plan de cours :** une carte par proposition, avec les boutons Accepter et Refuser. Une divergence propose trois lectures (sous-point, repoussée, supprimée) et « Ignorer pour l'instant ». Une proposition refusée ne revient jamais, et les propositions qui dépendaient d'une partie refusée deviennent « sans objet ».
- **Note « Plan — <cours> » :** elle contient les parties dans l'ordre, avec leur statut (✅ faite, ⏳ en cours, ↪ repoussée, ✖ supprimée), les séances prévues et faites, les liens vers les leçons (retrouvées par la propriété `conversion:`), un tableau des séances et l'historique des changements de structure.
- **Un dossier par cours :** les notes générées sont maintenant dans `SmartExplorer\Plan\<cours>\` (note Moodle et note du plan). « Mettre à jour » régénère les deux.
- **Sujets du résumé :** ils reprennent les titres du plan du cours quand il existe.
- **Coût :** chaque réconciliation est notée dans `suivi_plans.csv`, et l'Historique affiche « Plan : X USD ».

**Ce qu'il faut :**
- Rechargez l'extension. Aucune nouvelle permission n'est demandée.
- Supprimez à la main l'ancienne note `SmartExplorer\Plan\Moodle — <cours>.md`, placée à la racine de `Plan\`. Le menu la signale.
- Réglage facultatif : `modele_plan` dans `config.json`. Sans lui, c'est `modele` qui est utilisé, puis le modèle par défaut de Claude Code.

**Limites connues :**
- Le plan démarre seulement avec une leçon qui annonce la structure du cours (syllabus ou première séance). Avant, le menu affiche « Plan : en attente d'un syllabus ou d'une première séance ».
- Un dossier de cours dont le nom contient un caractère interdit (`# ^ [ ]`…) n'a pas de plan : renommez le dossier.

**Tests :** essai 32, convertisseur 226, plan 132, reprise 54, résumé 191, squelette 15, progression OK, concepts 147, plan du cours 271.

---

## v0.5.0 — Conceptual Vault (chantier 2C) · 24.11.2026

Fusionnée dans `main`.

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

- **Tests de faisabilité F1 à F15 :** voir `docs/Feuille_de_route.md`.
