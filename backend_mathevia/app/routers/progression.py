"""Progression et affectations de l'apprenant (Sprint 11, C22, ADR-20).

La progression est la même que celle que voit l'enseignant (une seule progression par
apprenant, C22) : dernière tentative terminée de chaque quiz, agrégée par notion.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    Affectation,
    Cours,
    Exercice,
    Groupe,
    Ressource,
    RoleUtilisateur,
    StatutRessource,
    Utilisateur,
)
from app.routers.famille import appliquer
from app.routers.groupes import vue_notion
from app.schemas.classe import CopieVue, RenduCopie, TravailVue
from app.schemas.criteres import SuiviCritereVue
from app.schemas.erreurs import ErreursEleveVue
from app.schemas.groupes import MonAffectation, NotionProgression
from app.services import copies, criteres, erreurs, pages_copie
from app.services import groupes as service
from app.services.acces import etat_abonnement, verifier_droits_acces
from app.services.groupes import Cible

routeur = APIRouter(tags=["progression"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


@routeur.get(
    "/progression", response_model=list[NotionProgression], summary="Ma progression par notion"
)
def ma_progression(moi: Apprenant, session: SessionBD) -> list[NotionProgression]:
    lignes = service.progression_par_notion(session, [moi.id_utilisateur])[moi.id_utilisateur]
    return [NotionProgression(**vue_notion(n)) for n in lignes]


@routeur.get(
    "/progression/erreurs",
    response_model=ErreursEleveVue,
    summary="Mes erreurs qui reviennent dans les quiz (DG-03)",
)
def mes_erreurs(moi: Apprenant, session: SessionBD) -> ErreursEleveVue:
    return ErreursEleveVue.model_validate(erreurs.d_un_eleve(session, moi.id_utilisateur))


@routeur.get(
    "/progression/criteres",
    response_model=list[SuiviCritereVue],
    summary="Raisonnement, rédaction et calculs dans mes copies corrigées (DG-02)",
)
def mes_criteres(moi: Apprenant, session: SessionBD) -> list[SuiviCritereVue]:
    return [
        SuiviCritereVue.model_validate(c) for c in criteres.d_un_eleve(session, moi.id_utilisateur)
    ]


@routeur.get(
    "/affectations", response_model=list[MonAffectation], summary="Travail donné par mes groupes"
)
def mes_affectations(moi: Apprenant, session: SessionBD) -> list[MonAffectation]:
    return [
        MonAffectation(**champs(session, moi, affectation, cible, groupe))
        for affectation, cible, groupe in service.affectations_de(session, moi)
    ]


def champs(
    session: Session, moi: Utilisateur, affectation: Affectation, cible: Cible, groupe: Groupe
) -> dict:
    uid = moi.id_utilisateur
    fait = uid in service.faits(session, affectation, [uid], cible)
    return {
        "id_affectation": affectation.id_affectation,
        "groupe": groupe.nom,
        "id_ressource": cible.id_ressource,
        "id_parcours": cible.id_parcours,
        "titre": cible.titre,
        "type_ressource": cible.type_ressource,
        "consigne": affectation.consigne,
        "date_affectation": affectation.date_affectation,
        "date_echeance": affectation.date_echeance,
        "statut": service.statut_affectation(affectation, cible, fait),
    }


# ---- travail ouvert par l'élève (0019)


def vue_travail(
    session: Session, moi: Utilisateur, affectation: Affectation, groupe: Groupe
) -> TravailVue:
    cible = service.cible(session, affectation)
    cours = exercice = None
    if cible.id_ressource is not None:
        ressource = session.get(Ressource, cible.id_ressource)
        if ressource.statut is not StatutRessource.CLASSE:  # catalogue : droits d'accès habituels
            decision = verifier_droits_acces(ressource.acces, moi, etat_abonnement(session, moi))
            if not decision.autorise:
                raise HTTPException(
                    status_code=decision.statut_http,
                    detail=decision.message,
                    headers={"X-Code-Acces": decision.code.value},
                )
        cours = session.get(Cours, cible.id_ressource)
        exercice = session.get(Exercice, cible.id_ressource)
    copie = copies.copie_de(session, affectation, moi)
    enseignant = session.get(Utilisateur, groupe.id_enseignant)
    corrigee = copie is not None and copie.date_correction is not None
    return TravailVue(
        **champs(session, moi, affectation, cible, groupe),
        enseignant=f"{enseignant.prenom} {enseignant.nom}",
        texte=cours.contenu if cours else exercice.enonce if exercice else None,
        indication=exercice.indication if exercice else None,
        corrige=exercice.corrige if exercice and corrigee else None,
        copie=copie
        and CopieVue(
            texte=copie.texte,
            date_rendu=copie.date_rendu,
            en_retard=copies.en_retard(copie, affectation),
            note=copie.note,
            commentaire=copie.commentaire,
            raisonnement=copie.raisonnement,
            redaction=copie.redaction,
            calculs=copie.calculs,
            date_correction=copie.date_correction,
        ),
        pages=pages_copie.identifiants(session, affectation.id_affectation, moi.id_utilisateur),
    )


@routeur.get(
    "/affectations/{id_affectation}",
    response_model=TravailVue,
    summary="Ouvrir un travail donné : cours, énoncé, ma copie et sa correction",
)
def ouvrir_travail(id_affectation: UUID, moi: Apprenant, session: SessionBD) -> TravailVue:
    return vue_travail(
        session, moi, *appliquer(session, copies.affectation_de, moi, id_affectation)
    )


@routeur.put(
    "/affectations/{id_affectation}/copie",
    response_model=TravailVue,
    summary="Rendre ma copie, ou la modifier tant qu'elle n'est pas corrigée",
)
def rendre_copie(
    id_affectation: UUID, donnees: RenduCopie, moi: Apprenant, session: SessionBD
) -> TravailVue:
    affectation, groupe = appliquer(session, copies.affectation_de, moi, id_affectation)
    appliquer(session, copies.rendre, affectation, moi, donnees.texte)
    return vue_travail(session, moi, affectation, groupe)


# ---- photos de la copie (0020)


async def corps_image(requete: Request) -> bytes:
    """Corps brut, lu par morceaux : on s'arrête dès que la photo est trop lourde."""
    image = bytearray()
    async for morceau in requete.stream():
        image += morceau
        if len(image) > pages_copie.OCTETS_MAX:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Cette photo est trop lourde.")
    return bytes(image)


