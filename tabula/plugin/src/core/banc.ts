// ─ Module : core/banc
// Rôle : banc d'essai des modèles — extrait des textes, diff par mots, coût, choix du modèle dans une liste, ordre caché,
//        score par concurrent. Pur, sans Obsidian, sans IA.
// Entrées : textes, listes de modèles, essais enregistrés. · Sorties : extraits, opérations de diff, coûts, scores.
// Dépendances : charte (prix, réglages du banc).
// Invariants : rejouer le diff reconstruit exactement avant et après ; un coût inconnu reste null (jamais deviné) ;
//              le score ne compte que les essais où l'utilisateur a choisi.
import { CHARTE } from '../charte';

export interface ConcurrentBanc { nom: string; fournisseur: string; modele: string }
export interface SortieBanc { statut: 'ok' | 'aucune' | 'echec'; texte: string; alertes: string[] }
export interface MesureBanc { ms: number; entree: number; sortie: number; cout: number | null }
export interface EssaiBanc {
  id: string; date: string; duel: string; texte: string;
  /** Nom affiché (ex. « Alpina Robotics — morceau 2 ») ; sinon le nom de la note. */
  titre?: string;
  concurrents: ConcurrentBanc[];
  /** ordre[i] = index du concurrent montré en colonne i (A, B, C…). */
  ordre: number[];
  /** Par bloc : l'original et la sortie de chaque concurrent (même index que `concurrents`). */
  blocs: { original: string; sorties: SortieBanc[] }[];
  mesures: MesureBanc[];
  /** Index du concurrent choisi (pas de la colonne) ; null tant que l'utilisateur n'a pas choisi. */
  choix: number | null;
}

/** Corps de la note sans ses propriétés, en lignes entières, jusqu'à environ `maxMots` mots. */
export function extraitNote(md: string, maxMots: number = CHARTE.banc?.mots_par_texte ?? 800): string {
  const corps = md.replace(/^---\n[\s\S]*?\n---\n?/, '');
  const lignes = corps.split('\n'), garde: string[] = [];
  let mots = 0;
  for (const l of lignes) {
    if (mots >= maxMots) break;
    garde.push(l);
    mots += l.split(/\s+/).filter(Boolean).length;
  }
  return garde.join('\n').replace(/\s+$/, '');
}

export interface OpMot { type: 'egal' | 'moins' | 'plus'; texte: string }

