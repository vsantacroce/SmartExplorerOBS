// ─ Module : core/normalise
// Rôle : normalisation des mots (casse, accents, pluriels, élisions) et repérage de termes — base des correspondances.
// Entrées : textes et termes. · Sorties : jetons, normaliserTerme, contientTerme, compterMots.
// Dépendances : charte.
// Invariants : règles de correspondance définies par la charte, identiques pour toutes les options.
import { CHARTE } from '../charte';

const C = () => CHARTE.correspondance_termes;
const ELISIONS = new Set(['l', 'd', 'j', 'm', 'n', 's', 't', 'c', 'qu', 'lorsqu', 'puisqu', 'jusqu', 'quoiqu']);
const AUX_EXCEPTIONS: Record<string, string> = { travaux: 'travail', baux: 'bail', vitraux: 'vitrail', coraux: 'corail', emaux: 'email', soupiraux: 'soupirail' };

export function normaliserMot(mot: string): string {
  let m = mot;
  if (C().minuscules) m = m.toLowerCase();
  if (C().sans_accents) m = m.normalize('NFD').replace(/[̀-ͯ]/g, '');
  if (m.length >= 4) {
    if (C().pluriel_aux_al && m.endsWith('aux') && !m.endsWith('eaux')) {
      m = AUX_EXCEPTIONS[m] ?? m.slice(0, -3) + 'al';
    } else if (C().pluriel === 'retirer_s_x_final' && /[sx]$/.test(m)) {
      m = m.slice(0, -1);
    }
  }
  return m;
}

export interface Jeton { norm: string; debut: number; fin: number; }

/** Découpe en mots normalisés avec positions. Les élisions (l', d', qu'…) sont ignorées. Les repères ⟦Pn⟧ ne sont jamais des mots. */
export function jetons(texte: string): Jeton[] {
  const res: Jeton[] = [];
  const re = /⟦P\d+⟧|[\p{L}\p{N}]+/gu;
  let m: RegExpExecArray | null;
  while ((m = re.exec(texte)) !== null) {
    if (m[0].startsWith('⟦')) continue;
    const suivant = texte[m.index + m[0].length];
    if (C().elision && (suivant === "'" || suivant === '’') && ELISIONS.has(m[0].toLowerCase())) continue;
    res.push({ norm: normaliserMot(m[0]), debut: m.index, fin: m.index + m[0].length });
  }
  return res;
}

export function normaliserTerme(terme: string): string[] {
  return jetons(terme).map(j => j.norm);
}

/** Cherche la première occurrence d'une suite de mots normalisés. Renvoie [debut, fin] dans le texte ou null. */
export function trouverTerme(cible: string[], js: Jeton[], depuis = 0): [number, number] | null {
  if (cible.length === 0) return null;
  for (let i = depuis; i + cible.length <= js.length; i++) {
    let ok = true;
    for (let k = 0; k < cible.length; k++) if (js[i + k].norm !== cible[k]) { ok = false; break; }
    if (ok) return [js[i].debut, js[i + cible.length - 1].fin];
  }
  return null;
}

export function contientTerme(texte: string, terme: string): boolean {
  return trouverTerme(normaliserTerme(terme), jetons(texte)) !== null;
}

export function compterMots(texte: string): number {
  return (texte.match(/⟦P\d+⟧|[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu) ?? []).length;
}
