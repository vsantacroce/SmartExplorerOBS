import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PROMPTS } from '../src/charte';
import { ContexteIA, RequeteHttp } from '../src/ia/api';
import { preparer } from '../src/noyau/preparation';
import { reecrire } from '../src/noyau/reecriture';
import { corriger } from '../src/options/corriger';
import { elementsCles, resumer } from '../src/options/resumer';
import { concepts, texteAvecLiens } from '../src/options/concepts';

type Rep = (body: any, n: number) => any;
function mock(reponses: Partial<Record<string, Rep | Rep[]>>, opts: { status?: number[] } = {}) {
  const appels: { agent: string; body: any }[] = [];
  const statuts = [...(opts.status ?? [])];
  const ctx: ContexteIA = {
    cle: () => 'sk-test', modele: a => 'm-' + a, attendre: async () => {},
    transport: async (r: RequeteHttp) => {
      const body = JSON.parse(r.body ?? '{}');
      const agent = Object.keys(PROMPTS).find(k => body.system.startsWith(PROMPTS[k].system.slice(0, 40)))!;
      appels.push({ agent, body });
      const st = statuts.shift();
      if (st && st !== 200) return { status: st, json: { error: { message: st === 400 ? 'tool_choice not supported with thinking' : 'x' } }, text: '' };
      const n = appels.filter(a => a.agent === agent).length;
      const f = reponses[agent]; const fn = Array.isArray(f) ? f[Math.min(n - 1, f.length - 1)] : f;
      return { status: 200, json: { content: [{ type: 'tool_use', name: 'repondre', input: fn!(body, n) }] }, text: '' };
    },
  };
  return { ctx, appels };
}
const dernierTexte = (b: any) => b.messages[0].content as string;
const extrait = (b: any, marque: string) => dernierTexte(b).split(marque + '\n')[1].split('\n\n')[0];

const SEL = 'Une provision doit être comptabilisé selon $x^2$ et [[IAS 37]].';
const prof = { nom: 'R', prompt_general: '', style: 'laconique' as const, forme: 'prose' as const, longueur_pct: 50 };

test('Corriger : succès, formule restaurée', async () => {
  const { ctx } = mock({ correcteur: b => ({ texte: extrait(b, 'TEXTE À CORRIGER :').replace('comptabilisé', 'comptabilisée'), nb_corrections: 1 }) });
  const { blocs } = await preparer(SEL, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null });
  const r = await corriger(ctx, blocs[0]);
  assert.equal(r.statut, 'ok'); assert.equal(r.texte, SEL.replace('comptabilisé', 'comptabilisée'));
});

test('Corriger : repère perdu → 1 relance puis échec ; aucune faute → « aucune »', async () => {
  const { ctx, appels } = mock({ correcteur: b => ({ texte: 'Texte sans repère.', nb_corrections: 1 }) });
  const { blocs } = await preparer(SEL, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null });
  const r = await corriger(ctx, blocs[0]);
  assert.equal(r.statut, 'echec'); assert.equal(appels.length, 2);
  assert.ok(dernierTexte(appels[1].body).includes('repères manquants'));
  const m2 = mock({ correcteur: b => ({ texte: extrait(b, 'TEXTE À CORRIGER :'), nb_corrections: 0 }) });
  assert.equal((await corriger(m2.ctx, blocs[0])).statut, 'aucune');
});

test('API : outil imposé refusé → repli tool_choice auto ; 529 → nouvel essai', async () => {
  const { ctx, appels } = mock({ correcteur: b => ({ texte: extrait(b, 'TEXTE À CORRIGER :'), nb_corrections: 0 }) }, { status: [400, 529] });
  const { blocs } = await preparer(SEL, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null });
  await corriger(ctx, blocs[0]);
  assert.equal(appels.length, 3);
  assert.equal(appels[0].body.tool_choice.type, 'tool');
  assert.equal(appels[2].body.tool_choice.type, 'auto');
});

test('Préparation : découpe IA (agent decoupeur) + aller-retour exact', async () => {
  const long = Array.from({ length: 40 }, (_, i) => `Phrase ${i} avec $f_${i}$ dedans.`).join(' ');
  const { ctx, appels } = mock({ decoupeur: () => ({ coupes: [20] }) });
  const { blocs } = await preparer(long, { tailleMax: 120, sensibilite: 'souple', debutDocument: false, ia: ctx, mode: 'taille' });
  assert.equal(blocs.length, 2); assert.equal(appels[0].agent, 'decoupeur');
  assert.ok(appels[0].body.system.includes('120 mots'));
  assert.equal(blocs.map(b => long.slice(b.debut, b.fin)).join(' '), long);
  assert.ok(blocs.every(b => b.original === long.slice(b.debut, b.fin)));
});

