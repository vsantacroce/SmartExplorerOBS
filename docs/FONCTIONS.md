# Fiche des fonctions — SmartExplorerMoodle et SmartExplorerOBS

Cette fiche liste tout ce que les deux programmes font, comment on s'en sert, et ce qui les relie. Elle sert à l'utilisateur et à l'assistant qui travaille sur le dépôt.

**Règle de mise à jour** : toute fonction ajoutée, changée ou retirée est reportée ici dans le même commit. `python contrats/verifier.py` échoue si une action du relais ou une commande du plugin Obsidian n'est pas citée dans cette fiche.

État au 11.12.2026 : SmartExplorerMoodle 0.7.0 et SmartExplorerOBS 0.28.0, **en test** sur le coffre `Obsidian_Vault_Test`. Légende : ✅ en service (avant le 08.12) · 🧪 en test, pas encore vérifié à l'écran · 📋 demandé, pas encore fait.

## 1. Les deux programmes

| Programme | Rôle | Où dans le dépôt | Identifiants techniques |
|---|---|---|---|
| **SmartExplorerMoodle** | Extension Brave + programme local (relais) : lit Moodle, convertit les documents, place les notes dans le coffre, tient le plan et les concepts | `extension/` (Brave), `programme/` (Python) | installé dans `%LOCALAPPDATA%\EnvoyerObsidian` ; réglages : `config.json` (`vault`, `arrivee`) |
| **SmartExplorerOBS** | Plugin Obsidian (ex-MagnaTabula / Tabula) : arbre du cours, travail sur les notes, guide des exercices | `tabula/plugin/` (TypeScript), `tabula/skill/` (charte et consignes des agents) | dossier du plugin `magna-tabula` ; fichiers `data.json`, `arbre.json`, `discussions.json` |

Ils ne se parlent pas directement : ils partagent le coffre. Ce que l'un écrit et que l'autre lit est fixé par les contrats de `contrats/` (§ 5).

## 2. SmartExplorerMoodle (Brave)

### Onglet « Envoyer une leçon »
| Fonction | Usage | État |
|---|---|---|
| Convertir la page ou le PDF ouvert | bouton « Convertir cette page » ; la conversion tourne par Claude Code (`convertir.py` + skill) | ✅ |
| Squelette de prise de notes | créé dès la réception d'un PDF : un titre par diapositive | ✅ |
| Contrôle des doublons | avant de convertir, sur chaque note prête et avant de placer : même fichier (empreinte), même adresse Moodle (sans la révision), même ressource Moodle, ou note du vault portant cette adresse ou cette conversion ; conversion refusée avec « Convertir quand même », note prête marquée d'une pastille orange « Déjà dans Obsidian », « Écarter (déjà envoyée) » en bouton principal, confirmation avant un deuxième placement, pas de squelette d'office (`programme/doublons.py`) | 🧪 |
| Atelier des défauts | un document qui annonce un défaut connu, qu'on signale, ou dont on ouvre le rapport est mis de côté dans `<arrivée>-Atelier/<id>/` : `rapport.md` en clair, `fiche.json`, `source/` (PDF), `note/` (note convertie et images) ; `index.json` liste tout (statut « à traiter ») ; réglage `atelier` de `config.json` (`programme/atelier.py`) | 🧪 |
| Annonce d'un défaut connu | une ligne rouge « 🔔 défaut connu — voir » sur la carte ; un clic déplie le détail et le bouton « Ouvrir le rapport » | 🧪 |
| Titres de diapositive | « Titre (Slide N) » : le numéro à la fin, dans le squelette et dans la note convertie ; les anciens « Diapo N — Titre » restent lus ; `migrer_notes.py` passe les notes existantes à la nouvelle écriture | 🧪 |
| Squelette placé d'office | quand le cours est connu, le squelette est placé dans le coffre et ouvert dans Obsidian sans clic, avec le cours, la date et la séance proposés (réglage `squelette_auto` de `config.json`, vrai par défaut) ; cours inconnu ou nom déjà pris : à placer à la main comme avant | 🧪 |
| Bloc « ✍️ Mes notes » vide sous chaque diapositive du squelette | `> [!mes-notes] ✍️ Mes notes` ; on écrit dedans (ou sous le titre, comme avant) | 🧪 |
| Fusion des notes du squelette dans la note complète | au placement : les notes vont sous la même diapositive, dans un encadré `[!mes-notes]` ; rien n'est perdu (« Notes non rattachées ») | ✅, encadré `[!mes-notes]` 🧪 |
| Repères préremplis | à la réception : cours (page Moodle d'origine, sinon cours du jour d'après les dates des sections), date de la séance (date de la section Moodle, sinon date du jour), numéro de séance (lu dans le nom du document) ; modifiables avant l'envoi | 🧪 |
| Placer la note | carte « Prête » : nom, cours, tag, séance, date, sujets, puis « Envoyer » | ✅ |
| Tags d'une note | Cours, Exercice, Syllabus, Annexe, Quiz (+ Squelette posé seul) ; anciennes natures regroupées (cas, corrigé → Exercice ; lecture, article, autre → Annexe) | 🧪 |
| Parties du bas de la leçon | Formules, Notions, Résumé ; alimentent le Conceptual Vault | ✅ |
| Résumé complet | repères, question traitée, idée centrale, déroulé, **résumé par partie** (3 à 6 phrases par partie), noms des concepts et des formules, points clés, liens ; fait par Opus (`modele_resume` de `config.json`) | 🧪 (aucun appel réel encore fait) |
| Signaler un défaut de conversion | formulaire dans le menu | ✅ |

