"""Résiliation, changement d'offre et carte des renouvellements (Sprint 15, T-S15-03, ADR-24).

- **Résiliation** d'un abonnement ACTIF : il ne se renouvelle plus et **l'accès reste ouvert
  jusqu'à l'échéance** (`renouvellement_auto` faux ; le traitement des échéances le passe
  ensuite en RESILIE). Elle s'annule tant que l'échéance n'est pas passée. Un abonnement
  SUSPENDU est résilié tout de suite.
- **Changement d'offre** (proposition H24) : il prend effet à la **prochaine échéance**,
  sans prorata ni remboursement. L'offre doit être active et du même titulaire ; pour un
  établissement, elle doit compter au moins autant de places que celles attribuées
  (dépassement refusé). Il est appliqué juste avant le paiement du renouvellement, qui se
  fait donc au nouveau prix.
- **Carte des renouvellements** : le souscripteur choisit une autre de ses cartes valides.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Abonnement,
    MoyenPaiement,
    Offre,
    Place,
    StatutAbonnement,
    TypeEvenementAudit,
    Utilisateur,
)
from app.services.abonnements import libelle_prix, prix_ttc
from app.services.authentification import journaliser, maintenant
from app.services.conception import ErreurConception
from app.services.paiements import Evenement, _date, etat_suivant, moyen_utilisable
from app.services.places import DEPASSEMENT


def _journal(session, abonnement, type_evenement, action, details, auteur) -> None:
    journaliser(
        session,
        type_evenement,
        action,
        session.get(Utilisateur, abonnement.id_souscripteur),
        details=f"abonnement {abonnement.id_abonnement} : {details}",
        auteur=auteur,
    )


# ---- résiliation


def resilier(session: Session, abonnement: Abonnement, auteur: Utilisateur) -> None:
    if abonnement.statut is StatutAbonnement.SUSPENDU:
        abonnement.statut = etat_suivant(abonnement.statut, Evenement.RESILIATION)
        abonnement.date_fin = maintenant()
        abonnement.renouvellement_auto = False
        abonnement.id_offre_suivante = None
        _journal(
            session, abonnement, TypeEvenementAudit.RESILIATION, "RESILIATION_IMMEDIATE", "", auteur
        )
    elif abonnement.statut is StatutAbonnement.ACTIF:
        if not abonnement.renouvellement_auto:
            raise ErreurConception("La résiliation est déjà demandée.", 409)
        abonnement.renouvellement_auto = False
        abonnement.id_offre_suivante = None
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.RESILIATION,
            "RESILIATION_DEMANDEE",
            f"accès maintenu jusqu'au {_date(abonnement.fin_periode)}",
            auteur,
        )
    elif abonnement.statut is StatutAbonnement.EN_ATTENTE_PAIEMENT:
        raise ErreurConception("Une souscription non payée s'annule, elle ne se résilie pas.", 409)
    else:
        raise ErreurConception("Cet abonnement est déjà terminé.", 409)
    session.flush()


def annuler_resiliation(session: Session, abonnement: Abonnement, auteur: Utilisateur) -> None:
    if (
        abonnement.statut is not StatutAbonnement.ACTIF
        or abonnement.renouvellement_auto
        or abonnement.fin_periode <= maintenant()
    ):
        raise ErreurConception("Aucune résiliation à annuler avant l'échéance.", 409)
    abonnement.renouvellement_auto = True
    _journal(session, abonnement, TypeEvenementAudit.RESILIATION, "RESILIATION_ANNULEE", "", auteur)
    session.flush()


# ---- changement d'offre


def places_attribuees(session: Session, abonnement: Abonnement) -> int:
    return session.scalar(
        select(func.count())
        .select_from(Place)
        .where(Place.id_abonnement == abonnement.id_abonnement, Place.id_utilisateur.is_not(None))
    )


def changer_offre(
    session: Session, abonnement: Abonnement, offre: Offre | None, auteur: Utilisateur
) -> None:
    if abonnement.statut is not StatutAbonnement.ACTIF or not abonnement.renouvellement_auto:
        raise ErreurConception("Seul un abonnement actif et non résilié peut changer d'offre.", 409)
    if offre is None or not offre.active:
        raise ErreurConception("Offre introuvable.", 404)
    actuelle = session.get(Offre, abonnement.id_offre)
    if offre.id_offre == actuelle.id_offre:
        raise ErreurConception("C'est déjà l'offre de cet abonnement.", 409)
    if offre.type_titulaire is not actuelle.type_titulaire:
        raise ErreurConception("Cette offre n'est pas proposée à ce titulaire.", 422)
    if offre.nombre_places < places_attribuees(session, abonnement):
        raise ErreurConception(DEPASSEMENT + " Libérez des places d'abord.", 409)
    abonnement.id_offre_suivante = offre.id_offre
    _journal(
        session,
        abonnement,
        TypeEvenementAudit.SOUSCRIPTION,
        "CHANGEMENT_OFFRE_DEMANDE",
        f"{actuelle.code} → {offre.code} ({libelle_prix(offre)}) "
        f"le {_date(abonnement.fin_periode)}",
        auteur,
    )
    session.flush()


def annuler_changement(session: Session, abonnement: Abonnement, auteur: Utilisateur) -> None:
    if abonnement.id_offre_suivante is None:
        raise ErreurConception("Aucun changement d'offre en attente.", 409)
    abonnement.id_offre_suivante = None
    _journal(
        session, abonnement, TypeEvenementAudit.SOUSCRIPTION, "CHANGEMENT_OFFRE_ANNULE", "", auteur
    )
    session.flush()


def appliquer_changement_offre(session: Session, abonnement: Abonnement) -> None:
    """Appelé à l'échéance, avant le paiement du renouvellement."""
    if abonnement.id_offre_suivante is None:
        return
    offre = session.get(Offre, abonnement.id_offre_suivante)
    abonnement.id_offre_suivante = None
    attribuees = places_attribuees(session, abonnement)
    if not offre.active or offre.nombre_places < attribuees:
        _journal(
            session,
            abonnement,
            TypeEvenementAudit.SOUSCRIPTION,
            "CHANGEMENT_OFFRE_ABANDONNE",
            f"offre {offre.code} inactive ou places insuffisantes",
            None,
        )
        session.flush()
        return
    ancienne = session.get(Offre, abonnement.id_offre)
    abonnement.id_offre = offre.id_offre
    abonnement.periodicite = offre.periodicite
    abonnement.prix_ht_centimes = offre.prix_ht_centimes
    abonnement.taux_tva = offre.taux_tva
    abonnement.prix_ttc_centimes = prix_ttc(offre.prix_ht_centimes, offre.taux_tva)
    ajuster_places(session, abonnement, offre.nombre_places)
    abonnement.nombre_places = offre.nombre_places
    _journal(
        session,
        abonnement,
        TypeEvenementAudit.SOUSCRIPTION,
        "CHANGEMENT_OFFRE_APPLIQUE",
        f"{ancienne.code} → {offre.code}",
        None,
    )
    session.flush()


