"""Progression et affectations de l'apprenant (Sprint 11, C22, ADR-20).

La progression est la même que celle que voit l'enseignant (une seule progression par
apprenant, C22) : dernière tentative terminée de chaque quiz, agrégée par notion.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependances import SessionBD, exiger_roles
from app.models import RoleUtilisateur, Utilisateur
from app.routers.groupes import vue_notion
from app.schemas.groupes import MonAffectation, NotionProgression
from app.services import groupes as service

routeur = APIRouter(tags=["progression"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


@routeur.get(
    "/progression", response_model=list[NotionProgression], summary="Ma progression par notion"
)
def ma_progression(moi: Apprenant, session: SessionBD) -> list[NotionProgression]:
    lignes = service.progression_par_notion(session, [moi.id_utilisateur])[moi.id_utilisateur]
    return [NotionProgression(**vue_notion(n)) for n in lignes]


@routeur.get(
    "/affectations", response_model=list[MonAffectation], summary="Travail donné par mes groupes"
)
def mes_affectations(moi: Apprenant, session: SessionBD) -> list[MonAffectation]:
    resultat = []
    for affectation, cible, groupe in service.affectations_de(session, moi):
        fait = moi.id_utilisateur in service.faits(
            session, affectation, [moi.id_utilisateur], cible
        )
        resultat.append(
            MonAffectation(
                id_affectation=affectation.id_affectation,
                groupe=groupe.nom,
                id_ressource=cible.id_ressource,
                id_parcours=cible.id_parcours,
                titre=cible.titre,
                type_ressource=cible.type_ressource,
                consigne=affectation.consigne,
                date_affectation=affectation.date_affectation,
                date_echeance=affectation.date_echeance,
                statut=service.statut_affectation(affectation, cible, fait),
            )
        )
    return resultat
