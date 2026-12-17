// ─ Module : core/coffre
// Rôle : coffre des clés API, chiffré par un mot de passe. AES-GCM 256, clé dérivée par PBKDF2-SHA-256 (sel aléatoire).
// Entrées : liste des fournisseurs et de leurs clés, mot de passe. · Sorties : coffre chiffré (texte base64), ou coffre ouvert.
// Invariants : rien n'est écrit en clair ; le mot de passe n'est jamais gardé (seulement la clé dérivée, en mémoire) ;
//              chaque écriture prend un vecteur d'initialisation neuf ; un mauvais mot de passe ou un coffre abîmé → ErreurCoffre.
import { CLAUDE_PAR_DEFAUT, type Fournisseur } from './fournisseurs';

/** Un fournisseur ajouté par l'utilisateur (nom, format, adresse) et sa clé. */
export type FournisseurCle = Fournisseur & { cle: string };
export interface CoffreChiffre { v: 1; iterations: number; sel: string; iv: string; donnees: string }
export interface CoffreOuvert { cle: CryptoKey; sel: string; iterations: number; fournisseurs: FournisseurCle[] }
export class ErreurCoffre extends Error {}

export const ITERATIONS = 600000;
/** Longueur minimale du mot de passe (choix de l'utilisateur, 16.12.2026). */
export const MDP_MIN = 4;
const sub = () => globalThis.crypto.subtle;
const versB64 = (b: Uint8Array) => { let s = ''; for (const x of b) s += String.fromCharCode(x); return btoa(s); };
const deB64 = (s: string): Uint8Array<ArrayBuffer> => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const aleatoire = (n: number): Uint8Array<ArrayBuffer> => globalThis.crypto.getRandomValues(new Uint8Array(n));

