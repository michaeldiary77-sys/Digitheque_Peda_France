"""T-S1-16 — droits RGPD et audit (traitement, FK, auteur nullable, 9 valeurs)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

from app.models import (
    DemandeDroitRGPD,
    EvenementAudit,
    RoleUtilisateur,
    StatutDemandeRGPD,
    TypeDroit,
    TypeEvenementAudit,
    Utilisateur,
)

HASH_FICTIF = "$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$ZmFrZUVtcHJlaW50ZQ"


def creer_utilisateur(session, email: str) -> Utilisateur:
    utilisateur = Utilisateur(
        email=email,
        mot_de_passe_hash=HASH_FICTIF,
        nom="Nom",
        prenom="Prenom",
        role=RoleUtilisateur.APPRENANT,
    )
    session.add(utilisateur)
    session.flush()
    return utilisateur


def test_demande_enregistree_avec_date_traitement_nulle(session):
    utilisateur = creer_utilisateur(session, "droit1@exemple.invalid")
    demande = DemandeDroitRGPD(
        id_utilisateur=utilisateur.id_utilisateur, type_droit=TypeDroit.ACCES
    )
    session.add(demande)
    session.flush()
    assert demande.statut == StatutDemandeRGPD.ENREGISTREE
    assert demande.date_traitement is None


def test_demande_traitee_sans_date_refuse(session):
    utilisateur = creer_utilisateur(session, "droit2@exemple.invalid")
    session.add(
        DemandeDroitRGPD(
            id_utilisateur=utilisateur.id_utilisateur,
            type_droit=TypeDroit.EFFACEMENT,
            statut=StatutDemandeRGPD.TRAITEE,
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_demande_date_traitement_avant_demande_refuse(session):
    utilisateur = creer_utilisateur(session, "droit3@exemple.invalid")
    session.add(
        DemandeDroitRGPD(
            id_utilisateur=utilisateur.id_utilisateur,
            type_droit=TypeDroit.RECTIFICATION,
            statut=StatutDemandeRGPD.TRAITEE,
            date_traitement=datetime.now(UTC) - timedelta(days=1),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_audit_sans_utilisateur_ni_auteur(session):
    evenement = EvenementAudit(
        type_evenement=TypeEvenementAudit.CONNEXION_ECHOUEE, action="CONNEXION_REFUSEE"
    )
    session.add(evenement)
    session.flush()
    assert evenement.id_utilisateur is None
    assert evenement.id_utilisateur_auteur is None


def test_audit_avec_utilisateur_et_auteur(session):
    apprenant = creer_utilisateur(session, "audit-apprenant@exemple.invalid")
    admin = Utilisateur(
        email="audit-admin@exemple.invalid",
        mot_de_passe_hash=HASH_FICTIF,
        nom="Admin",
        prenom="Aina",
        role=RoleUtilisateur.ADMINISTRATEUR,
    )
    session.add(admin)
    session.flush()
    evenement = EvenementAudit(
        id_utilisateur=apprenant.id_utilisateur,
        id_utilisateur_auteur=admin.id_utilisateur,
        type_evenement=TypeEvenementAudit.MODIFICATION_COMPTE,
        action="CHANGEMENT_ROLE",
        details="APPRENANT -> TUTEUR",
    )
    session.add(evenement)
    session.flush()
    assert evenement.auteur == admin


def test_audit_type_hors_enum_refuse(session):
    with pytest.raises(DataError):
        session.execute(
            text(
                "INSERT INTO evenement_audit (type_evenement, action) "
                "VALUES ('TYPE_INCONNU', 'ACTION')"
            )
        )


def test_type_evenement_audit_a_dix_valeurs(session):
    valeurs = session.execute(text("SELECT unnest(enum_range(NULL::type_evenement_audit))::text"))
    assert {ligne[0] for ligne in valeurs} == {v.value for v in TypeEvenementAudit}
    assert len(TypeEvenementAudit) == 10  # + CONTENU (Sprint 8)
