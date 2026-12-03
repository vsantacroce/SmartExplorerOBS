// ─ Module : ui/cartes
// Rôle : cartes sous les blocs — StateField CodeMirror 6 (widgets de bloc) + rendu DOM, piloté par le Controleur du moteur.
// Entrées : effets ajouterCartes/majCarte/retirerCarte. · Sorties : décorations, boutons appelant le Controleur.
// Dépendances : CodeMirror, core (types), noyau/preparation (type). Aucune dépendance à Obsidian ni aux options.
// Invariants : le rendu dépend de l'étape de la carte, jamais d'une option importée ; positions suivies via mapPos.
import { EditorState, StateEffect, StateField, Transaction } from '@codemirror/state';
import { Decoration, DecorationSet, EditorView, WidgetType } from '@codemirror/view';
import type { Lien } from '../core/concepts';
import type { PropositionFormule } from '../core/formules';
import type { BlocPrepare } from '../noyau/preparation';
import { restaurer } from '../core/protection';
import { diffLignes, hunks } from '../core/diff';

export type ActionCarte = 'correction' | 'resume' | 'concepts' | 'prompt_libre' | 'plans' | 'formules';
export type Etape = 'chargement' | 'elements' | 'suggestion' | 'echec' | 'aucune';

export interface Element { texte: string; actif: boolean; impose: boolean; detail?: string; }

export interface Carte {
  id: string;
  action: ActionCarte;
  from: number; to: number;
  original: string;
  bloc: BlocPrepare;
  etape: Etape;
  suggestion: string;
  alertes: string[];
  message?: string;            // texte de chargement / échec
  elements?: Element[];
  retire?: string[];
  liens?: Lien[];
  formules?: PropositionFormule[];     // option Formules : propositions contrôlées, parallèles aux elements
  auto?: { faites: string[] };         // passage automatique : passes déjà faites sur ce passage (balise invisible)
  profil?: string;
  consigne?: string;           // prompt libre d'origine
  modifie: boolean;
  promptOuvert?: boolean;
  version: number;
  ancre?: number;              // fin de la ligne qui contient la fin du bloc (position du widget)
}

/** Ce que la carte demande au moteur. */
export interface Controleur {
  accepter(view: EditorView, id: string): void;
  annuler(view: EditorView, id: string): void;
  prompt(view: EditorView, id: string, consigne: string): void;
  reessayer(view: EditorView, id: string): void;
  tentativeExtra(view: EditorView, id: string): void;
  reproposerElements(view: EditorView, id: string): void;
  lancerResume(view: EditorView, id: string): void;
  reintegrer(view: EditorView, id: string, idee: string): void;
  revenirElements(view: EditorView, id: string): void;
  basculerLien(view: EditorView, id: string, index: number): void;
  ajouterLien(view: EditorView, id: string, passage: string): void;
  modifierElements(view: EditorView, id: string, elements: Element[]): void;
  brouillon(id: string, texte: string): void;
  texteCourant(id: string): string | undefined;
}

export const ajouterCartes = StateEffect.define<Carte[]>();
export const majCarte = StateEffect.define<Partial<Carte> & { id: string }>();
export const retirerCarte = StateEffect.define<string>();

export interface EtatCartes { cartes: Carte[]; }

function mapper(c: Carte, tr: Transaction): Carte {
  if (!tr.docChanged) return c;
  let modifie = c.modifie;
  tr.changes.iterChangedRanges((fA, tA) => { if (fA < c.to && tA > c.from) modifie = true; });
  const from = tr.changes.mapPos(c.from, 1), to = Math.max(from, tr.changes.mapPos(c.to, -1));
  return modifie !== c.modifie ? { ...c, from, to, modifie, version: c.version + 1 } : { ...c, from, to };
}

