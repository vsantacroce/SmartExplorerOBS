---
type: document
titre: "Workflow théorique — SmartExplorerOBS"
date: 2026-11-17
version: 2
statut: "à valider après les tests de faisabilité"
---

# Workflow théorique — SmartExplorerOBS

> Ce document décrit le système **cible**, tel qu'il devrait fonctionner une fois construit. Rien n'est encore construit. Chaque élément nouveau est d'abord soumis à un test de faisabilité (voir `Feuille_de_route.md`, phase 0) ; un élément dont le test échoue est revu avant d'être construit.
> Il complète `claude/Pipeline_conversion_Obsidian.md` (la conversion elle-même) et le remplacera en partie au lot 0.
> Version 2 (17.11.2026) : ajout de l'archive, du signalement de défauts, du corpus de tests, du suivi qualité, du suivi durée et coût, et des améliorations de vitesse et de coût.

## 1. Principes

1. **Deux droits séparés.** La conversion (Claude Code + skill `convertisseur-obsidian`) n'a aucun droit sur le vault et n'en connaît pas le chemin. Seul le script **Placer** (Python, sans IA) ajoute des fichiers dans le vault.
2. **Rien n'entre dans le vault sans un clic de Vincent** sur « Envoyer ».
3. **Ajout seulement, et seulement dans `SmartExplorer`**, dossier à la racine du vault, à plat. Aucun fichier existant n'est remplacé, modifié ni supprimé, sauf deux exceptions bornées : les notes générées de `SmartExplorer\Plan\` (§ 6 bis) et les notes du Conceptual Vault, sous `SmartExplorer\Conceptual Vault\Notions\` et `Formules\` (§ 6 ter). Les dossiers de cours ne sont jamais touchés.
4. **Le cours vient uniquement du vault** (liste déroulante, sans saisie libre ; `PASS` exclu). Il est écrit dans la propriété `cours:` de la note.
5. **Tout document converti est archivé**, avec sa source, sa note, les réponses des agents et ses rapports. On peut y revenir des semaines plus tard pour signaler un défaut.
6. **Chaque erreur devient un test.** Un défaut signalé ou détecté entre au registre (`defauts_connus`) **et** au corpus de tests ; aucune correction du programme n'est enregistrée sans que tout le corpus repasse.
7. **Tout se mesure par document** : durée, coût, résultats du contrôle, défauts signalés.
8. **Une seule source pour le programme** : un dossier suivi par Git. Plus de copie de référence à synchroniser.
9. **La conversion garde ses règles** (`charte.yaml`) : texte identique à la source, tableaux et figures en capture, contrôle par script.

## 2. Vue d'ensemble

```mermaid
flowchart TD
    subgraph Brave
        A["PDF ou page web ouvert"] -->|"icône → menu → « Convertir cette page »"| B["① Extension<br/>capture + indices"]
        M["Menu : Notes prêtes · Plan · Historique"]
    end
    B -->|"native messaging"| C["② Relais local (Python)"]
    C -->|"lance en arrière-plan"| D["③ Conversion<br/>claude -p + skill<br/>(aucun accès au vault)"]
    D -->|"note + images + rapports<br/>+ durée et coût"| E[("Arrivée<br/>prêts\\&lt;id&gt;")]
    C -.->|"lecture seule : liste des cours"| V[("Vault<br/>SmartExplorer\\")]
    E --> M
    M -->|"clic « Envoyer »"| G["⑤ Placer (sans IA)"]
    G -->|"ajout seulement"| V
    G --> R[("⑥ Archive<br/>archive\\&lt;id&gt;")]
    M -->|"« Signaler un défaut »<br/>(même des semaines après)"| S["⑦ Signalement"]
    S --> R
    R --> Q["⑧ Boucle qualité<br/>registre des défauts + corpus de tests"]
    Q -->|"correctif testé sur tout le corpus"| P[("Programme<br/>dépôt Git")]
    P --> D
    R --> T["⑨ Tableau de suivi<br/>durée · coût · qualité par document"]
```

## 3. Composants

