// ─ Module : vue-banc (app)
// Rôle : page « Banc d'essai » — un onglet par duel ; notes à corriger, concurrents (fournisseur et modèle), coût estimé,
//        « Lancer » ; puis les réponses côte à côte, cachées sous A, B, C jusqu'au choix ; noms, temps, coût ; score.
// Entrées : plugin, ServiceBanc. · Sorties : choix enregistrés avec les essais (banc/resultats.json).
// Dépendances : obsidian, banc, core/banc.
// Invariants : aucun appel sans clic sur « Lancer » ; le nom des modèles n'apparaît qu'après le choix ; les notes ne changent pas.
import { ItemView, MarkdownRenderer, Notice, WorkspaceLeaf, setIcon } from 'obsidian';
import type RelectureIA from './main';
import { DUELS, ServiceBanc, textesDuel, type ConcurrentPret, type DefDuel } from './banc';
import { SEUIL_REFORMULE, changements, diffMots, partReecrite, scoreDuel, type EssaiBanc, type SortieBanc } from './core/banc';

export const VUE_BANC = 'magna-tabula-banc';
const LETTRES = 'ABCDEFGH';
const A_VENIR = ['Résumé', 'Concepts', 'Formules', 'Plan de la matière'];
const dollars = (x: number | null) => x === null ? '—' : (x < 0.01 ? x.toFixed(4) : x.toFixed(2)).replace('.', ',') + ' $';
const secondes = (ms: number) => `${(ms / 1000).toFixed(1).replace('.', ',')} s`;

export class VueBanc extends ItemView {
  private service: ServiceBanc;
  private duel: DefDuel | undefined = DUELS[0];
  private textesParDuel: Record<string, string[]> = {};
  private cochesParDuel: Record<string, Set<string>> = {};
  private concurrents: Record<string, ConcurrentPret[]> = {};
  private essais: EssaiBanc[] = [];
  private affiche: { essai: string; bloc: number } | null = null;
  private enCours = '';
  private estimation: number | null | undefined | 'calcul';

  constructor(leaf: WorkspaceLeaf, private plugin: RelectureIA) { super(leaf); this.service = new ServiceBanc(plugin); }
  getViewType() { return VUE_BANC; }
  getDisplayText() { return "Banc d'essai"; }
  getIcon() { return 'scale'; }

  async onOpen() { this.essais = await this.service.lire(); await this.dessiner(); }
  async recharger() { this.essais = await this.service.lire(); this.affiche = null; await this.dessiner(); }

  private async dessiner() {
    const c = this.contentEl; c.empty(); c.addClass('mt-banc');
    c.createEl('h2', { text: "Banc d'essai" });
    c.createDiv({ cls: 'mt-banc-sous', text: 'Mêmes textes, mêmes consignes ; les modèles restent cachés jusqu\'à ton choix. Tes notes ne sont pas modifiées.' });
    const onglets = c.createDiv({ cls: 'mt-banc-onglets' });
    for (const d of DUELS) {
      const b = onglets.createEl('button', { text: d.titre, cls: d.id === this.duel?.id ? 'mod-cta' : '' });
      b.onclick = () => { this.duel = d; this.affiche = null; this.estimation = undefined; void this.dessiner(); };
    }
    for (const t of A_VENIR) onglets.createEl('button', { text: t, attr: { disabled: 'true', 'aria-label': 'Bientôt' } });
    if (!this.duel) { c.createEl('p', { text: 'Aucun duel dans la charte.' }); return; }

    if (!this.plugin.coffreOuvert) {
      const p = c.createDiv({ cls: 'mt-banc-case' });
      p.createSpan({ text: 'Le coffre est fermé : ouvre-le pour trouver les clés de chaque fournisseur. ' });
      p.createEl('button', { cls: 'mod-cta', text: 'Ouvrir le coffre' }).onclick = async () => { if (await this.plugin.demanderMotDePasse()) void this.dessiner(); };
      return;
    }
    const duel = this.duel;
    this.concurrents[duel.id] ??= await this.service.resoudre(duel);
    this.preparation(c, duel, this.concurrents[duel.id]);
    const essais = this.essais.filter(e => e.duel === duel.id);
    if (essais.length) this.comparaison(c, essais, duel);
    this.score(c, duel, essais);
  }

