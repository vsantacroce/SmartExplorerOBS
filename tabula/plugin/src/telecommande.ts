// ─ Module : telecommande (application)
// Rôle : pilotage du programme par fichiers — une session Claude (ou toi) dépose cmd-*.json dans boite/, le plugin exécute comme un clic et écrit rep-*.json. Fonction visible, interrupteur désactivé par défaut, jamais d'Accepter automatique.
// Entrées : fichiers de commande dans <plugin>/boite/. · Sorties : fichiers de réponse (cartes produites, alertes), commandes traitées déplacées dans boite/traitees/.
// Dépendances : application (hooks fournis par main), noyau/commande, ui (lecture des cartes). Jamais les options.
// Invariants : rien n'est exécuté si l'interrupteur est coupé ; plafond de commandes par session ; la validation (Accepter) reste humaine ; tout passe par le moteur et son journal, aucun circuit parallèle.
import { EditorView } from '@codemirror/view';
import { cartesDe } from './ui/cartes';
import { analyserCommande, refus, erreur, Reponse, CarteReponse, Commande } from './noyau/commande';
import type { Moteur } from './moteur';
import type { Reglages } from './noyau/reglages';

/** Ce que main.ts fournit à la télécommande (accès Obsidian encapsulé). */
export interface HoteTelecommande {
  dossier(): string;                                   // <plugin>/boite
  existe(chemin: string): Promise<boolean>;
  creerDossier(chemin: string): Promise<void>;
  lister(chemin: string): Promise<string[]>;           // chemins complets des fichiers
  lire(chemin: string): Promise<string>;
  ecrire(chemin: string, contenu: string): Promise<void>;
  deplacer(de: string, vers: string): Promise<void>;
  ouvrirNote(chemin: string): Promise<EditorView | null>;
  moteur(): Moteur;
  reglages(): Reglages;
  notifier(msg: string): void;
}

export class Telecommande {
  private enTraitement = new Set<string>();
  private compteur = 0;
  private occupe = false;

  constructor(private h: HoteTelecommande) {}

  /** Appelée périodiquement par main.ts (registerInterval). Sans interrupteur actif : ne touche à rien. */
  async verifier() {
    const R = this.h.reglages();
    if (!R.telecommande.active || this.occupe) return;
    this.occupe = true;
    try {
      const dossier = this.h.dossier();
      if (!(await this.h.existe(dossier))) { await this.h.creerDossier(dossier); return; }
      const fichiers = (await this.h.lister(dossier)).filter(f => /\/cmd-[^/]+\.json$/.test(f)).sort();
      for (const f of fichiers) {
        if (this.enTraitement.has(f)) continue;
        this.enTraitement.add(f);
        await this.traiter(f);
      }
    } catch { /* la télécommande n'interrompt jamais le plugin */ }
    finally { this.occupe = false; }
  }

  private async traiter(chemin: string) {
    const dossier = this.h.dossier();
    const nom = chemin.split('/').pop()!;
    const idCmd = nom.replace(/^cmd-/, '').replace(/\.json$/, '');
    const repondre = async (rep: Reponse) => { try { await this.h.ecrire(`${dossier}/rep-${idCmd}.json`, JSON.stringify(rep, null, 1)); } catch { /* rien */ } };
    const archiver = async () => {
      try {
        const t = `${dossier}/traitees`;
        if (!(await this.h.existe(t))) await this.h.creerDossier(t);
        await this.h.deplacer(chemin, `${t}/${nom}`);
      } catch { /* rien */ }
    };
    let brut = '';
    try { brut = await this.h.lire(chemin); } catch { return; }
    const a = analyserCommande(brut);
    if (!a.ok) { await repondre(refus(a.motif)); await archiver(); return; }
    const R = this.h.reglages();
    if (this.compteur >= R.telecommande.plafond) {
      await repondre(refus(`plafond de ${R.telecommande.plafond} commandes atteint pour cette session (relancer Obsidian ou augmenter le plafond)`));
      await archiver(); return;
    }
    this.compteur++;
    await archiver();
    await repondre(await this.executer(a.cmd, R));
  }

  private async executer(cmd: Commande, R: Reglages): Promise<Reponse> {
    const cm = await this.h.ouvrirNote(cmd.note);
    if (!cm) return erreur(`note introuvable ou non ouvrable : ${cmd.note}`, cmd);
    const doc = cm.state.doc.toString();
    let from = 0, to = doc.length;
    if (cmd.selection) {
      const i = doc.indexOf(cmd.selection);
      if (i < 0) return erreur('sélection introuvable telle quelle dans la note', cmd);
      from = i; to = i + cmd.selection.length;
    }
    if (from === to) return erreur('note vide : rien à traiter', cmd);
    cm.dispatch({ selection: { anchor: from, head: to } });
    const profil = cmd.profil ? R.profils.find(p => p.nom === cmd.profil) : undefined;
    if (cmd.profil && !profil) return erreur(`profil inconnu : ${cmd.profil}`, cmd);
    this.h.notifier(`Télécommande : ${cmd.action} sur ${cmd.note}`);
    // lancer rend les ids des cartes créées : la réponse ne contient qu'elles (jamais les cartes restaurées d'avant).
    const ids = new Set(await this.h.moteur().lancer(cm, cmd.action, { profil, consigne: cmd.consigne }));
    const cartes: CarteReponse[] = cartesDe(cm.state).filter(c => ids.has(c.id)).map(c => ({
      etape: c.etape,
      suggestion: c.suggestion || undefined,
      message: c.message,
      alertes: c.alertes,
      elements: c.elements?.map(e => e.texte + (e.impose ? ' (imposé)' : '')),
      liens: c.liens?.map(l => ({ concept: l.concept, texte: l.texte, source: l.source })),
    }));
    return {
      statut: 'faite', recu: new Date().toISOString(), action: cmd.action, note: cmd.note,
      cartes, commandes_restantes: Math.max(0, R.telecommande.plafond - this.compteur),
    };
  }
}
