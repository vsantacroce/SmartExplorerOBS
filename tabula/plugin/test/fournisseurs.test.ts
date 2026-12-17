import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chiffrerCoffre, ouvrirCoffre, rechiffrer, reprendreCles, cleClaudeDansStockage, cleClaudeDesTrousseaux, ErreurCoffre } from '../src/core/coffre';
import { choixPreferes, sansHaiku, SUGGESTIONS, CLAUDE_PAR_DEFAUT, nouvelId, migrerChoix, modelesDeChat, cleMasquee, reconnaitreCle, debutFinCle, type Fournisseur } from '../src/core/fournisseurs';
import { appelerAgent, listerModeles, type ContexteIA, type RequeteHttp } from '../src/ia/api';

const IT = 1000;   // tours PBKDF2 réduits pour l'essai

test('coffre : chiffré puis rouvert avec le bon mot de passe ; rien en clair', async () => {
  const f = [{ ...CLAUDE_PAR_DEFAUT, cle: 'sk-ant-abcdefghijklmnopqrstu' }, { id: 'openrouter', nom: 'OpenRouter', format: 'openai' as const, url: 'https://openrouter.ai/api/v1', cle: 'sk-or-secret' }];
  const c = await chiffrerCoffre(f, 'mot de passe', IT);
  assert.ok(!JSON.stringify(c).includes('sk-ant-') && !JSON.stringify(c).includes('sk-or-') && !JSON.stringify(c).includes('openrouter'));
  const o = await ouvrirCoffre(c, 'mot de passe');
  assert.deepEqual(o.fournisseurs, f);
});

test('coffre : mauvais mot de passe ou données modifiées → refus', async () => {
  const c = await chiffrerCoffre([{ ...CLAUDE_PAR_DEFAUT, cle: 'sk-x' }], 'juste', IT);
  await assert.rejects(ouvrirCoffre(c, 'faux'), ErreurCoffre);
  const abime = { ...c, donnees: c.donnees.slice(0, -4) + (c.donnees.endsWith('AAAA') ? 'BBBB' : 'AAAA') };
  await assert.rejects(ouvrirCoffre(abime, 'juste'), ErreurCoffre);
});

test('coffre : rechiffré avec la clé dérivée, sans redemander le mot de passe ; vecteur neuf à chaque écriture', async () => {
  const c = await chiffrerCoffre([{ ...CLAUDE_PAR_DEFAUT, cle: 'a' }], 'mdp', IT);
  const o = await ouvrirCoffre(c, 'mdp');
  const c2 = await rechiffrer(o, [{ ...CLAUDE_PAR_DEFAUT, cle: 'a' }, { id: 'x', nom: 'X', format: 'openai', url: 'https://x/v1', cle: 'b' }]);
  assert.notEqual(c2.iv, c.iv);
  assert.equal(c2.sel, c.sel);
  assert.deepEqual((await ouvrirCoffre(c2, 'mdp')).fournisseurs.map(x => x.id), ['anthropic', 'x']);
});

test('fournisseurs : rien d\'imposé — suggestions pour préremplir, identifiant unique, clé masquée, choix migrés', () => {
  assert.ok(SUGGESTIONS.some(x => x.nom === 'OpenRouter' && x.format === 'openai' && x.url === 'https://openrouter.ai/api/v1'));
  assert.equal(nouvelId('Mon OpenRouter', []), 'mon-openrouter');
  assert.equal(nouvelId('Mon OpenRouter', ['mon-openrouter']), 'mon-openrouter-2');
  assert.equal(nouvelId('', []), 'fournisseur');
  assert.equal(cleMasquee('sk-ant-abcdefghijkl9876'), '…9876');
  const m = migrerChoix({ correcteur: 'claude-haiku-x', resumeur: 'claude-sonnet-y' } as any, { resumeur: { fournisseur: 'openrouter', modele: 'mistralai/mistral-large' } } as any);
  assert.deepEqual(m, { correcteur: { fournisseur: 'anthropic', modele: 'claude-haiku-x' }, resumeur: { fournisseur: 'openrouter', modele: 'mistralai/mistral-large' } });
});

