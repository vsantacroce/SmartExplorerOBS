# Option « Plan » de SmartExplorerOBS — conception

Date : 22.11.2026. Statut : en relecture, pas encore approuvé.

## 1. Intention

Vincent suit plusieurs cours dont les ressources (diapositives, lectures, liens) sont publiées semaine après semaine sur Moodle. Chaque professeur annonce la structure de son cours à sa manière (syllabus, première ou deuxième séance, rappels « où en sommes-nous » en tête de séance), souvent à plusieurs endroits, et la change parfois en route. Les ressources sont rangées par semaine sur Moodle, mais leur contenu intervient ailleurs dans le cours : à un ou plusieurs endroits, des semaines plus tard, dans d'autres séances.

L'option « Plan » doit donner trois choses, par cours, lisibles dans Obsidian :

1. **La carte Moodle** : tout ce qui est publié sur la page du cours, section par section, et pour chaque ressource si SmartExplorerOBS l'a reçue et si une copie existe dans le vault. C'est la liste de contrôle de ce qui a pu être oublié.
2. **Un résumé par document exporté** : ce que c'est, ce qu'il couvre, où il s'insère dans le plan du cours, avec des étiquettes cohérentes posées en tête de la note.
3. **Le plan du cours** : la structure intellectuelle de la matière, qui part de ce que le professeur annonce, suit ce qui est réellement traité séance après séance, et absorbe les changements de structure sans se perdre.

Le « document ultime » du cours (fusion de tous les supports et ressources) est hors périmètre. Le plan et les résumés en sont la préparation.

## 2. Objectifs, non-objectifs, anti-objectifs

**Objectifs**

- Savoir en un coup d'œil, par cours et par semaine, ce qui est publié, ce qui a été reçu, ce qui est dans le vault, ce qui manque.
- Relancer la cartographie chaque semaine et voir seulement ce qui a changé.
- Obtenir, à chaque export, un résumé et des étiquettes sans action supplémentaire.
- Tenir un plan par cours qui distingue « prévu » et « fait », rattache chaque ressource à sa ou ses parties, et garde l'historique des changements de structure.
- Ne jamais trancher une divergence automatiquement : le programme la détecte, propose une lecture, Vincent décide.

**Non-objectifs**

- Produire le document ultime du cours.
- Télécharger ou convertir automatiquement toutes les ressources d'un cours en lot (version ultérieure possible ; dans cette version, Plan dit quoi envoyer, Vincent ouvre et clique Convertir).
- Écrire dans la partie du vault que Vincent gère lui-même.

**Anti-objectifs** (ce qui ferait de l'outil un échec même s'il fonctionne)

- Un plan réécrit entièrement par l'IA, impossible à vérifier et qui change sans qu'on sache pourquoi.
- Une écriture dans le vault sans clic de Vincent, ou en dehors de `SmartExplorer`.
- Un coût d'IA à chaque relance de la cartographie. La cartographie est gratuite ; seuls le résumé et la réconciliation du plan appellent Claude.
- Une liste de contrôle qui dit « reçu » sur une simple ressemblance de nom.

## 3. Contraintes

- Même architecture que l'existant : extension Brave → relais Python (stdlib) → `claude -p` en arrière-plan → Placer. Fiches JSON dans `Documents\Obsidian-Arrivée`.
- La conversion, le résumé et la réconciliation ne connaissent jamais le chemin du vault.
- Seul Placer écrit dans le vault, sur clic, et seulement sous `SmartExplorer`. Jusqu'ici Placer n'ajoute que des fichiers neufs. Cette conception introduit une exception unique et bornée : les notes générées de `SmartExplorer\Plan\` peuvent être remplacées.
- Vincent ne modifie jamais les notes de `SmartExplorer\Plan\` : elles sont entièrement générées, aucune section manuelle à préserver. Ses propres notes vivent dans sa partie du vault.
- La page Moodle est lue avec la session de Vincent dans Brave (même capture HTML que pour une page web). Aucun identifiant Moodle n'est stocké.
- Moodle UNIL (Moodle 4.x). La structure HTML attendue est décrite au point 6.1 ; le constructeur la vérifie sur une page réelle avant de coder le parseur.
- Faits confirmés par Vincent le 22.11.2026 : une page Moodle = un cours, et toutes les séances d'un cours sont sur cette seule page (pas d'affichage « une section par page »). Un cours du vault correspond donc à exactement une page Moodle. Quand on clique un PDF sur Moodle, soit le PDF s'ouvre tout de suite, soit un onglet intermédiaire s'ouvre puis arrive au PDF.
- Les trois chantiers sont livrés dans l'ordre et chacun est utilisable seul.

## 4. Approches envisagées

**A — le plan est une note Markdown que Claude réécrit.** À chaque export, Claude reçoit la note du plan et le nouveau résumé, et renvoie la note corrigée. Simple à construire, mais une note réécrite en bloc est invérifiable ligne à ligne et rien ne garantit la cohérence des étiquettes. Écartée.

**B — le plan est une donnée structurée, la note est générée.** Le plan vit dans un `plan.json` par cours, hors du vault. Claude ne réécrit jamais le plan : il propose des opérations précises, affichées une par une dans le menu, acceptées ou refusées par Vincent. « Mettre à jour » génère les notes dans `SmartExplorer\Plan\`. Plus long à construire, mais chaque changement est petit, lisible et réversible. **Retenue par Vincent le 22.11.2026.**

**C — étiquettes seules et vue Dataview dans Obsidian.** Gratuit, sans écriture, mais ne représente ni « prévu contre fait », ni les changements de structure, ni la place pour trancher. Écartée.

## 5. Vue d'ensemble

```
Brave : page Moodle du cours ──[Planifier]──▶ relais : cartographier (script, sans IA)
                                                  │  carte.json (par cours), différences depuis la dernière fois
                                                  ▼
