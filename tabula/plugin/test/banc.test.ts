import { test } from 'node:test';
import assert from 'node:assert/strict';
import { extraitNote, diffMots, changements, partReecrite, SEUIL_REFORMULE, coutUSD, meilleurModele, ordreAleatoire, scoreDuel, type EssaiBanc } from '../src/core/banc';

test('extrait : sans propriétés, lignes entières jusqu\'à environ N mots', () => {
  const md = '---\ntype: note\n---\nun deux trois\nquatre cinq six\nsept huit neuf\n';
  assert.equal(extraitNote(md, 4), 'un deux trois\nquatre cinq six');
  assert.equal(extraitNote(md, 100), 'un deux trois\nquatre cinq six\nsept huit neuf');
  assert.equal(extraitNote('pas de propriétés ici', 10), 'pas de propriétés ici');
});

test('diff par mots : reconstruit avant et après ; nombre de changements ; part réécrite', () => {
  const a = 'Débiteur clietns : pas justifer donc annulé.', b = 'Débiteurs clients : pas justifiés donc annulés.';
  const ops = diffMots(a, b);
  assert.equal(ops.filter(o => o.type !== 'plus').map(o => o.texte).join(''), a);
  assert.equal(ops.filter(o => o.type !== 'moins').map(o => o.texte).join(''), b);
  assert.equal(changements(ops), 3);   // « Débiteur clietns », « justifer », « annulé. »
  assert.equal(changements(diffMots(a, a)), 0);
  assert.equal(partReecrite(a, a), 0);
  assert.ok(partReecrite(a, 'Les créances clients non justifiées sont annulées.') > SEUIL_REFORMULE);
  // une vraie correction de fautes de frappe n'est pas une réécriture, même quand presque chaque mot change
  assert.ok(partReecrite('Débiteur clietns : pas justifer donc annulé. cela aument le bénéfice', 'Débiteurs clients : pas justifiés donc annulés. Cela augmente le bénéfice') < 0.1);
});

test('coût : prix de la charte selon le modèle, inconnu → null', () => {
  assert.equal(coutUSD('claude-haiku-5-5', 1_000_000, 1_000_000), 0.6);
  assert.equal(coutUSD('openai/gpt-6.2-sol', 500_000, 100_000), 2);
  assert.equal(coutUSD('modele-inconnu', 10, 10), null);
});

test('modèle choisi dans une liste : la version la plus récente qui correspond', () => {
  const l = ['openai/gpt-6-luna', 'openai/gpt-6.2-sol', 'openai/gpt-6-sol', 'openai/gpt-6.1-sol', 'openai/gpt-6.2-sol-pro'];
  assert.equal(meilleurModele(l, '^openai/gpt-6(\\.\\d+)?-sol$'), 'openai/gpt-6.2-sol');
  assert.equal(meilleurModele(l, '^openai/gpt-6(\\.\\d+)?-luna$'), 'openai/gpt-6-luna');
  assert.equal(meilleurModele(l, '^mistral'), null);
});

test('ordre caché : une permutation complète', () => {
  const o = ordreAleatoire(3, () => 0.99);
  assert.deepEqual([...o].sort(), [0, 1, 2]);
});

test('score : choix, temps moyen et coût total par concurrent', () => {
  const e = (choix: number | null, ms: number[], cout: (number | null)[]): EssaiBanc => ({
    id: 'x', date: '', duel: 'correcteur', texte: 't', concurrents: [], ordre: [0, 1, 2], blocs: [],
    mesures: ms.map((m, i) => ({ ms: m, entree: 0, sortie: 0, cout: cout[i] })), choix,
  });
  const s = scoreDuel([e(0, [1000, 2000, 3000], [0.01, 0.02, null]), e(1, [3000, 2000, 1000], [0.01, 0.02, null]), e(null, [5, 5, 5], [1, 1, 1])], 3);
  assert.deepEqual(s.map(x => x.choisi), [1, 1, 0]);
  assert.deepEqual(s.map(x => x.votes), [2, 2, 2]);
  assert.deepEqual(s.map(x => x.msMoyen), [2000, 2000, 2000]);
  assert.deepEqual(s.map(x => x.cout), [0.02, 0.04, null]);
});
