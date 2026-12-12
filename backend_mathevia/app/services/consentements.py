"""Consentements RGPD et parental (Sprint 4, DS_02, DS_03, C1, C8, H4, ADR-13).

RGPD : `consentement_rgpd` est un historique ; la décision en vigueur est la plus récente
(vrai = accepté, faux = retiré). Un refus avant inscription est anonyme (H27).

Parental : une demande par envoi. Le lien contient un jeton de 256 bits dont seule
l'empreinte SHA-256 est stockée (ADR-05) ; il expire 7 jours après la demande (Q-26) et ne
sert qu'une fois. Une nouvelle demande efface le jeton des précédentes restées en attente :
elles restent dans l'historique mais leur lien ne fonctionne plus.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    ConsentementParental,
    ConsentementRGPD,
    RefusConsentementRGPD,
    RoleUtilisateur,
    StatutConsentementParental,
    TypeEvenementAudit,
    Utilisateur,
)
from app.services.authentification import empreinte, journaliser, maintenant, nouveau_jeton
from app.services.courriel import Courriel

# ---- consentement RGPD (C1)


def historique_rgpd(session: Session, utilisateur: Utilisateur) -> list[ConsentementRGPD]:
    """Décisions du compte, de la plus récente à la plus ancienne (preuve datée, S4-3)."""
    return list(
        session.scalars(
            select(ConsentementRGPD)
            .where(ConsentementRGPD.id_utilisateur == utilisateur.id_utilisateur)
            .order_by(ConsentementRGPD.date_heure.desc(), ConsentementRGPD.decision.asc())
        )
    )


def consentement_rgpd_en_vigueur(session: Session, utilisateur: Utilisateur) -> bool:
    """Vrai si la décision la plus récente est une acceptation.

    À date égale (même transaction), le retrait l'emporte : c'est la lecture prudente.
    """
    derniere = session.scalar(
        select(ConsentementRGPD.decision)
        .where(ConsentementRGPD.id_utilisateur == utilisateur.id_utilisateur)
        .order_by(ConsentementRGPD.date_heure.desc(), ConsentementRGPD.decision.asc())
        .limit(1)
    )
    return bool(derniere)


def enregistrer_decision_rgpd(session: Session, utilisateur: Utilisateur, decision: bool) -> None:
    session.add(
        ConsentementRGPD(
            id_utilisateur=utilisateur.id_utilisateur, decision=decision, date_heure=maintenant()
        )
    )
    journaliser(
        session,
        TypeEvenementAudit.DROIT_RGPD,
        "CONSENTEMENT_RGPD_DONNE" if decision else "CONSENTEMENT_RGPD_RETIRE",
        utilisateur,
    )


def enregistrer_refus_anonyme(session: Session) -> None:
    """H27 : seule la date est conservée, sans e-mail, IP ni lien vers un compte."""
    session.add(RefusConsentementRGPD())


# ---- consentement parental (C8, DS_03)


def demande_parentale_courante(
    session: Session, apprenant: Utilisateur
) -> ConsentementParental | None:
    """Demande la plus récente : c'est elle qui donne l'état du consentement parental."""
    return session.scalar(
        select(ConsentementParental)
        .where(ConsentementParental.id_utilisateur == apprenant.id_utilisateur)
        .order_by(ConsentementParental.date_demande.desc())
        .limit(1)
    )


def statut_parental(session: Session, apprenant: Utilisateur) -> StatutConsentementParental | None:
    demande = demande_parentale_courante(session, apprenant)
    return demande.statut if demande else None


def expiration_lien(demande: ConsentementParental) -> datetime:
    return demande.date_demande + timedelta(days=parametres.consentement_parental_duree_jours)


def lien_en_cours(demande: ConsentementParental | None, email_parent: str | None = None) -> bool:
    """Demande en attente dont le lien fonctionne encore (et, si précisé, vers cette adresse)."""
    return (
        demande is not None
        and demande.statut is StatutConsentementParental.EN_ATTENTE
        and demande.jeton_hash is not None
        and expiration_lien(demande) > maintenant()
        and (email_parent is None or demande.email_parent == email_parent)
    )


def envois_recents(session: Session, apprenant: Utilisateur) -> int:
    return session.scalar(
        select(func.count())
        .select_from(ConsentementParental)
        .where(
            ConsentementParental.id_utilisateur == apprenant.id_utilisateur,
            ConsentementParental.date_demande > maintenant() - timedelta(days=1),
        )
    )


def limite_envois_atteinte(session: Session, apprenant: Utilisateur) -> bool:
    return envois_recents(session, apprenant) >= parametres.consentement_parental_max_par_jour


def creer_demande_parentale(session: Session, apprenant: Utilisateur, email_parent: str) -> str:
    """Remplace les demandes en attente et renvoie le jeton en clair, à mettre dans le lien.

    Si l'adresse est celle d'un compte Parent, il est cité dans la demande (`id_parent`).
    L'appelant vérifie la limite d'envois avant d'appeler cette fonction.
    """
    session.execute(
        update(ConsentementParental)
        .where(
            ConsentementParental.id_utilisateur == apprenant.id_utilisateur,
            ConsentementParental.statut == StatutConsentementParental.EN_ATTENTE,
            ConsentementParental.jeton_hash.is_not(None),
        )
        .values(jeton_hash=None)
    )
    parent = session.scalar(
        select(Utilisateur).where(
            Utilisateur.email == email_parent, Utilisateur.role == RoleUtilisateur.PARENT
        )
    )
    jeton = nouveau_jeton()
    session.add(
        ConsentementParental(
            id_utilisateur=apprenant.id_utilisateur,
            id_parent=parent.id_utilisateur if parent else None,
            email_parent=email_parent,
            jeton_hash=empreinte(jeton),
            date_demande=maintenant(),
        )
    )
    journaliser(session, TypeEvenementAudit.DROIT_RGPD, "DEMANDE_CONSENTEMENT_PARENTAL", apprenant)
    return jeton


def demande_par_jeton(session: Session, jeton: str) -> ConsentementParental | None:
    """Demande en attente dont le lien n'a pas expiré ; None sinon (lien inconnu, déjà
    utilisé, remplacé ou expiré : même réponse dans tous les cas)."""
    demande = session.scalar(
        select(ConsentementParental).where(ConsentementParental.jeton_hash == empreinte(jeton))
    )
    return demande if lien_en_cours(demande) else None


def enregistrer_decision_parentale(
    session: Session, demande: ConsentementParental, confirme: bool
) -> None:
    """Le lien ne sert qu'une fois : son empreinte est effacée après la décision."""
    demande.statut = (
        StatutConsentementParental.CONFIRME if confirme else StatutConsentementParental.REFUSE
    )
    demande.date_decision = maintenant()
    demande.jeton_hash = None
    journaliser(
        session,
        TypeEvenementAudit.DROIT_RGPD,
        "CONSENTEMENT_PARENTAL_CONFIRME" if confirme else "CONSENTEMENT_PARENTAL_REFUSE",
        demande.apprenant,
        details=f"moyen de vérification : {demande.moyen_verification}",
        auteur=demande.parent,  # None si le parent n'a pas de compte
    )


