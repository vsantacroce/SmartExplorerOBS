import { test } from 'node:test';
import assert from 'node:assert/strict';
import { proteger, restaurer, versOrigine, reperesDe, marquesObligatoires } from '../src/core/protection';
import { normaliserMot, contientTerme, compterMots } from '../src/core/normalise';
import { decouper, phrases, appliquerCoupes, sectionsParTitres } from '../src/core/decoupage';
import { verifierReperes, memeStructure, ecart, termesManquants, cibleLongueur, formePucesOk } from '../src/core/controles';
import { correspondancesCode, integrerIA, appliquerLiens, controleSansLiens, ciblesDejaLiees, ajouterLienManuel, Lien } from '../src/core/concepts';
import { extraireDiapos, entreesDepuisTitres, entreesDepuisListe, construirePlan, serialiserPlan, analyserPlan, transformerNote, scannerCouverture, comparer } from '../src/core/plan';
import { controlerPropositions, appliquerFormules, contenuFiche, nomValide } from '../src/core/formules';
import { controlerSynthese, assemblerSynthese } from '../src/core/synthese';
import { controlerThemes, controlerExtraits, creerFicheConcept, decouperFiche, ajouterAFiche, zoneVincentIntacte, blocsExistants, blocAtlas, bandeFormule, latexDe } from '../src/core/atlas';

const NOTE = `---\ntags: [a]\n---\n# Provisions\nUne provision $P = \\sum p_i x_i$ selon [[IAS 37]], voir \`code\` et https://ifrs.org/x.\n$$\na^2\n$$\nPrix 5$ et #tag.`;

test('protection : aller-retour exact et positions', () => {
  const p = proteger(NOTE, true);
  assert.equal(restaurer(p.texte, p.zones), NOTE);
  assert.ok(!p.texte.includes('\\sum') && !p.texte.includes('IAS 37') && !p.texte.includes('https'));
  assert.ok(p.texte.includes('5$'));
  for (const z of p.zones) assert.equal(NOTE.slice(z.origDebut, z.origDebut + z.original.length), z.original);
  const i = p.texte.indexOf('Prix');
  assert.equal(NOTE.slice(versOrigine(i, p.zones), versOrigine(i, p.zones) + 4), 'Prix');
  assert.throws(() => proteger('déjà ⟦P1⟧'));
});

test('protection : frontmatter seulement en début de note', () => {
  const p = proteger('---\na: 1\n---\nx', false);
  assert.ok(p.texte.startsWith('---'));
});

test('marques obligatoires', () => {
  assert.deepEqual(marquesObligatoires('**Provision** et ==passif éventuel== et __goodwill__'), ['Provision', 'goodwill', 'passif éventuel']);
});

test('normalisation : pluriels, accents, -aux, élisions', () => {
  assert.equal(normaliserMot('Provisions'), normaliserMot('provision'));
  assert.equal(normaliserMot('capitaux'), normaliserMot('capital'));
  assert.equal(normaliserMot('travaux'), normaliserMot('travail'));
  assert.equal(normaliserMot('réseaux'), normaliserMot('reseau'));
  assert.ok(contientTerme("le calcul de l'actif net", 'Actif net'));
  assert.ok(contientTerme('les Événements postérieurs', 'événement postérieur'));
  assert.ok(!contientTerme('valeur nette', 'valeur actuelle nette'));
  assert.equal(compterMots("L'actif ⟦P1⟧ vaut 10 CHF."), 5);
});

test('découpage : sous la taille max → un bloc', async () => {
  const r = await decouper('  Un petit texte.  ', { tailleMax: 280, tolerance: 1.2, mode: 'taille' });
  assert.deepEqual(r.blocs, [{ debut: 2, fin: 17 }]);
});

test('découpage : titres respectés puis règles', async () => {
  const para = (n: number, mot: string) => Array.from({ length: n }, (_, i) => `${mot}${i} est une phrase.`).join(' ');
  const t = `# A\n${para(10, 'a')}\n\n# B\n${para(40, 'b')}\n\n${para(40, 'c')}`;
  const r = await decouper(t, { tailleMax: 100, tolerance: 1.2, mode: 'taille' });
  const textes = r.blocs.map(b => t.slice(b.debut, b.fin));
  assert.ok(textes[0].startsWith('# A'));
  assert.ok(textes[1].startsWith('# B'));
  assert.ok(textes.every(x => compterMots(x) <= 100 * 1.2));
  assert.ok(!textes.some(x => x.includes('# A') && x.includes('# B')));
  // Tout le texte non blanc est couvert, dans l'ordre, sans chevauchement.
  for (let i = 1; i < r.blocs.length; i++) assert.ok(r.blocs[i].debut >= r.blocs[i - 1].fin);
  assert.equal(r.blocs.map(b => t.slice(b.debut, b.fin)).join('').replace(/\s/g, ''), t.replace(/\s/g, ''));
});

