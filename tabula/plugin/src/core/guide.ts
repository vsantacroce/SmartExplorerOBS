// ─ Module : core/guide
// Rôle : guide de résolution d'une note d'exercice — choix des notes de cours envoyées, contrôle de la réponse de l'IA
//        (sources et chapitre réels), rendu du bloc « Guide de résolution » en arbre d'étapes, pose en bas de la note,
//        modèle du document de règles d'un cours. Pur, sans Obsidian, sans IA.
// Entrées : réponse de l'agent guide, noms des notes de cours et des chapitres. · Sorties : motifs de relance, bloc Markdown.
// Invariants : une source citée est toujours une note de cours réellement envoyée ; poser le guide ne touche qu'à la zone
//              entre ses deux marques ; le guide déjà posé n'est jamais renvoyé à l'IA comme partie de l'exercice.

export const GUIDE_DEBUT = '%% smartexplorer:guide %%';
export const GUIDE_FIN = '%% fin smartexplorer:guide %%';

export interface EtapeGuide { titre: string; action: string; formule: string; source: string; sous_etapes?: EtapeGuide[] }
export interface GuideIA { demande: string; domaine: string; chapitre: string; donnees: { nom: string; ou: string }[];
  exercices: { titre: string; etapes: EtapeGuide[] }[]; attention: string[]; manque: string[] }

const cle = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
const noteDe = (source: string) => source.split('›')[0].trim();

/** Message envoyé à l'agent guide : cours, chapitres, règles du cours, notes de cours encadrées, puis l'exercice. */
export function messageGuide(o: { cours: string; chapitres: string[]; texteRegles: string; notes: { nom: string; texte: string }[]; titreExercice: string; exercice: string }): string {
  return [`COURS : ${o.cours}`, '', 'CHAPITRES :', o.chapitres.length ? o.chapitres.map(c => '- ' + c).join('\n') : '(aucun)', '',
    'RÈGLES DU COURS :', o.texteRegles.trim() || '(aucune règle écrite)', '', 'NOTES DE COURS :',
    ...o.notes.map(n => `=== ${n.nom} ===\n${n.texte}\n=== fin de ${n.nom} ===`), '', `EXERCICE : ${o.titreExercice}`, o.exercice].join('\n');
}

/** Avant la pose : une source inventée malgré la relance est retirée (plutôt qu'un lien faux), un chapitre inconnu vidé. */
export function nettoyerGuide(g: GuideIA, notes: string[], chapitres: string[]): void {
  const connues = new Set(notes.map(cle));
  const nettoyer = (e: EtapeGuide) => { if (e.source.trim() && !connues.has(cle(noteDe(e.source)))) e.source = ''; (e.sous_etapes ?? []).forEach(nettoyer); };
  g.exercices.forEach(x => x.etapes.forEach(nettoyer));
  if (g.chapitre.trim() && !chapitres.some(c => cle(c) === cle(g.chapitre))) g.chapitre = '';
}

/** Texte de l'exercice sans le guide déjà posé (pour ne pas le renvoyer à l'IA). */
export function sansGuide(texte: string): string {
  const i = texte.indexOf(GUIDE_DEBUT), j = i === -1 ? -1 : texte.indexOf(GUIDE_FIN, i);
  return i !== -1 && j !== -1 ? (texte.slice(0, i) + texte.slice(j + GUIDE_FIN.length)).replace(/\s+$/, '') + '\n' : texte;
}

/** Notes de cours à envoyer, dans la limite du budget : celles du chapitre de l'exercice d'abord, puis les autres dans
 *  l'ordre reçu. Une note qui dépasse le reste du budget est coupée (et marquée) ; les suivantes sont laissées de côté. */
export function choisirNotes(notes: { nom: string; texte: string; theme: string | null }[], chapitre: string | null, budget: number):
  { envoyees: { nom: string; texte: string }[]; ecartees: string[] } {
  const k = chapitre ? cle(chapitre) : null;
  const ordre = [...notes.filter(n => k && n.theme && cle(n.theme) === k), ...notes.filter(n => !(k && n.theme && cle(n.theme) === k))];
  const envoyees: { nom: string; texte: string }[] = [], ecartees: string[] = []; let reste = budget;
  for (const n of ordre) {
    if (reste <= 0 || !n.texte.trim()) { if (n.texte.trim()) ecartees.push(n.nom); continue; }
    if (n.texte.length <= reste) { envoyees.push({ nom: n.nom, texte: n.texte }); reste -= n.texte.length; }
    else if (reste >= 2000) { envoyees.push({ nom: n.nom, texte: n.texte.slice(0, reste) + '\n[… note coupée ici]' }); reste = 0; }
    else { ecartees.push(n.nom); reste = 0; }
  }
  return { envoyees, ecartees };
}

