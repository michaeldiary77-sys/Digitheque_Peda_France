"""Paiement, factures et échéances (Sprint 14, ADR-23, conditionnel).

- `/moyens-paiement` : enregistrer une carte par le **jeton** du prestataire (jamais son
  numéro), lister, désactiver.
- `POST /souscriptions/{id}/paiement` : 201 réussi (facture émise), 402 refusé (en-tête
  `X-Code-Refus`), 503 prestataire injoignable (`Retry-After`, rien n'est débité deux fois),
  409 rien à payer ou paiement déjà en cours.
- `/factures` : historique, détail et PDF des factures des abonnements visibles.
- `/admin/echeances` : renouvellements, fins de grâce et fins d'abonnement (aussi par
  `scripts/echeances.py`, à planifier chaque jour).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import parametres
from app.dependances import SessionBD
from app.models import (
    Abonnement,
    Facture,
    MoyenPaiement,
    Paiement,
    StatutPaiement,
    TypeMoyenPaiement,
    Utilisateur,
)
from app.routers.abonnements import Actif, AdminOffres, http
from app.schemas.paiements import (
    BilanEcheancesVue,
    DemandePaiement,
    FactureVue,
    MoyenPaiementVue,
    NouveauMoyen,
    PaiementVue,
)
from app.services import abonnements, paiements
from app.services.authentification import maintenant
from app.services.conception import ErreurConception
from app.services.facture_pdf import pdf_facture
from app.services.prestataire import (
    MoyenRefuse,
    PaiementIndisponible,
    PrestataireAucun,
    PrestataireInjoignable,
    PrestatairePaiement,
    creer_prestataire,
)

routeur = APIRouter(tags=["paiements et factures"])
routeur_admin = APIRouter(prefix="/admin", tags=["administration des offres"])


def prestataire_paiement() -> PrestatairePaiement:
    """Dépendance remplaçable dans les tests (`app.dependency_overrides`)."""
    return creer_prestataire(parametres.paiement_prestataire, parametres.environnement)


Prestataire = Annotated[PrestatairePaiement, Depends(prestataire_paiement)]
INDISPONIBLE = HTTPException(
    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    detail="Le paiement n'est pas encore disponible.",
)


def vue_paiement(session: Session, paiement: Paiement) -> PaiementVue:
    id_facture = session.scalar(
        select(Facture.id_facture).where(Facture.id_paiement == paiement.id_paiement)
    )
    return PaiementVue.model_validate(paiement).model_copy(update={"id_facture": id_facture})


# ---- moyens de paiement


@routeur.post(
    "/moyens-paiement",
    response_model=MoyenPaiementVue,
    status_code=status.HTTP_201_CREATED,
    summary="Enregistrer une carte par le jeton du prestataire",
)
def enregistrer_moyen(
    donnees: NouveauMoyen, moi: Actif, session: SessionBD, prestataire: Prestataire
) -> MoyenPaiement:
    try:
        enregistre = prestataire.enregistrer_moyen(donnees.jeton)
    except PaiementIndisponible:
        raise INDISPONIBLE from None
    except PrestataireInjoignable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=paiements.INJOIGNABLE
        ) from None
    except MoyenRefuse:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Le prestataire refuse ce moyen de paiement.",
        ) from None
    existant = session.scalar(
        select(MoyenPaiement).where(
            MoyenPaiement.prestataire == prestataire.nom,
            MoyenPaiement.jeton_prestataire == enregistre.jeton,
        )
    )
    if existant is not None:
        if existant.id_utilisateur != moi.id_utilisateur:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Ce moyen de paiement est déjà lié."
            )
        existant.actif, existant.date_desactivation = True, None
        session.commit()
        return existant
    moyen = MoyenPaiement(
        id_utilisateur=moi.id_utilisateur,
        prestataire=prestataire.nom,
        jeton_prestataire=enregistre.jeton,
        type_moyen=TypeMoyenPaiement.CARTE,
        marque=enregistre.marque,
        derniers_chiffres=enregistre.derniers_chiffres,
        mois_expiration=enregistre.mois_expiration,
        annee_expiration=enregistre.annee_expiration,
    )
    session.add(moyen)
    session.commit()
    session.refresh(moyen)
    return moyen


@routeur.get("/moyens-paiement", response_model=list[MoyenPaiementVue], summary="Mes cartes")
def mes_moyens(moi: Actif, session: SessionBD) -> list[MoyenPaiement]:
    return list(
        session.scalars(
            select(MoyenPaiement)
            .where(MoyenPaiement.id_utilisateur == moi.id_utilisateur)
            .order_by(MoyenPaiement.date_creation.desc())
        )
    )


def mon_moyen(session: Session, moi: Utilisateur, id_moyen: UUID) -> MoyenPaiement:
    moyen = session.get(MoyenPaiement, id_moyen)
    if moyen is None or moyen.id_utilisateur != moi.id_utilisateur:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Moyen de paiement introuvable."
        )
    return moyen


@routeur.post(
    "/moyens-paiement/{id_moyen_paiement}/desactivation",
    response_model=MoyenPaiementVue,
    summary="Désactiver une carte (les renouvellements ne l'utilisent plus)",
)
def desactiver_moyen(id_moyen_paiement: UUID, moi: Actif, session: SessionBD) -> MoyenPaiement:
    moyen = mon_moyen(session, moi, id_moyen_paiement)
    if moyen.actif:
        moyen.actif, moyen.date_desactivation = False, maintenant()
        session.commit()
    return moyen


# ---- paiement


def abonnement_visible(session: Session, moi: Utilisateur, id_abonnement: UUID) -> Abonnement:
    abonnement = session.get(Abonnement, id_abonnement)
    if abonnement is None or abonnement not in abonnements.visibles_par(session, moi):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Abonnement introuvable.")
    return abonnement


@routeur.post(
    "/souscriptions/{id_abonnement}/paiement",
    response_model=PaiementVue,
    status_code=status.HTTP_201_CREATED,
    summary="Payer la période due (première période, régularisation ou reprise)",
)
def payer(
    id_abonnement: UUID,
    donnees: DemandePaiement,
    moi: Actif,
    session: SessionBD,
    prestataire: Prestataire,
) -> PaiementVue:
    abonnement = abonnement_visible(session, moi, id_abonnement)
    if abonnement.id_souscripteur != moi.id_utilisateur:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Seul le souscripteur paie."
        )
    moyen = mon_moyen(session, moi, donnees.id_moyen_paiement)
    try:
        paiement = paiements.payer(session, prestataire, abonnement, moyen, moi)
    except ErreurConception as erreur:
        session.rollback()
        exception = http(erreur)
        if erreur.code == 503:
            exception.headers = {"Retry-After": "60"}
        raise exception from None
    except IntegrityError:  # deux demandes simultanées : un seul paiement EN_COURS
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Un paiement est déjà en cours."
        ) from None
    session.commit()
    if paiement.statut is StatutPaiement.REFUSE:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Paiement refusé : vérifiez votre carte ou utilisez-en une autre.",
            headers={"X-Code-Refus": paiement.code_refus},
        )
    return vue_paiement(session, paiement)


@routeur.get(
    "/souscriptions/{id_abonnement}/paiements",
    response_model=list[PaiementVue],
    summary="Paiements d'un abonnement",
)
def paiements_abonnement(id_abonnement: UUID, moi: Actif, session: SessionBD) -> list[PaiementVue]:
    abonnement = abonnement_visible(session, moi, id_abonnement)
    liste = session.scalars(
        select(Paiement)
        .where(Paiement.id_abonnement == abonnement.id_abonnement)
        .order_by(Paiement.date_creation.desc())
    )
    return [vue_paiement(session, p) for p in liste]


# ---- factures


def factures_visibles(session: Session, moi: Utilisateur):
    ids = [a.id_abonnement for a in abonnements.visibles_par(session, moi)]
    return select(Facture).where(Facture.id_abonnement.in_(ids))


@routeur.get("/factures", response_model=list[FactureVue], summary="Historique des factures")
def mes_factures(moi: Actif, session: SessionBD) -> list[Facture]:
    requete = factures_visibles(session, moi).order_by(Facture.annee.desc(), Facture.rang.desc())
    return list(session.scalars(requete))


def facture_visible(session: Session, moi: Utilisateur, id_facture: UUID) -> Facture:
    facture = session.scalar(
        factures_visibles(session, moi).where(Facture.id_facture == id_facture)
    )
    if facture is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Facture introuvable.")
    return facture


@routeur.get("/factures/{id_facture}", response_model=FactureVue, summary="Une facture")
def une_facture(id_facture: UUID, moi: Actif, session: SessionBD) -> Facture:
    return facture_visible(session, moi, id_facture)


@routeur.get(
    "/factures/{id_facture}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="Facture au format PDF",
)
def facture_pdf(id_facture: UUID, moi: Actif, session: SessionBD) -> Response:
    facture = facture_visible(session, moi, id_facture)
    return Response(
        content=pdf_facture(facture),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{facture.numero}.pdf"'},
    )


# ---- administration


@routeur_admin.post(
    "/echeances",
    response_model=BilanEcheancesVue,
    summary="Traiter les échéances (renouvellements, fins de grâce, fins d'abonnement)",
)
def echeances(moi: AdminOffres, session: SessionBD, prestataire: Prestataire) -> BilanEcheancesVue:
    if isinstance(prestataire, PrestataireAucun):
        raise INDISPONIBLE
    bilan = paiements.traiter_echeances(session, prestataire)
    return BilanEcheancesVue(**vars(bilan))


@routeur_admin.get("/paiements", response_model=list[PaiementVue], summary="Tous les paiements")
def tous_les_paiements(moi: AdminOffres, session: SessionBD) -> list[PaiementVue]:
    liste = session.scalars(select(Paiement).order_by(Paiement.date_creation.desc()))
    return [vue_paiement(session, p) for p in liste]


@routeur_admin.get("/factures", response_model=list[FactureVue], summary="Toutes les factures")
def toutes_les_factures(moi: AdminOffres, session: SessionBD) -> list[Facture]:
    return list(
        session.scalars(select(Facture).order_by(Facture.annee.desc(), Facture.rang.desc()))
    )
