// ─ Module : plan-matiere (app)
// Rôle : service du plan de la matière — lit la note du plan et la note Moodle, prépare une étape (documents proposés, analyses),
//        appelle les agents plan_lecon et plan_etape, écrit le plan à la validation, annule la dernière écriture.
// Entrées : cours (nom du dossier du cours), étape. · Sorties : PropositionEtape ; note « Plan — <cours> » écrite.
// Dépendances : obsidian, charte, ia/api, core/plan-matiere, core/plan-etapes, core/plan-operations, core/arbre.
// Invariants : rien n'est écrit dans le plan sans valider() ou corriger() ; avant chaque écriture, la version précédente
//              est copiée dans <dossier du plugin>/plans/<cours>/ (à la création, un repère : annuler met la note à la corbeille) ;
//              une leçon déjà analysée n'est pas réanalysée.
import { App, TFile, TFolder, normalizePath } from 'obsidian';
import { CHARTE } from './charte';
import { appelerAgent, type ContexteIA } from './ia/api';
import { coursDeNote, dossiersDeCours, elementsMoodle, tagNature, type SectionMoodle } from './core/arbre';
import { apresValidation, documentsEtape, etapesDepuisMoodle, type Decision, type DocEtape, type EtapePlan, type NoteCours } from './core/plan-etapes';
import { ecrirePlan, lirePlan, planVide, type PlanMatiere } from './core/plan-matiere';
import { appliquerOperations, journalEtape, modifierALaMain, texteCitable, verifierOperations, type ActionMain, type OperationPlan } from './core/plan-operations';

export interface AnalyseLecon { cle: string; note: string; synthese: string; operations: OperationPlan[]; rejets: string[]; date: string }
export interface PropositionEtape {
  numero: number; titre: string;
  documents: DocEtape[]; selection: string[]; decisions: Record<string, Decision>;   // proposés, cochés, choix des décochés
  notes: string[]; analysees: string[]; aAnalyser: string[];
  operations: OperationPlan[]; rejets: string[]; synthese: string; cout: number | null;
}
interface ReponsePlan { synthese: string; operations: unknown[] }