export function champCartes(ctrl: Controleur) {
  const champ = StateField.define<EtatCartes>({
    create: () => ({ cartes: [] }),
    update(v, tr) {
      let cartes = v.cartes.map(c => mapper(c, tr));
      for (const e of tr.effects) {
        if (e.is(ajouterCartes)) cartes = [...cartes.filter(c => !e.value.some(n => n.id === c.id)), ...e.value];
        else if (e.is(majCarte)) cartes = cartes.map(c => c.id === e.value.id ? { ...c, ...e.value, version: c.version + 1 } : c);
        else if (e.is(retirerCarte)) cartes = cartes.filter(c => c.id !== e.value);
      }
      const len = tr.state.doc.length;
      cartes = cartes.map(c => { const a = tr.state.doc.lineAt(Math.min(c.to, len)).to; return a === c.ancre ? c : { ...c, ancre: a }; });
      const inchange = cartes.length === v.cartes.length && cartes.every((c, i) => c === v.cartes[i]);
      return inchange ? v : { cartes };
    },
    provide: f => EditorView.decorations.from(f, v => decorations(v, ctrl)),
  });
  return champ;
}

let champCourant: StateField<EtatCartes> | null = null;
export function enregistrerChamp(c: StateField<EtatCartes>) { champCourant = c; }
export function cartesDe(state: EditorState): Carte[] {
  return champCourant ? state.field(champCourant, false)?.cartes ?? [] : [];
}

function decorations(v: EtatCartes, ctrl: Controleur): DecorationSet {
  const items: { from: number; to: number; deco: Decoration }[] = [];
  for (const c of v.cartes) {
    if (c.to > c.from) items.push({ from: c.from, to: c.to, deco: Decoration.mark({ class: 'mtb-bloc' + (c.modifie ? ' mtb-bloc-modifie' : '') }) });
    const a = c.ancre ?? c.to;
    items.push({ from: a, to: a, deco: Decoration.widget({ widget: new CarteWidget(c, ctrl), block: true, side: 1 }) });
  }
  return Decoration.set(items.map(i => i.deco.range(i.from, i.to)), true);
}

// ───────────────────────── Rendu ─────────────────────────

const TITRES: Record<ActionCarte, string> = { correction: 'Correction', resume: 'Résumé', concepts: 'Concepts', prompt_libre: 'Prompt libre', plans: 'Plan', formules: 'Formules' };

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, texte?: string): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag); if (cls) e.className = cls; if (texte !== undefined) e.textContent = texte; return e;
}
function bouton(parent: HTMLElement, texte: string, cls: string, f: () => void) {
  const b = el('button', 'mtb-btn ' + cls, texte);
  b.addEventListener('mousedown', e => e.preventDefault());
  b.addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); f(); });
  parent.appendChild(b); return b;
}
function autoHauteur(t: HTMLTextAreaElement) { t.style.height = 'auto'; t.style.height = Math.max(60, t.scrollHeight + 2) + 'px'; }

export class CarteWidget extends WidgetType {
  constructor(readonly c: Carte, readonly ctrl: Controleur) { super(); }
  eq(o: CarteWidget) { return o.c.id === this.c.id && o.c.version === this.c.version; }
  ignoreEvent() { return true; }
  get estimatedHeight() { return 160; }

