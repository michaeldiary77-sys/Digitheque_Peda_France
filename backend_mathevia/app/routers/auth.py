"""Inscription (Sprint 2, DS_01). Connexion et déconnexion arrivent au Sprint 3."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.dependances import SessionBD
from app.models import RoleUtilisateur, Utilisateur
from app.schemas.comptes import EtatCompte, Inscription
from app.security import hacher_mot_de_passe
from app.services.comptes import trouver_par_email

routeur = APIRouter(prefix="/auth", tags=["authentification"])

COMPTE_EXISTANT = "Un compte existe déjà avec cette adresse e-mail."


@routeur.post(
    "/inscription",
    status_code=status.HTTP_201_CREATED,
    response_model=EtatCompte,
    summary="Créer un compte (5 champs, C63)",
    responses={409: {"description": "Adresse e-mail déjà utilisée (H3)."}},
)
def inscrire(donnees: Inscription, session: SessionBD) -> EtatCompte:
    """Crée le compte en EN_ATTENTE_ACTIVATION ; le profil du rôle reste à compléter (C64).

    Le consentement RGPD (C1) sera branché avant la création au Sprint 4.
    """
    if trouver_par_email(session, donnees.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=COMPTE_EXISTANT)

    utilisateur = Utilisateur(
        email=donnees.email,
        mot_de_passe_hash=hacher_mot_de_passe(donnees.mot_de_passe),
        nom=donnees.nom,
        prenom=donnees.prenom,
        role=RoleUtilisateur(donnees.role.value),
    )
    session.add(utilisateur)
    try:
        session.commit()
    except IntegrityError as erreur:  # deux inscriptions simultanées avec le même e-mail
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=COMPTE_EXISTANT
        ) from erreur

    session.refresh(utilisateur)
    return EtatCompte(
        id_utilisateur=utilisateur.id_utilisateur,
        email=utilisateur.email,
        nom=utilisateur.nom,
        prenom=utilisateur.prenom,
        role=utilisateur.role,
        statut_compte=utilisateur.statut_compte,
        profil_complet=False,
    )