Brave : PDF / page ──[Convertir]──▶ conversion ──▶ résumé (claude -p, modèle léger)
                                                  │  resume_contenu.json dans la fiche du document
                                                  ▼
                                        réconciliation (claude -p) ──▶ propositions d'opérations sur plan.json
                                                  │
                        menu, onglet Plan : accepter / refuser chaque proposition, trancher les divergences
                                                  │
                                 [Mettre à jour] ──▶ Placer génère et remplace, dans <vault>\SmartExplorer\Plan\ :
                                                     « Moodle — <cours>.md » et « Plan — <cours>.md »
```

Dossier de travail par cours : `Documents\Obsidian-Arrivée\cours\<slug du cours>\` avec `carte.json`, `plan.json`, `historique\` (une copie datée de chaque carte et de chaque plan), `journal.log`.

Lien entre un cours Moodle et un cours du vault : à la première cartographie, le relais propose un cours du vault (fonction `proposer_cours` existante, sur le nom du cours Moodle), Vincent confirme dans le menu, le choix est écrit dans `carte.json`. Le `slug` est le nom du cours du vault nettoyé (`nettoyer_nom`).

## 6. Chantier 1 — la carte Moodle

### 6.1 Capture et analyse

- Dans l'onglet Envoyer, un bouton **Planifier** apparaît quand l'adresse de l'onglet actif contient `/course/view.php`. Ailleurs il est absent.
- Le clic capture le HTML de la page (mécanisme de capture web existant, images exclues) et l'envoie au relais, action `cartographier`.
- Le relais analyse le HTML en Python stdlib (`html.parser`). Éléments attendus sur Moodle 4 :
  - section : `li.section` (ou `li[data-for="section"]`), identifiant `data-id` ou `id="section-N"`, titre dans `.sectionname` ou `h3`, résumé dans `.summarytext` ;
  - activité : `li.activity` avec `data-id` (course module id, **cmid**, stable), type dans la classe `modtype_<type>` (`resource`, `url`, `folder`, `page`, `assign`, `quiz`, `forum`, `label`, `book`, `lesson`, `hvp`, autres), nom dans `.activityname a` ou `.instancename`, adresse dans le lien `mod/<type>/view.php?id=<cmid>`, dates dans `.activity-dates` (texte brut, par exemple « À rendre : lundi 1 décembre 2025, 23:59 »), description dans `.activity-altcontent` ou `.contentafterlink` ;
  - liens dans les résumés de section et dans les descriptions (adresses `href`), fichiers directs (`pluginfile.php`).
- **Vérifié le 23.11.2026 sur trois pages réelles** fournies par Vincent (`tests\moodle\afi.html`, `controle.html`, `ia.html`, exclues du dépôt par `.gitignore` car l'en-tête contient son profil) :
  - section : `<li id="section-N" class="section course-section …" data-for="section" data-id="…" data-number="N" data-sectionname="…">`, titre aussi dans `<h3 class="sectionname">`. L'attribut `data-sectionname` suffit. La section 0 s'appelle « Généralités » ou est sans titre.
  - activité : `<li class="activity <type> modtype_<type> …" id="module-<cmid>" data-for="cmitem" data-id="<cmid>">` ; lien `<a href="https://moodle.unil.ch/mod/<type>/view.php?id=<cmid>">` avec le nom dans `<span class="instancename">` (suivi d'un `accesshide` « Fichier », « URL », « Dossier » à retirer) ; description dans `.activity-altcontent` / `.activity-description` ; `.resourcelinkdetails` ne donne que la taille (« 5.9 Mo »), pas le type de fichier.
  - types rencontrés : `resource`, `url`, `folder`, `label`, `forum`, `quiz`, `choicegroup`. Un `label` est du texte de section (liens inclus), pas une ressource à envoyer.
  - **aucune `.activity-dates`** sur ces pages : les dates sont dans les **noms de section** (« Mardi 15 septembre 2026 : Introduction », « Session 1 28.09.2026 : Introduction to AI », « Exercise Session - November 9 »). Le parseur extrait une `date_section` par motifs français et anglais (jour mois année, JJ.MM.AAAA, mois jour), sinon `null`.
  - les **dossiers ne sont pas affichés en ligne** (aucun `pluginfile.php` dans la section) : leurs fichiers ne sont connus qu'à l'ouverture de `mod/folder/view.php` par Vincent.
  - l'index latéral `.courseindex-item` répète chaque activité avec son `data-id` : à ignorer, le parseur ne lit que `li[data-for="cmitem"]` à l'intérieur de `li[data-for="section"]`.
  - **toutes les pages ne sont pas organisées par semaine** : « Accounting for Financial Instruments » range par nature (IFRS Texts, Slides, Exercises, Papers/Articles), « Contrôle Stratégique » par séance datée, « IA en CCF » par session numérotée et datée. La carte Moodle reproduit donc les sections telles quelles, sans supposer une semaine ; c'est le plan (chantier 3) qui porte la notion de séance.
- Si la page ne contient aucune section ou aucune activité, le relais répond une erreur lisible : « Cette page ne ressemble pas à une page de cours Moodle. »

### 6.2 `carte.json`

```json
{
  "cours_moodle": {"id": 12345, "nom": "Fiscalité des entreprises", "url": "https://moodle.unil.ch/course/view.php?id=12345"},
  "cours_vault": "MAS1_Séminaire de restructuration",
  "derniere_carte": "2026-11-22T10:15:00",
  "sections": [{"id": "503888", "ordre": 1, "titre": "Session 1 28.09.2026 : Introduction to AI", "date_section": "28.09.2026", "resume": "...", "liens": ["https://..."]}],
  "ressources": {
    "98765": {
      "cmid": 98765, "type": "resource", "nom": "Slides séance 1", "url": "https://moodle.unil.ch/mod/resource/view.php?id=98765",
      "section": "s-1", "dates": ["Ouvert le : 15 septembre 2025"], "description": "",
      "premiere_vue": "2026-09-16T...", "derniere_vue": "2026-11-22T...", "disparue_le": null,
      "etat": {"recu": "20261118-143012-ab12", "place": "SmartExplorer/Slides séance 1.md", "copie_vault": null}
    }
  },
  "differences": [{"date": "2026-11-22T...", "type": "nouvelle|disparue|deplacee|renommee|date_changee", "cmid": 98765, "detail": "..."}]
}
```

- La clé d'une ressource est son **cmid**. Une ressource qui n'apparaît plus est marquée `disparue_le`, jamais effacée.
- Les différences sont calculées par rapport à la carte précédente et conservées ; l'historique garde chaque carte datée.

### 6.3 État de chaque ressource (liste de contrôle)

Trois niveaux, calculés par le relais sans IA, à chaque cartographie et à chaque ouverture de l'onglet Plan :

1. **reçue** : une fiche de document porte le même `cmid` (voir 6.5) ou la même adresse source (`fiche.source.url`, déjà enregistrée pour les PDF et pages).
2. **placée** : cette fiche est à l'état `place` ; le chemin de la note placée est connu.
3. **copie dans le vault** (branche de Vincent) : une note du vault, hors `SmartExplorer`, porte la propriété `source:` égale à l'adresse Moodle de la ressource, ou la propriété `moodle: <cmid>`. Le relais lit seulement l'en-tête YAML des notes du vault (lecture seule, cache indexé par date de modification). Une ressemblance de nom sans propriété n'est jamais comptée ; elle est seulement proposée en gris : « ressemble à : <note> ».

### 6.4 Note générée « Moodle — <cours>.md »

```
---
type: carte-moodle
cours: "MAS1_Séminaire de restructuration"
source: "https://moodle.unil.ch/course/view.php?id=12345"
mise_a_jour: "22.11.2026 10:15"
---
# Moodle — MAS1 Séminaire de restructuration

