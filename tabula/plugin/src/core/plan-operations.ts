// ─ Module : core/plan-operations
// Rôle : opérations sur le plan de la matière — vérifier celles que propose l'IA (règles reprises de programme/plan.py
//        → valider), les appliquer avec leur journal, et appliquer les corrections faites à la main. Pur, sans Obsidian.
// Entrées : réponse brute de l'IA, plan, textes citables des leçons. · Sorties : opérations retenues et rejets ; plan modifié
//           et lignes de journal.
// Invariants : une opération doit citer un extrait réel (au moins 3 mots) de sa leçon ; les transcriptions de tableaux et
//              d'images sont citables, les descriptions écrites à la conversion ne le sont pas ; une partie modifiée à la main
//              n'est jamais renommée ni déplacée par l'IA ; le plan reçu n'est jamais modifié (copie).
import { nouvelId, type EtatPartie, type EntreeJournal, type PartiePlan, type PlanMatiere } from './plan-matiere';

export type NomOperation = 'ajouter_partie' | 'renommer_partie' | 'deplacer_partie' | 'marquer_fait'
  | 'rattacher_ressource' | 'ajouter_seance' | 'divergence';
export interface OperationPlan { op: NomOperation; args: Record<string, unknown>; justification: string;
  extrait: string; source: string; ref?: string; transcription?: boolean }
export type ActionMain = { quoi: 'renommer'; id: string; titre: string } | { quoi: 'deplacer'; id: string; parent: string | null; ordre: number }
  | { quoi: 'ajouter'; parent: string | null; titre: string } | { quoi: 'marquer'; id: string; etat: EtatPartie }
  | { quoi: 'supprimer'; id: string } | { quoi: 'verifie'; id: string } | { quoi: 'rattacher'; id: string; note: string };

const OPERATIONS: NomOperation[] = ['ajouter_partie', 'renommer_partie', 'deplacer_partie', 'marquer_fait', 'rattacher_ressource', 'ajouter_seance', 'divergence'];
const LECTURES = ['sous_point', 'repousse', 'supprime', 'autre'];
const MAX_OPERATIONS = 30;
const TRANSCRIPTION = '⟦transcription⟧ ';

// ───────── texte citable ─────────

const ABSTRACT = /^>\s*\[!abstract\][+-]?\s*(.*)$/i;
const CITABLE = /^(transcription|texte de l['’]image|texte de la figure)/i;
const IMAGE = /!\[\[[^\]]*\]\]|!\[[^\]]*\]\([^)]*\)/g;
const LEGENDE = /^\s*\*Figure \d+ — .*\*\s*$/;

/** Segments d'une leçon où une citation peut être prise. Coupés par les titres, les images seules, les légendes de figure
 *  et les encadrés non citables ; les encadrés de transcription forment leurs propres segments (marqués). */
