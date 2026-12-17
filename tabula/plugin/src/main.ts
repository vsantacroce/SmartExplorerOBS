// ─ Module : main (application)
// Rôle : point d'entrée Obsidian — réglages, coffre à secrets, journal, moteur + options injectées, menu et commandes construits depuis le registre.
// Entrées : API Obsidian, data.json. · Sorties : plugin chargé ; logs dans <plugin>/logs/.
// Dépendances : tout (seule couche autorisée à importer options/registre).
// Invariants : le menu et les commandes viennent du registre filtré par les interrupteurs ; la clé API ne quitte jamais le coffre.
import { App, MarkdownView, addIcon, Menu, Modal, Notice, Plugin, Setting, debounce, editorInfoField, parseFrontMatterAliases, requestUrl } from 'obsidian';
import { EditorView } from '@codemirror/view';
import { Moteur, Reglages, reglagesParDefaut, CarteStockee, optionActive } from './moteur';
import { compterMots } from './core/normalise';
import { Source, analyserPlan, comparer, construirePlan, entreesDepuisListe, entreesDepuisTitres, extraireDiapos, nomFichierPlan, scannerCouverture, serialiserPlan } from './core/plan';
import { assemblerSynthese, controlerSynthese } from './core/synthese';
import { choisirNotes, controlerGuide, messageGuide, modeleRegles, nettoyerGuide, poserGuide, rendreGuide, sansGuide, type GuideIA } from './core/guide';
import { sansDate, sectionsDepuisNote, tagNature } from './core/arbre';
import { Extrait, Theme, ajouterAFiche, bandeFormule, blocAtlas, blocsExistants, contenuHub, controlerExtraits, controlerThemes, creerFicheConcept, creerFicheTheme, ficheFormuleAtlas, latexDe } from './core/atlas';
import { nomFiche } from './core/formules';
import { proteger } from './core/protection';
import type { ProfilResume } from './charte';
import type { Carte } from './ui/cartes';
import { champCartes, enregistrerChamp } from './ui/cartes';
import { pastille } from './ui/pastille';
import { IndexConcepts } from './index-concepts';
import { OngletReglages, ModalMotDePasse } from './reglages';
import { CLAUDE_PAR_DEFAUT, choixPreferes, migrerChoix, sansHaiku } from './core/fournisseurs';
import { chiffrerCoffre, ouvrirCoffre, rechiffrer, reprendreCles, cleClaudeDansStockage, cleClaudeDesTrousseaux, type CoffreOuvert, type FournisseurCle } from './core/coffre';
import { ContexteIA, Transport, appelerAgent, limiteur, listerModeles } from './ia/api';
import { OPTIONS } from './options/registre';
import { Journal, SupportJournal } from './noyau/journal';
import { Telecommande } from './telecommande';
import { PasseAuto } from './auto';
import { VUE_DISCUSSION, VueDiscussion } from './vue-discussion';
import { VUE_ARBRE, VueArbre } from './vue-arbre';
import { VUE_BANC, VueBanc } from './vue-banc';
import { ServiceBanc } from './banc';
import { PlanMatiereService } from './plan-matiere';
import { boutonMesNotes } from './ui/bouton-mes-notes';
import { etiquetteEncadre } from './core/etiquettes';
import { ID_LOGO, svgLogo } from './core/logo';
import { ENCADRE_MES_NOTES, blocMesNotes } from './options/corriger';
import type { Run } from './noyau/journal';
import { CHARTE } from './charte';
import { TAbstractFile, TFile, TFolder } from 'obsidian';

interface Donnees { reglages: Reglages; cartes: Record<string, CarteStockee[]>; orphelines: CarteStockee[]; }

const transportObsidian: Transport = async r => {
  const rep = await requestUrl({ url: r.url, method: r.method, headers: r.headers, body: r.body, contentType: r.body ? 'application/json' : undefined, throw: false });
  let json: any = null; try { json = rep.json; } catch { /* corps non JSON */ }
  return { status: rep.status, json, text: rep.text };
};

export default class RelectureIA extends Plugin {
  reglages!: Reglages;
  moteur!: Moteur;
  concepts!: IndexConcepts;
  journal!: Journal;
  telecommande!: Telecommande;
  passeAuto!: PasseAuto;
  ia!: ContexteIA;
  /** Modèles du compte, récupérés via l'API (jamais écrits à la main) ; null tant que non chargés. */
  modelesDisponibles: { id: string; nom: string }[] | null = null;
  /** Listes de modèles par fournisseur, récupérées avec « Mettre à jour les listes ». */
  modelesParFournisseur: Record<string, { id: string; nom: string }[]> = {};
  /** Coffre des clés ouvert (clé dérivée en mémoire seulement) ; null = fermé. Fermé à chaque démarrage d'Obsidian. */
  coffreOuvert: CoffreOuvert | null = null;
  private ouvertureEnCours: Promise<boolean> | null = null;
  private runAuto: Run | null = null;
  private sauverPlusTard = debounce(() => this.sauvegarderMaintenant(), 800, true);

