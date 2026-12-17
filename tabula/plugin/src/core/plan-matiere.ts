// ─ Module : core/plan-matiere
// Rôle : lire et écrire la note « Plan — <cours> » (plan de la matière) : parties en arbre, états, séances, journal.
//        Pur, sans Obsidian. Format décrit dans contrats/note.json (rubrique plan_cours).
// Entrées : texte de la note. · Sorties : PlanMatiere ; texte de la note.
// Invariants : lecture tolérante (ligne cachée rattachée au titre au-dessus ; titre sans ligne cachée = partie ajoutée à
//              la main) ; les blocs « > [!mes-notes] » sous une partie sont réécrits mot pour mot ; la numérotation est
//              recalculée à chaque écriture.

export type EtatPartie = 'prevu' | 'vu' | 'repousse' | 'supprime';
export interface PartiePlan {
  id: string; titre: string; niveau: 1 | 2 | 3; parent: string | null; etat: EtatPartie;
  prevu: number[]; vu: number[]; aVerifier: boolean; main: boolean; repousseA: string | null;
  notes: string[]; mesNotes: string[];
}
export interface SeancePlan { numero: number; date: string; titre: string; document: string }
export interface EntreeJournal { etape: string; date: string; lignes: string[] }
export interface PlanMatiere {
  cours: string; etapeValidee: number | null; ignores: string[]; plusTard: string[]; utilises: Record<string, number>;
  parties: PartiePlan[]; seances: SeancePlan[]; journal: EntreeJournal[];
}

export const MARQUE_PREFIXE = '%% plan: ';
export const RUBRIQUES = ['Séances', 'Journal'];
const ETATS: EtatPartie[] = ['prevu', 'vu', 'repousse', 'supprime'];
const SYMBOLES = /^[○●⚠↪✕]\s*/u;

export function planVide(cours: string): PlanMatiere {
  return { cours, etapeValidee: null, ignores: [], plusTard: [], utilises: {}, parties: [], seances: [], journal: [] };
}

/** Prochain identifiant libre : « p » + (plus grand numéro + 1). */
export function nouvelId(p: PlanMatiere): string {
  const n = p.parties.reduce((m, x) => { const k = /^p(\d+)$/.exec(x.id); return k ? Math.max(m, Number(k[1])) : m; }, 0);
  return 'p' + (n + 1);
}

/** Titre sans symbole d'état, sans numérotation, sans barré. */
export function titrePropre(titreLu: string): string {
  return titreLu.trim().replace(SYMBOLES, '').replace(/^\d+(?:\.\d+)*\.?\s+/, '').replace(/^~~(.*)~~$/, '$1').trim();
}

/** Partie prévue dont toutes les séances prévues appartiennent à des étapes déjà validées, sans avoir été traitée. */
export function pasVue(p: PartiePlan, plan: PlanMatiere): boolean {
  return p.etat === 'prevu' && p.prevu.length > 0 && plan.etapeValidee !== null && p.prevu.every(n => n <= (plan.etapeValidee as number));
}

const sansPoint = (t: string) => t.replace(/·/g, '-').replace(/%%/g, '%').trim();
const nombres = (t: string) => t.split(/[,\s]+/).map(x => Number(x.replace(/^S/i, ''))).filter(n => Number.isInteger(n) && n > 0);

function marque(p: PartiePlan): string {
  const champs = [p.id, p.etat];
  if (p.prevu.length) champs.push('prévu ' + p.prevu.map(n => 'S' + n).join(','));
  if (p.vu.length) champs.push('vu ' + p.vu.map(n => 'S' + n).join(','));
  if (p.aVerifier) champs.push('à vérifier');
  if (p.main) champs.push('main');
  if (p.repousseA) champs.push('repoussé: ' + sansPoint(p.repousseA));
  return MARQUE_PREFIXE + champs.join(' · ') + ' %%';
}

function lireMarque(ligne: string): Partial<PartiePlan> | null {
  const m = /^%%\s*plan:\s*(.*?)\s*%%\s*$/.exec(ligne.trim());
  if (!m) return null;
  const [id, ...reste] = m[1].split('·').map(x => x.trim());
  if (!/^[A-Za-z0-9_-]+$/.test(id ?? '')) return null;
  const r: Partial<PartiePlan> = { id, prevu: [], vu: [], aVerifier: false, main: false, repousseA: null, etat: 'prevu' };
  for (const c of reste) {
    if ((ETATS as string[]).includes(c)) r.etat = c as EtatPartie;
    else if (/^prévu\s/.test(c)) r.prevu = nombres(c.slice(6));
    else if (/^vu\s/.test(c)) r.vu = nombres(c.slice(3));
    else if (c === 'à vérifier') r.aVerifier = true;
    else if (c === 'main') r.main = true;
    else if (/^repoussé:/.test(c)) r.repousseA = c.slice('repoussé:'.length).trim() || null;
  }
  return r;
}

