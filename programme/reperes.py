"""reperes.py — repères proposés d'office pour un document reçu : cours, date de la séance, numéro de séance.

Rien n'est imposé : ce sont des valeurs préremplies dans le menu, que l'utilisateur peut corriger avant d'envoyer.
  - date de la séance : la date de la section Moodle du document si elle en a une, sinon la date du jour de réception ;
  - numéro de séance : lu dans le nom du document (« Séance 19 », « Séances 23-24 », « S22 », « Topic 8 »,
    « Week 3 », « Lecture 9 »), sinon dans le titre de sa section Moodle ;
  - tag : lu dans le nom du document et de sa section (« théorie », « Séance » → cours ; « Exercice », « Solution » →
    exercice ; « Syllabus », « Plan du cours » → syllabus…) ; quand le nom ne dit rien, le tag du résumé de l'IA reste ;
  - cours (seulement si rien d'autre ne l'a trouvé) : le cours dont une section Moodle porte la date du jour, sinon
    le seul cours dont les sections tombent ce jour de la semaine.
Fonctions pures : la date du jour et les cartes sont données par l'appelant.
"""
import datetime
import re

_SEANCE = re.compile(r"(?<![A-Za-zÀ-ÿ])(?:s[ée]ances?|s|topic|week|semaine|lecture|session|le[çc]on|chapitre)"
                     r"[\s_.-]*0*(\d{1,3})(?!\d)", re.I)
_DATE = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})$")


def numero_seance(*textes):
    """Premier numéro de séance trouvé dans les textes, dans l'ordre (« CS_2026 Séance 23 … » → "23"), sinon None."""
    for t in textes:
        m = _SEANCE.search(str(t or ""))
        if m:
            return str(int(m.group(1)))
    return None


# Tag d'après le nom : première règle qui s'applique, dans cet ordre (« plan du cours » est un syllabus, pas un cours).
_TAGS = (
    ("syllabus", r"syllabus|plan du cours|programme du cours|modalites|evaluation du cours|course outline|descriptif"),
    ("quiz", r"\bquiz"),
    ("exercice", r"exercices?|exercises?|solutions?|corrig|\bcas\b|\bcase\b|mock exam|examen|\bexam\b|probleme|problem set|travaux"),
    ("annexe", r"articles?|readings?|lecture obligatoire|videos?|annexes?|extrait|template"),
    ("cours", r"theorie|theory|seances?|\btopic|slides|\bcours\b|lectures?|chapitres?|\bweek|support"),
)


def _sans_accents(t):
    import unicodedata
    return unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()


def tag_par_nom(*textes):
    """Tag d'une note d'après les noms donnés (document, section), dans l'ordre de _TAGS ; None si rien ne le dit."""
    t = " ".join(_sans_accents(x) for x in textes if x)
    for tag, motif in _TAGS:
        if re.search(motif, t):
            return tag
    return None


def _jour(texte):
    m = _DATE.match(str(texte or ""))
    if not m:
        return None
    try:
        return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def section_de(carte, cmid):
    """Section Moodle de la ressource `cmid` dans la carte du cours, ou None."""
    r = ((carte or {}).get("ressources") or {}).get(str(cmid or ""))
    if not r:
        return None
    return next((s for s in carte.get("sections", []) if s.get("id") == r.get("section")), None)


def cours_du_jour(cartes, jour):
    """Cours à proposer pour un document reçu `jour` : celui dont une section Moodle porte cette date ; sinon le seul
    cours dont les sections datées tombent ce jour de la semaine. None si aucun, ou si plusieurs cours conviennent."""
    exacts, semaine = set(), set()
    for c in cartes:
        jours = [j for j in (_jour(s.get("date_section")) for s in c.get("sections", [])) if j]
        if jour in jours:
            exacts.add(c.get("cours_vault"))
        if any(j.weekday() == jour.weekday() for j in jours):
            semaine.add(c.get("cours_vault"))
    for candidats in (exacts, semaine):
        candidats.discard(None)
        if len(candidats) == 1:
            return next(iter(candidats))
        if candidats:
            return None
    return None


def proposer(carte, cmid, noms, jour):
    """{"date_proposee": "JJ.MM.AAAA", "seance_proposee": "N" (si trouvé)} pour un document reçu `jour`.
    `carte` et `cmid` : le cours et la ressource Moodle du document s'ils sont connus ; `noms` : titre et nom de fichier."""
    s = section_de(carte, cmid)
    date = (s or {}).get("date_section") if _jour((s or {}).get("date_section")) else None
    sortie = {"date_proposee": date or jour.strftime("%d.%m.%Y")}
    n = numero_seance(*noms, (s or {}).get("titre"))
    if n:
        sortie["seance_proposee"] = n
    t = tag_par_nom(*noms) or tag_par_nom((s or {}).get("titre"))
    if t:
        sortie["nature_proposee"] = t
    return sortie


def ressource_par_nom(carte, noms):
    """cmid de la ressource de la carte dont le nom ressemble au nom du document (même mots), sinon None."""
    def mots(t):
        return set(re.findall(r"[a-z0-9]{2,}", _sans_accents(re.sub(r"\.(pdf|pptx?|docx?|html?)$", "", str(t or ""), flags=re.I))))
    cibles = [mots(n) for n in noms if n]
    meilleur, score = None, 0.0
    for cmid, r in ((carte or {}).get("ressources") or {}).items():
        m = mots(r.get("nom"))
        for c in cibles:
            if m and c:
                s = len(m & c) / len(m | c)
                if s > score:
                    meilleur, score = cmid, s
    return meilleur if score >= 0.6 else None
