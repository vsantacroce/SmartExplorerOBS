import { test } from 'node:test';
import assert from 'node:assert/strict';
import { etapesDepuisMoodle, cleElement, libelleBouton, documentsEtape, apresValidation, caseSuivante, marqueDocument, type DocEtape } from '../src/core/plan-etapes';
import type { ElementMoodle, SectionMoodle } from '../src/core/arbre';

const doc = (nom: string, etat: ElementMoodle['etat'], cmid: string | null = null, genre: string | null = null): ElementMoodle =>
  ({ nom, lien: etat === 'placee' ? nom : null, etat, genre, cmid });

test('étapes : sections du déroulé, dans l\'ordre de Moodle', () => {
  const sections: SectionMoodle[] = [
    { titre: 'Généralités', niveau: 2, elements: [doc('Syllabus', 'placee', '1')] },
    { titre: 'Semaine 1 : Intro', niveau: 2, elements: [doc('Slides 1', 'placee', '2'), doc('Exercice 1', 'a_envoyer', '3')] },
    { titre: 'Quiz', niveau: 2, elements: [doc('Quiz 1', 'a_envoyer', '4', 'quiz')] },
    { titre: 'Topic 2 — Fusion', niveau: 2, elements: [doc('Fusion', 'recue', '5')] },
  ];
  const r = etapesDepuisMoodle(sections);
  assert.deepEqual(r.etapes.map(e => [e.numero, e.titre]), [[1, 'Semaine 1 : Intro'], [2, 'Topic 2 — Fusion']]);
  assert.deepEqual(r.horsDeroule.map(s => s.titre), ['Généralités', 'Quiz']);
});

test('étapes : clé d\'un document', () => {
  assert.equal(cleElement(doc('Sans numéro', 'a_envoyer')), 'Sans numéro');
  assert.equal(cleElement(doc('A', 'placee', '10')), '10');
});

test('étapes : libellé du bouton', () => {
  assert.equal(libelleBouton({ numero: 2, titre: 'Topic 2 — Fusion', elements: [] }), 'Mettre à jour — Topic 2 — Fusion');
  assert.equal(libelleBouton(null), 'Construire le plan depuis le syllabus');
});

const moodle = (): SectionMoodle[] => [
  { titre: 'Généralités', niveau: 2, elements: [doc('Règlement', 'placee', '1'), doc('Annonces', 'a_envoyer', '9', 'forum')] },
  { titre: 'Mardi 15 septembre 2026 : Introduction', niveau: 2, elements: [
    { ...doc('CS 2026 Séances 01-02 Instructions', 'a_envoyer', '2'), url: 'https://m/2' },
    { ...doc('CS 2026 Séance 01 Syllabus', 'a_envoyer', '3'), url: 'https://m/3' },
    doc('CS 2026 Séance 02 Intro', 'placee', '4'), doc('Quiz 1', 'a_envoyer', '8', 'quiz')] },
  { titre: 'Mardi 22 septembre 2026 : Stratégie', niveau: 2, elements: [doc('CS 2026 Séances 03-04 Instructions', 'placee', '5')] },
];
const notesCS = [
  { chemin: 'R/Règlement.md', nom: 'Règlement', moodle: null, conversion: null, nature: null },
  { chemin: 'C/Intro.md', nom: 'Intro', moodle: '4', conversion: null, nature: 'cours' },
  { chemin: 'C/Instr 03-04.md', nom: 'Instr 03-04', moodle: '5', conversion: null, nature: 'syllabus' },
];
const resoudreCS = (l: string) => (l === 'Règlement' ? 'R/Règlement.md' : null);
const vide = { ignores: [], plusTard: [], utilises: {} };

test('documents : semaine 0 — le syllabus où qu\'il soit et les Généralités, pas le reste de la semaine 1', () => {
  const d = documentsEtape(0, etapesDepuisMoodle(moodle()), notesCS, resoudreCS, vide);
  assert.deepEqual(d.map(x => [x.cle, x.etat, x.coche, x.chemin]), [['3', 'a_envoyer', true, null], ['1', 'coffre', true, 'R/Règlement.md']]);
  assert.equal(d[0].url, 'https://m/3');
  assert.match(String(d[0].motif), /Mardi 15 septembre/);
  assert.equal(d[1].motif, 'Généralités');
});

