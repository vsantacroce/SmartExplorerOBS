"""Tag d'une note (propriété nature) : lecture et écriture dans l'en-tête, structure du menu. Tourne partout.
    python tests/essai_tags.py <racine du dépôt>"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import tags, plan_relais, placer

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

verif("tags canoniques", [tags.tag(v) for v in ("Cours", "exercice", "syllabus", "annexe", "quiz", "squelette")] == list(tags.TAGS)[:0] + ["cours", "exercice", "syllabus", "annexe", "quiz", "squelette"])
verif("anciennes natures regroupées", [tags.tag(v) for v in ("corrige", "CAS", "lecture", "article", "autre", '"cas"')] == ["exercice", "exercice", "annexe", "annexe", "annexe", "exercice"])
verif("valeur inconnue ou vide", tags.tag("roman") is None and tags.tag("") is None and tags.tag(None) is None)
verif("placer : étiquette du menu d'abord, sinon résumé, ramenées au tag",
      placer.etiquettes_du_resume({"nature": "lecture"}, {})[0] == "annexe" and placer.etiquettes_du_resume({"nature": "cours"}, {"nature": "Exercice"})[0] == "exercice"
      and placer.etiquettes_du_resume({"nature": "cours"}, {"nature": "roman"})[0] == "cours")

base = tempfile.mkdtemp(); vault = os.path.join(base, "Vault"); os.makedirs(os.path.join(vault, "SmartExplorer", ".cache"))
cfg = {"vault": vault}
def ecrire(rel, texte):
    open(os.path.join(vault, rel), "w", encoding="utf-8", newline="").write(texte)
lire = lambda rel: open(os.path.join(vault, rel), encoding="utf-8", newline="").read()
N = '---\ntype: document\nnature: "cas"\nsource: "u"\n---\n\n# T\n\nnature: dans le corps\n'
ecrire("SmartExplorer/a.md", N)
verif("lire : ancienne nature ramenée au tag", tags.lire(cfg, "SmartExplorer/a.md") == "exercice" and tags.lire(cfg, "SmartExplorer\\a.md") == "exercice")
verif("changer : ligne remplacée, reste identique", tags.changer(cfg, "SmartExplorer/a.md", "Cours") == ("cours", None)
      and lire("SmartExplorer/a.md") == N.replace('nature: "cas"', 'nature: "cours"'), lire("SmartExplorer/a.md"))
verif("relire après changement (comme après un changement dans Obsidian)", tags.lire(cfg, "SmartExplorer/a.md") == "cours")
ecrire("SmartExplorer/a.md", lire("SmartExplorer/a.md").replace('nature: "cours"', "nature: quiz"))
verif("changement fait à la main dans la note, sans guillemets", tags.lire(cfg, "SmartExplorer/a.md") == "quiz")
ecrire("b.md", "---\r\ntype: document\r\n---\r\n\r\nCorps\r\n")
verif("changer : propriété ajoutée, fins de ligne Windows gardées", tags.changer(cfg, "b.md", "annexe") == ("annexe", None)
      and lire("b.md") == '---\r\ntype: document\r\nnature: "annexe"\r\n---\r\n\r\nCorps\r\n', repr(lire("b.md")))
ecrire("c.md", "# Sans en-tête\n")
verif("refus : sans en-tête, note intacte", tags.changer(cfg, "c.md", "cours")[0] is None and lire("c.md") == "# Sans en-tête\n" and tags.lire(cfg, "c.md") is None)
verif("refus : tag inconnu", tags.changer(cfg, "b.md", "roman")[0] is None)
open(os.path.join(base, "dehors.md"), "w").write(N)
ecrire("SmartExplorer/.cache/x.md", N); open(os.path.join(vault, "t.txt"), "w").write(N)
verif("refus : hors du vault, dossier caché, pas un .md, absente",
      all(tags.changer(cfg, r, "cours")[0] is None for r in ("../dehors.md", "SmartExplorer/.cache/x.md", "t.txt", "absente.md", None, 3))
      and open(os.path.join(base, "dehors.md")).read() == N)
verif("action du relais", tags.action_changer(cfg, {"chemin": "b.md", "nature": "exercice"}) == {"ok": True, "nature": "exercice"}
      and tags.action_changer(cfg, {"chemin": "b.md", "nature": "x"})["ok"] is False)

c = {"sections": [{"id": "1", "ordre": 1, "titre": "S1"}], "ressources": {
    "10": {"nom": "A", "url": "u", "type": "resource", "section": "1", "etat": {"recu": ["i"], "place": ["SmartExplorer\\a.md"], "copie_vault": None}},
    "11": {"nom": "B", "url": "u", "type": "resource", "section": "1", "etat": {"recu": [], "place": [], "copie_vault": "b.md"}},
    "12": {"nom": "C", "url": "u", "type": "resource", "section": "1", "etat": {"recu": ["j"], "place": [], "copie_vault": None}}}}
r = plan_relais.structure(c, [], cfg)[0]["ressources"]
verif("structure : chemin et tag des notes du vault seulement", (r[0].get("chemin"), r[0].get("nature")) == ("SmartExplorer/a.md", "quiz")
      and (r[1].get("chemin"), r[1].get("nature")) == ("b.md", "exercice") and "chemin" not in r[2] and "nature" not in r[2], r)
verif("structure sans cfg : inchangée", all("chemin" not in x for x in plan_relais.structure(c, [])[0]["ressources"]))
print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