  async onload() {
    const d: Partial<Donnees> = (await this.loadData()) ?? {};
    const def = reglagesParDefaut();
    this.reglages = {
      ...def, ...(d.reglages ?? {}),
      modeles: { ...def.modeles, ...(d.reglages?.modeles ?? {}) },
      choix: migrerChoix({ ...def.modeles, ...(d.reglages?.modeles ?? {}) }, d.reglages?.choix) as Reglages['choix'],
      coffre: d.reglages?.coffre ?? null,
      clesReprises: [...(d.reglages?.clesReprises ?? [])],
      migrations: [...(d.reglages?.migrations ?? [])],
      concepts: { ...def.concepts, ...(d.reglages?.concepts ?? {}) },
      optionsActives: { ...(d.reglages?.optionsActives ?? {}) },
      journal: { ...def.journal, ...(d.reglages?.journal ?? {}) },
      telecommande: { ...def.telecommande, ...(d.reglages?.telecommande ?? {}), active: false },   // l'interrupteur ne survit jamais à un redémarrage
      auto: { ...def.auto, ...(d.reglages?.auto ?? {}), options: { ...def.auto.options, ...(d.reglages?.auto?.options ?? {}) } },
      affichage: { ...def.affichage, ...(d.reglages?.affichage ?? {}) },
    };
    // Plus de Haiku (choix de l'utilisateur, 16.12.2026) : une seule fois, Haiku → modèle de la charte (Sonnet).
    if (!this.reglages.migrations.includes('sans-haiku')) {
      const r = sansHaiku(this.reglages.choix, this.reglages.modeles, def.modeles);
      this.reglages.choix = r.choix as Reglages['choix']; this.reglages.modeles = r.modeles as Reglages['modeles'];
      this.reglages.migrations.push('sans-haiku');
    }
    // Migration des profils de résumé (charte v8). On ne remplace que si les profils enregistrés
    // sont EXACTEMENT d'anciens défauts jamais modifiés — sinon on ne touche à rien.
    const ANCIENS_DEFAUTS = [
      // v6 : 3 profils dont 2 sans prompt
      [
        { nom: 'Révision', prompt_general: 'Résumé pour réviser un examen : garder les définitions, les conditions, les exceptions et les chiffres.', style: 'academique', forme: 'mixte', longueur_pct: 40 },
        { nom: 'Fiche rapide', prompt_general: '', style: 'laconique', forme: 'puces', longueur_pct: 25 },
        { nom: 'Technique', prompt_general: '', style: 'technique', forme: 'prose', longueur_pct: 50 },
      ],
      // v7 : 2 profils, anciens noms
      [
        { nom: 'Révision', prompt_general: 'Résumé pour retravailler le cours : garder les définitions, les conditions, les exceptions, les chiffres et les enchaînements d\'idées. Compréhensible sans relire l\'original.', style: 'academique', forme: 'mixte', longueur_pct: 40 },
        { nom: 'Fiche', prompt_general: 'Fiche d\'examen : uniquement l\'essentiel à retenir — définitions en une ligne, mots-clés, chiffres. Pas de phrases d\'introduction ni de liaison.', style: 'laconique', forme: 'puces', longueur_pct: 25 },
      ],
    ].map(x => JSON.stringify(x));
    if (ANCIENS_DEFAUTS.includes(JSON.stringify(this.reglages.profils))) this.reglages.profils = def.profils;
    this.concepts = new IndexConcepts(this.app, () => this.reglages);
    this.registerEvent(this.app.metadataCache.on('resolved', () => this.concepts.invalider()));

    // Journal JSONL dans le dossier du plugin (jamais dans les notes).
    const dossierLogs = `${this.manifest.dir}/logs`;
    const ad = () => this.app.vault.adapter;
    const support: SupportJournal = {
      ecrire: async (f, l) => { if (!(await ad().exists(dossierLogs))) await ad().mkdir(dossierLogs); await ad().append(`${dossierLogs}/${f}`, l + '\n'); },
      lister: async () => (await ad().exists(dossierLogs)) ? (await ad().list(dossierLogs)).files.map(p => p.split('/').pop()!) : [],
      supprimer: async f => { await ad().remove(`${dossierLogs}/${f}`); },
    };
    this.journal = new Journal({
      support, niveau: this.reglages.journal.niveau, retenirRuns: this.reglages.journal.retenirRuns,
      versionPlugin: this.manifest.version, versionCharte: CHARTE.charte_version,
    });

    const ia: ContexteIA = {
      transport: transportObsidian,
      cle: () => {
        // Un secret vidé (« Retirer la clé ») compte comme absent, pas comme une clé vide envoyée à l'API.
        if (!this.reglages.secretId) return null;
        try { const v = this.app.secretStorage.getSecret(this.reglages.secretId); return v && v.trim() ? v : null; }
        catch { return null; }
      },
      modele: a => this.reglages.modeles[a],
      choix: a => this.reglages.choix[a] ?? { fournisseur: 'anthropic', modele: this.reglages.modeles[a] },
      fournisseurDe: id => this.fournisseurDe(id),
    };
    this.ia = ia;
    this.moteur = new Moteur({
      ia: () => ia,
      reglages: () => this.reglages,
      notifier: m => new Notice(m, 6000),
      cheminDe: v => v.state.field(editorInfoField, false)?.file?.path ?? '',
      vuesDe: chemin => this.vuesDe(chemin),
      listeConcepts: () => this.concepts.liste(),
      sauvegarder: () => this.sauverPlusTard(),
      demanderTexte: (titre, indication) => new Promise(res => new ModalTexte(this.app, titre, indication, res).open()),
      journal: this.journal,
      planDe: chemin => this.fichierPlanDe(chemin),
      surCarteFermee: (view, carte, mode, plage) => this.passeAuto?.carteFermee(view, carte, mode, plage),
      noteExiste: chemin => this.app.vault.getAbstractFileByPath(chemin) instanceof TFile,
      creerNote: async (chemin, contenu) => {
        if (this.app.vault.getAbstractFileByPath(chemin)) return 'existe';
        try {
          const dossier = chemin.split('/').slice(0, -1).join('/');
          if (dossier && !this.app.vault.getAbstractFileByPath(dossier)) await this.app.vault.createFolder(dossier);
          await this.app.vault.create(chemin, contenu);
          return 'cree';
        } catch { return 'erreur'; }
      },
    }, OPTIONS);
    this.moteur.store = d.cartes ?? {};
    this.moteur.orphelines = d.orphelines ?? [];

    // Passage automatique : suivi de la saisie + enchaînement des passes. Un seul run de journal par session.
    this.passeAuto = new PasseAuto({
      reglagesAuto: () => this.reglages.auto,
      moteur: () => this.moteur,
      vueActive: () => this.vueActive(),
      cheminDe: v => v.state.field(editorInfoField, false)?.file?.path ?? '',
      noter: (etape, decision, detail) => {
        this.runAuto ??= this.journal.demarrer('auto', {});
        this.runAuto.noter('info', etape, decision, detail);
      },
    });
    this.registerInterval(window.setInterval(() => this.passeAuto.verifier(), 1000));

    const champ = champCartes(this.moteur);
    enregistrerChamp(champ);
    this.registerEditorExtension([champ, pastille((view, ancre, evt) => this.menu(view, evt)), this.passeAuto.extension(), boutonMesNotes()]);

    const surVue = (f: (v: EditorView) => void) => (checking: boolean) => {
      const v = this.vueActive(); if (!v) return false; if (!checking) f(v); return true;
    };
    // Commandes construites depuis le registre des options, filtrées par leurs interrupteurs.
    for (const option of OPTIONS) for (const cmd of option.commandes()) {
      this.addCommand({ id: cmd.id, name: cmd.nom, checkCallback: (checking: boolean) => {
        if (!optionActive(this.reglages, option.id)) return false;
        const v = this.vueActive(); if (!v) return false;
        if (!checking) this.lancerOption(v, option.id, cmd.params ?? {});
        return true;
      } });
    }
    // Branche explorateur (clic droit sur une note, un dossier ou une sélection multiple, dans le volet de gauche).
    // Clic droit dans l'éditeur : retirer d'un coup les cartes en attente de la note (changement d'avis).
    this.registerEvent(this.app.workspace.on('editor-menu', (menu, _editor, info) => {
      const chemin = info.file?.path; if (!chemin) return;
      const n = this.moteur.store[chemin]?.length ?? 0; if (!n) return;
      menu.addItem(i => i.setTitle(`SmartExplorerOBS : retirer ${n > 1 ? `les ${n} cartes` : 'la carte'} en attente`).setIcon('x')
        .onClick(() => { for (const v of this.vuesDe(chemin)) this.moteur.fermerTout(v); }));
    }));
    this.registerEvent(this.app.workspace.on('file-menu', (menu, fichier) => this.menuExplorateur(menu, [fichier])));
    this.registerEvent(this.app.workspace.on('files-menu', (menu, fichiers) => this.menuExplorateur(menu, fichiers)));

    // Panneau Discussion : questions sur la note active, navigation du vault en lecture seule sur demande.
    // Les discussions (par note) sont persistées dans le dossier du plugin, jamais dans les notes.
    const fichierDiscussions = `${this.manifest.dir}/discussions.json`;
    this.registerView(VUE_DISCUSSION, leaf => new VueDiscussion(leaf, {
      ia: () => this.ia,
      journal: () => this.journal,
      charger: async () => { try { return (await ad().exists(fichierDiscussions)) ? JSON.parse(await ad().read(fichierDiscussions)) : {}; } catch { return {}; } },
      sauver: async tout => { try { await ad().write(fichierDiscussions, JSON.stringify(tout)); } catch { /* best effort */ } },
      modeles: () => this.modelesDisponibles,
      chargerModeles: async () => (this.modelesDisponibles = await listerModeles(this.ia)),
    }));
    this.addRibbonIcon('messages-square', 'SmartExplorerOBS — Discussion', () => this.ouvrirDiscussion());
    // Panneau Arbre du cours : les notes d'un cours en arbre, vue Moodle ou vue Cours ; ranger = propriétés de la note.
    // Bloc « ✍️ Mes notes » : un bouton dans le bloc (et une commande) envoie tout son contenu à la correction d'orthographe.
    this.addCommand({ id: 'corriger-mes-notes', name: 'Corriger l\'orthographe de mon bloc « Mes notes » (curseur dans le bloc)', checkCallback: (checking: boolean) => {
      const v = this.cmDe(this.app.workspace.getActiveViewOfType(MarkdownView));
      if (!v || !optionActive(this.reglages, 'correction')) return false;
      if (!checking) this.corrigerMesNotes(v, v.state.selection.main.head);
      return true;
    } });
    this.registerMarkdownPostProcessor((el) => {
      // Étiquette devant le titre des encadrés de leçon (Concept :, Formule :, Point clé :) : affichage seulement.
      if (this.reglages.affichage.etiquettes) {
        const encadres = el.matches?.('.callout[data-callout]') ? [el] : Array.from(el.querySelectorAll<HTMLElement>('.callout[data-callout]'));
        for (const e of encadres) {
          const int = e.querySelector<HTMLElement>(':scope > .callout-title > .callout-title-inner');
          if (!int || int.querySelector('.mt-etiquette')) continue;
          const et = etiquetteEncadre(e.dataset.callout ?? '', int.textContent ?? '');
          if (!et) continue;
          if (et.seul) int.empty();
          int.prepend(createSpan({ cls: 'mt-etiquette', text: et.prefixe }));
        }
      }
      const blocs = el.matches?.(`.callout[data-callout="${ENCADRE_MES_NOTES}"]`) ? [el] : Array.from(el.querySelectorAll<HTMLElement>(`.callout[data-callout="${ENCADRE_MES_NOTES}"]`));
      for (const bloc of blocs) {
        const titre = bloc.querySelector<HTMLElement>('.callout-title');
        if (!titre || titre.querySelector('.mt-mes-notes-corriger')) continue;
        const b = titre.createEl('button', { cls: 'mt-mes-notes-corriger', text: 'Corriger l\'orthographe', attr: { title: 'Corrige l\'orthographe de tout ce bloc, sans toucher au fond' } });
        b.addEventListener('click', ev => {
          ev.preventDefault(); ev.stopPropagation();
          const v = this.cmDe(this.app.workspace.getActiveViewOfType(MarkdownView));
          if (!v || !v.dom.contains(bloc)) { new Notice('SmartExplorerOBS : passez la note en mode édition pour corriger ce bloc.'); return; }
          let pos: number;
          try { pos = v.posAtDOM(bloc); } catch { new Notice('SmartExplorerOBS : bloc introuvable dans l\'éditeur.'); return; }
          this.corrigerMesNotes(v, pos);
        });
      }
    });
    // Guide de résolution d'un exercice : lit l'exercice, les notes de cours et le document de règles du cours.
    this.addCommand({ id: 'guide-exercice', name: 'Guide de résolution — créer / mettre à jour (note d\'exercice ouverte)', callback: () => { const f = this.app.workspace.getActiveFile(); if (f) void this.guide(f); } });
    this.addCommand({ id: 'regles-cours', name: 'Règles du cours — créer / ouvrir le document de règles', callback: () => { const f = this.app.workspace.getActiveFile(); if (f) void this.reglesCours(f, true); } });
    this.registerEvent(this.app.workspace.on('file-menu', (menu, fichier) => {
      if (fichier instanceof TFile && fichier.extension === 'md')
        menu.addItem(i => i.setTitle('SmartExplorerOBS : Guide de résolution de l\'exercice').setIcon('route').onClick(() => void this.guide(fichier)));
    }));
    // Banc d'essai des modèles (16.12.2026) : une page dans un onglet, résultats dans le dossier du plugin.
    this.registerView(VUE_BANC, leaf => new VueBanc(leaf, this));
    this.addCommand({ id: 'banc-essai', name: 'Banc d\'essai des modèles', callback: () => void this.ouvrirBanc() });
    const fichierArbre = `${this.manifest.dir}/arbre.json`;      // noms de branches et thèmes par cours, jamais dans les notes
    this.registerView(VUE_ARBRE, leaf => new VueArbre(leaf, {
      charger: async () => { try { return (await ad().exists(fichierArbre)) ? JSON.parse(await ad().read(fichierArbre)) : {}; } catch { return {}; } },
      sauver: async r => { await ad().write(fichierArbre, JSON.stringify(r, null, 2)); },
      plan: new PlanMatiereService(this.app, () => this.ia, this.manifest.dir ?? '.obsidian/plugins/magna-tabula'),
    }));
    addIcon(ID_LOGO, svgLogo(this.reglages.affichage.logoPalette, this.reglages.affichage.logoForme));
    this.addRibbonIcon(ID_LOGO, 'SmartExplorerOBS — Arbre du cours', () => this.ouvrirArbre());
    this.addCommand({ id: 'arbre-cours', name: 'Arbre du cours — ouvrir le panneau', callback: () => this.ouvrirArbre() });
    this.addCommand({ id: 'discussion', name: 'Discussion — ouvrir le panneau', callback: () => this.ouvrirDiscussion() });

    this.addCommand({ id: 'fermer-cartes', name: 'Fermer toutes les cartes de la note', checkCallback: surVue(v => this.moteur.fermerTout(v)) });
    this.addCommand({ id: 'orphelines', name: 'Suggestions orphelines', callback: () => new ModalOrphelines(this.app, this).open() });

    // Télécommande (pilotage par fichiers) : ne fait rien tant que l'interrupteur des réglages est coupé.
    const boite = `${this.manifest.dir}/boite`;
    this.telecommande = new Telecommande({
      dossier: () => boite,
      existe: c => ad().exists(c),
      creerDossier: c => ad().mkdir(c),
      lister: async c => (await ad().list(c)).files,
      lire: c => ad().read(c),
      ecrire: (c, t) => ad().write(c, t),
      deplacer: (de, vers) => ad().rename(de, vers),
      ouvrirNote: async chemin => {
        const f = this.app.vault.getAbstractFileByPath(chemin);
        if (!(f instanceof TFile)) return null;
        const leaf = this.app.workspace.getLeaf(false);
        await leaf.openFile(f);
        return this.cmDe(leaf.view as MarkdownView);
      },
      moteur: () => this.moteur,
      reglages: () => this.reglages,
      notifier: m => new Notice(m, 4000),
    });
    this.registerInterval(window.setInterval(() => this.telecommande.verifier(), 2000));

    this.addSettingTab(new OngletReglages(this.app, this));

    const restaurer = () => { for (const leaf of this.app.workspace.getLeavesOfType('markdown')) { const cm = this.cmDe(leaf.view as MarkdownView); if (cm) this.moteur.restaurer(cm); } };
    this.app.workspace.onLayoutReady(restaurer);
    this.registerEvent(this.app.workspace.on('file-open', () => setTimeout(restaurer, 50)));
    // Propriétés repliées à l'ouverture d'une note (réglage Affichage) ; un clic sur « Propriétés » les rouvre.
    const replierProprietes = () => {
      if (!this.reglages.affichage.proprietesRepliees) return;
      const me = (this.app.workspace.getActiveViewOfType(MarkdownView) as any)?.metadataEditor;
      if (me && me.collapsed === false && typeof me.setCollapse === 'function') me.setCollapse(true, false);
    };
    this.registerEvent(this.app.workspace.on('file-open', () => window.setTimeout(replierProprietes, 120)));
    this.app.workspace.onLayoutReady(() => window.setTimeout(replierProprietes, 300));
    this.registerEvent(this.app.vault.on('rename', (f, ancien) => {
      if (this.moteur.store[ancien]) { this.moteur.store[f.path] = this.moteur.store[ancien].map(c => ({ ...c, chemin: f.path })); delete this.moteur.store[ancien]; this.sauverPlusTard(); }
    }));
  }

