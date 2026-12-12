"""T-S6-11 — tests unitaires de la décision d'accès (sans base de données)."""

from __future__ import annotations

import pytest

from app.models import NiveauAcces, RoleUtilisateur, StatutCompte, Utilisateur
from app.services.acces import CodeAcces, Mention, mention, verifier_droits_acces


def compte(statut: StatutCompte) -> Utilisateur:
    return Utilisateur(
        email="eleve@exemple.invalid",
        nom="Nom",
        prenom="Prenom",
        role=RoleUtilisateur.APPRENANT,
        statut_compte=statut,
    )


ACTIF = compte(StatutCompte.ACTIF)
EN_ATTENTE = compte(StatutCompte.EN_ATTENTE_ACTIVATION)


@pytest.mark.parametrize(
    ("acces", "utilisateur", "attendu"),
    [
        (NiveauAcces.PUBLIC, None, CodeAcces.AUTORISE),
        (NiveauAcces.PUBLIC, EN_ATTENTE, CodeAcces.AUTORISE),
        (NiveauAcces.PUBLIC, ACTIF, CodeAcces.AUTORISE),
        (NiveauAcces.CONNECTE, None, CodeAcces.CONNEXION_REQUISE),
        (NiveauAcces.CONNECTE, EN_ATTENTE, CodeAcces.COMPTE_NON_ACTIF),
        (NiveauAcces.CONNECTE, ACTIF, CodeAcces.AUTORISE),
        (NiveauAcces.ABONNE, None, CodeAcces.CONNEXION_REQUISE),
        (NiveauAcces.ABONNE, EN_ATTENTE, CodeAcces.COMPTE_NON_ACTIF),
        (NiveauAcces.ABONNE, ACTIF, CodeAcces.ABONNEMENT_REQUIS),
    ],
)
def test_table_de_decision(acces, utilisateur, attendu):
    assert verifier_droits_acces(acces, utilisateur).code is attendu


def test_statuts_http_et_messages_clairs():
    visiteur = verifier_droits_acces(NiveauAcces.CONNECTE, None)
    assert visiteur.statut_http == 401 and "Connectez-vous" in visiteur.message
    abonne = verifier_droits_acces(NiveauAcces.ABONNE, ACTIF)
    assert abonne.statut_http == 403 and "abonnés" in abonne.message
    assert not abonne.autorise
    assert verifier_droits_acces(NiveauAcces.PUBLIC, None).autorise


def test_compte_suspendu_traite_comme_non_actif():
    suspendu = compte(StatutCompte.SUSPENDU)
    assert verifier_droits_acces(NiveauAcces.CONNECTE, suspendu).code is CodeAcces.COMPTE_NON_ACTIF


def test_mention_gratuit_ou_abonnes():
    assert mention(NiveauAcces.PUBLIC) is Mention.GRATUIT
    assert mention(NiveauAcces.CONNECTE) is Mention.GRATUIT
    assert mention(NiveauAcces.ABONNE) is Mention.ABONNES
