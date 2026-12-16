"""generer.py — fabrique les icônes de SmartExplorerMoodle (logo « arbre rond qui pousse d'un livre »).

    python generer.py          → <palette>-<forme>-<taille>.png pour chaque palette et forme, et icone<taille>.png (défaut)

Formes : d3 (carré, livre aux pages relevées), d8 (rond, livre ouvert). En 16 px, le livre ne se lit plus : l'arbre rond seul.
Palettes (même définition que tabula/plugin/src/core/logo.ts, côté Moodle) : obsidian (défaut), obsidian-nuit, papier-nuit.
Demande : pip install cairosvg
"""
import os
import cairosvg

ICI = os.path.dirname(os.path.abspath(__file__))
TAILLES = (16, 32, 48, 128)
# palette → (fond, dessin, bord éventuel) pour SmartExplorerMoodle
PALETTES = {
    "obsidian": ("#7F6DF2", "#FFFFFF", None),
    "obsidian-nuit": ("#1E1E1E", "#A88BFA", None),
    "papier-nuit": ("#F8F5F1", "#593E22", "#E4D7C3"),     # papier pour Moodle ; la nuit va à SmartExplorerOBS
}
FORMES = ("d3", "d8")
DEFAUT = ("obsidian", "d3")


def svg(palette, forme, taille):
    fond, dessin, bord = PALETTES[palette]
    rayon = 32 if forme == "d8" else 14
    cadre = f'<rect x="1" y="1" width="62" height="62" rx="{rayon - 1}" fill="{fond}"' + (f' stroke="{bord}" stroke-width="2"' if bord else "") + "/>"
    if taille <= 16:                                   # arbre rond seul, plus gros
        motif = f'<circle cx="32" cy="25" r="17" fill="{dessin}"/><rect x="28" y="36" width="8" height="20" rx="3" fill="{dessin}"/>'
    elif forme == "d3":
        motif = (f'<circle cx="32" cy="22" r="11" fill="{dessin}"/><rect x="30.5" y="29" width="3" height="13" fill="{dessin}"/>'
                 f'<path d="M32 43 Q24 36 14 39 V51 Q24 48 32 54 Z" fill="{dessin}"/>'
                 f'<path d="M32 43 Q40 36 50 39 V51 Q40 48 32 54 Z" fill="{dessin}" opacity="0.7"/>')
    else:
        motif = (f'<circle cx="32" cy="24" r="11" fill="{dessin}"/><rect x="30.5" y="31" width="3" height="10" fill="{dessin}"/>'
                 f'<path d="M17 45 Q24.5 40 32 45 Q39.5 40 47 45 V49 Q39.5 44 32 49 Q24.5 44 17 49 Z" fill="{dessin}"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{taille}" height="{taille}">{cadre}{motif}</svg>'


def main():
    for p in PALETTES:
        for f in FORMES:
            for t in TAILLES:
                cairosvg.svg2png(bytestring=svg(p, f, t).encode(), write_to=os.path.join(ICI, f"{p}-{f}-{t}.png"), output_width=t, output_height=t)
    for t in TAILLES:
        cairosvg.svg2png(bytestring=svg(*DEFAUT, t).encode(), write_to=os.path.join(ICI, f"icone{t}.png"), output_width=t, output_height=t)
    print(f"{len(PALETTES) * len(FORMES) * len(TAILLES) + len(TAILLES)} icônes écrites dans {ICI}")


if __name__ == "__main__":
    main()
