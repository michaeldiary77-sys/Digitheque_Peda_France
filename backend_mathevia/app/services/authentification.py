"""Service d'authentification (Sprint 3) : sessions, réinitialisation, audit des échecs.

Jetons : 256 bits aléatoires ; seule l'empreinte SHA-256 (64 caractères hexadécimaux) est
stockée (ADR-05, C68). Le jeton en clair n'est jamais écrit en base ni dans les journaux.
"""

from __future__ import annotations

import hashlib
import secrets
import threading
from collections import deque
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import (
    EvenementAudit,
    JetonReinitialisation,
    SessionUtilisateur,
    TypeEvenementAudit,
    Utilisateur,
)
from app.security import hacher_mot_de_passe, verifier_mot_de_passe

# Empreinte factice : une adresse inconnue coûte le même temps de calcul qu'un compte réel,
# pour ne pas révéler quels comptes existent (point d'attention du Sprint 3).
_EMPREINTE_FACTICE = hacher_mot_de_passe(secrets.token_urlsafe(16))
FENETRE_ECHECS = timedelta(minutes=15)


def maintenant() -> datetime:
    return datetime.now(UTC)


def nouveau_jeton() -> str:
    return secrets.token_urlsafe(32)  # 32 octets = 256 bits


def empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


# ---- identifiants


def verifier_identifiants(session: Session, email: str, mot_de_passe: str) -> Utilisateur | None:
    """US-INS-10 : vrai seulement si le compte existe et que le mot de passe correspond."""
    utilisateur = session.scalar(select(Utilisateur).where(Utilisateur.email == email))
    if utilisateur is None:
        verifier_mot_de_passe(_EMPREINTE_FACTICE, mot_de_passe)
        return None
    if not verifier_mot_de_passe(utilisateur.mot_de_passe_hash, mot_de_passe):
        return None
    return utilisateur


_MEME = object()  # l'auteur par défaut est le compte concerné


def journaliser(
    session: Session,
    type_evenement: TypeEvenementAudit,
    action: str,
    utilisateur: Utilisateur | None = None,
    details: str | None = None,
    *,
    auteur: Utilisateur | None | object = _MEME,
) -> None:
    """Ajoute un événement d'audit, sans mot de passe, jeton ni donnée superflue.

    `auteur` : par défaut le compte concerné ; None quand l'action vient d'une personne sans
    compte (parent qui répond par le lien e-mail, Sprint 4)."""
    if auteur is _MEME:
        auteur = utilisateur
    session.add(
        EvenementAudit(
            id_utilisateur=utilisateur.id_utilisateur if utilisateur else None,
            id_utilisateur_auteur=auteur.id_utilisateur if auteur else None,
            type_evenement=type_evenement,
            action=action,
            details=details,
        )
    )


# Adresses inconnues : rien n'est écrit en base (RGPD), mais le verrou doit se comporter comme
# pour un compte existant, sinon il révèlerait quelles adresses sont inscrites. Compteur en
# mémoire, par processus, sur l'empreinte de l'adresse.
_ECHECS_INCONNUS: dict[str, deque[datetime]] = {}
_VERROU_INCONNUS = threading.Lock()


def _echecs_inconnus(email: str, ajouter: bool = False) -> int:
    cle = hashlib.sha256(email.encode()).hexdigest()
    instant = maintenant()
    with _VERROU_INCONNUS:
        file = _ECHECS_INCONNUS.setdefault(cle, deque())
        while file and file[0] <= instant - FENETRE_ECHECS:
            file.popleft()
        if ajouter:
            file.append(instant)
        nombre = len(file)
        if not file:
            del _ECHECS_INCONNUS[cle]
        elif len(_ECHECS_INCONNUS) > 50_000:  # garde-fou mémoire
            _ECHECS_INCONNUS.clear()
            _ECHECS_INCONNUS[cle] = file
        return nombre


def echecs_recents(session: Session, email: str) -> int:
    """Échecs de connexion sur 15 minutes ; les tentatives refusées par le verrou ne comptent
    pas, pour que le verrou se lève 15 minutes après le dernier vrai échec."""
    utilisateur = session.scalar(select(Utilisateur).where(Utilisateur.email == email))
    if utilisateur is None:
        return _echecs_inconnus(email)
    return session.scalar(
        select(func.count())
        .select_from(EvenementAudit)
        .where(
            EvenementAudit.id_utilisateur == utilisateur.id_utilisateur,
            EvenementAudit.type_evenement == TypeEvenementAudit.CONNEXION_ECHOUEE,
            EvenementAudit.action != "CONNEXION_BLOQUEE",
            EvenementAudit.date_heure > maintenant() - FENETRE_ECHECS,
        )
    )


