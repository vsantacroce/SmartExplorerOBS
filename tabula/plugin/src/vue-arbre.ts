// ─ Module : vue-arbre (application)
// Rôle : panneau latéral « Arbre du cours » — les notes d'un cours en arbre, avec bascule entre la vue Moodle (sections
//        de la note « Moodle — <cours> », telles que sur Moodle) et la vue Cours (un dossier par thème du plan, puis exercices,
//        annexes, quiz, syllabus en bas). On range à la main en glissant une note ; on renomme une branche au clic droit.
// Entrées : API Obsidian (vault, metadataCache, workspace, fileManager), réglages de l'arbre (noms et thèmes par cours).
// Sorties : affichage ; un clic ouvre la note ; un glisser-déposer écrit des propriétés dans l'en-tête de la note.
// Invariants : le corps des notes n'est jamais touché ; seules les propriétés section, theme, nature et ordre de l'en-tête
//              sont écrites, et seulement après un geste de l'utilisateur ; aucune note n'est renommée ni déplacée de dossier ;
//              les notes d'un cours sont celles dont la propriété « cours » porte son nom, plus celles sans cette propriété
//              rangées dans le dossier du cours ; un nom de branche changé est un libellé d'affichage (réglages), pas une donnée.
import { lirePlan, type PlanMatiere } from './core/plan-matiere';
import { dessinerPlanMatiere, type PiloteEtape } from './vue-plan-matiere';
import type { PlanMatiereService, PropositionEtape } from './plan-matiere';
import { ID_LOGO } from './core/logo';
import { App, ItemView, Menu, Modal, Notice, Setting, TFile, TFolder, WorkspaceLeaf, debounce, setIcon } from 'obsidian';
import { sectionsDuPlan, coursDeNote, dossiersDeCours, adressesAEnvoyer, arbreCours, arbreMoodleComplet, elementsMoodle, proposerCorrespondances, reordonner, sectionsDepuisNote, tagNature, type Branche, type Correspondance, type NoteArbre, type Section } from './core/arbre';

export const VUE_ARBRE = 'magna-tabula-arbre';
type Mode = 'moodle' | 'plan' | 'cours';
const TYPES_GENERES = new Set(['carte-moodle', 'plan-cours']);
const LIBELLES: Record<string, string> = { cours: 'Cours', exercice: 'Exercice', syllabus: 'Syllabus', annexe: 'Annexe', quiz: 'Quiz', squelette: 'Squelette' };

/** Réglages de l'arbre, par cours : noms d'affichage des branches (clé de branche → nom) et thèmes ajoutés à la main. */
export interface ReglagesArbre { [cours: string]: { titres?: Record<string, string>; themes?: string[] } }
export interface ContexteArbre { charger: () => Promise<ReglagesArbre>; sauver: (r: ReglagesArbre) => Promise<void>; plan?: PlanMatiereService }

/** Nom du cours d'une propriété « cours » : texte simple, ou ancien lien "[[<cours> - HUB]]". */
function nomCours(v: unknown): string | null {
  if (typeof v !== 'string') return null;
  const t = v.trim().replace(/^\[\[|\]\]$/g, '').split('|')[0].replace(/ - HUB$/, '').trim();
  return t || null;
}

class ModalTexte extends Modal {
  constructor(app: App, private titre: string, private valeur: string, private valider: (v: string) => void) { super(app); }
  onOpen() {
    this.titleEl.setText(this.titre);
    let v = this.valeur;
    const ok = () => { this.close(); if (v.trim()) this.valider(v.trim()); };
    new Setting(this.contentEl).addText(t => { t.setValue(v).onChange(x => (v = x)); t.inputEl.style.width = '100%';
      t.inputEl.addEventListener('keydown', e => { if (e.key === 'Enter') ok(); }); window.setTimeout(() => t.inputEl.select(), 0); });
    new Setting(this.contentEl).addButton(b => b.setButtonText('Valider').setCta().onClick(ok)).addButton(b => b.setButtonText('Annuler').onClick(() => this.close()));
  }
  onClose() { this.contentEl.empty(); }
}

