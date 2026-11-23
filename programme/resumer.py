"""Parties du bas de la leçon : Formules, Notions (par script) et Résumé (spec 7.1).

Fonctions pures sur le texte Markdown de la note : lecture des sections et des encadrés du corps,
pose des ancres `^formule-N` / `^notion-N`, rendu des parties et écriture en bas de la note.
Le texte de la leçon n'est jamais modifié, sauf l'ajout des lignes d'ancre.
"""
import json
import os
import re
import time
import zipfile

MARQUE_FORMULES = "%% smartexplorer:formules %%"
MARQUE_NOTIONS = "%% smartexplorer:notions %%"
MARQUE_RESUME = "%% smartexplorer:resume %%"

_TITRE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_DIAPO = re.compile(r"^#{1,4}\s+Diapo\s+(\d+)\b\s*(?:[—–-]\s*(.*?))?\s*$")
_ENCADRE = re.compile(r"^>\s*\[!(success|info)\][-+]?\s*(.*?)\s*$", re.I)
_ANCRE = re.compile(r"^\^(formule|notion)-(\d+)$")
_TYPES = {"success": "formule", "info": "notion"}
_DEFAUT = {"formule": "Formule", "notion": "Notion"}


def _lignes(md):
    return md.split("\n")


def _fin_corps(lignes):
    """Indice de la première ligne des parties du bas (marque Formules), sinon nombre de lignes."""
    for i, l in enumerate(lignes):
        if l.strip() == MARQUE_FORMULES:
            return i
    return len(lignes)


def _debut_texte(lignes):
    """Indice de la première ligne après l'en-tête YAML (0 s'il n'y en a pas)."""
    if lignes and lignes[0].rstrip() == "---":
        for i in range(1, len(lignes)):
            if lignes[i].rstrip() in ("---", "..."):
                return i + 1
    return 0


def _hors_code(lignes, debut, fin):
    """Indices des lignes [debut, fin) hors blocs de code délimités par ``` ou ~~~."""
    dans_code = False
    for i in range(debut, fin):
        l = lignes[i].lstrip()
        if l.startswith("```") or l.startswith("~~~"):
            dans_code = not dans_code
            continue
        if not dans_code:
            yield i


def _une_ligne(texte):
    return " ".join(str(texte or "").split())


def sections(md):
    """Une entrée par section du corps de la note, dans l'ordre :
    {"source", "numero", "titre", "debut", "fin"} (indices de lignes, fin exclue)."""
    lignes = _lignes(md)
    fin_corps = _fin_corps(lignes)
    debut = _debut_texte(lignes)
    titres = []
    for i in _hors_code(lignes, debut, fin_corps):
        l = lignes[i].rstrip("\r")
        m = _DIAPO.match(l)
        if m:
            titres.append((i, f"diapo {int(m.group(1))}", int(m.group(1)), (m.group(2) or "").strip()))
            continue
        m = _TITRE.match(l)
        if m and m.group(2).strip():
            t = m.group(2).strip()
            titres.append((i, f"section « {t} »", None, t))
    res = []
    premier = titres[0][0] if titres else fin_corps
    if any(lignes[i].strip() for i in range(debut, premier)):
        res.append({"source": "section « début du document »", "numero": None, "titre": "début du document",
                    "debut": debut, "fin": premier})
    for k, (i, source, numero, titre) in enumerate(titres):
        fin = titres[k + 1][0] if k + 1 < len(titres) else fin_corps
        res.append({"source": source, "numero": numero, "titre": titre, "debut": i, "fin": fin})
    return res


def _source_de(secs, ligne):
    for s in secs:
        if s["debut"] <= ligne < s["fin"]:
            return s["source"]
    return "section « début du document »"


def _fin_de_ligne(md):
    """Fin de ligne dominante de la note : CRLF si majoritaire, sinon LF."""
    crlf = md.count("\r\n")
    return "\r\n" if crlf > md.count("\n") - crlf else "\n"


