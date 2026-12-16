// ─ Module : noyau/option
// Rôle : le contrat que chaque option du programme implémente ; le noyau ne connaît que ce contrat, jamais une option précise.
// Entrées : — (types seulement). · Sorties : interfaces Option et ContexteOption.
// Dépendances : types du noyau, de la charte, de core et de l'ui (types uniquement).
// Invariants : le noyau n'importe JAMAIS src/options/* ; une option n'importe JAMAIS une autre option ; toute communication passe par ce contrat et les ressources partagées.
import type { ContexteIA } from '../ia/api';
import type { Concept } from '../core/concepts';
import type { ProfilResume } from '../charte';
import type { Carte, Element } from '../ui/cartes';
import type { Reglages } from './reglages';
import type { Noter } from './journal';

/** Ce que le moteur fournit à une option pour traiter un bloc. */
export interface ContexteOption {
  ia: ContexteIA;
  reglages: Reglages;
  listeConcepts(): Concept[];
  noteCourante: string;           // nom de la note (sans .md)
  chemin?: string;                // chemin de la note dans le vault
  contexte?: string;              // phrase entourant une sélection partielle, lecture seule
  /** « Tentative Extra » (Corriger) : contexte de la note autour du bloc — déclenche l'agent renforcé. */
  extra?: { contexteNote: string };
  profil?: ProfilResume;          // résumé : profil choisi au lancement
  noter?: Noter;                  // journal du run en cours
  /** Plans : fichier plan SmartExplorerOBS du cours de cette note (fourni par l'hôte, null si absent). */
  planDe?(cheminNote: string): Promise<{ chemin: string; contenu: string } | null>;
  /** Formules : existence d'une note du vault (chemin complet avec .md). */
  noteExiste?(chemin: string): boolean;
  /** Formules : créer une note (dossiers créés au besoin). Seule écriture hors de la note courante, déclenchée par Accepter. */
  creerNote?(chemin: string, contenu: string): Promise<'cree' | 'existe' | 'erreur'>;
}

export interface EntreeMenu { titre: string; params?: { profil?: ProfilResume }; }
export interface CommandeOption { id: string; nom: string; params?: { profil?: ProfilResume }; }

/** Une option du programme (Corriger, Résumer, Concepts, Prompt libre…). */
export interface Option {
  id: Carte['action'];
  titre: string;
  icone: string;
  /** Entrées du menu de la pastille (Résumer en a une par profil). */
  menu(reglages: Reglages): EntreeMenu[];
  /** Commandes Obsidian de l'option. */
  commandes(): CommandeOption[];
  /** Demande une consigne avant de lancer (Prompt libre). */
  demandeConsigne?: boolean;
  /** Découpage propre à l'option : 'unique' = un seul bloc (Plans : doit voir la note entière) ;
      'taille' = regroupement jusqu'à la taille max (Résumer : un paragraphe seul ne se résume pas) ;
      absent = réglage de l'utilisateur (paragraphe par défaut). */
  decoupage?: 'unique' | 'taille';
  /** Message affiché pendant le premier traitement. */
  messageInitial?: string;
  /** Traite un bloc et rend la mise à jour de sa carte. */
  traiter(ctx: ContexteOption, carte: Pick<Carte, 'id' | 'bloc' | 'original' | 'consigne' | 'profil'>): Promise<Partial<Carte>>;
  /** Texte inséré par « Accepter » quand il ne vient pas du brouillon/suggestion (Concepts). */
  texteAccepte?(carte: Carte): string;
  /** Résumé : relancer le résumé avec la liste validée (+ idées à réintégrer). */
  lancerResume?(ctx: ContexteOption, carte: Carte, reintegrer: string[]): Promise<Partial<Carte>>;
  /** Résumé : reproposer des éléments clés en gardant la liste validée et les rejets. */
  reproposerElements?(ctx: ContexteOption, carte: Carte): Promise<Partial<Carte>>;
  /** Après « Accepter » : effets validés par la carte en dehors de la note (Formules : créer les fiches). Rend des messages à notifier. */
  apresAccepter?(ctx: ContexteOption, carte: Carte): Promise<string[]>;
}

/** Petit utilitaire partagé : liste d'éléments à partir des imposés + propositions. */
export function versElements(imposes: string[], proposes: string[]): Element[] {
  return [...imposes.map(t => ({ texte: t, actif: true, impose: true })), ...proposes.map(t => ({ texte: t, actif: true, impose: false }))];
}
