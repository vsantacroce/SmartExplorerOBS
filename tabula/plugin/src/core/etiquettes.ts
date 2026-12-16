// ─ Module : core/etiquettes
// Rôle : étiquette affichée devant le titre d'un encadré de la leçon (« Concept : », « Formule : », « Point clé : »), pour
//        reconnaître son rôle sans compter sur sa couleur. Pur, sans Obsidian.
// Entrées : type de l'encadré (info, success…), titre affiché. · Sorties : étiquette à afficher, ou null.
// Invariants : affichage seulement, la note n'est jamais modifiée ; pas d'étiquette si le titre la porte déjà ou si
//              l'encadré n'est pas un encadré de leçon (aide du squelette, liste de thèmes) ; types inconnus : rien.

/** Rôle de chaque type d'encadré (charte du convertisseur : concept = info, formule = success, point clé = danger). */
export const ETIQUETTES: Record<string, string> = { info: 'Concept', success: 'Formule', formule: 'Formule', danger: 'Point clé' };

/** Débuts de titre qui disent déjà le rôle, ou qui ne sont pas un encadré de leçon. */
const DEJA: Record<string, string[]> = {
  info: ['concept', 'concepts', 'definition', 'definitions', 'notion', 'notions', 'squelette', 'themes'],
  success: ['formule', 'formules'], formule: ['formule', 'formules'],
  danger: ['point cle'],
};
const norme = (t: string) => t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();

/** Étiquette à afficher pour un encadré. prefixe : texte à mettre devant le titre ; seul : vrai quand l'encadré n'a pas de
 *  titre à lui (Obsidian affiche alors le nom du type) : l'étiquette remplace ce titre. null : rien à afficher. */
export function etiquetteEncadre(type: string, titre: string): { prefixe: string; seul: boolean } | null {
  const t = type.toLowerCase(), nom = ETIQUETTES[t];
  if (!nom) return null;
  const n = norme(titre);
  if (!n || n === t) return { prefixe: nom, seul: true };
  if (DEJA[t].some(d => n === d || n.startsWith(d + ' '))) return null;
  return { prefixe: nom + ' : ', seul: false };
}
