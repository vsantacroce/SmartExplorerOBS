// ─ Module : core/decoupage
// Rôle : découpage d'une sélection en blocs — taille max → titres → IA par sujet (repli : règles).
// Entrées : texte + options (taille, tolérance, découpeur IA). · Sorties : plages de blocs, nb de replis.
// Dépendances : core/normalise.
// Invariants : jamais de coupe au milieu d'une phrase ; les coupes IA invalides sont rejetées (repli par règles).
import { compterMots } from './normalise';

export interface Plage { debut: number; fin: number; }
export interface Phrase extends Plage { texte: string; }

export type DecoupeurIA = (phrases: Phrase[], tailleMax: number) => Promise<number[] | null>;

export interface OptionsDecoupage {
  tailleMax: number;
  tolerance: number;            // 1.2
  decoupeurIA?: DecoupeurIA;    // absent → règles seulement
  /** 'paragraphe' (défaut) : un bloc par paragraphe, comparable à l'œil ; 'taille' : regroupement jusqu'à tailleMax (ancien comportement). */
  mode?: 'paragraphe' | 'taille';
  /** Mode paragraphe : un paragraphe plus court est fusionné avec le suivant (évite les cartes d'une ligne). */
  minMots?: number;
}

export interface ResultatDecoupage { blocs: Plage[]; iaUtilisee: boolean; replisRegles: number; }

const motsDe = (t: string, p: Plage) => compterMots(t.slice(p.debut, p.fin));

/** Retire les blancs en début et fin de plage. */
export function rogner(t: string, p: Plage): Plage {
  let { debut, fin } = p;
  while (debut < fin && /\s/.test(t[debut])) debut++;
  while (fin > debut && /\s/.test(t[fin - 1])) fin--;
  return { debut, fin };
}

/** Sections commençant à chaque titre Markdown (# à ######). */
export function sectionsParTitres(t: string, p: Plage): Plage[] {
  const starts: number[] = [p.debut];
  const re = /^#{1,6}[ \t]/gm;
  re.lastIndex = p.debut;
  let m: RegExpExecArray | null;
  while ((m = re.exec(t)) !== null && m.index < p.fin) {
    if (m.index > p.debut) starts.push(m.index);
  }
  const res: Plage[] = [];
  for (let i = 0; i < starts.length; i++) {
    const r = rogner(t, { debut: starts[i], fin: i + 1 < starts.length ? starts[i + 1] : p.fin });
    if (r.fin > r.debut) res.push(r);
  }
  return res;
}

const ABREVIATIONS = /^(?:\p{Lu}|mme|mlle|mm|dr|pr|me|cf|ex|p|pp|art|al|env|vol|chap|fig|n|no|resp|vs|ss|sqq|op|cit|éd|ed|ibid|cad|i\.e|e\.g)$/iu;
function estAbreviation(t: string, posPoint: number): boolean {
  let d = posPoint;
  while (d > 0 && /[\p{L}.]/u.test(t[d - 1])) d--;
  const mot = t.slice(d, posPoint);
  return ABREVIATIONS.test(mot) || /^\p{L}(\.\p{L})+$/u.test(mot);
}

