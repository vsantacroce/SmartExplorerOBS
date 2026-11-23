# Chantier 1 — Carte Moodle : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un bouton « Planifier » sur une page de cours Moodle produit, sans IA, une carte du cours (sections, ressources, reçues / placées / copie dans le vault, changements depuis la dernière fois), validée dans un onglet « Plan » du menu et écrite par Placer dans `<vault>\SmartExplorer\Plan\Moodle — <cours>.md`.

**Architecture:** L'extension capture le HTML de la page de cours et suit, par onglet, le dernier identifiant de ressource Moodle (`cmid`) vu dans les navigations. Le relais analyse le HTML (`moodle.py`), fusionne avec la carte précédente et calcule les états (`carte.py`), puis Placer écrit la note générée avec une règle de remplacement bornée (`placer.placer_genere`). Toute écriture dans le vault passe par le clic « Mettre à jour ».

**Tech Stack:** Python 3 stdlib (`html.parser`, `json`, `re`), extension Chromium Manifest V3 (`webNavigation`, `storage.session`, `scripting`), tests par script `tests\essai_plan.py` dans le style de `tests\essai.py`.

**Spec:** `docs/superpowers/specs/2026-11-22-plan-moodle-design.md`, sections 5, 6, 9, 10 (chantier 1) et 11.

## Global Constraints

- Python stdlib seulement dans `programme\` (PyMuPDF déjà toléré pour `decrire_pdf`) ; aucune IA dans ce chantier.
- La conversion ne connaît jamais le chemin du vault ; le relais ne lit dans le vault que les en-têtes YAML (lecture seule).
- Seul Placer écrit dans le vault, sur clic. Remplacement autorisé uniquement pour `<vault>\<dossier_depot>\Plan\Moodle — <cours>.md` et `Plan — <cours>.md` portant `type: carte-moodle` ou `type: plan-cours` (spec 6.7).
- Dossier de travail par cours : `<arrivee>\cours\<slug>\` avec `carte.json`, `historique\`, `journal.log` ; `slug = commun.nettoyer_nom(cours_vault)`.
- Clé d'une ressource : son `cmid` (chaîne de chiffres). Une ressource disparue est marquée `disparue_le`, jamais effacée.
- Les pages de test réelles `tests\moodle\*.html` restent hors dépôt (`.gitignore`) ; les tests committés utilisent `tests\fixtures\moodle_mini.html`, sans nom de personne.
- Textes de l'interface en français, dates affichées `JJ.MM.AAAA`.
- Commits avec la ligne `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`.

## Review Focus

1. Page de cours capturée alors que la session Moodle a expiré (page de connexion sans `li[data-for="section"]`) : le relais doit refuser avec « Cette page ne ressemble pas à une page de cours Moodle », sans créer de dossier de cours. Test en tâche 1 (`analyser` lève `ValueError`) et tâche 6 (réponse `ok: false`).
2. Deuxième cartographie où une section a été renommée mais garde son `data-id` : les ressources ne doivent pas apparaître comme déplacées. Test en tâche 2.
3. Ressource convertie avant cette version (fiche sans `moodle`) dont l'adresse `pluginfile.php` diffère de l'adresse `view.php` de la carte : elle ne doit pas être comptée reçue, et doit être proposée au rattachement manuel. Test en tâche 3.
4. Un fichier étranger nommé « Moodle — <cours>.md » déjà présent dans `SmartExplorer\Plan` (créé par Vincent par erreur) : Placer refuse, rien n'est écrit. Test en tâche 5.
5. Onglet ouvert depuis Moodle qui aboutit à un `pluginfile.php` sans jamais afficher `view.php` dans l'onglet lui-même (redirection dans un nouvel onglet) : le `cmid` doit venir de l'onglet ouvreur. Vérification manuelle décrite en tâche 7, test automatique impossible hors navigateur.

---

### Task 1: Analyse d'une page de cours Moodle (`moodle.py`)

**Files:**
- Create: `programme/moodle.py`
- Create: `tests/fixtures/moodle_mini.html`
- Create: `tests/essai_plan.py` (squelette : bac à sable + `verif`, comme `tests/essai.py`)

**Interfaces:**
- Produces: `moodle.analyser(html: str, url: str = "") -> dict` avec les clés `cours` (`{"id": "38378", "nom": str, "url": str, "annees": "2026-2027" | None}`), `sections` (liste ordonnée de `{"id": str, "ordre": int, "titre": str, "date_section": "JJ.MM.AAAA" | None, "resume": str, "liens": [str]}`), `ressources` (dict `cmid -> {"cmid", "type", "nom", "url", "section", "description", "dates": [str], "fichiers": []}`). Lève `ValueError("Cette page ne ressemble pas à une page de cours Moodle.")` si aucune section n'a `data-for="section"` ou si le `cours.id` est introuvable.
- Produces: `moodle.date_depuis_titre(titre: str, annees: str | None) -> str | None` : reconnaît « Mardi 15 septembre 2026 », « 28.09.2026 », « November 9 » / « 9 novembre » (sans année : première année de `annees` si mois ≥ 9, sinon la seconde ; `None` si `annees` absent).
- Produces: `moodle.CONVERTIBLES = ("resource", "url", "folder", "page", "book")` ; les `label` deviennent du texte de section (leur texte et leurs liens vont dans `sections[i].resume` / `liens`), jamais une ressource.

- [ ] **Step 1 : écrire la page de test `tests/fixtures/moodle_mini.html`**

Reproduire exactement le balisage observé (spec 6.1) : `<a href="https://moodle.test/course/view.php?id=4242">` dans l'en-tête, `<h1>Cours Test 2026-2027</h1>` dans `.page-header-headings`, 3 sections `li[data-for="section"]` : `data-id="1" data-number="0" data-sectionname="Généralités"`, `data-id="2" data-sectionname="Mardi 15 septembre 2026 : Introduction"`, `data-id="3" data-sectionname="Session 2 12.10.2026 : Agentic Workflows"` ; activités `li.activity.modtype_<type>[data-for="cmitem"][data-id]` : forum 101 (section 1), resource 102 « Syllabus » (section 1, `.resourcelinkdetails` « 97.1 Ko »), label 103 avec un lien `https://exemple.test/coursepack` (section 1), resource 104 « Slides séance 1 » et url 105 « Class SharePoint » (section 2), folder 106 « Case Guidelines » et quiz 107 (section 3). Un bloc `<div class="courseindex">` répète les `data-id` pour vérifier qu'il est ignoré. Chaque nom dans `<span class="instancename">Nom <span class="accesshide"> Fichier</span></span>`.

