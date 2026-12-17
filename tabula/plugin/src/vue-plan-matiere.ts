// ─ Module : vue-plan-matiere (app)
// Rôle : onglet « Plan de la matière » de l'Arbre — avancement, bouton d'étape (documents choisis dans la structure Moodle, puis analyses,
//        analyse sur le moment, aperçu à valider), arbre du plan en gris / noir / orange, corrections à la main, À rattacher.
// Entrées : cours, service du plan. · Sorties : affichage ; écritures par le service seulement.
// Dépendances : obsidian, charte, plan-matiere (service), core/plan-*.
// Invariants : rien n'est écrit sans un clic sur Valider ou une correction à la main ; un appel à l'IA est annoncé avant.
import { App, Menu, Modal, Notice, Setting, TFile } from 'obsidian';
import { CHARTE } from './charte';
import type { PlanMatiereService, PropositionEtape } from './plan-matiere';
import { caseSuivante, libelleBouton, marqueDocument, type DocEtape, type EtatCase } from './core/plan-etapes';
import type { Branche, Ligne } from './core/arbre';
import { pasVue, planVide, type PartiePlan, type PlanMatiere } from './core/plan-matiere';
import { decrireOperation, type ActionMain } from './core/plan-operations';

class ModalSaisie extends Modal {
  constructor(app: App, private titre: string, private valeur: string, private ok: (v: string) => void) { super(app); }
  onOpen() {
    this.titleEl.setText(this.titre);
    let v = this.valeur;
    new Setting(this.contentEl).addText(t => { t.setValue(v).onChange(x => (v = x)); window.setTimeout(() => t.inputEl.select(), 0);
      t.inputEl.addEventListener('keydown', e => { if (e.key === 'Enter') { this.close(); if (v.trim()) this.ok(v.trim()); } }); })
      .addButton(b => b.setButtonText('OK').setCta().onClick(() => { this.close(); if (v.trim()) this.ok(v.trim()); }));
  }
  onClose() { this.contentEl.empty(); }
}

const symbole = (p: PartiePlan) => (p.etat === 'supprime' ? '✕' : p.aVerifier ? '⚠' : p.etat === 'repousse' ? '↪' : p.etat === 'vu' ? '●' : '○');
const seances = (n: number[]) => n.map(x => 'S' + x).join(', ');

/** Étape en cours, gardée par l'Arbre (elle survit aux redessins) : choix des documents, puis suite (analyses, mise à jour). */
export interface PiloteEtape {
  enCours: { p: PropositionEtape; phase: 'documents' | 'suite' } | null;
  demarrer(numero: number): void;            // prépare l'étape : choix des documents dans la structure Moodle
  documents(): void;                         // retour au choix des documents
  suite(p: PropositionEtape): void;          // documents choisis : panneaux analyses et mise à jour
  garder(p: PropositionEtape): void;         // proposition à jour (après une analyse)
  finir(): void;                             // étape validée ou abandonnée
}

