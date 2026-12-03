// ─ Module : core/atlas
// Rôle : option Atlas (second cerveau) — gabarits des fiches concept/thème/HUB, découpe d'une fiche en zones,
//        contrôles (thème avec source, passage recopié de la note, anti-doublon source+rubrique), ajouts par
//        zones et contrôle « zone de Vincent intacte ». Pur, sans Obsidian, sans IA.
// Entrées : contenus des notes, fiches existantes, sorties des agents. · Sorties : contenus de fiches, rejets motivés.
// Invariants : rien d'inventé (un passage introuvable dans la note source est rejeté) ; Atlas n'écrit que par ajout
//              dans SES zones (bande formules avant le titre, section ## ⚡ Atlas) ; la zone de Vincent est intacte
//              octet pour octet ; un concept = une fiche (alias, jamais de doublon) ; les formules sont intégrées
//              (![[X (formule)]]), jamais recopiées.
import { CHARTE } from '../charte';
import { nomFiche } from './formules';

export type TypeExtrait = 'definition' | 'element_important' | 'exemple' | 'formule' | 'piege' | 'selon_le_cours';
export interface Extrait { concept: string; type: TypeExtrait; passage: string; variables?: string; }
export interface Theme { nom: string; rattache_a?: string; sources: string[]; concepts: string[]; }

export const SECTION_ATLAS = '## ⚡ Atlas';
const plat = (t: string) => t.toLowerCase().normalize('NFC').replace(/\s+/g, ' ').trim();

// ───────── contrôles ─────────

