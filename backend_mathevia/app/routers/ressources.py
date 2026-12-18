"""Référentiel et catalogue des ressources (Sprint 6 : US-S6-02, T-S6-08, T-S6-09).

Routes publiques : un visiteur consulte le référentiel et les ressources `PUBLIC`. Une
session valide, si elle est présente, élargit le catalogue (ressources « avec compte » et
« abonnés », avec leur mention) ; elle n'est jamais exigée pour lister.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.dependances import SessionBD, UtilisateurFacultatif
from app.models import (
    DETAIL_PAR_TYPE,
    Cours,
    Cycle,
    Discipline,
    FicheMethode,
    Livre,
    NiveauScolaire,
    Notion,
    Quiz,
    Ressource,
    TypeRaisonnement,
    TypeRessource,
    Utilisateur,
)
from app.schemas.ressources import (
    CodeLibelle,
    CycleVue,
    DetailCours,
    DetailExercice,
    DetailFicheMethode,
    DetailLivre,
    DetailQuiz,
    NiveauVue,
    NotionVue,
    PageRessources,
    Referentiel,
    RessourceDetail,
    RessourceResume,
    TypeRaisonnementVue,
)
from app.services.acces import (
    EtatAbonnement,
    Mention,
    etat_abonnement,
    mention,
    verifier_droits_acces,
)
from app.services.catalogue import Filtres, rechercher, ressource_publiee
from app.services.copies import corrige_a_attendre

routeur = APIRouter(tags=["référentiel et catalogue"])

SOURCE_REFERENTIEL = (
    "Programmes officiels de mathématiques de l'Éducation nationale (cycles 2, 3, 4 et lycée) "
    "et programmes de Madagascar (4e et 2nde). "
    "Liste de notions provisoire, à faire vérifier par l'équipe pédagogique (T-S6-04)."
)
AUCUN_RESULTAT = "Aucune ressource ne correspond à votre recherche."
INTROUVABLE = "Ressource introuvable."

Code = Annotated[str | None, Query(max_length=60)]


# ---- référentiel


@routeur.get("/referentiel", response_model=Referentiel, summary="Référentiel pédagogique")
def lire_referentiel(session: SessionBD) -> Referentiel:
    """Cycles et niveaux, disciplines, notions et types de raisonnement : valeurs des filtres
    du catalogue et des formulaires de profil."""
    cycles = session.scalars(
        select(Cycle).options(selectinload(Cycle.niveaux)).order_by(Cycle.ordre)
    )
    notions = session.scalars(
        select(Notion)
        .options(selectinload(Notion.cycle), selectinload(Notion.discipline))
        .join(Cycle, Cycle.id_cycle == Notion.id_cycle)
        .order_by(Cycle.ordre, Notion.theme, Notion.libelle)
    )
    return Referentiel(
        source=SOURCE_REFERENTIEL,
        cycles=[CycleVue.model_validate(c) for c in cycles],
        disciplines=[
            CodeLibelle.model_validate(d)
            for d in session.scalars(select(Discipline).order_by(Discipline.libelle))
        ],
        notions=[
            NotionVue(
                code=n.code,
                libelle=n.libelle,
                theme=n.theme,
                cycle=n.cycle.code,
                discipline=n.discipline.code,
            )
            for n in notions
        ],
        types_raisonnement=[
            TypeRaisonnementVue.model_validate(t)
            for t in session.scalars(select(TypeRaisonnement).order_by(TypeRaisonnement.code))
        ],
    )


# ---- catalogue


def resume(
    ressource: Ressource,
    utilisateur: Utilisateur | None,
    abonnement: EtatAbonnement = EtatAbonnement.AUCUN,
) -> dict:
    return {
        "id_ressource": ressource.id_ressource,
        "type_ressource": ressource.type_ressource,
        "titre": ressource.titre,
        "resume": ressource.resume,
        "discipline": CodeLibelle.model_validate(ressource.discipline),
        "niveau": NiveauVue.model_validate(ressource.niveau),
        "cycle": CodeLibelle.model_validate(ressource.niveau.cycle),
        "notions": [CodeLibelle.model_validate(n) for n in ressource.notions],
        "acces": ressource.acces,
        "mention": mention(ressource.acces),
        "accessible": verifier_droits_acces(ressource.acces, utilisateur, abonnement).autorise,
        "date_publication": ressource.date_publication,
    }


def message_si_vide(session: Session, filtres: Filtres, utilisateur: Utilisateur | None) -> str:
    """Un visiteur ne voit que le public : on lui dit combien de ressources la connexion lui
    ouvrirait. Pas pour une recherche par mots : elle ne révèle rien des contenus réservés."""
    reservees = 0
    if utilisateur is None and not filtres.q:
        reservees, _ = rechercher(session, filtres, False, limite=1, decalage=0)
    if not reservees:
        return AUCUN_RESULTAT
    if reservees == 1:
        return "1 ressource correspond : connectez-vous pour la voir."
    return f"{reservees} ressources correspondent : connectez-vous pour les voir."


@routeur.get(
    "/ressources",
    response_model=PageRessources,
    summary="Catalogue : filtres et recherche plein texte",
)
def lister_ressources(
    session: SessionBD,
    utilisateur: UtilisateurFacultatif,
    q: Annotated[str | None, Query(max_length=200, description="Recherche plein texte")] = None,
    type_ressource: TypeRessource | None = None,
    niveau: NiveauScolaire | None = None,
    cycle: Code = None,
    notion: Code = None,
    discipline: Code = None,
    mention_acces: Annotated[Mention | None, Query(alias="mention")] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    decalage: Annotated[int, Query(ge=0)] = 0,
) -> PageRessources:
    """Visiteur : ressources `PUBLIC` seulement. Sans résultat : liste vide et message."""
    filtres = Filtres(q, type_ressource, niveau, cycle, notion, discipline, mention_acces)
    total, ressources = rechercher(session, filtres, utilisateur is None, limite, decalage)
    abonnement = etat_abonnement(session, utilisateur)
    return PageRessources(
        total=total,
        ressources=[RessourceResume(**resume(r, utilisateur, abonnement)) for r in ressources],
        message=message_si_vide(session, filtres, utilisateur) if total == 0 else None,
    )


def detail_du_type(session: Session, ressource: Ressource, utilisateur: Utilisateur | None):
    modele = DETAIL_PAR_TYPE[ressource.type_ressource]
    ligne = session.get(modele, ressource.id_ressource)
    if ligne is None:  # incohérence type / table de détail : la ressource reste lisible
        return None
    if isinstance(ligne, Livre):
        return DetailLivre(nombre_chapitres=ligne.nombre_chapitres, isbn=ligne.isbn)
    if isinstance(ligne, FicheMethode):
        return DetailFicheMethode(objectif=ligne.objectif, etapes=ligne.etapes)
    if isinstance(ligne, Quiz):
        return DetailQuiz(
            duree_minutes=ligne.duree_minutes, nombre_questions=ligne.nombre_questions
        )
    if isinstance(ligne, Cours):
        return DetailCours(contenu=ligne.contenu)
    attendre = ligne.corrige is not None and corrige_a_attendre(session, ressource, utilisateur)
    return DetailExercice(
        enonce=ligne.enonce,
        difficulte=ligne.difficulte,
        indication=ligne.indication,
        type_raisonnement=CodeLibelle.model_validate(ligne.type_raisonnement)
        if ligne.type_raisonnement
        else None,
        corrige=None if attendre else ligne.corrige,
        corrige_apres_copie=attendre,
    )


@routeur.get(
    "/ressources/{id_ressource}",
    response_model=RessourceDetail,
    summary="Consulter une ressource",
    responses={
        401: {"description": "Ressource réservée aux utilisateurs connectés."},
        403: {"description": "Compte non activé, ou ressource réservée aux abonnés."},
        404: {"description": "Ressource inconnue ou non publiée."},
    },
)
def consulter_ressource(
    id_ressource: UUID, session: SessionBD, utilisateur: UtilisateurFacultatif, reponse: Response
) -> RessourceDetail:
    """Une ressource non publiée répond 404, comme une ressource inconnue : on ne révèle
    pas les brouillons. Refus d'accès : 401 ou 403 avec un message clair (T-S6-07).

    Sprint 8 : une ressource non indexable porte `X-Robots-Tag: noindex`."""
    ressource = ressource_publiee(session, id_ressource)
    if ressource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=INTROUVABLE)
    abonnement = etat_abonnement(session, utilisateur)
    decision = verifier_droits_acces(ressource.acces, utilisateur, abonnement)
    if not decision.autorise:
        raise HTTPException(
            status_code=decision.statut_http,
            detail=decision.message,
            headers={"X-Code-Acces": decision.code.value},
        )
    if not ressource.indexable:
        reponse.headers["X-Robots-Tag"] = "noindex"
    return RessourceDetail(
        **resume(ressource, utilisateur, abonnement),
        indexable=ressource.indexable,
        licence=ressource.licence,
        source=ressource.source,
        detail=detail_du_type(session, ressource, utilisateur),
    )