# ---- e-mails


def lien_parental(jeton: str) -> str:
    return f"{parametres.url_frontend}/consentement-parental/{jeton}"


def courriel_au_parent(apprenant: Utilisateur, email_parent: str, jeton: str) -> Courriel:
    """Texte provisoire : le texte d'information définitif est à valider (Q-26, C1)."""
    duree = parametres.consentement_parental_duree_jours
    return Courriel(
        destinataire=email_parent,
        sujet=f"AutoPed : autorisation demandée pour le compte de {apprenant.prenom}",
        corps=(
            "Bonjour,\n\n"
            f"{apprenant.prenom} {apprenant.nom} a créé un compte élève sur AutoPed et a indiqué "
            "votre adresse comme celle de son parent ou responsable légal. Comme il ou elle a "
            "moins de 15 ans, son compte ne sera activé qu'avec votre accord.\n\n"
            f"Pour accepter ou refuser, ouvrez ce lien dans les {duree} jours :\n"
            f"{lien_parental(jeton)}\n\n"
            "Si vous ne connaissez pas cet enfant, ignorez ce message : le compte restera "
            "inactif."
        ),
    )


def courriel_decision_parentale(apprenant: Utilisateur, confirme: bool) -> Courriel:
    if confirme:
        corps = (
            f"Bonjour {apprenant.prenom},\n\nVotre parent a donné son accord : votre compte "
            "AutoPed est activé. Vous pouvez vous connecter."
        )
    else:
        corps = (
            f"Bonjour {apprenant.prenom},\n\nVotre parent n'a pas donné son accord : votre "
            "compte AutoPed reste inactif. Vous pouvez en parler avec lui ou indiquer l'adresse "
            "d'un autre responsable légal."
        )
    return Courriel(
        destinataire=apprenant.email, sujet="AutoPed : réponse de votre parent", corps=corps
    )


def courriel_retrait_rgpd(utilisateur: Utilisateur) -> Courriel:
    return Courriel(
        destinataire=utilisateur.email,
        sujet="AutoPed : retrait de votre consentement",
        corps=(
            f"Bonjour {utilisateur.prenom},\n\nVotre retrait de consentement est enregistré et "
            "vos sessions ont été fermées. Votre compte n'est plus accessible tant que vous "
            "n'aurez pas redonné votre accord, ce que vous pouvez faire à la prochaine connexion."
        ),
    )
