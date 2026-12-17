"""Parent et liens vérifiés (Sprint 12, T-S12-05, T-S12-06, C19, ADR-21).

- `/parent` (PARENT actif) : déclarer un enfant, voir ses liens, consulter la
  progression d'un enfant (403 sans lien vérifié) et accepter son tuteur avant 15 ans.
- `/liens` (APPRENANT actif) : confirmer ou refuser un parent (15 ans ou plus) ou un tuteur.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import (
    LienParentEnfant,
    Orientation,
    RattachementTuteurApprenant,
    RoleUtilisateur,
    StatutLien,
    Utilisateur,
)
from app.routers.groupes import http, vue_notion
from app.schemas.encadrement import (
    ApprenantSuivi,
    EnfantVue,
    LienVue,
    MesLiens,
    NouvelEnfant,
    ProgressionEnfant,
)
from app.schemas.groupes import EtatAffectation, NotionProgression
from app.schemas.suivi import EnfantTableau, SuiviEnfant
from app.services import groupes as groupes_service
from app.services import liens as service
from app.services import suivi_eleve
from app.services.comptes import trouver_par_email
from app.services.conception import ErreurConception
from app.services.groupes import StatutAffectation

routeur_parent = APIRouter(prefix="/parent", tags=["parent"])
routeur_liens = APIRouter(prefix="/liens", tags=["liens"])

Parent = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.PARENT, actif=True))]
Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


def appliquer(session: Session, action, *args):
    try:
        resultat = action(session, *args)
    except ErreurConception as erreur:
        session.rollback()
        raise http(erreur) from None
    session.commit()
    return resultat


def vues_enfants(session: Session, parent: Utilisateur) -> list[EnfantVue]:
    vues = []
    for lien in service.liens_du_parent(session, parent):
        enfant = session.get(Utilisateur, lien.id_enfant)
        vues.append(
            EnfantVue(
                id_lien=lien.id_lien_parent_enfant,
                id_enfant=enfant.id_utilisateur,
                prenom=enfant.prenom,
                nom=enfant.nom,
                lien_parente=lien.lien_parente,
                statut=lien.statut,
                moyen_verification=lien.moyen_verification,
                date_verification=lien.date_verification,
            )
        )
    session.commit()  # vérifications faites à la lecture
    return vues


def progression_de(session: Session, apprenant: Utilisateur) -> ProgressionEnfant:
    """Même calcul que pour l'apprenant et l'enseignant (C22)."""
    uid = apprenant.id_utilisateur
    bilan = groupes_service.bilans(session, [uid])[uid]
    notions = groupes_service.progression_par_notion(session, [uid])[uid]
    affectations = []
    for affectation, cible, _ in groupes_service.affectations_de(session, apprenant):
        fait = uid in groupes_service.faits(session, affectation, [uid], cible)
        affectations.append(
            EtatAffectation(
                id_affectation=affectation.id_affectation,
                titre=cible.titre,
                statut=groupes_service.statut_affectation(affectation, cible, fait),
            )
        )
    return ProgressionEnfant(
        id_enfant=uid,
        prenom=apprenant.prenom,
        quiz_termines=bilan.quiz_termines,
        pourcentage=bilan.pourcentage,
        notions=[NotionProgression(**vue_notion(n)) for n in notions],
        affectations=affectations,
    )


# ---- parent


@routeur_parent.get("/enfants", response_model=list[EnfantVue], summary="Mes enfants déclarés")
def mes_enfants(moi: Parent, session: SessionBD) -> list[EnfantVue]:
    return vues_enfants(session, moi)


@routeur_parent.post(
    "/enfants",
    response_model=list[EnfantVue],
    status_code=status.HTTP_201_CREATED,
    summary="Déclarer un enfant (lien EN_ATTENTE jusqu'à sa vérification)",
)
def declarer(donnees: NouvelEnfant, moi: Parent, session: SessionBD) -> list[EnfantVue]:
    enfant = trouver_par_email(session, donnees.email)
    if enfant is None or enfant.role is not RoleUtilisateur.APPRENANT:
        raise http(ErreurConception("Aucun apprenant inscrit avec cette adresse.", 404))
    appliquer(session, service.ajouter_enfant, moi, enfant, donnees.lien_parente)
    return vues_enfants(session, moi)


@routeur_parent.get(
    "/enfants/{id_enfant}/progression",
    response_model=ProgressionEnfant,
    summary="Progression d'un enfant (lien vérifié, C19)",
)
def progression_enfant(id_enfant: UUID, moi: Parent, session: SessionBD) -> ProgressionEnfant:
    appliquer(session, service.lien_verifie, moi, id_enfant)
    return progression_de(session, session.get(Utilisateur, id_enfant))


def carte(session: Session, enfant: EnfantVue) -> EnfantTableau:
    if enfant.statut is not StatutLien.VERIFIE:
        return EnfantTableau(**enfant.model_dump())
    apprenant = session.get(Utilisateur, enfant.id_enfant)
    uid = apprenant.id_utilisateur
    travaux = suivi_eleve.travaux(session, apprenant)
    a_faire = [t for t in travaux if t.statut is StatutAffectation.A_FAIRE]
    echeances = [t.affectation.date_echeance for t in a_faire if t.affectation.date_echeance]
    notes = [t for t in travaux if t.copie is not None and t.copie.note is not None]
    derniere = max(notes, key=lambda t: t.copie.date_correction, default=None)
    notions = groupes_service.progression_par_notion(session, [uid])[uid]
    return EnfantTableau(
        **enfant.model_dump(),
        a_faire=len(a_faire),
        en_retard=sum(t.statut is StatutAffectation.EN_RETARD for t in travaux),
        prochaine_echeance=min(echeances, default=None),
        pourcentage=groupes_service.bilans(session, [uid])[uid].pourcentage,
        activites_7_jours=suivi_eleve.activite(session, uid)[1],
        derniere_note=derniere.copie.note if derniere else None,
        derniere_note_titre=derniere.cible.titre if derniere else None,
        a_renforcer=[n.libelle for n in suivi_eleve.a_renforcer(notions)[:3]],
        tuteurs_en_attente=session.scalar(
            select(func.count())
            .select_from(RattachementTuteurApprenant)
            .where(
                RattachementTuteurApprenant.id_apprenant == uid,
                RattachementTuteurApprenant.statut == StatutLien.EN_ATTENTE,
            )
        ),
    )


@routeur_parent.get(
    "/tableau-de-bord",
    response_model=list[EnfantTableau],
    summary="Accueil du parent : l'essentiel de chaque enfant en un appel",
)
def tableau_de_bord(moi: Parent, session: SessionBD) -> list[EnfantTableau]:
    return [carte(session, enfant) for enfant in vues_enfants(session, moi)]


@routeur_parent.delete(
    "/enfants/{id_enfant}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un enfant de mon espace",
)
def retirer(id_enfant: UUID, moi: Parent, session: SessionBD) -> Response:
    appliquer(session, service.retirer_enfant, moi, id_enfant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur_parent.get(
    "/enfants/{id_enfant}/suivi",
    response_model=SuiviEnfant,
    summary="Suivi complet d'un enfant (lien vérifié) : travail, notes, notions, conseils",
)
def suivi_enfant(id_enfant: UUID, moi: Parent, session: SessionBD) -> SuiviEnfant:
    # Import local : `suivi` et `tuteur` utilisent eux-mêmes des fonctions de ce module.
    from app.routers.suivi import champs_suivi, vues_suggestions
    from app.routers.tuteur import vue_orientation

    appliquer(session, service.lien_verifie, moi, id_enfant)
    enfant = session.get(Utilisateur, id_enfant)
    conseils = session.scalars(
        select(Orientation)
        .where(Orientation.id_apprenant == id_enfant)
        .order_by(Orientation.date_orientation.desc())
        .limit(5)
    )
    return SuiviEnfant(
        **champs_suivi(session, enfant),
        conseils=[vue_orientation(session, o) for o in conseils],
        suggestions=vues_suggestions(session, enfant, limite=3),
    )


@routeur_parent.get(
    "/enfants/{id_enfant}/tuteurs",
    response_model=list[ApprenantSuivi],
    summary="Tuteurs qui demandent à suivre l'enfant",
)
def tuteurs_de_l_enfant(id_enfant: UUID, moi: Parent, session: SessionBD) -> list[ApprenantSuivi]:
    appliquer(session, service.lien_verifie, moi, id_enfant)
    lignes = session.execute(
        select(RattachementTuteurApprenant, Utilisateur)
        .join(Utilisateur, Utilisateur.id_utilisateur == RattachementTuteurApprenant.id_tuteur)
        .where(RattachementTuteurApprenant.id_apprenant == id_enfant)
        .order_by(RattachementTuteurApprenant.date_rattachement)
    ).all()
    return [
        ApprenantSuivi(
            id_rattachement=r.id_rattachement,
            id_apprenant=r.id_apprenant,
            prenom=tuteur.prenom,
            nom=tuteur.nom,
            statut=r.statut,
        )
        for r, tuteur in lignes
    ]


@routeur_parent.post(
    "/tuteurs/{id_rattachement}/acceptation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Accepter le tuteur d'un enfant de moins de 15 ans",
)
def accepter_tuteur(id_rattachement: UUID, moi: Parent, session: SessionBD) -> Response:
    appliquer(session, service.accepter_tuteur, moi, id_rattachement, True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur_parent.post(
    "/tuteurs/{id_rattachement}/refus",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Refuser le tuteur d'un enfant",
)
def refuser_tuteur(id_rattachement: UUID, moi: Parent, session: SessionBD) -> Response:
    appliquer(session, service.refuser_tuteur, moi, id_rattachement, True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- apprenant


@routeur_liens.get("", response_model=MesLiens, summary="Parents et tuteurs qui me suivent")
def mes_liens(moi: Apprenant, session: SessionBD) -> MesLiens:
    parents = session.execute(
        select(LienParentEnfant, Utilisateur)
        .join(Utilisateur, Utilisateur.id_utilisateur == LienParentEnfant.id_parent)
        .where(LienParentEnfant.id_enfant == moi.id_utilisateur)
        .order_by(LienParentEnfant.date_lien)
    ).all()
    tuteurs = session.execute(
        select(RattachementTuteurApprenant, Utilisateur)
        .join(Utilisateur, Utilisateur.id_utilisateur == RattachementTuteurApprenant.id_tuteur)
        .where(RattachementTuteurApprenant.id_apprenant == moi.id_utilisateur)
        .order_by(RattachementTuteurApprenant.date_rattachement)
    ).all()
    return MesLiens(
        parents=[
            LienVue(
                id=lien.id_lien_parent_enfant,
                prenom=p.prenom,
                nom=p.nom,
                statut=lien.statut,
                date_verification=lien.date_verification,
            )
            for lien, p in parents
        ],
        tuteurs=[
            LienVue(
                id=r.id_rattachement,
                prenom=t.prenom,
                nom=t.nom,
                statut=r.statut,
                date_verification=r.date_verification,
            )
            for r, t in tuteurs
        ],
    )


@routeur_liens.post(
    "/parents/{id_lien}/confirmation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirmer mon parent (15 ans ou plus)",
)
def confirmer_parent(id_lien: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.confirmer_parent, moi, id_lien)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur_liens.post(
    "/parents/{id_lien}/refus", status_code=status.HTTP_204_NO_CONTENT, summary="Refuser"
)
def refuser_parent(id_lien: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.refuser_parent, moi, id_lien)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur_liens.post(
    "/tuteurs/{id_rattachement}/acceptation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Accepter un tuteur (15 ans ou plus)",
)
def accepter(id_rattachement: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.accepter_tuteur, moi, id_rattachement)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur_liens.post(
    "/tuteurs/{id_rattachement}/refus", status_code=status.HTTP_204_NO_CONTENT, summary="Refuser"
)
def refuser(id_rattachement: UUID, moi: Apprenant, session: SessionBD) -> Response:
    appliquer(session, service.refuser_tuteur, moi, id_rattachement)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
