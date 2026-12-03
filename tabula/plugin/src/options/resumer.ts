// ─ Module : options/resumer
// Rôle : option Résumer — éléments clés proposés puis validés par l'utilisateur, résumé par profil, liste « Retiré ».
// Entrées : bloc préparé + profil. · Sorties : liste d'éléments à valider, puis résumé contrôlé avec alertes.
// Dépendances : noyau, core, ia, charte. Jamais une autre option.
// Invariants : gras/surlignés imposés ; éléments validés présents dans le résumé (1 relance max) ; longueur ± tolérance de la charte.
import { CHARTE, ProfilResume } from '../charte';
import { restaurer, marquesObligatoires } from '../core/protection';
import { compterMots } from '../core/normalise';
import { verifierReperes, motifReperes, termesManquants, cibleLongueur, longueurOk, formePucesOk } from '../core/controles';
import { ContexteIA, appelerAgent, Verdict } from '../ia/api';
import { BlocPrepare, Resultat, echec } from '../noyau/preparation';
import { Option, ContexteOption, versElements } from '../noyau/option';
import type { Carte, Element } from '../ui/cartes';

/** Plafond d'éléments clés selon la taille du bloc : peu d'éléments = un résumé qui peut condenser. */
export const plafondElements = (mots: number): number => Math.max(3, Math.floor(mots / (CHARTE.resume.mots_par_element ?? 25)));

export async function elementsCles(ia: ContexteIA, bloc: BlocPrepare, profil: ProfilResume, listeActuelle?: string[]): Promise<{ elements: string[]; imposes: string[] }> {
  const imposes = marquesObligatoires(bloc.protege);
  const plafond = plafondElements(compterMots(bloc.protege));
  const msg = `PROFIL : ${profil.prompt_general || '—'}\nMAXIMUM D'ÉLÉMENTS : ${plafond}\nTERMES IMPOSÉS : ${imposes.join(' ; ') || '—'}\n`
    + (listeActuelle ? `LISTE ACTUELLE (validée par l'utilisateur, à garder entièrement) : ${listeActuelle.join(' ; ')}\n` : '')
    + `\nTEXTE :\n${bloc.protege}`;
  const verifier = listeActuelle ? (r: { elements: string[] }): Verdict | null => {
    const manq = listeActuelle.filter(e => !r.elements.includes(e) && !imposes.includes(e));
    return manq.length ? { motif: 'éléments de la liste validée retirés', manquants: manq } : null;
  } : undefined;
  const r = await appelerAgent<{ elements: string[] }>(ia, 'elements_cles', msg, verifier, undefined, { max_elements: String(plafond) });
  const tous = [...(listeActuelle ?? []), ...r.res.elements].map(e => e.trim()).filter(Boolean);
  const vus = new Set(imposes.map(x => x.toLowerCase()));
  let elements = tous.filter(e => { const k = e.toLowerCase(); if (vus.has(k)) return false; vus.add(k); return true; });
  // Plafond côté code : la liste validée de l'utilisateur n'est jamais coupée, seules les propositions en trop le sont.
  const garanties = listeActuelle?.length ?? 0;
  if (elements.length > Math.max(plafond, garanties)) elements = elements.slice(0, Math.max(plafond, garanties));
  return { elements, imposes };
}

export interface ResultatResume extends Resultat { retire: string[]; manquants: string[]; }

