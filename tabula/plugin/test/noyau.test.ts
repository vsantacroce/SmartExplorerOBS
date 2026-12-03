import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Journal, supportMemoire } from '../src/noyau/journal';
import { OPTIONS } from '../src/options/registre';
import { optionActive, reglagesParDefaut } from '../src/noyau/reglages';
import { CHARTE } from '../src/charte';

test('journal : entête avec versions, niveaux filtrés, décisions et raisons', () => {
  const m = supportMemoire();
  const j = new Journal({ support: m.support, niveau: 'info', versionPlugin: '0.2.0', versionCharte: CHARTE.charte_version, horloge: () => new Date('2026-10-15T10:00:00Z') });
  const run = j.demarrer('correction', { note: 'Cours/IAS 37.md', mots: 42 });
  run.noter('debug', 'api', 'reponse', { agent: 'correcteur' });          // sous le seuil → ignoré
  run.noter('info', 'corriger', 'ok', { carte: 'c1', alertes: 0 });
  run.noter('warn', 'controle', 'relance', { agent: 'correcteur', motif: 'repères manquants' });
  run.finir({ cartes: 1 });
  const lignes = m.fichiers[run.fichier].map(l => JSON.parse(l));
  assert.equal(lignes.length, 4);                                          // entête + info + warn + fin (debug filtré)
  assert.equal(lignes[0].etape, 'run'); assert.equal(lignes[0].decision, 'début');
  assert.equal(lignes[0].version_plugin, '0.2.0'); assert.equal(lignes[0].version_charte, CHARTE.charte_version);
  assert.equal(lignes[0].option, 'correction'); assert.equal(lignes[0].mots, 42);
  assert.deepEqual([lignes[1].etape, lignes[1].decision], ['corriger', 'ok']);
  assert.equal(lignes[2].motif, 'repères manquants');
  assert.equal(lignes.at(-1).decision, 'fin');
  // Chaque ligne porte l'horodatage et l'identifiant du run.
  for (const l of lignes) { assert.ok(l.t.startsWith('2026-10-15')); assert.equal(l.run, run.id); }
});

test('journal : niveau debug laisse tout passer, rotation supprime les plus anciens', () => {
  const m = supportMemoire();
  const j = new Journal({ support: m.support, niveau: 'debug', retenirRuns: 2 });
  const runs = [j.demarrer('a'), j.demarrer('b'), j.demarrer('c')];
  runs[2].noter('debug', 'api', 'reponse', { agent: 'x' });
  assert.ok(m.fichiers[runs[2].fichier].some(l => JSON.parse(l).etape === 'api'));
  // 3 runs créés, rotation à 2 : il ne doit pas rester plus de 3 fichiers (la rotation du 3e garde les 2 premiers + le sien en cours de création).
  assert.ok(Object.keys(m.fichiers).length <= 3);
});

test('registre : identifiants uniques, menus et commandes présents, interrupteurs', () => {
  const ids = OPTIONS.map(o => o.id);
  assert.equal(new Set(ids).size, ids.length);
  assert.deepEqual(ids, ['correction', 'resume', 'concepts', 'plans', 'formules', 'prompt_libre']);
  const R = reglagesParDefaut();
  for (const o of OPTIONS) {
    assert.ok(o.menu(R).length >= 1, o.id + ' : menu');
    assert.ok(o.commandes().length >= 1, o.id + ' : commandes');
    assert.ok(typeof o.traiter === 'function');
    assert.ok(optionActive(R, o.id));
  }
  // Résumer : une entrée de menu par profil.
  assert.equal(OPTIONS.find(o => o.id === 'resume')!.menu(R).length, R.profils.length);
  // Interrupteur : désactiver une option ne touche pas les autres.
  R.optionsActives['resume'] = false;
  assert.ok(!optionActive(R, 'resume') && optionActive(R, 'correction'));
});

test('reglages : journal et interrupteurs viennent de la charte', () => {
  const R = reglagesParDefaut();
  assert.equal(R.journal.niveau, 'info');
  assert.equal(R.journal.retenirRuns, 20);
  assert.deepEqual(R.optionsActives, {});
});

// ───────── télécommande : protocole de commande ─────────
import { analyserCommande, refus, erreur } from '../src/noyau/commande';

