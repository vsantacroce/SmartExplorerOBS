# Conventions d'ingénierie du programme (15.10.2026)

Règles de codage, de logging, de versionnage et de stabilité pour tout le système (plugin + skills + outillage). Objectif de Vincent : pouvoir modifier ou supprimer une option (ex. Résumer) sans rien casser, déboguer et améliorer grâce à des traces complètes, garder une carte des modules à jour sinon le projet devient immodifiable.

## 0. Langages
- Plugin Obsidian : TypeScript obligatoire (Obsidian n'exécute pas Python).
- Python pour : les skills (convertisseur, gestionnaire), et l'outillage de rigueur — vérification des dépendances, lint de la charte, analyse des logs, tests d'intégration, construction des ZIP.

## 1. Modularité (supprimer une option sans rien casser)
- Architecture en étoile : un NOYAU (moteur, protection, découpage, contrôles, états, index) qui ne connaît aucune option ; chaque option = module isolé implémentant la même interface (préparer → exécuter → contrôler → afficher), enregistré dans un registre au démarrage ; le menu se construit depuis le registre.
- Règle de dépendance : option → noyau autorisé ; option → option INTERDIT ; noyau → option INTERDIT. Vérifiée par script (voir § 4) ; le build échoue en cas de violation.
- Communication entre options uniquement via les ressources partagées (index, marques, états, rapport — cf. architecture-optimisation.md). Jamais d'appel direct d'une option à une autre.
- Chaque option a un interrupteur dans les réglages (désactiver avant de supprimer).
- Supprimer une option = retirer son dossier + sa ligne de registre + sa section de charte. Rien d'autre ne la mentionne.
- Interfaces du noyau = contrats versionnés : tout changement de contrat est daté dans le CHANGELOG et répercuté dans ARCHITECTURE.md.

## 2. Logging (trace d'exécution complète)
- Un fichier JSONL par lancement : logs/AAAA-MM-JJ_run-<id>.jsonl dans le dossier du plugin. Un événement par ligne : horodatage, run_id, version du plugin, version de la charte, option, étape, décision ET raison (« bloc 3 ignoré : hash identique, déjà traité »), durée, tokens entrée/sortie, coût estimé, verdict de chaque contrôle, relances et motifs.
- Niveaux DEBUG / INFO / WARN / ERROR, réglables (INFO par défaut).
- DEBUG : prompts et réponses IA complets + schéma de validation + verdict — l'outil de débogage des agents. INFO : jamais de contenu de note au-delà d'extraits courts.
- Le rapport utilisateur est GÉNÉRÉ depuis le journal (une seule source de vérité).
- Rotation : N derniers runs conservés (réglable), purge automatique.
- Les skills écrivent le même format de journal dans leur dossier de travail et le livrent avec leurs résultats.

## 3. Versions et traçabilité
- SemVer (MAJEUR.MINEUR.CORRECTIF) pour le plugin et chaque skill ; version affichée dans les réglages et écrite dans chaque log.
- CHANGELOG.md (format Keep a Changelog) : chaque modification = date, version, quoi, pourquoi, fichiers touchés. Jamais de modification livrée sans entrée.
- charte.yaml porte son propre numéro de version, loggé à chaque run (un comportement qui change sans code changé s'explique par la charte).
- Décisions de conception : etat.md + docs de cadrage, datées (pratique existante, inchangée).

## 4. Carte des modules (ARCHITECTURE.md)
- Diagramme de dépendances (Mermaid) : noyau, options, UI, IA, stockage ; flèches = imports autorisés.
- En-tête standard en tête de chaque module : rôle, entrées, sorties, dépendances, invariants.
- Script Python outils/verifier_dependances.py : lit les imports réels, les confronte à la carte, échoue si divergence (flèche interdite OU carte périmée). Lancé avant chaque livraison avec les tests. La carte ne peut pas mentir.

## 5. Stabilité et non-régression
- Toute modification passe les tests existants avant livraison (base actuelle : 19 tests unitaires + banc navigateur 30/30) ; chaque bug corrigé reçoit son test.
- Vault de test figé (copie miniature des cours) pour des tests d'intégration reproductibles.
- Toute écriture dans le vault : sauvegarde .bak + contrôle avant/après, pour toutes les options.
- Chaîne de livraison : tests unitaires → banc → verifier_dependances → entrée CHANGELOG → build → ZIP.

## Décisions de Vincent
- 2026-10-15 Exigences : chain of thought d'exécution (logs avec décisions et raisons), trace des versions à chaque modification, descriptions par module, carte des interactions vérifiée, modularité permettant de modifier/supprimer une option sans casser le reste, stabilité.
- 2026-10-15 Python privilégié partout où c'est possible (skills, outillage) ; TypeScript pour le plugin (contrainte Obsidian).
