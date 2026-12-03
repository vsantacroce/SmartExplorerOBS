# Architecture et optimisation du système complet (brainstorm du 15.10.2026)

Comment le programme (plugin + skills + scripts + agents) fonctionne comme un tout : ressources partagées entre options, économies de temps et de tokens, interactions. Pas encore construit ; prolonge claude/programme/etat.md et plans-cadrage.md.

## 1. Couches
- Scripts (code du plugin) : gratuits, vérifiables — protection, découpage par règles, index, correspondances, contrôles, états.
- Agents (API) : une tâche étroite par appel, JSON court, contrôle code derrière, 1 relance max. Haiku = mécanique (corriger, découper, concepts) ; Sonnet = jugement (résumer, nouveaux concepts, cartographie des titres de plans).
- Skills hors plugin (convertisseur, gestionnaire de fiches) : mêmes règles (charte), lisent les index exportés par le plugin.

## 2. Ressources partagées (produites une fois, consommées partout)
| Ressource | Produite par | Consommée par |
|---|---|---|
| Index des concepts (titres + aliases + textes affichés) | script au lancement, depuis le cache de métadonnées d'Obsidian (aucune relecture de fichiers) | Concepts existants, Nouveaux concepts (dédup), Corriger (contrôle des liens), gestionnaire de fiches |
| Index des plans (entrées, IDs stables, alias, couverture) | script, parsing des fichiers plan | option Plans, rapport, Résumer (contexte chapitre), gestionnaire (provenance) |
| Préparation de note (protection + découpage), cache par empreinte du contenu | script + découpeur éventuel | toutes les options — enchaîner deux options sur la même note ne redécoupe pas |
| États par bloc (empreinte → statut par option) | data.json | idempotence de toutes les options, mode automatique v0.2, reprise |
| Marques dans les notes (%% plan: ID %%, <small>diapo N</small>) | option Plans, convertisseur | Résumer, gestionnaire (provenance stable [[Note#chapitre]]), reconstruction de la couverture |
| Charte + consignes d'agents (statiques, compilées) | build | tous les agents ; préfixe stable pour le cache de prompt |

## 3. Pont plugin ↔ skills
- Le plugin exporte index-concepts.json et index-plans.json (horodatés) dans son dossier ; le gestionnaire et le convertisseur les lisent au lieu de rescanner le vault en tokens Claude. Export périmé (plus vieux que le vault) → le skill rescanne et le signale.
- Le convertisseur pose dès la conversion les marques diapo et le callout plan → l'option Plans part à moitié faite.

## 4. Économies d'appels
1. Cache de prompt Anthropic (cache_control) sur le préfixe statique (consigne d'agent + liste des concepts) : facturé plein une fois par lancement puis ~10 %. TTL ~5 min → traiter un dossier d'une traite. Gain principal sur la branche fichiers.
2. Blocs groupés par requête en branche fichiers (proposé : 5 par requête, réglable ; réponse JSON par bloc) : préfixe non répété, cartes indépendantes, bloc raté relancé seul.
3. Nouveaux concepts : déduplication côté code — l'appel Sonnet n'embarque PAS la liste des concepts ; les propositions sont filtrées après coup contre l'index. Concepts existants garde sa liste dans l'appel (l'IA s'y bride), préfiltrée par mots communs avec le bloc.
4. Plans presque sans IA : parsing par script ; l'IA ne voit que des listes de titres à rapprocher.
5. États par empreinte de contenu : une relance ne retraite que ce qui a changé (règle du correcteur, généralisée à toutes les options).

## 5. Pas de partage côté IA (volontaire)
Un appel = une tâche = un contrôle = un échec isolé. Aucune option ne profite de l'appel d'une autre (Corriger ne repère pas de concepts, etc.) : réponses courtes, contrôles simples, relances ciblées. Les bribes entre options passent par les ressources du § 2 (index, marques, états, rapport), jamais par les réponses d'agents.

## 6. Ordre recommandé du cycle d'une séance
Conversion → Corriger → Plans (note) → Concepts existants → Nouveaux concepts → gestionnaire de fiches.
Corriger d'abord (correspondances plus fiables sur texte propre) ; Plans avant les concepts (provenances stables par chapitre). Aucune étape ne dépend d'une autre pour fonctionner.

## À trancher
- Taille des paquets de blocs en branche fichiers (proposition : 5, réglable).
- Export JSON des index pour les skills : oui/non.
- Cache de prompt : activé par défaut (proposition : oui).