export async function dessinerPlanMatiere(app: App, conteneur: HTMLElement, cours: string, service: PlanMatiereService, rafraichir: () => void, pilote: PiloteEtape, structure: Branche[]): Promise<void> {
  conteneur.empty();
  conteneur.addClass('mt-plan');
  const plan = await service.lire(cours);
  const st = await service.etapes(cours);
  if (!st) { conteneur.createEl('p', { cls: 'mt-arbre-vide', text: `Pas de note « Moodle — ${cours} » : planifiez d'abord le cours dans SmartExplorerMoodle (onglet Plan de cours de Brave).` }); return; }

  // ── En-tête : avancement, bouton d'étape, annuler
  const tete = conteneur.createDiv({ cls: 'mt-plan-tete' });
  const actives = (plan?.parties ?? []).filter(p => p.etat !== 'supprime'), vues = actives.filter(p => p.etat === 'vu').length;
  const ligne = tete.createDiv({ cls: 'mt-plan-avancement' });
  ligne.createSpan({ text: plan ? `${vues} / ${actives.length} parties vues` : 'Pas encore de plan' });
  if (plan?.etapeValidee !== null && plan?.etapeValidee !== undefined)
    ligne.createSpan({ cls: 'mt-plan-etape', text: plan.etapeValidee === 0 ? 'semaine 0 validée' : `étape ${plan.etapeValidee} / ${st.etapes.length} validée` });
  const barre = tete.createDiv({ cls: 'mt-plan-barre' });
  barre.createDiv().style.width = (actives.length ? Math.round((100 * vues) / actives.length) : 0) + '%';
  const prochaine = plan?.etapeValidee === null || plan?.etapeValidee === undefined ? 0 : plan.etapeValidee + 1;
  const etape = prochaine === 0 ? null : st.etapes.find(e => e.numero === prochaine) ?? null;
  const boutons = tete.createDiv({ cls: 'mt-plan-boutons' });
  if (prochaine > 0 && !etape) boutons.createSpan({ cls: 'mt-plan-fini', text: 'Toutes les étapes de Moodle sont validées.' });
  else {
    const b = boutons.createEl('button', { cls: 'mod-cta', text: libelleBouton(etape) });
    b.onclick = () => pilote.demarrer(prochaine);
  }
  const ann = boutons.createEl('button', { text: 'Annuler la dernière étape', attr: { title: 'Remet le plan tel qu\'il était avant la dernière écriture' } });
  ann.onclick = async () => { new Notice((await service.annuler(cours)) ? 'Plan remis à la version précédente.' : 'Aucune version précédente à remettre.'); rafraichir(); };

  // Étape en cours : en bas de l'onglet, sous le plan (arbre Moodle à cocher, puis analyses et mise à jour) ; l'onglet reste sur le plan.
  const etapeEnBas = () => {
    const en = pilote.enCours;
    if (!en) return;
    const zone = conteneur.createDiv({ cls: 'mt-plan-zone' });
    if (en.phase === 'documents') choisirDocuments(app, zone, cours, service, en.p, plan, structure, pilote, rafraichir);
    else void derouler(zone, cours, service, en.p, plan, rafraichir, pilote);
    if (!DEFILES.has(en.p)) { DEFILES.add(en.p); window.setTimeout(() => zone.scrollIntoView({ block: 'start', behavior: 'smooth' }), 0); }
  };
  if (!plan) {
    if (!pilote.enCours) conteneur.createEl('p', { cls: 'mt-arbre-vide', text: 'Commencez par la semaine 0 : le plan est construit depuis le syllabus, puis il avance section Moodle par section Moodle.' });
    etapeEnBas();
    return;
  }

  // ── Arbre du plan
  const arbre = conteneur.createDiv({ cls: 'mt-plan-arbre' });
  const corriger = async (a: ActionMain) => { await service.corriger(cours, a); rafraichir(); };
  const racine = arbre.createDiv({ cls: 'mt-plan-racine', text: '⇡ Déposer ici pour mettre au premier niveau' });
  racine.addEventListener('dragover', e => e.preventDefault());
  racine.addEventListener('drop', e => { e.preventDefault(); const id = e.dataTransfer?.getData('text/x-plan-partie'); if (id) void corriger({ quoi: 'deplacer', id, parent: null, ordre: 0 }); });
  for (const p of plan.parties) {
    const el = arbre.createDiv({ cls: `mt-plan-partie mt-plan-niveau-${p.niveau} mt-plan-${p.etat}` + (p.aVerifier ? ' mt-plan-a-verifier' : '') + (pasVue(p, plan) ? ' mt-plan-pas-vue' : '') });
    el.draggable = true;
    el.addEventListener('dragstart', e => e.dataTransfer?.setData('text/x-plan-partie', p.id));
    el.addEventListener('dragover', e => { e.preventDefault(); el.addClass('mt-arbre-cible'); });
    el.addEventListener('dragleave', () => el.removeClass('mt-arbre-cible'));
    el.addEventListener('drop', e => {
      e.preventDefault(); el.removeClass('mt-arbre-cible');
      const id = e.dataTransfer?.getData('text/x-plan-partie'), note = e.dataTransfer?.getData('text/x-plan-note');
      if (id && id !== p.id) void corriger({ quoi: 'deplacer', id, parent: p.id, ordre: 0 });
      else if (note) void corriger({ quoi: 'rattacher', id: p.id, note });
    });
    const t = el.createDiv({ cls: 'mt-plan-titre' });
    t.createSpan({ cls: 'mt-plan-symbole', text: symbole(p) });
    t.createSpan({ text: p.titre });
    const info = [p.prevu.length ? 'prévu ' + seances(p.prevu) : '', p.vu.length ? 'vu ' + seances(p.vu) : '', p.repousseA ? 'repoussé à ' + p.repousseA : '', pasVue(p, plan) ? 'pas vue' : ''].filter(Boolean).join(' · ');
    if (info) t.createSpan({ cls: 'mt-plan-info', text: info });
    if (p.notes.length) {
      const d = el.createEl('details', { cls: 'mt-plan-notes' });
      d.createEl('summary', { text: `${p.notes.length} note${p.notes.length > 1 ? 's' : ''}` });
      for (const n of p.notes) { const a = d.createEl('a', { text: n, cls: 'internal-link' }); a.onclick = ev => { ev.preventDefault(); void app.workspace.openLinkText(n, '', false); }; }
    }
    const provenance = el.createDiv({ cls: 'mt-plan-provenance' });
    provenance.hide();
    t.onclick = () => {
      if (provenance.isShown()) { provenance.hide(); return; }
      provenance.empty();
      const lignes = plan.journal.flatMap(j => j.lignes.filter(l => l.includes(`« ${p.titre} »`) || p.notes.some(n => l.includes(`[[${n}]]`))).map(l => `${j.etape} (${j.date}) : ${l}`));
      for (const l of lignes.length ? lignes : ['Aucune entrée de journal pour cette partie.']) provenance.createDiv({ text: l });
      provenance.show();
    };
    el.addEventListener('contextmenu', ev => {
      const m = new Menu();
      m.addItem(i => i.setTitle('Renommer…').setIcon('pencil').onClick(() => new ModalSaisie(app, 'Renommer la partie', p.titre, v => void corriger({ quoi: 'renommer', id: p.id, titre: v })).open()));
      m.addItem(i => i.setTitle('Ajouter une sous-partie…').setIcon('plus').onClick(() => new ModalSaisie(app, 'Nouvelle sous-partie', '', v => void corriger({ quoi: 'ajouter', parent: p.id, titre: v })).open()));
      m.addItem(i => i.setTitle(p.etat === 'vu' ? 'Marquer prévue' : 'Marquer vue').setIcon('check').onClick(() => void corriger({ quoi: 'marquer', id: p.id, etat: p.etat === 'vu' ? 'prevu' : 'vu' })));
      if (p.aVerifier) m.addItem(i => i.setTitle('C\'est vérifié').setIcon('badge-check').onClick(() => void corriger({ quoi: 'verifie', id: p.id })));
      if (p.etat !== 'supprime') m.addItem(i => i.setTitle('Supprimer').setIcon('trash').onClick(() => void corriger({ quoi: 'supprimer', id: p.id })));
      m.showAtMouseEvent(ev);
    });
  }
  const ajout = arbre.createEl('button', { cls: 'mt-plan-ajouter', text: '+ Chapitre' });
  ajout.onclick = () => new ModalSaisie(app, 'Nouveau chapitre', '', v => void corriger({ quoi: 'ajouter', parent: null, titre: v })).open();
  if (pilote.enCours) { etapeEnBas(); return; }      // pendant une étape : le plan, puis l'étape ; À rattacher et journal ensuite

  // ── À rattacher : notes du cours rattachées à aucune partie
  const sans = service.notesSansPartie(cours, plan);
  if (sans.length) {
    const d = conteneur.createEl('details', { cls: 'mt-plan-a-rattacher' });
    d.createEl('summary', { text: `À rattacher (${sans.length})` });
    d.createEl('p', { cls: 'mt-arbre-aide', text: 'Glissez une note sur une partie du plan pour l\'y rattacher.' });
    for (const f of sans) {
      const n = d.createDiv({ cls: 'mt-plan-note-libre', text: f.basename });
      n.draggable = true;
      n.addEventListener('dragstart', e => e.dataTransfer?.setData('text/x-plan-note', f.basename));
      n.onclick = () => void app.workspace.getLeaf(false).openFile(f);
    }
  }
  // ── Journal
  if (plan.journal.length) {
    const j = conteneur.createEl('details', { cls: 'mt-plan-journal' });
    j.createEl('summary', { text: 'Journal du plan' });
    for (const e of plan.journal) { j.createEl('h4', { text: `${e.etape} — ${e.date}` }); const ul = j.createEl('ul'); for (const l of e.lignes) ul.createEl('li', { text: l }); }
  }
}