- [ ] **Step 2 : écrire les vérifications dans `tests/essai_plan.py`**

```python
import moodle  # après sys.path.insert(0, <install>/programme)
html = open(os.path.join(ICI, "fixtures", "moodle_mini.html"), encoding="utf-8").read()
a = moodle.analyser(html, "https://moodle.test/course/view.php?id=4242")
verif("cours", a["cours"] == {"id": "4242", "nom": "Cours Test 2026-2027", "url": "https://moodle.test/course/view.php?id=4242", "annees": "2026-2027"})
verif("3 sections ordonnées", [s["titre"] for s in a["sections"]] == ["Généralités", "Mardi 15 septembre 2026 : Introduction", "Session 2 12.10.2026 : Agentic Workflows"])
verif("dates de section", [s["date_section"] for s in a["sections"]] == [None, "15.09.2026", "12.10.2026"])
verif("6 ressources, le label n'en est pas une", sorted(a["ressources"]) == ["101", "102", "104", "105", "106", "107"])
r = a["ressources"]["102"]
verif("ressource 102", r["type"] == "resource" and r["nom"] == "Syllabus" and r["url"] == "https://moodle.test/mod/resource/view.php?id=102" and r["section"] == "1")
verif("lien du label dans la section", "https://exemple.test/coursepack" in a["sections"][0]["liens"])
verif("l'index latéral est ignoré", a["ressources"]["104"]["section"] == "2")
verif("date sans année", moodle.date_depuis_titre("Exercise Session - November 9", "2026-2027") == "09.11.2026")
verif("date sans année ni années de cours", moodle.date_depuis_titre("November 9", None) is None)
try:
    moodle.analyser("<html><body>Connexion</body></html>"); verif("refus page de connexion", False)
except ValueError as e:
    verif("refus page de connexion", "page de cours Moodle" in str(e))
```

Le script se termine par le bilan `OK n/m` et un code de sortie 1 s'il y a un échec, comme `tests/essai.py`.

- [ ] **Step 3 : lancer le test, vérifier l'échec**

Run: `python tests\essai_plan.py .` — Expected: `ModuleNotFoundError: moodle`.

- [ ] **Step 4 : implémenter `programme/moodle.py`**

Un `html.parser.HTMLParser` à pile d'éléments qui suit la profondeur ; entrer en mode « section » sur `li[data-for="section"]`, en mode « activité » sur `li[data-for="cmitem"]` (ignorer tout ce qui est sous un élément de classe `courseindex`). Le nom = texte du premier `span.instancename` sans ses `accesshide`. Les dates d'activité : texte des `.activity-dates` (liste vide sur les pages actuelles). `annees` = motif `\b(20\d\d)-(20\d\d)\b` dans le nom du cours.

- [ ] **Step 5 : lancer le test, vérifier la réussite ; puis l'essai sur les pages réelles si présentes**

