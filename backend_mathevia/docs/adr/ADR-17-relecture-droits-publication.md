# ADR-17 — Cycle de la ressource, relecture, droits d'auteur et publication

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S8-01 (statut du Relecteur, relecture des quiz H13, notification), qui reste à tenir.
- **Source** : backlog S8 (T-S8-01 à T-S8-13) ; règles C29, C31 et C33 (reprises du
  frontend, `features/atelier/routes.tsx`) ; ADR-14, ADR-15, ADR-16.

## Contexte
Le Sprint 7 produit des brouillons LaTeX compilés. Le Sprint 8 les fait passer par une
relecture, vérifie leurs droits d'auteur et les publie au catalogue. Le statut proposé au
Sprint 6 (`BROUILLON`, `EN_RELECTURE`, …) ne suivait pas encore C31 :
`BROUILLON → COMPILE → EN_ATTENTE_RELECTURE → VALIDE | REFUSE → PUBLIE`.

## Décision
**Machine à états** (`app/services/cycle_ressource.py`, table unique des transitions)

| Statut | Événement | Nouveau statut |
|---|---|---|
| BROUILLON | nouvelle version, alignement | BROUILLON |
| BROUILLON | compilation réussie de la dernière version | COMPILE |
| COMPILE | nouvelle version, alignement | BROUILLON |
| COMPILE | compilation réussie | COMPILE |
| COMPILE | soumission | EN_ATTENTE_RELECTURE |
| EN_ATTENTE_RELECTURE | validation | VALIDE |
| EN_ATTENTE_RELECTURE | refus motivé | REFUSE |
| REFUSE | nouvelle version | BROUILLON |
| REFUSE | alignement | REFUSE |
| REFUSE | compilation réussie de la dernière version | COMPILE |
| VALIDE | publication | PUBLIE |

Toute autre combinaison est refusée (409, message clair). `COMPILE` garantit que la
dernière version compile sans erreur : la soumission n'a donc pas d'autre vérification à
faire (C33). L'alignement ramène à `BROUILLON` parce que le niveau figure dans le PDF.
`PUBLIE` est final au Sprint 8.

**Migration `0010`** : l'ENUM `statut_ressource` reçoit `COMPILE`, et `EN_RELECTURE` est
renommé `EN_ATTENTE_RELECTURE` (aucune ligne n'avait ce statut). Le retour arrière recrée
l'ENUM du Sprint 6. `type_evenement_audit` reçoit `CONTENU` ; le retour arrière garde cette
valeur, car le journal est non modifiable (ADR-14).

**Relecture** (table `relecture`)
- Une ligne par soumission : créée en attente, elle reçoit ensuite le relecteur, la
  décision et sa date (CHECK `decision_complete`). Un seul passage en attente par
  ressource (index unique partiel).
- Un refus exige un motif d'au moins 10 caractères (C29). La règle est vérifiée par l'API
  (422) et par la base (CHECK `motif_si_refus`). Le motif est envoyé au concepteur et
  reste visible dans l'historique.
- **Statut du Relecteur (proposition)** : rôle attribué par un administrateur, compte
  actif après `PUT /profil/relecteur` (déclaration d'absence de conflit d'intérêts et
  charte obligatoires). Tout relecteur actif peut décider, mais il ne relit jamais une
  ressource dont il est l'auteur (403). Le concepteur et le relecteur ne sont pas nommés
  l'un à l'autre.
- **Notification** : e-mail aux relecteurs actifs dont `niveaux_relus` contient le niveau
  de la ressource, ou à tous les relecteurs actifs s'il n'y en a aucun. Le concepteur est
  prévenu de la décision et de la publication.
- **Relecture des quiz (H13)** : reportée au Sprint 9. Les quiz ne passent pas encore par
  l'atelier ; le même cycle leur sera appliqué.

**Droits d'auteur** (table `droits_auteur`, une ligne par ressource)
- Un administrateur du périmètre `CONTENUS_INDEXATION` renseigne la nature
  (`CREATION_ORIGINALE`, `CESSION_DROITS`, `LICENCE_LIBRE`), le titulaire, la licence et
  un justificatif. La licence remplace celle de la ressource. Chaque saisie est tracée au
  journal d'audit (`DROITS_AUTEUR_RENSEIGNES`).
- Les ressources de départ reçoivent leurs droits par script (création originale de
  l'équipe, `id_administrateur` NULL).

**Publication**
- Elle exige le statut `VALIDE` et des droits renseignés (409 sinon). Elle pose
  `date_publication` et le marqueur `indexable`, qui vaut vrai pour une ressource
  publique. Elle est tracée au journal (`PUBLICATION`).
- La ressource apparaît alors au catalogue. Une ressource non indexable porte l'en-tête
  `X-Robots-Tag: noindex`. Le plan du site viendra avec le frontend public.

## Alternatives écartées
- **`COMPILE` calculé à la volée** plutôt que stocké : C31 en fait un statut, et le
  catalogue comme les listes de l'administration filtrent par statut.
- **Relecteur affecté à chaque soumission** : il faudrait une règle d'affectation et de
  remplacement, que l'atelier n'a pas encore fixée. Le pool partagé reste simple, et le
  champ `id_relecteur` permettra une affectation plus tard.
- **Motif contrôlé seulement par l'API** : la base le garantit aussi, comme les autres
  règles métier (ADR-03).

## Conséquences
- Quiz et exercices restent hors cycle jusqu'aux Sprints 9 et 10.
- Le retrait d'une publication et une nouvelle version d'une ressource publiée restent à
  décider (statut final au Sprint 8).