function symbole(p: PartiePlan): string {
  if (p.etat === 'supprime') return '';
  if (p.aVerifier) return '⚠ ';
  if (p.etat === 'repousse') return '↪ ';
  return p.etat === 'vu' ? '● ' : '○ ';
}

const cellule = (t: string) => t.replace(/\|/g, '/').replace(/\n/g, ' ').trim();
const lienOuTexte = (t: string) => { const m = /^\[\[([^\]|]+)(?:\|[^\]]*)?\]\]$/.exec(t.trim()); return m ? m[1].trim() : t.trim(); };

function frontmatter(texte: string): { props: Record<string, string>; listes: Record<string, string[]>; corps: string } {
  const props: Record<string, string> = {}, listes: Record<string, string[]> = {};
  const m = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/.exec(texte);
  if (!m) return { props, listes, corps: texte };
  let cle: string | null = null;
  for (const l of m[1].split(/\r?\n/)) {
    const kv = /^([A-Za-z_]+):\s*(.*)$/.exec(l);
    if (kv) {
      cle = kv[1];
      const v = kv[2].trim();
      if (v.startsWith('[')) { try { listes[cle] = (JSON.parse(v) as unknown[]).map(String); } catch { listes[cle] = []; } }
      else props[cle] = v.replace(/^["']|["']$/g, '');
      continue;
    }
    const item = /^\s*-\s+(.*)$/.exec(l);
    if (item && cle) (listes[cle] ??= []).push(item[1].trim().replace(/^["']|["']$/g, ''));
  }
  return { props, listes, corps: texte.slice(m[0].length) };
}

export function lirePlan(texte: string): PlanMatiere {
  const { props, listes, corps } = frontmatter(texte.replace(/\r\n/g, '\n'));
  const plan = planVide(props.cours ?? '');
  const sv = props.semaine_validee;
  plan.etapeValidee = sv !== undefined && /^\d+$/.test(sv) ? Number(sv) : null;
  plan.ignores = listes.ignores ?? [];
  plan.plusTard = listes.plus_tard ?? [];
  for (const u of listes.utilises ?? []) { const m = /^S(\d+):(.+)$/.exec(u); if (m) plan.utilises[m[2]] = Number(m[1]); }
  type Lue = { partie: PartiePlan; marquee: boolean };
  const lues: Lue[] = [];
  const pile: Lue[] = [];
  let rubrique: string | null = null, courante: Lue | null = null, dansMesNotes = false;
  let journal: EntreeJournal | null = null;
  for (const ligne of corps.split('\n')) {
    const t = /^(#{1,6})\s+(.*?)\s*$/.exec(ligne);
    if (t) {
      dansMesNotes = false;
      const niv = t[1].length, titre = t[2];
      if (niv === 1) { courante = null; rubrique = null; continue; }
      if (niv === 2 && RUBRIQUES.includes(titrePropre(titre))) { rubrique = titrePropre(titre); courante = null; continue; }
      if (rubrique === 'Journal' && niv === 3) {
        const j = /^(.*) — (?:validée le )?(\S+)$/.exec(titre);
        journal = { etape: j ? j[1] : titre, date: j ? j[2] : '', lignes: [] };
        plan.journal.push(journal);
        continue;
      }
      if (rubrique) continue;
      if (niv > 4) continue;
      const niveau = (niv - 1) as 1 | 2 | 3;
      while (pile.length && pile[pile.length - 1].partie.niveau >= niveau) pile.pop();
      const parent = pile.length ? pile[pile.length - 1].partie.id : null;
      const barre = /~~.*~~/.test(titre);
      courante = { partie: { id: '', titre: titrePropre(titre), niveau, parent, etat: barre ? 'supprime' : 'prevu', prevu: [], vu: [],
        aVerifier: titre.trim().startsWith('⚠'), main: true, repousseA: null, notes: [], mesNotes: [] }, marquee: false };
      lues.push(courante);
      pile.push(courante);
      continue;
    }
    if (rubrique === 'Séances') {
      const c = ligne.split('|').map(x => x.trim());
      if (c.length >= 6 && /^\d+$/.test(c[1])) plan.seances.push({ numero: Number(c[1]), date: c[2], titre: c[3], document: lienOuTexte(c[4]) });
      continue;
    }
    if (rubrique === 'Journal') {
      const l = /^-\s+(.*)$/.exec(ligne);
      if (l && journal) journal.lignes.push(l[1]);
      continue;
    }
    if (!courante) continue;
    const mq = lireMarque(ligne);
    if (mq && !courante.marquee) {
      courante.marquee = true;
      Object.assign(courante.partie, mq);
      if (!mq.main) courante.partie.main = false;
      // les enfants déjà lus gardent le bon parent : l'identifiant n'est connu qu'ici
      continue;
    }
    if (/^>\s*\[!mes-notes\]/.test(ligne)) { dansMesNotes = true; courante.partie.mesNotes.push(ligne); continue; }
    if (dansMesNotes && ligne.startsWith('>')) { courante.partie.mesNotes.push(ligne); continue; }
    dansMesNotes = false;
    const n = /^-\s+Notes\s*:\s*(.*)$/.exec(ligne);
    if (n) courante.partie.notes.push(...[...n[1].matchAll(/\[\[([^\]|]+)(?:\|[^\]]*)?\]\]/g)].map(x => x[1].trim()));
  }
  // identifiants : ceux des lignes cachées, puis un nouveau pour chaque titre sans ligne cachée
  for (const l of lues) if (l.marquee) plan.parties.push(l.partie);
  for (const l of lues) if (!l.marquee) { l.partie.id = nouvelId(plan); plan.parties.push(l.partie); }
  plan.parties.sort((a, b) => lues.findIndex(l => l.partie === a) - lues.findIndex(l => l.partie === b));
  // parents : relus par position (un parent sans ligne cachée n'avait pas encore d'identifiant)
  const pile2: PartiePlan[] = [];
  for (const p of plan.parties) {
    while (pile2.length && pile2[pile2.length - 1].niveau >= p.niveau) pile2.pop();
    p.parent = pile2.length ? pile2[pile2.length - 1].id : null;
    pile2.push(p);
  }
  return plan;
}

export function ecrirePlan(p: PlanMatiere, miseAJour: string): string {
  const L: string[] = ['---', 'type: plan-cours', `cours: "${p.cours.replace(/"/g, "'")}"`];
  if (p.etapeValidee !== null) L.push(`semaine_validee: ${p.etapeValidee}`);
  if (p.ignores.length) L.push(`ignores: ${JSON.stringify(p.ignores)}`);
  if (p.plusTard.length) L.push(`plus_tard: ${JSON.stringify(p.plusTard)}`);
  const util = Object.entries(p.utilises).map(([cle, n]) => `S${n}:${cle}`);
  if (util.length) L.push(`utilises: ${JSON.stringify(util)}`);
  L.push(`mise_a_jour: "${miseAJour}"`, '---', `# Plan — ${p.cours}`, '');
  const actives = p.parties.filter(x => x.etat !== 'supprime');
  const resume = [`${actives.length} partie${actives.length > 1 ? 's' : ''}`, `${actives.filter(x => x.etat === 'vu').length} vue(s)`];
  const av = actives.filter(x => x.aVerifier).length;
  if (av) resume.push(`${av} à vérifier`);
  if (p.etapeValidee !== null) resume.push(`étape ${p.etapeValidee} validée`);
  L.push('> ' + resume.join(' · '), '');
  const compteurs = [0, 0, 0];
  for (const x of p.parties) {
    compteurs[x.niveau - 1]++;
    for (let k = x.niveau; k < 3; k++) compteurs[k] = 0;
    const num = x.niveau === 1 ? `${compteurs[0]}.` : compteurs.slice(0, x.niveau).join('.');
    const titre = x.etat === 'supprime' ? `~~${x.titre}~~` : x.titre;
    L.push(`${'#'.repeat(x.niveau + 1)} ${symbole(x)}${num} ${titre}`, marque(x));
    if (x.notes.length) L.push('- Notes : ' + x.notes.map(n => `[[${n}]]`).join(', '));
    if (x.mesNotes.length) L.push(...x.mesNotes);
    L.push('');
  }
  L.push('## Séances', '| N° | Date | Titre | Document |', '|---|---|---|---|');
  for (const s of p.seances) L.push(`| ${s.numero} | ${cellule(s.date)} | ${cellule(s.titre)} | ${s.document ? `[[${cellule(s.document)}]]` : ''} |`);
  L.push('', '## Journal');
  for (const j of p.journal) { L.push(`### ${j.etape} — ${j.date}`, ...j.lignes.map(l => '- ' + l.replace(/\n/g, ' ')), ''); }
  return L.join('\n').replace(/\n+$/, '') + '\n';
}
