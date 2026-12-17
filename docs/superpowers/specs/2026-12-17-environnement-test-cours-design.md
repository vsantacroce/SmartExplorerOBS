# Environnement de test d'un cours — conception

Date : 17.12.2026 · Statut : validée par l'utilisateur le 17.12.2026 (boutons cliqués par Claude, budget 20 $)

## Intention

Disposer d'une copie figée d'un cours Moodle (premier cours : Contrôle Stratégique 2026-2027,
https://moodle.unil.ch/course/view.php?id=38075) pour comparer les modèles d'IA sur les vraies tâches du plugin
(Plan de la matière, Résumés, Éléments clés, Formules…) toujours sur les mêmes documents. Seul le modèle change
d'un essai à l'autre : les résultats sont comparables et reproductibles.

## Buts, non-buts, anti-buts

- Buts : télécharger en un clic tout ce que la page du cours permet de télécharger, avec la structure des semaines ;
  convertir une seule fois en notes ; figer ; lancer les bancs à partir de la copie figée.
- Non-buts : comparer les modèles sur la conversion elle-même (elle existe et n'est pas testée ici) ; le polycopié et
  les documents hors de la page Moodle ; les quiz, forums et devoirs (seuls leurs titres sont notés).
- Anti-buts : toucher au vault réel `Obsidian_Cloud_UNIL-2` ou aux réglages réels du relais ; déclencher un appel
  facturé sans clic de l'utilisateur ; une copie qui change après avoir été figée.

## Contraintes relevées

- Moodle exige la connexion de l'utilisateur : le téléchargement se fait avec sa session, dans son navigateur.
- L'extension SmartExplorerMoodle tourne dans Brave et télécharge déjà la page et les documents avec la session
  (`extension/fond.js`) ; `programme/moodle.py` analyse déjà la page (sections, ressources, dates).
- Claude pilote le Brave de l'utilisateur par l'extension Claude in Chrome (installée dans Brave, connectée à Moodle) ; il
  peut cliquer dans une page web, pas dans la fenêtre de l'extension SmartExplorerMoodle. Les commandes du banc sont
  donc des boutons ajoutés DANS la page du cours.
- Budget autorisé par l'utilisateur pour toute la tâche (17.12.2026) : 20 $ d'appels facturés. Avant chaque lancement
  facturé, Claude annonce le nombre de documents et le coût estimé et attend le « oui » de l'utilisateur ; il s'arrête avant
  de dépasser le budget.
- Le relais lit un seul `config.json` (vault, dossier d'arrivée) : le mode test ne doit pas le modifier.

## Approches envisagées

1. **Profil « test » dans l'extension et le relais (retenue).** Le circuit existant (téléchargement, conversion,
   rangement) tourne avec une configuration de test séparée, vers `Obsidian_Vault_Test`. Réutilise ce qui marche ;
   aucun réglage réel touché.
2. Bouton de capture brute seule, conversion à part : plus de code neuf, double un circuit existant.
3. Circuit normal puis copie à la main : passe par le vault réel, interdit pendant les tests.

## Conception

1. **Bouton dans la page Moodle.** Sur une page `course/view.php`, l'extension ajoute un bouton
   « Télécharger le cours pour le banc », cliqué par Claude. Il lit la structure (sections, éléments) et télécharge chaque élément
   téléchargeable : fichiers, contenu des dossiers, pages et livres Moodle. Les autres (quiz, forums, devoirs, liens
   externes) sont notés, non téléchargés.
2. **Copie brute.** Le relais range tout dans `Documents\Banc cours\<cours>\brut\` : les fichiers tels que reçus,
   `structure.json` (la carte du cours : sections, ordre, dates) et `manifeste.json` (une ligne par élément : section,
   titre, type, adresse, fichier, taille, empreinte, statut téléchargé / non téléchargeable / échec).
3. **Conversion une fois, en mode test.** Un second bouton dans la page, « Convertir la copie (mode test) », fait
   convertir la copie brute par le convertisseur actuel avec une configuration à part (`config.test.json` : vault
   `Obsidian_Vault_Test`, dossier d'arrivée à part). Cliqué par Claude après l'annonce du coût et le « oui » de
   l'utilisateur, dans le budget.
4. **On fige.** Une commande copie les notes converties dans `Documents\Banc cours\<cours>\notes\` et inscrit
   l'empreinte de chaque fichier dans le manifeste. La copie figée ne bouge plus ; une nouvelle capture crée une
   nouvelle version datée.
5. **Les bancs partent de la copie figée.** Le générateur de requêtes (mêmes consignes, même message, même outil que
   le plugin) et la page de comparaison à l'aveugle existants lisent `Banc cours\<cours>\notes\`. Premiers bancs :
   Plan de la matière (Opus, Astra, autres), Résumés selon les deux profils, Éléments clés.

## Choix faits par Claude (à vérifier)

- Une copie par cours, dans son propre dossier ; versions datées si on recapture.
- Le manifeste porte une empreinte par fichier, pour prouver que la copie n'a pas changé.
- Premier cours : Contrôle Stratégique (34 fichiers, ~16 Mo, 14 semaines).

## Laissé au constructeur

- Nommage exact des fichiers téléchargés (garder le nom Moodle, sans caractères interdits sous Windows).
- Gestion des échecs de téléchargement (relance une fois, puis statut « échec » dans le manifeste).
- Format interne de `structure.json`, tant qu'il reprend ce que `programme/moodle.py` produit déjà.
