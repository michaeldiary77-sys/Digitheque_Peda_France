"""T-S14-10 — paiement : réussite, refus, injoignable, renouvellement, facture (simulateur)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.config import parametres
from app.services.authentification import maintenant
from app.services.prestataire import SimulateurHorsLigne
from tests.test_abonnements import apprenant_majeur, creer_offre, publier_cgv, souscrire
from tests.test_droits_administration import creer_admin


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def ouverts(monkeypatch):
    ouverts = replace(parametres, abonnements_ouverts=True)
    monkeypatch.setattr("app.services.abonnements.parametres", ouverts)
    monkeypatch.setattr("app.routers.abonnements.parametres", ouverts)


@pytest.fixture()
def simulateur():
    """Un simulateur neuf par test, à la place de PAIEMENT_PRESTATAIRE (« aucun » par défaut)."""
    from app.main import app
    from app.routers.paiements import prestataire_paiement

    instance = SimulateurHorsLigne()
    app.dependency_overrides[prestataire_paiement] = lambda: instance
    yield instance
    app.dependency_overrides.pop(prestataire_paiement, None)


@pytest.fixture()
def abonne(nouveau_client, admin, ouverts):
    """Un apprenant majeur avec un abonnement mensuel EN_ATTENTE_PAIEMENT (7,99 € TTC)."""
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    compte = apprenant_majeur(nouveau_client)
    reponse = souscrire(compte["http"], offre, version)
    assert reponse.status_code == 201, reponse.text
    return {**compte, "abonnement": reponse.json()["id_abonnement"]}


def carte(http, jeton: str) -> str:
    reponse = http.post("/moyens-paiement", json={"jeton": jeton})
    assert reponse.status_code == 201, reponse.text
    return reponse.json()["id_moyen_paiement"]


def payer(compte, id_moyen: str):
    return compte["http"].post(
        f"/souscriptions/{compte['abonnement']}/paiement", json={"id_moyen_paiement": id_moyen}
    )


def abonnement(compte) -> dict:
    (vue,) = [
        a
        for a in compte["http"].get("/souscriptions").json()
        if a["id_abonnement"] == compte["abonnement"]
    ]
    return vue


def paiements(compte) -> list[dict]:
    return compte["http"].get(f"/souscriptions/{compte['abonnement']}/paiements").json()


def sql(moteur, requete: str, **valeurs) -> None:
    with moteur.begin() as connexion:
        connexion.execute(text(requete), valeurs)


def echu(moteur, compte, **colonnes) -> None:
    """Fait arriver l'abonnement à échéance (fin de période passée d'une heure)."""
    sets = ", ".join(
        ["fin_periode = now() - interval '1 hour'"] + [f"{c} = :{c}" for c in colonnes]
    )
    sql(
        moteur,
        f"UPDATE abonnement SET {sets} WHERE id_abonnement = :a",
        a=compte["abonnement"],
        **colonnes,
    )


def date(valeur: str) -> datetime:
    return datetime.fromisoformat(valeur)


# ---- moyens de paiement (T-S14-03 : aucun numéro de carte)


def test_carte_par_jeton_jamais_par_numero(abonne, nouveau_client, moteur, simulateur):
    http = abonne["http"]
    assert http.post("/moyens-paiement", json={"jeton": "4242424242424242"}).status_code == 422
    assert http.post("/moyens-paiement", json={"jeton": "jeton_inconnu"}).status_code == 422
    id_moyen = carte(http, "sim_ok_4242")
    (vue,) = http.get("/moyens-paiement").json()
    assert vue["derniers_chiffres"] == "4242" and vue["marque"] == "VISA"
    assert "jeton_prestataire" not in vue
    with moteur.connect() as connexion:
        jeton = connexion.scalar(
            text("SELECT jeton_prestataire FROM moyen_paiement WHERE id_moyen_paiement = :m"),
            {"m": id_moyen},
        )
    assert "4242" not in jeton
    with pytest.raises(Exception), moteur.begin() as connexion:  # noqa: B017
        connexion.execute(text("UPDATE moyen_paiement SET jeton_prestataire = '4242424242424242'"))
    autre = apprenant_majeur(nouveau_client)
    route = f"/moyens-paiement/{id_moyen}/desactivation"
    assert autre["http"].post(route).status_code == 404
    assert http.post(route).json()["actif"] is False


def test_paiement_indisponible_sans_prestataire(abonne):
    """PAIEMENT_PRESTATAIRE vaut « aucun » par défaut : 503, rien n'est créé."""
    reponse = abonne["http"].post("/moyens-paiement", json={"jeton": "sim_ok_4242"})
    assert reponse.status_code == 503