  toDOM(view: EditorView): HTMLElement {
    const c = this.c, k = this.ctrl;
    const root = el('div', `mtb-carte mtb-${c.action} mtb-etape-${c.etape}`);
    root.dataset.id = c.id;
    const tete = el('div', 'mtb-tete');
    // Un profil nommé « Résumé … » n'a pas besoin du préfixe « Résumé · » (évite « Résumé · Résumé Fiche »).
    const titre = c.profil && c.profil.toLowerCase().startsWith(TITRES[c.action].toLowerCase()) ? c.profil : TITRES[c.action] + (c.profil ? ` · ${c.profil}` : '');
    tete.appendChild(el('span', 'mtb-titre', titre));
    root.appendChild(tete);
    if (c.modifie) root.appendChild(el('div', 'mtb-alerte', 'Le texte d\'origine a été modifié depuis la suggestion : « Accepter » remplacera la version actuelle.'));
    for (const a of c.alertes) root.appendChild(el('div', 'mtb-alerte', a));

    const actions = el('div', 'mtb-actions');
    switch (c.etape) {
      case 'chargement': {
        root.appendChild(el('div', 'mtb-chargement', c.message ?? 'Claude travaille…'));
        bouton(actions, 'Annuler', 'mtb-annuler', () => k.annuler(view, c.id));
        break;
      }
      case 'aucune': {
        root.appendChild(el('div', 'mtb-info', c.message ?? 'Aucune modification proposée.'));
        if (c.action === 'correction') bouton(actions, 'Tentative Extra', 'mtb-prompt', () => k.tentativeExtra(view, c.id));
        bouton(actions, 'Fermer', 'mtb-annuler', () => k.annuler(view, c.id));
        break;
      }
      case 'echec': {
        root.appendChild(el('div', 'mtb-erreur', c.message ?? 'Échec.'));
        bouton(actions, 'Réessayer', 'mtb-prompt', () => k.reessayer(view, c.id));
        if (c.action === 'correction') bouton(actions, 'Tentative Extra', 'mtb-prompt', () => k.tentativeExtra(view, c.id));
        bouton(actions, 'Fermer', 'mtb-annuler', () => k.annuler(view, c.id));
        break;
      }
      case 'elements': this.rendreElements(root, actions, view); break;
      case 'suggestion':
        if (c.action === 'concepts') this.rendreConcepts(root, actions, view);
        else this.rendreSuggestion(root, actions, view);
        break;
    }
    root.appendChild(actions);
    if (c.etape === 'suggestion' && c.action !== 'concepts') this.rendrePrompt(root, view);
    return root;
  }

  private rendreSuggestion(root: HTMLElement, actions: HTMLElement, view: EditorView) {
    const c = this.c, k = this.ctrl;
    const zone = el('textarea', 'mtb-texte');
    zone.value = k.texteCourant(c.id) ?? c.suggestion; zone.spellcheck = true;
    zone.addEventListener('input', () => { k.brouillon(c.id, zone.value); autoHauteur(zone); });
    zone.addEventListener('keydown', e => e.stopPropagation());
    if (c.action === 'plans') {
      // Plan : on ne montre que ce qui change (ancien titre → nouveau titre, éditable) — le texte complet reste accessible dessous.
      this.rendreDiffPlan(root, zone);
      const d = el('details', 'mtb-retire');
      d.appendChild(el('summary', '', 'Texte complet (contrôle total)'));
      d.appendChild(zone);
      requestAnimationFrame(() => autoHauteur(zone));
      root.appendChild(d);
    } else {
      requestAnimationFrame(() => autoHauteur(zone));
      root.appendChild(zone);
    }
    if (c.action === 'resume' && c.retire?.length) {
      const d = el('details', 'mtb-retire');
      d.appendChild(el('summary', '', `Retiré (${c.retire.length}) — clic pour réintégrer`));
      const ul = el('ul');
      for (const idee of c.retire) {
        const li = el('li', 'mtb-idee', idee);
        li.addEventListener('click', () => k.reintegrer(view, c.id, idee));
        ul.appendChild(li);
      }
      d.appendChild(ul); root.appendChild(d);
    }
    bouton(actions, 'Accepter', 'mtb-accepter mod-cta', () => k.accepter(view, c.id));
    bouton(actions, 'Annuler', 'mtb-annuler', () => k.annuler(view, c.id));
    bouton(actions, 'Prompt…', 'mtb-prompt', () => { const p = root.querySelector('.mtb-ligne-prompt') as HTMLElement; p?.classList.toggle('mtb-ouvert'); (p?.querySelector('input') as HTMLInputElement)?.focus(); });
    if (c.action === 'correction') bouton(actions, 'Tentative Extra', 'mtb-secondaire', () => k.tentativeExtra(view, c.id));
    if (c.action === 'resume') bouton(actions, 'Éléments clés', 'mtb-secondaire', () => k.revenirElements(view, c.id));
  }