/** Correspondances proposées : rien n'est écrit avant « Appliquer », et seulement pour les lignes cochées. */
class ModalCorrespondances extends Modal {
  constructor(app: App, private props: Correspondance[], private appliquer: (choisies: Correspondance[]) => void) { super(app); }
  onOpen() {
    this.titleEl.setText('Correspondances proposées');
    this.contentEl.createEl('p', { cls: 'mt-arbre-aide', text: 'Chaque note cochée prendra la place du document Moodle indiqué (propriété « moodle » de la note). Décochez ce qui est faux.' });
    const choix = new Map(this.props.map(p => [p, true]));
    for (const p of this.props)
      new Setting(this.contentEl).setName(p.note).setDesc(`→ ${p.document} · ${p.section} · ressemblance ${Math.round(p.score * 100)} %`)
        .addToggle(t => t.setValue(true).onChange(v => choix.set(p, v)));
    new Setting(this.contentEl)
      .addButton(b => b.setButtonText('Appliquer').setCta().onClick(() => { this.close(); this.appliquer(this.props.filter(p => choix.get(p))); }))
      .addButton(b => b.setButtonText('Annuler').onClick(() => this.close()));
  }
  onClose() { this.contentEl.empty(); }
}

export class VueArbre extends ItemView {
  private mode: Mode = 'moodle';
  private cours: string | null = null;
  private choisiALaMain = false;
  private reglages: ReglagesArbre = {};
  private glissee: string | null = null;
  private lieesParMoodle = new Set<string>();      // notes que la note « Moodle — <cours> » lie elle-même (placées par SmartExplorerMoodle)
  private readonly etatOuvert = new Map<string, boolean>();
  private tour = 0;
  // Étape du plan de la matière en cours (onglet Plan) : gardée ici pour survivre aux redessins de l'Arbre.
  private etape: { cours: string; p: PropositionEtape; phase: 'documents' | 'suite' } | null = null;
  // Une étape du plan de la matière en cours (analyse, aperçu à valider) n'est jamais effacée par un redessin automatique.
  private readonly redessiner = debounce(() => { if (!this.contentEl.querySelector('.mt-plan-zone[data-occupe="1"]')) void this.dessiner(); }, 300, true);

  constructor(leaf: WorkspaceLeaf, private ctx: ContexteArbre) { super(leaf); }
  getViewType() { return VUE_ARBRE; }
  getDisplayText() { return 'Arbre du cours'; }
  getIcon() { return ID_LOGO; }

  async onOpen() {
    try { this.reglages = (await this.ctx.charger()) ?? {}; } catch { this.reglages = {}; }
    this.registerEvent(this.app.metadataCache.on('changed', () => this.redessiner()));
    this.registerEvent(this.app.vault.on('delete', () => this.redessiner()));
    this.registerEvent(this.app.vault.on('rename', () => this.redessiner()));
    this.registerEvent(this.app.workspace.on('file-open', () => { if (!this.choisiALaMain) this.redessiner(); }));
    void this.dessiner();
  }

  private proprietes(f: TFile): Record<string, unknown> {
    return (this.app.metadataCache.getFileCache(f)?.frontmatter ?? {}) as Record<string, unknown>;
  }
  private duCours(): { titres: Record<string, string>; themes: string[] } {
    const r = (this.reglages[this.cours as string] ??= {});
    return { titres: (r.titres ??= {}), themes: (r.themes ??= []) };
  }
  private async enregistrer() { try { await this.ctx.sauver(this.reglages); } catch { new Notice('SmartExplorerOBS : réglages de l\'arbre non enregistrés.'); } }

  /** Cours connus : valeurs de la propriété « cours » dans le vault, triées. */
  /** Dossiers de cours à la racine du coffre (MAS1_IA, MAS1_Contrôle-Stratégique…). */
  private dossiersCours(): string[] {
    return dossiersDeCours(this.app.vault.getRoot().children.filter(c => c instanceof TFolder).map(c => c.name));
  }

