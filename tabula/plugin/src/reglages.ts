// ─ Module : reglages (application)
// Rôle : onglet de réglages — fournisseurs et coffre des clés, options (interrupteurs), journal, découpage, profils,
//        concepts, fournisseur et modèle par outil. Fenêtre du mot de passe du coffre.
// Entrées : Reglages du plugin. · Sorties : data.json (via sauvegarderMaintenant).
// Dépendances : application (main), charte. Les options sont listées via le moteur, jamais importées.
// Invariants : chaque option a son interrupteur ; le niveau de journal s'applique immédiatement ; aucune clé API en clair dans
//              data.json (coffre chiffré par mot de passe, ou ancien coffre à secrets d'Obsidian tant que le coffre n'existe pas).
import { PALETTES_LOGO, FORMES_LOGO } from './core/logo';
import { App, Modal, Notice, PluginSettingTab, Setting } from 'obsidian';
import { PageCoffre } from './vue-coffre';
import { cleMasquee } from './core/fournisseurs';
import { MDP_MIN } from './core/coffre';
import type RelectureIA from './main';
import type { NomAgent, ProfilResume } from './charte';
import type { Niveau } from './noyau/journal';
import { reglagesParDefaut } from './noyau/reglages';

/** Mot de passe du coffre : la fenêtre reste ouverte tant qu'il est faux ; `fin(true)` seulement s'il a ouvert le coffre. */
export class ModalMotDePasse extends Modal {
  private reussi = false;
  constructor(app: App, private titre: string, private essayer: (mdp: string) => Promise<void>, private fin: (ok: boolean) => void) { super(app); }
  onOpen() {
    const { contentEl: c } = this;
    c.createEl('h3', { text: this.titre });
    const champ = c.createEl('input', { type: 'password', attr: { placeholder: 'Mot de passe du coffre', autocomplete: 'current-password' } });
    champ.style.width = '100%';
    const erreur = c.createDiv({ cls: 'mod-warning' });
    const valider = async () => {
      try { await this.essayer(champ.value); this.reussi = true; this.close(); }
      catch (e: any) { erreur.setText(e?.message ?? String(e)); champ.select(); }
    };
    champ.addEventListener('keydown', ev => { if (ev.key === 'Enter') void valider(); });
    new Setting(c).addButton(b => b.setButtonText('Ouvrir').setCta().onClick(() => void valider())).addButton(b => b.setButtonText('Annuler').onClick(() => this.close()));
    window.setTimeout(() => champ.focus(), 0);
  }
  onClose() { this.contentEl.empty(); this.fin(this.reussi); }
}



export class OngletReglages extends PluginSettingTab {
  constructor(app: App, private plugin: RelectureIA) { super(app, plugin); }

