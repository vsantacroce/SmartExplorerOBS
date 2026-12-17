import { test } from 'node:test';
import assert from 'node:assert/strict';
import { tagNature, sansDate, sectionsDepuisNote, sectionsSansDate, arbreMoodle, arbreCours, reordonner, elementsMoodle, arbreMoodleComplet, adressesAEnvoyer, numeroMoodle, indexMoodle, proposerCorrespondances, HORS, NoteArbre } from '../src/core/arbre';

const n = (chemin: string, nature: string | null, plus: Partial<NoteArbre> = {}): NoteArbre =>
  ({ chemin, nom: chemin.replace(/\.md$/, ''), nature: tagNature(nature), seance: null, date: null, ...plus });
const vue = (bs: { titre: string; notes: NoteArbre[] }[]) => bs.map(b => [b.titre, b.notes.map(x => x.chemin)]);

test('arbre : tags canoniques et anciennes natures', () => {
  assert.deepEqual(['Cours', 'cas', 'corrige', 'lecture', 'autre', '"quiz"', 'roman', '', null].map(tagNature),
    ['cours', 'exercice', 'exercice', 'annexe', 'annexe', 'quiz', null, null, null]);
});

test('arbre : titres sans la date du début', () => {
  assert.deepEqual(['Mardi 15 septembre 2026 : Introduction', 'Mardi 3 novembre 2026 : Analyse et contrôle de la performance financière',
    '1er décembre : Révision', '15.09.2026 - Intro', 'Généralités', 'Mardi 15 septembre 2026', 'Mai 68 : contexte', '2. Coûts : méthode'].map(sansDate),
    ['Introduction', 'Analyse et contrôle de la performance financière', 'Révision', 'Intro', 'Généralités', 'Mardi 15 septembre 2026', 'Mai 68 : contexte', '2. Coûts : méthode']);
});

test('arbre : sections d\'une note Moodle, rubriques de service écartées, mêmes titres réunis sans date', () => {
  const s = sectionsDepuisNote(
    [{ titre: 'Moodle — X', niveau: 1, ligne: 6 }, { titre: 'À envoyer', niveau: 2, ligne: 10 }, { titre: 'Généralités', niveau: 2, ligne: 20 },
     { titre: 'Séance 1', niveau: 2, ligne: 30 }, { titre: 'Changements depuis la dernière carte (01.12.2026)', niveau: 2, ligne: 50 }],
    [{ chemin: 'a.md', ligne: 12 }, { chemin: 'b.md', ligne: 32 }, { chemin: 'c.md', ligne: 31 }, { chemin: 'b.md', ligne: 33 }, { chemin: 'z.md', ligne: 52 }, { chemin: 'y.md', ligne: 2 }]);
  assert.deepEqual(s, [{ titre: 'Généralités', niveau: 2, chemins: [] }, { titre: 'Séance 1', niveau: 2, chemins: ['c.md', 'b.md'] }]);
  assert.deepEqual(sectionsSansDate([{ titre: 'Mardi 6 octobre 2026 : Info', niveau: 2, chemins: ['a.md'] }, { titre: 'Autre', niveau: 2, chemins: [] },
    { titre: 'Mardi 13 octobre 2026 : info', niveau: 2, chemins: ['b.md', 'a.md'] }]),
    [{ titre: 'Info', niveau: 2, chemins: ['a.md', 'b.md'] }, { titre: 'Autre', niveau: 2, chemins: [] }]);
});