| # | Composant | Technologie | Droits | Rôle |
|---|---|---|---|---|
| ① | Extension Brave « SmartExplorerOBS » | Manifest V3 (JavaScript) | Onglet actif, téléchargements, native messaging | Capturer PDF ou page web, menu (envoi, notes prêtes, archive, signalement) |
| ② | Relais local | Python, hôte native messaging (registre Windows) | `Obsidian-Arrivée` en écriture ; vault en lecture seule (liste des cours) | Recevoir, lancer la conversion, suivre l'état, mesurer durée et coût |
| ③ | Conversion | `claude -p` + skill, agents à modèle choisi | Dossier de travail uniquement | Produire la note selon la charte |
| ④ | Menu « Notes prêtes » | Partie du menu de l'extension | Aucun droit propre | Corriger nom et cours, déclencher Placer |
| ⑤ | Placer | Python, ~50 lignes, sans IA | Ajout seulement, dans `SmartExplorer` | Retoucher dans Arrivée, vérifier, copier, archiver |
| ⑥ | Archive | Dossiers + index `archive.csv` | Écriture par le relais seulement | Garder tout ce qu'il faut pour revenir sur un document |
| ⑦ | Signalement | Formulaire du menu → relais | Écriture dans l'archive | Enregistrer un défaut constaté en lisant la note |
| ⑧ | Boucle qualité | Corpus + `rejouer_corpus.py` (sans IA) + mesures A/B | Dépôt Git | Transformer chaque défaut en test ; empêcher les régressions |
| ⑨ | Tableau de suivi | `suivi.csv` + page de synthèse générée | Lecture de l'archive | Durée, coût, qualité par document et dans le temps |

## 4. Dossiers

```
Documents\Obsidian-Arrivée\                    (hors du vault)
├── entrants\<id>\        source reçue de Brave
├── travail\<id>\         dossier de travail du skill ($W)
├── prêts\<id>\           note + Attachments + fiche.json + rapports + ZIP
├── archive\<id>\         tout ce qui précède, une fois placé (voir § 9)
├── erreurs\<id>\         conversions en échec, avec journal
├── cours\<cours>\        carte.json (§ 6 bis), plan.json et historique\ (§ 6 quater)
├── archive.csv           index : une ligne par document
├── suivi.csv             mesures : une ligne par document
├── suivi_plans.csv       une ligne par réconciliation du plan (§ 6 quater)
└── journal\              envois.log, conversions.log, placés.log, signalements.log

Programme (dépôt Git, ex. Documents\convertisseur-obsidian\)
├── skill\                SKILL.md, charte.yaml, agents\, scripts\
├── relais\               relais.py, placer.py, hôte native messaging
├── extension\            extension Brave
├── corpus\<cas>\         un cas par défaut connu (§ 11)
└── tests\                rejouer_corpus.py, comparer_modeles.py
```

`<id>` = date, heure et 4 caractères : `20261117-1432-a7f3`. Il est écrit dans la note (propriété `conversion:`), pour retrouver l'archive depuis Obsidian.

## 5. Envoi et conversion

### Étape 1 — Envoi depuis Brave

1. Clic sur l'icône (ou Alt+Maj+O) : le menu s'ouvre avec le type détecté (« PDF » ou « Page web »), le titre, et **Convertir cette page**.
2. **PDF** : téléchargé avec la session de Brave (Moodle compris). **Page web** : HTML complet, URL, titre, images.
3. Indices récoltés pour le nom et le cours : titre de l'onglet, URL, fil d'Ariane ou nom du cours Moodle, nom du fichier.
4. Envoi au relais ; badge « … ».

### Étape 2 — Réception

Le relais vérifie le fichier, crée `fiche.json` (état `reçu`), note l'heure de départ, lance la conversion en processus détaché et rend la main à Brave.

### Étape 3 — Conversion