def reponse_image(image: bytes) -> Response:
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@routeur.post(
    "/affectations/{id_affectation}/copie/pages",
    response_model=TravailVue,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter la photo d'une page à ma copie (JPEG, 900 Ko au plus)",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
def ajouter_page(
    id_affectation: UUID,
    moi: Apprenant,
    session: SessionBD,
    image: Annotated[bytes, Depends(corps_image)],
) -> TravailVue:
    affectation, groupe = appliquer(session, copies.affectation_de, moi, id_affectation)
    appliquer(session, pages_copie.ajouter, affectation, moi, image)
    return vue_travail(session, moi, affectation, groupe)


@routeur.get(
    "/affectations/{id_affectation}/copie/pages/{id_page}",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}},
    summary="Voir une page de ma copie",
)
def voir_page(id_affectation: UUID, id_page: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, copies.affectation_de, moi, id_affectation)
    return reponse_image(
        appliquer(session, pages_copie.image_de, id_affectation, moi.id_utilisateur, id_page)
    )


@routeur.delete(
    "/affectations/{id_affectation}/copie/pages/{id_page}",
    response_model=TravailVue,
    summary="Retirer une page de ma copie",
)
def retirer_page(
    id_affectation: UUID, id_page: UUID, moi: Apprenant, session: SessionBD
) -> TravailVue:
    affectation, groupe = appliquer(session, copies.affectation_de, moi, id_affectation)
    appliquer(session, pages_copie.retirer, affectation, moi, id_page)
    return vue_travail(session, moi, affectation, groupe)
