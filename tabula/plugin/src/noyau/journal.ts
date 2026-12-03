// ─ Module : noyau/journal
// Rôle : journal structuré JSONL — la trace d'exécution complète (décisions et raisons) de chaque lancement.
// Entrées : événements notés par le moteur, les options et la couche IA. · Sorties : un fichier JSONL par run, via un support fourni par l'hôte.
// Dépendances : aucune (noyau pur, injectable partout, testable en mémoire).
// Invariants : jamais de contenu de note au-delà d'extraits courts hors niveau debug ; le rapport utilisateur dérive de ce journal, jamais l'inverse.

export type Niveau = 'debug' | 'info' | 'warn' | 'error';
const POIDS: Record<Niveau, number> = { debug: 0, info: 1, warn: 2, error: 3 };

/** Où écrire les lignes : Obsidian (dossier du plugin), mémoire (tests, banc)… */
export interface SupportJournal {
  ecrire(fichier: string, ligne: string): void | Promise<void>;
  lister?(): string[] | Promise<string[]>;
  supprimer?(fichier: string): void | Promise<void>;
}

export interface OptionsJournal {
  support: SupportJournal;
  niveau?: Niveau;                 // seuil : en dessous, l'événement n'est pas écrit (défaut : info)
  versionPlugin?: string;
  versionCharte?: string | number;
  retenirRuns?: number;            // rotation : nombre de fichiers de run conservés (défaut : 20)
  horloge?: () => Date;            // injectable pour les tests
}

export type Noter = (niveau: Niveau, etape: string, decision: string, detail?: Record<string, unknown>) => void;

export interface Run {
  id: string;
  fichier: string;
  noter: Noter;
  /** Dernière ligne du run (bilan) ; facultatif, le fichier reste lisible sans. */
  finir(bilan?: Record<string, unknown>): void;
}

/** Support mémoire pour les tests et le banc. */
export function supportMemoire() {
  const fichiers: Record<string, string[]> = {};
  const support: SupportJournal = {
    ecrire: (f, l) => { (fichiers[f] ?? (fichiers[f] = [])).push(l); },
    lister: () => Object.keys(fichiers),
    supprimer: f => { delete fichiers[f]; },
  };
  return { support, fichiers };
}

let compteurRun = 0;

export class Journal {
  private niveau: Niveau;
  constructor(private o: OptionsJournal) { this.niveau = o.niveau ?? 'info'; }

  changerNiveau(n: Niveau) { this.niveau = n; }

  /** Démarre un run (un lancement d'une option). Écrit une ligne d'entête avec les versions. */
  demarrer(option: string, contexte: Record<string, unknown> = {}): Run {
    const date = (this.o.horloge?.() ?? new Date());
    const jour = date.toISOString().slice(0, 10);
    const id = `${date.getTime().toString(36)}${(compteurRun++).toString(36)}`;
    const fichier = `${jour}_run-${id}.jsonl`;
    const ecrire = (obj: Record<string, unknown>) => {
      try { void this.o.support.ecrire(fichier, JSON.stringify(obj)); } catch { /* le journal n'interrompt jamais le travail */ }
    };
    ecrire({
      t: (this.o.horloge?.() ?? new Date()).toISOString(), run: id, niv: 'info', etape: 'run', decision: 'début',
      option, version_plugin: this.o.versionPlugin, version_charte: this.o.versionCharte, ...contexte,
    });
    const noter: Noter = (niveau, etape, decision, detail) => {
      if (POIDS[niveau] < POIDS[this.niveau]) return;
      ecrire({ t: (this.o.horloge?.() ?? new Date()).toISOString(), run: id, niv: niveau, etape, decision, ...(detail ?? {}) });
    };
    void this.rotation();
    return { id, fichier, noter, finir: bilan => ecrire({ t: (this.o.horloge?.() ?? new Date()).toISOString(), run: id, niv: 'info', etape: 'run', decision: 'fin', ...(bilan ?? {}) }) };
  }

  /** Garde les N fichiers de run les plus récents (noms triables par date). */
  private async rotation() {
    const { lister, supprimer } = this.o.support;
    if (!lister || !supprimer) return;
    try {
      const n = this.o.retenirRuns ?? 20;
      const fichiers = (await lister()).filter(f => f.endsWith('.jsonl')).sort();
      for (const f of fichiers.slice(0, Math.max(0, fichiers.length - n))) await supprimer(f);
    } catch { /* idem : jamais bloquant */ }
  }
}