1. `claude -p` lancé dans `travail\<id>\`, sortie JSON, liste d'outils fermée, aucun chemin du vault fourni.
2. Le skill suit son flux (PDF, diapositives, PPTX, ou nouvelle branche page web), avec les améliorations du § 7.
3. Livraison décompressée dans `prêts\<id>\` + ZIP de secours.
4. Le relais récupère dans la sortie JSON de `claude -p` la **durée**, le **coût** et les **tokens**, et les écrit dans la fiche (§ 10).
5. Fiche → `prête` (ou `erreur`). Badge : nombre de notes prêtes.

### Étape 3 bis — Résumé et parties du bas (chantier 2B)

Après la conversion, `convertir.py` enchaîne `resumer.py` (fiche : `contenu_etat` = `en_cours`).

1. Appel `claude -p` sans outils, `--max-turns 1`, modèle `modele_resume` (défaut `sonnet`), sur le seul texte de la note (sans en-tête ni lignes d'images). Au-delà de 60'000 caractères : un appel par grande section, puis un appel de synthèse.
2. Un script valide la sortie : tout élément produit par l'IA (notion ajoutée, exemple, point clé) doit citer une source existant dans la note et, pour une notion ou un exemple, une citation figurant mot pour mot dans cette source. Un élément rejeté va au journal, jamais dans la note.
3. Le script écrit dans la note de la livraison, après la dernière ligne, trois parties repérées par `%% smartexplorer:formules %%`, `%% smartexplorer:notions %%`, `%% smartexplorer:resume %%`, avec des ancres `^formule-N` / `^notion-N` sous les encadrés d'origine et des liens « → dans la leçon ». Une partie vide s'écrit quand même (« Aucune formule dans cette leçon. »).
4. Fiche : `contenu_etat` = `pret` ou `erreur` (`contenu_erreur`), `mesures_resume`, `contenu`. Une erreur ne bloque jamais la note (« Résumé indisponible : <raison> »). Durée, coût et tokens vont dans `suivi_resumes.csv`. Un résumé interrompu (programme arrêté) est marqué `erreur`. Une note écartée pendant le résumé n'est plus touchée (ni note, ni fiche) ; le coût est quand même noté.
5. Le résumé n'écrit jamais dans le vault.

### Étape 4 — Propositions

| Élément | Proposition | Règle |
|---|---|---|
| Nom | Titre détecté, sinon titre de l'onglet, sinon nom du fichier | Caractères interdits retirés |
| Cours | Indices de Brave comparés à la liste des cours du vault | Proposé seulement si la correspondance est nette |
| Séance | Numéro trouvé dans le titre | Affiché, sans effet pour l'instant |

## 6. Placement

### Étape 5 — Menu « Notes prêtes »

Pour chaque note : nom (modifiable), cours (liste), résumé du contrôle (pages, ⚠ à vérifier, alerte défaut connu), durée et coût, puis le bloc du résumé :

- résumé en cours : « Résumé en cours… », **Envoyer** grisé, bouton **Envoyer sans résumé** proposé ;
- résumé prêt : question traitée et idée centrale, puis les champs modifiables **Nature** (liste), **Séance** (nombre de 1 à 4 chiffres), **Date de la séance** (JJ.MM.AAAA) et **Sujets** (séparés par des points-virgules, car un sujet peut contenir une virgule) ; Nature et Sujets sont préremplis par le résumé ;
- résumé en erreur : « Résumé indisponible : <raison> », **Envoyer** reste possible.

Boutons **Envoyer**, **Aperçu** et **Écarter**. La carte n'est pas reconstruite pendant une saisie ou une action en cours ; le rafraîchissement reporté est fait dès que le focus quitte la zone (un message ok / erreur ne le retient que 30 secondes).

### Étape 6 — Placer (sur clic « Envoyer »)

**A. Retouches dans Arrivée (hors vault)** : propriétés `cours:` et `conversion: <id>` ajoutées, plus `moodle: <cmid>` si le document vient d'une ressource Moodle connue ; si le nom a changé, note, dossier `Attachments - <nom>` et propriété `titre` renommés. Les liens `![[image.png]]` ne changent pas.

**A bis. Résumé (chantier 2B)** : tant que `contenu_etat` est `en_cours`, Placer refuse « Envoyer » (« Le résumé est en cours : attendez-le ou cliquez Envoyer sans résumé. »). « Envoyer sans résumé » place la note avec Formules et Notions et la partie Résumé « Résumé non attendu ». Sinon, Placer complète la ligne « Repères » (cours · séance · date · nature) et pose les propriétés `nature`, `seance`, `date_seance`, `sujets`, d'après les champs du menu (prioritaires) puis le résumé. Un résumé interrompu ou en échec avant d'avoir écrit ses parties (aucune partie Résumé dans la note) : Placer écrit lui-même les ancres, Formules, Notions et « Résumé indisponible : <raison> » (« Résumé non attendu » avec Envoyer sans résumé). Avec un squelette, vos notes sont fusionnées dans le corps de la leçon seulement, au-dessus de la marque Formules ; les parties du bas restent identiques. Un résumé qui arrive après le placement est gardé dans la fiche (`contenu`, marqué `contenu_apres_placement`) mais jamais ajouté à la note du vault.

**B. Vérifications** (une seule échoue → rien n'est copié) : cours présent dans la liste ; destination dans `SmartExplorer` ; aucun doublon de note ou de dossier d'images ; aucun nom d'image déjà présent dans le vault (sinon renommage proposé dans Arrivée, liens mis à jour) ; chaque `![[…]]` pointe vers une image présente.

**C. Copie** : images puis note, relecture des tailles, ligne dans `placés.log`, `prêts\<id>\` → `archive\<id>\`, ouverture de la note dans Obsidian.

## 6 bis. Planifier un cours Moodle

Depuis une page de cours Moodle, **Planifier ce cours** envoie la page au relais, qui l'analyse sans IA (`moodle.py`) et tient une carte par cours (`carte.py`) dans `Documents\Obsidian-Arrivée\cours\<cours>\` : `carte.json`, `historique\` (copies datées), `journal.log` ; la page d'un cours pas encore relié attend dans `cours\_attente\`. Un `carte.json` illisible est mis de côté (`carte.json.illisible-<date>`) et noté au journal. La première fois, Vincent confirme le cours du vault. Pour chaque ressource, le relais calcule un état : reçue par SmartExplorerOBS, placée dans le vault, ou déjà copiée dans la partie personnelle du vault (propriété `source:` ou `moodle:`). L'onglet **Plan de cours** du menu (où se trouve aussi le bouton Planifier) liste les changements, les ressources à envoyer, les ressemblances à rattacher à la main. **Mettre à jour** écrit `SmartExplorer\Plan\<cours>\Moodle — <cours>.md` : seules ces notes, reconnues à la propriété `type: carte-moodle` de leur en-tête (et `Plan — <cours>.md` à `type: plan-cours`, voir § 6 quater), peuvent être remplacées par Placer.

```
Page Moodle ──« Planifier ce cours »──▶ relais (moodle.py, sans IA)
                                           │
                                           ▼
                        cours\<cours>\carte.json (historique daté)
                                           │
                    état par ressource : reçue · placée · déjà dans le vault
                                           │
                       onglet « Plan de cours » : changements · à envoyer · ressemblances
                          │                                    │
              « Ouvrir » ▶ « Convertir » (flux § 5)     « Mettre à jour »
              (la ressource Moodle est mémorisée)                ▼
                                              Placer ▶ SmartExplorer\Plan\<cours>\Moodle — <cours>.md