Ajouter en fin de `essai_plan.py` : si `tests\moodle\` existe, analyser `afi.html`, `controle.html`, `ia.html` et vérifier `len(sections)` = 7, 12, 3 et que `ia` contient un `folder` et aucune ressource de type `label`. Run: `python tests\essai_plan.py .` — Expected: tous OK.

- [ ] **Step 6 : commit** — `git add programme/moodle.py tests/fixtures/moodle_mini.html tests/essai_plan.py` ; message « Carte Moodle : analyse d'une page de cours ».

---

### Task 2: Stockage par cours et différences (`carte.py`, partie 1)

**Files:**
- Create: `programme/carte.py`
- Modify: `programme/commun.py` (ajouter `dossier_cours`)
- Test: `tests/essai_plan.py`

**Interfaces:**
- Produces: `commun.dossier_cours(cfg, slug: str, *sous) -> str` = `<arrivee>\cours\<slug>\...` ; lève `ValueError` si `slug` ≠ `nettoyer_nom(slug)` ou vide.
- Produces: `carte.lire(cfg, slug) -> dict | None`, `carte.ecrire(cfg, carte: dict) -> None` (atomique, et copie datée `historique\carte-AAAAMMJJ-HHMMSS.json`), `carte.toutes(cfg) -> list[dict]`, `carte.par_moodle(cfg, moodle_id: str) -> dict | None`.
- Produces: `carte.fusionner(precedente: dict | None, analyse: dict, cours_vault: str, quand: str) -> dict` : carte au format spec 6.2 (`cours_moodle`, `cours_vault`, `derniere_carte`, `sections`, `ressources`, `differences`). Règles : ressource nouvelle → `premiere_vue = quand`, différence `nouvelle` ; présente → `derniere_vue = quand`, `disparue_le = None` ; absente → `disparue_le = quand` (une seule fois), différence `disparue` ; `section` changé → `deplacee` ; `nom` changé → `renommee` ; `dates` changé → `date_changee`. Les `differences` anciennes sont conservées, les nouvelles ajoutées avec `date = quand`. L'`etat` de chaque ressource est repris de la précédente (calculé en tâche 3).

- [ ] **Step 1 : écrire les vérifications**

```python
import carte
a1 = moodle.analyser(html, URL_MINI)
c1 = carte.fusionner(None, a1, "MAS1_IA", "2026-11-23T10:00:00")
verif("première carte : tout nouveau", len(c1["differences"]) == 6 and all(d["type"] == "nouvelle" for d in c1["differences"]))
a2 = copy.deepcopy(a1)
a2["sections"][1]["titre"] = "Mardi 15 septembre 2026 : Introduction (mise à jour)"   # renommée, même data-id
del a2["ressources"]["107"]                                                              # quiz disparu
a2["ressources"]["104"]["section"] = "3"                                                 # slides déplacées
a2["ressources"]["108"] = {**a2["ressources"]["105"], "cmid": "108", "nom": "Corrigé", "url": "https://moodle.test/mod/resource/view.php?id=108", "type": "resource"}
c2 = carte.fusionner(c1, a2, "MAS1_IA", "2026-11-30T10:00:00")
nouvelles = [d for d in c2["differences"] if d["date"] == "2026-11-30T10:00:00"]
verif("différences de la 2e carte", sorted((d["type"], d["cmid"]) for d in nouvelles) == [("deplacee", "104"), ("disparue", "107"), ("nouvelle", "108")])
verif("section renommée sans fausse différence", not any(d["cmid"] == "102" for d in nouvelles))
verif("ressource disparue conservée", c2["ressources"]["107"]["disparue_le"] == "2026-11-30T10:00:00")
verif("premiere_vue conservée", c2["ressources"]["102"]["premiere_vue"] == "2026-11-23T10:00:00")
carte.ecrire(CFG, c2)
verif("carte relue et historique", carte.lire(CFG, "MAS1_IA")["cours_moodle"]["id"] == "4242" and len(os.listdir(commun.dossier_cours(CFG, "MAS1_IA", "historique"))) == 1)
verif("retrouvée par identifiant Moodle", carte.par_moodle(CFG, "4242")["cours_vault"] == "MAS1_IA")
```

`CFG` = configuration du bac à sable (vault de test avec `MAS1_IA` et `MAS1_Séminaire de restructuration`, `arrivee` dans le bac).

- [ ] **Step 2 : lancer, vérifier l'échec** — Expected: `ModuleNotFoundError: carte`.
- [ ] **Step 3 : implémenter `commun.dossier_cours` et `carte.py` (lire, ecrire, toutes, par_moodle, fusionner)**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Carte Moodle : stockage par cours et différences ».

---

### Task 3: État des ressources — reçue, placée, copie dans le vault (`carte.py`, partie 2)

**Files:**
- Modify: `programme/carte.py`
- Test: `tests/essai_plan.py`

**Interfaces:**
- Consumes: `commun.toutes_les_fiches(cfg)` ; champs de fiche `moodle = {"cmid": str, "cours": slug}` (posé en tâche 6), `url`, `etat`, `chemin_vault`, `nom`.
- Produces: `carte.index_vault(cfg) -> dict` : `{"source": {url: chemin_relatif}, "moodle": {cmid: chemin_relatif}}` construit en lisant seulement l'en-tête YAML (2 Ko max) des `.md` du vault hors `<dossier_depot>` et hors dossiers `.`, avec cache `<arrivee>\cache_vault.json` (clé chemin → mtime, source, moodle) ; propriétés lues : `source`, `url`, `moodle`.
- Produces: `carte.calculer_etats(cfg, carte: dict, fiches: list[dict]) -> dict` : remplit `ressources[cmid].etat = {"recu": [id_fiche...], "place": [chemin_vault...], "copie_vault": chemin | None, "ressemble": [{"id": id_fiche, "nom": str}]}` et retourne `{"total": n, "recues": n, "placees": n, "a_envoyer": [cmid...]}`. Reçue si une fiche a `moodle.cmid == cmid` ou `fiche.url == ressource.url` ou `fiche.url` dans les `fichiers[*].url` de la ressource. `a_envoyer` = ressources non disparues, de type dans `moodle.CONVERTIBLES`, ni reçues ni avec copie dans le vault. `ressemble` = fiches placées du même `cours` dont `nom` partage ≥ 50 % des mots (`commun._mots`) avec le nom de la ressource, sans être reçues.

- [ ] **Step 1 : écrire les vérifications**

Préparer dans le bac : une fiche `placee` avec `moodle = {"cmid": "102", "cours": "MAS1_IA"}`, `chemin_vault = "SmartExplorer/Syllabus.md"`, `cours = "MAS1_IA"` ; une fiche `prete` avec `url = "https://moodle.test/mod/url/view.php?id=105"` et sans `moodle` ; une fiche `placee` sans `moodle`, `nom = "Slides séance 1 (v2)"`, `url = "https://moodle.test/pluginfile.php/9/mod_resource/content/1/slides1.pdf"`, `cours = "MAS1_IA"` ; dans le vault, `MAS1_IA\Mes notes\Case.md` avec l'en-tête `---\nmoodle: "106"\n---` et `MAS1_IA\Cours.md` avec `source: "https://moodle.test/mod/resource/view.php?id=108"`.

```python
idx = carte.index_vault(CFG)
verif("index du vault : moodle et source", idx["moodle"]["106"].endswith("Case.md") and idx["source"]["https://moodle.test/mod/resource/view.php?id=108"].endswith("Cours.md"))
bilan = carte.calculer_etats(CFG, c2, commun.toutes_les_fiches(CFG))
r = c2["ressources"]
verif("102 reçue et placée par cmid", r["102"]["etat"]["recu"] and r["102"]["etat"]["place"] == ["SmartExplorer/Syllabus.md"])
verif("105 reçue par adresse", r["105"]["etat"]["recu"] and not r["105"]["etat"]["place"])
verif("104 pas reçue (pluginfile ≠ view.php) mais ressemble", not r["104"]["etat"]["recu"] and r["104"]["etat"]["ressemble"][0]["nom"] == "Slides séance 1 (v2)")
verif("106 copie dans le vault", r["106"]["etat"]["copie_vault"].endswith("Case.md"))
verif("108 copie dans le vault par source", r["108"]["etat"]["copie_vault"].endswith("Cours.md"))
verif("à envoyer = 104 seulement (forum/quiz exclus, 107 disparue)", bilan["a_envoyer"] == ["104"] and bilan["total"] == 6 and bilan["recues"] == 2)
verif("cache écrit", os.path.isfile(os.path.join(CFG["arrivee"], "cache_vault.json")))
```

- [ ] **Step 2 : lancer, vérifier l'échec** — Expected: `AttributeError: module 'carte' has no attribute 'index_vault'`.
- [ ] **Step 3 : implémenter `index_vault` et `calculer_etats`.**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Carte Moodle : état reçue / placée / copie dans le vault ».

---

### Task 4: Rendu de la note « Moodle — <cours>.md » (`carte.py`, partie 3)

**Files:**
- Modify: `programme/carte.py`
- Test: `tests/essai_plan.py`

**Interfaces:**
- Produces: `carte.rendre(carte: dict, bilan: dict, cfg: dict) -> str` : Markdown au format spec 6.4. En-tête YAML `type: carte-moodle`, `cours`, `source`, `mise_a_jour` (`JJ.MM.AAAA HH:MM`). Puis `# Moodle — <cours_vault>`, ligne de bilan `> N ressources · n reçues · n placées · **n à envoyer**`, section `## À envoyer` (cases `- [ ]`, nom lié à l'adresse Moodle, titre de section, type en clair : « PDF/Fichier », « Lien », « Dossier », « Page »), une section `## <titre>` par section Moodle dans l'ordre avec, par ressource non disparue : `- [x]` si placée (lien `[[nom de la note]]`, « placée le JJ.MM.AAAA ») ou copie dans le vault (lien `[[nom]]`, « copie dans le vault »), `- [ ]` sinon ; types non convertibles en italique avec leur nature (« forum », « quiz », « lien externe ») et leurs dates ; ressemblances en fin de ligne « ressemble à : <nom> ». Dernière section `## Changements depuis la dernière carte (<JJ.MM.AAAA>)` avec les différences dont la date est la dernière cartographie, ou « Aucun » ; les disparues y figurent.
- Produces: `carte.nom_note(carte) -> str` = `"Moodle — " + cours_vault + ".md"`.

