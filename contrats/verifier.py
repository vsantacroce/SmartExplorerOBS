"""Vérifie que l'extension, le relais et Tabula suivent les contrats de contrats/.

    python contrats/verifier.py                 vérifie tout
    python contrats/verifier.py --accepter NOM  verrouille un contrat (avec l'accord du propriétaire)

Code de sortie : 0 si aucune rupture et tous les contrats verrouillés, 1 sinon.
Lecture seule : ne touche qu'à contrats/verrou.json, et seulement avec --accepter.
"""
import hashlib
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
CONTRATS = ("relais", "dossiers", "note", "concept")


def lire(*chemin):
    with open(os.path.join(RACINE, *chemin), encoding="utf-8") as f:
        return f.read()


def contrat(nom):
    with open(os.path.join(ICI, nom + ".json"), encoding="utf-8") as f:
        return json.load(f)


def empreinte(nom):
    with open(os.path.join(ICI, nom + ".json"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def charger_verrou():
    try:
        with open(os.path.join(ICI, "verrou.json"), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def chercher(motif, texte, quoi, drapeaux=re.M):
    m = re.search(motif, texte, drapeaux)
    if not m:
        raise LookupError(quoi + " introuvable")
    return m.group(1)


def valeur_yaml(texte, section, cle):
    """Valeur d'une clé de premier niveau sous une section de premier niveau (YAML simple, sans dépendance)."""
    bloc = chercher(r"^" + section + r":[^\n]*\n((?:[ \t]+[^\n]*\n|[ \t]*\n)+)", texte, "section " + section)
    v = chercher(r"^[ \t]+" + cle + r":[ \t]*([^#\n]*)", bloc, section + "." + cle).strip()
    return v.strip("'\"")


class Rapport:
    def __init__(self):
        self.lignes, self.ruptures, self.ecarts = [], 0, 0

    def conforme(self, c, point, detail=""):
        self.lignes.append(f"  ✓ {c}.{point}" + (f" — {detail}" if detail else ""))

    def ecart(self, c, point, detail):
        self.ecarts += 1
        self.lignes.append(f"  ~ {c}.{point} — écart connu : {detail}")

    def rupture(self, c, point, detail):
        self.ruptures += 1
        self.lignes.append(f"  ✗ {c}.{point} — RUPTURE : {detail}")


def juger(r, c, point, attendu, trouve, ecarts, cote):
    """Compare une valeur trouvée dans un module à la valeur du contrat, en tenant compte des écarts connus."""
    if trouve == attendu:
        r.conforme(c, point, cote)
        return
    for e in ecarts:
        if e["point"] == point and e.get("valeur") == trouve and e.get("cote", cote) == cote:
            r.ecart(c, point, f"{cote} a « {trouve} », contrat « {attendu} » ({e['resolution']})")
            return
    r.rupture(c, point, f"{cote} a « {trouve} », contrat « {attendu} », écart non déclaré")


def verifier_relais(r):
    c = contrat("relais")
    attendu = set(c["actions"])
    src = lire("programme", "relais.py")
    bloc = chercher(r"^ACTIONS = \{(.*?)\n\n", src, "table ACTIONS du relais", re.M | re.S)
    relais = set(re.findall(r'"([a-z_]+)":(?!\s*(?:True|False)\b)', bloc))
    ext = set()
    for f in ("fond.js", "menu.js"):
        ext |= set(re.findall(r'action:\s*"([a-z_]+)"', lire("extension", f)))
    for a in sorted(attendu - relais):
        r.rupture("relais", a, "dans le contrat, absente du relais")
    for a in sorted(relais - attendu):
        r.rupture("relais", a, "acceptée par le relais, absente du contrat")
    for a in sorted(ext - attendu):
        r.rupture("relais", a, "envoyée par l'extension, absente du contrat")
    if attendu == relais and ext <= attendu:
        r.conforme("relais", "actions", f"{len(attendu)} actions, {len(ext)} utilisées par l'extension")


def verifier_dossiers(r):
    c = contrat("dossiers")
    ch, ecarts = c["chemins"], c["ecarts_connus"]
    commun, concepts, placer = lire("programme", "commun.py"), lire("programme", "concepts.py"), lire("programme", "placer.py")
    depot = chercher(r'setdefault\("dossier_depot",\s*"([^"]+)"\)', commun, "dossier_depot du relais")
    juger(r, "dossiers", "depot", ch["depot"], depot, ecarts, "relais")
    dossier = chercher(r'^DOSSIER = "([^"]+)"', concepts, "DOSSIER des concepts")
    genres = json.loads(chercher(r"^DOSSIERS = (\{[^}]*\})", concepts, "DOSSIERS des concepts"))
    juger(r, "dossiers", "concepts_notions", ch["concepts_notions"], f"{depot}/{dossier}/{genres['notions']}", ecarts, "relais")
    juger(r, "dossiers", "concepts_formules", ch["concepts_formules"], f"{depot}/{dossier}/{genres['formules']}", ecarts, "relais")
    rep = chercher(r'os\.path\.join\(cfg\["dossier_depot"\],\s*"([^"]+)",\s*slug\)', placer, "dossier Plan du relais")
    nom = chercher(r'"(Plan — )" \+ slug \+ "\.md"', placer, "nom de la note Plan du relais")
    juger(r, "dossiers", "plan", ch["plan"], f"{depot}/{rep}/<cours>/{nom}<cours>.md", ecarts, "relais")

    charte = lire("tabula", "skill", "charte.yaml")
    juger(r, "dossiers", "concepts_notions", ch["concepts_notions"], valeur_yaml(charte, "atlas", "concepts"), ecarts, "tabula")
    juger(r, "dossiers", "concepts_formules", ch["concepts_formules"], valeur_yaml(charte, "formules", "dossier"), ecarts, "tabula")
    plan_ts = lire("tabula", "plugin", "src", "core", "plan.ts")
    tab = chercher(r"nomFichierPlan = \(cours: string\): string => `([^`]+)`", plan_ts, "nomFichierPlan de Tabula")
    juger(r, "dossiers", "plan", ch["plan"], tab.replace("${cours}", "<cours>"), ecarts, "tabula")


def verifier_note(r):
    c = contrat("note")
    ecarts = c["ecarts_connus"]
    charte = lire("programme", "skill", "charte.yaml")
    bloc = chercher(r"^yaml:[^\n]*\n((?:[ \t]+[^\n]*\n|[ \t]*\n)+)", charte, "section yaml du relais")
    for mode, attendu in c["proprietes"].items():
        sous = chercher(r"^  " + mode + r":[^\n]*\n((?:    [^\n]*\n)+)", bloc, "yaml." + mode)
        trouve = re.findall(r"^    ([a-z_]+):", sous, re.M)
        juger(r, "note", "proprietes." + mode, ", ".join(attendu), ", ".join(trouve), ecarts, "relais")
    statut = chercher(r"^    status:[^#\n]*#\s*([^\n]+)", bloc, "valeurs de statut")
    juger(r, "note", "statut_valeurs", " | ".join(c["statut_valeurs"]), statut.strip(), ecarts, "relais")

    plan_ts = lire("tabula", "plugin", "src", "core", "plan.ts")
    tab = chercher(r"MARQUE_PLAN = /(.+)/g;", plan_ts, "MARQUE_PLAN de Tabula")
    juger(r, "note", "marque_plan", c["marque_plan_regex"], tab, ecarts, "tabula")
    relais = "".join(lire("programme", f) for f in sorted(os.listdir(os.path.join(RACINE, "programme"))) if f.endswith(".py"))
    juger(r, "note", "marque_plan", c["marque_plan_regex"], "présente" if re.search(r"%% ?\*? ?plan:", relais) else "absente", ecarts, "relais")
    enc = c["encadre_mes_notes"]["callout"]
    tab_src = "".join(open(os.path.join(dp, f), encoding="utf-8").read()
                      for dp, _, fs in os.walk(os.path.join(RACINE, "tabula", "plugin", "src")) if "generated" not in dp
                      for f in fs if f.endswith(".ts"))
    sq = lire("programme", "squelette.py")
    actuel = "présent" if "[!" + enc + "]" in relais else (
        "[!note] ✍️ Mes notes" if '"> [!note] {titre}"' in sq and 'titre="✍️ Mes notes"' in sq else "absent")
    juger(r, "note", "encadre_mes_notes", "présent", actuel, ecarts, "relais")
    # côté Obsidian, la règle du contrat est « Corriger ne fait que l'orthographe dans le bloc » : c'est l'option Corriger qui compte
    corriger = lire("tabula", "plugin", "src", "options", "corriger.ts")
    juger(r, "note", "encadre_mes_notes", "présent", "présent" if enc in corriger else "absent", ecarts, "tabula")
    # note du plan de la matière : écrite et lue par SmartExplorerOBS (core/plan-matiere.ts)
    pc = c.get("plan_cours")
    if pc:
        pm_chemin = os.path.join(RACINE, "tabula", "plugin", "src", "core", "plan-matiere.ts")
        pm = open(pm_chemin, encoding="utf-8").read() if os.path.isfile(pm_chemin) else ""
        prefixe = re.search(r"MARQUE_PREFIXE = '([^']*)'", pm)
        juger(r, "note", "plan_cours.marque", pc["marque_prefixe"], prefixe.group(1) if prefixe else "absente", ecarts, "tabula")
        rub = re.search(r"RUBRIQUES = \[([^\]]*)\]", pm)
        juger(r, "note", "plan_cours.rubriques", ", ".join(pc["rubriques"]),
              ", ".join(re.findall(r"'([^']*)'", rub.group(1))) if rub else "absentes", ecarts, "tabula")
    for d in c.get("a_decider", []):
        r.lignes.append(f"  ? note.{d['point']} — à décider : {d['question']}")


def verifier_concept(r):
    c = contrat("concept")
    ecarts, fiche = c["ecarts_connus"], c["fiche"]
    concepts = lire("programme", "concepts.py")
    genres = json.loads(chercher(r"^DOSSIERS = (\{[^}]*\})", concepts, "DOSSIERS des concepts"))
    juger(r, "concept", "genres", json.dumps(fiche["genres"], sort_keys=True), json.dumps(genres, sort_keys=True), ecarts, "relais")
    interdits = chercher(r"^_INTERDITS = re\.compile\(r'(.+)'\)", concepts, "_INTERDITS des concepts")
    juger(r, "concept", "nom_fichier", fiche["regex_interdits"], interdits, ecarts, "relais")

    charte = lire("tabula", "skill", "charte.yaml")
    suffixe = chercher(r'^formules:[\s\S]*?^[ \t]+suffixe:[ \t]*"([^"]*)"', charte, "formules.suffixe de Tabula")
    juger(r, "concept", "suffixe_formule", "", suffixe, ecarts, "tabula")
    formules_ts = lire("tabula", "plugin", "src", "options", "formules.ts")
    juger(r, "concept", "ecriture", "n'écrit pas de fiches", "écrit des fiches" if "cheminFiche" in formules_ts else "n'écrit pas de fiches", ecarts, "tabula")


def verifier_fiche(r):
    """La fiche docs/FONCTIONS.md cite chaque action du relais et chaque commande du plugin Obsidian."""
    try:
        fiche = lire("docs", "FONCTIONS.md")
    except OSError:
        r.rupture("fiche", "lecture", "docs/FONCTIONS.md introuvable")
        return
    manquants = [a for a in contrat("relais")["actions"] if "`" + a + "`" not in fiche]
    commandes = set(re.findall(r"addCommand\(\{ id: '([a-z-]+)'", lire("tabula", "plugin", "src", "main.ts")))
    dossier = os.path.join(RACINE, "tabula", "plugin", "src", "options")
    for f in sorted(os.listdir(dossier)):
        if f.endswith(".ts"):
            commandes |= set(re.findall(r"commandes: \(\) => \[\{ id: '([a-z-]+)'", lire("tabula", "plugin", "src", "options", f)))
    manquants += [c for c in sorted(commandes) if "`" + c + "`" not in fiche]
    if manquants:
        r.rupture("fiche", "fonctions", "absentes de docs/FONCTIONS.md : " + ", ".join(manquants))
    else:
        r.conforme("fiche", "fonctions", f"{len(contrat('relais')['actions'])} actions et {len(commandes)} commandes citées")


def main(args):
    if args[:1] == ["--accepter"]:
        if len(args) != 2 or args[1] not in CONTRATS:
            print("usage : --accepter " + "|".join(CONTRATS))
            return 1
        verrou = charger_verrou()
        verrou[args[1]] = {"version": contrat(args[1])["version"], "sha256": empreinte(args[1])}
        with open(os.path.join(ICI, "verrou.json"), "w", encoding="utf-8") as f:
            json.dump(verrou, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        print(f"contrat {args[1]} verrouillé (version {verrou[args[1]]['version']})")
        return 0

    r = Rapport()
    for nom, fn in (("relais", verifier_relais), ("dossiers", verifier_dossiers), ("note", verifier_note), ("concept", verifier_concept),
                    ("fiche", verifier_fiche)):
        r.lignes.append(nom)
        try:
            fn(r)
        except LookupError as e:
            r.rupture(nom, "lecture", str(e))
    verrou, non_verrouilles = charger_verrou(), []
    for nom in CONTRATS:
        v = verrou.get(nom)
        if not v:
            non_verrouilles.append(nom)
        elif v["sha256"] != empreinte(nom):
            r.rupture(nom, "verrou", "contrat modifié sans être re-verrouillé")
    print("\n".join(r.lignes))
    print(f"\n{r.ruptures} rupture(s), {r.ecarts} écart(s) connu(s)"
          + (f", non verrouillé(s) : {', '.join(non_verrouilles)}" if non_verrouilles else ""))
    return 1 if r.ruptures or non_verrouilles else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