  /** Cours de la note : propriété « cours » ramenée au dossier du cours, sinon le dossier où elle se trouve. */
  private coursDuFichier(f: TFile, dossiers = this.dossiersCours()): string | null {
    return coursDeNote(f.path, nomCours(this.proprietes(f).cours), dossiers);
  }

  /** Tous les cours : chaque dossier de cours (même sans propriété dans ses notes), plus les cours sans dossier. */
  private tousLesCours(): string[] {
    const dossiers = this.dossiersCours();
    const vus = new Set<string>(dossiers);
    for (const f of this.app.vault.getMarkdownFiles()) { const c = this.coursDuFichier(f, dossiers); if (c) vus.add(c); }
    return [...vus].sort((a, b) => a.localeCompare(b, 'fr'));
  }

  private notesDuCours(cours: string): { notes: NoteArbre[]; moodle: TFile | null; plan: TFile | null } {
    const notes: NoteArbre[] = []; let moodle: TFile | null = null, plan: TFile | null = null;
    const texte = (v: unknown) => (typeof v === 'string' || typeof v === 'number') && String(v).trim() ? String(v).trim() : null;
    const dossiers = this.dossiersCours();
    for (const f of this.app.vault.getMarkdownFiles()) {
      const p = this.proprietes(f);
      // Une note est du cours si sa propriété « cours » le dit (écrite d'une façon ou d'une autre), ou, sans cette
      // propriété, si elle est dans le dossier du cours.
      if (this.coursDuFichier(f, dossiers) !== cours) continue;
      if (p.type === 'carte-moodle') { moodle = f; continue; }
      if (p.type === 'plan-cours') { plan = f; continue; }
      if (TYPES_GENERES.has(String(p.type))) continue;
      const ordre = Number(p.ordre);
      notes.push({ chemin: f.path, nom: f.basename, nature: tagNature(p.nature), seance: texte(p.seance), date: texte(p.date_seance),
        theme: texte(p.theme), section: texte(p.section), moodle: texte(p.moodle), ordre: p.ordre !== undefined && p.ordre !== null && Number.isFinite(ordre) ? ordre : null });
    }
    return { notes, moodle, plan };
  }

  /** Sections d'une note générée, liens résolus en chemins de notes. */
  private sections(f: TFile | null): Section[] | null {
    if (!f) return null;
    const cache = this.app.metadataCache.getFileCache(f);
    const titres = (cache?.headings ?? []).map(h => ({ titre: h.heading, niveau: h.level, ligne: h.position.start.line }));
    const liens = (cache?.links ?? []).flatMap(l => {
      const cible = this.app.metadataCache.getFirstLinkpathDest(l.link.split('#')[0], f.path);
      return cible ? [{ chemin: cible.path, ligne: l.position.start.line }] : [];
    });
    return sectionsDepuisNote(titres, liens);
  }

  /** Écrit des propriétés dans l'en-tête d'une note (null = retirer). Le corps n'est pas touché. */
  private async ecrire(chemin: string, props: Record<string, string | number | null>) {
    const f = this.app.vault.getAbstractFileByPath(chemin);
    if (!(f instanceof TFile)) return;
    await this.app.fileManager.processFrontMatter(f, fm => {
      for (const [k, v] of Object.entries(props)) { if (v === null) delete fm[k]; else fm[k] = v; }
    });
  }

