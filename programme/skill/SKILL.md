---
name: convertisseur-obsidian
description: Convertit un PDF (diapositives, scan annoté, cas, texte long) ou un PowerPoint en note Markdown Obsidian + images, livrée en ZIP. À utiliser dès que Vincent donne un PDF ou un PPTX à convertir pour Obsidian.
---

# Convertisseur Obsidian

Transforme un document en **une note Markdown + un dossier d'images**, livrés en ZIP. Le texte est identique à la source (fautes comprises), l'ordre de lecture est respecté, tableaux et schémas sont toujours en capture. Le programme n'écrit jamais dans le vault : Vincent importe le ZIP lui-même.

Les règles vivent dans `charte.yaml` (source unique). Les scripts positionnent et assemblent, les agents lisent et classent. Ne jamais corriger, résumer ni reformuler le contenu.

## 0. Avant de commencer

- **Mode** : `document` par défaut (note nommée d'après le titre du document). Mode `cours` **seulement** si Vincent donne un nom de cours (et un numéro de séance) : note `[Cours] - Cours S[NN].md`.
- Ne pose aucune question si le message ne donne pas de cours : lance en mode document.
- **Support de cours en diapositives** (PPTX, ou PDF de slides d'un cours — pas un paper, une recherche, un cas ni un scan) : conversion **diapositive par diapositive** (étape 2 bis). Tout le reste suit le flux normal, inchangé.
- Crée une liste de tâches (TaskCreate) avec les étapes 1 à 8 ci-dessous (dont 5 bis — mode document seulement — et 7 bis ; 7 ter seulement si une alerte se déclenche), et coche-les au fur et à mesure : c'est le suivi visible de la conversion.

## 1. Installer le skill dans l'espace de travail

Les fichiers du programme ne sont pas dans ce skill : récupère-les dans `$SKILL=~/convertisseur-obsidian/`, en gardant l'arborescence :

```
charte.yaml
agents/texte.md  agents/images.md  agents/formules.md  agents/manuscrit.md  agents/plan.md  agents/verification.md  agents/diapo.md
scripts/inventaire_pdf.py  scripts/inventaire_pptx.py  scripts/preparer_agents.py
scripts/controle_amont.py  scripts/valide_json.py  scripts/plan.py  scripts/assemble.py  scripts/controle.py
scripts/assemble_slides.py
```

**Source A — projet** (si les documents du projet contiennent `claude/skill/charte.yaml`) : lis-les tous en une fois (appels `project_read` en parallèle) et recopie-les à l'identique.

**Source B — copie de référence** (dans tous les autres cas : autre projet, conversation hors projet) : artifact « Convertisseur Obsidian fichiers », https://claude.ai/artifact/AgoSqwb1eLLdecBAgTGBUg. Un seul appel :

- outil Artifact, `action: "read"`, `url` ci-dessus, **sans** `out_dir` (dossier par défaut, aucune autorisation demandée), `paths` = `charte.yaml`, `consignes/texte.md`, `consignes/images.md`, `consignes/formules.md`, `consignes/manuscrit.md`, `consignes/plan.md`, `consignes/verification.md`, `consignes/diapo.md` (7 consignes) et les 9 `scripts/*.py` ci-dessus ;
- copie le dossier indiqué dans le résultat vers `$SKILL`, en renommant `consignes/` en `agents/` (les consignes sont publiées sous `consignes/`, les scripts les attendent dans `agents/`) : `mkdir -p $SKILL && cp -r <dossier>/charte.yaml <dossier>/scripts $SKILL/ && cp -r <dossier>/consignes $SKILL/agents`.

**Cette étape est refaite à chaque conversion, même si `$SKILL` existe déjà** : une autre conversation a pu corriger un script la veille, et une copie locale qui « paraît à jour » ne l'est pas (défaut D36 — un défaut déjà corrigé dans la référence est réapparu sur 229 diapositives, puis recorrigé en double, moins bien). La copie locale n'est jamais présumée à jour : la relire coûte un appel.

Vérifie ensuite : 17 fichiers présents (charte, 7 consignes, 9 scripts) (`find $SKILL -type f | wc -l`). Si les deux sources échouent, dis-le à Vincent en une phrase et arrête-toi.

Dépendances (n'installer que ce qui manque) :

```bash
python3 -c "import pymupdf, pptx, imagehash, cv2, pytesseract, jsonschema, yaml, lxml" 2>/dev/null || \
  pip install --break-system-packages pymupdf python-pptx imagehash opencv-python-headless pytesseract jsonschema pyyaml lxml
which tesseract || sudo apt-get install -y tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng   # scans et contrôle des chiffres
which soffice   || sudo apt-get install -y libreoffice-impress                                # PPTX seulement
```

## 2. Inventaire (script, aucun LLM)

`$W` = dossier de travail neuf (dans le scratchpad), `$F` = fichier reçu (dossier uploads).

```bash
python3 $SKILL/scripts/inventaire_pdf.py  "$F" $W $SKILL/charte.yaml   # PDF
python3 $SKILL/scripts/inventaire_pptx.py "$F" $W $SKILL/charte.yaml   # PPTX
```

Lance ces commandes avec un délai long (outil Bash, `timeout: 600000`) : un scan de 6 pages prend environ 3 minutes, au-delà du délai par défaut de 2 minutes. Même chose pour `controle.py`.

Produit `inventaire.json` (unités, zones `pXX-zNN`, ordre de lecture), `rejets.json` (filigranes, en-têtes, n° de page retirés) et les images des unités. Le résumé imprimé indique pages, pages scannées, zones et retraits.

## 2 bis. Support de cours en diapositives : format par diapositive

```bash
python3 $SKILL/scripts/assemble_slides.py --detecter "$F"     # {"diaporama": true|false}
```

`true` (PPTX, ou PDF dont toutes les pages sont en paysage et produit par PowerPoint/Keynote/Impress/Beamer/Google Slides, ou ≥ 8 pages paysage) **et** le document est un support de cours → mode diapositive. Ce que dit Vincent l'emporte : un paper, une recherche, un cas ou un scan suit le flux normal (étapes 3 à 8) même en paysage ; un cours en slides passe en mode diapositive même si la détection répond `false`.

Mode diapositive (règles dans `charte.yaml` › `diaporama`) — chaque diapositive donne, dans l'ordre : titre de la slide, PNG entier de la slide (jamais découpé), callout replié « Graphiques et tableaux » seulement s'il y en a, puis le texte de la slide recopié mot pour mot (titres, puces, gras). Les plans (plusieurs possibles, n'importe où dans le support) sont détectés au contenu et structurent la note en parties.

1. Inventaire (étape 2), préparation des lots (étape 3), **contrôle amont (étape 3 bis)**.
2. `python3 $SKILL/scripts/assemble_slides.py --lots $W` : ne garde que les lots utiles (images ; texte et manuscrit seulement si des slides sont scannées).
3. Lance ces lots (étape 4), puis `valide_json.py` (étape 5).
4. **Agent Diapo** — `python3 $SKILL/scripts/assemble_slides.py --lots-diapo $W "$F"` : crée un lot par groupe de 6 diapositives, pour toutes les diapositives natives d'au moins 2 blocs (masquées : seulement à mise en page non linéaire) : ordre de lecture, regroupements, rôles `formule` et `concept`. Le `nom` d'un concept est donné par l'Agent Diapo, celui d'une formule par l'Agent Formules (étape suivante). Coût : environ 2 à 3 fois plus de lots Agent Diapo qu'avant le chantier 2A. S'il répond `{"lots_diapo": 0}`, rien à faire ; sinon lance ces lots (étape 4) puis `valide_json.py`. **Étape obligatoire** : sans elle, une diapositive à deux encadrés côte à côte est lue de haut en bas et les phrases des deux encadrés se mélangent (défaut D26), et aucune formule ni notion n'est repérée (défaut D39). Relancer cette étape retire aussi les lots `agent_formules` précédents : refais alors l'étape suivante.
5. **Agent Formules** — `python3 $SKILL/scripts/assemble_slides.py --lots-formules $W "$F"` : imprime les formules repérées par l'Agent Diapo sur les diapositives dont la structure est acceptée (`{"formules": [...], "lots_formules": N}`) et crée les lots `agent_formules_NN`. S'il répond `"lots_formules": 0`, rien à faire ; sinon lance ces lots (étape 4, même prompt) puis `valide_json.py`. À l'assemblage, une formule n'est mise en encadré `> [!success]` (LaTeX seul) qu'après la vérification de fidélité par script ; une formule refusée garde son texte mot pour mot, sans encadré, et est signalée dans `rapport_slides.json` › `formules` (`a_verifier`). Les notions vont en encadré `> [!info]` autour du texte d'origine (`rapport_slides.json` › `concepts`).
6. Assemble :
   ```bash
   python3 $SKILL/scripts/assemble_slides.py $W "$F" [--titre "…"] [--cours "Nom du cours" --seance N --sigle XX --deck YY] [--date AAAA-MM-JJ]
   ```
   Produit `$W/livraison/<dossier>.zip` et `rapport_slides.json`.
7. Étapes 5 bis, 6, 7, 7 bis et 7 ter **sautées** (texte natif recopié tel quel par le script ; `preparer_agents.py --formules` effacerait les lots `agent_formules` des diapositives). Passe à l'étape 8 : nombre de diapositives, plans trouvés (diapo et parties absentes du support), graphiques/tableaux décrits, formules en encadré et formules à vérifier (`rapport_slides.json` › `formules`) et sorties illisibles (`rapport_slides.json` › `sorties_illisibles`).

## 3. Préparer les lots d'agents

```bash
python3 $SKILL/scripts/preparer_agents.py $W $SKILL/charte.yaml
```

Écrit `$W/lots/<agent>_<nn>/consigne.md` et `$W/lots/index.json`. Le résumé donne le nombre de zones par lot.

## 3 bis. Contrôler l'inventaire **avant** de lancer les agents

```bash
python3 $SKILL/scripts/controle_amont.py $W --planches
```

Étape **obligatoire**, jamais sautée : elle existe parce que le 2026-10-19 deux séries de douze sous-agents ont été lancées sur un inventaire cassé (pages retournées à 180°, puis blocs OCR qui se chevauchent), et que le défaut a été découvert par les agents alors que l'inventaire portait déjà le signal.

Contrôles sur les unités scannées : confiance OCR médiane (`ocr_illisible` → page probablement à l'envers ou trop dégradée), zones qui se chevauchent, fragments de lignes collés à une zone voisine, zones sans aucun texte.

- Code 0 : passe à l'étape 4.
- Code 1 : **ne lance aucun agent**. Ouvre les planches de vignettes écrites dans `$W/controle_amont/` (image de l'unité + ses premières découpes) et regarde-les avec l'outil Read : c'est le but de l'étape, voir au lieu de supposer. Corrige la cause (correctif programme, cf. étape 7 ter), relance l'inventaire, recontrôle.
- Une alerte légitime existe : un exhibit imprimé de travers reste illisible à l'OCR et sera de toute façon livré en capture. Dans ce cas seulement, constate-le sur la vignette, dis-le à Vincent en une ligne, et continue.

## 4. Lancer les agents (en parallèle)

Pour **chaque lot** de `index.json` (texte, images, formules, manuscrit), lance un sous-agent `general-purpose`, **tous dans le même message** pour qu'ils tournent en parallèle, avec exactement ce prompt :

> Lis le fichier `<lot>/consigne.md` et suis-le exactement (regarde les images qu'il référence avec l'outil Read). Écris uniquement le JSON demandé dans le fichier de sortie indiqué par la consigne. Réponds ensuite simplement "fait".

Ne lis pas toi-même les images des lots : c'est le travail des agents.

## 5. Valider les sorties

```bash
python3 $SKILL/scripts/valide_json.py $W $SKILL/charte.yaml
```

Code 1 = lots à relancer (listés avec leurs erreurs). Relance uniquement ces lots, en ajoutant au prompt les erreurs à corriger. **2 relances maximum** par lot ; au-delà, continue : l'assemblage signale les zones sans sortie dans le rapport.

## 5 bis. Formules (Agent Formules) — mode document seulement

Sautée en mode diapositive (les formules y passent par `assemble_slides.py --lots-formules`). Une fois les lots de l'Agent Texte valides :

```bash
python3 $SKILL/scripts/preparer_agents.py --formules $W $SKILL/charte.yaml
```

Crée un lot `agent_formules_NN` par groupe de 12 zones que l'Agent Texte a marquées `callout: formule` (relance : les anciens lots sont remplacés). S'il répond `"lots_formules": 0`, rien à faire ; sinon lance ces lots (étape 4, même prompt), puis `valide_json.py` (mêmes règles de relance), avant l'étape 6.

À l'assemblage, l'encadré `> [!success]` d'une formule contient le LaTeX seul, accepté seulement après la vérification de fidélité par script (mots et nombres) ; une formule refusée (non lisible, LaTeX infidèle, ou zone portant un surlignage manuscrit) est remplacée dans l'encadré par la capture de la zone `{prefixe}_formule_p{page}_{n}.png`. Le texte d'origine et la raison du refus sont dans `rapport.json` › `formules` ; `controle.py` saute ces zones dans la comparaison mot à mot avec la note (la divergence OCR des pages scannées reste contrôlée) et vérifie la capture.

## 6. Plan du document

```bash
python3 $SKILL/scripts/plan.py $W $SKILL/charte.yaml
```

- `{"plan": null}` : rien à faire, l'assemblage générera un plan signalé « (généré : absent du document) ».
- Sinon un lot `agent_plan_01` est créé : lance un sous-agent avec le même prompt qu'à l'étape 4, puis relance `valide_json.py` (mêmes règles de relance).

## 7. Assembler

```bash
python3 $SKILL/scripts/assemble.py $W [--titre "…"] [--cours "Nom du cours" --seance N --sigle XX --deck YY] [--date AAAA-MM-JJ]
```

- Mode document : `--titre` seulement si le titre détecté est mauvais (sinon premier titre du document ou nom du fichier).
- Mode cours : `--cours` et `--seance` obligatoires.

Produit `$W/livraison/<dossier>.zip` (zipfile Python, noms UTF-8), `rapport.json` et `rejets_final.json`.

## 7 bis. Contrôler

```bash
python3 $SKILL/scripts/controle.py $W $SKILL/charte.yaml
```

Vérifie la note sans jamais corriger le contenu : chaque zone présente (ou retirée et journalisée), texte natif mot à mot et dans l'ordre, transcriptions de scan comparées à l'OCR, images présentes. Les chiffres des tableaux lus sur image sont relus par OCR (plusieurs passes, puis zoom sur la cellule) ; une valeur est aussi confirmée si le total où elle entre tombe juste. Une valeur encore douteuse est relue à l'image par l'Agent Vérification (ci-dessous) ; seule une valeur qu'il ne confirme pas reçoit une ligne « ⚠ À vérifier sur l'image » dans le callout replié du tableau (la valeur n'est jamais modifiée). Les totaux faux **dans la source** sont listés (`incoherences_source`), jamais corrigés.

Il recherche aussi la signature des **défauts connus** (registre `charte.yaml` › `defauts_connus`) : chaque détection est imprimée « ALERTE défaut connu … » et listée dans `defauts_connus`.

Résultat dans `$W/livraison/controle.json` ; résumé dans `rapport.json` (clé `controle`).

**Tableaux refusés.** Si `rapport.json` liste des `grilles_refusees`, l'Agent Texte a rendu un tableau dont les mots ne sont pas ceux du PDF : la zone est retombée en paragraphe. Relis la zone sur l'image, relance le lot concerné avec la consigne à jour, puis réassemble (défaut D34).

**Chiffres douteux → Agent Vérification.** Si le résumé contient `verification_a_lancer`, ce dossier contient un lot : lance un sous-agent avec le prompt de l'étape 4 sur `<lot>/consigne.md`, valide (`valide_json.py`, mêmes relances), puis :

```bash
python3 $SKILL/scripts/controle.py $W --appliquer
```

Le ⚠ n'est posé que sur les valeurs que l'agent n'a pas confirmées à l'image ; le ZIP est reconstruit si besoin. Sans sortie de l'agent, toutes les valeurs douteuses reçoivent un ⚠.

- `texte_manquant`, `texte_desordre` ou `zones_absentes` non vides : relance l'agent du lot concerné (si la zone vient d'un agent) puis réassemble et recontrôle, 1 fois au plus ; sinon signale ces zones à Vincent.
- `images` non vide : réassemble une fois ; sinon signale.
- `defauts_connus` non vide : **ALERTE**, un défaut déjà constaté se reproduit. Suis l'étape 7 ter.

## 7 ter. Défaut connu reproduit : alerte et correctif

Le registre est dans `charte.yaml` › `defauts_connus` : pour chaque défaut, sa date de constatation, sa signature, son `correctif_document` et son `correctif_programme`. Vincent a décidé que toute récidive déclenche le correctif, sans lui redemander.

1. **Alerte immédiate** : `SendUserMessage` avec, en première ligne, « 🔔 ALERTE — défaut connu reproduit », puis pour chaque détection : identifiant, zone, détail, statut (`surveille` = récidive, `corrige` = régression). Si l'outil `PushNotification` est disponible, envoie aussi une notification avec le même titre.
2. **Corriger le document en cours** selon `correctif_document` (zones de `inventaire.json`, relance des seuls lots touchés, puis étapes 5 à 7 bis). Aucun mot du texte n'est changé ; un saut de paragraphe se vérifie en comparant la suite des mots avant/après.
3. **Mettre en place le correctif du programme** selon `correctif_programme` :
   - modifie le script concerné dans `$SKILL` ;
   - teste-le sur le document en cours (le défaut ne doit plus être détecté après une conversion complète depuis l'étape 2) et vérifie qu'aucun autre contrôle ne se dégrade ;
   - passe le statut du défaut à `corrige` avec la date et le document de la récidive dans `charte.yaml` ;
   - enregistre selon « Maintenance du programme » (projet + copie de référence), et ajoute une ligne au document `claude/Pipeline_conversion_Obsidian.md` (section « Défauts connus »).
4. Si le correctif programme casse un autre contrôle ou ne fait pas disparaître la détection : garde la correction du document, laisse le statut `surveille`, et explique à Vincent ce qui bloque.

## 8. Livrer

1. Copie le ZIP dans `/mnt/user-data/outputs/` et envoie-le (SendUserFile). Si un dossier de l'ordinateur de Vincent est connecté, écris-y aussi le ZIP.
2. Réponse courte, en français, sans recopier la note. Si l'étape 7 ter a eu lieu, elle commence par l'alerte : défauts détectés, correction du document, correctif programme mis en place (ou ce qui bloque). Ensuite :
   - nombre de pages / diapositives, figures, tableaux transcrits ;
   - plan : repris du document ou généré ;
   - manuscrit : notes en callout, surlignages placés, photos (si scan annoté) ;
   - contrôle : « texte natif identique » si aucun écart ; sinon les zones en écart ;
   - à vérifier : valeurs ⚠ (`chiffres_a_verifier` après l'Agent Vérification ; dire combien ont été confirmées : `chiffres_confirmes_par_agent`), `doutes_lecture`, `divergences_scan`, `marques_non_recalees`, `zones_sans_sortie`, `sorties_illisibles`, et les formules refusées ou en capture (`rapport.json` › `formules`, `accepte: false`, avec leur raison) ;
   - incohérences de la source (`incoherences_source`) : total imprimé ≠ somme recalculée, gardé tel quel.
3. Ne renvoie jamais le texte complet de la note dans la conversation.

## Règles à ne jamais enfreindre

- Texte natif : recopié par script, jamais réécrit par un agent.
- Tableaux, figures, schémas : toujours en capture ; la transcription va dans un callout replié sous l'image, valeurs exactes, jamais corrigées.
- Gras réservé au gras de la source ; marques au stylo → `==surlignage==`.
- Rien n'est supprimé en silence : tout retrait figure dans `rejets_final.json`.
- Le programme ne touche jamais au vault Obsidian.

## Maintenance du programme

Toute modification d'un fichier du programme est enregistrée aux deux endroits : copie de référence (artifact) **et** documents du projet (`claude/skill/`). D'autres conversations modifient les mêmes fichiers le même jour : **ta copie locale n'est jamais la version de référence**, même si tu viens de la lire au début de la conversation.

L'ordre ci-dessous n'est pas indicatif. L'artifact refuse une publication fondée sur une version périmée ; `project_write` **écrase sans rien vérifier**. Écrire d'abord dans le projet, c'est donc détruire silencieusement le travail d'une autre conversation. Toujours : relire, comparer, rebaser, tester, publier, et seulement ensuite le projet.

1. **Relire la référence avant de toucher à quoi que ce soit** — outil Artifact, `action: "read"`, `paths` = tous les fichiers que tu comptes modifier **et** ceux dont ils dépendent (un correctif dans `assemble.py` se compare aussi à `charte.yaml`). Dans le doute, relis les 18 fichiers publiés (charte, 7 consignes, 10 scripts dont `xlsx_vers_md.py`) : c'est un seul appel.
2. **Comparer** chaque fichier publié à ta copie locale : `diff <publié> <local> | grep -c '^[<>]'`. Zéro partout → ta base est à jour, continue. Sinon, la version publiée est la bonne et ta copie est périmée.
3. **Rebaser** : copie les versions publiées par-dessus `$SKILL`, puis réapplique tes modifications dessus. Ne fusionne jamais dans l'autre sens.
4. **Renuméroter** si tu ajoutes un défaut : relis `defauts_connus` de la charte publiée ; le numéro que tu avais choisi est peut-être déjà pris par l'autre conversation.
5. **Refaire la non-régression** sur la base rebasée : les tests passés sur l'ancienne base ne valent plus rien.
6. **Publier l'artifact**, puis **écrire les documents du projet** (`project_write`, `local_path`), jamais l'inverse.
7. **Reconstruire ce que tu as pu écraser** : si tu as écrit dans le projet avant l'étape 1 (erreur), les documents que `project_write` ne stocke qu'une fois — `claude/Pipeline_conversion_Obsidian.md`, `claude/skill/SKILL.md` — n'ont pas d'historique. Reconstruis leurs sections manquantes à partir de la charte publiée (chaque défaut y porte `constate`, `corrige_le`, `signature`) et dis-le à Vincent.

**Incident fondateur (2026-10-19).** Un correctif a été enregistré dans les 7 documents du projet avant toute relecture de la référence. L'artifact a refusé la publication : il portait quatre défauts de plus (D30 à D33) et un `inventaire_pdf.py` plus récent, venus d'une autre conversation du même jour. Les documents du projet avaient déjà été écrasés par une base périmée ; il a fallu tout rebaser, renuméroter le nouveau défaut en D34 et reconstruire à la main les lignes de pipeline des quatre défauts perdus. La règle « relis d'abord » existait déjà, en une phrase de prose en fin de section : elle n'a pas été appliquée parce qu'elle n'était pas une étape. Elle en est une maintenant.
