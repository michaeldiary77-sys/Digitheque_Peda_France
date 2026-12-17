"""Liens parent-enfant et rattachements de tuteur vérifiés (Sprint 12, ADR-21).

Règle : un lien demandé (par le parent, ou par l'enseignant tuteur, 0019) reste EN_ATTENTE et ne
donne accès à rien tant qu'il n'est pas vérifié (T-S12-05).

- **Parent** : vérifié d'office si l'enfant a un accord parental CONFIRME donné depuis
  l'adresse de ce parent (ACCORD_PARENTAL, contrôlé à la déclaration et à chaque
  lecture) ; sinon confirmé par l'enfant lui-même s'il a 15 ans ou plus
  (CONFIRMATION_APPRENANT). Avant 15 ans, seule la première voie existe.
- **Tuteur** (H12) : accepté par l'apprenant de 15 ans ou plus, ou par son parent vérifié
  avant 15 ans (CONFIRMATION_PARENT).
- Un refus supprime le lien (et est journalisé).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    ConsentementParental,
    LienParente,
    LienParentEnfant,
    MoyenVerificationLien,
    RattachementTuteurApprenant,
    StatutConsentementParental,
    StatutLien,
    TypeEvenementAudit,
    Utilisateur,
)
from app.services.authentification import journaliser, maintenant
from app.services.comptes import accord_parental_requis
from app.services.conception import ErreurConception

MINEUR = (
    "moins de 15 ans : le lien est vérifié par l'accord parental donné depuis l'adresse du parent"
)


def verifier(lien, moyen: MoyenVerificationLien) -> None:
    lien.statut = StatutLien.VERIFIE
    lien.moyen_verification = moyen
    lien.date_verification = maintenant()


def accord_du_parent(session: Session, parent: Utilisateur, id_enfant: UUID) -> bool:
    return bool(
        session.scalar(
            select(ConsentementParental.id_consentement_parental).where(
                ConsentementParental.id_utilisateur == id_enfant,
                ConsentementParental.statut == StatutConsentementParental.CONFIRME,
                or_(
                    ConsentementParental.id_parent == parent.id_utilisateur,
                    ConsentementParental.email_parent == parent.email,
                ),
            )
        )
    )


def verifier_par_accord(session: Session, parent: Utilisateur, lien: LienParentEnfant) -> None:
    if lien.statut is StatutLien.EN_ATTENTE and accord_du_parent(session, parent, lien.id_enfant):
        verifier(lien, MoyenVerificationLien.ACCORD_PARENTAL)


# ---- parent


def liens_du_parent(session: Session, parent: Utilisateur) -> list[LienParentEnfant]:
    """Les liens du parent ; les liens en attente sont revérifiés (accord donné depuis)."""
    liens = list(
        session.scalars(
            select(LienParentEnfant)
            .where(LienParentEnfant.id_parent == parent.id_utilisateur)
            .order_by(LienParentEnfant.date_lien, LienParentEnfant.id_lien_parent_enfant)
        )
    )
    for lien in liens:
        verifier_par_accord(session, parent, lien)
    session.flush()
    return liens


def declarer_enfants(
    session: Session, parent: Utilisateur, enfants: list[tuple[Utilisateur, LienParente]]
) -> None:
    """Profil du parent : garde la vérification des enfants déjà déclarés, retire ceux qui
    ne le sont plus, ajoute les nouveaux (EN_ATTENTE, puis vérification par l'accord)."""
    existants = {
        lien.id_enfant: lien
        for lien in session.scalars(
            select(LienParentEnfant).where(LienParentEnfant.id_parent == parent.id_utilisateur)
        )
    }
    voulus = {enfant.id_utilisateur for enfant, _ in enfants}
    for id_enfant, lien in existants.items():
        if id_enfant not in voulus:
            session.delete(lien)
    for enfant, parente in enfants:
        lien = existants.get(enfant.id_utilisateur)
        if lien is None:
            lien = LienParentEnfant(
                id_parent=parent.id_utilisateur,
                id_enfant=enfant.id_utilisateur,
                lien_parente=parente,
                date_attestation_autorite=maintenant(),
                statut=StatutLien.EN_ATTENTE,
            )
            session.add(lien)
        else:
            lien.lien_parente = parente
        verifier_par_accord(session, parent, lien)
    session.flush()


def ajouter_enfant(
    session: Session, parent: Utilisateur, enfant: Utilisateur, parente: LienParente
) -> LienParentEnfant:
    if session.scalar(
        select(LienParentEnfant.id_lien_parent_enfant).where(
            LienParentEnfant.id_parent == parent.id_utilisateur,
            LienParentEnfant.id_enfant == enfant.id_utilisateur,
        )
    ):
        raise ErreurConception("Cet enfant est déjà déclaré.", 409)
    lien = LienParentEnfant(
        id_parent=parent.id_utilisateur,
        id_enfant=enfant.id_utilisateur,
        lien_parente=parente,
        date_attestation_autorite=maintenant(),
        statut=StatutLien.EN_ATTENTE,
    )
    session.add(lien)
    verifier_par_accord(session, parent, lien)
    session.flush()
    return lien


def lien_verifie(session: Session, parent: Utilisateur, id_enfant: UUID) -> LienParentEnfant:
    """403 sans lien vérifié (T-S12-06)."""
    lien = session.scalar(
        select(LienParentEnfant).where(
            LienParentEnfant.id_parent == parent.id_utilisateur,
            LienParentEnfant.id_enfant == id_enfant,
        )
    )
    if lien is not None:
        verifier_par_accord(session, parent, lien)
    if lien is None or lien.statut is not StatutLien.VERIFIE:
        raise ErreurConception("Aucun lien vérifié avec cet enfant.", 403)
    return lien


def retirer_enfant(session: Session, parent: Utilisateur, id_enfant: UUID) -> None:
    """Le parent arrête le suivi ou annule sa demande. L'accord parental n'est pas touché."""
    lien = session.scalar(
        select(LienParentEnfant).where(
            LienParentEnfant.id_parent == parent.id_utilisateur,
            LienParentEnfant.id_enfant == id_enfant,
        )
    )
    if lien is None:
        raise ErreurConception("Cet enfant n'est pas rattaché à votre compte.", 404)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "LIEN_PARENT_RETIRE",
        session.get(Utilisateur, id_enfant),
        details=f"lien {lien.id_lien_parent_enfant}",
        auteur=parent,
    )
    session.delete(lien)
    session.flush()


