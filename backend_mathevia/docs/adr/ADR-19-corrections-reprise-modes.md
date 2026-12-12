# ADR-19 — Quiz : correction détaillée, reprise, modes entraînement et évaluation

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S10-01 (correction du texte libre C61, règles de reprise H6), qui reste à tenir.
- **Source** : backlog S10 (T-S10-01 à T-S10-13) ; rappels du frontend : correction
  visible une fois le quiz terminé (C9), texte libre sans correction automatique (C61) ;
  ADR-17, ADR-18.

## Décision
**Modes** (ENUM `mode_quiz`, colonne `tentative_quiz.mode`, choisi au démarrage)
- `ENTRAINEMENT` (par défaut) : après chaque réponse, `retour` indique juste ou faux, la
  bonne réponse et l'explication de la question qui vient d'être répondue. Les questions
  restent posées une à une, et une réponse enregistrée ne se modifie plus.
- `EVALUATION` : aucun retour avant la fin (C9), comme au Sprint 9.
- Les tentatives du Sprint 9 deviennent des tentatives d'entraînement (défaut en base).

**Reprise (H6, proposition)**
- Une tentative `EN_COURS` se reprend, avec ses réponses, depuis n'importe quelle
  session : `GET /quiz/{id}/tentative-en-cours`. Démarrer une seconde tentative répond
  409 et donne l'identifiant de la tentative en cours dans l'en-tête
  `X-Tentative-En-Cours`.
- **Délai : 7 jours** après le début (`QUIZ_REPRISE_JOURS`). Passé ce délai, la tentative
  est terminée d'office à la première lecture (les questions sans réponse valent 0), et
  une nouvelle tentative peut démarrer. Pas de tâche planifiée : l'expiration est
  constatée à la lecture, ce qui suffit à garantir la règle.
- La durée indicative du quiz (`duree_minutes`) n'est pas un chronomètre.

**Correction détaillée** (table `correction`, une par question au plus)
- Le concepteur saisit `correction_latex` avec la question : texte et formules LaTeX
  entre `$…$`, rendus par le frontend (pas de compilation PDF). La retirer (null) supprime
  la correction ; la modifier crée une correction nouvelle, donc à valider de nouveau.
- Le relecteur voit les corrections avec le quiz. **Valider le quiz valide ses
  corrections** (`id_validateur`, `date_validation`) ; un refus les laisse à valider.
- `GET /quiz/tentatives/{id}/correction` répond **409 tant que la tentative n'est pas
  terminée**. Ensuite, pour chaque question : la réponse donnée, la bonne réponse,
  l'explication, la correction LaTeX et si elle a été validée.

**Texte libre (C61, proposition) : auto-évaluation**
- Une fois la tentative terminée, l'apprenant compare sa réponse à la réponse modèle et
  à la correction, puis se juge **juste ou faux, une seule fois** par réponse.
- En **entraînement**, ce jugement compte : tout ou rien, et le score est recalculé.
- En **évaluation**, il est enregistré mais **ne change pas le score** : la réponse reste
  « à corriger », pour un enseignant (correction par l'enseignant : sprint à venir).
- En base, `ck_reponse_apprenant_auto_evaluation_texte_libre` réserve l'auto-évaluation
  aux réponses rédigées.

**Corrections du quiz de test** (T-S10-08) : les 5 questions de « Fractions : premiers
pas » reçoivent une correction rédigée (`scripts/ressources_depart.py`, ajout idempotent).
Elles sont chargées « à valider » : **un mathématicien de l'équipe doit les relire**.

## Alternatives écartées
- **Correction du texte libre par mots-clés ou par l'IA** : peu fiable pour une
  justification mathématique, et l'assistant IA reste désactivé (ADR-11).
- **Auto-évaluation comptée en évaluation** : l'élève fixerait sa propre note.
- **Chronomètre strict** : à rouvrir avec les enseignants ; il pénaliserait les élèves
  interrompus (connexion, temps de classe).
- **Correction compilée en PDF** : lourde pour quelques lignes par question ; le rendu
  `$…$` côté frontend (KaTeX) suffit.
- **Points partiels à l'auto-évaluation** : plus difficile à expliquer à un élève.

## Conséquences
- Le score d'une tentative d'entraînement peut changer après la fin (auto-évaluation) ;
  celui d'une évaluation est figé.
- Les questions sans correction rédigée affichent la bonne réponse et l'explication.
- Reste à faire : correction du texte libre par l'enseignant, et des modes ou délais
  propres à chaque quiz si l'atelier le demande.
