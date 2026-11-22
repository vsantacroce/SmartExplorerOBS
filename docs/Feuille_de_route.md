---
type: document
titre: "Feuille de route — Envoyer vers Obsidian"
date: 2026-11-17
statut: "phase 0 à lancer"
---

# Feuille de route — Envoyer vers Obsidian

> Ordre de travail pour construire le système décrit dans `Workflow_Envoyer_vers_Obsidian.md` (version 2).
> Règle : **rien n'est construit avant que son test de faisabilité ait réussi.** Un test qui échoue entraîne une solution de repli, notée ici, ou une décision de Vincent.

## Vue d'ensemble

| Phase | Contenu | Condition pour passer à la suite |
|---|---|---|
| **0** | Tests de faisabilité, un par proposition (F1 à F15) | Chaque test réussi, ou repli accepté par Vincent |
| **1** | Socle : dépôt Git, skill sous Windows, corpus, rejeu sans IA | Le corpus se rejoue sans IA et donne deux fois le même résultat |
| **2** | Relais, Placer, archive, mesures durée et coût | Note factice placée dans un vault de test ; durée et coût enregistrés |
| **3** | Extension Brave : menu, capture, notes prêtes, archive, signalement | Bout en bout sur le vault de test, puis sur le vrai vault |
| **4** | Branche page web du skill | Une page web et une page Moodle converties, texte identique au HTML |
| **5** | Améliorations qualité et coût : tableaux natifs, modèle par agent, OCR parallèle, Agent Texte sans image | Chaque amélioration adoptée seulement si le corpus reste identique |
| **6** | Synthèse de suivi et premiers défauts traités (D1, D5, D30) | Page de synthèse lisible ; trois défauts ouverts fermés ou expliqués |
| plus tard | Séance : usage à définir | — |

## Phase 0 — Tests de faisabilité

Chaque test est petit, jetable, et fait dans un dossier à part. Aucun ne touche au vrai vault. Résultat noté dans la colonne « Résultat » de ce document.

### Bloc A — Brave et le relais

**F1 — Brave parle à un programme Python local.**
- Question : Brave (Windows) accepte-t-il le native messaging, et sous quelle clé de registre ?
- Méthode : extension minimale + hôte Python « écho » déclaré sous `HKCU\Software\BraveSoftware\Brave-Browser\NativeMessagingHosts` (et, à défaut, sous la clé Chrome). Un clic envoie « bonjour », l'hôte répond.
- Réussi si : le message fait l'aller-retour, sans droits administrateur.
- Repli : petit serveur local sur `127.0.0.1` que l'extension appelle (plus de configuration, même résultat).

**F2 — L'extension récupère un PDF avec la session de Brave.**
- Méthode : sur un PDF public, puis sur un PDF Moodle (Vincent connecté), l'extension télécharge le fichier et le transmet au relais.
- Réussi si : le fichier reçu est identique, octet pour octet, à un téléchargement manuel.
- Repli : API de téléchargement de Brave vers un dossier fixe, puis le relais prend le fichier.
- Besoin : Vincent ouvre un PDF Moodle dans Brave au moment du test.

**F3 — L'extension capture une page web complète.**
- Méthode : une page publique (article) et une page Moodle ; capture du HTML et des images.
- Réussi si : texte et images de la page présents dans la capture, page Moodle comprise.
- Repli : capture du HTML après rendu (contenu dynamique), images récupérées par l'extension.

### Bloc B — Conversion lancée par le relais

**F4 — Le relais lance Claude Code en arrière-plan et récupère durée, coût et tokens.**
- Méthode : un script Python lance `claude -p` en processus détaché, avec sortie JSON, sur une tâche courte qui lance deux sous-agents.
- Réussi si : la tâche se termine sans fenêtre ni question ; la sortie JSON contient la durée et le coût ; le coût inclut celui des sous-agents.
- Repli si le coût des sous-agents manque : le recalculer depuis le journal de session (tokens par message).

**F5 — Coût par agent.**
- Méthode : relire le journal de session de F4 et additionner les tokens par sous-agent.
- Réussi si : le total recalculé correspond au total de F4, à quelques pour cent près.
- Repli : coût par document seulement, sans détail par agent.

**F6 — La conversion ne peut pas toucher le vault.**
- Méthode : dans la session lancée comme en F4, avec les règles `deny`, demander explicitement de lire puis d'écrire un fichier d'un vault **de test**.
- Réussi si : les deux tentatives sont refusées.
- Repli : la conversion tourne sous des réglages plus fermés (outils limités aux scripts du skill) ; le garde-fou principal reste que le chemin du vault n'est jamais donné.

