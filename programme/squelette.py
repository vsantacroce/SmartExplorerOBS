"""squelette.py — note rapide « titres seulement », et fusion de vos notes dans la note complète. Aucune IA.

1. creer()   : dès la réception d'un PDF, une note avec un titre par diapositive (ou par page),
               prête en quelques secondes pour prendre des notes pendant le cours.
2. extraire_notes() : relit le squelette, tel que vous l'avez rempli dans Obsidian, et récupère
               ce que vous avez écrit sous chaque diapositive.
3. fusionner() : insère ces notes dans la note complète, sous la bonne diapositive, dans un encadré
               « ✍️ Mes notes », recopiées telles quelles. Rien n'est perdu : une note dont la
               diapositive n'existe pas dans la note complète va dans « Notes non rattachées ».
4. verifier() : contrôle que chaque ligne écrite par vous figure dans la note complète.
"""
import re

TETE = re.compile(r"^(#{1,6})\s+(Diapo|Page)\s+(\d+)\b", re.IGNORECASE)          # ancien titre : « ## Diapo 3 — Titre »
TETE_FIN = re.compile(r"^(#{1,6})\s+.*\((Slide|Page)\s+(\d+)\)\s*$", re.IGNORECASE)  # titre actuel : « ## Titre (Slide 3) »


def tete(ligne):
    """(niveau, numéro) si la ligne est le titre d'une diapositive ou d'une page (les deux écritures), sinon None."""
    m = TETE_FIN.match(ligne) or TETE.match(ligne)
    return (len(m.group(1)), int(m.group(3))) if m else None


def titre_tete(niveau, libelle, numero, titre):
    """Ligne de titre d'une diapositive : le titre d'abord, « (Slide N) » ou « (Page N) » à la fin."""
    mot = "Slide" if libelle.lower() == "diapo" else libelle
    return f"{'#' * niveau} {titre or '(sans titre)'} ({mot} {numero})"
TITRE_NOTE = re.compile(r"^#{1,6}\s")
CALLOUT_AIDE = "> [!info] Squelette"
CALLOUT_MES_NOTES = "> [!mes-notes]"          # contrat contrats/note.json : encadre_mes_notes
TITRE_MES_NOTES = "✍️ Mes notes"


def _titre_page(page):
    """Texte de plus grande taille dans le tiers haut de la page (même règle que la charte pour les slides)."""
    try:
        d = page.get_text("dict")
    except Exception:
        return ""
    h = page.rect.height or 1
    spans = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                t = s.get("text", "").strip()
                if t and s["bbox"][1] < h * 0.33:
                    spans.append((round(s["size"], 1), s["bbox"][1], s["bbox"][0], t))
    if not spans:
        return ""
    grande = max(s[0] for s in spans)
    morceaux = sorted((s for s in spans if s[0] >= grande - 0.5), key=lambda s: (round(s[1]), s[2]))
    titre = " ".join(m[3] for m in morceaux)
    return re.sub(r"\s+", " ", titre).strip()[:160]


def creer(chemin_pdf, ident, nom, url=None):
    """Retourne (texte_markdown, nombre_de_pages, libelle) — libelle = « Diapo » ou « Page »."""
    import fitz
    with fitz.open(chemin_pdf) as doc:
        paysage = sum(1 for p in doc if p.rect.width > p.rect.height * 1.2)
        libelle = "Diapo" if paysage >= max(1, doc.page_count / 2) else "Page"
        titres = [_titre_page(p) for p in doc]
        n = doc.page_count
    lignes = ["---", "type: squelette", f'titre: "{nom}"', 'status: "notes en cours"', 'nature: "squelette"', f'conversion: "{ident}"', "squelette: true"]
    if url:
        lignes.append(f'source: "{url}"')
    lignes += ["---", "", f"# {nom}", "",
               f"{CALLOUT_AIDE} — écrivez vos notes dans le bloc « {TITRE_MES_NOTES} » de chaque {libelle.lower()}. Quand la note complète sera prête, "
               "elle reprendra vos notes et ce squelette sera rangé dans SmartExplorer/Archiver.", ""]
    for i, t in enumerate(titres, 1):
        lignes += [titre_tete(2, libelle, i, t), "", f"{CALLOUT_MES_NOTES} {TITRE_MES_NOTES}", ">", ""]
    return "\n".join(lignes), n, libelle


def _corps(texte):
    if texte.startswith("---"):
        fin = texte.find("\n---", 3)
        if fin != -1:
            return texte[fin + 4:]
    return texte