test('découpage : coupes IA validées, invalides → repli', async () => {
  const t = Array.from({ length: 30 }, (_, i) => `Phrase numéro ${i} sur un sujet.`).join(' ');
  const ph = phrases(t, { debut: 0, fin: t.length });
  assert.equal(ph.length, 30);
  assert.ok(appliquerCoupes(t, ph, [10, 20], 100, 1.2));
  assert.equal(appliquerCoupes(t, ph, [20, 10], 100, 1.2), null);
  assert.equal(appliquerCoupes(t, ph, [29, 30], 100, 1.2), null);
  const ok = await decouper(t, { tailleMax: 100, tolerance: 1.2, mode: 'taille', decoupeurIA: async () => [10, 20] });
  assert.equal(ok.blocs.length, 3); assert.equal(ok.replisRegles, 0);
  const ko = await decouper(t, { tailleMax: 100, tolerance: 1.2, mode: 'taille', decoupeurIA: async () => [2] });
  assert.equal(ko.replisRegles, 1); assert.ok(ko.blocs.length >= 2);
  const err = await decouper(t, { tailleMax: 100, tolerance: 1.2, mode: 'taille', decoupeurIA: async () => { throw new Error('x'); } });
  assert.equal(err.replisRegles, 1);
});

test('phrases : abréviations et puces', () => {
  const t = '- premier point\n- second point. Suite ici\nM. Dupont arrive, p. ex. demain. Il part.';
  const ph = phrases(t, { debut: 0, fin: t.length }).map(p => p.texte);
  assert.deepEqual(ph, ['- premier point', '- second point.', 'Suite ici', 'M. Dupont arrive, p. ex. demain.', 'Il part.']);
});

test('contrôles', () => {
  assert.ok(verifierReperes(['⟦P1⟧', '⟦P2⟧'], 'a ⟦P2⟧ b ⟦P1⟧').ok);
  const v = verifierReperes(['⟦P1⟧', '⟦P2⟧'], 'a ⟦P1⟧ ⟦P1⟧ ⟦P9⟧');
  assert.deepEqual([v.manquants, v.doublons, v.inventes], [['⟦P2⟧'], ['⟦P1⟧'], ['⟦P9⟧']]);
  assert.ok(memeStructure('# T\n- a\ntexte', '# T corrigé\n- b\ntexte'));
  assert.ok(!memeStructure('# T\n- a', '# T\na'));
  assert.ok(ecart('elle doit être comptabilisé', 'elle doit être comptabilisée') < 0.05);
  assert.deepEqual(termesManquants(['provisions', 'IAS 37', 'goodwill'], 'Les Provisions selon IAS 37.'), ['goodwill']);
  assert.deepEqual(cibleLongueur(200, 40), { cible: 80, min: 68, max: 92 });
  assert.ok(formePucesOk('- a\n- b ⟦P1⟧\n⟦P2⟧\n# Titre'));
  assert.ok(!formePucesOk('- a\nphrase'));
});

test('concepts : code, première occurrence, plus long d abord, exclusions', () => {
  const concepts = [
    { titre: 'Provision', variantes: ['provisions pour risques'] },
    { titre: 'Valeur actuelle nette', variantes: ['VAN'] },
    { titre: 'Valeur', variantes: [] },
    { titre: 'IAS 37', variantes: [] },
    { titre: 'Note courante', variantes: [] },
  ];
  const src = `# Provision en titre\nLes provisions pour risques et la VAN. Une provision encore. La valeur actuelle nette et la valeur. Voir [[IAS 37]]. Note courante.`;
  const p = proteger(src);
  const liens = correspondancesCode(p.texte, concepts, ciblesDejaLiees(p.zones), 'Note courante');
  const vus = liens.map(l => `${l.concept}:${l.texte}`);
  assert.deepEqual(vus, ['Provision:provisions pour risques', 'Valeur actuelle nette:VAN', 'Valeur:valeur']);
  const avec = appliquerLiens(p.texte, liens);
  assert.ok(avec.includes('[[Provision|provisions pour risques]]') && avec.includes('[[Valeur actuelle nette|VAN]]') && avec.includes('[[Valeur|valeur]]'));
  assert.ok(avec.startsWith('# Provision en titre'));
  assert.ok(controleSansLiens(p.texte, avec, liens));
  assert.equal(restaurer(avec, p.zones).includes('[[IAS 37]]'), true);
  // IA : concept inconnu, passage absent, doublon → écartés ; passage valide → gardé.
  const ia = integrerIA(p.texte, liens, [
    { concept: 'Inventé', passage: 'risques' },
    { concept: 'IAS 37', passage: 'absent' },
    { concept: 'Provision', passage: 'provision' },
    { concept: 'Note courante', passage: 'encore' },
  ], concepts);
  assert.equal(ia.ecartes, 3);
  assert.ok(ia.liens.some(l => l.concept === 'Note courante' && l.source === 'ia'));
});

