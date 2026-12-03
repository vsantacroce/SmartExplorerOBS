// ─ Module : ia/api
// Rôle : appel d'un agent — outil imposé (réponse JSON), validation par schéma, relances limitées, trace au journal.
// Entrées : ContexteIA (transport, clé, modèle, noter) + message. · Sorties : réponse validée + motif d'écart éventuel.
// Dépendances : charte, ia/schema, noyau/journal (type Noter).
// Invariants : 1 relance de contrôle max (charte) ; chaque appel et chaque relance sont notés au journal ; jamais de clé dans le journal.
import { CHARTE, NomAgent, PROMPTS } from '../charte';
import { schemaPourApi, valider } from './schema';
import type { Noter } from '../noyau/journal';

export interface RequeteHttp { url: string; method: string; headers: Record<string, string>; body?: string; }
export interface ReponseHttp { status: number; json: any; text: string; }
export type Transport = (r: RequeteHttp) => Promise<ReponseHttp>;

export interface ContexteIA {
  transport: Transport;
  cle: () => string | null;
  modele: (agent: NomAgent) => string;
  attendre?: (ms: number) => Promise<void>;
  noter?: Noter;                   // journal du run en cours (facultatif)
}

export class ErreurIA extends Error {}

export interface Verdict { motif: string; manquants?: string[]; }
export interface ResultatAgent<T> { res: T; motif: string | null; essais: number; }

const OUTIL = 'repondre';
const modeAuto = new Set<string>();   // modèles qui refusent l'outil imposé

function extraireJson(texte: string): any {
  const a = texte.indexOf('{'), b = texte.lastIndexOf('}');
  if (a < 0 || b <= a) throw new ErreurIA('réponse sans JSON');
  return JSON.parse(texte.slice(a, b + 1));
}

async function requete(ctx: ContexteIA, agent: NomAgent, message: string, vars: Record<string, string> = {}): Promise<any> {
  const cle = ctx.cle();
  if (!cle) throw new ErreurIA('Clé API absente : renseigne-la dans les réglages du plugin.');
  const m = CHARTE.modeles[agent];
  const model = ctx.modele(agent);
  const auto = modeAuto.has(model);
  const body: any = {
    model,
    max_tokens: m.max_tokens,
    system: PROMPTS[agent].system.replace(/\{(\w+)\}/g, (x, k) => vars[k] ?? x) + (auto ? `\n\nRéponds uniquement en appelant l'outil « ${OUTIL} ».` : ''),
    messages: [{ role: 'user', content: message }],
    tools: [{ name: OUTIL, description: 'Renvoie la réponse structurée.', input_schema: schemaPourApi(CHARTE.schemas[agent]) }],
    tool_choice: auto ? { type: 'auto' } : { type: 'tool', name: OUTIL },
  };
  if (m.temperature !== undefined) body.temperature = m.temperature;

  const attendre = ctx.attendre ?? (ms => new Promise(r => setTimeout(r, ms)));
  for (let essaiReseau = 0; ; essaiReseau++) {
    let rep: ReponseHttp;
    const t0 = Date.now();
    try {
      rep = await ctx.transport({
        url: CHARTE.api.url, method: 'POST', body: JSON.stringify(body),
        headers: { 'content-type': 'application/json', 'x-api-key': cle, 'anthropic-version': CHARTE.api.version },
      });
    } catch (e: any) {
      ctx.noter?.('warn', 'api', 'reseau', { agent, essai: essaiReseau + 1, motif: String(e?.message ?? e) });
      if (essaiReseau < 2) { await attendre(1500 * (essaiReseau + 1)); continue; }
      throw new ErreurIA('Réseau indisponible : ' + (e?.message ?? e));
    }
    const msg = rep.json?.error?.message ?? rep.text ?? '';
    ctx.noter?.(rep.status === 200 ? 'debug' : 'warn', 'api', 'reponse', {
      agent, modele: model, statut: rep.status, duree_ms: Date.now() - t0,
      tokens_entree: rep.json?.usage?.input_tokens, tokens_sortie: rep.json?.usage?.output_tokens,
      // Le message d'erreur de l'API est indispensable au diagnostic ; il ne contient jamais la clé.
      ...(rep.status === 200 ? {} : { type_erreur: rep.json?.error?.type, motif: String(msg).slice(0, 300) }),
    });
    if (rep.status === 200) {
      const contenu: any[] = rep.json?.content ?? [];
      const outil = contenu.find(c => c.type === 'tool_use' && c.name === OUTIL);
      if (outil) return outil.input;
      const texte = contenu.filter(c => c.type === 'text').map(c => c.text).join('\n');
      return extraireJson(texte);
    }
    if (rep.status === 401 || rep.status === 403) throw new ErreurIA('Clé API refusée par Anthropic.');
    if ((rep.status === 429 || rep.status >= 500) && essaiReseau < 2) { await attendre(2000 * (essaiReseau + 1)); continue; }
    if (rep.status === 400 && !auto && /tool_choice|thinking/i.test(msg)) {
      // Ce modèle refuse l'outil imposé : on retient le repli pour toute la session et on le dit au journal,
      // sinon le 400 isolé donne l'illusion d'un échec alors que la seconde tentative aboutit.
      modeAuto.add(model);
      ctx.noter?.('info', 'api', 'mode_auto', { agent, modele: model, motif: 'outil imposé refusé, repli sur tool_choice auto' });
      return requete(ctx, agent, message, vars);
    }
    throw new ErreurIA(`Erreur API ${rep.status} : ${msg}`.slice(0, 300));
  }
}