  display(): void {
    const R = this.plugin.reglages; const c = this.containerEl; c.empty();
    const sauver = async () => { await this.plugin.sauvegarderMaintenant(); };

    this.coffre(c);

    new Setting(c).setName('Options').setHeading();
    for (const o of this.plugin.moteur.options) {
      new Setting(c).setName(o.titre.replace(/…$/, '')).setDesc('Désactivée : absente du menu et des commandes.')
        .addToggle(t => t.setValue(R.optionsActives[o.id] !== false).onChange(async v => { R.optionsActives[o.id] = v; await sauver(); }));
    }

    new Setting(c).setName('Affichage').setHeading();
    new Setting(c).setName('Étiquette devant le titre des encadrés').setDesc('« Concept : », « Formule : », « Point clé : » devant le titre, pour reconnaître l\'encadré sans compter sur sa couleur. Affichage seulement : la note n\'est pas modifiée. Rouvrir la note pour voir le changement.')
      .addToggle(t => t.setValue(R.affichage.etiquettes).onChange(async v => { R.affichage.etiquettes = v; await sauver(); }));
    new Setting(c).setName('Logo').setDesc('Palette et forme du logo de SmartExplorerOBS (ruban de gauche, panneau Arbre du cours). Les mêmes se choisissent dans les Réglages de SmartExplorerMoodle. Prend effet au prochain démarrage d\'Obsidian (ou Ctrl+R).')
      .addDropdown(d => { for (const [k, v] of Object.entries(PALETTES_LOGO)) d.addOption(k, v); d.setValue(R.affichage.logoPalette).onChange(async v => { R.affichage.logoPalette = v; await sauver(); }); })
      .addDropdown(d => { for (const [k, v] of Object.entries(FORMES_LOGO)) d.addOption(k, v); d.setValue(R.affichage.logoForme).onChange(async v => { R.affichage.logoForme = v; await sauver(); }); });
    new Setting(c).setName('Propriétés repliées à l\'ouverture').setDesc('À l\'ouverture d\'une note, le bloc des propriétés est replié ; un clic sur « Propriétés » le rouvre.')
      .addToggle(t => t.setValue(R.affichage.proprietesRepliees).onChange(async v => { R.affichage.proprietesRepliees = v; await sauver(); }));

    new Setting(c).setName('Journal').setHeading();
    new Setting(c).setName('Niveau').setDesc('debug archive aussi les échanges IA complets ; info note les décisions et leurs raisons.')
      .addDropdown(d => d.addOption('debug', 'Debug').addOption('info', 'Info').addOption('warn', 'Avertissements').addOption('error', 'Erreurs')
        .setValue(R.journal.niveau).onChange(async v => { R.journal.niveau = v as Niveau; this.plugin.journal.changerNiveau(v as Niveau); await sauver(); }));
    new Setting(c).setName('Runs conservés').setDesc('Les fichiers de journal les plus anciens sont supprimés au-delà.')
      .addSlider(s => s.setLimits(5, 100, 5).setValue(R.journal.retenirRuns).setDynamicTooltip().onChange(async v => { R.journal.retenirRuns = v; await sauver(); }));

    new Setting(c).setName('Passage automatique').setHeading();
    new Setting(c).setName('Activer sur la note active')
      .setDesc('Pendant que tu écris, les passages terminés (fin de phrase ou de paragraphe, après un silence au clavier) partent tout seuls dans la hiérarchie : 1. Orthographe → 2. Formules → 3. Concepts. Chaque passe ne part que quand la précédente est acceptée. Rien n\'est jamais accepté automatiquement : chaque carte attend ton clic.')
      .addToggle(t => t.setValue(R.auto.actif).onChange(async v => { R.auto.actif = v; await sauver(); }));
    new Setting(c).setName('Passes actives').setDesc('Dans l\'ordre de la hiérarchie — décoche ce que le passage automatique ne doit pas lancer.')
      .addToggle(t => t.setTooltip('1. Orthographe').setValue(R.auto.options.correction).onChange(async v => { R.auto.options.correction = v; await sauver(); }))
      .addToggle(t => t.setTooltip('2. Formules').setValue(R.auto.options.formules).onChange(async v => { R.auto.options.formules = v; await sauver(); }))
      .addToggle(t => t.setTooltip('3. Concepts').setValue(R.auto.options.concepts).onChange(async v => { R.auto.options.concepts = v; await sauver(); }));
    new Setting(c).setName('Silence au clavier avant envoi (secondes)').setDesc('Tant que tu écris, rien ne part ; la phrase en cours n\'est jamais envoyée.')
      .addSlider(s => s.setLimits(10, 300, 5).setValue(R.auto.delaiInactiviteS).setDynamicTooltip().onChange(async v => { R.auto.delaiInactiviteS = v; await sauver(); }));
    new Setting(c).setName('Délai entre deux passes (secondes)').setDesc('Entre l\'acceptation d\'une passe et le départ de la suivante sur le même passage.')
      .addSlider(s => s.setLimits(0, 120, 5).setValue(R.auto.delaiEntrePassesS).setDynamicTooltip().onChange(async v => { R.auto.delaiEntrePassesS = v; await sauver(); }));
    new Setting(c).setName('Taille minimale d\'un passage (mots)')
      .addSlider(s => s.setLimits(5, 100, 5).setValue(R.auto.minMots).setDynamicTooltip().onChange(async v => { R.auto.minMots = v; await sauver(); }));

    new Setting(c).setName('Télécommande (tests pilotés)').setHeading();
    new Setting(c).setName('Activer pour cette session').setDesc('Le plugin exécute les fichiers cmd-*.json du dossier boite/ comme des clics et écrit les réponses. Jamais d\'« Accepter » automatique ; se coupe à chaque redémarrage d\'Obsidian.')
      .addToggle(t => t.setValue(R.telecommande.active).onChange(async v => { R.telecommande.active = v; await sauver(); }));
    new Setting(c).setName('Plafond de commandes par session').setDesc('Au-delà, les commandes sont refusées (protège ta clé API).')
      .addSlider(s => s.setLimits(5, 100, 5).setValue(R.telecommande.plafond).setDynamicTooltip().onChange(async v => { R.telecommande.plafond = v; await sauver(); }));

    new Setting(c).setName('Découpage').setHeading();
    new Setting(c).setName('Mode de découpage')
      .setDesc('Paragraphe : une carte par paragraphe, facile à comparer avec le texte (recommandé). Taille : blocs regroupés jusqu\'à la taille max.')
      .addDropdown(d => d.addOption('paragraphe', 'Par paragraphe').addOption('taille', 'Par taille').setValue(R.modeBlocs).onChange(async v => { R.modeBlocs = v as any; await sauver(); }));
    new Setting(c).setName('Paragraphe minimal (mots)').setDesc('Mode paragraphe : un paragraphe plus court est fusionné avec le suivant.')
      .addSlider(s => s.setLimits(5, 100, 5).setValue(R.blocMinMots).setDynamicTooltip().onChange(async v => { R.blocMinMots = v; await sauver(); }));
    new Setting(c).setName('Taille maximale d\'un bloc (mots)').setDesc('≈ 280 mots = une demi-page A4.')
      .addSlider(s => s.setLimits(100, 600, 20).setValue(R.tailleMax).setDynamicTooltip().onChange(async v => { R.tailleMax = v; await sauver(); }));
    new Setting(c).setName('Sensibilité de la découpe par sujet')
      .setDesc('Souple : blocs proches de la taille max. Stricte : coupe à chaque changement de sujet.')
      .addDropdown(d => d.addOption('souple', 'Souple').addOption('stricte', 'Stricte').setValue(R.sensibilite).onChange(async v => { R.sensibilite = v as any; await sauver(); }));
    new Setting(c).setName('Blocs traités en même temps')
      .addSlider(s => s.setLimits(1, 8, 1).setValue(R.parallelisme).setDynamicTooltip().onChange(async v => { R.parallelisme = v; this.plugin.moteur.majParallelisme(); await sauver(); }));

    new Setting(c).setName('Corriger').setHeading();
    new Setting(c).setName('Seuil « modifications importantes »').setDesc('Part du texte modifiée au-delà de laquelle la carte est signalée.')
      .addSlider(s => s.setLimits(0.05, 0.6, 0.05).setValue(R.seuilEcart).setDynamicTooltip().onChange(async v => { R.seuilEcart = v; await sauver(); }));

    new Setting(c).setName('Résumer — profils').setHeading();
    new Setting(c).setName('Vérification stricte du prompt général').setDesc('Un appel de plus par bloc (Haiku) : liste les écarts au prompt général.')
      .addToggle(t => t.setValue(R.verifStricte).onChange(async v => { R.verifStricte = v; await sauver(); }));
    R.profils.forEach((p, i) => this.profil(c, p, i, sauver));
    new Setting(c).addButton(b => b.setButtonText('Ajouter un profil').onClick(async () => {
      R.profils.push({ nom: `Profil ${R.profils.length + 1}`, prompt_general: '', style: 'academique', forme: 'mixte', longueur_pct: 40 });
      await sauver(); this.display();
    }));

    new Setting(c).setName('Concepts').setHeading();
    new Setting(c).setName('Ce qui compte comme concept')
      .addDropdown(d => d.addOption('liens_du_vault', 'Tout nom déjà mis entre [[ ]] dans le vault')
        .addOption('dossier', 'Notes d\'un dossier').addOption('tag', 'Notes avec un tag').addOption('propriete', 'Notes avec une propriété')
        .addOption('toutes_les_notes', 'Toutes les notes')
        .setValue(R.concepts.mode).onChange(async v => { R.concepts.mode = v; this.plugin.concepts.invalider(); await sauver(); this.display(); }));
    if (R.concepts.mode === 'dossier') new Setting(c).setName('Dossier').addText(t => t.setValue(R.concepts.dossier).onChange(async v => { R.concepts.dossier = v; this.plugin.concepts.invalider(); await sauver(); }));
    if (R.concepts.mode === 'tag') new Setting(c).setName('Tag').addText(t => t.setValue(R.concepts.tag).onChange(async v => { R.concepts.tag = v; this.plugin.concepts.invalider(); await sauver(); }));
    if (R.concepts.mode === 'propriete') new Setting(c).setName('Propriété (clé = valeur)')
      .addText(t => t.setPlaceholder('type').setValue(R.concepts.propriete.cle).onChange(async v => { R.concepts.propriete.cle = v; this.plugin.concepts.invalider(); await sauver(); }))
      .addText(t => t.setPlaceholder('concept').setValue(R.concepts.propriete.valeur).onChange(async v => { R.concepts.propriete.valeur = v; this.plugin.concepts.invalider(); await sauver(); }));
    if (R.concepts.mode === 'liens_du_vault') new Setting(c).setName('Nombre minimal de liens').setDesc('Un nom doit être lié au moins autant de fois dans le vault pour compter.')
      .addSlider(s => s.setLimits(1, 10, 1).setValue(R.concepts.minLiens).setDynamicTooltip().onChange(async v => { R.concepts.minLiens = v; this.plugin.concepts.invalider(); await sauver(); }));
    new Setting(c).setName('Formulations différentes par l\'IA').setDesc('Un appel Haiku par bloc pour repérer les synonymes de tes concepts. Désactivé = code seul, gratuit.')
      .addToggle(t => t.setValue(R.concepts.iaVariantes).onChange(async v => { R.concepts.iaVariantes = v; await sauver(); }));
    new Setting(c).setDesc(`Concepts actuellement reconnus : ${this.plugin.concepts.liste().length}.`);

  }

