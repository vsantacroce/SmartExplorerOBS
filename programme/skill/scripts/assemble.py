#!/usr/bin/env python3
"""assemble.py — Étape 4 : JSON des agents → note Markdown Obsidian + images + ZIP. Aucun LLM.

Usage : python3 assemble.py dossier_travail --cours "Nom du cours" --seance 2 --sigle RF --deck Eval
        [--date AAAA-MM-JJ] [--semestre A2026] [--charte charte.yaml]
Sortie : <travail>/livraison/<cours>/…, <travail>/livraison/<cours>.zip, <travail>/livraison/rapport.md
"""
import argparse
import datetime
import json
import os
import re
import unicodedata
import zipfile
from collections import Counter
from difflib import SequenceMatcher

import yaml
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
LEGENDE_N = re.compile(r"^\W*(exhibit|figure|table|tableau|annexe)\s*(\d+)", re.I)   # « Exhibit 3 … »
REF_N = re.compile(r"\b(Exhibit|Figure|Table|Tableau|Annexe)\s+(\d+)\b")             # renvoi dans le texte
ENUMERATION = re.compile(r"^\s*(\(?\d{1,2}[.)]|\([a-zA-Z]\)|[a-zA-Z][.)]|[A-ZÀ-Ý][a-zà-ÿ]+ \d{1,2}\s?:)\s")   # « 4. », « (2) », « (b) », « Situation 1 : »


# ───────────────────────── lecture ─────────────────────────
def lire_sortie(chemin):
    """sortie.json d'un lot, avec la même tolérance que valide_json (bloc de code ```json … ``` autour du JSON)."""
    with open(chemin, encoding="utf-8") as f:
        brut = f.read().strip()
    if brut.startswith("```"):
        brut = brut.split("\n", 1)[1].rsplit("```", 1)[0] if "\n" in brut else ""
    return json.loads(brut)


def charger(travail):
    """Inventaire, rejets et sorties d'agents. Une sortie illisible (JSON invalide ou forme inattendue) est ignorée
    et notée dans sorties["illisibles"] (nom du lot et raison), sans plantage."""
    def lire(*chemin):
        with open(os.path.join(*chemin), encoding="utf-8") as f:
            return json.load(f)
    inv = lire(travail, "inventaire.json")
    rejets = lire(travail, "rejets.json")
    sorties = {"agent_texte": {}, "agent_images": {}, "agent_formules": {}, "agent_manuscrit": [], "agent_plan": [],
               "illisibles": []}
    for d in lire(travail, "lots", "index.json"):
        d = os.path.join(travail, "lots", os.path.basename(d))      # dossier de travail déplaçable
        lot = lire(d, "lot.json")
        if not os.path.exists(os.path.join(d, "sortie.json")):
            continue                 # lot sans sortie (ex. plan non retenu) : ignoré, le contrôle le signale
        try:
            s = lire_sortie(os.path.join(d, "sortie.json"))
            if lot["agent"] == "agent_manuscrit":
                marques = list(s["marques"])
            elif lot["agent"] == "agent_plan":
                debuts = list(s["debuts"])
            else:
                zones = {z["zone"]: z for z in s["zones"]}
        except (ValueError, KeyError, TypeError) as e:
            sorties["illisibles"].append({"lot": os.path.basename(d), "raison": f"{type(e).__name__} : {e}"[:200]})
            continue
        if lot["agent"] == "agent_manuscrit":
            sorties["agent_manuscrit"] += marques
        elif lot["agent"] == "agent_plan":
            sorties["agent_plan"] = debuts
        else:
            sorties.setdefault(lot["agent"], {}).update(zones)
    return inv, rejets, sorties


PUCES = "•▪◦●○■□–-·\uf0b7\uf0a7\uf06e\uf0d8\uf076\uf0fc"
SYMBOLES = {"\uf0e0": "→", "\uf0e8": "→", "\uf0f0": "⇒", "\uf0de": "⇒", "\uf0b7": "•", "\uf0a7": "▪"}


# ───────── défaut D6 : niveaux de titres frères ─────────
NUM_TITRE = re.compile(r"^\W*(\d+(?:\.\d+)*)\.?\s")
CHAPITRE = re.compile(r"^\W*(chapter|chapitre|part|partie|section)\s+(\d+|[IVXLC]+)\b", re.I)   # défaut D33


def profondeur_numero(t):
    """Profondeur de la numérotation d'un titre : « 4. » → 1, « 4.1. » → 2, « Chapter 3 … » → 1, titre sans numéro → 0."""
    t = " ".join((t or "").replace("**", "").split())
    m = NUM_TITRE.match(t)
    if m:
        return len(m.group(1).split("."))
    return 1 if CHAPITRE.match(t) else 0


def harmoniser_niveaux(titres):
    """Défaut D6 : deux titres frères (même hauteur de ligne à 10 % près, même profondeur de numérotation) lus dans
    deux lots différents reçoivent parfois des niveaux différents. À hauteur égale, le niveau est celui que l'Agent
    Texte a donné le plus souvent aux titres numérotés les moins profonds ; un titre sans numéro est leur frère, un
    titre numéroté plus profond descend d'autant de niveaux. Aucun mot n'est touché, seul le nombre de dièses change.
    titres : [(zone, hauteur_de_ligne, texte, niveau_agent)] → {zone: niveau} pour les seuls niveaux changés."""
    from collections import Counter
    groupes = []
    for zid, h, t, niv in sorted(titres, key=lambda x: -x[1]):
        for g in groupes:
            if abs(h - g["h"]) <= 0.1 * max(h, g["h"]):
                g["membres"].append((zid, t, niv))
                break
        else:
            groupes.append({"h": h, "membres": [(zid, t, niv)]})
    change = {}
    for g in groupes:
        profs = {profondeur_numero(t) for _, t, _ in g["membres"]}
        if not profs - {0}:
            continue                        # aucun titre numéroté dans le groupe : rien ne dit qui est frère de qui
        base = min(p for p in profs if p)
        refs = [niv for _, t, niv in g["membres"] if profondeur_numero(t) == base and niv]
        if len(g["membres"]) < 2 or not refs:
            continue
        compte = Counter(refs)
        cible = max(n for n, k in compte.items() if k == max(compte.values()))   # D33 : égalité → le plus profond (ne remonte pas au niveau du titre du document)
        for zid, t, niv in g["membres"]:
            p = profondeur_numero(t)
            attendu = cible + (p - base if p and p > base else 0)
            if not p and niv and niv > cible:
                continue                    # défaut D33 : titre sans numéro placé plus bas par l'agent = sous-titre, pas un frère
            if niv and niv != attendu:
                change[zid] = attendu
    return change


