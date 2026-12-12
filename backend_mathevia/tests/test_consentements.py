"""T-S1-12 — consentements RGPD, refus anonyme et consentement parental."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    ConsentementParental,
    ConsentementRGPD,
    RefusConsentementRGPD,
    RoleUtilisateur,
    StatutConsentementParental,
    Utilisateur,
)

HASH_FICTIF = "$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$ZmFrZUVtcHJlaW50ZQ"


def creer_utilisateur(
    session, email: str, role: RoleUtilisateur = RoleUtilisateur.APPRENANT
) -> Utilisateur:
    utilisateur = Utilisateur(
        email=email,
        mot_de_passe_hash=HASH_FICTIF,
        nom="Nom",
        prenom="Prenom",
        role=role,
    )
    session.add(utilisateur)
    session.flush()
    return utilisateur


def test_rgpd_id_utilisateur_obligatoire(session):
    with pytest.raises(IntegrityError):
        session.add(ConsentementRGPD(decision=True))
        session.flush()


def test_rgpd_retrait_enregistre_comme_decision_faux(session):
    """ADR-13 (migration 0006) : le retrait est une ligne `decision = faux` de l'historique."""
    utilisateur = creer_utilisateur(session, "rgpd-faux@exemple.invalid")
    session.add(ConsentementRGPD(id_utilisateur=utilisateur.id_utilisateur, decision=False))
    session.flush()


def test_rgpd_historique_plusieurs_lignes_autorise(session):
    utilisateur = creer_utilisateur(session, "rgpd-historique@exemple.invalid")
    for _ in range(2):
        session.add(ConsentementRGPD(id_utilisateur=utilisateur.id_utilisateur, decision=True))
    session.flush()
    assert (
        session.scalar(
            text("SELECT count(*) FROM consentement_rgpd WHERE id_utilisateur = :id"),
            {"id": utilisateur.id_utilisateur},
        )
        == 2
    )


def test_rgpd_date_heure_par_defaut(session):
    utilisateur = creer_utilisateur(session, "rgpd-date@exemple.invalid")
    consentement = ConsentementRGPD(id_utilisateur=utilisateur.id_utilisateur, decision=True)
    session.add(consentement)
    session.flush()
    assert consentement.date_heure is not None


def test_refus_anonyme_a_exactement_deux_colonnes():
    colonnes = {c.name for c in inspect(RefusConsentementRGPD).columns}
    assert colonnes == {"id_refus_consentement_rgpd", "date_heure"}


def test_refus_anonyme_sans_cles_etrangeres():
    assert list(inspect(RefusConsentementRGPD.__table__).foreign_keys) == []


def test_refus_anonyme_insertion(session):
    refus = RefusConsentementRGPD()
    session.add(refus)
    session.flush()
    assert refus.date_heure is not None


def test_parental_en_attente_sans_date(session):
    apprenant = creer_utilisateur(session, "mineur1@exemple.invalid")
    parental = ConsentementParental(
        id_utilisateur=apprenant.id_utilisateur, email_parent="parent1@exemple.invalid"
    )
    session.add(parental)
    session.flush()
    assert parental.statut == StatutConsentementParental.EN_ATTENTE
    assert parental.date_decision is None
    assert parental.moyen_verification == "EMAIL_LIEN"


def test_parental_refuse_avec_date(session):
    apprenant = creer_utilisateur(session, "mineur2@exemple.invalid")
    parental = ConsentementParental(
        id_utilisateur=apprenant.id_utilisateur,
        email_parent="parent2@exemple.invalid",
        statut=StatutConsentementParental.REFUSE,
        date_decision=datetime.now(UTC),
    )
    session.add(parental)
    session.flush()
    assert parental.statut == StatutConsentementParental.REFUSE


def test_parental_confirme_sans_date_refuse(session):
    apprenant = creer_utilisateur(session, "mineur3@exemple.invalid")
    session.add(
        ConsentementParental(
            id_utilisateur=apprenant.id_utilisateur,
            email_parent="parent3@exemple.invalid",
            statut=StatutConsentementParental.CONFIRME,
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_parental_id_parent_different_obligatoire(session):
    apprenant = creer_utilisateur(session, "mineur4@exemple.invalid")
    session.add(
        ConsentementParental(
            id_utilisateur=apprenant.id_utilisateur,
            id_parent=apprenant.id_utilisateur,
            email_parent="parent4@exemple.invalid",
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_parental_email_parent_en_minuscules(session):
    apprenant = creer_utilisateur(session, "mineur5@exemple.invalid")
    session.add(
        ConsentementParental(
            id_utilisateur=apprenant.id_utilisateur, email_parent="PARENT5@EXEMPLE.INVALID"
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_parental_id_parent_peut_etre_nul_ou_lie(session):
    apprenant = creer_utilisateur(session, "mineur6@exemple.invalid")
    parent = creer_utilisateur(session, "parent6@exemple.invalid", role=RoleUtilisateur.PARENT)
    parental = ConsentementParental(
        id_utilisateur=apprenant.id_utilisateur,
        id_parent=parent.id_utilisateur,
        email_parent="parent6@exemple.invalid",
        statut=StatutConsentementParental.CONFIRME,
        date_decision=datetime.now(UTC) - timedelta(minutes=5),
    )
    session.add(parental)
    session.flush()
    assert parental.id_parent == parent.id_utilisateur
