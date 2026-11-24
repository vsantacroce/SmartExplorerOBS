"""Faux « claude -p » : lit la consigne sur stdin et produit une livraison comme le vrai skill."""
import json, os, re, struct, sys, zipfile, zlib

consigne = sys.stdin.read()
travail = os.getcwd()


def faux_resume():
    """Appel de résumé (consigne avec « RÉSUMÉ DE CONTENU ») : JSON 7.2 bâti sur les sources de la consigne.
    FAUX_RESUME=erreur → code 1 ; invente → notion à citation inventée et point clé sur « diapo 99 » ;
    relance → la fiche change d'essai pendant l'appel."""
    modes = set(os.environ.get("FAUX_RESUME", "").split(","))
    mode = "invente" if "invente" in modes else next(iter(modes))
    with open(os.path.join(travail, "faux_resume_args.txt"), "a", encoding="utf-8") as f:
        f.write(" ".join(repr(a) if a == "" else a for a in sys.argv[1:]) + "\n")
    if "erreur" in modes or ("synthese_erreur" in modes and "SYNTHÈSE" in consigne):
        print("panne simulée", file=sys.stderr)
        sys.exit(1)
    if mode in ("relance", "place"):     # la fiche change pendant l'appel : relance, ou Placer (« Envoyer sans résumé »)
        fiche = os.path.join(travail, "..", "fiche.json")
        with open(fiche, encoding="utf-8") as f:
            d = json.load(f)
        if mode == "relance":
            d["essai"] = "autre-essai"
        else:
            d.update(etat="placee", place_le="2026-11-23T12:00:00", chemin_place="SmartExplorer/X.md")
        with open(fiche, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    debut = consigne.index("SOURCES AUTORISÉES\n") + len("SOURCES AUTORISÉES\n")
    sources = [l[2:] for l in consigne[debut:consigne.index("\nFIN DES SOURCES")].split("\n")]
    if "SYNTHÈSE" in consigne:      # fusion des résumés partiels
        bloc = consigne[consigne.index("=====DEBUT_RESUMES=====\n") + 24:consigne.rindex("\n=====FIN_RESUMES=====")]
        partiels = json.loads(bloc)
        c = dict(partiels[0])
        c["question"] = "Synthèse de " + str(len(partiels)) + " parties"
        c["points_cles"] = [p for x in partiels for p in x.get("points_cles", [])][:7]
        c["notions"] = [n for x in partiels for n in x.get("notions", [])]
    else:
        texte = consigne[consigne.index("=====DEBUT_LECON=====\n") + 22:consigne.rindex("\n=====FIN_LECON=====")]
        courante, citation = sources[0], None
        for l in texte.split("\n"):
            t = l.strip()
            if t.startswith("#"):
                m = re.match(r"^#+\s+Diapo\s+(\d+)", t)
                courante = f"diapo {m.group(1)}" if m else "section « " + t.lstrip("#").strip() + " »"
                continue
            if not t or t[0] in ">!|^$":
                continue
            t = re.sub(r"^[-*+]\s+", "", t)
            if len(t.split()) >= 4 and courante in sources:
                citation = (t, courante)
                break
        c = {"nature": "cours", "question": "Question de test ?", "idee_centrale": "Idée de test.",
             "deroule": ["Première partie", "Seconde partie"],
             "points_cles": [{"texte": "Premier point de test.", "source": sources[0]},
                             {"texte": "Deuxième point de test.", "source": sources[-1]},
                             {"texte": "Troisième point de test.", "source": sources[0]}],
             "liens": ["Séance 1"], "notions": [], "synonymes_proposes": [], "sujets": [{"titre": "Test", "connu": False}],
             "structure_annoncee": [], "position": "", "divergences": []}
        if citation:
            c["notions"].append({"nom": "Notion de test", "definition": citation[0], "source": citation[1],
                                 "exemples": [{"texte": citation[0], "source": citation[1]}]})
        if "SUJETS CONNUS\n" in consigne:      # reprend le premier sujet connu, en minuscules (casse ignorée par valider)
            deb = consigne.index("SUJETS CONNUS\n") + len("SUJETS CONNUS\n")
            c["sujets"] = [{"titre": consigne[deb:].split("\n")[0].lower(), "connu": False}]
        if "peu" in modes:
            c["points_cles"] = c["points_cles"][:1]
        if mode == "invente":
            c["notions"].append({"nom": "Notion inventée", "definition": "citation inventée de toutes pièces",
                                 "source": sources[0], "exemples": []})
            c["points_cles"].append({"texte": "Point inventé hors leçon.", "source": "diapo 99"})
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 2000, "num_turns": 1,
                      "result": "```json\n" + json.dumps(c, ensure_ascii=False) + "\n```", "session_id": "resume",
                      "total_cost_usd": 0.0123,
                      "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0,
                                "cache_creation_input_tokens": 0}}, ensure_ascii=False))
    sys.exit(0)


