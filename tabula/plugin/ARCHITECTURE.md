# Architecture — plugin « MagnaTabula »

Carte des modules et règles de dépendance. Vérifiée par `outils/verifier_dependances.py`, lancé avant chaque livraison : si le code et cette carte divergent, le script échoue. Chaque fichier de `src/` porte un en-tête standard (Rôle / Entrées / Sorties / Dépendances / Invariants).

## Les couches

```mermaid
flowchart TD
  subgraph APP["application (seule couche qui connaît tout)"]
    MAIN[main.ts]
    REG[reglages.ts]
    IDX[index-concepts.ts]
    TEL[telecommande.ts]
  end
  subgraph OPT["options (une par fichier, isolées entre elles)"]
    RGS[registre.ts]
    CORR[corriger.ts]
    RES[resumer.ts]
    CONC[concepts.ts]
    PL[prompt-libre.ts]
  end
  MOT[moteur.ts]
  subgraph NOY["noyau"]
    PREP[preparation.ts]
    REE[reecriture.ts]
    OPTC[option.ts — contrat]
    JRN[journal.ts]
    RGL[reglages.ts]
  end
  subgraph UI["ui"]
    CART[cartes.ts]
    PAST[pastille.ts]
  end
  subgraph IA["ia"]
    API[api.ts]
    SCH[schema.ts]
  end
  subgraph CORE["core (sans IA, sans Obsidian)"]
    PROT[protection.ts]
    NORM[normalise.ts]
    DEC[decoupage.ts]
    CTRL[controles.ts]
    CCPT[concepts.ts]
  end
  CH[charte.ts → generated/]

  MAIN --> RGS
  MAIN --> MOT
  MAIN --> TEL
  TEL --> MOT
  RGS --> CORR & RES & CONC & PL
  CORR & RES & CONC & PL --> NOY
  MOT --> NOY & UI & IA & CORE
  NOY --> CORE & IA & CH
  UI --> CORE & NOY
  IA --> CH & JRN
  CORE --> CH
```

Le moteur ne connaît aucune option : `main.ts` (ou le banc) lui injecte la liste du registre. Les cartes (ui) rendent par étape, jamais par import d'option.

## Règles de dépendance (section lue par le vérificateur)

```json
{
  "couches": {
    "charte":  { "fichiers": ["src/charte.ts"],          "autorise": ["generated"] },
    "core":    { "fichiers": ["src/core/*"],             "autorise": ["charte", "core"] },
    "ia":      { "fichiers": ["src/ia/*"],               "autorise": ["charte", "core", "ia", "noyau"] },
    "noyau":   { "fichiers": ["src/noyau/*"],            "autorise": ["charte", "core", "ia", "noyau", "ui"] },
    "ui":      { "fichiers": ["src/ui/*"],               "autorise": ["core", "noyau", "ui"] },
    "moteur":  { "fichiers": ["src/moteur.ts"],          "autorise": ["charte", "core", "ia", "noyau", "ui"] },
    "options": { "fichiers": ["src/options/*"],          "autorise": ["charte", "core", "ia", "noyau", "ui"] },
    "app":     { "fichiers": ["src/main.ts", "src/reglages.ts", "src/index-concepts.ts", "src/telecommande.ts", "src/auto.ts", "src/vue-discussion.ts", "src/vue-arbre.ts", "src/plan-matiere.ts", "src/vue-plan-matiere.ts", "src/vue-coffre.ts", "src/banc.ts", "src/vue-banc.ts"], "autorise": ["charte", "core", "ia", "noyau", "ui", "moteur", "options", "app"] }
  },
  "interdits_durs": [
    "une option n'importe jamais une autre option (seul src/options/registre.ts importe les options)",
    "noyau, core, ia, ui et moteur n'importent jamais src/options/*"
  ]
}
```

En clair : supprimer une option = supprimer son fichier dans `src/options/` et sa ligne dans `registre.ts`. Rien d'autre ne la mentionne, le vérificateur le garantit.

## Où vivent les données

| Donnée | Où | Qui écrit |
|---|---|---|
| Règles, seuils, consignes, schémas | `../skill/charte.yaml` (+ `agents/*.md`), compilés dans `src/generated/` | l'utilisateur ; build |
| Réglages + cartes en attente + orphelines | `data.json` du plugin | moteur (debounce) |
| Journal d'exécution | `logs/<date>_run-<id>.jsonl` du plugin | noyau/journal (rotation) |
| Clé API | coffre à secrets d'Obsidian | jamais le plugin |
| Les notes | vault | uniquement `accepter()` (une édition, Ctrl+Z) |

## Chaîne de livraison

`npm test` (23 tests) → `npm run banc` + `node test/banc/scenario.cjs` (30 vérifications) → `python3 outils/verifier_dependances.py` → entrée CHANGELOG → `npm run build` → ZIP.
