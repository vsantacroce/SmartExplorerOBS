// ─ Module : noyau/reglages
// Rôle : le type Reglages et ses valeurs par défaut, dérivées de la charte (source unique).
// Entrées : CHARTE. · Sorties : Reglages, reglagesParDefaut().
// Dépendances : charte uniquement.
// Invariants : toute valeur par défaut vient de la charte, jamais du code ; chaque option a son interrupteur.
import { CHARTE, NomAgent, ProfilResume } from '../charte';
import type { Niveau } from './journal';
import type { ReglagesAuto } from './segments';
import type { ChoixModele } from '../core/fournisseurs';
import type { CoffreChiffre } from '../core/coffre';

export interface Reglages {
  secretId: string;
  modeles: Record<NomAgent, string>;
  /** Fournisseur et modèle par outil (agent) ; Claude + modèle de la charte par défaut. */
  choix: Record<NomAgent, ChoixModele>;
  /** Coffre des clés API, chiffré par le mot de passe de l'utilisateur ; null tant qu'il n'est pas créé. Jamais de clé en clair. */
  coffre: CoffreChiffre | null;
  /** Sources de clés déjà reprises dans le coffre ('claude', 'mistral') : une clé retirée ensuite ne revient pas. */
  clesReprises: string[];
  /** Changements de réglages déjà appliqués une fois (ex. 'sans-haiku') : jamais réappliqués. */
  migrations: string[];
  tailleMax: number;
  sensibilite: 'souple' | 'stricte';
  /** 'paragraphe' : un bloc par paragraphe, comparable à l'œil (défaut) ; 'taille' : regroupement jusqu'à tailleMax. */
  modeBlocs: 'paragraphe' | 'taille';
  blocMinMots: number;
  parallelisme: number;
  seuilEcart: number;
  profils: ProfilResume[];
  verifStricte: boolean;
  concepts: { mode: string; dossier: string; tag: string; propriete: { cle: string; valeur: string }; iaVariantes: boolean; minLiens: number };
  /** Interrupteur par option (id → actif). Une option absente est active. */
  optionsActives: Record<string, boolean>;
  journal: { niveau: Niveau; retenirRuns: number };
  /** Pilotage par fichiers (boite/) : désactivé par défaut, plafond par session, jamais d'Accepter automatique. */
  telecommande: { active: boolean; plafond: number };
  /** Passage automatique sur la note active : hiérarchie correction → formules → concepts, délais réglables. */
  auto: ReglagesAuto;
  /** Affichage : étiquette devant le titre des encadrés ; propriétés repliées à l'ouverture d'une note. */
  affichage: { etiquettes: boolean; proprietesRepliees: boolean; logoPalette: string; logoForme: string };
}

export function reglagesParDefaut(): Reglages {
  const m: any = {};
  for (const [k, v] of Object.entries<any>(CHARTE.modeles)) m[k] = v.id;
  const c = CHARTE.concepts;
  const j = CHARTE.journal ?? {};
  return {
    secretId: 'anthropic-api-key',
    modeles: m,
    choix: Object.fromEntries(Object.entries<string>(m).map(([k, id]) => [k, { fournisseur: 'anthropic', modele: id }])) as Record<NomAgent, ChoixModele>,
    coffre: null,
    clesReprises: [],
    migrations: [],
    tailleMax: CHARTE.blocs.taille_max_mots,
    sensibilite: CHARTE.blocs.sensibilite,
    modeBlocs: CHARTE.blocs.mode ?? 'paragraphe',
    blocMinMots: CHARTE.blocs.min_mots_bloc ?? 25,
    parallelisme: CHARTE.api.parallelisme,
    seuilEcart: CHARTE.controles.correcteur.seuil_ecart,
    profils: JSON.parse(JSON.stringify(CHARTE.resume.profils)),
    verifStricte: CHARTE.controles.verificateur.actif,
    concepts: { mode: c.source.mode, dossier: c.source.dossier, tag: c.source.tag, propriete: { ...c.source.propriete }, iaVariantes: c.correspondance.ia_variantes, minLiens: c.source.min_liens },
    optionsActives: {},
    journal: { niveau: j.niveau ?? 'info', retenirRuns: j.retenir_runs ?? 20 },
    telecommande: { active: CHARTE.telecommande?.active_par_defaut ?? false, plafond: CHARTE.telecommande?.plafond_commandes ?? 20 },
    auto: {
      actif: CHARTE.passage_automatique?.actif_par_defaut ?? false,
      options: { correction: true, formules: true, concepts: true },
      delaiInactiviteS: CHARTE.passage_automatique?.delai_inactivite_s ?? 45,
      delaiEntrePassesS: CHARTE.passage_automatique?.delai_entre_passes_s ?? 10,
      minMots: CHARTE.passage_automatique?.min_mots ?? 20,
    },
    affichage: { etiquettes: true, proprietesRepliees: true, logoPalette: 'obsidian', logoForme: 'd3' },
  };
}

export function optionActive(r: Reglages, id: string): boolean {
  return r.optionsActives?.[id] !== false;
}