def encadres(md):
    """Chaque encadré `[!success]` (formule) et `[!info]` (notion) du corps (type sans casse), dans l'ordre :
    {"type", "nom", "lignes" (lignes `>` du corps de l'encadré, fin de ligne retirée), "source", "ligne" (titre),
     "ancre" (`formule-N` / `notion-N`, ou None si aucune ancre ne peut être posée),
     "ancre_existante" (True si l'ancre est déjà sous l'encadré)}.
    Une ancre déjà présente sous l'encadré est gardée ; sinon l'encadré reçoit le plus petit numéro libre de son
    type parmi toutes les ancres du corps. Pas d'ancre si la ligne qui suit l'encadré n'est pas vide
    (ligne de continuation, autre identifiant de bloc), sauf si c'est déjà son ancre."""
    lignes = _lignes(md)
    fin_corps = _fin_corps(lignes)
    secs = sections(md)
    indices = list(_hors_code(lignes, _debut_texte(lignes), fin_corps))
    pris = {"formule": set(), "notion": set()}
    for i in indices:
        a = _ANCRE.match(lignes[i].strip())
        if a:
            pris[a.group(1)].add(int(a.group(2)))
    res, vus = [], set()
    for i in indices:
        if i in vus:
            continue
        m = _ENCADRE.match(lignes[i].rstrip("\r"))
        if not m:
            continue
        typ = _TYPES[m.group(1).lower()]
        j = i + 1
        while j < fin_corps and lignes[j].startswith(">"):
            vus.add(j)
            j += 1
        ancre, existante = None, False
        k = j
        while k < fin_corps and not lignes[k].strip():
            k += 1
        a = _ANCRE.match(lignes[k].strip()) if k < fin_corps else None
        if a and a.group(1) == typ:
            ancre, existante = f"{typ}-{a.group(2)}", True
        elif j >= fin_corps or not lignes[j].strip():
            ancre = ""  # numéro attribué une fois toutes les ancres du corps relevées
        res.append({"type": typ, "nom": _une_ligne(m.group(2)) or _DEFAUT[typ],
                    "lignes": [l.rstrip("\r") for l in lignes[i + 1:j]],
                    "source": _source_de(secs, i), "ligne": i, "ancre": ancre, "ancre_existante": existante})
    for e in res:
        if e["ancre"] == "":
            n = 1
            while n in pris[e["type"]]:
                n += 1
            pris[e["type"]].add(n)
            e["ancre"] = f"{e['type']}-{n}"
    return res


def poser_ancres(md, encadres_):
    """Ajoute sous chaque encadré une ligne vide puis `^formule-N` / `^notion-N` (fin de ligne de la note) ;
    rien si l'ancre y est déjà ou si aucune ancre ne peut être posée."""
    lignes = _lignes(md)
    cr = "\r" if _fin_de_ligne(md) == "\r\n" else ""
    for e in sorted(encadres_, key=lambda x: x["ligne"], reverse=True):
        if not e.get("ancre") or e.get("ancre_existante"):
            continue
        j = e["ligne"] + 1 + len(e["lignes"])
        if j == len(lignes):  # encadré en dernière ligne, sans fin de ligne
            lignes[j - 1] += cr
            lignes[j:j] = [cr, "^" + e["ancre"]]
        else:
            lignes[j:j] = [cr, "^" + e["ancre"] + cr]
    return "\n".join(lignes)


def _entree(type_, nom, source, corps, ancre=None):
    out = [f"> [!{type_}] {_une_ligne(nom)} — {_une_ligne(source)}"] + list(corps)
    if ancre:
        out.append(f"> [[#^{ancre}|→ dans la leçon]]")
    return "\n".join(out)


def _partie(marque, titre, entrees, vide):
    return "\n".join([marque, titre, "\n\n".join(entrees) if entrees else vide])


def partie_formules(encadres_):
    """Partie Formules : chaque encadré `[!success]` du corps, LaTeX ou capture recopiés à l'identique."""
    entrees = [_entree("success", e["nom"], e["source"], e["lignes"], e["ancre"])
               for e in encadres_ if e["type"] == "formule"]
    return _partie(MARQUE_FORMULES, "## Formules", entrees, "Aucune formule dans cette leçon.")