test('concepts : lien manuel — trouvé, bords de mots, refus précis, réactivation, chevauchements', () => {
  const src = `# Stratégie en titre\nLa stratégie retenue guide le contrôle. Une restratégie n'existe pas. Voir $formule$.`;
  const p = proteger(src);
  const base: Lien[] = [];

  // Trouvé : hors titre (le titre est interdit), à bords de mots (pas « restratégie »).
  const r1 = ajouterLienManuel(p.texte, p.zones, base, 'stratégie retenue');
  assert.ok(r1.ok);
  if (r1.ok) {
    const l = r1.liens[0];
    assert.equal(l.source, 'manuel');
    assert.equal(l.concept, 'stratégie retenue');
    const avec = appliquerLiens(p.texte, r1.liens);
    assert.ok(avec.includes('[[stratégie retenue]]'));
    assert.ok(controleSansLiens(p.texte, avec, r1.liens));
  }

  // Refus : vide, plusieurs lignes, marque protégée, caractère interdit, introuvable.
  for (const [passage, bout] of [['  ', 'Sélectionne'], ['a\nb', 'une seule ligne'], ['formule', 'zone intouchable'], ['a:b', 'interdit dans un titre'], ['absent du texte', 'introuvable']] as const) {
    const r = ajouterLienManuel(p.texte, p.zones, base, passage);
    assert.ok(!r.ok && r.motif.includes(bout), `${passage} → ${r.ok ? 'ok?!' : r.motif}`);
  }

  // Même concept déjà dans la liste (inactif) → réactivé, pas de doublon.
  const existant: Lien[] = [{ concept: 'Stratégie Retenue', debut: 24, fin: 41, texte: 'stratégie retenue', source: 'code', actif: false }];
  const r2 = ajouterLienManuel(p.texte, p.zones, existant, 'stratégie retenue');
  assert.ok(r2.ok && r2.liens.length === 1 && r2.liens[0].actif && r2.liens[0].source === 'code');

  // Chevauchement avec un lien ACTIF → occurrence bloquée, donc introuvable.
  const actif: Lien[] = [{ concept: 'Autre', debut: p.texte.indexOf('stratégie retenue'), fin: p.texte.indexOf('stratégie retenue') + 17, texte: 'stratégie retenue', source: 'code', actif: true }];
  const r3 = ajouterLienManuel(p.texte, p.zones, actif, 'retenue');
  assert.ok(!r3.ok);

  // Sélection faite dans le texte AFFICHÉ (restauré) : « Voir » précède la formule protégée — trouvable quand même.
  const r5 = ajouterLienManuel(p.texte, p.zones, base, 'Voir');
  assert.ok(r5.ok && r5.liens.some(l => l.concept === 'Voir' && l.source === 'manuel'));

  // Chevauchement avec un lien INACTIF → l'inactif est retiré, le manuel prend la place.
  const inactif: Lien[] = [{ ...actif[0], actif: false }];
  const r4 = ajouterLienManuel(p.texte, p.zones, inactif, 'retenue');
  assert.ok(r4.ok);
  if (r4.ok) {
    assert.equal(r4.liens.length, 1);
    assert.equal(r4.liens[0].concept, 'retenue');
  }
});

