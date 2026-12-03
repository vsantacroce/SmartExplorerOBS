// ─ Module : options/formules
// Rôle : option Formules — repère les formules d'un bloc (en $$…$$ ou en texte brut), propose nom + LaTeX, validation par
//        cases à cocher (renommables), puis : la formule est remplacée par ![[Nom (formule)]] dans le texte, et la fiche
//        (bloc vert) est créée dans le dossier des formules au moment d'Accepter — réutilisée si elle existe déjà.
// Entrées : bloc préparé avec maths visibles (sauf_actions: formules) + agent IA. · Sorties : éléments à valider, puis
//        texte transformé + fiches à créer. · Dépendances : noyau, core, ia, charte. Jamais une autre option.
// Invariants : rien n'est créé ni remplacé sans validation (cases) puis Accepter ; propositions écartées avec motif ;
//        la formule ne vit qu'à un seul endroit : la fiche.
import { CHARTE } from '../charte';
import { restaurer } from '../core/protection';
import { PropositionFormule, appliquerFormules, contenuFiche, controlerPropositions, nomFiche, nomValide } from '../core/formules';
import { appelerAgent } from '../ia/api';
import { Option, ContexteOption } from '../noyau/option';
import type { Carte } from '../ui/cartes';

const cheminFiche = (nom: string) => `${CHARTE.formules?.dossier ?? 'VAULT CONCEPTS'}/${nomFiche(nom)}.md`;

/** Éléments gardés par la validation, avec leur proposition d'origine (le nom a pu être édité). */
function gardees(c: Pick<Carte, 'elements' | 'formules'>): { index: number; nom: string }[] {
  return (c.elements ?? []).map((e, index) => ({ e, index })).filter(x => x.e.actif && !nomValide(x.e.texte))
    .map(x => ({ index: x.index, nom: x.e.texte.trim() }));
}

export const OPTION_FORMULES: Option = {
  id: 'formules',
  titre: 'Formules',
  icone: 'sigma',
  messageInitial: 'Repérage des formules…',
  menu: () => [{ titre: 'Formules — fiches + blocs verts' }],
  commandes: () => [{ id: 'formules', nom: 'Repérer les formules de la sélection' }],

  async traiter(ctx, c): Promise<any> {
    const r = await appelerAgent<{ formules: { nom: string; latex: string; passage: string }[] }>(ctx.ia, 'formules', `EXTRAIT :\n${c.bloc.protege}`, undefined, 0);
    const { retenues, ecartees } = controlerPropositions(c.bloc.protege, r.res.formules ?? []);
    ctx.noter?.('info', 'formules', 'propositions', { carte: c.id, retenues: retenues.length, ecartees: ecartees.length });
    if (!retenues.length) return { etape: 'aucune', message: 'Aucune formule repérée dans ce bloc.', alertes: ecartees.map(e => `Écartée : ${e}`) };
    return {
      etape: 'elements',
      message: 'Formules repérées — décoche ce qui n\'en est pas une, corrige les noms si besoin, puis valide.',
      formules: retenues,
      elements: retenues.map(p => {
        const existe = ctx.noteExiste?.(cheminFiche(p.nom)) ?? false;
        return { texte: p.nom, actif: true, impose: false, detail: `$$${p.latex}$$` + (existe ? ' · fiche existante, réutilisée' : ' · nouvelle fiche') };
      }),
      alertes: ecartees.map(e => `Écartée : ${e}`),
    };
  },

  // Bouton de validation de l'étape « elements » (même mécanique que Résumer).
  async lancerResume(ctx: ContexteOption, c: Carte): Promise<Partial<Carte>> {
    const g = gardees(c);
    const invalides = (c.elements ?? []).filter(e => e.actif && nomValide(e.texte));
    if (invalides.length) return { etape: 'elements', alertes: invalides.map(e => `Nom refusé « ${e.texte} » : ${nomValide(e.texte)}`) };
    if (!g.length) return { etape: 'aucune', message: 'Aucune formule gardée.' };
    const props = (c.formules ?? []) as PropositionFormule[];
    const texte = appliquerFormules(c.bloc.protege, props, g);
    const fiches = g.map(x => ({ nom: x.nom, chemin: cheminFiche(x.nom), existe: ctx.noteExiste?.(cheminFiche(x.nom)) ?? false }));
    ctx.noter?.('info', 'formules', 'valide', { carte: c.id, gardees: g.length, nouvelles: fiches.filter(f => !f.existe).length });
    return {
      etape: 'suggestion',
      suggestion: restaurer(texte, c.bloc.zones),
      alertes: fiches.map(f => f.existe ? `Fiche existante réutilisée : ${f.chemin}` : `Fiche créée à l'acceptation : ${f.chemin}`),
    };
  },

  // À l'acceptation : créer les fiches manquantes (la seule écriture hors de la note, validée par la carte).
  async apresAccepter(ctx: ContexteOption, c: Carte): Promise<string[]> {
    const props = (c.formules ?? []) as PropositionFormule[];
    const messages: string[] = [];
    for (const { index, nom } of gardees(c)) {
      const p = props[index]; if (!p) continue;
      const res = await ctx.creerNote?.(cheminFiche(nom), contenuFiche(nom, p.latex));
      ctx.noter?.('info', 'formules', 'fiche', { carte: c.id, chemin: cheminFiche(nom), resultat: res });
      if (res === 'cree') messages.push(`Fiche créée : ${nomFiche(nom)}`);
      else if (res === 'erreur') messages.push(`Fiche NON créée (erreur) : ${nomFiche(nom)}`);
    }
    return messages;
  },
};