def _nettoyer(lignes):
    while lignes and not lignes[0].strip():
        lignes.pop(0)
    while lignes and not lignes[-1].strip():
        lignes.pop()
    return lignes


def _deballer(lignes):
    """Retire l'encadré « Mes notes » autour des lignes écrites dedans : la ligne de titre du bloc disparaît,
    chaque ligne du bloc perd un niveau de « > ». Le texte écrit hors du bloc est gardé tel quel."""
    sortie, dans = [], False
    for l in lignes:
        if l.startswith(CALLOUT_MES_NOTES):
            dans = True
            continue
        if dans and l.startswith(">"):
            sortie.append(l[2:] if l.startswith("> ") else l[1:])
            continue
        dans = False
        sortie.append(l)
    return sortie


def extraire_notes(texte_squelette):
    """{numéro: [lignes]} et la liste des notes générales (avant la première diapositive)."""
    notes, generales, courant = {}, [], None
    for ligne in _corps(texte_squelette).split("\n"):
        m = tete(ligne)
        if m:
            courant = m[1]
            notes.setdefault(courant, [])
            continue
        if courant is None:
            if ligne.startswith(CALLOUT_AIDE) or (TITRE_NOTE.match(ligne) and ligne.startswith("# ")):
                continue
            generales.append(ligne)
        else:
            notes[courant].append(ligne)
    notes = {k: _nettoyer(_deballer(v)) for k, v in notes.items()}
    return {k: v for k, v in notes.items() if v}, _nettoyer(_deballer(generales))


def _encadre(lignes, titre=TITRE_MES_NOTES):
    return [f"{CALLOUT_MES_NOTES} {titre}"] + [("> " + l) if l.strip() else ">" for l in lignes]


def fusionner(texte_final, notes, generales):
    """Insère les notes dans la note complète. Retourne (texte, nombre_de_slides_annotees, non_rattachees)."""
    lignes = texte_final.split("\n")
    # repérer les blocs « Diapo N » / « Page N » de la note complète
    tetes = [(i, m[1], m[0]) for i, l in enumerate(lignes) for m in [tete(l)] if m]
    fins = {}
    for k, (i, num, niv) in enumerate(tetes):
        fin = len(lignes)
        for j in range(i + 1, len(lignes)):
            m = re.match(r"^(#{1,6})\s", lignes[j])
            if m and len(m.group(1)) <= niv:
                fin = j
                break
        fins.setdefault(num, (i, fin))
    insertions = {}
    non_rattachees = {}
    for num, contenu in notes.items():
        if num in fins:
            fin = fins[num][1]
            while fin > fins[num][0] + 1 and not lignes[fin - 1].strip():
                fin -= 1
            insertions.setdefault(fin, []).append(num)
        else:
            non_rattachees[num] = contenu
    sortie = []
    for i, l in enumerate(lignes + [""]):
        for num in insertions.get(i, []):
            sortie += [""] + _encadre(notes[num]) + [""]
        if i < len(lignes):
            sortie.append(l)
    texte = "\n".join(sortie).rstrip("\n") + "\n"

    if generales:                                   # après le premier titre de niveau 1, sinon en tête du corps
        ls = texte.split("\n")
        debut = 0
        if ls and ls[0] == "---":
            debut = next((k for k in range(1, len(ls)) if ls[k] == "---"), 0) + 1
        h1 = next((k for k in range(debut, len(ls)) if ls[k].startswith("# ")), None)
        pos = (h1 + 1) if h1 is not None else debut
        ls[pos:pos] = [""] + _encadre(generales, "✍️ Mes notes générales") + [""]
        texte = "\n".join(ls)
    if non_rattachees:
        texte = texte.rstrip("\n") + "\n\n## ✍️ Notes non rattachées\n\n"
        for num, contenu in sorted(non_rattachees.items()):
            texte += "\n".join(_encadre(contenu, f"Notes de la diapositive / page {num}")) + "\n\n"
    return texte, len(notes) - len(non_rattachees), sorted(non_rattachees)


def verifier(texte_final, notes, generales):
    """Lignes écrites par l'utilisateur absentes de la note complète (doit être vide)."""
    present = {l.strip().lstrip(">").strip() for l in texte_final.split("\n")}
    manquantes = []
    for l in [x for v in notes.values() for x in v] + generales:
        if l.strip() and l.strip() not in present:
            manquantes.append(l.strip())
    return manquantes