test('plan : construction, sérialisation aller-retour, transformation, couverture, comparaison', () => {
  const note = `# Cours X — Partie 2

### Diapo 1 — AGENDA
- 10. Le taux de capitalisation
- 11. Les principales méthodes d'évaluation

### Diapo 3 — 10. Le taux de capitalisation
Contenu.

### Diapo 4 — Principales méthodes d'évaluation
a

### Diapo 5 — Principales méthodes d'évaluation
b

### Diapo 6 — Principales méthodes d'évaluation
c

### Diapo 7 — (sans titre)
fin
`;
  // Extraction : diapos, numérotées, répétées.
  const diapos = extraireDiapos(note);
  assert.equal(diapos.length, 6);
  const t = entreesDepuisTitres(diapos);
  assert.deepEqual(t.numerotees, [{ numero: '10', titre: 'Le taux de capitalisation' }]);
  assert.deepEqual(t.repetees, ['Principales méthodes d\'évaluation']);
  // Lignes numérotées d'une source libre (agenda / descriptif).
  const liste = entreesDepuisListe(note);
  assert.deepEqual(liste.map(x => x.numero), ['10', '11']);

  // Construction : la première source fixe le titre, une autre formulation deviendrait alias ; provisoires ajoutés.
  const plan = construirePlan('MAS1_Contrôle Stratégique', [
    { nom: 'agenda', entrees: liste },
    { nom: 'titres', entrees: t.numerotees, provisoires: t.repetees },
  ], '2026-10-16');
  assert.deepEqual(plan.entrees.map(e => e.id), ['CS-10', 'CS-11', 'CS-X1']);
  assert.equal(plan.entrees[2].etat, 'provisoire');

  // Sérialisation → analyse : aller-retour exact des entrées.
  const fichier = serialiserPlan(plan);
  const relu = analyserPlan(fichier)!;
  assert.deepEqual(relu.entrees, plan.entrees);
  assert.equal(analyserPlan('---\ntype: plan\n---\n# plan du prof'), null);   // pas le nôtre

  // Transformation : titre numéroté transformé (numéro de diapo gardé en <small>), groupe répété → chapitre, marques posées.
  const r = transformerNote(note, plan.entrees);
  assert.equal(r.titres, 1);
  assert.equal(r.chapitres, 1);
  assert.ok(r.texte.includes('### 10. Le taux de capitalisation <small>diapo 3</small>\n%% plan: CS-10 %%'));
  assert.ok(r.texte.includes('## Principales méthodes d\'évaluation\n%% plan: CS-X1 %%'));
  assert.ok(r.texte.includes('### Diapo 4 — Principales méthodes d\'évaluation'));   // les diapos du groupe restent
  assert.ok(r.texte.includes('### Diapo 1 — AGENDA'));                               // AGENDA intouché
  // Idempotent : rejouer sur le résultat ne change rien.
  const r2 = transformerNote(r.texte, plan.entrees);
  assert.equal(r2.titres + r2.chapitres, 0);
  assert.equal(r2.texte, r.texte);

  // Couverture reconstruite depuis les marques.
  scannerCouverture(plan, [{ chemin: 'Cours/Partie 2.md', contenu: r.texte }]);
  assert.equal(plan.entrees.find(e => e.id === 'CS-10')!.etat, 'mappé');
  // La cible porte l'ancre du titre : un clic ouvre le cours à l'endroit exact (le <small> est retiré de l'ancre).
  assert.deepEqual(plan.entrees.find(e => e.id === 'CS-10')!.couvertPar, ['Partie 2#10. Le taux de capitalisation']);
  assert.equal(plan.entrees.find(e => e.id === 'CS-11')!.etat, 'à mapper');
  // Sérialisation : l'entrée mappée a son titre cliquable, et l'aller-retour reste exact.
  const f2 = serialiserPlan(plan);
  assert.ok(f2.includes('[[Partie 2#10. Le taux de capitalisation|Le taux de capitalisation]] `CS-10` — mappé'));
  assert.deepEqual(analyserPlan(f2)!.entrees, plan.entrees);

  // Comparaison : renumérotation/retrait/reformulation — ID stables, rien d'effacé.
  const chg = comparer(plan, [
    { numero: '10', titre: 'Taux de capitalisation et actualisation' },   // reformulée → alias
    { numero: '12', titre: 'Nouvelle entrée' },                           // ajoutée
  ], '2026-10-20');
  assert.equal(chg.ajoutees.length, 1);
  assert.ok(chg.reformulees[0].includes('CS-10'));
  const e11 = plan.entrees.find(e => e.id === 'CS-11')!;
  assert.ok(e11.etat.startsWith('retirée 2026-10-20'));
  assert.ok(plan.entrees.some(e => e.id === 'CS-12'));
});

test('formules : contrôle des propositions, remplacement, fiche, noms refusés', () => {
  const texte = `# Rentabilité en titre : ROI = x
Le retour sur investissement se calcule ainsi : ROI = bénéfice net / capitaux investis. Ensuite :
$$VAN = \\sum_{t=1}^{n} \\frac{CF_t}{(1+r)^t} - I_0$$
Un pourcentage isolé : 12 %.`;
  const { retenues, ecartees } = controlerPropositions(texte, [
    { nom: 'ROI', latex: 'ROI = \\frac{\\text{bénéfice net}}{\\text{capitaux investis}}', passage: 'ROI = bénéfice net / capitaux investis' },
    { nom: 'VAN', latex: '$$VAN = \\sum_{t=1}^{n} \\frac{CF_t}{(1+r)^t} - I_0$$', passage: '$$VAN = \\sum_{t=1}^{n} \\frac{CF_t}{(1+r)^t} - I_0$$' },
    { nom: 'Formule du ROI', latex: 'x', passage: 'ROI' },                    // nom avec « formule » → refusé
    { nom: 'Taux:interne', latex: 'x', passage: 'Ensuite' },                  // caractère interdit → refusé
    { nom: 'Absent', latex: 'x', passage: 'nulle part dans le texte' },       // introuvable → refusé
    { nom: 'roi', latex: 'x', passage: 'capitaux investis' },                 // doublon de nom (insensible à la casse) → refusé
  ]);
  assert.deepEqual(retenues.map(r => r.nom), ['ROI', 'VAN']);
  assert.equal(retenues[1].latex.includes('$$'), false);                      // $$ retirés du latex
  assert.equal(ecartees.length, 4);

  // Le passage du titre (# …) serait refusé même s'il existe.
  const t2 = controlerPropositions(texte, [{ nom: 'Titre', latex: 'x', passage: '# Rentabilité en titre : ROI = x' }]);
  assert.equal(t2.retenues.length, 0);

  // Remplacement par les intégrations, avec un nom édité par l'utilisateur.
  const res = appliquerFormules(texte, retenues, [{ index: 0, nom: 'ROI' }, { index: 1, nom: 'Valeur actuelle nette' }]);
  assert.ok(res.includes('ainsi : ![[ROI (formule)]].'));
  assert.ok(res.includes('![[Valeur actuelle nette (formule)]]'));
  assert.ok(!res.includes('$$VAN'));
  assert.ok(res.includes('12 %'));                                            // le reste du texte est intact

  // Fiche : callout vert avec le nom cliquable et la formule.
  const fiche = contenuFiche('ROI', 'ROI = \\frac{a}{b}');
  assert.ok(fiche.includes('type: formule'));
  assert.ok(fiche.includes('> [!formule] [[ROI (formule)]]'));
  assert.ok(fiche.includes('> $$ROI = \\frac{a}{b}$$'));

  // nomValide : les motifs précis.
  assert.ok(nomValide('')!.includes('vide'));
  assert.ok(nomValide('a|b')!.includes('interdit'));
  assert.equal(nomValide('Coût moyen pondéré du capital'), null);
});

