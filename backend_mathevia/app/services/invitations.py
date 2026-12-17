"""Invitations dans une classe (migration 0019).

L'enseignant invite par adresse e-mail, que l'élève ait déjà un compte ou non : la réponse ne
révèle jamais si l'adresse est inscrite. L'élève retrouve l'invitation dans son espace dès que
son compte porte cette adresse (prouvée par un code à l'inscription), puis l'accepte ou la
refuse : lui seul décide de partager ses résultats avec la classe. L'e-mail ne contient aucun
secret, un lien transféré ne donne donc aucun accès.

Limites : un envoi par adresse, par classe et par jour, et `INVITATIONS_MAX_PAR_JOUR` par
enseignant, pour que personne n'utilise la plateforme pour envoyer des messages en nombre.
"""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import Groupe, InvitationClasse, Utilisateur
from app.services import groupes, places
from app.services.authentification import maintenant
from app.services.conception import ErreurConception
from app.services.courriel import Courriel, CourrielEchec, EnvoiCourriel

DUREE = timedelta(days=30)
DELAI_RENVOI = timedelta(days=1)


class ResultatInvitation(StrEnum):
    ENVOYEE = "ENVOYEE"
    EMAIL_NON_ENVOYE = "EMAIL_NON_ENVOYE"  # l'invitation existe, l'e-mail n'est pas parti
    DEJA_MEMBRE = "DEJA_MEMBRE"
    DEJA_INVITEE = "DEJA_INVITEE"  # moins d'un jour
    REFUSEE = "REFUSEE"  # l'élève a refusé : annuler l'invitation avant d'en refaire une


def en_vigueur(invitation: InvitationClasse) -> bool:
    return invitation.date_envoi > maintenant() - DUREE


def de_la_classe(session: Session, groupe: Groupe) -> list[InvitationClasse]:
    return list(
        session.scalars(
            select(InvitationClasse)
            .where(InvitationClasse.id_groupe == groupe.id_groupe)
            .order_by(InvitationClasse.email)
        )
    )


def preparer(
    session: Session, groupe: Groupe, enseignant: Utilisateur, emails: Iterable[str]
) -> tuple[dict[str, ResultatInvitation], list[InvitationClasse]]:
    """Enregistre les invitations ; rend le résultat par adresse et celles à envoyer."""
    emails = list(dict.fromkeys(emails))
    # Verrou : deux demandes simultanées ne dépassent pas la limite quotidienne.
    session.execute(
        select(Utilisateur.id_utilisateur)
        .where(Utilisateur.id_utilisateur == enseignant.id_utilisateur)
        .with_for_update()
    )
    membres = {m.email for m in groupes.membres(session, groupe)}
    existantes = {i.email: i for i in de_la_classe(session, groupe)}
    hier = maintenant() - DELAI_RENVOI
    resultats: dict[str, ResultatInvitation] = {}
    a_envoyer: list[InvitationClasse] = []
    for email in emails:
        invitation = existantes.get(email)
        if email in membres:
            resultats[email] = ResultatInvitation.DEJA_MEMBRE
        elif invitation is not None and invitation.date_refus is not None:
            resultats[email] = ResultatInvitation.REFUSEE
        elif invitation is not None and invitation.date_envoi > hier:
            resultats[email] = ResultatInvitation.DEJA_INVITEE
        else:
            resultats[email] = ResultatInvitation.ENVOYEE
            a_envoyer.append(
                invitation
                or InvitationClasse(
                    id_groupe=groupe.id_groupe,
                    id_enseignant=enseignant.id_utilisateur,
                    email=email,
                )
            )
    deja = session.scalar(
        select(func.count())
        .select_from(InvitationClasse)
        .where(
            InvitationClasse.id_enseignant == enseignant.id_utilisateur,
            InvitationClasse.date_envoi > hier,
        )
    )
    maximum = parametres.invitations_max_par_jour
    if deja + len(a_envoyer) > maximum:
        raise ErreurConception(
            f"Vous pouvez envoyer {maximum} invitations par jour : "
            f"il vous en reste {max(0, maximum - deja)} aujourd'hui.",
            429,
        )
    for invitation in a_envoyer:
        invitation.date_envoi = maintenant()
        session.add(invitation)
    session.flush()
    return resultats, a_envoyer