def texte_natif_md(z, hauteur=None):
    """Texte natif → lignes logiques. Le PDF coupe le texte en lignes visuelles ; on les recolle,
    on ne coupe qu'aux puces. Le gras de la source est conservé (** **), rien d'autre n'est modifié."""
    items = []          # (niveau_puce, texte) ; niveau 0 = pas de puce
    lignes = list(z["lignes"])
    if hauteur and z["bbox"][3] > 0.85 * hauteur:            # n° de page collé en bord de zone (pied de diapositive)
        while lignes and re.fullmatch(r"\s*\d{1,3}\s*", "".join(sp["texte"] for sp in lignes[-1])):
            lignes.pop()
        while lignes and re.fullmatch(r"\s*\d{1,3}\s*", "".join(sp["texte"] for sp in lignes[0])):
            lignes.pop(0)
    for ligne in lignes:
        morceaux = []
        for sp in ligne:
            t = "".join(SYMBOLES.get(c, c) for c in sp["texte"])
            coeur = t.strip()
            if sp["gras"] and coeur and coeur not in PUCES:
                debut, fin = t[:len(t) - len(t.lstrip())], t[len(t.rstrip()):]
                t = f"{debut}**{coeur}**{fin}"
            morceaux.append(t)
        texte = re.sub(r"\*\*(\s*)\*\*", r"\1", "".join(morceaux))      # gras contigus fusionnés
        nu = texte.strip().replace("*", "")
        if not nu:
            continue
        if nu in PUCES:                                           # puce seule sur sa ligne : nouvel item
            items.append([2 if nu in "–-" else 1, ""])
            continue
        if items and ENUMERATION.match(texte.lstrip("*")) and not z.get("lignes_logiques"):
            items.append([0, texte.strip()])                      # « 2. Revoir … » : nouvel item, pas la suite du précédent
            continue
        if re.fullmatch(r"\d{1,2}[.)]", nu):                     # numéro de liste seul sur sa ligne
            items.append([0, nu])
            continue
        m = re.match(r"^\s*([•▪◦●○■□·–])\s+", texte)
        if m:                                                     # puce + texte sur la même ligne
            items.append([2 if m.group(1) == "–" else 1, texte[m.end():].strip()])
        elif items and (items[-1][1] == "" or re.fullmatch(r"\d{1,2}[.)]", items[-1][1])) and z.get("lignes_logiques"):
            items[-1][1] = (items[-1][1] + " " + texte.strip()).strip()   # texte de la puce posée juste avant
        elif z.get("lignes_logiques"):
            items.append([0, texte.strip()])                      # PPTX : chaque paragraphe reste une ligne
        elif items and (items[-1][1] == "" or re.fullmatch(r"\d{1,2}[.)]", items[-1][1]) or not re.search(r"[.!?:]$", items[-1][1].rstrip("*"))):
            items[-1][1] = (items[-1][1] + " " + texte.strip()).strip()   # suite de la ligne visuelle
        else:
            items.append([0, texte.strip()])
    out = []
    for niveau, t in items:
        t = re.sub(r"\s+([.,;:!?])(?=\s|$)", r"\1", t) if False else re.sub(r"\s{2,}", " ", t)
        out.append(("  " * (niveau - 1) + "- " + t) if niveau else t)
    return re.sub(r"\*\* \*\*", " ", "\n".join(out))     # gras coupé par un retour de ligne visuel


# ───────────────────────── surlignage (recalage des marques) ─────────────────────────
def trouver(cible, texte, seuil=0.85):
    """Position (début, fin) de la cible dans le texte : exacte, sinon approximative (fenêtre glissante)."""
    i = texte.lower().find(cible.lower())
    if i >= 0:
        return i, i + len(cible)
    n = len(cible)
    meilleur, pos = 0, None
    for debut in range(0, max(1, len(texte) - n + 1)):
        for long_ in (n - 2, n, n + 2):
            morceau = texte[debut:debut + long_]
            r = SequenceMatcher(None, cible.lower(), morceau.lower()).ratio()
            if r > meilleur:
                meilleur, pos = r, (debut, debut + long_)
    return pos if meilleur >= seuil else None


def appliquer_surlignages(texte, plages):
    """plages : liste (début, fin) ; fusionne les chevauchements, insère ==…== sans toucher au texte."""
    plages = sorted(plages)
    fusion = []
    for a, b in plages:
        if fusion and a <= fusion[-1][1]:
            fusion[-1][1] = max(fusion[-1][1], b)
        else:
            fusion.append([a, b])
    for a, b in reversed(fusion):
        # ne jamais couper un mot : on étend aux limites de mot
        while a > 0 and texte[a - 1].isalnum():
            a -= 1
        while b < len(texte) and texte[b].isalnum():
            b += 1
        texte = texte[:a] + "==" + texte[a:b].strip() + "==" + texte[b:] if texte[a:b].strip() else texte
    return texte


def mots_nus(t):
    return sorted(re.findall(r"[^\W_]+", re.sub(r"<br>|\*\*|\|", " ", t or "").lower()))


def grille_md(r):
    """Rôle `grille` de l'Agent Texte → tableau Markdown. Cellules recopiées telles quelles."""
    lignes = [l for l in (r.get("lignes") or []) if any((c or "").strip() for c in l)]
    entete = [c for c in (r.get("entete") or [])]
    if not lignes and not any((c or "").strip() for c in entete):
        return None
    n = max([len(l) for l in lignes] + [len(entete)])
    def rang(cs):
        cs = list(cs) + [""] * (n - len(cs))
        return "| " + " | ".join(" ".join((c or "").split()).replace("|", "\\|") for c in cs) + " |"
    return "\n".join([rang(entete), "|" + " --- |" * n] + [rang(l) for l in lignes])


def callout(type_, titre, corps):
    lignes = [f"> [!{type_}] {titre}".rstrip()] + [("> " + l) if l else ">" for l in corps.split("\n")]
    return "\n".join(lignes)


# ───────────── encadré de formule (partagé par les assemblages diapositives et documents) ─────────────
def nom_verifie(nom, texte, defaut):
    """Nom proposé par un agent : gardé seulement s'il figure dans `texte` (casse, espaces et gras ignorés) ;
    renvoie alors la sous-chaîne du DOCUMENT (sa casse et son orthographe, espaces réduits, gras retiré)."""
    propre = " ".join((nom or "").replace("**", "").split())[:80].strip()
    if not propre:
        return defaut
    brut = (texte or "").replace("**", "")
    norm, pos = [], []                              # texte normalisé caractère par caractère, et position dans `brut`
    for i, c in enumerate(brut):
        if c.isspace():
            if norm and norm[-1] != " ":
                norm.append(" ")
                pos.append(i)
            continue
        b = c.lower()
        norm.append(b if len(b) == 1 else c)
        pos.append(i)
    k = "".join(norm).find("".join(b if len(b := c.lower()) == 1 else c for c in propre))
    if k < 0:
        return defaut
    return " ".join(brut[pos[k]:pos[k + len(propre) - 1] + 1].split())


def latex_lignes(latex):
    """LaTeX de l'agent → lignes sans délimiteurs `$`, découpé sur les retours à la ligne et le double antislash."""
    lignes = []
    for l in re.split(r"\\\\|\r?\n", latex or ""):
        l = re.sub(r"(?<!\\)\$+", "", l).strip()
        if l:
            lignes.append(l)
    return lignes