def faux_plan():
    """Appel de réconciliation (consigne avec « RÉCONCILIATION DU PLAN »). FAUX_PLAN : vide ou normal → quatre
    opérations ; divergence → une divergence sur le premier id du plan ; invente → extrait absent de la leçon ;
    erreur → code 1 ; attente → marquer_fait et rattacher_ressource sur la première partie proposée du plan. Les arguments sont notés dans faux_plan_args.txt."""
    mode = os.environ.get("FAUX_PLAN", "") or "normal"
    with open(os.path.join(travail, "faux_plan_args.txt"), "a", encoding="utf-8") as f:
        f.write(" ".join(repr(a) if a == "" else a for a in sys.argv[1:]) + "\n")
    if mode == "erreur":
        print("panne simulée", file=sys.stderr)
        sys.exit(1)
    texte = consigne[consigne.index("=====DEBUT_LECON=====\n") + 22:consigne.rindex("\n=====FIN_LECON=====")]
    extrait = next((re.sub(r"^#+\s*", "", l.strip()) for l in texte.split("\n")
                    if len(re.sub(r"^#+\s*", "", l.strip()).split()) >= 3), "")
    if mode == "invente":
        extrait = "phrase qui ne figure nulle part dans la leçon"
    if mode == "divergence":
        bloc = consigne[consigne.index("=====DEBUT_PLAN=====\n") + 21:consigne.index("\n=====FIN_PLAN=====")]
        ident = json.loads(bloc)["parties"][0]["id"]
        ops = [{"op": "divergence", "justification": "La leçon diffère du plan", "extrait": extrait,
                "args": {"id": ident, "constat": "Ordre différent", "lecture_proposee": "repousse",
                         "lectures": [{"type": "sous_point", "detail": ident}, {"type": "repousse", "detail": "séance 9"},
                                      {"type": "autre", "detail": ""}]}}]
    elif mode == "morceaux":         # leçon longue : une partie par morceau, toujours la ref n1, texte noté
        with open(os.path.join(travail, "faux_plan_lecons.txt"), "a", encoding="utf-8") as f:
            f.write(texte + "\n=====MORCEAU=====\n")
        k = re.search(r"partie ([0-9]+) sur ([0-9]+)", consigne)
        j = "Annoncé dans la leçon"
        ops = [{"op": "ajouter_partie", "ref": "n1", "justification": j, "extrait": extrait,
                "args": {"titre": "Morceau " + (k.group(1) if k else "1"), "ordre": 1, "parent": None, "prevu": [1]}},
               {"op": "rattacher_ressource", "justification": j, "extrait": extrait,
                "args": {"id": "n1", "role": "support", "note": ""}}]
    elif mode == "attente":          # séance sur une partie proposée, pas encore acceptée (id new: du plan)
        bloc = consigne[consigne.index("=====DEBUT_PLAN=====\n") + 21:consigne.index("\n=====FIN_PLAN=====")]
        ident = json.loads(bloc)["parties_proposees"][0]["id"]
        j = "Traité en séance"
        ops = [{"op": "marquer_fait", "justification": j, "extrait": extrait,
                "args": {"id": ident, "seance": 2, "termine": False}},
               {"op": "rattacher_ressource", "justification": j, "extrait": extrait,
                "args": {"id": ident, "role": "lecture", "note": ""}}]
    else:
        j = "Annoncé dans la leçon"
        ops = [{"op": "ajouter_partie", "ref": "n1", "justification": j, "extrait": extrait,
                "args": {"titre": "Principes", "ordre": 1, "parent": None, "prevu": [1]}},
               {"op": "rattacher_ressource", "justification": j, "extrait": extrait,
                "args": {"id": "n1", "role": "support", "note": ""}},
               {"op": "ajouter_seance", "justification": j, "extrait": extrait,
                "args": {"numero": 1, "date": "", "titre": "Séance 1"}},
               {"op": "marquer_fait", "justification": j, "extrait": extrait,
                "args": {"id": "n1", "seance": 1, "termine": True}}]
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 3000, "num_turns": 1,
                      "result": "```json\n" + json.dumps({"operations": ops}, ensure_ascii=False) + "\n```",
                      "session_id": "plan", "total_cost_usd": 0.0456,
                      "usage": {"input_tokens": 2000, "output_tokens": 300, "cache_read_input_tokens": 0,
                                "cache_creation_input_tokens": 0}}, ensure_ascii=False))
    sys.exit(0)


if "RÉCONCILIATION DU PLAN" in consigne:
    faux_plan()

if "RÉSUMÉ DE CONTENU" in consigne:
    faux_resume()

def png(chemin):
    raw = b"".join(b"\x00" + b"\xff\x00\x00\xff" * 4 for _ in range(4))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
    open(chemin, "wb").write(data)

note = "Évaluation – Théorie partie 2"
md = f"""---
type: document
titre: "{note}"
date: "2026-11-17"
statut: "à traiter"
source: "cours.pdf"
---

# {note}

Texte recopié mot pour mot.

![[EVT_fig01_p01.png]]
*Figure 1 — Schéma*

![[doublon.png]]
"""
if "page web" in consigne:
    liv = os.path.join(travail, "livraison")
    att = os.path.join(liv, f"Attachments - {note}")
    os.makedirs(att)
    open(os.path.join(liv, note + ".md"), "w", encoding="utf-8").write(md)
    png(os.path.join(att, "EVT_fig01_p01.png")); png(os.path.join(att, "doublon.png"))
    json.dump({"titre": note, "images": 2}, open(os.path.join(travail, "resume.json"), "w", encoding="utf-8"))
else:
    w = os.path.join(travail, "livraison")
    os.makedirs(w)
    zp = os.path.join(w, note + ".zip")
    tmp = os.path.join(travail, "tmp.png"); png(tmp)
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr(note + ".md", md)
        z.write(tmp, f"Attachments - {note}/EVT_fig01_p01.png")
        z.write(tmp, f"Attachments - {note}/doublon.png")
    json.dump({"rapport": 1}, open(os.path.join(w, "rapport.json"), "w"))
    json.dump({"zip": zp, "titre": note, "pages": 3, "a_verifier": 1, "alertes": []},
              open(os.path.join(travail, "resume.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 1234, "num_turns": 7,
                  "result": "fait", "session_id": "test", "total_cost_usd": 0.4321,
                  "usage": {"input_tokens": 100, "output_tokens": 50, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 10}}))