- [ ] **Step 1 : écrire les vérifications**

```python
md = carte.rendre(c2, bilan, CFG)
verif("en-tête de la note", md.startswith("---\ntype: carte-moodle\n") and 'cours: "MAS1_IA"' in md)
verif("bilan", "> 6 ressources · 2 reçues · 1 placée · **1 à envoyer**" in md)
verif("à envoyer", "## À envoyer\n- [ ] [Slides séance 1](https://moodle.test/mod/resource/view.php?id=104)" in md)
verif("placée liée", "- [x] Syllabus → [[Syllabus]] · placée le" in md)
verif("copie dans le vault liée", "[[Case]] · copie dans le vault" in md)
verif("forum non convertible", "*Annonces* — forum" in md)
verif("changements", "## Changements depuis la dernière carte (23.11.2026)" in md and "Disparue : « Quiz 1 »" in md and "Déplacée : « Slides séance 1 »" in md)
verif("nom de la note", carte.nom_note(c2) == "Moodle — MAS1_IA.md")
```

(Le libellé de la quiz dans la page de test est « Quiz 1 ». Le pluriel « placée(s) » suit le nombre.)

- [ ] **Step 2 : lancer, vérifier l'échec.** — Expected: `AttributeError: ... 'rendre'`.
- [ ] **Step 3 : implémenter `rendre` et `nom_note`.**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Carte Moodle : rendu de la note générée ».

