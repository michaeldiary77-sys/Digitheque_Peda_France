"""Gestion des abonnements, places, remboursements et tableau de bord (Sprint 15, ADR-24).

- Souscripteur : résiliation (accès jusqu'à l'échéance) et son annulation, changement
  d'offre à l'échéance, carte des renouvellements, rétractation (remboursement intégral).
- Avoirs : historique, détail et PDF, avec les mêmes règles de visibilité que les factures.
- Administrateur d'établissement (`/etablissement`) : places attribuées une à une ou par
  groupe (C24), dépassement refusé.
- Administration (périmètre OFFRES_ABONNEMENTS) : remboursements, litiges, avoirs et
  tableau de bord ; chaque écriture est journalisée.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    Abonnement,
    Avoir,
    EvenementAudit,
    Facture,
    Groupe,
    Litige,
    Offre,
    Paiement,
    Place,
    Remboursement,
    RoleUtilisateur,
    StatutAbonnement,
    StatutLitige,
    StatutPaiement,
    StatutRemboursement,
    TypeEvenementAudit,
    Utilisateur,
)
from app.routers.abonnements import Actif, AdminOffres, http, vue_abonnement
from app.routers.paiements import Prestataire, abonnement_visible, mon_moyen
from app.schemas.abonnements import AbonnementVue
from app.schemas.gestion import (
    AttributionPlace,
    AvoirVue,
    BilanPlaces,
    ChoixMoyen,
    ChoixOffre,
    ClotureLitige,
    DemandeRemboursement,
    EvenementVue,
    LitigeVue,
    NouveauLitige,
    PlacesVue,
    PlaceVue,
    RattachementGroupe,
    RemboursementVue,
    TableauDeBord,
)
from app.services import abonnements, gestion_abonnements, places, remboursements
from app.services.authentification import maintenant
from app.services.comptes import trouver_par_email
from app.services.conception import ErreurConception
from app.services.facture_pdf import pdf_facture

routeur = APIRouter(tags=["gestion des abonnements"])
routeur_etablissement = APIRouter(prefix="/etablissement", tags=["places de l'établissement"])
routeur_admin = APIRouter(prefix="/admin", tags=["administration des offres"])

AdminEtablissement = Annotated[
    Utilisateur, Depends(exiger_roles(RoleUtilisateur.ADMINISTRATEUR_ETABLISSEMENT, actif=True))
]


def executer(session: Session, action: Callable[[], object]):
    """Exécute une action du service : erreur métier → HTTP (rollback), sinon commit."""
    try:
        resultat = action()
    except ErreurConception as erreur:
        session.rollback()
        exception = http(erreur)
        if erreur.code == 503:
            exception.headers = {"Retry-After": "60"}
        raise exception from None
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Une opération est déjà en cours."
        ) from None
    session.commit()
    return resultat


def mon_abonnement(session: Session, moi: Utilisateur, id_abonnement: UUID) -> Abonnement:
    abonnement = abonnement_visible(session, moi, id_abonnement)
    if abonnement.id_souscripteur != moi.id_utilisateur:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Seul le souscripteur gère l'abonnement."
        )
    return abonnement


def vue_remboursement(session: Session, remboursement: Remboursement) -> RemboursementVue:
    id_avoir = session.scalar(
        select(Avoir.id_avoir).where(Avoir.id_remboursement == remboursement.id_remboursement)
    )
    vue = RemboursementVue.model_validate(remboursement)
    return vue.model_copy(update={"id_avoir": id_avoir})


def refus(remboursement: Remboursement) -> None:
    if remboursement.statut is StatutRemboursement.REFUSE:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Le prestataire refuse le remboursement.",
            headers={"X-Code-Refus": remboursement.code_refus},
        )


# ---- souscripteur (T-S15-03)


@routeur.post(
    "/souscriptions/{id_abonnement}/resiliation",
    response_model=AbonnementVue,
    summary="Résilier (accès maintenu jusqu'à l'échéance ; immédiat si suspendu)",
)
def resilier(id_abonnement: UUID, moi: Actif, session: SessionBD) -> AbonnementVue:
    abonnement = mon_abonnement(session, moi, id_abonnement)
    executer(session, lambda: gestion_abonnements.resilier(session, abonnement, moi))
    return vue_abonnement(session, abonnement)


@routeur.post(
    "/souscriptions/{id_abonnement}/resiliation/annulation",
    response_model=AbonnementVue,
    summary="Annuler la résiliation avant l'échéance",
)
def annuler_resiliation(id_abonnement: UUID, moi: Actif, session: SessionBD) -> AbonnementVue:
    abonnement = mon_abonnement(session, moi, id_abonnement)
    executer(session, lambda: gestion_abonnements.annuler_resiliation(session, abonnement, moi))
    return vue_abonnement(session, abonnement)


@routeur.post(
    "/souscriptions/{id_abonnement}/changement-offre",
    response_model=AbonnementVue,
    summary="Changer d'offre à la prochaine échéance",
)
def changer_offre(
    id_abonnement: UUID, donnees: ChoixOffre, moi: Actif, session: SessionBD
) -> AbonnementVue:
    abonnement = mon_abonnement(session, moi, id_abonnement)
    offre = session.get(Offre, donnees.id_offre)
    executer(session, lambda: gestion_abonnements.changer_offre(session, abonnement, offre, moi))
    return vue_abonnement(session, abonnement)


@routeur.post(
    "/souscriptions/{id_abonnement}/changement-offre/annulation",
    response_model=AbonnementVue,
    summary="Renoncer au changement d'offre",
)
def annuler_changement(id_abonnement: UUID, moi: Actif, session: SessionBD) -> AbonnementVue:
    abonnement = mon_abonnement(session, moi, id_abonnement)
    executer(session, lambda: gestion_abonnements.annuler_changement(session, abonnement, moi))
    return vue_abonnement(session, abonnement)


@routeur.put(
    "/souscriptions/{id_abonnement}/moyen-paiement",
    response_model=AbonnementVue,
    summary="Carte utilisée pour les renouvellements",
)
def changer_moyen(
    id_abonnement: UUID, donnees: ChoixMoyen, moi: Actif, session: SessionBD
) -> AbonnementVue:
    abonnement = mon_abonnement(session, moi, id_abonnement)
    moyen = mon_moyen(session, moi, donnees.id_moyen_paiement)
    executer(session, lambda: gestion_abonnements.changer_moyen(session, abonnement, moyen, moi))
    return vue_abonnement(session, abonnement)


@routeur.post(
    "/souscriptions/{id_abonnement}/retractation",
    response_model=RemboursementVue,
    status_code=status.HTTP_201_CREATED,
    summary="Se rétracter : remboursement intégral et résiliation immédiate",
)
def retracter(
    id_abonnement: UUID, moi: Actif, session: SessionBD, prestataire: Prestataire
) -> RemboursementVue:
    """409 : délai dépassé, renouvellement déjà payé, pas un particulier. 402 : refus du
    prestataire. 503 : injoignable (renvoyer la même demande, jamais deux remboursements)."""
    abonnement = mon_abonnement(session, moi, id_abonnement)
    remboursement = executer(
        session, lambda: remboursements.retracter(session, prestataire, abonnement, moi)
    )
    refus(remboursement)
    return vue_remboursement(session, remboursement)


# ---- avoirs (visibles comme les factures)


def avoirs_visibles(session: Session, moi: Utilisateur):
    ids = [a.id_abonnement for a in abonnements.visibles_par(session, moi)]
    return (
        select(Avoir)
        .join(Facture, Facture.id_facture == Avoir.id_facture)
        .where(Facture.id_abonnement.in_(ids))
    )


@routeur.get("/avoirs", response_model=list[AvoirVue], summary="Mes avoirs")
def mes_avoirs(moi: Actif, session: SessionBD) -> list[Avoir]:
    return list(
        session.scalars(
            avoirs_visibles(session, moi).order_by(Avoir.annee.desc(), Avoir.rang.desc())
        )
    )


def avoir_visible(session: Session, moi: Utilisateur, id_avoir: UUID) -> Avoir:
    avoir = session.scalar(avoirs_visibles(session, moi).where(Avoir.id_avoir == id_avoir))
    if avoir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Avoir introuvable.")
    return avoir


@routeur.get("/avoirs/{id_avoir}", response_model=AvoirVue, summary="Un avoir")
def un_avoir(id_avoir: UUID, moi: Actif, session: SessionBD) -> Avoir:
    return avoir_visible(session, moi, id_avoir)


@routeur.get(
    "/avoirs/{id_avoir}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="Avoir au format PDF",
)
def avoir_pdf(id_avoir: UUID, moi: Actif, session: SessionBD) -> Response:
    avoir = avoir_visible(session, moi, id_avoir)
    return Response(
        content=pdf_facture(avoir, "AVOIR"),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{avoir.numero}.pdf"'},
    )


# ---- établissement : places (T-S15-04, C24)


def abonnement_etablissement(session: Session, moi: Utilisateur) -> Abonnement:
    try:
        return places.abonnement_etablissement(session, moi)
    except ErreurConception as erreur:
        raise http(erreur) from None


@routeur_etablissement.get("/places", response_model=PlacesVue, summary="Places de l'abonnement")
def lister_places(moi: AdminEtablissement, session: SessionBD) -> PlacesVue:
    abonnement = abonnement_etablissement(session, moi)
    vues = []
    for place in places.places(session, abonnement):
        titulaire = session.get(Utilisateur, place.id_utilisateur) if place.id_utilisateur else None
        vues.append(
            PlaceVue(
                numero=place.numero,
                id_utilisateur=place.id_utilisateur,
                nom=titulaire.nom if titulaire else None,
                prenom=titulaire.prenom if titulaire else None,
                id_groupe=place.id_groupe,
                date_attribution=place.date_attribution,
            )
        )
    return PlacesVue(
        id_abonnement=abonnement.id_abonnement,
        statut=abonnement.statut,
        nombre_places=abonnement.nombre_places,
        attribuees=sum(1 for v in vues if v.id_utilisateur),
        places=vues,
    )


@routeur_etablissement.post(
    "/places",
    response_model=PlaceVue,
    status_code=status.HTTP_201_CREATED,
    summary="Attribuer une place à un apprenant (409 : dépassement refusé)",
)
def attribuer_place(
    donnees: AttributionPlace, moi: AdminEtablissement, session: SessionBD
) -> PlaceVue:
    abonnement = abonnement_etablissement(session, moi)

    def action():
        apprenant = places.verifier_apprenant(trouver_par_email(session, donnees.email))
        return places.attribuer(session, abonnement, apprenant), apprenant

    place, apprenant = executer(session, action)
    return PlaceVue(
        numero=place.numero,
        id_utilisateur=place.id_utilisateur,
        nom=apprenant.nom,
        prenom=apprenant.prenom,
        id_groupe=place.id_groupe,
        date_attribution=place.date_attribution,
    )


@routeur_etablissement.delete(
    "/places/{numero}", status_code=status.HTTP_204_NO_CONTENT, summary="Libérer une place"
)
def liberer_place(numero: int, moi: AdminEtablissement, session: SessionBD) -> Response:
    abonnement = abonnement_etablissement(session, moi)
    place = session.scalar(
        select(Place).where(Place.id_abonnement == abonnement.id_abonnement, Place.numero == numero)
    )
    if place is None or place.id_utilisateur is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Place non attribuée.")
    places.liberer(place)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def groupe_ou_404(session: Session, id_groupe: UUID) -> Groupe:
    groupe = session.get(Groupe, id_groupe)
    if groupe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Groupe introuvable.")
    return groupe


@routeur_etablissement.post(
    "/groupes",
    response_model=BilanPlaces,
    summary="Rattacher un groupe : une place pour chaque membre (refus entier si dépassement)",
)
def rattacher_groupe(
    donnees: RattachementGroupe, moi: AdminEtablissement, session: SessionBD
) -> BilanPlaces:
    """L'identifiant du groupe est communiqué par son enseignant (ADR-24)."""
    abonnement = abonnement_etablissement(session, moi)
    groupe = groupe_ou_404(session, donnees.id_groupe)
    attribuees = executer(session, lambda: places.rattacher_groupe(session, abonnement, groupe))
    return BilanPlaces(places=attribuees)


