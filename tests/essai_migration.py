"""Migration des notes existantes (statut → status, [!note] Mes notes → [!mes-notes]). Tourne partout.
    python tests/essai_migration.py <racine du dépôt>"""
import os, sys, tempfile

sys.path.insert(0, os.path.join(sys.argv[1], "programme"))
import migrer_notes as mg

res = []
def verif(nom, cond, detail=""):
    res.append(bool(cond)); print(("OK  " if cond else "ÉCHEC ") + nom + (f"  [{detail}]" if detail and not cond else ""))

SEANCE = ('---\ntype: seance\ncours: "[[X - HUB]]"\nstatut: "à traiter"\n---\n\n# T\n\nle statut: juridique\n\n'
          '> [!note] ✍️ Mes notes\n> a\n\n> [!note] Autre titre\n> b\n\n> [!note] ✍️ Mes notes générales\n> c\n\n'
          '> [!note] Notes de la diapositive / page 9\n> d\n')
t, n = mg.migrer_texte(SEANCE)
verif("séance : en-tête et 3 encadrés", n == 4 and 'status: "à traiter"' in t and "\nstatut:" not in t
      and t.count("[!mes-notes]") == 3 and "> [!note] Autre titre" in t and "le statut: juridique" in t, (n, t))
verif("deuxième passage : rien", mg.migrer_texte(t) == (t, 0))
for nom, txt in (("sans en-tête", "# T\n> [!note] ✍️ Mes notes\n"), ("type concept", "---\ntype: concept\nstatut: x\n---\n> [!note] ✍️ Mes notes\n"),
                 ("sans type", "---\nstatut: x\n---\n")):
    verif(nom + " : inchangée", mg.migrer_texte(txt) == (txt, 0))
crlf = SEANCE.replace("\n", "\r\n")
t2, n2 = mg.migrer_texte(crlf)
verif("fins de ligne Windows conservées", n2 == 4 and t2 == t.replace("\n", "\r\n"), (n2,))
deja = '---\ntype: document\nstatus: "traité"\nstatut: "à traiter"\n---\n'
verif("status déjà présent : pas de doublon", mg.migrer_texte(deja) == (deja, 0))

base = tempfile.mkdtemp()
vault = os.path.join(base, "Vault"); os.makedirs(os.path.join(vault, "Cours")); os.makedirs(os.path.join(vault, ".obsidian"))
ch = os.path.join(vault, "Cours", "n.md")
open(ch, "w", encoding="utf-8", newline="").write(SEANCE)
open(os.path.join(vault, ".obsidian", "x.md"), "w", encoding="utf-8", newline="").write(SEANCE)
lire = lambda p: open(p, encoding="utf-8", newline="").read()
verif("à blanc : code 0, rien modifié", mg.main([vault]) == 0 and lire(ch) == SEANCE)
verif("--appliquer sans sauvegarde : refus", mg.main([vault, "--appliquer"]) == 1 and lire(ch) == SEANCE)
verif("sauvegarde dans le vault : refus", mg.main([vault, "--appliquer", "--sauvegarde", os.path.join(vault, "s")]) == 1 and lire(ch) == SEANCE)
sv = os.path.join(base, "Sauvegarde")
verif("--appliquer : migrée, original gardé", mg.main([vault, "--appliquer", "--sauvegarde", sv]) == 0 and lire(ch) == t
      and lire(os.path.join(sv, "Cours", "n.md")) == SEANCE)
verif("dossier caché non touché", lire(os.path.join(vault, ".obsidian", "x.md")) == SEANCE)
verif("relance : original de la sauvegarde pas écrasé", mg.main([vault, "--appliquer", "--sauvegarde", sv]) == 0
      and lire(os.path.join(sv, "Cours", "n.md")) == SEANCE and lire(ch) == t)

# Titres de diapositive : le numéro passe à la fin.
T = "---\ntype: document\n---\n\n# Cours\n\n### Diapo 1 — AGENDA\r\n## Diapo 2\n## Page 3 — Bilan\n```\n## Diapo 9 — dans du code\n```\n### 3. Provisions <small>diapo 4</small>\n### Déjà fait (Slide 5)\nDiapo 6 — pas un titre\n"
m_, n_ = mg.migrer_texte(T)
verif("titres : numéro à la fin, le reste intact", n_ == 3 and "### AGENDA (Slide 1)\r\n## (sans titre) (Slide 2)\n## Bilan (Page 3)\n```\n## Diapo 9 — dans du code\n```\n### 3. Provisions <small>diapo 4</small>\n### Déjà fait (Slide 5)\nDiapo 6 — pas un titre\n" in m_, m_)
verif("titres : deuxième passage sans effet", mg.migrer_texte(m_) == (m_, 0))
verif("titres : note d'un autre type non touchée", mg.migrer_texte("---\ntype: concept\n---\n## Diapo 1 — A\n")[1] == 0)

print(f"\n{sum(res)}/{len(res)} vérifications réussies")
sys.exit(0 if all(res) else 1)