_MOT = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")
_AMBIGU = re.compile(r"^\d{1,3}[.,]\d{3}$")
_MILLIERS_ESPACE = re.compile(r"(?<![\d.,'’])\d{1,3}(?: \d{3}(?!\d))+(?:[.,]\d+)?")   # « 10 120 » : un espace ordinaire entre groupes
_EXPOSANTS = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹]+|[₀₁₂₃₄₅₆₇₈₉]+")
_CHIFFRES_EXPOSANTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")
_CMD = re.compile(r"\\([A-Za-z]+|.)", re.S)
_ESPACES_FINES = re.compile(r"(?<=\d)\\[,;! ](?=\d)")
_VIRGULE_TEX = re.compile(r"(?<=\d)\{,\}(?=\d)")
_ASCII_LATEX = re.compile(r"<=|>=|!=|<>|=>|->|\+-|\+/-|[-−–]{2}")     # interdit dans le LaTeX (hors noms de commandes)
_REL_ORIGINE = re.compile(r"<-+>|<=|>=|<>|!=|\+/-|\+-|=>|-+>|<-+|[≤≥≠≈≃~±∓÷→⇒←↔]")
_REL_GENRE = {"<=": "≤", ">=": "≥", "<>": "≠", "!=": "≠", "≃": "≈", "~": "≈", "+/-": "±", "+-": "±", "=>": "⇒"}
_REL_CMD = {"leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "approx": "≈", "pm": "±", "mp": "∓", "div": "÷",
            "to": "→", "rightarrow": "→", "Rightarrow": "⇒"}
_SURS = set("frac dfrac tfrac text textbf textit mathrm mathbf mathit operatorname times cdot left right big Big "
            "quad qquad ldots cdots dots".split())
_SURS_SIGNES = set(" ,;:!%$\\")                     # \<espace> \, \; \: \! \% \$ et \\
_CMD_MOTS = {"log": "log", "ln": "ln", "exp": "exp", "max": "max", "min": "min", "lim": "lim", "det": "det", "sin": "sin",
             "cos": "cos", "tan": "tan", "arg": "arg", "sup": "sup", "inf": "inf", "gcd": "gcd", "mod": "mod", "bmod": "mod"}
_CMD_SYMBOLES = {"sum": ("Σ", "∑"), "prod": ("Π", "∏"), "int": ("∫",), "sqrt": ("√",), "infty": ("∞",), "partial": ("∂",)}
_GREC_MIN = dict(zip("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi chi psi omega".split(),
                     "αβγδεζηθικλμνξπρστυφχψω"))
_GREC_MAJ = {"Delta": "Δ", "Sigma": "Σ∑", "Omega": "Ω", "Gamma": "Γ", "Lambda": "Λ", "Phi": "Φ", "Pi": "Π∏", "Theta": "Θ"}
_GLYPHES_COMPTES = set("≤≥≠≈≃±∓÷→⇒−×·–⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉")   # comptés ailleurs, ou neutres (× ·)
_GLYPHES_SYMBOLES = {"∑": "Σ∑", "∏": "Π∏", "∫": "∫", "√": "√", "∞": "∞", "∂": "∂"}
_GREC_NOMS = {g: n for n, g in _GREC_MIN.items()} | {g: n for n, gs in _GREC_MAJ.items() for g in gs}
_MOINS_TOUJOURS = "−－﹣‒⁻₋"                        # original : toujours un moins (hors suite de tirets)
_POURCENTS = "%‰‱"
_GLYPHES_PERMIS = _GLYPHES_COMPTES | set(_POURCENTS) | set("×·€£’‘“”«»…   ")


def _jetons(texte, est_latex):
    """(mots d'au moins 2 lettres, casse d'origine ; nombres : clés ('n', écriture) ou ('a', séparateur, chiffres))."""
    t = _EXPOSANTS.sub(lambda m: " " + m.group().translate(_CHIFFRES_EXPOSANTS), texte)
    if est_latex:
        t = _ESPACES_FINES.sub("", t)                            # espaces fines dans les nombres
        t = _VIRGULE_TEX.sub(",", t)                             # 22{,}5 s'écrit comme 22,5
        t = _CMD.sub(" ", t)                                     # commandes (vérifiées à part)
        t = t.replace("{", " ").replace("}", " ")
    t = re.sub(r"(?<=\d)['’   ](?=\d)", "", t)   # séparateurs de milliers
    t = re.sub(r"-{2,}", " ", t)                                  # traits de fraction du texte d'origine
    mots = [m for m in _MOT.findall(t) if len(m) >= 2]
    nombres = []
    for n in _NOMBRE.findall(t):
        if _AMBIGU.match(n):                                      # 1,500 ou 1.500 : écriture à conserver
            nombres.append(("a", n[-4], n[:-4] + n[-3:]))
        else:                                                     # 22,5 et 22.5 restent distincts
            nombres.append(("n", n))
    return mots, nombres


def _relations(texte, est_latex):
    """Compte des relations par genre (≤ ≥ ≠ ≈ ± ∓ ÷ → ⇒ …) et texte débarrassé des écritures ASCII (original seulement)."""
    c = Counter()
    if est_latex:
        for nom in _CMD.findall(texte):
            if nom in _REL_CMD:
                c[_REL_CMD[nom]] += 1
        for g in re.findall("[≤≥≠≈≃±∓÷→⇒]", texte):
            c[_REL_GENRE.get(g, g)] += 1
        return c, texte

    def genre(m):
        r = m.group()
        c["←" if r.startswith("<-") and not r.endswith(">") else "↔" if r.startswith("<-") else
          "→" if r.endswith(">") and "-" in r else _REL_GENRE.get(r, r)] += 1
        return " "
    return c, _REL_ORIGINE.sub(genre, texte)


def _signes(texte, est_latex):
    """((nb de +, nb de =), nb de signes moins, (nb de <, nb de >)). Original : lignes de traits, traits accolés,
    traits d'union (tout tiret Pd hors `−` `－` `﹣` `‒`) entre deux lettres ignorés ; `−` et un tiret en début de ligne (puce ou moins renvoyé
    à la ligne) comptent. LaTeX : chaque `-` `−` `–` compte (les autres tirets y sont refusés par _glyphes_ok)."""
    t = "\n".join(l for l in texte.split("\n") if not re.fullmatch(r"[\s\-=_*—–−]{3,}", l))
    def tiret(x):                                   # original : tout tiret Unicode (Pd) se lit comme `-`
        return x in _MOINS_TOUJOURS or unicodedata.category(x) == "Pd"
    moins = 0
    for ligne in t.split("\n"):
        for i, c in enumerate(ligne):
            if est_latex:
                moins += c in "-−–"
                continue
            if not tiret(c):
                continue
            av = ligne[i - 1] if i else " "
            ap = ligne[i + 1] if i + 1 < len(ligne) else " "
            if tiret(av) or tiret(ap) or (c not in _MOINS_TOUJOURS and av.isalpha() and ap.isalpha()):
                continue
            moins += 1
    return (t.count("+"), t.count("=")), moins, (t.count("<"), t.count(">"))


