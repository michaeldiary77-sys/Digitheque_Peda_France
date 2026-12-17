# ADR-27 — Suivi d'un élève, espace parent et exercices adaptés

- **Statut** : Accepté (17/12/2026), à la demande du porteur du projet.
- **Source** : « Exigences de la vision École Virtuelle » v0.1 (EV-01, EN-01, EN-03, EN-07,
  EN-08) ; C7, C8, C19, C22, C23 ; ADR-20, ADR-21, ADR-26. Aucune migration.

## Contexte
Le document ne dit rien des parents, dont l'espace se limitait à des pourcentages. La page
ouverte par l'e-mail d'accord parental n'existait pas : un élève de moins de 15 ans ne pouvait
pas être activé depuis le site.

## Décision
**Un seul calcul** (`services/suivi_eleve.py`) sert au parent et à l'enseignant : travail donné
et notes, derniers quiz, réussite par semaine (six semaines), notions sous 50 % de réussite.

**Parent** : `GET /parent/tableau-de-bord` résume chaque enfant ; `GET /parent/enfants/{id}/suivi`
donne le détail, les conseils reçus et trois exercices à proposer. Aucun chiffre sans lien
vérifié. Le parent peut retirer un enfant (journalisé) ; l'accord parental n'est pas modifié.
Il voit la note et le commentaire, pas le texte de la copie.

**Enseignant** : le suivi individuel ne montre que le travail de sa classe, et aucun titre de quiz
d'un collègue. Le pourcentage global et les notions restent calculés sur tous les quiz (C22).

**Exercices adaptés** (`GET /entrainement/suggestions`) : contenus publiés et accessibles, du
niveau de l'élève ou d'un niveau inférieur du même cycle. Ordre : notions faibles, notions
choisies au profil, niveau, révision. Un quiz réussi à 80 % n'est plus proposé. Aucune IA.

## Conséquences
- Les seuils (50 %, 80 %) sont des constantes, à valider avec les enseignants.
- La qualité des propositions dépend du nombre de contenus publiés par niveau.
