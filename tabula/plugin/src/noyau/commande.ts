// ─ Module : noyau/commande
// Rôle : protocole de la télécommande — analyse et validation des fichiers de commande, forme des réponses. Pur, sans Obsidian.
// Entrées : contenu brut d'un fichier cmd-*.json. · Sorties : commande validée ou motif de refus ; type de réponse.
// Dépendances : types de l'ui (ActionCarte).
// Invariants : une commande invalide est refusée avec un motif précis, jamais devinée ; le plafond est vérifié par l'appelant avant exécution.
import type { ActionCarte } from '../ui/cartes';

export interface Commande {
  action: ActionCarte;
  note: string;                 // chemin de la note dans le vault (….md)
  selection?: string;           // texte exact à sélectionner ; absent = toute la note
  profil?: string;              // résumé : nom du profil
  consigne?: string;            // prompt libre : obligatoire
}

export interface CarteReponse {
  etape: string;
  suggestion?: string;
  message?: string;
  alertes: string[];
  elements?: string[];          // résumé : éléments clés proposés (validation humaine ensuite)
  liens?: { concept: string; texte: string; source: string }[];
}

export interface Reponse {
  statut: 'faite' | 'refusee' | 'erreur';
  recu: string;                 // horodatage ISO
  action?: ActionCarte;
  note?: string;
  motif?: string;
  cartes?: CarteReponse[];
  commandes_restantes?: number;
}

const ACTIONS: ActionCarte[] = ['correction', 'resume', 'concepts', 'prompt_libre', 'plans', 'formules'];

export function analyserCommande(brut: string): { ok: true; cmd: Commande } | { ok: false; motif: string } {
  let v: any;
  try { v = JSON.parse(brut); } catch (e: any) { return { ok: false, motif: 'JSON invalide : ' + (e?.message ?? e) }; }
  if (typeof v !== 'object' || v === null || Array.isArray(v)) return { ok: false, motif: 'la commande doit être un objet JSON' };
  if (!ACTIONS.includes(v.action)) return { ok: false, motif: `action inconnue « ${v.action} » (attendu : ${ACTIONS.join(', ')})` };
  if (typeof v.note !== 'string' || !v.note.endsWith('.md')) return { ok: false, motif: 'note : chemin .md du vault requis' };
  for (const k of ['selection', 'profil', 'consigne'] as const)
    if (v[k] !== undefined && typeof v[k] !== 'string') return { ok: false, motif: `${k} doit être un texte` };
  if (v.action === 'prompt_libre' && !(v.consigne ?? '').trim()) return { ok: false, motif: 'prompt_libre : consigne obligatoire' };
  const inconnues = Object.keys(v).filter(k => !['action', 'note', 'selection', 'profil', 'consigne'].includes(k));
  if (inconnues.length) return { ok: false, motif: `champ(s) non prévu(s) : ${inconnues.join(', ')}` };
  return { ok: true, cmd: { action: v.action, note: v.note, selection: v.selection, profil: v.profil, consigne: v.consigne } };
}

export const refus = (motif: string): Reponse => ({ statut: 'refusee', recu: new Date().toISOString(), motif });
export const erreur = (motif: string, cmd?: Commande): Reponse => ({ statut: 'erreur', recu: new Date().toISOString(), motif, action: cmd?.action, note: cmd?.note });