def partie_notions(encadres_, ajoutees=()):
    """Partie Notions : encadrés `[!info]` du corps, puis notions ajoutées (déjà vérifiées) :
    {"nom", "definition" (citation exacte), "source"} — sans lien, faute d'ancre dans la leçon."""
    entrees = [_entree("info", e["nom"], e["source"], e["lignes"], e["ancre"])
               for e in encadres_ if e["type"] == "notion"]
    for n in ajoutees:
        corps = [("> " + l) if l.strip() else ">" for l in str(n.get("definition", "")).strip().split("\n")]
        entrees.append(_entree("info", n.get("nom", ""), n.get("source", ""), corps))
    return _partie(MARQUE_NOTIONS, "## Notions", entrees, "Aucune notion définie dans cette leçon.")


def ecrire_parties(md, formules, notions, resume):
    """Retire les parties déjà présentes (de la première marque Formules à la fin), puis ajoute les trois parties."""
    eol = _fin_de_ligne(md)
    lignes = _lignes(md)
    corps = lignes[:_fin_corps(lignes)]
    while corps and not corps[-1].strip():
        corps.pop()
    if corps:
        corps[-1] = corps[-1].rstrip("\r")
    nouvelles = ["", ""]  # fin de la dernière ligne du corps, puis ligne vide
    for k, p in enumerate((formules, notions, resume)):
        if k:
            nouvelles.append("")
        nouvelles += [l.rstrip("\r") for l in p.strip("\r\n").split("\n")]
    return "\n".join(corps) + eol.join(nouvelles) + eol


# ───────────── Résumé par l'IA (spec 7.2, 7.3, 7.6) ─────────────

LIMITE = 60000
NATURES = ("cours", "syllabus", "lecture", "cas", "exercice", "corrige", "article", "autre")
REPERE = "RÉSUMÉ DE CONTENU"
_IMAGE = re.compile(r"^[>\s]*!\[\[[^\]]*\]\]\s*$")
_LISTES = ("deroule", "points_cles", "liens", "notions", "synonymes_proposes", "sujets", "structure_annoncee",
           "divergences")
MOTS_MIN = 3


def texte_pour_ia(md):
    """Texte de la leçon montré à l'IA : sans en-tête YAML, sans lignes d'image `![[…]]`, sans les parties du bas."""
    lignes = md.replace("\r\n", "\n").split("\n")
    garde = [l for l in lignes[_debut_texte(lignes):_fin_corps(lignes)] if not _IMAGE.match(l)]
    return "\n".join(garde).strip("\n")


def _decouper_section(lignes, limite):
    """Section seule plus longue que la limite : coupée aux lignes vides ; chaque suite reprend le titre."""
    titre = lignes[0] if lignes and _TITRE.match(lignes[0]) else None
    marge = len(titre) + 2 if titre else 0
    paquets, cur = [], []
    for k, l in enumerate(lignes):
        cur.append(l)
        fin_paragraphe = not l.strip() or k == len(lignes) - 1
        if fin_paragraphe and len("\n".join(cur)) + marge > limite and len(cur) > 1:
            # le dernier paragraphe déborde : il passe au paquet suivant
            j = len(cur) - 1
            while j > 0 and cur[j - 1].strip():
                j -= 1
            if j > 0 and any(x.strip() for x in cur[:j]):
                paquets.append(cur[:j])
                cur = cur[j:]
    if cur:
        paquets.append(cur)
    res = []
    for k, p in enumerate(paquets):
        texte = "\n".join(p).strip("\n")
        if k and titre:
            texte = titre + "\n\n" + texte
        while len(texte) > limite:           # paragraphe géant sans ligne vide : coupe brute en dernier recours
            res.append(texte[:limite])
            texte = texte[limite:]
        if texte.strip():
            res.append(texte)
    return res


def morceaux(md, limite=LIMITE):
    """Texte pour l'IA en morceaux d'au plus `limite` caractères : un seul si le texte est court ; sinon
    sections consécutives regroupées, jamais coupées, sauf une section seule plus longue que la limite."""
    texte = texte_pour_ia(md)
    if len(texte) <= limite:
        return [texte]
    lignes = texte.split("\n")
    debuts = sorted({0} | {s["debut"] for s in sections(texte)})
    blocs = [lignes[a:b] for a, b in zip(debuts, debuts[1:] + [len(lignes)])]
    res, cur = [], []
    for b in blocs:
        if len("\n".join(b)) > limite:
            if cur:
                res.append("\n".join(cur))
                cur = []
            res += _decouper_section(b, limite)
        elif cur and len("\n".join(cur + b)) > limite:
            res.append("\n".join(cur))
            cur = list(b)
        else:
            cur += b
    if cur:
        res.append("\n".join(cur))
    return [r for r in res if r.strip()]


