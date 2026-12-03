// ─ Module : options/registre
// Rôle : la liste des options du programme — le SEUL endroit où les options sont énumérées.
// Entrées : les définitions d'options. · Sorties : OPTIONS, passée au moteur et à l'interface par main.ts.
// Dépendances : chaque option, le contrat du noyau.
// Invariants : supprimer une option = retirer son fichier et sa ligne ici, rien d'autre ; le noyau ne lit jamais ce fichier.
import type { Option } from '../noyau/option';
import { OPTION_CORRIGER } from './corriger';
import { OPTION_RESUMER } from './resumer';
import { OPTION_CONCEPTS } from './concepts';
import { OPTION_PLANS } from './plans';
import { OPTION_FORMULES } from './formules';
import { OPTION_PROMPT_LIBRE } from './prompt-libre';

export const OPTIONS: Option[] = [OPTION_CORRIGER, OPTION_RESUMER, OPTION_CONCEPTS, OPTION_PLANS, OPTION_FORMULES, OPTION_PROMPT_LIBRE];