> 14 ressources · 11 reçues · 9 placées · **3 à envoyer**

## À envoyer
- [ ] [Lecture obligatoire chap. 4](https://moodle.unil.ch/mod/resource/view.php?id=98770) — Semaine 5, PDF
- [ ] ...

## Semaine 1 — Introduction
- [x] Slides séance 1 → [[Slides séance 1]] · placée le 18.11.2026
- [x] Syllabus → [[Syllabus Fiscalité]] · copie dans le vault
- [ ] Vidéo d'introduction — lien externe, non convertible

## Semaine 2 — ...

## Changements depuis la dernière carte (15.11.2026)
- Nouvelle : « Corrigé exercice 3 » en Semaine 4
- Déplacée : « TVA » de Semaine 6 à Semaine 9
```

Les types non convertibles (`forum`, `quiz`, `assign` sans fichier, `url` externe) sont listés avec leur nature et jamais comptés dans « à envoyer » ; les devoirs gardent leur date de rendu en clair.

### 6.5 Lien entre un export et une ressource Moodle

- Quand Vincent clique **Convertir** sur un PDF ou une page ouverte depuis Moodle, l'extension transmet l'adresse de la page d'origine (déjà le cas) et, si elle le connaît, le `cmid`. Le relais l'écrit dans la fiche : `fiche.moodle = {"cmid": ..., "cours": <slug>}`.
- Comment l'extension connaît le `cmid` (choix du concepteur, après la réponse de Vincent : le PDF s'ouvre soit directement, soit après un onglet intermédiaire) : `fond.js` écoute les navigations (permission `webNavigation`, événement `onBeforeNavigate`, qui voit l'adresse `mod/<type>/view.php?id=<cmid>` même quand Moodle redirige aussitôt vers le fichier `pluginfile.php`). Il tient une table onglet → dernier `cmid` vu dans `chrome.storage.session` (survit au redémarrage du service worker). Un onglet ouvert depuis un autre hérite du `cmid` de son ouvreur (`openerTabId`). Le bouton **Ouvrir** de l'onglet Plan écrit lui-même le `cmid` de l'onglet qu'il crée. Si aucun `cmid` n'est connu, la fiche n'en a pas et le rattachement manuel du dernier alinéa s'applique.
- Pour un **dossier Moodle** (`folder`, un `cmid` pour plusieurs fichiers), la ressource garde une liste de fichiers (nom et adresse `pluginfile.php`, lus dans la section si le dossier est affiché en ligne, sinon à la première ouverture de `mod/folder/view.php` par Vincent, captée par le même écouteur) et `etat.recu` devient une liste de fiches, une par fichier reçu, rapprochées par nom de fichier source. Le dossier est « complet » quand tous ses fichiers connus sont reçus ; la note « Moodle — » liste les fichiers du dossier en sous-points. Choix du concepteur.
- Placer pose la propriété `moodle: <cmid>` sur la note placée, en plus de `cours`, `conversion`, `titre`, `url`.
- Depuis l'onglet Plan, chaque ressource « à envoyer » a un bouton **Ouvrir** qui ouvre son adresse Moodle dans un nouvel onglet ; Vincent clique ensuite Convertir normalement. Le `cmid` suit.
- Pour les fichiers déjà convertis avant cette version (sans `cmid`), l'onglet Plan propose un rattachement manuel : « Cette ressource correspond à … » avec la liste des notes placées du même cours.

### 6.6 Menu, onglet Plan (partie chantier 1)

- Liste des cours cartographiés, avec pour chacun : date de la dernière carte, compteurs (reçues / placées / à envoyer), bouton **Mettre à jour** actif si la note générée est plus ancienne que la carte ou le plan.
- Détail d'un cours : les différences depuis la dernière mise à jour, puis la liste « À envoyer » avec boutons **Ouvrir**.
- **Mettre à jour** envoie l'action `mettre_a_jour` au relais : Placer génère les notes dans un dossier temporaire hors du vault, puis les remplace d'un coup dans `<vault>\SmartExplorer\Plan\` (`os.replace`). Le journal note chaque mise à jour. Si `SmartExplorer\Plan\` n'existe pas, Placer le crée.

### 6.7 Règle de remplacement de Placer

Placer accepte de **remplacer** un fichier seulement si : le chemin est sous `<vault>\SmartExplorer\Plan\`, le nom est exactement « Moodle — <cours>.md » ou « Plan — <cours>.md » pour un cours connu, et le fichier existant porte la propriété `type: carte-moodle` ou `type: plan-cours` (un fichier étranger n'est jamais écrasé ; dans ce cas Placer refuse avec un message). Toute autre écriture reste en mode « ajout seulement ».

## 7. Chantier 2 — les parties Formules, Notions et Résumé, et le Conceptual Vault

Section réécrite le 23.11.2026 après les décisions de Vincent. Elle remplace l'ancienne idée d'un résumé seulement posé en propriétés.

### 7.0 Décisions de Vincent (23.11.2026)

1. Chaque leçon convertie reçoit **en bas de son texte trois parties, dans cet ordre : Formules, Notions, Résumé**, avec un format fixe qu'un script peut retrouver.
2. Le résumé est **dans la note de la leçon**, pas dans une note séparée. Le bouton Envoyer attend donc qu'il soit prêt ; un second bouton « Envoyer sans résumé » reste disponible.
3. Standards repris de la charte du convertisseur (`programme/skill/charte.yaml`, `agents/formules.md`) : formule = encadré `> [!success] <nom>` en LaTeX `$$…$$`, sans simplification ni réordonnancement ; notion = encadré `> [!info] <nom>` ; **le nom d'une formule n'est donné que s'il est écrit dans le document de la leçon**, sinon l'encadré s'appelle « Formule ».
4. Règle d'origine (reprise du skill write-notes) : tout élément produit par l'IA cite sa diapositive ou sa page, et un script vérifie qu'il figure bien dans la leçon. Rien n'est inventé.
5. En parallèle, chaque leçon alimente un **réseau de concepts** dans `SmartExplorer\Conceptual Vault\` : une note par notion, une note par formule nommée.
6. **Une seule note par notion**, tous cours confondus. Chaque nouvelle leçon ajoute son bloc **en haut** de la note (le plus récent en premier), avec cours, séance, diapositive et date. Les définitions différentes restent côte à côte, sans fusion ni réécriture par l'IA.
7. Deux noms pour la même idée (« WACC » et « coût moyen pondéré du capital ») : SmartExplorerOBS propose de les réunir, Vincent accepte ou refuse dans le menu ; accepté, l'autre nom devient un alias Obsidian.

### 7.1 Format des trois parties en bas de chaque leçon

Chaque partie commence par une marque invisible dans Obsidian, qui permet au script de la retrouver même si du texte est ajouté autour :

```
%% smartexplorer:formules %%
## Formules
> [!success] WACC — diapo 12
> $$WACC = \frac{E}{V}\,r_E + \frac{D}{V}\,r_D\,(1-t)$$
> [[#^formule-1|→ dans la leçon]]

%% smartexplorer:notions %%
## Notions
> [!info] Coût du capital — diapo 8
> Définition telle qu'écrite dans le document.
> [[#^notion-1|→ dans la leçon]]

%% smartexplorer:resume %%
## Résumé
> [!abstract] Résumé de la leçon
> **Repères :** cours, séance n°, date, nature
> **Question traitée :** la problématique, en une ou deux phrases
> **Idée centrale :** la thèse ou le message principal
> **Déroulé :** les parties de la leçon dans l'ordre, une ligne chacune
> **Points clés :** 3 à 7 affirmations, chacune avec sa diapo ou sa page
> **Liens :** renvois à d'autres séances, lectures ou chapitres cités
```

- Les ancres `^formule-N` et `^notion-N` sont posées par le script sur les encadrés d'origine, dans le corps de la leçon.
- Une partie sans contenu est écrite quand même, avec « Aucune formule dans cette leçon. » ou « Aucune notion définie dans cette leçon. ».
- Le numéro de diapositive ou de page vient du titre de diapositive ou de page le plus proche au-dessus de l'élément (le convertisseur les écrit déjà).

### 7.2 Qui remplit quoi

1. **Formules — script seul.** Recopie, dans l'ordre, chaque encadré `[!success]` du corps de la leçon : titre, LaTeX identique, diapositive. L'IA n'intervient pas.
2. **Notions — script, puis IA vérifiée.** Le script recopie d'abord les encadrés `[!info]` du corps. L'IA propose ensuite les notions **définies dans le texte** sans encadré, chacune avec `{nom, definition, diapo}` où `definition` est une citation exacte. Le script garde une proposition seulement si la citation figure mot pour mot (espaces normalisés) dans la leçon, à la diapositive annoncée ; sinon elle est écartée et notée au journal.
3. **Résumé — IA, structure fixe.** Les six rubriques ci-dessus, dans cet ordre. Chaque point clé porte un numéro de diapositive que le script vérifie (diapositive existante dans la leçon) ; un point sans diapositive valide est retiré.

Le résultat de l'IA est écrit dans `<arrivee>\<id>\travail\resume_contenu.json` :

```json
{
  "nature": "cours|syllabus|lecture|cas|exercice|corrige|article|autre",
  "reperes": {"seance": 3, "date": "06.10.2026"},
  "question": "…", "idee_centrale": "…",
  "deroule": ["Partie 1 …", "Partie 2 …"],
  "points_cles": [{"texte": "…", "diapo": 12}],
  "liens": ["renvoie aux slides de la séance 1"],
  "notions": [{"nom": "Création de valeur", "definition": "citation exacte", "diapo": 5, "exemples": [{"texte": "citation exacte", "diapo": 6}]}],
  "synonymes_proposes": [{"nom": "WACC", "meme_que": "Coût moyen pondéré du capital", "indice": "diapo 12"}],
  "sujets": [{"titre": "…", "connu": true}],
  "structure_annoncee": [], "position": "", "divergences": []
}
```

Les quatre derniers champs servent au chantier 3 (plan du cours) : `sujets` réutilise d'abord le vocabulaire de `plan.json` du cours quand il existe ; `structure_annoncee` et `position` ne sont remplis que si la leçon annonce un plan ou un « où en sommes-nous ».

### 7.3 Déroulement

- À la fin d'une conversion réussie, dans le même processus détaché : le script écrit tout de suite les parties Formules et Notions (encadrés) dans la note de `livraison\`, marque la fiche `prete` avec `contenu_etat = "en_cours"`, puis appelle l'IA (`claude -p` sans outils, modèle `config.modele_resume`, par défaut `sonnet`, texte de la note sans en-tête ni images, tronqué à 60'000 caractères avec mention).
- À l'arrivée de la réponse : vérifications de 7.2, ajout des notions vérifiées, écriture de la partie Résumé, `contenu_etat = "pret"`. Tout se passe dans le dossier d'arrivée, jamais dans le vault.
- En cas d'échec de l'IA : `contenu_etat = "erreur"`, la partie Résumé contient « Résumé indisponible : <raison courte> », les parties Formules et Notions restent. La note reste prête.
- Menu, carte prête : « Résumé en cours… » et bouton Envoyer inactif tant que `contenu_etat = "en_cours"` ; bouton « Envoyer sans résumé » toujours actif (la partie Résumé contient alors « Résumé non attendu »). Un résumé arrivé après un envoi n'est jamais ajouté à la note placée (ajout seulement).
- Coût et durée de chaque résumé : `<arrivee>\suivi_resumes.csv`, et dans l'Historique à côté du coût de conversion.

### 7.4 Propriétés posées par Placer

En plus des propriétés existantes : `nature`, `seance`, `date_seance`, `sujets` (liste YAML), `moodle` (déjà fait au chantier 1). Vincent peut corriger `nature`, `seance` et `sujets` dans la carte prête avant d'envoyer. Le texte du résumé n'est pas une propriété : il est dans la partie Résumé.

### 7.5 Le Conceptual Vault

```
SmartExplorer\Conceptual Vault\
  Notions\<nom de la notion>.md
  Formules\<nom de la formule>.md      (formules nommées seulement)
```

- **Source de vérité hors du vault** : `<arrivee>\concepts\index.json`, une entrée par notion et par formule : `{nom, alias[], sources: [{conversion, cours, seance, diapo, date, definition|latex, exemples[]}]}`. Les notes du vault sont **générées** à partir de cet index.
- **Note de notion** : en-tête `type: notion-smartexplorer`, `aliases: […]` ; puis un bloc par source, **le plus récent en haut** : titre `## <cours> — Séance N, diapo D · JJ.MM.AAAA`, encadré `> [!info] Définition` (citation exacte), exemples avec leur diapositive, lien vers la leçon.
- **Note de formule** : en-tête `type: formule-smartexplorer` ; un bloc par source, le plus récent en haut, avec le LaTeX identique et le lien vers la leçon. Une formule sans nom dans le document n'a pas de note : elle reste dans la partie Formules de sa leçon.
- **Même notion** : deux noms identiques après normalisation (casse et espaces ; accents conservés) sont la même notion. Les synonymes ne sont réunis qu'avec l'accord de Vincent (7.0, point 7) ; une proposition refusée n'est pas reproposée.
- **Liens** : vers la leçon, retrouvée par sa propriété `conversion:` dans tout le vault pour suivre les renommages et déplacements (décision du 23.11.2026) ; depuis la partie Notions d'une leçon vers sa note du Conceptual Vault, par chemin complet pour ne pas tomber sur une note personnelle de même nom.
- **Écriture** : au clic Envoyer, après la leçon, Placer régénère les notes de notions et de formules touchées par cette leçon. Règle de remplacement 6.7 étendue : sous `SmartExplorer\Conceptual Vault\Notions\` et `\Formules\` seulement, et seulement si le fichier existant porte `type: notion-smartexplorer` ou `type: formule-smartexplorer`. Vincent lit ces notes mais n'écrit pas dedans ; ses réflexions vont dans ses propres notes, qui lient vers elles.
- **Menu** : onglet « Plan de cours », bloc « Notions à réunir » avec les synonymes proposés, boutons Réunir / Garder séparées.
- **Plus tard (pas dans ce chantier)** : scinder une notion homonyme (« Valeur » en comptabilité et en stratégie) ; lier une formule à ses notions.

### 7.6 Points tranchés après relecture (23.11.2026)

- **Citer la source.** En mode diapositive, chaque élément cite son numéro de diapositive. En mode document (articles, cas, normes) et pour une page web, la note n'a pas de numéro de page : chaque élément cite le titre de section le plus proche au-dessus. Dans tous les cas, le script vérifie la citation mot pour mot dans la note.
- **Cours et séance.** L'IA rédige le résumé à la conversion, sans cours. La ligne « Repères » (cours, séance, date, nature) est écrite par script au clic Envoyer, avec le cours choisi et les corrections de la carte prête. Le Conceptual Vault est alimenté au clic Envoyer, quand le cours est sûr. Toute conversion reçoit les trois parties, qu'elle soit rattachée à un cours ou non.
- **Documents longs.** Au-delà de 60'000 caractères (normes IFRS de 88 et 354 pages, par exemple), le résumé se fait par grande section (titres de niveau 1), puis une synthèse produit les six rubriques. Les points clés gardent leur section d'origine.
- **Nom remplacé par « Formule ».** Quand le convertisseur a titré un encadré « Formule » alors que la première ligne de l'encadré porte un nom, le script reprend ce nom : c'est le nom écrit dans le document.
- **Deux notions réunies.** L'ancienne note (par exemple `WACC.md`) est réécrite en courte note de renvoi vers la note réunie (`type: notion-smartexplorer`, remplacement autorisé par 7.5). Rien n'est supprimé ; `[[WACC]]` mène toujours au bon endroit.
- **Portée de la règle « aucune fiche concept » du convertisseur** (briefing du 23.11.2026, section 9). Elle vaut pour le texte de la leçon convertie, qui reste recopié tel quel, sans lien vers des concepts. Le Conceptual Vault est une couche de SmartExplorerOBS ajoutée à la demande de Vincent le 23.11.2026 ; les liens vers les concepts n'apparaissent que dans les trois parties du bas.

### 7.7 Prérequis : correction du convertisseur (accord de Vincent du 23.11.2026)

Constat de la relecture : en mode diapositive (18 supports sur 55 cette année, dont tous les cours d'AFI), le convertisseur ne produit aucun encadré `[!success]` ni `[!info]` ; en mode document, il en produit, mais la sortie LaTeX de l'Agent Formules (`latex`, `nom`) est chargée puis ignorée, et l'encadré contient le texte brut. Sans correction, les parties Formules et Notions seraient presque toujours vides. C'est le point ouvert n° 3 du briefing des conversions, accepté par Vincent.

1. **Mode diapositive** : l'Agent Diapo reçoit deux rôles de plus, `formule` (blocs qui forment une formule) et `concept` (blocs qui définissent une notion : encadré « Définition », « X : … », « X désigne … »). Pour chaque `formule`, la zone est recadrée sur l'image de la diapositive et envoyée à l'Agent Formules. `assemble_slides.py` écrit `> [!success] <nom>` avec le LaTeX en `$$…$$` si `lisible`, sinon la capture (règle `doute: capture`) ; et `> [!info] <nom>` autour du texte d'origine du concept, recopié mot pour mot.
2. **Mode document** : `assemble.py` utilise enfin la sortie de l'Agent Formules : LaTeX dans l'encadré `[!success]`, nom de l'agent s'il figure dans le document.
3. **Forme décidée par Vincent le 23.11.2026** : l'encadré d'une formule ne contient que le LaTeX. Le texte d'origine de la formule (souvent des fractions dessinées en tirets, illisibles) est retiré de la note et conservé dans le rapport de conversion. Toutes les lignes d'une même formule sur une diapositive (formule, exemple chiffré, lecture en mots) vont dans un seul encadré. Sécurité : un script vérifie que chaque nombre et chaque mot du LaTeX figurent dans le texte d'origine, et que chaque nombre du texte d'origine figure dans le LaTeX ; sinon la formule est refusée (diapositive : rendu actuel conservé et signalement ; document : capture de la formule). En mode diapositive, l'image entière de la diapositive, déjà en tête de section, montre la formule d'origine. Un encadré de notion, lui, entoure le texte d'origine sans le modifier.
4. **Maintenance du skill** (section « Maintenance du programme » de son SKILL.md) : relire la référence, rebaser, tester sur un vrai support à formules (Vincent fournit un PDF d'AFI), enregistrer un défaut `D39_formules_et_notions_absentes_des_diapositives` dans la charte, publier la copie de référence (artifact « Convertisseur Obsidian fichiers ») avec l'accord de Vincent, puis mettre à jour la copie installée avec SmartExplorerOBS.

### 7.8 Point ouvert : copie du convertisseur installée avec SmartExplorerOBS

Le 23.11.2026, la copie installée était en retard sur la référence (version 30) et abîmée : guillemets typographiques et symboles de puces PowerPoint perdus dans cinq fichiers. Elle a été remplacée par la référence. Comme les conversions de SmartExplorerOBS sautent l'étape « relire la référence » (consigne de `convertir.py`), ce retard peut revenir. À décider plus tard : une vérification de version au lancement, ou une mise à jour faite par Claude Code à la demande de Vincent.

## 8. Chantier 3 — le plan du cours

### 8.1 `plan.json`

```json
{
  "cours_vault": "MAS1_Séminaire de restructuration",
  "parties": [
    {"id": "p1", "ordre": 1, "titre": "Introduction et principes", "parent": null,
     "prevu": [1], "fait": [1, 2], "statut": "fait|en_cours|prevu|repousse|supprime",
     "ressources": [{"ref": "fiche:20261118-143012-ab12", "role": "support|lecture|complement|exercice", "note": "aussi utile en partie 4"}],
     "source_annonce": "fiche:... (syllabus, p. 2)"}
  ],
  "seances": [{"numero": 1, "date": "15.09.2025", "titre": "Introduction", "fiche": "20261118-..."}],
  "journal": [{"date": "15.11.2026", "texte": "« TVA » passe de la séance 6 à la séance 9", "source": "fiche:... (S05, p. 2)", "decision": "acceptée"}],
  "propositions": [ ... opérations en attente, voir 8.2 ... ]
}
```

### 8.2 Réconciliation : propositions d'opérations

- Au clic **Envoyer** (placement), le relais lance en arrière-plan un `claude -p`, action « réconcilier », avec `plan.json` du cours choisi et `resume_contenu.json` de la fiche en entrée (jamais le vault). Si le résumé n'est pas encore arrivé, la réconciliation attend sa fin (même processus détaché, qui enchaîne). Modèle : `config.modele_plan`, par défaut le modèle de conversion (raisonnement nécessaire). Si `plan.json` n'existe pas et que le résumé n'a pas de `structure_annoncee`, la réconciliation est sautée et le menu indique « Plan : en attente d'un syllabus ou d'une première séance ».
- Sortie : une liste d'opérations, chacune avec une justification en une phrase et l'extrait du document qui la fonde :
  - `ajouter_partie {titre, ordre, parent, prevu}`
  - `renommer_partie {id, titre}`
  - `deplacer_partie {id, ordre, parent}`
  - `marquer_fait {id, seance}`
  - `rattacher_ressource {id, ref, role, note}`
  - `ajouter_seance {numero, date, titre, fiche}`
  - `divergence {id, constat, lectures: [{type: "sous_point|repousse|supprime|autre", detail}], lecture_proposee}`
- Rien n'est appliqué automatiquement. Les opérations vont dans `propositions`.

### 8.3 Validation dans le menu

- L'onglet Plan montre, par cours, les propositions en attente, une carte par opération : la phrase en clair (« Rattacher “Code fiscal chap. 3” à la partie 4 (lecture) »), la justification, l'extrait, boutons **Accepter** / **Refuser**. Pour une divergence : les trois lectures en boutons (« Sous-point de la partie 2 », « Repoussée », « Supprimée ») plus « Ignorer pour l'instant ».
- Une opération acceptée est appliquée à `plan.json` par script, et une ligne va au journal avec la décision. Une refusée est archivée avec la mention « refusée » pour que la même ne soit pas reproposée (la réconciliation reçoit la liste des refus récents).
- **Mettre à jour** (le même bouton qu'au chantier 1) régénère les deux notes.

### 8.4 Note générée « Plan — <cours>.md »

**Décision de Vincent du 23.11.2026 — un dossier par cours.** Après l'essai du chantier 1, Vincent veut une arborescence : `SmartExplorer\Plan\<cours>\`, avec à l'intérieur la liste de contrôle Moodle et la note du plan du cours. Le plan suit la structure donnée par le professeur dans ses leçons, pas celle de Moodle : thèmes dans l'ordre, puis leçons par thème. Les thèmes sont des titres dans une seule note (le panneau « Plan » d'Obsidian montre l'arbre), pas des sous-dossiers, pour qu'une réorganisation du professeur ne touche qu'une note. Conséquences pour la construction du chantier 3 :
- les deux notes générées passent de `SmartExplorer\Plan\` à `SmartExplorer\Plan\<cours>\` (règle de remplacement 6.7 adaptée au sous-dossier du cours) ;
- l'ancienne note « Moodle — <cours>.md » à la racine de `Plan\` n'est pas supprimée par Placer (ajout seulement) : le menu signale à Vincent qu'il peut la supprimer à la main ;
- le lien vers chaque leçon est retrouvé par la propriété `conversion:` dans tout le vault, pour rester juste quand Vincent renomme ou déplace une leçon (demande du 23.11.2026, valable aussi pour la carte Moodle).

```
---
type: plan-cours
cours: "MAS1_Séminaire de restructuration"
mise_a_jour: "22.11.2026 10:15"
---
# Plan — MAS1 Séminaire de restructuration

> 7 parties · 3 faites · 1 en cours · 1 repoussée · 2 propositions en attente dans SmartExplorerOBS

## 1. Introduction et principes ✅
> **Prévu :** séance 1. **Fait :** séances 1 et 2.
> **Supports :** [[S01 Introduction]], [[S02 Principes]]
> **Lectures :** [[Code fiscal — chap. 3]] (aussi utile en partie 4)
> **Résumé :** une ligne reprise des résumés des supports.

## 2. Impôt sur le revenu ⏳
> **Prévu :** séances 2 et 3. **Fait :** séance 3, en cours.
> ...

## 6. TVA ↪ repoussée à la séance 9
> ...

## Séances
| N° | Date | Titre | Support | Parties traitées |
|---|---|---|---|---|
| 1 | 15.09.2025 | Introduction | [[S01 Introduction]] | 1 |

## Changements de structure
- 15.11.2026 — « TVA » passe de la séance 6 à la séance 9 (annoncé dans [[S05]], p. 2). Acceptée.
```

Les liens `[[...]]` pointent vers les notes placées (nom de fichier connu de la fiche). Une ressource reçue mais non placée est écrite en texte simple avec « (non placée) » ; une ressource non reçue avec son lien Moodle.

## 9. Sécurité et coût

- Cartographie, liste de contrôle, application des opérations, génération des notes : scripts sans IA, gratuits.
- Résumé : un appel léger par document. Réconciliation : un appel par document ayant un résumé. Les deux sont mesurés (durée, coût) et ajoutés à `suivi.csv` avec leur type (`resume`, `plan`), et affichés dans l'archive à côté du coût de conversion.
- Les trois appels Claude travaillent dans le dossier de la fiche ou du cours sous Obsidian-Arrivée, en lecture-écriture limitée (mêmes garde-fous que la conversion : `--add-dir`, règle « ne lis et n'écris jamais en dehors de … »).
- Le relais ne lit dans le vault que les en-têtes YAML (liste de contrôle), jamais le corps des notes.

## 10. Ordre de livraison et tests

1. **Chantier 1** : parseur Moodle + `carte.json` + état des ressources + note « Moodle — » + onglet Plan (liste, Ouvrir, Mettre à jour) + règle de remplacement de Placer. Tests : parseur sur la page de test, différences entre deux cartes, états reçue/placée/copie, refus de remplacer un fichier étranger, génération de la note.
2. **Chantier 2** : parties Formules / Notions / Résumé en bas de chaque leçon, propriétés, puis Conceptual Vault. Tests : extraction des encadrés par script, rejet d'une citation fausse de l'IA, note de notion à deux sources dans l'ordre, refus d'écraser un fichier sans le bon type.
3. **Chantier 3** : `plan.json`, réconciliation, cartes de propositions, application, note « Plan — ». Tests : application de chaque type d'opération, refus mémorisés, divergence à trois lectures, génération.

Le faux Claude de `tests\` est étendu pour répondre aux trois consignes selon un argument. Chaque chantier se termine par un essai réel sur un cours de Vincent.

## 11. Choix du concepteur à vérifier par Vincent

Ces points n'ont pas été discutés ; ils sont marqués « choix du concepteur » dans le texte.

1. Le `cmid` est capté par un écouteur de navigation (`webNavigation`), avec héritage de l'onglet ouvreur (6.5).
2. Un dossier Moodle est une ressource à plusieurs fichiers, complète quand tous sont reçus (6.5).
3. Le résumé part dès la conversion, avec le vocabulaire du plan seulement si le cours est déjà connu ; la réconciliation ne part qu'au clic Envoyer (7.1, 8.2).
4. Les notes générées sont les seules que Placer peut remplacer, sous condition de nom, de dossier et de propriété `type` (6.7).
5. Sans `plan.json`, la note « Plan — » n'est pas générée et le menu indique « en attente d'un syllabus ou d'une première séance » (8.2).

## 12. Laissé au constructeur

- Sélecteurs HTML exacts après lecture de la page de test ; stratégie de repli si Moodle change de thème (au minimum : liens `mod/*/view.php?id=` et titres de section).
- Formulation finale des trois consignes (`CONSIGNE_RESUME`, `CONSIGNE_PLAN`) dans l'esprit des consignes existantes.
- Choix du modèle léger par défaut pour le résumé, après mesure du coût sur deux documents.
- Mise en page détaillée de l'onglet Plan dans `menu.html` / `menu.css`, dans le style existant.
- Format du cache des en-têtes YAML du vault.
