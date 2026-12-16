// ─ Module : core/plan
// Rôle : option Plans — format du fichier plan (template standard, contenu par cours), extraction des titres de diapos,
//        construction/comparaison des entrées à identifiant stable, transformation des notes (titres + marques), couverture.
// Entrées : textes des notes et du fichier plan. · Sorties : plan sérialisé, note transformée, rapport de changements. Pur, sans Obsidian, sans IA.
// Invariants : identifiant stable séparé du numéro affiché ; le numéro de diapo reste visible (<small>) ; une entrée retirée est
//              marquée, jamais effacée ; le fichier plan ne liste jamais de diapos ; « Couvert par » est reconstruit, jamais tenu à la main.

export interface EntreePlan {
  id: string;            // identifiant stable (ex. CS-10), jamais renuméroté
  numero: string;        // numéro affiché dans le plan du prof ('' si entrée non numérotée)
  titre: string;
  aliases: string[];     // reformulations rencontrées
  etat: string;          // 'à mapper' | 'provisoire' | 'mappé' | 'retirée AAAA-MM-JJ'
  couvertPar: string[];  // notes porteuses d'une marque (reconstruit à chaque mise à jour)
}
export interface Plan { cours: string; cree: string; maj: string; entrees: EntreePlan[]; historique: string[]; }

export const MARQUE_PLAN = /%% *plan: *([A-Za-z0-9_-]+) *%%/g;

/** Nom du fichier plan : « _Tabula — <cours> » — le préfixe « _ » le classe tout en haut du dossier. */
export const nomFichierPlan = (cours: string): string => `_Tabula — ${cours}.md`;
const actives = (es: EntreePlan[]) => es.filter(e => !e.etat.startsWith('retirée'));

/** Préfixe des identifiants : initiales des mots significatifs du nom du cours (ex. « Contrôle Stratégique » → CS). */
export function prefixeCours(nom: string): string {
  const mots = nom.replace(/^MAS\d+[_ ]*/i, '').split(/[\s_\-()]+/).filter(m => m.length >= 3 && !/^(de|des|du|la|le|les|et|en|pour)$/i.test(m));
  const p = mots.map(m => m[0].toUpperCase()).join('').slice(0, 4);
  return p || 'PL';
}

// ───────── extraction depuis les notes ─────────

export interface Diapo { index: number; longueur: number; niveau: string; num: number; reste: string; }

/** Titres de diapositive générés par le convertisseur, dans l'ordre de la note : « Titre (Slide N) » (écriture actuelle)
 *  ou « Diapo N — Titre » (ancienne). reste = le titre seul. */
export function extraireDiapos(texte: string): Diapo[] {
  const res: Diapo[] = [];
  for (const m of texte.matchAll(/^(#{2,5})[ \t]+(?:Diapo[ \t]+(\d+)(?:[ \t]*[—:–-][ \t]*(.*))?|(.*?)[ \t]*\(Slide[ \t]+(\d+)\)[ \t]*)$/gm))
    res.push({ index: m.index!, longueur: m[0].length, niveau: m[1], num: parseInt(m[2] ?? m[5], 10), reste: (m[3] ?? m[4] ?? '').trim() });
  return res;
}

const NUMEROTE = /^(\d+)[.)][ \t]+(.+)$/;
const norme = (t: string) => t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();

/** Entrées candidates tirées des titres de diapos : numérotées (sûres) et titres répétés ≥ 3 fois (provisoires). */
export function entreesDepuisTitres(diapos: Diapo[]): { numerotees: { numero: string; titre: string }[]; repetees: string[] } {
  const num = new Map<string, string>(); const compte = new Map<string, { titre: string; n: number }>();
  for (const d of diapos) {
    const m = d.reste.match(NUMEROTE);
    if (m) { if (!num.has(m[1])) num.set(m[1], m[2].trim()); continue; }
    if (!d.reste || /^\(sans titre\)/i.test(d.reste)) continue;
    const k = norme(d.reste); const c = compte.get(k) ?? { titre: d.reste, n: 0 }; c.n++; compte.set(k, c);
  }
  return {
    numerotees: [...num.entries()].map(([numero, titre]) => ({ numero, titre })).sort((a, b) => parseInt(a.numero) - parseInt(b.numero)),
    repetees: [...compte.values()].filter(c => c.n >= 3).map(c => c.titre),
  };
}

/** Lignes numérotées d'une source libre (descriptif, agenda, fichier plan du prof). Gras/italique retirés du titre. */
export function entreesDepuisListe(texte: string): { numero: string; titre: string }[] {
  const res = new Map<string, string>();
  const garder = (numero: string, brut: string) => {
    const titre = brut.replace(/\*+/g, '').replace(/\[\[([^\]|]+)(?:\|[^\]]+)?\]\]/g, '$1').replace(/[ \t]+/g, ' ').trim().replace(/[.·]$/, '').trim();
    if (titre.length >= 3 && titre.length <= 160 && !res.has(numero)) res.set(numero, titre);
  };
  // Listes numérotées (« 1. Titre », « - 1) Titre »)…
  for (const m of texte.matchAll(/^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?(\d{1,2})[.)][ \t]+([^\n|]{3,160})$/gm)) garder(m[1], m[2]);
  // … et cellules de tableau « **1** · Titre » (calendriers de cours).
  for (const m of texte.matchAll(/\*\*(\d{1,2})\*\*[ \t]*[·:—-][ \t]*([^|\n]{3,160})/g)) garder(m[1], m[2]);
  return [...res.entries()].map(([numero, titre]) => ({ numero, titre })).sort((a, b) => parseInt(a.numero) - parseInt(b.numero));
}