export function texteCitable(md: string): string[] {
  const corps = md.replace(/\r\n/g, '\n').replace(/^---\n[\s\S]*?\n---(?:\n|$)/, '');
  const segments: string[] = []; let courant: string[] = []; let mode: 'texte' | 'transcription' | 'exclu' = 'texte';
  const couper = () => { if (courant.some(l => l.trim())) segments.push((mode === 'transcription' ? TRANSCRIPTION : '') + courant.join('\n')); courant = []; };
  for (const l of corps.split('\n')) {
    const a = ABSTRACT.exec(l);
    if (a) { couper(); mode = CITABLE.test(a[1].trim()) ? 'transcription' : 'exclu'; continue; }
    if (mode !== 'texte') {
      if (l.startsWith('>')) { if (mode === 'transcription') courant.push(l); continue; }
      couper(); mode = 'texte';
    }
    const sansImage = l.replace(IMAGE, '');
    if (/^#{1,6}\s/.test(l) || LEGENDE.test(l) || (sansImage !== l && !sansImage.replace(/[\s>]/g, ''))) { couper(); continue; }
    courant.push(l);
  }
  couper();
  return segments;
}

function normaliser(t: string): string {
  return t.replace(TRANSCRIPTION, '').split('\n').map(l => l.replace(/^(?:\s*(?:>|-\s|\*\s|\+\s))+\s*/, '')).join(' ')
    .replace(/[*_\r]/g, '').replace(/[’‘]/g, "'").replace(/[“”«»]/g, '"').replace(/\|/g, ' ')
    .replace(/\s+/g, ' ').trim().toLowerCase();
}

function segmentDe(extrait: string, segments: string[]): string | null {
  const n = normaliser(extrait);
  if (n.split(' ').filter(Boolean).length < 3) return null;
  const re = new RegExp('(?<![\\p{L}\\p{N}])' + n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![\\p{L}\\p{N}])', 'u');
  return segments.find(s => re.test(normaliser(s))) ?? null;
}

export function citationTrouvee(extrait: string, segments: string[]): boolean {
  return segmentDe(extrait, segments) !== null;
}

// ───────── vérification ─────────

class Rejet extends Error {}
const texte = (v: unknown, nom: string, max: number, videOk = false): string => {
  if (typeof v !== 'string' || (!videOk && !v.trim())) throw new Rejet(nom + ' invalide');
  return v.trim().slice(0, max);
};
const entier = (v: unknown, nom: string): number => { if (!Number.isInteger(v) || (v as number) < 0) throw new Rejet(nom + ' invalide'); return v as number; };

export function verifierOperations(brut: unknown, plan: PlanMatiere, corpus: Record<string, string[]>): { ok: OperationPlan[]; rejets: string[] } {
  const liste = Array.isArray(brut) ? brut : (brut && typeof brut === 'object' && Array.isArray((brut as { operations?: unknown }).operations)
    ? (brut as { operations: unknown[] }).operations : null);
  if (!liste) return { ok: [], rejets: ['operations n\'est pas une liste\t' + JSON.stringify(brut).slice(0, 80)] };
  const ids = new Set(plan.parties.map(p => p.id)); const refs = new Set<string>(); const vues = new Set<string>();
  const ok: OperationPlan[] = [], rejets: string[] = [];
  const id = (v: unknown, nom: string): string => {
    if (typeof v !== 'string' || !(ids.has(v.trim()) || refs.has(v.trim()))) throw new Rejet(nom + ' inconnu');
    return v.trim();
  };
  liste.forEach((el, i) => {
    const abrege = JSON.stringify(el).slice(0, 80);
    try {
      if (i >= MAX_OPERATIONS) throw new Rejet('au-delà de 30 opérations');
      if (!el || typeof el !== 'object') throw new Rejet('élément invalide');
      const e = el as Record<string, unknown>;
      const op = e.op as NomOperation;
      if (!OPERATIONS.includes(op)) throw new Rejet('opération inconnue');
      const a = e.args as Record<string, unknown>;
      if (!a || typeof a !== 'object') throw new Rejet('args invalide');
      const source = typeof e.source === 'string' ? e.source.trim() : '';
      if (!corpus[source]) throw new Rejet('source inconnue');
      const extrait = texte(e.extrait, 'extrait', 100000);
      const seg = segmentDe(extrait, corpus[source]);
      if (!seg) throw new Rejet('extrait absent de la leçon');
      let args: Record<string, unknown>; let ref: string | undefined;
      if (op === 'ajouter_partie') {
        ref = typeof e.ref === 'string' ? e.ref.trim() : '';
        if (!/^n\d+$/.test(ref)) throw new Rejet('ref invalide');
        if (refs.has(ref)) throw new Rejet('ref en double dans le lot');
        const prevu = Array.isArray(a.prevu) ? a.prevu : [];
        args = { titre: texte(a.titre, 'titre', 150), parent: a.parent === null || a.parent === undefined ? null : id(a.parent, 'parent'),
          ordre: Number.isInteger(a.ordre) ? a.ordre : 0, prevu: prevu.map(n => entier(n, 'prevu')) };
      } else if (op === 'renommer_partie') args = { id: id(a.id, 'id'), titre: texte(a.titre, 'titre', 150) };
      else if (op === 'deplacer_partie') {
        args = { id: id(a.id, 'id'), parent: a.parent === null || a.parent === undefined ? null : id(a.parent, 'parent'), ordre: Number.isInteger(a.ordre) ? a.ordre : 0 };
        if (args.parent === args.id) throw new Rejet('parent identique à la partie');
      } else if (op === 'marquer_fait') args = { id: id(a.id, 'id'), seance: entier(a.seance, 'seance') };
      else if (op === 'rattacher_ressource') args = { id: id(a.id, 'id'), role: typeof a.role === 'string' ? a.role : 'support' };
      else if (op === 'ajouter_seance') {
        const date = typeof a.date === 'string' ? a.date.trim() : '';
        if (date && !/^\d{2}\.\d{2}\.\d{4}$/.test(date)) throw new Rejet('date invalide');
        args = { numero: entier(a.numero, 'numero'), date, titre: texte(a.titre, 'titre', 150, true) };
      } else {
        const lectures = Array.isArray(a.lectures) ? a.lectures : [];
        if (lectures.length < 1 || lectures.length > 3) throw new Rejet('lectures invalides (1 à 3)');
        const sortie = lectures.map(l => {
          const x = l as Record<string, unknown>;
          if (!x || !LECTURES.includes(String(x.type))) throw new Rejet('lecture invalide');
          return { type: String(x.type), detail: x.type === 'sous_point' ? id(x.detail, 'detail') : (typeof x.detail === 'string' ? x.detail.trim().slice(0, 300) : '') };
        });
        if (!sortie.some(l => l.type === a.lecture_proposee)) throw new Rejet('lecture_proposee invalide');
        args = { id: id(a.id, 'id'), constat: texte(a.constat, 'constat', 300), lectures: sortie, lecture_proposee: a.lecture_proposee };
      }
      const cle = op + '|' + JSON.stringify(args);
      if (vues.has(cle)) throw new Rejet('en double');
      vues.add(cle);
      if (ref) refs.add(ref);
      ok.push({ op, args, justification: typeof e.justification === 'string' ? e.justification.trim().slice(0, 300) : '', extrait, source,
        ...(ref ? { ref } : {}), ...(seg.startsWith(TRANSCRIPTION) ? { transcription: true } : {}) });
    } catch (err) {
      rejets.push(`${err instanceof Rejet ? err.message : 'élément mal formé'}\t${abrege}`);
    }
  });
  return { ok, rejets };
}

// ───────── application ─────────

const copie = (p: PlanMatiere): PlanMatiere => JSON.parse(JSON.stringify(p));
const bloc = (parties: PartiePlan[], i: number): number => {          // fin (exclue) du sous-arbre qui commence en i
  let j = i + 1; while (j < parties.length && parties[j].niveau > parties[i].niveau) j++; return j;
};
const niveauSous = (parties: PartiePlan[], parent: string | null): 1 | 2 | 3 => {
  const p = parties.find(x => x.id === parent); return p ? (Math.min(p.niveau + 1, 3) as 1 | 2 | 3) : 1;
};
/** Place un sous-arbre (déjà retiré) à la fin des enfants de `parent` (à la fin du plan si null). */
function inserer(parties: PartiePlan[], sous: PartiePlan[], parent: string | null) {
  const delta = niveauSous(parties, parent) - sous[0].niveau;
  for (const x of sous) x.niveau = Math.max(1, Math.min(3, x.niveau + delta)) as 1 | 2 | 3;
  sous[0].parent = parent;
  const i = parties.findIndex(x => x.id === parent);
  parties.splice(i < 0 ? parties.length : bloc(parties, i), 0, ...sous);
}
function retirer(parties: PartiePlan[], id: string): PartiePlan[] {
  const i = parties.findIndex(x => x.id === id); return i < 0 ? [] : parties.splice(i, bloc(parties, i) - i);
}
const court = (t: string) => (t.length > 160 ? t.slice(0, 157) + '…' : t).replace(/\n/g, ' ');

export function appliquerOperations(plan: PlanMatiere, ops: OperationPlan[], etape: string, date: string): { plan: PlanMatiere; journal: string[] } {
  void etape; void date;
  const p = copie(plan); const journal: string[] = []; const refs = new Map<string, string>();
  const vrai = (v: unknown) => (typeof v === 'string' ? refs.get(v) ?? v : null);
  const partie = (v: unknown) => p.parties.find(x => x.id === vrai(v));
  for (const o of ops) {
    const d = ` — ${o.transcription ? 'd\'après la transcription de' : 'd\'après'} [[${o.source}]] : « ${court(o.extrait)} »`;
    const a = o.args; const x = o.op === 'ajouter_partie' || o.op === 'ajouter_seance' ? undefined : partie(a.id);
    if (o.op !== 'ajouter_partie' && o.op !== 'ajouter_seance' && !x) continue;
    switch (o.op) {
      case 'ajouter_partie': {
        const nv: PartiePlan = { id: nouvelId(p), titre: String(a.titre), niveau: 1, parent: null, etat: 'prevu', prevu: a.prevu as number[],
          vu: [], aVerifier: false, main: false, repousseA: null, notes: [], mesNotes: [] };
        if (o.ref) refs.set(o.ref, nv.id);
        inserer(p.parties, [nv], vrai(a.parent));
        journal.push(`Ajout de « ${nv.titre} »${d}`); break;
      }
      case 'renommer_partie': case 'deplacer_partie': {
        const y = x as PartiePlan;
        if (y.main) { journal.push(`« ${y.titre} » gardé tel que modifié à la main (proposé : ${o.op === 'renommer_partie' ? `« ${String(a.titre)} »` : 'déplacement'})${d}`); break; }
        if (y.etat === 'vu') y.aVerifier = true;
        if (o.op === 'renommer_partie') { journal.push(`« ${y.titre} » renommée « ${String(a.titre)} »${d}`); y.titre = String(a.titre); }
        else { inserer(p.parties, retirer(p.parties, y.id), vrai(a.parent)); journal.push(`« ${y.titre} » déplacée${d}`); }
        break;
      }
      case 'marquer_fait': {
        const y = x as PartiePlan; const s = Number(a.seance);
        if (y.etat !== 'supprime') y.etat = 'vu';
        if (!y.vu.includes(s)) y.vu = [...y.vu, s].sort((m, n) => m - n);
        journal.push(`« ${y.titre} » vue en séance ${s}${d}`); break;
      }
      case 'rattacher_ressource': {
        const y = x as PartiePlan;
        if (!y.notes.includes(o.source)) y.notes.push(o.source);
        journal.push(`[[${o.source}]] rattachée à « ${y.titre} »`); break;
      }
      case 'ajouter_seance': {
        const s = { numero: Number(a.numero), date: String(a.date ?? ''), titre: String(a.titre ?? ''), document: o.source };
        p.seances = [...p.seances.filter(v => v.numero !== s.numero), s].sort((m, n) => m.numero - n.numero);
        journal.push(`Séance ${s.numero}${s.date ? ` (${s.date})` : ''} : ${s.titre}${d}`); break;
      }
      case 'divergence': {
        const y = x as PartiePlan; const l = (a.lectures as { type: string; detail: string }[]).find(v => v.type === a.lecture_proposee) as { type: string; detail: string };
        if (l.type === 'sous_point') inserer(p.parties, retirer(p.parties, y.id), vrai(l.detail));
        else if (l.type === 'repousse') { y.etat = 'repousse'; y.repousseA = l.detail || null; }
        else if (l.type === 'supprime') y.etat = 'supprime';
        y.aVerifier = true;
        journal.push(`« ${y.titre} » : ${String(a.constat)} — à vérifier${d}`); break;
      }
    }
  }
  return { plan: p, journal };
}

export function modifierALaMain(plan: PlanMatiere, a: ActionMain, date: string): { plan: PlanMatiere; journal: string[] } {
  void date;
  const p = copie(plan);
  if (a.quoi === 'ajouter') {
    const nv: PartiePlan = { id: nouvelId(p), titre: a.titre, niveau: 1, parent: null, etat: 'prevu', prevu: [], vu: [], aVerifier: false,
      main: true, repousseA: null, notes: [], mesNotes: [] };
    inserer(p.parties, [nv], a.parent);
    return { plan: p, journal: [`modifié à la main : ajout de « ${a.titre} »`] };
  }
  const x = p.parties.find(y => y.id === a.id);
  if (!x) return { plan: p, journal: [] };
  let quoi = '';
  if (a.quoi === 'renommer') { quoi = `« ${x.titre} » renommée « ${a.titre} »`; x.titre = a.titre; x.main = true; }
  else if (a.quoi === 'deplacer') { inserer(p.parties, retirer(p.parties, x.id), a.parent); x.main = true; quoi = `« ${x.titre} » déplacée`; }
  else if (a.quoi === 'marquer') { x.etat = a.etat; quoi = `« ${x.titre} » marquée ${a.etat === 'vu' ? 'vue' : a.etat === 'prevu' ? 'prévue' : a.etat}`; }
  else if (a.quoi === 'supprimer') { x.etat = 'supprime'; quoi = `« ${x.titre} » supprimée`; }
  else if (a.quoi === 'verifie') { x.aVerifier = false; quoi = `« ${x.titre} » vérifiée`; }
  else if (a.quoi === 'rattacher') { if (!x.notes.includes(a.note)) x.notes.push(a.note); quoi = `[[${a.note}]] rattachée à « ${x.titre} »`; }
  return { plan: p, journal: [`modifié à la main : ${quoi}`] };
}

export function journalEtape(etape: string, date: string, lignes: string[], lignesDocuments: string[]): EntreeJournal {
  return { etape, date, lignes: [...lignes, ...lignesDocuments] };
}

/** Phrase courte qui dit ce que fait une opération, pour l'aperçu d'une étape (les refs n1… sont nommées par leur titre). */
export function decrireOperation(o: OperationPlan, plan: PlanMatiere, lot: OperationPlan[] = []): string {
  const titre = (v: unknown) => {
    const p = plan.parties.find(x => x.id === v);
    if (p) return `« ${p.titre} »`;
    const n = lot.find(x => x.op === 'ajouter_partie' && x.ref === v);
    return n ? `« ${String(n.args.titre)} »` : `« ${String(v)} »`;
  };
  const a = o.args, main = plan.parties.find(x => x.id === a.id)?.main;
  switch (o.op) {
    case 'ajouter_partie': return `Nouvelle partie « ${String(a.titre)} »` + (a.parent ? ` sous ${titre(a.parent)}` : '');
    case 'renommer_partie': return `${titre(a.id)} renommée « ${String(a.titre)} »` + (main ? ' (gardée : modifiée à la main)' : '');
    case 'deplacer_partie': return `${titre(a.id)} déplacée ` + (a.parent ? `sous ${titre(a.parent)}` : 'au premier niveau') + (main ? ' (gardée : modifiée à la main)' : '');
    case 'marquer_fait': return `${titre(a.id)} passe à vue (séance ${String(a.seance)})`;
    case 'rattacher_ressource': return `[[${o.source}]] rattachée à ${titre(a.id)}`;
    case 'ajouter_seance': return `Séance ${String(a.numero)}${a.date ? ` (${String(a.date)})` : ''} : ${String(a.titre ?? '')}`;
    case 'divergence': return `${titre(a.id)} : ${String(a.constat)} — à vérifier`;
  }
}