test('documents : semaine 0 — un « Descriptif de cours » compte comme syllabus', () => {
  const s: SectionMoodle[] = [{ titre: 'Topic 1', niveau: 2, elements: [doc('Présentation du cours MCCF 26-27', 'a_envoyer', '61'), doc('Descriptif de cours MCCF 2026-2027', 'a_envoyer', '62')] },
    { titre: 'Topic 2', niveau: 2, elements: [doc('Évaluation', 'placee', '63')] }];
  const d = documentsEtape(0, etapesDepuisMoodle(s), [], () => null, vide);
  assert.deepEqual(d.map(x => [x.cle, x.coche]), [['62', true]]);
});

test('documents : semaine 0 sans syllabus — on montre ce qu\'on peut, décoché', () => {
  const s = moodle(); s[1].elements = s[1].elements.filter(e => e.cmid !== '3');
  const notes = [...notesCS, { chemin: 'P/Plan perso.md', nom: 'Plan perso', moodle: null, conversion: null, nature: 'syllabus' }];
  const d = documentsEtape(0, etapesDepuisMoodle(s), notes, resoudreCS, vide);
  assert.deepEqual(d.map(x => [x.cle, x.coche]), [['1', true], ['2', false], ['4', false], ['Plan perso', false]]);
  assert.equal(d.find(x => x.cle === '4')?.chemin, 'C/Intro.md');      // rattachée par numéro Moodle
  assert.ok(!d.some(x => x.cle === 'Instr 03-04'));                    // étiquetée syllabus mais rattachée à une section : reste dans sa semaine
});

test('documents : étape — repris plus tard d\'abord ; déjà utilisé et écarté absents', () => {
  const d = documentsEtape(1, etapesDepuisMoodle(moodle()), notesCS, resoudreCS, { ignores: ['4'], plusTard: ['5', 'disparu'], utilises: { '3': 0 } });
  assert.deepEqual(d.map(x => [x.cle, x.coche, x.motif]), [['5', true, 'repris (plus tard)'], ['2', true, null]]);
});

test('documents : case à trois états et repère après validation', () => {
  assert.deepEqual(['plan', 'plus_tard', 'ecarte'].map(e => caseSuivante(e as never)), ['plus_tard', 'ecarte', 'plan']);
  const choix = { ignores: ['9'], plusTard: ['7'], utilises: { '3': 0, '4': 2 } };
  assert.deepEqual(marqueDocument('4', choix), { texte: 'S2', couleur: 'vert', grise: true });
  assert.deepEqual(marqueDocument('9', choix), { texte: 'écarté', couleur: 'noir', grise: true });
  assert.deepEqual(marqueDocument('7', choix), { texte: 'plus tard', couleur: null, grise: false });
  assert.equal(marqueDocument('1', choix), null);
});

test('documents : après validation', () => {
  const D = (cle: string, chemin: string | null, coche: boolean, motif: string | null = null): DocEtape =>
    ({ cle, nom: cle.toUpperCase(), etat: chemin ? 'coffre' : 'a_envoyer', url: null, chemin, coche, motif });
  const docs = [D('a', 'x/a.md', true), D('b', null, true), D('c', 'x/c.md', true), D('d', 'x/d.md', true), D('f', 'x/f.md', false), D('g', 'x/g.md', false)];
  const r = apresValidation(docs, ['a', 'b'], { d: 'ignorer', f: 'plus_tard' }, { ignores: ['z'], plusTard: ['b', 'vieux'], utilises: { e: 0 } }, 2);
  assert.deepEqual(r.choix, { ignores: ['z', 'd'], plusTard: ['b', 'c', 'f'], utilises: { e: 0, a: 2 } });
  assert.deepEqual(r.lignes, ['Documents utilisés : A', 'Manquait, repris plus tard : B', 'Plus tard : C, F', 'Écarté : D']);
});