const DEFILES = new WeakSet<PropositionEtape>();     // étapes déjà amenées à l'écran (on ne redéfile pas à chaque redessin)
const MARQUES = { a_envoyer: ['○', 'sur Moodle, pas encore envoyé'], recue: ['◐', 'reçu, pas encore placé dans le coffre'], autre: ['·', 'rien à convertir'] } as const;
const LIBELLES: Record<string, string> = { cours: 'Cours', exercice: 'Exercice', syllabus: 'Syllabus', annexe: 'Annexe', quiz: 'Quiz', squelette: 'Squelette' };
const CASE = { plan: '✓', plus_tard: '?', ecarte: '✕' } as const;
const AIDE_CASE = { plan: 'au plan — clic : plus tard', plus_tard: 'plus tard : revient à l\'étape suivante — clic : écarter', ecarte: 'écarté : plus proposé — clic : au plan' } as const;
const etatCase = (p: PropositionEtape, cle: string): EtatCase => (p.selection.includes(cle) ? 'plan' : p.decisions[cle] === 'ignorer' ? 'ecarte' : 'plus_tard');
function poserCase(p: PropositionEtape, cle: string, e: EtatCase) {
  p.selection = p.selection.filter(x => x !== cle); delete p.decisions[cle];
  if (e === 'plan') p.selection.push(cle); else p.decisions[cle] = e === 'ecarte' ? 'ignorer' : 'plus_tard';
}

