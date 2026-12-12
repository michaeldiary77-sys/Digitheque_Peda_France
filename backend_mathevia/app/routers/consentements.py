"""Consentements RGPD et parental (Sprint 4 : S4-1 à S4-4, DS_02, DS_03, C1, C8, H4).

- L'utilisateur connecté consulte son historique, redonne ou retire son consentement RGPD.
  Le retrait ferme ses sessions : il ne peut plus rien faire d'autre que redonner son accord
  (ADR-13).
- L'apprenant de moins de 15 ans envoie (ou renvoie) la demande à son parent.
- Le parent n'a pas besoin de compte : il répond avec le lien reçu par e-mail (H4,
  `EMAIL_LIEN`). Le jeton circule dans le corps des requêtes, jamais dans l'adresse d'appel
  de l'API.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config import parametres
from app.dependances import Courrier, SessionBD, UtilisateurConnecte, exiger_roles
from app.models import RoleUtilisateur, StatutConsentementParental, Utilisateur
from app.schemas.comptes import (
    DecisionParentale,
    DecisionRGPD,
    DemandeParentale,
    DemandeParentaleEtat,
    DemandeVueParParent,
    EtatConsentements,
    LienParental,
)
from app.services.authentification import fermer_sessions
from app.services.comptes import accord_parental_requis, activer_apres_accord
from app.services.consentements import (
    consentement_rgpd_en_vigueur,
    courriel_au_parent,
    courriel_decision_parentale,
    courriel_retrait_rgpd,
    creer_demande_parentale,
    demande_par_jeton,
    demande_parentale_courante,
    enregistrer_decision_parentale,
    enregistrer_decision_rgpd,
    expiration_lien,
    historique_rgpd,
    lien_en_cours,
    limite_envois_atteinte,
)

routeur = APIRouter(prefix="/consentements", tags=["consentements"])

Apprenant = Annotated[Utilisateur, Depends(exiger_roles(RoleUtilisateur.APPRENANT))]

LIEN_PARENTAL_INVALIDE = (
    "Ce lien n'est plus valable : il a expiré, a déjà été utilisé ou a été remplacé par une "
    "nouvelle demande."
)


def etat_consentements(session: Session, utilisateur: Utilisateur) -> EtatConsentements:
    requis = accord_parental_requis(utilisateur)
    demande = demande_parentale_courante(session, utilisateur) if requis else None
    return EtatConsentements(
        consentement_rgpd=consentement_rgpd_en_vigueur(session, utilisateur),
        historique_rgpd=[
            DecisionRGPD(decision=d.decision, date_heure=d.date_heure)
            for d in historique_rgpd(session, utilisateur)
        ],
        consentement_parental_requis=requis,
        demande_parentale=None
        if demande is None
        else DemandeParentaleEtat(
            email_parent=demande.email_parent,
            statut=demande.statut,
            date_demande=demande.date_demande,
            date_decision=demande.date_decision,
            lien_valable_jusqu_au=expiration_lien(demande) if lien_en_cours(demande) else None,
        ),
    )


def preparer_demande_parentale(session: Session, apprenant: Utilisateur, email_parent: str) -> str:
    """Contrôles communs au profil et au renvoi, puis création de la demande (jeton en clair).

    L'appelant valide la transaction puis envoie l'e-mail.
    """
    if email_parent == apprenant.email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="L'adresse du parent doit être différente de la vôtre.",
        )
    if limite_envois_atteinte(session, apprenant):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"{parametres.consentement_parental_max_par_jour} demandes ont déjà été "
                "envoyées aujourd'hui. Réessayez demain."
            ),
        )
    return creer_demande_parentale(session, apprenant, email_parent)


# ---- consentement RGPD (S4-1, S4-3)


@routeur.get("", response_model=EtatConsentements, summary="Mes consentements et leur historique")
def lire(utilisateur: UtilisateurConnecte, session: SessionBD) -> EtatConsentements:
    return etat_consentements(session, utilisateur)


@routeur.post(
    "/rgpd",
    response_model=EtatConsentements,
    summary="Donner (ou redonner) mon consentement RGPD",
)
def donner(utilisateur: UtilisateurConnecte, session: SessionBD) -> EtatConsentements:
    """Sans effet si le consentement est déjà en vigueur : aucune ligne en double."""
    if not consentement_rgpd_en_vigueur(session, utilisateur):
        enregistrer_decision_rgpd(session, utilisateur, True)
        session.commit()
    return etat_consentements(session, utilisateur)


@routeur.post(
    "/rgpd/retrait",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer mon consentement RGPD",
)
def retirer(
    utilisateur: UtilisateurConnecte, session: SessionBD, reponse: Response, courrier: Courrier
) -> None:
    """Enregistre le retrait daté, ferme toutes les sessions du compte et notifie par e-mail.

    À la connexion suivante, l'étape `CONSENTEMENT_RGPD` est proposée ; toute autre route
    protégée répond 403 tant que l'accord n'est pas redonné.
    """
    if consentement_rgpd_en_vigueur(session, utilisateur):
        enregistrer_decision_rgpd(session, utilisateur, False)
    fermer_sessions(session, utilisateur)
    session.commit()
    reponse.delete_cookie(parametres.cookie_session, path="/")
    courrier.envoyer(courriel_retrait_rgpd(utilisateur))


# ---- consentement parental : côté apprenant (S4-2, S4-4)


@routeur.post(
    "/parental/demande",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=EtatConsentements,
    summary="Envoyer ou renvoyer la demande d'accord à un parent",
    responses={
        400: {"description": "Aucun accord parental n'est requis pour ce compte."},
        409: {"description": "L'accord parental est déjà donné."},
        429: {"description": "Trop de demandes envoyées en 24 h."},
    },
)
def demander_accord(
    donnees: DemandeParentale, apprenant: Apprenant, session: SessionBD, courrier: Courrier
) -> EtatConsentements:
    """Remplace la demande en cours (l'ancien lien cesse de fonctionner) et envoie un lien
    valable 7 jours. Possible aussi après un refus, par exemple vers l'autre parent."""
    if not accord_parental_requis(apprenant):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Aucun accord parental n'est requis : complétez d'abord votre profil.",
        )
    actuelle = demande_parentale_courante(session, apprenant)
    if actuelle is not None and actuelle.statut is StatutConsentementParental.CONFIRME:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="L'accord parental est déjà donné."
        )
    jeton = preparer_demande_parentale(session, apprenant, donnees.email_parent)
    session.commit()
    courrier.envoyer(courriel_au_parent(apprenant, donnees.email_parent, jeton))
    return etat_consentements(session, apprenant)


