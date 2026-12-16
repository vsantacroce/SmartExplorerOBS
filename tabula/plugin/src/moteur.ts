// ─ Module : moteur (noyau)
// Rôle : orchestration — sélection → préparation → option → carte, file d'appels, boutons des cartes, mémorisation, journal.
// Entrées : hôte (Obsidian ou banc) + liste des options (injectée, jamais importée). · Sorties : cartes, store data.json, journal.
// Dépendances : noyau, core, ia, ui, charte. JAMAIS src/options/* (les options sont injectées par main.ts / le banc).
// Invariants : la note n'est modifiée que par accepter() ; chaque mise à jour de carte passe par maj() ; tout lancement a un run de journal.
import { EditorView } from '@codemirror/view';
import { CHARTE, ProfilResume } from './charte';
import { ContexteIA, ErreurIA, limiteur } from './ia/api';
import { Concept, ajouterLienManuel } from './core/concepts';
import { ErreurProtection } from './core/protection';
import { compterMots } from './core/normalise';
import { BlocPrepare, preparer, contexteLecture } from './noyau/preparation';
import { reecrire, ActionOrigine } from './noyau/reecriture';
import { Option, ContexteOption } from './noyau/option';
import { Reglages, reglagesParDefaut, optionActive } from './noyau/reglages';
import { Journal, Run, Noter } from './noyau/journal';
import { Carte, Controleur, Element, ajouterCartes, majCarte, retirerCarte, cartesDe, ActionCarte } from './ui/cartes';

export type { Reglages };
export { reglagesParDefaut, optionActive };

/** Carte telle qu'enregistrée dans data.json (sans état d'affichage). */
export type CarteStockee = Omit<Carte, 'version' | 'ancre' | 'promptOuvert'> & { chemin: string };

export interface Hote {
  ia(): ContexteIA;
  reglages(): Reglages;
  notifier(msg: string): void;
  cheminDe(view: EditorView): string;
  vuesDe(chemin: string): EditorView[];
  listeConcepts(): Concept[];
  sauvegarder(): void;
  demanderTexte(titre: string, indication: string): Promise<string | null>;
  journal?: Journal;
  /** Plans : fichier plan SmartExplorerOBS du cours d'une note (null si absent). */
  planDe?(cheminNote: string): Promise<{ chemin: string; contenu: string } | null>;
  /** Formules : existence et création de notes du vault. */
  noteExiste?(chemin: string): boolean;
  creerNote?(chemin: string, contenu: string): Promise<'cree' | 'existe' | 'erreur'>;
  /** Passage automatique : une carte vient d'être fermée (plage = position actuelle du texte concerné dans le doc). */
  surCarteFermee?(view: EditorView, carte: Carte, mode: 'accepte' | 'annule', plage: { from: number; to: number }): void;
}

let compteur = 0;
const nouvelId = () => `c${Date.now().toString(36)}${(compteur++).toString(36)}`;

export class Moteur implements Controleur {
  /** Cartes par note (source de vérité pour la mémorisation). */
  store: Record<string, CarteStockee[]> = {};
  orphelines: CarteStockee[] = [];
  private brouillons = new Map<string, string>();
  private file: <T>(f: () => Promise<T>) => Promise<T>;
  private optionsParId = new Map<ActionCarte, Option>();
  /** Run de journal de chaque carte en cours (trace des décisions). */
  private runs = new Map<string, Run>();

  constructor(private hote: Hote, options: Option[]) {
    this.file = limiteur(hote.reglages().parallelisme);
    for (const o of options) this.optionsParId.set(o.id, o);
  }

  majParallelisme() { this.file = limiteur(this.hote.reglages().parallelisme); }
  option(id: ActionCarte): Option | undefined { return this.optionsParId.get(id); }
  get options(): Option[] { return [...this.optionsParId.values()]; }