/** Contrôle du guide : chaque source citée est une note envoyée, le chapitre est dans la liste, les étapes ne sont pas vides. */
export function controlerGuide(g: GuideIA, notes: string[], chapitres: string[]): { motif: string; manquants?: string[] } | null {
  const connues = new Set(notes.map(cle)), fautives: string[] = [];
  const voir = (e: EtapeGuide) => { if (e.source.trim() && !connues.has(cle(noteDe(e.source)))) fautives.push(noteDe(e.source)); (e.sous_etapes ?? []).forEach(voir); };
  for (const x of g.exercices) x.etapes.forEach(voir);
  if (fautives.length) return { motif: 'source(s) qui ne sont pas une note de la liste NOTES DE COURS — recopie le nom exact d\'une note, ou laisse vide', manquants: [...new Set(fautives)].slice(0, 8) };
  if (g.chapitre.trim() && !chapitres.some(c => cle(c) === cle(g.chapitre))) return { motif: 'chapitre absent de la liste CHAPITRES — recopie un titre de la liste, ou laisse vide', manquants: [g.chapitre] };
  if (!g.demande.trim()) return { motif: 'demande vide' };
  if (!g.exercices.length || g.exercices.some(x => !x.etapes.length)) return { motif: 'aucune étape : donne au moins une étape par exercice' };
  if (g.exercices.some(x => x.etapes.some(e => !e.titre.trim() || !e.action.trim()))) return { motif: 'étape sans titre ou sans action' };
  return null;
}

const ligne = (t: string) => t.replace(/\s*\n\s*/g, ' ').trim();
function rendreEtape(e: EtapeGuide, n: number, retrait: string, notes: Map<string, string>): string[] {
  const L = [`${retrait}${n}. **${ligne(e.titre)}** — ${ligne(e.action)}`], dedans = retrait + '    ';
  const f = e.formule.trim().replace(/^\$+|\$+$/g, '').trim();
  if (f) L.push(`${dedans}- Formule : $${f.replace(/\n+/g, ' ')}$`);
  if (e.source.trim()) {
    const [, ...suite] = e.source.split('›'), nom = notes.get(cle(noteDe(e.source))) ?? noteDe(e.source);
    L.push(`${dedans}- Cours : [[${nom}]]` + (suite.length ? ' › ' + ligne(suite.join('›')) : ''));
  }
  (e.sous_etapes ?? []).forEach((s, i) => L.push(...rendreEtape({ ...s, sous_etapes: [] }, i + 1, dedans, notes)));
  return L;
}

/** Bloc « Guide de résolution » : demande, données utiles, un arbre d'étapes par exercice (formule et renvoi au cours sous
 *  chaque étape), points d'attention, et ce que les cours ne donnent pas. `notes` : noms exacts des notes de cours envoyées. */
export function rendreGuide(g: GuideIA, notes: string[], date: string): string {
  const noms = new Map(notes.map(n => [cle(n), n]));
  const L = [GUIDE_DEBUT, '## Guide de résolution', `> [!abstract] Ce qui est demandé`, `> ${ligne(g.demande)}`];
  const reperes = [g.domaine.trim() && `**Domaine :** ${ligne(g.domaine)}`, g.chapitre.trim() && `**Chapitre :** ${ligne(g.chapitre)}`].filter(Boolean);
  if (reperes.length) L.push('> ' + reperes.join(' · '));
  L.push(`> Guide du ${date} : la méthode, sans les résultats.`, '');
  if (g.donnees.length) L.push('### Données utiles', ...g.donnees.map(d => `- **${ligne(d.nom)}** — ${ligne(d.ou)}`), '');
  for (const x of g.exercices) {
    L.push('### Étapes' + (g.exercices.length > 1 || x.titre.trim() ? ' — ' + ligne(x.titre) : ''));
    x.etapes.forEach((e, i) => L.push(...rendreEtape(e, i + 1, '', noms)));
    L.push('');
  }
  if (g.attention.length) L.push('### Points d\'attention', ...g.attention.map(a => `- ${ligne(a)}`), '');
  if (g.manque.length) L.push('### Non trouvé dans les cours', ...g.manque.map(a => `- ${ligne(a)}`), '');
  while (L[L.length - 1] === '') L.pop();
  L.push(GUIDE_FIN);
  return L.join('\n');
}

/** Pose le guide : remplace celui qui existe (entre ses deux marques), sinon l'ajoute à la fin. Le reste est intact. */
export function poserGuide(texte: string, bloc: string): string {
  const eol = texte.includes('\r\n') ? '\r\n' : '\n', b = bloc.replace(/\n/g, eol);
  const i = texte.indexOf(GUIDE_DEBUT), j = i === -1 ? -1 : texte.indexOf(GUIDE_FIN, i);
  if (i !== -1 && j !== -1) return texte.slice(0, i) + b + texte.slice(j + GUIDE_FIN.length);
  return texte.replace(/\s*$/, '') + eol + eol + b + eol;
}

/** Document de règles d'un cours, à remplir par l'utilisateur : lu à chaque guide de résolution de ce cours. */
export function modeleRegles(cours: string): string {
  return `---
type: regles-cours
cours: "${cours.replace(/"/g, "'")}"
---
# Règles — ${cours}

> Ce document est lu à chaque guide de résolution des exercices de ce cours. Écrivez ici ce que le guide doit toujours respecter. Une rubrique vide est ignorée.

## Méthode imposée par le professeur
-

## Conventions (signes, arrondis, unités, périodes)
-

## Vocabulaire du cours
-

## Forme attendue des réponses
-

## Erreurs classiques à signaler
-

## Autres règles
-
`;
}