### Onglet « Plan de cours »
| Fonction | Usage | État |
|---|---|---|
| Planifier un cours | sur la page Moodle du cours : « Planifier ce cours » lit la structure ; le bouton devient « Mettre à jour le plan » quand le cours est déjà planifié | ✅, libellé 🧪 |
| Structure Moodle du cours de la page, en haut | sections dans l'ordre de Moodle ; pastilles ● vert dans le coffre, ◐ reçu, ○ à envoyer, · rien à convertir ; clic = ouvrir sur Moodle | 🧪 |
| Pastille rouge « new » | à droite de chaque document apparu sur Moodle depuis la planification précédente, et compteur sur le titre de la section ; disparaît à la planification suivante | 🧪 |
| Autres cours repliés, un bloc par cours | un clic déplie | 🧪 |
| Changer le tag d'une note depuis la structure | liste à droite de chaque document du coffre ; écrit `nature` dans l'en-tête de la note | 🧪 |
| Titre de section complété par le thème | « Topic 3 » → « Topic 3 — La fusion » quand Moodle annonce « Thème : … » | 🧪 |
| Notes générées | « Moodle — <cours> » et « Plan — <cours> » dans `SmartExplorer/Plan/<cours>/`, bouton « Mettre à jour » | ✅ |
| Index caché des documents Moodle | bloc `%%moodle-index` en bas de « Moodle — <cours> » : numéro, adresse, nom de chaque ressource | 🧪 |
| Plan du cours | propositions de l'IA à accepter ou refuser (rattacher une leçon à une partie) | ✅ |
| Notions à réunir | fusion de notions proches du Conceptual Vault | ✅ |

### Onglet « Historique »
Liste des documents placés, réouverture d'une note. ✅

### Actions du relais (messages extension → programme)
`etat`, `envoyer`, `placer`, `placer_squelette`, `ecarter`, `relancer`, `signaler`, `ouvrir`, `cartographier`, `plan_etat`, `plan_decider`, `concepts_decider`, `rattacher`, `mettre_a_jour`, `dossier_fichiers`, `changer_nature` (🧪), `ping`. Liste de référence : `contrats/relais.json`.

### Outils en ligne de commande
| Outil | Usage | État |
|---|---|---|
| `programme/migrer_notes.py <vault>` | met les notes existantes au format courant (`statut` → `status`, encadrés « Mes notes » → `[!mes-notes]`) ; à blanc par défaut, `--appliquer --sauvegarde <dossier hors du coffre>` | 🧪 |
| `contrats/verifier.py` | vérifie que les deux programmes suivent les contrats et que cette fiche est à jour | 🧪 |