---

### Task 5: Règle de remplacement de Placer (`placer.placer_genere`)

**Files:**
- Modify: `programme/placer.py` (après `placer`, avant `lien_obsidian`)
- Test: `tests/essai_plan.py`

**Interfaces:**
- Produces: `placer.placer_genere(cfg, slug: str, textes: dict[str, str]) -> list[str]` : écrit chaque `nom_fichier -> contenu` dans `<vault>\<dossier_depot>\Plan\`, retourne les chemins relatifs au vault. Refus (`placer.Refus`) si : `slug` n'est pas un cours de `commun.liste_cours(cfg)` ; un nom n'est pas exactement `"Moodle — " + slug + ".md"` ou `"Plan — " + slug + ".md"` ; le contenu ne commence pas par `---\ntype: carte-moodle\n` ou `---\ntype: plan-cours\n` ; un fichier existe déjà à cet emplacement **sans** cette même propriété `type` dans ses 2 premiers Ko. Écriture : chaque fichier est d'abord écrit dans `<arrivee>\cours\<slug>\_a_placer\<nom>` puis `os.replace` vers la destination (`Plan\` créé au besoin). Journal `places` : `plan\t<slug>\t<noms>`.

- [ ] **Step 1 : écrire les vérifications**

```python
import placer
nom = "Moodle — MAS1_IA.md"
chem = placer.placer_genere(CFG, "MAS1_IA", {nom: md})
dest = os.path.join(VAULT, "SmartExplorer", "Plan", nom)
verif("note générée écrite", chem == ["SmartExplorer\\Plan\\" + nom] and open(dest, encoding="utf-8").read() == md)
md2 = md.replace("**1 à envoyer**", "**0 à envoyer**")
placer.placer_genere(CFG, "MAS1_IA", {nom: md2})
verif("remplacement de la note générée", "**0 à envoyer**" in open(dest, encoding="utf-8").read())
for cas, args in {"cours inconnu": ("Inventé", {nom: md}), "nom non autorisé": ("MAS1_IA", {"Autre.md": md}),
                  "contenu sans type": ("MAS1_IA", {nom: "# bonjour"})}.items():
    try: placer.placer_genere(CFG, *args); verif("refus : " + cas, False)
    except placer.Refus: verif("refus : " + cas, True)
