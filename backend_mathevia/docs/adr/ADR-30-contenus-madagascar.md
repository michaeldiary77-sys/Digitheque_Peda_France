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
- En production, l'API charge les contenus à son démarrage (`app/main.py`), sans dépendre des
  réglages de l'hébergeur. Un échec est écrit dans le journal et ne bloque rien.
- Accès par défaut : `CONNECTE` (gratuit avec un compte).
- Pas de relecture par un enseignant pendant les essais, sur décision du porteur du projet. La
  source de chaque ressource indique l'aide d'une IA, et les corrections de quiz restent
  affichées « en attente de validation ».

## Conséquences
- Avant une ouverture à de vrais élèves, faire relire les contenus.
- Pilote : « Puissances de 10 » (4e) et « Second degré » (2nde). Restent 23 objectifs en 4e et 9
  en 2nde, plus la fin de l'objectif « équations » de 2nde (troisième degré, rationnelles).
- La liste « Donner un travail » ne charge que 100 ressources : la filtrer par niveau et par type
  avant de charger tous les chapitres.
