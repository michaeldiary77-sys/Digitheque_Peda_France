"""Sprint 3 — tests unitaires du service d'authentification (sans HTTP)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models import RoleUtilisateur, Utilisateur
from app.security import hacher_mot_de_passe
from app.services.authentification import (
    creer_jeton_reinitialisation,
    empreinte,
    jeton_reinitialisation_valide,
    maintenant,
    nouveau_jeton,
    ouvrir_session,
    session_valide,
    verifier_identifiants,
)
from tests.test_inscription import MOT_DE_PASSE, nouvel_email


def utilisateur(session: Session) -> Utilisateur:
    compte = Utilisateur(
        email=nouvel_email("unitaire"),
        mot_de_passe_hash=hacher_mot_de_passe(MOT_DE_PASSE),
        nom="Rabe",
        prenom="Hery",
        role=RoleUtilisateur.APPRENANT,
    )
    session.add(compte)
    session.flush()
    return compte


def test_jeton_aleatoire_et_empreinte():
    jeton = nouveau_jeton()
    assert len(jeton) >= 43 and jeton != nouveau_jeton()
    assert len(empreinte(jeton)) == 64 and empreinte(jeton) == empreinte(jeton)


def test_verifier_identifiants(moteur):
    with Session(moteur) as session:
        compte = utilisateur(session)
        assert verifier_identifiants(session, compte.email, MOT_DE_PASSE) is compte
        assert verifier_identifiants(session, compte.email, "Faux!motdepasse1") is None
        assert verifier_identifiants(session, nouvel_email("absent"), MOT_DE_PASSE) is None
        session.rollback()


def test_session_de_douze_heures(moteur):
    with Session(moteur) as session:
        compte = utilisateur(session)
        jeton = ouvrir_session(session, compte)
        session.flush()
        ouverte = session_valide(session, jeton)
        assert ouverte is not None
        assert ouverte.date_expiration - ouverte.date_ouverture == timedelta(hours=12)
        ouverte.date_fermeture = maintenant()
        session.flush()
        assert session_valide(session, jeton) is None
        session.rollback()


def test_jeton_reinitialisation_trente_minutes(moteur):
    with Session(moteur) as session:
        compte = utilisateur(session)
        jeton = creer_jeton_reinitialisation(session, compte)
        session.flush()
        lien = jeton_reinitialisation_valide(session, jeton)
        assert lien is not None and lien.valeur_hash == empreinte(jeton)
        restant = lien.date_expiration - maintenant()
        assert timedelta(minutes=29) < restant <= timedelta(minutes=30)
        assert jeton_reinitialisation_valide(session, nouveau_jeton()) is None
        session.rollback()