@routeur_etablissement.delete(
    "/groupes/{id_groupe}",
    response_model=BilanPlaces,
    summary="Détacher un groupe : ses places sont libérées",
)
def detacher_groupe(id_groupe: UUID, moi: AdminEtablissement, session: SessionBD) -> BilanPlaces:
    abonnement = abonnement_etablissement(session, moi)
    groupe = groupe_ou_404(session, id_groupe)
    if groupe.id_abonnement != abonnement.id_abonnement:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ce groupe n'est pas rattaché."
        )
    liberees = places.detacher_groupe(session, groupe)
    session.commit()
    return BilanPlaces(places=liberees)


# ---- administration : remboursements, litiges, avoirs (T-S15-05)


@routeur_admin.post(
    "/paiements/{id_paiement}/remboursement",
    response_model=RemboursementVue,
    status_code=status.HTTP_201_CREATED,
    summary="Rembourser tout ou partie d'un paiement (avoir émis, facture inchangée)",
)
def rembourser(
    id_paiement: UUID,
    donnees: DemandeRemboursement,
    moi: AdminOffres,
    session: SessionBD,
    prestataire: Prestataire,
) -> RemboursementVue:
    paiement = session.get(Paiement, id_paiement)
    if paiement is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paiement introuvable.")
    remboursement = executer(
        session,
        lambda: remboursements.rembourser(
            session,
            prestataire,
            paiement,
            donnees.montant_centimes,
            donnees.motif,
            moi,
            donnees.commentaire,
        ),
    )
    refus(remboursement)
    return vue_remboursement(session, remboursement)