def ajuster_places(session: Session, abonnement: Abonnement, nombre: int) -> None:
    existantes = list(
        session.scalars(
            select(Place)
            .where(Place.id_abonnement == abonnement.id_abonnement)
            .order_by(Place.numero)
        )
    )
    if nombre > len(existantes):
        dernier = max((p.numero for p in existantes), default=0)
        for numero in range(dernier + 1, dernier + 1 + nombre - len(existantes)):
            session.add(Place(id_abonnement=abonnement.id_abonnement, numero=numero))
    else:
        libres = [p for p in reversed(existantes) if p.id_utilisateur is None]
        for place in libres[: len(existantes) - nombre]:
            session.delete(place)
    session.flush()


# ---- carte des renouvellements


def changer_moyen(
    session: Session, abonnement: Abonnement, moyen: MoyenPaiement, auteur: Utilisateur
) -> None:
    if abonnement.statut not in (StatutAbonnement.ACTIF, StatutAbonnement.SUSPENDU):
        raise ErreurConception("Cet abonnement n'a pas de renouvellement à payer.", 409)
    if not moyen_utilisable(moyen, maintenant()):
        raise ErreurConception("Ce moyen de paiement est désactivé ou expiré.", 422)
    abonnement.id_moyen_paiement = moyen.id_moyen_paiement
    _journal(
        session,
        abonnement,
        TypeEvenementAudit.SOUSCRIPTION,
        "MOYEN_PAIEMENT_CHANGE",
        f"carte {moyen.marque} se terminant par {moyen.derniers_chiffres}",
        auteur,
    )
    session.flush()
