import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sansGuide, choisirNotes, controlerGuide, rendreGuide, poserGuide, modeleRegles, GUIDE_DEBUT, GUIDE_FIN, GuideIA, nettoyerGuide, messageGuide } from '../src/core/guide';

const G: GuideIA = { demande: 'Calculer le rapport\nd\'échange de la fusion.', domaine: 'fusion', chapitre: 'La fusion',
  donnees: [{ nom: 'Bilans des deux sociétés', ou: 'annexe 1' }],
  exercices: [{ titre: 'Question 1', etapes: [
    { titre: 'Valeur réelle', action: 'Réévaluer les actifs avec l\'annexe 2.', formule: '$$VS = \\frac{FP + R}{N}$$', source: 'fusion - théorie › Diapo 12 — Rapport d\'échange',
      sous_etapes: [{ titre: 'Réserves latentes', action: 'Les ajouter aux fonds propres.', formule: '', source: '' }] },
    { titre: 'Rapport', action: 'Diviser les valeurs par action.', formule: '', source: '' }] }],
  attention: ['Impôts latents sur les réserves.'], manque: ['Le cours ne donne pas le traitement de la soulte.'] };
const NOTES = ['Fusion - Théorie', 'Rappel théorique'];

test('guide : contrôle — sources réelles, chapitre de la liste, étapes complètes', () => {
  assert.equal(controlerGuide(G, NOTES, ['La fusion', 'Autre']), null);
  assert.deepEqual(controlerGuide(G, ['Rappel théorique'], ['La fusion'])?.manquants, ['fusion - théorie']);
  assert.match(controlerGuide(G, NOTES, ['Autre'])?.motif ?? '', /chapitre/);
  assert.equal(controlerGuide({ ...G, chapitre: '' }, NOTES, []), null);
  assert.match(controlerGuide({ ...G, demande: ' ' }, NOTES, ['La fusion'])?.motif ?? '', /demande/);
  assert.match(controlerGuide({ ...G, exercices: [] }, NOTES, ['La fusion'])?.motif ?? '', /aucune étape/);
  assert.match(controlerGuide({ ...G, exercices: [{ titre: 'x', etapes: [] }] }, NOTES, ['La fusion'])?.motif ?? '', /aucune étape/);
  const sous = structuredClone(G); sous.exercices[0].etapes[0].sous_etapes![0].source = 'Inventée › x';
  assert.deepEqual(controlerGuide(sous, NOTES, ['La fusion'])?.manquants, ['Inventée']);
});

test('guide : rendu en arbre d\'étapes, formule et renvoi au cours sous chaque étape', () => {
  const b = rendreGuide(G, NOTES, '11.12.2026');
  assert.ok(b.startsWith(GUIDE_DEBUT + '\n## Guide de résolution\n> [!abstract] Ce qui est demandé\n> Calculer le rapport d\'échange de la fusion.\n> **Domaine :** fusion · **Chapitre :** La fusion'));
  assert.ok(b.includes('### Données utiles\n- **Bilans des deux sociétés** — annexe 1'));
  assert.ok(b.includes('### Étapes — Question 1\n1. **Valeur réelle** — Réévaluer les actifs avec l\'annexe 2.\n    - Formule : $VS = \\frac{FP + R}{N}$\n    - Cours : [[Fusion - Théorie]] › Diapo 12 — Rapport d\'échange\n    1. **Réserves latentes** — Les ajouter aux fonds propres.\n2. **Rapport** — Diviser les valeurs par action.'));
  assert.ok(b.includes('### Points d\'attention\n- Impôts latents sur les réserves.') && b.includes('### Non trouvé dans les cours\n- Le cours ne donne pas le traitement de la soulte.'));
  assert.ok(b.endsWith(GUIDE_FIN));
  const nu = rendreGuide({ ...G, donnees: [], attention: [], manque: [], domaine: '', chapitre: '', exercices: [{ titre: '', etapes: [G.exercices[0].etapes[1]] }] }, NOTES, '11.12.2026');
  assert.ok(!nu.includes('Données utiles') && !nu.includes('Domaine') && nu.includes('### Étapes\n1. **Rapport**'));
});

