// ─ Module : core/recherche
// Rôle : recherche plein texte pour le panneau Discussion — normalisation (accents, casse, espaces)
//        et extraits autour des occurrences. Pur, sans Obsidian, sans IA.
// Entrées : contenus de notes + texte cherché. · Sorties : positions normalisées, extraits lisibles.
// Invariants : la recherche ignore accents et casse ; un extrait vient toujours du texte d'origine, jamais réécrit.

/** Normalisation de recherche : minuscules, accents retirés, espaces tassés. */
export function normaliserRecherche(t: string): string {
  return t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ');
}

/** Le texte contient-il la requête (accents et casse ignorés) ? */
export function contient(texte: string, requete: string): boolean {
  const q = normaliserRecherche(requete).trim();
  return !!q && normaliserRecherche(texte).includes(q);
}

/**
 * Extraits du texte D'ORIGINE autour des occurrences de la requête (accents/casse ignorés).
 * La normalisation NFD ne change pas les positions : un caractère accent 1 point de code → base + diacritiques retirés,
 * donc on cherche sur une copie normalisée caractère par caractère de même longueur.
 */
export function extraitsAutour(texte: string, requete: string, max = 3, rayon = 120): string[] {
  const q = normaliserRecherche(requete).trim();
  if (!q) return [];
  // Normalisation position par position (une unité UTF-16 → une unité : les indices restent alignés avec le texte).
  let plat = '';
  for (let k = 0; k < texte.length; k++) {
    const c = texte.charAt(k);
    const n = c.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    plat += n.length === 1 ? n : c.toLowerCase();
  }
  const res: string[] = [];
  let i = 0;
  while (res.length < max) {
    const p = plat.indexOf(q, i);
    if (p < 0) break;
    const debut = Math.max(0, p - rayon), fin = Math.min(texte.length, p + q.length + rayon);
    res.push((debut > 0 ? '…' : '') + texte.slice(debut, fin).replace(/\s+/g, ' ').trim() + (fin < texte.length ? '…' : ''));
    i = p + q.length;
  }
  return res;
}