test('arbre : vue Moodle — structure de Moodle telle quelle (dates, sections séparées), choix à la main, ordre, chaque note une fois', () => {
  const notes = [n('b.md', 'cours'), n('a.md', 'exercice'), n('x10.md', null), n('x2.md', 'cours'), n('d.md', 'cours', { section: 'Suite' }),
    n('e.md', 'cours', { section: HORS }), n('f.md', null, { section: 'Nouvelle' }), n('g.md', null, { section: 'mardi 8 septembre 2026 : suite' })];
  const a = arbreMoodle([{ titre: 'Mardi 1 septembre 2026 : Intro', niveau: 2, chemins: ['b.md', 'absente.md', 'd.md', 'e.md'] }, { titre: 'Vide', niveau: 2, chemins: [] },
    { titre: 'Mardi 8 septembre 2026 : Suite', niveau: 2, chemins: ['a.md', 'b.md'] }, { titre: 'Mardi 15 septembre 2026 : Suite', niveau: 2, chemins: [] }], notes);
  assert.deepEqual(vue(a), [['Mardi 1 septembre 2026 : Intro', ['b.md']], ['Vide', []], ['Mardi 8 septembre 2026 : Suite', ['a.md', 'd.md', 'g.md']],
    ['Mardi 15 septembre 2026 : Suite', []], ['Nouvelle', ['f.md']], ['Hors Moodle', ['e.md', 'x2.md', 'x10.md']]]);
  assert.equal(a.flatMap(b => b.notes).length, notes.length);
  assert.deepEqual(a.map(b => b.depot), [{ section: 'Mardi 1 septembre 2026 : Intro' }, { section: 'Vide' }, { section: 'Mardi 8 septembre 2026 : Suite' },
    { section: 'Mardi 15 septembre 2026 : Suite' }, { section: 'Nouvelle' }, { section: HORS }]);
  const o = arbreMoodle([{ titre: 'S', niveau: 2, chemins: ['p.md', 'q.md', 'r.md'] }], [n('p.md', null), n('q.md', null, { ordre: 2 }), n('r.md', null, { ordre: 1 })]);
  assert.deepEqual(vue(o), [['S', ['r.md', 'q.md', 'p.md']]]);
  assert.equal(arbreMoodle([], []).length, 0);
});

test('arbre : vue Cours — thèmes = sections Moodle sans date sans plan, thèmes ajoutés, dépôts, branches du bas', () => {
  const notes = [n('c3.md', 'cours', { seance: '3' }), n('ex.md', 'exercice'), n('syl.md', 'syllabus'), n('c1.md', 'cours', { seance: '1' }), n('cas.md', 'cas'),
    n('libre.md', 'cours'), n('choisi.md', 'cours', { theme: 'Mon thème' }), n('force.md', 'cours', { theme: 'Intro' }), n('sorti.md', 'cours', { theme: HORS }),
    n('sq.md', 'squelette'), n('rien.md', null), n('art.md', 'article')];
  const moodle = [{ titre: 'Mardi 1 septembre 2026 : Intro', niveau: 2, chemins: ['c1.md', 'ex.md', 'sorti.md'] }, { titre: 'Mardi 8 septembre 2026 : Intro', niveau: 2, chemins: ['c3.md'] },
    { titre: 'Mardi 15 septembre 2026 : Coûts', niveau: 2, chemins: [] }];
  const a = arbreCours(notes, null, moodle, ['Mon thème', 'intro', 'Vide perso']);
  assert.deepEqual(vue(a), [['Intro', ['c1.md', 'c3.md', 'force.md']], ['Coûts', []], ['Mon thème', ['choisi.md']], ['Vide perso', []],
    ['Cours non classés', ['libre.md', 'sorti.md']], ['Exercices', ['cas.md', 'ex.md']], ['Annexes', ['art.md']],
    ['Syllabus', ['syl.md']], ['Squelettes', ['sq.md']], ['Sans tag', ['rien.md']]]);
  assert.equal(a.flatMap(b => b.notes).length, notes.length);
  assert.deepEqual([a[0].depot, a[4].depot, a[5].depot, a[9].depot],
    [{ theme: 'Intro', nature: 'cours' }, { theme: HORS, nature: 'cours' }, { nature: 'exercice' }, { nature: null }]);
  assert.deepEqual(vue(arbreCours([], null)), [['Cours non classés', []], ['Exercices', []], ['Syllabus', []]]);
});

test('arbre : vue Cours avec plan — parties du plan (niveaux gardés), le plan passe avant Moodle', () => {
  const notes = [n('c1.md', 'cours'), n('c2.md', 'cours'), n('c9.md', 'cours'), n('ex.md', 'exercice')];
  const plan = [{ titre: '1. Introduction', niveau: 2, chemins: ['c1.md', 'ex.md'] }, { titre: '1.1 Contrôle', niveau: 3, chemins: ['c2.md'] }, { titre: '2. Suite', niveau: 2, chemins: [] }];
  const a = arbreCours(notes, plan, [{ titre: 'Moodle', niveau: 2, chemins: ['c9.md'] }]);
  assert.deepEqual(a.map(b => [b.titre, b.niveau, b.notes.map(x => x.chemin)]), [
    ['1. Introduction', 2, ['c1.md']], ['1.1 Contrôle', 3, ['c2.md']], ['2. Suite', 2, []], ['Cours non classés', 2, ['c9.md']], ['Exercices', 2, ['ex.md']], ['Syllabus', 2, []]]);
  assert.equal(a.flatMap(b => b.notes).length, notes.length);
});

