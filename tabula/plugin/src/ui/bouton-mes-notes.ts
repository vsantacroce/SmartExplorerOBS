// ─ Module : ui/bouton-mes-notes
// Rôle : bouton flottant ✍️ dans la marge gauche de l'éditeur : il suit la souris, ligne par ligne ; un clic insère un
//        bloc « ✍️ Mes notes » après la ligne survolée et y pose le curseur, prêt à écrire.
// Entrées : mouvements de la souris sur l'éditeur. · Sorties : insertion du bloc dans le document (une seule transaction).
// Dépendances : CodeMirror, core/mesnotes.
// Invariants : le bouton n'écrit qu'au clic ; l'insertion n'efface rien ; pas de bouton sur l'en-tête de propriétés,
//              un bloc de code ou une formule en bloc.
import { EditorView, ViewPlugin } from '@codemirror/view';
import { insertionMesNotes } from '../core/mesnotes';

export function boutonMesNotes() {
  return ViewPlugin.fromClass(class {
    dom: HTMLElement;
    ligne = -1;                     // numéro (à partir de 1) de la ligne survolée, -1 : aucune
    cache: number | null = null;
    constructor(readonly view: EditorView) {
      this.dom = document.createElement('div');
      this.dom.className = 'mtb-bouton-mes-notes';
      this.dom.setAttribute('aria-label', 'Ajouter un bloc « ✍️ Mes notes » ici');
      this.dom.textContent = '✍️';
      this.dom.style.display = 'none';
      this.dom.addEventListener('mousedown', e => { e.preventDefault(); e.stopPropagation(); });
      this.dom.addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); this.inserer(); });
      this.dom.addEventListener('mouseenter', () => { if (this.cache !== null) { window.clearTimeout(this.cache); this.cache = null; } });
      view.dom.appendChild(this.dom);
      view.dom.addEventListener('mousemove', this.bouge);
      view.dom.addEventListener('mouseleave', this.sort);
    }
    bouge = (e: MouseEvent) => {
      if (e.target === this.dom) return;
      const contenu = this.view.contentDOM.getBoundingClientRect();
      if (e.clientY < contenu.top || e.clientY > contenu.bottom) return;
      const pos = this.view.posAtCoords({ x: contenu.left + 4, y: e.clientY }, false);
      const doc = this.view.state.doc, ligne = doc.lineAt(pos);
      const lignes: string[] = []; for (let i = 1; i <= doc.lines; i++) lignes.push(doc.line(i).text);
      if (!insertionMesNotes(lignes, ligne.number - 1)) { this.dom.style.display = 'none'; this.ligne = -1; return; }
      this.ligne = ligne.number;
      const c = this.view.coordsAtPos(ligne.from, 1);
      if (!c) { this.dom.style.display = 'none'; return; }
      const base = this.view.dom.getBoundingClientRect();
      this.dom.style.display = 'flex';
      this.dom.style.top = `${c.top - base.top + Math.max(0, (c.bottom - c.top - 20) / 2)}px`;
      this.dom.style.left = `${Math.max(2, contenu.left - base.left - 52)}px`;      // à gauche de la pastille ✦ (qui est à -26)
    };
    sort = () => { this.cache = window.setTimeout(() => { this.dom.style.display = 'none'; this.ligne = -1; }, 400); };
    inserer() {
      const doc = this.view.state.doc;
      if (this.ligne < 1 || this.ligne > doc.lines) return;
      const lignes: string[] = []; for (let i = 1; i <= doc.lines; i++) lignes.push(doc.line(i).text);
      const ins = insertionMesNotes(lignes, this.ligne - 1);
      if (!ins) return;
      const ou = ins.apresLigne < 0 ? 0 : doc.line(ins.apresLigne + 1).to;
      this.view.dispatch({ changes: { from: ou, insert: ins.texte }, selection: { anchor: ou + ins.curseur }, scrollIntoView: true });
      this.view.focus();
      this.dom.style.display = 'none';
    }
    destroy() {
      this.view.dom.removeEventListener('mousemove', this.bouge);
      this.view.dom.removeEventListener('mouseleave', this.sort);
      if (this.cache !== null) window.clearTimeout(this.cache);
      this.dom.remove();
    }
  });
}
