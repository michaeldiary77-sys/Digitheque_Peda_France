"""Règles métier des comptes (Sprint 2) : rôles libres, âge, profil complet, activation."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PROFIL_PAR_ROLE, RoleUtilisateur, StatutCompte, Utilisateur
from app.schemas.comptes import EtapeSuivante, EtatCompte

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


def statut_apres_profil(utilisateur: Utilisateur) -> StatutCompte:
    """C7 : le compte reste en attente tant que le profil est incomplet.

    Profil complet : le compte devient ACTIF, sauf l'apprenant de moins de 15 ans qui
    attend l'accord parental (traité au Sprint 4). Un compte suspendu le reste.
    """
    if utilisateur.statut_compte is not StatutCompte.EN_ATTENTE_ACTIVATION:
        return utilisateur.statut_compte
    if (
        utilisateur.role is RoleUtilisateur.APPRENANT
        and utilisateur.date_naissance is not None
        and consentement_parental_requis(utilisateur.date_naissance)
    ):
        return StatutCompte.EN_ATTENTE_ACTIVATION
    return StatutCompte.ACTIF


def trouver_par_email(session: Session, email: str) -> Utilisateur | None:
    return session.scalar(select(Utilisateur).where(Utilisateur.email == email.strip().lower()))


def etat_du_compte(session: Session, utilisateur: Utilisateur) -> EtatCompte:
    """État renvoyé à l'inscription, à la connexion et par GET /profil (C66, DS_04)."""
    complet = profil_complet(session, utilisateur)
    requis = (
        utilisateur.role is RoleUtilisateur.APPRENANT
        and utilisateur.date_naissance is not None
        and consentement_parental_requis(utilisateur.date_naissance)
    )
    if not complet:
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
        consentement_parental_requis=requis,
        etape_suivante=etape,
    )
