// ─ Module : core/synthese
// Rôle : option Synthèse — contrôles et assemblage de la note « Synthèse - <note> » créée depuis l'arborescence :
//        toutes les formules du cours doivent se retrouver à l'identique, la synthèse doit être nettement plus courte,
//        les repères résiduels sont nettoyés. Pur, sans Obsidian.
// Entrées : texte source (maths et liens visibles) + synthèse produite. · Sorties : motifs de relance, note assemblée.
// Invariants : une formule du cours ne disparaît jamais d'une synthèse ; une synthèse plus longue que le cours est refusée.
import { compterMots } from './normalise';

/** Formules en bloc du texte (celles que la synthèse doit reprendre caractère par caractère). */
export function formulesBloc(texte: string): string[] {
  return [...texte.matchAll(/\$\$[\s\S]+?\$\$/g)].map(m => m[0].trim());
}

/** Contrôle de la synthèse : formules manquantes et compression. null = conforme. */
export function controlerSynthese(source: string, produit: string): { motif: string; manquants?: string[] } | null {
  const manquantes = formulesBloc(source).filter(f => !produit.includes(f));
  if (manquantes.length) return { motif: 'formule(s) du cours absente(s) de la synthèse — recopie-les caractère par caractère', manquants: manquantes.map(f => f.slice(0, 60)) };
  const mSource = compterMots(source), mProduit = compterMots(produit);
  if (mProduit >= mSource * 0.8) return { motif: `synthèse de ${mProduit} mots pour un cours de ${mSource} : vise la cible, condense` };
  return null;
}

/** Note finale : frontmatter + titre + synthèse nettoyée (repères résiduels retirés, lignes vides tassées). */
export function assemblerSynthese(nomNote: string, cheminNote: string, produit: string, date: string): string {
  const corps = produit.replace(/⟦P\d+⟧/g, '').replace(/^#\s+[^\n]*\n/, '').replace(/\n{3,}/g, '\n\n').trim();
  return `---
type: synthese
genere_par: magna-tabula
source: "[[${nomNote}]]"
date: ${date}
---

# Synthèse — ${nomNote}

> Générée par SmartExplorerOBS depuis [[${nomNote}]] le ${date}. Les formules sont reprises du cours à l'identique.

${corps}
`;
}