test('Résumer : éléments clés (imposés en gras), relance si élément absent', async () => {
  const sel = 'La **provision** est un passif. Le montant est estimé selon $E$. Les passifs éventuels sont en annexe et ne sont pas comptabilisés au bilan de la société.';
  const { blocs } = await preparer(sel, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null });
  const m = mock({
    elements_cles: () => ({ elements: ['passif éventuel', 'annexe'] }),
    resumeur: [
      () => ({ resume: 'La provision est un passif estimé selon ⟦P1⟧.', retire: [] }),
      () => ({ resume: 'La provision, passif estimé selon ⟦P1⟧ ; passif éventuel en annexe.', retire: ['non comptabilisés au bilan'] }),
    ],
  });
  const ek = await elementsCles(m.ctx, blocs[0], prof);
  assert.deepEqual(ek.imposes, ['provision']);
  assert.deepEqual(ek.elements, ['passif éventuel', 'annexe']);
  const r = await resumer(m.ctx, blocs[0], { ...prof, longueur_pct: 45 }, ek.elements);
  assert.equal(m.appels.filter(a => a.agent === 'resumeur').length, 2);
  assert.ok(dernierTexte(m.appels.at(-1)!.body).includes('Manquants : passif éventuel, annexe'));
  assert.equal(r.statut, 'ok'); assert.ok(r.texte.includes('$E$'));
  assert.deepEqual(r.retire, ['non comptabilisés au bilan']); assert.deepEqual(r.manquants, []);
});

test('Résumer : liste validée retirée par l IA → relance', async () => {
  const { blocs } = await preparer('Texte sur le goodwill et la VAN.', { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null });
  const m = mock({ elements_cles: [() => ({ elements: ['VAN'] }), () => ({ elements: ['goodwill', 'VAN'] })] });
  const r = await elementsCles(m.ctx, blocs[0], prof, ['goodwill']);
  assert.equal(m.appels.length, 2); assert.deepEqual(r.elements, ['goodwill', 'VAN']);
});

test('Concepts : code + IA bridée, texte inchangé hors liens', async () => {
  const sel = 'La valeur actualisée des flux futurs et les provisions selon [[IAS 37]], voir $x$.';
  const { blocs } = await preparer(sel, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null });
  const liste = [{ titre: 'Provision', variantes: [] }, { titre: 'Valeur actuelle nette', variantes: ['VAN'] }, { titre: 'IAS 37', variantes: [] }];
  const m = mock({ concepts: () => ({ liens: [{ concept: 'Valeur actuelle nette', passage: 'valeur actualisée des flux futurs' }, { concept: 'Inventé', passage: 'flux' }] }) });
  const r = await concepts(m.ctx, blocs[0], liste, 'Ma note', true);
  assert.equal(r.statut, 'ok'); assert.equal(r.ecartes, 1);
  assert.ok(!dernierTexte(m.appels[0].body).includes('IAS 37 —') && !dernierTexte(m.appels[0].body).split('EXTRAIT')[0].includes('\nIAS 37'));
  const t = texteAvecLiens(blocs[0], r.liens);
  assert.equal(t, 'La [[Valeur actuelle nette|valeur actualisée des flux futurs]] et les [[Provision|provisions]] selon [[IAS 37]], voir $x$.');
  r.liens[0].actif = false;
  assert.equal(texteAvecLiens(blocs[0], r.liens), 'La valeur actualisée des flux futurs et les [[Provision|provisions]] selon [[IAS 37]], voir $x$.');
  const sansIA = await concepts(null, blocs[0], liste, 'Ma note', true);
  assert.equal(sansIA.liens.length, 1);
});

test('Réécriture : repères conservés, formule restaurée', async () => {
  const m = mock({ reecriture: b => ({ texte: 'Version concise avec ' + (dernierTexte(b).match(/⟦P\d+⟧/g) ?? []).join(' ') }) });
  const r = await reecrire(m.ctx, 'correction', 'plus concis', SEL, SEL.replace('doit', 'doit bien'));
  assert.equal(r.statut, 'ok'); assert.equal(r.texte, 'Version concise avec $x^2$ [[IAS 37]]');
  assert.ok(dernierTexte(m.appels[0].body).includes('ORIGINAL :\nUne provision doit être comptabilisé selon […] et […].'));
});

