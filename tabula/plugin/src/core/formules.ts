// ─ Module : core/formules
// Rôle : option Formules — contrôle des propositions de l'agent (passage exact, hors titres et repères, nom valide),
//        remplacement des formules par l'intégration ![[Nom (formule)]], contenu de la fiche (callout vert). Pur, sans Obsidian.
// Entrées : texte du bloc (maths visibles) + propositions {nom, latex, passage}. · Sorties : propositions contrôlées,
//        texte transformé, contenu de fiche. · Dépendances : core/concepts (plages interdites), charte.
// Invariants : un passage refusé est écarté avec motif, jamais deviné ; la formule n'existe qu'à un seul endroit (la fiche) ;
//        rien ne se chevauche ; aucun nom de fiche avec des caractères refusés par Obsidian.
import { CHARTE } from '../charte';
import { plagesInterdites } from './concepts';

export interface PropositionFormule { nom: string; latex: string; passage: string; debut: number; fin: number; }

const chevauche = (a: [number, number], b: [number, number]) => a[0] < b[1] && b[0] < a[1];

/** Nom de la fiche d'une formule : « ROI (formule) ». */
export const nomFiche = (nom: string): string => nom.trim() + (CHARTE.formules?.suffixe ?? ' (formule)');

export function nomValide(nom: string): string | null {
  const n = nom.trim();
  if (!n) return 'nom vide';
  if (n.length > 60) return 'nom trop long';
  const m = n.match(/[[\]#^|\\/:]/);
  if (m) return `« ${m[0]} » interdit dans un titre de note`;
  if (/formule/i.test(n)) return 'le nom ne doit pas contenir « formule » (le suffixe l\'ajoute)';
  return null;
}

/** Contrôle code des propositions de l'agent : passage exact, hors titres/repères, sans chevauchement, latex et nom plausibles. */
export function controlerPropositions(texte: string, brutes: { nom: string; latex: string; passage: string }[]): { retenues: PropositionFormule[]; ecartees: string[] } {
  const interdit = plagesInterdites(texte);
  const retenues: PropositionFormule[] = []; const ecartees: string[] = [];
  for (const b of brutes) {
    const motifNom = nomValide(b.nom ?? '');
    if (motifNom) { ecartees.push(`« ${b.nom} » : ${motifNom}`); continue; }
    if (!b.latex?.trim()) { ecartees.push(`« ${b.nom} » : latex vide`); continue; }
    if (!b.passage?.trim() || /⟦P\d+⟧/.test(b.passage)) { ecartees.push(`« ${b.nom} » : passage vide ou dans une zone protégée`); continue; }
    let pos = -1, from = 0, place = false;
    while ((pos = texte.indexOf(b.passage, from)) >= 0) {
      const plage: [number, number] = [pos, pos + b.passage.length];
      if (!interdit.some(x => chevauche(x, plage)) && !retenues.some(r => chevauche([r.debut, r.fin], plage))) {
        retenues.push({ nom: b.nom.trim(), latex: b.latex.trim().replace(/^\$+|\$+$/g, ''), passage: b.passage, debut: plage[0], fin: plage[1] });
        place = true; break;
      }
      from = pos + 1;
    }
    if (!place) ecartees.push(`« ${b.nom} » : passage introuvable tel quel (hors titres et zones déjà prises)`);
  }
  retenues.sort((a, b) => a.debut - b.debut);
  // Deux formules du même nom dans le même bloc : on garde la première.
  const vus = new Set<string>(); const uniques: PropositionFormule[] = [];
  for (const r of retenues) { const k = r.nom.toLowerCase(); if (vus.has(k)) { ecartees.push(`« ${r.nom} » : nom en double dans ce bloc`); continue; } vus.add(k); uniques.push(r); }
  return { retenues: uniques, ecartees };
}

/** Remplace chaque formule gardée par l'intégration de sa fiche. gardees = indices dans l'ordre + noms (possiblement renommés). */
export function appliquerFormules(texte: string, props: PropositionFormule[], gardees: { index: number; nom: string }[]): string {
  const edits = gardees
    .map(g => ({ p: props[g.index], nom: g.nom }))
    .filter(x => x.p)
    .sort((a, b) => a.p.debut - b.p.debut);
  let res = '', pos = 0;
  for (const { p, nom } of edits) {
    // Un $$…$$ seul sur sa ligne est remplacé ligne entière ; un passage en pleine ligne est remplacé tel quel.
    res += texte.slice(pos, p.debut) + `![[${nomFiche(nom)}]]`;
    pos = p.fin;
  }
  return res + texte.slice(pos);
}

/** Contenu de la fiche : bloc vert (callout « formule ») avec le nom cliquable et la formule. */
export function contenuFiche(nom: string, latex: string): string {
  const type = CHARTE.formules?.callout ?? 'formule';
  return `---
type: formule
---

> [!${type}] [[${nomFiche(nom)}]]
> $$${latex}$$
`;
}
