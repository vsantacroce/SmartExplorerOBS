// ─ Module : auto (application)
// Rôle : passage automatique — surveille la saisie dans la note active, envoie les passages terminés (silence au clavier,
//        coupe en fin de phrase/paragraphe) à la première passe active, puis enchaîne les passes à l'acceptation de chaque
//        carte : correction → formules → concepts, avec délai réglable. Aucune balise dans le texte : l'état voyage avec
//        les cartes (carte.auto.faites) et les attentes vivent en mémoire de session.
// Entrées : évènements d'édition CodeMirror + fermetures de cartes (via main). · Sorties : moteur.lancer(…, { plage, auto }).
// Dépendances : application (hooks de main), noyau/segments, moteur, ui (lecture des cartes). Jamais les options.
// Invariants : n'envoie jamais une phrase en cours d'écriture ; jamais sous une carte existante ; seulement la note active ;
//              l'acceptation reste humaine ; annuler (hors « aucune ») arrête la chaîne du passage.
import { EditorView, ViewUpdate } from '@codemirror/view';
import { Transaction } from '@codemirror/state';
import { cartesDe, Carte } from './ui/cartes';
import { prochainePasse, coupePropre, ReglagesAuto } from './noyau/segments';
import { compterMots } from './core/normalise';
import type { Moteur } from './moteur';

export interface HoteAuto {
  reglagesAuto(): ReglagesAuto;
  moteur(): Moteur;
  vueActive(): EditorView | null;
  cheminDe(view: EditorView): string;
  noter(etape: string, decision: string, detail?: Record<string, unknown>): void;   // journal hors run (fil « auto »)
}

interface Attente { chemin: string; from: number; to: number; texte: string; faites: string[]; quand: number; }

export class PasseAuto {
  /** Saisie en cours dans la note active (positions remappées à chaque changement). */
  private saisie: { chemin: string; from: number; to: number; depuis: number } | null = null;
  /** Passes suivantes planifiées après une acceptation. */
  private attentes: Attente[] = [];

  constructor(private h: HoteAuto) {}

  /** Extension CodeMirror : suivi de la saisie et remappage des positions. À enregistrer dans main. */
  extension() { return EditorView.updateListener.of(u => this.surMaj(u)); }

  private surMaj(u: ViewUpdate) {
    if (!u.docChanged) return;
    const chemin = this.h.cheminDe(u.view);
    // Remapper tout ce qui suit ce document (saisie et attentes de cette note).
    if (this.saisie && this.saisie.chemin === chemin) {
      this.saisie.from = u.changes.mapPos(this.saisie.from, -1);
      this.saisie.to = u.changes.mapPos(this.saisie.to, 1);
    }
    for (const a of this.attentes) if (a.chemin === chemin) { a.from = u.changes.mapPos(a.from, -1); a.to = u.changes.mapPos(a.to, 1); }
    if (!this.h.reglagesAuto().actif) return;
    // Seule la frappe de l'utilisateur compte — jamais nos propres insertions (input.magna-tabula).
    const frappe = u.transactions.some(t => { const e = t.annotation(Transaction.userEvent); return !!e && e.startsWith('input') && e !== 'input.magna-tabula'; });
    if (!frappe || !chemin) return;
    let min = Infinity, max = -1;
    u.changes.iterChangedRanges((_fa, _ta, fb, tb) => { min = Math.min(min, fb); max = Math.max(max, tb); });
    if (max < 0) return;
    if (!this.saisie || this.saisie.chemin !== chemin) this.saisie = { chemin, from: min, to: max, depuis: Date.now() };
    else { this.saisie.from = Math.min(this.saisie.from, min); this.saisie.to = Math.max(this.saisie.to, max); this.saisie.depuis = Date.now(); }
  }

