// ─ Module : vue-coffre (app)
// Rôle : page du coffre, ouverte une fois le mot de passe donné — en haut les fournisseurs, une case par fournisseur (nom,
//        début et fin de la clé, corbeille), puis la case « Nouveau fournisseur » (ne demande que la clé, le fournisseur est
//        reconnu) ; en bas une case par outil, alignées : nom, fournisseur (ceux du haut), modèle. Mot de passe et verrou en pied.
// Entrées : plugin (coffre ouvert, réglages). · Sorties : coffre réécrit chiffré, choix par outil dans les réglages.
// Dépendances : obsidian, charte, core/fournisseurs, core/coffre, ia/api, noyau/reglages.
// Invariants : aucune clé affichée en entier ; la Discussion reste au format Claude.
import { App, Modal, Notice, Setting, setIcon } from 'obsidian';
import type RelectureIA from './main';
import { CHARTE, type NomAgent } from './charte';
import { SUGGESTIONS, debutFinCle, nouvelId, reconnaitreCle } from './core/fournisseurs';
import { MDP_MIN, type FournisseurCle } from './core/coffre';
import { listerModeles } from './ia/api';
import { reglagesParDefaut } from './noyau/reglages';

/** Nom des outils (agents de la charte) ; un agent ajouté à `modeles` apparaît tout seul. */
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
  plan_lecon: 'Plan de la matière — analyse d\'une leçon',
  plan_etape: 'Plan de la matière — mise à jour d\'une étape',
};
const AGENTS: [NomAgent, string][] = Object.keys(CHARTE.modeles).map(a => [a as NomAgent, LIBELLES_AGENTS[a] ?? a]);

export class PageCoffre extends Modal {
  private chargement = false;
  constructor(app: App, private plugin: RelectureIA, private apresFermeture: () => void = () => {}) { super(app); }

  async onOpen() {
    this.modalEl.addClass('mt-page-coffre');
    try { await this.plugin.reprendreClesExistantes(); } catch (e: any) { new Notice('Coffre : ' + (e?.message ?? e), 8000); }
    this.dessiner();
  }
  onClose() { this.contentEl.empty(); this.apresFermeture(); }

  private dessiner() {
    const c = this.contentEl; c.empty();
    if (!this.plugin.coffreOuvert) { c.createEl('p', { text: 'Coffre fermé.' }); return; }
    c.createEl('h2', { text: 'Coffre — clés et modèles' });
    this.cles(c.createDiv({ cls: 'mt-coffre-cles' }));
    this.outils(c.createDiv({ cls: 'mt-coffre-outils' }));
    this.pied(c);
    // listes de modèles manquantes : chargées d'office, la page se redessine quand elles arrivent
    const manquantes = this.liste().filter(f => !this.plugin.modelesParFournisseur[f.id]);
    if (manquantes.length && !this.chargement) {
      this.chargement = true;
      void Promise.all(manquantes.map(f => this.chargerListe(f.id))).then(() => { this.chargement = false; if (this.plugin.coffreOuvert) this.dessiner(); });
    }
  }

  private liste(): FournisseurCle[] { return this.plugin.coffreOuvert?.fournisseurs ?? []; }
  private async ecrire(f: FournisseurCle[], message: string) {
    try { await this.plugin.ecrireCoffre(f); new Notice(message, 4000); } catch (e: any) { new Notice('Coffre : ' + (e?.message ?? e), 8000); }
    this.dessiner();
  }
  private champSecret(s: Setting, ph: string, f: (v: string) => void) { s.addText(t => { t.setPlaceholder(ph).onChange(f); t.inputEl.type = 'password'; return t; }); }