  /** Dépôt d'une note dans une branche : range la note (propriétés de la branche), puis fixe l'ordre de la branche. */
  private async deposer(b: Branche, avant: string | null) {
    const chemin = this.glissee; this.glissee = null;
    if (!chemin) return;
    try {
      // Vue Moodle : une note qui tenait la place d'un document par son numéro la quitte quand on la range ailleurs.
      const quitte: Record<string, null> = this.mode === 'moodle' && !this.lieesParMoodle.has(chemin) ? { moodle: null } : {};
      await this.ecrire(chemin, { ...b.depot, ...quitte });
      const ordre = reordonner(b.notes.map(n => n.chemin), chemin, avant);
      if (avant !== null || b.notes.some(n => n.ordre !== null && n.ordre !== undefined))
        for (let i = 0; i < ordre.length; i++) await this.ecrire(ordre[i], { ordre: i + 1 });
    } catch (e) { new Notice('SmartExplorerOBS : la note n\'a pas pu être rangée (' + String((e as Error)?.message ?? e) + ').'); }
    this.redessiner();
  }

  private menuBranche(ev: MouseEvent, b: Branche) {
    ev.preventDefault();
    const { titres, themes } = this.duCours();
    const menu = new Menu();
    menu.addItem(i => i.setTitle('Renommer…').setIcon('pencil').onClick(() =>
      new ModalTexte(this.app, 'Nom de la branche', titres[b.cle] ?? b.titre, async v => { titres[b.cle] = v; await this.enregistrer(); this.dessiner(); }).open()));
    if (titres[b.cle]) menu.addItem(i => i.setTitle('Rétablir le nom d\'origine (' + b.titre + ')').setIcon('rotate-ccw').onClick(async () => { delete titres[b.cle]; await this.enregistrer(); this.dessiner(); }));
    const perso = themes.findIndex(t => 'theme:' + t === b.cle || b.titre === t);
    if (b.genre === 'theme' && perso >= 0 && !b.notes.length)
      menu.addItem(i => i.setTitle('Retirer ce thème (vide)').setIcon('trash').onClick(async () => { themes.splice(perso, 1); await this.enregistrer(); this.dessiner(); }));
    menu.showAtMouseEvent(ev);
  }

  /** Branches de la vue Moodle : sections de la note « Moodle — <cours> », notes du coffre à la place de leurs documents. */
  private branchesMoodle(moodle: TFile | null, texteMoodle: string | null, notes: NoteArbre[]): Branche[] {
    const elements = moodle && texteMoodle !== null ? elementsMoodle(texteMoodle) : [];
    const chemins = new Map<string, string>();
    for (const e of elements.flatMap(x => x.elements)) {
      if (!e.lien || chemins.has(e.lien) || !moodle) continue;
      const cible = this.app.metadataCache.getFirstLinkpathDest(e.lien.split('#')[0], moodle.path);
      if (cible) chemins.set(e.lien, cible.path);
    }
    this.lieesParMoodle = new Set(chemins.values());
    return arbreMoodleComplet(elements, chemins, notes, texteMoodle !== null ? adressesAEnvoyer(texteMoodle) : new Map());
  }