test('arbre : réordonner', () => {
  assert.deepEqual(reordonner(['a', 'b', 'c'], 'c', 'a'), ['c', 'a', 'b']);
  assert.deepEqual(reordonner(['a', 'b', 'c'], 'a', null), ['b', 'c', 'a']);
  assert.deepEqual(reordonner(['a', 'b'], 'x', 'b'), ['a', 'x', 'b']);
  assert.deepEqual(reordonner(['a', 'b'], 'a', 'a'), ['b', 'a']);
  assert.deepEqual(reordonner(['a', 'b'], 'x', 'absente'), ['a', 'b', 'x']);
});

const NOTE_MOODLE = `---
type: carte-moodle
cours: "X"
---
# Moodle — X

> 6 ressources

## À envoyer
- [ ] [Cas A](https://m/mod/resource/view.php?id=41) — Topic 1, PDF/Fichier

## Topic 1
- [ ] *Quiz 4 : ACS post* — quiz, ouvert le 01.10.2026
- [x] Slides 1 → [[SmartExplorer/Slides 1|Slides 1]] · placée le 23.11.2026
- [ ] Cas A
- [ ] Reçu\\_B · reçue, pas encore placée
- [x] Dossier → [[Copie]] · copie dans le vault
  - [x] fichier du dossier
## Topic 2
Rien pour l'instant.

## Changements depuis la dernière carte (01.12.2026)
- Aucun
`;

test('arbre : lecture de la note Moodle — tout ce que Moodle liste, dans l\'ordre', () => {
  const sansNumero = (ss: ReturnType<typeof elementsMoodle>) => ss.map(x => ({ ...x, elements: x.elements.map(({ cmid, url, ...e }) => e) }));
  assert.deepEqual(sansNumero(elementsMoodle(NOTE_MOODLE)), [
    { titre: 'Topic 1', niveau: 2, elements: [
      { nom: 'Quiz 4 : ACS post', lien: null, etat: 'autre', genre: 'quiz' }, { nom: 'Slides 1', lien: 'SmartExplorer/Slides 1', etat: 'placee', genre: null },
      { nom: 'Cas A', lien: null, etat: 'a_envoyer', genre: null }, { nom: 'Reçu_B', lien: null, etat: 'recue', genre: null },
      { nom: 'Dossier', lien: 'Copie', etat: 'placee', genre: null }] },
    { titre: 'Topic 2', niveau: 2, elements: [] }]);
  assert.deepEqual(elementsMoodle(NOTE_MOODLE.replace(/\n/g, '\r\n')).map(s => s.elements.length), [5, 0]);
});

test('arbre : vue Moodle complète — notes et documents absents dans l\'ordre de Moodle, notes ajoutées à la main à la suite', () => {
  const sections = elementsMoodle(NOTE_MOODLE);
  const chemins = new Map([['SmartExplorer/Slides 1', 'SmartExplorer/Slides 1.md'], ['Copie', 'Copie.md']]);
  const notes = [n('SmartExplorer/Slides 1.md', 'cours'), n('Copie.md', null), n('main.md', null, { section: 'Topic 1' }), n('seule.md', null)];
  const a = arbreMoodleComplet(sections, chemins, notes);
  const lire = (b: typeof a[number]) => (b.lignes ?? []).map(l => 'note' in l ? 'N:' + l.note.chemin : l.absent.etat + ':' + l.absent.nom);
  assert.deepEqual(vue(a).map(x => x[0]), ['Topic 1', 'Topic 2', 'Hors Moodle']);
  assert.deepEqual(lire(a[0]), ['autre:Quiz 4 : ACS post', 'N:SmartExplorer/Slides 1.md', 'a_envoyer:Cas A', 'recue:Reçu_B', 'N:Copie.md', 'N:main.md']);
  assert.deepEqual(lire(a[1]), []);
  assert.equal(a[2].lignes, undefined);
  assert.equal(a.flatMap(b => b.notes).length, notes.length);
  // un ordre choisi à la main : les notes d'abord, dans cet ordre, puis les documents absents
  const o = arbreMoodleComplet(sections, chemins, [n('SmartExplorer/Slides 1.md', 'cours', { ordre: 2 }), n('Copie.md', null, { ordre: 1 })]);
  assert.deepEqual(lire(o[0]), ['N:Copie.md', 'N:SmartExplorer/Slides 1.md', 'autre:Quiz 4 : ACS post', 'a_envoyer:Cas A', 'recue:Reçu_B']);
  // une note liée par Moodle mais sortie de la section à la main n'y est plus, et le document n'est pas montré comme absent
  const s = arbreMoodleComplet(sections, chemins, [n('Copie.md', null, { section: HORS })]);
  assert.deepEqual(lire(s[0]), ['autre:Quiz 4 : ACS post', 'a_envoyer:Cas A', 'recue:Reçu_B']);
});