def _commandes_ok(latex, texte, connus, bruts):
    """Chaque commande LaTeX doit être neutre, ou son mot / son symbole doit figurer dans l'original."""
    for nom in _CMD.findall(_ESPACES_FINES.sub("", latex)):
        if len(nom) == 1 and not nom.isalpha():
            if nom in _SURS_SIGNES:
                continue
        elif nom in _SURS or nom in _REL_CMD:                     # relations : comptées par genre à part
            continue
        elif nom in _CMD_MOTS:
            if _CMD_MOTS[nom] not in connus:
                return f"mot absent du document : {_CMD_MOTS[nom]}"
            continue
        elif nom in _CMD_SYMBOLES:
            if not any(g in texte for g in _CMD_SYMBOLES[nom]):
                return f"symbole absent du document : \\{nom}"
            continue
        elif nom in _GREC_MIN:                                    # minuscule : glyphe ou nom en minuscules
            if _GREC_MIN[nom] not in texte and nom not in bruts:
                return f"lettre grecque absente du document : \\{nom}"
            continue
        elif nom in _GREC_MAJ:                                    # majuscule : glyphe ou nom capitalisé
            if not any(g in texte for g in _GREC_MAJ[nom]) and nom not in bruts and nom.upper() not in bruts:
                return f"lettre grecque absente du document : \\{nom}"
            continue
        return f"commande LaTeX non vérifiable : \\{nom}"
    return ""


def _glyphes_ok(latex, texte, bruts):
    """Caractères non ASCII tapés dans le LaTeX (liste blanche) : lettres latines (accentuées, hors lettres modificatives),
    × · € £ ‰ ‱, ponctuation typographique ’ ‘ “ ” « » …, espaces insécables et fines, glyphes comptés ailleurs ;
    ∑ ∏ ∫ √ ∞ ∂ et lettres grecques exigent leur glyphe (ou leur nom) dans l'original ; tout le reste est refusé."""
    for ch in dict.fromkeys(latex):
        if ch.isascii() or ch in _GLYPHES_COMPTES:
            continue
        if ch in _GLYPHES_SYMBOLES:
            if not any(g in texte for g in _GLYPHES_SYMBOLES[ch]):
                return f"symbole absent du document : {ch}"
            continue
        if unicodedata.name(ch, "").startswith("GREEK"):
            nom = _GREC_NOMS.get(ch)
            equiv = _GREC_MAJ.get(nom, ch) if nom else ch
            if not any(g in texte for g in equiv) and not (nom and (nom in bruts or nom.upper() in bruts)):
                return f"lettre grecque absente du document : {ch}"
            continue
        if ch in _GLYPHES_PERMIS:
            continue
        if unicodedata.name(ch, "").startswith("LATIN") and unicodedata.category(ch) not in ("Lm", "Lo"):   # lettres accentuées (ǃ ǀ ǂ : Lo, refusées)
            continue
        return f"symbole non vérifiable dans le LaTeX : {ch}"
    return ""


_LIGNE_FORMULE = re.compile(r"[\d=+−\-–×/*<>≤≥≠≈±÷]")     # une ligne qui en contient un n'est pas une ligne-titre


def _norm_nom(t):
    """Normalisation de nom_verifie : gras retiré, minuscules, espaces multiples réduits."""
    return " ".join((t or "").replace("**", "").lower().split())


def latex_fidele(lignes, texte_origine, nom=None):
    """Fidélité du LaTeX au texte d'origine : commandes vérifiables, mots (≥ 2 lettres) du LaTeX présents dans l'origine,
    mots (≥ 3 lettres) de l'origine présents dans le LaTeX (hors lignes-titres égales au `nom` de l'encadré : sans chiffre ni opérateur), nombres en
    multi-ensemble dans les deux sens (milliers ignorés), relations par genre, nombre de %, de +, de =, de − et de < >.
    Retourne (True, "") ou (False, raison courte)."""
    latex = unicodedata.normalize("NFC", "\n".join(lignes))
    texte = unicodedata.normalize("NFC", texte_origine or "")
    mots_l, nb_l = _jetons(latex, True)
    ecrits_nb = {k[1] if k[0] == "n" else k[2] for k in nb_l}    # 10 120 de l'original fusionné seulement si 10120 est au LaTeX
    texte = _MILLIERS_ESPACE.sub(lambda m: m.group().replace(" ", "") if m.group().replace(" ", "") in ecrits_nb else m.group(), texte)
    mots_o, nb_o = _jetons(texte, False)
    if not mots_o and not nb_o:
        return False, "texte d'origine vide ou sans mot ni nombre"
    if re.search(r"(?<!\\)(?:\\\\)*%", latex):                    # % précédé d'un nombre pair de antislash : commentaire TeX
        return False, "% non échappé dans le LaTeX"
    if _ASCII_LATEX.search(_CMD.sub(" ", latex)):
        return False, "relation ou tiret ASCII non vérifiable dans le LaTeX"
    raison = _glyphes_ok(latex, texte, set(mots_o))
    if raison:
        return False, raison
    connus = {m.lower().replace("’", "'") for m in mots_o}
    raison = _commandes_ok(latex, texte, connus, set(mots_o))
    if raison:
        return False, raison
    for m in mots_l:
        if m.lower().replace("’", "'") not in connus:
            return False, f"mot absent du document : {m}"
    def cle(m):
        return m.lower().replace("’", "'")
    tapes = Counter(cle(m) for m in mots_l if len(m) >= 3)        # mots du LaTeX (3 lettres ou plus), \log compris
    tapes.update(_CMD_MOTS[x] for x in _CMD.findall(latex) if x in _CMD_MOTS and len(_CMD_MOTS[x]) >= 3)
    ecrits = Counter(tapes)                                       # + noms grecs (\beta, β), comptés pour l'original seulement
    ecrits.update(x.lower() for x in _CMD.findall(latex) if x in _GREC_MIN or x in _GREC_MAJ)
    ecrits.update(_GREC_NOMS[c].lower() for c in latex if c in _GREC_NOMS)
    n = _norm_nom(unicodedata.normalize("NFC", nom or ""))
    if n in ("", "formule", "concept"):                           # noms par défaut : rien n'est excusé
        mots_titre = mots_o
    else:                                                         # ligne-titre égale au nom de l'encadré : excusée
        mots_titre = _jetons("\n".join(l for l in texte.split("\n") if _norm_nom(l) != n or _LIGNE_FORMULE.search(l)), False)[0]
    exiges = Counter(cle(m) for m in mots_titre if len(m) >= 3)   # hors lignes-titres excusées
    tous = Counter(cle(m) for m in mots_o if len(m) >= 3)          # lignes-titres comprises
    cl, co = Counter(nb_l), Counter(nb_o)
    tot_l, tot_o = Counter(cl), Counter(co)
    for k in list(cl) + list(co):                                 # mêmes nombres, même écriture
        m = min(cl[k], co[k])
        cl[k] -= m
        co[k] -= m
    for a, b in ((cl, co), (co, cl)):                             # 1,500 écrit d'un côté, 1500 (ou 1'500) de l'autre
        for k in [k for k in a if k[0] == "a" and a[k] > 0]:
            m = min(a[k], b[("n", k[2])])
            a[k] -= m
            b[("n", k[2])] -= m
    for k in dict.fromkeys(list(tot_l) + list(tot_o)):
        if cl[k] != co[k]:
            v = k[1] if k[0] == "n" else k[2][:-3] + k[1] + k[2][-3:]
            return False, f"nombre en trop/en moins : {v} (LaTeX {tot_l[k]}, document {tot_o[k]})"
    for m in mots_titre:                                          # mot de 3 lettres ou plus de l'original oublié (en nombre)
        if len(m) >= 3 and ecrits[cle(m)] < exiges[cle(m)]:
            return False, f"mot absent du LaTeX : {m}" if not ecrits[cle(m)] else \
                f"mot en moins dans le LaTeX : {m} (LaTeX {ecrits[cle(m)]}, document {exiges[cle(m)]})"
    for m in tapes:                                               # mot répété dans le LaTeX plus que dans l'original
        if tapes[m] > tous[m]:
            return False, f"mot en trop dans le LaTeX : {m} (LaTeX {tapes[m]}, document {tous[m]})"
    rl, _ = _relations(latex, True)
    ro, texte_sans = _relations(texte, False)
    for g in dict.fromkeys(list(rl) + list(ro)):
        if rl[g] != ro[g]:
            return False, f"relation {g} : LaTeX {rl[g]}, document {ro[g]}"
    if any(latex.count(c) != texte.count(c) for c in _POURCENTS):
        return False, "signes % ou ‰ différents"
    sl, so = _signes(latex, True), _signes(texte_sans, False)
    if sl[0] != so[0]:
        return False, "signes + ou = différents"
    if sl[1] != so[1]:
        return False, "signes − différents"
    if sl[2] != so[2]:
        return False, "signes < ou > différents"
    nu = _CMD.sub(" ", latex)                                     # \| et \! sont des commandes, pas des signes
    if nu.count("|") != texte_sans.count("|") or nu.count("!") != texte_sans.count("!"):
        return False, "signes | ou ! différents"
    return True, ""