test('Corriger : liens [[ ]] visibles, faute corrigée → alerte ; mot remplacé → relance puis échec', async () => {
  const sel = 'Voir [[Provison|provisons]] et [[IAS 37#Calcul]] avec $x$.';
  const { blocs } = await preparer(sel, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null, action: 'correction' });
  assert.ok(blocs[0].protege.includes('[[Provison|provisons]]') && !blocs[0].protege.includes('$x$'));
  const ok = mock({ correcteur: b => ({ texte: extrait(b, 'TEXTE À CORRIGER :').replace('[[Provison|provisons]]', '[[Provision|provisions]]'), nb_corrections: 2 }) });
  const r = await corriger(ok.ctx, blocs[0]);
  assert.equal(r.statut, 'ok');
  assert.equal(r.texte, 'Voir [[Provision|provisions]] et [[IAS 37#Calcul]] avec $x$.');
  assert.ok(r.alertes.some(a => a.includes('[[Provison|provisons]] → [[Provision|provisions]]')));
  const ko = mock({ correcteur: b => ({ texte: extrait(b, 'TEXTE À CORRIGER :').replace('[[Provison|provisons]]', '[[Passif|passifs]]'), nb_corrections: 1 }) });
  const r2 = await corriger(ko.ctx, blocs[0]);
  assert.equal(r2.statut, 'echec'); assert.equal(ko.appels.length, 2);
  assert.ok(dernierTexte(ko.appels[1].body).includes('remplacé par un autre mot'));
  const struct = mock({ correcteur: b => ({ texte: extrait(b, 'TEXTE À CORRIGER :').replace('[[IAS 37#Calcul]]', '[[IAS 37 Calcul]]'), nb_corrections: 1 }) });
  assert.equal((await corriger(struct.ctx, blocs[0])).statut, 'echec');
  // Les autres actions protègent toujours les liens.
  const { blocs: b2 } = await preparer(sel, { tailleMax: 280, sensibilite: 'souple', debutDocument: false, ia: null, action: 'resume' });
  assert.ok(!b2[0].protege.includes('[[Provison'));
});

test('Discussion : converser boucle sur les outils, exécute en lecture seule et rend le texte final', async () => {
  const { converser } = await import('../src/ia/api');
  const reponses = [
    { stop_reason: 'tool_use', usage: { input_tokens: 100, output_tokens: 20 }, content: [{ type: 'text', text: 'Je cherche.' }, { type: 'tool_use', id: 't1', name: 'chercher', input: { texte: 'goodwill' } }] },
    { stop_reason: 'end_turn', usage: { input_tokens: 150, output_tokens: 30 }, content: [{ type: 'text', text: 'Le goodwill est dans [[S04]] (CS/S04.md).' }] },
  ];
  let n = 0; const corps: any[] = [];
  const ctx: any = {
    cle: () => 'sk-test', modele: () => 'm', attendre: async () => {},
    transport: async (r: any) => { corps.push(JSON.parse(r.body)); return { status: 200, json: reponses[n++], text: '' }; },
  };
  const messages: any[] = [{ role: 'user', content: 'Où est le goodwill ?' }];
  const vus: string[] = [];
  const r = await converser(ctx, 'discussion', messages, [{ name: 'chercher', description: 'd', input_schema: { type: 'object' } }],
    async (nom, args) => { vus.push(nom + ':' + args.texte); return 'CS/S04.md\n  …goodwill…'; });
  assert.equal(r.texte, 'Le goodwill est dans [[S04]] (CS/S04.md).');
  assert.equal(r.appelsOutils, 1);
  assert.deepEqual(r.tokens, { entree: 250, sortie: 50 });   // cumul des deux appels (compteur du panneau)
  assert.deepEqual(vus, ['chercher:goodwill']);
  // L'historique muté contient le tour outil complet (assistant tool_use + user tool_result lié par l'id) ;
  // la réponse finale est ajoutée par l'appelant (la vue), pas par converser.
  assert.equal(messages.length, 3);
  assert.equal(messages[1].role, 'assistant');
  assert.equal(messages[2].content[0].tool_use_id, 't1');
  // Le second appel réseau porte bien tout l'historique et tool_choice auto.
  assert.equal(corps[1].messages.length, 3);
  assert.equal(corps[1].tool_choice.type, 'auto');
});