test('arbre : adresses Moodle des documents à envoyer, posées sur les documents absents', () => {
  const urls = adressesAEnvoyer(NOTE_MOODLE + '\n## À envoyer\n- [ ] [Pas http](javascript:alert(1)) — x\n');
  assert.deepEqual([...urls], [['Cas A', 'https://m/mod/resource/view.php?id=41']]);
  const a = arbreMoodleComplet(elementsMoodle(NOTE_MOODLE), new Map(), [], urls);
  assert.deepEqual((a[0].lignes ?? []).map(l => l.cle), elementsMoodle(NOTE_MOODLE)[0].elements.map(e => (e.cmid ?? '').trim() || e.nom));
  assert.deepEqual((a[0].lignes ?? []).map(l => 'absent' in l ? [l.absent.nom, l.absent.url] : null),
    [['Quiz 4 : ACS post', null], ['Slides 1', null], ['Cas A', 'https://m/mod/resource/view.php?id=41'], ['Reçu_B', null], ['Dossier', null]]);
});

test('arbre : une note déposée sur un document manquant prend sa place (propriété moodle = numéro du document)', () => {
  assert.deepEqual(['https://m/mod/resource/view.php?id=41', 'https://m/x?a=1&id=7#h', 'https://m/x?idx=3', null].map(numeroMoodle), ['41', '7', null, null]);
  const sections = elementsMoodle(NOTE_MOODLE), urls = adressesAEnvoyer(NOTE_MOODLE);
  const lire = (b: { lignes?: any[] }) => (b.lignes ?? []).map(l => 'note' in l ? 'N:' + l.note.chemin : l.absent.etat + ':' + l.absent.nom);
  const avant = arbreMoodleComplet(sections, new Map(), [n('mon cas.md', null)], urls);
  assert.deepEqual(lire(avant[0]), ['autre:Quiz 4 : ACS post', 'recue:Slides 1', 'a_envoyer:Cas A', 'recue:Reçu_B', 'recue:Dossier']);
  assert.equal((avant[0].lignes ?? []).map(l => 'absent' in l ? l.absent.cmid : null)[2], '41');
  assert.deepEqual([avant[0].notes.length, avant[0].lignes?.length], [0, 5]);
  // après le dépôt : même nombre de lignes, une note de plus → « 1/5 » ; la note n'est plus dans Hors Moodle
  const apres = arbreMoodleComplet(sections, new Map(), [n('mon cas.md', null, { moodle: '41', section: 'Topic 2' }), n('autre.md', null)], urls);
  assert.deepEqual(lire(apres[0]), ['autre:Quiz 4 : ACS post', 'recue:Slides 1', 'N:mon cas.md', 'recue:Reçu_B', 'recue:Dossier']);
  assert.equal((apres[0].lignes ?? [])[2].cle, '41');                   // la note qui tient la place du document porte sa clé
  assert.deepEqual([apres[0].notes.length, apres[0].lignes?.length], [1, 5]);
  assert.deepEqual(vue(apres).filter(x => x[0] !== 'Topic 1'), [['Topic 2', []], ['Hors Moodle', ['autre.md']]]);
});