/** Diff par mots (espaces compris) : les morceaux 'egal' + 'moins' redonnent avant, 'egal' + 'plus' redonnent après. */
export function diffMots(avant: string, apres: string): OpMot[] {
  const coupe = (t: string) => t.match(/\s+|[^\s]+/g) ?? [];
  const a = coupe(avant), b = coupe(apres);
  if (a.length * b.length > 4_000_000) return [{ type: 'moins', texte: avant }, { type: 'plus', texte: apres }];
  const n = a.length, m = b.length, L = new Uint32Array((n + 1) * (m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      L[i * (m + 1) + j] = a[i] === b[j] ? L[(i + 1) * (m + 1) + j + 1] + 1 : Math.max(L[(i + 1) * (m + 1) + j], L[i * (m + 1) + j + 1]);
  const ops: OpMot[] = [];
  const pousser = (type: OpMot['type'], texte: string) => {
    const d = ops[ops.length - 1];
    if (d && d.type === type) d.texte += texte; else ops.push({ type, texte });
  };
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { pousser('egal', b[j]); i++; j++; }
    else if (L[(i + 1) * (m + 1) + j] >= L[i * (m + 1) + j + 1]) { pousser('moins', a[i]); i++; }
    else { pousser('plus', b[j]); j++; }
  }
  while (i < n) pousser('moins', a[i++]);
  while (j < m) pousser('plus', b[j++]);
  // Un espace seul entre deux changements fait partie du même changement (« Débiteur clietns » → « Débiteurs clients »).
  const fus: OpMot[] = [];
  let g: { moins: string; plus: string } | null = null;
  const vider = () => { if (g) { if (g.moins) fus.push({ type: 'moins', texte: g.moins }); if (g.plus) fus.push({ type: 'plus', texte: g.plus }); g = null; } };
  ops.forEach((o, k) => {
    if (o.type !== 'egal') { g ??= { moins: '', plus: '' }; g[o.type] += o.texte; return; }
    const suivant = ops[k + 1];
    if (g && /^\s+$/.test(o.texte) && suivant && suivant.type !== 'egal') { g.moins += o.texte; g.plus += o.texte; return; }
    vider(); fus.push({ ...o });
  });
  vider();
  return fus;
}

/** Nombre de changements : un groupe consécutif de 'moins'/'plus' compte pour un. */
export function changements(ops: OpMot[]): number {
  let n = 0, dedans = false;
  for (const o of ops) {
    if (o.type === 'egal') dedans = false;
    else if (!dedans) { n++; dedans = true; }
  }
  return n;
}

/** Seuil au-delà duquel un bloc est signalé comme reformulé plutôt que corrigé. */
export const SEUIL_REFORMULE = 0.3;

/** Part des mots d'avant qui n'ont pas été gardés (0 = intact, 1 = tout réécrit). Un mot corrigé compte comme gardé
 *  quand il ressemble à l'ancien (« clietns » → « clients ») : une correction de fautes reste près de 0, une phrase
 *  reformulée ressort. */
export function partReecrite(avant: string, apres: string): number {
  const mots = (t: string) => t.split(/\s+/).filter(Boolean);
  const total = mots(avant).length;
  if (!total) return 0;
  const proche = (x: string, y: string) => {
    x = x.toLowerCase(); y = y.toLowerCase();
    let prec = new Uint16Array(y.length + 1);
    for (let i = 1; i <= x.length; i++) {
      const cour = new Uint16Array(y.length + 1);
      for (let j = 1; j <= y.length; j++) cour[j] = x[i - 1] === y[j - 1] ? prec[j - 1] + 1 : Math.max(prec[j], cour[j - 1]);
      prec = cour;
    }
    return prec[y.length] / Math.max(x.length, y.length) >= 0.6;
  };
  const ops = diffMots(avant, apres);
  let garde = 0;
  for (let k = 0; k < ops.length; k++) {
    const o = ops[k];
    if (o.type === 'egal') { garde += mots(o.texte).length; continue; }
    if (o.type !== 'moins' || ops[k + 1]?.type !== 'plus') continue;
    const anciens = mots(o.texte), nouveaux = mots(ops[k + 1].texte);
    let p = 0;
    for (const w of anciens) {
      for (let q = p; q < Math.min(nouveaux.length, p + 3); q++) if (proche(w, nouveaux[q])) { garde++; p = q + 1; break; }
    }
    k++;
  }
  return Math.max(0, Math.min(1, 1 - garde / total));
}

/** Coût en dollars d'après les prix de la charte ; modèle absent de la liste → null. */
export function coutUSD(modele: string, entree: number, sortie: number, prix: Record<string, [number, number]> = CHARTE.banc?.prix ?? {}): number | null {
  for (const [motif, [pe, ps]] of Object.entries(prix))
    if (new RegExp(motif).test(modele)) return Math.round((entree * pe + sortie * ps) / 1e6 * 1e6) / 1e6;
  return null;
}

/** Le modèle le plus récent de la liste qui correspond au motif (versions comparées nombre par nombre). */
export function meilleurModele(ids: string[], motif: string): string | null {
  const re = new RegExp(motif);
  const version = (id: string) => (id.match(/\d+/g) ?? []).map(Number);
  const ok = ids.filter(id => re.test(id)).sort((x, y) => {
    const a = version(x), b = version(y);
    for (let k = 0; k < Math.max(a.length, b.length); k++) { const d = (b[k] ?? -1) - (a[k] ?? -1); if (d) return d; }
    return 0;
  });
  return ok[0] ?? null;
}

/** Ordre de présentation caché (Fisher-Yates). */
export function ordreAleatoire(n: number, alea: () => number = Math.random): number[] {
  const o = Array.from({ length: n }, (_, i) => i);
  for (let i = n - 1; i > 0; i--) { const j = Math.floor(alea() * (i + 1)); [o[i], o[j]] = [o[j], o[i]]; }
  return o;
}

export interface ScoreConcurrent { choisi: number; votes: number; msMoyen: number; cout: number | null }

/** Score par concurrent sur les essais déjà choisis : fois choisi, temps moyen, coût total (null si un coût manque). */
export function scoreDuel(essais: EssaiBanc[], n: number): ScoreConcurrent[] {
  const faits = essais.filter(e => e.choix !== null);
  return Array.from({ length: n }, (_, i) => {
    const m = faits.map(e => e.mesures[i]).filter(Boolean);
    const couts = m.map(x => x.cout);
    return {
      choisi: faits.filter(e => e.choix === i).length,
      votes: faits.length,
      msMoyen: m.length ? Math.round(m.reduce((s, x) => s + x.ms, 0) / m.length) : 0,
      cout: couts.some(c => c === null) ? null : Math.round(couts.reduce<number>((t, c) => t + (c ?? 0), 0) * 1e6) / 1e6,
    };
  });
}