test('guide : posé en bas, remplacé à la relance, exercice renvoyé sans l\'ancien guide', () => {
  const exo = '---\nnature: "exercice"\n---\n# Cas\n\nÉnoncé.\n';
  const b = rendreGuide(G, NOTES, '11.12.2026');
  const une = poserGuide(exo, b);
  assert.ok(une.startsWith(exo.replace(/\s*$/, '')) && une.endsWith(GUIDE_FIN + '\n'));
  assert.equal(sansGuide(une), exo);
  assert.equal(sansGuide(exo), exo);
  assert.equal(poserGuide(une, b), une);
  assert.equal(poserGuide('avant\n' + GUIDE_DEBUT + '\nvieux\n' + GUIDE_FIN + '\naprès\n', 'NEUF'), 'avant\nNEUF\naprès\n');
  assert.equal(poserGuide('a\r\n', 'x\ny'), 'a\r\n\r\nx\r\ny\r\n');
});

test('guide : choix des notes de cours — même chapitre d\'abord, budget respecté, note coupée marquée', () => {
  const notes = [{ nom: 'A', texte: 'a'.repeat(3000), theme: 'Autre' }, { nom: 'B', texte: 'b'.repeat(3000), theme: 'la fusion' }, { nom: 'C', texte: 'c'.repeat(3000), theme: null }, { nom: 'Vide', texte: ' ', theme: null }];
  assert.deepEqual(choisirNotes(notes, 'La Fusion', 100000).envoyees.map(n => n.nom), ['B', 'A', 'C']);
  const r = choisirNotes(notes, 'La Fusion', 5500);
  assert.deepEqual([r.envoyees.map(n => n.nom), r.ecartees], [['B', 'A'], ['C']]);
  assert.ok(r.envoyees[1].texte.endsWith('[… note coupée ici]') && r.envoyees[1].texte.length < 3000);
  assert.deepEqual(choisirNotes(notes, null, 3500).envoyees.map(n => n.nom), ['A']);
  assert.deepEqual(choisirNotes(notes, null, 3500).ecartees, ['B', 'C']);
});

test('guide : modèle du document de règles', () => {
  const m = modeleRegles('MAS1_"Cours"');
  assert.ok(m.startsWith('---\ntype: regles-cours\ncours: "MAS1_\'Cours\'"\n---\n# Règles — MAS1_"Cours"') && m.includes('## Conventions') && m.includes('## Erreurs classiques'));
});

test('nettoyage du guide (comme avant la pose) : source inventée retirée, chapitre inconnu vidé', () => {
  const g: any = { demande: 'd', domaine: '', chapitre: 'Chapitre inventé', donnees: [], attention: [], manque: [],
    exercices: [{ titre: 'Ex', etapes: [{ titre: 'a', action: 'b', formule: '', source: 'Cours 1 › Partie 2', sous_etapes: [{ titre: 'c', action: 'd', formule: '', source: 'Note inventée' }] }] }] };
  nettoyerGuide(g, ['Cours 1'], ['IFRS 9']);
  assert.equal(g.exercices[0].etapes[0].source, 'Cours 1 › Partie 2');
  assert.equal(g.exercices[0].etapes[0].sous_etapes[0].source, '');
  assert.equal(g.chapitre, '');
});

test('message du guide : cours, chapitres, règles, notes de cours encadrées, puis l\'exercice', () => {
  const m = messageGuide({ cours: 'AFI', chapitres: ['IFRS 9'], texteRegles: '', notes: [{ nom: 'Cours 1', texte: 'contenu' }], titreExercice: 'Ex 4', exercice: 'Énoncé' });
  assert.equal(m, 'COURS : AFI\n\nCHAPITRES :\n- IFRS 9\n\nRÈGLES DU COURS :\n(aucune règle écrite)\n\nNOTES DE COURS :\n=== Cours 1 ===\ncontenu\n=== fin de Cours 1 ===\n\nEXERCICE : Ex 4\nÉnoncé');
  assert.ok(messageGuide({ cours: 'X', chapitres: [], texteRegles: ' R ', notes: [], titreExercice: 'E', exercice: '' }).includes('CHAPITRES :\n(aucun)\n\nRÈGLES DU COURS :\nR\n'));
});
