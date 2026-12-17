# ADR-29 — Équipe d'un établissement et indicateurs

- **Statut** : Accepté (17/12/2026), à la demande du porteur du projet.
- **Source** : « École Virtuelle » v0.1 : ET-01, ET-02, ET-03 ; C23, C24 ; ADR-24, ADR-26.
  Migration `0021_equipe_etablissement`.

## Contexte
L'administrateur d'un établissement ne gérait que des places. Pour rattacher une classe, il
devait recopier un identifiant technique que l'enseignant ne voyait nulle part.

## Décision
- L'établissement **invite** ses enseignants par e-mail. Chacun accepte, refuse ou part quand il
  veut. La réponse ne dit jamais si une adresse est inscrite. Mêmes limites que pour les classes :
  un message par adresse et par jour, `INVITATIONS_MAX_PAR_JOUR` (100) par établissement.
- Il voit les classes des membres et les rattache à l'abonnement depuis une liste. Au départ d'un
  enseignant, ses classes sont détachées et leurs places libérées.
- Il voit des résultats **moyens** par classe, et seulement si trois élèves au moins en ont :
  aucun élève n'est reconnaissable, et aucune copie ni note n'est transmise.
- Il peut donner un quiz ou un exercice du catalogue à une classe. La consigne dit qui le donne ;
  l'enseignant garde la main (modifier, retirer).
- L'équipe et les indicateurs ne demandent pas d'abonnement ; les places, si.

## Conséquences
- `POST /etablissement/groupes` accepte toujours l'identifiant d'une classe (compatibilité).
- Le seuil de trois élèves (`EFFECTIF_MIN`) est à valider avec le délégué à la protection des
  données. Les rapports (ET-04) et la consommation d'IA (ET-06) restent à faire.