  // ───────── journal ─────────
  private noterDe(id: string): Noter | undefined { const r = this.runs.get(id); return r ? r.noter : undefined; }
  private ctxOption(chemin: string, c: { id: string; profil?: string }, contexte = '', profil?: ProfilResume): ContexteOption {
    const noter = this.noterDe(c.id);
    const iaBrut = this.hote.ia();
    const ia: ContexteIA = { ...iaBrut, noter };
    return {
      ia, reglages: this.hote.reglages(), listeConcepts: () => this.hote.listeConcepts(),
      noteCourante: chemin.replace(/^.*\//, '').replace(/\.md$/, ''), chemin, contexte, profil, noter,
      planDe: this.hote.planDe?.bind(this.hote),
      noteExiste: this.hote.noteExiste?.bind(this.hote),
      creerNote: this.hote.creerNote?.bind(this.hote),
    };
  }

  // ───────── mémoire ─────────
  private trouver(id: string): CarteStockee | undefined {
    for (const l of Object.values(this.store)) { const c = l.find(x => x.id === id); if (c) return c; }
  }
  private enregistrer(chemin: string, c: Partial<Carte> & { id: string }) {
    const l = this.store[chemin] ?? (this.store[chemin] = []);
    const i = l.findIndex(x => x.id === c.id);
    const { version, ancre, promptOuvert, ...reste } = c as any;
    if (i >= 0) l[i] = { ...l[i], ...reste }; else l.push({ ...(reste as any), chemin });
    this.hote.sauvegarder();
  }
  private oublier(id: string) {
    for (const [k, l] of Object.entries(this.store)) {
      const n = l.filter(x => x.id !== id);
      if (n.length !== l.length) { if (n.length) this.store[k] = n; else delete this.store[k]; }
    }
    this.brouillons.delete(id);
    this.runs.delete(id);
    this.hote.sauvegarder();
  }
  /** Diffuse une mise à jour à toutes les vues de la note et l'enregistre. */
  private maj(chemin: string, c: Partial<Carte> & { id: string }) {
    if (!this.trouver(c.id)) return;          // carte annulée entre-temps
    this.enregistrer(chemin, c);
    for (const v of this.hote.vuesDe(chemin)) if (cartesDe(v.state).some(x => x.id === c.id)) v.dispatch({ effects: majCarte.of(c) });
  }

  // ───────── lancement depuis la sélection ─────────
  /** Rend les identifiants des cartes créées ([] si rien n'est parti). */
  async lancer(view: EditorView, action: ActionCarte, opts: { profil?: ProfilResume; consigne?: string; plage?: { from: number; to: number }; auto?: { faites: string[] }; unBloc?: boolean } = {}): Promise<string[]> {
    const option = this.optionsParId.get(action);
    if (!option) { this.hote.notifier(`Option inconnue : ${action}.`); return []; }
    const sel = opts.plage ?? view.state.selection.main;
    if (sel.from === sel.to) { if (!opts.auto) this.hote.notifier('Sélectionne d\'abord du texte.'); return []; }
    const chemin = this.hote.cheminDe(view);
    const doc = view.state.doc;
    const texte = doc.sliceString(sel.from, sel.to);
    const R = this.hote.reglages();
    if (option.demandeConsigne && !opts.consigne) {
      const c = await this.hote.demanderTexte('Prompt libre', 'Ta consigne pour le texte sélectionné');
      if (!c) return []; opts.consigne = c;
    }
    const run = this.hote.journal?.demarrer(action, { note: chemin, mots: compterMots(texte), profil: opts.profil?.nom, ...(opts.auto ? { auto: true } : {}) });
    // Corriger : blocs agrandis par le facteur de la charte. unBloc (bloc « Mes notes ») : toute la plage en une seule carte.
    const facteur = action === 'correction' ? Math.max(1, Number(CHARTE.blocs.facteur_correction ?? 1)) : 1;
    const tailleMax = option.decoupage === 'unique' || opts.unBloc ? Number.MAX_SAFE_INTEGER : R.tailleMax * facteur;   // Plans : la note entière, sans découpage
    let blocs: BlocPrepare[];
    try {
      const ia = compterMots(texte) > tailleMax ? { ...this.hote.ia(), noter: run?.noter } : null;
      blocs = (await preparer(texte, { tailleMax, sensibilite: R.sensibilite, debutDocument: sel.from === 0, ia, action, mode: option.decoupage || opts.unBloc ? 'taille' : R.modeBlocs, minMots: R.blocMinMots * facteur })).blocs;
    } catch (e: any) {
      run?.noter('error', 'preparation', 'echec', { motif: String(e?.message ?? e) });
      this.hote.notifier(e instanceof ErreurProtection ? e.message : 'Découpage impossible : ' + (e?.message ?? e)); return [];
    }
    run?.noter('info', 'preparation', 'blocs', { nb: blocs.length });
    if (!blocs.length) return [];
    // Contexte en lecture seule pour une sélection partielle d'une seule ligne.
    const l1 = doc.lineAt(sel.from), l2 = doc.lineAt(sel.to);
    const contexte = l1.number === l2.number && (sel.from > l1.from || sel.to < l1.to) ? contexteLecture(l1.text) : '';
    const cartes: Carte[] = blocs.map(b => ({
      id: nouvelId(), action, from: sel.from + b.debut, to: sel.from + b.fin, original: b.original, bloc: b,
      etape: 'chargement', suggestion: '', alertes: [], modifie: false, version: 0,
      profil: action === 'resume' ? (opts.profil ?? R.profils[0]).nom : undefined, consigne: opts.consigne,
      message: option.messageInitial, auto: opts.auto,
    }));
    for (const c of cartes) { this.enregistrer(chemin, c); if (run) this.runs.set(c.id, run); }
    // Lancement automatique : ne pas déplacer le curseur de l'utilisateur, il écrit peut-être plus loin.
    view.dispatch(opts.auto ? { effects: ajouterCartes.of(cartes) } : { effects: ajouterCartes.of(cartes), selection: { anchor: sel.to } });
    await Promise.all(cartes.map(c => this.traiter(chemin, c, contexte, opts.profil)));
    return cartes.map(c => c.id);
  }

  // ───────── lancement sur une note entière (branche fichiers/dossiers : la note peut être fermée) ─────────
  /**
   * Traite tout le texte d'une note, ouverte ou non. Les cartes sont enregistrées dans le store :
   * si la note est ouverte elles s'affichent tout de suite, sinon restaurer() les montrera à l'ouverture.
   * Renvoie un refus motivé plutôt que de notifier : l'appelant (lot ou menu) décide quoi dire.
   */
  async lancerSurTexte(chemin: string, texte: string, action: ActionCarte, opts: { profil?: ProfilResume; consigne?: string; lot?: string } = {}): Promise<{ ok: true; cartes: number } | { ok: false; refus: string }> {
    const option = this.optionsParId.get(action);
    if (!option) return { ok: false, refus: `option inconnue : ${action}` };
    if (!optionActive(this.hote.reglages(), action)) return { ok: false, refus: 'option désactivée' };
    if (option.demandeConsigne && !opts.consigne?.trim()) return { ok: false, refus: 'consigne obligatoire' };
    if (!texte.trim()) return { ok: false, refus: 'note vide' };
    if (this.store[chemin]?.length) return { ok: false, refus: 'cartes déjà en attente sur cette note' };
    const R = this.hote.reglages();
    const run = this.hote.journal?.demarrer(action, { note: chemin, mots: compterMots(texte), profil: opts.profil?.nom, ...(opts.lot ? { lot: opts.lot } : {}) });
    const tailleMax = option.decoupage === 'unique' ? Number.MAX_SAFE_INTEGER : R.tailleMax;
    let blocs: BlocPrepare[];
    try {
      const ia = compterMots(texte) > tailleMax ? { ...this.hote.ia(), noter: run?.noter } : null;
      blocs = (await preparer(texte, { tailleMax, sensibilite: R.sensibilite, debutDocument: true, ia, action, mode: option.decoupage ? 'taille' : R.modeBlocs, minMots: R.blocMinMots })).blocs;
    } catch (e: any) {
      run?.noter('error', 'preparation', 'echec', { motif: String(e?.message ?? e) });
      return { ok: false, refus: e instanceof ErreurProtection ? e.message : 'découpage impossible : ' + (e?.message ?? e) };
    }
    run?.noter('info', 'preparation', 'blocs', { nb: blocs.length });
    if (!blocs.length) return { ok: false, refus: 'rien à traiter' };
    const cartes: Carte[] = blocs.map(b => ({
      id: nouvelId(), action, from: b.debut, to: b.fin, original: b.original, bloc: b,
      etape: 'chargement', suggestion: '', alertes: [], modifie: false, version: 0,
      profil: action === 'resume' ? (opts.profil ?? R.profils[0]).nom : undefined, consigne: opts.consigne,
      message: option.messageInitial,
    }));
    for (const c of cartes) { this.enregistrer(chemin, c); if (run) this.runs.set(c.id, run); }
    for (const v of this.hote.vuesDe(chemin)) v.dispatch({ effects: ajouterCartes.of(cartes) });
    await Promise.all(cartes.map(c => this.traiter(chemin, c, '', opts.profil)));
    return { ok: true, cartes: cartes.length };
  }

  private profil(nom?: string): ProfilResume {
    const R = this.hote.reglages();
    return R.profils.find(p => p.nom === nom) ?? R.profils[0];
  }

  private async executer(chemin: string, id: string, f: () => Promise<Partial<Carte>>) {
    try {
      const res = await this.file(f);
      this.maj(chemin, { id, ...res });
      if (res.etape === 'aucune') this.fermerPlusTard(chemin, id);
    } catch (e: any) {
      const msg = e instanceof ErreurIA ? e.message : 'Erreur : ' + (e?.message ?? e);
      this.noterDe(id)?.('error', 'traitement', 'exception', { carte: id, motif: msg });
      this.maj(chemin, { id, etape: 'echec', message: msg });
    }
  }

  private async traiter(chemin: string, c: Carte | CarteStockee, contexte = '', profil?: ProfilResume) {
    const option = this.optionsParId.get(c.action);
    if (!option) return;
    const ctx = this.ctxOption(chemin, c, contexte, profil ?? (c.action === 'resume' ? this.profil(c.profil) : undefined));
    return this.executer(chemin, c.id, () => option.traiter(ctx, c));
  }

  private fermerPlusTard(chemin: string, id: string) {
    setTimeout(() => { for (const v of this.hote.vuesDe(chemin)) if (cartesDe(v.state).some(x => x.id === id)) this.annuler(v, id); if (this.trouver(id)) this.oublier(id); }, 2500);
  }

  // ───────── Controleur (boutons des cartes) ─────────
  private carteVue(view: EditorView, id: string) { return cartesDe(view.state).find(c => c.id === id); }

  brouillon(id: string, texte: string) { this.brouillons.set(id, texte); }
  texteCourant(id: string) { return this.brouillons.get(id); }

  accepter(view: EditorView, id: string) {
    const c = this.carteVue(view, id); if (!c) return;
    const option = this.optionsParId.get(c.action);
    const texte = option?.texteAccepte ? option.texteAccepte(c) : (this.brouillons.get(id) ?? c.suggestion);
    this.noterDe(id)?.('info', 'carte', 'accepter', { carte: id, retouche: this.brouillons.has(id) });
    // Effets validés par la carte en dehors de la note (Formules : fiches) — contexte capturé avant l'oubli du run.
    const apres = option?.apresAccepter ? { f: option.apresAccepter.bind(option), ctx: this.ctxOption(this.hote.cheminDe(view), c) } : null;
    view.dispatch({ changes: { from: c.from, to: c.to, insert: texte }, effects: retirerCarte.of(id), userEvent: 'input.magna-tabula' });
    this.oublier(id);
    this.hote.surCarteFermee?.(view, c, 'accepte', { from: c.from, to: c.from + texte.length });
    if (apres) apres.f(apres.ctx, c)
      .then(msgs => { for (const m of msgs) this.hote.notifier(m); })
      .catch(e => this.hote.notifier('Après acceptation : ' + (e?.message ?? e)));
  }

  annuler(view: EditorView, id: string) {
    const c = this.carteVue(view, id);
    this.noterDe(id)?.('info', 'carte', 'annuler', { carte: id });
    view.dispatch({ effects: retirerCarte.of(id) });
    this.oublier(id);
    if (c) this.hote.surCarteFermee?.(view, c, 'annule', { from: c.from, to: c.to });
  }

  /** « Tentative Extra » (Corriger) : relance le bloc avec l'agent renforcé et le contexte de la note autour du bloc. */
  tentativeExtra(view: EditorView, id: string) {
    const c = this.carteVue(view, id); if (!c) return;
    const option = this.optionsParId.get(c.action); if (!option) return;
    const chemin = this.hote.cheminDe(view);
    const doc = view.state.doc;
    const RAYON = 1500;
    const avant = doc.sliceString(Math.max(0, c.from - RAYON), c.from);
    const apres = doc.sliceString(c.to, Math.min(doc.length, c.to + RAYON));
    const titre = doc.lineAt(0).text.trim();
    const contexteNote = `TITRE : ${titre}\n…${avant}\n⟪LE BLOC À CORRIGER EST ICI⟫\n${apres}…`;
    this.noterDe(id)?.('info', 'carte', 'tentative_extra', { carte: id });
    this.brouillons.delete(id);
    this.maj(chemin, { id, etape: 'chargement', message: 'Tentative Extra — modèle renforcé, contexte de la note…', alertes: [] });
    const ctx: ContexteOption = { ...this.ctxOption(chemin, c), extra: { contexteNote } };
    this.executer(chemin, id, () => option.traiter(ctx, c));
  }

  reessayer(view: EditorView, id: string) {
    const c = this.carteVue(view, id); if (!c) return;
    const chemin = this.hote.cheminDe(view);
    this.noterDe(id)?.('info', 'carte', 'reessayer', { carte: id });
    this.maj(chemin, { id, etape: 'chargement', message: undefined, alertes: [] });
    this.traiter(chemin, c);
  }

  prompt(view: EditorView, id: string, consigne: string) {
    const c = this.carteVue(view, id); if (!c) return;
    const chemin = this.hote.cheminDe(view);
    const version = this.brouillons.get(id) ?? c.suggestion;
    const elements = c.action === 'resume' ? (c.elements ?? []).filter(e => e.actif).map(e => e.texte) : [];
    this.noterDe(id)?.('info', 'carte', 'prompt', { carte: id });
    this.maj(chemin, { id, etape: 'chargement', message: 'Claude réécrit ce bloc…' });
    this.executer(chemin, id, async () => {
      const ia: ContexteIA = { ...this.hote.ia(), noter: this.noterDe(id) };
      const r = await reecrire(ia, c.action as ActionOrigine, consigne, c.original, version, elements);
      if (r.statut === 'echec') return { etape: 'echec', message: r.alertes[0] };
      this.brouillons.delete(id);
      return { etape: 'suggestion', suggestion: r.texte, alertes: r.alertes };
    });
  }

  modifierElements(view: EditorView, id: string, elements: Element[]) {
    this.maj(this.hote.cheminDe(view), { id, elements: elements.map(e => ({ ...e })) });
  }

  reproposerElements(view: EditorView, id: string) {
    const c = this.carteVue(view, id); if (!c) return;
    const option = this.optionsParId.get(c.action); if (!option?.reproposerElements) return;
    const chemin = this.hote.cheminDe(view);
    this.maj(chemin, { id, etape: 'chargement', message: 'Nouvelle proposition d\'éléments clés…' });
    this.executer(chemin, id, () => option.reproposerElements!(this.ctxOption(chemin, c), c));
  }

  lancerResume(view: EditorView, id: string, reintegrer: string[] = []) {
    const c = this.carteVue(view, id); if (!c) return;
    const option = this.optionsParId.get(c.action); if (!option?.lancerResume) return;
    const chemin = this.hote.cheminDe(view);
    this.maj(chemin, { id, etape: 'chargement', message: 'Résumé en cours…' });
    this.executer(chemin, id, async () => {
      const r = await option.lancerResume!(this.ctxOption(chemin, c), c, reintegrer);
      if (r.etape === 'suggestion') this.brouillons.delete(id);
      return r;
    });
  }

  reintegrer(view: EditorView, id: string, idee: string) {
    this.lancerResume(view, id, [idee]);
  }

  revenirElements(view: EditorView, id: string) {
    this.maj(this.hote.cheminDe(view), { id, etape: 'elements' });
  }

  basculerLien(view: EditorView, id: string, index: number) {
    const c = this.carteVue(view, id); if (!c?.liens) return;
    const liens = c.liens.map((l, i) => i === index ? { ...l, actif: !l.actif } : l);
    this.maj(this.hote.cheminDe(view), { id, liens });
  }

  /** Lien manuel sur un passage sélectionné dans l'aperçu de la carte Concepts. */
  ajouterLien(view: EditorView, id: string, passage: string) {
    const c = this.carteVue(view, id); if (!c?.liens) return;
    const r = ajouterLienManuel(c.bloc.protege, c.bloc.zones, c.liens, passage);
    if (!r.ok) {
      this.noterDe(id)?.('info', 'carte', 'lien_manuel_refuse', { carte: id, motif: r.motif });
      this.hote.notifier(r.motif); return;
    }
    this.noterDe(id)?.('info', 'carte', 'lien_manuel', { carte: id, concept: passage.trim() });
    this.maj(this.hote.cheminDe(view), { id, liens: r.liens });
  }

  fermerTout(view: EditorView) {
    for (const c of cartesDe(view.state)) this.annuler(view, c.id);
  }

  // ───────── restauration à l'ouverture d'une note ─────────
  restaurer(view: EditorView) {
    const chemin = this.hote.cheminDe(view);
    const l = this.store[chemin]; if (!l?.length) return;
    const presentes = new Set(cartesDe(view.state).map(c => c.id));
    const doc = view.state.doc.toString();
    const ajout: Carte[] = []; const perdues: CarteStockee[] = [];
    for (const s of l) {
      if (presentes.has(s.id)) continue;
      const pos = this.retrouver(doc, s.original, s.from);
      if (pos < 0) { perdues.push(s); continue; }
      const enCours = s.etape === 'chargement';
      ajout.push({ ...s, from: pos, to: pos + s.original.length, version: 0, modifie: false,
        etape: enCours ? 'echec' : s.etape, message: enCours ? 'Traitement interrompu (note fermée ou Obsidian relancé).' : s.message });
    }
    if (perdues.length) {
      this.orphelines.push(...perdues);
      this.store[chemin] = l.filter(s => !perdues.includes(s));
      if (!this.store[chemin].length) delete this.store[chemin];
      this.hote.notifier(`${perdues.length} suggestion(s) n'ont plus leur texte d'origine : voir « Suggestions orphelines ».`);
      this.hote.sauvegarder();
    }
    if (ajout.length) view.dispatch({ effects: ajouterCartes.of(ajout) });
  }

  /** Occurrence du texte d'origine la plus proche de l'ancienne position. */
  private retrouver(doc: string, original: string, ancien: number): number {
    if (!original) return -1;
    let meilleur = -1, d = Infinity, i = doc.indexOf(original);
    while (i >= 0) { const e = Math.abs(i - ancien); if (e < d) { d = e; meilleur = i; } i = doc.indexOf(original, i + 1); }
    return meilleur;
  }
}
