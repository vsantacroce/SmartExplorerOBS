// ─ Module : banc (app)
// Rôle : banc d'essai des modèles — trouve chaque concurrent dans le coffre, prépare les mêmes blocs pour tous, lance le même
//        outil (mêmes consignes) avec chaque modèle, mesure temps, tokens et coût, enregistre les essais.
// Entrées : plugin (coffre ouvert, réglages, contexte IA), duel de la charte, notes choisies.
// Sorties : essais enregistrés dans le dossier du plugin (banc/resultats.json), jamais dans les notes.
// Dépendances : obsidian, charte, core/banc, core/guide, noyau/preparation, options/corriger, ia/api ; main (message du guide).
// Invariants : les notes ne sont jamais modifiées ; aucune clé n'est lue ici (le coffre les fournit à l'appel) ;
//              tous les concurrents reçoivent exactement les mêmes blocs ; rien ne part sans le clic « Lancer ».
import { TFile } from 'obsidian';
import type RelectureIA from './main';
import { CHARTE, PROMPTS } from './charte';
import { coutUSD, extraitNote, meilleurModele, ordreAleatoire, type ConcurrentBanc, type EssaiBanc, type SortieBanc } from './core/banc';
import type { FournisseurCle } from './core/coffre';
import { preparer, type BlocPrepare } from './noyau/preparation';
import { corriger } from './options/corriger';
import { controlerGuide, nettoyerGuide, rendreGuide, type GuideIA } from './core/guide';
import { appelerAgent, limiteur, listerModeles, type ContexteIA } from './ia/api';

export type Hote = 'anthropic' | 'openrouter' | 'mistral';
export interface DefConcurrent { nom: string; hote: Hote; motif: string; defaut: string }
export interface DefDuel { id: string; titre: string; agent: 'correcteur' | 'correcteur_extra' | 'guide'; concurrents: DefConcurrent[]; textes?: string[]; sortie_estimee?: number }
export const DUELS: DefDuel[] = Object.entries<any>(CHARTE.banc?.duels ?? {}).map(([id, d]) => ({ id, ...d }));
export const TEXTES_BANC: string[] = CHARTE.banc?.textes ?? [];
/** Notes proposées pour un duel : les siennes dans la charte, sinon celles du banc. */
export const textesDuel = (d: DefDuel) => d.textes ?? TEXTES_BANC;

/** Un concurrent prêt à lancer, ou la raison pour laquelle il ne l'est pas. */
export type ConcurrentPret = ConcurrentBanc & { def: DefConcurrent; absent?: string };
/** Un texte à corriger : sa note d'origine, son nom affiché, le texte tel quel. */
export interface EntreeBanc { source: string; titre: string; texte: string }

const NOM_HOTE: Record<Hote, string> = { anthropic: 'Claude', openrouter: 'OpenRouter', mistral: 'Mistral' };
const RAYON = 1500;   // même contexte que la « Tentative Extra » de l'éditeur

export class ServiceBanc {
  constructor(private plugin: RelectureIA) {}
  private get dossier() { return `${this.plugin.manifest.dir}/banc`; }
  private get fichier() { return `${this.dossier}/resultats.json`; }

  async lire(): Promise<EssaiBanc[]> {
    const ad = this.plugin.app.vault.adapter;
    try { return (await ad.exists(this.fichier)) ? JSON.parse(await ad.read(this.fichier)) : []; } catch { return []; }
  }
  async ecrire(essais: EssaiBanc[]) {
    const ad = this.plugin.app.vault.adapter;
    if (!(await ad.exists(this.dossier))) await ad.mkdir(this.dossier);
    await ad.write(this.fichier, JSON.stringify(essais, null, 1));
  }

  /** Fournisseur du coffre pour un hôte : format Claude, ou l'adresse d'OpenRouter / de Mistral. */
  fournisseur(hote: Hote): FournisseurCle | undefined {
    const l = this.plugin.coffreOuvert?.fournisseurs ?? [];
    if (hote === 'anthropic') return l.find(f => f.id === 'anthropic') ?? l.find(f => f.format === 'anthropic');
    return l.find(f => f.url.includes(hote === 'openrouter' ? 'openrouter.ai' : 'mistral.ai'));
  }

  async modeles(id: string): Promise<{ id: string; nom: string }[]> {
    const P = this.plugin;
    if (!P.modelesParFournisseur[id]) {
      try { P.modelesParFournisseur[id] = await listerModeles(P.ia, id); } catch { return []; }
    }
    return P.modelesParFournisseur[id];
  }

