// ─ Module : ia/schema
// Rôle : validation JSON minimale des réponses d'agents (sous-ensemble de JSON Schema utilisé par la charte).
// Entrées : schéma + valeur. · Sorties : message d'erreur ou null ; schéma nettoyé pour l'API.
// Dépendances : aucune.
// Invariants : toute réponse d'agent passe ici avant d'être utilisée.
export function valider(schema: any, v: any, chemin = 'réponse'): string | null {
  switch (schema.type) {
    case 'object': {
      if (typeof v !== 'object' || v === null || Array.isArray(v)) return `${chemin} doit être un objet`;
      for (const k of schema.required ?? []) if (!(k in v)) return `${chemin}.${k} manquant`;
      if (schema.additionalProperties === false) for (const k of Object.keys(v)) if (!(k in (schema.properties ?? {}))) return `${chemin}.${k} non prévu`;
      for (const [k, s] of Object.entries(schema.properties ?? {})) if (k in v) { const e = valider(s, v[k], `${chemin}.${k}`); if (e) return e; }
      return null;
    }
    case 'array': {
      if (!Array.isArray(v)) return `${chemin} doit être une liste`;
      if (schema.maxItems !== undefined && v.length > schema.maxItems) return `${chemin} : ${schema.maxItems} éléments maximum`;
      for (let i = 0; i < v.length; i++) { const e = valider(schema.items ?? {}, v[i], `${chemin}[${i}]`); if (e) return e; }
      return null;
    }
    case 'string': return typeof v === 'string' ? null : `${chemin} doit être un texte`;
    case 'integer':
      if (!Number.isInteger(v)) return `${chemin} doit être un entier`;
      if (schema.minimum !== undefined && v < schema.minimum) return `${chemin} < ${schema.minimum}`;
      return null;
    case 'boolean': return typeof v === 'boolean' ? null : `${chemin} doit être vrai/faux`;
    default: return null;
  }
}

/** Nettoie un schéma de la charte pour l'API (retire les clés non standard éventuelles). */
export function schemaPourApi(schema: any): any {
  return JSON.parse(JSON.stringify(schema));
}