  async onunload() { this.coffreOuvert = null; await this.sauvegarderMaintenant(); }

  // ───────── coffre des clés ─────────

  /** Clé Claude rangée dans le coffre à secrets d'Obsidian (ancien emplacement, avant le coffre chiffré). */
  cleSecretObsidian(): string | null {
    if (!this.reglages.secretId) return null;
    try { const v = this.app.secretStorage.getSecret(this.reglages.secretId); return v && v.trim() ? v : null; } catch { return null; }
  }

  /** Un fournisseur du coffre et sa clé. Coffre fermé : on demande le mot de passe (une seule invite à la fois).
   *  Sans coffre : le Claude d'origine (clé du coffre d'Obsidian). « anthropic » = le premier fournisseur au format Claude. */
  async fournisseurDe(id: string): Promise<FournisseurCle | null> {
    if (!this.reglages.coffre) { const cle = id === 'anthropic' ? this.cleSecretObsidian() : null; return cle ? { ...CLAUDE_PAR_DEFAUT, cle } : null; }
    if (!this.coffreOuvert && !(await this.demanderMotDePasse())) return null;
    const l = this.coffreOuvert?.fournisseurs ?? [];
    return l.find(f => f.id === id) ?? (id === 'anthropic' ? l.find(f => f.format === 'anthropic') ?? null : null);
  }

  demanderMotDePasse(): Promise<boolean> {
    if (this.coffreOuvert) return Promise.resolve(true);
    if (!this.reglages.coffre) return Promise.resolve(false);
    this.ouvertureEnCours ??= new Promise<boolean>(fin => new ModalMotDePasse(this.app, 'Ouvrir le coffre des clés', async mdp => {
      this.coffreOuvert = await ouvrirCoffre(this.reglages.coffre!, mdp);   // erreur affichée par la fenêtre, qui reste ouverte
      try { await this.reprendreClesExistantes(); } catch { /* reprise retentée à l'ouverture de la page */ }
      await this.appliquerChoixPreferes();
      window.setTimeout(() => void this.lancerBancSiDemande(), 500);
    }, ok => { this.ouvertureEnCours = null; fin(ok); }).open());
    return this.ouvertureEnCours;
  }

  /** Clé Mistral du plugin d'enregistrement (lue seulement, ce plugin n'est pas modifié). */
  private async cleMistralEnregistrement(): Promise<string | null> {
    try {
      const brut = await this.app.vault.adapter.read(`${this.app.vault.configDir}/plugins/obsrecord/data.json`);
      const m = String(JSON.parse(brut)?.mistralKey ?? '').trim();
      return m || null;
    } catch { return null; }
  }

  /** Clé Claude qu'Obsidian garde dans le trousseau d'un autre vault de ce PC (stockage local commun aux fenêtres,
   *  chiffré par le système et déchiffré par Obsidian lui-même). Lecture seule : l'autre vault n'est pas modifié. */
  private cleClaudeAutreVault(): string | null {
    try {
      const s = window.localStorage, e: [string, string][] = [];
      for (let i = 0; i < s.length; i++) { const k = s.key(i); if (k) e.push([k, s.getItem(k) ?? '']); }
      const ss = (window as any).electron?.remote?.safeStorage, B = (globalThis as any).Buffer;
      const dechiffrer = (b64: string): string => ss?.isEncryptionAvailable?.() ? String(ss.decryptString(B.from(b64, 'base64'))) : b64;
      return cleClaudeDesTrousseaux(e, this.reglages.secretId, dechiffrer, (this.app as any).appId ?? '') ?? cleClaudeDansStockage(e, this.reglages.secretId);
    } catch { return null; }
  }

  /** Reprend dans le coffre ouvert les clés déjà rangées ailleurs (Claude : ce vault, sinon un autre vault du PC ;
   *  Mistral), une fois par source. La clé Claude de ce vault quitte ensuite le coffre à secrets d'Obsidian. Rend les noms ajoutés. */
  async reprendreClesExistantes(): Promise<string[]> {
    if (!this.coffreOuvert) return [];
    const ici = this.cleSecretObsidian();
    const claude = ici ?? this.cleClaudeAutreVault();
    const r = reprendreCles(this.coffreOuvert.fournisseurs, { claude, mistral: await this.cleMistralEnregistrement() }, this.reglages.clesReprises ?? []);
    const change = r.ajoutes.length > 0 || r.faites.length !== (this.reglages.clesReprises ?? []).length;
    this.reglages.clesReprises = r.faites;
    if (r.ajoutes.length) await this.ecrireCoffre(r.liste); else if (change) await this.sauvegarderMaintenant();
    if (ici && r.faites.includes('claude')) { try { this.app.secretStorage.setSecret(this.reglages.secretId, ''); } catch { /* elle reste aussi là : sans danger */ } }
    return r.ajoutes;
  }

  /** Crée le coffre, puis y reprend les clés Claude et Mistral déjà présentes. */
  async creerCoffre(motDePasse: string): Promise<boolean> {
    this.reglages.coffre = await chiffrerCoffre([], motDePasse);
    this.coffreOuvert = await ouvrirCoffre(this.reglages.coffre, motDePasse);
    await this.sauvegarderMaintenant();
    return (await this.reprendreClesExistantes()).includes('Claude');
  }

  async ecrireCoffre(f: FournisseurCle[]): Promise<void> {
    if (!this.coffreOuvert) throw new Error('Coffre fermé.');
    this.reglages.coffre = await rechiffrer(this.coffreOuvert, f);
    await this.sauvegarderMaintenant();
    await this.appliquerChoixPreferes();
  }

  /** Choix préférés de la charte (correcteur → Luna via OpenRouter), une fois, dès que le fournisseur est dans le coffre. */
  async appliquerChoixPreferes(): Promise<void> {
    if (!this.coffreOuvert) return;
    const r = choixPreferes(this.reglages.choix, this.coffreOuvert.fournisseurs, CHARTE.choix_preferes ?? {}, this.reglages.migrations);
    if (r.faites.length === this.reglages.migrations.length) return;
    this.reglages.choix = r.choix as Reglages['choix']; this.reglages.migrations = r.faites;
    await this.sauvegarderMaintenant();
  }

  async changerMotDePasse(nouveau: string): Promise<void> {
    if (!this.coffreOuvert) throw new Error('Coffre fermé.');
    this.reglages.coffre = await chiffrerCoffre(this.coffreOuvert.fournisseurs, nouveau);
    this.coffreOuvert = await ouvrirCoffre(this.reglages.coffre, nouveau);
    await this.sauvegarderMaintenant();
  }

  async sauvegarderMaintenant() {
    const d: Donnees = { reglages: this.reglages, cartes: this.moteur?.store ?? {}, orphelines: this.moteur?.orphelines ?? [] };
    await this.saveData(d);
  }

  private cmDe(v: MarkdownView | null): EditorView | null {
    return ((v?.editor as any)?.cm as EditorView) ?? null;
  }
  /** Banc d'essai demandé par fichier (banc/a-lancer.json) : lancé une seule fois, dès que le coffre est ouvert. */
  async lancerBancSiDemande() {
    const s = new ServiceBanc(this);
    if (!this.coffreOuvert || !(await s.demande())) return;
    await this.ouvrirBanc();
    const avis = new Notice('Banc d\'essai : lancement demandé…', 0);
    try {
      const n = await s.executerDemande(m => avis.setMessage('Banc d\'essai : ' + m));
      avis.setMessage(`Banc d'essai : ${n} comparaison(s) prête(s).`);
    } catch (e: any) { avis.setMessage('Banc d\'essai : ' + (e?.message ?? e)); }
    window.setTimeout(() => avis.hide(), 10000);
    for (const l of this.app.workspace.getLeavesOfType(VUE_BANC)) void (l.view as VueBanc).recharger();
  }