  /** Concurrents du duel : fournisseur du coffre et modèle le plus récent qui correspond au motif de la charte. */
  async resoudre(duel: DefDuel): Promise<ConcurrentPret[]> {
    return Promise.all(duel.concurrents.map(async def => {
      const f = this.fournisseur(def.hote);
      if (!f) return { nom: def.nom, fournisseur: '', modele: def.defaut, def, absent: `pas de clé ${NOM_HOTE[def.hote]} dans le coffre` };
      const liste = await this.modeles(f.id);
      return { nom: def.nom, fournisseur: f.id, modele: meilleurModele(liste.map(x => x.id), def.motif) ?? def.defaut, def };
    }));
  }

  /** Extrait et blocs d'une note, découpés par les règles seulement (aucun appel) : les mêmes pour tous les concurrents. */
  async blocs(chemin: string): Promise<{ titre: string; extrait: string; blocs: BlocPrepare[] } | null> {
    const f = this.plugin.app.vault.getAbstractFileByPath(chemin);
    if (!(f instanceof TFile)) return null;
    const extrait = extraitNote(await this.plugin.app.vault.cachedRead(f));
    return { titre: f.basename, extrait, blocs: await this.decouper(extrait) };
  }

  private async decouper(texte: string): Promise<BlocPrepare[]> {
    const R = this.plugin.reglages, facteur = Math.max(1, Number(CHARTE.blocs.facteur_correction ?? 1));
    return (await preparer(texte, { tailleMax: R.tailleMax * facteur, sensibilite: R.sensibilite, debutDocument: false, ia: null, action: 'correction', mode: R.modeBlocs, minMots: R.blocMinMots * facteur })).blocs;
  }

  /** Passages choisis dans le vault (banc/morceaux.json) : de vraies fautes, recopiées telles quelles. */
  async morceaux(): Promise<EntreeBanc[]> {
    const ad = this.plugin.app.vault.adapter, f = `${this.dossier}/morceaux.json`;
    try {
      if (!(await ad.exists(f))) return [];
      const m: { source: string; texte: string }[] = JSON.parse(await ad.read(f)).morceaux ?? [];
      const compte: Record<string, number> = {};
      return m.map(x => { const n = x.source.split('/').pop()!.replace(/\.md$/, ''); compte[n] = (compte[n] ?? 0) + 1; return { source: x.source, titre: `${n} — morceau ${compte[n]}`, texte: x.texte }; });
    } catch { return []; }
  }

  // ── lancement demandé par fichier (banc/a-lancer.json) : exécuté à l'ouverture du coffre, puis renommé
  private get demandeFichier() { return `${this.dossier}/a-lancer.json`; }
  async demande(): Promise<{ duel: string; morceaux?: boolean; textes?: string[] }[] | null> {
    const ad = this.plugin.app.vault.adapter;
    try { return (await ad.exists(this.demandeFichier)) ? JSON.parse(await ad.read(this.demandeFichier)).duels ?? null : null; } catch { return null; }
  }
  /** Exécute la demande : chaque duel, sur les morceaux ou les notes indiqués ; la demande est renommée avant (jamais deux fois). */
  async executerDemande(progres: (m: string) => void): Promise<number> {
    const d = await this.demande(); if (!d) return 0;
    const ad = this.plugin.app.vault.adapter;
    await ad.rename(this.demandeFichier, `${this.dossier}/lance-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '-')}.json`);
    let n = 0;
    for (const x of d) {
      const duel = DUELS.find(y => y.id === x.duel); if (!duel) continue;
      const conc = (await this.resoudre(duel)).filter(c => !c.absent);
      if (conc.length < 2) { progres(`${duel.titre} : moins de deux fournisseurs dans le coffre`); continue; }
      const entrees = x.morceaux ? await this.morceaux() : [];
      const faits = duel.agent === 'guide'
        ? await this.lancerGuide(duel, x.textes ?? textesDuel(duel), conc, m => progres(`${duel.titre} — ${m}`))
        : await this.lancerTextes(duel, entrees.length ? entrees : await this.entreesNotes(x.textes ?? textesDuel(duel)), conc, m => progres(`${duel.titre} — ${m}`));
      n += faits.length;
    }
    return n;
  }