test('découpage : mode paragraphe — un bloc par paragraphe, petits paragraphes fusionnés, titre collé', async () => {
  const t = `# Titre

Premier paragraphe qui contient largement assez de mots pour vivre tout seul dans son bloc, sans être fusionné avec le paragraphe qui le suit, puisque le minimum est dépassé ici sans difficulté particulière.

Court.

Deuxième vrai paragraphe, lui aussi assez long pour exister seul : il doit former son propre bloc, distinct du premier, pour que chaque carte reste comparable au texte qu'elle corrige dans la note.`;
  const r = await decouper(t, { tailleMax: 280, tolerance: 1.2, mode: 'paragraphe', minMots: 10 });
  assert.equal(r.iaUtilisee, false);
  assert.equal(r.blocs.length, 2);                                           // titre collé au 1er ; « Court. » fusionné
  assert.ok(t.slice(r.blocs[0].debut, r.blocs[0].fin).startsWith('# Titre'));
  assert.ok(t.slice(r.blocs[1].debut, r.blocs[1].fin).startsWith('Court.')); // trop court → fusionné avec le paragraphe suivant
});

test('synthèse : contrôle des formules et de la compression, assemblage propre', () => {
  const source = `# Cours\n\nTexte du cours avec une formule :\n\n$$ROE = \\frac{a}{b}$$\n\n` + 'mot '.repeat(80);
  // Formule absente → relance avec la formule en manquant.
  const ko = controlerSynthese(source, 'Une synthèse courte sans la formule.');
  assert.ok(ko && ko.motif.includes('formule') && ko.manquants![0].includes('ROE'));
  // Formule présente mais synthèse trop longue → relance compression.
  const long = '$$ROE = \\frac{a}{b}$$\n' + 'bla '.repeat(90);
  assert.ok(controlerSynthese(source, long)!.motif.includes('condense'));
  // Conforme → null.
  const okp = '## L\'essentiel\n- point\n\n$$ROE = \\frac{a}{b}$$\n- règle';
  assert.equal(controlerSynthese(source, okp), null);
  // Assemblage : frontmatter, titre, repères résiduels retirés.
  const note = assemblerSynthese('Séance 10', 'Cours/Séance 10.md', '# Doublon\n\n## L\'essentiel ⟦P3⟧\n- a\n\n\n\n- b', '2026-10-18');
  assert.ok(note.startsWith('---\ntype: synthese'));
  assert.ok(note.includes('source: "[[Séance 10]]"'));
  assert.ok(note.includes('# Synthèse — Séance 10'));
  assert.ok(!note.includes('⟦P3⟧') && !note.includes('# Doublon'));
  assert.ok(!note.includes('\n\n\n'));
});