# ---- paiement réussi, facture (T-S14-05, T-S14-07)


def test_paiement_reussi_active_et_facture(abonne, admin, moteur, simulateur):
    id_moyen = carte(abonne["http"], "sim_ok_4242")
    reponse = payer(abonne, id_moyen)
    assert reponse.status_code == 201, reponse.text
    paiement = reponse.json()
    assert paiement["statut"] == "REUSSI" and paiement["motif"] == "PREMIERE_PERIODE"
    assert paiement["montant_ttc_centimes"] == 799 and paiement["id_facture"]
    vue = abonnement(abonne)
    assert vue["statut"] == "ACTIF" and vue["date_debut"]
    assert date(vue["fin_periode"]) - date(vue["date_debut"]) >= timedelta(days=28)
    assert payer(abonne, id_moyen).status_code == 409  # rien à payer avant l'échéance

    (facture,) = abonne["http"].get("/factures").json()
    assert facture["numero"].startswith(f"F-{maintenant().year}-")
    assert facture["montant_ht_centimes"] + facture["montant_tva_centimes"] == 799
    assert "4242" in facture["mentions"] and "acquittée" in facture["mentions"]
    route = f"/factures/{facture['id_facture']}"
    assert abonne["http"].get(route).json()["numero"] == facture["numero"]
    pdf = abonne["http"].get(f"{route}/pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF") and facture["numero"].encode() in pdf.content
    assert facture["numero"] in pdf.headers["content-disposition"]
    assert abonne["http"].get(f"{route}/pdf").content == pdf.content

    # Facture jamais modifiée ni supprimée (déclencheur facture_immuable).
    for requete in (
        "UPDATE facture SET montant_ttc_centimes = 1 WHERE id_facture = :f",
        "DELETE FROM facture WHERE id_facture = :f",
    ):
        with pytest.raises(Exception, match="facture"), moteur.begin() as connexion:
            connexion.execute(text(requete), {"f": facture["id_facture"]})
    assert abonne["http"].get(route).json() == facture

    journal = admin["http"].get("/admin/journal", params={"type_evenement": "PAIEMENT"}).json()
    assert "PAIEMENT_REUSSI" in [e["action"] for e in journal["evenements"]]
    assert any(
        f["id_facture"] == facture["id_facture"]
        for f in admin["http"].get("/admin/factures").json()
    )


def test_seul_le_souscripteur_paie_et_voit(abonne, nouveau_client, simulateur):
    id_moyen = carte(abonne["http"], "sim_ok_4242")
    autre = apprenant_majeur(nouveau_client)
    autre_carte = carte(autre["http"], "sim_ok_1111")
    intrus = {**autre, "abonnement": abonne["abonnement"]}
    assert payer(intrus, autre_carte).status_code == 404
    assert payer(abonne, autre_carte).status_code == 404  # carte d'un autre
    assert payer(abonne, id_moyen).status_code == 201
    (facture,) = abonne["http"].get("/factures").json()
    assert autre["http"].get("/factures").json() == []
    assert autre["http"].get(f"/factures/{facture['id_facture']}").status_code == 404
    assert autre["http"].get(f"/factures/{facture['id_facture']}/pdf").status_code == 404


# ---- refus et prestataire injoignable (T-S14-05, T-S14-06)


