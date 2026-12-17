"""T-S15-09 — souscription, accès, résiliation, changement d'offre, places, remboursement,
litige et tableau de bord, de bout en bout (simulateur de paiement)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import PerimetreAdministration, Ressource
from app.services.authentification import maintenant
from app.services.prestataire import SimulateurHorsLigne
from scripts.ressources_depart import charger as charger_ressources
from tests.test_abonnements import (
    apprenant_majeur,
    creer_offre,
    publier_cgv,
    souscrire,
)
from tests.test_connexion import connecter
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif
from tests.test_paiements import abonnement, carte, date, echu, paiements, payer, sql
from tests.test_profils import creer_compte

LIVRE = "Fonctions exponentielle et logarithme"  # ressource ABONNE du jeu de départ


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
    from app.main import app
    from app.routers.paiements import prestataire_paiement

    instance = SimulateurHorsLigne()
    app.dependency_overrides[prestataire_paiement] = lambda: instance
    yield instance
    app.dependency_overrides.pop(prestataire_paiement, None)


@pytest.fixture()
def offre(admin) -> dict:
    return creer_offre(admin)


@pytest.fixture()
def version(admin) -> str:
    return publier_cgv(admin)


@pytest.fixture()
def abonne(nouveau_client, offre, version, ouverts, simulateur):
    """Apprenant majeur abonné et payé (7,99 € TTC par mois)."""
    compte = apprenant_majeur(nouveau_client)
    reponse = souscrire(compte["http"], offre, version)
    assert reponse.status_code == 201, reponse.text
    compte = {**compte, "abonnement": reponse.json()["id_abonnement"]}
    compte["carte"] = carte(compte["http"], "sim_ok_4242")
    return compte


@pytest.fixture()
def livre(moteur) -> str:
    with Session(moteur) as session:
        charger_ressources(session)
        session.commit()
        return str(session.scalar(select(Ressource.id_ressource).where(Ressource.titre == LIVRE)))


def lire(compte, livre: str):
    return compte["http"].get(f"/ressources/{livre}")


def code_acces(reponse) -> str | None:
    return reponse.headers.get("x-code-acces")


def route(compte, suite: str) -> str:
    return f"/souscriptions/{compte['abonnement']}/{suite}"


# ---- accès « abonnés » (T-S15-06)


def test_acces_paye_puis_resiliation_jusqu_a_l_echeance(abonne, admin, moteur, livre):
    http = abonne["http"]
    assert code_acces(lire(abonne, livre)) == "ABONNEMENT_REQUIS"  # en attente de paiement
    assert payer(abonne, abonne["carte"]).status_code == 201
    assert lire(abonne, livre).status_code == 200
    catalogue = http.get("/ressources", params={"mention": "ABONNES", "limite": 100}).json()
    assert all(r["accessible"] for r in catalogue["ressources"])

    resiliee = http.post(route(abonne, "resiliation"))
    assert resiliee.status_code == 200 and resiliee.json()["statut"] == "ACTIF"
    assert resiliee.json()["renouvellement_auto"] is False
    assert http.post(route(abonne, "resiliation")).status_code == 409  # déjà demandée
    assert lire(abonne, livre).status_code == 200  # accès maintenu jusqu'à l'échéance
    assert http.post(route(abonne, "resiliation/annulation")).json()["renouvellement_auto"]
    http.post(route(abonne, "resiliation"))

    echu(moteur, abonne)  # échéance passée, avant même le traitement quotidien
    assert code_acces(lire(abonne, livre)) == "ABONNEMENT_REQUIS"
    assert http.post(route(abonne, "resiliation/annulation")).status_code == 409
    admin["http"].post("/admin/echeances")
    assert abonnement(abonne)["statut"] == "RESILIE"
    assert len(paiements(abonne)) == 1  # aucun renouvellement
    journal = admin["http"].get("/admin/journal", params={"type_evenement": "RESILIATION"})
    actions = {e["action"] for e in journal.json()["evenements"]}
    assert {"RESILIATION_DEMANDEE", "RESILIATION_ANNULEE", "ABONNEMENT_TERMINE"} <= actions


def test_suspendu_acces_payant_refuse(abonne, admin, moteur, livre):
    http = abonne["http"]
    assert payer(abonne, abonne["carte"]).status_code == 201
    echu(moteur, abonne, id_moyen_paiement=carte(http, "sim_fonds_0002"))
    admin["http"].post("/admin/echeances")
    assert lire(abonne, livre).status_code == 200  # délai de grâce
    sql(
        moteur,
        "UPDATE abonnement SET date_fin_grace = now() - interval '1 minute' "
        "WHERE id_abonnement = :a",
        a=abonne["abonnement"],
    )
    assert code_acces(lire(abonne, livre)) == "ABONNEMENT_SUSPENDU"  # sans attendre le job
    admin["http"].post("/admin/echeances")
    refus = lire(abonne, livre)
    assert refus.status_code == 403 and code_acces(refus) == "ABONNEMENT_SUSPENDU"
    assert "suspendu" in refus.json()["detail"]
    assert http.get(f"/ressources/{livre}").status_code == 403
    resiliee = http.post(route(abonne, "resiliation"))  # suspendu : immédiat
    assert resiliee.json()["statut"] == "RESILIE" and resiliee.json()["date_fin"]
    assert code_acces(lire(abonne, livre)) == "ABONNEMENT_REQUIS"


def test_seul_le_souscripteur_gere(abonne, nouveau_client):
    payer(abonne, abonne["carte"])
    autre = apprenant_majeur(nouveau_client)
    intrus = {**autre, "abonnement": abonne["abonnement"]}
    assert autre["http"].post(route(intrus, "resiliation")).status_code == 404


# ---- changement d'offre et carte (T-S15-03)


def test_changement_d_offre_a_l_echeance(abonne, admin, moteur):
    http = abonne["http"]
    assert payer(abonne, abonne["carte"]).status_code == 201
    annuelle = creer_offre(admin, periodicite="ANNUELLE", prix_ht_centimes=6658)
    etab = creer_offre(admin, type_titulaire="ETABLISSEMENT", nombre_places=5)
    assert (
        http.post(
            route(abonne, "changement-offre"), json={"id_offre": etab["id_offre"]}
        ).status_code
        == 422
    )
    demande = http.post(route(abonne, "changement-offre"), json={"id_offre": annuelle["id_offre"]})
    assert (
        demande.status_code == 200 and demande.json()["id_offre_suivante"] == annuelle["id_offre"]
    )
    assert demande.json()["prix_ttc_centimes"] == 799  # rien ne change avant l'échéance
    assert (
        http.post(route(abonne, "changement-offre/annulation")).json()["id_offre_suivante"] is None
    )
    assert http.post(route(abonne, "changement-offre/annulation")).status_code == 409
    http.post(route(abonne, "changement-offre"), json={"id_offre": annuelle["id_offre"]})

    echu(moteur, abonne)
    admin["http"].post("/admin/echeances")
    vue = abonnement(abonne)
    assert vue["id_offre"] == annuelle["id_offre"] and vue["id_offre_suivante"] is None
    assert vue["periodicite"] == "ANNUELLE" and vue["prix_ttc_centimes"] == 7990
    renouvellement = paiements(abonne)[0]
    assert renouvellement["montant_ttc_centimes"] == 7990
    duree = date(renouvellement["periode_fin"]) - date(renouvellement["periode_debut"])
    assert duree >= timedelta(days=365)


def test_carte_des_renouvellements(abonne, admin, moteur):
    http = abonne["http"]
    assert payer(abonne, abonne["carte"]).status_code == 201
    fonds = carte(http, "sim_fonds_0002")
    assert (
        http.put(route(abonne, "moyen-paiement"), json={"id_moyen_paiement": fonds}).status_code
        == 200
    )
    echu(moteur, abonne)
    admin["http"].post("/admin/echeances")
    assert paiements(abonne)[0]["statut"] == "REFUSE"
    assert abonnement(abonne)["date_fin_grace"]
    nouvelle = carte(http, "sim_ok_7777")
    http.put(route(abonne, "moyen-paiement"), json={"id_moyen_paiement": nouvelle})
    admin["http"].post("/admin/echeances")
    assert paiements(abonne)[0]["statut"] == "REUSSI"
    assert abonnement(abonne)["date_fin_grace"] is None
    http.post(f"/moyens-paiement/{fonds}/desactivation")
    desactivee = http.put(route(abonne, "moyen-paiement"), json={"id_moyen_paiement": fonds})
    assert desactivee.status_code == 422


# ---- rétractation, remboursement, avoir (T-S15-05)


def test_retractation_rembourse_et_resilie(abonne, simulateur, livre):
    http = abonne["http"]
    assert payer(abonne, abonne["carte"]).status_code == 201
    (facture,) = http.get("/factures").json()
    reponse = http.post(route(abonne, "retractation"))
    assert reponse.status_code == 201, reponse.text
    remboursement = reponse.json()
    assert remboursement["statut"] == "REUSSI" and remboursement["montant_centimes"] == 799
    assert remboursement["motif"] == "RETRACTATION" and remboursement["id_avoir"]
    vue = abonnement(abonne)
    assert vue["statut"] == "RESILIE" and vue["renouvellement_auto"] is False
    assert code_acces(lire(abonne, livre)) == "ABONNEMENT_REQUIS"
    assert sum(simulateur.rembourse.values()) == 799

    (avoir,) = http.get("/avoirs").json()
    assert avoir["numero"].startswith(f"A-{maintenant().year}-")
    assert avoir["id_facture"] == facture["id_facture"]
    assert (avoir["montant_ht_centimes"], avoir["montant_ttc_centimes"]) == (666, 799)
    assert facture["numero"] in avoir["mentions"] and "inchangée" in avoir["mentions"]
    assert http.get(f"/factures/{facture['id_facture']}").json() == facture  # inchangée
    pdf = http.get(f"/avoirs/{avoir['id_avoir']}/pdf")
    assert pdf.headers["content-type"] == "application/pdf" and b"AVOIR A-" in pdf.content
    assert http.post(route(abonne, "retractation")).status_code == 409


def test_retractation_hors_delai(abonne, moteur):
    assert payer(abonne, abonne["carte"]).status_code == 201
    sql(
        moteur,
        "UPDATE paiement SET date_reglement = now() - interval '15 days' WHERE id_abonnement = :a",
        a=abonne["abonnement"],
    )
    refus = abonne["http"].post(route(abonne, "retractation"))
    assert refus.status_code == 409 and "délai" in refus.json()["detail"]
    assert abonnement(abonne)["statut"] == "ACTIF"


def test_remboursement_partiel_plafonne(abonne, admin, moteur, simulateur):
    assert payer(abonne, abonne["carte"]).status_code == 201
    (paiement,) = paiements(abonne)
    route_admin = f"/admin/paiements/{paiement['id_paiement']}/remboursement"
    partiel = admin["http"].post(
        route_admin, json={"montant_centimes": 300, "commentaire": "geste"}
    )
    assert partiel.status_code == 201, partiel.text
    assert partiel.json()["motif"] == "GESTE_COMMERCIAL"
    trop = admin["http"].post(route_admin, json={"montant_centimes": 600})
    assert trop.status_code == 422 and "4,99" in trop.json()["detail"]
    reste = admin["http"].post(route_admin, json={"motif": "ERREUR"})
    assert reste.json()["montant_centimes"] == 499
    assert admin["http"].post(route_admin, json={}).status_code == 422  # plus rien
    assert simulateur.rembourse[f"sim-{paiement['reference']}"] == 799

    avoirs = abonne["http"].get("/avoirs").json()
    assert sorted(a["montant_ttc_centimes"] for a in avoirs) == [300, 499]
    assert sum(a["montant_ht_centimes"] for a in avoirs) == 666  # 250 + 416
    assert all("partiel" in a["designation"] for a in avoirs)
    with pytest.raises(Exception, match="avoir"), moteur.begin() as connexion:
        connexion.execute(
            text("DELETE FROM avoir WHERE id_avoir = :a"), {"a": avoirs[0]["id_avoir"]}
        )
    journal = admin["http"].get("/admin/journal", params={"type_evenement": "REMBOURSEMENT"})
    assert "REMBOURSEMENT_REUSSI" in [e["action"] for e in journal.json()["evenements"]]
    assert abonne["http"].post(route_admin, json={}).status_code == 403  # réservé


def test_remboursement_prestataire_injoignable(abonne, admin, simulateur):
    assert payer(abonne, abonne["carte"]).status_code == 201
    (paiement,) = paiements(abonne)
    route_admin = f"/admin/paiements/{paiement['id_paiement']}/remboursement"
    simulateur.panne = True
    assert admin["http"].post(route_admin, json={}).status_code == 503
    assert admin["http"].post(route_admin, json={}).status_code == 503
    simulateur.panne = False
    reponse = admin["http"].post(route_admin, json={})
    assert reponse.status_code == 201 and reponse.json()["montant_centimes"] == 799
    statuts = sorted(
        r["statut"]
        for r in admin["http"].get("/admin/remboursements").json()
        if r["id_paiement"] == paiement["id_paiement"]
    )
    assert statuts == ["NON_ABOUTI", "REUSSI"]
    assert sum(simulateur.rembourse.values()) == 799


def test_litige_perdu_suspend(abonne, admin, livre):
    assert payer(abonne, abonne["carte"]).status_code == 201
    (paiement,) = paiements(abonne)
    corps = {
        "id_paiement": paiement["id_paiement"],
        "reference_prestataire": f"DSP-{paiement['reference'][-8:]}",
        "motif": "Contestation du titulaire de la carte",
        "montant_centimes": 799,
    }
    litige = admin["http"].post("/admin/litiges", json=corps)
    assert litige.status_code == 201 and litige.json()["statut"] == "OUVERT"
    assert admin["http"].post("/admin/litiges", json=corps).status_code == 409
    cloture = f"/admin/litiges/{litige.json()['id_litige']}/cloture"
    assert admin["http"].post(cloture, json={"issue": "PERDU"}).json()["statut"] == "PERDU"
    assert admin["http"].post(cloture, json={"issue": "GAGNE"}).status_code == 409
    assert abonnement(abonne)["statut"] == "SUSPENDU"
    assert code_acces(lire(abonne, livre)) == "ABONNEMENT_SUSPENDU"
    (avoir,) = abonne["http"].get("/avoirs").json()
    assert avoir["montant_ttc_centimes"] == 799 and "contestation" in avoir["designation"]


# ---- places de l'établissement et groupes (T-S15-04, C24)


def administrateur_etablissement(nouveau_client, admin) -> dict:
    compte = creer_compte(nouveau_client, "PARENT")
    route_role = f"/admin/comptes/{compte['id_utilisateur']}/role"
    admin["http"].put(route_role, json={"role": "ADMINISTRATEUR_ETABLISSEMENT"})
    http = nouveau_client()
    connecter(http, compte["email"])
    profil = http.put(
        "/profil/etablissement",
        json={
            "fonction": "DIRECTEUR",
            "attestation_habilitation": True,
            "etablissement": {
                "nom": "Collège fictif",
                "type_etablissement": "COLLEGE",
                "adresse": "1 rue de l'Exemple",
                "ville": "Antananarivo",
                "pays": "mg",
            },
        },
    )
    assert profil.status_code == 200, profil.text
    return {**compte, "http": http}


def test_places_par_apprenant_et_par_groupe(
    nouveau_client, admin, version, ouverts, simulateur, livre
):
    offre = creer_offre(admin, type_titulaire="ETABLISSEMENT", nombre_places=2)
    directeur = administrateur_etablissement(nouveau_client, admin)
    http = directeur["http"]
    assert http.get("/etablissement/places").status_code == 404  # pas encore d'abonnement
    souscription = souscrire(http, offre, version)
    assert souscription.status_code == 201
    compte = {**directeur, "abonnement": souscription.json()["id_abonnement"]}
    assert payer(compte, carte(http, "sim_ok_4242")).status_code == 201
    (facture,) = http.get("/factures").json()
    assert "Collège fictif" in facture["client"] and "40 €" in facture["mentions"]

    eleves = [apprenant_actif(nouveau_client) for _ in range(4)]
    a, b, c, d = eleves
    assert code_acces(lire(a, livre)) == "ABONNEMENT_REQUIS"
    place = http.post("/etablissement/places", json={"email": a["email"]})
    assert place.status_code == 201 and place.json()["nom"] == "Rakoto"
    assert lire(a, livre).status_code == 200  # la place ouvre l'accès
    assert http.post("/etablissement/places", json={"email": a["email"]}).status_code == 409

    enseignant = enseignant_actif(nouveau_client)["http"]
    grand = creer_groupe(enseignant, "Grand groupe")
    for eleve in (b, c):
        assert ajouter(enseignant, grand, eleve).status_code == 204
    depassement = http.post("/etablissement/groupes", json={"id_groupe": grand["id_groupe"]})
    assert depassement.status_code == 409 and "Dépassement" in depassement.json()["detail"]
    assert http.get("/etablissement/places").json()["attribuees"] == 1  # rien d'attribué

    petit = creer_groupe(enseignant, "Petit groupe")
    ajouter(enseignant, petit, b)
    rattache = http.post("/etablissement/groupes", json={"id_groupe": petit["id_groupe"]})
    assert rattache.json() == {"places": 1}
    assert enseignant.get(f"/groupes/{petit['id_groupe']}").json()["rattache_abonnement"]
    assert lire(b, livre).status_code == 200
    vue = http.get("/etablissement/places").json()
    assert vue["attribuees"] == 2 and vue["nombre_places"] == 2
    assert http.post("/etablissement/places", json={"email": d["email"]}).status_code == 409
    assert ajouter(enseignant, petit, c).status_code == 204  # membre, sans place
    assert code_acces(lire(c, livre)) == "ABONNEMENT_REQUIS"

    # Changement vers une offre trop petite : dépassement refusé.
    une_place = creer_offre(admin, type_titulaire="ETABLISSEMENT", nombre_places=1)
    trop_petite = http.post(
        route(compte, "changement-offre"), json={"id_offre": une_place["id_offre"]}
    )
    assert trop_petite.status_code == 409

    # Retirer B du groupe libère sa place ; détacher le groupe libère les autres.
    enseignant.delete(f"/groupes/{petit['id_groupe']}/apprenants/{b['id_utilisateur']}")
    assert code_acces(lire(b, livre)) == "ABONNEMENT_REQUIS"
    assert http.get("/etablissement/places").json()["attribuees"] == 1
    ajouter(enseignant, petit, d)  # nouveau membre : place libre attribuée
    assert lire(d, livre).status_code == 200
    assert http.delete(f"/etablissement/groupes/{petit['id_groupe']}").json() == {"places": 1}
    numero = http.get("/etablissement/places").json()["places"][0]["numero"]
    assert http.delete(f"/etablissement/places/{numero}").status_code == 204
    assert http.get("/etablissement/places").json()["attribuees"] == 0
    assert a["http"].get("/etablissement/places").status_code == 403  # réservé


def test_depart_d_un_enseignant_libere_les_places(
    nouveau_client, admin, version, ouverts, simulateur, boite_courriel
):
    """0021 : les classes d'un enseignant qui quitte l'équipe sont détachées."""
    offre = creer_offre(admin, type_titulaire="ETABLISSEMENT", nombre_places=2)
    directeur = administrateur_etablissement(nouveau_client, admin)["http"]
    assert souscrire(directeur, offre, version).status_code == 201
    prof = enseignant_actif(nouveau_client)
    classe = creer_groupe(prof["http"], "6e B")
    ajouter(prof["http"], classe, apprenant_actif(nouveau_client))
    directeur.post("/etablissement/equipe", json={"emails": [prof["email"]]})
    (invitation,) = prof["http"].get("/enseignant/etablissements").json()
    route_membre = f"/enseignant/etablissements/{invitation['id_membre']}"
    prof["http"].post(f"{route_membre}/acceptation")

    rattache = directeur.post("/etablissement/groupes", json={"id_groupe": classe["id_groupe"]})
    assert rattache.json() == {"places": 1}
    assert directeur.get("/etablissement/equipe").json()["classes"][0]["rattachee"] is True
    assert prof["http"].delete(route_membre).status_code == 204
    assert directeur.get("/etablissement/places").json()["attribuees"] == 0


# ---- tableau de bord (T-S15-07)


def test_tableau_de_bord_reserve_a_l_administrateur(abonne, admin, nouveau_client, moteur):
    assert payer(abonne, abonne["carte"]).status_code == 201
    bord = admin["http"].get("/admin/tableau-de-bord")
    assert bord.status_code == 200, bord.text
    donnees = bord.json()
    assert donnees["abonnements_par_statut"]["ACTIF"] >= 1
    assert donnees["encaisse_total_centimes"] >= 799 and donnees["encaisse_mois_centimes"] >= 799
    assert any(e["action"] == "PAIEMENT_REUSSI" for e in donnees["derniers_evenements"])
    sans = creer_admin(nouveau_client, moteur, perimetre=[PerimetreAdministration.COMPTES_ROLES])
    assert sans["http"].get("/admin/tableau-de-bord").status_code == 403
    assert abonne["http"].get("/admin/tableau-de-bord").status_code == 403
    assert nouveau_client().get("/admin/tableau-de-bord").status_code == 401


def test_export_rgpd_remboursements_et_avoirs(abonne):
    assert payer(abonne, abonne["carte"]).status_code == 201
    abonne["http"].post(route(abonne, "retractation"))
    export = abonne["http"].post("/droits-rgpd/acces").json()
    assert len(export["remboursements"]) == 1 and len(export["avoirs"]) == 1
    assert len(export["places"]) == 1