// ───────── construction et comparaison ─────────

export interface Source { nom: string; entrees: { numero: string; titre: string }[]; provisoires?: string[]; }

/** Fusionne les sources (la première qui donne un numéro fixe le titre ; une autre formulation devient alias). */
export function construirePlan(cours: string, sources: Source[], date: string): Plan {
  const prefixe = prefixeCours(cours);
  const parNumero = new Map<string, EntreePlan>();
  const histSources: string[] = [];
  for (const s of sources) {
    let neuves = 0;
    for (const { numero, titre } of s.entrees) {
      const e = parNumero.get(numero);
      if (!e) { parNumero.set(numero, { id: `${prefixe}-${numero}`, numero, titre, aliases: [], etat: 'à mapper', couvertPar: [] }); neuves++; }
      else if (norme(e.titre) !== norme(titre) && !e.aliases.some(a => norme(a) === norme(titre))) e.aliases.push(titre);
    }
    histSources.push(`${s.nom} (${neuves} entrée(s))`);
    let x = 0;
    for (const titre of s.provisoires ?? []) {
      if ([...parNumero.values()].some(e => norme(e.titre) === norme(titre) || e.aliases.some(a => norme(a) === norme(titre)))) continue;
      x++;
      parNumero.set(`x${x}-${s.nom}`, { id: `${prefixe}-X${x}`, numero: '', titre, aliases: [], etat: 'provisoire', couvertPar: [] });
    }
  }
  const entrees = [...parNumero.values()].sort((a, b) => (parseInt(a.numero) || 999) - (parseInt(b.numero) || 999));
  return { cours, cree: date, maj: date, entrees, historique: [`${date} : création — sources : ${histSources.join(' ; ')}.`] };
}

/** Compare le plan enregistré aux entrées re-détectées. Les ID tiennent ; rien n'est effacé. */
export function comparer(plan: Plan, detectees: { numero: string; titre: string }[], date: string): { ajoutees: string[]; retirees: string[]; reformulees: string[] } {
  const ajoutees: string[] = []; const reformulees: string[] = [];
  const parNumero = new Map(actives(plan.entrees).filter(e => e.numero).map(e => [e.numero, e]));
  const vues = new Set<string>();
  const prefixe = prefixeCours(plan.cours);
  for (const { numero, titre } of detectees) {
    vues.add(numero);
    const e = parNumero.get(numero);
    if (!e) {
      const retiree = plan.entrees.find(x => x.numero === numero && x.etat.startsWith('retirée'));
      if (retiree) { retiree.etat = 'à mapper'; reformulees.push(`${retiree.id} : réapparue`); }
      else { plan.entrees.push({ id: `${prefixe}-${numero}`, numero, titre, aliases: [], etat: 'à mapper', couvertPar: [] }); ajoutees.push(`${prefixe}-${numero} · ${numero}. ${titre}`); }
    } else if (norme(e.titre) !== norme(titre) && !e.aliases.some(a => norme(a) === norme(titre))) {
      e.aliases.push(titre); reformulees.push(`${e.id} : « ${titre} » ajouté en alias`);
    }
  }
  const retirees: string[] = [];
  for (const e of actives(plan.entrees)) if (e.numero && !vues.has(e.numero)) { e.etat = `retirée ${date}`; retirees.push(`${e.id} · ${e.numero}. ${e.titre}`); }
  plan.maj = date;
  return { ajoutees, retirees, reformulees };
}

