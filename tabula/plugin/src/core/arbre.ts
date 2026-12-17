// ─ Module : core/arbre
// Rôle : arbres du panneau « Arbre du cours » — vue Moodle (sections de la note « Moodle — <cours> », telles quelles) et
//        vue Cours (un dossier par thème du plan, puis exercices, annexes, quiz, syllabus en bas) ; rangement choisi à la
//        main (propriétés section, theme, ordre des notes) et ordre des notes. Pur, sans Obsidian, sans IA.
// Entrées : titres et liens d'une note générée par SmartExplorerMoodle, notes du cours avec leurs propriétés.
// Sorties : branches ordonnées, prêtes à afficher, avec ce qu'un dépôt de note dans la branche doit écrire.
// Invariants : chaque note du cours apparaît exactement une fois par vue ; le choix fait à la main (propriété de la note)
//              passe avant le rangement déduit des liens ; les tags sont ceux du contrat contrats/note.json.

import type { PlanMatiere } from './plan-matiere';
export const TAGS = ['cours', 'exercice', 'syllabus', 'annexe', 'quiz', 'squelette'] as const;
export type Tag = typeof TAGS[number];
const ANCIENS: Record<string, Tag> = { corrige: 'exercice', 'corrigé': 'exercice', solution: 'exercice', cas: 'exercice',
  lecture: 'annexe', article: 'annexe', autre: 'annexe', annexes: 'annexe', exercices: 'exercice' };