  /** Coffre : le créer (mot de passe, 4 caractères au moins), l'ouvrir — sa page s'ouvre alors : clés en haut, outils en bas. */
  private coffre(c: HTMLElement) {
    const P = this.plugin, R = P.reglages;
    new Setting(c).setName('Coffre — clés et modèles').setHeading();
    const ouvrirPage = () => new PageCoffre(this.app, P, () => this.display()).open();
    if (!R.coffre) {
      const claude = P.cleSecretObsidian();
      new Setting(c).setDesc('Les clés API vont dans un coffre chiffré par ton mot de passe, ouvert une fois par session d\'Obsidian. Mot de passe oublié = clés à recoller.'
        + (claude ? ` Ta clé Claude (${cleMasquee(claude)}) et ta clé Mistral du plugin d'enregistrement y seront reprises.` : ''));
      let a = '', b = '';
      const s = new Setting(c).setName('Créer le coffre');
      for (const [ph, f] of [['Mot de passe', (v: string) => { a = v; }], ['Confirmation', (v: string) => { b = v; }]] as [string, (v: string) => void][])
        s.addText(t => { t.setPlaceholder(ph).onChange(f); t.inputEl.type = 'password'; return t; });
      s.addButton(x => x.setButtonText('Créer').setCta().onClick(async () => {
        if (a.length < MDP_MIN) { new Notice(`Mot de passe trop court : ${MDP_MIN} caractères au moins.`, 5000); return; }
        if (a !== b) { new Notice('Les deux mots de passe ne sont pas identiques.', 5000); return; }
        try { await P.creerCoffre(a); this.display(); ouvrirPage(); }
        catch (e: any) { new Notice('Coffre : ' + (e?.message ?? e), 8000); }
      }));
      return;
    }
    const s = new Setting(c).setName(P.coffreOuvert ? 'Coffre ouvert' : 'Coffre fermé')
      .setDesc('Sa page : en haut les fournisseurs et leurs clés, en bas tous les outils avec leur fournisseur et leur modèle.')
      .addButton(x => x.setButtonText('Ouvrir le coffre').setCta().onClick(async () => { if (await P.demanderMotDePasse()) ouvrirPage(); this.display(); }));
    if (P.coffreOuvert) s.addButton(x => x.setButtonText('Verrouiller').onClick(() => { P.coffreOuvert = null; this.display(); }));
    new Setting(c).setName('Banc d\'essai des modèles').setDesc('Les mêmes notes passent dans plusieurs modèles ; tu choisis la meilleure réponse sans savoir de quel modèle elle vient.')
      .addButton(x => x.setButtonText('Ouvrir le banc d\'essai').onClick(() => void P.ouvrirBanc()));
  }

