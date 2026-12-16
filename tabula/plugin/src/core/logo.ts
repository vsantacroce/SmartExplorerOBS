// ─ Module : core/logo
// Rôle : logo de SmartExplorerOBS (arbre rond qui pousse d'un livre), en SVG pour addIcon d'Obsidian (viewBox 0 0 100 100).
//        Mêmes palettes et formes que l'extension (extension/logo.js, extension/icones/generer.py), côté Obsidian.
// Entrées : palette, forme. · Sorties : contenu SVG (sans balise <svg>), identifiant d'icône.
// Invariants : une valeur inconnue retombe sur le défaut (obsidian, d3) ; pur, sans Obsidian.

export const ID_LOGO = 'smartexplorer-logo';
export const PALETTES_LOGO: Record<string, string> = { 'obsidian': 'Obsidian', 'obsidian-nuit': 'Obsidian nuit', 'papier-nuit': 'Papier + nuit' };
export const FORMES_LOGO: Record<string, string> = { d3: 'Carré, livre ouvert', d8: 'Rond' };
export const LOGO_DEFAUT = { palette: 'obsidian', forme: 'd3' };

/** Couleurs côté SmartExplorerOBS : fond, dessin. « Papier + nuit » : le papier va à Moodle, la nuit à Obsidian. */
const COULEURS: Record<string, [string, string]> = {
  'obsidian': ['#7F6DF2', '#FFFFFF'],
  'obsidian-nuit': ['#1E1E1E', '#A88BFA'],
  'papier-nuit': ['#2E261F', '#D7C0A3'],
};

/** Contenu SVG du logo, dessiné en 64 et agrandi à 100 (repère d'addIcon). */
export function svgLogo(palette?: string, forme?: string): string {
  const p = palette && COULEURS[palette] ? palette : LOGO_DEFAUT.palette;
  const f = forme && FORMES_LOGO[forme] ? forme : LOGO_DEFAUT.forme;
  const [fond, dessin] = COULEURS[p];
  const cadre = `<rect x="1" y="1" width="62" height="62" rx="${f === 'd8' ? 31 : 13}" fill="${fond}"/>`;
  const motif = f === 'd3'
    ? `<circle cx="32" cy="22" r="11" fill="${dessin}"/><rect x="30.5" y="29" width="3" height="13" fill="${dessin}"/>`
      + `<path d="M32 43 Q24 36 14 39 V51 Q24 48 32 54 Z" fill="${dessin}"/><path d="M32 43 Q40 36 50 39 V51 Q40 48 32 54 Z" fill="${dessin}" opacity="0.7"/>`
    : `<circle cx="32" cy="24" r="11" fill="${dessin}"/><rect x="30.5" y="31" width="3" height="10" fill="${dessin}"/>`
      + `<path d="M17 45 Q24.5 40 32 45 Q39.5 40 47 45 V49 Q39.5 44 32 49 Q24.5 44 17 49 Z" fill="${dessin}"/>`;
  return `<g transform="scale(1.5625)">${cadre}${motif}</g>`;
}
