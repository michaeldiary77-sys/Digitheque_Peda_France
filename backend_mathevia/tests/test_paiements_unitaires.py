"""T-S14-09 — statuts de l'abonnement et règles du paiement, sans base de données."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models import MotifPaiement, Periodicite, StatutAbonnement
from app.schemas.paiements import NouveauMoyen
from app.services.facture_pdf import pdf_facture, taux
from app.services.paiements import (
    TRANSITIONS,
    Evenement,
    TransitionInterdite,
    ajouter_periode,
    etat_suivant,
    moyen_utilisable,
    periode_a_payer,
)
from app.services.prestataire import (
    MoyenRefuse,
    PrestataireAucun,
    PrestataireInjoignable,
    SimulateurHorsLigne,
    StatutDebit,
    creer_prestataire,
)

E, A, S = (
    StatutAbonnement.EN_ATTENTE_PAIEMENT,
    StatutAbonnement.ACTIF,
    StatutAbonnement.SUSPENDU,
)
R, N = StatutAbonnement.RESILIE, StatutAbonnement.ANNULE
INSTANT = datetime(2027, 5, 12, 10, 0, tzinfo=UTC)


# ---- transitions (conformes au tableau de l'ADR-23)


@pytest.mark.parametrize(
    ("statut", "evenement", "attendu"),
    [
        (E, Evenement.PAIEMENT_REUSSI, A),
        (E, Evenement.PAIEMENT_ECHOUE, E),
        (E, Evenement.ANNULATION, N),
        (A, Evenement.PAIEMENT_REUSSI, A),
        (A, Evenement.PAIEMENT_ECHOUE, A),
        (A, Evenement.FIN_DE_GRACE, S),
        (A, Evenement.ECHEANCE_SANS_RENOUVELLEMENT, R),
        (S, Evenement.PAIEMENT_REUSSI, A),
        (S, Evenement.PAIEMENT_ECHOUE, S),
        (S, Evenement.ECHEANCE_SANS_RENOUVELLEMENT, R),
    ],
)
def test_transitions_permises(statut, evenement, attendu):
    assert etat_suivant(statut, evenement) is attendu


@pytest.mark.parametrize(
    ("statut", "evenement"),
    [
        (E, Evenement.FIN_DE_GRACE),
        (E, Evenement.ECHEANCE_SANS_RENOUVELLEMENT),
        (A, Evenement.ANNULATION),
        (S, Evenement.FIN_DE_GRACE),
        (S, Evenement.ANNULATION),
    ],
)
def test_transitions_interdites(statut, evenement):
    with pytest.raises(TransitionInterdite) as erreur:
        etat_suivant(statut, evenement)
    assert erreur.value.code == 409


@pytest.mark.parametrize("terminal", [R, N])
def test_resilie_et_annule_sont_terminaux(terminal):
    for evenement in Evenement:
        with pytest.raises(TransitionInterdite):
            etat_suivant(terminal, evenement)
    assert all(statut is not terminal for statut, _ in TRANSITIONS)


# ---- périodes


@pytest.mark.parametrize(
    ("debut", "periodicite", "fin"),
    [
        (
            datetime(2027, 1, 31, tzinfo=UTC),
            Periodicite.MENSUELLE,
            datetime(2027, 2, 28, tzinfo=UTC),
        ),
        (
            datetime(2028, 1, 31, tzinfo=UTC),
            Periodicite.MENSUELLE,
            datetime(2028, 2, 29, tzinfo=UTC),
        ),
        (
            datetime(2027, 12, 15, tzinfo=UTC),
            Periodicite.MENSUELLE,
            datetime(2028, 1, 15, tzinfo=UTC),
        ),
        (
            datetime(2028, 2, 29, tzinfo=UTC),
            Periodicite.ANNUELLE,
            datetime(2029, 2, 28, tzinfo=UTC),
        ),
        (INSTANT, Periodicite.ANNUELLE, INSTANT.replace(year=2028)),
    ],
)
def test_ajouter_periode(debut, periodicite, fin):
    assert ajouter_periode(debut, periodicite) == fin


def abonnement(statut, fin_periode=None, renouvellement_auto=True):
    return SimpleNamespace(
        statut=statut, fin_periode=fin_periode, renouvellement_auto=renouvellement_auto
    )


def test_periode_a_payer():
    assert periode_a_payer(abonnement(E), INSTANT) == (INSTANT, MotifPaiement.PREMIERE_PERIODE)
    assert periode_a_payer(abonnement(S), INSTANT) == (INSTANT, MotifPaiement.REPRISE)
    echu = INSTANT - timedelta(days=2)
    assert periode_a_payer(abonnement(A, echu), INSTANT) == (echu, MotifPaiement.RENOUVELLEMENT)
    assert periode_a_payer(abonnement(A, INSTANT + timedelta(days=1)), INSTANT) is None
    assert periode_a_payer(abonnement(A, echu, renouvellement_auto=False), INSTANT) is None
    assert periode_a_payer(abonnement(R), INSTANT) is None
    assert periode_a_payer(abonnement(N), INSTANT) is None


def test_moyen_utilisable():
    carte = SimpleNamespace(actif=True, annee_expiration=2027, mois_expiration=5)
    assert moyen_utilisable(carte, INSTANT)  # valable jusqu'à la fin du mois
    carte.mois_expiration = 4
    assert not moyen_utilisable(carte, INSTANT)
    carte.annee_expiration, carte.actif = 2030, False
    assert not moyen_utilisable(carte, INSTANT)


# ---- prestataire


def test_simulateur_idempotent_et_sans_numero_de_carte():
    simulateur = SimulateurHorsLigne()
    moyen = simulateur.enregistrer_moyen("sim_ok_4242")
    assert moyen.derniers_chiffres == "4242" and "4242" not in moyen.jeton
    premier = simulateur.debiter("REF-1", 799, moyen.jeton)
    second = simulateur.debiter("REF-1", 799, moyen.jeton)
    assert premier == second and premier.statut is StatutDebit.REUSSI
    assert simulateur.debits[moyen.jeton] == 1
    assert simulateur.consulter("REF-1") == premier
    assert simulateur.consulter("REF-INCONNUE") is None
    with pytest.raises(MoyenRefuse):
        simulateur.enregistrer_moyen("4242424242424242")


def test_simulateur_refus_injoignable_et_reponse_perdue():
    simulateur = SimulateurHorsLigne()
    fonds = simulateur.enregistrer_moyen("sim_fonds_0002").jeton
    refus = simulateur.debiter("REF-F", 799, fonds)
    assert refus.statut is StatutDebit.REFUSE and refus.code_refus == "FONDS_INSUFFISANTS"

    injoignable = simulateur.enregistrer_moyen("sim_injoignable_0003").jeton
    with pytest.raises(PrestataireInjoignable):
        simulateur.debiter("REF-I", 799, injoignable)
    assert simulateur.consulter("REF-I") is None  # rien débité

    perdu = simulateur.enregistrer_moyen("sim_perdu_0004").jeton
    with pytest.raises(PrestataireInjoignable):
        simulateur.debiter("REF-P", 799, perdu)
    assert simulateur.consulter("REF-P").statut is StatutDebit.REUSSI  # débité quand même
    assert simulateur.debiter("REF-P", 799, perdu).statut is StatutDebit.REUSSI
    assert simulateur.debits[perdu] == 1

    simulateur.panne = True
    with pytest.raises(PrestataireInjoignable):
        simulateur.consulter("REF-P")


def test_choix_du_prestataire():
    assert isinstance(creer_prestataire("aucun", "developpement"), PrestataireAucun)
    assert isinstance(creer_prestataire("inconnu", "developpement"), PrestataireAucun)
    assert isinstance(creer_prestataire("simulateur", "production"), PrestataireAucun)
    assert isinstance(creer_prestataire("simulateur", "developpement"), SimulateurHorsLigne)


@pytest.mark.parametrize("numero", ["4242424242424242", "4242-4242-4242-4242", "4111111111111"])
def test_numero_de_carte_refuse(numero):
    with pytest.raises(ValidationError):
        NouveauMoyen(jeton=numero)
    assert NouveauMoyen(jeton="sim_ok_4242").jeton == "sim_ok_4242"


# ---- facture PDF


def facture(**champs):
    valeurs = {
        "numero": "F-2027-000001",
        "date_emission": INSTANT,
        "emetteur": "AutoPed\n1 rue Fictive",
        "client": "Élise Martin",
        "designation": "Abonnement « Essentiel » (mois), du 12/05/2027 au 12/06/2027",
        "quantite": 1,
        "montant_ht_centimes": 666,
        "taux_tva": Decimal("20.00"),
        "montant_tva_centimes": 133,
        "montant_ttc_centimes": 799,
        "mentions": "Facture acquittée (parenthèses) \\ échappées.",
    }
    return SimpleNamespace(**(valeurs | champs))


def test_facture_pdf_deterministe():
    contenu = pdf_facture(facture())
    assert contenu.startswith(b"%PDF-1.4") and contenu.rstrip().endswith(b"%%EOF")
    assert contenu == pdf_facture(facture())  # même facture, même PDF
    assert b"F-2027-000001" in contenu
    assert "7,99 €".replace(" ", " ").encode("cp1252") in contenu
    assert "Élise".encode("cp1252") in contenu
    assert b"\\(parenth" in contenu  # parenthèses échappées
    debut = contenu.index(b"xref")
    assert contenu[contenu.index(b"startxref") + 10 :].split()[0] == str(debut).encode()


def test_taux_affiche():
    assert taux(Decimal("20.00")) == "20"
    assert taux(Decimal("5.50")) == "5,5"
