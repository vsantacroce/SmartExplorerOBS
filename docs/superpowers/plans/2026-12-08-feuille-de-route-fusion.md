# Feuille de route — améliorations SmartExplorer + Tabula

Date : 08.12.2026. Source des demandes : `tabula/docs/fusion-tabula-smartexplorer.md` (étape 6 et précisions du 08.12) et `contrats/`.

Les demandes touchent des sous-systèmes indépendants : chacune des phases ci-dessous aura son propre plan détaillé (`docs/superpowers/plans/`), écrit au moment de la commencer. Seule la phase A est détaillée aujourd'hui : `2026-12-08-phase-a-mes-notes-status.md`.

## Règles communes à toutes les phases

- Contrat d'abord : toute liaison entre modules passe par `contrats/` ; `python contrats/verifier.py` doit finir à 0 rupture avant chaque enregistrement.
- Une phase = une branche `go-<version>` ; jamais sur `main` sans accord ; feu vert (série complète) avant le commit ; rien sur GitHub sans accord.
- Tests ciblés après chaque tâche ; les essais Python complets tournent sur le PC Windows (ils lancent des `.cmd`), les tests unitaires nouveaux doivent tourner aussi sous Linux.
- Une phase ne commence que si la précédente dont elle dépend est sur `main`.

## Ordre et dépendances

| Phase | Contenu | Module | Dépend de | Pourquoi à ce rang |
|---|---|---|---|---|
| **A** | Encadré `[!mes-notes]` : bloc vide dans le squelette, fusion dans le même bloc ; `status` à la place de `statut` ; script de migration des notes existantes | relais | contrat `note` v2 | Fixe le format des notes que tout le reste lit. Le plus tôt possible : chaque conversion faite avant crée des notes à migrer. |
| **B** | Squelette : date du jour, cours déduit du plan, envoi automatique dès la conversion finie, tri du plus récent au plus ancien | relais + extension | A | Même fichier (`squelette.py`, `placer.py`) que A ; demande le plan du cours (déjà produit par le relais). |
| **C** | Réglages IA communs : plusieurs clés (Claude, ChatGPT, Mistral), un modèle par action, fichier de réglages partagé ; banc de comparaison (même texte, plusieurs modèles, sortie côte à côte) | relais + Tabula + contrat `reglages` (nouveau) | — | Prérequis de D, F et G (correction, résumés ChatGPT). Le banc tranche le choix des modèles sur tes propres notes. |
| **D** | Tabula « ✍️ Mes notes » : bouton flottant dans la marge gauche qui insère un bloc ; bouton dans le bloc → correction d'orthographe seule du bloc entier | Tabula | A, C | Lit le format fixé en A, appelle le modèle choisi en C. |
| **E** | Fusion étape 2 : charte unique, Atlas → Conceptual Vault, plan produit par le relais et lu par Tabula (fin de `_Tabula — <cours>`), Résumer retiré de Tabula | relais + Tabula | A | Résout les 6 écarts connus des contrats. Gros chantier : après que le format des notes est stable. |
| **F** | Fenêtre SmartExplorer : cours de la page ouverte en haut, ce qui manque dans le Vault pour ce cours | extension + relais | E (plan unique) | Lit le plan unifié. |
| **G** | Tabula IA : prompt libre sur tout le document avec le passage surligné mis en évidence ; sens d'un mot ou d'une phrase surlignée ; retranscription d'une slide depuis le Vault | Tabula | C | Indépendant du reste une fois C fait. |
| **H** | Révision : `last_reviewed` / `next_review` (contrat `note` v3), page d'accueil Dataview dans `Plan — <cours>`, arbre Canvas du plan, panneau interactif d'aide aux exercices | relais + Tabula | E, et décision sur `next_review` | Repose sur le plan unique et sur `status`. |
| **I** | Squelette allégé : regroupement des diapos de même titre (« Diapo 4–7 · titre ») une fois le plan fait | relais | A, B | Change le format des titres que la fusion lit (`Diapo N`) : en dernier, quand le reste est stable. |

Parallélisable : C peut avancer pendant A et B.

## Ajouts après relecture complète de la conversation (08.12.2026)

| Phase | Ajout |
|---|---|
| **0** (avant A, court) | Comparer le Tabula installé dans le Vault avec la copie du dépôt (v0.16.1, 19.10) : celui du Vault fait foi s'il est plus récent. Installateur : poser Tabula et le thème Primary dans le Vault (`installer.ps1`). |
| **C** | Critère principal du banc : la clarté pour toi (tu comprends mieux ChatGPT), pas la qualité « littéraire ». Tester aussi une consigne commune « phrases courtes, mots simples, un exemple » appliquée à tous les modèles. |
| **G** | Prompt libre : prévoir un repli quand le document dépasse la taille admise. |
| **H** | Définir d'abord le format des réponses (questions, exercices), puis le panneau ; réponse structurée de l'IA (étapes, composants de formule, source de chaque composant : cellule ou phrase) ; version figée enregistrable dans la note ; moteur commun (questions, notation, reprogrammation de ce qui est raté) + un profil par famille de matières : chiffrées, de notions, de cas ; chaque cours rattaché à un profil via le plan. |
| **E** | Doublon à trancher : Synthèse (Tabula) ou partie « Résumé » de `resumer.py` (SmartExplorer). |

Décisions ouvertes en plus :
- G : le sens retrouvé d'un mot surligné remplace le passage ou s'affiche à côté ; la retranscription d'une slide va sous l'image ou la remplace.
- Règle feu-vert : garder ou retirer la recherche des « mots interdits » (question posée le 08.12, sans réponse).

## Décisions encore ouvertes (bloquent la phase indiquée)

- H : qui remplit `next_review` (toi, ou calcul automatique après révision) ; panneau interactif ou note spéciale.
- I : regrouper seulement les titres identiques consécutifs, ou aussi les diapos sans texte utile.
- C : quels fournisseurs entrent dans le banc (Claude, ChatGPT, Mistral, Qwen).
