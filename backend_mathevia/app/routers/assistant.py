"""Assistant IA : routes prêtes, IA désactivée par défaut (ADR-11, plan B8).

Questions réservées à un apprenant connecté (Sprint 3 : 401 sans session, 403 autre rôle).

Encore à venir, quand l'IA sera intégrée :
- contrôle d'accès complet par VerificationDroitsAcces (offre, C56) ;
- refus pendant une évaluation (C60, C62, après S10) ; pendant une Battle, c'est fait (BT-05) ;
- décompte du quota par offre (C18, S13) ;
- enregistrement des questions, réponses et signalements (tables de la zone 2).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import parametres
from app.dependances import SessionBD, exiger_roles
from app.models import RoleUtilisateur, Utilisateur
from app.schemas.ia import QuestionAssistant, ReponseAssistant, Source, StatutAssistant
from app.services import battles
from app.services.ia import FournisseurIA, IADesactivee, MotifSignalement, creer_fournisseur

routeur = APIRouter(prefix="/assistant", tags=["assistant IA"])


def fournisseur_ia() -> FournisseurIA:
    """Dépendance remplaçable dans les tests (`app.dependency_overrides`)."""
    return creer_fournisseur(parametres.ia_fournisseur, parametres.environnement)


Fournisseur = Annotated[FournisseurIA, Depends(fournisseur_ia)]
Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT, actif=True))]


@routeur.get("/statut", response_model=StatutAssistant, summary="État de l'assistant IA")
def lire_statut(fournisseur: Fournisseur) -> StatutAssistant:
    return StatutAssistant(
        actif=fournisseur.actif,
        fournisseur=fournisseur.nom,
        quota_journalier=parametres.ia_quota_journalier,
        motifs_signalement=list(MotifSignalement),
        message=(
            "L'assistant IA est disponible."
            if fournisseur.actif
            else "L'assistant IA n'est pas encore disponible sur la plateforme."
        ),
    )


@routeur.post(
    "/questions",
    response_model=ReponseAssistant,
    summary="Poser une question à l'assistant IA",
    responses={
        401: {"description": "Connexion requise."},
        403: {"description": "Réservé aux apprenants au compte actif (C14, C8)."},
        409: {"description": "Battle en cours : pas d'aide de l'IA (BT-05)."},
        503: {"description": "Assistant IA non disponible (code IA_DESACTIVEE)."},
    },
)
def poser_question(
    donnees: QuestionAssistant, fournisseur: Fournisseur, apprenant: Apprenant, session: SessionBD
) -> ReponseAssistant:
    if battles.en_jeu(session, apprenant.id_utilisateur):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="L'assistant est coupé pendant une Battle : terminez-la d'abord.",
        )
    try:
        resultat = fournisseur.repondre(donnees.question, donnees.niveau)
    except IADesactivee as erreur:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "IA_DESACTIVEE", "message": str(erreur)},
        ) from erreur
    return ReponseAssistant(
        statut=resultat.statut,
        reponse=resultat.texte,
        sources=[Source(titre=s.titre, extrait=s.extrait) for s in resultat.sources],
    )
