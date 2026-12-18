"""Suivi d'un élève : mise en forme partagée, et exercices proposés à l'élève (EV-01)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.dependances import SessionBD, exiger_roles
from app.models import Groupe, ProfilApprenant, RoleUtilisateur, Utilisateur
from app.routers.groupes import vue_notion, vues_semaines
from app.schemas.criteres import SuiviCritereVue
from app.schemas.erreurs import ErreursEleveVue
from app.schemas.groupes import NotionProgression
from app.schemas.ressources import CodeLibelle
from app.schemas.suivi import (
    ResultatQuiz,
    SuggestionVue,
    SuiviEleve,
    TravailSuivi,
)
from app.services import criteres, erreurs, groupes, suivi_eleve
from app.services.acces import etat_abonnement

routeur = APIRouter(prefix="/entrainement", tags=["entraînement"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


def vue_travail_suivi(session: Session, travail: suivi_eleve.Travail) -> TravailSuivi:
    a, cible, classe, copie = travail.affectation, travail.cible, travail.groupe, travail.copie
    enseignant = session.get(Utilisateur, classe.id_enseignant)
    return TravailSuivi(
        id_affectation=a.id_affectation,
        titre=cible.titre,
        type_ressource=cible.type_ressource,
        classe=classe.nom,
        enseignant=f"{enseignant.prenom} {enseignant.nom}",
        consigne=a.consigne,
        date_affectation=a.date_affectation,
        date_echeance=a.date_echeance,
        statut=travail.statut,
        id_copie=copie and copie.id_copie,
        date_rendu=copie and copie.date_rendu,
        date_correction=copie and copie.date_correction,
        note=copie and copie.note,
        commentaire=copie and copie.commentaire,
    )


def champs_suivi(session: Session, eleve: Utilisateur, groupe: Groupe | None = None) -> dict:
    """`groupe` : vue de l'enseignant, limitée au travail de cette classe."""
    uid = eleve.id_utilisateur
    profil = session.get(ProfilApprenant, uid)
    bilan = groupes.bilans(session, [uid])[uid]
    notions = groupes.progression_par_notion(session, [uid])[uid]
    derniere, recentes = suivi_eleve.activite(session, uid)
    return {
        "id_apprenant": uid,
        "prenom": eleve.prenom,
        "nom": eleve.nom,
        "niveau": profil.niveau if profil else None,
        "quiz_termines": bilan.quiz_termines,
        "pourcentage": bilan.pourcentage,
        "derniere_activite": derniere,
        "activites_7_jours": recentes,
        "travaux": [
            vue_travail_suivi(session, t) for t in suivi_eleve.travaux(session, eleve, groupe)
        ],
        "resultats": [
            ResultatQuiz(titre=r.titre, date_fin=r.date_fin, pourcentage=r.pourcentage)
            for r in suivi_eleve.resultats_recents(session, uid, groupe and groupe.id_enseignant)
        ],
        "evolution": vues_semaines(session, [uid]),
        "notions": [NotionProgression(**vue_notion(n)) for n in notions],
        "a_renforcer": [n.code for n in suivi_eleve.a_renforcer(notions)],
        "criteres": [
            SuiviCritereVue.model_validate(c) for c in criteres.d_un_eleve(session, uid, groupe)
        ],
        "erreurs": ErreursEleveVue.model_validate(
            erreurs.d_un_eleve(session, uid, groupe and groupe.id_enseignant)
        ),
    }


def vue_suivi_classe(session: Session, eleve: Utilisateur, groupe: Groupe) -> SuiviEleve:
    return SuiviEleve(**champs_suivi(session, eleve, groupe))


def vues_suggestions(
    session: Session,
    apprenant: Utilisateur,
    notion: str | None = None,
    difficulte: int | None = None,
    limite: int = 6,
) -> list[SuggestionVue]:
    return [
        SuggestionVue(
            id_ressource=s.ressource.id_ressource,
            type_ressource=s.ressource.type_ressource,
            titre=s.ressource.titre,
            resume=s.ressource.resume,
            notions=[CodeLibelle.model_validate(n) for n in s.ressource.notions],
            difficulte=s.difficulte,
            raison=s.raison,
        )
        for s in suivi_eleve.suggestions(
            session, apprenant, etat_abonnement(session, apprenant), notion, difficulte, limite
        )
    ]


@routeur.get(
    "/suggestions",
    response_model=list[SuggestionVue],
    summary="Exercices et quiz adaptés à mon niveau et à mes résultats",
)
def proposer(
    moi: Apprenant,
    session: SessionBD,
    notion: Annotated[str | None, Query(max_length=60)] = None,
    difficulte: Annotated[int | None, Query(ge=1, le=5)] = None,
) -> list[SuggestionVue]:
    return vues_suggestions(session, moi, notion, difficulte, limite=12)
