import { test } from 'node:test';
import assert from 'node:assert/strict';
import { texteCitable, citationTrouvee, verifierOperations, appliquerOperations, modifierALaMain, journalEtape } from '../src/core/plan-operations';
import { planVide, type PlanMatiere, type PartiePlan } from '../src/core/plan-matiere';

const partie = (x: Partial<PartiePlan> & { id: string; titre: string }): PartiePlan => ({ niveau: 1, parent: null, etat: 'prevu', prevu: [], vu: [],
  aVerifier: false, main: false, repousseA: null, notes: [], mesNotes: [], ...x });
function plan(): PlanMatiere {
  const p = planVide('C');
  p.parties = [partie({ id: 'p1', titre: 'Intro', etat: 'vu', vu: [1] }), partie({ id: 'p2', titre: 'Leviers', main: true }), partie({ id: 'p3', titre: 'Budget', prevu: [4] })];
  return p;
}
const LECON = '### Séance 4 (Slide 2)\n\nAujourd’hui nous traitons le **budget** et ses limites.\n\n> [!abstract]- Transcription du tableau\n> | S3 | 29.09 | Planification |\n\n> [!abstract]- Description\n> Un tableau de dates en trois colonnes.\n';
const corpus = { 'Séance 4': texteCitable(LECON) };
const op = (o: Record<string, unknown>) => ({ justification: 'parce que', source: 'Séance 4', ...o });

test('plan : texte citable — transcriptions oui, descriptions non', () => {
  const seg = texteCitable(LECON);
  assert.equal(citationTrouvee("Aujourd'hui nous traitons le budget", seg), true);
  assert.equal(citationTrouvee('S3 29.09 Planification', seg), true);
  assert.equal(citationTrouvee('Un tableau de dates', seg), false);
  assert.equal(citationTrouvee('budget', seg), false);                 // moins de 3 mots
});

test('plan : vérifier les opérations de l\'IA', () => {
  const r = verifierOperations([
    op({ op: 'marquer_fait', args: { id: 'p3', seance: 4 }, extrait: 'nous traitons le budget' }),
    op({ op: 'marquer_fait', args: { id: 'p3', seance: 4 }, extrait: 'phrase qui ne figure nulle part' }),
    op({ op: 'marquer_fait', args: { id: 'p99', seance: 4 }, extrait: 'le budget et ses limites' }),
    { ...op({ op: 'marquer_fait', args: { id: 'p3', seance: 4 }, extrait: 'nous traitons le budget' }), source: 'Inconnue' },
  ], plan(), corpus);
  assert.equal(r.ok.length, 1);
  assert.deepEqual(r.rejets.map(x => x.split('\t')[0]), ['extrait absent de la leçon', 'id inconnu', 'source inconnue']);
});

test('plan : une partie ajoutée plus haut dans le lot peut être citée', () => {
  const r = verifierOperations({ operations: [
    op({ op: 'ajouter_partie', ref: 'n1', args: { titre: 'Limites', parent: 'p3', ordre: 1, prevu: [4] }, extrait: 'le budget et ses limites' }),
    op({ op: 'rattacher_ressource', args: { id: 'n1', role: 'support' }, extrait: 'le budget et ses limites' }),
  ] }, plan(), corpus);
  assert.equal(r.ok.length, 2, r.rejets.join('\n'));
});

test('plan : appliquer — fait, gardé à la main, à vérifier, repoussé', () => {
  const ops = verifierOperations([
    op({ op: 'marquer_fait', args: { id: 'p3', seance: 4 }, extrait: 'nous traitons le budget' }),
    op({ op: 'renommer_partie', args: { id: 'p2', titre: 'Autre' }, extrait: 'nous traitons le budget' }),
    op({ op: 'renommer_partie', args: { id: 'p1', titre: 'Introduction' }, extrait: 'nous traitons le budget' }),
    op({ op: 'divergence', args: { id: 'p3', constat: 'repoussé', lectures: [{ type: 'repousse', detail: 'séance 9' }], lecture_proposee: 'repousse' }, extrait: 'le budget et ses limites' }),
  ], plan(), corpus).ok;
  const { plan: p, journal } = appliquerOperations(plan(), ops, 'Semaine 4', '16.12.2026');
  const par = (id: string) => p.parties.find(x => x.id === id) as PartiePlan;
  assert.deepEqual(par('p3').vu, [4]);
  assert.equal(par('p3').etat, 'repousse');
  assert.equal(par('p3').repousseA, 'séance 9');
  assert.equal(par('p3').aVerifier, true);
  assert.equal(par('p2').titre, 'Leviers');
  assert.ok(journal.some(l => l.includes('gardé tel que modifié à la main')), journal.join('\n'));
  assert.equal(par('p1').titre, 'Introduction');
  assert.equal(par('p1').aVerifier, true);
  assert.ok(journal[0].includes('[[Séance 4]]') && journal[0].includes('« nous traitons le budget »'), journal[0]);
  assert.equal(journal.length, 4);
});