test('arbre : index caché — chaque ligne (quiz, reçu, à envoyer) a son numéro et son adresse, même avec deux noms identiques', () => {
  const note = NOTE_MOODLE + '\n## Topic 3\n- [ ] Cas A\n\n%%moodle-index\n30\thttps://m/mod/quiz/view.php?id=30\tQuiz 4 : ACS post\n31\thttps://m/r?id=31\tSlides 1\n'
    + '41\thttps://m/mod/resource/view.php?id=41\tCas A\n42\thttps://m/r?id=42\tReçu_B\n43\t\tDossier\n44\thttps://m/r?id=44\tCas A\nxx\tpas un numéro\tZ\n%%\n';
  assert.deepEqual(indexMoodle(note).map(x => x.cmid), ['30', '31', '41', '42', '43', '44']);
  assert.deepEqual(indexMoodle(NOTE_MOODLE), []);
  const s = elementsMoodle(note);
  assert.deepEqual(s.map(x => x.elements.map(e => e.cmid)), [['30', '31', '41', '42', '43'], [], ['44']]);
  assert.equal(s[0].elements[0].url, 'https://m/mod/quiz/view.php?id=30');
  // une note déposée sur le quiz (numéro 30) ou sur le document reçu (42) prend leur place
  const a = arbreMoodleComplet(s, new Map(), [n('mon quiz.md', null, { moodle: '30' }), n('recu.md', null, { moodle: '42' })]);
  assert.deepEqual((a[0].lignes ?? []).map(l => 'note' in l ? 'N:' + l.note.chemin : l.absent.cmid), ['N:mon quiz.md', '31', '41', 'N:recu.md', '43']);
  // sans index (ancienne note) : seul le document de « À envoyer » a un numéro
  assert.deepEqual(elementsMoodle(NOTE_MOODLE)[0].elements.map(e => e.cmid), [null, null, '41', null, null]);
});

test('arbre : correspondances proposées entre documents manquants et notes hors Moodle', () => {
  const abs = (cmid: string | null, nom: string) => ({ absent: { nom, etat: 'a_envoyer' as const, genre: null, cmid } });
  const b = (cleB: string, titre: string, lignes: any[], notes: NoteArbre[] = []) => ({ cle: cleB, titre, niveau: 2, notes, genre: 'section' as const, depot: {}, lignes });
  const hors = [n('Cours/Topic 7 - Transformation théorie.md', null), n('Cours/Cas Fusion 1 Rhodania Ciments.md', null), n('Cours/Notes diverses.md', null),
    n('Cours/Théorie fondation v1.md', null), n('Cours/Théorie fondation v2.md', null), n('Cours/Séance 07 fusion.md', null)]
    .map(x => ({ ...x, nom: x.chemin.split('/')[1].replace(/\.md$/, '') }));
  const branches = [
    b('section:t3', 'Topic 3', [abs('31', 'Cas Fusion #1 - Rhodania Ciments SA'), abs('32', 'Théorie sur la fusion (séance 7)'), abs(null, 'Sans numéro Transformation théorie')]),
    b('section:t6', 'Topic 6', [abs('61', 'Théorie fondation'), abs('62', 'Présentation fiscalité')]),
    b('section:t7', 'Topic 7', [abs('71', 'Théorie Transformation'), { note: hors[2] }]),
    { ...b('reste:hors-moodle', 'Hors Moodle', undefined as any, hors), lignes: undefined }];
  const p = proposerCorrespondances(branches);
  assert.deepEqual(p.map(c => [c.cmid, c.note, c.section]), [['31', 'Cas Fusion 1 Rhodania Ciments', 'Topic 3'], ['32', 'Séance 07 fusion', 'Topic 3'], ['71', 'Topic 7 - Transformation théorie', 'Topic 7']]);
  assert.ok(p.every(c => c.score >= 0.6 && c.score <= 1));
  // 32 : « séance 7 » et « Séance 07 » se valent ; 61 : deux notes à égalité → pas proposé ; 62 : aucune note ; sans numéro : jamais proposé
  assert.deepEqual(proposerCorrespondances([]), []);
  // une note ne sert qu'une fois : le meilleur score la prend
  const deux = proposerCorrespondances([b('section:a', 'A', [abs('1', 'Cas Fusion Rhodania'), abs('2', 'Cas Fusion 1 Rhodania Ciments')]), { ...b('reste:hors-moodle', 'Hors Moodle', undefined as any, [hors[1]]), lignes: undefined }]);
  assert.deepEqual(deux.map(c => c.cmid), ['2']);
});

