"""Inscription (S2, DS_01), connexion, déconnexion et mot de passe oublié (S3, DS_04, DS_06).

Session : cookie HttpOnly (ADR-12). Le jeton n'apparaît jamais dans le corps des réponses.
Messages identiques quand l'e-mail ou le mot de passe est faux, et quand une adresse de
réinitialisation existe ou non : on ne révèle pas quels comptes existent (C72).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError

from app.config import parametres
from app.dependances import Courrier, SessionBD
from app.models import RoleUtilisateur, StatutCompte, TypeEvenementAudit, Utilisateur
from app.schemas.comptes import (
    CodeEmailEnvoye,
    ConfirmationCodeEmail,
    Connexion,
    DemandeCodeEmail,
    DemandeReinitialisation,
    EmailVerifie,
    EtatCompte,
    Inscription,
    Reinitialisation,
)
from app.security import hacher_mot_de_passe
from app.services.authentification import (
    echecs_recents,
    fermer_sessions,
    journaliser,
    journaliser_echec,
    maintenant,
    ouvrir_session,
    session_valide,
    verifier_identifiants,
)
from app.services.comptes import etat_du_compte, trouver_par_email
from app.services.consentements import enregistrer_decision_rgpd, enregistrer_refus_anonyme
from app.services.courriel import Courriel
from app.services.verification_email import (
    DUREE_CODE,
    INSCRIPTION,
    MOT_DE_PASSE,
    CodePerime,
    TropDeDemandes,
    confirmer_code,
    consommer_jeton,
    demander_code,
    utiliser_code,
)

routeur = APIRouter(prefix="/auth", tags=["authentification"])

COMPTE_EXISTANT = "Un compte existe déjà avec cette adresse e-mail."
ACCORD_RGPD_REQUIS = (
    "Votre accord sur le traitement de vos données est nécessaire pour créer un compte. "
    "Aucune donnée n'a été enregistrée."
)
IDENTIFIANTS_REFUSES = "E-mail ou mot de passe incorrect."
EMAIL_NON_VERIFIE = (
    "Adresse e-mail non vérifiée, ou vérification expirée : demandez un nouveau code."
)
CODE_REFUSE = (
    "Code incorrect. Recopiez les 6 chiffres du dernier e-mail reçu, ou demandez un nouveau code."
)
CODE_PERIME = (
    "Ce code n'est plus valable (15 minutes ou 5 essais au plus). Demandez un nouveau code "
    "avec « Renvoyer le code »."
)
COURRIEL_INDISPONIBLE = (
    "L'envoi d'e-mails n'est pas encore disponible : l'inscription est momentanément fermée."
)
REINITIALISATION_INDISPONIBLE = (
    "L'envoi d'e-mails est momentanément indisponible : réessayez plus tard."
)


def poser_cookie(reponse: Response, jeton: str) -> None:
    reponse.set_cookie(
        parametres.cookie_session,
        jeton,
        max_age=parametres.session_duree_heures * 3600,
        httponly=True,  # C68 : jamais lisible par JavaScript
        secure=parametres.environnement == "production",
        samesite="lax",
        path="/",
    )


# ---- vérification de l'adresse e-mail (avant l'inscription)


def creer_code(session: SessionBD, email: str, usage: str) -> str:
    """Code à envoyer ; 429 avec le délai d'attente si trop de codes ont été demandés."""
    try:
        return demander_code(session, email, usage)
    except TropDeDemandes as refus:
        if refus.code == "CODE_RECENT":
            detail = (
                "Un code vient d'être envoyé à cette adresse : utilisez-le, ou patientez "
                f"{refus.secondes} s avant d'en demander un autre."
            )
        else:
            minutes = -(-refus.secondes // 60)  # arrondi au-dessus
            detail = (
                "Trop de codes demandés pour cette adresse (5 par heure) : réessayez dans "
                f"{minutes} min, ou utilisez le dernier code reçu s'il a moins de 15 min."
            )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(refus.secondes), "X-Code-Refus": refus.code},
        ) from refus


