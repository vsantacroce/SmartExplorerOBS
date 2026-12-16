"""reperes.py — repères proposés d'office pour un document reçu : cours, date de la séance, numéro de séance.

Rien n'est imposé : ce sont des valeurs préremplies dans le menu, que l'utilisateur peut corriger avant d'envoyer.
  - date de la séance : la date de la section Moodle du document si elle en a une, sinon la date du jour de réception ;
  - numéro de séance : lu dans le nom du document (« Séance 19 », « Séances 23-24 », « S22 »), sinon dans le titre
    de sa section Moodle ;
  - cours (seulement si rien d'autre ne l'a trouvé) : le cours dont une section Moodle porte la date du jour, sinon
    le seul cours dont les sections tombent ce jour de la semaine.
Fonctions pures : la date du jour et les cartes sont données par l'appelant.
"""
import datetime
import re

_SEANCE = re.compile(r"(?<![A-Za-zÀ-ÿ])(?:s[ée]ances?|s)[\s_.-]*0*(\d{1,3})(?!\d)", re.I)
_DATE = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})$")


def numero_seance(*textes):
    """Premier numéro de séance trouvé dans les textes, dans l'ordre (« CS_2026 Séance 23 … » → "23"), sinon None."""
    for t in textes:
        m = _SEANCE.search(str(t or ""))
        if m:
            return str(int(m.group(1)))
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
    return sortie