  // ── textes, concurrents, coût, « Lancer »
  private preparation(c: HTMLElement, duel: DefDuel, conc: ConcurrentPret[]) {
    const textes = (this.textesParDuel[duel.id] ??= [...textesDuel(duel)]);
    const coches = (this.cochesParDuel[duel.id] ??= new Set(textesDuel(duel)));
    const t = c.createDiv({ cls: 'mt-banc-case' });
    t.createDiv({ cls: 'mt-banc-titre', text: duel.agent === 'guide' ? 'Exercices — chaque modèle lit les mêmes notes du cours, comme le vrai guide' : 'Textes — les 800 premiers mots de chaque note' });
    for (const chemin of textes) {
      const f = this.app.vault.getAbstractFileByPath(chemin);
      const l = t.createEl('label', { cls: 'mt-banc-ligne' });
      const cb = l.createEl('input', { type: 'checkbox' });
      cb.checked = coches.has(chemin) && !!f; cb.disabled = !f;
      cb.onchange = () => { cb.checked ? coches.add(chemin) : coches.delete(chemin); this.estimation = undefined; void this.dessiner(); };
      l.createSpan({ text: chemin.split('/').pop()!.replace(/\.md$/, '') });
      l.createSpan({ cls: 'mt-banc-mut', text: f ? chemin.split('/').slice(0, -1).join(' / ') : 'note absente' });
    }
    t.createEl('button', { text: '+ Note ouverte' }).onclick = () => {
      const f = this.app.workspace.getActiveFile();
      if (!f) { new Notice('Aucune note ouverte.'); return; }
      if (!textes.includes(f.path)) textes.push(f.path);
      coches.add(f.path); this.estimation = undefined; void this.dessiner();
    };

    const k = c.createDiv({ cls: 'mt-banc-case' });
    k.createDiv({ cls: 'mt-banc-titre', text: 'Concurrents — cachés sous A, B, C pendant la comparaison' });
    for (const x of conc) {
      const l = k.createDiv({ cls: 'mt-banc-concurrent' });
      l.createSpan({ cls: 'mt-banc-nom', text: x.nom });
      if (x.absent) { l.createSpan({ cls: 'mt-banc-absent', text: x.absent }); continue; }
      const sel = l.createEl('select', { cls: 'dropdown' });
      void this.service.modeles(x.fournisseur).then(liste => {
        const ids = liste.map(m => m.id);
        if (!ids.includes(x.modele)) sel.createEl('option', { value: x.modele, text: x.modele + ' (absent de la liste)' });
        for (const id of ids) sel.createEl('option', { value: id, text: id });
        sel.value = x.modele;
      });
      sel.onchange = () => { x.modele = sel.value; this.estimation = undefined; void this.dessiner(); };
    }

    const pret = conc.filter(x => !x.absent), chemins = textes.filter(p => coches.has(p) && !!this.app.vault.getAbstractFileByPath(p));
    const pied = c.createDiv({ cls: 'mt-banc-case mt-banc-lancer' });
    const info = pied.createSpan({ cls: 'mt-banc-mut' });
    if (this.estimation === undefined && chemins.length && pret.length) {
      this.estimation = 'calcul'; info.setText('estimation du coût…');
      void this.service.estimer(duel, chemins, pret).then(x => { this.estimation = x; info.setText(this.texteEstimation(pret.length, chemins.length)); });
    } else info.setText(this.texteEstimation(pret.length, chemins.length));
    const b = pied.createEl('button', { cls: 'mod-cta', text: this.enCours ? 'En cours…' : 'Lancer' });
    b.disabled = !!this.enCours || !chemins.length || pret.length < 2;
    if (this.enCours) pied.createSpan({ cls: 'mt-banc-mut', text: this.enCours });
    b.onclick = async () => {
      this.enCours = 'préparation…'; void this.dessiner();
      try {
        const nouveaux = await this.service.lancer(duel, chemins, pret, m => { this.enCours = m; const s = this.contentEl.querySelector('.mt-banc-lancer .mt-banc-mut:last-child'); if (s) s.setText(m); });
        this.essais = await this.service.lire();
        if (nouveaux[0]) this.affiche = { essai: nouveaux[0].id, bloc: 0 };
        new Notice(`Banc d'essai : ${nouveaux.length} ${duel.agent === 'guide' ? 'exercice(s)' : 'texte(s)'} prêt(s) à comparer.`, 5000);
      } catch (e: any) { new Notice("Banc d'essai : " + (e?.message ?? e), 8000); }
      this.enCours = ''; void this.dessiner();
    };
  }