/** Tag canonique d'une valeur de la propriété nature (casse libre, anciennes natures regroupées), sinon null. */
export function tagNature(v: unknown): Tag | null {
  const t = String(v ?? '').trim().replace(/^["']|["']$/g, '').toLowerCase();
  const c = ANCIENS[t] ?? t;
  return (TAGS as readonly string[]).includes(c) ? c as Tag : null;
}

const MOIS = 'janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre';
const DATE_DEBUT = new RegExp(String.raw`^\s*(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+)?(?:\d{1,2}(?:er)?\s+(?:${MOIS})(?:\s+\d{4})?|\d{1,2}[./]\d{1,2}(?:[./]\d{2,4})?)\s*[:\-–—]\s*`, 'i');

/** Titre de section sans la date placée devant (« Mardi 15 septembre 2026 : Introduction » → « Introduction »).
 *  Un titre qui n'est qu'une date est gardé tel quel. */
export function sansDate(titre: string): string {
  const t = titre.trim().replace(DATE_DEBUT, '').trim();
  return t || titre.trim();
}
const cle = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();

export interface NoteArbre { chemin: string; nom: string; nature: Tag | null; seance: string | null; date: string | null;
  theme?: string | null; section?: string | null; ordre?: number | null; moodle?: string | null }
export interface Titre { titre: string; niveau: number; ligne: number }
export interface LienNote { chemin: string; ligne: number }
export interface Section { titre: string; niveau: number; chemins: string[] }
/** depot : propriétés à écrire dans une note déposée dans la branche (null = retirer la propriété). */
export interface Absent { nom: string; etat: 'recue' | 'a_envoyer' | 'autre'; genre: string | null; url?: string | null; cmid?: string | null }
/** Ligne d'une section Moodle ; cle = clé du document Moodle qu'elle représente (numéro Moodle, sinon nom). */
export type Ligne = ({ note: NoteArbre } | { absent: Absent }) & { cle?: string };
/** lignes (vue Moodle) : tout ce que la section contient sur Moodle, dans l'ordre — notes du vault et documents absents. */
export interface Branche { cle: string; titre: string; niveau: number; notes: NoteArbre[]; genre: 'section' | 'theme' | 'tag' | 'reste';
  depot: Record<string, string | null>; lignes?: Ligne[] }
/** Un document listé par Moodle dans une section : lien = cible du lien vers sa note (null : pas dans le vault). */
export interface ElementMoodle { nom: string; lien: string | null; etat: 'placee' | 'recue' | 'a_envoyer' | 'autre'; genre: string | null;
  cmid?: string | null; url?: string | null }
export interface SectionMoodle { titre: string; niveau: number; elements: ElementMoodle[] }

export const HORS = '—';                       // valeur de section / theme : « rangée hors des sections, à la main »
const HORS_STRUCTURE = /^(à envoyer|changements depuis)/i;

/** Sections d'une note générée (« Moodle — » ou « Plan — ») : chaque lien va au titre de niveau 2 ou 3 qui le précède.
 *  Les rubriques de service (« À envoyer », « Changements depuis… ») ne sont pas des sections. */
export function sectionsDepuisNote(titres: Titre[], liens: LienNote[]): Section[] {
  const ts = titres.filter(t => t.niveau === 2 || t.niveau === 3).sort((a, b) => a.ligne - b.ligne);
  const sections = ts.map(t => ({ titre: t.titre.trim(), niveau: t.niveau, chemins: [] as string[], ligne: t.ligne }));
  for (const l of [...liens].sort((a, b) => a.ligne - b.ligne)) {
    let cible = null as typeof sections[number] | null;
    for (const s of sections) { if (s.ligne <= l.ligne) cible = s; else break; }
    if (cible && !cible.chemins.includes(l.chemin)) cible.chemins.push(l.chemin);
  }
  return sections.filter(s => !HORS_STRUCTURE.test(s.titre)).map(({ titre, niveau, chemins }) => ({ titre, niveau, chemins }));
}

/** Sections sans date ; celles qui portent alors le même titre sont réunies (à la place de la première). */
export function sectionsSansDate(sections: Section[]): Section[] {
  const vues = new Map<string, Section>(); const sortie: Section[] = [];
  for (const s of sections) {
    const titre = sansDate(s.titre), k = cle(titre), deja = vues.get(k);
    if (deja) { for (const c of s.chemins) if (!deja.chemins.includes(c)) deja.chemins.push(c); continue; }
    const n = { titre, niveau: s.niveau, chemins: [...s.chemins] };
    vues.set(k, n); sortie.push(n);
  }
  return sortie;
}

const parNom = (a: NoteArbre, b: NoteArbre) => a.nom.localeCompare(b.nom, 'fr', { numeric: true });
function cleDate(d: string | null): string {
  const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(d ?? '');
  if (m) return `${m[3]}-${m[2]}-${m[1]}`;
  return /^\d{4}-\d{2}-\d{2}/.test(d ?? '') ? (d as string).slice(0, 10) : '9999';
}
function parSeance(a: NoteArbre, b: NoteArbre): number {
  const sa = /^\d+$/.test(a.seance ?? '') ? Number(a.seance) : Infinity, sb = /^\d+$/.test(b.seance ?? '') ? Number(b.seance) : Infinity;
  return (sa === sb ? 0 : sa < sb ? -1 : 1) || cleDate(a.date).localeCompare(cleDate(b.date)) || parNom(a, b);
}
/** Les notes qui ont un ordre choisi à la main d'abord (propriété ordre), les autres ensuite dans l'ordre par défaut. */
function trier(notes: NoteArbre[], defaut: (a: NoteArbre, b: NoteArbre) => number): NoteArbre[] {
  const o = (n: NoteArbre) => (typeof n.ordre === 'number' && Number.isFinite(n.ordre) ? n.ordre : null);
  return [...notes].sort((a, b) => {
    const oa = o(a), ob = o(b);
    if (oa !== null && ob !== null) return oa - ob || defaut(a, b);
    if (oa !== null) return -1;
    if (ob !== null) return 1;
    return defaut(a, b);
  });
}

/** Range les notes dans les sections : le choix à la main (valeur de `prop`) d'abord, sinon le lien de la note générée.
 *  Une valeur à la main inconnue des sections crée sa section ; HORS envoie la note au reste. */
function repartir(sections: Section[], notes: NoteArbre[], prop: 'section' | 'theme', garderLiens: (n: NoteArbre) => boolean = () => true) {
  const blocs = sections.map(s => ({ ...s, k: cle(s.titre), notes: [] as NoteArbre[], aLaMain: [] as NoteArbre[] }));
  const parCle = new Map(blocs.map(b => [b.k, b]));
  const parChemin = new Map<string, typeof blocs[number]>();
  for (const b of blocs) for (const c of b.chemins) if (!parChemin.has(c)) parChemin.set(c, b);
  const reste: NoteArbre[] = [];
  for (const n of notes) {
    const choix = (n[prop] ?? '').trim();
    if (choix === HORS) { reste.push(n); continue; }
    if (choix) {
      let b = parCle.get(cle(choix));
      if (!b) { b = { titre: choix, niveau: 2, chemins: [], k: cle(choix), notes: [], aLaMain: [] }; blocs.push(b); parCle.set(b.k, b); }
      b.notes.push(n); continue;
    }
    const b = garderLiens(n) ? parChemin.get(n.chemin) : undefined;
    if (b) b.notes.push(n); else reste.push(n);
  }
  return { blocs, reste };
}

/** Vue Moodle : les sections telles qu'elles sont sur Moodle (titres complets avec leur date, une branche par section,
 *  même vide), dans leur ordre, puis les notes hors des sections. Un choix à la main écrit sans la date reste reconnu. */
export function arbreMoodle(sections: Section[], notes: NoteArbre[]): Branche[] {
  const exacts = new Set(sections.map(s => cle(s.titre)));
  const corrigees = notes.map(n => {
    const choix = (n.section ?? '').trim();
    if (!choix || choix === HORS || exacts.has(cle(choix))) return n;
    const s = sections.find(x => cle(sansDate(x.titre)) === cle(choix));
    return s ? { ...n, section: s.titre } : n;
  });
  const { blocs, reste } = repartir(sections.map(s => ({ ...s, chemins: [...s.chemins] })), corrigees, 'section');
  const ordreLiens = (b: { chemins: string[] }) => (x: NoteArbre, y: NoteArbre) => {
    const ix = b.chemins.indexOf(x.chemin), iy = b.chemins.indexOf(y.chemin);
    return (ix < 0 ? 1e9 : ix) - (iy < 0 ? 1e9 : iy) || parNom(x, y);
  };
  const branches: Branche[] = blocs.map(b => ({ cle: 'section:' + b.k, titre: b.titre, niveau: b.niveau, notes: trier(b.notes, ordreLiens(b)),
    genre: 'section' as const, depot: { section: b.titre } }));
  if (reste.length) branches.push({ cle: 'reste:hors-moodle', titre: 'Hors Moodle', niveau: 2, notes: trier(reste, parNom), genre: 'reste', depot: { section: HORS } });
  return branches;
}

const BAS: { tag: Tag | null; titre: string }[] = [
  { tag: 'exercice', titre: 'Exercices' }, { tag: 'annexe', titre: 'Annexes' }, { tag: 'quiz', titre: 'Quiz' },
  { tag: 'syllabus', titre: 'Syllabus' }, { tag: 'squelette', titre: 'Squelettes' }, { tag: null, titre: 'Sans tag' },
];

/** Vue Cours : un dossier par thème — les parties du plan du cours (« Plan — <cours> ») s'il existe, sinon les sections
 *  de Moodle sans date, plus les thèmes ajoutés à la main — avec les notes « cours » dedans ; puis les cours non classés ;
 *  puis, en bas, une branche par tag (exercices, annexes, quiz, syllabus, squelettes, sans tag ; vides omises, sauf Exercices
 *  et Syllabus pour pouvoir y déposer une note). Déposer une note dans un thème en fait un cours de ce thème. */
export function arbreCours(notes: NoteArbre[], plan: Section[] | null, moodle: Section[] | null = null, themesPerso: string[] = []): Branche[] {
  const base = plan && plan.length ? plan.map(s => ({ ...s, chemins: [...s.chemins] })) : sectionsSansDate(moodle ?? []);
  const connus = new Set(base.map(s => cle(s.titre)));
  for (const t of themesPerso) if (t.trim() && !connus.has(cle(t))) { connus.add(cle(t)); base.push({ titre: t.trim(), niveau: 2, chemins: [] }); }
  const cours = notes.filter(n => n.nature === 'cours');
  const { blocs, reste } = repartir(base, cours, 'theme');
  const branches: Branche[] = blocs.map(b => ({ cle: 'theme:' + b.k, titre: b.titre, niveau: b.niveau, notes: trier(b.notes, parSeance),
    genre: 'theme' as const, depot: { theme: b.titre, nature: 'cours' } }));
  if (reste.length || !branches.length) branches.push({ cle: 'reste:non-classes', titre: 'Cours non classés', niveau: 2, notes: trier(reste, parSeance),
    genre: 'reste', depot: { theme: HORS, nature: 'cours' } });
  for (const b of BAS) {
    const ns = trier(notes.filter(n => n.nature === b.tag), parSeance);
    if (ns.length || b.tag === 'exercice' || b.tag === 'syllabus')
      branches.push({ cle: 'tag:' + (b.tag ?? 'aucun'), titre: b.titre, niveau: 2, notes: ns, genre: 'tag', depot: { nature: b.tag } });
  }
  return branches;
}

/** Ordre des notes d'une branche après un dépôt : `deplacee` est mise juste avant `avant` (à la fin si null ou absente). */
export function reordonner(chemins: string[], deplacee: string, avant: string | null): string[] {
  const sans = chemins.filter(c => c !== deplacee);
  const i = avant !== null && avant !== deplacee ? sans.indexOf(avant) : -1;
  if (i < 0) return [...sans, deplacee];
  return [...sans.slice(0, i), deplacee, ...sans.slice(i)];
}

const sansEchappement = (t: string) => t.replace(/\\(.)/g, '$1').trim();

/** Lit le texte de la note « Moodle — <cours> » : pour chaque section, les documents que Moodle y liste, dans l'ordre.
 *  « - [x] Nom → [[note]] · placée » : dans le vault ; « - [ ] Nom · reçue… » : convertie, pas placée ; « - [ ] Nom » : à
 *  envoyer ; « - [ ] *Nom* — quiz » : rien à convertir (quiz, forum, devoir). Les sous-lignes (fichiers d'un dossier) sont ignorées. */
export function elementsMoodle(texte: string): SectionMoodle[] {
  const sections: SectionMoodle[] = []; let courante: SectionMoodle | null = null; let dansEntete = false;
  const lignes = texte.split(/\r?\n/);
  for (let i = 0; i < lignes.length; i++) {
    const l = lignes[i];
    if (i === 0 && l.trim() === '---') { dansEntete = true; continue; }
    if (dansEntete) { if (l.trim() === '---') dansEntete = false; continue; }
    const t = /^(#{2,3})\s+(.*?)\s*$/.exec(l);
    if (t) { courante = HORS_STRUCTURE.test(t[2]) ? null : { titre: t[2], niveau: t[1].length, elements: [] }; if (courante) sections.push(courante); continue; }
    if (/^#\s/.test(l)) { courante = null; continue; }
    const m = /^- \[( |x|X)\] (.+)$/.exec(l);
    if (!m || !courante) continue;
    const reste = m[2];
    const lien = /^(.*?) → \[\[([^\]|]+)(?:\\?\|[^\]]*)?\]\]/.exec(reste);
    if (lien) { courante.elements.push({ nom: sansEchappement(lien[1]), lien: lien[2].trim(), etat: 'placee', genre: null }); continue; }
    const autre = /^\*(.+?)\* — ([^,]+)/.exec(reste);
    if (autre) { courante.elements.push({ nom: sansEchappement(autre[1]), lien: null, etat: 'autre', genre: autre[2].trim() }); continue; }
    const nom = sansEchappement(reste.split(' · ')[0]);
    courante.elements.push({ nom, lien: null, etat: / · reçue/.test(reste) ? 'recue' : 'a_envoyer', genre: null });
  }
  // Numéro et adresse de chaque document : index caché de la note (dans l'ordre), à défaut la rubrique « À envoyer ».
  const index = indexMoodle(texte), aEnvoyer = adressesAEnvoyer(texte), files = new Map<string, { cmid: string; url: string | null }[]>();
  for (const x of index) { const k = cle(x.nom); if (!files.has(k)) files.set(k, []); (files.get(k) as { cmid: string; url: string | null }[]).push(x); }
  for (const s of sections) for (const e of s.elements) {
    const x = files.get(cle(e.nom))?.shift();
    const url = x?.url ?? aEnvoyer.get(e.nom) ?? null;
    e.cmid = x?.cmid ?? numeroMoodle(url); e.url = url;
  }
  return sections;
}

/** Vue Moodle complète : comme arbreMoodle, et chaque section liste tout ce que Moodle y contient, dans l'ordre de Moodle —
 *  les notes du vault et, entre elles, les documents pas encore dans le vault. `chemins` : lien d'un élément → chemin de note.
 *  Les notes rangées à la main dans la section viennent à la suite ; si un ordre à la main existe, les notes passent d'abord. */
/** Clé d'un document Moodle : son numéro (cmid), sinon son nom. */
export function cleElement(e: ElementMoodle): string {
  return (e.cmid ?? '').trim() || e.nom;
}

export function arbreMoodleComplet(sections: SectionMoodle[], chemins: Map<string, string>, notes: NoteArbre[], urls: Map<string, string> = new Map()): Branche[] {
  // Une note qui porte le numéro Moodle d'un document (propriété moodle) tient la place de ce document, même sans lien.
  const parNumero = new Map<string, string>();
  for (const n of notes) { const m = (n.moodle ?? '').trim(); if (m && !parNumero.has(m)) parNumero.set(m, n.chemin); }
  const numero = (e: ElementMoodle) => e.cmid ?? numeroMoodle(urls.get(e.nom));
  const noteDe = (e: ElementMoodle): string | undefined => {
    const parLien = e.lien ? chemins.get(e.lien) : undefined;
    if (parLien) return parLien;
    const num = numero(e);
    return num ? parNumero.get(num) : undefined;
  };
  const simples: Section[] = sections.map(s => ({ titre: s.titre, niveau: s.niveau, chemins: s.elements.flatMap(e => { const c = noteDe(e); return c ? [c] : []; }) }));
  // la place tenue par numéro passe avant un rangement à la main ailleurs : la note va dans la section du document
  const tenues = new Set(sections.flatMap(s => s.elements.filter(e => !(e.lien && chemins.get(e.lien))).map(noteDe).filter((c): c is string => !!c)));
  const branches = arbreMoodle(simples, notes.map(n => (tenues.has(n.chemin) ? { ...n, section: null } : n)));
  const parCle = new Map(sections.map(s => [cle(s.titre), s]));
  for (const b of branches) {
    const s = b.genre === 'section' ? parCle.get(b.cle.slice('section:'.length)) : undefined;
    if (!s) continue;
    const absents: Ligne[] = [], dedans = new Map(b.notes.map(n => [n.chemin, n])), lignes: Ligne[] = [], posees = new Set<string>();
    const aLaMain = b.notes.some(n => typeof n.ordre === 'number');
    const clePar = new Map<string, string>();
    for (const e of s.elements) { const c = noteDe(e); if (c && !clePar.has(c)) clePar.set(c, cleElement(e)); }
    const ligneNote = (n: NoteArbre): Ligne => (clePar.has(n.chemin) ? { note: n, cle: clePar.get(n.chemin) } : { note: n });
    for (const e of s.elements) {
      const c = noteDe(e);
      if (c) { const n = dedans.get(c); if (n && !aLaMain && !posees.has(c)) { posees.add(c); lignes.push(ligneNote(n)); } continue; }
      const url = e.url ?? urls.get(e.nom) ?? null;
      const a: Ligne = { absent: { nom: e.nom, etat: e.etat === 'placee' ? 'recue' : e.etat, genre: e.genre, url, cmid: numero(e) }, cle: cleElement(e) };
      (aLaMain ? absents : lignes).push(a);
    }
    b.lignes = aLaMain ? [...b.notes.map(ligneNote), ...absents] : [...lignes, ...b.notes.filter(n => !posees.has(n.chemin)).map(ligneNote)];
  }
  return branches;
}

/** Numéro Moodle d'un document, lu dans son adresse (« …/view.php?id=2232391 » → « 2232391 »), sinon null. */
export function numeroMoodle(url: string | null | undefined): string | null {
  const m = /[?&]id=(\d{1,12})(?:&|#|$)/.exec(url ?? '');
  return m ? m[1] : null;
}

/** Adresses Moodle des documents à envoyer, lues dans la rubrique « À envoyer » de la note « Moodle — <cours> »
 *  (« - [ ] [Nom](adresse) — section, type ») : nom du document → adresse (http ou https seulement). */
export function adressesAEnvoyer(texte: string): Map<string, string> {
  const urls = new Map<string, string>(); let dedans = false;
  for (const l of texte.split(/\r?\n/)) {
    const t = /^#{1,6}\s+(.*?)\s*$/.exec(l);
    if (t) { dedans = /^à envoyer/i.test(t[1]); continue; }
    const m = dedans ? /^- \[ \] \[(.+?)\]\((https?:\/\/[^\s)]+)\)/.exec(l) : null;
    if (m && !urls.has(sansEchappement(m[1]))) urls.set(sansEchappement(m[1]), m[2]);
  }
  return urls;
}

/** Index caché de la note « Moodle — <cours> » (bloc « %%moodle-index … %% », une ligne « numéro⇥adresse⇥nom » par
 *  ressource, dans l'ordre des sections). Vide si la note n'en a pas (note d'une version antérieure). */
export function indexMoodle(texte: string): { cmid: string; url: string | null; nom: string }[] {
  const m = /^%%moodle-index\r?\n([\s\S]*?)^%%\s*$/m.exec(texte);
  if (!m) return [];
  return m[1].split(/\r?\n/).flatMap(l => {
    const [cmid, url, ...nom] = l.split('\t');
    return /^\d{1,12}$/.test(cmid ?? '') && nom.length ? [{ cmid, url: /^https?:\/\//.test(url ?? '') ? url : null, nom: nom.join(' ').trim() }] : [];
  });
}

export interface Correspondance { cmid: string; document: string; section: string; chemin: string; note: string; score: number }
const MOTS_VIDES = new Set(['les', 'des', 'une', 'aux', 'sur', 'par', 'pour', 'avec', 'dans', 'the', 'and', 'for', 'pdf', 'doc', 'docx', 'pptx', 'copie', 'final', 'version']);
const SYNONYMES: Record<string, string> = { correction: 'solution', corrige: 'solution', corrigee: 'solution', reponse: 'solution', enonce: 'donnee', data: 'donnee' };
/** Mots utiles d'un nom : sans accents ni casse, mots de 3 lettres et plus (les nombres sont gardés, « 07 » = « 7 »),
 *  mots vides retirés, « s » final retiré, correction / corrigé = solution, énoncé = donnée. */
function motsUtiles(nom: string): Set<string> {
  const mots = cle(nom).split(/[^a-z0-9]+/).filter(Boolean).map(m => (/^\d+$/.test(m) ? String(Number(m)) : m));
  return new Set(mots.filter(m => /^\d+$/.test(m) || (m.length >= 3 && !MOTS_VIDES.has(m)))
    .map(m => (/^\d+$/.test(m) ? m : m.length > 3 ? m.replace(/s$/, '') : m)).map(m => SYNONYMES[m] ?? m));
}

/** Propose, pour les documents manquants de la vue Moodle, la note « Hors Moodle » dont le nom ressemble le plus.
 *  Ressemblance = part de mots communs (2 × communs / total des deux noms), au moins `seuil` et au moins 2 mots communs
 *  (1 seul si le nom du document n'en a qu'un). Un document dont les deux meilleures notes sont à égalité sous des noms
 *  différents n'est pas proposé (deux copies de même nom : la première) ; une note n'est proposée que pour un document,
 *  celui qui lui ressemble le plus. Rien n'est écrit : ce sont des propositions à valider. */
export function proposerCorrespondances(branches: Branche[], seuil = 0.6): Correspondance[] {
  const hors = branches.find(b => b.cle === 'reste:hors-moodle')?.notes ?? [];
  const notes = hors.map(n => ({ n, mots: motsUtiles(n.nom) })).filter(x => x.mots.size);
  const paires: (Correspondance & { rang: number })[] = []; let rang = 0;
  for (const b of branches) for (const l of b.lignes ?? []) {
    if (!('absent' in l) || !l.absent.cmid) continue;
    const md = motsUtiles(l.absent.nom); rang++;
    if (!md.size) continue;
    const scores = notes.map(x => {
      const communs = [...md].filter(m => x.mots.has(m)).length;
      return { x, communs, score: (2 * communs) / (md.size + x.mots.size) };
    }).filter(r => r.score >= seuil && r.communs >= Math.min(2, md.size)).sort((a, c) => c.score - a.score);
    if (!scores.length) continue;
    if (scores.length > 1 && scores[0].score - scores[1].score < 1e-9 && cle(scores[0].x.n.nom) !== cle(scores[1].x.n.nom)) continue;
    for (const r of scores)
      paires.push({ cmid: l.absent.cmid, document: l.absent.nom, section: b.titre, chemin: r.x.n.chemin, note: r.x.n.nom, score: Math.round(r.score * 100) / 100, rang });
  }
  const notesPrises = new Set<string>(), docsPris = new Set<string>(), sortie: (Correspondance & { rang: number })[] = [];
  for (const c of [...paires].sort((a, b) => b.score - a.score || a.rang - b.rang)) {
    if (notesPrises.has(c.chemin) || docsPris.has(c.cmid)) continue;
    notesPrises.add(c.chemin); docsPris.add(c.cmid); sortie.push(c);
  }
  return sortie.sort((a, b) => a.rang - b.rang).map(({ rang: _r, ...c }) => c);
}

/** Thèmes du cours tirés du plan de la matière : un thème par chapitre (niveau 1, non supprimé), avec les notes de ses
 *  sous-parties ; `resoudre` donne le chemin d'une note depuis son nom (null : note absente). */
export function sectionsDuPlan(p: PlanMatiere, resoudre: (nom: string) => string | null): Section[] {
  const sortie: Section[] = []; let courante: Section | null = null; let supprime = false;
  for (const x of p.parties) {
    if (x.niveau === 1) { supprime = x.etat === 'supprime'; courante = supprime ? null : { titre: x.titre, niveau: 2, chemins: [] }; if (courante) sortie.push(courante); }
    if (!courante || supprime || x.etat === 'supprime') continue;
    for (const n of x.notes) { const c = resoudre(n); if (c && !courante.chemins.includes(c)) courante.chemins.push(c); }
  }
  return sortie;
}

// ───────── cours d'une note : un seul nom par cours ─────────
// Les notes écrivent le cours de plusieurs façons (« Contrôle stratégique », « MAS1_Contrôle-Stratégique »,
// « Contrôle stratégique (MCCF 2026-2027, Prof. D. Oyon) ») : on les ramène au dossier du cours à la racine du coffre.

/** Dossiers à la racine qui ne sont pas des cours. */
export const DOSSIERS_HORS_COURS = ['smartexplorer', 'vault concepts', 'atlas synaptique', 'archiver', 'templates', 'modèles'];

const VIDES = new Set(['mas1', 'de', 'la', 'le', 'les', 'du', 'des', 'et', 'for', 'the', 'of', 'and', 'cours', 'course', 'a', 'l', 'd', 'prof', 'mccf']);

/** Mots significatifs d'un nom de cours (sans accents, sans petits mots, sans nombres) — même règle que le relais. */
export function motsCours(t: string): Set<string> {
  const s = t.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase();
  return new Set(s.split(/[^a-z0-9]+/).filter(m => m.length > 1 && !VIDES.has(m) && !/^\d+$/.test(m)));
}

/** Les dossiers de cours parmi les dossiers à la racine du coffre. */
export function dossiersDeCours(racine: string[]): string[] {
  return racine.filter(d => d && !/^[.(_]/.test(d) && !DOSSIERS_HORS_COURS.includes(d.toLowerCase()));
}

/** Dossier de cours qui correspond à une valeur de la propriété « cours », sinon la valeur telle quelle.
 *  Correspondance : même nom, ou tous les mots de l'un contenus dans l'autre ; à égalité, le plus de mots communs. */
export function rattacherCours(valeur: string, dossiers: string[]): string {
  if (dossiers.includes(valeur)) return valeur;
  const v = motsCours(valeur);
  if (!v.size) return valeur;
  let meilleur: string | null = null, score = 0;
  for (const d of dossiers) {
    const m = motsCours(d);
    if (!m.size) continue;
    const communs = [...v].filter(x => m.has(x)).length;
    if ((communs === v.size || communs === m.size) && communs > score) { meilleur = d; score = communs; }
  }
  return meilleur ?? valeur;
}

/** Cours d'une note : sa propriété « cours » ramenée au dossier du cours, sinon le dossier de cours où elle se trouve. */
export function coursDeNote(chemin: string, valeur: string | null, dossiers: string[]): string | null {
  if (valeur) return rattacherCours(valeur, dossiers);
  const haut = chemin.includes('/') ? chemin.split('/')[0] : null;
  return haut && dossiers.includes(haut) ? haut : null;
}