@routeur_admin.get(
    "/remboursements", response_model=list[RemboursementVue], summary="Tous les remboursements"
)
def tous_les_remboursements(moi: AdminOffres, session: SessionBD) -> list[RemboursementVue]:
    liste = session.scalars(select(Remboursement).order_by(Remboursement.date_creation.desc()))
    return [vue_remboursement(session, r) for r in liste]


@routeur_admin.get("/avoirs", response_model=list[AvoirVue], summary="Tous les avoirs")
def tous_les_avoirs(moi: AdminOffres, session: SessionBD) -> list[Avoir]:
    return list(session.scalars(select(Avoir).order_by(Avoir.annee.desc(), Avoir.rang.desc())))


@routeur_admin.post(
    "/litiges",
    response_model=LitigeVue,
    status_code=status.HTTP_201_CREATED,
    summary="Enregistrer un litige signalé par le prestataire",
)
def ouvrir_litige(donnees: NouveauLitige, moi: AdminOffres, session: SessionBD) -> Litige:
    paiement = session.get(Paiement, donnees.id_paiement)
    if paiement is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paiement introuvable.")
    return executer(
        session,
        lambda: remboursements.ouvrir_litige(
            session,
            paiement,
            donnees.reference_prestataire,
            donnees.motif,
            donnees.montant_centimes,
            moi,
        ),
    )