def encadre_formule(nom, f, texte_origine, capture=None):
    """Encadré `[!success]` d'une formule : LaTeX seul si lisible et fidèle ; sinon la capture (si donnée), sinon None.
    Retourne (encadré ou None, raison du refus ou "")."""
    nom = (nom or "").strip() or "Formule"
    if not isinstance(f, dict):
        raison = "pas de sortie de l'Agent Formules" if f is None else "réponse de l'agent invalide"
    elif not f.get("lisible"):
        raison = "formule non lisible"
    elif not isinstance(f.get("latex"), str):
        raison = "LaTeX invalide"
    else:
        lignes = latex_lignes(f["latex"])
        ok, raison = latex_fidele(lignes, texte_origine, nom) if lignes else (False, "LaTeX vide")
        if ok:
            d = "$" if f.get("affichage") == "ligne" else "$$"
            return callout("success", nom, "\n".join(d + l + d for l in lignes)), ""
    if capture:
        return callout("success", nom, f"![[{capture}]]"), raison
    return None, raison

# ───────────────────────── assemblage ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("travail")
    ap.add_argument("--cours", help="seulement si le document appartient à un cours")
    ap.add_argument("--seance", type=int, default=1)
    ap.add_argument("--sigle", help="sigle du cours ou du document (sinon tiré du titre)")
    ap.add_argument("--deck", default="")
    ap.add_argument("--titre", help="titre du document (sinon premier titre trouvé, ou nom du fichier)")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--semestre", default="A2026")
    ap.add_argument("--charte", default=os.path.join(ICI, "..", "charte.yaml"))
    a = ap.parse_args()
    charte = yaml.safe_load(open(a.charte, encoding="utf-8"))
    inv, rejets, s = charger(a.travail)

    # mode : cours (si indiqué) ou document
    titre = a.titre
    if not titre:
        for u in inv["unites"]:
            for z in u["zones"]:
                r = s["agent_texte"].get(z["id"])
                t_ = (r or {}).get("texte") or (texte_natif_md(z) if r and r["source"] == "natif" and z.get("lignes") else None)
                if r and r["role"] == "titre" and t_:
                    titre = " ".join(t_.replace("**", "").split())
                    break
            if titre:
                break
    titre = re.sub(r'[\\/:*?"<>|#^\[\]]', "", titre or os.path.splitext(inv["source"])[0]).strip()
    if len(titre) > 80:                                        # nom de fichier coupé au mot, jamais au milieu d'un mot
        titre = titre[:80].rsplit(" ", 1)[0].rstrip(" ,;:-–—")
    titre_yaml = titre                         # le titre tel qu'écrit, pour les propriétés
    titre = titre.rstrip(". ")                 # noms de fichiers : « S.A. » + « .md » donnerait « S.A..md »
    sigle = a.sigle or "".join(m[0] for m in re.findall(r"[A-Za-zÀ-ÿ]+", titre) if m[0].isupper())[:6] or "DOC"
    mode = "cours" if a.cours else "document"
    n = charte["nommage"][mode]
    champs = {"cours": a.cours, "nn": f"{a.seance:02d}", "titre": titre, "sigle": sigle, "deck": a.deck}
    nom_note = n["note"].format(**champs)
    dossier_img = n["dossier_images"].format(**champs)
    prefixe = n["prefixe"].format(**champs).strip("-")
    racine = os.path.join(a.travail, "livraison", n["dossier"].format(**champs))
    os.makedirs(os.path.join(racine, dossier_img), exist_ok=True)
    capture_formule = re.compile(re.escape(prefixe) + r"_formule_p\d+_\d+\.png")
    for ancien in os.listdir(os.path.join(racine, dossier_img)):   # relance : captures de formules d'un assemblage précédent
        if capture_formule.fullmatch(ancien):
            os.remove(os.path.join(racine, dossier_img, ancien))
    rapport = {"surlignages_places": 0, "marques_non_recalees": [], "notes_en_callout": 0, "photos_manuscrit": 0,
               "retraits_agent": [], "doutes_lecture": [], "zones_sans_sortie": [],
               "grilles_refusees": [], "grilles_vision": [], "sorties_illisibles": s.get("illisibles", [])}

    # 1. texte final de chaque zone de texte
    textes, roles = {}, {}
    for u in inv["unites"]:
        if u.get("fusionnee_dans"):            # diapositive fusionnée dans la suivante : pas de lecture attendue
            continue
        for z in u["zones"]:
            if z["type"] not in ("titre", "texte"):
                continue
            r = s["agent_texte"].get(z["id"])
            if not r:
                rapport["zones_sans_sortie"].append(z["id"])
                continue
            if r["role"] == "retirer":
                rapport["retraits_agent"].append(z["id"])
                rejets.append({"unite": u["id"], "zone": z["id"], "raison": "retire_par_agent_texte", "texte": z.get("texte_ocr")})
                continue
            brut = r["texte"] if r["source"] == "vision" else texte_natif_md(z, u["taille"][1])
            if r["role"] == "grille":
                # défaut D34 : un tableau du corps reste un tableau. Garde-fou : sur une zone native,
                # les cellules doivent porter exactement les mots du PDF, sinon on retombe sur le texte.
                table = grille_md(r)
                if not table:
                    r = dict(r, role="paragraphe")
                    rapport["grilles_refusees"].append({"zone": z["id"], "raison": "grille sans lignes"})
                elif r["source"] == "natif" and mots_nus(table) != mots_nus(brut):
                    r = dict(r, role="paragraphe")
                    rapport["grilles_refusees"].append({"zone": z["id"], "raison": "mots du tableau differents du texte natif"})
                else:
                    brut = table
                    if r["source"] == "vision":
                        rapport["grilles_vision"].append(z["id"])
            textes[z["id"]] = brut
            roles[z["id"]] = r
            if r.get("doute"):
                rapport["doutes_lecture"].append(z["id"])

    # défaut D6 : niveaux des titres frères alignés (lots différents → niveaux différents)
    hauteur_ligne = {}
    for u in inv["unites"]:
        for z in u["zones"]:
            if roles.get(z["id"], {}).get("role") == "titre":
                lignes = [l for l in (z.get("texte_natif") or textes.get(z["id"]) or "").split("\n") if l.strip()]
                hauteur_ligne[z["id"]] = (z["bbox"][3] - z["bbox"][1]) / max(1, len(lignes))
    corriges = harmoniser_niveaux([(zid, h, textes.get(zid, ""), roles[zid].get("niveau"))
                                   for zid, h in hauteur_ligne.items()])
    for zid, niv in corriges.items():
        roles[zid] = dict(roles[zid], niveau=niv)
    rapport["niveaux_harmonises"] = [{"zone": zid, "niveau": niv} for zid, niv in sorted(corriges.items())]

    # 2. marques manuscrites → surlignages, callouts, photos, points clés
    plages = {zid: [] for zid in textes}
    apres = {}          # zone → blocs à insérer après le paragraphe
    points_cles = {}    # zone → textes de point clé
    unite_de = {z["id"]: u for u in inv["unites"] for z in u["zones"]}
    for m in s["agent_manuscrit"]:
        if m["type"] == "gribouillis" or m["role"] == "sans_objet":
            rejets.append({"zone": m["zone"], "raison": "gribouillis"})
            continue
        cible = m["cible_zone"] if m["cible_zone"] in textes else m["zone"]
        place = False
        if m["type"] == "trait_marge" and cible in textes:   # passage marqué important : PNG du paragraphe avec ses marques
            u = unite_de[cible]
            z = next(z for z in u["zones"] if z["id"] == cible)
            n = len(os.listdir(os.path.join(racine, dossier_img))) + 1
            nom = f"{prefixe}_passage{n:02d}_p{u['page']:02d}.png"
            img = Image.open(os.path.join(a.travail, u["image"]))
            img.crop((0, max(0, z["bbox"][1] - 15), img.width, min(img.height, z["bbox"][3] + 15))).save(os.path.join(racine, dossier_img, nom))
            apres.setdefault(cible, []).append(callout("danger", "Passage marqué", f"![[{nom}]]"))
            rapport.setdefault("passages_marques", 0)
            rapport["passages_marques"] += 1
            continue
        if m["cible_texte"] and m["role"] in ("appui", "doute") and cible in textes:
            pos = trouver(m["cible_texte"], textes[cible])
            if pos is None:   # la marque peut viser la zone voisine
                for zid in textes:
                    if zid.split("-")[0] == cible.split("-")[0] and (pos := trouver(m["cible_texte"], textes[zid])):
                        cible = zid
                        break
            if pos:
                plages[cible].append(pos)
                rapport["surlignages_places"] += 1
                place = True
        note = m["type"] in ("note_marge", "annotation")
        if note and (m["role"] in ("supplementaire", "doute") or not place):
            if cible not in textes:
                cible = next((zid for zid in textes if zid.startswith(m["zone"].split("-")[0])), None)
            if cible is None:
                rapport["marques_non_recalees"].append(m)
                continue
            if m["lisible"] and m["texte"]:
                apres.setdefault(cible, []).append(callout("quote", "Note manuscrite", m["texte"]))
                rapport["notes_en_callout"] += 1
            else:   # illisible → photo de la bande de page qui porte la note
                u = unite_de[cible]
                z = next(z for z in u["zones"] if z["id"] == cible)
                n = len(os.listdir(os.path.join(racine, dossier_img))) + 1
                nom = f"{prefixe}_manuscrit{n:02d}_p{u['page']:02d}.png"
                img = Image.open(os.path.join(a.travail, u["image"]))
                img.crop((0, max(0, z["bbox"][1] - 20), img.width, min(img.height, z["bbox"][3] + 20))).save(os.path.join(racine, dossier_img, nom))
                apres.setdefault(cible, []).append(callout("quote", "Note manuscrite (illisible)", f"![[{nom}]]"))
                rapport["photos_manuscrit"] += 1
        elif not place and m["type"] in ("soulignement", "cercle"):
            rapport["marques_non_recalees"].append({"zone": m["zone"], "cible_texte": m["cible_texte"]})
        if m["important"]:
            points_cles.setdefault(cible, []).append(m["texte"] or m["cible_texte"] or "")

    # 3. écriture dans l'ordre de la carte
    yml = {k: (v.format(cours=a.cours, titre=titre_yaml, date_iso=a.date, semestre=a.semestre, nom_fichier_source=re.sub(r"^[0-9a-f]{8}-", "", inv["source"])) if isinstance(v, str) else v)
           for k, v in charte["yaml"][mode].items()}
    lignes = ["---"] + [f"{k}: {v}" for k, v in yml.items()] + ["---", ""]
    num_fig = 0
    section_points = []
    blocs = []          # blocs Markdown dans l'ordre ; un paragraphe coupé (colonne, page) est recollé
    en_attente = []     # notes de bas de page et callouts manuscrits à placer après le paragraphe complet

    def ajouter(bloc, paragraphe=False, role=None):
        blocs.extend(en_attente)
        en_attente.clear()
        blocs.append({"md": bloc, "paragraphe": paragraphe, "role": role})

    def suite_de_paragraphe(t, role=None):
        """Recolle un paragraphe coupé par une colonne ou une page. Défaut D4 : jamais devant une
        énumération (« 4. », « (b) », « Situation 1 : »), jamais à la frontière d'une citation
        (sauf citation coupée qui reprend en minuscule), et après « ) » ou un chiffre seulement
        si la suite commence en minuscule."""
        if not blocs:
            return False
        liste_avant = blocs[-1].get("role") in ("liste", "plan")
        if not blocs[-1]["paragraphe"] and not liste_avant:
            return False
        fin = blocs[-1]["md"].rstrip().rstrip("=*")
        debut = t.lstrip("=*\"“‘( ")
        if not fin or not debut or fin[-1] in ".!?:;»”\"":
            return False
        if ENUMERATION.match(t.lstrip("=*")):
            return False
        cit_avant, cit_ici = blocs[-1].get("role") == "citation", role == "citation"
        if cit_avant or cit_ici:
            return cit_avant and cit_ici and debut[0].islower()
        if fin[-1] == ")" or fin[-1].isdigit() or liste_avant:   # élément de liste coupé (« … are as » / « follows: »)
            return debut[0].islower()
        # suite en minuscule, ou vraie phrase interrompue (pas une ligne courte : cote, date, nom)
        return debut[0].islower() or len(fin) >= 60

    def fermer_section():
        blocs.extend(en_attente)
        en_attente.clear()
        for p_ in section_points:
            blocs.append({"md": callout("danger", "Point clé", p_), "paragraphe": False})
        section_points.clear()

    debuts_plan = {d["zone_debut"]: " ".join(d["item"].split()) for d in s["agent_plan"] if d["zone_debut"]}
    plan_ouvert = [False]       # après la première partie du plan, les titres du document descendent d'un niveau
    ids_exhibit = {}            # « exhibit 3 » → identifiant de bloc Obsidian ^exhibit-3
    legende_en_cours = None     # légende imprimée en attente de sa figure (même unité)

    ids_utilises = set()
    captures_page = {}          # page → nombre de formules refusées (captures) déjà posées

    def id_bloc(legende):
        m = LEGENDE_N.match(legende or "")
        if not m:
            return None
        cle = f"{m.group(1).lower()}-{m.group(2)}"
        if f"{m.group(1).lower()} {m.group(2)}" in ids_exhibit:     # suite d'un exhibit (« Continued ») : ancre distincte
            n = 2
            while f"{cle}-{n}" in ids_utilises:
                n += 1
            cle = f"{cle}-{n}"
        else:
            ids_exhibit[f"{m.group(1).lower()} {m.group(2)}"] = cle   # les renvois pointent sur la 1re partie
        ids_utilises.add(cle)
        return cle

    def ligne_legende(legende):
        cle = id_bloc(legende)
        return f"**{' '.join(legende.replace('**', '').split())}**" + (f" ^{cle}" if cle else "")

    for u in inv["unites"]:
        if u.get("fusionnee_dans"):
            continue
        img = Image.open(os.path.join(a.travail, u["image"]))
        if u.get("masquee"):
            ajouter("*(Diapositive masquée dans la présentation)*")
        if legende_en_cours:                       # une légende sans figure dans son unité reste du texte
            ajouter(ligne_legende(legende_en_cours))
            legende_en_cours = None
        for z in u["zones"]:
            zid = z["id"]
            phrase = re.search(r"[.!?]\s*$", (textes.get(zid) or "").strip()) and len((textes.get(zid) or "").split()) > 6
            if zid in textes and (roles[zid]["role"] == "legende" or (LEGENDE_N.match(textes[zid]) and not phrase)):
                suivante = next((y for y in u["zones"][u["zones"].index(z) + 1:] if y["type"] != "marge"), None)
                if suivante and suivante["type"] in ("figure", "tableau"):
                    legende_en_cours = textes[zid]          # sera posée avec sa figure, en un seul bloc
                else:
                    fermer_section()
                    ajouter(ligne_legende(textes[zid]))     # exhibit textuel (ex. Exhibit 4)
                continue
            if zid in textes:
                r = roles[zid]
                t = appliquer_surlignages(textes[zid], plages[zid])
                if r["role"] == "titre":
                    if zid in debuts_plan:                      # une partie du plan commence ici
                        fermer_section()
                        ajouter("# " + debuts_plan[zid])
                        plan_ouvert[0] = True
                    niveau = (r.get("niveau") or 1) + (1 if plan_ouvert[0] else 0)
                    diese = "#" * min(6, niveau) + " "
                    reste = None
                    if z.get("lignes_logiques") and "\n" in t.strip():   # titre PPTX sur plusieurs paragraphes
                        t, reste = t.strip().split("\n", 1)
                    sous_titre = None
                    l1, _, l2 = t.strip().partition("\n")
                    if l2.strip() and not z.get("lignes_logiques") and l1.replace("*", "").strip().isupper() and not l2.strip().isupper():
                        t, sous_titre = l1, l2.strip()      # « RESULTS » / « What types of systems… » : section + sous-titre (défaut D6)
                    propre = " ".join(t.replace("**", "").split())
                    if blocs and blocs[-1].get("titre_unite") == (u["id"], diese) and not en_attente \
                            and not profondeur_numero(propre):   # D33 : « Chapter 1 … », « 3.1 … » ouvre un nouveau titre
                        blocs[-1]["md"] += " " + propre                 # titre coupé sur plusieurs lignes
                    else:
                        fermer_section()
                        ajouter(diese + propre)
                        blocs[-1]["titre_unite"] = (u["id"], diese)
                    if sous_titre:
                        ajouter("#" * min(6, niveau + 1) + " " + " ".join(sous_titre.replace("**", "").split()))
                    if reste:
                        ajouter(reste.strip(), paragraphe=True)
                elif r["role"] == "grille":
                    fermer_section()
                    ajouter(t, role="grille")
                elif r["role"] == "note_bas_de_page":
                    en_attente.append({"md": f"<small>{t}</small>", "paragraphe": False})
                elif r["role"] in ("liste", "plan"):
                    def puce(l):        # garde la numérotation du document (« 1. », « 2) ») et les puces déjà posées
                        retrait = l[:len(l) - len(l.lstrip())]
                        l = l.strip()
                        if l.startswith("- "):
                            return retrait + l
                        l = l.lstrip("•–·- ").strip()
                        return retrait + (l if re.match(r"^((\d+|[a-zA-Z])[.)]|\(\w{1,3}\))\s", l) else "- " + l)
                    base = "  " * ((r.get("niveau") or 1) - 1)
                    brut = (z.get("texte_natif") or t).lstrip()
                    fin_prec = blocs[-1]["md"].rstrip().rstrip("*=") if blocs else ""
                    if (blocs and blocs[-1].get("role") in ("liste", "plan") and not z.get("lignes_logiques")
                            and not ENUMERATION.match(brut) and not re.match(r"^[•▪◦●○■□·–\-\uf0b7\uf0a7]", brut)
                            and fin_prec and fin_prec[-1] not in ".!?;:" and not en_attente):
                        # défaut D15 : suite d'un item (retrait suspendu, 2e ligne isolée par le PDF) → même item
                        blocs[-1]["md"] = blocs[-1]["md"].rstrip() + " " + " ".join(t.split())
                    else:
                        ajouter("\n".join(base + puce(l) for l in t.split("\n") if l.strip()), role=r["role"])
                elif r.get("callout"):
                    c = r["callout"]
                    typ = {"concept": "info", "formule": "success", "point_cle": "danger"}[c["type"]]
                    titre_c = c["titre"]
                    if t.replace("**", "").strip().lower().startswith((titre_c or "").replace("**", "").strip().lower()):
                        titre_c = {"concept": "Concept", "formule": "Formule", "point_cle": "Point clé"}[c["type"]]
                    f = s["agent_formules"].get(zid) if c["type"] == "formule" else None
                    if f is None:
                        ajouter(callout(typ, titre_c, t))
                    else:                       # texte de la zone sans surlignage : le LaTeX le remplace, il est comparé à lui
                        origine = textes[zid]
                        nom_f = nom_verifie(f.get("nom"), origine, titre_c)
                        # surlignage manuscrit sur la zone : le LaTeX le ferait disparaître → refus, la capture le garde
                        surligne = bool(plages[zid])
                        if surligne:
                            bloc, raison = None, "surlignage manuscrit sur la formule"
                        else:
                            bloc, raison = encadre_formule(nom_f, f, origine)
                        capture = None
                        if bloc is None:        # refusée : capture de la zone (marge 8), créée seulement dans ce cas
                            captures_page[u["page"]] = captures_page.get(u["page"], 0) + 1
                            capture = f"{prefixe}_formule_p{u['page']}_{captures_page[u['page']]}.png"
                            x0, y0, x1, y1 = z["bbox"]
                            img.crop((max(0, x0 - 8), max(0, y0 - 8), min(img.width, x1 + 8), min(img.height, y1 + 8))) \
                                .save(os.path.join(racine, dossier_img, capture))
                            if surligne:        # f = None : encadré de capture, la raison reste celle du surlignage
                                bloc = encadre_formule(nom_f, None, origine, capture)[0]
                            else:
                                bloc, raison = encadre_formule(nom_f, f, origine, capture)
                        ajouter(bloc)
                        rapport.setdefault("formules", []).append({"zone": zid, "page": u["page"], "accepte": capture is None,
                                                                   "a_verifier": raison, "nom": nom_f,
                                                                   "texte_origine": origine, "capture": capture})
                elif not z.get("lignes_logiques") and suite_de_paragraphe(t, r["role"]):
                    blocs[-1]["md"] = blocs[-1]["md"].rstrip() + " " + t.lstrip()
                else:
                    ajouter(t, paragraphe=True, role=r["role"])
                en_attente.extend({"md": c_, "paragraphe": False} for c_ in apres.get(zid, []))
                section_points.extend(points_cles.get(zid, []))
            elif z["type"] == "notes_orateur":
                en_attente.append({"md": callout("note", "Notes de l'orateur", z["texte_natif"]).replace("> [!note]", "> [!note]-", 1),
                                   "paragraphe": False})
            elif z["type"] in ("figure", "tableau"):
                r = s["agent_images"].get(zid)
                if not r and z.get("source_pptx") in ("tableau", "graphique", "smartart"):
                    r = {"classe": "informative", "legende": z.get("titre_natif") or
                         {"tableau": "Tableau", "graphique": "Graphique", "smartart": "Schéma"}[z["source_pptx"]],
                         "tableau_md": z.get("tableau_md_natif"), "texte_figure": z.get("texte_figure_natif"),
                         "natif": True}
                if not r:
                    rapport["zones_sans_sortie"].append(zid)
                    continue
                if r["classe"] == "decorative":
                    rejets.append({"zone": zid, "raison": "image_decorative"})
                    continue
                num_fig += 1
                nom = charte["nommage"]["image"].format(prefixe=prefixe, num=num_fig, page=u["page"])
                img.crop(z["bbox"]).save(os.path.join(racine, dossier_img, nom))
                rapport.setdefault("figures", []).append({"zone": zid, "fichier": nom, "natif": bool(r.get("natif"))})
                # un seul bloc : légende imprimée + image + transcription repliée (+ notes, ajoutées juste après)
                imprimee = legende_en_cours or (r.get("titre_document") or (r["legende"] if LEGENDE_N.match(r["legende"] or "") else None))
                legende_en_cours = None
                bloc = (ligne_legende(imprimee) + "\n\n" if imprimee else "") + f"![[{nom}]]"
                if not imprimee and not (r.get("natif") and not z.get("titre_natif")):
                    bloc += f"\n*Figure {num_fig} — {r['legende']}*"
                for champ, titre_c in (("tableau_md", "Transcription du tableau"), ("texte_figure", "Texte de la figure"),
                                       ("transcription", "Texte de l'image")):
                    if r.get("natif"):
                        titre_c = {"tableau_md": "Données du " + ("graphique" if z.get("source_pptx") == "graphique" else "tableau"),
                                   "texte_figure": "Texte du schéma"}.get(champ, titre_c) + " (lues dans le PowerPoint)"
                    meme_que_legende = champ == "transcription" and imprimee and \
                        " ".join(re.sub(r"[^\w]", " ", r.get(champ) or "").lower().split()) == \
                        " ".join(re.sub(r"[^\w]", " ", imprimee).lower().split())
                    if meme_que_legende:
                        continue                 # défaut D5 (2026-10-19) : bandeau de titre déjà posé en légende, pas répété
                    if r.get(champ):
                        bloc += "\n\n" + callout("abstract", titre_c, r[champ]).replace("> [!abstract]", "> [!abstract]-", 1)
                fermer_section()
                ajouter(bloc)
            elif z["type"] == "marge":
                rejets.append({"zone": zid, "raison": "fragment_ocr_marge", "texte": z.get("texte_ocr")})
    fermer_section()
    if legende_en_cours:
        ajouter(ligne_legende(legende_en_cours))

    def lier(m):
        cle = ids_exhibit.get(f"{m.group(1).lower()} {m.group(2)}")
        return f"[[#^{cle}|{m.group(0)}]]" if cle else m.group(0)
    for b_ in blocs:
        if b_["paragraphe"]:
            b_["md"] = REF_N.sub(lier, b_["md"])
    # pas de plan dans le document → plan généré à partir des titres, signalé comme tel, placé en tête
    if not debuts_plan:
        entrees = []
        for b_ in blocs:
            ex = re.match(r"^\*\*(.+?)\*\* \^([\w-]+)", b_["md"])
            if ex:                                   # exhibits / figures légendées : lien vers leur bloc
                entrees.append(f"  - [[#^{ex.group(2)}|{ex.group(1)}]]")
                continue
            m = re.match(r"^(#{1,3}) (.+)$", b_["md"])
            if m:
                titre_h = m.group(2).strip()
                cible = re.sub(r"[#|\[\]^]", "", titre_h)
                entrees.append("  " * (len(m.group(1)) - 1) + f"- [[#{cible}|{titre_h}]]")
        retrait = min((len(e) - len(e.lstrip(" ")) for e in entrees), default=0)
        entrees = [e[retrait:] for e in entrees]
        if len(entrees) >= 2:
            plan_md = callout("abstract", "Plan (généré : absent du document)", "\n".join(entrees))
            blocs.insert(0, {"md": plan_md, "paragraphe": False})
            rapport["plan_genere"] = len(entrees)
    lignes += [b_["md"] + "\n" for b_ in blocs]
    md = "\n".join(lignes).rstrip() + "\n"
    md = re.sub(r"\n{3,}", "\n\n", md)
    with open(os.path.join(racine, nom_note), "w", encoding="utf-8") as f:
        f.write(md)

    # 4. ZIP (zipfile, noms UTF-8) et rapport
    chemin_zip = os.path.join(a.travail, "livraison", os.path.splitext(nom_note)[0] + ".zip")
    with zipfile.ZipFile(chemin_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, _, fichiers in os.walk(racine):
            for fi in fichiers:
                p = os.path.join(base, fi)
                zf.write(p, os.path.relpath(p, racine))   # note et dossier d'images à la racine du ZIP
    with open(os.path.join(a.travail, "livraison", "rejets_final.json"), "w", encoding="utf-8") as f:   # lu en UTF-8 par controle.py
        json.dump(rejets, f, ensure_ascii=False, indent=1)
    rapport["note"], rapport["dossier"], rapport["dossier_images"] = nom_note, os.path.basename(racine), dossier_img
    rapport["plan_document"] = [d["item"] for d in s["agent_plan"]]
    json.dump(rapport, open(os.path.join(a.travail, "livraison", "rapport.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"note": nom_note, "figures": num_fig, "zip": os.path.basename(chemin_zip),
                      **{k: (v if isinstance(v, int) else len(v)) for k, v in rapport.items() if not isinstance(v, str)}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
