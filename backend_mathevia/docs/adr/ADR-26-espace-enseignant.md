# ADR-26 — Espace de l'enseignant et fin du rôle Tuteur

- **Statut** : Accepté (15/12/2026), à la demande du porteur du projet.
- **Source** : C21, C22, C23, C28, H12 ; ADR-21 (liens vérifiés). Migration
  `0019_espace_enseignant`.

## Contexte
L'enseignant doit créer ses classes, y inviter ses élèves, leur écrire des cours, des exercices
et des quiz, et corriger leurs copies. Il peut aussi être le tuteur d'un élève : un rôle Tuteur
séparé n'a plus d'utilité.

## Décision
**Rôles.** `TUTEUR` n'est plus un rôle de l'application. Les comptes existants deviennent
`ENSEIGNANT_FORMATEUR` (affiché « Enseignant »), avec un profil d'enseignant déduit de leur
profil de tuteur. La valeur reste dans l'ENUM PostgreSQL, inutilisée. Les routes `/tuteur`
s'adressent à l'enseignant ; un suivi demande toujours l'accord de l'élève (15 ans ou plus) ou
de son parent.

**Invitations** (`invitation_classe`). L'enseignant ne peut plus ajouter un élève d'office.
Il invite une adresse ; l'élève accepte ou refuse dans son espace. La réponse ne dit jamais si
l'adresse est inscrite. Validité : 30 jours, puis purge. Un envoi par adresse, classe et jour,
et `INVITATIONS_MAX_PAR_JOUR` (100) par enseignant.

**Contenus de classe** (statut `CLASSE`, type `COURS`). Ils ne passent pas par la relecture et
n'apparaissent jamais au catalogue : seuls les élèves des classes à qui ils sont donnés les
ouvrent. Les questions d'un quiz sont figées dès qu'il est donné ou qu'un élève y a répondu.
Un quiz de classe n'a que des questions corrigées automatiquement ; une réponse rédigée relève
d'un exercice.

**Copies** (`copie`). Une copie par élève et par exercice donné, modifiable jusqu'à la
correction ; un retard est accepté et signalé. Note sur 20, commentaire, ou les deux. Le corrigé
n'est montré qu'à l'élève dont la copie est corrigée. L'enseignant ne voit que les copies des
élèves encore membres et qui partagent leurs données (C23).

## Conséquences
- `POST /groupes/{id}/apprenants` et `PUT /profil/tuteur` sont supprimés.
- Retirer un exercice d'une classe efface les copies rendues (l'écran le signale).
- L'export RGPD contient copies, invitations et contenus de classe ; l'effacement les supprime,
  sauf les quiz auxquels des élèves ont répondu.
- Retour arrière : les contenus `CLASSE` sont supprimés et le rôle Tuteur n'est pas recréé.