def courriel_invitation(email: str, enseignant: Utilisateur, groupe: Groupe) -> Courriel:
    return Courriel(
        destinataire=email,
        sujet="AutoPed : invitation à rejoindre une classe",
        corps=(
            "Bonjour,\n\n"
            f"{enseignant.prenom} {enseignant.nom} vous invite à rejoindre sa classe "
            f"« {groupe.nom} » sur AutoPed.\n\n"
            f"Vous avez déjà un compte : connectez-vous, l'invitation est sur votre accueil.\n"
            f"{parametres.url_frontend}/connexion\n\n"
            "Vous n'avez pas de compte : créez-en un avec cette adresse e-mail, en choisissant "
            f"« Apprenant ».\n{parametres.url_frontend}/inscription\n\n"
            "En acceptant, vous partagez vos résultats avec cet enseignant. Si vous ne le "
            "connaissez pas, ignorez ce message."
        ),
    )


def envoyer(courrier: EnvoiCourriel, courriels: list[Courriel]) -> set[str]:
    """Envois simultanés (une classe entière en quelques secondes) ; rend les échecs."""

    def un(courriel: Courriel) -> str | None:
        try:
            courrier.envoyer(courriel)
        except CourrielEchec:
            return courriel.destinataire
        return None

    with ThreadPoolExecutor(max_workers=6) as bassin:
        return {email for email in bassin.map(un, courriels) if email}


def marquer_non_envoyees(session: Session, invitations: list[InvitationClasse]) -> None:
    """E-mail non parti : il ne compte pas dans la limite et peut être renvoyé tout de suite."""
    for invitation in invitations:
        invitation.date_envoi = maintenant() - DELAI_RENVOI
    session.flush()


def annuler(session: Session, groupe: Groupe, id_invitation: UUID) -> None:
    """La ligne perd son groupe sans disparaître : l'envoi compte toujours (limite)."""
    invitation = session.get(InvitationClasse, id_invitation)
    if invitation is None or invitation.id_groupe != groupe.id_groupe:
        raise ErreurConception("Invitation introuvable.", 404)
    invitation.id_groupe = None
    session.flush()


# ---- élève


def recues(session: Session, apprenant: Utilisateur) -> list[tuple[InvitationClasse, Groupe]]:
    return list(
        session.execute(
            select(InvitationClasse, Groupe)
            .join(Groupe, Groupe.id_groupe == InvitationClasse.id_groupe)
            .where(
                InvitationClasse.email == apprenant.email,
                InvitationClasse.date_refus.is_(None),
                InvitationClasse.date_envoi > maintenant() - DUREE,
            )
            .order_by(InvitationClasse.date_envoi)
        ).tuples()
    )


def _recue(session: Session, apprenant: Utilisateur, id_invitation: UUID):
    for invitation, groupe in recues(session, apprenant):
        if invitation.id_invitation == id_invitation:
            return invitation, groupe
    raise ErreurConception("Cette invitation n'existe plus.", 404)


def accepter(session: Session, apprenant: Utilisateur, id_invitation: UUID) -> None:
    invitation, groupe = _recue(session, apprenant, id_invitation)
    groupes.ajouter_apprenant(session, groupe, apprenant)
    places.apres_ajout_membre(session, groupe, apprenant)  # groupe rattaché (C24)
    session.delete(invitation)
    session.flush()


def refuser(session: Session, apprenant: Utilisateur, id_invitation: UUID) -> None:
    invitation, _ = _recue(session, apprenant, id_invitation)
    invitation.date_refus = maintenant()
    session.flush()


def purger(session: Session, instant: datetime) -> int:
    """Adresses de personnes peut-être sans compte : pas gardées au-delà de l'utile."""
    return session.execute(
        delete(InvitationClasse).where(
            or_(
                InvitationClasse.date_envoi < instant - DUREE,
                and_(
                    InvitationClasse.id_groupe.is_(None),
                    InvitationClasse.date_envoi < instant - DELAI_RENVOI,
                ),
            )
        )
    ).rowcount
