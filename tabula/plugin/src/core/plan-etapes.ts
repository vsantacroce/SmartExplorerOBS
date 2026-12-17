// ─ Module : core/plan-etapes
// Rôle : les étapes du plan de la matière tirées de la note « Moodle — <cours> » : une étape par section du déroulé,
//        dans l'ordre de Moodle ; documents manquants d'une étape. Pur, sans Obsidian.
// Entrées : sections lues par core/arbre.elementsMoodle. · Sorties : étapes, sections hors déroulé, documents proposés et choix.
// Invariants : une section sans document (genre null) ou de service (Généralités, Informations…) n'est pas une étape ;
//              un document « Ne plus proposer » (ignores) n'est plus montré ; un document déjà utilisé revient décoché.
import { cleElement, type ElementMoodle, type SectionMoodle } from './arbre';
export { cleElement };

export interface EtapePlan { numero: number; titre: string; elements: ElementMoodle[] }

const HORS_DEROULE = /^(generalites?|informations?|annonces?|forums?|presentation du cours)\b/;
const sansAccents = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
const estDocument = (e: ElementMoodle) => e.genre === null;

export function etapesDepuisMoodle(sections: SectionMoodle[]): { etapes: EtapePlan[]; horsDeroule: SectionMoodle[] } {
  const etapes: EtapePlan[] = [], horsDeroule: SectionMoodle[] = [];
  for (const s of sections) {
    if (HORS_DEROULE.test(sansAccents(s.titre)) || !s.elements.some(estDocument)) { horsDeroule.push(s); continue; }
    etapes.push({ numero: etapes.length + 1, titre: s.titre, elements: s.elements });
  }
  return { etapes, horsDeroule };
}

export function libelleBouton(etape: EtapePlan | null): string {
  return etape ? `Mettre à jour — ${etape.titre}` : 'Construire le plan depuis le syllabus';
}

export interface NoteCours { chemin: string; nom: string; moodle: string | null; conversion: string | null; nature: string | null }

export type EtatDoc = 'coffre' | 'recue' | 'a_envoyer';
/** Un document proposé pour une étape : coché d'office ou non, avec la raison affichée (section, déjà utilisé…). */
export interface DocEtape { cle: string; nom: string; etat: EtatDoc; url: string | null; chemin: string | null; coche: boolean; motif: string | null }
export type Decision = 'plus_tard' | 'ignorer';
/** Choix gardés dans la note du plan : écartés, à reprendre à l'étape suivante, utilisés (document → numéro de l'étape validée). */
export interface ChoixDocs { ignores: string[]; plusTard: string[]; utilises: Record<string, number> }
/** Case d'un document pendant une étape, dans l'onglet Moodle : ✓ au plan → ? plus tard → ✕ écarté → ✓. */
export type EtatCase = 'plan' | 'plus_tard' | 'ecarte';
export function caseSuivante(e: EtatCase): EtatCase {
  return e === 'plan' ? 'plus_tard' : e === 'plus_tard' ? 'ecarte' : 'plan';
}
/** Repère d'un document dans l'onglet Moodle, une fois l'étape validée : utilisé (S<n>, point vert, grisé), écarté (point noir,
 *  grisé), plus tard (sans couleur) ; null si le plan ne l'a pas encore traité. */
export function marqueDocument(cle: string, choix: ChoixDocs): { texte: string; couleur: 'vert' | 'noir' | null; grise: boolean } | null {
  if (Object.prototype.hasOwnProperty.call(choix.utilises, cle)) return { texte: `S${choix.utilises[cle]}`, couleur: 'vert', grise: true };
  if (choix.ignores.includes(cle)) return { texte: 'écarté', couleur: 'noir', grise: true };
  if (choix.plusTard.includes(cle)) return { texte: 'plus tard', couleur: null, grise: false };
  return null;
}

const SYLLABUS = /syllabus|plan du cours|programme du cours|descriptif d[eu]s? cours|course outline/;
const REPRIS = 'repris (plus tard)';

/** Documents proposés pour une étape. Semaine 0 : le syllabus où qu'il soit et les sections d'information ; sans syllabus
 *  nommé, la première section et les notes étiquetées syllabus rattachées à aucun document Moodle, décochées. Étape n :
 *  les documents repris « plus tard » d'abord, puis ceux de la section ; écartés et déjà utilisés absents. */