  private async entreesNotes(chemins: string[]): Promise<EntreeBanc[]> {
    const e: EntreeBanc[] = [];
    for (const c of chemins) {
      const f = this.plugin.app.vault.getAbstractFileByPath(c);
      if (f instanceof TFile) e.push({ source: c, titre: f.basename, texte: extraitNote(await this.plugin.app.vault.cachedRead(f)) });
    }
    return e;
  }

  /** Coût estimé avant lancement : consignes + bloc (+ contexte de la note pour l'Extra) en entrée, bloc en sortie. */
  async estimer(duel: DefDuel, chemins: string[], concurrents: ConcurrentPret[]): Promise<number | null> {
    chemins = [...chemins];
    const tok = (t: string) => Math.ceil(t.length / 3.5);
    const consignes = tok(PROMPTS[duel.agent]?.system ?? '');
    let entree = 0, sortie = 0;
    if (duel.agent === 'guide') {
      for (const c of chemins) {
        const p = await this.preparerGuide(c); if ('refus' in p) continue;
        entree += consignes + tok(p.message); sortie += duel.sortie_estimee ?? 3000;
      }
      chemins = [];
    }
    for (const c of chemins) {
      const p = await this.blocs(c); if (!p) continue;
      for (const b of p.blocs) {
        entree += consignes + tok(b.protege) + (duel.agent === 'correcteur_extra' ? tok(p.extrait.slice(0, 2 * RAYON)) : 0);
        sortie += tok(b.protege) + 30;
      }
    }
    let total = 0;
    for (const c of concurrents) { const x = coutUSD(c.modele, entree, sortie); if (x === null) return null; total += x; }
    return total;
  }

  /** Lance le duel sur chaque note : un essai par note, concurrents l'un après l'autre (temps comparables). */
  async lancer(duel: DefDuel, chemins: string[], concurrents: ConcurrentPret[], progres: (m: string) => void): Promise<EssaiBanc[]> {
    if (duel.agent === 'guide') return this.lancerGuide(duel, chemins, concurrents, progres);
    return this.lancerTextes(duel, await this.entreesNotes(chemins), concurrents, progres);
  }

