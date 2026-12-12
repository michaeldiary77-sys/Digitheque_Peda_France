"""T-S15-08 — décisions d'accès avec l'abonnement (toutes les combinaisons) et règles du
Sprint 15, sans base de données."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import product
from types import SimpleNamespace

import pytest

from app.models import MotifPaiement, NiveauAcces, StatutAbonnement, StatutCompte
from app.services.acces import CodeAcces, EtatAbonnement, etat_pur, verifier_droits_acces
from app.services.facture_pdf import pdf_facture
from app.services.paiements import Evenement, etat_suivant
from app.services.prestataire import SimulateurHorsLigne, StatutDebit
from app.services.remboursements import part_ht, retractation_possible
from tests.test_acces_unitaires import compte

INSTANT = datetime(2027, 6, 1, 12, 0, tzinfo=UTC)
VISITEUR = None
EN_ATTENTE = compte(StatutCompte.EN_ATTENTE_ACTIVATION)
ACTIF = compte(StatutCompte.ACTIF)


def attendu(acces: NiveauAcces, utilisateur, etat: EtatAbonnement) -> CodeAcces:
    """La table de décision de l'ADR-24, écrite indépendamment du code."""
    if acces is NiveauAcces.PUBLIC:
        return CodeAcces.AUTORISE
    if utilisateur is None:
        return CodeAcces.CONNEXION_REQUISE
    if utilisateur.statut_compte is not StatutCompte.ACTIF:
        return CodeAcces.COMPTE_NON_ACTIF
    if acces is NiveauAcces.CONNECTE:
        return CodeAcces.AUTORISE
    return {
        EtatAbonnement.ACTIF: CodeAcces.AUTORISE,
        EtatAbonnement.SUSPENDU: CodeAcces.ABONNEMENT_SUSPENDU,
        EtatAbonnement.AUCUN: CodeAcces.ABONNEMENT_REQUIS,
    }[etat]


COMBINAISONS = list(product(NiveauAcces, (VISITEUR, EN_ATTENTE, ACTIF), EtatAbonnement))


def test_toutes_les_combinaisons_sont_couvertes():
    assert len(COMBINAISONS) == 3 * 3 * 3


@pytest.mark.parametrize(("acces", "utilisateur", "etat"), COMBINAISONS)
def test_decision_d_acces(acces, utilisateur, etat):
    decision = verifier_droits_acces(acces, utilisateur, etat)
    assert decision.code is attendu(acces, utilisateur, etat)
    assert decision.autorise == (decision.code is CodeAcces.AUTORISE)


def test_suspendu_refus_explicite():
    decision = verifier_droits_acces(NiveauAcces.ABONNE, ACTIF, EtatAbonnement.SUSPENDU)
    assert decision.statut_http == 403 and "suspendu" in decision.message
    assert verifier_droits_acces(NiveauAcces.CONNECTE, ACTIF, EtatAbonnement.SUSPENDU).autorise


# ---- état de l'abonnement d'une place


def abonnement(statut, fin=timedelta(days=10), renouvellement=True, grace=None):
    return SimpleNamespace(
        statut=statut,
        fin_periode=INSTANT + fin,
        renouvellement_auto=renouvellement,
        date_fin_grace=INSTANT + grace if grace is not None else None,
    )


A, S = StatutAbonnement.ACTIF, StatutAbonnement.SUSPENDU


@pytest.mark.parametrize(
    ("valeur", "etat"),
    [
        (abonnement(A), EtatAbonnement.ACTIF),
        (abonnement(A, renouvellement=False), EtatAbonnement.ACTIF),  # résilié : jusqu'à l'échéance
        (abonnement(A, fin=-timedelta(hours=1), renouvellement=False), EtatAbonnement.AUCUN),
        (abonnement(A, fin=-timedelta(days=1)), EtatAbonnement.ACTIF),  # renouvellement en cours
        (abonnement(A, fin=-timedelta(days=1), grace=timedelta(days=6)), EtatAbonnement.ACTIF),
        (abonnement(A, fin=-timedelta(days=8), grace=-timedelta(hours=1)), EtatAbonnement.SUSPENDU),
        (abonnement(S), EtatAbonnement.SUSPENDU),
        (abonnement(StatutAbonnement.EN_ATTENTE_PAIEMENT), EtatAbonnement.AUCUN),
        (abonnement(StatutAbonnement.RESILIE), EtatAbonnement.AUCUN),
        (abonnement(StatutAbonnement.ANNULE), EtatAbonnement.AUCUN),
    ],
)
def test_etat_pur(valeur, etat):
    assert etat_pur(valeur, INSTANT) is etat