  private profil(c: HTMLElement, p: ProfilResume, i: number, sauver: () => Promise<void>) {
    const R = this.plugin.reglages;
    new Setting(c).setName(i === 0 ? `${p.nom} (par défaut)` : p.nom).setClass('mtb-reglage-profil')
      .addText(t => t.setPlaceholder('Nom').setValue(p.nom).onChange(async v => { p.nom = v || p.nom; await sauver(); }))
      .addDropdown(d => d.addOption('academique', 'Académique').addOption('laconique', 'Laconique').addOption('technique', 'Technique').setValue(p.style).onChange(async v => { p.style = v as any; await sauver(); }))
      .addDropdown(d => d.addOption('puces', 'Puces').addOption('prose', 'Prose').addOption('mixte', 'Mixte').setValue(p.forme).onChange(async v => { p.forme = v as any; await sauver(); }))
      .addSlider(s => s.setLimits(20, 80, 5).setValue(p.longueur_pct).setDynamicTooltip().onChange(async v => { p.longueur_pct = v; await sauver(); }))
      .addExtraButton(b => b.setIcon('arrow-up').setTooltip('Mettre par défaut').onClick(async () => { R.profils.splice(i, 1); R.profils.unshift(p); await sauver(); this.display(); }))
      .addExtraButton(b => b.setIcon('trash').setTooltip('Supprimer').onClick(async () => { if (R.profils.length > 1) { R.profils.splice(i, 1); await sauver(); this.display(); } }));
    new Setting(c).setDesc('Prompt général').setClass('mtb-reglage-prompt')
      .addTextArea(t => t.setPlaceholder('Ex. : résumé pour réviser un examen, garder définitions et chiffres').setValue(p.prompt_general).onChange(async v => { p.prompt_general = v; await sauver(); }));
  }
}
