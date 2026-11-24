# SmartExplorerOBS — version 0.5.0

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
| `CHANGELOG.md` | Journal des versions : contenu, prérequis et limites de chaque version |

Envoie le PDF ou la page web ouverte dans Brave au convertisseur Obsidian (Claude Code), puis place la note dans le dossier `SmartExplorer` du vault, sur un clic.

Chaque leçon placée alimente aussi le Conceptual Vault (`SmartExplorer\Conceptual Vault\`) : une note par notion et par formule nommée, tous cours confondus, générée et en lecture seule (voir `docs/Workflow.md`, § 6 ter).

## Installer

1. Double-cliquez sur `Installer.cmd`. L'installateur :
   - vérifie Python et installe les modules du convertisseur ;
   - propose d'installer Tesseract (OCR des scans), Git, LibreOffice (PowerPoint seulement) et Claude Code s'ils manquent ;
   - trouve votre vault Obsidian ;
   - copie le programme dans `%LOCALAPPDATA%\SmartExplorerOBS` et le relie à Brave.
2. Dans Brave : `brave://extensions` → « Mode développeur » → « Charger l'extension non empaquetée » → collez le chemin affiché (déjà copié).
3. Épinglez l'icône (pièce de puzzle → épingle).

Si Claude Code n'a jamais été utilisé sur cet ordinateur, connectez-le une fois : ouvrez un terminal, tapez `claude`, connectez-vous, puis `/exit`.

## Utiliser

1. Ouvrez un PDF ou une page dans Brave, cliquez l'icône (ou Alt+Maj+O), puis **Convertir cette page**.
2. La conversion tourne en arrière-plan (quelques minutes à plus d'une demi-heure selon le document). Le badge de l'icône indique le nombre de notes prêtes.
3. Rouvrez le menu : corrigez le **nom**, choisissez le **cours**, cliquez **Envoyer**. La note et son dossier `Attachments - <nom>` sont copiés dans `SmartExplorer`, puis la note s'ouvre dans Obsidian.
4. **Parties du bas** : à la fin de chaque leçon convertie, un second programme (`resumer.py`) ajoute trois parties : **Formules** (toutes les formules de la leçon, avec un lien « → dans la leçon »), **Notions** (les notions définies dans un encadré, avec le même lien, puis celles que l'IA a relevées, citées mot pour mot avec leur source, sans lien) et **Résumé** (question traitée, idée centrale, déroulé, points clés et liens ; chaque point clé porte sa source `diapo N` ou `section « titre »`, vérifiée par script). Une notion ajoutée ou un exemple dont la citation est introuvable dans sa source est rejeté ; les exemples vérifiés restent dans la fiche (`contenu`) et ne sont pas écrits dans la note. Le texte de la leçon n'est jamais modifié, sauf une ligne d'ancre `^formule-N` / `^notion-N` sous chaque encadré.
5. **Attendre le résumé** : le résumé arrive quelques minutes après la note. Tant qu'il tourne, la carte affiche « Résumé en cours… », **Envoyer** est grisé et **Envoyer sans résumé** est proposé : la note est alors placée avec Formules et Notions, et la partie Résumé porte « Résumé non attendu ». Quand il est prêt, la carte montre sa question et son idée centrale, avec des champs modifiables : **Nature**, **Séance**, **Date de la séance** (JJ.MM.AAAA) et **Sujets**. À l'envoi, Placer écrit la ligne « Repères » et les propriétés `nature`, `seance`, `date_seance` et `sujets` (le menu l'emporte sur le résumé). Si le résumé échoue ou est interrompu, la carte affiche « Résumé indisponible : <raison> » ; la note reste envoyable et Placer y écrit Formules, Notions et « Résumé indisponible : <raison> » si le résumé n'a pas pu les écrire.
6. Onglet **Historique** (le dernier du menu) : tous les documents placés, avec le coût du résumé (« Résumé : X USD ») ; **Signaler un défaut** à tout moment.

### Planifier un cours Moodle

1. Sur une page de cours Moodle, ouvrez le menu : il s'ouvre sur l'onglet **Plan de cours**. Cliquez **Planifier ce cours**. La première fois, confirmez à quel cours du vault cette page Moodle correspond.
2. Le relais lit la page sans IA et garde une carte du cours (`Documents\Obsidian-Arrivée\cours\<cours>\carte.json`, avec l'historique daté). Pour chaque ressource, il détermine si SmartExplorerOBS l'a reçue, si elle est placée dans le vault, ou si elle est déjà copiée dans votre partie du vault (propriété `source:` ou `moodle:` de la note).
3. Onglet **Plan de cours** : pour chaque cours, les changements depuis la dernière note, les ressources **à envoyer** (bouton **Ouvrir**, puis **Convertir** comme d'habitude : l'extension retient de quelle ressource Moodle vient le PDF, et Placer pose la propriété `moodle: <numéro de la ressource>` sur la note placée) et les ressemblances à rattacher à la main.
4. **Mettre à jour** écrit les notes `<vault>\SmartExplorer\Plan\<cours>\Moodle — <cours>.md` et `Plan — <cours>.md`. Une ancienne note `Plan\Moodle — <cours>.md` posée directement dans `Plan\` est signalée dans le menu : supprimez-la à la main.

### Plan du cours

1. Après **Envoyer**, si la leçon a un cours et un résumé, le programme compare la leçon au plan du cours en arrière-plan (il attend le résumé). Tant qu'il n'existe ni plan ni structure annoncée (syllabus, première séance), le menu affiche « Plan : en attente d'un syllabus ou d'une première séance ».
2. Il propose des changements : ajouter, renommer ou déplacer une partie, marquer une partie faite, rattacher la leçon à une partie, ajouter une séance, signaler une divergence. Chaque proposition cite un extrait de la leçon, vérifié mot pour mot.
3. Dans le bloc **Plan du cours** de l'onglet Plan de cours : **Accepter** ou **Refuser**. Rien n'est appliqué sans clic ; une proposition refusée ne revient jamais. Pour une divergence, choisissez une lecture ou **Ignorer pour l'instant**.
4. **Mettre à jour** écrit la note `Plan — <cours>.md` (parties avec ✅ ⏳ ↪ ✖, séances, changements de structure). Le coût de chaque réconciliation figure dans l'Historique (« Plan : X USD ») et dans `suivi_plans.csv`.

L'extension demande la permission `webNavigation` (version 0.2.0).

## Ce qui écrit où

| Partie | Écrit dans |
|---|---|
| Conversion (Claude Code) | `Documents\Obsidian-Arrivée\<id>\` seulement ; elle ne connaît pas le chemin du vault |
| Placer (sans IA, sur votre clic) | `<vault>\SmartExplorer\` seulement ; ajoute, ne remplace jamais |
| Placer (Mettre à jour) | `<vault>\SmartExplorer\Plan\<cours>\` seulement ; remplace uniquement les notes générées, reconnues à la propriété `type: carte-moodle` (ou `type: plan-cours`, qui marque la note « Plan — <cours> », voir `docs/Workflow.md` § 6 quater) de leur en-tête |
| Résumé (`resumer.py`, après chaque conversion) | `Documents\Obsidian-Arrivée\<id>\` seulement (note et ZIP de la livraison, `travail\`, `fiche.json`) ; n'écrit jamais dans le vault |
| Réconciliation (`reconcilier.py`, après Envoyer) | `Documents\Obsidian-Arrivée\cours\<cours>\` (`plan.json`, `historique\`), la fiche du document et `suivi_plans.csv` ; n'écrit jamais dans le vault ; appelle Claude Code sans outils |
| Relais (Planifier) | `Documents\Obsidian-Arrivée\cours\<cours>\` (`carte.json`, `historique\`, `journal.log`) et `cours\_attente\` (page Moodle en attente du choix du cours) ; lit le vault sans l'écrire |

Chaque document garde son dossier `Documents\Obsidian-Arrivée\<id>\` : source, travail, livraison, `fiche.json` (état, durée, coût, défauts signalés). `suivi.csv` liste durée et coût de chaque conversion ; `suivi_resumes.csv` (id ; date ; etat ; duree_s ; cout_usd ; tokens_entree ; tokens_sortie ; appels) fait de même pour chaque résumé ; `journal\` garde envois, conversions, placements et signalements.

## Limites connues du MVP

- Pages web : conversion par Claude selon les règles de la charte, sans les contrôles par script du convertisseur PDF (branche « page web » du skill à construire).
- Carte Moodle : les dates des ressources sont lues dans les titres de section ; les fichiers d'un dossier Moodle ne sont connus qu'à sa première ouverture dans Brave.
- Le coût affiché est l'équivalent au tarif de l'API indiqué par Claude Code.
- La conversion tourne avec le modèle par défaut de Claude Code ; `modele` dans `config.json` permet d'en imposer un.
- Résumé : un résumé qui arrive après l'envoi de la note n'est pas ajouté à la note du vault (le vault reste en ajout seulement) ; l'historique indique « résumé arrivé après l'envoi ». Un résumé interrompu (programme arrêté) est marqué en erreur ; la note est placée avec Formules, Notions et « Résumé indisponible ».
- Le résumé utilise le modèle `modele_resume` de `config.json` (`"sonnet"` par défaut ; `"haiku"` si le coût par leçon dépasse 0.15 USD). L'installateur l'ajoute s'il manque et ne remplace jamais une valeur existante.
- Plan du cours : la réconciliation ne démarre qu'à partir d'un syllabus ou d'une première séance qui annonce la structure ; ses propositions dépendent de la qualité du résumé. Elle utilise le modèle `modele_plan` de `config.json` (à défaut `modele`). Un plan pris par une autre décision affiche « Plan du cours occupé : réessayez ». Les notes du chantier 1 à la racine de `Plan\` ne sont plus mises à jour et sont à supprimer à la main.
- Tests de fiabilité F1 à F15 : voir `docs\Feuille_de_route.md` (prévus après le MVP).

## Désinstaller

`desinstaller.ps1` retire la liaison avec Brave et, si vous le confirmez, le programme. Vos documents et le vault ne sont jamais touchés.
