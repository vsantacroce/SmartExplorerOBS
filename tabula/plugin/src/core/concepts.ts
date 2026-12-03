// ─ Module : core/concepts
// Rôle : correspondances de concepts par le code et pose des liens, sans jamais changer un mot du texte.
// Entrées : texte protégé + liste de concepts. · Sorties : liens, intégration contrôlée des propositions IA, contrôle « sans liens ».
// Dépendances : core/normalise, core/protection (type Zone).
// Invariants : retirer les liens posés redonne exactement le texte d'origine ; première occurrence par concept.
import { Jeton, jetons, normaliserTerme } from './normalise';
import { Zone } from './protection';

export interface Concept { titre: string; variantes: string[]; }   // variantes = aliases + textes affichés
export interface Lien { concept: string; debut: number; fin: number; texte: string; source: 'code' | 'ia' | 'manuel'; actif: boolean; }

/** Plages interdites dans un bloc protégé : lignes de titre et repères. */
export function plagesInterdites(texte: string): [number, number][] {
  const res: [number, number][] = [];
  for (const m of texte.matchAll(/^#{1,6}[ \t][^\n]*/gm)) res.push([m.index!, m.index! + m[0].length]);
  for (const m of texte.matchAll(/⟦P\d+⟧/g)) res.push([m.index!, m.index! + m[0].length]);
  return res;
}

const chevauche = (a: [number, number], b: [number, number]) => a[0] < b[1] && b[0] < a[1];

/** Cibles des liens déjà présents dans le bloc (zones « wikilien »), pour ne pas relier deux fois. */
export function ciblesDejaLiees(zones: Zone[]): Set<string> {
  const s = new Set<string>();
  for (const z of zones) if (z.nom === 'wikilien') {
    const cible = z.original.slice(2, -2).split('|')[0].split('#')[0].trim();
    if (cible) s.add(cible.toLowerCase());
  }
  return s;
}

/** Correspondances exactes (titres + variantes), expression la plus longue d'abord, première occurrence par concept. */
export function correspondancesCode(texte: string, concepts: Concept[], exclure: Set<string>, noteCourante: string): Lien[] {
  const js: Jeton[] = jetons(texte);
  const interdit = plagesInterdites(texte);
  const formes: { concept: string; norm: string[] }[] = [];
  for (const c of concepts) {
    if (exclure.has(c.titre.toLowerCase()) || c.titre.toLowerCase() === noteCourante.toLowerCase()) continue;
    for (const f of new Set([c.titre, ...c.variantes])) {
      const norm = normaliserTerme(f);
      if (norm.length) formes.push({ concept: c.titre, norm });
    }
  }
  formes.sort((a, b) => b.norm.length - a.norm.length);
  const pris: [number, number][] = [];
  const liens = new Map<string, Lien>();
  // Index du premier mot pour aller vite sur de gros vaults.
  const parPremier = new Map<string, number[]>();
  js.forEach((j, i) => { const l = parPremier.get(j.norm) ?? []; l.push(i); parPremier.set(j.norm, l); });
  for (const f of formes) {
    for (const i of parPremier.get(f.norm[0]) ?? []) {
      if (i + f.norm.length > js.length) continue;
      let ok = true;
      for (let k = 1; k < f.norm.length; k++) if (js[i + k].norm !== f.norm[k]) { ok = false; break; }
      if (!ok) continue;
      const p: [number, number] = [js[i].debut, js[i + f.norm.length - 1].fin];
      if (interdit.some(x => chevauche(x, p)) || pris.some(x => chevauche(x, p))) continue;
      const exist = liens.get(f.concept);
      if (exist && exist.debut <= p[0]) continue;       // on garde la première apparition
      if (exist) { const idx = pris.findIndex(x => x[0] === exist.debut); if (idx >= 0) pris.splice(idx, 1); }
      liens.set(f.concept, { concept: f.concept, debut: p[0], fin: p[1], texte: texte.slice(p[0], p[1]), source: 'code', actif: true });
      pris.push(p);
    }
  }
  return [...liens.values()].sort((a, b) => a.debut - b.debut);
}

/** Intègre les propositions de l'IA après contrôle : concept connu, passage exact présent, hors zones interdites, pas déjà lié. */
export function integrerIA(texte: string, existants: Lien[], propositions: { concept: string; passage: string }[], concepts: Concept[]): { liens: Lien[]; ecartes: number } {
  const titres = new Map(concepts.map(c => [c.titre, c.titre]));
  const interdit = plagesInterdites(texte);
  const liens = [...existants]; let ecartes = 0;
  for (const p of propositions) {
    const titre = titres.get(p.concept);
    if (!titre || !p.passage || liens.some(l => l.concept === titre)) { ecartes++; continue; }
    let pos = -1, from = 0, trouve = false;
    while ((pos = texte.indexOf(p.passage, from)) >= 0) {
      const plage: [number, number] = [pos, pos + p.passage.length];
      const bordOk = !/[\p{L}\p{N}]/u.test(texte[pos - 1] ?? ' ') && !/[\p{L}\p{N}]/u.test(texte[plage[1]] ?? ' ');
      if (bordOk && !interdit.some(x => chevauche(x, plage)) && !liens.some(l => chevauche([l.debut, l.fin], plage))) {
        liens.push({ concept: titre, debut: plage[0], fin: plage[1], texte: p.passage, source: 'ia', actif: true });
        trouve = true; break;
      }
      from = pos + 1;
    }
    if (!trouve) ecartes++;
  }
  return { liens: liens.sort((a, b) => a.debut - b.debut), ecartes };
}

/**
 * Lien ajouté à la main sur un passage sélectionné par l'utilisateur (le concept porte le même nom que le passage).
 * La carte AFFICHE le texte restauré : la recherche se fait donc dans le texte restauré, puis la position est
 * ramenée dans le texte protégé via les zones. Première occurrence à bords de mots, hors titres, zones protégées
 * et liens actifs. Un concept déjà listé est réactivé ; un lien inactif qui chevauche est retiré.
 */
export function ajouterLienManuel(texte: string, zones: Zone[], existants: Lien[], passage: string): { ok: true; liens: Lien[] } | { ok: false; motif: string } {
  const p = passage.trim();
  if (!p) return { ok: false, motif: 'Sélectionne d\'abord un passage dans le texte de la carte.' };
  if (p.includes('\n')) return { ok: false, motif: 'Le passage doit tenir sur une seule ligne.' };
  const invalide = p.match(/[[\]#^|\\/:]/);
  if (invalide) return { ok: false, motif: `« ${invalide[0]} » est interdit dans un titre de note Obsidian.` };
  const deja = existants.findIndex(l => l.concept.toLowerCase() === p.toLowerCase());
  if (deja >= 0) return { ok: true, liens: existants.map((l, i) => i === deja ? { ...l, actif: true } : l) };

  // Texte restauré (ce que l'utilisateur voit) + segments de correspondance restauré ↔ protégé (hors zones).
  const zs = [...zones].sort((a, b) => a.protDebut - b.protDebut);
  let rest = ''; const segs: { r: number; p: number; l: number }[] = [];
  let posP = 0;
  for (const z of zs) {
    const libre = texte.slice(posP, z.protDebut);
    segs.push({ r: rest.length, p: posP, l: libre.length }); rest += libre + z.original;
    posP = z.protDebut + z.repere.length;
  }
  const finLibre = texte.slice(posP);
  segs.push({ r: rest.length, p: posP, l: finLibre.length }); rest += finLibre;

  const interdit = plagesInterdites(texte);
  let dansZone = false;
  let pos = -1, from = 0;
  while ((pos = rest.indexOf(p, from)) >= 0) {
    from = pos + 1;
    const bordOk = !/[\p{L}\p{N}]/u.test(rest[pos - 1] ?? ' ') && !/[\p{L}\p{N}]/u.test(rest[pos + p.length] ?? ' ');
    if (!bordOk) continue;
    const seg = segs.find(s => pos >= s.r && pos + p.length <= s.r + s.l);
    if (!seg) { dansZone = true; continue; }                                   // chevauche un lien/image/formule…
    const plage: [number, number] = [seg.p + (pos - seg.r), seg.p + (pos - seg.r) + p.length];
    if (interdit.some(x => chevauche(x, plage))) continue;                     // ligne de titre
    if (existants.some(l => l.actif && chevauche([l.debut, l.fin], plage))) continue;
    const gardes = existants.filter(l => l.actif || !chevauche([l.debut, l.fin], plage));
    const nouveau: Lien = { concept: p, debut: plage[0], fin: plage[1], texte: texte.slice(plage[0], plage[1]), source: 'manuel', actif: true };
    return { ok: true, liens: [...gardes, nouveau].sort((a, b) => a.debut - b.debut) };
  }
  return { ok: false, motif: dansZone
    ? 'Le passage sélectionné traverse une zone intouchable (lien, image, formule…) : sélectionne du texte simple.'
    : 'Passage introuvable à bords de mots (hors titres et liens déjà posés). Sélectionne un passage du texte de la carte.' };
}

export function formatLien(titre: string, texte: string): string {
  return texte === titre ? `[[${titre}]]` : `[[${titre}|${texte}]]`;
}

/** Applique les liens actifs au texte (protégé ou non : les positions doivent correspondre). */
export function appliquerLiens(texte: string, liens: Lien[]): string {
  let res = '', pos = 0;
  for (const l of liens.filter(l => l.actif).sort((a, b) => a.debut - b.debut)) {
    res += texte.slice(pos, l.debut) + formatLien(l.concept, texte.slice(l.debut, l.fin));
    pos = l.fin;
  }
  return res + texte.slice(pos);
}

/** Contrôle : retirer les liens ajoutés redonne exactement le texte d'origine. */
export function controleSansLiens(original: string, avecLiens: string, liens: Lien[]): boolean {
  let t = avecLiens;
  for (const l of liens.filter(l => l.actif)) t = t.replace(formatLien(l.concept, l.texte), l.texte);
  return t === original;
}
