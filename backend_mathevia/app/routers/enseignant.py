"""Espace de l'enseignant : contenus pour ses classes et correction des copies (0019).

Réservé au rôle ENSEIGNANT_FORMATEUR, compte ACTIF. Un contenu ou une copie d'un autre
enseignant répond 404. Classes, invitations et affectations : `/groupes`.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.dependances import SessionBD
from app.models import (
    AppartenanceGroupe,
    Cours,
    Exercice,
    Quiz,
    Ressource,
    TypeRessource,
    Utilisateur,
)
from app.routers.famille import appliquer
from app.routers.groupes import Enseignant, mon_groupe
from app.routers.progression import reponse_image
from app.routers.suivi import vue_suivi_classe
from app.schemas.classe import (
    ContenuDetail,
    ContenuResume,
    CopieDetail,
    CopieRecue,
    CorrectionCopie,
    SaisieContenu,
)
from app.schemas.quiz import Ordre, QuestionConception, SaisieQuestion
from app.schemas.ressources import CodeLibelle, NiveauVue
from app.schemas.suivi import SuiviEleve
from app.services import contenus_classe as contenus
from app.services import copies, groupes, pages_copie, quiz
from app.services.copies import LigneCopie

routeur = APIRouter(prefix="/enseignant", tags=["enseignant"])


# ---- contenus


def champs_resume(session: Session, ressource: Ressource) -> dict:
    est_quiz = ressource.type_ressource is TypeRessource.QUIZ
    return {
        "id_ressource": ressource.id_ressource,
        "type_ressource": ressource.type_ressource,
        "titre": ressource.titre,
        "resume": ressource.resume,
        "niveau": NiveauVue.model_validate(ressource.niveau),
        "notions": [CodeLibelle.model_validate(n) for n in ressource.notions],
        "date_creation": ressource.date_creation,
        "nombre_questions": len(quiz.questions(session, ressource)) if est_quiz else None,
        "classes": contenus.classes(session, ressource),
    }


def vue(session: Session, ressource: Ressource) -> ContenuDetail:
    ident = ressource.id_ressource
    cours = session.get(Cours, ident)
    exercice = session.get(Exercice, ident)
    detail_quiz = session.get(Quiz, ident)
    return ContenuDetail(
        **champs_resume(session, ressource),
        texte=cours.contenu if cours else exercice.enonce if exercice else None,
        indication=exercice.indication if exercice else None,
        corrige=exercice.corrige if exercice else None,
        duree_minutes=detail_quiz.duree_minutes if detail_quiz else None,
        questions=[
            QuestionConception.model_validate(q) for q in quiz.questions(session, ressource)
        ],
        questions_modifiables=contenus.questions_modifiables(session, ressource),
    )


@routeur.get("/contenus", response_model=list[ContenuResume], summary="Mes contenus de classe")
def lister(moi: Enseignant, session: SessionBD) -> list[ContenuResume]:
    return [ContenuResume(**champs_resume(session, r)) for r in contenus.mes_contenus(session, moi)]


@routeur.post(
    "/contenus",
    response_model=ContenuDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un cours, un exercice ou un quiz pour mes classes",
)
def creer(donnees: SaisieContenu, moi: Enseignant, session: SessionBD) -> ContenuDetail:
    return vue(session, appliquer(session, contenus.creer, moi, donnees))


@routeur.get("/contenus/{id_ressource}", response_model=ContenuDetail, summary="Lire un contenu")
def lire(id_ressource: UUID, moi: Enseignant, session: SessionBD) -> ContenuDetail:
    return vue(session, appliquer(session, contenus.mon_contenu, id_ressource, moi))


@routeur.put("/contenus/{id_ressource}", response_model=ContenuDetail, summary="Modifier")
def modifier(
    id_ressource: UUID, donnees: SaisieContenu, moi: Enseignant, session: SessionBD
) -> ContenuDetail:
    ressource = appliquer(session, contenus.mon_contenu, id_ressource, moi)
    appliquer(session, contenus.modifier, ressource, donnees)
    return vue(session, ressource)


@routeur.delete(
    "/contenus/{id_ressource}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un contenu qui n'est donné à aucune classe",
)
def supprimer(id_ressource: UUID, moi: Enseignant, session: SessionBD) -> Response:
    ressource = appliquer(session, contenus.mon_contenu, id_ressource, moi)
    appliquer(session, contenus.supprimer, ressource)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- questions d'un quiz


def changer_questions(session: Session, id_ressource: UUID, moi: Utilisateur, action):
    def executer(session: Session) -> Ressource:
        ressource = contenus.quiz_modifiable(session, id_ressource, moi)
        action(ressource)
        return ressource

    return vue(session, appliquer(session, executer))


@routeur.post(
    "/contenus/{id_ressource}/questions",
    response_model=ContenuDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une question (QCM ou numérique) au quiz",
)
def ajouter_question(
    id_ressource: UUID, donnees: SaisieQuestion, moi: Enseignant, session: SessionBD
) -> ContenuDetail:
    def action(ressource: Ressource) -> None:
        contenus.verifier_question(donnees)
        quiz.ajouter_question(session, ressource, donnees)

    return changer_questions(session, id_ressource, moi, action)


@routeur.put(
    "/contenus/{id_ressource}/questions/{id_question}",
    response_model=ContenuDetail,
    summary="Modifier une question",
)
def modifier_question(
    id_ressource: UUID,
    id_question: UUID,
    donnees: SaisieQuestion,
    moi: Enseignant,
    session: SessionBD,
) -> ContenuDetail:
    def action(ressource: Ressource) -> None:
        contenus.verifier_question(donnees)
        quiz.modifier_question(session, ressource, id_question, donnees)

    return changer_questions(session, id_ressource, moi, action)


@routeur.delete(
    "/contenus/{id_ressource}/questions/{id_question}",
    response_model=ContenuDetail,
    summary="Supprimer une question",
)
def supprimer_question(
    id_ressource: UUID, id_question: UUID, moi: Enseignant, session: SessionBD
) -> ContenuDetail:
    return changer_questions(
        session, id_ressource, moi, lambda r: quiz.supprimer_question(session, r, id_question)
    )


@routeur.put(
    "/contenus/{id_ressource}/ordre", response_model=ContenuDetail, summary="Réordonner le quiz"
)
def reordonner(
    id_ressource: UUID, donnees: Ordre, moi: Enseignant, session: SessionBD
) -> ContenuDetail:
    return changer_questions(
        session, id_ressource, moi, lambda r: quiz.reordonner(session, r, donnees.questions)
    )


# ---- copies


def champs_copie(ligne: LigneCopie) -> dict:
    copie, affectation, groupe, ressource, eleve = ligne
    return {
        "id_copie": copie.id_copie,
        "classe": groupe.nom,
        "titre": ressource.titre,
        "prenom": eleve.prenom,
        "nom": eleve.nom,
        "date_rendu": copie.date_rendu,
        "en_retard": copies.en_retard(copie, affectation),
        "note": copie.note,
        "date_correction": copie.date_correction,
    }


def vue_copie(session: Session, ligne: LigneCopie) -> CopieDetail:
    copie, ressource = ligne[0], ligne[3]
    exercice = session.get(Exercice, ressource.id_ressource)
    return CopieDetail(
        **champs_copie(ligne),
        enonce=exercice.enonce,
        pages=pages_copie.identifiants(session, copie.id_affectation, copie.id_apprenant),
        corrige=exercice.corrige,
        texte=copie.texte,
        commentaire=copie.commentaire,
        raisonnement=copie.raisonnement,
        redaction=copie.redaction,
        calculs=copie.calculs,
    )


@routeur.get(
    "/copies", response_model=list[CopieRecue], summary="Copies reçues, à corriger d'abord"
)
def lister_copies(moi: Enseignant, session: SessionBD) -> list[CopieRecue]:
    return [CopieRecue(**champs_copie(ligne)) for ligne in copies.copies_recues(session, moi)]


@routeur.get("/copies/{id_copie}", response_model=CopieDetail, summary="Lire une copie")
def lire_copie(id_copie: UUID, moi: Enseignant, session: SessionBD) -> CopieDetail:
    return vue_copie(session, appliquer(session, copies.copie_recue, moi, id_copie))


@routeur.get(
    "/copies/{id_copie}/pages/{id_page}",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}},
    summary="Voir une page photographiée d'une copie reçue",
)
def voir_page(id_copie: UUID, id_page: UUID, moi: Enseignant, session: SessionBD) -> Response:
    copie = appliquer(session, copies.copie_recue, moi, id_copie)[0]
    image = appliquer(
        session, pages_copie.image_de, copie.id_affectation, copie.id_apprenant, id_page
    )
    return reponse_image(image)


@routeur.put(
    "/copies/{id_copie}/correction",
    response_model=CopieDetail,
    summary="Corriger une copie (note sur 20, commentaire, appréciation par critère)",
)
def corriger_copie(
    id_copie: UUID, donnees: CorrectionCopie, moi: Enseignant, session: SessionBD
) -> CopieDetail:
    ligne = appliquer(session, copies.copie_recue, moi, id_copie)
    copies.corriger(ligne[0], donnees)
    session.commit()
    return vue_copie(session, ligne)


# ---- suivi individuel (EN-07)


@routeur.get(
    "/classes/{id_groupe}/eleves/{id_apprenant}",
    response_model=SuiviEleve,
    summary="Suivi d'un élève de ma classe",
)
def suivre_eleve(
    id_groupe: UUID, id_apprenant: UUID, moi: Enseignant, session: SessionBD
) -> SuiviEleve:
    groupe = mon_groupe(session, id_groupe, moi)
    if session.get(AppartenanceGroupe, (groupe.id_groupe, id_apprenant)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cet élève n'est pas dans la classe.")
    eleve = session.get(Utilisateur, id_apprenant)
    if not groupes.donnees_visibles(session, eleve):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Les données de cet élève ne sont pas disponibles."
        )
    return vue_suivi_classe(session, eleve, groupe)
