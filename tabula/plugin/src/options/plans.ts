// ─ Module : options/plans
// Rôle : option Plans, côté note — mapper une note sur le plan du cours : transformation des titres « Diapo N » et pose des
//        marques %% plan: ID %%, avec validation par carte. Le mapping complet du cours (création/mise à jour du fichier plan)
//        est dans la couche application (il lit le vault), mais toute sa logique vient de core/plan.
// Entrées : bloc (texte ORIGINAL, pas de protection : transformation déterministe, sans IA) + fichier plan via ctx.planDe.
// Dépendances : noyau, core/plan. Jamais une autre option.
// Invariants : aucune écriture sans Accepter ; numéro de diapo toujours visible ; idempotent (une diapo marquée n'est pas retouchée).
import { analyserPlan, transformerNote } from '../core/plan';
import { Option } from '../noyau/option';

export const OPTION_PLANS: Option = {
  id: 'plans',
  titre: 'Plan',
  icone: 'list-tree',
  messageInitial: 'Mapping sur le plan du cours…',
  decoupage: 'unique',   // déterministe et sans IA : le découpage ferait perdre les groupes à cheval sur deux blocs
  menu: () => [{ titre: 'Plan de la note — faire correspondre ses titres au plan du cours' }],
  commandes: () => [{ id: 'plan-note', nom: 'Mapper la sélection sur le plan du cours' }],
  async traiter(ctx, c): Promise<any> {
    const fichier = await ctx.planDe?.(ctx.chemin ?? '');
    if (!fichier) {
      ctx.noter?.('info', 'plans', 'sans_fichier_plan', { carte: c.id });
      return { etape: 'echec', message: 'Aucun fichier plan SmartExplorerOBS pour ce cours. Clic droit sur le dossier du cours → « Plan du cours » pour le créer.' };
    }
    const plan = analyserPlan(fichier.contenu);
    if (!plan || !plan.entrees.length) return { etape: 'echec', message: `Fichier plan illisible ou vide : ${fichier.chemin}` };
    // Transformation déterministe sur le texte original : pas d'IA, pas de protection nécessaire.
    const r = transformerNote(c.original, plan.entrees);
    ctx.noter?.('info', 'plans', 'transformation', { carte: c.id, titres: r.titres, chapitres: r.chapitres, deja: r.deja, plan: fichier.chemin });
    if (!r.titres && !r.chapitres)
      return { etape: 'aucune', message: r.deja ? `Déjà mappé (${r.deja} titre(s) déjà marqué(s)).` : 'Aucun titre de ce bloc ne correspond au plan.' };
    const alertes = r.deja ? [`${r.deja} titre(s) déjà marqué(s), laissé(s) tels quels.`] : [];
    return { etape: 'suggestion', suggestion: r.texte, alertes };
  },
};
