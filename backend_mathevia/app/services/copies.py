"""Copies des élèves : remise d'un exercice donné à la classe, correction (migration 0019).

L'élève remet une réponse rédigée et peut la modifier tant qu'elle n'est pas corrigée, même en
retard (le retard est signalé). L'enseignant de la classe la corrige, et peut revoir sa
correction. Comme pour le suivi (C23), il ne voit que les copies des élèves toujours membres de
la classe et qui partagent leurs données.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import (
    Affectation,
    AppartenanceGroupe,
    Copie,
    Groupe,
    PageCopie,
    Ressource,
    TypeRessource,
    Utilisateur,
)
from app.services import groupes
from app.services.authentification import maintenant
from app.services.conception import ErreurConception


def copie_de(session: Session, affectation: Affectation, apprenant: Utilisateur) -> Copie | None:
    return session.scalar(
        select(Copie).where(
            Copie.id_affectation == affectation.id_affectation,
            Copie.id_apprenant == apprenant.id_utilisateur,
        )
    )


def corrige_a_attendre(
    session: Session, ressource: Ressource, utilisateur: Utilisateur | None
) -> bool:
    """Exercice du catalogue donné par une classe de l'élève : son corrigé ne s'ouvre qu'une
    fois la copie corrigée, comme dans le travail donné."""
    if utilisateur is None:
        return False
    uid = utilisateur.id_utilisateur
    corrigee = exists().where(
        Copie.id_affectation == Affectation.id_affectation,
        Copie.id_apprenant == uid,
        Copie.date_correction.is_not(None),
    )
    return session.scalar(
        select(
            exists()
            .where(
                Affectation.id_ressource == ressource.id_ressource,
                AppartenanceGroupe.id_groupe == Affectation.id_groupe,
                AppartenanceGroupe.id_apprenant == uid,
            )
            .where(~corrigee)
        )
    )


def en_retard(copie: Copie, affectation: Affectation) -> bool:
    return affectation.date_echeance is not None and copie.date_rendu > affectation.date_echeance


def affectation_de(
    session: Session, apprenant: Utilisateur, id_affectation: UUID
) -> tuple[Affectation, Groupe]:
    """404 si l'affectation n'est pas donnée à une classe de l'élève."""
    ligne = session.execute(
        select(Affectation, Groupe)
        .join(Groupe, Groupe.id_groupe == Affectation.id_groupe)
        .join(AppartenanceGroupe, AppartenanceGroupe.id_groupe == Groupe.id_groupe)
        .where(
            Affectation.id_affectation == id_affectation,
            AppartenanceGroupe.id_apprenant == apprenant.id_utilisateur,
        )
    ).one_or_none()
    if ligne is None:
        raise ErreurConception("Travail introuvable.", 404)
    return ligne.tuple()


def copie_modifiable(
    session: Session, affectation: Affectation, apprenant: Utilisateur
) -> Copie | None:
    """Copie déjà rendue mais non corrigée, ou None ; les envois simultanés se suivent."""
    ressource = (
        session.get(Ressource, affectation.id_ressource) if affectation.id_ressource else None
    )
    if ressource is None or ressource.type_ressource is not TypeRessource.EXERCICE:
        raise ErreurConception("Seul un exercice se rend par une copie.", 422)
    # Verrou de la ligne de l'élève dans la classe.
    session.execute(
        select(AppartenanceGroupe.id_apprenant)
        .where(
            AppartenanceGroupe.id_groupe == affectation.id_groupe,
            AppartenanceGroupe.id_apprenant == apprenant.id_utilisateur,
        )
        .with_for_update()
    )
    copie = copie_de(session, affectation, apprenant)
    if copie is not None:
        session.refresh(copie)
        if copie.date_correction is not None:
            raise ErreurConception("Votre copie est déjà corrigée : elle ne change plus.", 409)
    return copie


def rendre(session: Session, affectation: Affectation, apprenant: Utilisateur, texte: str) -> Copie:
    copie = copie_modifiable(session, affectation, apprenant)
    if not texte and not session.scalar(
        select(PageCopie.id_page)
        .where(
            PageCopie.id_affectation == affectation.id_affectation,
            PageCopie.id_apprenant == apprenant.id_utilisateur,
        )
        .limit(1)
    ):
        raise ErreurConception("Écrivez votre réponse ou ajoutez une photo de votre copie.", 422)
    if copie is None:
        copie = Copie(
            id_affectation=affectation.id_affectation, id_apprenant=apprenant.id_utilisateur
        )
        session.add(copie)
    copie.texte = texte
    copie.date_rendu = maintenant()
    session.flush()
    return copie


LigneCopie = tuple[Copie, Affectation, Groupe, Ressource, Utilisateur]


def copies_recues(
    session: Session, enseignant: Utilisateur, id_copie: UUID | None = None
) -> list[LigneCopie]:
    """Copies des classes de l'enseignant : à corriger d'abord, les plus anciennes en tête."""
    requete = (
        select(Copie, Affectation, Groupe, Ressource, Utilisateur)
        .join(Affectation, Affectation.id_affectation == Copie.id_affectation)
        .join(Groupe, Groupe.id_groupe == Affectation.id_groupe)
        .join(Ressource, Ressource.id_ressource == Affectation.id_ressource)
        .join(Utilisateur, Utilisateur.id_utilisateur == Copie.id_apprenant)
        .join(
            AppartenanceGroupe,
            (AppartenanceGroupe.id_groupe == Groupe.id_groupe)
            & (AppartenanceGroupe.id_apprenant == Copie.id_apprenant),
        )
        .where(Groupe.id_enseignant == enseignant.id_utilisateur)
        .order_by(Copie.date_correction.is_not(None), Copie.date_rendu)
    )
    if id_copie is not None:
        requete = requete.where(Copie.id_copie == id_copie)
    lignes = [ligne.tuple() for ligne in session.execute(requete)]
    eleves = {ligne[4].id_utilisateur: ligne[4] for ligne in lignes}
    visibles = {uid for uid, e in eleves.items() if groupes.donnees_visibles(session, e)}
    return [ligne for ligne in lignes if ligne[4].id_utilisateur in visibles]


def copie_recue(session: Session, enseignant: Utilisateur, id_copie: UUID) -> LigneCopie:
    lignes = copies_recues(session, enseignant, id_copie)
    if not lignes:
        raise ErreurConception("Copie introuvable parmi vos classes.", 404)
    return lignes[0]


def corriger(copie: Copie, donnees) -> None:
    copie.note = donnees.note
    copie.commentaire = donnees.commentaire
    copie.raisonnement = donnees.raisonnement
    copie.redaction = donnees.redaction
    copie.calculs = donnees.calculs
    copie.date_correction = maintenant()