  private texteEstimation(n: number, t: number) {
    const x = this.estimation;
    const e = x === undefined ? '' : x === 'calcul' ? 'estimation du coût…' : x === null ? 'coût inconnu pour un des modèles' : `coût estimé ≈ ${dollars(x)}`;
    return `${n} modèles × ${t} texte(s)${e ? ' · ' + e : ''}`;
  }

  // ── réponses côte à côte : à choisir d'abord, puis noms révélés
  private comparaison(c: HTMLElement, essais: EssaiBanc[], duel: DefDuel) {
    const guide = duel.agent === 'guide';
    const ordre = [...essais].sort((a, b) => (a.choix === null ? 0 : 1) - (b.choix === null ? 0 : 1) || b.date.localeCompare(a.date));
    let e = essais.find(x => x.id === this.affiche?.essai) ?? ordre[0];
    const bloc = Math.min(this.affiche?.essai === e.id ? this.affiche.bloc : 0, e.blocs.length - 1);
    const z = c.createDiv({ cls: 'mt-banc-comparaison' });
    const tete = z.createDiv({ cls: 'mt-banc-ligne' });
    const i = ordre.indexOf(e);
    tete.createEl('button', { text: '◀' }).onclick = () => { this.affiche = { essai: ordre[(i - 1 + ordre.length) % ordre.length].id, bloc: 0 }; void this.dessiner(); };
    tete.createSpan({ cls: 'mt-banc-titre', text: `${guide ? 'Exercice' : 'Texte'} ${i + 1} / ${ordre.length} — ${e.titre ?? e.texte.split('/').pop()!.replace(/\.md$/, '')}` });
    tete.createEl('button', { text: '▶' }).onclick = () => { this.affiche = { essai: ordre[(i + 1) % ordre.length].id, bloc: 0 }; void this.dessiner(); };
    tete.createSpan({ cls: 'mt-banc-mut', text: `${guide ? '' : `bloc ${bloc + 1} sur ${e.blocs.length} · `}${e.choix === null ? 'à choisir' : 'choisi'}` });

    const b = e.blocs[bloc];
    if (guide) {
      const d = z.createEl('details', { cls: 'mt-banc-original' });
      d.createEl('summary', { cls: 'mt-banc-mut', text: 'Énoncé de l\'exercice (tel quel)' });
      d.createDiv({ cls: 'mt-banc-texte', text: b.original });
    } else {
      const o = z.createDiv({ cls: 'mt-banc-original' });
      o.createDiv({ cls: 'mt-banc-mut', text: 'Original (tel quel)' });
      o.createDiv({ cls: 'mt-banc-texte', text: b.original });
    }

    const cols = z.createDiv({ cls: 'mt-banc-colonnes' });
    cols.style.gridTemplateColumns = `repeat(${e.ordre.length}, minmax(0, 1fr))`;
    e.ordre.forEach((idx, col) => {
      const k = cols.createDiv({ cls: 'mt-banc-colonne' + (e.choix === idx ? ' mt-banc-gagne' : '') });
      const nom = e.choix === null ? LETTRES[col] : `${LETTRES[col]} · ${e.concurrents[idx].nom}${e.choix === idx ? ' ✓' : ''}`;
      k.createEl('h4', { text: nom });
      if (guide) this.rendu(k.createDiv({ cls: 'mt-banc-rendu markdown-rendered' }), b.sorties[idx], e.texte);
      else this.sortie(k.createDiv({ cls: 'mt-banc-texte' }), b.original, b.sorties[idx]);
      if (e.choix === null) {
        k.createEl('button', { text: `${LETTRES[col]} est la meilleure` }).onclick = async () => {
          await this.service.choisir(e.id, idx); this.essais = await this.service.lire(); void this.dessiner();
        };
      } else {
        const m = e.mesures[idx], s = e.blocs.map(x => x.sorties[idx]);
        if (guide) {
          k.createDiv({ cls: 'mt-banc-mut', text: [...(s[0]?.alertes ?? []), m ? secondes(m.ms) : '', m ? dollars(m.cout) : '', e.concurrents[idx].modele].filter(Boolean).join(' · ') });
          return;
        }
        const nb = s.reduce((n, x, j) => n + (x?.statut === 'ok' ? changements(diffMots(e.blocs[j].original, x.texte)) : 0), 0);
        const reecrits = s.filter((x, j) => x?.statut === 'ok' && partReecrite(e.blocs[j].original, x.texte) > SEUIL_REFORMULE).length;
        const echecs = s.filter(x => x?.statut === 'echec').length;
        k.createDiv({ cls: 'mt-banc-mut', text: [`${nb} changements`, reecrits ? `⚠ ${reecrits} bloc(s) reformulé(s)` : '', echecs ? `${echecs} échec(s)` : '', m ? secondes(m.ms) : '', m ? dollars(m.cout) : '', e.concurrents[idx].modele].filter(Boolean).join(' · ') });
      }
    });
    const nav = z.createDiv({ cls: 'mt-banc-ligne' });
    if (!guide) nav.createEl('button', { text: '◀ Bloc précédent' }).onclick = () => { this.affiche = { essai: e.id, bloc: Math.max(0, bloc - 1) }; void this.dessiner(); };
    if (!guide) {
      nav.createEl('button', { text: 'Bloc suivant ▶' }).onclick = () => { this.affiche = { essai: e.id, bloc: Math.min(e.blocs.length - 1, bloc + 1) }; void this.dessiner(); };
      nav.createSpan({ cls: 'mt-banc-mut', text: 'ton choix vaut pour tout le texte' });
    }
    if (e.choix !== null) {
      const x = nav.createEl('button', { cls: 'clickable-icon', attr: { 'aria-label': 'Annuler mon choix' } }); setIcon(x, 'undo-2');
      x.onclick = async () => { await this.service.choisir(e.id, null); this.essais = await this.service.lire(); void this.dessiner(); };
    }
  }