# ---- consentement parental : côté parent, par le lien e-mail (DS_03)


@routeur.post(
    "/parental/consulter",
    response_model=DemandeVueParParent,
    summary="Parent : voir la demande reçue par e-mail",
    responses={400: {"description": "Lien inconnu, expiré, utilisé ou remplacé."}},
)
def consulter(donnees: LienParental, session: SessionBD) -> DemandeVueParParent:
    demande = demande_par_jeton(session, donnees.jeton)
    if demande is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=LIEN_PARENTAL_INVALIDE)
    return DemandeVueParParent(
        prenom_enfant=demande.apprenant.prenom,
        nom_enfant=demande.apprenant.nom,
        date_demande=demande.date_demande,
        lien_valable_jusqu_au=expiration_lien(demande),
    )


@routeur.post(
    "/parental/decision",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Parent : accepter ou refuser",
    responses={400: {"description": "Lien inconnu, expiré, utilisé ou remplacé."}},
)
def decider(donnees: DecisionParentale, session: SessionBD, courrier: Courrier) -> None:
    """Accord : le compte de l'enfant devient ACTIF si son profil est complet. Refus : il
    reste EN_ATTENTE_ACTIVATION (dictionnaire v2). Dans les deux cas, la décision est datée,
    tracée dans le journal d'audit et l'enfant est prévenu par e-mail."""
    demande = demande_par_jeton(session, donnees.jeton)
    if demande is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=LIEN_PARENTAL_INVALIDE)
    confirme = donnees.decision == "CONFIRME"
    apprenant = demande.apprenant
    enregistrer_decision_parentale(session, demande, confirme)
    if confirme:
        activer_apres_accord(session, apprenant)
    session.commit()
    courrier.envoyer(courriel_decision_parentale(apprenant, confirme))