```

Limites : dates lues dans les titres de section ; fichiers d'un dossier Moodle connus à sa première ouverture dans Brave (permission `webNavigation`).

## 6 ter. Conceptual Vault (chantier 2C)

Le Conceptual Vault rassemble, par notion et par formule, ce que vos leçons en disent, tous cours confondus. Il se trouve dans `<dossier_depot>\Conceptual Vault\` (par défaut `SmartExplorer\Conceptual Vault\`), en deux dossiers : `Notions\` et `Formules\`.

**Une note par notion, une par formule nommée.** Les formules sans nom (« Formule ») n'ont pas de note. Chaque note empile les passages de vos leçons, le plus récent en haut. Un passage porte :

- le cours, la séance, la diapositive ou la section, et la date ;
- la définition mot pour mot (notion) ou la formule en LaTeX (formule) ;
- les exemples cités par la leçon (notions) ;
- un lien vers la leçon, qui suit ses renommages (Placer retrouve la leçon par la propriété `conversion:` de son en-tête).

**Quand.** Placer écrit ces notes au clic « Envoyer », après avoir placé la leçon ; le bouton « Réunir » (ci-dessous) les écrit aussi. Un échec du Conceptual Vault n'empêche jamais le placement : la leçon reste placée, la remarque « Conceptual Vault non mis à jour : <raison> » apparaît dans la carte et l'historique, et l'erreur va au journal `erreurs_concepts`. Dans la leçon, chaque encadré de notion ou de formule nommée reçoit une ligne « → fiche de la notion » ou « → fiche de la formule » qui mène à la note.

**Notes en lecture seule pour vous.** C'est la seconde exception, bornée, à la règle « ajout seulement » (la première : les notes générées du Plan, § 6 bis et § 6 quater), limitée à `Conceptual Vault\Notions\` et `Conceptual Vault\Formules\`. Ces notes sont régénérées à partir de l'index : toute modification à la main serait perdue. Placer ne remplace une note que si son en-tête porte `type: notion-smartexplorer` (notions) ou `type: formule-smartexplorer` (formules). Une note personnelle du même nom, sans cette propriété, n'est jamais remplacée (remarque « non remplacée »). Vos propres réflexions vont dans vos notes, qui pointent vers celles-ci.

**Source de vérité.** `Documents\Obsidian-Arrivée\concepts\index.json`, hors du vault : notions, formules, sources, synonymes proposés et refusés. Un index illisible est mis de côté (`index.json.illisible-<horodatage>`) et un index neuf est commencé. Les notes du vault ne sont pas effacées sur-le-champ, mais une note touchée ensuite (nouvelle leçon, « Réunir ») est régénérée avec les seules sources du nouvel index : ses passages antérieurs ne restent que dans l'index mis de côté. Un index présent mais impossible à ouvrir pour l'instant (fichier verrouillé) n'est jamais mis de côté : rien n'est écrit et la remarque « Conceptual Vault non mis à jour » le signale. Deux placements simultanés, ou un placement et un « Réunir », s'attendent (verrou `concepts\index.lock`) ; après une dizaine de secondes : « Conceptual Vault occupé : réessayez ».

**Notions à réunir.** Quand deux noms semblent désigner la même notion, l'IA le propose et l'onglet **Plan de cours** du menu affiche un bloc « Notions à réunir ». Deux boutons :

- **Réunir** : la notion la mieux fournie en passages garde sa note ; l'autre nom devient un alias (propriété `aliases:`), ses passages passent dans la note retenue et son ancienne note devient une courte note de renvoi. Rien n'est supprimé.
- **Garder séparées** : la paire n'est plus jamais proposée.

```
Envoyer ──▶ Placer place la leçon (liens « → fiche de … »)
              │
              ▼
   concepts.py : index.json ──▶ Conceptual Vault\Notions\<notion>.md
                            └─▶ Conceptual Vault\Formules\<formule>.md
              │
   synonymes proposés ──▶ Plan de cours : « Réunir » · « Garder séparées »