/** Étape, 1er temps : la structure de l'onglet Moodle, sections fermées sauf celles qui portent un document proposé ; les
 *  documents proposés sont surlignés, avec une case (✓ au plan → ? plus tard → ✕ écarté) et leur repère ; les documents déjà
 *  traités par le plan gardent leur repère (point vert S<n>, point noir écarté, plus tard). Continuer / Abandonner. */
function choisirDocuments(app: App, zone: HTMLElement, cours: string, service: PlanMatiereService, p: PropositionEtape, plan: PlanMatiere | null, structure: Branche[], pilote: PiloteEtape, rafraichir: () => void) {
  const docDe = (l: Ligne): DocEtape | undefined => p.documents.find(d => (l.cle && d.cle === l.cle)
    || ('note' in l && d.chemin === l.note.chemin) || ('absent' in l && d.nom === l.absent.nom));
  const montres = new Set<string>();
  const vue = zone.createDiv({ cls: 'mt-arbre-zone mt-arbre-vue-moodle mt-plan-structure' });
  let majBas = () => {};
  // Chaque ligne garde la place de la case (cercles alignés) ; « absente » entre le cercle et le nom si le document manque au
  // coffre ; le repère à droite.
  const ligneDoc = (parent: HTMLElement, cls: string, marque: string, marqueCls: string, nom: string, l: Ligne | null, d: DocEtape | undefined, nature: string | null, absente: boolean) => {
    const el = parent.createDiv({ cls });
    const box = el.createSpan({ cls: d ? 'mt-etape-case' : 'mt-etape-case mt-etape-case-vide' });
    const m = el.createSpan({ cls: 'mt-arbre-marque ' + marqueCls, text: marque });
    if (absente) el.createSpan({ cls: 'mt-plan-absente', text: 'absente', attr: { title: 'pas encore dans le coffre' } });
    el.createSpan({ cls: 'mt-arbre-nom', text: nom });
    if (nature) el.createSpan({ cls: 'mt-arbre-tag mt-arbre-tag-' + nature, text: LIBELLES[nature] ?? nature });
    const droite = el.createSpan({ cls: 'mt-plan-droite' });
    const rep = droite.createSpan({ cls: 'mt-arbre-repere' });
    if (d) {
      montres.add(d.cle);
      el.addClass('mt-plan-propose');
      const maj = () => { majBas(); const e = etatCase(p, d.cle); box.className = 'mt-etape-case mt-etape-case-' + e; box.setText(CASE[e]); box.setAttr('title', AIDE_CASE[e]); rep.setText(e === 'plan' ? `S${p.numero}` : e === 'plus_tard' ? 'plus tard' : 'écarté'); };
      box.onclick = ev => { ev.stopPropagation(); poserCase(p, d.cle, caseSuivante(etatCase(p, d.cle))); maj(); };
      maj();
      return el;
    }
    const mq = l?.cle && plan ? marqueDocument(l.cle, plan) : null;
    if (mq) { if (mq.grise) el.addClass('mt-arbre-grise'); if (mq.couleur && marque !== '🎯') { m.setText('●'); m.addClass('mt-arbre-pt-' + mq.couleur); } rep.setText(mq.texte); }
    else rep.remove();
    return el;
  };
  for (const b of structure.filter(x => x.genre === 'section')) {
    const lignes = b.lignes ?? b.notes.map((note): Ligne => ({ note }));
    const det = vue.createEl('details', { cls: `mt-arbre-branche mt-arbre-niv${b.niveau} mt-arbre-section` });
    det.open = lignes.some(l => !!docDe(l));
    det.createEl('summary', { text: b.titre + (b.lignes && lignes.length > b.notes.length ? ` (${b.notes.length}/${lignes.length})` : b.notes.length ? ` (${b.notes.length})` : '') });
    for (const l of lignes) {
      const d = docDe(l);
      if ('absent' in l) {
        const el = ligneDoc(det, 'mt-arbre-absent mt-arbre-absent-' + l.absent.etat, l.absent.genre === 'quiz' ? '🎯' : MARQUES[l.absent.etat][0], '', l.absent.nom, l, d,
          null, l.absent.genre === null && l.absent.etat !== 'autre');
        const url = l.absent.url;
        el.setAttr('title', l.absent.nom + ' — ' + (l.absent.genre ?? MARQUES[l.absent.etat][1]) + (url ? ' · clic : ouvrir sur Moodle' : ''));
        if (url) { el.addClass('mt-arbre-absent-lien'); el.onclick = () => window.open(url); }
      } else {
        const n = l.note;
        const el = ligneDoc(det, 'mt-arbre-note mt-arbre-nat-' + (n.nature ?? 'aucun'), '●', 'mt-arbre-ok', n.nom, l, d, n.nature, false);
        el.setAttr('title', n.chemin);
        el.onclick = () => { const f = app.vault.getAbstractFileByPath(n.chemin); if (f instanceof TFile) void app.workspace.getLeaf(false).openFile(f); };
      }
    }
  }
  const hors = p.documents.filter(d => !montres.has(d.cle));
  if (hors.length) {
    const det = vue.createEl('details', { cls: 'mt-arbre-branche mt-arbre-niv2 mt-arbre-section' });
    det.open = true;
    det.createEl('summary', { text: 'Hors Moodle' });
    for (const d of hors) ligneDoc(det, 'mt-arbre-note', d.chemin ? '●' : '○', d.chemin ? 'mt-arbre-ok' : '', d.nom, null, d, null, !d.chemin);
  }
  // Bas : rien de coché dans le coffre → une ligne le dit et l'étape se passe sans appel (les manquants reviennent ensuite).
  const bas = zone.createDiv();
  majBas = () => {
    bas.empty();
    const presents = p.documents.some(d => d.chemin && p.selection.includes(d.cle));
    if (!presents) bas.createEl('p', { cls: 'mt-arbre-vide', text: !p.documents.length ? (p.numero === 0 ? 'Aucun syllabus trouvé dans Moodle.' : 'Aucun document Moodle pour cette étape.')
      : p.numero === 0 ? 'Pas de syllabus dans le coffre.' : 'Rien de coché dans le coffre pour cette étape.' });
    const b = bas.createDiv({ cls: 'mt-plan-boutons' });
    if (presents) b.createEl('button', { cls: 'mod-cta', text: 'Continuer' }).onclick = async () => {
      try { pilote.suite(await service.selectionner(cours, p)); } catch (e) { new Notice('SmartExplorerOBS : ' + (e as Error).message); }
    };
    else b.createEl('button', { cls: 'mod-cta', text: 'Passer à la semaine suivante' }).onclick = async () => {
      try { await service.valider(cours, await service.selectionner(cours, p), new Set()); pilote.finir(); new Notice(`${p.titre} passée.`); rafraichir(); }
      catch (e) { new Notice('SmartExplorerOBS : ' + (e as Error).message); }
    };
    b.createEl('button', { text: 'Abandonner' }).onclick = () => { pilote.finir(); rafraichir(); };
  };
  majBas();
}

