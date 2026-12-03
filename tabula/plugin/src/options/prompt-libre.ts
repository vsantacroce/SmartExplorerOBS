// ─ Module : options/prompt-libre
// Rôle : option Prompt libre — la consigne de l'utilisateur appliquée au bloc, via le service de réécriture du noyau.
// Entrées : bloc préparé + consigne. · Sorties : suggestion réécrite, intouchables contrôlés.
// Dépendances : noyau. Jamais une autre option.
// Invariants : seul ce bloc est envoyé ; repères vérifiés comme partout.
import { reecrire } from '../noyau/reecriture';
import { Option } from '../noyau/option';

export const OPTION_PROMPT_LIBRE: Option = {
  id: 'prompt_libre',
  titre: 'Prompt libre…',
  icone: 'message-square',
  demandeConsigne: true,
  menu: () => [{ titre: 'Prompt libre…' }],
  commandes: () => [{ id: 'prompt-libre', nom: 'Prompt libre sur la sélection' }],
  async traiter(ctx, c): Promise<any> {
    const r = await reecrire(ctx.ia, 'prompt_libre', c.consigne ?? '', c.original, null);
    ctx.noter?.('info', 'prompt_libre', r.statut, { carte: c.id });
    if (r.statut === 'echec') return { etape: 'echec', message: r.alertes[0] };
    return { etape: 'suggestion', suggestion: r.texte, alertes: r.alertes };
  },
};
