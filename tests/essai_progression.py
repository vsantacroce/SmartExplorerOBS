import json, os, shutil, sys, tempfile
sys.path.insert(0, sys.argv[1])
import commun

base = tempfile.mkdtemp()
cfg = {"arrivee": base}
ident = "20261117-120000-abcd"
fiche = {"id": ident, "type": "pdf", "pages": 20, "scan": False, "etat": "en_conversion"}
t = os.path.join(base, ident, "travail")
os.makedirs(t)
etapes = []
etapes.append(commun.progression(cfg, fiche))
open(os.path.join(t, "inventaire.json"), "w").write("{}"); etapes.append(commun.progression(cfg, fiche))
for i in range(4):
    d = os.path.join(t, "lots", f"agent_texte_{i:02d}"); os.makedirs(d); open(os.path.join(d, "consigne.md"), "w").write("x")
etapes.append(commun.progression(cfg, fiche))
for i in range(2):
    open(os.path.join(t, "lots", f"agent_texte_{i:02d}", "sortie.json"), "w").write("{}")
etapes.append(commun.progression(cfg, fiche))
os.makedirs(os.path.join(t, "livraison")); open(os.path.join(t, "livraison", "n.zip"), "w").write("z"); etapes.append(commun.progression(cfg, fiche))
open(os.path.join(t, "livraison", "controle.json"), "w").write("{}"); etapes.append(commun.progression(cfg, fiche))
open(os.path.join(t, "resume.json"), "w").write("{}"); etapes.append(commun.progression(cfg, fiche))
for e in etapes:
    print(f"{e['pct']:3d} %  {e['etape']}")
pcts = [e["pct"] for e in etapes]
assert pcts == sorted(pcts), "l'avancement doit toujours monter"

hist = [{"id": f"h{i}", "type": "pdf", "pages": p, "scan": False, "etat": "placee", "mesures": {"duree_s": d}}
        for i, (p, d) in enumerate([(10, 600), (30, 1500), (5, 400)])]
hist.append({"id": "s", "type": "pdf", "pages": 6, "scan": True, "etat": "placee", "mesures": {"duree_s": 900}})
print("2 références :", commun.estimation(cfg, fiche, hist[:2] + [fiche]))
e = commun.estimation(cfg, fiche, hist + [fiche])
print("3 références :", e)
assert e["references"] == 3 and e["total_s"] == 60 * 20, e      # médiane 60 s/page × 20 pages (le scan est exclu)
print("scan, 1 référence :", commun.estimation(cfg, {**fiche, "scan": True}, hist))
shutil.rmtree(base)
print("OK")
