# Repris d'Obsidian University Workflow — suivi des notes et page d'accueil du cours

Source : https://github.com/ABO896/obsidian-university-workflow (licence MIT, © 2026 Alvaro Balduz), lu le 03.12.2026. Seules deux idées sont retenues (décision de Vincent) ; le reste du dépôt (création et rangement des notes par Templater, révision espacée, note de préparation d'examen) n'est pas repris.

## 1. Propriétés de suivi (→ contrats communs, étape 3 du plan de fusion)

À ajouter au format des notes, à côté de `cours`, `seance`, `date_seance`, `sujets`, `moodle` :

| Propriété | Valeurs | Sens |
|---|---|---|
| `status` | `raw`, `draft`, `reviewed`, `complete` | où en est la note : brute (juste convertie), en cours, relue, terminée |
| `last_reviewed` | date AAAA-MM-JJ | dernière révision |
| `next_review` | date AAAA-MM-JJ | prochaine révision prévue |

Dans l'original, l'ordre des états sert aussi de liste de choix et de filtre ; les dates sont posées par un modèle « Mark Reviewed », non repris ici (à définir : qui pose `next_review`).

## 2. Page d'accueil du cours (→ note `Plan — <cours>`, en plus du Canvas)

Sections reprises, avec leurs requêtes Dataview d'origine (plugin Dataview requis). Les noms de propriétés et de types sont ceux de l'original (`course`, `type: lecture/concept`) : à traduire vers les conventions communes (`cours`, types de SmartExplorer) au moment de l'intégration. `FROM "<dossier>"` limite la recherche au dossier des notes du cours.

**À réviser aujourd'hui**
```
TABLE next_review AS "Due", last_reviewed AS "Last Reviewed"
FROM "<dossier>"
WHERE course = this.course AND type = "concept" AND typeof(date(next_review)) = "date" AND date(next_review) <= date(today)
SORT next_review ASC
```

**Nombre de notes par état** (dataviewjs)
```
const course = dv.current().course ?? "General";
const statuses = ["raw", "draft", "reviewed", "complete"];
const pages = dv.pages('"<dossier>"').where((p) => (p.course ?? "General") === course && p.status).array();
const counts = Object.fromEntries(statuses.map((s) => [s, 0]));
for (const p of pages) { if (p.status in counts) counts[p.status]++; }
dv.paragraph(statuses.map((s) => "**" + s + ":** " + counts[s]).join("  ·  "));
```

**Séances**
```
TABLE default(created, default(date, file.ctime)) AS "Created"
FROM "<dossier>"
WHERE course = this.course AND type = "lecture"
SORT default(created, default(date, file.ctime)) DESC
```

**Concepts**
```
TABLE default(created, default(date, file.ctime)) AS "Created"
FROM "<dossier>"
WHERE course = this.course AND type = "concept"
SORT default(created, default(date, file.ctime)) DESC
```

**Tâches ouvertes**
```
TASK FROM "<dossier>"
WHERE !completed AND course = this.course
SORT due ASC
```

Pour la fusion : les concepts vivent dans le Conceptual Vault de SmartExplorer (dossier commun à tous les cours), donc la requête « Concepts » et « À réviser » doit viser ce dossier et filtrer sur le cours, pas le dossier des séances.