  /** Carte Plan : uniquement les changements, en paires « avant → après » ; chaque ligne nouvelle est éditable et réécrit le texte proposé. */
  private rendreDiffPlan(root: HTMLElement, zone: HTMLTextAreaElement) {
    const c = this.c, k = this.ctrl;
    const texte = () => k.texteCourant(c.id) ?? c.suggestion;
    root.appendChild(el('div', 'mtb-info', 'Seuls les changements sont montrés : à gauche le titre actuel, à droite ce qu\'il devient (modifiable). Le reste de la note n\'est pas touché.'));
    const liste = el('div', 'mtb-plan-diff');
    const MARQUE = /^%% *plan: *[A-Za-z0-9_-]+ *%%$/;
    for (const h of hunks(diffLignes(c.original, texte()))) {
      const bloc = el('div', 'mtb-plan-hunk');
      for (const l of h.moins.filter(x => x.trim())) bloc.appendChild(el('div', 'mtb-plan-avant', l));
      for (const p of h.plus) {
        if (!p.ligne.trim()) continue;
        if (MARQUE.test(p.ligne.trim())) { bloc.appendChild(el('div', 'mtb-plan-marque', p.ligne.trim())); continue; }
        const ligne = el('div', 'mtb-plan-apres');
        ligne.appendChild(el('span', 'mtb-plan-fleche', '→'));
        const input = el('input', 'mtb-input mtb-plan-input'); input.type = 'text'; input.value = p.ligne;
        input.dataset.attendu = p.ligne;
        input.addEventListener('keydown', ev => ev.stopPropagation());
        input.addEventListener('change', () => {
          const lignes = texte().split('\n');
          // La ligne a pu bouger si le texte complet a été édité : on la retrouve par sa valeur quand l'index ne colle plus.
          let i = p.index;
          if (lignes[i] !== input.dataset.attendu) i = lignes.indexOf(input.dataset.attendu!);
          if (i < 0) return;
          lignes[i] = input.value;
          input.dataset.attendu = input.value;
          const nouveau = lignes.join('\n');
          k.brouillon(c.id, nouveau); zone.value = nouveau;
        });
        ligne.appendChild(input);
        bloc.appendChild(ligne);
      }
      if (bloc.childElementCount) liste.appendChild(bloc);
    }
    root.appendChild(liste);
  }

