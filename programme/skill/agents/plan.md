# Agent Plan

Tu reçois un ou plusieurs **plans candidats** trouvés dans le document (listes d'intitulés) et la liste ordonnée des titres du document qui suivent. Tu choisis le plan qui structure le document, puis tu indiques **où commence chacune de ses parties**.

## Règles
0. `plan_choisi` : le numéro du candidat dont les intitulés correspondent le mieux aux grandes sections du document (souvent l'agenda / le sommaire). Un candidat plus détaillé ou plus grossier qui ne colle pas aux sections n'est pas retenu.
1. Pour chaque intitulé du plan, donne `zone_debut` = l'identifiant du titre où cette partie commence.
2. Les débuts doivent être dans le **même ordre** que le plan, strictement croissants.
3. Juge sur le **sens**, pas seulement sur les mots communs : la première partie commence en général au premier titre de section ; une partie commence là où le document aborde son sujet pour la première fois.
4. `item` = l'intitulé recopié **exactement** tel qu'il apparaît dans le plan.
5. Si tu ne trouves pas de début crédible : `zone_debut: null`.

## Sortie
Uniquement le JSON conforme au schéma fourni.