_FORMAT = """{
  "nature": "cours|syllabus|lecture|cas|exercice|corrige|article|autre",
  "question": "la problématique traitée, en une ou deux phrases",
  "idee_centrale": "la thèse ou le message principal",
  "deroule": ["Partie 1 …", "Partie 2 …"],
  "points_cles": [{"texte": "affirmation rédigée par toi", "source": "<source autorisée>"}],
  "liens": ["renvoi à une autre séance, lecture ou chapitre cité dans le texte"],
  "notions": [{"nom": "…", "definition": "citation exacte", "source": "<source autorisée>",
               "exemples": [{"texte": "citation exacte", "source": "<source autorisée>"}]}],
  "synonymes_proposes": [{"nom": "WACC", "meme_que": "Coût moyen pondéré du capital", "indice": "<source autorisée>"}],
  "sujets": [{"titre": "…", "connu": false}],
  "structure_annoncee": [],
  "position": "",
  "divergences": []
}"""

_REGLES = """Règles :
1. N'invente rien : tout vient du texte fourni. Une rubrique absente du texte reste vide ("" ou []).
2. Chaque point clé, notion et exemple cite sa source, recopiée telle quelle depuis la liste des sources autorisées ; aucune autre valeur n'est acceptée.
3. `definition` et `exemples.texte` sont des citations exactes, copiées sans changer un mot, d'au moins trois mots, prises dans le texte de la source indiquée (sans mise en forme ajoutée).
4. `notions` : seulement les notions définies dans le texte qui ne sont pas déjà dans un encadré « [!info] ».
5. `points_cles` : 3 à 7 points clés, chacun une affirmation d'une phrase, rédigée par toi, fidèle au texte.
6. `nature` : une valeur parmi cours, syllabus, lecture, cas, exercice, corrige, article, autre.
7. `deroule` : les parties dans l'ordre, une courte ligne chacune. `liens` : renvois cités dans le texte.
8. `sujets` : grands sujets traités, "connu": false. `structure_annoncee` et `position` : seulement si le texte annonce un plan ou un « où en sommes-nous » ; sinon [] et "". `divergences` : [].
9. Rédige en français ; les citations restent dans la langue du texte."""


def _liste_sources(sources):
    return "SOURCES AUTORISÉES\n" + "\n".join(f"- {s}" for s in sources) + "\nFIN DES SOURCES"


def consigne_resume(texte, sources):
    """Consigne d'un appel de résumé (sans outils) sur le texte d'une leçon ou d'un morceau de leçon."""
    return (f"{REPERE}\n"
            "Tu résumes une leçon convertie en Markdown. Tu n'as accès à aucun fichier ni outil. "
            "Réponds UNIQUEMENT par un objet JSON, sans texte avant ni après.\n\n"
            f"{_REGLES}\n\n{_liste_sources(sources)}\n\nFormat exact de la réponse :\n{_FORMAT}\n\n"
            f"TEXTE DE LA LEÇON\n<<<\n{texte}\n>>>\n")


def consigne_synthese(resumes_partiels, sources):
    """Consigne de l'appel de synthèse : six rubriques à partir des résumés partiels (documents longs)."""
    partiels = json.dumps(list(resumes_partiels), ensure_ascii=False, indent=1)
    return (f"{REPERE} — SYNTHÈSE\n"
            "Un long document a été résumé par parties. Tu reçois les résumés partiels (JSON) et tu produis le "
            "résumé du document entier. Tu n'as accès à aucun fichier ni outil. "
            "Réponds UNIQUEMENT par un objet JSON, sans texte avant ni après.\n\n"
            f"{_REGLES}\n"
            "10. Les citations (`definition`, `exemples.texte`) et les sources sont recopiées telles quelles depuis "
            "les résumés partiels : ne les modifie pas. Chaque point clé garde la source de sa partie d'origine.\n\n"
            f"{_liste_sources(sources)}\n\nFormat exact de la réponse :\n{_FORMAT}\n\n"
            f"RÉSUMÉS PARTIELS\n<<<\n{partiels}\n>>>\n")