  /** Appelée chaque seconde par main (registerInterval). */
  async verifier() {
    const R = this.h.reglagesAuto();
    if (!R.actif) { this.saisie = null; return; }
    const vue = this.h.vueActive(); if (!vue) return;
    const chemin = this.h.cheminDe(vue);
    // 1. Saisie arrêtée depuis assez longtemps → envoi de la partie terminée à la première passe.
    if (this.saisie && this.saisie.chemin === chemin && Date.now() - this.saisie.depuis >= R.delaiInactiviteS * 1000)
      await this.envoyerSaisie(vue, R);
    // 2. Passes suivantes dues (seulement si la note concernée est active).
    const dues = this.attentes.filter(a => a.chemin === chemin && Date.now() >= a.quand);
    for (const a of dues) {
      this.attentes.splice(this.attentes.indexOf(a), 1);
      await this.lancerPasse(vue, a, R);
    }
  }

  private async envoyerSaisie(vue: EditorView, R: ReglagesAuto) {
    const s = this.saisie!;
    const doc = vue.state.doc;
    const from = Math.max(0, Math.min(s.from, doc.length)), to = Math.max(from, Math.min(s.to, doc.length));
    const brut = doc.sliceString(from, to);
    const coupe = coupePropre(brut);
    if (coupe <= 0) return;                                    // la phrase est encore en cours : on attend
    const envoi = brut.slice(0, coupe);
    if (compterMots(envoi) < R.minMots) return;                // trop court : on attend la suite
    const passe = prochainePasse([], R.options);
    if (!passe) { this.saisie = null; return; }                // aucune passe active
    // Jamais sous une carte existante.
    if (cartesDe(vue.state).some(c => c.from < from + coupe && c.to > from)) return;
    this.h.noter('auto', 'saisie_envoyee', { note: s.chemin, mots: compterMots(envoi), passe });
    // Le reste de la saisie (phrase en cours) reste suivi.
    const reste = brut.slice(coupe);
    this.saisie = reste.trim() ? { chemin: s.chemin, from: from + coupe, to, depuis: Date.now() } : null;
    await this.h.moteur().lancer(vue, passe, { plage: { from, to: from + coupe }, auto: { faites: [] } });
  }

  /** Une carte du passage automatique vient d'être fermée (branché par main sur le moteur). */
  carteFermee(view: EditorView, c: Carte, mode: 'accepte' | 'annule', plage: { from: number; to: number }) {
    if (!c.auto) return;
    const R = this.h.reglagesAuto();
    if (mode === 'annule' && c.etape !== 'aucune') {           // refus humain : la chaîne s'arrête là
      this.h.noter('auto', 'chaine_arretee', { note: this.h.cheminDe(view), passe: c.action });
      return;
    }
    const faites = [...c.auto.faites, c.action];
    const suivante = prochainePasse(faites, R.options);
    if (!suivante) { this.h.noter('auto', 'chaine_finie', { note: this.h.cheminDe(view), faites }); return; }
    this.attentes.push({
      chemin: this.h.cheminDe(view), from: plage.from, to: plage.to,
      texte: view.state.sliceDoc(plage.from, plage.to), faites,
      quand: Date.now() + R.delaiEntrePassesS * 1000,
    });
    this.h.noter('auto', 'passe_planifiee', { note: this.h.cheminDe(view), passe: suivante, dans_s: R.delaiEntrePassesS });
  }

  private async lancerPasse(vue: EditorView, a: Attente, R: ReglagesAuto) {
    const passe = prochainePasse(a.faites, R.options);
    if (!passe) return;
    const doc = vue.state.doc;
    let from = a.from, to = a.to;
    // Si les positions remappées ne portent plus le bon texte (note fermée/rouverte entre-temps), on le retrouve.
    if (doc.sliceString(from, to) !== a.texte) {
      const i = doc.toString().indexOf(a.texte);
      if (i < 0) { this.h.noter('auto', 'passage_perdu', { note: a.chemin, passe }); return; }
      from = i; to = i + a.texte.length;
    }
    if (cartesDe(vue.state).some(c => c.from < to && c.to > from && !c.auto)) { this.h.noter('auto', 'passe_differee_carte', { note: a.chemin, passe }); return; }
    this.h.noter('auto', 'passe_lancee', { note: a.chemin, passe, faites: a.faites });
    await this.h.moteur().lancer(vue, passe, { plage: { from, to }, auto: { faites: a.faites } });
  }
}