/** Unités indivisibles : phrases, et chaque ligne (titre, puce, paragraphe d'une ligne). */
export function phrases(t: string, p: Plage): Phrase[] {
  const res: Phrase[] = [];
  let debut = p.debut;
  const pousser = (fin: number) => {
    const r = rogner(t, { debut, fin });
    if (r.fin > r.debut) res.push({ ...r, texte: t.slice(r.debut, r.fin) });
    debut = fin;
  };
  for (let i = p.debut; i < p.fin; i++) {
    const c = t[i];
    if (c === '\n') { pousser(i + 1); continue; }
    if (/[.!?…]/.test(c)) {
      let j = i + 1;
      while (j < p.fin && /[.!?…»"')\]]/.test(t[j])) j++;
      if (j >= p.fin) continue;
      if (/[ \t]/.test(t[j])) {
        if (c === '.' && estAbreviation(t, i)) continue;
        let k = j; while (k < p.fin && /[ \t]/.test(t[k])) k++;
        if (k >= p.fin || /[\p{L}\d«"(\[⟦\-*]/u.test(t[k]) || t[k] === '\n') { pousser(j); i = j - 1; }
      }
    }
  }
  pousser(p.fin);
  return res;
}

/** Regroupe des unités consécutives sans dépasser la taille max (une unité trop grande reste seule). */
function regrouper(t: string, unites: Plage[], tailleMax: number): Plage[] {
  const res: Plage[] = [];
  let cur: Plage | null = null;
  for (const u of unites) {
    if (!cur) { cur = { ...u }; continue; }
    if (motsDe(t, { debut: cur.debut, fin: u.fin }) <= tailleMax) cur.fin = u.fin;
    else { res.push(cur); cur = { ...u }; }
  }
  if (cur) res.push(cur);
  return res;
}

/** Unités d'une section : paragraphes (phrases pour un paragraphe trop long), titre seul collé à ce qui suit. */
function unitesDe(t: string, section: Plage, tailleMax: number): Plage[] {
  const paras: Plage[] = [];
  const re = /\n[ \t]*\n/g; re.lastIndex = section.debut;
  let debut = section.debut; let m: RegExpExecArray | null;
  while ((m = re.exec(t)) !== null && m.index < section.fin) {
    const r = rogner(t, { debut, fin: m.index }); if (r.fin > r.debut) paras.push(r);
    debut = m.index + m[0].length;
  }
  const r = rogner(t, { debut, fin: section.fin }); if (r.fin > r.debut) paras.push(r);
  const unites: Plage[] = [];
  for (const p of paras) {
    if (motsDe(t, p) <= tailleMax) unites.push(p);
    else unites.push(...regrouper(t, phrases(t, p), tailleMax));
  }
  // Un titre seul reste collé à ce qui suit.
  const fusion: Plage[] = [];
  for (let i = 0; i < unites.length; i++) {
    const u = unites[i];
    if (/^#{1,6}[ \t][^\n]*$/.test(t.slice(u.debut, u.fin)) && i + 1 < unites.length) {
      unites[i + 1] = { debut: u.debut, fin: unites[i + 1].fin };
      continue;
    }
    fusion.push(u);
  }
  return fusion;
}

/** Repli par règles (mode taille) : paragraphes regroupés jusqu'à la taille max. */
export function decoupeParRegles(t: string, section: Plage, tailleMax: number): Plage[] {
  return regrouper(t, unitesDe(t, section, tailleMax), tailleMax);
}

/** Mode paragraphe : un bloc par paragraphe (comparable à l'œil) ; un paragraphe sous minMots est fusionné avec le suivant. */
export function decoupeParParagraphes(t: string, section: Plage, tailleMax: number, minMots: number): Plage[] {
  const unites = unitesDe(t, section, tailleMax);
  const res: Plage[] = [];
  let cur: Plage | null = null;
  for (const u of unites) {
    if (!cur) { cur = { ...u }; continue; }
    if (motsDe(t, cur) < minMots && motsDe(t, { debut: cur.debut, fin: u.fin }) <= tailleMax) { cur.fin = u.fin; continue; }
    res.push(cur); cur = { ...u };
  }
  if (cur) res.push(cur);
  return res;
}

/** Valide les coupes de l'IA et construit les blocs ; null si invalide. */
export function appliquerCoupes(t: string, ph: Phrase[], coupes: number[], tailleMax: number, tolerance: number): Plage[] | null {
  const c = [...coupes];
  for (let i = 0; i < c.length; i++) {
    if (!Number.isInteger(c[i]) || c[i] < 1 || c[i] >= ph.length) return null;
    if (i > 0 && c[i] <= c[i - 1]) return null;
  }
  const bornes = [0, ...c, ph.length];
  const blocs: Plage[] = [];
  for (let i = 0; i + 1 < bornes.length; i++) {
    const b = { debut: ph[bornes[i]].debut, fin: ph[bornes[i + 1] - 1].fin };
    const unePhrase = bornes[i + 1] - bornes[i] === 1;
    if (!unePhrase && motsDe(t, b) > tailleMax * tolerance) return null;
    blocs.push(b);
  }
  return blocs;
}

export async function decouper(t: string, opts: OptionsDecoupage): Promise<ResultatDecoupage> {
  const tout = rogner(t, { debut: 0, fin: t.length });
  if (tout.fin === tout.debut) return { blocs: [], iaUtilisee: false, replisRegles: 0 };
  // Mode paragraphe (défaut) : un bloc par paragraphe, section par section — déterministe, sans IA de découpe.
  if ((opts.mode ?? 'paragraphe') === 'paragraphe') {
    const blocs: Plage[] = [];
    for (const s of sectionsParTitres(t, tout)) blocs.push(...decoupeParParagraphes(t, s, opts.tailleMax, opts.minMots ?? 25));
    return { blocs, iaUtilisee: false, replisRegles: 0 };
  }
  if (motsDe(t, tout) <= opts.tailleMax) return { blocs: [tout], iaUtilisee: false, replisRegles: 0 };
  const blocs: Plage[] = []; let iaUtilisee = false; let replis = 0;
  for (const s of sectionsParTitres(t, tout)) {
    if (motsDe(t, s) <= opts.tailleMax) { blocs.push(s); continue; }
    let res: Plage[] | null = null;
    if (opts.decoupeurIA) {
      const ph = phrases(t, s);
      try {
        const coupes = await opts.decoupeurIA(ph, opts.tailleMax);
        iaUtilisee = true;
        if (coupes) res = appliquerCoupes(t, ph, coupes, opts.tailleMax, opts.tolerance);
      } catch { res = null; }
      if (!res) replis++;
    }
    blocs.push(...(res ?? decoupeParRegles(t, s, opts.tailleMax)));
  }
  return { blocs, iaUtilisee, replisRegles: replis };
}