/** Suite d'une étape, une fois les documents choisis dans l'onglet Moodle : 2. leçons analysées ou non, 3. analyses sur le
 *  moment, 4. aperçu à valider. */
async function derouler(zone: HTMLElement, cours: string, service: PlanMatiereService, p0: PropositionEtape, planLu: PlanMatiere | null, rafraichirVue: () => void, pilote: PiloteEtape) {
  zone.empty();
  zone.dataset.occupe = '1';                       // protège l'étape en cours des redessins automatiques de l'Arbre
  const rafraichir = () => { delete zone.dataset.occupe; rafraichirVue(); };
  let p = p0;
  const numero = p.numero;
  const plan = planLu ?? (await service.lire(cours)) ?? planVide(cours);
  const titre = (t: string) => zone.createEl('h4', { cls: 'mt-plan-panneau', text: t });
  const abandon = (ou: HTMLElement) => { const b = ou.createEl('button', { text: 'Abandonner' }); b.onclick = () => { pilote.finir(); rafraichir(); }; };

  // 2. et 3. Analyses
  const etape2 = () => {
    zone.empty();
    titre('2. Chaque leçon est-elle analysée ?');
    if (!p.notes.length) {
      zone.createEl('p', { text: 'Aucune note du coffre pour cette étape : elle se valide sans appel à l\'IA.' });
      const b = zone.createDiv({ cls: 'mt-plan-boutons' });
      b.createEl('button', { cls: 'mod-cta', text: 'Valider l\'étape sans changement' }).onclick = async () => {
        await service.valider(cours, p, new Set()); pilote.finir(); new Notice(`Plan de « ${cours} » : ${p.titre} validée.`); rafraichir();
      };
      abandon(b);
      return;
    }
    for (const c of p.notes) {
      const etat = p.analysees.includes(c) ? '✓ analysée' : p.aAnalyser.includes(c) ? '… à analyser' : '— rattachée seulement';
      zone.createDiv({ cls: 'mt-plan-lecon', text: `${c.split('/').pop()?.replace(/\.md$/, '')} · ${etat}` });
    }
    const b = zone.createDiv({ cls: 'mt-plan-boutons' });
    const modele = String(CHARTE.modeles.plan_lecon?.id ?? '');
    if (p.aAnalyser.length) {
      b.createEl('button', { cls: 'mod-cta', text: `3. Analyser ${p.aAnalyser.length} leçon(s) — ${p.aAnalyser.length} appel(s) à ${modele}` }).onclick = async () => {
        const suivi = zone.createDiv({ cls: 'mt-plan-suivi', text: 'Analyse en cours…' });
        try { p = await service.analyserManquantes(cours, p, plan, (f, t) => suivi.setText(`Analyse ${f} / ${t}…`)); pilote.garder(p); etape2(); }
        catch (e) { suivi.setText('Erreur : ' + (e as Error).message); }
      };
    }
    b.createEl('button', { text: '← Documents' }).onclick = () => { delete zone.dataset.occupe; pilote.documents(); };
    b.createEl('button', { cls: p.aAnalyser.length ? '' : 'mod-cta', text: `4. Préparer la mise à jour — 1 appel à ${String(CHARTE.modeles.plan_etape?.id ?? '')}` }).onclick = () => void etape4();
    abandon(b);
  };
  // 4. Aperçu
  const etape4 = async () => {
    zone.empty();
    titre('4. Mise à jour proposée');
    const suivi = zone.createDiv({ cls: 'mt-plan-suivi', text: 'Préparation en cours…' });
    try { p = await service.proposer(cours, p, plan); } catch (e) { suivi.setText('Erreur : ' + (e as Error).message); abandon(zone); return; }
    suivi.remove();
    if (p.synthese) zone.createEl('p', { cls: 'mt-plan-synthese', text: p.synthese });
    const ecartees = new Set<number>();
    if (!p.operations.length) zone.createEl('p', { text: 'Aucun changement proposé pour cette étape.' });
    p.operations.forEach((o, i) => {
      const l = zone.createDiv({ cls: 'mt-plan-op mt-plan-op-' + o.op });
      const c = l.createEl('input', { type: 'checkbox' }); c.checked = true;
      c.onchange = () => { if (c.checked) ecartees.delete(i); else ecartees.add(i); };
      const t = l.createDiv();
      t.createDiv({ text: decrireOperation(o, plan, p.operations) });
      t.createDiv({ cls: 'mt-plan-extrait', text: `${o.transcription ? 'transcription de ' : ''}${o.source} : « ${o.extrait.length > 200 ? o.extrait.slice(0, 197) + '…' : o.extrait} »` });
    });
    if (p.rejets.length) {
      const d = zone.createEl('details', { cls: 'mt-plan-rejets' });
      d.createEl('summary', { text: `${p.rejets.length} proposition(s) écartée(s) par la vérification` });
      for (const r of p.rejets) d.createDiv({ text: r.replace('\t', ' — ') });
    }
    const b = zone.createDiv({ cls: 'mt-plan-boutons' });
    b.createEl('button', { cls: 'mod-cta', text: `Valider ${numero === 0 ? 'le plan' : p.titre}` }).onclick = async () => {
      await service.valider(cours, p, ecartees); pilote.finir(); new Notice(`Plan de « ${cours} » mis à jour.`); rafraichir();
    };
    b.createEl('button', { text: 'Refaire' }).onclick = () => void etape4();
    abandon(b);
  };
  etape2();
}