  /** Correcteur : un essai par texte, mêmes blocs pour tous, concurrents l'un après l'autre (temps comparables). */
  async lancerTextes(duel: DefDuel, entrees: EntreeBanc[], concurrents: ConcurrentPret[], progres: (m: string) => void): Promise<EssaiBanc[]> {
    const P = this.plugin, R = P.reglages, faits: EssaiBanc[] = [];
    for (const [t, x] of entrees.entries()) {
      const blocs = await this.decouper(x.texte);
      if (!blocs.length) continue;
      const essai: EssaiBanc = {
        id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), date: new Date().toISOString(), duel: duel.id, texte: x.source, titre: x.titre,
        concurrents: concurrents.map(c => ({ nom: c.nom, fournisseur: c.fournisseur, modele: c.modele })),
        ordre: ordreAleatoire(concurrents.length), blocs: blocs.map(b => ({ original: b.original, sorties: [] })), mesures: [], choix: null,
      };
      for (const [i, c] of concurrents.entries()) {
        const jetons = { entree: 0, sortie: 0 };
        const ia: ContexteIA = {
          ...P.ia,
          choix: () => ({ fournisseur: c.fournisseur, modele: c.modele }),
          noter: (_n, etape, decision, d) => {
            if (etape === 'api' && decision === 'reponse') { jetons.entree += Number(d?.tokens_entree ?? 0); jetons.sortie += Number(d?.tokens_sortie ?? 0); }
          },
        };
        const lim = limiteur(Math.max(1, R.parallelisme)), t0 = Date.now();
        let faitsBlocs = 0;
        const sorties = await Promise.all(blocs.map(b => lim(async (): Promise<SortieBanc> => {
          try {
            const extra = duel.agent === 'correcteur_extra' ? { contexteNote: this.contexte(x.titre, x.texte, b) } : undefined;
            const r = await corriger(ia, b, '', R.seuilEcart, extra);
            return { statut: r.statut, texte: r.statut === 'aucune' ? b.original : r.texte, alertes: r.alertes };
          } catch (e: any) {
            return { statut: 'echec', texte: '', alertes: [String(e?.message ?? e)] };
          } finally {
            progres(`texte ${t + 1}/${entrees.length} — ${c.nom} — bloc ${++faitsBlocs}/${blocs.length}`);
          }
        })));
        sorties.forEach((s2, k) => { essai.blocs[k].sorties[i] = s2; });
        essai.mesures[i] = { ms: Date.now() - t0, entree: jetons.entree, sortie: jetons.sortie, cout: coutUSD(c.modele, jetons.entree, jetons.sortie) };
      }
      faits.push(essai);
      await this.ecrire([...(await this.lire()), essai]);
    }
    return faits;
  }

  private async preparerGuide(chemin: string) {
    const f = this.plugin.app.vault.getAbstractFileByPath(chemin);
    if (!(f instanceof TFile)) return { refus: 'note absente' } as const;
    return this.plugin.preparerGuide(f);
  }

  /** Guide : le même message que le vrai guide (cours, chapitres, règles, notes de cours, exercice), mêmes contrôles,
   *  même nettoyage ; la réponse est rendue comme dans la note. Rien n'est posé dans la note. */
  private async lancerGuide(duel: DefDuel, chemins: string[], concurrents: ConcurrentPret[], progres: (m: string) => void): Promise<EssaiBanc[]> {
    const P = this.plugin, faits: EssaiBanc[] = [];
    const date = new Date().toLocaleDateString('fr-CH', { day: '2-digit', month: '2-digit', year: 'numeric' });
    for (const [t, chemin] of chemins.entries()) {
      const p = await this.preparerGuide(chemin);
      if ('refus' in p) { progres(`${chemin.split('/').pop()} : ${p.refus}`); continue; }
      const essai: EssaiBanc = {
        id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), date: new Date().toISOString(), duel: duel.id, texte: chemin,
        concurrents: concurrents.map(c => ({ nom: c.nom, fournisseur: c.fournisseur, modele: c.modele })),
        titre: chemin.split('/').pop()!.replace(/\.md$/, ''),
        ordre: ordreAleatoire(concurrents.length), blocs: [{ original: p.exercice, sorties: [] }], mesures: [], choix: null,
      };
      for (const [i, c] of concurrents.entries()) {
        progres(`Exercice ${t + 1}/${chemins.length} — ${c.nom}…`);
        const jetons = { entree: 0, sortie: 0 }, t0 = Date.now();
        const ia: ContexteIA = {
          ...P.ia,
          choix: () => ({ fournisseur: c.fournisseur, modele: c.modele }),
          noter: (_n, etape, decision, d) => {
            if (etape === 'api' && decision === 'reponse') { jetons.entree += Number(d?.tokens_entree ?? 0); jetons.sortie += Number(d?.tokens_sortie ?? 0); }
          },
        };
        let sortie: SortieBanc;
        try {
          const r = await appelerAgent<GuideIA>(ia, 'guide', p.message, x => controlerGuide(x, p.noms, p.chapitres), 1);
          const ecart = controlerGuide(r.res, p.noms, p.chapitres);
          nettoyerGuide(r.res, p.noms, p.chapitres);
          sortie = { statut: 'ok', texte: rendreGuide(r.res, p.noms, date), alertes: [...(ecart ? [`Écart corrigé : ${ecart.motif}`] : []), ...(r.essais > 1 ? [`${r.essais} essais`] : [])] };
        } catch (e: any) {
          sortie = { statut: 'echec', texte: '', alertes: [String(e?.message ?? e)] };
        }
        essai.blocs[0].sorties[i] = sortie;
        essai.mesures[i] = { ms: Date.now() - t0, entree: jetons.entree, sortie: jetons.sortie, cout: coutUSD(c.modele, jetons.entree, jetons.sortie) };
      }
      faits.push(essai);
      await this.ecrire([...(await this.lire()), essai]);
    }
    return faits;
  }

  /** Contexte de la note autour du bloc, comme la « Tentative Extra » de l'éditeur. */
  private contexte(titre: string, extrait: string, b: BlocPrepare): string {
    const avant = extrait.slice(Math.max(0, b.debut - RAYON), b.debut), apres = extrait.slice(b.fin, b.fin + RAYON);
    return `TITRE : ${titre}\n…${avant}\n⟪LE BLOC À CORRIGER EST ICI⟫\n${apres}…`;
  }

  async choisir(id: string, choix: number | null) {
    const essais = await this.lire();
    const e = essais.find(x => x.id === id); if (!e) return;
    e.choix = choix;
    await this.ecrire(essais);
  }
}