test('fournisseurs : listes de modèles réduites aux modèles de conversation (selon l\'adresse) ; OpenRouter tel quel', () => {
  const F = (url: string): Fournisseur => ({ id: 'f', nom: 'f', format: 'openai', url });
  assert.deepEqual(modelesDeChat(F('https://api.openai.com/v1'), [{ id: 'gpt-5' }, { id: 'text-embedding-3-small' }, { id: 'whisper-1' }, { id: 'o4-mini' }, { id: 'dall-e-3' }, { id: 'gpt-4o-mini-tts' }]).map(m => m.id), ['gpt-5', 'o4-mini']);
  assert.deepEqual(modelesDeChat(F('https://api.mistral.ai/v1'), [{ id: 'mistral-large-latest', capabilities: { completion_chat: true } }, { id: 'mistral-embed', capabilities: { completion_chat: false } }, { id: 'voxtral-mini-latest', capabilities: { completion_chat: false } }]).map(m => m.id), ['mistral-large-latest']);
  assert.deepEqual(modelesDeChat(F('https://openrouter.ai/api/v1'), [{ id: 'anthropic/claude-sonnet-5', name: 'Claude Sonnet 5' }, { id: 'mistralai/mistral-large' }]).map(m => m.nom), ['Claude Sonnet 5', 'mistralai/mistral-large']);
});

// ── appels : un transport factice garde les requêtes et rend des réponses préparées
const FOURNIS: Record<string, any> = {
  openai: { id: 'openai', nom: 'ChatGPT', format: 'openai', url: 'https://api.openai.com/v1', cle: 'cle-openai' },
  mistral: { id: 'mistral', nom: 'Mistral', format: 'openai', url: 'https://api.mistral.ai/v1', cle: 'cle-mistral' },
  openrouter: { id: 'openrouter', nom: 'OpenRouter', format: 'openai', url: 'https://openrouter.ai/api/v1', cle: 'cle-openrouter' },
  anthropic: { id: 'anthropic', nom: 'Claude', format: 'anthropic', url: 'https://api.anthropic.com/v1', cle: 'cle-anthropic' },
};
function contexte(fournisseur: 'anthropic' | 'mistral' | 'openai' | 'openrouter', reponses: { status: number; json: any }[]) {
  const vues: RequeteHttp[] = [];
  const ctx: ContexteIA = {
    transport: async r => { vues.push(r); const x = reponses.shift() ?? { status: 500, json: {} }; return { status: x.status, json: x.json, text: JSON.stringify(x.json) }; },
    cle: () => 'cle-anthropic',
    modele: () => 'claude-defaut',
    choix: () => ({ fournisseur, modele: fournisseur === 'openai' ? 'gpt-5' : fournisseur === 'mistral' ? 'mistral-large-latest' : fournisseur === 'openrouter' ? 'mistralai/mistral-large' : 'claude-x' }),
    fournisseurDe: async id => FOURNIS[id] ?? null,
    attendre: async () => {},
  };
  return { ctx, vues };
}
const appelOutil = (args: any) => ({ status: 200, json: { choices: [{ message: { tool_calls: [{ type: 'function', function: { name: 'repondre', arguments: JSON.stringify(args) } }] } }], usage: { prompt_tokens: 10, completion_tokens: 5 } } });

test('appel ChatGPT : API de chat, clé en Bearer, outil imposé, max_completion_tokens, réponse lue dans l\'outil', async () => {
  const { ctx, vues } = contexte('openai', [appelOutil({ liens: [] })]);
  const r = await appelerAgent<{ liens: unknown[] }>(ctx, 'concepts', 'texte');
  assert.deepEqual(r.res, { liens: [] });
  const q = vues[0], b = JSON.parse(q.body as string);
  assert.equal(q.url, 'https://api.openai.com/v1/chat/completions');
  assert.equal(q.headers.authorization, 'Bearer cle-openai');
  assert.equal(b.model, 'gpt-5');
  assert.equal(b.messages[0].role, 'system');
  assert.equal(b.tools[0].function.name, 'repondre');
  assert.equal(b.tool_choice, 'required');
  assert.ok(b.max_completion_tokens > 0 && b.max_tokens === undefined);
});

test('appel Mistral : adresse et max_tokens de Mistral', async () => {
  const { ctx, vues } = contexte('mistral', [appelOutil({ liens: [] })]);
  await appelerAgent(ctx, 'concepts', 'texte');
  const b = JSON.parse(vues[0].body as string);
  assert.equal(vues[0].url, 'https://api.mistral.ai/v1/chat/completions');
  assert.equal(vues[0].headers.authorization, 'Bearer cle-mistral');
  assert.ok(b.max_tokens > 0);
});

