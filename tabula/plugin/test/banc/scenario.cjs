const { chromium } = require('playwright');
const path = require('path');
const NOTE = `# IAS 37 — Provisions

Une provision est un passif dont l'échéance ou le montant est incertain. Elle doit être comptabilisé lorsque l'entreprise a une obligation actuelle et qu'une sortie de ressources est nécéssaire, selon $P = \\sum p_i x_i$ et [[IAS 37]]. La norme demande aussi que le montant retenu soit la meilleure estimation de la dépense attendue, revue à chaque date de clôture, afin que la charge reflète correctement le risque couru à cette date par l'entreprise concernée.

## Passifs éventuels

Les passifs éventuels ne sont pas comptabilisé au bilan mais mentionnés a la note annexe.`;
let ok = 0, ko = 0;
const verif = (c, m) => { if (c) { ok++; console.log('  ✓', m); } else { ko++; console.log('  ✗', m); } };
(async () => {
  const b = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium' }).catch(() => chromium.launch());
  const p = await b.newPage({ viewport: { width: 1000, height: 900 } });
  const erreurs = []; p.on('pageerror', e => erreurs.push(e.message)); p.on('console', m => m.type() === 'error' && erreurs.push(m.text()));
  await p.goto('file://' + path.resolve(__dirname, 'index.html'));
  await p.waitForFunction(() => window.pret);
  await p.evaluate(n => window.creer(n), NOTE);
  const attendre = (f, a) => p.waitForFunction(f, a, { timeout: 5000 });

  console.log('1. Pastille + Corriger');
  await p.evaluate(() => window.selectionner('Une provision est', 'IAS 37]].'));
  await p.waitForSelector('.mtb-pastille', { state: 'visible' });
  verif(await p.isVisible('.mtb-pastille'), 'pastille visible sur sélection');
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=correction]');
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  const sugg = await p.inputValue('.mtb-carte textarea');
  verif(sugg.includes('comptabilisée') && sugg.includes('nécessaire'), 'suggestion corrigée');
  verif(sugg.includes('$P = \\sum p_i x_i$') && sugg.includes('[[IAS 37]]'), 'formule et lien restaurés à l\'identique');
  verif(!(await p.evaluate(() => window.appels[0].m)).includes('\\sum'), 'l\'IA n\'a jamais vu la formule');
  verif((await p.evaluate(() => window.doc())).includes('comptabilisé lorsque'), 'note inchangée avant acceptation');
  await p.screenshot({ path: '/tmp/claude-0/b1-correction.png' });
  await p.fill('.mtb-carte textarea', sugg.replace('Une provision', 'Une PROVISION'));
  await p.click('.mtb-carte .mtb-accepter');
  let d = await p.evaluate(() => window.doc());
  verif(d.includes('Une PROVISION') && d.includes('comptabilisée lorsque') && d.includes('$P = \\sum p_i x_i$'), 'Accepter applique la retouche manuelle');
  verif((await p.evaluate(() => window.cartes().length)) === 0, 'carte fermée après acceptation');
  await p.evaluate(() => { window.vue.focus(); }); await p.keyboard.press('Control+z');
  verif((await p.evaluate(() => window.doc())).includes('comptabilisé lorsque'), 'Ctrl+Z annule l\'acceptation en une fois');

  console.log('2. Deux blocs (titres), indépendance, Annuler, édition ailleurs');

  await p.evaluate(() => window.reglages.tailleMax = 80);
  await p.evaluate(() => window.selectionner('Une provision est', 'note annexe.'));
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=correction]');
  await attendre(() => document.querySelectorAll('.mtb-carte textarea').length === 2);
  verif(true, 'deux cartes, une par section');
  await p.screenshot({ path: '/tmp/claude-0/b2-deux-blocs.png', fullPage: true });
  const avant = await p.evaluate(() => window.cartes().map(c => c.from));
  await p.evaluate(() => window.vue.dispatch({ changes: { from: 0, insert: 'Ajout en tête. ' } }));
  const apres = await p.evaluate(() => window.cartes().map(c => c.from));
  verif(apres[0] === avant[0] + 15 && apres[1] === avant[1] + 15, 'les cartes suivent leur bloc quand on écrit ailleurs');
  const pos = await p.evaluate(() => window.cartes()[1].to - 3);
  await p.evaluate(x => window.vue.dispatch({ changes: { from: x, insert: 'X' } }), pos);
  verif(await p.evaluate(() => window.cartes()[1].modifie && !window.cartes()[0].modifie), 'modifier un bloc ne marque que sa carte');
  verif(await p.isVisible('.mtb-carte >> text=texte d\'origine a été modifié'), 'avertissement « texte modifié » affiché');
  await p.locator('.mtb-carte').nth(1).locator('.mtb-annuler').click();
  verif((await p.evaluate(() => window.cartes().length)) === 1, 'Annuler ferme seulement cette carte');
  await p.locator('.mtb-carte').first().locator('.mtb-accepter').click();
  d = await p.evaluate(() => window.doc());
  verif(d.includes('comptabilisée lorsque') && d.includes('pas comptabilisé au bilan'), 'bloc 1 accepté, bloc 2 intact');

  console.log('3. Prompt sur une carte');
  await p.evaluate(() => window.reglages.tailleMax = 280);
  await p.evaluate(n => window.creer(n), NOTE);
  await p.evaluate(() => window.selectionner('Les passifs éventuels ne', 'note annexe.'));
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=correction]');
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  await p.click('.mtb-carte .mtb-prompt'); await p.fill('.mtb-carte .mtb-input', 'plus concis'); await p.keyboard.press('Enter');
  await attendre(() => document.querySelector('.mtb-carte textarea')?.value.startsWith('Version réécrite'));
  verif(true, 'nouvelle version dans la même carte');
  verif((await p.evaluate(() => window.appels.at(-1).m)).includes('CONSIGNE : plus concis'), 'seul ce bloc est renvoyé avec la consigne');
  await p.click('.mtb-carte .mtb-annuler');

  console.log('4. Résumer : éléments clés → validation → résumé → réintégrer');
  await p.evaluate(() => window.vue.dispatch({ changes: { from: window.doc().indexOf('Une provision'), to: window.doc().indexOf('Une provision') + 13, insert: 'Une **provision**' } }));
  await p.evaluate(() => window.selectionner('Une **provision**', 'concernée.'));
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=resume]');
  await attendre(() => document.querySelector('.mtb-elements'));
  const chips = await p.$$eval('.mtb-element', e => e.map(x => x.textContent));
  verif(chips[0] === 'provision (marqué)' && chips.includes('obligation actuelle'), 'terme en gras imposé + éléments proposés');
  verif(await p.$eval('.mtb-element.mtb-impose input', i => i.disabled), 'terme marqué non décochable');
  await p.locator('.mtb-element', { hasText: 'passif' }).first().locator('input').uncheck();
  await p.fill('.mtb-elements + .mtb-ligne-prompt input', 'montant incertain'); await p.keyboard.press('Enter');
  await attendre(() => [...document.querySelectorAll('.mtb-element')].some(e => e.textContent.includes('montant incertain')));
  await p.screenshot({ path: '/tmp/claude-0/b4-elements.png' });
  await p.click('.mtb-carte .mtb-accepter');
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  const msg = await p.evaluate(() => window.appels.filter(a => a.agent === 'resumeur').at(-1).m);
  verif(msg.includes('montant incertain') && !/OBLIGATOIRES :[^\n]*; passif ;/.test(msg) && msg.includes('provision'), 'résumé demandé avec la liste validée');
  const res = await p.inputValue('.mtb-carte textarea');
  verif(res.includes('$P = \\sum p_i x_i$') && res.includes('[[IAS 37]]'), 'formule et lien gardés dans le résumé');
  verif(await p.isVisible('.mtb-carte >> text=Éléments absents'), 'élément validé absent signalé en orange');
  await p.click('.mtb-retire summary');
  await p.screenshot({ path: '/tmp/claude-0/b4-resume.png' });
  await p.click('.mtb-idee >> text=échéance incertaine');
  await attendre(() => window.appels.filter(a => a.agent === 'resumeur').at(-1).m.includes('IDÉES À RÉINTÉGRER : échéance incertaine'));
  verif(true, 'clic sur une idée retirée → résumé relancé avec l\'idée');
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  await p.click('.mtb-carte .mtb-annuler');

  console.log('5. Concepts');
  await p.evaluate(() => window.selectionner('Une **provision**', 'note annexe.'));
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=concepts]');
  await attendre(() => document.querySelector('.mtb-apercu'));
  const liens = await p.$$eval('.mtb-lien', e => e.map(x => x.textContent + (x.classList.contains('mtb-lien-ia') ? '*' : '')));
  verif(JSON.stringify(liens) === JSON.stringify(['provision', 'sortie de ressources', 'passifs éventuels']), 'liens : titre exact, variante d\'alias au pluriel ; titre de section et [[IAS 37]] ignorés → ' + JSON.stringify(liens));
  await p.screenshot({ path: '/tmp/claude-0/b5-concepts.png' });
  await p.click('.mtb-lien >> text=sortie de ressources');
  await p.click('.mtb-carte .mtb-accepter');
  d = await p.evaluate(() => window.doc());
  verif(d.includes('## [[Passif éventuel|Passifs éventuels]]') === false && d.includes('## Passifs éventuels'), 'pas de lien dans un titre');
  verif(!d.includes('[[Sortie de ressources') && d.includes('[[IAS 37]]'), 'lien retiré par clic non posé');
  console.log('   doc:', JSON.stringify(d.slice(d.indexOf('Une **'), d.indexOf('Une **') + 60)));

  console.log('6. Mémorisation et restauration');
  await p.evaluate(n => window.creer(n), NOTE);
  // Découpage par paragraphe : les étapes précédentes peuvent laisser des cartes non validées dans le store — on repart propre.
  await p.evaluate(() => { window.moteur.store = {}; window.moteur.orphelines = []; });
  await p.evaluate(() => window.selectionner('Les passifs éventuels ne', 'note annexe.'));
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=correction]');
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  const store = await p.evaluate(() => JSON.stringify(window.moteur.store));
  await p.evaluate(d => { window.creer('Texte ajouté avant.\n' + d); }, await p.evaluate(() => window.doc()));
  verif((await p.evaluate(() => window.cartes().length)) === 0, 'nouvel éditeur vide (note rouverte)');
  await p.evaluate(s => { window.moteur.store = JSON.parse(s); window.moteur.restaurer(window.vue); }, store);
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  const c = await p.evaluate(() => window.cartes()[0]);
  verif(await p.evaluate(c => window.doc().slice(c.from, c.to).startsWith('Les passifs éventuels'), c), 'carte replacée sur son texte d\'origine');
  await p.evaluate(s => { window.creer('Note réécrite entièrement.'); window.moteur.store = JSON.parse(s); window.moteur.restaurer(window.vue); }, store);
  verif((await p.evaluate(() => window.moteur.orphelines.length)) === 1, 'texte introuvable → suggestion orpheline');

  console.log('7. Prompt libre');
  await p.evaluate(n => window.creer(n), NOTE);
  await p.evaluate(() => { window.consigne = 'traduis en anglais'; window.selectionner('Les passifs éventuels ne', 'note annexe.'); });
  await p.click('.mtb-pastille'); await p.click('#menu button[data-a=prompt_libre]');
  await attendre(() => document.querySelector('.mtb-carte textarea'));
  verif((await p.evaluate(() => window.appels.at(-1).m)).includes('CONSIGNE : traduis en anglais'), 'prompt libre envoyé');

  verif(erreurs.length === 0, 'aucune erreur JavaScript' + (erreurs.length ? ' : ' + erreurs.join(' | ') : ''));
  console.log(`\n${ok} réussis, ${ko} échoués`);
  await b.close(); process.exit(ko ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
