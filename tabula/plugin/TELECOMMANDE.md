# Télécommande — protocole de pilotage par fichiers

Permet à une session Claude (via le dossier du vault connecté) ou à n'importe quel script de piloter le plugin pour les tests réels. Fonction visible, pas une porte cachée : interrupteur dans les réglages, **désactivé par défaut et coupé à chaque redémarrage d'Obsidian** ; plafond de commandes par session ; la validation (« Accepter ») reste toujours humaine.

## Déroulé

1. Vincent active « Télécommande » dans les réglages du plugin (et connecte le dossier du vault à la session Claude).
2. Le pilote dépose un fichier `cmd-<id>.json` dans `.obsidian/plugins/magna-tabula/boite/` (`<id>` libre, unique).
3. Le plugin (vérification toutes les 2 s) ouvre la note, pose la sélection, lance l'action **comme un clic** — même moteur, mêmes contrôles, même journal, appel API avec la clé de Vincent.
4. Il écrit `rep-<id>.json` dans `boite/` et déplace la commande dans `boite/traitees/`.
5. Les cartes restent affichées dans la note : Vincent accepte ou annule à la main.

## Commande (cmd-<id>.json)

```json
{
  "action": "correction",
  "note": "MAS1_Contrôle-Stratégique/Cours/Séance 10 - Planification financière/Séance 10 — Planification financière.md",
  "selection": "Les plans financier servent",
  "profil": "Révision",
  "consigne": "traduis en anglais"
}
```

- `action` : `correction` | `resume` | `concepts` | `prompt_libre`.
- `note` : chemin de la note dans le vault (obligatoire, `.md`).
- `selection` : texte exact à sélectionner ; absent = toute la note.
- `profil` : résumé seulement ; absent = profil par défaut.
- `consigne` : prompt_libre seulement (obligatoire pour cette action).
- Tout autre champ → refus motivé. Il n'existe **aucun** champ d'acceptation automatique.

## Réponse (rep-<id>.json)

```json
{
  "statut": "faite",
  "recu": "2026-10-15T14:03:22.000Z",
  "action": "correction",
  "note": "…/Séance 10 — Planification financière.md",
  "cartes": [
    { "etape": "suggestion", "suggestion": "…texte corrigé…", "alertes": ["Modifications importantes…"] }
  ],
  "commandes_restantes": 19
}
```

- `statut` : `faite` | `refusee` (protocole ou plafond) | `erreur` (note/sélection/profil introuvable) ; `motif` l'explique.
- `cartes` : une entrée par bloc — `etape` (`suggestion`, `elements`, `echec`, `aucune`), `suggestion`, `alertes`, `elements` (résumé : liste proposée, la validation se fait dans la note), `liens` (concepts).
- Résumer s'arrête à l'étape `elements` : la validation des éléments clés reste dans la note.
- Le détail complet de l'exécution (appels, relances, tokens) est dans `logs/` — mettre le journal en niveau debug pendant les tests.

## Limites

- Obsidian ouvert, plugin chargé, interrupteur actif — sinon rien ne se passe (les commandes attendent).
- Latence : jusqu'à ~2 s avant prise en charge, plus la durée des appels API.
- Plafond par session (défaut 20) : au-delà, refus ; relancer Obsidian ou monter le plafond.
