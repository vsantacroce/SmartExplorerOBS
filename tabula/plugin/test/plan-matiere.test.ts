import { test } from 'node:test';
import assert from 'node:assert/strict';
import { planVide, lirePlan, ecrirePlan, nouvelId, titrePropre, pasVue, type PlanMatiere, type PartiePlan } from '../src/core/plan-matiere';

const partie = (x: Partial<PartiePlan> & { id: string; titre: string }): PartiePlan => ({ niveau: 1, parent: null, etat: 'prevu', prevu: [], vu: [],
  aVerifier: false, main: false, repousseA: null, notes: [], mesNotes: [], ...x });

function exemple(): PlanMatiere {
  const p = planVide('MAS1_Contrôle-Stratégique');
  p.etapeValidee = 3;
  p.ignores = ['2194942'];
  p.parties = [
    partie({ id: 'p1', titre: 'Introduction au contrôle stratégique', etat: 'vu', prevu: [1], vu: [1], notes: ['CS_2026 Séance 1 Introduction'] }),
    partie({ id: 'p2', titre: 'Les leviers de contrôle', niveau: 2, parent: 'p1', prevu: [2] }),
    partie({ id: 'p3', titre: 'Planification financière', etat: 'vu', prevu: [3], vu: [10], aVerifier: true }),
    partie({ id: 'p4', titre: 'TVA', etat: 'repousse', repousseA: 'séance 9', prevu: [6] }),
    partie({ id: 'p5', titre: 'Budget', etat: 'supprime', main: true }),
  ];
  p.seances = [{ numero: 1, date: '15.09.2026', titre: 'Introduction', document: 'CS_2026 Séance 1 Introduction' },
    { numero: 3, date: '29.09.2026', titre: 'Planification', document: '' }];
  p.journal = [{ etape: 'Semaine 3', date: '16.12.2026', lignes: ['« Planification financière » vue en séance 10'] },
    { etape: 'Semaine 0', date: '15.12.2026', lignes: ['Plan construit depuis [[Syllabus 2026]] : 5 parties prévues.'] }];
  return p;
}

test('plan de la matière : aller-retour de la note', () => {
  const p = exemple();
  assert.deepEqual(lirePlan(ecrirePlan(p, '16.12.2026 18:02')), p);
});

test('plan de la matière : symboles lisibles sans plugin', () => {
  const t = ecrirePlan(exemple(), '16.12.2026 18:02');
  assert.ok(t.includes('## ● 1. Introduction au contrôle stratégique'), t);
  assert.ok(t.includes('### ○ 1.1 Les leviers de contrôle'), t);
  assert.ok(t.includes('## ⚠ 2. Planification financière'), t);
  assert.ok(t.includes('## ↪ 3. TVA'), t);
  assert.ok(t.includes('~~Budget~~'), t);
  assert.ok(t.includes('type: plan-cours') && t.includes('semaine_validee: 3') && t.includes('- Notes : [[CS_2026 Séance 1 Introduction]]'), t);
});

test('plan de la matière : ligne cachée séparée de son titre', () => {
  const p = lirePlan('---\ntype: plan-cours\ncours: "C"\n---\n# Plan — C\n\n## ○ 1. Intro\n\n%% plan: p1 · prevu %%\n');
  assert.equal(p.parties.length, 1);
  assert.equal(p.parties[0].id, 'p1');
  assert.equal(p.parties[0].titre, 'Intro');
});

test('plan de la matière : titre ajouté à la main sans ligne cachée', () => {
  const p = lirePlan('---\ntype: plan-cours\ncours: "C"\n---\n# Plan — C\n\n## ○ 1. Intro\n%% plan: p1 · prevu %%\n\n### Nouvelle partie\n');
  assert.equal(p.parties.length, 2);
  assert.deepEqual([p.parties[1].id, p.parties[1].main, p.parties[1].parent, p.parties[1].niveau], ['p2', true, 'p1', 2]);
});

test('plan de la matière : blocs « Mes notes » gardés mot pour mot', () => {
  const x = '---\ntype: plan-cours\ncours: "C"\n---\n# Plan — C\n\n## ○ 1. Intro\n%% plan: p1 · prevu %%\n> [!mes-notes] ✍️ Mes notes\n> à revoir\n';
  const p = lirePlan(x);
  assert.deepEqual(p.parties[0].mesNotes, ['> [!mes-notes] ✍️ Mes notes', '> à revoir']);
  assert.ok(ecrirePlan(p, 'd').includes('> [!mes-notes] ✍️ Mes notes\n> à revoir'));
  assert.deepEqual(lirePlan(ecrirePlan(p, 'd')).parties[0].mesNotes, p.parties[0].mesNotes);
});

test('plan de la matière : propriétés', () => {
  assert.equal(lirePlan('---\ntype: plan-cours\ncours: "C"\nsemaine_validee: 3\n---\n').etapeValidee, 3);
  assert.equal(lirePlan('---\ntype: plan-cours\ncours: "C"\n---\n').etapeValidee, null);
  assert.deepEqual(lirePlan('---\ntype: plan-cours\ncours: "C"\nignores: ["2194942"]\n---\n').ignores, ['2194942']);
  const q = lirePlan('---\ntype: plan-cours\ncours: "C"\nplus_tard: ["5"]\nutilises:\n  - "S0:3"\n  - "S12:Règlement: annexe"\n  - "sans étape"\n---\n');
  assert.deepEqual([q.plusTard, q.utilises], [['5'], { '3': 0, 'Règlement: annexe': 12 }]);
  const r = lirePlan(ecrirePlan(q, 'x'));
  assert.deepEqual([r.plusTard, r.utilises], [['5'], { '3': 0, 'Règlement: annexe': 12 }]);
  assert.match(ecrirePlan(q, 'x'), /utilises: \["S0:3","S12:Règlement: annexe"\]/);
  assert.equal(lirePlan('---\ntype: plan-cours\ncours: "MAS1_Contrôle-Stratégique"\n---\n').cours, 'MAS1_Contrôle-Stratégique');
});

test('plan de la matière : pas vue, identifiants, titres propres', () => {
  const p = exemple();
  const q = partie({ id: 'x', titre: 'X', prevu: [2, 3] });
  assert.equal(pasVue(q, p), true);
  assert.equal(pasVue(q, { ...p, etapeValidee: 2 }), false);
  assert.equal(pasVue({ ...q, etat: 'vu' }, p), false);
  assert.equal(pasVue({ ...q, prevu: [] }, p), false);
  assert.equal(nouvelId(p), 'p6');
  assert.equal(titrePropre('● 1.2 Les leviers'), 'Les leviers');
  assert.equal(titrePropre('~~Budget~~'), 'Budget');
  assert.equal(titrePropre('⚠ 2. Planification financière'), 'Planification financière');
});
