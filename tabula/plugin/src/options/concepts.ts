// ─ Module : options/concepts
// Rôle : option Concepts existants — pose des liens [[ ]] vers les concepts déjà présents dans le vault. Les PROPOSITIONS (code et IA) ne visent que des concepts existants ; seul l'utilisateur peut ajouter un lien manuel (bouton « Ajouter un concept »), éventuellement vers une note encore à créer.
// Entrées : bloc préparé + index des concepts. · Sorties : liste de liens à valider (clic pour retirer), texte final par texteAccepte.
// Dépendances : noyau, core, ia, charte. Jamais une autre option.
// Invariants : retirer les liens posés redonne exactement le texte d'origine ; propositions IA bridées à la liste ; première occurrence par concept.
import { jetons } from '../core/normalise';
import { Concept, Lien, correspondancesCode, integrerIA, ciblesDejaLiees, appliquerLiens, controleSansLiens } from '../core/concepts';
import { restaurer } from '../core/protection';
import { ContexteIA, appelerAgent } from '../ia/api';
import { BlocPrepare, Statut } from '../noyau/preparation';
import { Option } from '../noyau/option';
import type { Carte } from '../ui/cartes';

export interface ResultatConcepts { statut: Statut; liens: Lien[]; ecartes: number; alertes: string[]; }

const MAX_LISTE_IA = 800;

export async function concepts(ia: ContexteIA | null, bloc: BlocPrepare, liste: Concept[], noteCourante: string, iaVariantes: boolean): Promise<ResultatConcepts> {
  const deja = ciblesDejaLiees(bloc.zones);
  let liens = correspondancesCode(bloc.protege, liste, deja, noteCourante);
  let ecartes = 0; const alertes: string[] = [];
  if (ia && iaVariantes && liste.length) {
    let candidats = liste.filter(c => !deja.has(c.titre.toLowerCase()) && c.titre.toLowerCase() !== noteCourante.toLowerCase() && !liens.some(l => l.concept === c.titre));
    if (candidats.length > MAX_LISTE_IA) {
      const mots = new Set(jetons(bloc.protege).map(j => j.norm).filter(m => m.length >= 3));
      candidats = candidats.filter(c => [c.titre, ...c.variantes].some(f => jetons(f).some(j => mots.has(j.norm)))).slice(0, MAX_LISTE_IA);
    }
    if (candidats.length) {
      const msg = `LISTE DES CONCEPTS (titre — aliases) :\n${candidats.map(c => c.variantes.length ? `${c.titre} — ${c.variantes.join(', ')}` : c.titre).join('\n')}\n\n`
        + `DÉJÀ TROUVÉS : ${liens.map(l => l.concept).join(' ; ') || '—'}\n\nEXTRAIT :\n${bloc.protege}`;
      try {
        const r = await appelerAgent<{ liens: { concept: string; passage: string }[] }>(ia, 'concepts', msg, undefined, 0);
        const res = integrerIA(bloc.protege, liens, r.res.liens, candidats);
        liens = res.liens; ecartes = res.ecartes;
      } catch (e: any) { alertes.push('Formulations différentes non vérifiées (IA indisponible).'); }
    }
  }
  const avec = appliquerLiens(bloc.protege, liens);
  if (!controleSansLiens(bloc.protege, avec, liens)) return { statut: 'echec', liens: [], ecartes, alertes: ['Échec du contrôle : le texte serait modifié.'] };
  return { statut: liens.length ? 'ok' : 'aucune', liens, ecartes, alertes };
}

/** Texte final (restauré) avec les liens actifs. */
export function texteAvecLiens(bloc: BlocPrepare, liens: Lien[]): string {
  return restaurer(appliquerLiens(bloc.protege, liens), bloc.zones);
}

export const OPTION_CONCEPTS: Option = {
  id: 'concepts',
  titre: 'Concepts',
  icone: 'link',
  menu: () => [{ titre: 'Concepts' }],
  commandes: () => [{ id: 'concepts', nom: 'Lier les concepts de la sélection' }],
  async traiter(ctx, c): Promise<any> {
    const r = await concepts(ctx.ia, c.bloc, ctx.listeConcepts(), ctx.noteCourante, ctx.reglages.concepts.iaVariantes);
    ctx.noter?.('info', 'concepts', r.statut, { carte: c.id, liens: r.liens.length, ecartes: r.ecartes });
    if (r.statut === 'echec') return { etape: 'echec', message: r.alertes[0] };
    if (r.statut === 'aucune') return { etape: 'aucune', message: 'Aucun concept existant trouvé dans ce bloc.', alertes: r.alertes };
    const alertes = [...r.alertes]; if (r.ecartes) alertes.push(`${r.ecartes} proposition(s) de l'IA écartée(s) par le contrôle.`);
    return { etape: 'suggestion', liens: r.liens, alertes };
  },
  texteAccepte: (c: Carte) => texteAvecLiens(c.bloc, c.liens ?? []),
};