  private rendrePrompt(root: HTMLElement, view: EditorView) {
    const c = this.c;
    const ligne = el('div', 'mtb-ligne-prompt');
    const input = el('input', 'mtb-input'); input.type = 'text'; input.placeholder = 'Ta consigne pour ce bloc (ex. : plus concis)';
    const envoyer = () => { const v = input.value.trim(); if (v) this.ctrl.prompt(view, c.id, v); };
    input.addEventListener('keydown', e => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); envoyer(); } });
    ligne.appendChild(input);
    bouton(ligne, 'Envoyer', 'mtb-prompt', envoyer);
    root.appendChild(ligne);
  }

  private rendreElements(root: HTMLElement, actions: HTMLElement, view: EditorView) {
    const c = this.c, k = this.ctrl;
    const formules = c.action === 'formules';
    root.appendChild(el('div', 'mtb-info', formules
      ? 'Formules repérées — décoche ce qui n\'en est pas une, corrige le nom si besoin (la fiche s\'appellera « Nom (formule) »), puis valide.'
      : 'Éléments clés à garder dans le résumé — décoche ce qui ne compte pas, ajoute ce qui manque.'));
    const liste = el('div', 'mtb-elements');
    const els = c.elements ?? [];
    els.forEach((e, i) => {
      const lab = el('label', 'mtb-element' + (e.impose ? ' mtb-impose' : '') + (e.actif ? '' : ' mtb-inactif'));
      const cb = el('input'); cb.type = 'checkbox'; cb.checked = e.actif; cb.disabled = e.impose;
      cb.addEventListener('change', () => { els[i] = { ...els[i], actif: cb.checked }; lab.classList.toggle('mtb-inactif', !cb.checked); k.modifierElements(view, c.id, els); });
      lab.appendChild(cb);
      if (formules) {
        // Nom éditable : c'est lui qui nomme la fiche.
        const nom = el('input', 'mtb-input mtb-element-nom'); nom.type = 'text'; nom.value = e.texte;
        nom.addEventListener('keydown', ev => ev.stopPropagation());
        nom.addEventListener('change', () => { els[i] = { ...els[i], texte: nom.value }; k.modifierElements(view, c.id, els); });
        lab.appendChild(nom);
      } else {
        lab.appendChild(el('span', '', e.texte + (e.impose ? ' (marqué)' : '')));
      }
      if (e.detail) lab.appendChild(el('span', 'mtb-element-detail', e.detail));
      liste.appendChild(lab);
    });
    root.appendChild(liste);
    if (!formules) {
      const ajout = el('div', 'mtb-ligne-prompt mtb-ouvert');
      const input = el('input', 'mtb-input'); input.type = 'text'; input.placeholder = 'Ajouter un élément clé';
      const ajouter = () => { const v = input.value.trim(); if (!v) return; els.push({ texte: v, actif: true, impose: false }); k.modifierElements(view, c.id, els); input.value = ''; };
      input.addEventListener('keydown', e => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); ajouter(); } });
      ajout.appendChild(input); bouton(ajout, 'Ajouter', 'mtb-secondaire', ajouter);
      root.appendChild(ajout);
    }
    bouton(actions, formules ? 'Valider les formules' : 'Résumer', 'mtb-accepter mod-cta', () => k.lancerResume(view, c.id));
    if (!formules) bouton(actions, 'Reproposer', 'mtb-prompt', () => k.reproposerElements(view, c.id));
    bouton(actions, 'Annuler', 'mtb-annuler', () => k.annuler(view, c.id));
  }

  private rendreConcepts(root: HTMLElement, actions: HTMLElement, view: EditorView) {
    const c = this.c, k = this.ctrl;
    root.appendChild(el('div', 'mtb-info', 'Clic sur un lien pour le retirer ou le remettre. Pour lier autre chose : sélectionne un passage ci-dessous, puis « Ajouter un concept ».'));
    const apercu = el('div', 'mtb-apercu');
    const t = c.bloc.protege; let pos = 0;
    (c.liens ?? []).forEach((l, i) => {
      apercu.appendChild(document.createTextNode(restaurer(t.slice(pos, l.debut), c.bloc.zones)));
      const s = el('span', 'mtb-lien' + (l.actif ? '' : ' mtb-inactif') + (l.source === 'ia' ? ' mtb-lien-ia' : '') + (l.source === 'manuel' ? ' mtb-lien-manuel' : ''), l.texte);
      s.title = `→ [[${l.concept}]]` + (l.source === 'ia' ? ' (formulation différente, proposée par l\'IA)' : l.source === 'manuel' ? ' (ajouté à la main — la note concept sera créée au premier clic dans Obsidian)' : '');
      s.addEventListener('click', () => k.basculerLien(view, c.id, i));
      apercu.appendChild(s); pos = l.fin;
    });
    apercu.appendChild(document.createTextNode(restaurer(t.slice(pos), c.bloc.zones)));
    root.appendChild(apercu);
    bouton(actions, 'Accepter', 'mtb-accepter mod-cta', () => k.accepter(view, c.id));
    bouton(actions, 'Annuler', 'mtb-annuler', () => k.annuler(view, c.id));
    // Le mousedown des boutons fait preventDefault : la sélection dans l'aperçu survit au clic.
    bouton(actions, 'Ajouter un concept', 'mtb-secondaire', () => {
      const sel = window.getSelection();
      const dedans = !!sel && !sel.isCollapsed && sel.rangeCount > 0 && apercu.contains(sel.getRangeAt(0).commonAncestorContainer);
      k.ajouterLien(view, c.id, dedans ? sel!.toString() : '');
    });
  }
}

/** Position de fin de ligne pour poser un widget de bloc proprement. */
export function finDeLigne(state: EditorState, pos: number): number { return state.doc.lineAt(pos).to; }