```

## 6 quater. Plan du cours (chantier 3)

Le plan du cours est la structure du cours (parties, séances, ressources) tenue à jour à chaque leçon envoyée. L'IA propose, vous décidez : rien n'est appliqué sans un clic.

**Quand la réconciliation part.** Après **Envoyer**, si la leçon a un cours et un résumé prêt ou en cours, le relais lance en tâche détachée `reconcilier.py` (elle survit à la fermeture du relais ; journal `plan.log` de la fiche). Elle attend d'abord le résumé (45 minutes au plus), puis interroge Claude Code sans outils, avec le modèle `modele_plan` de `config.json` (à défaut `modele`). La leçon est toujours lue en entier : au-delà de 60'000 caractères, elle est découpée en morceaux aux titres de section (comme pour le résumé), un appel par morceau, chaque morceau voyant les parties proposées par les précédents ; le coût additionne tous les appels. Sans résumé utilisable, elle est sautée (« résumé indisponible »). Sans plan et sans structure annoncée par la leçon, elle est sautée aussi : le menu affiche « Plan : en attente d'un syllabus ou d'une première séance » et l'Historique reprend la raison. Un plan se constitue donc à partir d'un syllabus ou d'une première séance qui annonce la structure du cours. Une erreur ne bloque jamais le placement : elle figure dans la fiche (`plan_reconciliation`), le journal `plans` et l'Historique.

**Les sept opérations proposées**, chacune avec une justification et un extrait de la leçon :

- **Ajouter une partie** (titre, place, parent, séances prévues).
- **Renommer une partie.**
- **Déplacer une partie** (nouvelle place ou nouveau parent).
- **Marquer fait** : une partie traitée à une séance, terminée ou seulement commencée.
- **Rattacher une ressource** : la leçon devient support, lecture, complément ou exercice d'une partie.
- **Ajouter une séance** (numéro, date JJ.MM.AAAA, titre).
- **Divergence** : la leçon contredit le plan ; une à trois lectures sont offertes (sous-point d'une partie, repoussée, supprimée, autre).

**Vérification par script.** L'extrait doit figurer mot pour mot dans la leçon (au moins 3 mots), les identifiants doivent exister, au plus 30 opérations par leçon. Une opération qui échoue est rejetée (journal `plans`) et n'atteint jamais le menu. Une proposition déjà en attente ou déjà refusée n'est pas redéposée.

**Décisions** (bloc « Plan du cours — <cours> » de l'onglet Plan de cours) : **Accepter** ou **Refuser** ; pour une divergence, un bouton par lecture et **Ignorer pour l'instant** (rien n'est mémorisé : la divergence pourra revenir). Un refus est mémorisé et la proposition ne revient jamais. Refuser une partie à ajouter écarte aussi les propositions qui en dépendent, notées « sans objet » dans le journal des changements ; de même une proposition dont la partie n'existe plus. Une partie ajoutée doit être acceptée avant les propositions qui s'y rattachent.

**Stockage.** `Documents\Obsidian-Arrivée\cours\<cours>\plan.json` : parties, séances, propositions en attente, refus, journal des changements. Chaque écriture garde une copie datée dans `historique\plan-AAAAMMJJ-HHMMSS.json`. Les modifications passent par un verrou (`plan.lock`) : si le plan est pris plus de 10 secondes, « Plan du cours occupé : réessayez ». Un `plan.json` illisible est mis de côté (`plan.json.illisible-<date>`) et noté au journal du cours.

**Coût.** Chaque réconciliation ajoute une ligne à `Documents\Obsidian-Arrivée\suivi_plans.csv` (id ; date ; état ; durée ; coût USD ; tokens ; propositions ; rejets) et l'Historique affiche « Plan : X USD » (ou « Plan : en cours », ou la raison d'un saut ou d'un échec). Les sujets du résumé d'une leçon reprennent le vocabulaire des parties du plan.

**Notes générées.** **Mettre à jour** écrit deux notes dans `SmartExplorer\Plan\<cours>\` : `Moodle — <cours>.md` (§ 6 bis) et `Plan — <cours>.md`. Seules les notes dont l'en-tête porte `type: carte-moodle` ou `type: plan-cours` peuvent être remplacées ; toute autre note du même nom n'est jamais touchée. Les notes du chantier 1, posées directement dans `Plan\`, ne sont plus mises à jour : le menu signale « Ancienne note à supprimer » ; supprimez-la à la main dans Obsidian. Le menu indique aussi quand une note est en retard sur le plan.

La note « Plan — <cours> » contient :

- un en-tête (`type: plan-cours`, `cours`, `mise_a_jour`) et une ligne de bilan (parties, faites, en cours, repoussées, propositions en attente) ;
- les parties numérotées (1, 1.1…), chacune avec son statut : ✅ faite, ⏳ en cours, ↪ repoussée (avec l'échéance), ✖ supprimée ; puis séances prévues et faites, ressources par rôle (liens vers les leçons placées) et l'idée centrale du support ;
- le tableau **Séances** : N°, date, titre, support, parties traitées ;
- **Changements de structure** : une ligne par décision (date, texte, leçon d'origine, acceptée, refusée, ignorée ou sans objet).

```
Envoyer ──▶ Placer place la leçon
              │  (cours + résumé prêt ou en cours)
              ▼
   reconcilier.py (détaché) : attend le résumé ──▶ Claude Code sans outils
              │                                        │
              │            valider : extrait mot pour mot, ids, max. 30
              ▼
   plan.json (propositions) ──▶ onglet Plan de cours : Accepter · Refuser · Ignorer
              │                                          │
   suivi_plans.csv · Historique « Plan : X USD »         ▼ Mettre à jour
                                          Plan\<cours>\Moodle — … et Plan — …
