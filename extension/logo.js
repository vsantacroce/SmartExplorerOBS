// logo.js — palettes et formes du logo de SmartExplorerMoodle (icônes fabriquées par icones/generer.py).
// Partagé par fond.js (pose l'icône) et options.js (choix de l'utilisateur, gardé dans chrome.storage.local, clé « logo »).
const LOGO_PALETTES = { "obsidian": "Obsidian", "obsidian-nuit": "Obsidian nuit", "papier-nuit": "Papier + nuit" };
const LOGO_FORMES = { "d3": "Carré, livre ouvert", "d8": "Rond" };
const LOGO_DEFAUT = { palette: "obsidian", forme: "d3" };

/** Chemins des icônes pour chrome.action.setIcon ; un choix inconnu retombe sur le défaut. */
function cheminsLogo(choix) {
  const p = choix && LOGO_PALETTES[choix.palette] ? choix.palette : LOGO_DEFAUT.palette;
  const f = choix && LOGO_FORMES[choix.forme] ? choix.forme : LOGO_DEFAUT.forme;
  const chemins = {};
  for (const t of [16, 32, 48, 128]) chemins[t] = `icones/${p}-${f}-${t}.png`;
  return chemins;
}
