// ─ Module : core/protection
// Rôle : zones intouchables remplacées par ⟦Pn⟧ avant tout envoi, remises en place par le code.
// Entrées : texte + zones de la charte. · Sorties : texte protégé, zones, restaurer/versOrigine/marquesObligatoires.
// Dépendances : charte.
// Invariants : restaurer(proteger(t)) === t ; l'IA ne voit jamais le contenu d'une zone protégée.
import { CHARTE } from '../charte';

export interface Zone {
  repere: string;      // ⟦P3⟧
  original: string;    // contenu protégé
  nom: string;         // type de zone (formule, lien…)
  protDebut: number;   // position du repère dans le texte protégé
  origDebut: number;   // position du contenu dans le texte d'origine
}

export interface TexteProtege {
  texte: string;
  zones: Zone[];
}

export class ErreurProtection extends Error {}

const REPERE = (n: number) => String(CHARTE.protection.repere).replace('{n}', String(n));
export const REGEX_REPERE = /⟦P\d+⟧/g;

/** Protège un texte. debutDocument = la sélection commence au début de la note (frontmatter possible). */
/** action : nom de l'action en cours ; les zones dont `sauf_actions` la contient restent visibles (ex. liens pour Corriger). */
export function proteger(texte: string, debutDocument = false, premierNumero = 1, action?: string): TexteProtege {
  if (texte.includes(CHARTE.protection.refuser_si_texte_contient)) {
    throw new ErreurProtection('Le texte contient déjà le caractère « ⟦ » réservé aux repères.');
  }
  // On travaille sur une liste de segments : texte libre ou zone déjà remplacée.
  type Seg = { libre: boolean; texte: string; zone?: { nom: string } };
  let segs: Seg[] = [{ libre: true, texte }];

  for (const z of CHARTE.protection.zones) {
    if (z.debut_document && !debutDocument) continue;
    if (action && (z.sauf_actions ?? []).includes(action)) continue;
    const nouveaux: Seg[] = [];
    for (let i = 0; i < segs.length; i++) {
      const s = segs[i];
      if (!s.libre) { nouveaux.push(s); continue; }
      if (z.debut_document && i !== 0) { nouveaux.push(s); continue; }
      const flags = z.drapeaux.includes('g') ? z.drapeaux : z.drapeaux + 'g';
      const re = new RegExp(z.regex, flags);
      let dernier = 0; let m: RegExpExecArray | null;
      while ((m = re.exec(s.texte)) !== null) {
        if (m[0].length === 0) { re.lastIndex++; continue; }
        if (z.debut_document && m.index !== 0) break;
        if (m.index > dernier) nouveaux.push({ libre: true, texte: s.texte.slice(dernier, m.index) });
        nouveaux.push({ libre: false, texte: m[0], zone: { nom: z.nom } });
        dernier = m.index + m[0].length;
        if (z.debut_document) break;
      }
      if (dernier < s.texte.length) nouveaux.push({ libre: true, texte: s.texte.slice(dernier) });
    }
    segs = nouveaux;
  }

  let n = premierNumero; let prot = ''; let orig = 0;
  const zones: Zone[] = [];
  for (const s of segs) {
    if (s.libre) { prot += s.texte; orig += s.texte.length; continue; }
    const r = REPERE(n++);
    zones.push({ repere: r, original: s.texte, nom: s.zone!.nom, protDebut: prot.length, origDebut: orig });
    prot += r; orig += s.texte.length;
  }
  return { texte: prot, zones };
}

/** Remet les zones protégées en place. Les repères inconnus sont laissés tels quels (le contrôle les signale). */
export function restaurer(texte: string, zones: Zone[]): string {
  const map = new Map(zones.map(z => [z.repere, z.original]));
  return texte.replace(REGEX_REPERE, r => map.get(r) ?? r);
}

/** Convertit une position du texte protégé en position du texte d'origine. */
export function versOrigine(pos: number, zones: Zone[]): number {
  let decalage = 0;
  for (const z of zones) {
    if (z.protDebut + z.repere.length <= pos) decalage += z.original.length - z.repere.length;
    else if (z.protDebut < pos) return z.origDebut + z.original.length; // à l'intérieur d'un repère
    else break;
  }
  return pos + decalage;
}

/** Repères présents dans un extrait protégé, dans l'ordre. */
export function reperesDe(texte: string): string[] {
  return texte.match(REGEX_REPERE) ?? [];
}

/** Termes en gras ou surlignés (obligatoires dans un résumé). */
export function marquesObligatoires(texte: string): string[] {
  const res: string[] = [];
  for (const m of CHARTE.marques_obligatoires) {
    for (const x of texte.matchAll(new RegExp(m.regex, m.drapeaux))) {
      const t = (x[1] ?? x[2] ?? '').trim();
      if (t && !REGEX_REPERE.test(t)) res.push(t);
      REGEX_REPERE.lastIndex = 0;
    }
  }
  return [...new Set(res)];
}