@routeur.post(
    "/verification-email",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=CodeEmailEnvoye,
    summary="Recevoir un code à 6 chiffres pour prouver son adresse e-mail",
    responses={
        429: {"description": "Code demandé il y a moins d'une minute, ou 5 fois dans l'heure."},
        503: {"description": "Envoi d'e-mails non configuré ou prestataire indisponible."},
    },
)
def demander_code_email(
    donnees: DemandeCodeEmail, session: SessionBD, courrier: Courrier
) -> CodeEmailEnvoye:
    """Le code vaut 15 minutes. La réponse est
    la même que l'adresse ait déjà un compte ou non (C72)."""
    if not getattr(courrier, "actif", True):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=COURRIEL_INDISPONIBLE
        )
    code = creer_code(session, donnees.email, INSCRIPTION)
    minutes = int(DUREE_CODE.total_seconds() // 60)
    courrier.envoyer(
        Courriel(
            destinataire=donnees.email,
            sujet=f"{code} : votre code de vérification {parametres.nom_application}",
            corps=(
                f"Bonjour,\n\nVotre code de vérification est : {code}\n\n"
                f"Il est valable {minutes} minutes. Saisissez-le sur la page d'inscription "
                f"pour continuer.\n\nSi vous n'avez rien demandé, ignorez ce message : "
                f"aucun compte ne sera créé.\n"
            ),
        )
    )
    session.commit()  # après l'envoi : un échec d'envoi n'enregistre pas de code
    return CodeEmailEnvoye(
        message="Un code de vérification a été envoyé à cette adresse.",
        validite_minutes=minutes,
    )


@routeur.post(
    "/verification-email/confirmer",
    response_model=EmailVerifie,
    summary="Confirmer le code reçu : donne le jeton qui autorise l'inscription",
    responses={400: {"description": "Code faux, expiré ou trop d'essais (5 au plus)."}},
)
def confirmer_code_email(donnees: ConfirmationCodeEmail, session: SessionBD) -> EmailVerifie:
    try:
        resultat = confirmer_code(session, donnees.email, donnees.code)
    except CodePerime as erreur:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=CODE_PERIME) from erreur
    session.commit()  # un essai faux est décompté même en cas de refus
    if resultat is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=CODE_REFUSE)
    jeton, expiration = resultat
    return EmailVerifie(
        email=donnees.email, jeton_verification_email=jeton, date_expiration=expiration
    )


# ---- inscription (Sprint 2)


@routeur.post(
    "/inscription",
    status_code=status.HTTP_201_CREATED,
    response_model=EtatCompte,
    summary="Créer un compte (5 champs, C63)",
    responses={
        400: {
            "description": "Consentement RGPD refusé : refus anonyme, aucun compte (H27) ; "
            "ou adresse e-mail non vérifiée."
        },
        409: {"description": "Adresse e-mail déjà utilisée (H3)."},
    },
)
def inscrire(donnees: Inscription, reponse: Response, session: SessionBD) -> EtatCompte:
    """Crée le compte en EN_ATTENTE_ACTIVATION ; le profil du rôle reste à compléter (C64).

    C1, DS_02 : sans accord RGPD, seul un refus anonyme et daté est enregistré. Avec accord,
    le compte et l'acceptation datée sont enregistrés dans la même transaction.

    La session est ouverte aussitôt (même cookie que la connexion) : l'utilisateur passe
    directement au formulaire de profil de son rôle.
    """
    if not donnees.consentement_rgpd:
        enregistrer_refus_anonyme(session)
        session.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=ACCORD_RGPD_REQUIS)

    if trouver_par_email(session, donnees.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=COMPTE_EXISTANT)

    # L'adresse doit avoir été prouvée par le code reçu ; le jeton ne sert qu'une fois,
    # dans la même transaction que la création du compte.
    if parametres.verification_email_obligatoire and not (
        donnees.jeton_verification_email
        and consommer_jeton(session, donnees.email, donnees.jeton_verification_email)
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=EMAIL_NON_VERIFIE)

    utilisateur = Utilisateur(
        email=donnees.email,
        mot_de_passe_hash=hacher_mot_de_passe(donnees.mot_de_passe),
        nom=donnees.nom,
        prenom=donnees.prenom,
        role=RoleUtilisateur(donnees.role.value),
    )
    session.add(utilisateur)
    try:
        session.flush()
        enregistrer_decision_rgpd(session, utilisateur, True)
        jeton = ouvrir_session(session, utilisateur)
        session.commit()
    except IntegrityError as erreur:  # deux inscriptions simultanées avec le même e-mail
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=COMPTE_EXISTANT
        ) from erreur

    session.refresh(utilisateur)
    poser_cookie(reponse, jeton)
    return etat_du_compte(session, utilisateur)


# ---- connexion et déconnexion (Sprint 3)


@routeur.post(
    "/connexion",
    response_model=EtatCompte,
    summary="Se connecter (DS_04)",
    responses={
        401: {"description": "Identifiants refusés (message identique dans tous les cas)."},
        403: {"description": "Compte suspendu (C70) : aucune session ouverte."},
        429: {"description": "Trop d'échecs sur ce compte en 15 minutes (Sprint 16)."},
    },
)
def connecter(donnees: Connexion, reponse: Response, session: SessionBD) -> EtatCompte:
    """Ouvre une session de 12 h et pose le cookie HttpOnly.

    La réponse indique le rôle, le statut du compte et l'étape suivante : compléter le
    profil, attendre l'accord parental, ou entrer dans l'espace du rôle (DS_04).
    """
    # Sprint 16 (ADR-25) : verrou par compte, même avec le bon mot de passe, contre les
    # essais répartis sur plusieurs adresses IP.
    if echecs_recents(session, donnees.email) >= parametres.connexion_max_echecs:
        journaliser_echec(session, donnees.email, "CONNEXION_BLOQUEE")
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop de tentatives sur ce compte : réessayez dans 15 minutes.",
            headers={"Retry-After": "900"},
        )
    utilisateur = verifier_identifiants(session, donnees.email, donnees.mot_de_passe)
    if utilisateur is None:
        journaliser_echec(session, donnees.email)
        session.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=IDENTIFIANTS_REFUSES)

    if utilisateur.statut_compte is StatutCompte.SUSPENDU:  # C70, Q-14
        journaliser_echec(session, donnees.email, "CONNEXION_REFUSEE_COMPTE_SUSPENDU")
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce compte est suspendu. Contactez l'administrateur.",
        )

    jeton = ouvrir_session(session, utilisateur)
    session.commit()
    poser_cookie(reponse, jeton)
    return etat_du_compte(session, utilisateur)


