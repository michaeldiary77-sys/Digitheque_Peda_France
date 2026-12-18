# ADR-30 — Contenus des programmes de Madagascar (4e et 2nde)

- **Statut** : Accepté (17/12/2026), à la demande du porteur du projet.
- **Source** : programmes annuels de mathématiques 4e (T8) et 2nde (T10) ; ADR-15, ADR-18,
  ADR-26. Migration `0022_notions_madagascar`.

## Contexte
Le catalogue n'avait que quelques ressources de départ, et le référentiel suivait les programmes
français. Il faut des cours, exercices et quiz des deux classes pour essayer la plateforme.

## Décision
- Un chapitre est un fichier TOML de `contenus/`, suivi par Git : un cours, des exercices
  corrigés et un quiz. `scripts/charger_contenus.py` contrôle tout, puis charge PostgreSQL. Il se
  relance sans doublon et garde les questions d'un quiz déjà commencé.
- 17 notions s'ajoutent au référentiel ; celles qui existaient sont réutilisées.
- Un cours peut être publié au catalogue et donné à une classe. Le corrigé d'un exercice s'ouvre
  à la demande, sauf si l'exercice a été donné par une classe de l'élève : il attend alors la
  correction de sa copie.
- En production, l'API charge les contenus à son démarrage, en arrière-plan (`app/main.py`), sans dépendre des
  réglages de l'hébergeur. Un échec est écrit dans le journal et ne bloque rien.
- Accès par défaut : `CONNECTE` (gratuit avec un compte).
- Pas de relecture par un enseignant pendant les essais, sur décision du porteur du projet. La
  source de chaque ressource indique l'aide d'une IA, et les corrections de quiz restent
  affichées « en attente de validation ».

## Conséquences
- Avant une ouverture à de vrais élèves, faire relire les contenus.
- Le pilote (« Puissances de 10 » en 4e, « Second degré » en 2nde) est complété le 18/12/2026 :
  24 chapitres en 4e et 14 en 2nde couvrent tous les objectifs des deux programmes. Les
  résultats ont été contrôlés par calcul formel, pas par un enseignant.
- Quand un chargement ajoute des ressources, toutes sont redatées à une seconde d'écart : le
  catalogue, trié du plus récent au plus ancien, suit alors l'ordre des chapitres.
- `GET /ressources` accepte jusqu'à 500 ressources. Les listes de choix (travail d'une classe,
  parcours, établissement) sont rangées par niveau, et la page des quiz s'ouvre sur le niveau
  de l'élève.
- Les chapitres de géométrie ont 71 figures SVG (109 avec celles des quiz), dessinées par `scripts/dessiner_figures.py` et
  servies par le site (`frontend_mathevia/public/figures/`). Le texte les place par leur nom,
  `![description](nom)` : aucune image extérieure n'est acceptée. Un test vérifie que chaque
  figure citée existe et correspond au script.
- Les 13 quiz de géométrie ont 52 figures : dans la question si elle n'y donne pas la réponse,
  sinon dans la correction. Une question déjà commencée peut recevoir ou perdre une figure ;
  le reste de son texte reste figé. Les listes d'erreurs montrent l'énoncé sans figure.
