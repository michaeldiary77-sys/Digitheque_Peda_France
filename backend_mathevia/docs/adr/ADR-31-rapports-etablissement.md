# ADR-31 — Rapports d'activité d'un établissement

- **Statut** : Accepté (18/12/2026), à la demande du porteur du projet.
- **Source** : « École Virtuelle » v0.1 : ET-04, ET-03 ; ADR-29.

## Décision
- Le rapport porte sur une période choisie (30 jours par défaut, un an au plus), à l'écran et en
  PDF. Il compare la réussite à la période précédente, de même durée.
- Il est **calculé à la demande** : aucune table, aucune donnée d'élève en plus.
- Mêmes règles que les indicateurs : des moyennes, jamais le résultat d'un élève, à partir de trois
  élèves dont les données sont partagées. Les totaux n'additionnent que les classes affichées,
  sinon on retrouverait une petite classe masquée par soustraction.
- La réussite compte **tous** les quiz terminés pendant la période. L'écran « Établissement »
  compte le dernier essai de chaque quiz, sans limite de date : les deux chiffres peuvent différer.
- Le PDF est produit sans dépendance (`services/pdf.py`), comme les factures.

## Conséquences
- Un rapport ancien recalculé peut changer : élève parti, consentement retiré ou compte effacé. Pour
  garder une version, télécharger le PDF.
- Les jours sont ceux de l'heure de Paris.