etranger = os.path.join(VAULT, "SmartExplorer", "Plan", "Moodle — MAS1_Séminaire de restructuration.md")
open(etranger, "w", encoding="utf-8").write("# Mes notes à moi\n")
try: placer.placer_genere(CFG, "MAS1_Séminaire de restructuration", {os.path.basename(etranger): md.replace("MAS1_IA", "MAS1_Séminaire de restructuration")}); verif("refus : fichier étranger", False)
except placer.Refus: verif("refus : fichier étranger", open(etranger, encoding="utf-8").read() == "# Mes notes à moi\n")
```

- [ ] **Step 2 : lancer, vérifier l'échec** — Expected: `AttributeError: ... 'placer_genere'`.
- [ ] **Step 3 : implémenter `placer_genere` ; mettre à jour la docstring de `placer.py` (règle 3 : exception bornée pour `Plan\`).**
- [ ] **Step 4 : lancer, vérifier la réussite.**
- [ ] **Step 5 : commit** — « Placer : remplacement borné des notes générées de SmartExplorer/Plan ».

---

### Task 6: Actions du relais

**Files:**
- Modify: `programme/relais.py` (`action_envoyer` lignes 103-153, `ACTIONS` ligne 235, docstring)
- Test: `tests/essai_plan.py` (via `appel()` comme dans `essai.py`)

**Interfaces:**
- Consumes: `moodle.analyser`, `carte.*`, `placer.placer_genere`, `commun.proposer_cours`.
- Produces, actions du relais (message → réponse) :
  - `cartographier {html, url, titre, cours_vault?}` : analyse ; si `carte.par_moodle(id)` existe ou `cours_vault` donné (et dans `liste_cours`) → fusion, états, écriture, journal `cours/<slug>/journal.log` ligne `cartographie\t<n ressources>\t<n différences>` ; réponse `{ok, slug, bilan, differences_nouvelles: [...]}`. Sinon → le HTML est gardé dans `<arrivee>\cours\_attente\<moodle_id>.html` et la réponse est `{ok: true, besoin_cours: true, moodle_id, cours_moodle: {...}, cours_propose: str | None}` ; un second appel `cartographier {moodle_id, cours_vault}` sans `html` relit le fichier d'attente et le supprime. `ValueError` de l'analyse → `{ok: false, erreur: "Cette page ne ressemble pas à une page de cours Moodle."}`.
  - `plan_etat {}` : `{ok, cours: [{slug, cours_moodle, derniere_carte, derniere_note, bilan, a_envoyer: [{cmid, nom, url, type, section}], differences_nouvelles, ressemblances: [{cmid, nom, candidats: [{id, nom}]}], a_mettre_a_jour: bool}]}` ; `a_mettre_a_jour` = aucune note écrite ou `derniere_note < derniere_carte` ou un rattachement depuis. Les états sont recalculés à chaque appel (`calculer_etats`, puis `carte.ecrire` seulement si quelque chose a changé).
  - `rattacher {slug, cmid, id}` : pose `fiche.moodle = {"cmid", "cours": slug}` sur la fiche, journal, réponse `{ok}`.
  - `mettre_a_jour {slug}` : états, rendu, `placer_genere`, `carte["derniere_note"] = maintenant`, réponse `{ok, chemins, lien}` (`placer.lien_obsidian` sur la note).
  - `dossier_fichiers {moodle_id, cmid, fichiers: [{nom, url}]}` : complète `ressources[cmid].fichiers` de la carte du cours (par `par_moodle`), réponse `{ok, nombre}`.
  - `envoyer` : accepte `moodle: {cmid, cours_id}` ; si `cours_id` correspond à une carte, `fiche.moodle = {"cmid": str, "cours": slug}` et `cours_propose` prend `cours_vault` de la carte quand `proposer_cours` ne trouve rien ; `fiche.moodle` ajouté à `resume_fiche`.
  - `ouvrir {quoi: "plan", slug}` : ouvre la note générée dans Obsidian.

- [ ] **Step 1 : écrire les vérifications (second bac à sable `tests\bac_plan_relais`, vide de fiches, relais réel, HTML de la page de test)**

```python
r = appel({"action": "cartographier", "html": html, "url": URL_MINI, "titre": "Cours Test"})
verif("cours à confirmer", r["ok"] and r["besoin_cours"] and r["moodle_id"] == "4242")
r = appel({"action": "cartographier", "moodle_id": "4242", "cours_vault": "MAS1_IA"})
verif("carte créée après confirmation", r["ok"] and r["slug"] == "MAS1_IA" and r["bilan"]["total"] == 6)
verif("fichier d'attente supprimé", not os.listdir(os.path.join(ARRIVEE, "cours", "_attente")))
r = appel({"action": "cartographier", "html": "<html>Connexion</html>", "url": URL_MINI})
verif("refus page non Moodle", not r["ok"] and "page de cours Moodle" in r["erreur"] and not os.path.isdir(os.path.join(ARRIVEE, "cours", "_attente", "x")))
r = appel({"action": "envoyer", "type": "pdf", "nom_fichier": "s1.pdf", "donnees": PDF_B64, "titre": "Slides séance 1",
           "url": "https://moodle.test/pluginfile.php/9/x/slides1.pdf", "moodle": {"cmid": "104", "cours_id": "4242"}})
