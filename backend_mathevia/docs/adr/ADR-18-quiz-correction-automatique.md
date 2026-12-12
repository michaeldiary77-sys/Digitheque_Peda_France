# ADR-18 — Quiz : création, passation et correction automatique

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S9-01 (qui crée un quiz, H13 ; barème ; tolérance numérique), qui reste à tenir.
- **Source** : backlog S9 (T-S9-01 à T-S9-12) ; rappels du frontend (`features/quiz`) :
  questions une à une (C10), texte libre sans correction automatique (C61), correction
  visible une fois le quiz terminé (C9) ; ADR-15, ADR-17.

## Décision
**Qui crée un quiz (H13, proposition)** : le **concepteur**, comme les livres et les
fiches méthode. Le quiz suit le même cycle C31 (ADR-17) :
- la **vérification** (`POST /conception/quiz/{id}/verification`) tient lieu de
  compilation : le quiz a au moins une question, et chaque question est complète
  (contrôlé à la saisie et en base). Le quiz passe alors en `COMPILE` ;
- toute modification des questions (ajout, modification, suppression, ordre) ramène à
  `BROUILLON` ;
- la soumission, la relecture (le relecteur voit les questions et leurs réponses) et la
  publication sont celles du Sprint 8. `relecture.id_version_document` devient facultatif,
  car un quiz n'a pas de version LaTeX.

**Questions** (table `question`)
- Types : `QCM` (2 à 10 options, une ou plusieurs bonnes réponses), `NUMERIQUE` (valeur
  attendue et tolérance), `TEXTE_LIBRE` (réponse modèle, aucune correction automatique,
  C61).
- Ordre unique par quiz (`uq_question_ressource_ordre`). La contrainte est **différée**
  à la fin de la transaction, pour pouvoir réordonner ou supprimer en renumérotant.
- **Barème** : des points par question (1 par défaut, 0,01 à 100). Le score maximal est
  la somme des points de toutes les questions.

**Correction** (`app/services/correction.py`, fonctions pures)
- QCM : juste si les cases cochées sont **exactement** les bonnes réponses. Aucun point
  partiel ; une question à plusieurs réponses l'indique (`plusieurs_reponses`).
- NUMERIQUE : juste si |réponse − attendue| ≤ tolérance (absolue, bornes incluses). Le
  calcul se fait en `Decimal` (0,1 + 0,2 = 0,3 exactement). La saisie accepte la virgule,
  le point, les espaces de milliers et une fraction (« 3/4 »), mais ni l'écriture
  scientifique ni « nan ». Une saisie illisible n'est pas comptée fausse : elle répond
  422 et l'apprenant peut corriger sa saisie.
- TEXTE_LIBRE : `est_correcte` NULL. La question compte dans le score maximal mais pas
  encore dans le score ; le résultat indique `a_corriger` (correction au Sprint 10).

**Passation** (`/quiz`, rôle APPRENANT, compte actif)
- Le quiz doit être publié et accessible selon son niveau d'accès (service du Sprint 6 :
  un quiz « abonnés » est refusé jusqu'au Sprint 13).
- Une seule tentative `EN_COURS` par quiz et par apprenant (index unique partiel). Une
  seconde demande répond 409 ; la reprise arrive au Sprint 10.
- Les questions sont posées une à une, dans l'ordre : répondre à une autre question que
  la question affichée répond 409. Une réponse enregistrée ne se modifie plus.
- La bonne réponse n'est jamais renvoyée pendant la tentative. Le score se calcule à la
  fin, soit après la dernière réponse, soit par `terminer` (une question sans réponse
  vaut 0). Il est figé dans `tentative_quiz`.
- Le résultat donne le score et, pour chaque question, juste ou faux. Les bonnes
  réponses et les explications viendront avec la correction détaillée du Sprint 10.

**Quiz de test** (T-S9-07) : « Fractions : premiers pas » (CM2) reçoit 5 questions, avec
les trois types, une tolérance et une question à 2 points (`scripts/ressources_depart.py`).
Les réponses attendues ont été calculées à la main ; elles doivent encore être relues par
un mathématicien de l'équipe.

## Alternatives écartées
- **Tolérance relative (%)** : peu lisible pour un élève et inadaptée près de 0. Une
  tolérance absolue par question suffit pour les niveaux visés.
- **Points partiels au QCM** : barème plus difficile à expliquer ; à rouvrir avec les
  enseignants si besoin.
- **Questions versionnées comme les documents LaTeX** : inutile tant qu'un quiz publié
  ne se modifie plus (statut final, ADR-17).
- **Quiz ouverts à tous les rôles** : les tentatives d'enseignants fausseraient la
  progression des élèves ; un mode « aperçu » pourra être ajouté.

## Conséquences
- Le quiz « Probabilités » du catalogue n'a pas encore de questions : il n'apparaît pas
  dans `GET /quiz`, et le démarrer répond 409.
- Le Sprint 10 ajoutera la table de correction, la reprise, les modes entraînement et
  évaluation, et la correction du texte libre.