  async ouvrirBanc() {
    const existante = this.app.workspace.getLeavesOfType(VUE_BANC)[0];
    const leaf = existante ?? this.app.workspace.getLeaf('tab');
    if (!existante) await leaf.setViewState({ type: VUE_BANC, active: true });
    this.app.workspace.revealLeaf(leaf);
  }
  /** Ouvre (ou révèle) le panneau Arbre du cours dans la barre latérale gauche. */
  private async ouvrirArbre() {
    const existante = this.app.workspace.getLeavesOfType(VUE_ARBRE)[0];
    const leaf = existante ?? this.app.workspace.getLeftLeaf(false);
    if (!leaf) return;
    if (!existante) await leaf.setViewState({ type: VUE_ARBRE, active: true });
    this.app.workspace.revealLeaf(leaf);
  }
  /** Lance une option depuis la pastille ou la palette. « Prompt libre » ne réécrit plus le texte : la question part
   *  dans la Discussion, avec toute la note et la sélection mise en évidence, et la réponse s'y affiche. */
  private lancerOption(view: EditorView, id: string, params: Record<string, unknown>) {
    if (id !== 'prompt_libre') { void this.moteur.lancer(view, id as any, params as any); return; }
    new ModalTexte(this.app, 'Question sur la sélection', 'Ta question — toute la note est envoyée, la sélection est mise en évidence', async q => {
      if (!q) return;
      await this.ouvrirDiscussion();
      const vue = this.app.workspace.getLeavesOfType(VUE_DISCUSSION)[0]?.view;
      if (vue instanceof VueDiscussion) await vue.demander(q);
    }).open();
  }

  /** Ouvre (ou révèle) le panneau Discussion dans la barre latérale droite. */
  private async ouvrirDiscussion() {
    const existante = this.app.workspace.getLeavesOfType(VUE_DISCUSSION)[0];
    const leaf = existante ?? this.app.workspace.getRightLeaf(false);
    if (!leaf) return;
    if (!existante) await leaf.setViewState({ type: VUE_DISCUSSION, active: true });
    this.app.workspace.revealLeaf(leaf);
  }

  private vueActive(): EditorView | null {
    return this.cmDe(this.app.workspace.getActiveViewOfType(MarkdownView));
  }
  private vuesDe(chemin: string): EditorView[] {
    return this.app.workspace.getLeavesOfType('markdown')
      .map(l => l.view as MarkdownView).filter(v => v.file?.path === chemin)
      .map(v => this.cmDe(v)).filter((x): x is EditorView => !!x);
  }

  // ───────── branche explorateur : notes et dossiers depuis le volet de gauche ─────────

  /** Toutes les notes .md sous les fichiers/dossiers donnés (dossiers parcourus récursivement, doublons écartés). */
  private notesDe(fichiers: TAbstractFile[]): TFile[] {
    const notes: TFile[] = []; const vus = new Set<string>();
    const ajouter = (f: TAbstractFile) => {
      if (f instanceof TFile) { if (f.extension === 'md' && !vus.has(f.path)) { vus.add(f.path); notes.push(f); } }
      else if (f instanceof TFolder) for (const e of f.children) ajouter(e);
    };
    for (const f of fichiers) ajouter(f);
    return notes;
  }

  private menuExplorateur(menu: Menu, fichiers: TAbstractFile[]) {
    const notes = this.notesDe(fichiers);
    if (!notes.length) return;
    // Plans, portée cours : clic sur un dossier, ou sur un fichier plan SmartExplorerOBS (→ son dossier).
    const estNotrePlan = (f: TAbstractFile) => f instanceof TFile && this.app.metadataCache.getFileCache(f)?.frontmatter?.genere_par === 'magna-tabula';
    const dossierCours = (fichiers.find(f => f instanceof TFolder) as TFolder | undefined)
      ?? (fichiers.find(estNotrePlan) as TFile | undefined)?.parent ?? null;
    // Atlas : entrée au même niveau que SmartExplorerOBS dans le menu (choix de l'utilisateur, 18.10), pas dans le sous-menu.
    if (dossierCours)
      menu.addItem(i => i.setTitle('Atlas — construire / densifier le second cerveau').setIcon('brain').onClick(() => this.atlasCours(dossierCours)));
    menu.addItem(item => {
      item.setTitle('SmartExplorerOBS').setIcon('sparkles');
      // setSubmenu existe depuis Obsidian 1.1 mais n'est pas dans les typings publics ; repli en liste plate sinon.
      const sous: Menu | null = (item as any).setSubmenu?.() ?? null;
      const cible = sous ?? menu;
      const prefixe = sous ? '' : 'SmartExplorerOBS : ';
      // Les deux entrées Plan sont collées, dans l'ordre d'usage : d'abord le fichier plan du cours, ensuite la mise en correspondance des notes.
      if (dossierCours && optionActive(this.reglages, 'plans'))
        cible.addItem(i => i.setTitle(prefixe + 'Plan du cours — créer / mettre à jour le fichier _Tabula (à faire d\'abord)').setIcon('list-tree').onClick(() => this.planCours(dossierCours)));
      if (optionActive(this.reglages, 'plans'))
        for (const e of OPTIONS.find(o => o.id === 'plans')!.menu(this.reglages))
          cible.addItem(i => i.setTitle(prefixe + e.titre).setIcon('list-tree')
            .onClick(() => this.lancerLot('plans', notes, (e.params ?? {}) as { profil?: ProfilResume; consigne?: string })));
      // Synthèse : sur UNE note (pas un dossier, pas un fichier plan) → crée « Synthèse - <note> » à côté, après validation.
      const noteSeule = fichiers.length === 1 && fichiers[0] instanceof TFile && notes.length === 1 && !estNotrePlan(fichiers[0]) ? notes[0] : null;
      if (noteSeule && !noteSeule.basename.startsWith(String(CHARTE.synthese?.prefixe_fichier ?? 'Synthèse - ')))
        cible.addItem(i => i.setTitle(prefixe + 'Synthèse — créer la note de synthèse').setIcon('book-open').onClick(() => this.synthese(noteSeule)));
      for (const option of OPTIONS) {
        if (option.id === 'plans' || !optionActive(this.reglages, option.id)) continue;   // plans déjà placé plus haut, collé à « Plan du cours »
        for (const e of option.menu(this.reglages))
          cible.addItem(i => i.setTitle(prefixe + e.titre).setIcon(option.icone)
            .onClick(() => this.lancerLot(option.id, notes, (e.params ?? {}) as { profil?: ProfilResume; consigne?: string })));
      }
    });
  }

  // ───────── option Plans, portée cours : création puis mise à jour du fichier plan ─────────

  /** Fichier plan SmartExplorerOBS du cours d'une note : celui dont le dossier est l'ancêtre le plus proche de la note. */
  private async fichierPlanDe(cheminNote: string): Promise<{ chemin: string; contenu: string } | null> {
    let meilleur: TFile | null = null; let prof = -1;
    for (const f of this.app.vault.getMarkdownFiles()) {
      const fm = this.app.metadataCache.getFileCache(f)?.frontmatter;
      if (fm?.type !== 'plan' || fm?.genere_par !== 'magna-tabula') continue;
      const dossier = !f.parent || f.parent.isRoot() ? '' : f.parent.path;
      if (dossier && !cheminNote.startsWith(dossier + '/')) continue;
      if (dossier.length > prof) { prof = dossier.length; meilleur = f; }
    }
    return meilleur ? { chemin: meilleur.path, contenu: await this.app.vault.cachedRead(meilleur) } : null;
  }