## 3. SmartExplorerOBS (Obsidian)

### Panneau « Arbre du cours » — commande `arbre-cours`, icône d'arbre dans le ruban
| Fonction | Usage | État |
|---|---|---|
| Choix du cours et bascule Moodle / Cours | le cours suit la note ouverte | 🧪 |
| Vue Moodle | la structure de Moodle telle quelle (🌐) ; dans chaque section, tout ce que Moodle liste : notes du coffre (disque vert ●) et, en gris, ce qui manque (○ à envoyer, ◐ reçu, 🎯 quiz) ; compteur « notes / total » | 🧪 |
| Remplir une place | glisser une note sur une ligne grise : elle prend la place du document (propriété `moodle`) | 🧪 |
| Ouvrir un document manquant | clic sur une ligne grise : ouvre le document sur Moodle | 🧪 |
| Proposer les correspondances | bouton : compare les noms des notes « Hors Moodle » aux lignes grises, propose des paires à cocher | 🧪 |
| Liste des cours de l'Arbre | un cours par dossier à la racine du coffre (même sans propriété « cours » dans ses notes) ; les écritures différentes d'un même cours sont ramenées à son dossier ; bascule Moodle / Mes thèmes à deux segments avec icône | 🧪 |
| Vue Cours | un dossier par thème (📂) — parties de « Plan — <cours> », sinon sections Moodle sans date, plus « + Thème » — puis Cours non classés, Exercices, Annexes, Quiz, Syllabus, Squelettes, Sans tag | 🧪 |
| Ranger une note | glisser sur une branche (propriétés `section`, `theme`, `nature`) ; glisser sur une note pour l'ordre (`ordre`) | 🧪 |
| Renommer une branche | clic droit sur son titre ; nom d'affichage gardé dans `arbre.json` | 🧪 |
| Icônes par type | cours 📖, exercice 🧮, annexe 📄, quiz 🎯, syllabus 🧭, squelette 🚧, sans tag ❔ | 🧪 |