/**
 * Appelle un agent, valide la réponse (schéma puis vérification métier) et relance au plus N fois.
 * Renvoie le dernier résultat valide au format, avec le motif s'il reste un écart (l'appelant décide).
 */
export async function appelerAgent<T>(
  ctx: ContexteIA, agent: NomAgent, message: string,
  verifier?: (r: T) => Verdict | null,
  relances: number = CHARTE.api.relances_auto,
  vars: Record<string, string> = {},
): Promise<ResultatAgent<T>> {
  let motif: Verdict | null = null; let dernier: T | null = null; let essais = 0;
  for (let i = 0; i <= relances; i++) {
    essais++;
    if (motif) ctx.noter?.('info', 'controle', 'relance', { agent, essai: essais, motif: motif.motif });
    const msg = motif
      ? message + '\n\n' + PROMPTS[agent].relance.replace('{motif}', motif.motif).replace('{manquants}', (motif.manquants ?? []).join(', ') || '—')
      : message;
    let brut: any;
    try { brut = await requete(ctx, agent, msg, vars); }
    catch (e) {
      if (e instanceof ErreurIA && /réponse sans JSON|JSON/.test(e.message) && i < relances) { motif = { motif: 'réponse illisible, utilise l\'outil' }; continue; }
      if (e instanceof SyntaxError && i < relances) { motif = { motif: 'JSON invalide' }; continue; }
      throw e;
    }
    const erreur = valider(CHARTE.schemas[agent], brut);
    if (erreur) { motif = { motif: `format incorrect (${erreur})` }; continue; }
    dernier = brut as T;
    motif = verifier ? verifier(dernier) : null;
    if (!motif) { ctx.noter?.('debug', 'controle', 'ok', { agent, essais }); return { res: dernier, motif: null, essais }; }
  }
  if (dernier === null) throw new ErreurIA(`Réponse au mauvais format après ${essais} essais (${motif?.motif}).`);
  ctx.noter?.('warn', 'controle', 'ecart_persistant', { agent, essais, motif: motif?.motif });
  return { res: dernier, motif: motif?.motif ?? null, essais };
}

// ───────── conversation avec outils (panneau Discussion) ─────────

/**
 * Retire les blocs de réflexion interne (thinking) des messages assistant d'un historique.
 * Leurs signatures sont liées à une conversation précise : rejouées après un changement d'historique
 * (nouvelle question, taille, rechargement), l'API les refuse (400 « Invalid signature »). On ne les
 * garde que PENDANT la boucle d'outils d'un même tour, jamais d'un tour à l'autre ni sur disque.
 */
export function nettoyerPensees(messages: MessageIA[]): void {
  for (const m of messages) {
    if (m.role !== 'assistant' || !Array.isArray(m.content)) continue;
    const garde = m.content.filter((b: any) => b?.type !== 'thinking' && b?.type !== 'redacted_thinking');
    if (garde.length !== m.content.length) m.content = garde.length ? garde : [{ type: 'text', text: '…' }];
  }
}

export interface OutilIA { name: string; description: string; input_schema: any; }
export interface MessageIA { role: 'user' | 'assistant'; content: any; }

/**
 * Conversation libre avec outils (tool_choice auto) : l'agent répond en texte et peut appeler les outils
 * fournis ; chaque appel passe par `executer` (l'appelant garantit la lecture seule). Boucle plafonnée
 * par charte.discussion.max_outils. `messages` est MUTÉ : les tours outils y sont ajoutés, l'appelant
 * garde ainsi l'historique exact pour la suite de la conversation.
 */