test('appel ChatGPT : température refusée → nouvel essai sans ; réponse en texte JSON acceptée', async () => {
  const { ctx, vues } = contexte('openai', [
    { status: 400, json: { error: { message: "Unsupported value: 'temperature' does not support 0 with this model." } } },
    { status: 200, json: { choices: [{ message: { content: 'Voici : {"liens": []}' } }] } },
  ]);
  const r = await appelerAgent<{ liens: unknown[] }>(ctx, 'concepts', 'texte');
  assert.deepEqual(r.res, { liens: [] });
  assert.equal(JSON.parse(vues[0].body as string).temperature, 0);
  assert.equal(JSON.parse(vues[1].body as string).temperature, undefined);
});

test('appel : clé refusée → message qui nomme le fournisseur ; coffre fermé → message clair', async () => {
  const { ctx } = contexte('mistral', [{ status: 401, json: { message: 'Unauthorized' } }]);
  await assert.rejects(appelerAgent(ctx, 'concepts', 'x'), /Mistral/);
  const c2 = contexte('openai', []).ctx; c2.fournisseurDe = async () => null;
  await assert.rejects(appelerAgent(c2, 'concepts', 'x'), /coffre/i);
});

test('appel Claude inchangé : même requête qu\'avant quand aucun choix n\'est donné', async () => {
  const vues: RequeteHttp[] = [];
  const ctx: ContexteIA = { transport: async r => { vues.push(r); return { status: 200, json: { content: [{ type: 'tool_use', name: 'repondre', input: { liens: [] } }] }, text: '' }; },
    cle: () => 'sk-ant-x', modele: () => 'claude-x', attendre: async () => {} };
  await appelerAgent(ctx, 'concepts', 'texte');
  assert.equal(vues[0].headers['x-api-key'], 'sk-ant-x');
  assert.equal(JSON.parse(vues[0].body as string).model, 'claude-x');
});

test('listes de modèles : chaque fournisseur avec sa clé', async () => {
  const { ctx, vues } = contexte('openai', [{ status: 200, json: { data: [{ id: 'gpt-5' }, { id: 'whisper-1' }] } }, { status: 200, json: { data: [{ id: 'mistral-small-latest', capabilities: { completion_chat: true } }] } }]);
  assert.deepEqual((await listerModeles(ctx, 'openai')).map(m => m.id), ['gpt-5']);
  assert.deepEqual((await listerModeles(ctx, 'mistral')).map(m => m.id), ['mistral-small-latest']);
  assert.equal(vues[0].url, 'https://api.openai.com/v1/models');
  assert.equal(vues[1].headers.authorization, 'Bearer cle-mistral');
});

test('appel : aucun modèle choisi chez le fournisseur → message clair, aucun appel', async () => {
  const { ctx, vues } = contexte('mistral', []);
  ctx.choix = () => ({ fournisseur: 'mistral', modele: '' });
  await assert.rejects(appelerAgent(ctx, 'concepts', 'x'), /Aucun modèle/);
  assert.equal(vues.length, 0);
});

test('fournisseur libre (OpenRouter) : son adresse, sa clé, max_tokens', async () => {
  const { ctx, vues } = contexte('openrouter', [appelOutil({ liens: [] })]);
  await appelerAgent(ctx, 'concepts', 'texte');
  const b = JSON.parse(vues[0].body as string);
  assert.equal(vues[0].url, 'https://openrouter.ai/api/v1/chat/completions');
  assert.equal(vues[0].headers.authorization, 'Bearer cle-openrouter');
  assert.equal(b.model, 'mistralai/mistral-large');
  assert.ok(b.max_tokens > 0 && b.max_completion_tokens === undefined);
});

test('Claude du coffre : API Messages à son adresse, avec sa clé', async () => {
  const { ctx, vues } = contexte('anthropic', [{ status: 200, json: { content: [{ type: 'tool_use', name: 'repondre', input: { liens: [] } }] } }]);
  await appelerAgent(ctx, 'concepts', 'texte');
  assert.equal(vues[0].url, 'https://api.anthropic.com/v1/messages');
  assert.equal(vues[0].headers['x-api-key'], 'cle-anthropic');
});