/** Thèmes du cartographe : un thème doit citer une source réelle (entrée de plan ou titre de note) et des concepts connus. */
export function controlerThemes(bruts: Theme[], sourcesValides: string[], conceptsValides: string[]): { retenus: Theme[]; rejets: string[] } {
  const sv = sourcesValides.map(plat);
  const cv = new Map(conceptsValides.map(c => [plat(c), c]));
  const retenus: Theme[] = []; const rejets: string[] = [];
  const vus = new Set<string>();
  for (const t of bruts) {
    const nom = (t.nom ?? '').trim();
    if (!nom || /[[\]#^|\\/:]/.test(nom)) { rejets.push(`« ${nom} » : nom vide ou invalide`); continue; }
    if (vus.has(plat(nom))) { rejets.push(`« ${nom} » : thème en double`); continue; }
    const sources = (t.sources ?? []).filter(s => { const q = plat(s); return sv.some(x => x.includes(q) || q.includes(x)); });
    if (!sources.length) { rejets.push(`« ${nom} » : aucune source réelle citée (plan ou titre de note)`); continue; }
    const concepts = [...new Set((t.concepts ?? []).map(c => cv.get(plat(c))).filter((c): c is string => !!c))];
    vus.add(plat(nom));
    retenus.push({ nom, rattache_a: t.rattache_a?.trim() || undefined, sources, concepts });
  }
  return { retenus, rejets };
}

/** Extraits du copiste : le passage doit exister dans la note (espaces normalisés) et viser un concept validé. */
export function controlerExtraits(note: string, bruts: Extrait[], conceptsValides: string[]): { retenus: Extrait[]; rejets: string[] } {
  const n = plat(note);
  const cv = new Map(conceptsValides.map(c => [plat(c), c]));
  const retenus: Extrait[] = []; const rejets: string[] = [];
  for (const e of bruts) {
    const concept = cv.get(plat(e.concept ?? ''));
    if (!concept) { rejets.push(`« ${e.concept} » : concept hors de la liste validée`); continue; }
    const passage = (e.passage ?? '').trim();
    if (!passage) { rejets.push(`${concept} : passage vide`); continue; }
    // Le copiste peut recoller des bouts de la même note : chaque morceau (séparé par … ou retour) doit exister.
    const morceaux = passage.split(/\n+|…/).map(plat).filter(x => x.length >= 3);
    const absent = morceaux.find(m => !n.includes(m));
    if (absent) { rejets.push(`${concept} (${e.type}) : passage introuvable dans la note — « ${absent.slice(0, 60)}… »`); continue; }
    retenus.push({ concept, type: e.type, passage, variables: e.variables?.trim() || undefined });
  }
  return { retenus, rejets };
}

// ───────── fiches : zones et ajouts ─────────

export interface ZonesFiche { avantTitre: string; titre: string; zoneVincent: string; sectionAtlas: string; }

/** Découpe une fiche : [yaml + bande formules] / ligne de titre / zone de Vincent / section ⚡ Atlas. null = pas de titre #. */
export function decouperFiche(contenu: string): ZonesFiche | null {
  const m = contenu.match(/^# [^\n]*$/m);
  if (!m) return null;
  const avantTitre = contenu.slice(0, m.index!);
  const apresTitre = contenu.slice(m.index! + m[0].length);
  const i = apresTitre.indexOf('\n' + SECTION_ATLAS);
  if (i < 0) return { avantTitre, titre: m[0], zoneVincent: apresTitre, sectionAtlas: '' };
  // Le séparateur --- juste avant la section appartient à la section Atlas, pas à la zone de Vincent.
  let fin = i;
  const avant = apresTitre.slice(0, i);
  const sep = avant.match(/\n---[ \t]*\n?[ \t]*$/);
  if (sep) fin = sep.index!;
  return { avantTitre, titre: m[0], zoneVincent: apresTitre.slice(0, fin), sectionAtlas: apresTitre.slice(fin) };
}

/** La zone de Vincent (et son titre) est-elle intacte octet pour octet entre deux versions ? */
export function zoneVincentIntacte(avant: string, apres: string): boolean {
  const a = decouperFiche(avant), b = decouperFiche(apres);
  if (!a || !b) return false;
  return a.titre === b.titre && a.zoneVincent === b.zoneVincent;
}

const dateDe = (d: string) => d;

/** Un bloc ⚡ Atlas (callout replié) avec provenance. */
export function blocAtlas(type: TypeExtrait | 'stub', rubrique: string, origine: string, corps: string, sourceNote: string, date: string): string {
  const callout = (CHARTE.atlas?.types_callout ?? {})[type] ?? 'abstract';
  const lignes = corps.split('\n').map(l => `> ${l}`).join('\n');
  return `> [!${callout}]- ${rubrique} — ${origine}\n${lignes}\n> source:: [[${sourceNote}]] · date:: ${dateDe(date)}`;
}

/** Bande formule : INTÉGRATION de la fiche formule (décision 2026-10-18), jamais une copie. */
export const bandeFormule = (concept: string): string => `![[${nomFiche(concept)}]]`;

/** Fiche concept neuve : YAML, bande éventuelle, titre, zone de Vincent vide (3 lignes), section ⚡ Atlas. */
export function creerFicheConcept(nom: string, cours: string, theme: string, aliases: string[], bandes: string[], blocs: string[]): string {
  return `---
type: concept
cours: ["[[${cours}]]"]
theme: "[[${theme}]]"
aliases: [${aliases.join(', ')}]
---
${bandes.length ? '\n' + bandes.join('\n') + '\n' : ''}
# ${nom}



---
${SECTION_ATLAS}

${blocs.join('\n\n')}
`;
}

/** Ajoute à une fiche existante : bandes manquantes avant le titre, blocs à la fin de la section ⚡ Atlas (créée au besoin). */
export function ajouterAFiche(contenu: string, bandes: string[], blocs: string[]): string | null {
  const z = decouperFiche(contenu);
  if (!z) return null;
  const nouvellesBandes = bandes.filter(b => !z.avantTitre.includes(b));
  const avantTitre = nouvellesBandes.length ? z.avantTitre.replace(/\n*$/, '\n\n') + nouvellesBandes.join('\n') + '\n\n' : z.avantTitre;
  let section = z.sectionAtlas;
  if (!section.trim()) section = `\n---\n${SECTION_ATLAS}\n`;
  if (blocs.length) section = section.replace(/\n*$/, '\n\n') + blocs.join('\n\n') + '\n';
  const resultat = avantTitre + z.titre + z.zoneVincent + section;
  return zoneVincentIntacte(contenu, resultat) ? resultat : null;
}

/** Blocs déjà présents dans une fiche : clés « rubrique|note source » pour l'anti-doublon. */
export function blocsExistants(contenu: string): Set<string> {
  const res = new Set<string>();
  for (const m of contenu.matchAll(/^> \[![a-z]+\]-? ([^—\n]+)—[^\n]*\n(?:^>[^\n]*\n)*?^> source:: \[\[([^\]|#]+)/gm))
    res.add(`${m[1].trim()}|${m[2].trim()}`);
  return res;
}

/** Note de thème neuve (même gabarit : zone de Vincent en haut, liste générée en bas). */
export function creerFicheTheme(nom: string, cours: string, concepts: string[], date: string): string {
  return `---
type: theme
cours: ["[[${cours}]]"]
---

# ${nom}



---
${SECTION_ATLAS}

${listeTheme(cours, concepts, date)}
`;
}

export function listeTheme(cours: string, concepts: string[], date: string): string {
  return `> [!abstract]- Concepts du thème — ${cours}\n${concepts.map(c => `> - [[${c}]]`).join('\n')}\n> source:: [[${cours}]] · date:: ${date}`;
}

/** HUB : section ⚡ Atlas régénérée (zone de Vincent préservée par ajouterAFiche côté appelant). */
export function contenuHub(themes: { nom: string; concepts: number }[], date: string): string {
  return `---
type: atlas-hub
---

# Atlas — HUB



---
${SECTION_ATLAS}

> [!info] Thèmes de l'Atlas — mis à jour le ${date}
${themes.map(t => `> - [[${t.nom}]] · ${t.concepts} concept(s)`).join('\n')}
`;
}

/** Latex d'un passage de formule : contenu du premier $$…$$ ou $…$, sinon null (la bande intégrera un callout texte). */
export function latexDe(passage: string): string | null {
  const bloc = passage.match(/\$\$([\s\S]+?)\$\$/);
  if (bloc) return bloc[1].trim();
  const ligne = passage.match(/\$([^$\n]+)\$/);
  return ligne ? ligne[1].trim() : null;
}

/** Fiche formule créée par Atlas : bloc vert + provenance (source unique de vérité, intégrée partout). */
export function ficheFormuleAtlas(concept: string, latex: string, variables: string | undefined, sourceNote: string, date: string): string {
  return `---
type: formule
---

> [!formule] [[${nomFiche(concept)}]]
> $$${latex}$$
${variables ? `> ${variables}\n` : ''}> source:: [[${sourceNote}]] · date:: ${date}
`;
}