_MARQUE_LISTE = re.compile(r"^(?:\s*(?:>|-\s|\*\s|\+\s))+\s*")


def _normaliser(texte):
    """Pour comparer une citation au texte : marques de liste et de citation en début de ligne, emphase
    (`**`, `*`, `_`), apostrophes et guillemets typographiques, espaces et retours à la ligne."""
    lignes = [_MARQUE_LISTE.sub("", l) for l in str(texte or "").replace("\r", "").split("\n")]
    t = " ".join(lignes)
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = re.sub(r"[*_]", "", t)
    return " ".join(t.split())


def _abrege(t, n=80):
    t = _une_ligne(t if isinstance(t, str) else json.dumps(t, ensure_ascii=False))
    return t if len(t) <= n else t[:n - 1] + "…"


def _extraire_json(texte):
    texte = str(texte or "")
    candidats = re.findall(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n\s*```", texte, re.S)
    i, j = texte.find("{"), texte.rfind("}")
    if 0 <= i < j:
        candidats.append(texte[i:j + 1])
    for c in candidats:
        try:
            d = json.loads(c)
        except ValueError:
            continue
        if isinstance(d, dict):
            return d
    raise ValueError("aucun JSON dans la réponse de l'IA")


def _texte(v):
    return v.strip() if isinstance(v, str) else ""


def valider(reponse_texte, md):
    """Extrait et vérifie le JSON de l'IA. Retourne (contenu_valide, rejets) ; rejets : « raison\\télément abrégé ».
    Point clé : source existante. Notion et exemple : citation d'au moins trois mots présente (normalisée) dans le
    texte de SA source ; nom de notion différent des encadrés. Lève ValueError si la réponse ne contient aucun JSON."""
    brut = _extraire_json(reponse_texte)
    lignes = md.replace("\r\n", "\n").split("\n")
    textes = {s["source"]: _normaliser("\n".join(lignes[s["debut"]:s["fin"]])) for s in sections(md)}
    deja = {_une_ligne(e["nom"]).casefold() for e in encadres(md) if e["type"] == "notion"}
    rejets = []

    def citation_ok(cit, source, quoi):
        if not isinstance(source, str) or source not in textes:
            rejets.append(f"{quoi} : source inconnue ({_abrege(source, 40)})\t{_abrege(cit)}")
            return False
        n = _normaliser(cit)
        if len(n.split()) < MOTS_MIN:
            rejets.append(f"{quoi} : citation trop courte\t{_abrege(cit)}")
            return False
        if n not in textes[source]:
            rejets.append(f"{quoi} : citation absente de {source}\t{_abrege(cit)}")
            return False
        return True

    c = {"nature": brut.get("nature") if brut.get("nature") in NATURES else "autre",
         "question": _texte(brut.get("question")), "idee_centrale": _texte(brut.get("idee_centrale")),
         "position": _texte(brut.get("position"))}
    for cle in _LISTES:
        v = brut.get(cle)
        c[cle] = v if isinstance(v, list) else []
    c["deroule"] = [_texte(x) for x in c["deroule"] if _texte(x)]
    c["liens"] = [_texte(x) for x in c["liens"] if _texte(x)]

    points = []
    for p in c["points_cles"]:
        texte, source = (_texte(p.get("texte")), p.get("source")) if isinstance(p, dict) else ("", None)
        if not texte:
            rejets.append(f"point clé vide\t{_abrege(p)}")
        elif not isinstance(source, str) or source not in textes:
            rejets.append(f"point clé : source inconnue ({_abrege(source, 40)})\t{_abrege(texte)}")
        else:
            points.append({"texte": texte, "source": source})
    c["points_cles"] = points

    notions, noms = [], set(deja)
    for n in c["notions"]:
        if not isinstance(n, dict) or not _texte(n.get("nom")):
            rejets.append(f"notion sans nom\t{_abrege(n)}")
            continue
        nom, definition, source = _une_ligne(n["nom"]), _texte(n.get("definition")), n.get("source")
        if nom.casefold() in noms:
            rejets.append(f"notion déjà présente ({'encadré' if nom.casefold() in deja else 'doublon'})\t{nom}")
            continue
        if not citation_ok(definition, source, f"notion « {_abrege(nom, 40)} »"):
            continue
        exemples = []
        for ex in n.get("exemples") if isinstance(n.get("exemples"), list) else []:
            t, s = (_texte(ex.get("texte")), ex.get("source")) if isinstance(ex, dict) else ("", None)
            if citation_ok(t, s, f"exemple de « {_abrege(nom, 40)} »"):
                exemples.append({"texte": t, "source": s})
        noms.add(nom.casefold())
        notions.append({"nom": nom, "definition": definition, "source": source, "exemples": exemples})
    c["notions"] = notions
    return c, rejets


def _rubrique(nom, valeur):
    if isinstance(valeur, list):
        if not valeur:
            return [f"> **{nom} :** —"]
        return [f"> **{nom} :**"] + [f"> - {_une_ligne(v)}" for v in valeur]
    return [f"> **{nom} :** {_une_ligne(valeur) or '—'}"]


def partie_resume(contenu, etat, raison=""):
    """Partie Résumé (spec 7.1). etat : "pret" (rubriques), "erreur" (« Résumé indisponible : raison »),
    "non_attendu" (envoyé sans résumé). La ligne Repères est complétée par script à l'envoi."""
    out = [MARQUE_RESUME, "## Résumé", "> [!abstract] Résumé de la leçon", "> **Repères :** à compléter à l'envoi"]
    if etat == "erreur":
        out.append(f"> Résumé indisponible : {_abrege(raison or 'erreur inconnue', 200)}")
    elif etat == "non_attendu":
        out.append("> Résumé non attendu")
    else:
        contenu = contenu or {}
        out += _rubrique("Question traitée", contenu.get("question", ""))
        out += _rubrique("Idée centrale", contenu.get("idee_centrale", ""))
        out += _rubrique("Déroulé", contenu.get("deroule") or [])
        out += _rubrique("Points clés", [f"{p['texte']} ({p['source']})" for p in contenu.get("points_cles") or []])
        out += _rubrique("Liens", contenu.get("liens") or [])
    return "\n".join(out)


# ───────────── Déroulement (spec 7.3) ─────────────

def _appel_ia(cfg, consigne, travail, mesures):
    import convertir                      # import tardif : convertir importera resumer (tâche 3)
    debut = time.time()
    code, sortie, err = convertir.appeler_claude(cfg, consigne, travail, [], modele=cfg.get("modele_resume") or "sonnet",
                                                 outils=False)
    mesures.append(convertir.mesures_depuis(sortie, debut))
    if code != 0 or sortie.get("is_error"):
        detail = _une_ligne(sortie.get("result") or err or "")[-150:]
        raise RuntimeError(f"Claude Code a échoué (code {code})" + (f" : {detail}" if detail else ""))
    return sortie.get("result") or ""


def _somme(mesures, debut):
    def total(cle):
        v = [m[cle] for m in mesures if m.get(cle) is not None]
        return sum(v) if v else None
    cout = total("cout_usd")
    return {"duree_s": round(time.time() - debut), "duree_claude_s": total("duree_claude_s"),
            "cout_usd": round(cout, 6) if cout is not None else None, "appels": len(mesures),
            "tokens_entree": total("tokens_entree"), "tokens_sortie": total("tokens_sortie"),
            "tokens_cache": total("tokens_cache"),
            "modeles": sorted({x for m in mesures for x in (m.get("modeles") or [])}) or None}


def _maj_zip(zp, nom_note, texte):
    """Remplace la note dans le ZIP de livraison (nouveau fichier, puis remplacement)."""
    tmp = zp + ".tmp"
    with zipfile.ZipFile(zp) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        cible = next((i.filename for i in src.infolist() if i.filename.replace("\\", "/") == nom_note), nom_note)
        for info in src.infolist():
            if info.filename != cible:
                dst.writestr(info, src.read(info))
        dst.writestr(cible, texte.encode("utf-8"))
    os.replace(tmp, zp)


def resumer(cfg, ident):
    """Parties du bas de la note de `livraison\\` : Formules et Notions (encadrés, puis notions vérifiées de l'IA)
    et Résumé (IA, vérifié). Écrit la note (et le ZIP de livraison s'il existe), `travail\\resume_contenu.json`,
    puis les champs de la fiche : contenu, contenu_etat, contenu_erreur, mesures_resume, contenu_apres_placement.
    N'écrit rien si la fiche a changé d'essai ; ne touche pas la note si elle a été placée entre-temps."""
    import commun
    fiche = commun.lire_fiche(cfg, ident)
    essai = fiche.get("essai")
    debut = time.time()
    base = commun.dossier(cfg, ident)
    livraison, travail = os.path.join(base, "livraison"), os.path.join(base, "travail")
    os.makedirs(travail, exist_ok=True)
    mesures, contenu, etat, raison = [], None, "pret", ""
    nouveau = chemin = nom = None
    try:
        nom = next(f for f in sorted(os.listdir(livraison)) if f.endswith(".md"))
        chemin = os.path.join(livraison, nom)
        with open(chemin, encoding="utf-8", newline="") as f:
            md = f.read()
        md = poser_ancres(md, encadres(md))
        enc = encadres(md)
        try:
            sources = [s["source"] for s in sections(md)]
            parts = morceaux(md)
            rejets = []
            if len(parts) == 1:
                rep = _appel_ia(cfg, consigne_resume(parts[0], sources), travail, mesures)
            else:
                partiels = []
                for p in parts:
                    c, rj = valider(_appel_ia(cfg, consigne_resume(p, sources), travail, mesures), md)
                    partiels.append(c)
                    rejets += rj
                rep = _appel_ia(cfg, consigne_synthese(partiels, sources), travail, mesures)
            contenu, rj = valider(rep, md)
            rejets += rj
            for r in dict.fromkeys(rejets):
                commun.journal(cfg, "resumes", f"rejet\t{ident}\t{r}")
        except Exception as e:  # noqa: BLE001 — une erreur de résumé ne bloque jamais la note
            contenu, etat, raison = None, "erreur", _abrege(f"{e}", 200)
        ajoutees = [{"nom": n["nom"], "definition": n["definition"], "source": n["source"]}
                    for n in (contenu or {}).get("notions", [])]
        nouveau = ecrire_parties(md, partie_formules(enc), partie_notions(enc, ajoutees),
                                 partie_resume(contenu, etat, raison))
    except Exception as e:  # noqa: BLE001 — note illisible : rien à écrire dans la note
        contenu, etat, raison, nouveau = None, "erreur", _abrege(f"{e}", 200), None

    actuelle = commun.lire_fiche(cfg, ident)
    if actuelle.get("essai") != essai:
        commun.journal(cfg, "resumes", f"{ident}\tessai périmé\t{essai} (fiche : {actuelle.get('essai')}), "
                                       f"résumé {etat} non enregistré")
        return {"contenu_etat": etat, "ecrit": False}
    placee = actuelle.get("etat") == "placee"
    if nouveau is not None and not placee:
        with open(chemin, "w", encoding="utf-8", newline="") as f:
            f.write(nouveau)
        for d in (base, livraison):
            zp = os.path.join(d, nom[:-3] + ".zip")
            if os.path.isfile(zp):
                try:
                    _maj_zip(zp, nom, nouveau)
                except Exception as e:  # noqa: BLE001
                    commun.journal(cfg, "resumes", f"{ident}\tZIP non mis à jour\t{zp}\t{e}")
    if contenu is not None:
        with open(os.path.join(travail, "resume_contenu.json"), "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False, indent=1)
    champs = {"contenu": contenu, "contenu_etat": etat, "contenu_erreur": raison or None,
              "mesures_resume": _somme(mesures, debut), "contenu_apres_placement": placee}
    actuelle.update(champs)
    commun.ecrire_fiche(cfg, actuelle)
    m = champs["mesures_resume"]
    if etat == "pret":
        issue = (f"prêt\t{len(contenu['points_cles'])} point(s) clé(s), {len(contenu['notions'])} notion(s) ajoutée(s)\t"
                 f"{m['appels']} appel(s)\t{m['cout_usd']} USD")
    else:
        issue = f"erreur\t{raison}\t{m['appels']} appel(s)\t{m['cout_usd']} USD"
    commun.journal(cfg, "resumes", f"{ident}\t{issue}" + ("\tarrivé après placement : note non modifiée" if placee else ""))
    return dict(champs, ecrit=True)