export async function converser(
  ctx: ContexteIA, agent: NomAgent, messages: MessageIA[],
  outils: OutilIA[], executer: (nom: string, args: any) => Promise<string>,
  surOutil?: (nom: string, args: any) => void,
  supplementSystem?: string,
  maxOutils: number = Number(CHARTE.discussion?.max_outils ?? 12),
): Promise<{ texte: string; appelsOutils: number; tokens: { entree: number; sortie: number } }> {
  const cle = ctx.cle();
  if (!cle) throw new ErreurIA('Clé API absente : renseigne-la dans les réglages du plugin.');
  // Les blocs de réflexion des tours PRÉCÉDENTS ne sont jamais rejoués (signatures liées à l'historique exact).
  nettoyerPensees(messages);
  const m = CHARTE.modeles[agent];
  const attendre = ctx.attendre ?? (ms => new Promise(r => setTimeout(r, ms)));
  let appelsOutils = 0;
  const tokens = { entree: 0, sortie: 0 };
  for (let tour = 0; ; tour++) {
    const body = {
      model: ctx.modele(agent), max_tokens: m.max_tokens,
      system: PROMPTS[agent].system + (supplementSystem ? '\n\n' + supplementSystem : ''),
      messages, tools: outils, tool_choice: { type: 'auto' },
    };
    let rep: ReponseHttp | null = null;
    for (let essai = 0; essai < 3; essai++) {
      const t0 = Date.now();
      try {
        rep = await ctx.transport({
          url: CHARTE.api.url, method: 'POST', body: JSON.stringify(body),
          headers: { 'content-type': 'application/json', 'x-api-key': cle, 'anthropic-version': CHARTE.api.version },
        });
      } catch (e: any) {
        ctx.noter?.('warn', 'api', 'reseau', { agent, essai: essai + 1, motif: String(e?.message ?? e) });
        if (essai < 2) { await attendre(1500 * (essai + 1)); continue; }
        throw new ErreurIA('Réseau indisponible : ' + (e?.message ?? e));
      }
      ctx.noter?.(rep.status === 200 ? 'debug' : 'warn', 'api', 'reponse', {
        agent, modele: body.model, statut: rep.status, duree_ms: Date.now() - t0, tour,
        tokens_entree: rep.json?.usage?.input_tokens, tokens_sortie: rep.json?.usage?.output_tokens,
        ...(rep.status === 200 ? {} : { motif: String(rep.json?.error?.message ?? rep.text ?? '').slice(0, 300) }),
      });
      if (rep.status === 200) { tokens.entree += Number(rep.json?.usage?.input_tokens ?? 0); tokens.sortie += Number(rep.json?.usage?.output_tokens ?? 0); break; }
      if (rep.status === 401 || rep.status === 403) throw new ErreurIA('Clé API refusée par Anthropic.');
      if ((rep.status === 429 || rep.status >= 500) && essai < 2) { await attendre(2000 * (essai + 1)); rep = null; continue; }
      throw new ErreurIA(`Erreur API ${rep.status} : ${String(rep.json?.error?.message ?? rep.text ?? '')}`.slice(0, 300));
    }
    const contenu: any[] = rep!.json?.content ?? [];
    const texte = contenu.filter(c => c.type === 'text').map(c => c.text).join('\n').trim();
    const demandes = contenu.filter(c => c.type === 'tool_use');
    if (!demandes.length || rep!.json?.stop_reason !== 'tool_use') return { texte, appelsOutils, tokens };
    if (appelsOutils + demandes.length > maxOutils) {
      ctx.noter?.('warn', 'discussion', 'plafond_outils', { appels: appelsOutils });
      return { texte: texte || `(recherche interrompue : plafond de ${maxOutils} consultations atteint — précise ta question)`, appelsOutils, tokens };
    }
    messages.push({ role: 'assistant', content: contenu });
    const resultats: any[] = [];
    for (const d of demandes) {
      appelsOutils++;
      surOutil?.(d.name, d.input ?? {});
      let sortie: string; let erreur = false;
      try { sortie = await executer(d.name, d.input ?? {}); }
      catch (e: any) { sortie = `Erreur de l'outil : ${e?.message ?? e}`; erreur = true; }
      ctx.noter?.('info', 'discussion', 'outil', { outil: d.name, args: d.input, erreur, taille: sortie.length });
      resultats.push({ type: 'tool_result', tool_use_id: d.id, content: sortie.slice(0, 100000), is_error: erreur });
    }
    messages.push({ role: 'user', content: resultats });
  }
}

/** Modèles disponibles sur le compte (GET /v1/models) : l'utilisateur choisit dans une liste, il n'écrit jamais un identifiant. */
export async function listerModeles(ctx: ContexteIA): Promise<{ id: string; nom: string }[]> {
  const cle = ctx.cle();
  if (!cle) throw new ErreurIA('Clé API absente : renseigne-la dans les réglages du plugin.');
  const rep = await ctx.transport({
    url: String(CHARTE.api.url).replace(/\/messages$/, '/models?limit=100'),
    method: 'GET', headers: { 'x-api-key': cle, 'anthropic-version': CHARTE.api.version },
  });
  if (rep.status !== 200) throw new ErreurIA(`Erreur API ${rep.status} : ${String(rep.json?.error?.message ?? rep.text ?? '').slice(0, 200)}`);
  return (rep.json?.data ?? []).map((m: any) => ({ id: String(m.id), nom: String(m.display_name ?? m.id) }));
}

/** Limite le nombre d'appels simultanés. */
export function limiteur(n: number) {
  let actifs = 0; const file: (() => void)[] = [];
  return async function <T>(f: () => Promise<T>): Promise<T> {
    if (actifs >= n) await new Promise<void>(r => file.push(r));
    actifs++;
    try { return await f(); } finally { actifs--; file.shift()?.(); }
  };
}
