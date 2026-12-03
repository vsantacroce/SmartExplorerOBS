// ─ Module : index-concepts (application)
// Rôle : liste des concepts existants, lue dans l'index d'Obsidian (aucune liste à tenir à la main).
// Entrées : metadataCache (resolvedLinks, unresolvedLinks, aliases, textes affichés). · Sorties : Concept[] en cache, invalidé sur événement.
// Dépendances : API Obsidian, core/concepts (type), noyau/reglages (type).
// Invariants : reconstruit depuis le vault, jamais entretenu ; pièces jointes exclues.
import { App, TFile, parseFrontMatterAliases, getAllTags } from 'obsidian';
import type { Concept } from './core/concepts';
import type { Reglages } from './noyau/reglages';

const PIECE_JOINTE = /\.(png|jpe?g|gif|svg|webp|bmp|pdf|mp3|mp4|m4a|wav|ogg|webm|mov|canvas|base|excalidraw|zip|docx?|xlsx?|pptx?)$/i;

export class IndexConcepts {
  private cache: Concept[] | null = null;
  constructor(private app: App, private reglages: () => Reglages) {}
  invalider() { this.cache = null; }

  liste(): Concept[] {
    if (!this.cache) this.cache = this.construire();
    return this.cache;
  }

  private construire(): Concept[] {
    const R = this.reglages().concepts;
    const mc = this.app.metadataCache;
    const variantes = new Map<string, Set<string>>();     // titre → variantes
    const ajouter = (titre: string, v?: string) => {
      if (!titre) return;
      const s = variantes.get(titre) ?? new Set<string>(); variantes.set(titre, s);
      if (v && v.trim() && v.trim() !== titre) s.add(v.trim());
    };
    const aliasesDe = (f: TFile) => parseFrontMatterAliases(mc.getFileCache(f)?.frontmatter ?? null) ?? [];

    if (R.mode === 'liens_du_vault') {
      const compte = new Map<string, number>();
      for (const cibles of Object.values(mc.resolvedLinks)) for (const [chemin, n] of Object.entries(cibles)) {
        if (!chemin.endsWith('.md')) continue; compte.set(chemin, (compte.get(chemin) ?? 0) + n);
      }
      for (const [chemin, n] of compte) {
        if (n < R.minLiens) continue;
        const f = this.app.vault.getAbstractFileByPath(chemin);
        if (!(f instanceof TFile)) continue;
        // Les fichiers plan (type: plan) ne sont pas des concepts : une séance liée n'est pas une notion du cours.
        if (mc.getFileCache(f)?.frontmatter?.type === 'plan') continue;
        ajouter(f.basename); for (const a of aliasesDe(f)) ajouter(f.basename, a);
      }
      const nonRes = new Map<string, number>();
      for (const cibles of Object.values(mc.unresolvedLinks)) for (const [lien, n] of Object.entries(cibles)) {
        const t = lien.split('#')[0].split('^')[0].trim();
        if (!t || PIECE_JOINTE.test(t)) continue; nonRes.set(t, (nonRes.get(t) ?? 0) + n);
      }
      for (const [t, n] of nonRes) if (n >= R.minLiens) ajouter(t);
    } else {
      for (const f of this.app.vault.getMarkdownFiles()) {
        const cache = mc.getFileCache(f);
        let ok = R.mode === 'toutes_les_notes';
        if (R.mode === 'dossier') ok = f.path.startsWith(R.dossier.replace(/\/$/, '') + '/');
        if (R.mode === 'tag') ok = (cache ? getAllTags(cache) ?? [] : []).some(t => t.replace(/^#/, '').toLowerCase() === R.tag.replace(/^#/, '').toLowerCase());
        if (R.mode === 'propriete') ok = String(cache?.frontmatter?.[R.propriete.cle] ?? '').toLowerCase() === R.propriete.valeur.toLowerCase();
        if (ok) { ajouter(f.basename); for (const a of aliasesDe(f)) ajouter(f.basename, a); }
      }
    }

    // Textes affichés déjà utilisés dans le vault : [[Titre|texte]] → « texte » est une variante de Titre.
    for (const f of this.app.vault.getMarkdownFiles()) {
      for (const l of mc.getFileCache(f)?.links ?? []) {
        if (!l.displayText || l.displayText === l.link || /[/\\]/.test(l.displayText)) continue;
        const dest = mc.getFirstLinkpathDest(l.link.split('#')[0], f.path);
        const titre = dest ? dest.basename : l.link.split('#')[0].trim();
        if (variantes.has(titre)) ajouter(titre, l.displayText);
      }
    }
    return [...variantes].map(([titre, v]) => ({ titre, variantes: [...v] }));
  }
}