# ---- apprenant : confirmer ou refuser


def lien_de_l_enfant(session: Session, enfant: Utilisateur, id_lien: UUID) -> LienParentEnfant:
    lien = session.get(LienParentEnfant, id_lien)
    if lien is None or lien.id_enfant != enfant.id_utilisateur:
        raise ErreurConception("Lien introuvable.", 404)
    return lien


def confirmer_parent(session: Session, enfant: Utilisateur, id_lien: UUID) -> LienParentEnfant:
    lien = lien_de_l_enfant(session, enfant, id_lien)
    if lien.statut is StatutLien.VERIFIE:
        raise ErreurConception("Ce lien est déjà vérifié.", 409)
    if accord_parental_requis(enfant):
        raise ErreurConception(f"Vous avez {MINEUR}.", 403)
    verifier(lien, MoyenVerificationLien.CONFIRMATION_APPRENANT)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "LIEN_PARENT_CONFIRME",
        enfant,
        details=f"lien {lien.id_lien_parent_enfant}",
    )
    session.flush()
    return lien


def refuser_parent(session: Session, enfant: Utilisateur, id_lien: UUID) -> None:
    lien = lien_de_l_enfant(session, enfant, id_lien)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "LIEN_PARENT_REFUSE",
        enfant,
        details=f"lien {lien.id_lien_parent_enfant}",
    )
    session.delete(lien)
    session.flush()


# ---- tuteur


def rattachement(session: Session, id_rattachement: UUID) -> RattachementTuteurApprenant:
    trouve = session.get(RattachementTuteurApprenant, id_rattachement)
    if trouve is None:
        raise ErreurConception("Rattachement introuvable.", 404)
    return trouve


