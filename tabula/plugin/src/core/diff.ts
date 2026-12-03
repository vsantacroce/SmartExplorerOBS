// ─ Module : core/diff
// Rôle : différence ligne à ligne (LCS) entre deux textes — pour montrer d'une transformation uniquement ce qui
//        change (carte Plan : ancien titre → nouveau titre), jamais le bloc entier. Pur, sans Obsidian, sans IA.
// Entrées : texte avant / texte après. · Sorties : suite d'opérations egal/moins/plus avec l'index des lignes d'après.
// Invariants : rejouer les opérations reconstruit exactement le texte d'après ; les index 'plus' pointent dans ses lignes.

export interface OpDiff { type: 'egal' | 'moins' | 'plus'; ligne: string; index: number; }
// index : pour 'egal' et 'plus', l'index de la ligne dans le texte d'APRÈS ; pour 'moins', l'index dans celui d'AVANT.

/** Diff ligne à ligne par plus longue sous-suite commune. Suffisant pour des notes de cours (O(n·m) borné). */
export function diffLignes(avant: string, apres: string): OpDiff[] {
  const a = avant.split('\n'), b = apres.split('\n');
  // Garde-fou : au-delà, on renvoie un remplacement global plutôt que de geler l'interface.
  if (a.length * b.length > 4_000_000) {
    return [...a.map((l, i) => ({ type: 'moins' as const, ligne: l, index: i })), ...b.map((l, i) => ({ type: 'plus' as const, ligne: l, index: i }))];
  }
  const n = a.length, m = b.length;
  const L = new Uint32Array((n + 1) * (m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      L[i * (m + 1) + j] = a[i] === b[j] ? L[(i + 1) * (m + 1) + j + 1] + 1 : Math.max(L[(i + 1) * (m + 1) + j], L[i * (m + 1) + j + 1]);
  const ops: OpDiff[] = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { ops.push({ type: 'egal', ligne: b[j], index: j }); i++; j++; }
    else if (L[(i + 1) * (m + 1) + j] >= L[i * (m + 1) + j + 1]) { ops.push({ type: 'moins', ligne: a[i], index: i }); i++; }
    else { ops.push({ type: 'plus', ligne: b[j], index: j }); j++; }
  }
  while (i < n) { ops.push({ type: 'moins', ligne: a[i], index: i }); i++; }
  while (j < m) { ops.push({ type: 'plus', ligne: b[j], index: j }); j++; }
  return ops;
}

export interface HunkDiff { moins: string[]; plus: { ligne: string; index: number }[]; }

/** Regroupe le diff en paquets de changements contigus (les lignes égales sont le silence entre deux paquets). */
export function hunks(ops: OpDiff[]): HunkDiff[] {
  const res: HunkDiff[] = [];
  let courant: HunkDiff | null = null;
  for (const op of ops) {
    if (op.type === 'egal') { courant = null; continue; }
    if (!courant) { courant = { moins: [], plus: [] }; res.push(courant); }
    if (op.type === 'moins') courant.moins.push(op.ligne);
    else courant.plus.push({ ligne: op.ligne, index: op.index });
  }
  return res;
}