def test_paiement_refuse(abonne, admin, simulateur):
    refusee = payer(abonne, carte(abonne["http"], "sim_fonds_0002"))
    assert refusee.status_code == 402
    assert refusee.headers["x-code-refus"] == "FONDS_INSUFFISANTS"
    assert abonnement(abonne)["statut"] == "EN_ATTENTE_PAIEMENT"
    assert abonne["http"].get("/factures").json() == []
    assert payer(abonne, carte(abonne["http"], "sim_ok_4242")).status_code == 201
    assert [p["statut"] for p in paiements(abonne)] == ["REUSSI", "REFUSE"]
    journal = admin["http"].get("/admin/journal", params={"type_evenement": "ECHEC_PAIEMENT"})
    assert "PAIEMENT_REFUSE" in [e["action"] for e in journal.json()["evenements"]]


def test_reponse_perdue_pas_de_double_debit(abonne, simulateur):
    """Le prestataire débite mais la réponse se perd : la tentative suivante confirme le
    débit trouvé chez le prestataire, sans débiter une seconde fois."""
    id_moyen = carte(abonne["http"], "sim_perdu_4242")
    premiere = payer(abonne, id_moyen)
    assert premiere.status_code == 503 and premiere.headers["retry-after"] == "60"
    assert [p["statut"] for p in paiements(abonne)] == ["EN_COURS"]
    annulation = abonne["http"].post(f"/souscriptions/{abonne['abonnement']}/annulation")
    assert annulation.status_code == 409  # paiement en cours de vérification

    seconde = payer(abonne, id_moyen)
    assert seconde.status_code == 201 and seconde.json()["statut"] == "REUSSI"
    assert seconde.json()["reference"] == premiere_reference(abonne)
    assert sum(simulateur.debits.values()) == 1
    assert len(paiements(abonne)) == 1 and abonnement(abonne)["statut"] == "ACTIF"
    assert len(abonne["http"].get("/factures").json()) == 1


def premiere_reference(compte) -> str:
    (paiement,) = paiements(compte)
    return paiement["reference"]


def test_prestataire_en_panne_puis_retabli(abonne, simulateur):
    id_moyen = carte(abonne["http"], "sim_ok_4242")
    simulateur.panne = True
    assert payer(abonne, id_moyen).status_code == 503
    assert payer(abonne, id_moyen).status_code == 503  # toujours en panne : rien ne bouge
    assert [p["statut"] for p in paiements(abonne)] == ["EN_COURS"]
    simulateur.panne = False
    reponse = payer(abonne, id_moyen)
    assert reponse.status_code == 201
    assert sorted(p["statut"] for p in paiements(abonne)) == ["NON_ABOUTI", "REUSSI"]
    assert sum(simulateur.debits.values()) == 1


def test_carte_injoignable_aucun_debit(abonne, simulateur):
    id_moyen = carte(abonne["http"], "sim_injoignable_0003")
    assert payer(abonne, id_moyen).status_code == 503
    assert payer(abonne, id_moyen).status_code == 503
    assert sorted(p["statut"] for p in paiements(abonne)) == ["EN_COURS", "NON_ABOUTI"]
    assert simulateur.debits == {}
    assert abonnement(abonne)["statut"] == "EN_ATTENTE_PAIEMENT"


# ---- renouvellement, délai de grâce, suspension (T-S14-06, T-S14-08)


def test_renouvellement_automatique(abonne, admin, moteur, simulateur):
    id_moyen = carte(abonne["http"], "sim_ok_4242")
    assert payer(abonne, id_moyen).status_code == 201
    echu(moteur, abonne)
    echeance = date(abonnement(abonne)["fin_periode"])
    bilan = admin["http"].post("/admin/echeances")
    assert bilan.status_code == 200 and bilan.json()["renouveles"] >= 1
    vue = abonnement(abonne)
    assert vue["statut"] == "ACTIF" and date(vue["fin_periode"]) > maintenant()
    renouvellement = paiements(abonne)[0]
    assert renouvellement["motif"] == "RENOUVELLEMENT"
    assert date(renouvellement["periode_debut"]) == echeance  # la période suit sans trou
    assert len(abonne["http"].get("/factures").json()) == 2

    admin["http"].post("/admin/echeances")  # relancé : rien de plus
    assert len(paiements(abonne)) == 2 and sum(simulateur.debits.values()) == 2


