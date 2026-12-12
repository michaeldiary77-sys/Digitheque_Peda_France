"""Sprint 2 — tests unitaires : hachage Argon2id (ADR-06), âge (H4), rôles libres (C65)."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.comptes import Inscription
from app.security import hacher_mot_de_passe, verifier_mot_de_passe
from app.services.comptes import calculer_age, consentement_parental_requis

AUJOURD_HUI = date(2026, 12, 11)


def test_empreinte_argon2id_au_format_phc():
    empreinte = hacher_mot_de_passe("Motdepasse!42")
    assert empreinte.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert "Motdepasse!42" not in empreinte


def test_deux_empreintes_du_meme_mot_de_passe_different():
    assert hacher_mot_de_passe("Motdepasse!42") != hacher_mot_de_passe("Motdepasse!42")


def test_verification_du_mot_de_passe():
    empreinte = hacher_mot_de_passe("Motdepasse!42")
    assert verifier_mot_de_passe(empreinte, "Motdepasse!42")
    assert not verifier_mot_de_passe(empreinte, "mauvais-mot-de-passe")
    assert not verifier_mot_de_passe("pas-une-empreinte", "Motdepasse!42")


def test_age_le_jour_de_l_anniversaire():
    assert calculer_age(date(2011, 12, 11), AUJOURD_HUI) == 15


def test_age_la_veille_de_l_anniversaire():
    # 14 ans et 364 jours : encore 14 ans, consentement parental requis.
    assert calculer_age(date(2011, 12, 12), AUJOURD_HUI) == 14
    assert consentement_parental_requis(date(2011, 12, 12), AUJOURD_HUI)


def test_pas_de_consentement_parental_a_15_ans():
    assert not consentement_parental_requis(date(2011, 12, 11), AUJOURD_HUI)


def test_age_ne_le_29_fevrier():
    assert calculer_age(date(2012, 2, 29), date(2026, 2, 28)) == 13
    assert calculer_age(date(2012, 2, 29), date(2026, 3, 1)) == 14


@pytest.mark.parametrize(
    "role",
    ["CONCEPTEUR", "RELECTEUR", "ADMINISTRATEUR", "ADMINISTRATEUR_ETABLISSEMENT", "VISITEUR"],
)
def test_role_non_libre_refuse(role):
    with pytest.raises(ValidationError):
        Inscription(
            email="a@exemple.invalid",
            mot_de_passe="Motdepasse!42",
            nom="Rakoto",
            prenom="Aina",
            role=role,
        )


def test_email_normalise_en_minuscules():
    inscription = Inscription(
        email="Aina.RAKOTO@Exemple.invalid",
        mot_de_passe="Motdepasse!42",
        nom=" Rakoto ",
        prenom="Aina",
        role="APPRENANT",
        consentement_rgpd=True,
    )
    assert inscription.email == "aina.rakoto@exemple.invalid"
    assert inscription.nom == "Rakoto"
