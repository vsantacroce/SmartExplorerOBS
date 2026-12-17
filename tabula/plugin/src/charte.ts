// ─ Module : charte
// Rôle : accès typé à la charte et aux consignes compilées depuis ../skill (source unique des règles).
// Entrées : fichiers générés charte.json et prompts.json. · Sorties : CHARTE, PROMPTS, types NomAgent et ProfilResume.
// Dépendances : fichiers générés uniquement.
// Invariants : changer une règle = changer charte.yaml puis rebuild, jamais le code.
import charteJson from './generated/charte.json';
import promptsJson from './generated/prompts.json';

export const CHARTE: any = charteJson;
export const PROMPTS: Record<string, { system: string; relance: string }> = promptsJson as any;

export type NomAgent = 'correcteur' | 'decoupeur' | 'elements_cles' | 'resumeur' | 'reecriture' | 'verificateur' | 'concepts' | 'formules' | 'synthese' | 'guide' | 'cartographe' | 'extracteur' | 'discussion' | 'correcteur_extra' | 'plan_lecon' | 'plan_etape';

export interface ProfilResume {
  nom: string;
  prompt_general: string;
  style: 'academique' | 'laconique' | 'technique';
  forme: 'puces' | 'prose' | 'mixte';
  longueur_pct: number;
}