def test_pas_de_renouvellement_si_resilie(abonne, admin, moteur, simulateur):
    assert payer(abonne, carte(abonne["http"], "sim_ok_4242")).status_code == 201
    echu(moteur, abonne, renouvellement_auto=False)
    admin["http"].post("/admin/echeances")
    vue = abonnement(abonne)
    assert vue["statut"] == "RESILIE" and vue["date_fin"] == vue["fin_periode"]
    assert len(paiements(abonne)) == 1 and sum(simulateur.debits.values()) == 1


def test_echec_delai_de_grace_puis_suspension_et_reprise(abonne, admin, moteur, simulateur):
    http = abonne["http"]
    assert payer(abonne, carte(http, "sim_ok_4242")).status_code == 201
    fonds = carte(http, "sim_fonds_0002")
    echu(moteur, abonne, id_moyen_paiement=fonds)  # la carte des renouvellements est refusée

    assert admin["http"].post("/admin/echeances").json()["echecs"] >= 1
    vue = abonnement(abonne)
    assert vue["statut"] == "ACTIF"  # l'accès reste ouvert pendant le délai de grâce
    assert date(vue["date_fin_grace"]) - date(vue["fin_periode"]) == timedelta(days=7)
    assert paiements(abonne)[0]["statut"] == "REFUSE"
    admin["http"].post("/admin/echeances")  # nouvel essai : le délai ne repart pas
    assert abonnement(abonne)["date_fin_grace"] == vue["date_fin_grace"]

    sql(
        moteur,
        "UPDATE abonnement SET date_fin_grace = now() - interval '1 minute' "
        "WHERE id_abonnement = :a",
        a=abonne["abonnement"],
    )
    assert admin["http"].post("/admin/echeances").json()["suspendus"] >= 1
    suspendu = abonnement(abonne)
    assert suspendu["statut"] == "SUSPENDU" and suspendu["date_fin_grace"] is None

    reprise = payer(abonne, carte(http, "sim_ok_5555"))
    assert reprise.status_code == 201 and reprise.json()["motif"] == "REPRISE"
    actif = abonnement(abonne)
    assert actif["statut"] == "ACTIF" and date(actif["fin_periode"]) > maintenant()
    journal = admin["http"].get("/admin/journal", params={"type_evenement": "ECHEC_PAIEMENT"})
    assert "ABONNEMENT_SUSPENDU" in [e["action"] for e in journal.json()["evenements"]]


def test_regularisation_pendant_le_delai_de_grace(abonne, admin, moteur, simulateur):
    http = abonne["http"]
    assert payer(abonne, carte(http, "sim_ok_4242")).status_code == 201
    echu(moteur, abonne, id_moyen_paiement=carte(http, "sim_refus_0001"))
    admin["http"].post("/admin/echeances")
    echeance = abonnement(abonne)["fin_periode"]
    assert abonnement(abonne)["date_fin_grace"]

    regularisation = payer(abonne, carte(http, "sim_ok_6666"))
    assert regularisation.status_code == 201
    assert regularisation.json()["motif"] == "RENOUVELLEMENT"
    assert regularisation.json()["periode_debut"] == echeance
    vue = abonnement(abonne)
    assert vue["statut"] == "ACTIF" and vue["date_fin_grace"] is None


def test_export_rgpd_et_effacement(abonne, simulateur):
    http = abonne["http"]
    assert payer(abonne, carte(http, "sim_ok_4242")).status_code == 201
    export = http.post("/droits-rgpd/acces").json()
    assert len(export["paiements"]) == 1 and len(export["factures"]) == 1
    (moyen,) = export["moyens_paiement"]
    assert "jeton_prestataire" not in moyen