  private async dessiner() {
    const tour = ++this.tour;
    // La note « Moodle — <cours> » est lue avant de vider le panneau, pour ne pas le laisser vide pendant la lecture.
    const tous0 = this.tousLesCours();
    let coursVise = this.cours;
    if (!this.choisiALaMain) { const actif = this.app.workspace.getActiveFile(); const c = actif ? this.coursDuFichier(actif) : null; if (c) coursVise = c; }
    if (!coursVise || !tous0.includes(coursVise)) coursVise = tous0[0] ?? null;
    const noteMoodle = coursVise ? this.notesDuCours(coursVise).moodle : null;
    let texteMoodle: string | null = null;
    if (noteMoodle) { try { texteMoodle = await this.app.vault.cachedRead(noteMoodle); } catch { texteMoodle = null; } }
    // Plan de la matière (note « Plan — <cours> ») : ses chapitres sont les thèmes du cours.
    const notePlan = coursVise ? this.notesDuCours(coursVise).plan : null;
    let planMatiere: PlanMatiere | null = null;
    if (notePlan) { try { planMatiere = lirePlan(await this.app.vault.cachedRead(notePlan)); } catch { planMatiere = null; } }
    if (tour !== this.tour) return;
    const racine = this.contentEl;
    racine.empty();
    racine.addClass('mt-arbre');
    const tous = this.tousLesCours();
    if (!this.choisiALaMain) {
      const actif = this.app.workspace.getActiveFile();
      const c = actif ? this.coursDuFichier(actif) : null;
      if (c) this.cours = c;
    }
    if (!this.cours || !tous.includes(this.cours)) this.cours = tous[0] ?? null;
    if (!this.cours) { racine.createEl('p', { cls: 'mt-arbre-vide', text: 'Aucune note avec la propriété « cours » dans ce coffre.' }); return; }
    const { titres, themes } = this.duCours();

    const tete = racine.createDiv({ cls: 'mt-arbre-tete' });
    const sel = tete.createEl('select', { cls: 'dropdown' });
    for (const c of tous) { const o = sel.createEl('option', { text: c, value: c }); o.selected = c === this.cours; }
    sel.onchange = () => { this.cours = sel.value; this.choisiALaMain = true; this.dessiner(); };
    // Bascule entre les deux vues : deux boutons collés, chacun avec son icône, celui de la vue affichée en évidence.
    const bascule = tete.createDiv({ cls: 'mt-arbre-bascule' });
    const choix = bascule.createDiv({ cls: 'mt-arbre-segments', attr: { role: 'tablist' } });
    for (const [m, libelle, icone, aide] of [
      ['moodle', 'Moodle', 'globe', 'Vue Moodle : les sections et documents tels que sur la page Moodle du cours'],
      ['plan', 'Plan de la matière', 'list-tree', 'Plan de la matière : le plan du cours, construit depuis le syllabus et avancé étape par étape'],
      ['cours', 'Thèmes du cours', 'folder-tree', 'Thèmes du cours : les notes rangées par thème du plan du cours, puis exercices, annexes, syllabus'],
    ] as [Mode, string, string, string][]) {
      const b = choix.createEl('button', { cls: 'mt-arbre-segment' + (m === this.mode ? ' is-active' : ''), attr: { role: 'tab', 'aria-selected': String(m === this.mode), 'aria-label': aide, title: aide } });
      setIcon(b.createSpan({ cls: 'mt-arbre-segment-icone' }), icone);
      b.createSpan({ text: libelle });
      b.onclick = () => { this.mode = m; this.dessiner(); };
    }
    if (this.mode === 'cours') {
      const plus = bascule.createEl('button', { text: '+ Thème', cls: 'mt-arbre-plus' });
      plus.onclick = () => new ModalTexte(this.app, 'Nouveau thème', '', async v => { if (!themes.includes(v)) themes.push(v); await this.enregistrer(); this.dessiner(); }).open();
    }

    if (this.mode === 'plan') {
      const service = this.ctx.plan, cours = this.cours;
      if (!service) return;
      // La structure de l'onglet Moodle, reprise dans l'onglet Plan pour choisir les documents d'une étape.
      const { notes: notesP, moodle: moodleP } = this.notesDuCours(cours);
      const structure = moodleP && texteMoodle !== null && moodleP === noteMoodle ? this.branchesMoodle(moodleP, texteMoodle, notesP) : [];
      const ici = this.etape && this.etape.cours === cours ? this.etape : null;
      const pilote: PiloteEtape = {
        enCours: ici ? { p: ici.p, phase: ici.phase } : null,
        demarrer: async numero => {
          try { this.etape = { cours, p: await service.preparer(cours, numero), phase: 'documents' }; void this.dessiner(); }
          catch (e) { new Notice('SmartExplorerOBS : ' + (e as Error).message); }
        },
        documents: () => { if (this.etape) { this.etape.phase = 'documents'; void this.dessiner(); } },
        suite: p => { if (this.etape) { this.etape.p = p; this.etape.phase = 'suite'; void this.dessiner(); } },
        garder: p => { if (this.etape) this.etape.p = p; },
        finir: () => { this.etape = null; },
      };
      void dessinerPlanMatiere(this.app, racine.createDiv(), cours, service, () => this.dessiner(), pilote, structure);
      return;
    }
    const { notes, moodle, plan } = this.notesDuCours(this.cours);
    const sMoodle = this.sections(moodle);
    const sPlan = planMatiere && planMatiere.parties.length && plan === notePlan
      ? sectionsDuPlan(planMatiere, n => this.app.metadataCache.getFirstLinkpathDest(n, plan?.path ?? '')?.path ?? null)
      : this.sections(plan);
    let branches: Branche[];
    if (this.mode === 'moodle') {
      if (!moodle || texteMoodle === null) racine.createEl('p', { cls: 'mt-arbre-vide', text: 'Pas de note « Moodle — ' + this.cours + ' » : planifiez le cours dans SmartExplorerMoodle.' });
      branches = moodle && texteMoodle !== null && moodle === noteMoodle ? this.branchesMoodle(moodle, texteMoodle, notes) : this.branchesMoodle(null, null, notes);
    } else {
      if (!sPlan || !sPlan.length) racine.createEl('p', { cls: 'mt-arbre-vide', text: 'Pas encore de plan du cours : les thèmes sont les sections de Moodle, plus ceux que vous ajoutez.' });
      branches = arbreCours(notes, sPlan && sPlan.length ? sPlan : null, sMoodle, themes);
    }
    racine.createEl('p', { cls: 'mt-arbre-aide', text: 'Glissez une note pour la ranger ou changer l\'ordre · clic droit sur un titre pour le renommer.'
      + (this.mode === 'moodle' ? ' En gris : ce qui manque. Glissez la bonne note sur une ligne grise ○ pour qu\'elle prenne sa place.' : '') });

    if (this.mode === 'moodle') {
      const props = proposerCorrespondances(branches);
      const bouton = racine.createEl('button', { cls: 'mt-arbre-proposer', text: props.length ? `Proposer les correspondances (${props.length})` : 'Aucune correspondance à proposer' });
      bouton.disabled = !props.length;
      bouton.onclick = () => new ModalCorrespondances(this.app, props, async choisies => {
        let faites = 0;
        for (const c of choisies) { try { await this.ecrire(c.chemin, { moodle: c.cmid, section: null }); faites++; } catch { /* note suivante */ } }
        new Notice(`SmartExplorerOBS : ${faites} note${faites > 1 ? 's' : ''} rangée${faites > 1 ? 's' : ''} à la place de ${faites > 1 ? 'leurs documents' : 'son document'} Moodle.`);
        this.redessiner();
      }).open();
    }
    const zone = racine.createDiv({ cls: 'mt-arbre-zone mt-arbre-vue-' + this.mode });
    if (this.mode === 'moodle') window.setTimeout(() => { if (tour === this.tour) racine.createEl('p', { cls: 'mt-arbre-legende', text: '● dans le coffre · ◐ reçu · ○ à envoyer · · rien à convertir' }); }, 0);
    for (const b of branches) {
      const det = zone.createEl('details', { cls: `mt-arbre-branche mt-arbre-niv${b.niveau} mt-arbre-${b.genre}` + (b.genre === 'tag' || b.genre === 'reste' ? ' mt-arbre-b-' + b.cle.replace(/[^a-z-]+/g, '-') : '') + (b.notes.length || (b.lignes ?? []).length ? '' : ' mt-arbre-branche-vide') });
      const cleEtat = this.mode + '|' + this.cours + '|' + b.cle;
      const total = b.lignes ? b.lignes.length : b.notes.length;
      det.open = this.etatOuvert.get(cleEtat) ?? total > 0;
      det.addEventListener('toggle', () => this.etatOuvert.set(cleEtat, det.open));
      const sm = det.createEl('summary', { text: (titres[b.cle] ?? b.titre)
        + (b.lignes && total > b.notes.length ? ` (${b.notes.length}/${total})` : b.notes.length ? ` (${b.notes.length})` : '') });
      sm.addEventListener('contextmenu', ev => this.menuBranche(ev, b));
      const cible = (el: HTMLElement, avant: string | null) => {
        el.addEventListener('dragover', ev => { if (this.glissee) { ev.preventDefault(); el.addClass('mt-arbre-cible'); } });
        el.addEventListener('dragleave', () => el.removeClass('mt-arbre-cible'));
        el.addEventListener('drop', ev => { ev.preventDefault(); ev.stopPropagation(); el.removeClass('mt-arbre-cible'); void this.deposer(b, avant); });
      };
      cible(sm, null);
      const MARQUES = { a_envoyer: ['○', 'sur Moodle, pas encore envoyé'], recue: ['◐', 'reçu, pas encore placé dans le coffre'], autre: ['·', 'rien à convertir'] } as const;
      for (const l of b.lignes ?? b.notes.map(note => ({ note }))) {
        if ('absent' in l) {
          const a = det.createDiv({ cls: 'mt-arbre-absent mt-arbre-absent-' + l.absent.etat });
          a.createSpan({ cls: 'mt-arbre-marque', text: l.absent.genre === 'quiz' ? '🎯' : MARQUES[l.absent.etat][0] });
          if (l.absent.genre === null && l.absent.etat !== 'autre') a.createSpan({ cls: 'mt-plan-absente', text: 'absente', attr: { title: 'pas encore dans le coffre' } });
          a.createSpan({ cls: 'mt-arbre-nom', text: l.absent.nom });
          const url = l.absent.url;
          a.setAttr('title', l.absent.nom + ' — ' + (l.absent.genre ?? MARQUES[l.absent.etat][1]) + (url ? ' · clic : ouvrir sur Moodle' : ''));
          if (url) { a.addClass('mt-arbre-absent-lien'); a.onclick = () => window.open(url); }
          const cmid = l.absent.cmid;
          if (cmid) {      // déposer une note ici : elle prend la place de ce document (propriété moodle = son numéro sur Moodle)
            a.addEventListener('dragover', ev => { if (this.glissee) { ev.preventDefault(); a.addClass('mt-arbre-cible'); } });
            a.addEventListener('dragleave', () => a.removeClass('mt-arbre-cible'));
            a.addEventListener('drop', ev => {
              ev.preventDefault(); ev.stopPropagation(); a.removeClass('mt-arbre-cible');
              const chemin = this.glissee; this.glissee = null;
              if (chemin) void this.ecrire(chemin, { moodle: cmid, section: null }).then(() => this.redessiner(), e => new Notice('SmartExplorerOBS : la note n\'a pas pu être rangée (' + String(e?.message ?? e) + ').'));
            });
          }
          continue;
        }
        const n = l.note;
        const ligne = det.createDiv({ cls: 'mt-arbre-note mt-arbre-nat-' + (n.nature ?? 'aucun') });
        if (this.mode === 'moodle') ligne.createSpan({ cls: 'mt-arbre-marque mt-arbre-ok', text: '●', attr: { title: 'dans le coffre' } });
        ligne.createSpan({ cls: 'mt-arbre-nom', text: n.nom });
        if (this.mode === 'moodle' && n.nature) ligne.createSpan({ cls: 'mt-arbre-tag mt-arbre-tag-' + n.nature, text: LIBELLES[n.nature] ?? n.nature });
        ligne.setAttr('title', n.chemin);
        ligne.draggable = true;
        ligne.addEventListener('dragstart', ev => { this.glissee = n.chemin; ev.dataTransfer?.setData('text/plain', n.nom); });
        ligne.addEventListener('dragend', () => { this.glissee = null; });
        cible(ligne, n.chemin);
        ligne.onclick = () => {
          const f = this.app.vault.getAbstractFileByPath(n.chemin);
          if (f instanceof TFile) void this.app.workspace.getLeaf(false).openFile(f);
        };
      }
    }
  }
}
