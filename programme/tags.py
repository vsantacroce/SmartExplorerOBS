"""tags.py — le tag d'une note (propriété « nature » de son en-tête) : cours, exercice, syllabus, annexe, quiz, squelette.

La note du vault est la seule source : le menu lit le tag dans l'en-tête de la note (lire) et l'y écrit (changer).
Changer le tag dans Obsidian ou dans le menu revient donc au même, sans copie à tenir à jour.
Les huit natures données par le résumé (cours, syllabus, lecture, cas, exercice, corrige, article, autre) sont
ramenées à ces tags par tag(), sans toucher à la consigne du résumé.
"""
import os
import re

TAGS = ("cours", "exercice", "syllabus", "annexe", "quiz", "squelette")
_ANCIENS = {"corrige": "exercice", "corrigé": "exercice", "solution": "exercice", "cas": "exercice",
            "lecture": "annexe", "article": "annexe", "autre": "annexe", "annexes": "annexe",
            "exercices": "exercice"}
_ENTETE = re.compile(r"\A---(\r?\n)(.*?)\r?\n---(?=\r?\n|\Z)", re.S)
_LIGNE = re.compile(r"^nature[ \t]*:[^\r\n]*", re.M)


def tag(valeur):
    """Tag canonique d'une valeur (tag, ancienne nature, casse libre), sinon None."""
    v = str(valeur or "").strip().strip("\"'").casefold()
    v = _ANCIENS.get(v, v)
    return v if v in TAGS else None


def _chemin(cfg, rel):
    """Chemin complet d'une note du vault, ou None si `rel` sort du vault ou n'est pas un .md existant."""
    if not isinstance(rel, str) or not rel.lower().endswith(".md"):
        return None
    vault = os.path.realpath(cfg["vault"])
    complet = os.path.realpath(os.path.join(vault, rel.replace("\\", os.sep).replace("/", os.sep)))
    try:
        if os.path.commonpath([complet, vault]) != vault:
            return None
    except ValueError:
        return None
    if any(p.startswith(".") for p in os.path.relpath(complet, vault).split(os.sep)):
        return None
    return complet if os.path.isfile(complet) else None


def lire(cfg, rel):
    """Tag écrit dans l'en-tête de la note (None : note introuvable, sans en-tête, sans nature ou valeur inconnue)."""
    complet = _chemin(cfg, rel)
    if not complet:
        return None
    try:
        with open(complet, "rb") as f:
            texte = f.read(8192).decode("utf-8", errors="replace")
    except OSError:
        return None
    m = _ENTETE.match(texte)
    l = _LIGNE.search(m.group(2)) if m else None
    return tag(l.group(0).split(":", 1)[1]) if l else None


def changer_texte(texte, nature):
    """Texte de la note avec `nature: "<tag>"` dans l'en-tête (ligne remplacée, sinon ajoutée à la fin de l'en-tête).
    Le reste est rendu à l'identique. None si la note n'a pas d'en-tête."""
    m = _ENTETE.match(texte)
    if not m:
        return None
    ligne = f'nature: "{nature}"'
    entete = m.group(2)
    if _LIGNE.search(entete):
        entete = _LIGNE.sub(ligne, entete, count=1)
    else:
        entete = entete + m.group(1) + ligne
    return texte[:m.start(2)] + entete + texte[m.end(2):]


def changer(cfg, rel, nature):
    """Écrit le tag dans la note. Retourne (tag, None) ou (None, raison du refus)."""
    t = tag(nature)
    if not t:
        return None, "tag inconnu : " + str(nature)
    complet = _chemin(cfg, rel)
    if not complet:
        return None, "note introuvable dans le vault"
    try:
        with open(complet, encoding="utf-8", newline="") as f:
            texte = f.read()
    except (OSError, UnicodeDecodeError):
        return None, "note illisible"
    nouveau = changer_texte(texte, t)
    if nouveau is None:
        return None, "la note n'a pas d'en-tête de propriétés"
    if nouveau != texte:
        with open(complet, "w", encoding="utf-8", newline="") as f:
            f.write(nouveau)
    return t, None


def action_changer(cfg, msg):
    """Action « changer_nature » du relais : {"chemin": <note relative au vault>, "nature": <tag>}."""
    t, refus = changer(cfg, msg.get("chemin"), msg.get("nature"))
    return {"ok": True, "nature": t} if t else {"ok": False, "refus": refus}