verif("fiche avec moodle et cours proposé", r["ok"])
f = attendre(r["id"]); verif("fiche.moodle", f["moodle"] == {"cmid": "104", "cours": "MAS1_IA"} and f["cours_propose"] == "MAS1_IA")
e = appel({"action": "plan_etat"}); c = e["cours"][0]
verif("plan_etat : 104 reçue, à mettre à jour", "104" not in [x["cmid"] for x in c["a_envoyer"]] and c["a_mettre_a_jour"])
r = appel({"action": "rattacher", "slug": "MAS1_IA", "cmid": "105", "id": f["id"]})   # rattachement manuel (test du mécanisme)
verif("rattacher", r["ok"] and appel({"action": "etat"})["actives"][0]["moodle"]["cmid"] == "105")
r = appel({"action": "dossier_fichiers", "moodle_id": "4242", "cmid": "106", "fichiers": [{"nom": "a.pdf", "url": "https://moodle.test/pluginfile.php/1/a.pdf"}]})
verif("fichiers du dossier", r["ok"] and r["nombre"] == 1)
r = appel({"action": "mettre_a_jour", "slug": "MAS1_IA"})
dest = os.path.join(VAULT, "SmartExplorer", "Plan", "Moodle — MAS1_IA.md")
verif("note écrite par Mettre à jour", r["ok"] and os.path.isfile(dest) and r["lien"].startswith("obsidian://"))
verif("plus rien à mettre à jour", not appel({"action": "plan_etat"})["cours"][0]["a_mettre_a_jour"])
```

- [ ] **Step 2 : lancer, vérifier l'échec** — Expected: `{"ok": false, "erreur": "action inconnue"}` sur `cartographier`.
- [ ] **Step 3 : implémenter les actions dans `relais.py`** (nouvelles fonctions `action_cartographier`, `action_plan_etat`, `action_rattacher`, `action_mettre_a_jour`, `action_dossier_fichiers` ; compléter `action_envoyer`, `action_ouvrir`, `resume_fiche`, `ACTIONS` et la docstring).
- [ ] **Step 4 : lancer `python tests\essai_plan.py .` et `python tests\essai.py .`** — Expected: tous OK dans les deux (non-régression).
- [ ] **Step 5 : commit** — « Relais : actions cartographier, plan_etat, rattacher, mettre_a_jour, dossier_fichiers ».

---

### Task 7: Extension — suivi des identifiants Moodle et capture « Planifier » (`fond.js`, `manifest.json`)

**Files:**
- Modify: `extension/manifest.json` (permissions : ajouter `"webNavigation"`)
- Modify: `extension/fond.js` (`convertir` lignes 130-178, `onMessage` lignes 195-204)

**Interfaces:**
- Produces, dans `fond.js` : table `suivi` dans `chrome.storage.session` sous la clé `moodle` : `{ [tabId]: { cmid, type, cours_id, le } }`. `chrome.webNavigation.onCommitted` (frameId 0) : adresse `/mod/(\w+)/view\.php\?id=(\d+)` → `cmid`, `type` ; `/course/view\.php\?id=(\d+)` → `cours_id` (conservé pour les navigations suivantes du même onglet). `chrome.tabs.onCreated` avec `openerTabId` → copie de l'entrée de l'ouvreur. `chrome.tabs.onRemoved` → suppression.
- Produces : quand `type === "folder"`, injection de `pageListerDossier()` qui retourne `[{nom, url}]` depuis `a[href*="pluginfile.php"]` de la page, envoyé au relais en `dossier_fichiers`.
- Produces : `convertir(tab)` ajoute `moodle: {cmid, cours_id}` au message `envoyer` si l'entrée de l'onglet existe (le `cours_id` peut venir seul).
- Produces : commande `{cmd: "planifier", tabId}` → `planifier(tab)` : injecte `() => "<!doctype html>\n" + document.documentElement.outerHTML` (pas d'images), envoie `cartographier {html, url, titre}`, écrit le résultat dans `chrome.storage.local.dernierPlan = {etat: "ok"|"erreur"|"besoin_cours", message, reponse, le}`. Commande `{cmd: "planifier_confirmer", moodle_id, cours_vault}` → même action avec ces champs, même `dernierPlan`.

- [ ] **Step 1 : ajouter la permission `webNavigation` dans `manifest.json` et passer la version à `0.2.0`.**
- [ ] **Step 2 : implémenter le suivi des onglets, `pageListerDossier`, `planifier`, et l'ajout de `moodle` dans `convertir`.**
- [ ] **Step 3 : vérification manuelle dans Brave** (recharger l'extension) : ouvrir une page de cours Moodle, cliquer un PDF qui s'ouvre dans un nouvel onglet, puis dans le service worker (`brave://extensions` → « service worker ») exécuter `chrome.storage.session.get("moodle")` et vérifier que l'onglet du PDF porte le `cmid` de la ressource cliquée et le `cours_id`. Ouvrir un dossier Moodle et vérifier dans `Documents\Obsidian-Arrivée\cours\<slug>\carte.json` que `fichiers` est rempli (après la tâche 8 pour le bouton). Noter le résultat dans le message de commit.
- [ ] **Step 4 : commit** — « Extension : suivi des identifiants Moodle par onglet et capture Planifier ».

---

### Task 8: Extension — bouton « Planifier » et onglet « Plan » (`menu.html`, `menu.js`, `menu.css`)

