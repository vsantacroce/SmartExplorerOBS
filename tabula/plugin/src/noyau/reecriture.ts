// ─ Module : noyau/reecriture
// Rôle : réécrire un bloc selon une consigne libre — service du noyau, utilisé par le bouton « Prompt… » de toute carte et par l'option Prompt libre.
// Entrées : consigne, original, version actuelle, éléments obligatoires. · Sorties : Resultat (texte restauré + alertes).
// Dépendances : core (protection, contrôles), ia (agent reecriture), noyau/preparation.
// Invariants : repères tous présents une fois, sinon échec ; les éléments obligatoires d'un résumé restent vérifiés.
import { proteger, restaurer, reperesDe } from '../core/protection';
import { verifierReperes, motifReperes, termesManquants } from '../core/controles';
import { ContexteIA, appelerAgent, Verdict } from '../ia/api';
import { Resultat, echec, contexteLecture } from './preparation';

export type ActionOrigine = 'correction' | 'resume' | 'concepts' | 'prompt_libre';

export async function reecrire(ia: ContexteIA, action: ActionOrigine, consigne: string, original: string, version: string | null, elements: string[] = []): Promise<Resultat> {
  const base = version ?? original;
  const p = proteger(base);
  const attendus = reperesDe(p.texte);
  const msg = `ACTION D'ORIGINE : ${action}\nCONSIGNE : ${consigne}\n`
    + (elements.length ? `ÉLÉMENTS OBLIGATOIRES : ${elements.join(' ; ')}\n` : '')
    + `\nORIGINAL :\n${contexteLecture(original)}\n\n`
    + (version !== null ? `VERSION ACTUELLE :\n${p.texte}` : `TEXTE À MODIFIER :\n${p.texte}`);
  const verifier = (r: { texte: string }): Verdict | null => {
    const v = verifierReperes(attendus, r.texte);
    if (!v.ok) return { motif: motifReperes(v) };
    const manq = termesManquants(elements, r.texte);
    return manq.length ? { motif: 'éléments obligatoires absents', manquants: manq } : null;
  };
  const r = await appelerAgent<{ texte: string }>(ia, 'reecriture', msg, verifier);
  if (!verifierReperes(attendus, r.res.texte).ok) return echec('Échec : intouchable manquant — version non proposée.');
  const alertes = r.motif ? [`Éléments absents : ${termesManquants(elements, r.res.texte).join(', ')}`] : [];
  return { statut: 'ok', texte: restaurer(r.res.texte, p.zones), alertes };
}