export async function resumer(ia: ContexteIA, bloc: BlocPrepare, profil: ProfilResume, elements: string[], reintegrer: string[] = [], verifStricte = false): Promise<ResultatResume> {
  const imposes = marquesObligatoires(bloc.protege);
  const obligatoires = [...new Set([...imposes, ...elements])];
  const L = cibleLongueur(compterMots(bloc.protege), profil.longueur_pct);
  const msg = `PROMPT GÉNÉRAL : ${profil.prompt_general || '—'}\nSTYLE : ${profil.style} · FORME : ${profil.forme}\n`
    + `LONGUEUR : environ ${L.cible} mots (entre ${L.min} et ${L.max})\n`
    + `ÉLÉMENTS OBLIGATOIRES : ${obligatoires.join(' ; ') || '—'}\n`
    + (reintegrer.length ? `IDÉES À RÉINTÉGRER : ${reintegrer.join(' ; ')}\n` : '')
    + `\nTEXTE :\n${bloc.protege}`;
  const motsSource = compterMots(bloc.protege);
  const controle = (t: string): Verdict | null => {
    const v = verifierReperes(bloc.reperes, t);
    if (!v.ok) return { motif: motifReperes(v) };
    const manq = termesManquants(obligatoires, t);
    if (manq.length) return { motif: 'éléments obligatoires absents', manquants: manq };
    if (compterMots(t) >= motsSource) return { motif: `résumé de ${compterMots(t)} mots pour un texte de ${motsSource} : un résumé doit être nettement plus court que sa source` };
    const lg = longueurOk(t, L.min, L.max);
    if (!lg.ok) return { motif: `longueur ${lg.mots} mots, attendu entre ${L.min} et ${L.max}` };
    if (profil.forme === 'puces' && !formePucesOk(t)) return { motif: 'forme « puces » non respectée : chaque ligne doit commencer par « - »' };
    return null;
  };
  const r = await appelerAgent<{ resume: string; retire: string[] }>(ia, 'resumeur', msg, x => controle(x.resume), undefined,
    { mots_cible: String(L.cible), mots_min: String(L.min), mots_max: String(L.max), mots_source: String(motsSource) });
  const t = r.res.resume;
  if (!verifierReperes(bloc.reperes, t).ok) return { ...echec('Échec : intouchable manquant — aucun résumé proposé.'), retire: [], manquants: [] };
  const alertes: string[] = [];
  const manquants = termesManquants(obligatoires, t);
  if (manquants.length) alertes.push(`Éléments absents : ${manquants.join(', ')}`);
  const lg = longueurOk(t, L.min, L.max);
  if (compterMots(t) >= motsSource) alertes.push(`Résumé PLUS LONG que le texte (${compterMots(t)} mots pour ${motsSource}) — à retravailler ou à annuler.`);
  else if (!lg.ok) alertes.push(`Longueur : ${lg.mots} mots (cible ${L.cible}).`);
  if (profil.forme === 'puces' && !formePucesOk(t)) alertes.push('Forme « puces » non respectée.');
  if (verifStricte) {
    try {
      const v = await appelerAgent<{ conforme: boolean; ecarts: string[] }>(ia, 'verificateur',
        `PROMPT GÉNÉRAL : ${profil.prompt_general || '—'}\nSTYLE : ${profil.style} · FORME : ${profil.forme}\n\nRÉSUMÉ :\n${t}`, undefined, 0);
      if (!v.res.conforme) alertes.push(...v.res.ecarts.map(e => `Écart au prompt : ${e}`));
    } catch { alertes.push('Vérification stricte indisponible.'); }
  }
  return { statut: 'ok', texte: restaurer(t, bloc.zones), alertes, retire: r.res.retire, manquants };
}

const profilDe = (ctx: ContexteOption, nom?: string): ProfilResume =>
  ctx.profil ?? ctx.reglages.profils.find(p => p.nom === nom) ?? ctx.reglages.profils[0];

export const OPTION_RESUMER: Option = {
  id: 'resume',
  titre: 'Résumer',
  icone: 'list-collapse',
  messageInitial: 'Repérage des éléments clés…',
  menu: r => r.profils.map(p => ({ titre: /^résum/i.test(p.nom) ? p.nom : `Résumer — ${p.nom}`, params: { profil: p } })),
  commandes: () => [{ id: 'resumer', nom: 'Résumer la sélection (profil par défaut)' }],
  async traiter(ctx, c): Promise<any> {
    const minMots = CHARTE.resume.min_mots_bloc ?? 50;
    if (compterMots(c.bloc.protege) < minMots)
      return { etape: 'aucune', message: `Bloc trop court pour un résumé utile (moins de ${minMots} mots) — résumer l'allongerait plutôt qu'autre chose.` };
    const p = profilDe(ctx, c.profil);
    const r = await elementsCles(ctx.ia, c.bloc, p);
    ctx.noter?.('info', 'resumer', 'elements_proposes', { carte: c.id, imposes: r.imposes.length, proposes: r.elements.length });
    return { etape: 'elements', elements: versElements(r.imposes, r.elements), alertes: [] };
  },
  async lancerResume(ctx, c: Carte, reintegrer): Promise<any> {
    const elements = (c.elements ?? []).filter(e => e.actif && !e.impose).map(e => e.texte);
    const r = await resumer(ctx.ia, c.bloc, profilDe(ctx, c.profil), elements, reintegrer, ctx.reglages.verifStricte);
    ctx.noter?.('info', 'resumer', r.statut, { carte: c.id, retire: r.retire?.length ?? 0, manquants: r.manquants?.length ?? 0 });
    if (r.statut === 'echec') return { etape: 'echec', message: r.alertes[0] };
    return { etape: 'suggestion', suggestion: r.texte, retire: r.retire, alertes: r.alertes };
  },
  async reproposerElements(ctx, c: Carte): Promise<any> {
    const valides = (c.elements ?? []).filter(e => e.actif && !e.impose).map(e => e.texte);
    const rejetes = new Set((c.elements ?? []).filter(e => !e.actif).map(e => e.texte.toLowerCase()));
    const r = await elementsCles(ctx.ia, c.bloc, profilDe(ctx, c.profil), valides);
    const elements: Element[] = [
      ...r.imposes.map(t => ({ texte: t, actif: true, impose: true })),
      ...r.elements.filter(t => !rejetes.has(t.toLowerCase())).map(t => ({ texte: t, actif: true, impose: false })),
      ...(c.elements ?? []).filter(e => !e.actif),
    ];
    return { etape: 'elements', elements };
  },
};
