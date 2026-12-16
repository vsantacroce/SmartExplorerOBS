"""migrer_notes.py — met les notes déjà dans le vault au format du contrat « note » (version 2).

    python migrer_notes.py <vault>                                   à blanc : liste ce qui changerait
    python migrer_notes.py <vault> --appliquer --sauvegarde <dossier hors du vault>

Ne touche qu'aux notes écrites par SmartExplorer (en-tête avec type: seance, document ou squelette) :
  - dans l'en-tête, la propriété « statut » devient « status » ;
  - dans le corps, les encadrés « > [!note] ✍️ Mes notes… » et « > [!note] Notes de la diapositive / page N »
    deviennent « > [!mes-notes] … » ;
  - les titres « ## Diapo 3 — Titre » deviennent « ## Titre (Slide 3) » (et « Page 3 — Titre » → « Titre (Page 3) »),
    hors blocs de code ; les titres déjà rattachés au plan (<small>diapo N</small>) ne sont pas touchés.
Rien d'autre n'est modifié. Avant d'écrire, l'original de chaque note est copié dans le dossier de sauvegarde.
"""
import os
import re
import shutil
import sys

TYPES = {"seance", "document", "squelette"}
_ENTETE = re.compile(r"\A---\r?\n(.*?\r?\n)---(?=\r?\n|\Z)", re.S)
_TYPE = re.compile(r"^type:[ \t]*[\"']?([A-Za-zéè_-]+)[\"']?[ \t]*\r?$", re.M)
_STATUT = re.compile(r"^statut:", re.M)
_ENCADRE = re.compile(r"^> \[!note\](?= (?:✍️ Mes notes(?: générales)?|Notes de la diapositive / page \d+)[ \t]*\r?$)", re.M)


_TITRE_DIAPO = re.compile(r"^(#{1,6})[ \t]+(Diapo|Page)[ \t]+(\d+)(?:[ \t]*[—–-][ \t]*(.*?))?[ \t]*(\r?)$", re.I)


def titres_a_la_fin(corps):
    """(corps, nombre) : « ## Diapo 3 — Titre » → « ## Titre (Slide 3) », hors blocs de code."""
    sortie, n, code = [], 0, False
    for ligne in corps.split("\n"):
        if re.match(r"^\s*(```|~~~)", ligne):
            code = not code
        m = None if code else _TITRE_DIAPO.match(ligne)
        if m:
            mot = "Slide" if m.group(2).lower() == "diapo" else "Page"
            ligne = f"{m.group(1)} {(m.group(4) or '').strip() or '(sans titre)'} ({mot} {m.group(3)}){m.group(5)}"
            n += 1
        sortie.append(ligne)
    return "\n".join(sortie), n


def migrer_texte(texte):
    """(texte migré, nombre de changements). Texte rendu tel quel si la note n'est pas de SmartExplorer."""
    m = _ENTETE.match(texte)
    if not m:
        return texte, 0
    t = _TYPE.search(m.group(1))
    if not t or t.group(1) not in TYPES:
        return texte, 0
    entete, n1 = _STATUT.subn("status:", m.group(1))
    if re.search(r"^status:", m.group(1), re.M):          # déjà une propriété status : on ne crée pas de doublon
        entete, n1 = m.group(1), 0
    corps, n2 = _ENCADRE.subn("> [!mes-notes]", texte[m.end(1):])
    corps, n3 = titres_a_la_fin(corps)
    return texte[:m.start(1)] + entete + corps, n1 + n2 + n3


def _notes(vault):
    for racine, dossiers, fichiers in os.walk(vault):
        dossiers[:] = sorted(d for d in dossiers if not d.startswith("."))
        for f in sorted(fichiers):
            if f.lower().endswith(".md"):
                yield os.path.join(racine, f)


def _dans(chemin, dossier):
    a, b = os.path.normcase(os.path.realpath(chemin)), os.path.normcase(os.path.realpath(dossier))
    return a == b or a.startswith(b + os.sep)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    appliquer = "--appliquer" in argv
    sauvegarde = None
    if "--sauvegarde" in argv:
        i = argv.index("--sauvegarde")
        sauvegarde = argv[i + 1] if i + 1 < len(argv) else None
        args = [a for a in args if a != sauvegarde]
    if len(args) != 1 or not os.path.isdir(args[0]):
        print(__doc__)
        return 1
    vault = args[0]
    if appliquer and (not sauvegarde or _dans(sauvegarde, vault)):
        print("Refus : --appliquer demande --sauvegarde <dossier hors du vault>.")
        return 1
    total = 0
    for chemin in _notes(vault):
        with open(chemin, encoding="utf-8", newline="") as f:
            texte = f.read()
        nouveau, n = migrer_texte(texte)
        if not n:
            continue
        total += 1
        rel = os.path.relpath(chemin, vault)
        print(f"{n:3d} changement(s)  {rel}")
        if appliquer:
            copie = os.path.join(sauvegarde, rel)
            os.makedirs(os.path.dirname(copie), exist_ok=True)
            if not os.path.exists(copie):
                shutil.copy2(chemin, copie)
            with open(chemin, "w", encoding="utf-8", newline="") as f:
                f.write(nouveau)
    print(f"\n{total} note(s) " + ("migrée(s), originaux dans " + sauvegarde if appliquer else "à migrer (à blanc : rien n'a été modifié)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
