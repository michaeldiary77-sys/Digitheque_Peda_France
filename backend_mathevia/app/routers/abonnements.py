"""Offres, CGV et souscription (Sprint 13, ADR-22, conditionnel).

- Public : `GET /offres` (prix TTC affichés) et `GET /cgv` (version en vigueur).
- Souscription (`/souscriptions`, compte actif) : éligibilité, CGV acceptées dans leur
  version exacte, statut EN_ATTENTE_PAIEMENT. Fermée tant que `ABONNEMENTS_OUVERTS` est faux.
- Administration (`/admin/offres`, `/admin/cgv`, `/admin/abonnements`) : périmètre
  OFFRES_ABONNEMENTS, chaque écriture est journalisée (type OFFRE).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import parametres
from app.dependances import SessionBD, UtilisateurCourant, exiger_perimetre
from app.models import (
    CGV,
    Abonnement,
    AcceptationCGV,
    Offre,
    PerimetreAdministration,
    Place,
    StatutCompte,
    TypeEvenementAudit,
    Utilisateur,
)
from app.schemas.abonnements import (
    AbonnementVue,
    Catalogue,
    CGVResume,
    CGVVue,
    NouvelleOffre,
    NouvellesCGV,
    OffreAdministration,
    OffrePublique,
    SaisieOffre,
    Souscription,
)
from app.services import abonnements as service
from app.services.authentification import journaliser, maintenant
from app.services.conception import ErreurConception

routeur = APIRouter(tags=["abonnements"])
routeur_admin = APIRouter(prefix="/admin", tags=["administration des offres"])

AdminOffres = Annotated[
    Utilisateur, Depends(exiger_perimetre(PerimetreAdministration.OFFRES_ABONNEMENTS))
]


def http(erreur: ErreurConception) -> HTTPException:
    entetes = None
    if isinstance(erreur, service.RefusEligibilite):
        entetes = {"X-Code-Eligibilite": erreur.code_eligibilite.value}
    return HTTPException(status_code=erreur.code, detail=erreur.message, headers=entetes)


def vue_offre(offre: Offre, modele=OffrePublique):
    champs = {
        "id_offre": offre.id_offre,
        "code": offre.code,
        "libelle": offre.libelle,
        "description": offre.description,
        "type_titulaire": offre.type_titulaire,
        "periodicite": offre.periodicite,
        "nombre_places": offre.nombre_places,
        "prix_ht_centimes": offre.prix_ht_centimes,
        "taux_tva": offre.taux_tva,
        "prix_ttc_centimes": service.prix_ttc(offre.prix_ht_centimes, offre.taux_tva),
        "prix_affiche": service.libelle_prix(offre),
    }
    if modele is OffreAdministration:
        champs |= {
            "active": offre.active,
            "date_creation": offre.date_creation,
            "date_modification": offre.date_modification,
        }
    return modele(**champs)


def vue_abonnement(session: Session, abonnement: Abonnement) -> AbonnementVue:
    offre = session.get(Offre, abonnement.id_offre)
    acceptation = session.scalar(
        select(AcceptationCGV).where(AcceptationCGV.id_abonnement == abonnement.id_abonnement)
    )
    cgv = session.get(CGV, acceptation.id_cgv)
    attribuees = session.scalar(
        select(func.count())
        .select_from(Place)
        .where(Place.id_abonnement == abonnement.id_abonnement, Place.id_utilisateur.is_not(None))
    )
    return AbonnementVue(
        id_abonnement=abonnement.id_abonnement,
        id_offre=offre.id_offre,
        libelle_offre=offre.libelle,
        statut=abonnement.statut,
        id_souscripteur=abonnement.id_souscripteur,
        id_beneficiaire=abonnement.id_beneficiaire,
        id_etablissement=abonnement.id_etablissement,
        periodicite=abonnement.periodicite,
        prix_ht_centimes=abonnement.prix_ht_centimes,
        taux_tva=abonnement.taux_tva,
        prix_ttc_centimes=abonnement.prix_ttc_centimes,
        prix_affiche=service.euros(abonnement.prix_ttc_centimes) + " TTC",
        nombre_places=abonnement.nombre_places,
        places_attribuees=attribuees,
        version_cgv=cgv.version,
        date_acceptation_cgv=acceptation.date_acceptation,
        date_souscription=abonnement.date_souscription,
        date_debut=abonnement.date_debut,
        fin_periode=abonnement.fin_periode,
        date_fin_grace=abonnement.date_fin_grace,
        date_fin=abonnement.date_fin,
        renouvellement_auto=abonnement.renouvellement_auto,
        id_offre_suivante=abonnement.id_offre_suivante,
    )


# ---- public


@routeur.get("/offres", response_model=Catalogue, summary="Offres actives (prix TTC)")
def offres(session: SessionBD) -> Catalogue:
    actives = session.scalars(
        select(Offre)
        .where(Offre.active.is_(True))
        .order_by(Offre.type_titulaire, Offre.prix_ht_centimes, Offre.code)
    )
    cgv = service.cgv_en_vigueur(session)
    return Catalogue(
        souscription_ouverte=parametres.abonnements_ouverts,
        cgv_version=cgv.version if cgv else None,
        offres=[vue_offre(o) for o in actives],
    )


@routeur.get("/cgv", response_model=CGVVue, summary="Conditions générales de vente en vigueur")
def cgv(session: SessionBD) -> CGV:
    en_vigueur = service.cgv_en_vigueur(session)
    if en_vigueur is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aucune CGV publiée.")
    return en_vigueur


# ---- souscription


def actif(utilisateur: UtilisateurCourant) -> Utilisateur:
    if utilisateur.statut_compte is not StatutCompte.ACTIF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Votre compte n'est pas encore activé."
        )
    return utilisateur


Actif = Annotated[Utilisateur, Depends(actif)]


@routeur.post(
    "/souscriptions",
    response_model=AbonnementVue,
    status_code=status.HTTP_201_CREATED,
    summary="Souscrire (EN_ATTENTE_PAIEMENT)",
)
def souscrire(donnees: Souscription, moi: Actif, session: SessionBD) -> AbonnementVue:
    """503 : abonnements fermés ou CGV non publiées. 404 : offre. 422 : CGV refusées (rien
    n'est créé). 409 : CGV périmées, abonnement déjà en cours. 403 avec
    `X-Code-Eligibilite` : non éligible (par exemple `MINEUR_SEUL`)."""
    try:
        abonnement = service.souscrire(
            session,
            moi,
            donnees.id_offre,
            donnees.id_beneficiaire,
            donnees.cgv_acceptees,
            donnees.version_cgv,
        )
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    except IntegrityError:  # deux souscriptions simultanées : l'index unique tranche
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Un abonnement est déjà en cours pour ce titulaire.",
        ) from None
    session.commit()
    return vue_abonnement(session, abonnement)


@routeur.get("/souscriptions", response_model=list[AbonnementVue], summary="Mes abonnements")
def mes_abonnements(moi: Actif, session: SessionBD) -> list[AbonnementVue]:
    return [vue_abonnement(session, a) for a in service.visibles_par(session, moi)]


@routeur.post(
    "/souscriptions/{id_abonnement}/annulation",
    response_model=AbonnementVue,
    summary="Annuler une souscription en attente de paiement",
)
def annuler(id_abonnement: UUID, moi: Actif, session: SessionBD) -> AbonnementVue:
    abonnement = session.get(Abonnement, id_abonnement)
    if abonnement is None or abonnement not in service.visibles_par(session, moi):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Abonnement introuvable.")
    try:
        service.annuler(session, abonnement, moi)
    except ErreurConception as erreur:
        raise http(erreur) from None
    session.commit()
    return vue_abonnement(session, abonnement)


# ---- administration (auditée)


@routeur_admin.get("/offres", response_model=list[OffreAdministration], summary="Toutes les offres")
def toutes_les_offres(moi: AdminOffres, session: SessionBD) -> list[OffreAdministration]:
    return [
        vue_offre(o, OffreAdministration)
        for o in session.scalars(select(Offre).order_by(Offre.code))
    ]


@routeur_admin.post(
    "/offres",
    response_model=OffreAdministration,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une offre",
)
def creer_offre(
    donnees: NouvelleOffre, moi: AdminOffres, session: SessionBD
) -> OffreAdministration:
    if donnees.type_titulaire.value == "PARTICULIER" and donnees.nombre_places != 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Une offre pour un particulier compte une seule place.",
        )
    if session.scalar(select(Offre.id_offre).where(Offre.code == donnees.code)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ce code existe déjà.")
    offre = Offre(**donnees.model_dump())
    session.add(offre)
    session.flush()
    journaliser(
        session,
        TypeEvenementAudit.OFFRE,
        "OFFRE_CREEE",
        None,
        details=f"{offre.code} : {service.libelle_prix(offre)}",
        auteur=moi,
    )
    session.commit()
    session.refresh(offre)
    return vue_offre(offre, OffreAdministration)


def offre_ou_404(session: Session, id_offre: UUID) -> Offre:
    offre = session.get(Offre, id_offre)
    if offre is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
    return offre


@routeur_admin.put(
    "/offres/{id_offre}",
    response_model=OffreAdministration,
    summary="Modifier (les abonnements existants gardent leur prix)",
)
def modifier_offre(
    id_offre: UUID, donnees: SaisieOffre, moi: AdminOffres, session: SessionBD
) -> OffreAdministration:
    offre = offre_ou_404(session, id_offre)
    if offre.type_titulaire.value == "PARTICULIER" and donnees.nombre_places != 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Une offre pour un particulier compte une seule place.",
        )
    avant = service.libelle_prix(offre)
    for champ, valeur in donnees.model_dump().items():
        setattr(offre, champ, valeur)
    offre.date_modification = maintenant()
    journaliser(
        session,
        TypeEvenementAudit.OFFRE,
        "OFFRE_MODIFIEE",
        None,
        details=f"{offre.code} : {avant} → {service.libelle_prix(offre)}",
        auteur=moi,
    )
    session.commit()
    return vue_offre(offre, OffreAdministration)


@routeur_admin.post(
    "/offres/{id_offre}/{action}",
    response_model=OffreAdministration,
    summary="Activer ou désactiver une offre (`activation`, `desactivation`)",
)
def basculer_offre(
    id_offre: UUID, action: str, moi: AdminOffres, session: SessionBD
) -> OffreAdministration:
    if action not in {"activation", "desactivation"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action inconnue.")
    offre = offre_ou_404(session, id_offre)
    offre.active = action == "activation"
    offre.date_modification = maintenant()
    journaliser(
        session,
        TypeEvenementAudit.OFFRE,
        "OFFRE_ACTIVEE" if offre.active else "OFFRE_DESACTIVEE",
        None,
        details=offre.code,
        auteur=moi,
    )
    session.commit()
    return vue_offre(offre, OffreAdministration)


@routeur_admin.get("/cgv", response_model=list[CGVResume], summary="Versions des CGV")
def versions_cgv(moi: AdminOffres, session: SessionBD) -> list[CGV]:
    return list(session.scalars(select(CGV).order_by(CGV.date_publication.desc())))


@routeur_admin.post(
    "/cgv",
    response_model=CGVResume,
    status_code=status.HTTP_201_CREATED,
    summary="Publier une version des CGV validée par un juriste",
)
def publier_cgv(donnees: NouvellesCGV, moi: AdminOffres, session: SessionBD) -> CGV:
    """La nouvelle version entre en vigueur tout de suite ; les abonnements existants
    gardent la version acceptée."""
    instant = maintenant()
    if donnees.date_validation_juridique > instant:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="La validation juridique ne peut pas être dans le futur.",
        )
    if session.scalar(select(CGV.id_cgv).where(CGV.version == donnees.version)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Version déjà publiée.")
    cgv_publiees = CGV(
        **donnees.model_dump(), date_publication=instant, id_publicateur=moi.id_utilisateur
    )
    session.add(cgv_publiees)
    session.flush()
    journaliser(
        session,
        TypeEvenementAudit.OFFRE,
        "CGV_PUBLIEES",
        None,
        details=f"version {cgv_publiees.version}, validée par {cgv_publiees.juriste}",
        auteur=moi,
    )
    session.commit()
    session.refresh(cgv_publiees)
    return cgv_publiees


@routeur_admin.get(
    "/abonnements", response_model=list[AbonnementVue], summary="Tous les abonnements"
)
def abonnements(moi: AdminOffres, session: SessionBD) -> list[AbonnementVue]:
    liste = session.scalars(select(Abonnement).order_by(Abonnement.date_souscription.desc()))
    return [vue_abonnement(session, a) for a in liste]
