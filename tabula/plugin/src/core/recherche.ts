// ─ Module : core/recherche
// Rôle : recherche plein texte pour le panneau Discussion — normalisation (accents, casse, espaces)
//        et extraits autour des occurrences. Pur, sans Obsidian, sans IA.
// Entrées : contenus de notes + texte cherché. · Sorties : positions normalisées, extraits lisibles.
// Invariants : la recherche ignore accents et casse ; un extrait vient toujours du texte d'origine, jamais réécrit.

/** Normalisation de recherche : minuscules, accents retirés, espaces tassés. */
export function normaliserRecherche(t: string): string {
  return t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ');
}

/** Le texte contient-il la requête (accents et casse ignorés) ? */
export function contient(texte: string, requete: string): boolean {
  const q = normaliserRecherche(requete).trim();
  return !!q && normaliserRecherche(texte).includes(q);
}

/**
 * Extraits du texte D'ORIGINE autour des occurrences de la requête (accents/casse ignorés).
 * La normalisation NFD ne change pas les positions : un caractère accent 1 point de code → base + diacritiques retirés,
 * donc on cherche sur une copie normalisée caractère par caractère de même longueur.
 */
export function extraitsAutour(texte: string, requete: string, max = 3, rayon = 120): string[] {
  const q = normaliserRecherche(requete).trim();
  if (!q) return [];
  // Normalisation position par position (une unité UTF-16 → une unité : les indices restent alignés avec le texte).
  let plat = '';
  for (let k = 0; k < texte.length; k++) {
    const c = texte.charAt(k);
    const n = c.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    plat += n.length === 1 ? n : c.toLowerCase();
  }
  const res: string[] = [];
  let i = 0;
  while (res.length < max) {
    const p = plat.indexOf(q, i);
    if (p < 0) break;
    const debut = Math.max(0, p - rayon), fin = Math.min(texte.length, p + q.length + rayon);
    res.push((debut > 0 ? '…' : '') + texte.slice(debut, fin).replace(/\s+/g, ' ').trim() + (fin < texte.length ? '…' : ''));
    i = p + q.length;
  }
  return res;
}

export const EVIDENCE_DEBUT = '⟪', EVIDENCE_FIN = '⟫';
export const REMPL_DEBUT = '<remplacement>', REMPL_FIN = '</remplacement>';

/** Texte de la note avec le passage sélectionné entouré de ⟪ ⟫ (positions dans le texte ; bornes remises dans l'ordre et
 *  dans le texte). Sans sélection (from = to) : texte inchangé. Des ⟪ ⟫ déjà présents dans la note sont neutralisés. */
export function mettreEnEvidence(texte: string, from: number, to: number): string {
  const propre = (t: string) => t.replace(/[⟪⟫]/g, m => (m === '⟪' ? '«' : '»'));
  const a = Math.max(0, Math.min(from, to, texte.length)), b = Math.min(texte.length, Math.max(from, to, 0));
  if (a === b) return propre(texte);
  return propre(texte.slice(0, a)) + EVIDENCE_DEBUT + propre(texte.slice(a, b)) + EVIDENCE_FIN + propre(texte.slice(b));
}

/** Message d'une question posée sur la note ouverte : la note entière (coupée seulement au-delà de `max`, et alors
 *  signalée), le passage sélectionné mis en évidence s'il y en a un, puis la question. */
export function messageQuestion(nom: string, chemin: string, texte: string, selection: { from: number; to: number } | null, question: string, max: number, modifiable = false): string {
  const marque = selection ? mettreEnEvidence(texte, selection.from, selection.to) : mettreEnEvidence(texte, 0, 0);
  const coupe = marque.length > max;
  const passage = selection && selection.from !== selection.to ? texte.slice(Math.min(selection.from, selection.to), Math.max(selection.from, selection.to)).trim() : '';
  return [`NOTE ACTIVE : ${nom} (${chemin})` + (coupe ? ` — ATTENTION : note coupée après ${max} caractères, la fin n'est pas ci-dessous` : ' — note entière'),
    '---', coupe ? marque.slice(0, max) : marque, '---', '',
    ...(passage ? [`PASSAGE MIS EN ÉVIDENCE (entre ${EVIDENCE_DEBUT} et ${EVIDENCE_FIN} dans la note) : ${passage.length > 400 ? passage.slice(0, 400) + '…' : passage}`,
      'Réponds en tenant compte de TOUTE la note ; le passage mis en évidence est ce sur quoi porte d\'abord la question.',
      ...(modifiable ? [`MODIFICATION AUTORISÉE : si la question demande de changer le passage mis en évidence, écris le nouveau texte du passage, et lui seul, entre ${REMPL_DEBUT} et ${REMPL_FIN} (le texte qui remplacera exactement le passage, sans les ${EVIDENCE_DEBUT} ${EVIDENCE_FIN}). Sinon, n'utilise pas ces balises.`] : []),
      ''] : []),
    `QUESTION : ${question}`].join('\n');
}

/** Réponse de l'IA prête à coller dans une note : un encadré [!ia] daté, pour qu'on voie d'où vient le texte. */
export function encadrerReponseIA(reponse: string, date: string): string {
  const lignes = reponse.replace(/\r\n/g, '\n').trim().split('\n');
  return [`> [!ia] 🤖 Réponse de l'IA · ${date}`, ...lignes.map(l => (l.trim() ? '> ' + l : '>'))].join('\n') + '\n';
}

/** Sépare d'une réponse le texte de remplacement proposé pour le passage sélectionné (entre les balises de remplacement).
 *  remplacement : null si la réponse n'en propose pas ; reponse : la réponse sans les balises ni leur contenu. */
export function extraireRemplacement(reponse: string): { reponse: string; remplacement: string | null } {
  const i = reponse.indexOf(REMPL_DEBUT), j = i === -1 ? -1 : reponse.indexOf(REMPL_FIN, i);
  if (i === -1 || j === -1) return { reponse, remplacement: null };
  const dedans = reponse.slice(i + REMPL_DEBUT.length, j).replace(/^\n+|\n+$/g, '').replace(/[⟪⟫]/g, '');
  const reste = (reponse.slice(0, i) + reponse.slice(j + REMPL_FIN.length)).replace(/\n{3,}/g, '\n\n').trim();
  return { reponse: reste, remplacement: dedans.trim() ? dedans : null };
}

/** Où remplacer le passage dans le texte actuel de la note : à sa place d'origine s'il y est encore, sinon à son unique
 *  autre occurrence ; null si le passage a changé ou s'il y est plusieurs fois ailleurs (on ne devine pas). */
export function placeDuPassage(texte: string, from: number, original: string): { from: number; to: number } | null {
  if (!original) return null;
  if (texte.slice(from, from + original.length) === original) return { from, to: from + original.length };
  const i = texte.indexOf(original);
  return i !== -1 && texte.indexOf(original, i + 1) === -1 ? { from: i, to: i + original.length } : null;
}
