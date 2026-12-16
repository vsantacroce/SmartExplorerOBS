// ─ Module : ui/pastille
// Rôle : pastille ✦ dans la marge gauche dès qu'une sélection non vide existe ; ouvre le menu des options.
// Entrées : sélection de l'éditeur. · Sorties : clic → callback d'ouverture du menu.
// Dépendances : CodeMirror uniquement.
// Invariants : aucune dépendance à Obsidian ni aux options.
import { EditorView, ViewPlugin, ViewUpdate } from '@codemirror/view';

export type OuvrirMenu = (view: EditorView, ancre: HTMLElement, evt: MouseEvent) => void;

export function pastille(ouvrir: OuvrirMenu) {
  return ViewPlugin.fromClass(class {
    dom: HTMLElement;
    constructor(readonly view: EditorView) {
      this.dom = document.createElement('div');
      this.dom.className = 'mtb-pastille';
      this.dom.setAttribute('aria-label', 'SmartExplorerOBS');
      this.dom.textContent = '✦';
      this.dom.style.display = 'none';
      this.dom.addEventListener('mousedown', e => { e.preventDefault(); e.stopPropagation(); });
      this.dom.addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); ouvrir(this.view, this.dom, e); });
      view.dom.appendChild(this.dom);
      this.placer();
    }
    update(u: ViewUpdate) {
      if (u.selectionSet || u.docChanged || u.geometryChanged || u.viewportChanged || u.focusChanged) this.placer();
    }
    placer() {
      const sel = this.view.state.selection.main;
      if (sel.empty) { this.dom.style.display = 'none'; return; }
      this.view.requestMeasure({
        read: v => {
          const c = v.coordsAtPos(sel.from, 1);
          const base = v.dom.getBoundingClientRect();
          const contenu = v.contentDOM.getBoundingClientRect();
          return c ? { top: c.top - base.top, left: Math.max(2, contenu.left - base.left - 26), h: c.bottom - c.top } : null;
        },
        write: (m) => {
          if (!m) { this.dom.style.display = 'none'; return; }
          this.dom.style.display = 'flex';
          this.dom.style.top = `${m.top + Math.max(0, (m.h - 20) / 2)}px`;
          this.dom.style.left = `${m.left}px`;
        },
      });
    }
    destroy() { this.dom.remove(); }
  });
}