@routeur.post(
    "/deconnexion",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Se déconnecter (US-INS-11)",
)
def deconnecter(
    reponse: Response,
    session: SessionBD,
    jeton: Annotated[
        str | None, Cookie(alias=parametres.cookie_session, include_in_schema=False)
    ] = None,
) -> None:
    """Ferme la session courante. Sans session valide, la demande est sans effet (neutre)."""
    if jeton:
        ouverte = session_valide(session, jeton)
        if ouverte is not None:
            ouverte.date_fermeture = max(maintenant(), ouverte.date_ouverture)
            session.commit()
    reponse.delete_cookie(parametres.cookie_session, path="/")


# ---- mot de passe oublié (Sprint 3, C3, C72, US-INS-12)


@routeur.post(
    "/mot-de-passe/demande",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=CodeEmailEnvoye,
    summary="Recevoir un code à 6 chiffres pour changer un mot de passe oublié",
    responses={
        429: {"description": "Code demandé il y a moins d'une minute, ou 5 fois dans l'heure."},
        503: {"description": "Envoi d'e-mails non configuré ou prestataire indisponible."},
    },
)
def demander_reinitialisation(
    donnees: DemandeReinitialisation, session: SessionBD, courrier: Courrier
) -> CodeEmailEnvoye:
    """Réponse et limites identiques que le compte existe ou non (C72) ; l'e-mail ne part que
    si le compte existe. Seul le dernier code demandé est accepté."""
    if not getattr(courrier, "actif", True):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=REINITIALISATION_INDISPONIBLE
        )
    code = creer_code(session, donnees.email, MOT_DE_PASSE)
    minutes = int(DUREE_CODE.total_seconds() // 60)
    utilisateur = trouver_par_email(session, donnees.email)
    if utilisateur is not None and utilisateur.statut_compte is not StatutCompte.SUSPENDU:
        courrier.envoyer(
            Courriel(
                destinataire=utilisateur.email,
                sujet=f"{code} : code pour changer votre mot de passe AutoPed",
                corps=(
                    f"Bonjour {utilisateur.prenom},\n\n"
                    f"Votre code pour choisir un nouveau mot de passe est : {code}\n\n"
                    f"Il est valable {minutes} minutes. Ne le communiquez à personne.\n\n"
                    "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message : "
                    "votre mot de passe ne change pas."
                ),
            )
        )
    session.commit()  # après l'envoi : un échec d'envoi n'enregistre pas de code
    return CodeEmailEnvoye(
        message="Si un compte existe avec cette adresse, un code vient d'être envoyé.",
        validite_minutes=minutes,
    )


@routeur.post(
    "/mot-de-passe/reinitialiser",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Choisir un nouveau mot de passe avec le code reçu",
    responses={400: {"description": "Code faux, expiré, déjà utilisé ou trop d'essais (C3)."}},
)
def reinitialiser(donnees: Reinitialisation, session: SessionBD, courrier: Courrier) -> None:
    """Vérifie le code, enregistre le nouveau mot de passe, ferme toutes les sessions du
    compte, notifie par e-mail et trace l'action ; il faut se reconnecter (C72)."""
    try:
        code_juste = utiliser_code(session, donnees.email, donnees.code, MOT_DE_PASSE)
    except CodePerime as erreur:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=CODE_PERIME) from erreur
    utilisateur = trouver_par_email(session, donnees.email) if code_juste else None
    if utilisateur is None or utilisateur.statut_compte is StatutCompte.SUSPENDU:
        session.commit()  # un essai faux est décompté même en cas de refus
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=CODE_REFUSE)

    utilisateur.mot_de_passe_hash = hacher_mot_de_passe(donnees.nouveau_mot_de_passe)
    fermer_sessions(session, utilisateur)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "REINITIALISATION_MOT_DE_PASSE",
        utilisateur,
    )
    session.commit()
    courrier.envoyer(
        Courriel(
            destinataire=utilisateur.email,
            sujet="AutoPed : votre mot de passe a été modifié",
            corps=(
                f"Bonjour {utilisateur.prenom},\n\nLe mot de passe de votre compte vient d'être "
                "modifié et vos sessions ont été fermées. Si vous n'êtes pas à l'origine de ce "
                "changement, contactez l'administrateur."
            ),
        )
    )