  private async planCours(dossier: TFolder) {
    const run = this.journal.demarrer('plans', { note: dossier.path, portee: 'cours' });
    const auj = new Date().toISOString().slice(0, 10);
    // Lecture du cours : notre fichier plan d'un côté, les notes (dont plans « étrangers » du prof, sources) de l'autre.
    let notrePlan: TFile | null = null;
    const contenus: { chemin: string; contenu: string; planEtranger: boolean }[] = [];
    for (const n of this.notesDe([dossier])) {
      const fm = this.app.metadataCache.getFileCache(n)?.frontmatter;
      if (fm?.genere_par === 'magna-tabula' && fm?.type === 'plan') { notrePlan = n; continue; }
      contenus.push({ chemin: n.path, contenu: await this.app.vault.cachedRead(n), planEtranger: fm?.type === 'plan' });
    }
    // Sources, par ordre de fiabilité : plan existant du prof, puis titres numérotés, puis titres répétés (provisoires).
    const t = entreesDepuisTitres(contenus.filter(c => !c.planEtranger).flatMap(c => extraireDiapos(c.contenu)));
    const sources: Source[] = [];
    const etrangers = contenus.filter(c => c.planEtranger);
    if (etrangers.length) sources.push({ nom: 'fichier(s) plan existant(s)', entrees: etrangers.flatMap(e => entreesDepuisListe(e.contenu)) });
    sources.push({ nom: 'titres numérotés des diapos', entrees: t.numerotees, provisoires: t.repetees });
    const vu = new Map<string, string>();
    for (const s of sources) for (const e of s.entrees) if (!vu.has(e.numero)) vu.set(e.numero, e.titre);
    const detectees = [...vu.entries()].map(([numero, titre]) => ({ numero, titre }));

    if (!notrePlan) {
      const plan = construirePlan(dossier.name, sources, auj);
      scannerCouverture(plan, contenus);
      run.noter('info', 'plans', 'proposition_creation', { entrees: plan.entrees.length, notes: contenus.length });
      if (!plan.entrees.length) { new Notice(`SmartExplorerOBS : aucune entrée de plan détectée dans « ${dossier.name} ».`); run.finir({ statut: 'aucune' }); return; }
      const lignes = plan.entrees.map(e => `${e.id} · ${e.numero ? e.numero + '. ' : ''}${e.titre}${e.etat === 'provisoire' ? '  (provisoire)' : ''}`);
      const ok = await new Promise<boolean>(res => new ModalConfirme(this.app,
        `Créer le fichier plan de « ${dossier.name} » ?`, lignes,
        'Les entrées provisoires viennent de titres répétés, pas d\'une numérotation : vérifie-les dans le fichier. Rien d\'autre n\'est modifié.',
        'Créer le fichier plan', res).open());
      if (!ok) { run.noter('info', 'plans', 'creation_refusee', {}); run.finir({ statut: 'annule' }); return; }
      const chemin = `${dossier.path}/${nomFichierPlan(dossier.name)}`;
      await this.app.vault.create(chemin, serialiserPlan(plan));
      run.noter('info', 'plans', 'fichier_cree', { chemin, entrees: plan.entrees.length });
      run.finir({ statut: 'cree' });
      new Notice(`Fichier plan créé : ${chemin}`, 8000);
    } else {
      const plan = analyserPlan(await this.app.vault.cachedRead(notrePlan));
      if (!plan) { new Notice(`SmartExplorerOBS : fichier plan illisible — ${notrePlan.path}`); run.finir({ statut: 'echec' }); return; }
      const chg = comparer(plan, detectees, auj);
      scannerCouverture(plan, contenus);
      const mappees = plan.entrees.filter(e => e.etat === 'mappé').length;
      plan.historique.push(`${auj} : mise à jour — ${chg.ajoutees.length} ajoutée(s), ${chg.retirees.length} retirée(s), ${chg.reformulees.length} alias ; couverture : ${mappees}/${plan.entrees.length} mappée(s) sur ${contenus.length} note(s).`);
      run.noter('info', 'plans', 'proposition_maj', { ajoutees: chg.ajoutees.length, retirees: chg.retirees.length, alias: chg.reformulees.length, mappees });
      const lignes = [
        ...chg.ajoutees.map(x => `+ ${x}`),
        ...chg.retirees.map(x => `− ${x} (marquée retirée, jamais effacée)`),
        ...chg.reformulees.map(x => `≈ ${x}`),
        `Couverture reconstruite : ${mappees}/${plan.entrees.length} entrée(s) mappée(s).`,
      ];
      const ok = await new Promise<boolean>(res => new ModalConfirme(this.app,
        `Mettre à jour le plan de « ${dossier.name} » ?`, lignes, 'Seul le fichier plan est réécrit ; les notes ne bougent pas.', 'Mettre à jour', res).open());
      if (!ok) { run.noter('info', 'plans', 'maj_refusee', {}); run.finir({ statut: 'annule' }); return; }
      await this.app.vault.modify(notrePlan, serialiserPlan(plan));
      run.noter('info', 'plans', 'fichier_maj', { chemin: notrePlan.path });
      run.finir({ statut: 'maj' });
      new Notice(`Plan mis à jour : ${notrePlan.path}`, 8000);
    }
  }

  private async lancerLot(action: Carte['action'], notes: TFile[], params: { profil?: ProfilResume; consigne?: string }) {
    const option = this.moteur.option(action); if (!option) return;
    let consigne = params.consigne;
    if (option.demandeConsigne && !consigne) {
      consigne = (await new Promise<string | null>(res => new ModalTexte(this.app, 'Prompt libre',
        notes.length > 1 ? 'Ta consigne, appliquée à chacune des notes du lot' : 'Ta consigne pour cette note', res).open())) ?? undefined;
      if (!consigne) return;
    }
    // Plan du lot : on lit chaque note pour compter ; celles qui ont déjà des cartes ou sont vides sont sautées.
    const plan: { note: TFile; mots: number }[] = []; let sautees = 0;
    for (const n of notes) {
      if (this.moteur.store[n.path]?.length) { sautees++; continue; }
      const mots = compterMots(await this.app.vault.cachedRead(n));
      if (mots) plan.push({ note: n, mots }); else sautees++;
    }
    if (!plan.length) { new Notice('SmartExplorerOBS : rien à traiter (notes vides ou cartes déjà en attente).'); return; }
    const titreEntree = option.menu(this.reglages).find(e => (e.params as any)?.profil?.nom === params.profil?.nom)?.titre ?? option.titre;
    if (plan.length > 1) {
      const blocs = plan.reduce((s, p) => s + Math.max(1, Math.ceil(p.mots / this.reglages.tailleMax)), 0);
      const ok = await new Promise<boolean>(res => new ModalLot(this.app, titreEntree, plan.length, plan.reduce((s, p) => s + p.mots, 0), blocs, sautees, res).open());
      if (!ok) return;
    }
    await this.executerLot(action, plan, { profil: params.profil, consigne }, sautees);
  }

  private async executerLot(action: Carte['action'], plan: { note: TFile }[], opts: { profil?: ProfilResume; consigne?: string }, sautees: number) {
    const lot = `lot-${Date.now().toString(36)}`;
    if (plan.length > 1) new Notice(`SmartExplorerOBS — lot lancé : ${plan.length} notes.`);
    let faites = 0; const refus: string[] = [];
    for (const { note } of plan) {
      const r = await this.moteur.lancerSurTexte(note.path, await this.app.vault.cachedRead(note), action, { ...opts, lot });
      if (r.ok) faites++; else refus.push(`${note.basename} : ${r.refus}`);
    }
    let msg = plan.length > 1 ? `SmartExplorerOBS — lot terminé : ${faites}/${plan.length} notes traitées.` : (faites ? 'SmartExplorerOBS : cartes prêtes — ouvre la note pour valider.' : '');
    if (sautees) msg += ` ${sautees} sautée(s) (cartes en attente ou note vide).`;
    if (refus.length) msg += ` Refus — ${refus.slice(0, 3).join(' ; ')}${refus.length > 3 ? '…' : ''}`;
    if (msg) new Notice(msg, 10000);
  }

