// ─ Module : core/controles
// Rôle : contrôles faits par le code après chaque réponse IA — ils signalent, ils ne corrigent jamais.
// Entrées : textes avant/après, repères, termes attendus. · Sorties : verdicts (repères, structure, écart, longueur, liens).
// Dépendances : charte, core/protection, core/normalise.
// Invariants : aucun contrôle ne modifie le texte ; les seuils viennent de la charte.
import { CHARTE } from '../charte';
import { reperesDe } from './protection';
import { compterMots, contientTerme } from './normalise';

export interface VerifReperes { ok: boolean; manquants: string[]; doublons: string[]; inventes: string[]; }

export function verifierReperes(attendus: string[], texte: string): VerifReperes {
  const obtenus = reperesDe(texte);
  const compte = new Map<string, number>();
  for (const r of obtenus) compte.set(r, (compte.get(r) ?? 0) + 1);
  const att = new Set(attendus);
  const manquants = attendus.filter(r => !compte.has(r));
  const doublons = [...compte].filter(([r, n]) => att.has(r) && n > 1).map(([r]) => r);
  const inventes = [...compte.keys()].filter(r => !att.has(r));
  return { ok: !manquants.length && !doublons.length && !inventes.length, manquants, doublons, inventes };
}

export function motifReperes(v: VerifReperes): string {
  const p: string[] = [];
  if (v.manquants.length) p.push(`repères manquants ${v.manquants.join(' ')}`);
  if (v.doublons.length) p.push(`repères en double ${v.doublons.join(' ')}`);
  if (v.inventes.length) p.push(`repères inventés ${v.inventes.join(' ')}`);
  return p.join(' ; ');
}

const prefixe = (l: string) => (l.match(/^\s*(#{1,6}\s|[-*+]\s|>\s?|\d+[.)]\s)?/)?.[1] ?? '').trim();

/** Même nombre de lignes et mêmes débuts de ligne (titres, puces, citations, listes numérotées). */
export function memeStructure(a: string, b: string): boolean {
  const la = a.split('\n'), lb = b.split('\n');
  if (la.length !== lb.length) return false;
  return la.every((l, i) => prefixe(l) === prefixe(lb[i]));
}

/** Distance d'édition (caractères) rapportée à la longueur de l'original. */
export function ecart(a: string, b: string): number {
  if (a === b) return 0;
  const n = a.length, m = b.length;
  if (!n) return 1;
  let prev = new Array(m + 1).fill(0).map((_, j) => j);
  for (let i = 1; i <= n; i++) {
    const cur = [i];
    for (let j = 1; j <= m; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    prev = cur;
  }
  return prev[m] / n;
}

export function termesManquants(termes: string[], texte: string): string[] {
  return termes.filter(t => !contientTerme(texte, t));
}

export function cibleLongueur(motsBloc: number, pct: number) {
  const cible = Math.max(1, Math.round(motsBloc * pct / 100));
  const tol = CHARTE.controles.resumeur.tolerance_longueur;
  return { cible, min: Math.max(1, Math.floor(cible * (1 - tol))), max: Math.ceil(cible * (1 + tol)) };
}

export function longueurOk(texte: string, min: number, max: number): { ok: boolean; mots: number } {
  const mots = compterMots(texte);
  return { ok: mots >= min && mots <= max, mots };
}

/** Forme « puces » : chaque ligne non vide est une puce (titres et lignes faites d'un seul repère tolérés). */
export function formePucesOk(texte: string): boolean {
  const re = new RegExp(CHARTE.controles.resumeur.forme_puces_regex);
  return texte.split('\n').filter(l => l.trim()).every(l => re.test(l) || /^#{1,6}\s/.test(l) || /^\s*⟦P\d+⟧\s*$/.test(l));
}

// ───────── Liens [[ ]] dans Corriger : orthographe seulement ─────────
export interface VerifLiens { ok: boolean; motif: string; changements: { avant: string; apres: string }[]; }

const LIEN = /!?\[\[[^\]\n]+\]\]/g;
const parties = (l: string) => l.slice(l.indexOf('[[') + 2, -2).split(/([|#^])/);

export function verifierLiens(avant: string, apres: string): VerifLiens {
  const cfg = CHARTE.controles.correcteur.liens;
  const a = avant.match(LIEN) ?? [], b = apres.match(LIEN) ?? [];
  const changements: { avant: string; apres: string }[] = [];
  if (cfg.meme_nombre && a.length !== b.length) return { ok: false, motif: `nombre de liens [[ ]] modifié (${a.length} → ${b.length})`, changements };
  for (let i = 0; i < a.length; i++) {
    if (a[i] === b[i]) continue;
    const pa = parties(a[i]), pb = parties(b[i]);
    if (cfg.meme_structure && (pa.length !== pb.length || pa.some((x, k) => k % 2 === 1 && x !== pb[k]) || a[i].startsWith('!') !== b[i].startsWith('!')))
      return { ok: false, motif: `structure du lien ${a[i]} modifiée`, changements };
    for (let k = 0; k < pa.length; k += 2) {
      const d = ecart(pa[k], pb[k]) * Math.max(1, pa[k].length);
      if (d > Math.max(2, Math.round(cfg.ecart_max_par_lien * pa[k].length))) return { ok: false, motif: `le lien ${a[i]} a été remplacé par un autre mot (${b[i]}) au lieu d'être seulement corrigé`, changements };
    }
    // Cible changée = première partie (avant | # ^).
    if (pa[0] !== pb[0]) changements.push({ avant: a[i], apres: b[i] });
  }
  return { ok: true, motif: '', changements };
}