test('plan : ajout de partie et rattachement de la source', () => {
  const ops = verifierOperations([
    op({ op: 'ajouter_partie', ref: 'n1', args: { titre: 'Limites', parent: 'p3', ordre: 1, prevu: [4] }, extrait: 'le budget et ses limites' }),
    op({ op: 'rattacher_ressource', args: { id: 'n1', role: 'support' }, extrait: 'le budget et ses limites' }),
  ], plan(), corpus).ok;
  const { plan: p } = appliquerOperations(plan(), ops, 'Semaine 4', '16.12.2026');
  const n = p.parties.find(x => x.titre === 'Limites') as PartiePlan;
  assert.deepEqual([n.id, n.parent, n.niveau, n.etat, n.prevu, n.notes], ['p4', 'p3', 2, 'prevu', [4], ['Séance 4']]);
  assert.deepEqual(p.parties.map(x => x.id), ['p1', 'p2', 'p3', 'p4']);   // l'enfant suit son parent
});

test('plan : transcription citée signalée dans le journal', () => {
  const ops = verifierOperations([op({ op: 'ajouter_seance', args: { numero: 3, date: '29.09.2026', titre: 'Planification' }, extrait: 'S3 29.09 Planification' })], plan(), corpus).ok;
  const { plan: p, journal } = appliquerOperations(plan(), ops, 'Semaine 0', '16.12.2026');
  assert.deepEqual(p.seances, [{ numero: 3, date: '29.09.2026', titre: 'Planification', document: 'Séance 4' }]);
  assert.ok(journal[0].includes('d\'après la transcription'), journal[0]);
});

test('plan : corrections à la main et journal de l\'étape', () => {
  const { plan: p, journal } = modifierALaMain(plan(), { quoi: 'renommer', id: 'p3', titre: 'X' }, '16.12.2026');
  const p3 = p.parties.find(x => x.id === 'p3') as PartiePlan;
  assert.deepEqual([p3.titre, p3.main], ['X', true]);
  assert.ok(journal[0].startsWith('modifié à la main'), journal[0]);
  assert.deepEqual(journalEtape('Semaine 4', '16.12.2026', ['a'], ['Documents utilisés : X']),
    { etape: 'Semaine 4', date: '16.12.2026', lignes: ['a', 'Documents utilisés : X'] });
});

test('plan : agents et schéma dans la charte', async () => {
  const { CHARTE, PROMPTS } = await import('../src/charte');
  assert.ok(CHARTE.schemas.plan_operations, 'schéma plan_operations');
  assert.ok(String(CHARTE.modeles.plan_lecon.id).startsWith('claude-'));
  assert.ok(String(CHARTE.modeles.plan_etape.id).startsWith('claude-'));
  assert.ok(PROMPTS.plan_lecon.system.includes('extrait') && PROMPTS.plan_etape.system.includes('extrait'));
  assert.equal(CHARTE.plan_matiere.max_operations, 30);
});

test('plan : chaque opération décrite en clair pour l\'aperçu', async () => {
  const { decrireOperation } = await import('../src/core/plan-operations');
  const p = plan();
  const d = (o: Record<string, unknown>) => decrireOperation({ justification: '', extrait: 'x', source: 'Séance 4', ...o } as never, p);
  assert.equal(d({ op: 'marquer_fait', args: { id: 'p3', seance: 4 } }), '« Budget » passe à vue (séance 4)');
  assert.equal(d({ op: 'ajouter_partie', ref: 'n1', args: { titre: 'Limites', parent: 'p3', prevu: [4] } }), 'Nouvelle partie « Limites » sous « Budget »');
  assert.equal(d({ op: 'rattacher_ressource', args: { id: 'p1' } }), '[[Séance 4]] rattachée à « Intro »');
  assert.equal(d({ op: 'renommer_partie', args: { id: 'p2', titre: 'Autre' } }), '« Leviers » renommée « Autre » (gardée : modifiée à la main)');
});