async function deriver(motDePasse: string, sel: Uint8Array<ArrayBuffer>, iterations: number): Promise<CryptoKey> {
  const base = await sub().importKey('raw', new TextEncoder().encode(motDePasse), 'PBKDF2', false, ['deriveKey']);
  return sub().deriveKey({ name: 'PBKDF2', salt: sel, iterations, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}

async function sceller(cle: CryptoKey, sel: string, iterations: number, f: FournisseurCle[]): Promise<CoffreChiffre> {
  const iv = aleatoire(12);
  const chiffre = await sub().encrypt({ name: 'AES-GCM', iv }, cle, new TextEncoder().encode(JSON.stringify(f)));
  return { v: 1, iterations, sel, iv: versB64(iv), donnees: versB64(new Uint8Array(chiffre)) };
}

/** Crée un coffre neuf (nouveau sel) avec ce mot de passe. */
export async function chiffrerCoffre(f: FournisseurCle[], motDePasse: string, iterations = ITERATIONS): Promise<CoffreChiffre> {
  if (!motDePasse) throw new ErreurCoffre('Mot de passe vide.');
  const sel = aleatoire(16);
  return sceller(await deriver(motDePasse, sel, iterations), versB64(sel), iterations, f);
}

/** Ouvre le coffre ; garde la clé dérivée pour réécrire sans redemander le mot de passe. */
export async function ouvrirCoffre(c: CoffreChiffre, motDePasse: string): Promise<CoffreOuvert> {
  try {
    const cle = await deriver(motDePasse, deB64(c.sel), c.iterations);
    const clair = await sub().decrypt({ name: 'AES-GCM', iv: deB64(c.iv) }, cle, deB64(c.donnees));
    const fournisseurs = JSON.parse(new TextDecoder().decode(clair)) as FournisseurCle[];
    return { cle, sel: c.sel, iterations: c.iterations, fournisseurs };
  } catch {
    throw new ErreurCoffre('Mot de passe incorrect, ou coffre abîmé.');
  }
}

/** Réécrit le coffre ouvert avec une nouvelle liste (même sel, même mot de passe, vecteur neuf). */
export async function rechiffrer(o: CoffreOuvert, f: FournisseurCle[]): Promise<CoffreChiffre> {
  o.fournisseurs = f;
  return sceller(o.cle, o.sel, o.iterations, f);
}

/** Mistral tel que le plugin d'enregistrement l'utilise. */
export const MISTRAL: Fournisseur = { id: 'mistral', nom: 'Mistral', format: 'openai', url: 'https://api.mistral.ai/v1' };

/** Reprend les clés déjà rangées ailleurs (Claude : coffre à secrets d'Obsidian ; Mistral : plugin d'enregistrement), une seule
 *  fois par source : une clé retirée du coffre ne revient pas. Une source est notée quand sa clé est trouvée (reprise, ou déjà là). */
export function reprendreCles(liste: FournisseurCle[], trouvees: { claude?: string | null; mistral?: string | null }, faites: string[]):
  { liste: FournisseurCle[]; faites: string[]; ajoutes: string[] } {
  const l = [...liste], f = new Set(faites), ajoutes: string[] = [];
  if (trouvees.claude && !f.has('claude')) {
    if (!l.some(x => x.format === 'anthropic')) { l.unshift({ ...CLAUDE_PAR_DEFAUT, cle: trouvees.claude }); ajoutes.push('Claude'); }
    f.add('claude');
  }
  if (trouvees.mistral && !f.has('mistral')) {
    if (!l.some(x => x.url.includes('api.mistral.ai'))) {
      const ids = new Set(l.map(x => x.id));
      l.splice(l.findIndex(x => x.format !== 'anthropic') < 0 ? l.length : l.findIndex(x => x.format !== 'anthropic'), 0,
        { ...MISTRAL, id: ids.has('mistral') ? 'mistral-reprise' : 'mistral', cle: trouvees.mistral });
      ajoutes.push('Mistral');
    }
    f.add('mistral');
  }
  return { liste: l, faites: [...f], ajoutes };
}

const MOTIF_CLAUDE = /sk-ant-[A-Za-z0-9_-]{20,}/g;
/** Clé Claude rangée par Obsidian pour un autre vault de cette machine (stockage local partagé par toutes les fenêtres).
 *  Rendue seulement sans ambiguïté : une seule clé distincte, ou une seule dans une entrée qui porte l'identifiant du secret.
 *  Une valeur chiffrée par Obsidian ne ressemble pas à une clé : rien n'est rendu. */
export function cleClaudeDansStockage(entrees: [string, string][], secretId: string): string | null {
  const toutes = new Set<string>(), marquees = new Set<string>();
  for (const [k, v] of entrees) for (const m of v.match(MOTIF_CLAUDE) ?? []) {
    toutes.add(m);
    if (k.includes(secretId) || v.includes(secretId)) marquees.add(m);
  }
  if (toutes.size === 1) return [...toutes][0];
  return marquees.size === 1 ? [...marquees][0] : null;
}

/** Trousseaux d'Obsidian des autres vaults de ce PC. Obsidian les garde dans le stockage local commun à ses fenêtres :
 *  « <id du vault>-secrets-encrypted » (JSON {identifiant: valeur}, chiffré par le système), ou l'ancien « <id>-secrets » en clair.
 *  Rend la clé Claude rangée sous `secretId`, seulement si une seule valeur distincte existe. Lecture seule ; le trousseau
 *  du vault courant (`appIdActuel`) n'est pas lu. `dechiffrer` rend le JSON en clair, ou lève une erreur (entrée ignorée). */
export function cleClaudeDesTrousseaux(entrees: [string, string][], secretId: string, dechiffrer: (b64: string) => string, appIdActuel = ''): string | null {
  const textes: [string, string][] = [];
  for (const [k, v] of entrees) {
    if (appIdActuel && k.startsWith(appIdActuel + '-')) continue;
    try {
      if (k.endsWith('-secrets-encrypted')) { const b = JSON.parse(v); if (typeof b === 'string') textes.push([k, dechiffrer(b)]); }
      else if (k.endsWith('-secrets')) textes.push([k, v]);
    } catch { /* illisible : ignoré */ }
  }
  const exactes = new Set<string>();
  for (const [, t] of textes) {
    try { const x = JSON.parse(t)?.[secretId]; if (typeof x === 'string' && x.trim().startsWith('sk-ant-')) exactes.add(x.trim()); } catch { /* ignoré */ }
  }
  return exactes.size === 1 ? [...exactes][0] : null;
}
