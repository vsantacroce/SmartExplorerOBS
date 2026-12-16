// ─ Module : vue-discussion (application)
// Rôle : panneau latéral « Discussion » — conversations par note (menu de sélection, persistées), bulles type messagerie
//        (question à droite, réponse à gauche, texte sélectionnable), indicateur d'activité, longueur et modèle choisis
//        dans le panneau. Questions sur la note active par défaut, navigation du vault en LECTURE SEULE par outils.
// Entrées : API Obsidian (vault, metadataCache, workspace), ContexteIA, journal, persistance. · Sorties : réponses Markdown, liens cliquables.
// Invariants : aucun outil n'écrit dans le vault ; la seule écriture possible est le remplacement du passage sélectionné,
//              si la case « Modifier la sélection » est cochée ET après le clic « Remplacer dans la note » ; chaque question = un run au journal ; discussions plafonnées par note (charte) ;
//              un tour en échec ne reste pas dans l'historique envoyé.
import { ItemView, MarkdownRenderer, MarkdownView, Notice, TFile, WorkspaceLeaf } from 'obsidian';
import { CHARTE } from './charte';
import { contient, encadrerReponseIA, extraireRemplacement, extraitsAutour, messageQuestion, placeDuPassage } from './core/recherche';
import { ErreurIA, converser, nettoyerPensees, type ContexteIA, type MessageIA, type OutilIA } from './ia/api';
import type { Journal } from './noyau/journal';

export const VUE_DISCUSSION = 'magna-tabula-discussion';

export type Longueur = 'courte' | 'normale' | 'detaillee';
export interface Discussion {
  id: string;
  titre: string;                       // première question, tronquée
  cree: string; maj: string;           // ISO
  longueur: Longueur;
  modele: string | null;               // null = celui des réglages
  messages: MessageIA[];               // historique API (outils compris)
  tours: { q: string; r: string }[];   // ce qui s'affiche en bulles
  noteEmbarquee: string | null;
  accesComplet?: boolean;              // gros travaux : lire_note sans le plafond normal (pagination en secours)
  tokens?: { entree: number; sortie: number };   // cumul de la discussion (affiché, pour voir le coût)
}

export interface ContexteDiscussion {
  ia: () => ContexteIA;
  journal: () => Journal;
  charger: () => Promise<Record<string, Discussion[]>>;
  sauver: (tout: Record<string, Discussion[]>) => Promise<void>;
  modeles: () => { id: string; nom: string }[] | null;
  chargerModeles: () => Promise<{ id: string; nom: string }[]>;
}

const OUTILS: OutilIA[] = [
  {
    name: 'chercher',
    description: 'Cherche un texte dans tout le vault (titres, aliases et contenus ; accents et casse ignorés). Renvoie les chemins des notes trouvées avec un extrait autour de chaque occurrence.',
    input_schema: { type: 'object', required: ['texte'], additionalProperties: false, properties: { texte: { type: 'string', description: 'le texte ou le nom de concept cherché' } } },
  },
  {
    name: 'lire_note',
    description: 'Lit le contenu d\'une note du vault, par titre ([[titre]]) ou par chemin. Si la réponse signale une troncature, rappeler avec depuis pour lire la suite.',
    input_schema: { type: 'object', required: ['note'], additionalProperties: false, properties: { note: { type: 'string', description: 'titre ou chemin de la note' }, depuis: { type: 'integer', minimum: 0, description: 'position de départ en caractères (pagination) ; défaut 0' } } },
  },
  {
    name: 'lister_vault',
    description: 'Arborescence complète du vault : les chemins de toutes les notes. Quasi gratuit — bon premier geste avant d\'explorer.',
    input_schema: { type: 'object', additionalProperties: false, properties: {} },
  },
  {
    name: 'lister_notes',
    description: 'Liste les notes d\'un dossier du vault (chemins). Sans dossier : les dossiers de premier niveau du vault.',
    input_schema: { type: 'object', additionalProperties: false, properties: { dossier: { type: 'string', description: 'chemin du dossier ; vide pour la racine' } } },
  },
];

const LIBELLES: Record<string, (a: any) => string> = {
  chercher: a => `cherche « ${a.texte ?? ''} » dans le vault…`,
  lire_note: a => `lit [[${a.note ?? ''}]]…`,
  lister_notes: a => `liste ${a.dossier ? '« ' + a.dossier + ' »' : 'le vault'}…`,
  lister_vault: () => 'parcourt l\'arborescence du vault…',
};
const kilo = (n: number) => n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + ' k' : String(n);