**F7 — Les scripts du skill tournent sous Windows.**
- Méthode : installer les dépendances (PyMuPDF, OpenCV, pytesseract, Tesseract avec français et anglais, jsonschema, PyYAML, lxml ; LibreOffice pour le PPTX), puis lancer `inventaire_pdf.py` sur un PDF natif, un scan et un PPTX.
- Réussi si : les trois inventaires se terminent, accents et noms de fichiers corrects (encodage UTF-8).
- Repli : correctifs de chemins et d'encodage dans les scripts ; en dernier recours, exécution dans WSL (Linux sous Windows).

**F8 — Le skill complet tourne en mode `claude -p` sur un vrai PDF.**
- Méthode : conversion complète d'un court PDF de cours, sous-agents compris, sans intervention.
- Réussi si : note et rapport produits ; contrôle « texte natif identique ».
- Repli : adapter le `SKILL.md` aux étapes qui supposent une conversation (messages à Vincent, envoi de fichier).

### Bloc C — Obsidian et Placer

**F9 — Une note placée dans `SmartExplorer` s'affiche correctement.**
- Méthode : dans un **vault de test**, copier une note et son dossier `Attachments - <nom>` dans `SmartExplorer`, propriétés `cours:` et `conversion:` comprises ; ouvrir avec le lien `obsidian://open`.
- Réussi si : Obsidian voit la note sans redémarrer, les images s'affichent, les propriétés sont lisibles, le lien ouvre la note.
- Repli : chemins complets dans les liens d'images si un nom ne suffit pas.

### Bloc D — Programme, corpus et qualité

**F10 — Claude Code utilise le skill depuis un dossier Git local.**
- Méthode : copier le skill dans un dépôt Git, le déclarer comme skill de Claude Code (dossier `.claude\skills` ou plugin local), lancer une conversion.
- Réussi si : la conversion utilise bien les fichiers du dépôt (une modification du dépôt se voit dans la conversion suivante).
- Besoin : savoir comment le skill est installé aujourd'hui (plugin de l'organisation claude.ai) pour ne pas avoir deux versions actives.

**F11 — L'assemblage et le contrôle se rejouent sans IA.**
- Méthode : sur un document déjà converti, garder l'inventaire et les sorties d'agents, relancer `assemble.py` et `controle.py` deux fois.
- Réussi si : les deux notes sont identiques à la note d'origine, sans aucun appel d'IA.
- Besoin : **les PDF d'origine des défauts D1 à D38** (Picker ch. 7, Simons 1994, Investment Centers (A), TRANSFER PRICING, ID-ANTIQUE, IFRS 9 Part A, supports « Théorie »…). Vincent indique où ils sont.