export function documentsEtape(numero: number, st: { etapes: EtapePlan[]; horsDeroule: SectionMoodle[] }, notes: NoteCours[],
  resoudre: (lien: string) => string | null, choix: ChoixDocs): DocEtape[] {
  const ign = new Set(choix.ignores), util = new Set(Object.keys(choix.utilises));
  const noteDe = (e: ElementMoodle): string | null =>
    (e.lien ? resoudre(e.lien) : null) ?? (e.cmid ? notes.find(n => (n.moodle ?? '').trim() === e.cmid)?.chemin ?? null : null);
  const toutes = [...st.horsDeroule, ...st.etapes.map(e => ({ titre: e.titre, elements: e.elements }))]
    .flatMap(s => s.elements.filter(estDocument).map(e => ({ e, section: s.titre })));
  const sortie: DocEtape[] = [], vus = new Set<string>();
  const ajouter = (d: DocEtape) => {
    if (vus.has(d.cle) || ign.has(d.cle) || util.has(d.cle)) return;
    vus.add(d.cle);
    sortie.push(d);
  };
  const depuis = (e: ElementMoodle, coche: boolean, motif: string | null): DocEtape => {
    const chemin = noteDe(e);
    return { cle: cleElement(e), nom: e.nom, etat: chemin ? 'coffre' : e.etat === 'recue' ? 'recue' : 'a_envoyer', url: e.url ?? null, chemin, coche, motif };
  };
  if (numero === 0) {
    const syllabus = toutes.filter(x => SYLLABUS.test(sansAccents(x.e.nom)));
    for (const x of syllabus) ajouter(depuis(x.e, true, x.section));
    for (const s of st.horsDeroule) for (const e of s.elements.filter(estDocument)) ajouter(depuis(e, true, s.titre));
    if (!syllabus.length) {
      const motif = 'pas de syllabus trouvé : à choisir';
      for (const e of (st.etapes[0]?.elements ?? []).filter(estDocument)) ajouter(depuis(e, false, motif));
      const rattachees = new Set(toutes.map(x => noteDe(x.e)).filter(Boolean));
      for (const n of notes.filter(n => n.nature === 'syllabus' && !rattachees.has(n.chemin)))
        ajouter({ cle: n.nom, nom: n.nom, etat: 'coffre', url: null, chemin: n.chemin, coche: false, motif: 'étiquetée syllabus' });
    }
    return sortie;
  }
  for (const cle of choix.plusTard) {
    const x = toutes.find(t => cleElement(t.e) === cle);
    if (x) { ajouter(depuis(x.e, true, REPRIS)); continue; }
    const n = notes.find(m => m.nom === cle);
    if (n) ajouter({ cle, nom: n.nom, etat: 'coffre', url: null, chemin: n.chemin, coche: true, motif: REPRIS });
  }
  for (const e of (st.etapes.find(x => x.numero === numero)?.elements ?? []).filter(estDocument)) ajouter(depuis(e, true, null));
  return sortie;
}

/** Choix après validation de l'étape `numero` : les cochés présents deviennent « utilisés » (avec l'étape) ; les cochés absents
 *  du coffre et les décochés « plus tard » (choix par défaut d'un document proposé coché) reviennent à l'étape suivante ;
 *  « écarté » s'ajoute aux ignorés. Les anciens « plus tard » non montrés sont oubliés (document disparu de Moodle). */
export function apresValidation(docs: DocEtape[], selection: string[], decisions: Record<string, Decision>, choix: ChoixDocs, numero: number): { choix: ChoixDocs; lignes: string[] } {
  const sel = new Set(selection), uniq = (l: string[]) => [...new Set(l)];
  const utilises: DocEtape[] = [], manquaient: DocEtape[] = [], plusTard: DocEtape[] = [], ignores: DocEtape[] = [];
  for (const d of docs) {
    if (sel.has(d.cle)) { (d.chemin ? utilises : manquaient).push(d); continue; }
    const dec = decisions[d.cle] ?? (d.coche ? 'plus_tard' : null);
    if (dec === 'ignorer') ignores.push(d);
    else if (dec === 'plus_tard') plusTard.push(d);
  }
  const noms = (l: DocEtape[]) => l.map(d => d.nom).join(', ');
  const lignes = [
    ...(utilises.length ? [`Documents utilisés : ${noms(utilises)}`] : []),
    ...(manquaient.length ? [`Manquait, repris plus tard : ${noms(manquaient)}`] : []),
    ...(plusTard.length ? [`Plus tard : ${noms(plusTard)}`] : []),
    ...(ignores.length ? [`Écarté : ${noms(ignores)}`] : []),
  ];
  return { choix: {
    ignores: uniq([...choix.ignores, ...ignores.map(d => d.cle)]),
    plusTard: uniq([...manquaient, ...plusTard].map(d => d.cle)),
    utilises: { ...choix.utilises, ...Object.fromEntries(utilises.map(d => [d.cle, numero])) },
  }, lignes };
}