def rattachement_avec(
    session: Session, tuteur: Utilisateur, id_apprenant: UUID
) -> RattachementTuteurApprenant | None:
    return session.scalar(
        select(RattachementTuteurApprenant).where(
            RattachementTuteurApprenant.id_tuteur == tuteur.id_utilisateur,
            RattachementTuteurApprenant.id_apprenant == id_apprenant,
        )
    )


def demander_rattachement(session: Session, tuteur: Utilisateur, apprenant: Utilisateur) -> None:
    """Ne donne accès à rien avant l'accord de l'élève (ou de son parent)."""
    if rattachement_avec(session, tuteur, apprenant.id_utilisateur) is not None:
        raise ErreurConception("Vous avez déjà demandé à suivre cet élève.", 409)
    session.add(
        RattachementTuteurApprenant(
            id_tuteur=tuteur.id_utilisateur,
            id_apprenant=apprenant.id_utilisateur,
            statut=StatutLien.EN_ATTENTE,
        )
    )
    session.flush()


def arreter_rattachement(session: Session, tuteur: Utilisateur, id_apprenant: UUID) -> None:
    trouve = rattachement_avec(session, tuteur, id_apprenant)
    if trouve is None:
        raise ErreurConception("Vous ne suivez pas cet élève.", 404)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "RATTACHEMENT_TUTEUR_ARRETE",
        session.get(Utilisateur, id_apprenant),
        details=f"rattachement {trouve.id_rattachement}",
        auteur=tuteur,
    )
    session.delete(trouve)
    session.flush()


def accepter_tuteur(
    session: Session, qui: Utilisateur, id_rattachement: UUID, par_le_parent: bool = False
) -> RattachementTuteurApprenant:
    """L'apprenant de 15 ans ou plus accepte lui-même ; avant 15 ans, son parent vérifié."""
    trouve = rattachement(session, id_rattachement)
    if par_le_parent:
        lien_verifie(session, qui, trouve.id_apprenant)
        moyen = MoyenVerificationLien.CONFIRMATION_PARENT
        apprenant = session.get(Utilisateur, trouve.id_apprenant)
    else:
        if trouve.id_apprenant != qui.id_utilisateur:
            raise ErreurConception("Rattachement introuvable.", 404)
        if accord_parental_requis(qui):
            raise ErreurConception(
                "Vous avez moins de 15 ans : c'est votre parent qui accepte un tuteur.", 403
            )
        moyen = MoyenVerificationLien.CONFIRMATION_APPRENANT
        apprenant = qui
    if trouve.statut is StatutLien.VERIFIE:
        raise ErreurConception("Ce rattachement est déjà accepté.", 409)
    verifier(trouve, moyen)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "RATTACHEMENT_TUTEUR_ACCEPTE",
        apprenant,
        details=f"rattachement {trouve.id_rattachement}, {moyen.value}",
        auteur=qui,
    )
    session.flush()
    return trouve


def refuser_tuteur(
    session: Session, qui: Utilisateur, id_rattachement: UUID, par_le_parent: bool = False
) -> None:
    trouve = rattachement(session, id_rattachement)
    if par_le_parent:
        lien_verifie(session, qui, trouve.id_apprenant)
    elif trouve.id_apprenant != qui.id_utilisateur:
        raise ErreurConception("Rattachement introuvable.", 404)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "RATTACHEMENT_TUTEUR_REFUSE",
        session.get(Utilisateur, trouve.id_apprenant),
        details=f"rattachement {trouve.id_rattachement}",
        auteur=qui,
    )
    session.delete(trouve)
    session.flush()


def rattachement_verifie(
    session: Session, tuteur: Utilisateur, id_apprenant: UUID
) -> RattachementTuteurApprenant:
    trouve = rattachement_avec(session, tuteur, id_apprenant)
    if trouve is None or trouve.statut is not StatutLien.VERIFIE:
        raise ErreurConception("Cet apprenant n'a pas accepté votre accompagnement.", 403)
    return trouve