**Files:**
- Modify: `extension/menu.html` (onglets ligne 9-12, carte page lignes 15-19, nouvelle section `#vue-plan`, nouveau template `#modele-cours-plan`)
- Modify: `extension/menu.js` (`initPage` lignes 42-62, onglets lignes 311-315, `charger` lignes 294-309 ; nouvelles fonctions `afficherPlan`, `carteCoursPlan`)
- Modify: `extension/menu.css`

**Interfaces:**
- Consumes : actions `plan_etat`, `rattacher`, `mettre_a_jour`, `ouvrir {quoi: "plan"}` ; commandes `planifier`, `planifier_confirmer` ; `chrome.storage.local.dernierPlan`.
- Produces : dans la carte de la page courante, un bouton `#btn-planifier` « Planifier ce cours » visible seulement si `tab.url` contient `/course/view.php` ; la pastille affiche alors « Cours Moodle ». Clic → `planifier`. Si `dernierPlan.etat === "besoin_cours"` : un `<select>` des cours du vault pré-sélectionné sur `cours_propose` et un bouton « Confirmer le cours » → `planifier_confirmer`. Statut sous le bouton (`#statut-plan`), même style que `#statut-envoi`.
- Produces : troisième onglet « Plan » (`data-vue="plan"`, `#vue-plan`). Une carte par cours : titre = `cours_vault`, ligne « Carte du JJ.MM.AAAA HH:MM · n reçues / N · n à envoyer », liste des différences nouvelles (5 max, « … et n autres »), liste « À envoyer » avec un bouton **Ouvrir** par ressource (`chrome.tabs.create({url})` ; le `cmid` est écrit dans la table de suivi par `fond.js` via la navigation), ressemblances avec un `<select>` de candidats et un bouton **Rattacher**, boutons **Mettre à jour** (actif si `a_mettre_a_jour`, statut « Note mise à jour dans <chemin> » puis `ouvrir`) et **Ouvrir la note**. Sans cours cartographié : « Ouvrez une page de cours Moodle et cliquez Planifier ce cours. »
- Produces : `charger()` appelle aussi `plan_etat` quand l'onglet Plan est visible ou au premier chargement ; l'onglet Plan porte un compteur `(n)` = cours avec `a_mettre_a_jour`.

- [ ] **Step 1 : HTML et CSS** — ajouter l'onglet, la section, le template et les styles (`.carte.cours-plan .diff`, `.a-envoyer li`, réutiliser `.pastille`, `.boutons`, `.statut`).
- [ ] **Step 2 : `menu.js`** — `initPage` : détection `/course/view.php`, bouton Planifier et confirmation du cours via `dernierPlan` (écouter `chrome.storage.onChanged` pour `dernierPlan`, comme `dernierEnvoi`) ; `afficherPlan()` et `carteCoursPlan(c)` ; bascule d'onglets à trois vues.
- [ ] **Step 3 : vérification manuelle dans Brave** : (a) page de cours → Planifier → confirmation du cours → carte « n ressources » ; (b) onglet Plan → Mettre à jour → la note « Moodle — <cours> » s'ouvre dans Obsidian et liste les sections ; (c) Ouvrir une ressource « à envoyer » → Convertir → après conversion, la ressource n'est plus « à envoyer » et Mettre à jour redevient actif ; (d) relancer Planifier sans changement → « Changements : aucun ». Consigner ces quatre résultats dans le commit.
- [ ] **Step 4 : copier `extension\` dans `%LOCALAPPDATA%\EnvoyerObsidian\extension` et `programme\*.py` dans `...\programme` (installation actuelle), recharger l'extension.**
- [ ] **Step 5 : commit** — « Menu : bouton Planifier et onglet Plan ».

---

### Task 9: Documentation et non-régression finale

**Files:**
- Modify: `README.md` (sections « Utiliser », « Ce qui écrit où », « Limites connues »)
- Modify: `docs/Workflow.md` (ajouter le flux Planifier → Plan → Mettre à jour)
- Modify: `installer.ps1` seulement si la copie du programme n'inclut pas automatiquement les nouveaux fichiers (`moodle.py`, `carte.py`) — vérifier d'abord.

- [ ] **Step 1 : README** — ajouter « Planifier ce cours » dans « Utiliser », la ligne `Placer (Mettre à jour) | <vault>\SmartExplorer\Plan\ seulement ; remplace uniquement les notes générées` dans « Ce qui écrit où », et dans les limites : « dates des ressources lues dans les titres de section ; fichiers d'un dossier Moodle connus à sa première ouverture ».
- [ ] **Step 2 : Workflow.md** — un paragraphe et un schéma texte du flux Planifier.
- [ ] **Step 3 : vérifier `installer.ps1`** (`Copy-Item ... programme`) copie tout le dossier ; sinon ajouter les fichiers.
- [ ] **Step 4 : lancer `python tests\essai.py .`, `python tests\essai_squelette.py .`, `python tests\essai_progression.py .`, `python tests\essai_plan.py .`** — Expected: tous OK.
- [ ] **Step 5 : commit** — « Chantier 1 : documentation de la carte Moodle » ; puis `git push`.
