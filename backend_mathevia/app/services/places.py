"""Places d'un abonnement d'établissement (Sprint 15, T-S15-04, C24, ADR-24).

- L'administrateur de l'établissement attribue une place à un apprenant (compte actif), ou
  rattache un **groupe** : chaque membre reçoit une place, et les membres ajoutés plus tard
  aussi, tant qu'il en reste. Retirer un membre ou détacher le groupe libère sa place.
- **Dépassement refusé** : sans place libre, l'attribution répond 409 ; le rattachement
  d'un groupe trop grand est refusé en entier (rien n'est attribué).
- Une place libre est prise sous verrou (`FOR UPDATE SKIP LOCKED`) : deux attributions
  simultanées ne prennent jamais la même.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Abonnement,
    AppartenanceGroupe,
    Groupe,
    Place,
    ProfilAdministrateurEtablissement,
    RoleUtilisateur,
    StatutAbonnement,
    StatutCompte,
    Utilisateur,
)
from app.services.authentification import maintenant
from app.services.conception import ErreurConception

EN_VIGUEUR = (
    StatutAbonnement.EN_ATTENTE_PAIEMENT,
    StatutAbonnement.ACTIF,
    StatutAbonnement.SUSPENDU,
)
DEPASSEMENT = "Dépassement refusé : toutes les places de l'abonnement sont attribuées."


def abonnement_etablissement(session: Session, administrateur: Utilisateur) -> Abonnement:
    profil = session.get(ProfilAdministrateurEtablissement, administrateur.id_utilisateur)
    abonnement = None
    if profil is not None:
        abonnement = session.scalar(
            select(Abonnement).where(
                Abonnement.id_etablissement == profil.id_etablissement,
                Abonnement.statut.in_(EN_VIGUEUR),
            )
        )
    if abonnement is None:
        raise ErreurConception("Votre établissement n'a pas d'abonnement en cours.", 404)
    return abonnement


def places(session: Session, abonnement: Abonnement) -> list[Place]:
    return list(
        session.scalars(
            select(Place)
            .where(Place.id_abonnement == abonnement.id_abonnement)
            .order_by(Place.numero)
        )
    )


def nombre_libres(session: Session, abonnement: Abonnement) -> int:
    return session.scalar(
        select(func.count())
        .select_from(Place)
        .where(Place.id_abonnement == abonnement.id_abonnement, Place.id_utilisateur.is_(None))
    )


def place_de(session: Session, abonnement: Abonnement, id_utilisateur) -> Place | None:
    return session.scalar(
        select(Place).where(
            Place.id_abonnement == abonnement.id_abonnement,
            Place.id_utilisateur == id_utilisateur,
        )
    )


def verifier_apprenant(apprenant: Utilisateur | None) -> Utilisateur:
    if apprenant is None or apprenant.role is not RoleUtilisateur.APPRENANT:
        raise ErreurConception("Aucun apprenant inscrit avec cette adresse.", 404)
    if apprenant.statut_compte is not StatutCompte.ACTIF:
        raise ErreurConception("Le compte de cet apprenant n'est pas encore activé.", 409)
    return apprenant


def attribuer(
    session: Session, abonnement: Abonnement, apprenant: Utilisateur, id_groupe=None
) -> Place:
    if place_de(session, abonnement, apprenant.id_utilisateur) is not None:
        raise ErreurConception("Cet apprenant a déjà une place.", 409)
    libre = session.scalar(
        select(Place)
        .where(Place.id_abonnement == abonnement.id_abonnement, Place.id_utilisateur.is_(None))
        .order_by(Place.numero)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if libre is None:
        raise ErreurConception(DEPASSEMENT, 409)
    libre.id_utilisateur = apprenant.id_utilisateur
    libre.date_attribution = maintenant()
    libre.id_groupe = id_groupe
    session.flush()
    return libre


def liberer(place: Place) -> None:
    place.id_utilisateur = None
    place.date_attribution = None
    place.id_groupe = None


# ---- groupes (C24)


def sans_place(session: Session, abonnement: Abonnement, groupe: Groupe) -> list[Utilisateur]:
    """Membres actifs du groupe qui n'ont pas encore de place sur cet abonnement."""
    membres = session.scalars(
        select(Utilisateur)
        .join(AppartenanceGroupe, AppartenanceGroupe.id_apprenant == Utilisateur.id_utilisateur)
        .where(
            AppartenanceGroupe.id_groupe == groupe.id_groupe,
            Utilisateur.statut_compte == StatutCompte.ACTIF,
        )
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    )
    return [m for m in membres if place_de(session, abonnement, m.id_utilisateur) is None]


def rattacher_groupe(session: Session, abonnement: Abonnement, groupe: Groupe) -> int:
    """Rend le nombre de places attribuées ; refus entier en cas de dépassement."""
    if groupe.id_abonnement is not None:
        raise ErreurConception("Ce groupe est déjà rattaché à un abonnement.", 409)
    a_servir = sans_place(session, abonnement, groupe)
    if len(a_servir) > nombre_libres(session, abonnement):
        raise ErreurConception(
            f"Dépassement refusé : {len(a_servir)} apprenants à servir, "
            f"{nombre_libres(session, abonnement)} places libres.",
            409,
        )
    for membre in a_servir:
        attribuer(session, abonnement, membre, groupe.id_groupe)
    groupe.id_abonnement = abonnement.id_abonnement
    session.flush()
    return len(a_servir)


def detacher_groupe(session: Session, groupe: Groupe) -> int:
    liberees = list(session.scalars(select(Place).where(Place.id_groupe == groupe.id_groupe)))
    for place in liberees:
        liberer(place)
    groupe.id_abonnement = None
    session.flush()
    return len(liberees)


def apres_ajout_membre(session: Session, groupe: Groupe, apprenant: Utilisateur) -> bool:
    """Groupe rattaché : le nouveau membre reçoit une place s'il en reste (sinon rien)."""
    if groupe.id_abonnement is None:
        return False
    abonnement = session.get(Abonnement, groupe.id_abonnement)
    if abonnement.statut not in EN_VIGUEUR:
        return False
    if place_de(session, abonnement, apprenant.id_utilisateur) is not None:
        return False
    try:
        attribuer(session, abonnement, apprenant, groupe.id_groupe)
    except ErreurConception:
        return False
    return True


def apres_retrait_membre(session: Session, groupe: Groupe, id_apprenant) -> None:
    place = session.scalar(
        select(Place).where(
            Place.id_groupe == groupe.id_groupe, Place.id_utilisateur == id_apprenant
        )
    )
    if place is not None:
        liberer(place)
        session.flush()