  // ───────── option Atlas : second cerveau par thèmes (Programme 3 « Synapse » intégré) ─────────
  private async atlasCours(dossier: TFolder) {
    const A = CHARTE.atlas; const ad = () => this.app.vault.adapter;
    const auj = new Date().toISOString().slice(0, 10);
    const run = this.journal.demarrer('atlas', { note: dossier.path, portee: 'cours' });
    try {
      // 1. Inventaire : notes du cours (hors plans et synthèses), plan _Tabula, concepts [[ ]], état de l'Atlas.
      const notes: { fichier: TFile; contenu: string }[] = [];
      let plan: ReturnType<typeof analyserPlan> = null;
      for (const n of this.notesDe([dossier])) {
        const fm = this.app.metadataCache.getFileCache(n)?.frontmatter;
        if (fm?.genere_par === 'magna-tabula' && fm?.type === 'plan') { plan = analyserPlan(await this.app.vault.cachedRead(n)); continue; }
        if (fm?.type === 'plan' || fm?.type === 'synthese') continue;
        notes.push({ fichier: n, contenu: await this.app.vault.cachedRead(n) });
      }
      if (!notes.length) { new Notice('Atlas : aucune note de cours dans ce dossier.'); run.finir({ statut: 'aucune' }); return; }
      let etat: any = {};
      try { if (await ad().exists(A.etat)) etat = JSON.parse(await ad().read(A.etat)); } catch { etat = {}; }
      const aTraiter = notes.filter(n => etat?.notes?.[n.fichier.path]?.mtime !== n.fichier.stat.mtime);
      const concepts = new Set<string>();
      for (const n of notes) for (const m of n.contenu.matchAll(/(?<!!)\[\[([^\]|#\n]+)/g)) {
        const c = m[1].trim(); if (c && !c.endsWith('(formule)') && !c.startsWith('Synthèse')) concepts.add(c);
      }
      const fichesExistantes = new Map<string, TFile>(); const themesExistants: string[] = [];
      for (const f of this.app.vault.getMarkdownFiles()) {
        if (f.path.startsWith(A.concepts + '/')) {
          if (!f.basename.endsWith('(formule)')) fichesExistantes.set(f.basename.toLowerCase(), f);
          for (const a of parseFrontMatterAliases(this.app.metadataCache.getFileCache(f)?.frontmatter ?? null) ?? []) fichesExistantes.set(String(a).toLowerCase(), f);
        } else if (f.path.startsWith(A.themes + '/')) themesExistants.push(f.basename);
      }
      run.noter('info', 'atlas', 'inventaire', { notes: notes.length, a_traiter: aTraiter.length, concepts: concepts.size, plan: !!plan });
      if (!aTraiter.length) { new Notice('Atlas : tout est déjà à jour pour ce cours.'); run.finir({ statut: 'a_jour' }); return; }
      // 2. Aperçu avant tout appel.
      const okApercu = await new Promise<boolean>(res => new ModalConfirme(this.app, `Construire l'Atlas pour « ${dossier.name} » ?`, [
        `${notes.length} note(s) de cours, dont ${aTraiter.length} à traiter (le reste est déjà dans l'Atlas)`,
        `${concepts.size} concept(s) [[ ]] relevés · plan ${plan ? `trouvé (${plan.entrees.length} entrées)` : 'absent — les thèmes viendront des titres des notes'}`,
        `Appels IA : 1 cartographe (Sonnet) + ${aTraiter.length} extracteur(s) (Haiku, ${A.parallelisme ?? 4} en parallèle)`,
      ], 'Rien n\'est écrit sans tes validations : la carte des thèmes d\'abord, puis les fiches, bloc par bloc. Les notes de cours ne sont jamais modifiées.', 'Lancer', res).open());
      if (!okApercu) { run.finir({ statut: 'annule' }); return; }
      // 3. Cartographe : thèmes dérivés des plans et des titres uniquement, contrôlés puis validés.
      const ia: ContexteIA = { ...this.ia, noter: run.noter };
      const titresNotes = notes.flatMap(n => [...n.contenu.matchAll(/^#{1,3} (?!Diapo \d)([^\n]{3,80})$/gm)].map(m => m[1].trim()).filter(t => !/\(Slide \d+\)$/.test(t))).slice(0, 150);
      const sourcesValides = [...(plan?.entrees.map(e => e.titre) ?? []), ...titresNotes, ...notes.map(n => n.fichier.basename)];
      const rc = await appelerAgent<{ themes: Theme[] }>(ia, 'cartographe',
        `THÈMES EXISTANTS DE L'ATLAS :\n${themesExistants.join('\n') || '—'}\n\nPLANS ET TITRES DU COURS :\n${[...(plan?.entrees.map(e => `${e.numero}. ${e.titre}`) ?? []), ...titresNotes].join('\n')}\n\nCONCEPTS DU COURS ([[ ]] relevés) :\n${[...concepts].join('\n') || '—'}`,
        undefined, 1);
      const ct = controlerThemes(rc.res.themes ?? [], sourcesValides, [...concepts]);
      run.noter('info', 'atlas', 'themes', { proposes: (rc.res.themes ?? []).length, retenus: ct.retenus.length, rejets: ct.rejets.length });
      if (!ct.retenus.length) { new Notice('Atlas : aucun thème valable proposé. ' + (ct.rejets[0] ?? '')); run.finir({ statut: 'echec' }); return; }
      const okThemes = await new Promise<boolean>(res => new ModalConfirme(this.app, 'Carte des thèmes — à valider avant tout remplissage', [
        ...ct.retenus.map(t => `${t.rattache_a ? `(rattaché à ${t.rattache_a}) ` : ''}${t.nom}\n    sources : ${t.sources.join(' ; ')}\n    concepts : ${t.concepts.join(', ') || '—'}`),
        ...ct.rejets.map(r => `✗ rejeté : ${r}`),
      ], 'Un thème ne vient que des plans et des titres ; sans source citée, il est rejeté.', 'Valider la carte des thèmes', res).open());
      if (!okThemes) { run.noter('info', 'atlas', 'themes_refuses', {}); run.finir({ statut: 'annule' }); return; }
      const themeDe = new Map<string, string>();
      for (const t of ct.retenus) for (const c of t.concepts) if (!themeDe.has(c)) themeDe.set(c, t.rattache_a ?? t.nom);
      const conceptsValides = [...themeDe.keys()];
      // 4-5. Extracteurs (copistes) en parallèle + contrôle « passage recopié de la note ».
      new Notice(`Atlas : extraction sur ${aTraiter.length} note(s)…`, 8000);
      const file = limiteur(A.parallelisme ?? 4);
      const rejets: string[] = [...ct.rejets];
      const parConcept = new Map<string, { e: Extrait; source: string }[]>();
      await Promise.all(aTraiter.map(n => file(async () => {
        try {
          const re = await appelerAgent<{ extraits: Extrait[] }>(ia, 'extracteur',
            `CONCEPTS CIBLES :\n${conceptsValides.join('\n')}\n\nNOTE DE SÉANCE :\n${n.contenu}`, undefined, 1);
          const ce = controlerExtraits(n.contenu, re.res.extraits ?? [], conceptsValides);
          rejets.push(...ce.rejets);
          for (const e of ce.retenus) { const l = parConcept.get(e.concept) ?? []; l.push({ e, source: n.fichier.basename }); parConcept.set(e.concept, l); }
        } catch (err: any) { rejets.push(`${n.fichier.basename} : ${String(err?.message ?? err)}`); }
      })));
      // Propositions par fiche (anti-doublon rubrique+source ; formules = fiche intégrée, jamais de copie).
      interface Bloc { cle: string; texte: string; label: string; }
      interface Prop { nom: string; fichier: TFile | null; theme: string; bandes: string[]; blocs: Bloc[]; fichesFormule: { chemin: string; contenu: string }[]; }
      const RUB: Record<string, string> = A.rubriques ?? {};
      const props: Prop[] = [];
      for (const [concept, lst] of parConcept) {
        const fichier = fichesExistantes.get(concept.toLowerCase()) ?? null;
        const deja = fichier ? blocsExistants(await this.app.vault.cachedRead(fichier)) : new Set<string>();
        const bandes: string[] = []; const blocs: Bloc[] = []; const ff: Prop['fichesFormule'] = [];
        for (const { e, source } of lst) {
          if (e.type === 'formule') {
            const latex = latexDe(e.passage);
            if (latex) {
              if (!bandes.includes(bandeFormule(concept))) bandes.push(bandeFormule(concept));
              const cheminF = `${A.concepts}/${nomFiche(concept)}.md`;
              if (!this.app.vault.getAbstractFileByPath(cheminF) && !ff.some(x => x.chemin === cheminF))
                ff.push({ chemin: cheminF, contenu: ficheFormuleAtlas(concept, latex, e.variables, source, auj) });
              continue;
            }
          }
          const rub = RUB[e.type] ?? 'Formule';
          const cle = `${rub}|${source}`;
          if (deja.has(cle) || blocs.some(b => b.cle === cle)) continue;
          blocs.push({ cle, texte: blocAtlas(e.type, rub, source, e.passage + (e.variables ? '\n' + e.variables : ''), source, auj), label: `${rub} — ${source} · ${e.passage.slice(0, 70).replace(/\n/g, ' ')}…` });
        }
        if (bandes.length || blocs.length) props.push({ nom: concept, fichier, theme: themeDe.get(concept)!, bandes, blocs, fichesFormule: ff });
      }
      // Stubs : concept validé, mentionné dans le cours, sans fiche et sans extrait.
      for (const c of conceptsValides) if (!parConcept.has(c) && !fichesExistantes.has(c.toLowerCase())) {
        const vuDans = notes.filter(n => n.contenu.includes(`[[${c}`)).map(n => n.fichier.basename);
        if (!vuDans.length) continue;
        props.push({ nom: c, fichier: null, theme: themeDe.get(c)!, bandes: [], fichesFormule: [], blocs: [{
          cle: `stub|${vuDans[0]}`,
          texte: blocAtlas('stub', 'Fiche stub — concept mentionné, pas encore défini dans les cours', vuDans[0], `Vu dans : ${vuDans.map(v => `[[${v}]]`).join(', ')}.\nLa fiche sera complétée quand un cours définira le concept.`, vuDans[0], auj),
          label: `Stub — vu dans ${vuDans.join(', ')}`,
        }] });
      }
      const majEtat = async () => {
        etat.notes ??= {};
        for (const n of aTraiter) etat.notes[n.fichier.path] = { mtime: n.fichier.stat.mtime, date: auj };
        if (!(await ad().exists(A.racine))) await ad().mkdir(A.racine);
        await ad().write(A.etat, JSON.stringify(etat, null, 1));
      };
      if (!props.length) {
        await majEtat();
        new Notice(`Atlas : rien de nouveau à écrire (${rejets.length} rejet(s) au contrôle).`); run.finir({ statut: 'rien' }); return;
      }
      // 6. Validation bloc par bloc.
      const choix = await new Promise<Map<string, boolean> | null>(res => new ModalAtlas(this.app,
        props.map(p => ({ titre: `${p.fichier ? 'Compléter' : 'Créer'} [[${p.nom}]] · thème ${p.theme}${p.bandes.length ? ' · + formule intégrée' : ''}`, nom: p.nom, blocs: p.blocs.map(b => ({ cle: b.cle, label: b.label })) })),
        rejets, res).open());
      if (!choix) { run.noter('info', 'atlas', 'validation_refusee', {}); run.finir({ statut: 'annule' }); return; }
      // 7. Écriture : dossiers, fiches formule, fiches concept (zone de l'utilisateur contrôlée), thèmes, HUB, état.
      for (const d of [A.racine, A.themes, A.concepts]) if (!this.app.vault.getAbstractFileByPath(d)) await this.app.vault.createFolder(d).catch(() => {});
      let crees = 0, completees = 0, surs = 0;
      for (const p of props) {
        const blocsGardes = p.blocs.filter(b => choix.get(`${p.nom}|${b.cle}`) !== false).map(b => b.texte);
        if (!blocsGardes.length && !p.bandes.length) continue;
        for (const f of p.fichesFormule) if (!this.app.vault.getAbstractFileByPath(f.chemin)) await this.app.vault.create(f.chemin, f.contenu).catch(() => {});
        if (p.fichier) {
          const avant = await this.app.vault.cachedRead(p.fichier);
          const apres = ajouterAFiche(avant, p.bandes, blocsGardes);
          if (!apres) { surs++; run.noter('warn', 'atlas', 'zone_non_sure', { fiche: p.fichier.path }); continue; }
          await this.app.vault.modify(p.fichier, apres); completees++;
        } else {
          await this.app.vault.create(`${A.concepts}/${p.nom}.md`, creerFicheConcept(p.nom, dossier.name, p.theme, [], p.bandes, blocsGardes)).catch(() => { surs++; });
          crees++;
        }
      }
      for (const t of ct.retenus) {
        if (t.rattache_a || themesExistants.includes(t.nom)) continue;
        await this.app.vault.create(`${A.themes}/${t.nom}.md`, creerFicheTheme(t.nom, dossier.name, t.concepts, auj)).catch(() => {});
      }
      const hub = this.app.vault.getAbstractFileByPath(A.hub);
      const listeThemes = this.app.vault.getMarkdownFiles().filter(f => f.path.startsWith(A.themes + '/')).map(f => ({ nom: f.basename, concepts: ct.retenus.find(t => t.nom === f.basename)?.concepts.length ?? 0 }));
      if (!hub) await this.app.vault.create(A.hub, contenuHub(listeThemes, auj)).catch(() => {});
      else if (hub instanceof TFile) {
        const maj = ajouterAFiche(await this.app.vault.cachedRead(hub), [], [`> [!info]- Thèmes — mis à jour le ${auj}\n${listeThemes.map(t => `> - [[${t.nom}]]`).join('\n')}`]);
        if (maj) await this.app.vault.modify(hub, maj);
      }
      await majEtat();
      run.noter('info', 'atlas', 'ecrit', { crees, completees, non_sures: surs, rejets: rejets.length });
      run.finir({ statut: 'ok' });
      new Notice(`Atlas : ${crees} fiche(s) créée(s), ${completees} complétée(s)${surs ? `, ${surs} refusée(s) (zone non sûre)` : ''}${rejets.length ? `, ${rejets.length} rejet(s) au contrôle` : ''}.`, 10000);
    } catch (e: any) {
      run.noter('error', 'atlas', 'echec', { motif: String(e?.message ?? e) });
      run.finir({ statut: 'echec' });
      new Notice('Atlas : ' + (e?.message ?? e), 10000);
    }
  }

  // ───────── option Synthèse : note « Synthèse - <note> » créée à côté du cours, validée avant écriture ─────────
  /** Envoie tout le contenu du bloc « Mes notes » situé à `pos` à l'option Corriger, en une seule carte. */
  private corrigerMesNotes(v: EditorView, pos: number) {
    const doc = v.state.doc, n = doc.lineAt(Math.min(Math.max(pos, 0), doc.length)).number;
    const lignes: string[] = []; for (let i = 1; i <= doc.lines; i++) lignes.push(doc.line(i).text);
    // La position d'un bloc rendu est celle de son titre : on cherche depuis la ligne trouvée, puis depuis la suivante.
    const b = blocMesNotes(lignes, n - 1) ?? blocMesNotes(lignes, n);
    if (!b) { new Notice('SmartExplorerOBS : pas de texte à corriger dans ce bloc « Mes notes ».'); return; }
    void this.moteur.lancer(v, 'correction', { plage: { from: doc.line(b.debut + 1).from, to: doc.line(b.fin + 1).to }, unBloc: true });
  }

  /** Cours d'une note : sa propriété « cours », sinon le dossier de premier niveau où elle se trouve. */
  private coursDe(f: TFile): string | null {
    const v = this.app.metadataCache.getFileCache(f)?.frontmatter?.cours;
    const t = typeof v === 'string' ? v.trim().replace(/^\[\[|\]\]$/g, '').split('|')[0].replace(/ - HUB$/, '').trim() : '';
    return t || (f.path.includes('/') ? f.path.split('/')[0] : null);
  }

  /** Document de règles du cours d'une note : la note à la racine du dossier du cours dont le nom commence par « Règles ».
   *  creer = true : le crée depuis le modèle s'il n'existe pas, et l'ouvre. */
  private async reglesCours(note: TFile, creer: boolean): Promise<TFile | null> {
    const cours = this.coursDe(note);
    if (!cours) { if (creer) new Notice('SmartExplorerOBS : cette note n\'appartient à aucun cours.'); return null; }
    const prefixe = cle(String(CHARTE.guide?.prefixe_regles ?? 'Règles'));
    const dossier = this.app.vault.getAbstractFileByPath(cours);
    let regles = dossier instanceof TFolder
      ? (dossier.children.find(c => c instanceof TFile && c.extension === 'md' && cle(c.basename).startsWith(prefixe)) as TFile | undefined) ?? null : null;
    if (!regles && creer) {
      if (!(dossier instanceof TFolder)) { new Notice(`SmartExplorerOBS : pas de dossier « ${cours} » à la racine du coffre.`); return null; }
      regles = await this.app.vault.create(`${cours}/Règles — ${cours}.md`, modeleRegles(cours));
    }
    if (regles && creer) await this.app.workspace.getLeaf(false).openFile(regles);
    return regles;
  }

  /** Message du guide pour une note d'exercice : cours, chapitres, règles, notes de cours choisies, exercice (sans guide).
   *  Aussi utilisé par le banc d'essai, pour que chaque modèle reçoive exactement le même message. */
  async preparerGuide(note: TFile): Promise<{ refus: string } | { cours: string; message: string; noms: string[]; chapitres: string[]; ecartees: string[]; regles: TFile | null; exercice: string }> {
    const C = CHARTE.guide ?? {};
    const cours = this.coursDe(note);
    if (!cours) return { refus: 'cette note n\'appartient à aucun cours (propriété « cours » ou dossier du cours).' };
    const exercice = sansGuide(await this.app.vault.cachedRead(note));
    if (exercice.length > (C.max_caracteres_exercice ?? 60000)) return { refus: 'note d\'exercice trop longue pour un guide en un morceau.' };
    const props = (f: TFile) => (this.app.metadataCache.getFileCache(f)?.frontmatter ?? {}) as Record<string, unknown>;
    const texteProp = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : null);
    // Notes du cours : les notes « cours » ; si aucune n'est taguée, toutes sauf exercices, squelettes et notes générées.
    const duCours = this.app.vault.getMarkdownFiles().filter(f => f.path !== note.path && this.coursDe(f) === cours
      && !['carte-moodle', 'plan-cours', 'regles-cours', 'synthese', 'plan'].includes(String(props(f).type)));
    let sources = duCours.filter(f => tagNature(props(f).nature) === 'cours');
    if (!sources.length) sources = duCours.filter(f => !['exercice', 'squelette', 'quiz'].includes(String(tagNature(props(f).nature))));
    // Chapitres : parties de « Plan — <cours> », sinon sections de « Moodle — <cours> » sans leur date.
    const generee = (type: string) => this.app.vault.getMarkdownFiles().find(f => props(f).type === type && this.coursDe(f) === cours) ?? null;
    const noteStructure = generee('plan-cours') ?? generee('carte-moodle');
    const titres = noteStructure ? (this.app.metadataCache.getFileCache(noteStructure)?.headings ?? []).map(h => ({ titre: h.heading, niveau: h.level, ligne: h.position.start.line })) : [];
    const chapitres = [...new Set(sectionsDepuisNote(titres, []).map(x => sansDate(x.titre)))];
    const regles = await this.reglesCours(note, false);
    const texteRegles = regles ? (await this.app.vault.cachedRead(regles)).slice(0, C.max_caracteres_regles ?? 20000) : '';
    const lues = await Promise.all(sources.map(async f => ({ nom: f.basename, texte: await this.app.vault.cachedRead(f), theme: texteProp(props(f).theme) })));
    const { envoyees, ecartees } = choisirNotes(lues, texteProp(props(note).theme) ?? texteProp(props(note).chapitre), C.max_caracteres_cours ?? 150000);
    if (!envoyees.length) return { refus: `aucune note de cours trouvée pour « ${cours} » — le guide a besoin des cours.` };
    const message = messageGuide({ cours, chapitres, texteRegles, notes: envoyees, titreExercice: note.basename, exercice });
    return { cours, message, noms: envoyees.map(n => n.nom), chapitres, ecartees, regles, exercice };
  }

  /** Guide de résolution : un appel à l'agent guide, contrôle des sources, aperçu, puis pose en bas de la note d'exercice. */
  private async guide(note: TFile) {
    const run = this.journal.demarrer('guide', { note: note.path });
    try {
      const p = await this.preparerGuide(note);
      if ('refus' in p) { new Notice('SmartExplorerOBS : ' + p.refus, 10000); run.finir({ statut: 'refus' }); return; }
      const { message, noms, chapitres, ecartees, regles } = p;
      new Notice(`Guide de « ${note.basename} » en cours… (${noms.length} note${noms.length > 1 ? 's' : ''} de cours lue${noms.length > 1 ? 's' : ''})`, 8000);
      const ia: ContexteIA = { ...this.ia, noter: run.noter };
      const r = await appelerAgent<GuideIA>(ia, 'guide', message, x => controlerGuide(x, noms, chapitres), 1);
      const ecart = controlerGuide(r.res, noms, chapitres);
      nettoyerGuide(r.res, noms, chapitres);
      const date = new Date().toLocaleDateString('fr-CH', { day: '2-digit', month: '2-digit', year: 'numeric' });
      const bloc = rendreGuide(r.res, noms, date);
      run.noter('info', 'guide', 'proposition', { notes_cours: noms.length, ecartees: ecartees.length, regles: !!regles, etapes: r.res.exercices.reduce((t, x) => t + x.etapes.length, 0), essais: r.essais });
      const apercu = [
        `Cours lus : ${noms.join(', ')}` + (ecartees.length ? ` — non lus faute de place : ${ecartees.join(', ')}` : ''),
        regles ? `Règles lues : ${regles.basename}` : 'Aucun document de règles pour ce cours (commande « Règles du cours — créer »).',
        ...(ecart ? [`⚠ Écart corrigé : ${ecart.motif}`] : []),
        '────────────────────────', bloc,
      ];
      const ok = await new Promise<boolean>(res => new ModalConfirme(this.app, `Poser le guide dans « ${note.basename} » ?`, apercu,
        'Le guide est posé en bas de la note, entre deux marques ; l\'énoncé n\'est pas touché. L\'en-tête reçoit demande, domaine, chapitre et le tag exercice.',
        'Poser le guide', res).open());
      if (!ok) { run.noter('info', 'guide', 'refuse', {}); run.finir({ statut: 'annule' }); return; }
      await this.app.vault.process(note, actuel => poserGuide(actuel, bloc));
      await this.app.fileManager.processFrontMatter(note, fm => {
        fm.nature = 'exercice'; fm.demande = r.res.demande.replace(/\s+/g, ' ').trim();
        if (r.res.domaine.trim()) fm.domaine = r.res.domaine.trim();
        if (r.res.chapitre.trim()) { fm.chapitre = r.res.chapitre.trim(); if (!fm.theme) fm.theme = r.res.chapitre.trim(); }
      });
      run.noter('info', 'guide', 'pose', {}); run.finir({ statut: 'ok' });
      new Notice('Guide de résolution posé en bas de la note.', 6000);
    } catch (e: any) {
      run.noter('error', 'guide', 'echec', { motif: String(e?.message ?? e) }); run.finir({ statut: 'echec' });
      new Notice('Guide : ' + (e?.message ?? e), 10000);
    }
  }

  private async synthese(note: TFile) {
    const C = CHARTE.synthese ?? {};
    const run = this.journal.demarrer('synthese', { note: note.path });
    const texte = await this.app.vault.cachedRead(note);
    if (texte.length > (C.taille_max_caracteres ?? 100000)) {
      new Notice('SmartExplorerOBS : note trop longue pour une synthèse en un morceau.'); run.finir({ statut: 'refus' }); return;
    }
    new Notice(`Synthèse de « ${note.basename} » en cours…`, 8000);
    try {
      // Maths, liens et intégrations restent visibles (sauf_actions) : la synthèse doit les reprendre tels quels.
      const p = proteger(texte, true, 1, 'synthese');
      const ia: ContexteIA = { ...this.ia, noter: run.noter };
      const r = await appelerAgent<{ synthese: string }>(ia, 'synthese',
        `NOTE DE COURS : ${note.basename}\n\nTEXTE :\n${p.texte}`,
        x => controlerSynthese(p.texte, x.synthese), 1,
        { pct: String(C.longueur_pct ?? 30), mots_source: String(compterMots(p.texte)) });
      const date = new Date().toISOString().slice(0, 10);
      const contenu = assemblerSynthese(note.basename, note.path, r.res.synthese, date);
      const chemin = `${!note.parent || note.parent.isRoot() ? '' : note.parent.path + '/'}${C.prefixe_fichier ?? 'Synthèse - '}${note.basename}.md`;
      const existant = this.app.vault.getAbstractFileByPath(chemin);
      run.noter('info', 'synthese', 'proposition', { mots_source: compterMots(p.texte), mots_synthese: compterMots(r.res.synthese), existante: !!existant, essais: r.essais });
      const apercu = [
        `${compterMots(r.res.synthese)} mots (cours : ${compterMots(p.texte)})`,
        ...(r.motif ? [`⚠ Écart persistant : ${r.motif}`] : []),
        '────────────────────────',
        contenu,
      ];
      const ok = await new Promise<boolean>(res => new ModalConfirme(this.app,
        `${existant ? 'Remplacer' : 'Créer'} « ${C.prefixe_fichier ?? 'Synthèse - '}${note.basename} » ?`, apercu,
        'La note de cours n\'est pas touchée : la synthèse est un nouveau fichier à côté d\'elle.',
        existant ? 'Remplacer la synthèse' : 'Créer la synthèse', res).open());
      if (!ok) { run.noter('info', 'synthese', 'refusee', {}); run.finir({ statut: 'annule' }); return; }
      if (existant instanceof TFile) await this.app.vault.modify(existant, contenu);
      else await this.app.vault.create(chemin, contenu);
      run.noter('info', 'synthese', existant ? 'remplacee' : 'creee', { chemin });
      run.finir({ statut: 'ok' });
      new Notice(`Synthèse ${existant ? 'remplacée' : 'créée'} : ${chemin}`, 8000);
    } catch (e: any) {
      run.noter('error', 'synthese', 'echec', { motif: String(e?.message ?? e) });
      run.finir({ statut: 'echec' });
      new Notice('Synthèse : ' + (e?.message ?? e), 10000);
    }
  }

  private menu(view: EditorView, evt: MouseEvent) {
    const m = new Menu();
    // Menu construit depuis le registre des options, filtré par leurs interrupteurs.
    for (const option of OPTIONS) {
      if (!optionActive(this.reglages, option.id)) continue;
      if (option.id === 'prompt_libre') m.addSeparator();
      for (const e of option.menu(this.reglages))
        m.addItem(i => i.setTitle(e.titre).setIcon(option.icone).onClick(() => this.lancerOption(view, option.id, e.params ?? {})));
    }
    m.showAtMouseEvent(evt);
  }
}

/** Forme de comparaison d'un nom : sans accents ni casse, espaces tassés. */
const cle = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();

class ModalTexte extends Modal {
  private valeur = '';
  private rendu = false;
  constructor(app: App, private titre: string, private indication: string, private fin: (v: string | null) => void) { super(app); }
  onOpen() {
    this.titleEl.setText(this.titre);
    const zone = this.contentEl.createEl('textarea', { cls: 'mtb-modal-texte', attr: { placeholder: this.indication, rows: '4' } });
    zone.addEventListener('input', () => this.valeur = zone.value);
    zone.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); this.valider(); } });
    new Setting(this.contentEl).addButton(b => b.setButtonText('Envoyer').setCta().onClick(() => this.valider()));
    setTimeout(() => zone.focus(), 10);
  }
  private valider() { this.rendu = true; this.fin(this.valeur.trim() || null); this.close(); }
  onClose() { if (!this.rendu) this.fin(null); this.contentEl.empty(); }
}

/** Validation Atlas : blocs à écrire, cases à cocher par bloc, groupés par fiche. Rend la carte des choix, ou null (annulé). */
class ModalAtlas extends Modal {
  private rendu = false;
  private choix = new Map<string, boolean>();
  constructor(app: App, private fiches: { titre: string; nom: string; blocs: { cle: string; label: string }[] }[], private rejets: string[], private fin: (c: Map<string, boolean> | null) => void) { super(app); }
  onOpen() {
    this.titleEl.setText(`Atlas — ${this.fiches.length} fiche(s) à écrire. Décoche ce que tu refuses.`);
    const zone = this.contentEl.createDiv({ cls: 'mtb-plan-liste' });
    for (const f of this.fiches) {
      zone.createEl('div', { cls: 'mtb-titre', text: f.titre });
      for (const b of f.blocs) {
        const cle = `${f.nom}|${b.cle}`;
        this.choix.set(cle, true);
        const lab = zone.createEl('label', { cls: 'mtb-element' });
        const cb = lab.createEl('input', { type: 'checkbox' }); cb.checked = true;
        cb.addEventListener('change', () => this.choix.set(cle, cb.checked));
        lab.createEl('span', { text: ' ' + b.label });
      }
    }
    if (this.rejets.length) {
      const d = this.contentEl.createEl('details');
      d.createEl('summary', { text: `${this.rejets.length} rejet(s) au contrôle (rien d'inventé ne passe)` });
      d.createEl('pre', { cls: 'mtb-plan-liste', text: this.rejets.join('\n') });
    }
    this.contentEl.createEl('p', { text: 'Les fiches concept sont créées ou complétées dans VAULT CONCEPTS/ (thèmes et HUB dans Atlas Synaptique/) ; ta zone en haut de chaque fiche reste intacte, les notes de cours ne sont pas touchées.' });
    new Setting(this.contentEl)
      .addButton(b => b.setButtonText('Écrire la sélection').setCta().onClick(() => { this.rendu = true; this.fin(this.choix); this.close(); }))
      .addButton(b => b.setButtonText('Annuler').onClick(() => { this.rendu = true; this.fin(null); this.close(); }));
  }
  onClose() { if (!this.rendu) this.fin(null); this.contentEl.empty(); }
}

/** Confirmation générique : titre, lignes, note de bas, bouton d'action. Utilisée par l'option Plans (portée cours). */
class ModalConfirme extends Modal {
  private rendu = false;
  constructor(app: App, private titre: string, private lignes: string[], private note: string, private bouton: string, private fin: (ok: boolean) => void) { super(app); }
  onOpen() {
    this.titleEl.setText(this.titre);
    const pre = this.contentEl.createEl('pre', { cls: 'mtb-plan-liste' });
    pre.setText(this.lignes.join('\n'));
    if (this.note) this.contentEl.createEl('p', { text: this.note });
    new Setting(this.contentEl)
      .addButton(b => b.setButtonText(this.bouton).setCta().onClick(() => { this.rendu = true; this.fin(true); this.close(); }))
      .addButton(b => b.setButtonText('Annuler').onClick(() => { this.rendu = true; this.fin(false); this.close(); }));
  }
  onClose() { if (!this.rendu) this.fin(false); this.contentEl.empty(); }
}

/** Confirmation avant un lot (plusieurs notes) : volume, appels estimés, et rappel qu'aucune note n'est modifiée sans Accepter. */
class ModalLot extends Modal {
  private rendu = false;
  constructor(app: App, private titre: string, private nb: number, private mots: number, private blocs: number, private sautees: number, private fin: (ok: boolean) => void) { super(app); }
  onOpen() {
    this.titleEl.setText(`Lancer « ${this.titre} » sur ${this.nb} notes ?`);
    const ul = this.contentEl.createEl('ul');
    ul.createEl('li', { text: `${this.nb} notes · ${this.mots.toLocaleString('fr-CH')} mots au total` });
    ul.createEl('li', { text: `≈ ${this.blocs} blocs à traiter, donc au moins ${this.blocs} appels à l'API (selon l'option, jusqu'à 2–3 par bloc)` });
    if (this.sautees) ul.createEl('li', { text: `${this.sautees} note(s) sautée(s) : cartes déjà en attente ou note vide` });
    this.contentEl.createEl('p', { text: 'Rien ne sera écrit dans les notes : chaque proposition attend ton « Accepter », note par note.' });
    new Setting(this.contentEl)
      .addButton(b => b.setButtonText('Lancer').setCta().onClick(() => { this.rendu = true; this.fin(true); this.close(); }))
      .addButton(b => b.setButtonText('Annuler').onClick(() => { this.rendu = true; this.fin(false); this.close(); }));
  }
  onClose() { if (!this.rendu) this.fin(false); this.contentEl.empty(); }
}

class ModalOrphelines extends Modal {
  constructor(app: App, private plugin: RelectureIA) { super(app); }
  onOpen() {
    this.titleEl.setText('Suggestions orphelines');
    const l = this.plugin.moteur.orphelines;
    if (!l.length) { this.contentEl.createEl('p', { text: 'Aucune.' }); return; }
    this.contentEl.createEl('p', { text: 'Leur texte d\'origine n\'existe plus dans la note. Copie ce qui t\'intéresse, puis supprime.' });
    l.forEach((o, i) => {
      const bloc = this.contentEl.createDiv({ cls: 'mtb-orpheline' });
      bloc.createEl('div', { cls: 'mtb-titre', text: `${o.chemin} · ${o.action}` });
      bloc.createEl('div', { cls: 'mtb-info', text: 'Origine : ' + o.original.slice(0, 200) });
      if (o.suggestion) bloc.createEl('pre', { text: o.suggestion });
      new Setting(bloc)
        .addButton(b => b.setButtonText('Copier la suggestion').onClick(() => navigator.clipboard.writeText(o.suggestion)))
        .addButton(b => b.setButtonText('Supprimer').onClick(async () => { l.splice(i, 1); await this.plugin.sauvegarderMaintenant(); this.onOpen(); }));
    });
  }
  onClose() { this.contentEl.empty(); }
}