test('atlas : contrôles thèmes/extraits, zones de fiche, ajout sûr, anti-doublon', () => {
  // Thèmes : source réelle exigée, concepts filtrés, doublons écartés.
  const th = controlerThemes([
    { nom: 'Évaluation d\'entreprise', sources: ['10. Le taux de capitalisation'], concepts: ['Goodwill', 'Inconnu'] },
    { nom: 'Sans source', sources: ['chapitre inventé'], concepts: ['Goodwill'] },
    { nom: 'Évaluation d\'entreprise', sources: ['10. Le taux de capitalisation'], concepts: [] },
  ], ['10. Le taux de capitalisation', 'Introduction'], ['Goodwill']);
  assert.equal(th.retenus.length, 1);
  assert.deepEqual(th.retenus[0].concepts, ['Goodwill']);
  assert.equal(th.rejets.length, 2);

  // Extraits : copiste contrôlé — passage recollé de la note accepté, passage inventé rejeté.
  const note = 'Le goodwill est l\'écart entre le prix payé   et la juste valeur des actifs nets. Il se teste chaque année.';
  const ex = controlerExtraits(note, [
    { concept: 'goodwill', type: 'definition', passage: 'Le goodwill est l\'écart entre le prix payé et la juste valeur des actifs nets.' },
    { concept: 'Goodwill', type: 'piege', passage: 'Le goodwill s\'amortit sur 5 ans.' },
    { concept: 'Autre', type: 'definition', passage: 'Il se teste chaque année.' },
  ], ['Goodwill']);
  assert.equal(ex.retenus.length, 1);
  assert.equal(ex.retenus[0].concept, 'Goodwill');          // casse normalisée vers le nom canonique
  assert.equal(ex.rejets.length, 2);

  // Fiche : création, découpe en zones, ajout qui préserve la zone de l'utilisateur octet pour octet.
  const fiche = creerFicheConcept('Goodwill', 'Contrôle Stratégique', 'Évaluation d\'entreprise', [], [bandeFormule('Goodwill')], [blocAtlas('definition', 'Définition', 'S04', ex.retenus[0].passage, 'S04', '2026-10-18')]);
  assert.ok(fiche.includes('![[Goodwill (formule)]]') && fiche.indexOf('![[') < fiche.indexOf('# Goodwill'));
  const z = decouperFiche(fiche)!;
  assert.equal(z.titre, '# Goodwill');
  assert.ok(z.sectionAtlas.includes('## ⚡ Atlas') && z.sectionAtlas.includes('source:: [[S04]]'));
  // l'utilisateur écrit dans sa zone, Atlas ajoute : la zone reste intacte au caractère près.
  const avecNotes = fiche.replace('# Goodwill\n', '# Goodwill\nMa remarque à moi.\n');
  const apres = ajouterAFiche(avecNotes, [], [blocAtlas('exemple', 'Exemple', 'S05', 'Ex. : prix 100, actifs nets 80.', 'S05', '2026-10-18')])!;
  assert.ok(apres.includes('Ma remarque à moi.'));
  assert.ok(zoneVincentIntacte(avecNotes, apres));
  assert.ok(apres.includes('source:: [[S05]]'));
  // Anti-doublon : le bloc S04/Définition existe déjà.
  const deja = blocsExistants(apres);
  assert.ok(deja.has('Définition|S04') && deja.has('Exemple|S05'));
  // latexDe
  assert.equal(latexDe('selon $$x = y$$ dans la note'), 'x = y');
  assert.equal(latexDe('ratio $a/b$ en ligne'), 'a/b');
  assert.equal(latexDe('pas de maths ici'), null);
});

test('recherche : normalisation, contient, extraits autour (accents et casse ignorés)', () => {
  const { normaliserRecherche, contient, extraitsAutour } = require('../src/core/recherche');
  assert.equal(normaliserRecherche('  Écart   sur VOLUME '), ' ecart sur volume ');
  assert.ok(contient('La Dépréciation du goodwill', 'depreciation'));
  assert.ok(!contient('La Dépréciation du goodwill', 'amortissement'));
  const texte = 'Intro.\n\nL\'écart sur volume mesure l\'effet quantité. Plus loin, l\'écart sur volume revient.\n\nFin avec Écart Sur Volume encore.';
  const ex = extraitsAutour(texte, 'ecart sur volume', 2, 20);
  assert.equal(ex.length, 2);                                  // plafonné à max
  assert.ok(ex[0].includes('écart sur volume'));               // extrait tiré du texte d'origine, accents conservés
  assert.ok(ex[0].startsWith('…') || ex[0].startsWith('Intro'));
  assert.equal(extraitsAutour(texte, 'introuvable', 3).length, 0);
  assert.equal(extraitsAutour(texte, '   ', 3).length, 0);
});

test('diff : rejouer les opérations reconstruit le texte d\'après ; hunks = seulement les changements', () => {
  const { diffLignes, hunks } = require('../src/core/diff');
  const avant = '# Diapo 3\nTexte inchangé.\n# Diapo 4\nAutre texte.';
  const apres = '# 3. Les provisions <small>diapo 3</small>\n%% plan: C-3 %%\nTexte inchangé.\n# Diapo 4\nAutre texte.';
  const ops = diffLignes(avant, apres);
  // Reconstruction : les lignes 'egal' + 'plus' dans l'ordre = texte d'après.
  assert.equal(ops.filter((o: any) => o.type !== 'moins').map((o: any) => o.ligne).join('\n'), apres);
  // Les index 'plus' pointent dans les lignes d'après.
  const lignesApres = apres.split('\n');
  for (const o of ops) if (o.type === 'plus') assert.equal(lignesApres[o.index], o.ligne);
  const h = hunks(ops);
  assert.equal(h.length, 1);
  assert.deepEqual(h[0].moins, ['# Diapo 3']);
  assert.equal(h[0].plus.length, 2);
  assert.ok(h[0].plus[0].ligne.includes('Les provisions'));
  // Sans changement : aucun hunk.
  assert.equal(hunks(diffLignes(avant, avant)).length, 0);
});

