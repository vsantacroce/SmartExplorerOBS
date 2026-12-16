// ─ Module : core/mesnotes
// Rôle : insertion d'un bloc « ✍️ Mes notes » à un endroit de la note (bouton flottant de la marge) : où le poser et quel
//        texte écrire, sans toucher à ce qui existe. Pur, sans Obsidian ni CodeMirror.
// Entrées : lignes de la note, ligne survolée. · Sorties : ligne après laquelle insérer, texte à insérer, position du curseur.
// Invariants : le bloc est posé APRÈS la ligne survolée (après toute la citation ou l'encadré si elle en fait partie),
//              jamais au milieu d'un bloc de code, d'une formule en bloc ou de l'en-tête de propriétés ; rien n'est effacé.

export const TITRE_BLOC = '> [!mes-notes] ✍️ Mes notes';

export interface Insertion { apresLigne: number; texte: string; curseur: number }

/** Où et quoi insérer pour un bloc « Mes notes » demandé sur la ligne `ligne` (indice à partir de 0).
 *  apresLigne : indice de la ligne après laquelle insérer (-1 : tout en haut) ; texte : à insérer juste après la fin de
 *  cette ligne ; curseur : décalage dans `texte` où poser le curseur (fin de la ligne « > » vide du bloc).
 *  null : pas d'insertion possible ici (en-tête de propriétés, bloc de code, formule en bloc). */
export function insertionMesNotes(lignes: string[], ligne: number): Insertion | null {
  if (!lignes.length) return { apresLigne: -1, texte: TITRE_BLOC + '\n> ', curseur: TITRE_BLOC.length + 3 };
  let l = Math.min(Math.max(ligne, 0), lignes.length - 1);
  // en-tête de propriétés, blocs de code et formules en bloc : on ne coupe pas dedans
  let finEntete = -1;
  if (lignes[0].trim() === '---') { for (let i = 1; i < lignes.length; i++) if (lignes[i].trim() === '---') { finEntete = i; break; } }
  if (l <= finEntete) return null;
  let code = false, maths = false;
  for (let i = finEntete + 1; i <= l; i++) {
    const t = lignes[i].trim();
    if (/^(```|~~~)/.test(t)) { if (i === l) return null; code = !code; }
    else if (!code && (t.split('$$').length - 1) % 2 === 1) { if (i === l) return null; maths = !maths; }      // nombre impair de $$ : la ligne ouvre ou ferme une formule en bloc
  }
  if (code || maths) return null;
  // dans une citation ou un encadré : après sa dernière ligne
  if (lignes[l].startsWith('>')) while (l + 1 < lignes.length && lignes[l + 1].startsWith('>')) l++;
  const avant = lignes[l].trim() ? '\n\n' : '\n';                                  // une ligne vide avant le bloc
  const suivante = l + 1 < lignes.length ? lignes[l + 1] : null;
  const apres = suivante !== null && suivante.trim() ? '\n' : '';                   // et une après, si la suite est collée
  const debut = avant + TITRE_BLOC + '\n> ';
  return { apresLigne: l, texte: debut + apres, curseur: debut.length };
}
