// ─ Module : core/fournisseurs
// Rôle : fournisseurs d'IA ajoutés librement par l'utilisateur (nom, format d'API, adresse) ; choix fournisseur + modèle par
//        outil ; listes de modèles. Rien n'est imposé : les suggestions ne servent qu'à préremplir.
// Entrées : réglages, réponses des API de modèles. · Sorties : identifiants, choix migrés, modèles de conversation, adresses.
// Invariants : « anthropic » = le Claude d'origine (clé transférée à la création du coffre) ; un choix ancien (modèle seul)
//              devient « Claude + ce modèle ».

/** Format d'API : celui de Claude (Messages) ou le format « chat » d'OpenAI, que suivent OpenRouter, Mistral, ChatGPT… */
export type FormatApi = 'anthropic' | 'openai';
export interface Fournisseur { id: string; nom: string; format: FormatApi; url: string }
export interface ChoixModele { fournisseur: string; modele: string }

export const CLAUDE_PAR_DEFAUT: Fournisseur = { id: 'anthropic', nom: 'Claude', format: 'anthropic', url: 'https://api.anthropic.com/v1' };

/** Pour préremplir la case « Ajouter un fournisseur » ; tout reste modifiable, et « Autre » laisse tout vide. */
export const SUGGESTIONS: Omit<Fournisseur, 'id'>[] = [
  { nom: 'Claude', format: 'anthropic', url: 'https://api.anthropic.com/v1' },
  { nom: 'OpenRouter', format: 'openai', url: 'https://openrouter.ai/api/v1' },
  { nom: 'Mistral', format: 'openai', url: 'https://api.mistral.ai/v1' },
  { nom: 'ChatGPT', format: 'openai', url: 'https://api.openai.com/v1' },
];

export const NOMS_FORMATS: Record<FormatApi, string> = { anthropic: 'Claude (API Messages)', openai: 'Compatible OpenAI (OpenRouter, Mistral, ChatGPT…)' };

/** Identifiant tiré du nom, unique parmi `existants`. */
export function nouvelId(nom: string, existants: string[]): string {
  const base = nom.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'fournisseur';
  let id = base, n = 2;
  while (existants.includes(id)) id = `${base}-${n++}`;
  return id;
}

/** Fournisseur reconnu à la forme de la clé collée ; null si la forme est inconnue (on demande alors le fournisseur). */
export function reconnaitreCle(cle: string): Omit<Fournisseur, 'id'> | null {
  const k = cle.trim();
  const par = (nom: string) => SUGGESTIONS.find(s => s.nom === nom) ?? null;
  if (/^sk-ant-/.test(k)) return par('Claude');
  if (/^sk-or-/.test(k)) return par('OpenRouter');
  if (/^mstrl_/.test(k) || /^[A-Za-z0-9]{32}$/.test(k)) return par('Mistral');
  if (/^sk-/.test(k)) return par('ChatGPT');
  return null;
}

/** « sk-ant-a…7Kq2 » : le début et la fin, pour reconnaître la clé sans la montrer. */
export function debutFinCle(cle: string): string {
  return cle.length > 16 ? `${cle.slice(0, 8)}…${cle.slice(-4)}` : '…';
}

/** « …1234 » : assez pour reconnaître une clé, jamais assez pour la reconstituer. */
export function cleMasquee(cle: string): string {
  return cle.length > 8 ? '…' + cle.slice(-4) : '…';
}

/** Choix par outil : les choix déjà faits, sinon « Claude + le modèle des anciens réglages ». */
export function migrerChoix(modeles: Record<string, string>, choix?: Partial<Record<string, ChoixModele>>): Record<string, ChoixModele> {
  const sortie: Record<string, ChoixModele> = {};
  for (const [agent, modele] of Object.entries(modeles)) sortie[agent] = choix?.[agent] ?? { fournisseur: 'anthropic', modele };
  return sortie;
}

/** Haiku remplacé par le modèle par défaut de la charte (choix de l'utilisateur, 16.12.2026 : Sonnet pour les tâches
 *  répétées). Seuls les choix Claude sur un modèle Haiku changent ; appliqué une seule fois par le plugin. */
export function sansHaiku(choix: Record<string, ChoixModele>, modeles: Record<string, string>, defauts: Record<string, string>):
  { choix: Record<string, ChoixModele>; modeles: Record<string, string> } {
  const haiku = (m?: string) => !!m && m.startsWith('claude-haiku');
  const c: Record<string, ChoixModele> = {}, m: Record<string, string> = { ...modeles };
  for (const [a, x] of Object.entries(choix)) c[a] = x.fournisseur === 'anthropic' && haiku(x.modele) && defauts[a] ? { ...x, modele: defauts[a] } : x;
  for (const [a, x] of Object.entries(modeles)) if (haiku(x) && defauts[a]) m[a] = defauts[a];
  return { choix: c, modeles: m };
}

const hote = (url: string) => { try { return new URL(url).hostname; } catch { return ''; } };
const sansBarre = (url: string) => url.replace(/\/+$/, '');

export const urlChat = (f: Fournisseur) => sansBarre(f.url) + (f.format === 'anthropic' ? '/messages' : '/chat/completions');
export const urlModeles = (f: Fournisseur) => sansBarre(f.url) + (f.format === 'anthropic' ? '/models?limit=100' : '/models');
/** L'API d'OpenAI veut `max_completion_tokens` ; les autres (OpenRouter, Mistral…) `max_tokens`. */
export const champMaxTokens = (f: Fournisseur) => (hote(f.url) === 'api.openai.com' ? 'max_completion_tokens' : 'max_tokens');

/** Modèles utiles pour nos outils (conversation) dans la liste brute d'un fournisseur ; inconnu = la liste telle quelle. */
export function modelesDeChat(f: Fournisseur, liste: any[]): { id: string; nom: string }[] {
  const h = hote(f.url);
  const garder = (m: any): boolean => {
    const id = String(m?.id ?? '');
    if (h === 'api.mistral.ai') return m?.capabilities?.completion_chat === true;
    if (h === 'api.openai.com') return /^(gpt-|o\d|chatgpt-)/.test(id) && !/(tts|transcribe|audio|realtime|image|search|embedding|moderation)/.test(id);
    return !!id;
  };
  return liste.filter(garder).map(m => ({ id: String(m.id), nom: String(m.display_name ?? m.name ?? m.id) }));
}

/** Choix préférés de la charte (ex. correcteur → Luna via OpenRouter) : appliqués une seule fois par outil, dès qu'un
 *  fournisseur dont l'adresse contient `hote` est dans le coffre ; sinon rien ne change et on réessaiera plus tard.
 *  `faites` garde les choix déjà appliqués, pour qu'un changement manuel ultérieur soit respecté. */
export function choixPreferes(choix: Record<string, ChoixModele>, fournisseurs: Fournisseur[],
  preferes: Record<string, { hote: string; modele: string }>, faites: string[]): { choix: Record<string, ChoixModele>; faites: string[] } {
  const c = { ...choix }, f = [...faites];
  for (const [agent, p] of Object.entries(preferes ?? {})) {
    const marque = `prefere:${agent}:${p.modele}`;
    if (f.includes(marque)) continue;
    const four = fournisseurs.find(x => x.url.includes(p.hote));
    if (!four) continue;
    c[agent] = { fournisseur: four.id, modele: p.modele };
    f.push(marque);
  }
  return { choix: c, faites: f };
}