  // ── en haut : les fournisseurs — une case par fournisseur (nom, début et fin de la clé, corbeille), puis « Nouveau fournisseur »
  private cles(c: HTMLElement) {
    c.createEl('h3', { text: 'Fournisseurs' });
    const bloc = c.createDiv({ cls: 'mt-coffre-fournisseurs' });
    for (const f of this.liste()) {
      const l = bloc.createDiv({ cls: 'mt-coffre-fournisseur' });
      l.createSpan({ cls: 'mt-coffre-nom', text: f.nom });
      l.createSpan({ cls: 'mt-coffre-cle', text: debutFinCle(f.cle) });
      const x = l.createEl('button', { cls: 'clickable-icon mt-coffre-retirer', attr: { 'aria-label': `Retirer ${f.nom}` } });
      setIcon(x, 'trash-2');
      x.onclick = () => void this.ecrire(this.liste().filter(y => y.id !== f.id), `${f.nom} retiré du coffre.`);
    }
    const ajout = bloc.createDiv({ cls: 'mt-coffre-ajout' });
    const bouton = () => {
      ajout.empty();
      ajout.removeClass('mt-saisie');
      ajout.createEl('button', { cls: 'mt-coffre-ajouter', text: '+ Nouveau fournisseur' }).onclick = saisie;
    };
    const saisie = () => {
      ajout.empty(); ajout.addClass('mt-saisie');
      const champ = ajout.createEl('input', { type: 'password', attr: { placeholder: 'Colle la clé API' } });
      let liste: HTMLSelectElement | null = null;             // seulement si la clé n'est pas reconnue
      const ok = ajout.createEl('button', { cls: 'mod-cta', text: 'Valider' });
      ajout.createEl('button', { text: 'Annuler' }).onclick = bouton;
      champ.addEventListener('input', () => {
        const inconnue = champ.value.trim().length > 10 && !reconnaitreCle(champ.value);
        if (inconnue && !liste) {
          liste = createEl('select', { cls: 'dropdown' });
          SUGGESTIONS.forEach((x, i) => liste!.createEl('option', { value: String(i), text: x.nom }));
          ajout.insertBefore(liste, ok);
        } else if (!inconnue && liste) { liste.remove(); liste = null; }
      });
      const valider = async () => {
        const cle = champ.value.trim();
        if (!cle) return;
        const r = reconnaitreCle(cle) ?? (liste ? SUGGESTIONS[Number(liste.value)] : null);
        if (!r) { new Notice('Fournisseur non reconnu : choisis-le dans la liste.', 5000); return; }
        const ids = this.liste().map(y => y.id), memes = this.liste().filter(y => y.nom.startsWith(r.nom)).length;
        const id = r.format === 'anthropic' && !ids.includes('anthropic') ? 'anthropic' : nouvelId(r.nom, ids);
        const nom = memes ? `${r.nom} ${memes + 1}` : r.nom;
        try { await this.plugin.ecrireCoffre([...this.liste(), { id, nom, format: r.format, url: r.url, cle }]); }
        catch (e: any) { new Notice('Coffre : ' + (e?.message ?? e), 8000); return; }
        await this.chargerListe(id);
        this.dessiner();
      };
      ok.onclick = () => void valider();
      champ.addEventListener('keydown', ev => { if (ev.key === 'Enter') void valider(); });
      window.setTimeout(() => champ.focus(), 0);
    };
    bouton();
  }

  /** Liste des modèles d'un fournisseur, chargée sans que l'utilisateur ait à le demander. */
  private async chargerListe(id: string) {
    const P = this.plugin;
    try { P.modelesParFournisseur[id] = await listerModeles(P.ia, id); if (id === 'anthropic') P.modelesDisponibles = P.modelesParFournisseur[id]; }
    catch (e: any) { new Notice(`${this.liste().find(f => f.id === id)?.nom ?? id} : ` + (e?.message ?? e), 8000); }
  }

  /** En bas de page : mot de passe et verrou, discrets. */
  private pied(c: HTMLElement) {
    const d = c.createEl('details', { cls: 'mt-coffre-pied' });
    d.createEl('summary', { text: 'Mot de passe et verrou' });
    let n1 = '', n2 = '';
    const m = new Setting(d).setName('Changer le mot de passe');
    this.champSecret(m, 'Nouveau', v => { n1 = v; }); this.champSecret(m, 'Confirmation', v => { n2 = v; });
    m.addButton(x => x.setButtonText('Changer').onClick(async () => {
      if (n1.length < MDP_MIN || n1 !== n2) { new Notice(`${MDP_MIN} caractères au moins, et deux fois le même.`, 5000); return; }
      await this.plugin.changerMotDePasse(n1); new Notice('Mot de passe changé.', 4000); this.dessiner();
    }));
    new Setting(d).setName('Verrouiller').setDesc('Ferme le coffre et cette page.')
      .addButton(x => x.setButtonText('Verrouiller').onClick(() => { this.plugin.coffreOuvert = null; this.close(); }));
  }

