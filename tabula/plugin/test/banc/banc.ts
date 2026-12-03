// Banc d'essai navigateur : vrai éditeur CodeMirror 6 + moteur + cartes, API Anthropic simulée.
import { EditorState } from '@codemirror/state';
import { EditorView, keymap } from '@codemirror/view';
import { history, historyKeymap, defaultKeymap } from '@codemirror/commands';
import { Moteur, reglagesParDefaut } from '../../src/moteur';
import { OPTIONS } from '../../src/options/registre';
import { Journal, supportMemoire } from '../../src/noyau/journal';
import { champCartes, enregistrerChamp, cartesDe } from '../../src/ui/cartes';
import { pastille } from '../../src/ui/pastille';
import { PROMPTS } from '../../src/charte';

const W: any = window;
W.appels = [];
const agentDe = (sys: string) => Object.keys(PROMPTS).find(k => sys.startsWith(PROMPTS[k].system.slice(0, 40)))!;
const extrait = (m: string, marque: string) => (m.split(marque + '\n')[1] ?? '').split('\n\n')[0];
const reperes = (t: string) => (t.match(/⟦P\d+⟧/g) ?? []).join(' ');
W.reponses = {
  correcteur: (m: string) => ({ texte: extrait(m, 'TEXTE À CORRIGER :').replace(/comptabilisé /g, 'comptabilisée ').replace('nécéssaire', 'nécessaire').replace(/ a la /g, ' à la '), nb_corrections: 2 }),
  elements_cles: () => ({ elements: ['passif', 'obligation actuelle', 'sortie de ressources'] }),
  resumeur: (m: string) => ({ resume: 'La **provision** est un passif : obligation actuelle, sortie de ressources probable ' + reperes(extrait(m, 'TEXTE :')) + '.', retire: ['estimation du montant', 'échéance incertaine'] }),
  concepts: () => ({ liens: [{ concept: 'Sortie de ressources', passage: 'sortie de ressources' }] }),
  reecriture: (m: string) => ({ texte: 'Version réécrite ' + reperes(m.split(/VERSION ACTUELLE :|TEXTE À MODIFIER :/)[1] ?? '') }),
  decoupeur: () => ({ coupes: [3] }),
};
const ia = {
  cle: () => 'sk-test', modele: (a: string) => a, attendre: async () => {},
  transport: async (r: any) => {
    const body = JSON.parse(r.body); const agent = agentDe(body.system); const m = body.messages[0].content;
    W.appels.push({ agent, m });
    await new Promise(res => setTimeout(res, 150));
    return { status: 200, json: { content: [{ type: 'tool_use', name: 'repondre', input: W.reponses[agent](m) }] }, text: '' };
  },
};
const reglages = reglagesParDefaut();
W.reglages = reglages;
let vue: EditorView;
const moteur = new Moteur({
  ia: () => ia as any, reglages: () => reglages, notifier: (m) => { W.notifs = [...(W.notifs ?? []), m]; },
  cheminDe: () => 'Cours/IAS 37.md', vuesDe: () => [vue],
  listeConcepts: () => [{ titre: 'Provision', variantes: [] }, { titre: 'Passif éventuel', variantes: ['passifs éventuels'] }, { titre: 'Sortie de ressources', variantes: [] }, { titre: 'IAS 37', variantes: [] }],
  sauvegarder: () => { W.sauvegardes = (W.sauvegardes ?? 0) + 1; },
  demanderTexte: async () => W.consigne ?? null,
  journal: (() => { const m = supportMemoire(); W.journal = m.fichiers; return new Journal({ support: m.support, niveau: 'debug' }); })(),
}, OPTIONS);
W.moteur = moteur;
const champ = champCartes(moteur); enregistrerChamp(champ);
const menu = document.getElementById('menu')!;
const ext = [history(), keymap.of([...historyKeymap, ...defaultKeymap]), EditorView.lineWrapping, champ,
  pastille((v, ancre, e) => { menu.style.display = 'block'; menu.style.top = e.clientY + 'px'; menu.style.left = e.clientX + 'px'; })];
W.creer = (doc: string) => {
  vue?.destroy();
  vue = new EditorView({ state: EditorState.create({ doc, extensions: ext }), parent: document.getElementById('editeur')! });
  W.vue = vue; return vue;
};
for (const b of menu.querySelectorAll('button')) b.addEventListener('click', () => {
  menu.style.display = 'none';
  const a = (b as HTMLElement).dataset.a as any;
  moteur.lancer(vue, a, a === 'resume' ? { profil: reglages.profils[0] } : {});
});
W.doc = () => vue.state.doc.toString();
W.cartes = () => cartesDe(vue.state).map(c => ({ id: c.id, etape: c.etape, action: c.action, from: c.from, to: c.to, modifie: c.modifie, alertes: c.alertes, n: c.liens?.length }));
W.selectionner = (texte: string, fin?: string) => { const d = W.doc(); const a = d.indexOf(texte); const b = fin ? d.indexOf(fin) + fin.length : a + texte.length; vue.focus(); vue.dispatch({ selection: { anchor: a, head: b } }); };
W.pret = true;