const C = () => CHARTE.plan_matiere ?? {};
const PLAN_ABSENT = '%% plan: absent avant cette étape %%';
const TYPES_GENERES = new Set(['carte-moodle', 'plan-cours', 'regles-cours', 'synthese', 'plan']);
const aujourdhui = () => new Date().toLocaleDateString('fr-CH', { day: '2-digit', month: '2-digit', year: 'numeric' });
const horodatage = () => { const d = new Date(), z = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}${z(d.getMonth() + 1)}${z(d.getDate())}-${z(d.getHours())}${z(d.getMinutes())}${z(d.getSeconds())}`; };
const nomCours = (v: unknown): string | null => {
  if (typeof v !== 'string') return null;
  const t = v.trim().replace(/^\[\[|\]\]$/g, '').split('|')[0].replace(/ - HUB$/, '').trim();
  return t || null;
};

export class PlanMatiereService {
  constructor(private app: App, private ia: () => ContexteIA, private dossierPlugin: string) {}

  cheminNote(cours: string): string { return normalizePath(`SmartExplorer/Plan/${cours}/Plan — ${cours}.md`); }
  private dossierAnalyses(cours: string): string { return normalizePath(`SmartExplorer/Plan/${cours}/${C().dossier_analyses ?? '.recommandations'}`); }
  private dossierVersions(cours: string): string { return normalizePath(`${this.dossierPlugin}/plans/${cours.replace(/[\\/:*?"<>|]/g, '_')}`); }
  private props(f: TFile): Record<string, unknown> { return (this.app.metadataCache.getFileCache(f)?.frontmatter ?? {}) as Record<string, unknown>; }
  private dossiers(): string[] { return dossiersDeCours(this.app.vault.getRoot().children.filter(c => c instanceof TFolder).map(c => c.name)); }

  private notesDuCours(cours: string): TFile[] {
    const d = this.dossiers();
    return this.app.vault.getMarkdownFiles().filter(f => !TYPES_GENERES.has(String(this.props(f).type))
      && coursDeNote(f.path, nomCours(this.props(f).cours), d) === cours);
  }
  private noteMoodle(cours: string): TFile | null {
    const d = this.dossiers();
    return this.app.vault.getMarkdownFiles().find(f => this.props(f).type === 'carte-moodle'
      && coursDeNote(f.path, nomCours(this.props(f).cours), d) === cours) ?? null;
  }
  private info(f: TFile): NoteCours {
    const p = this.props(f), t = (v: unknown) => (typeof v === 'string' || typeof v === 'number') && String(v).trim() ? String(v).trim() : null;
    return { chemin: f.path, nom: f.basename, moodle: t(p.moodle), conversion: t(p.conversion), nature: tagNature(p.nature) };
  }
  private cleAnalyse(f: TFile): string { return (this.info(f).conversion ?? f.basename).replace(/[\\/:*?"<>|#^[\]]/g, '_'); }
  private fichier(chemin: string): TFile | null { const f = this.app.vault.getAbstractFileByPath(chemin); return f instanceof TFile ? f : null; }

  /** Notes du cours (sauf squelettes) rattachées à aucune partie du plan. */
  notesSansPartie(cours: string, plan: PlanMatiere): TFile[] {
    const rattachees = new Set(plan.parties.flatMap(p => p.notes));
    return this.notesDuCours(cours).filter(f => !rattachees.has(f.basename) && this.info(f).nature !== 'squelette');
  }

  async lire(cours: string): Promise<PlanMatiere | null> {
    const f = this.fichier(this.cheminNote(cours));
    return f ? lirePlan(await this.app.vault.read(f)) : null;
  }

  async etapes(cours: string): Promise<{ etapes: EtapePlan[]; horsDeroule: SectionMoodle[] } | null> {
    const m = this.noteMoodle(cours);
    return m ? etapesDepuisMoodle(elementsMoodle(await this.app.vault.cachedRead(m))) : null;
  }

  async analyse(cours: string, f: TFile): Promise<AnalyseLecon | null> {
    const chemin = `${this.dossierAnalyses(cours)}/${this.cleAnalyse(f)}.json`;
    try { return (await this.app.vault.adapter.exists(chemin)) ? JSON.parse(await this.app.vault.adapter.read(chemin)) as AnalyseLecon : null; }
    catch { return null; }
  }

  /** Étape 1 : documents proposés pour l'étape (cochés d'office ou « plus tard »), choisis ensuite dans l'onglet Moodle. Aucun appel. */
  async preparer(cours: string, numero: number): Promise<PropositionEtape> {
    const plan = (await this.lire(cours)) ?? planVide(cours);
    const st = await this.etapes(cours);
    if (!st) throw new Error(`Pas de note « Moodle — ${cours} » : planifiez d'abord le cours dans SmartExplorerMoodle.`);
    if (numero > 0 && !st.etapes.some(x => x.numero === numero)) throw new Error(`Étape ${numero} introuvable dans la note Moodle.`);
    const notes = this.notesDuCours(cours).map(f => this.info(f));
    const resoudre = (lien: string) => this.app.metadataCache.getFirstLinkpathDest(lien.split('#')[0], '')?.path ?? null;
    const documents = documentsEtape(numero, st, notes, resoudre, plan);
    const titre = numero === 0 ? 'Semaine 0 — Syllabus' : (st.etapes.find(x => x.numero === numero) as EtapePlan).titre;
    const decisions: Record<string, Decision> = Object.fromEntries(documents.filter(d => !d.coche).map(d => [d.cle, 'plus_tard' as Decision]));
    return this.selectionner(cours, { numero, titre, documents, selection: documents.filter(d => d.coche).map(d => d.cle), decisions,
      notes: [], analysees: [], aAnalyser: [], operations: [], rejets: [], synthese: '', cout: null });
  }

  /** Étape 2 : notes des documents cochés, déjà analysées ou à analyser. Aucun appel. */
  async selectionner(cours: string, p: PropositionEtape): Promise<PropositionEtape> {
    const sel = new Set(p.selection);
    const chemins = [...new Set(p.documents.filter(d => sel.has(d.cle) && d.chemin).map(d => d.chemin as string))];
    // Leçons qui peuvent changer le plan : cours et syllabus (semaine 0 : tout ce qui a été coché) ; les autres sont rattachées par plan_etape.
    const nature = (c: string) => { const f = this.fichier(c); return f ? this.info(f).nature : null; };
    const analysables = chemins.filter(c => p.numero === 0 || ['cours', 'syllabus', null].includes(nature(c)));
    const analysees: string[] = [], aAnalyser: string[] = [];
    for (const c of analysables) { const f = this.fichier(c); if (f && (await this.analyse(cours, f))) analysees.push(c); else aAnalyser.push(c); }
    return { ...p, notes: chemins, analysees, aAnalyser };
  }

  /** Étape 3 : analyse des leçons qui n'en ont pas (un appel à plan_lecon par leçon), rangée dans le dossier caché du cours. */
  async analyserManquantes(cours: string, p: PropositionEtape, plan: PlanMatiere, progres?: (fait: number, total: number) => void): Promise<PropositionEtape> {
    const max = C().max_caracteres_lecon ?? 120000, texte = ecrirePlan(plan, '');
    const reste: string[] = [], faites = [...p.analysees];
    let n = 0;
    for (const c of p.aAnalyser) {
      const f = this.fichier(c); if (!f) continue;
      const lecon = await this.app.vault.cachedRead(f);
      if (lecon.length > max) { reste.push(c); continue; }
      const corpus = { [f.basename]: texteCitable(lecon) };
      const message = `PLAN ACTUEL :\n${texte}\n\nLEÇON : ${f.basename}\n${lecon}`;
      const r = await appelerAgent<ReponsePlan>(this.ia(), 'plan_lecon', message,
        x => (x.operations.length && !verifierOperations(x, plan, corpus).ok.length ? { motif: 'aucune opération valide (extraits ou identifiants faux)' } : null), 1);
      const v = verifierOperations(r.res, plan, corpus);
      const a: AnalyseLecon = { cle: this.cleAnalyse(f), note: f.basename, synthese: r.res.synthese, operations: v.ok, rejets: v.rejets, date: aujourdhui() };
      const dossier = this.dossierAnalyses(cours);
      if (!(await this.app.vault.adapter.exists(dossier))) await this.app.vault.adapter.mkdir(dossier);
      await this.app.vault.adapter.write(`${dossier}/${a.cle}.json`, JSON.stringify(a, null, 1));
      faites.push(c); progres?.(++n, p.aAnalyser.length);
    }
    return { ...p, analysees: faites, aAnalyser: reste };
  }

  /** Étape 4 : un appel à plan_etape combine les analyses, les documents Moodle et le plan ; opérations vérifiées. */
  async proposer(cours: string, p: PropositionEtape, plan: PlanMatiere): Promise<PropositionEtape> {
    const budget = C().max_caracteres_etape ?? 200000;
    const fichiers = p.notes.map(c => this.fichier(c)).filter((f): f is TFile => !!f);
    const corpus: Record<string, string[]> = {}; const lecons: string[] = []; const analyses: string[] = []; let total = 0;
    for (const f of fichiers) {
      const t = await this.app.vault.cachedRead(f);
      corpus[f.basename] = texteCitable(t);
      if (total + t.length <= budget) { lecons.push(`=== ${f.basename} ===\n${t}\n=== fin de ${f.basename} ===`); total += t.length; }
      const a = await this.analyse(cours, f);
      if (a) analyses.push(`- ${f.basename} : ${a.synthese}\n  ${JSON.stringify(a.operations.map(o => ({ op: o.op, args: o.args, extrait: o.extrait })))}`);
    }
    const sel = new Set(p.selection);
    const docs = p.documents.filter(d => sel.has(d.cle));
    const message = [`PLAN ACTUEL :\n${ecrirePlan(plan, '')}`, `ÉTAPE ${p.numero} : ${p.titre}`,
      'DOCUMENTS MOODLE :\n' + (docs.map(d => `- ${d.nom}${d.chemin ? '' : ' — pas dans le coffre'}`).join('\n') || '(aucun)'),
      'ANALYSES :\n' + (analyses.join('\n') || '(aucune)'), 'LEÇONS :\n' + (lecons.join('\n\n') || '(aucune)')].join('\n\n');
    const r = await appelerAgent<ReponsePlan>(this.ia(), 'plan_etape', message,
      x => (x.operations.length && !verifierOperations(x, plan, corpus).ok.length ? { motif: 'aucune opération valide (extraits ou identifiants faux)' } : null), 1);
    const v = verifierOperations(r.res, plan, corpus);
    return { ...p, operations: v.ok, rejets: v.rejets, synthese: r.res.synthese };
  }

  async valider(cours: string, p: PropositionEtape, ecartees: Set<number>): Promise<PlanMatiere> {
    const avant = (await this.lire(cours)) ?? planVide(cours);
    const date = aujourdhui();
    const { plan, journal } = appliquerOperations(avant, p.operations.filter((_, i) => !ecartees.has(i)), p.titre, date);
    const lignes = [...(p.synthese ? [p.synthese] : []), ...journal];
    const docs = apresValidation(p.documents, p.selection, p.decisions, plan, p.numero);
    Object.assign(plan, docs.choix);
    plan.journal.unshift(journalEtape(p.titre, date, lignes, docs.lignes));
    plan.etapeValidee = p.numero;
    await this.ecrire(cours, plan);
    return plan;
  }

  async corriger(cours: string, a: ActionMain): Promise<PlanMatiere> {
    const date = aujourdhui();
    const { plan, journal } = modifierALaMain((await this.lire(cours)) ?? planVide(cours), a, date);
    if (journal.length) {
      const tete = plan.journal[0];
      if (tete && tete.etape === 'Corrections à la main' && tete.date === date) tete.lignes.push(...journal);
      else plan.journal.unshift({ etape: 'Corrections à la main', date, lignes: journal });
    }
    await this.ecrire(cours, plan);
    return plan;
  }

  /** Restaure la dernière version gardée. Faux s'il n'y en a pas. */
  async annuler(cours: string): Promise<boolean> {
    const d = this.dossierVersions(cours), a = this.app.vault.adapter;
    if (!(await a.exists(d))) return false;
    const versions = (await a.list(d)).files.filter(x => /plan-\d{8}-\d{6}\.md$/.test(x)).sort();
    const derniere = versions[versions.length - 1];
    if (!derniere) return false;
    const f = this.fichier(this.cheminNote(cours));
    const texte = await a.read(derniere);
    if (texte === PLAN_ABSENT) { if (f) await this.app.fileManager.trashFile(f); }
    else if (f) await this.app.vault.modify(f, texte); else await this.app.vault.create(this.cheminNote(cours), texte);
    await a.remove(derniere);
    return true;
  }

  private async ecrire(cours: string, plan: PlanMatiere): Promise<void> {
    const chemin = this.cheminNote(cours), f = this.fichier(chemin), a = this.app.vault.adapter;
    const d = new Date(), z = (n: number) => String(n).padStart(2, '0');
    const texte = ecrirePlan({ ...plan, cours }, `${z(d.getDate())}.${z(d.getMonth() + 1)}.${d.getFullYear()} ${z(d.getHours())}:${z(d.getMinutes())}`);
    const v = this.dossierVersions(cours);
    if (!(await a.exists(v))) await a.mkdir(v);
    // version d'avant ; à la création, un repère « pas de note » : annuler la première étape met la note à la corbeille
    await a.write(`${v}/plan-${horodatage()}.md`, f ? await this.app.vault.read(f) : PLAN_ABSENT);
    if (f) {
      await this.app.vault.modify(f, texte);
    } else {
      const dossier = chemin.slice(0, chemin.lastIndexOf('/'));
      if (!(await a.exists(dossier))) await this.app.vault.createFolder(dossier);
      await this.app.vault.create(chemin, texte);
    }
  }
}