def journaliser_echec(session: Session, email: str, action: str = "CONNEXION_ECHOUEE") -> None:
    """US-INS-09 : chaque échec est tracé ; le compteur rend visibles les échecs répétés.

    Pour une adresse inconnue, aucun compte n'est lié et l'adresse n'est pas enregistrée.
    """
    utilisateur = session.scalar(select(Utilisateur).where(Utilisateur.email == email))
    if utilisateur is None:
        if action != "CONNEXION_BLOQUEE":
            _echecs_inconnus(email, ajouter=True)
        journaliser(session, TypeEvenementAudit.CONNEXION_ECHOUEE, action, details="compte inconnu")
        return
    echecs = session.scalar(
        select(func.count())
        .select_from(EvenementAudit)
        .where(
            EvenementAudit.id_utilisateur == utilisateur.id_utilisateur,
            EvenementAudit.type_evenement == TypeEvenementAudit.CONNEXION_ECHOUEE,
            EvenementAudit.date_heure > maintenant() - FENETRE_ECHECS,
        )
    )
    journaliser(
        session,
        TypeEvenementAudit.CONNEXION_ECHOUEE,
        action,
        utilisateur,
        details=f"échec n° {echecs + 1} sur 15 minutes",
    )


# ---- sessions


def ouvrir_session(session: Session, utilisateur: Utilisateur) -> str:
    """Ouvre une session de 12 h (Q-10) et renvoie le jeton en clair, à poser en cookie."""
    jeton = nouveau_jeton()
    ouverture = maintenant()
    session.add(
        SessionUtilisateur(
            id_utilisateur=utilisateur.id_utilisateur,
            jeton_hash=empreinte(jeton),
            date_ouverture=ouverture,
            date_expiration=ouverture + timedelta(hours=parametres.session_duree_heures),
        )
    )
    return jeton


def session_valide(session: Session, jeton: str) -> SessionUtilisateur | None:
    """Session ouverte, non fermée et non expirée correspondant au jeton présenté."""
    return session.scalar(
        select(SessionUtilisateur).where(
            SessionUtilisateur.jeton_hash == empreinte(jeton),
            SessionUtilisateur.date_fermeture.is_(None),
            SessionUtilisateur.date_expiration > maintenant(),
        )
    )


def fermer_sessions(session: Session, utilisateur: Utilisateur) -> None:
    """C72 : ferme toutes les sessions ouvertes du compte."""
    session.execute(
        update(SessionUtilisateur)
        .where(
            SessionUtilisateur.id_utilisateur == utilisateur.id_utilisateur,
            SessionUtilisateur.date_fermeture.is_(None),
        )
        .values(date_fermeture=func.greatest(func.now(), SessionUtilisateur.date_ouverture))
    )


# ---- réinitialisation du mot de passe (C3, C72, US-INS-12)


def demandes_recentes(session: Session, utilisateur: Utilisateur) -> int:
    """Demandes de la dernière heure. La table n'a pas de date de création : un jeton est
    créé `reinitialisation_duree_minutes` avant son expiration (durée fixe)."""
    duree = timedelta(minutes=parametres.reinitialisation_duree_minutes)
    depuis = maintenant() - timedelta(hours=1) + duree
    return session.scalar(
        select(func.count())
        .select_from(JetonReinitialisation)
        .where(
            JetonReinitialisation.id_utilisateur == utilisateur.id_utilisateur,
            JetonReinitialisation.date_expiration > depuis,
        )
    )


def creer_jeton_reinitialisation(session: Session, utilisateur: Utilisateur) -> str | None:
    """Invalide les jetons précédents et en crée un nouveau ; None si la limite est atteinte."""
    if demandes_recentes(session, utilisateur) >= parametres.reinitialisation_max_par_heure:
        return None
    session.execute(
        update(JetonReinitialisation)
        .where(
            JetonReinitialisation.id_utilisateur == utilisateur.id_utilisateur,
            JetonReinitialisation.utilise.is_(False),
        )
        .values(utilise=True)
    )
    jeton = nouveau_jeton()
    session.add(
        JetonReinitialisation(
            id_utilisateur=utilisateur.id_utilisateur,
            valeur_hash=empreinte(jeton),
            date_expiration=maintenant()
            + timedelta(minutes=parametres.reinitialisation_duree_minutes),
            utilise=False,
        )
    )
    return jeton


def jeton_reinitialisation_valide(session: Session, jeton: str) -> JetonReinitialisation | None:
    return session.scalar(
        select(JetonReinitialisation).where(
            JetonReinitialisation.valeur_hash == empreinte(jeton),
            JetonReinitialisation.utilise.is_(False),
            JetonReinitialisation.date_expiration > maintenant(),
        )
    )
