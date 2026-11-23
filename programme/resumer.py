"""Parties du bas de la leçon : Formules, Notions (par script) et Résumé (spec 7.1).

Fonctions pures sur le texte Markdown de la note : lecture des sections et des encadrés du corps,
pose des ancres `^formule-N` / `^notion-N`, rendu des parties et écriture en bas de la note.
Le texte de la leçon n'est jamais modifié, sauf l'ajout des lignes d'ancre.
"""
import re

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