/** Reconstruit « Couvert par » et l'état en scannant les marques des notes. Jamais tenu à la main. */
export function scannerCouverture(plan: Plan, notes: { chemin: string; contenu: string }[]) {
  const parId = new Map(plan.entrees.map(e => [e.id, e]));
  for (const e of plan.entrees) { e.couvertPar = []; if (!e.etat.startsWith('retirée') && e.etat !== 'provisoire') e.etat = 'à mapper'; }
  for (const n of notes) {
    const nom = n.chemin.replace(/^.*\//, '').replace(/\.md$/, '');
    const titres = [...n.contenu.matchAll(/^#{1,6}[ \t]+(.+)$/gm)].map(m => ({ pos: m.index!, texte: m[1].trim() }));
    for (const m of n.contenu.matchAll(MARQUE_PLAN)) {
      const e = parId.get(m[1]);
      if (!e) continue;
      // Cible du clic : le titre juste au-dessus de la marque (ancre #), sinon la note.
      const t = [...titres].reverse().find(x => x.pos < m.index!);
      const ancre = t ? t.texte.replace(/<small>.*?<\/small>/g, '').replace(/[[\]#|]/g, '').trim() : '';
      const cible = ancre ? `${nom}#${ancre}` : nom;
      if (!e.couvertPar.includes(cible)) { e.couvertPar.push(cible); if (!e.etat.startsWith('retirée')) e.etat = 'mappé'; }
    }
  }
}

// ───────── fichier plan : notre format ─────────

const propre = (t: string) => t.replace(/[|`]/g, "'");

/** Format « table des matières » (décision de l'utilisateur, 16.10) : une entrée par ligne, détails en sous-points, jamais de tableau. */
export function serialiserPlan(p: Plan): string {
  const ligne = (e: EntreePlan): string => {
    // Entrée mappée : le titre EST le lien — un clic ouvre le cours à l'endroit exact de la marque.
    const titre = e.couvertPar.length ? `[[${propre(e.couvertPar[0])}|${propre(e.titre)}]]` : propre(e.titre);
    const tete = `- ${e.numero ? `**${e.numero}.** ` : ''}${titre} \`${e.id}\` — ${e.etat}`;
    const sous: string[] = [];
    if (e.couvertPar.length) sous.push(`    - couvert par : ${e.couvertPar.map(c => `[[${propre(c)}|${propre(c.split('#')[0])}]]`).join(', ')}`);
    if (e.aliases.length) sous.push(`    - alias : ${e.aliases.map(propre).join(' ; ')}`);
    return [tete, ...sous].join('\n');
  };
  const numerotees = p.entrees.filter(e => e.numero);
  const sansNumero = p.entrees.filter(e => !e.numero);
  return `---
type: plan
genere_par: magna-tabula
cours: ${p.cours}
cree: ${p.cree}
maj: ${p.maj}
---

# Tabula — plan de ${p.cours}

> Fichier géré par l'option Plans de SmartExplorerOBS. L'état et « couvert par » sont reconstruits à chaque mise à jour
> en scannant les marques \`%% plan: ID %%\` des notes du cours — inutile de les tenir à la main.
> Les \`ID\` sont stables : une renumérotation du prof change le numéro affiché, jamais l'ID ni les marques.

## Plan actif

${numerotees.map(ligne).join('\n') || '_(aucune entrée numérotée)_'}

${sansNumero.length ? `### Sans numéro (titres répétés, à confirmer)

${sansNumero.map(ligne).join('\n')}

` : ''}## Structure personnelle

_Rattachements et éléments hors plan (ex. : séminaire externe), gérés à la main pour l'instant._

## Historique

${p.historique.map(h => `- ${h}`).join('\n')}
`;
}

/** Relit notre format ; null si le fichier n'est pas un plan SmartExplorerOBS. */
export function analyserPlan(contenu: string): Plan | null {
  if (!/^genere_par:\s*magna-tabula$/m.test(contenu)) return null;
  const champ = (c: string) => contenu.match(new RegExp(`^${c}:\\s*(.+)$`, 'm'))?.[1]?.trim() ?? '';
  const corps = (contenu.split(/^## Plan actif$/m)[1] ?? '').split(/^## Structure personnelle$/m)[0] ?? '';
  const entrees: EntreePlan[] = [];
  for (const l of corps.split('\n')) {
    const e = l.match(/^- (?:\*\*([^*]+)\.\*\* )?(.+?) `([A-Za-z0-9_-]+)` — (.+)$/);
    if (e) {
      const lien = e[2].match(/^\[\[[^\]|]+\|([^\]]+)\]\]$/);   // titre cliquable → on garde l'alias comme titre
      entrees.push({ id: e[3], numero: e[1] ?? '', titre: lien ? lien[1] : e[2], aliases: [], etat: e[4].trim(), couvertPar: [] });
      continue;
    }
    const d = entrees[entrees.length - 1];
    if (!d) continue;
    const couv = l.match(/^[ \t]+- couvert par : (.+)$/);
    if (couv) { d.couvertPar = [...couv[1].matchAll(/\[\[([^\]|]+)(?:\|[^\]]+)?\]\]/g)].map(m => m[1]); continue; }
    const al = l.match(/^[ \t]+- alias : (.+)$/);
    if (al) d.aliases = al[1].split(';').map(x => x.trim()).filter(Boolean);
  }
  const historique = [...(contenu.split(/^## Historique$/m)[1] ?? '').matchAll(/^- (.+)$/gm)].map(m => m[1]);
  return { cours: champ('cours'), cree: champ('cree'), maj: champ('maj'), entrees, historique };
}

// ───────── transformation d'une note ─────────

export interface ResultatTransformation { texte: string; titres: number; chapitres: number; deja: number; }

/**
 * Transforme les titres « Diapo N — … » d'une note selon le plan :
 * - titre numéroté correspondant à une entrée → `### <titre> <small>diapo N</small>` + marque `%% plan: ID %%` dessous ;
 * - ≥ 2 diapos consécutives du même titre correspondant à une entrée → titre de chapitre inséré au-dessus du groupe + marque.
 * Le numéro de diapo reste toujours visible ; une diapo déjà marquée n'est pas retouchée (idempotent).
 */
export function transformerNote(texte: string, entrees: EntreePlan[], prochaineLigne = (i: number, t: string) => t.slice(i).split('\n', 3)[1] ?? ''): ResultatTransformation {
  const es = actives(entrees);
  const parNumero = new Map(es.filter(e => e.numero).map(e => [e.numero, e]));
  const parTitre = new Map<string, EntreePlan>();
  for (const e of es) { parTitre.set(norme(e.titre), e); for (const a of e.aliases) parTitre.set(norme(a), e); }

  const diapos = extraireDiapos(texte);
  let titres = 0, chapitres = 0, deja = 0;
  const edits: { pos: number; fin: number; remplace: string }[] = [];
  const correspond = (d: Diapo): EntreePlan | undefined => {
    const m = d.reste.match(NUMEROTE);
    return (m && parNumero.get(m[1])) || parTitre.get(norme(d.reste)) || undefined;
  };
  const UNE_MARQUE = /%% *plan: *[A-Za-z0-9_-]+ *%%/;   // copie non globale : .test() sur une regex globale est à état
  const marquee = (d: Diapo) => UNE_MARQUE.test(prochaineLigne(d.index, texte)) || d.reste.includes('<small>');

  // 1. Groupes consécutifs du même titre → chapitre inséré au-dessus du premier.
  for (let i = 0; i < diapos.length; ) {
    const e = !diapos[i].reste.match(NUMEROTE) ? correspond(diapos[i]) : undefined;
    let j = i + 1;
    while (e && j < diapos.length && correspond(diapos[j]) === e && !diapos[j].reste.match(NUMEROTE)) j++;
    if (e && j - i >= 2) {
      if (new RegExp(`%% *plan: *${e.id} *%%`).test(texte)) { deja++; i = j; continue; }   // chapitre déjà posé (idempotent)
      chapitres++;
      const niveau = diapos[i].niveau.length > 2 ? '#'.repeat(diapos[i].niveau.length - 1) : '##';
      edits.push({ pos: diapos[i].index, fin: diapos[i].index, remplace: `${niveau} ${e.numero ? e.numero + '. ' : ''}${e.titre}\n%% plan: ${e.id} %%\n\n` });
      i = j; continue;
    }
    i++;
  }
  // 2. Titres numérotés individuels → transformation + marque.
  for (const d of diapos) {
    const m = d.reste.match(NUMEROTE);
    if (!m) continue;
    const e = parNumero.get(m[1]);
    if (!e) continue;
    if (marquee(d)) { deja++; continue; }
    titres++;
    edits.push({ pos: d.index, fin: d.index + d.longueur, remplace: `${d.niveau} ${d.reste} <small>diapo ${d.num}</small>\n%% plan: ${e.id} %%` });
  }

  edits.sort((a, b) => a.pos - b.pos);
  let res = '', pos = 0;
  for (const ed of edits) { res += texte.slice(pos, ed.pos) + ed.remplace; pos = ed.fin; }
  res += texte.slice(pos);
  return { texte: res, titres, chapitres, deja };
}