  /** Guide : rendu comme dans la note (Markdown d'Obsidian). */
  private rendu(el: HTMLElement, s: SortieBanc | undefined, chemin: string) {
    if (!s) { el.createSpan({ cls: 'mt-banc-mut', text: 'pas de réponse' }); return; }
    if (s.statut === 'echec') { el.createSpan({ cls: 'mt-banc-echec', text: s.alertes[0] ?? 'Échec' }); return; }
    void MarkdownRenderer.render(this.app, s.texte, el, chemin, this);
  }

  private sortie(el: HTMLElement, original: string, s: SortieBanc | undefined) {
    if (!s) { el.createSpan({ cls: 'mt-banc-mut', text: 'pas de réponse' }); return; }
    if (s.statut === 'echec') { el.createSpan({ cls: 'mt-banc-echec', text: s.alertes[0] ?? 'Échec' }); return; }
    if (s.statut === 'aucune') { el.createSpan({ cls: 'mt-banc-mut', text: 'Aucune correction.' }); return; }
    for (const op of diffMots(original, s.texte)) {
      if (op.type === 'egal') el.appendText(op.texte);
      else el.createEl(op.type === 'moins' ? 'del' : 'ins', { text: op.texte });
    }
  }

  // ── score du duel : par concurrent, sur les textes déjà choisis
  private score(c: HTMLElement, duel: DefDuel, essais: EssaiBanc[]) {
    const s = c.createDiv({ cls: 'mt-banc-case' });
    s.createDiv({ cls: 'mt-banc-titre', text: `Score — ${duel.titre}` });
    const noms = duel.concurrents.map(x => x.nom);
    const memes = essais.filter(e => e.concurrents.map(x => x.nom).join('|') === noms.join('|'));
    const sc = scoreDuel(memes, noms.length);
    const g = s.createDiv({ cls: 'mt-banc-score' });
    for (const h of ['Modèle', 'Choisi', 'Temps moyen', 'Coût total']) g.createSpan({ cls: 'mt-banc-mut', text: h });
    noms.forEach((n, i) => {
      g.createSpan({ text: n }); g.createSpan({ text: `${sc[i].choisi} / ${sc[i].votes}` });
      g.createSpan({ text: sc[i].votes ? secondes(sc[i].msMoyen) : '—' }); g.createSpan({ text: sc[i].votes ? dollars(sc[i].cout) : '—' });
    });
  }
}