  // ── en bas : les outils
  private outils(c: HTMLElement) {
    const P = this.plugin, R = P.reglages, listes = P.modelesParFournisseur;
    const tete = c.createDiv({ cls: 'mt-coffre-tete-outils' });
    tete.createEl('h3', { text: 'Outils' });
    const maj = tete.createEl('button', { cls: 'clickable-icon', attr: { 'aria-label': 'Recharger les listes de modèles' } });
    setIcon(maj, 'refresh-cw');
    maj.onclick = async () => { for (const f of this.liste()) await this.chargerListe(f.id); this.dessiner(); };
    const parId = new Map(this.liste().map(f => [f.id, f]));
    const grille = c.createDiv({ cls: 'mt-coffre-grille' });
    if (!this.liste().length) grille.createDiv({ cls: 'mt-coffre-vide', text: 'Ajoute un fournisseur en haut : il apparaîtra ici.' });
    for (const [a, nom] of AGENTS) {
      const ch = R.choix[a] ?? { fournisseur: 'anthropic', modele: R.modeles[a] };
      const possibles = this.liste().filter(f => a !== 'discussion' || f.format === 'anthropic');
      const actuel = possibles.some(f => f.id === ch.fournisseur) ? ch.fournisseur : '';
      const ligne = grille.createDiv({ cls: 'mt-coffre-outil' });
      ligne.createSpan({ cls: 'mt-coffre-outil-nom', text: nom });
      // fournisseur : seulement ceux du coffre (la liste suit le haut de la page)
      const sf = ligne.createEl('select', { cls: 'dropdown' });
      if (!actuel) sf.createEl('option', { value: '', text: '— choisir —' });
      for (const f of possibles) sf.createEl('option', { value: f.id, text: f.nom });
      sf.value = actuel;
      sf.onchange = async () => {
        const v = sf.value, f = parId.get(v);
        if (!f) return;
        if (f.format !== 'anthropic' && !listes[v]) await this.chargerListe(v);
        const premier = f.format === 'anthropic' ? reglagesParDefaut().modeles[a] : listes[v]?.[0]?.id ?? '';
        R.choix[a] = { fournisseur: v, modele: premier };
        if (v === 'anthropic') R.modeles[a] = premier;
        await P.sauvegarderMaintenant(); this.dessiner();
      };
      // modèle : la liste du fournisseur choisi
      const sm = ligne.createEl('select', { cls: 'dropdown' });
      if (!actuel) { sm.createEl('option', { value: '', text: '—' }); sm.disabled = true; continue; }
      const vus = new Set<string>();
      const ajouter = (id: string, label: string) => { if (id && !vus.has(id)) { vus.add(id); sm.createEl('option', { value: id, text: label }); } };
      const liste = listes[actuel] ?? [];
      ajouter(ch.modele, ch.modele + (!liste.length || liste.some(x => x.id === ch.modele) ? '' : ' (réglage actuel)'));
      if (parId.get(actuel)?.format === 'anthropic') { const defaut = reglagesParDefaut().modeles[a]; ajouter(defaut, defaut + ' (défaut)'); }
      for (const x of liste) ajouter(x.id, x.nom);
      if (!vus.size) sm.createEl('option', { value: '', text: 'chargement des modèles…' });
      sm.value = ch.modele;
      sm.onchange = async () => {
        R.choix[a] = { fournisseur: actuel, modele: sm.value };
        if (actuel === 'anthropic') R.modeles[a] = sm.value;
        await P.sauvegarderMaintenant();
      };
    }
  }
}
