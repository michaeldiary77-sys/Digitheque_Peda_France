"""Règles métier des comptes (Sprint 2, 4) : rôles libres, âge, profil complet, activation."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    PROFIL_PAR_ROLE,
    RoleUtilisateur,
    StatutCompte,
    StatutConsentementParental,
    Utilisateur,
)
from app.schemas.comptes import EtapeSuivante, EtatCompte
from app.services.consentements import consentement_rgpd_en_vigueur, statut_parental

# C65 : seuls ces 4 rôles se choisissent à l'inscription ; les 4 autres sont attribués.
ROLES_LIBRES = frozenset(
    {
        RoleUtilisateur.APPRENANT,
        RoleUtilisateur.PARENT,
        RoleUtilisateur.ENSEIGNANT_FORMATEUR,
        RoleUtilisateur.TUTEUR,
    }
)

SEUIL_CONSENTEMENT_PARENTAL = 15  # H4 (provisoire) : RGPD, avant 15 ans
AGE_MINIMUM, AGE_MAXIMUM = 5, 100  # Formulaire Apprenant (H26 v2)


def calculer_age(date_naissance: date, aujourd_hui: date | None = None) -> int:
    """Âge en années révolues ; l'anniversaire du jour compte."""
    aujourd_hui = aujourd_hui or date.today()
    age = aujourd_hui.year - date_naissance.year
    if (aujourd_hui.month, aujourd_hui.day) < (date_naissance.month, date_naissance.day):
        age -= 1
    return age


def consentement_parental_requis(date_naissance: date, aujourd_hui: date | None = None) -> bool:
    return calculer_age(date_naissance, aujourd_hui) < SEUIL_CONSENTEMENT_PARENTAL


def profil_complet(session: Session, utilisateur: Utilisateur) -> bool:
    """C66 : dérivé, non stocké. Vrai si la ligne de profil du rôle courant existe (Q-16)."""
    modele = PROFIL_PAR_ROLE[utilisateur.role.value]
    return session.get(modele, utilisateur.id_utilisateur) is not None


def accord_parental_requis(utilisateur: Utilisateur) -> bool:
    """Apprenant de moins de 15 ans (H4) ; inconnu tant que la date de naissance manque."""
    return (
        utilisateur.role is RoleUtilisateur.APPRENANT
        and utilisateur.date_naissance is not None
        and consentement_parental_requis(utilisateur.date_naissance)
    )


def statut_apres_profil(session: Session, utilisateur: Utilisateur) -> StatutCompte:
    """C7, C8 : statut du compte une fois le profil complet.

    Le compte devient ACTIF, sauf l'apprenant de moins de 15 ans sans accord parental
    confirmé, qui reste (ou revient) EN_ATTENTE_ACTIVATION : changer sa date de naissance ne
    contourne pas l'accord. Un compte suspendu (C70) ou à l'abonnement suspendu le reste.
    """
    if utilisateur.statut_compte in (StatutCompte.SUSPENDU, StatutCompte.ABONNEMENT_SUSPENDU):
        return utilisateur.statut_compte
    if (
        accord_parental_requis(utilisateur)
        and statut_parental(session, utilisateur) is not StatutConsentementParental.CONFIRME
    ):
        return StatutCompte.EN_ATTENTE_ACTIVATION
    return StatutCompte.ACTIF


def activer_apres_accord(session: Session, apprenant: Utilisateur) -> None:
    """DS_03 : l'accord du parent active le compte si le profil est complet."""
    if apprenant.statut_compte is StatutCompte.EN_ATTENTE_ACTIVATION and profil_complet(
        session, apprenant
    ):
        apprenant.statut_compte = statut_apres_profil(session, apprenant)


def trouver_par_email(session: Session, email: str) -> Utilisateur | None:
    return session.scalar(select(Utilisateur).where(Utilisateur.email == email.strip().lower()))


def etat_du_compte(session: Session, utilisateur: Utilisateur) -> EtatCompte:
    """État renvoyé à l'inscription, à la connexion et par GET /profil (C66, DS_04).

    Ordre des étapes : redonner le consentement RGPD s'il a été retiré (Sprint 4), puis
    compléter le profil, puis attendre l'accord parental, puis l'espace du rôle.
    """
    rgpd = consentement_rgpd_en_vigueur(session, utilisateur)
    complet = profil_complet(session, utilisateur)
    requis = accord_parental_requis(utilisateur)
    parental = statut_parental(session, utilisateur) if requis else None
    if not rgpd:
        etape = EtapeSuivante.CONSENTEMENT_RGPD
    elif not complet:
        etape = EtapeSuivante.COMPLETER_PROFIL
    elif requis and utilisateur.statut_compte is StatutCompte.EN_ATTENTE_ACTIVATION:
        etape = EtapeSuivante.ATTENTE_CONSENTEMENT_PARENTAL
    else:
        etape = EtapeSuivante.ESPACE
    return EtatCompte(
        id_utilisateur=utilisateur.id_utilisateur,
        email=utilisateur.email,
        nom=utilisateur.nom,
        prenom=utilisateur.prenom,
        role=utilisateur.role,
        statut_compte=utilisateur.statut_compte,
        profil_complet=complet,
        consentement_rgpd=rgpd,
        consentement_parental_requis=requis,
        consentement_parental=parental,
        etape_suivante=etape,
    )