test('clé collée : le fournisseur est reconnu tout seul ; début et fin affichés', () => {
  const nom = (k: string) => reconnaitreCle(k)?.nom ?? null;
  assert.equal(nom('sk-ant-api03-abcdefghijklmnopqrstuvwxyz'), 'Claude');
  assert.equal(nom('sk-or-v1-0123456789abcdef0123456789abcdef'), 'OpenRouter');
  assert.equal(nom('sk-proj-AbCdEf0123456789'), 'ChatGPT');
  assert.equal(nom('mstrl_mF7YBY0E9zPOt9JD4S57'), 'Mistral');
  assert.equal(nom('aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE'), 'Mistral');      // ancienne forme : 32 lettres et chiffres
  assert.equal(nom('xyz'), null);
  assert.equal(reconnaitreCle('sk-or-v1-abc')?.url, 'https://openrouter.ai/api/v1');
  assert.equal(debutFinCle('sk-ant-api03-abcdefghijklmnop7Kq2'), 'sk-ant-a…7Kq2');
  assert.equal(debutFinCle('court'), '…');
});

test('reprise des clés existantes : Claude en tête, Mistral ensuite, une seule fois par source', () => {
  const r = reprendreCles([], { claude: 'sk-ant-essai', mistral: 'abcdEFGHijklMNOPqrstUVWXyz012345' }, []);
  assert.deepEqual(r.liste.map(f => [f.id, f.nom, f.format]), [['anthropic', 'Claude', 'anthropic'], ['mistral', 'Mistral', 'openai']]);
  assert.deepEqual(r.ajoutes, ['Claude', 'Mistral']);
  assert.deepEqual([...r.faites].sort(), ['claude', 'mistral']);
  // une clé retirée par l'utilisateur ne revient pas
  const r2 = reprendreCles([], { claude: null, mistral: 'abcdEFGHijklMNOPqrstUVWXyz012345' }, ['claude', 'mistral']);
  assert.deepEqual(r2.liste, []); assert.deepEqual(r2.ajoutes, []);
  // déjà présent dans le coffre : pas de doublon, la source est notée
  const deja = [{ id: 'mistral-2', nom: 'Mistral', format: 'openai' as const, url: 'https://api.mistral.ai/v1', cle: 'x' }];
  const r3 = reprendreCles(deja, { claude: null, mistral: 'autre' }, []);
  assert.equal(r3.liste.length, 1); assert.deepEqual(r3.faites, ['mistral']);
  // clé introuvable : rien de noté, on réessaiera
  assert.deepEqual(reprendreCles([], { claude: null, mistral: null }, []).faites, []);
});

test('clé Claude d\'un autre vault : trouvée dans le stockage local partagé, seulement si elle est sans ambiguïté', () => {
  const k1 = 'sk-ant-api03-' + 'a'.repeat(40), k2 = 'sk-ant-api03-' + 'b'.repeat(40);
  // une seule clé, quel que soit l'emballage (texte, JSON)
  assert.equal(cleClaudeDansStockage([['x-autre', 'rien'], ['abc123-secrets', JSON.stringify({ 'api-magnatabula': k1 })]], 'api-magnatabula'), k1);
  assert.equal(cleClaudeDansStockage([['abc123-secret-api-magnatabula', k1]], 'api-magnatabula'), k1);
  // deux clés différentes : celle qui porte l'identifiant du secret
  assert.equal(cleClaudeDansStockage([['v1-secret-api-magnatabula', k1], ['v2-autre-plugin', k2]], 'api-magnatabula'), k1);
  // deux clés sans repère : rien
  assert.equal(cleClaudeDansStockage([['v1-a', k1], ['v2-b', k2]], 'api-magnatabula'), null);
  // rien qui ressemble à une clé (valeur chiffrée par Obsidian) : rien
  assert.equal(cleClaudeDansStockage([['v1-secret-api-magnatabula', 'djEwXy4vSGFzaA==']], 'api-magnatabula'), null);
});