// ───────── Discussion : note entière, passage mis en évidence, réponse à coller ─────────
import { mettreEnEvidence, messageQuestion, encadrerReponseIA } from '../src/core/recherche';
test('discussion : passage sélectionné entre ⟪ ⟫ dans la note entière', () => {
  assert.equal(mettreEnEvidence('Le goodwill est testé.', 3, 11), 'Le ⟪goodwill⟫ est testé.');
  assert.equal(mettreEnEvidence('Le goodwill est testé.', 11, 3), 'Le ⟪goodwill⟫ est testé.');
  assert.equal(mettreEnEvidence('abc', 1, 1), 'abc');
  assert.equal(mettreEnEvidence('abc', -5, 99), '⟪abc⟫');
  assert.equal(mettreEnEvidence('a ⟪b⟫ c', 0, 1), '⟪a⟫ «b» c');
});
test('discussion : message — note entière, sélection, coupe signalée seulement au-delà du plafond', () => {
  const note = 'Intro.\n' + 'x'.repeat(50000) + '\nLe goodwill est testé chaque année.';
  const i = note.indexOf('goodwill');
  const m = messageQuestion('IFRS 3', 'Cours/IFRS 3.md', note, { from: i, to: i + 8 }, 'Que veut dire ce mot ici ?', 600000);
  assert.ok(m.startsWith('NOTE ACTIVE : IFRS 3 (Cours/IFRS 3.md) — note entière\n---\nIntro.'));
  assert.ok(m.includes('Le ⟪goodwill⟫ est testé chaque année.\n---') && m.includes('PASSAGE MIS EN ÉVIDENCE (entre ⟪ et ⟫ dans la note) : goodwill'));
  assert.ok(m.includes('TOUTE la note') && m.endsWith('QUESTION : Que veut dire ce mot ici ?'));
  const sans = messageQuestion('N', 'N.md', note, null, 'Résume.', 600000);
  assert.ok(!sans.includes('PASSAGE MIS EN ÉVIDENCE') && !sans.includes('⟪') && sans.includes('chaque année.'));
  const coupe = messageQuestion('N', 'N.md', note, null, 'Q', 1000);
  assert.ok(coupe.includes('ATTENTION : note coupée après 1000 caractères') && !coupe.includes('chaque année'));
});
test('discussion : réponse copiée = encadré [!ia] daté', () => {
  assert.equal(encadrerReponseIA('Le goodwill…\n\n- point 1\r\n- point 2\n', '11.12.2026'),
    "> [!ia] 🤖 Réponse de l'IA · 11.12.2026\n> Le goodwill…\n>\n> - point 1\n> - point 2\n");
});

import { extraireRemplacement, placeDuPassage } from '../src/core/recherche';
test('discussion : modification du passage — autorisée dans le message, extraite de la réponse, placée sans deviner', () => {
  const m = messageQuestion('N', 'N.md', 'Le goodwil est testé.', { from: 3, to: 10 }, 'Corrige ce mot.', 1000, true);
  assert.ok(m.includes('MODIFICATION AUTORISÉE') && m.includes('<remplacement>'));
  assert.ok(!messageQuestion('N', 'N.md', 'Le goodwil est testé.', { from: 3, to: 10 }, 'Q', 1000).includes('MODIFICATION AUTORISÉE'));
  assert.ok(!messageQuestion('N', 'N.md', 'abc', null, 'Q', 1000, true).includes('MODIFICATION AUTORISÉE'));
  assert.deepEqual(extraireRemplacement('Il manque un l.\n\n<remplacement>\n⟪goodwill⟫\n</remplacement>\n\nVoilà.'), { reponse: 'Il manque un l.\n\nVoilà.', remplacement: 'goodwill' });
  assert.deepEqual(extraireRemplacement('Rien à changer.'), { reponse: 'Rien à changer.', remplacement: null });
  assert.deepEqual(extraireRemplacement('<remplacement>  </remplacement>'), { reponse: '', remplacement: null });
  assert.deepEqual(extraireRemplacement('a <remplacement>sans fin'), { reponse: 'a <remplacement>sans fin', remplacement: null });
  assert.deepEqual(placeDuPassage('Le goodwil est testé.', 3, 'goodwil'), { from: 3, to: 10 });
  assert.deepEqual(placeDuPassage('Ajout. Le goodwil est testé.', 3, 'goodwil'), { from: 10, to: 17 });      // texte ajouté avant : retrouvé, unique
  assert.equal(placeDuPassage('Le goodwill est testé.', 3, 'goodwil '), null);                               // passage modifié
  assert.equal(placeDuPassage('x goodwil y goodwil', 0, 'goodwil'), null);                                    // deux fois ailleurs : on ne devine pas
  assert.equal(placeDuPassage('abc', 0, ''), null);
});