### Exercices
| Fonction | Usage | État |
|---|---|---|
| Guide de résolution — commande `guide-exercice`, clic droit sur la note | lit l'exercice, les notes de cours du même cours et le document de règles ; pose en bas de la note : demande, données utiles, étapes en arbre (formule + renvoi au cours), points d'attention, non trouvé dans les cours ; aucun résultat chiffré ; aperçu avant écriture | 🧪 (aucun appel réel à l'IA encore fait) |
| En-tête d'un exercice | `nature: exercice`, `demande`, `domaine`, `chapitre` | 🧪 |
| Règles du cours — commande `regles-cours` | crée ou ouvre « Règles — <cours> » à la racine du dossier du cours ; lu à chaque guide | 🧪 |

### Travail sur une note (pastille dans l'éditeur, clic droit, palette)
| Fonction | Commande | État |
|---|---|---|
| Corriger l'orthographe d'une sélection ou d'un bloc, « Tentative Extra » | `corriger` | ✅ ; blocs deux fois plus grands 🧪 |
| Corriger l'orthographe de tout un bloc « ✍️ Mes notes » : bouton « Corriger l'orthographe » dans le titre du bloc (mode édition), ou curseur dans le bloc + commande ; une seule carte pour tout le bloc, l'orthographe seulement | `corriger-mes-notes` | 🧪 |
| Lier les concepts existants | `concepts` | ✅ |
| Repérer les formules, créer les fiches, blocs verts | `formules` | ✅ |
| Mapper les titres de la note sur le plan du cours | `plan-note` | ✅ |
| Prompt libre : une question sur la sélection — toute la note est envoyée, la sélection est mise en évidence, la réponse arrive dans la Discussion (plus de réécriture) | `prompt-libre` | 🧪 |
| Modifier la sélection depuis la Discussion : case « ✏️ Modifier la sélection », puis bouton « Remplacer dans la note » sous la réponse | panneau Discussion | 🧪 |
| Résumer bloc par bloc | `resumer` | ✅ — à retirer (décision du 03.12) |
| Synthèse (note « Synthèse - <note> ») | clic droit sur la note | ✅ |
| Atlas (thèmes, fiches concept, HUB) | clic droit sur le dossier du cours | ✅ |
| Discussion sur les notes : la note ouverte part en entier ; le passage sélectionné dans l'éditeur est mis en évidence (⟪ ⟫) ; bouton « 📋 Copier » qui met la réponse dans un encadré `[!ia]` 🤖 | `discussion`, icône dans le ruban | ✅ ; note entière, sélection et copie 🧪 |
| Un modèle par appel à l'IA | Réglages → Modèles : un choix par agent (correcteur, discussion, guide, synthèse…) | ✅ ; liste complète 🧪 |
| Passage automatique (orthographe → formules → concepts) | réglages | ✅ |
| Fermer les cartes en attente, suggestions orphelines | `fermer-cartes`, `orphelines` | ✅ |

### Mes notes
| Fonction | État |
|---|---|
| Bouton flottant ✍️ dans la marge gauche de l'éditeur : suit la souris, un clic insère un bloc « ✍️ Mes notes » après la ligne survolée et y pose le curseur | 🧪 |

### Affichage
| Fonction | État |
|---|---|
| Logo « arbre et livre » : trois palettes (Obsidian par défaut, Obsidian nuit, Papier + nuit) et deux formes (carré, rond) ; SmartExplorerMoodle : page Réglages (⚙ en bas de la fenêtre, ou clic droit sur l'icône → Options), icônes dans `extension/icones/` fabriquées par `generer.py` ; SmartExplorerOBS : Réglages → Affichage → Logo | 🧪 |
| Étiquette devant le titre des encadrés : « Concept : », « Formule : », « Point clé : » (affichage seulement, la note n'est pas modifiée ; réglage Affichage) | 🧪 |
| Propriétés repliées à l'ouverture d'une note (réglage Affichage) | 🧪 |
| Tout texte en gras surligné en jaune (lecture et édition), sans rien écrire dans les notes | 🧪 |
| Encadré `[!mes-notes]` en orange avec un crayon (`styles.css` du plugin ; extrait `theme/snippets/mes-notes.css` pour un coffre sans le plugin) | 🧪 |
| Thème Primary 2.10.0 figé dans `theme/Primary/` ; nos réglages vont dans notre CSS, jamais dans `theme.css` | ✅ |

## 4. Ce qu'une note contient

### Propriétés de l'en-tête
| Propriété | Sens | Écrite par | Lue par |
|---|---|---|---|
| `type` | `seance`, `document`, `squelette`, `carte-moodle`, `plan-cours`, `regles-cours`, `synthese` | les deux | les deux |
| `cours` | nom du cours (= nom du dossier du cours) | Moodle | les deux |
| `nature` | tag : `cours`, `exercice`, `syllabus`, `annexe`, `quiz`, `squelette` | les deux | les deux |
| `status` | `à traiter`, `traité`, `révisé` (squelette : `notes en cours`) | Moodle | — |
| `moodle` | numéro du document sur Moodle : la note tient la place de ce document | les deux | les deux |
| `seance`, `date_seance`, `sujets` | repères de la leçon | Moodle | OBS (tri) |
| `conversion`, `source`, `url`, `titre`, `date` | origine de la note | Moodle | Moodle |
| `section` | section de la vue Moodle choisie à la main (`—` = hors des sections) | OBS | OBS |
| `theme` | thème de la vue Cours choisi à la main (`—` = non classé) | OBS | OBS |
| `ordre` | rang de la note dans sa branche | OBS | OBS |
| `demande`, `domaine`, `chapitre` | exercice : ce qu'il fait résoudre, type de problème, thème du plan | OBS | OBS |

### Blocs et marques dans le corps
| Élément | Forme | Écrit par |
|---|---|---|
| Encadré de mes notes | `> [!mes-notes] ✍️ Mes notes` | Moodle (squelette, fusion) ; l'utilisateur |
| Parties du bas d'une leçon | `%% smartexplorer:formules %%`, `%% smartexplorer:notions %%`, `%% smartexplorer:resume %%` | Moodle |
| Guide de résolution | entre `%% smartexplorer:guide %%` et `%% fin smartexplorer:guide %%` | OBS |
| Réponse de l'IA collée | `> [!ia] 🤖 Réponse de l'IA · date` | l'utilisateur (bouton Copier de la Discussion) |
| Marque de plan | `%% plan: ID %%` sous un titre | OBS |
| Index des documents Moodle | `%%moodle-index` … `%%` dans « Moodle — <cours> » | Moodle |

### Dossiers du coffre
| Dossier | Contenu |
|---|---|
| `SmartExplorer/` | notes placées, `Archiver/` (squelettes remplacés), `Attachments - <note>/` |
| `SmartExplorer/Plan/<cours>/` | « Moodle — <cours> », « Plan — <cours> » |
| `SmartExplorer/Conceptual Vault/Notions` et `/Formules` | fiches générées par Moodle |
| `<cours>/` | dossier du cours ; « Règles — <cours> » à sa racine |
| `VAULT CONCEPTS/`, `Atlas Synaptique/` | fiches et thèmes d'OBS (Atlas, Formules) — à aligner sur le Conceptual Vault |

## 5. Les contrats (`contrats/`)

| Contrat | Fixe | Version |
|---|---|---|
| `relais.json` | les actions entre l'extension et le programme | 2 |
| `dossiers.json` | où vivent le dépôt, le plan, les notions et les formules | 1 |
| `note.json` | propriétés, tags, encadré « Mes notes », propriétés d'arbre, index Moodle, exercice et guide | 9 |
| `concept.json` | nom et emplacement d'une fiche notion ou formule | 1 |

Modifier un contrat : changer le contrat, `python contrats/verifier.py`, verrouiller avec `--accepter <nom>` (accord du propriétaire), adapter les deux côtés dans le même commit.

Écarts connus (les deux programmes ne sont pas encore alignés) : OBS range concepts et formules dans `VAULT CONCEPTS` ; OBS crée son propre fichier plan `_Tabula — <cours>` ; fiches de formules suffixées « (formule) » ; OBS écrit lui-même des fiches ; Moodle ne connaît pas la marque `%% plan: ID %%`.

## 6. Demandé, pas encore fait (📋)

- Tri du plus récent au plus ancien dans la fenêtre Moodle.
- Squelette allégé : regrouper les diapositives de même titre.
- Plusieurs clés API (Claude, ChatGPT, Mistral) et un modèle par action ; banc de comparaison des modèles.
- Retranscrire une slide depuis le coffre. (Question sur tout le document avec le passage sélectionné : fait dans la Discussion.)
- Fenêtre Moodle : question à Claude sur la page ouverte.
- Révision : `last_reviewed` / `next_review`, page d'accueil Dataview du cours, arbre Canvas du plan, panneau interactif d'aide aux exercices.
- Fusion : charte unique, Atlas aligné sur le Conceptual Vault, plan produit par Moodle seul, « Résumer » retiré d'OBS.
- Installateur : poser SmartExplorerOBS et le thème dans le coffre ; renommer l'identifiant `magna-tabula` avec migration des réglages.
- Ordre des branches de l'arbre modifiable.

## 7. Tests

| Série | Commande | Tourne sur |
|---|---|---|
| Contrats et fiche | `python contrats/verifier.py` | partout |
| Moodle, unitaires | `python tests/essai_mes_notes.py .`, `essai_migration.py`, `essai_tags.py`, `essai_structure.py`, `essai_convertisseur.py`, `essai_concepts.py` | partout |
| Moodle, bout en bout | `python tests/essai.py .`, `essai_squelette.py`, `essai_plan.py`, `essai_plan_cours.py`, `essai_resume.py`, `essai_reprise.py`, `essai_progression.py` | Windows seulement |
| OBS | dans `tabula/plugin` : `npm test`, `npx tsc --noEmit`, `npm run build`, `python outils/verifier_dependances.py` | partout |

Journaux des versions : `CHANGELOG.md` (Moodle) et `tabula/plugin/CHANGELOG.md` (OBS). Plan de fusion et décisions : `tabula/docs/fusion-tabula-smartexplorer.md`. Feuille de route : `docs/superpowers/plans/2026-12-08-feuille-de-route-fusion.md`.
