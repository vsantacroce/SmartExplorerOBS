# Contrats entre les modules

Trois modules partagent le même Vault : l'extension Brave (`extension/`), le relais Python (`programme/`) et le plugin Obsidian Tabula (`tabula/`). Un contrat fixe ce que l'un attend de l'autre. Le code interne de chaque module n'a pas de contrat.

| Contrat | Entre | Objet |
|---|---|---|
| `relais.json` | extension ↔ relais | actions envoyées par l'extension et acceptées par le relais |
| `dossiers.json` | relais ↔ Tabula | où vivent le dépôt, le plan, les concepts, les formules |
| `note.json` | relais ↔ Tabula | propriétés en tête de note, marques de plan, encadré « mes notes » |
| `concept.json` | relais ↔ Tabula | nom et emplacement d'une fiche notion ou formule |

## Comment ils restent à jour

`python contrats/verifier.py` lit le code des deux côtés et le compare à chaque contrat. Trois issues par point :

- **conforme** : les deux côtés suivent le contrat ;
- **écart connu** : listé dans `ecarts_connus` du contrat, avec l'étape de fusion qui le résout. Signalé, ne bloque pas ;
- **rupture** : un côté a changé sans que le contrat change. La vérification échoue (code de sortie 1).

Chaque contrat est verrouillé par son empreinte dans `verrou.json`. Un contrat modifié sans être re-verrouillé fait aussi échouer la vérification. On verrouille avec `python contrats/verifier.py --accepter <nom>`, seulement avec l'accord du propriétaire, un contrat à la fois.

## Règle de modification

1. Modifier d'abord le contrat, augmenter son `version`, lancer le vérificateur, montrer le changement.
2. Verrouiller avec accord.
3. Adapter les deux côtés dans le même commit.
4. Un point « à décider » ne se code pas tant qu'il n'est pas décidé.

## Fiche des fonctions

`docs/FONCTIONS.md` liste tout ce que font les deux programmes. Le vérificateur échoue si une action du relais ou une commande du plugin Obsidian n'y est pas citée : la fiche se met à jour dans le même commit que le code.
