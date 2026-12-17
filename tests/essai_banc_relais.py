"""Banc de cours côté relais : actions banc_plan, banc_element, banc_fin, banc_convertir ; conversion une à une. Tourne partout.
    python tests/essai_banc_relais.py <racine du dépôt>"""
import base64, json, os, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import banc_cours, commun, relais

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

HTML = open(os.path.join(sys.argv[1], "tests", "fixtures", "moodle_mini.html"), encoding="utf-8").read()
base = tempfile.mkdtemp()
cfg = {"vault": os.path.join(base, "Vault"), "arrivee": os.path.join(base, "Arrivée"), "banc_cours": os.path.join(base, "Banc cours")}
os.makedirs(cfg["arrivee"])

# ── banc_plan ──
r = relais.action_banc_plan(cfg, {"html": HTML, "url": "https://moodle.unil.ch/course/view.php?id=1"})
copie = r["copie"]
verif("plan : copie créée sous Banc cours", r["ok"] and copie.startswith(cfg["banc_cours"]) and os.path.isfile(os.path.join(copie, "structure.json")))
verif("plan : page du cours gardée", open(os.path.join(copie, "page.html"), encoding="utf-8").read() == HTML)
appels = []
cfg_t = {"vault": os.path.join(base, "Vault_Test_Banc")}
banc_cours.preparer_carte(copie, cfg_t, lambda c, m: appels.append(m) or {"ok": True})
verif("carte : dossier du cours créé et relié", os.path.isdir(os.path.join(cfg_t["vault"], "Cours Test 2026-2027"))
      and appels and appels[0]["cours_vault"] == "Cours Test 2026-2027" and appels[0]["html"] == HTML, appels[:1] and appels[0].get("cours_vault"))
verif("plan : éléments rendus", any(e["cmid"] == "104" and e["telechargeable"] for e in r["elements"]))

# ── banc_element ──
el = next(e for e in r["elements"] if e["cmid"] == "104")
pdf = b"%PDF-1.4 " + b"x" * 200
r2 = relais.action_banc_element(cfg, {"copie": copie, "element": dict(el, nom_fichier="Slides.pdf"), "donnees": base64.b64encode(pdf).decode()})
verif("élément enregistré", r2["ok"] and r2["ligne"]["statut"] == "telecharge" and r2["ligne"]["cmid"] == "104", r2)
quiz = next(e for e in r["elements"] if not e["telechargeable"])
r3 = relais.action_banc_element(cfg, {"copie": copie, "element": quiz, "statut": "non_telechargeable"})
verif("non téléchargeable enregistré", r3["ligne"]["statut"] == "non_telechargeable")
try:
    relais.action_banc_element(cfg, {"copie": base, "element": el, "statut": "echec"}); verif("copie hors du dossier refusée", False)
except ValueError:
    verif("copie hors du dossier refusée", True)

# ── banc_fin ──
r4 = relais.action_banc_fin(cfg, {"copie": copie})
verif("fin : résumé", r4["resume"] == {"telecharges": 1, "non_telechargeables": 1, "echecs": 0}, r4)

# ── banc_convertir : estimation seule, rien lancé ──
lances = []
relais.lancer_banc = lambda chemin, c: lances.append((chemin, c))
r5 = relais.action_banc_convertir(cfg, {"copie": copie})
verif("estimation sans lancer", r5["ok"] and r5["n"] == 1 and not lances and not r5.get("lance"), r5)

# ── banc_convertir confirmé : configuration de test obligatoire, vault réel refusé ──
relais.config_test = lambda: (os.path.join(base, "config.test.json"), {"arrivee": os.path.join(base, "arrivee-test"), "vault": "/test"})
r6 = relais.action_banc_convertir(cfg, {"copie": copie, "confirmer": True})
verif("confirmé : lancé en mode test", r6.get("lance") and lances == [(os.path.join(base, "config.test.json"), copie)], (r6, lances))