test('arbre : correspondances — synonymes, pluriels, copies de même nom, second choix quand la meilleure note est prise', () => {
  const abs = (cmid: string, nom: string) => ({ absent: { nom, etat: 'a_envoyer' as const, genre: null, cmid } });
  const noms = ['Théorie - Fondation', 'Théorie - Fondation', 'Cas Evaluation 1 - Alpina Robotics SA', 'Correction Cas Evaluation 1 - Alpina Robotics SA - Correction', 'Présentation 3 - Derval SA'];
  const hors = noms.map((nom, i) => ({ ...n(`d${i}/${nom}.md`, null), nom }));
  const branches = [{ cle: 'section:a', titre: 'A', niveau: 2, notes: [], genre: 'section' as const, depot: {},
    lignes: [abs('1', 'Théorie sur la fondation'), abs('2', 'Cas Alpina Robotics - Donnée'), abs('3', 'Cas Alpina Robotics SA - solution'), abs('4', 'Cas Derval SA - données')] },
    { cle: 'reste:hors-moodle', titre: 'Hors Moodle', niveau: 2, notes: hors, genre: 'reste' as const, depot: {} }];
  assert.deepEqual(proposerCorrespondances(branches).map(c => [c.cmid, c.chemin.split('/')[0]]), [['1', 'd0'], ['2', 'd2'], ['3', 'd3']]);
});

test('cours d\'une note : un seul nom par cours, dossiers de cours compris', async () => {
  const { dossiersDeCours, rattacherCours, coursDeNote } = await import('../src/core/arbre');
  const racine = ['(Pièces Jointes)', 'MAS1 Accounting for Financial Instruments 2026-2027', 'MAS1_Contrôle-Stratégique', 'MAS1_IA', 'MAS1_Séminaire de restructuration', 'SmartExplorer', 'VAULT CONCEPTS', '.trash'];
  const d = dossiersDeCours(racine);
  assert.deepEqual(d, ['MAS1 Accounting for Financial Instruments 2026-2027', 'MAS1_Contrôle-Stratégique', 'MAS1_IA', 'MAS1_Séminaire de restructuration']);
  for (const v of ['Contrôle stratégique', 'Contrôle stratégique (MCCF 2026-2027, Prof. D. Oyon)', 'MAS1_Contrôle-Stratégique', 'controle strategique'])
    assert.equal(rattacherCours(v, d), 'MAS1_Contrôle-Stratégique', v);
  assert.equal(rattacherCours('Séminaire de restructuration financière', d), 'MAS1_Séminaire de restructuration');
  assert.equal(rattacherCours('Droit fiscal', d), 'Droit fiscal');                       // cours sans dossier : gardé tel quel
  assert.equal(coursDeNote('MAS1_IA/Séance 1/Introduction à l\'IA.md', null, d), 'MAS1_IA'); // sans propriété : son dossier
  assert.equal(coursDeNote('SmartExplorer/Séance 10.md', 'Contrôle stratégique', d), 'MAS1_Contrôle-Stratégique');
  assert.equal(coursDeNote('SmartExplorer/Libre.md', null, d), null);
  assert.equal(coursDeNote('Racine.md', null, d), null);
});

test('thèmes du cours tirés du plan de la matière', async () => {
  const { sectionsDuPlan } = await import('../src/core/arbre');
  const { planVide } = await import('../src/core/plan-matiere');
  const p = planVide('C');
  const base = { etat: 'prevu' as const, prevu: [], vu: [], aVerifier: false, main: false, repousseA: null, mesNotes: [] };
  p.parties = [
    { ...base, id: 'p1', titre: 'Intro', niveau: 1, parent: null, notes: ['Séance 1'] },
    { ...base, id: 'p2', titre: 'Leviers', niveau: 2, parent: 'p1', notes: ['Séance 2'] },
    { ...base, id: 'p3', titre: 'Budget', niveau: 1, parent: null, notes: [], etat: 'supprime' as const },
  ];
  const s = sectionsDuPlan(p, n => `C/${n}.md`);
  assert.deepEqual(s, [{ titre: 'Intro', niveau: 2, chemins: ['C/Séance 1.md', 'C/Séance 2.md'] }]);
});
