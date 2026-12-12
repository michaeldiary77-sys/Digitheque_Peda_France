"""Relecture des ressources (Sprint 8, T-S8-06, C29, ADR-17).

Réservé au rôle RELECTEUR, compte ACTIF (profil complété par `PUT /profil/relecteur`).
Tout relecteur actif voit les ressources en attente ; `dans_mes_niveaux` signale celles
de ses niveaux. Le concepteur n'est pas nommé au relecteur.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import Courrier, SessionBD, exiger_roles
from app.models import (
    Compilation,
    FicheMethode,
    ProfilRelecteur,
    Relecture,
    Ressource,
    RoleUtilisateur,
    StatutCompilation,
    StatutRessource,
    TypeRessource,
    Utilisateur,
)
from app.routers.conception import http, reponse_pdf, vues_relectures
from app.schemas.quiz import QuestionConception
from app.schemas.relecture import (
    Decision,
    DecisionVue,
    RessourceARelire,
    RessourceARelireDetail,
)
from app.schemas.ressources import CodeLibelle, DetailFicheMethode, NiveauVue
from app.services import quiz
from app.services import relecture as service
from app.services.conception import ErreurConception

routeur = APIRouter(prefix="/relecture", tags=["relecture"])

RelecteurActif = Annotated[
    Utilisateur, Depends(exiger_roles(RoleUtilisateur.RELECTEUR, actif=True))
]
INTROUVABLE = "Aucune ressource en attente de relecture ne correspond."


def a_relire(session: Session, id_ressource: UUID) -> tuple[Ressource, Relecture]:
    ressource = session.get(Ressource, id_ressource)
    attente = ressource and service.relecture_en_attente(session, ressource)
    if attente is None or ressource.statut is not StatutRessource.EN_ATTENTE_RELECTURE:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=INTROUVABLE)
    return ressource, attente


def pdf_soumis(session: Session, relecture: Relecture) -> Compilation | None:
    return session.scalar(
        select(Compilation)
        .where(
            Compilation.id_version_document == relecture.id_version_document,
            Compilation.statut == StatutCompilation.COMPILE,
        )
        .order_by(Compilation.date_compilation.desc())
        .limit(1)
    )


def champs(ressource: Ressource, attente: Relecture, niveaux: list) -> dict:
    return {
        "id_ressource": ressource.id_ressource,
        "type_ressource": ressource.type_ressource,
        "titre": ressource.titre,
        "niveau": NiveauVue.model_validate(ressource.niveau),
        "notions": [CodeLibelle.model_validate(n) for n in ressource.notions],
        "numero_version": attente.version.numero if attente.version else None,
        "date_soumission": attente.date_soumission,
        "dans_mes_niveaux": ressource.niveau.code in niveaux,
    }


def mes_niveaux(session: Session, moi: Utilisateur) -> list:
    profil = session.get(ProfilRelecteur, moi.id_utilisateur)
    return list(profil.niveaux_relus) if profil else []


@routeur.get("/ressources", response_model=list[RessourceARelire], summary="Ressources à relire")
def lister(moi: RelecteurActif, session: SessionBD) -> list[RessourceARelire]:
    lignes = session.execute(
        select(Ressource, Relecture)
        .join(Relecture, Relecture.id_ressource == Ressource.id_ressource)
        .where(
            Relecture.decision.is_(None),
            Ressource.statut == StatutRessource.EN_ATTENTE_RELECTURE,
            Ressource.id_auteur.is_distinct_from(moi.id_utilisateur),
        )
        .order_by(Relecture.date_soumission)
    ).all()
    niveaux = mes_niveaux(session, moi)
    return [RessourceARelire(**champs(r, a, niveaux)) for r, a in lignes]


@routeur.get(
    "/ressources/{id_ressource}",
    response_model=RessourceARelireDetail,
    summary="Ressource à relire : source, PDF, relectures précédentes",
)
def lire(id_ressource: UUID, moi: RelecteurActif, session: SessionBD) -> RessourceARelireDetail:
    ressource, attente = a_relire(session, id_ressource)
    fiche = session.get(FicheMethode, ressource.id_ressource)
    pdf = pdf_soumis(session, attente)
    return RessourceARelireDetail(
        **champs(ressource, attente, mes_niveaux(session, moi)),
        resume=ressource.resume,
        acces=ressource.acces,
        licence=ressource.licence,
        source=ressource.source,
        detail=fiche and DetailFicheMethode(objectif=fiche.objectif, etapes=list(fiche.etapes)),
        contenu_latex=attente.version.contenu_latex if attente.version else None,
        questions=(
            [QuestionConception.model_validate(q) for q in quiz.questions(session, ressource)]
            if ressource.type_ressource is TypeRessource.QUIZ
            else None
        ),
        url_pdf=f"/relecture/ressources/{ressource.id_ressource}/pdf" if pdf else None,
        relectures=vues_relectures(session, ressource),
    )


@routeur.get(
    "/ressources/{id_ressource}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="PDF de la version soumise",
)
def telecharger(id_ressource: UUID, _moi: RelecteurActif, session: SessionBD) -> Response:
    ressource, attente = a_relire(session, id_ressource)
    pdf = pdf_soumis(session, attente)
    if pdf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF introuvable.")
    return reponse_pdf(pdf, ressource)


@routeur.post(
    "/ressources/{id_ressource}/decision",
    response_model=DecisionVue,
    summary="Valider, ou refuser avec un motif",
)
def decider(
    id_ressource: UUID,
    donnees: Decision,
    moi: RelecteurActif,
    session: SessionBD,
    courrier: Courrier,
) -> DecisionVue:
    ressource, _ = a_relire(session, id_ressource)
    try:
        decision = service.decider(session, ressource, moi, donnees.decision, donnees.motif)
    except ErreurConception as erreur:
        raise http(erreur) from None
    concepteur = service.auteur_de(session, ressource)
    session.commit()
    if concepteur is not None:
        courrier.envoyer(service.courriel_decision(concepteur, ressource, decision))
    return DecisionVue(
        id_ressource=ressource.id_ressource,
        statut=ressource.statut,
        decision=decision.decision,
        motif=decision.motif,
    )