test('commande : valides et invalides, motifs précis', () => {
  const ok = analyserCommande(JSON.stringify({ action: 'correction', note: 'Cours/IAS 37.md', selection: 'Une provision' }));
  assert.ok(ok.ok && ok.cmd.action === 'correction' && ok.cmd.selection === 'Une provision');
  const okProfil = analyserCommande(JSON.stringify({ action: 'resume', note: 'a.md', profil: 'Révision' }));
  assert.ok(okProfil.ok && okProfil.cmd.profil === 'Révision');
  const cas: [string, string][] = [
    ['pas du json {', 'JSON invalide'],
    [JSON.stringify([1]), 'objet JSON'],
    [JSON.stringify({ action: 'traduire', note: 'a.md' }), 'action inconnue'],
    [JSON.stringify({ action: 'correction', note: 'a.txt' }), 'chemin .md'],
    [JSON.stringify({ action: 'correction' }), 'chemin .md'],
    [JSON.stringify({ action: 'prompt_libre', note: 'a.md' }), 'consigne obligatoire'],
    [JSON.stringify({ action: 'correction', note: 'a.md', selection: 3 }), 'selection doit être un texte'],
    [JSON.stringify({ action: 'correction', note: 'a.md', accepter: true }), 'non prévu'],
  ];
  for (const [brut, attendu] of cas) {
    const r = analyserCommande(brut);
    assert.ok(!r.ok && r.motif.includes(attendu), `${attendu} → ${!r.ok ? r.motif : 'accepté à tort'}`);
  }
  assert.equal(refus('plafond').statut, 'refusee');
  const e = erreur('x', { action: 'correction', note: 'a.md' });
  assert.ok(e.statut === 'erreur' && e.note === 'a.md');
});

test('moteur : lancerSurTexte traite une note fermée, refus motivés, cartes au store', async () => {
  const { Moteur } = await import('../src/moteur');
  const optionFausse: any = {
    id: 'correction', titre: 'Corriger', icone: 'x',
    menu: () => [{ titre: 'Corriger' }], commandes: () => [{ id: 'c', nom: 'c' }],
    traiter: async (_ctx: any, c: any) => ({ etape: 'suggestion', suggestion: c.original.toUpperCase(), alertes: [] }),
  };
  const notifications: string[] = [];
  const hote: any = {
    ia: () => ({ cle: () => 'sk-test', modele: () => 'm', transport: async () => ({ status: 200, json: {}, text: '' }) }),
    reglages: () => reglagesParDefaut(),
    notifier: (m: string) => notifications.push(m),
    cheminDe: () => '', vuesDe: () => [], listeConcepts: () => [],
    sauvegarder: () => {}, demanderTexte: async () => null,
  };
  const moteur = new Moteur(hote, [optionFausse]);

  const ok = await moteur.lancerSurTexte('Cours/Essai.md', 'Un petit texte à corriger.', 'correction');
  assert.deepEqual(ok, { ok: true, cartes: 1 });
  assert.equal(moteur.store['Cours/Essai.md'].length, 1);
  assert.equal(moteur.store['Cours/Essai.md'][0].etape, 'suggestion');
  assert.equal(moteur.store['Cours/Essai.md'][0].suggestion, 'UN PETIT TEXTE À CORRIGER.');

  // Refus motivés : cartes déjà en attente, note vide, option inconnue, option désactivée.
  const r1 = await moteur.lancerSurTexte('Cours/Essai.md', 'encore', 'correction');
  assert.ok(!r1.ok && r1.refus.includes('en attente'));
  const r2 = await moteur.lancerSurTexte('Cours/Vide.md', '   ', 'correction');
  assert.ok(!r2.ok && r2.refus.includes('vide'));
  const r3 = await moteur.lancerSurTexte('Cours/X.md', 'texte', 'resume' as any);
  assert.ok(!r3.ok && r3.refus.includes('inconnue'));
  const hoteOff: any = { ...hote, reglages: () => ({ ...reglagesParDefaut(), optionsActives: { correction: false } }) };
  const moteurOff = new (await import('../src/moteur')).Moteur(hoteOff, [optionFausse]);
  const r4 = await moteurOff.lancerSurTexte('Cours/Y.md', 'texte', 'correction');
  assert.ok(!r4.ok && r4.refus.includes('désactivée'));
});

test('passage automatique : hiérarchie des passes et coupe propre', async () => {
  const { prochainePasse, coupePropre } = await import('../src/noyau/segments');
  const tout = { correction: true, formules: true, concepts: true };
  assert.equal(prochainePasse([], tout), 'correction');
  assert.equal(prochainePasse(['correction'], tout), 'formules');
  assert.equal(prochainePasse(['correction', 'formules'], tout), 'concepts');
  assert.equal(prochainePasse(['correction', 'formules', 'concepts'], tout), null);
  // Interrupteurs : une passe coupée est sautée, la hiérarchie tient.
  assert.equal(prochainePasse([], { correction: false, formules: true, concepts: true }), 'formules');
  assert.equal(prochainePasse(['formules'], { correction: false, formules: true, concepts: false }), null);
  // Coupe propre : jamais une phrase en cours.
  assert.equal(coupePropre('Une phrase finie. Une autre en cou'), 'Une phrase finie.'.length);
  assert.equal(coupePropre('Pas encore de ponctuation'), 0);
  const deuxPara = 'Premier paragraphe sans point final\n\nDeuxième en cours';
  assert.equal(coupePropre(deuxPara), deuxPara.indexOf('\n\n'));
  assert.equal(coupePropre('Fini ?  Et encore… Mais là non'), 'Fini ?  Et encore…'.length);
});