# ---- transitions ajoutées au Sprint 15


def test_transitions_sprint_15():
    assert etat_suivant(S, Evenement.RESILIATION) is StatutAbonnement.RESILIE
    assert etat_suivant(A, Evenement.RETRACTATION) is StatutAbonnement.RESILIE
    assert etat_suivant(A, Evenement.LITIGE_PERDU) is S
    for statut, evenement in (
        (A, Evenement.RESILIATION),  # actif : résiliation à l'échéance, pas de transition
        (S, Evenement.RETRACTATION),
        (StatutAbonnement.EN_ATTENTE_PAIEMENT, Evenement.RETRACTATION),
        (S, Evenement.LITIGE_PERDU),
    ):
        with pytest.raises(Exception, match="Transition interdite"):
            etat_suivant(statut, evenement)


# ---- remboursements


@pytest.mark.parametrize(
    ("ttc", "facture_ht", "facture_ttc", "ht"),
    [
        (799, 666, 799, 666),  # avoir total : le HT de la facture
        (300, 666, 799, 250),  # 250,06… arrondi
        (499, 666, 799, 416),  # 415,94… arrondi
        (1, 666, 799, 1),  # 0,83… arrondi
        (75000, 125000, 150000, 62500),
    ],
)
def test_part_hors_taxes(ttc, facture_ht, facture_ttc, ht):
    assert part_ht(ttc, facture_ht, facture_ttc) == ht


def paiement(motif=MotifPaiement.PREMIERE_PERIODE, il_y_a=timedelta(days=3)):
    return SimpleNamespace(motif=motif, date_reglement=INSTANT - il_y_a)


def test_retractation_possible():
    assert retractation_possible([paiement()], INSTANT, 14)
    assert retractation_possible([paiement(il_y_a=timedelta(days=14))], INSTANT, 14)
    assert not retractation_possible([paiement(il_y_a=timedelta(days=15))], INSTANT, 14)
    assert not retractation_possible(
        [paiement(), paiement(MotifPaiement.RENOUVELLEMENT)], INSTANT, 14
    )
    assert not retractation_possible([paiement(MotifPaiement.REPRISE)], INSTANT, 14)
    assert not retractation_possible([], INSTANT, 14)


def test_simulateur_rembourse_une_seule_fois_et_jamais_plus_que_le_debit():
    simulateur = SimulateurHorsLigne()
    jeton = simulateur.enregistrer_moyen("sim_ok_4242").jeton
    debit = simulateur.debiter("PAI-1", 799, jeton)
    premier = simulateur.rembourser("REM-1", debit.reference_prestataire, 300)
    assert premier.statut is StatutDebit.REUSSI
    assert simulateur.rembourser("REM-1", debit.reference_prestataire, 300) == premier
    assert simulateur.rembourse[debit.reference_prestataire] == 300
    trop = simulateur.rembourser("REM-2", debit.reference_prestataire, 500)
    assert trop.statut is StatutDebit.REFUSE and trop.code_refus == "MONTANT_EXCESSIF"
    inconnu = simulateur.rembourser("REM-3", "sim-INCONNU", 1)
    assert inconnu.code_refus == "DEBIT_INCONNU"
    assert simulateur.consulter("REM-1") == premier


def test_avoir_pdf():
    avoir = SimpleNamespace(
        numero="A-2027-000001",
        date_emission=INSTANT,
        emetteur="AutoPed",
        client="Élise Martin",
        designation="Avoir total sur la facture F-2027-000001 (rétractation)",
        montant_ht_centimes=666,
        taux_tva=Decimal("20.00"),
        montant_tva_centimes=133,
        montant_ttc_centimes=799,
        mentions="La facture F-2027-000001 reste inchangée.",
    )
    contenu = pdf_facture(avoir, "AVOIR")
    assert b"AVOIR A-2027-000001" in contenu and b"Quantit" not in contenu
    assert contenu == pdf_facture(avoir, "AVOIR")
