# ADR-34 — Maîtrise des notions et rigueur des copies, sans IA

- **Statut** : Accepté (18/12/2026), à la demande du porteur du projet.
- **Source** : « École Virtuelle » v0.1 : DG-01, DG-02 ; ADR-20, ADR-26, ADR-33.

## Décision
- **DG-01** : chaque notion porte un niveau, calculé sur le dernier essai de chaque quiz :
  - **à renforcer** sous 50 % de réussite ;
  - **acquise** à partir de 80 %, si les quiz passés comptent au moins cinq questions : une ou deux
    réponses justes ne prouvent rien ;
  - **en cours** dans les autres cas.
  Pour une classe, les cinq questions se comptent par élève.
- **DG-02** : en corrigeant une copie, l'enseignant peut apprécier le **raisonnement**, la
  **rédaction** et les **calculs** (à revoir, assez bien, bien). Chaque critère est facultatif, et une
  appréciation suffit pour corriger une copie.
- L'élève et son parent voient les six dernières appréciations de chaque critère. L'enseignant voit
  celles de sa classe, et le nombre d'élèves par niveau selon leur dernière appréciation.
- Ces appréciations ne changent ni la note, ni la progression par notion.

## Conséquences
- Migration `0024_criteres_copie` : trois colonnes facultatives dans `copie`, effacées avec elle.
- DG-02 dépend du travail de l'enseignant. Une IA pourra proposer ces appréciations ; l'enseignant
  décidera toujours (NF-01).
- Les seuils de 50 % et 80 % restent à confirmer par le porteur du projet.