```

## 7. Améliorations de la conversion

| Amélioration | Principe | Gain attendu | Garde-fou |
|---|---|---|---|
| **Tableaux natifs extraits du PDF** | Dans un PDF natif, les valeurs d'un tableau sont lues dans la couche texte ; l'Agent Images ne fait plus que confirmer la structure. La capture reste dans la note. | Plus d'erreur de lecture de chiffres sur ces tableaux ; moins d'OCR et d'Agent Vérification | Comparaison sur le corpus avec la méthode actuelle |
| **Modèle choisi par agent** | Agents définis comme agents Claude Code nommés, chacun avec son modèle : léger pour le texte natif, la classification décorative et les formules nettes ; plus fort pour scans, manuscrit, tableaux sur image, vérification | Coût en baisse | Adopté agent par agent, seulement si le corpus donne un résultat identique (§ 11) |
| **OCR en parallèle** | Les pages scannées sont lues sur plusieurs cœurs en même temps | Inventaire plus rapide | Sortie identique à l'OCR page par page |
| **Agent Texte sans image quand c'est inutile** | Pages natives : l'image n'est envoyée que si les tailles de police laissent un doute sur les niveaux de titre | Moins d'images lues, coût en baisse | Niveaux de titre identiques sur le corpus |
| **Branche page web** | `inventaire_html.py` produit le même `inventaire.json` que pour un PDF | Pages web converties avec les mêmes règles | Texte de la note identique au texte HTML |

## 8. Archive

Chaque document converti reste consultable, même longtemps après.

**Contenu de `archive\<id>\`** :

| Fichier | Rôle |
|---|---|
| `source.pdf` ou `source.html` + images | Le document tel que reçu |
| `<nom>.md` + `Attachments - <nom>\` | La note telle que livrée |
| `inventaire.json`, `lots\*\sortie.json` | Les zones et les réponses des agents : permettent de **rejouer** l'assemblage sans IA |
| `rapport.json`, `controle.json`, `rejets_final.json` | Les rapports du skill |
| `fiche.json` | Nom, cours, dates, durée, coût, version du programme (commit Git) |
| `signalements.json` | Les défauts signalés par Vincent |

**Index `archive.csv`** : id, date, nom, cours, source (URL), pages, statut, nombre de défauts signalés.

**Dans le menu, onglet « Historique »** (dernier onglet) : liste triée par date, recherche par nom ou cours. Pour chaque document : ouvrir la note dans Obsidian, ouvrir la source, voir le rapport, **Signaler un défaut**.

**Depuis Obsidian** : la propriété `conversion: <id>` de la note donne l'identifiant à chercher dans l'onglet Archive.

## 9. Signalement d'un défaut

1. Dans l'onglet Archive (ou Notes prêtes), clic **Signaler un défaut** sur le document.
2. Formulaire : page ou diapositive concernée ; type (texte manquant, texte en désordre, titre faux, tableau faux, chiffre faux, image manquante, image en trop, autre) ; une phrase de description ; option : coller l'extrait fautif.
3. Le relais écrit le signalement dans `archive\<id>\signalements.json` et dans `journal\signalements.log`. La note du vault n'est pas touchée.
4. Le signalement passe à l'état `à traiter` et entre dans la boucle qualité (§ 11).

## 10. Mesures par document : durée, coût, qualité

**Durée** : de la réception à l'état `prête`, découpée par étape (inventaire, agents, assemblage, contrôle) grâce aux horodatages du relais et du skill.

**Coût** : la sortie JSON de `claude -p` donne le coût de la session et les tokens consommés. Le coût par agent est reconstruit depuis le journal de session de Claude Code (tokens par sous-agent). Avec un abonnement Claude, ce coût est l'équivalent au tarif de l'API : il sert à comparer les documents et les réglages, pas à facturer.

**Qualité** : tirée du contrôle (texte natif identique ou non, zones absentes, valeurs ⚠, défauts connus détectés) et des signalements.

**`suivi.csv`** : une ligne par document : id, date, type (PDF natif, scan, diapositives, page web), pages, zones, durée totale et par étape, coût total et par agent, tokens, résultats du contrôle, défauts signalés, version du programme.

**`suivi_resumes.csv`** : une ligne par résumé terminé : id, date, état (`pret` ou `erreur`), durée (s), coût (USD), tokens d'entrée et de sortie, nombre d'appels. Si le coût dépasse 0.15 USD par leçon, passer `modele_resume` à `haiku`.

**Synthèse** : une page générée depuis `suivi.csv` : coût et durée moyens par page et par type de document, évolution dans le temps, défauts par version du programme. Elle montre si une modification du programme a fait baisser le coût ou monter les défauts.

## 11. Boucle qualité : chaque erreur devient un test

```mermaid
flowchart LR
    A["Défaut signalé (§ 9)<br/>ou détecté (controle.py)"] --> B["Tri : défaut connu ?<br/>sinon nouveau Dxx<br/>(signature + détecteur)"]
    B --> C["Cas ajouté au corpus :<br/>source + inventaire + sorties agents<br/>+ résultat attendu"]
    C --> D["Correctif du script<br/>(branche Git)"]
    D --> E["rejouer_corpus.py<br/>sans IA, tous les cas"]
    E -->|"un cas régresse"| D
    E -->|"tout passe"| F["Fusion Git<br/>+ registre mis à jour"]