# config_test : vault de test obligatoire, arrivée distincte
import importlib; importlib.reload(relais)
racine_essai = tempfile.mkdtemp()
commun.RACINE, commun.CONFIG = racine_essai, os.path.join(racine_essai, "config.json")
json.dump({"vault": "/v/Obsidian_Vault_Test", "arrivee": "/a/reelle"}, open(commun.CONFIG, "w", encoding="utf-8"))
def essai_cfg(vault, arrivee):
    json.dump({"vault": vault, "arrivee": arrivee}, open(os.path.join(racine_essai, "config.test.json"), "w", encoding="utf-8"))
    try:
        relais.config_test(); return True
    except ValueError:
        return False
verif("vault réel refusé en mode test", not essai_cfg("/v/Obsidian_Cloud_UNIL-2", "/a/test"))
verif("même arrivée refusée", not essai_cfg("/v/Obsidian_Vault_Test", "/a/reelle"))
verif("vault de test accepté", essai_cfg("/v/Obsidian_Vault_Test", "/a/test"))
verif("variable d'environnement rendue", "SMARTEXPLORER_CONFIG" not in os.environ)

# ── conversion une à une, 3 à la fois au plus, doublons comptés ──
for i in range(5):
    banc_cours.enregistrer(copie, dict(el, cmid=str(200 + i), nom_fichier=f"D{i}.pdf"), pdf, "telecharge")
etats, envois, simultanes = {}, [], []
def envoyer(m):
    envois.append(m)
    if m["nom_fichier"] == "D4.pdf":
        return {"ok": False, "doublon": [{}], "refus": "déjà envoyé"}
    i = f"id{len(envois)}"; etats[i] = "en_conversion"
    simultanes.append(sum(1 for v in etats.values() if v == "en_conversion"))
    return {"ok": True, "id": i}
def attendre(_):
    for k in etats:
        if etats[k] == "en_conversion":
            etats[k] = "prete"; break
b = banc_cours.convertir_copie(copie, envoyer, lambda i: etats.get(i), parallele=3, attendre=attendre)
verif("6 fichiers envoyés", len(envois) == 6, len(envois))
verif("jamais plus de 3 à la fois", max(simultanes) <= 3, simultanes)
verif("doublon compté, pas relancé", b["doublons"] == ["D4.pdf"] and len(b["lances"]) == 5, b)
verif("métadonnées Moodle transmises", envois[0]["moodle"] == {"cmid": "104", "cours_id": "1"} and envois[0]["type"] == "pdf")

json.dump({"cmid": ["200", "201"]}, open(os.path.join(copie, "selection.json"), "w", encoding="utf-8"))
verif("sélection : seuls les éléments choisis", sorted(d["element"]["cmid"] for d in banc_cours.a_convertir(copie)) == ["200", "201"])
os.remove(os.path.join(copie, "selection.json"))

# ── reprise après coupure ──
tues, marques, rel = [], [], []
fiches = [{"id": "a", "etat": "en_conversion", "pid": 1}, {"id": "b", "etat": "en_conversion", "pid": 2},
          {"id": "c", "etat": "en_conversion", "pid": 3}, {"id": "d", "etat": "interrompue"}, {"id": "e", "etat": "prete"}]
r = banc_cours.reprendre(fiches,
    vivant=lambda f: f["pid"] in (1, 2),                       # a, b vivants ; c mort
    inactif=lambda f: {"a": 60, "b": 20 * 60}.get(f["id"], 0), # a actif, b bloqué depuis 20 min
    tuer=tues.append, marquer=marques.append, relancer=lambda i: rel.append(i) or {"ok": True})
verif("reprise : actif laissé, bloqué tué, mort et interrompu relancés", r == ["b", "c", "d"] and tues == [2]
      and marques == ["b", "c"] and "a" not in rel and "e" not in rel, (r, tues, marques))

print(f"\n{sum(res)}/{len(res)} réussis")
sys.exit(0 if all(res) else 1)