@routeur_admin.post(
    "/litiges/{id_litige}/cloture",
    response_model=LitigeVue,
    summary="Clore un litige (PERDU : remboursement, avoir, abonnement suspendu)",
)
def cloturer_litige(
    id_litige: UUID, donnees: ClotureLitige, moi: AdminOffres, session: SessionBD
) -> Litige:
    litige = session.get(Litige, id_litige)
    if litige is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Litige introuvable.")
    executer(session, lambda: remboursements.cloturer_litige(session, litige, donnees.issue, moi))
    return litige


@routeur_admin.get("/litiges", response_model=list[LitigeVue], summary="Tous les litiges")
def tous_les_litiges(moi: AdminOffres, session: SessionBD) -> list[Litige]:
    return list(session.scalars(select(Litige).order_by(Litige.date_ouverture.desc())))


# ---- tableau de bord (T-S15-07)

TYPES_SUIVIS = (
    TypeEvenementAudit.SOUSCRIPTION,
    TypeEvenementAudit.PAIEMENT,
    TypeEvenementAudit.ECHEC_PAIEMENT,
    TypeEvenementAudit.RESILIATION,
    TypeEvenementAudit.REMBOURSEMENT,
)


@routeur_admin.get(
    "/tableau-de-bord", response_model=TableauDeBord, summary="Abonnements, encaissements, audit"
)
def tableau_de_bord(moi: AdminOffres, session: SessionBD) -> TableauDeBord:
    instant = maintenant()
    debut_mois = instant.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    def compter(modele, *conditions) -> int:
        return session.scalar(select(func.count()).select_from(modele).where(*conditions))

    def somme(colonne, *conditions) -> int:
        return session.scalar(select(func.coalesce(func.sum(colonne), 0)).where(*conditions))

    reussi = Paiement.statut == StatutPaiement.REUSSI
    rembourse = Remboursement.statut == StatutRemboursement.REUSSI
    par_statut = dict.fromkeys((s.value for s in StatutAbonnement), 0)
    for statut, nombre in session.execute(
        select(Abonnement.statut, func.count()).group_by(Abonnement.statut)
    ).all():
        par_statut[statut.value] = nombre
    actif = Abonnement.statut == StatutAbonnement.ACTIF
    evenements = session.scalars(
        select(EvenementAudit)
        .where(EvenementAudit.type_evenement.in_(TYPES_SUIVIS))
        .order_by(EvenementAudit.date_heure.desc())
        .limit(20)
    )
    return TableauDeBord(
        abonnements_par_statut=par_statut,
        encaisse_mois_centimes=somme(
            Paiement.montant_ttc_centimes, reussi, Paiement.date_reglement >= debut_mois
        ),
        rembourse_mois_centimes=somme(
            Remboursement.montant_centimes, rembourse, Remboursement.date_reglement >= debut_mois
        ),
        encaisse_total_centimes=somme(Paiement.montant_ttc_centimes, reussi),
        rembourse_total_centimes=somme(Remboursement.montant_centimes, rembourse),
        paiements_refuses_30_jours=compter(
            Paiement,
            Paiement.statut == StatutPaiement.REFUSE,
            Paiement.date_creation >= instant - timedelta(days=30),
        ),
        paiements_en_suspens=compter(Paiement, Paiement.statut == StatutPaiement.EN_COURS),
        renouvellements_7_jours=compter(
            Abonnement,
            actif,
            Abonnement.renouvellement_auto.is_(True),
            Abonnement.fin_periode <= instant + timedelta(days=7),
        ),
        resiliations_en_attente=compter(
            Abonnement, actif, Abonnement.renouvellement_auto.is_(False)
        ),
        litiges_ouverts=compter(Litige, Litige.statut == StatutLitige.OUVERT),
        places_attribuees=compter(
            Place,
            Place.id_utilisateur.is_not(None),
            Place.id_abonnement.in_(select(Abonnement.id_abonnement).where(actif)),
        ),
        places_total=compter(
            Place, Place.id_abonnement.in_(select(Abonnement.id_abonnement).where(actif))
        ),
        derniers_evenements=[
            EvenementVue(
                date_evenement=e.date_heure,
                type_evenement=e.type_evenement.value,
                action=e.action,
                details=e.details,
            )
            for e in evenements
        ],
    )