test('trousseau d\'Obsidian d\'un autre vault : déchiffré, la clé rangée sous l\'identifiant du secret est reprise', () => {
  const k = 'sk-ant-api03-' + 'c'.repeat(40), autre = 'sk-ant-api03-' + 'd'.repeat(40);
  const chiffre = (o: object) => JSON.stringify(Buffer.from('X' + JSON.stringify(o)).toString('base64'));   // comme saveLocalStorage
  const dechiffrer = (b64: string) => { const t = Buffer.from(b64, 'base64').toString(); if (!t.startsWith('X')) throw new Error('illisible'); return t.slice(1); };
  const ls: [string, string][] = [
    ['aaaa1111-secrets-encrypted', chiffre({ 'api-magnatabula': k, 'autre-cle': autre })],
    ['bbbb2222-secrets-encrypted', JSON.stringify('cGFzIGxpc2libGU=')],   // illisible : ignoré
    ['cccc3333-secrets-encrypted', chiffre({})],                          // vault de test, vide
    ['aaaa1111-secrets-meta', JSON.stringify({ 'api-magnatabula': { lastAccess: 1 } })],
  ];
  assert.equal(cleClaudeDesTrousseaux(ls, 'api-magnatabula', dechiffrer, 'cccc3333'), k);
  // deux vaults avec deux clés différentes sous le même identifiant : rien
  const deux: [string, string][] = [...ls, ['dddd4444-secrets-encrypted', chiffre({ 'api-magnatabula': autre })]];
  assert.equal(cleClaudeDesTrousseaux(deux, 'api-magnatabula', dechiffrer, 'cccc3333'), null);
  // ancien format en clair (« <id>-secrets »)
  assert.equal(cleClaudeDesTrousseaux([['eeee5555-secrets', JSON.stringify({ 'api-magnatabula': k })]], 'api-magnatabula', dechiffrer), k);
  // le trousseau du vault courant n'est pas lu
  assert.equal(cleClaudeDesTrousseaux([['cccc3333-secrets-encrypted', chiffre({ 'api-magnatabula': k })]], 'api-magnatabula', dechiffrer, 'cccc3333'), null);
});

test('Haiku remplacé une fois par le modèle de la charte (Sonnet) ; un autre choix n\'est pas touché', () => {
  const choix = { correcteur: { fournisseur: 'anthropic', modele: 'claude-haiku-4-5-20251001' }, resumeur: { fournisseur: 'openrouter', modele: 'openai/gpt-6.2-sol' }, guide: { fournisseur: 'anthropic', modele: 'claude-opus-5-5' } };
  const modeles = { correcteur: 'claude-haiku-4-5-20251001', resumeur: 'claude-sonnet-5-5', guide: 'claude-opus-5-5' };
  const r = sansHaiku(choix as any, modeles as any, { correcteur: 'claude-sonnet-5-5', resumeur: 'claude-sonnet-5-5', guide: 'claude-sonnet-5-5' } as any);
  assert.deepEqual(r.choix, { correcteur: { fournisseur: 'anthropic', modele: 'claude-sonnet-5-5' }, resumeur: { fournisseur: 'openrouter', modele: 'openai/gpt-6.2-sol' }, guide: { fournisseur: 'anthropic', modele: 'claude-opus-5-5' } });
  assert.equal(r.modeles.correcteur, 'claude-sonnet-5-5'); assert.equal(r.modeles.guide, 'claude-opus-5-5');
});

test('choix préférés : Luna pour le correcteur dès qu\'OpenRouter est dans le coffre, une seule fois', () => {
  const preferes = { correcteur: { hote: 'openrouter.ai', modele: 'openai/gpt-6-luna' } };
  const choix = { correcteur: { fournisseur: 'anthropic', modele: 'claude-sonnet-5-5' }, resumeur: { fournisseur: 'anthropic', modele: 'claude-sonnet-5-5' } };
  const claude = { ...CLAUDE_PAR_DEFAUT };
  // Pas d'OpenRouter : rien ne change, rien n'est marqué fait (on réessaiera).
  const a = choixPreferes(choix as any, [claude], preferes, []);
  assert.deepEqual(a.choix, choix); assert.deepEqual(a.faites, []);
  // OpenRouter ajouté (id libre) : le correcteur passe à Luna, le reste ne bouge pas.
  const or: Fournisseur = { id: 'openrouter-2', nom: 'OpenRouter', format: 'openai', url: 'https://openrouter.ai/api/v1' };
  const b = choixPreferes(choix as any, [claude, or], preferes, []);
  assert.deepEqual(b.choix.correcteur, { fournisseur: 'openrouter-2', modele: 'openai/gpt-6-luna' });
  assert.deepEqual(b.choix.resumeur, choix.resumeur);
  assert.deepEqual(b.faites, ['prefere:correcteur:openai/gpt-6-luna']);
  // Déjà fait : un changement manuel ultérieur est respecté.
  const manuel = { ...b.choix, correcteur: { fournisseur: 'anthropic', modele: 'claude-opus-5-5' } };
  const c = choixPreferes(manuel as any, [claude, or], preferes, b.faites);
  assert.deepEqual(c.choix.correcteur, manuel.correcteur); assert.deepEqual(c.faites, b.faites);
});
