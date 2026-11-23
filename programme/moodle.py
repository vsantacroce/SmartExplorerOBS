"""Analyse d'une page de cours Moodle 4 (html.parser, sans IA) : sections, ressources, dates des titres."""
import datetime
import re
from html import unescape
from html.parser import HTMLParser

CONVERTIBLES = ("resource", "url", "folder", "page", "book")
MESSAGE_REFUS = "Cette page ne ressemble pas à une page de cours Moodle."

_VIDES = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

_MOIS = {
    "janvier": 1, "janv": 1, "january": 1, "jan": 1,
    "février": 2, "fevrier": 2, "févr": 2, "fevr": 2, "february": 2, "feb": 2,
    "mars": 3, "march": 3, "mar": 3,
    "avril": 4, "april": 4, "avr": 4, "apr": 4,
    "mai": 5, "may": 5,
    "juin": 6, "june": 6, "jun": 6,
    "juillet": 7, "juil": 7, "july": 7, "jul": 7,
    "août": 8, "aout": 8, "august": 8, "aug": 8,
    "septembre": 9, "sept": 9, "september": 9, "sep": 9,
    "octobre": 10, "october": 10, "oct": 10,
    "novembre": 11, "november": 11, "nov": 11,
    "décembre": 12, "decembre": 12, "december": 12, "déc": 12, "dec": 12,
}
_MOIS_RE = "(" + "|".join(sorted(_MOIS, key=len, reverse=True)) + r")\.?"


def _compacter(texte):
    return re.sub(r"\s+", " ", texte).strip()


def _date(jour, mois, annee):
    try:
        return datetime.date(int(annee), int(mois), int(jour)).strftime("%d.%m.%Y")
    except ValueError:
        return None


def date_depuis_titre(titre, annees):
    """Date « JJ.MM.AAAA » reconnue dans un titre de section, sinon None.
    Sans année dans le titre : première année de `annees` si le mois est >= 9, sinon la seconde ; None si `annees` est absent."""
    t = (titre or "").lower()
    m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", t)
    if m:
        return _date(m.group(1), m.group(2), m.group(3))
    m = re.search(r"\b(\d{1,2})(?:er)?\s+" + _MOIS_RE + r"(?:\s+(\d{4}))?(?!\w)", t)
    if m:
        jour, mois, annee = m.group(1), _MOIS[m.group(2)], m.group(3)
    else:
        m = re.search(r"\b" + _MOIS_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4})\b)?", t)
        if not m:
            return None
        jour, mois, annee = m.group(2), _MOIS[m.group(1)], m.group(3)
    if not annee:
        a = re.fullmatch(r"(\d{4})-(\d{4})", annees or "")
        if not a:
            return None
        annee = a.group(1) if mois >= 9 else a.group(2)
    return _date(jour, mois, annee)