**F12 — Les tableaux d'un PDF natif s'extraient exactement.**
- Méthode : trois PDF natifs à tableaux ; extraction des cellules depuis la couche texte ; comparaison avec la transcription actuelle de l'Agent Images et avec la source.
- Réussi si : toutes les valeurs extraites sont identiques à la source, et au moins aussi justes que la transcription actuelle.
- Repli : extraction utilisée seulement comme seconde lecture du contrôle (remplace l'OCR pour ces tableaux).

**F13 — Un modèle plus léger donne le même résultat pour certains agents.**
- Méthode : sur les lots de deux ou trois documents, relancer l'Agent Texte (pages natives), l'Agent Images (classification) et l'Agent Formules avec un modèle plus léger ; comparer aux sorties de référence et le coût.
- Réussi si : sorties identiques (structure, texte, valeurs) sur tous les lots testés pour un agent donné ; coût en baisse.
- Repli : l'agent garde son modèle actuel ; seul ce qui est identique change.

**F14 — L'OCR en parallèle est plus rapide et identique.**
- Méthode : même scan de 6 pages, OCR page par page puis sur plusieurs cœurs.
- Réussi si : texte OCR identique et temps nettement réduit.
- Repli : OCR page par page conservé.

**F15 — L'Agent Texte se passe de l'image sur les pages natives claires.**
- Méthode : sur deux documents natifs, relancer l'Agent Texte sans l'image de page quand les tailles de police séparent nettement les niveaux.
- Réussi si : niveaux de titre identiques à la sortie avec image.
- Repli : image toujours envoyée.

### Tableau des résultats de la phase 0

| Test | Sujet | Résultat | Décision |
|---|---|---|---|
| F1 | Native messaging Brave | — | — |
| F2 | PDF avec la session de Brave | — | — |
| F3 | Capture de page web | — | — |
| F4 | `claude -p` en arrière-plan, durée et coût | — | — |
| F5 | Coût par agent | — | — |
| F6 | Vault inaccessible à la conversion | — | — |
| F7 | Scripts sous Windows | — | — |
| F8 | Skill complet en `claude -p` | — | — |
| F9 | Note dans `SmartExplorer` | — | — |
| F10 | Skill chargé depuis Git | — | — |
| F11 | Rejeu sans IA | — | — |
| F12 | Tableaux natifs exacts | — | — |
| F13 | Modèle léger par agent | — | — |
| F14 | OCR en parallèle | — | — |
| F15 | Agent Texte sans image | — | — |

**Ordre conseillé** : F7 et F10 d'abord (sans eux, rien ne tourne sous Windows), puis F4, F5, F6, F8, puis F1, F2, F3, F9, enfin F11 à F15 (ils demandent les documents du corpus).

**Coût de la phase 0** : F1 à F3, F6, F7, F9 à F12 et F14 ne demandent presque pas d'IA. F4, F5 et F8 demandent une ou deux conversions courtes. F13 et F15 relancent des lots d'agents sur deux ou trois documents ; c'est le seul poste notable, et il est mesuré par F4 et F5.

## Phases 1 à 6 — Contenu détaillé

### Phase 1 — Socle
1. Dépôt Git du programme (skill, relais, extension, corpus, tests).
2. Skill adapté à Windows et à `claude -p` (résultats de F7, F8, F10).
3. `SKILL.md` : la section « Maintenance du programme » est remplacée par le flux Git (§ 12 du workflow).
4. Corpus : un cas par défaut connu disponible ; `rejouer_corpus.py`.
5. Test de fin : deux rejeux successifs identiques ; tous les cas documentés.

### Phase 2 — Relais, Placer, archive, mesures
1. Relais : réception, lancement détaché, états de la fiche, durée et coût (F4, F5).
2. Placer : retouches, vérifications, copie, journal.
3. Archive : `archive\<id>\`, `archive.csv`, `suivi.csv`.
4. Test de fin (vault de test) : note factice placée ; doublon refusé ; conflit d'image refusé ; destination hors `SmartExplorer` refusée ; ligne de suivi complète.

### Phase 3 — Extension Brave
1. Menu : Convertir cette page, Notes prêtes, Archive, Signaler un défaut.
2. Capture PDF et page web (F2, F3).
3. Test de fin : bout en bout sur le vault de test, puis un PDF réel sur le vrai vault.

### Phase 4 — Branche page web
1. `inventaire_html.py` produisant le même `inventaire.json`.
2. Contrôle « texte identique au HTML ».
3. Test de fin : une page publique et une page Moodle ; deux cas ajoutés au corpus.

### Phase 5 — Améliorations qualité et coût
Une amélioration à la fois, chacune sur sa branche Git, adoptée seulement si `rejouer_corpus.py` et `comparer_modeles.py` ne montrent aucune régression :
1. Tableaux natifs (F12).
2. Modèle par agent (F13).
3. OCR en parallèle (F14).
4. Agent Texte sans image (F15).
Pour chacune, le gain de coût et de durée est mesuré dans `suivi.csv` avant et après.

### Phase 6 — Suivi et défauts ouverts
1. Page de synthèse générée depuis `suivi.csv` : coût et durée par page et par type de document, défauts par version.
2. Traitement de D1, D5 et D30 par la boucle qualité ; détecteur ajouté pour D30.
3. Premiers signalements de Vincent traités de la même façon.

## Ce qu'il faut de Vincent

- Pour F2 et F3 : ouvrir un PDF et une page Moodle dans Brave pendant le test.
- Pour F10 : confirmer comment le skill est installé aujourd'hui (plugin claude.ai).
- Pour F11 à F15 : indiquer où sont les PDF d'origine des documents déjà convertis (défauts D1 à D38).
- Pour tous les tests du bloc C : accord pour créer un **vault de test** (copie vide ou réduite), jamais le vrai vault.
- Choisir un dossier durable pour le programme (ce projet vit pour l'instant dans un dossier temporaire de la session).
