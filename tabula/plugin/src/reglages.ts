// ─ Module : reglages (application)
// Rôle : onglet de réglages — clé API, options (interrupteurs), journal, découpage, profils, concepts, modèles.
// Entrées : Reglages du plugin. · Sorties : data.json (via sauvegarderMaintenant).
// Dépendances : application (main), charte. Les options sont listées via le moteur, jamais importées.
// Invariants : chaque option a son interrupteur ; le niveau de journal s'applique immédiatement ; la clé API n'est jamais écrite dans data.json (coffre à secrets d'Obsidian uniquement).
import { PALETTES_LOGO, FORMES_LOGO } from './core/logo';
import { App, Notice, PluginSettingTab, Setting } from 'obsidian';
import type RelectureIA from './main';
import type { NomAgent, ProfilResume } from './charte';
import type { Niveau } from './noyau/journal';
import { listerModeles } from './ia/api';
import { reglagesParDefaut } from './noyau/reglages';

/** Identifiant de secret accepté par Obsidian : minuscules, chiffres et tirets. */
const ID_SECRET_OK = /^[a-z0-9]+(-[a-z0-9]+)*$/;

import { CHARTE } from './charte';
// Chaque appel à l'IA a son modèle, choisi ici. La liste suit la charte : un agent ajouté à `modeles` apparaît tout seul.
const LIBELLES_AGENTS: Record<string, string> = {
  correcteur: 'Correcteur',
  correcteur_extra: 'Correcteur — Tentative Extra',
  decoupeur: 'Découpeur',
  elements_cles: 'Éléments clés',
  resumeur: 'Résumeur',
  reecriture: 'Réécriture (Prompt)',
  concepts: 'Concepts (formulations différentes)',
  formules: 'Formules',
  verificateur: 'Vérificateur',
  synthese: 'Synthèse',
  cartographe: 'Atlas — cartographe',
  extracteur: 'Atlas — extracteur',
  discussion: 'Discussion (panneau latéral)',
  guide: 'Guide de résolution des exercices',
};
const AGENTS: [NomAgent, string][] = Object.keys(CHARTE.modeles).map(a => [a as NomAgent, LIBELLES_AGENTS[a] ?? a]);

export class OngletReglages extends PluginSettingTab {
  constructor(app: App, private plugin: RelectureIA) { super(app, plugin); }

  display(): void {
    const R = this.plugin.reglages; const c = this.containerEl; c.empty();
    const sauver = async () => { await this.plugin.sauvegarderMaintenant(); };

    new Setting(c).setName('Clé API Anthropic').setHeading();
    const cleEnregistree = () => {
      try { const v = this.app.secretStorage.getSecret(R.secretId); return !!(v && v.trim()); } catch { return false; }
    };
    const etat = new Setting(c);
    const majEtat = () => etat.setDesc(cleEnregistree()
      ? `✓ Clé enregistrée dans le coffre à secrets d'Obsidian (identifiant « ${R.secretId} »). Elle n'est pas dans les fichiers du plugin.`
      : 'Aucune clé enregistrée : les actions échoueront. Colle ta clé ci-dessous (console.anthropic.com → API Keys).');
    majEtat();

    let saisie = '';
    new Setting(c).setName('Coller la clé').setDesc('Commence par « sk-ant- ». Elle part directement dans le coffre d\'Obsidian et le champ se vide.')
      .addText(t => {
        t.setPlaceholder('sk-ant-…').onChange(v => { saisie = v; });
        t.inputEl.type = 'password';
        t.inputEl.style.width = '22em';
        return t;
      })
      .addButton(b => b.setButtonText('Enregistrer').setCta().onClick(async () => {
        const cle = saisie.trim();
        if (!cle) { new Notice('Champ vide : colle d\'abord ta clé API.', 5000); return; }
        if (!ID_SECRET_OK.test(R.secretId)) { new Notice(`Identifiant de secret invalide (« ${R.secretId} ») : minuscules, chiffres et tirets seulement.`, 8000); return; }
        try {
          this.app.secretStorage.setSecret(R.secretId, cle);
          saisie = '';
          new Notice(cle.startsWith('sk-ant-')
            ? 'Clé enregistrée dans le coffre à secrets d\'Obsidian.'
            : 'Clé enregistrée, mais elle ne commence pas par « sk-ant- » : vérifie que c\'est bien une clé Anthropic.', 6000);
          await sauver();
          this.display();
        } catch (e: any) {
          new Notice('Enregistrement refusé par Obsidian : ' + (e?.message ?? e), 8000);
        }
      }));

    if (cleEnregistree()) new Setting(c).setName('Retirer la clé').setDesc('Vide le secret ; le plugin ne pourra plus appeler l\'API.')
      .addButton(b => b.setWarning().setButtonText('Retirer').onClick(async () => {
        try { this.app.secretStorage.setSecret(R.secretId, ''); new Notice('Clé retirée.', 4000); await sauver(); this.display(); }
        catch (e: any) { new Notice('Échec : ' + (e?.message ?? e), 6000); }
      }));

    new Setting(c).setName('Identifiant du secret (avancé)')
      .setDesc('Nom sous lequel la clé est rangée dans le coffre d\'Obsidian — pas la clé elle-même. Minuscules, chiffres et tirets. À ne changer que si tu veux plusieurs clés.')
      .addText(t => t.setValue(R.secretId).onChange(async v => {
        const id = v.trim();
        t.inputEl.style.borderColor = ID_SECRET_OK.test(id) ? '' : 'var(--text-error)';
        if (!ID_SECRET_OK.test(id)) return;                 // on n'enregistre jamais un identifiant refusé par Obsidian
        R.secretId = id; await sauver(); majEtat();
      }));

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

    new Setting(c).setName('Modèles').setHeading();
    // La liste vient de l'API Anthropic (GET /v1/models) avec la clé du coffre : on choisit, on n'écrit jamais un identifiant.
    const dispo = this.plugin.modelesDisponibles;
    new Setting(c)
      .setDesc(dispo ? `${dispo.length} modèle(s) disponibles sur ton compte.` : 'Liste des modèles non chargée — elle est récupérée chez Anthropic avec ta clé.')
      .addButton(b => b.setButtonText(dispo ? 'Rafraîchir la liste' : 'Récupérer la liste').onClick(async () => {
        try {
          this.plugin.modelesDisponibles = await listerModeles(this.plugin.ia);
          new Notice(`${this.plugin.modelesDisponibles.length} modèle(s) disponibles.`);
        } catch (e: any) { new Notice('Modèles : ' + (e?.message ?? e), 8000); }
        this.display();
      }));
    for (const [a, nom] of AGENTS) new Setting(c).setName(nom).addDropdown(d => {
      const vus = new Set<string>();
      const ajouter = (id: string, label: string) => { if (id && !vus.has(id)) { vus.add(id); d.addOption(id, label); } };
      ajouter(R.modeles[a], R.modeles[a] + (dispo?.some(m => m.id === R.modeles[a]) ? '' : ' (réglage actuel)'));
      const defaut = reglagesParDefaut().modeles[a];
      ajouter(defaut, defaut + ' (défaut)');
      for (const m of dispo ?? []) ajouter(m.id, m.nom);
      d.setValue(R.modeles[a]).onChange(async v => { R.modeles[a] = v; await sauver(); });
    });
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