// ───────── bouton flottant : insertion d'un bloc « ✍️ Mes notes » ─────────
import { insertionMesNotes, TITRE_BLOC } from '../src/core/mesnotes';
test('mes notes : bloc inséré après la ligne survolée, sans rien couper', () => {
  const poser = (L: string[], i: number) => { const r = insertionMesNotes(L, i); if (!r) return null; const a = L.slice(0, r.apresLigne + 1).join('\n'), b = L.slice(r.apresLigne + 1).join('\n');
    const texte = a + r.texte + (b ? '\n' + b : ''); return { texte, curseur: texte.slice(0, a.length + r.curseur) }; };
  const L = ['---', 'type: document', '---', '', '### Diapo 1', '', 'Texte de la diapo.', 'Suite collée.', '', '> [!info] Notion', '> définition', '', '```', 'code', '```', '$$', 'a^2', '$$', 'Fin.'];
  const r = poser(L, 6)!;
  assert.ok(r.texte.includes('Texte de la diapo.\n\n' + TITRE_BLOC + '\n> \n\nSuite collée.'));      // une ligne vide après : la suite ne rejoint pas le bloc
  assert.ok(r.curseur.endsWith(TITRE_BLOC + '\n> '));
  assert.ok(poser(L, 7)!.texte.includes('Suite collée.\n\n' + TITRE_BLOC + '\n> \n\n> [!info] Notion'));      // ligne vide après : pas de saut en plus
  assert.ok(poser(L, 5)!.texte.includes('### Diapo 1\n\n' + TITRE_BLOC + '\n> \n\nTexte de la diapo.'));          // ligne vide survolée
  assert.ok(poser(L, 9)!.texte.includes('> définition\n\n' + TITRE_BLOC + '\n> \n\n```'));                      // dans un encadré : après lui
  assert.ok(poser(L, 18)!.texte.endsWith('Fin.\n\n' + TITRE_BLOC + '\n> '));
  for (const i of [0, 1, 2, 12, 13, 14, 15, 16, 17]) assert.equal(insertionMesNotes(L, i), null);              // en-tête, code, formule
  assert.equal(poser(L, 99)!.texte, poser(L, 18)!.texte);
  assert.deepEqual(insertionMesNotes([], 0), { apresLigne: -1, texte: TITRE_BLOC + '\n> ', curseur: TITRE_BLOC.length + 3 });
  assert.ok(insertionMesNotes(['$$a$$ en ligne', 'x'], 1) !== null);
});

// ───────── étiquette devant le titre des encadrés (Concept :, Formule :, Point clé :) ─────────
import { etiquetteEncadre } from '../src/core/etiquettes';
test('étiquettes : le rôle de l\'encadré devant son titre, sans doublon', () => {
  assert.deepEqual(etiquetteEncadre('info', 'Transformations'), { prefixe: 'Concept : ', seul: false });
  assert.deepEqual(etiquetteEncadre('INFO', 'credit-impaired financial asset'), { prefixe: 'Concept : ', seul: false });
  assert.deepEqual(etiquetteEncadre('success', 'WACC'), { prefixe: 'Formule : ', seul: false });
  assert.deepEqual(etiquetteEncadre('formule', '[[VAN (formule)]]'), { prefixe: 'Formule : ', seul: false });
  assert.deepEqual(etiquetteEncadre('danger', 'Proposition 2'), { prefixe: 'Point clé : ', seul: false });
  for (const [type, titre] of [['info', 'Concept'], ['info', 'Définition'], ['info', 'Squelette — écrivez vos notes'], ['info', 'Thèmes — mis à jour le 11.12'],
    ['success', 'Formule'], ['success', 'Formules'], ['info', 'Notions'], ['success', 'Formule — diapo 4'], ['danger', 'Point clé'], ['abstract', 'Graphiques et tableaux'], ['mes-notes', '✍️ Mes notes'], ['quote', 'Note manuscrite']] as const)
    assert.equal(etiquetteEncadre(type, titre), null, `${type} / ${titre}`);
  assert.deepEqual(etiquetteEncadre('info', 'Conceptualisation'), { prefixe: 'Concept : ', seul: false });     // « concept » doit être un mot entier
  assert.deepEqual(etiquetteEncadre('info', 'Info'), { prefixe: 'Concept', seul: true });                       // pas de titre : Obsidian affiche le type
  assert.deepEqual(etiquetteEncadre('success', ''), { prefixe: 'Formule', seul: true });
});

test('plan : les titres de diapositive sont lus dans les deux écritures', () => {
  const d = extraireDiapos('## Partie\n### Diapo 1 — AGENDA\n### 10. Le taux (Slide 2)\n### (sans titre) (Slide 3)\n### Diapo 4\n### Un titre (autre)\n');
  assert.deepEqual(d.map(x => [x.num, x.reste]), [[1, 'AGENDA'], [2, '10. Le taux'], [3, '(sans titre)'], [4, '']]);
  assert.deepEqual(entreesDepuisTitres(d).numerotees, [{ numero: '10', titre: 'Le taux' }]);
});

// ───────── logo : palettes et formes ─────────
import { svgLogo } from '../src/core/logo';
test('logo : palette et forme, défaut si inconnu', () => {
  assert.ok(svgLogo().includes('#7F6DF2') && svgLogo().includes('rx="13"'));
  assert.equal(svgLogo('inconnue', 'x'), svgLogo('obsidian', 'd3'));
  assert.ok(svgLogo('obsidian-nuit', 'd8').includes('#1E1E1E') && svgLogo('obsidian-nuit', 'd8').includes('rx="31"'));
  assert.ok(svgLogo('papier-nuit').includes('#2E261F') && svgLogo('papier-nuit').includes('#D7C0A3'));
  assert.ok(svgLogo().startsWith('<g transform="scale(1.5625)">') && !svgLogo().includes('<svg'));
});
