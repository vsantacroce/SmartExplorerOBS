// ─ Module : options/corriger
// Rôle : option Corriger — orthographe et grammaire, liens [[ ]] compris (orthographe seulement), sans reformulation.
// Entrées : bloc préparé (+ contexte lecture seule). · Sorties : suggestion de correction ou « aucune », avec alertes.
// Dépendances : noyau, core, ia, charte. Jamais une autre option.
// Invariants : repères et liens vérifiés après chaque réponse (1 relance max) ; jamais d'écriture sans Accepter.
import { CHARTE } from '../charte';
import { restaurer } from '../core/protection';
import { verifierReperes, motifReperes, memeStructure, ecart, verifierLiens } from '../core/controles';
import { ContexteIA, appelerAgent, Verdict } from '../ia/api';
import { BlocPrepare, Resultat, echec } from '../noyau/preparation';
import { Option, ContexteOption } from '../noyau/option';

export async function corriger(ia: ContexteIA, bloc: BlocPrepare, contexte = '', seuilEcart: number = CHARTE.controles.correcteur.seuil_ecart, extra?: { contexteNote: string }): Promise<Resultat> {
  // « Tentative Extra » : agent renforcé (modèle de la charte) + contexte de la note — mêmes contrôles, mêmes règles.
  const agent = extra ? 'correcteur_extra' as const : 'correcteur' as const;
  const msg = extra
    ? `CONTEXTE DE LA NOTE (lecture seule — pour comprendre le sujet, ne pas corriger, ne pas renvoyer) :\n${extra.contexteNote}\n\nTEXTE À CORRIGER :\n${bloc.protege}`
    : (contexte ? `CONTEXTE (lecture seule) :\n${contexte}\n\n` : '') + `TEXTE À CORRIGER :\n${bloc.protege}`;
  const verifier = (r: { texte: string }): Verdict | null => {
    const v = verifierReperes(bloc.reperes, r.texte);
    if (!v.ok) return { motif: motifReperes(v) };
    const l = verifierLiens(bloc.protege, r.texte);
    if (!l.ok) return { motif: l.motif };
    if (CHARTE.controles.correcteur.structure_lignes && !memeStructure(bloc.protege, r.texte)) return { motif: 'structure des lignes modifiée (retours à la ligne, titres, puces)' };
    return null;
  };
  const r = await appelerAgent<{ texte: string; nb_corrections: number }>(ia, agent, msg, verifier);
  if (!verifierReperes(bloc.reperes, r.res.texte).ok) return echec('Échec : intouchable manquant ou modifié — bloc non traité.');
  const liens = verifierLiens(bloc.protege, r.res.texte);
  if (!liens.ok) return echec(`Échec : ${liens.motif} — bloc non traité.`);
  const texte = restaurer(r.res.texte, bloc.zones);
  if (texte === bloc.original) return { statut: 'aucune', texte, alertes: [] };
  const alertes: string[] = [];
  if (CHARTE.controles.correcteur.liens.signaler_cible_modifiee)
    for (const c of liens.changements) alertes.push(`Lien corrigé : ${c.avant} → ${c.apres} (la note liée change).`);
  if (r.motif) alertes.push('Structure des lignes modifiée.');
  if (ecart(bloc.original, texte) > seuilEcart) alertes.push('Modifications importantes pour une simple correction.');
  return { statut: 'ok', texte, alertes };
}

/** Type de l'encadré des notes de l'utilisateur (contrats/note.json) : le bouton du bloc et la commande « Corriger mon bloc
 *  Mes notes » envoient tout le contenu du bloc à cette option, qui ne corrige que l'orthographe (jamais le fond). */
export const ENCADRE_MES_NOTES = 'mes-notes';

/** Lignes du contenu du bloc « Mes notes » qui contient la ligne donnée : { debut, fin } (indices de lignes, bornes
 *  comprises, sans la ligne de titre du bloc), ou null si la ligne n'est pas dans un tel bloc ou si le bloc est vide. */
export function blocMesNotes(lignes: string[], ligne: number): { debut: number; fin: number } | null {
  const titre = (l: string) => new RegExp('^>\\s*\\[!' + ENCADRE_MES_NOTES + '\\]', 'i').test(l);
  if (ligne < 0 || ligne >= lignes.length || !lignes[ligne].startsWith('>')) return null;
  let t = ligne;
  while (t >= 0 && lignes[t].startsWith('>') && !titre(lignes[t])) t--;
  if (t < 0 || !titre(lignes[t])) return null;
  let fin = t;
  while (fin + 1 < lignes.length && lignes[fin + 1].startsWith('>') && !titre(lignes[fin + 1])) fin++;
  let debut = t + 1;
  while (debut <= fin && !lignes[debut].replace(/^>\s?/, '').trim()) debut++;
  while (fin >= debut && !lignes[fin].replace(/^>\s?/, '').trim()) fin--;
  return debut <= fin ? { debut, fin } : null;
}

export const OPTION_CORRIGER: Option = {
  id: 'correction',
  titre: 'Corriger',
  icone: 'spell-check',
  menu: () => [{ titre: 'Corriger' }],
  commandes: () => [{ id: 'corriger', nom: 'Corriger la sélection' }],
  async traiter(ctx: ContexteOption, c): Promise<any> {
    const r = await corriger(ctx.ia, c.bloc, ctx.contexte ?? '', ctx.reglages.seuilEcart, ctx.extra);
    ctx.noter?.('info', 'corriger', r.statut, { carte: c.id, alertes: r.alertes.length, ...(ctx.extra ? { extra: true } : {}) });
    if (r.statut === 'echec') return { etape: 'echec', message: r.alertes[0], alertes: [] };
    if (r.statut === 'aucune') return { etape: 'aucune', message: ctx.extra ? 'Tentative Extra : aucune correction non plus.' : 'Aucune correction.', alertes: [] };
    return { etape: 'suggestion', suggestion: r.texte, alertes: ctx.extra ? ['Tentative Extra (modèle renforcé + contexte de la note).', ...r.alertes] : r.alertes };
  },
};
