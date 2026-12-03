// ─ Module : noyau/preparation
// Rôle : préparer une sélection pour n'importe quelle option — protection des intouchables puis découpage en blocs.
// Entrées : texte sélectionné + options (taille, sensibilité, action). · Sorties : blocs prêts (original, protégé, zones, repères).
// Dépendances : core (protection, découpage, normalisation), ia (agent découpeur), charte.
// Invariants : restaurer(protégé) === original pour chaque bloc, sinon exception ; aucune option n'est connue ici.
import { CHARTE } from '../charte';
import { Zone, proteger, restaurer, reperesDe, versOrigine } from '../core/protection';
import { decouper, Phrase } from '../core/decoupage';
import { compterMots } from '../core/normalise';
import { ContexteIA, appelerAgent } from '../ia/api';

export interface BlocPrepare {
  debut: number; fin: number;     // positions dans la sélection d'origine
  original: string;               // texte d'origine du bloc
  protege: string;                // texte avec repères
  zones: Zone[];                  // zones du bloc
  reperes: string[];              // repères attendus
}

export interface OptionsPreparation {
  tailleMax: number;
  sensibilite: 'souple' | 'stricte';
  debutDocument: boolean;
  ia: ContexteIA | null;          // null = découpe par règles seulement
  action?: string;                // 'correction' : les liens [[ ]] restent visibles (orthographe seulement)
  mode?: 'paragraphe' | 'taille'; // 'paragraphe' (défaut) : un bloc par paragraphe, comparable à l'œil
  minMots?: number;               // mode paragraphe : fusion des paragraphes plus courts
}

export async function preparer(selection: string, o: OptionsPreparation): Promise<{ blocs: BlocPrepare[]; replis: number }> {
  const p = proteger(selection, o.debutDocument, 1, o.action);
  const decoupeurIA = o.ia ? async (ph: Phrase[], max: number) => {
    const msg = `SECTION (${compterMots(ph.map(x => x.texte).join(' '))} mots, ${ph.length} phrases) :\n` + ph.map((x, i) => `[${i + 1}] ${x.texte}`).join('\n');
    const r = await appelerAgent<{ coupes: number[] }>(o.ia!, 'decoupeur', msg, undefined, 0, { taille_max: String(max), sensibilite: o.sensibilite });
    // L'agent numérote à partir de 1 « après la phrase n » ; appliquerCoupes attend l'indice de la phrase suivante (= n).
    return r.res.coupes;
  } : undefined;
  const d = await decouper(p.texte, { tailleMax: o.tailleMax, tolerance: CHARTE.blocs.tolerance_decoupe, decoupeurIA, mode: o.mode, minMots: o.minMots });
  const blocs = d.blocs.map(b => {
    const protege = p.texte.slice(b.debut, b.fin);
    const reperes = reperesDe(protege);
    const zones = p.zones.filter(z => reperes.includes(z.repere));
    const debut = versOrigine(b.debut, p.zones), fin = versOrigine(b.fin, p.zones);
    const original = selection.slice(debut, fin);
    if (restaurer(protege, zones) !== original) throw new Error('Incohérence interne de découpage (bloc non restituable).');
    return { debut, fin, original, protege, zones, reperes };
  });
  return { blocs, replis: d.replisRegles };
}

/** Contexte en lecture seule : zones protégées masquées. */
export function contexteLecture(texte: string): string {
  try { return proteger(texte).texte.replace(/⟦P\d+⟧/g, '[…]'); } catch { return ''; }
}

// ───────────────────────── Résultats communs aux options ─────────────────────────

export type Statut = 'ok' | 'aucune' | 'echec';
export interface Resultat { statut: Statut; texte: string; alertes: string[]; }

export const echec = (motif: string): Resultat => ({ statut: 'echec', texte: '', alertes: [motif] });