const CLE_SANS_NOTE = '(sans note)';
const horodate = () => new Date().toISOString();
const nouvelId = () => 'd-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6);

export class VueDiscussion extends ItemView {
  private tout: Record<string, Discussion[]> = {};
  private cle = CLE_SANS_NOTE;           // note à laquelle appartiennent les discussions affichées
  private courante: Discussion | null = null;
  private occupe = false;

  private selDiscussions!: HTMLSelectElement;
  private selLongueur!: HTMLSelectElement;
  private selModele!: HTMLSelectElement;
  private chkComplet!: HTMLInputElement;
  private chkModifier!: HTMLInputElement;
  private zone!: HTMLElement;
  private activite!: HTMLElement;
  private saisie!: HTMLTextAreaElement;
  private btnEnvoyer!: HTMLButtonElement;

  constructor(leaf: WorkspaceLeaf, private ctx: ContexteDiscussion) { super(leaf); }
  getViewType() { return VUE_DISCUSSION; }
  getDisplayText() { return 'SmartExplorerOBS — Discussion'; }
  getIcon() { return 'messages-square'; }

  async onOpen() {
    this.tout = await this.ctx.charger();
    const racine = this.contentEl; racine.empty(); racine.addClass('mtb-discussion');

    // Ligne 1 : discussions de la note + Nouvelle.
    const entete = racine.createDiv({ cls: 'mtb-disc-entete' });
    this.selDiscussions = entete.createEl('select', { cls: 'dropdown mtb-disc-select' });
    this.selDiscussions.addEventListener('change', () => {
      const d = (this.tout[this.cle] ?? []).find(x => x.id === this.selDiscussions.value) ?? null;
      this.afficherDiscussion(d);
    });
    const btnNouvelle = entete.createEl('button', { text: 'Nouvelle' });
    btnNouvelle.onclick = () => this.afficherDiscussion(null);

    // Ligne 2 : longueur + modèle.
    const regl = racine.createDiv({ cls: 'mtb-disc-reglages' });
    this.selLongueur = regl.createEl('select', { cls: 'dropdown' });
    for (const [v, t] of [['courte', 'Courte'], ['normale', 'Normale'], ['detaillee', 'Détaillée']] as [Longueur, string][])
      this.selLongueur.createEl('option', { value: v, text: t });
    this.selLongueur.value = 'normale';
    this.selLongueur.addEventListener('change', () => { if (this.courante) { this.courante.longueur = this.selLongueur.value as Longueur; void this.persister(); } });
    this.selModele = regl.createEl('select', { cls: 'dropdown mtb-disc-select' });
    this.peuplerModeles();
    this.selModele.addEventListener('change', () => { if (this.courante) { this.courante.modele = this.selModele.value || null; void this.persister(); } });
    const btnModeles = regl.createEl('button', { text: '↻', attr: { 'aria-label': 'Recharger la liste des modèles depuis l\'API' } });
    btnModeles.onclick = async () => { btnModeles.disabled = true; try { await this.ctx.chargerModeles(); this.peuplerModeles(); } catch { /* notice côté appelant */ } finally { btnModeles.disabled = false; } };
    const labComplet = regl.createEl('label', { cls: 'mtb-disc-complet', attr: { title: 'Gros travaux : notes lues en entier (plafond par appel relevé, pagination en secours). Coût par message nettement plus élevé.' } });
    this.chkComplet = labComplet.createEl('input', { type: 'checkbox' });
    labComplet.createSpan({ text: 'Accès complet' });
    this.chkComplet.addEventListener('change', () => { if (this.courante) { this.courante.accesComplet = this.chkComplet.checked; void this.persister(); } });
    const labModifier = regl.createEl('label', { cls: 'mtb-disc-complet', attr: { title: 'Cochée : l\'IA peut proposer un nouveau texte pour le passage sélectionné dans la note. Rien n\'est écrit sans le clic « Remplacer dans la note ».' } });
    this.chkModifier = labModifier.createEl('input', { type: 'checkbox' });
    labModifier.createSpan({ text: '✏️ Modifier la sélection' });

    this.zone = racine.createDiv({ cls: 'mtb-disc-messages' });
    this.activite = racine.createDiv({ cls: 'mtb-disc-activite' });
    const bas = racine.createDiv({ cls: 'mtb-disc-saisie' });
    this.saisie = bas.createEl('textarea', { attr: { placeholder: 'Question sur la note active — ou « où se trouve… » pour chercher dans tout le vault', rows: '3' } });
    this.btnEnvoyer = bas.createEl('button', { text: 'Envoyer', cls: 'mod-cta' });
    const envoyer = () => { const q = this.saisie.value.trim(); if (q && !this.occupe) { this.saisie.value = ''; void this.poser(q); } };
    this.btnEnvoyer.onclick = envoyer;
    this.saisie.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); envoyer(); } });

    // Changement de note active → menu des discussions de CETTE note (la plus récente affichée).
    this.registerEvent(this.app.workspace.on('active-leaf-change', () => this.suivreNoteActive()));
    this.suivreNoteActive(true);
  }

  // ───────── discussions par note ─────────

  private cleDe(f: TFile | null): string { return f?.path ?? CLE_SANS_NOTE; }

  private suivreNoteActive(force = false) {
    const cle = this.cleDe(this.app.workspace.getActiveFile());
    if (!force && cle === this.cle) return;
    this.cle = cle;
    const liste = this.tout[cle] ?? [];
    this.afficherDiscussion(liste.length ? liste[liste.length - 1] : null);
  }

  private majMenuDiscussions() {
    const sel = this.selDiscussions; sel.empty();
    const liste = this.tout[this.cle] ?? [];
    const nomNote = this.cle === CLE_SANS_NOTE ? 'sans note' : this.cle.split('/').pop()!.replace(/\.md$/, '');
    if (!this.courante) sel.createEl('option', { value: '', text: `Nouvelle discussion — ${nomNote}` });
    for (const d of [...liste].reverse()) {
      const date = d.maj.slice(5, 10).split('-').reverse().join('.');
      sel.createEl('option', { value: d.id, text: `${date} · ${d.titre}` });
    }
    sel.value = this.courante?.id ?? '';
  }

  private peuplerModeles() {
    const sel = this.selModele; const choisi = this.courante?.modele ?? '';
    sel.empty();
    sel.createEl('option', { value: '', text: 'Modèle des réglages' });
    for (const m of this.ctx.modeles() ?? []) sel.createEl('option', { value: m.id, text: m.nom });
    sel.value = [...sel.options].some(o => o.value === choisi) ? choisi : '';
  }

  private afficherDiscussion(d: Discussion | null) {
    this.courante = d;
    this.zone.empty(); this.activite.setText('');
    this.selLongueur.value = d?.longueur ?? 'normale';
    this.chkComplet.checked = !!d?.accesComplet;
    this.peuplerModeles();
    this.majMenuDiscussions();
    if (d) for (const t of d.tours) { this.bulleQuestion(t.q); void this.bulleReponse(t.r); }
    this.zone.scrollTop = this.zone.scrollHeight;
  }

  private async persister() {
    const max = Number(CHARTE.discussion?.max_discussions_par_note ?? 20);
    for (const k of Object.keys(this.tout)) if (this.tout[k].length > max) this.tout[k] = this.tout[k].slice(-max);
    await this.ctx.sauver(this.tout);
  }

  // ───────── bulles ─────────

  private bulleQuestion(q: string) { this.zone.createDiv({ cls: 'mtb-bulle mtb-bulle-q', text: q }); }
  private async bulleReponse(r: string): Promise<HTMLElement> {
    const b = this.zone.createDiv({ cls: 'mtb-bulle mtb-bulle-r' });
    const texteVisible = extraireRemplacement(r).reponse;      // les balises de remplacement ne s'affichent pas telles quelles
    await MarkdownRenderer.render(this.app, texteVisible || (r ? '*(voir le texte proposé ci-dessous)*' : '*(réponse vide)*'), b, this.app.workspace.getActiveFile()?.path ?? '', this);
    if (r) {      // un clic copie la réponse dans un encadré [!ia], prêt à coller dans une note
      const copier = b.createEl('button', { cls: 'mtb-disc-copier', text: '📋 Copier', attr: { title: 'Copier la réponse — collée dans une note, elle est dans un encadré « 🤖 Réponse de l\'IA »' } });
      copier.onclick = async ev => {
        ev.stopPropagation();
        const date = new Date().toLocaleDateString('fr-CH', { day: '2-digit', month: '2-digit', year: 'numeric' });
        try { await navigator.clipboard.writeText(encadrerReponseIA(extraireRemplacement(r).reponse || r, date)); copier.setText('✓ Copié'); window.setTimeout(() => copier.setText('📋 Copier'), 1500); }
        catch { new Notice('Copie impossible.'); }
      };
    }
    return b;
  }

  // ───────── outils (lecture seule) ─────────

  /** Plafond de lecture par appel : normal, ou relevé en mode « Accès complet » (la pagination couvre le reste). */
  private plafondLecture(): number {
    const D = CHARTE.discussion ?? {};
    return this.courante?.accesComplet ? Number(D.caracteres_max_note_complet ?? 100000) : Number(D.caracteres_max_note ?? 30000);
  }

  private resoudre(ref: string): TFile | null {
    const direct = this.app.vault.getAbstractFileByPath(ref) ?? this.app.vault.getAbstractFileByPath(ref + '.md');
    if (direct instanceof TFile) return direct;
    return this.app.metadataCache.getFirstLinkpathDest(ref.replace(/^\[\[|\]\]$/g, ''), '');
  }

  private async executer(nom: string, args: any): Promise<string> {
    const D = CHARTE.discussion ?? {};
    if (nom === 'chercher') {
      const q = String(args.texte ?? '').trim();
      if (!q) return 'Recherche vide.';
      const max = Number(D.max_resultats_recherche ?? 20);
      const lignes: string[] = []; let trouvees = 0;
      for (const f of this.app.vault.getMarkdownFiles()) {
        const fm = this.app.metadataCache.getFileCache(f)?.frontmatter;
        const aliases: string[] = Array.isArray(fm?.aliases) ? fm.aliases.map(String) : [];
        const titreOk = contient(f.basename, q) || aliases.some(a => contient(a, q));
        const contenu = await this.app.vault.cachedRead(f);
        const extraits = extraitsAutour(contenu, q, 2);
        if (!titreOk && !extraits.length) continue;
        trouvees++;
        if (lignes.length < max) lignes.push(`${f.path}${titreOk ? ' (titre)' : ''}${extraits.length ? '\n  ' + extraits.join('\n  ') : ''}`);
      }
      if (!trouvees) return `Aucune note ne contient « ${q} » (titres, aliases et contenus, accents ignorés).`;
      return `${trouvees} note(s) trouvée(s)${trouvees > max ? ` (les ${max} premières)` : ''} :\n${lignes.join('\n')}`;
    }
    if (nom === 'lire_note') {
      const f = this.resoudre(String(args.note ?? ''));
      if (!f) return `Note introuvable : « ${args.note} ». Utilise chercher pour trouver le bon titre ou chemin.`;
      const contenu = await this.app.vault.cachedRead(f);
      const maxC = this.plafondLecture();
      const depuis = Math.max(0, Math.min(Number(args.depuis ?? 0) || 0, contenu.length));
      const morceau = contenu.slice(depuis, depuis + maxC);
      const suite = depuis + maxC < contenu.length
        ? `\n[… tronqué : la note fait ${contenu.length} caractères — rappelle lire_note avec depuis=${depuis + maxC} pour la suite]` : '';
      return `CHEMIN : ${f.path}${depuis ? ` (depuis le caractère ${depuis})` : ''}\n---\n${morceau}${suite}`;
    }
    if (nom === 'lister_vault') {
      const chemins = this.app.vault.getMarkdownFiles().map(f => f.path).sort();
      const MAX = 2000;
      return `${chemins.length} note(s) dans le vault :\n${chemins.slice(0, MAX).join('\n')}${chemins.length > MAX ? `\n[… ${chemins.length - MAX} de plus — lister_notes sur un dossier pour le détail]` : ''}`;
    }
    if (nom === 'lister_notes') {
      const dossier = String(args.dossier ?? '').replace(/\/+$/, '');
      if (!dossier) {
        const racines = new Set<string>();
        for (const f of this.app.vault.getMarkdownFiles()) racines.add(f.path.includes('/') ? f.path.split('/')[0] + '/' : f.path);
        return `Racine du vault :\n${[...racines].sort().join('\n')}`;
      }
      const notes = this.app.vault.getMarkdownFiles().filter(f => f.path.startsWith(dossier + '/')).map(f => f.path).sort();
      return notes.length ? `${notes.length} note(s) dans ${dossier}/ :\n${notes.slice(0, 200).join('\n')}` : `Aucune note dans « ${dossier}/ » (dossier inexistant ou vide).`;
    }
    return `Outil inconnu : ${nom}.`;
  }

  // ───────── conversation ─────────

  /** Éditeur ouvert sur la note : son texte du moment et la sélection de l'utilisateur (null sans sélection). */
  private etatEditeur(note: TFile | null): { texte: string; selection: { from: number; to: number } | null } | null {
    if (!note) return null;
    for (const leaf of this.app.workspace.getLeavesOfType('markdown')) {
      const v = leaf.view;
      if (!(v instanceof MarkdownView) || v.file?.path !== note.path) continue;
      const ed = v.editor, from = ed.posToOffset(ed.getCursor('from')), to = ed.posToOffset(ed.getCursor('to'));
      return { texte: ed.getValue(), selection: from !== to ? { from, to } : null };
    }
    return null;
  }

  /** Pose une question depuis l'extérieur du panneau (pastille « Prompt libre ») : même chemin que la saisie. */
  async demander(question: string): Promise<void> {
    if (this.occupe) { new Notice('Discussion : une réponse est déjà en cours.'); return; }
    if (question.trim()) await this.poser(question.trim());
  }

  private async poser(question: string) {
    this.occupe = true;
    this.btnEnvoyer.disabled = true;
    const note = this.app.workspace.getActiveFile();
    // Nouvelle discussion au premier message ; elle appartient à la note active du moment.
    if (!this.courante) {
      this.cle = this.cleDe(note);
      this.courante = {
        id: nouvelId(), titre: question.slice(0, 60) + (question.length > 60 ? '…' : ''),
        cree: horodate(), maj: horodate(), longueur: this.selLongueur.value as Longueur,
        modele: this.selModele.value || null, messages: [], tours: [], noteEmbarquee: null,
        accesComplet: this.chkComplet.checked, tokens: { entree: 0, sortie: 0 },
      };
      (this.tout[this.cle] ??= []).push(this.courante);
      this.majMenuDiscussions();
    }
    const d = this.courante;
    const sel0 = this.etatEditeur(note);
    const passage = sel0?.selection ? sel0.texte.slice(sel0.selection.from, sel0.selection.to).trim() : '';
    this.bulleQuestion(question + (passage ? `\n🔎 sur : « ${passage.length > 80 ? passage.slice(0, 80) + '…' : passage} »` : ''));
    this.activite.setText('⟳ réflexion…'); this.activite.addClass('mtb-disc-active');
    this.zone.scrollTop = this.zone.scrollHeight;
    const run = this.ctx.journal().demarrer('discussion', { note: note?.path ?? null, discussion: d.id, longueur: d.longueur, modele: d.modele });
    const avant = d.messages.length; const noteAvant = d.noteEmbarquee;
    try {
      // La note active est embarquée au premier tour, puis seulement si elle a changé (économie de contexte).
      // Elle part EN ENTIER. Avec une sélection dans l'éditeur, elle est renvoyée avec le passage entre ⟪ ⟫.
      let contenu = question;
      const ed = this.etatEditeur(note);
      if (note && (note.path !== d.noteEmbarquee || ed?.selection)) {
        const texte = ed?.texte ?? await this.app.vault.cachedRead(note);
        const maxC = Number(CHARTE.discussion?.caracteres_max_note_active ?? 600000);
        contenu = messageQuestion(note.basename, note.path, texte, ed?.selection ?? null, question, maxC, this.chkModifier.checked && !!ed?.selection);
        d.noteEmbarquee = note.path;
      }
      d.messages.push({ role: 'user', content: contenu });
      this.tailler(d);
      const base = this.ctx.ia();
      const ia: ContexteIA = {
        ...base, noter: run.noter,
        modele: a => (a === 'discussion' && d.modele) ? d.modele : base.modele(a),
      };
      const supplements = [
        String((CHARTE.discussion?.longueurs ?? {})[d.longueur] ?? ''),
        d.accesComplet ? 'ACCÈS COMPLET activé (gros travail) : explore librement le vault — lister_vault, puis lire_note note par note, avec depuis= pour les notes longues. Cite toujours tes sources, n\'invente jamais entre deux lectures.' : '',
      ].filter(Boolean);
      const supplement = supplements.join('\n') || undefined;
      const D = CHARTE.discussion ?? {};
      const maxOutils = d.accesComplet ? Number(D.max_outils_complet ?? 40) : Number(D.max_outils ?? 12);
      const r = await converser(ia, 'discussion', d.messages, OUTILS,
        (n, a) => this.executer(n, a),
        (n, a) => this.activite.setText('⟳ ' + (LIBELLES[n]?.(a) ?? n)),
        supplement, maxOutils);
      d.messages.push({ role: 'assistant', content: r.texte });
      nettoyerPensees(d.messages);   // jamais de blocs de réflexion signés sur disque ni dans le tour suivant
      d.tours.push({ q: question, r: r.texte });
      d.maj = horodate();
      d.tokens = { entree: (d.tokens?.entree ?? 0) + r.tokens.entree, sortie: (d.tokens?.sortie ?? 0) + r.tokens.sortie };
      this.activite.removeClass('mtb-disc-active');
      this.activite.setText(`${r.appelsOutils ? r.appelsOutils + ' consultation(s) · ' : ''}tokens : ${kilo(r.tokens.entree)} entrée / ${kilo(r.tokens.sortie)} sortie — discussion : ${kilo(d.tokens.entree + d.tokens.sortie)}`);
      const bulle = await this.bulleReponse(r.texte);
      // Remplacement proposé pour le passage sélectionné : montré dans la bulle, écrit seulement au clic.
      const prop = extraireRemplacement(r.texte);
      if (prop.remplacement !== null && note && sel0?.selection && this.chkModifier.checked) {
        const original = sel0.texte.slice(sel0.selection.from, sel0.selection.to), from0 = sel0.selection.from, nouveau = prop.remplacement;
        const zoneR = bulle.createDiv({ cls: 'mtb-disc-remplacement' });
        zoneR.createDiv({ cls: 'mtb-disc-rempl-titre', text: 'Nouveau texte proposé pour le passage sélectionné :' });
        zoneR.createEl('pre', { text: nouveau });
        const btn = zoneR.createEl('button', { cls: 'mod-cta', text: 'Remplacer dans la note' });
        btn.onclick = () => {
          const leaf = this.app.workspace.getLeavesOfType('markdown').find(l => l.view instanceof MarkdownView && l.view.file?.path === note.path);
          const v = leaf?.view instanceof MarkdownView ? leaf.view : null;
          if (!v) { new Notice('Ouvrez la note pour remplacer le passage.'); return; }
          const place = placeDuPassage(v.editor.getValue(), from0, original);
          if (!place) { new Notice('Le passage a changé depuis la question (ou il apparaît plusieurs fois) : rien n\'a été remplacé.', 8000); return; }
          v.editor.replaceRange(nouveau, v.editor.offsetToPos(place.from), v.editor.offsetToPos(place.to));
          btn.disabled = true; btn.setText('✓ Remplacé');
          run.noter?.('info', 'discussion', 'remplacement', { note: note.path, avant: original.length, apres: nouveau.length });
        };
      }
      this.majMenuDiscussions();
      await this.persister();
      run.finir({ statut: 'ok', outils: r.appelsOutils, tokens_entree: r.tokens.entree, tokens_sortie: r.tokens.sortie });
    } catch (e: any) {
      this.activite.removeClass('mtb-disc-active'); this.activite.setText('');
      this.zone.createDiv({ cls: 'mtb-bulle mtb-bulle-r mtb-disc-erreur', text: (e instanceof ErreurIA ? '' : 'Erreur : ') + (e?.message ?? String(e)) });
      d.messages.length = avant; d.noteEmbarquee = noteAvant;   // un tour en échec ne reste pas dans l'historique envoyé
      run.finir({ statut: 'erreur', motif: String(e?.message ?? e).slice(0, 200) });
    } finally {
      this.occupe = false;
      this.btnEnvoyer.disabled = false;
      this.zone.scrollTop = this.zone.scrollHeight;
    }
  }

  /** Plafonne l'historique API (charte.discussion.historique_max) : on retire par l'avant, jamais au milieu d'un échange outil. Les bulles (tours) restent. */
  private tailler(d: Discussion) {
    const max = Number(CHARTE.discussion?.historique_max ?? 16);
    const debutDeTour = (m: MessageIA) => m.role === 'user' && typeof m.content === 'string';
    while (d.messages.length > max) {
      d.messages.shift();
      while (d.messages.length && !debutDeTour(d.messages[0])) d.messages.shift();
    }
    if (d.noteEmbarquee && !d.messages.some(m => typeof m.content === 'string' && m.content.includes('NOTE ACTIVE : '))) d.noteEmbarquee = null;
  }
}