class _Analyseur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pile = []              # une entrée par élément ouvert : {"tag", "role"}
        self.sections = []
        self.activites = []         # activités terminées, avec leur section
        self.section = None
        self.activite = None
        self.ignore = 0             # profondeur dans un bloc « courseindex »
        self.accesshide = 0
        self.captures = []          # [{"role", "tampon"}] en cours
        self.liens_cours = []
        self.titre_page = ""
        self._dans_title = False

    # -- structure
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag in _VIDES:
            return
        entree = {"tag": tag, "roles": []}
        self.pile.append(entree)
        if tag == "title":
            self._dans_title = True
        if tag == "a" and a.get("href") and "course/view.php" in a["href"]:
            self.liens_cours.append(a["href"])
        if any(c == "courseindex" or c.startswith("courseindex-") for c in classes):
            self.ignore += 1
            entree["roles"].append("ignore")
        if self.ignore:
            return
        if "accesshide" in classes or "visually-hidden" in classes:
            self.accesshide += 1
            entree["roles"].append("accesshide")
        if tag == "li" and a.get("data-for") == "section":
            self.section = {"id": a.get("data-id", ""), "ordre": None, "titre": a.get("data-sectionname", "").strip(),
                            "date_section": None, "resume_parts": [], "liens": [], "_numero": a.get("data-number")}
            self.sections.append(self.section)
            entree["roles"].append("section")
        elif tag == "li" and a.get("data-for") == "cmitem" and self.section is not None:
            type_ = next((c[len("modtype_"):] for c in classes if c.startswith("modtype_")), "")
            self.activite = {"cmid": a.get("data-id", ""), "type": type_, "nom": "", "nom_attr": "", "url": "", "section": self.section["id"],
                             "description": "", "dates": [], "fichiers": [], "_contenu": []}
            self.activites.append(self.activite)
            entree["roles"].append("activite")
        if self.activite is not None and a.get("data-activityname") and not self.activite["nom_attr"]:
            self.activite["nom_attr"] = a["data-activityname"].strip()
        if self.activite is not None and tag == "a" and not self.activite["url"]:
            if re.search(r"/mod/\w+/view\.php\?id=" + re.escape(self.activite["cmid"]) + r"\b", a.get("href") or ""):
                self.activite["url"] = a["href"]
        if "instancename" in classes and self.activite is not None and not self.activite["nom"]:
            self._ouvrir(entree, "nom")
        elif "summarytext" in classes and self.activite is None and self.section is not None:
            self._ouvrir(entree, "resume")
        elif self.activite is not None and any(c in ("activity-altcontent", "activity-description", "contentafterlink") for c in classes):
            self._ouvrir(entree, "contenu")
        elif "activity-dates" in classes and self.activite is not None:
            self._ouvrir(entree, "dates")
        if tag == "a" and a.get("href") and self.section is not None:
            h = a["href"].strip()
            if h and not h.startswith(("#", "javascript:")) and any(c["role"] in ("resume", "contenu") for c in self.captures):
                if self.activite is None or self.activite["type"] == "label":
                    if h not in self.section["liens"]:
                        self.section["liens"].append(h)

    def _ouvrir(self, entree, role):
        entree["roles"].append("capture")
        entree["capture"] = {"role": role, "tampon": []}
        self.captures.append(entree["capture"])

    def handle_endtag(self, tag):
        if tag in _VIDES:
            return
        idx = next((i for i in range(len(self.pile) - 1, -1, -1) if self.pile[i]["tag"] == tag), None)
        if idx is None:
            return
        while len(self.pile) > idx:
            self._fermer(self.pile.pop())

    def _fermer(self, e):
        if e["tag"] == "title":
            self._dans_title = False
        if "ignore" in e["roles"]:
            self.ignore -= 1
        if "accesshide" in e["roles"]:
            self.accesshide -= 1
        if "capture" in e["roles"]:
            c = e["capture"]
            self.captures.remove(c)
            texte = _compacter("".join(c["tampon"]))
            if c["role"] == "nom":
                self.activite["nom"] = texte
            elif c["role"] == "resume":
                self.section["resume_parts"].append(texte)
            elif c["role"] == "dates":
                if texte:
                    self.activite["dates"].append(texte)
            elif c["role"] == "contenu":
                self.activite["_contenu"].append(texte)
        if "activite" in e["roles"]:
            self.activite = None
        if "section" in e["roles"]:
            self.section = None

    def handle_data(self, data):
        if self._dans_title:
            self.titre_page += data
        if self.ignore or self.accesshide:
            return
        for c in self.captures:
            c["tampon"].append(data)


def _nom_du_cours(html, analyseur):
    m = re.search(r'class="[^"]*page-header-headings[^"]*"[^>]*>\s*<h1[^>]*>(.*?)</h1>', html, re.S)
    if m:
        nom = _compacter(unescape(re.sub(r"<[^>]+>", "", m.group(1))))
        if nom:
            return nom
    t = _compacter(analyseur.titre_page)
    t = re.sub(r"^Cours\s*:\s*", "", t)
    return re.sub(r"\s*\|[^|]*$", "", t)


def analyser(html, url=""):
    """Analyse le HTML d'une page de cours Moodle. Lève ValueError si la page n'en est pas une."""
    p = _Analyseur()
    p.feed(html or "")
    p.close()
    if not p.sections:
        raise ValueError(MESSAGE_REFUS)
    ident = None
    m = re.search(r"/course/view\.php\?id=(\d+)", url or "")
    if m:
        ident = m.group(1)
    else:
        for h in p.liens_cours:
            m = re.search(r"/course/view\.php\?id=(\d+)", h)
            if m:
                ident, url = m.group(1), re.sub(r"#.*$", "", h)
                break
    if not ident:
        raise ValueError(MESSAGE_REFUS)
    nom = _nom_du_cours(html, p)
    m = re.search(r"\b(20\d\d)-(20\d\d)\b", nom)
    annees = f"{m.group(1)}-{m.group(2)}" if m else None
    sections = []
    for i, s in enumerate(p.sections):
        numero = s.pop("_numero")
        s["ordre"] = int(numero) if numero and numero.isdigit() else i
        s["date_section"] = date_depuis_titre(s["titre"], annees)
        s["resume"] = _compacter(" ".join(x for x in s.pop("resume_parts") if x))
        sections.append(s)
    # le texte des labels rejoint le résumé de leur section
    par_id = {s["id"]: s for s in sections}
    ressources = {}
    for act in p.activites:
        contenu = _compacter(" ".join(x for x in act.pop("_contenu") if x))
        nom_attr = act.pop("nom_attr")
        if act["type"] == "label":
            s = par_id.get(act["section"])
            if s is not None and contenu:
                s["resume"] = _compacter(s["resume"] + " " + contenu)
            continue
        act["nom"] = act["nom"] or nom_attr
        act["description"] = contenu
        ressources[act["cmid"]] = act
    return {"cours": {"id": ident, "nom": nom, "url": url, "annees": annees}, "sections": sections, "ressources": ressources}
