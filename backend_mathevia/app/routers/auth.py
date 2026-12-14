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
    creer_jeton_reinitialisation,
    echecs_recents,
    fermer_sessions,
    jeton_reinitialisation_valide,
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
    TropDeDemandes,
    confirmer_code,
    consommer_jeton,
    demander_code,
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
CODE_REFUSE = "Code incorrect ou expiré. Vérifiez-le, ou demandez un nouveau code."
COURRIEL_INDISPONIBLE = (
    "L'envoi d'e-mails n'est pas encore disponible : l'inscription est momentanément fermée."
)
LIEN_INVALIDE = "Ce lien n'est plus valable. Faites une nouvelle demande de réinitialisation."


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
    """Le code vaut 15 minutes ; seul le dernier code demandé est accepté. La réponse est
    la même que l'adresse ait déjà un compte ou non (C72)."""
    if not getattr(courrier, "actif", True):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=COURRIEL_INDISPONIBLE
        )
    try:
        code = demander_code(session, donnees.email)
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
    resultat = confirmer_code(session, donnees.email, donnees.code)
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
def inscrire(donnees: Inscription, session: SessionBD) -> EtatCompte:
    """Crée le compte en EN_ATTENTE_ACTIVATION ; le profil du rôle reste à compléter (C64).

    C1, DS_02 : sans accord RGPD, seul un refus anonyme et daté est enregistré. Avec accord,
    le compte et l'acceptation datée sont enregistrés dans la même transaction.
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
        session.commit()
    except IntegrityError as erreur:  # deux inscriptions simultanées avec le même e-mail
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=COMPTE_EXISTANT
        ) from erreur

    session.refresh(utilisateur)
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
    summary="Demander un lien de réinitialisation",
)
def demander_reinitialisation(
    donnees: DemandeReinitialisation, session: SessionBD, courrier: Courrier
) -> dict[str, str]:
    """Réponse identique que le compte existe ou non. Lien valable 30 minutes ; une nouvelle
    demande invalide les précédentes ; 5 demandes par heure au plus (hypothèse)."""
    utilisateur = trouver_par_email(session, donnees.email)
    if utilisateur is not None and utilisateur.statut_compte is not StatutCompte.SUSPENDU:
        jeton = creer_jeton_reinitialisation(session, utilisateur)
        session.commit()
        if jeton is not None:
            lien = f"{parametres.url_frontend}/reinitialiser/{jeton}"
            courrier.envoyer(
                Courriel(
                    destinataire=utilisateur.email,
                    sujet="AutoPed : réinitialisation de votre mot de passe",
                    corps=(
                        f"Bonjour {utilisateur.prenom},\n\n"
                        f"Pour choisir un nouveau mot de passe, ouvrez ce lien dans les "
                        f"{parametres.reinitialisation_duree_minutes} minutes :\n{lien}\n\n"
                        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
                    ),
                )
            )
    return {
        "message": (
            "Si un compte existe avec cette adresse, un lien de réinitialisation vient d'être "
            f"envoyé. Il est valable {parametres.reinitialisation_duree_minutes} minutes."
        )
    }


@routeur.post(
    "/mot-de-passe/reinitialiser",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Choisir un nouveau mot de passe",
    responses={400: {"description": "Lien inconnu, expiré ou déjà utilisé (C3)."}},
)
def reinitialiser(donnees: Reinitialisation, session: SessionBD, courrier: Courrier) -> None:
    """Enregistre le nouveau mot de passe, marque le lien utilisé, ferme toutes les sessions
    du compte, notifie par e-mail et trace l'action ; il faut se reconnecter (C72)."""
    lien = jeton_reinitialisation_valide(session, donnees.jeton)
    if lien is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=LIEN_INVALIDE)
    utilisateur = session.get(Utilisateur, lien.id_utilisateur)

    utilisateur.mot_de_passe_hash = hacher_mot_de_passe(donnees.nouveau_mot_de_passe)
    lien.utilise = True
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
