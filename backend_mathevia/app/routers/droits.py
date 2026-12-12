"""Droits RGPD de l'utilisateur (Sprint 5, S5-1, C4, H2).

Accessibles à tout utilisateur connecté, y compris après un retrait du consentement RGPD :
on doit pouvoir exercer ses droits même quand on ne veut plus utiliser le service.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.dependances import SessionBD, UtilisateurConnecte
from app.models import DemandeDroitRGPD, TypeDroit
from app.schemas.administration import DemandeDroitVue, NouvelleDemandeDroit
from app.services.droits import (
    demande_en_cours,
    demandes_du_compte,
    echeance,
    enregistrer_demande,
    exporter_donnees,
    marquer_traitee,
)

routeur = APIRouter(prefix="/droits-rgpd", tags=["droits RGPD"])


def vue(demande: DemandeDroitRGPD) -> DemandeDroitVue:
    return DemandeDroitVue(
        id_demande_droit_rgpd=demande.id_demande_droit_rgpd,
        type_droit=demande.type_droit,
        statut=demande.statut,
        date_demande=demande.date_demande,
        date_traitement=demande.date_traitement,
        echeance=echeance(demande),
    )


@routeur.get("", response_model=list[DemandeDroitVue], summary="Mes demandes et leur échéance")
def lister(utilisateur: UtilisateurConnecte, session: SessionBD) -> list[DemandeDroitVue]:
    return [vue(d) for d in demandes_du_compte(session, utilisateur)]


@routeur.post(
    "/acces",
    summary="Droit d'accès : télécharger toutes mes données",
    response_description="Export JSON : compte, profil, consentements, sessions, demandes, audit.",
)
def acceder(utilisateur: UtilisateurConnecte, session: SessionBD) -> dict[str, Any]:
    """L'export est produit tout de suite ; la demande est tracée comme traitée (C4)."""
    demande = enregistrer_demande(session, utilisateur, TypeDroit.ACCES)
    session.flush()
    marquer_traitee(session, demande, auteur=utilisateur)
    session.commit()
    return exporter_donnees(session, utilisateur)


@routeur.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DemandeDroitVue,
    summary="Demander l'effacement, une rectification ou un autre droit",
    responses={409: {"description": "Une demande du même type est déjà en cours."}},
)
def demander(
    donnees: NouvelleDemandeDroit, utilisateur: UtilisateurConnecte, session: SessionBD
) -> DemandeDroitVue:
    """Traitée par un administrateur dans les 30 jours (H2). L'effacement anonymise le
    compte : il ne pourra plus être utilisé."""
    type_droit = TypeDroit(donnees.type_droit.value)
    if demande_en_cours(session, utilisateur, type_droit) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une demande de ce type est déjà en cours de traitement.",
        )
    demande = enregistrer_demande(session, utilisateur, type_droit)
    session.commit()
    return vue(demande)