test('Discussion : une erreur d\'outil est renvoyée à l\'agent (is_error), pas levée', async () => {
  const { converser } = await import('../src/ia/api');
  const reponses = [
    { stop_reason: 'tool_use', content: [{ type: 'tool_use', id: 't1', name: 'lire_note', input: { note: 'X' } }] },
    { stop_reason: 'end_turn', content: [{ type: 'text', text: 'Introuvable.' }] },
  ];
  let n = 0; const corps: any[] = [];
  const ctx: any = {
    cle: () => 'sk-test', modele: () => 'm', attendre: async () => {},
    transport: async (r: any) => { corps.push(JSON.parse(r.body)); return { status: 200, json: reponses[n++], text: '' }; },
  };
  const messages: any[] = [{ role: 'user', content: 'Lis X.' }];
  const r = await converser(ctx, 'discussion', messages, [], async () => { throw new Error('cassé'); });
  assert.equal(r.texte, 'Introuvable.');
  assert.equal(corps[1].messages[2].content[0].is_error, true);
  assert.ok(corps[1].messages[2].content[0].content.includes('cassé'));
});

test('Discussion : les blocs de réflexion signés sont retirés de l\'historique, jamais rejoués ni persistés', async () => {
  const { nettoyerPensees, converser } = await import('../src/ia/api');
  const messages: any[] = [
    { role: 'user', content: 'Q1' },
    { role: 'assistant', content: [{ type: 'thinking', thinking: 'je réfléchis', signature: 'sig-autre-conversation' }, { type: 'text', text: 'R1' }] },
    { role: 'user', content: 'Q2' },
  ];
  nettoyerPensees(messages);
  assert.deepEqual(messages[1].content, [{ type: 'text', text: 'R1' }]);
  // converser nettoie aussi à l'entrée : le corps envoyé ne contient aucun bloc thinking.
  const corps: any[] = [];
  const ctx: any = {
    cle: () => 'sk-test', modele: () => 'm', attendre: async () => {},
    transport: async (r: any) => { corps.push(JSON.parse(r.body)); return { status: 200, json: { stop_reason: 'end_turn', content: [{ type: 'text', text: 'R2' }] }, text: '' }; },
  };
  const sales: any[] = [
    { role: 'user', content: 'Q1' },
    { role: 'assistant', content: [{ type: 'redacted_thinking', data: 'x' }, { type: 'text', text: 'R1' }] },
    { role: 'user', content: 'Q2' },
  ];
  const r = await converser(ctx, 'discussion', sales, [], async () => '', undefined, undefined, 5);
  assert.equal(r.texte, 'R2');
  const blocs = JSON.stringify(corps[0].messages);
  assert.ok(!blocs.includes('thinking'));
  // Un assistant qui n'était QUE réflexion garde un bloc texte minimal (un content vide est refusé par l'API).
  const seul: any[] = [{ role: 'user', content: 'Q' }, { role: 'assistant', content: [{ type: 'thinking', thinking: 'x', signature: 's' }] }];
  nettoyerPensees(seul);
  assert.deepEqual(seul[1].content, [{ type: 'text', text: '…' }]);
});

// ───────── bloc « ✍️ Mes notes » : plage envoyée à Corriger ─────────
import { blocMesNotes, ENCADRE_MES_NOTES } from '../src/options/corriger';
test('mes notes : lignes du bloc qui contient la ligne, sans le titre ni les lignes vides de bord', () => {
  const L = ['### Diapo 1', '', '> [!mes-notes] ✍️ Mes notes', '>', '> le prof insiste', '> - question 2025', '>', '', 'Texte', '> [!info] Autre', '> x', '> [!mes-notes] ✍️ Mes notes', '>', '> [!mes-notes]', '> seule'];
  assert.equal(ENCADRE_MES_NOTES, 'mes-notes');
  for (const i of [2, 3, 4, 5, 6]) assert.deepEqual(blocMesNotes(L, i), { debut: 4, fin: 5 });
  for (const i of [0, 1, 7, 8, 9, 10, -1, 99]) assert.equal(blocMesNotes(L, i), null);
  assert.equal(blocMesNotes(L, 11), null);           // bloc vide
  assert.equal(blocMesNotes(L, 12), null);
  assert.deepEqual(blocMesNotes(L, 13), { debut: 14, fin: 14 });
  assert.deepEqual(blocMesNotes(L, 14), { debut: 14, fin: 14 });
});