```

**Le corpus** (`corpus\<cas>\`) : un cas par défaut connu, en commençant par les documents réels de D1 à D38 encore disponibles. Chaque cas contient la source, l'inventaire, les sorties d'agents enregistrées et le **résultat attendu** (la note correcte, ou au moins la règle à respecter : « le tableau p35 est une seule capture »).

**`rejouer_corpus.py`** : rejoue inventaire, assemblage et contrôle sur tous les cas, **sans IA** (les sorties d'agents sont celles enregistrées). Il compare au résultat attendu et liste les cas qui changent. Durée visée : quelques minutes ; coût : nul.

**`comparer_modeles.py`** : relance un agent donné sur les lots du corpus avec un autre modèle ou une autre consigne, puis compare ses sorties à celles de référence (même structure, même texte, mêmes chiffres) et le coût. Une économie n'est adoptée que si la qualité est identique.

**Règles** :
1. Aucune modification d'un script n'est fusionnée si un cas du corpus régresse.
2. Tout nouveau défaut reçoit un numéro, une signature et, si possible, un détecteur dans `controle.py`.
3. Défauts ouverts à traiter en premier : D1 (correctif partiel), D5 (récidive du 19.10.2026), D30 (sans détecteur).

## 12. Le programme dans Git

- Un seul dossier, suivi par Git : le skill, le relais, l'extension, le corpus et les tests.
- Claude Code charge le skill depuis ce dossier : il n'y a plus de copie de référence à relire avant chaque conversion, ni de procédure de rebasage en sept étapes.
- Chaque conversion enregistre la version du programme (commit) dans sa fiche : on sait toujours quelle version a produit quelle note.
- La copie de référence sur claude.ai peut rester comme sauvegarde, mise à jour depuis Git, mais n'est plus la source.

## 13. Sécurité

| Composant | Lire le vault | Écrire dans le vault | Garde-fou |
|---|---|---|---|
| Extension | Non | Non | Ne parle qu'au relais |
| Relais | Liste des dossiers | Non | Ne transmet jamais le chemin du vault à la conversion |
| Conversion | Non | Non | Ignore le chemin du vault ; règles `deny` ; liste d'outils fermée |
| Placer | Oui (vérifications) | Ajout seulement, dans `SmartExplorer` | Clic obligatoire ; aucun écrasement ; journal |
| Signalement | Non | Non | Écrit seulement dans l'archive |

Limite connue : sous Windows, les règles de Claude Code sont des réglages, pas une protection du système ; le garde-fou principal est que la conversion ignore le chemin du vault.

## 14. Décisions (17.11.2026)

- Déclenchement par un menu sous l'icône de l'extension.
- Dépôt à plat dans `SmartExplorer`, à la racine du vault ; cours dans la propriété `cours:`.
- `PASS` exclu de la liste des cours (archives).
- Archive de tous les documents, avec signalement de défauts à tout moment.
- Toutes les améliorations retenues, chacune soumise d'abord à un test de faisabilité.
