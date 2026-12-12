# ADR-15 — Référentiel pédagogique, modèle des ressources et droits d'accès

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S6-01, qui reste à tenir avec l'équipe.
- **Source** : backlog S6 (T-S6-01 à T-S6-14) ; ADR-01, ADR-04, ADR-07 ; dictionnaire v2
  (annexe A : « le cycle est dérivé du niveau »).

## Contexte
Le Sprint 6 ouvre le catalogue : un référentiel (cycle, niveau, discipline, notion, type de
raisonnement), quatre types de ressources et une première règle d'accès (public ou
connexion requise). Les sprints suivants ajouteront les versions LaTeX (S7), la relecture et
la publication (S8), les questions de quiz (S9) et les abonnements (S13).

## Décision
**Référentiel** (migration `0008`)
- Tables `cycle`, `niveau`, `discipline`, `notion`, `type_raisonnement` ; clé UUID et code
  unique lisible (ADR-04). Les données sont chargées par la migration et ne changent que
  par migration.
- `niveau.code` reprend l'ENUM `niveau_scolaire` du Sprint 2, et `profil_apprenant.niveau`
  devient une clé étrangère vers lui. Aucune donnée n'est réécrite : aucune valeur n'est
  perdue (T-S6-05). Les tableaux de niveaux (enseignant, tuteur) ne peuvent pas porter de
  clé étrangère : leurs valeurs sont garanties par le même ENUM, et chaque valeur de l'ENUM
  a sa ligne dans `niveau` (test).
- Le cycle reste dérivé du niveau (`niveau.id_cycle`), sans être stocké dans les profils.
- La discipline initiale est les Mathématiques. Les notions proviennent des programmes
  officiels de l'Éducation nationale (cycles 2, 3, 4 et lycée). Cette **liste est
  provisoire** et doit être vérifiée par l'équipe pédagogique (T-S6-04).

**Ressources**
- Une table commune `ressource`, avec une table 1-1 par type (`livre`, `fiche_methode`,
  `quiz`, `exercice`), comme pour les profils (ADR-01).
- Un niveau principal par ressource (`id_niveau`), des notions (`ressource_notion`) et le
  type de raisonnement pour l'exercice. Le Sprint 7 (alignement) pourra déplacer ce lien
  vers les versions de document.
- `statut` (`BROUILLON`, `EN_RELECTURE`, `VALIDE`, `REFUSE`, `PUBLIE`) est une proposition ;
  la machine à états est arrêtée au Sprint 8. Seules les ressources `PUBLIE` sont au
  catalogue ; une ressource non publiée répond 404.
- La `licence` est obligatoire (T-S6-10) : les ressources de départ sont originales
  (CC BY-SA 4.0), sans aucun manuel d'éditeur.
- La recherche plein texte porte sur une colonne générée `recherche`
  (`to_tsvector('french', titre || ' ' || resume)`) avec un index GIN. La requête utilise
  `websearch_to_tsquery` et le classement `ts_rank`.

**Droits d'accès** (`app/services/acces.py`, décision pure et testée)
- `acces` vaut `PUBLIC` (visiteurs), `CONNECTE` (compte **actif**) ou `ABONNE` (refusé
  jusqu'aux abonnements du Sprint 13).
- Le visiteur ne voit que les ressources `PUBLIC`. Un utilisateur connecté voit toutes les
  ressources publiées, avec la mention `GRATUIT` ou `ABONNES` et un indicateur `accessible`.
- Les refus répondent 401 (connexion requise) ou 403 (compte non activé, abonnement requis),
  avec un message clair et l'en-tête `X-Code-Acces`.

## Alternatives écartées
- **Table unique avec colonnes nullable par type** : beaucoup de colonnes vides et aucun
  CHECK possible par type.
- **Codes de niveau en texte libre dans le référentiel** : la clé étrangère depuis les
  profils exigerait une reprise de données ; réutiliser l'ENUM l'évite.
- **Recherche par `ILIKE`** : sans racinisation (« équations » ne trouverait pas
  « équation »), sans classement par pertinence et sans index.

## Conséquences
- Ajouter un niveau suppose une migration (ENUM et ligne `niveau`).
- La recherche ignore les accents différents (« equation » ne trouve pas « équation ») ;
  l'extension `unaccent` pourra être ajoutée si le besoin est confirmé.
- Les notions des ressources ne sont pas encore cherchées en plein texte (filtre `notion`
  seulement).
