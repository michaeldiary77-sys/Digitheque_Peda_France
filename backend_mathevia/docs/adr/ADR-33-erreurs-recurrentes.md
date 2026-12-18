# ADR-33 — Erreurs qui reviennent

- **Statut** : Accepté (18/12/2026), à la demande du porteur du projet.
- **Source** : « École Virtuelle » v0.1 : DG-03 ; ADR-18, ADR-19, ADR-20.

## Décision
- Première version **sans IA**, déduite des réponses aux quiz terminés depuis 90 jours. Calcul à la
  demande : aucune table, aucune donnée en plus.
- Seule compte une question dont la **dernière** réponse est fausse : une erreur corrigée disparaît.
- Pour un élève :
  - une **question ratée au moins deux fois**, avec sa réponse et s'il redonne toujours la même ;
  - une **habitude**, quand la même nature d'erreur touche au moins deux questions différentes :
    signe inversé, virgule mal placée (résultat multiplié ou divisé par 10, 100 ou 1 000), réponse
    incomplète à un QCM à plusieurs réponses.
- Pour une classe : les questions ratées par au moins deux élèves, la réponse fausse la plus
  fréquente, et le nombre d'élèves par habitude.
- La bonne réponse n'est pas affichée : l'élève refait le quiz pour la retrouver.
- Vu par l'élève, son parent et l'enseignant de sa classe, avec les mêmes droits que le suivi. Un
  enseignant ne voit pas les quiz de classe d'un autre.

## Conséquences
- Les réponses rédigées, les copies et les Battles ne sont pas analysées. Les erreurs de raisonnement
  (DG-02, IA-03) attendent l'IA.
- Une nature est un indice : un élève peut trouver l'opposé du résultat pour une autre raison.
