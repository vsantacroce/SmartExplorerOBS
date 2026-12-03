// ─ Module : noyau/segments
// Rôle : passage automatique — la logique pure : ordre des passes (hiérarchie fixe), découpe propre de la saisie
//        (on n'envoie jamais une phrase en cours), seuils. Aucune balise dans le texte : l'état voyage avec les cartes.
// Entrées : réglages du passage automatique + texte saisi. · Sorties : prochaine passe, point de coupe. Pur, sans Obsidian.
// Invariants : l'ordre est correction → formules → concepts, jamais deux passes en même temps sur le même passage ;
//              une passe ne part que si la précédente est acceptée (ou « aucune ») ; rien n'est accepté automatiquement.

export interface ReglagesAuto {
  actif: boolean;
  options: { correction: boolean; formules: boolean; concepts: boolean };
  delaiInactiviteS: number;    // silence au clavier avant l'envoi de la saisie
  delaiEntrePassesS: number;   // attente entre l'acceptation d'une passe et le départ de la suivante
  minMots: number;             // taille minimale d'un passage envoyé
}

export const ORDRE_PASSES = ['correction', 'formules', 'concepts'] as const;
export type Passe = typeof ORDRE_PASSES[number];

/** Prochaine passe à lancer, selon la hiérarchie et les interrupteurs. null = chaîne terminée. */
export function prochainePasse(faites: string[], options: ReglagesAuto['options']): Passe | null {
  for (const p of ORDRE_PASSES) if (options[p] && !faites.includes(p)) return p;
  return null;
}

/**
 * Point de coupe « propre » d'une saisie : fin du dernier paragraphe complet (\n\n), sinon fin de la dernière
 * phrase complète (. ! ? … suivi d'un blanc). 0 = rien d'envoyable encore (la phrase est en cours).
 */
export function coupePropre(texte: string): number {
  const p = texte.lastIndexOf('\n\n');
  if (p > 0) return p;
  let fin = 0;
  for (const m of texte.matchAll(/[.!?…](?=[ \t\n]|$)/g)) fin = m.index! + 1;
  return fin;
}
