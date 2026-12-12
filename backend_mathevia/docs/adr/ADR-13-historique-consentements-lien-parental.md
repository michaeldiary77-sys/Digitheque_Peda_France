# ADR-13 — Historique des consentements RGPD et lien d'accord parental

- **Statut** : Proposé (12/12/2026), à valider par l'équipe (PO et juriste pour Q-08, H4, Q-26)
- **Source** : plan de sprints S4 ; DS_02, DS_03 ; C1, C8 ; H4, H27 ; Q-08, Q-26 ; ADR-05

## Contexte
Le Sprint 4 doit permettre de **donner et retirer** son consentement RGPD (S4-1), de
**prouver** chaque décision avec sa date (S4-3) et de faire **valider par un parent** le
compte d'un élève de moins de 15 ans (S4-2, S4-4).

Le schéma du Sprint 1 ne le permettait pas :
- `ck_consentement_rgpd_decision_vraie` (« proposé », Q-08) interdisait d'enregistrer un
  retrait : la seule trace possible aurait été le journal d'audit ;
- `consentement_parental` n'avait ni secret pour le lien envoyé au parent, ni date de
  demande pour faire expirer ce lien.

## Décision
**Consentement RGPD** (migration `0006`)
- Le CHECK `decision = vrai` est supprimé. `consentement_rgpd` devient l'**historique** des
  décisions d'un compte : vrai = acceptation, faux = retrait. Aucune ligne n'est modifiée ni
  supprimée ; la décision en vigueur est la plus récente.
- Le refus **avant** inscription reste anonyme dans `refus_consentement_rgpd` (H27) : aucun
  compte n'est créé et aucune donnée personnelle n'est conservée.
- Après un retrait, toutes les sessions du compte sont fermées. À la connexion suivante,
  l'étape `CONSENTEMENT_RGPD` est proposée et toute route protégée répond 403, sauf la
  lecture de l'état et le nouvel accord.

**Accord parental** (migration `0006`)
- `consentement_parental` reçoit `jeton_hash` (empreinte SHA-256 du lien, unique, ADR-05)
  et `date_demande`. Le lien expire 7 jours après la demande (Q-26), durée calculée par
  l'application (`CONSENTEMENT_PARENTAL_DUREE_JOURS`).
- Chaque envoi crée une ligne. Un nouvel envoi efface le jeton des demandes encore en
  attente : elles restent dans l'historique mais leur lien ne fonctionne plus. Au plus
  3 envois par 24 h (`CONSENTEMENT_PARENTAL_MAX_PAR_JOUR`).
- Le parent n'a pas besoin de compte (`moyen_verification = EMAIL_LIEN`, H4). Il atteste son
  autorité parentale, puis accepte ou refuse. Le jeton est effacé après la décision : le lien
  ne sert qu'une fois. Si l'adresse est celle d'un compte Parent, il est cité (`id_parent`)
  et devient l'auteur de l'événement d'audit ; sinon l'auteur est nul.
- Accord : le compte devient `ACTIF` si le profil est complet. Refus ou absence de réponse :
  il reste `EN_ATTENTE_ACTIVATION` (dictionnaire v2). L'élève peut solliciter un autre
  responsable légal.
- Modifier sa date de naissance ne contourne pas l'accord : un compte actif qui passe sous
  15 ans sans accord confirmé revient en `EN_ATTENTE_ACTIVATION`.

**Audit** : type `DROIT_RGPD`, actions `CONSENTEMENT_RGPD_DONNE`, `CONSENTEMENT_RGPD_RETIRE`,
`DEMANDE_CONSENTEMENT_PARENTAL`, `CONSENTEMENT_PARENTAL_CONFIRME`, `CONSENTEMENT_PARENTAL_REFUSE`.
L'ENUM `type_evenement_audit` n'est pas modifié (H28).

## Alternatives écartées
- **Garder le CHECK et tracer le retrait dans l'audit seulement** : l'état du consentement
  dépendrait du journal d'audit, qui n'est pas fait pour cela (H16).
- **Une ligne par compte, mise à jour** : on perdrait la preuve datée des décisions
  successives (S4-3).
- **Lien parental en JWT signé sans stockage** : impossible de le rendre inutilisable après
  usage ou après un nouvel envoi.

## Conséquences
- Le `downgrade` de `0006` supprime les retraits pour pouvoir remettre le CHECK : à réserver
  au développement.
- Le texte d'information affiché avant la décision (C1) et celui de l'e-mail au parent sont
  provisoires (Q-26).
- Le retrait de l'accord par le parent, une fois donné, n'est pas encore prévu : il demande
  d'authentifier le parent (à voir avec les droits RGPD du Sprint 5).
- La vérification du parent par simple lien e-mail reste l'hypothèse H4, à valider par le
  juriste.
