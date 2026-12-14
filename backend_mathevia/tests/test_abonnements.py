"""T-S13-08 — offres, CGV et souscription de bout en bout (abonnements ouverts)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import parametres
from app.models import PerimetreAdministration
from app.services.authentification import maintenant
from scripts.offres_depart import charger as charger_offres
from tests.test_connexion import connecter
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_famille_tuteur import parent_de
from tests.test_profils import creer_compte, profil_apprenant

CONTENU_CGV = "Article 1 — Objet. Les présentes conditions régissent l'abonnement. " * 3


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


@pytest.fixture()
def ouverts(monkeypatch):
    """Drapeau ABONNEMENTS_OUVERTS (conditionnel) : vrai pour ces tests."""
    ouverts = replace(parametres, abonnements_ouverts=True)
    monkeypatch.setattr("app.services.abonnements.parametres", ouverts)
    monkeypatch.setattr("app.routers.abonnements.parametres", ouverts)


def publier_cgv(admin, version: str | None = None) -> str:
    version = version or f"v-{maintenant().timestamp()}"
    reponse = admin["http"].post(
        "/admin/cgv",
        json={
            "version": version,
            "contenu": CONTENU_CGV,
            "juriste": "Maître Fictif",
            "date_validation_juridique": (maintenant() - timedelta(days=1)).isoformat(),
        },
    )
    assert reponse.status_code == 201, reponse.text
    return version


def creer_offre(admin, **champs) -> dict:
    code = champs.pop("code", f"TEST_{maintenant().strftime('%H%M%S%f')}")
    corps = {
        "code": code,
        "libelle": "Offre de test",
        "type_titulaire": "PARTICULIER",
        "periodicite": "MENSUELLE",
        "prix_ht_centimes": 666,
        "taux_tva": "20.00",
        **champs,
    }
    reponse = admin["http"].post("/admin/offres", json=corps)
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def apprenant_majeur(nouveau_client) -> dict:
    compte = creer_compte(nouveau_client)
    assert compte["http"].put("/profil/apprenant", json=profil_apprenant(20)).status_code == 200
    return compte


def souscrire(http, offre: dict, version: str | None, acceptees: bool = True, **champs):
    return http.post(
        "/souscriptions",
        json={
            "id_offre": offre["id_offre"],
            "cgv_acceptees": acceptees,
            "version_cgv": version,
            **champs,
        },
    )


def compter(moteur, table: str, **filtre) -> int:
    ((colonne, valeur),) = filtre.items()
    with moteur.connect() as connexion:
        return connexion.scalar(
            text(f"SELECT count(*) FROM {table} WHERE {colonne} = :v"), {"v": valeur}
        )


# ---- offres publiques et administration auditée (T-S13-04)


def test_offres_publiques_prix_ttc(nouveau_client, admin, moteur):
    with Session(moteur) as session:
        charger_offres(session)
        charger_offres(session)  # idempotent
        session.commit()
    catalogue = nouveau_client().get("/offres").json()  # sans connexion
    assert catalogue["souscription_ouverte"] is False  # drapeau fermé par défaut
    offres = {o["code"]: o for o in catalogue["offres"]}
    assert offres["ESSENTIEL_MENSUEL"]["prix_ttc_centimes"] == 799
    assert offres["ESSENTIEL_MENSUEL"]["prix_affiche"] == "7,99 € TTC / mois"
    assert offres["ETABLISSEMENT_30"]["prix_affiche"] == "1 500,00 € TTC / an"
    assert "active" not in offres["ESSENTIEL_MENSUEL"]


def test_administration_des_offres_auditee(nouveau_client, admin, moteur):
    offre = creer_offre(admin, code="AUDIT_OFFRE_1")
    route = f"/admin/offres/{offre['id_offre']}"
    assert admin["http"].post("/admin/offres", json={**offre, "id_offre": None}).status_code == 422
    modifiee = admin["http"].put(
        route,
        json={
            "libelle": "Nouveau",
            "periodicite": "MENSUELLE",
            "prix_ht_centimes": 1000,
            "taux_tva": "20.00",
        },
    )
    assert modifiee.json()["prix_ttc_centimes"] == 1200
    assert admin["http"].post(f"{route}/desactivation").json()["active"] is False
    codes = [o["code"] for o in nouveau_client().get("/offres").json()["offres"]]
    assert "AUDIT_OFFRE_1" not in codes
    trop = {"code": "PARTICULIER_2", "nombre_places": 2}
    assert admin["http"].post("/admin/offres", json={**_corps(), **trop}).status_code == 422

    journal = admin["http"].get("/admin/journal", params={"type_evenement": "OFFRE"}).json()
    actions = [e["action"] for e in journal["evenements"]]
    assert {"OFFRE_CREEE", "OFFRE_MODIFIEE", "OFFRE_DESACTIVEE"} <= set(actions)

    sans_perimetre = creer_admin(
        nouveau_client, moteur, perimetre=[PerimetreAdministration.COMPTES_ROLES]
    )
    assert sans_perimetre["http"].get("/admin/offres").status_code == 403
    apprenant = apprenant_actif(nouveau_client)["http"]
    assert apprenant.post("/admin/offres", json=_corps()).status_code == 403


def _corps() -> dict:
    return {
        "code": "AUTRE_OFFRE",
        "libelle": "Autre",
        "type_titulaire": "PARTICULIER",
        "periodicite": "ANNUELLE",
        "prix_ht_centimes": 100,
        "taux_tva": "20.00",
    }


def test_cgv_versionnees(nouveau_client, admin):
    version = publier_cgv(admin)
    vue = nouveau_client().get("/cgv").json()
    assert vue["version"] == version and vue["contenu"] == CONTENU_CGV
    assert (
        admin["http"]
        .post(
            "/admin/cgv",
            json={
                "version": version,
                "contenu": CONTENU_CGV,
                "juriste": "X Y",
                "date_validation_juridique": maintenant().isoformat(),
            },
        )
        .status_code
        == 409
    )
    futur = {
        "version": "futur",
        "contenu": CONTENU_CGV,
        "juriste": "X Y",
        "date_validation_juridique": (maintenant() + timedelta(days=2)).isoformat(),
    }
    assert admin["http"].post("/admin/cgv", json=futur).status_code == 422
    # Une date sans fuseau horaire est refusée proprement (et non par une erreur 500).
    sans_fuseau = {**futur, "version": "sans-fuseau", "date_validation_juridique": "2026-01-01"}
    assert admin["http"].post("/admin/cgv", json=sans_fuseau).status_code == 422
    suivante = publier_cgv(admin)
    assert nouveau_client().get("/cgv").json()["version"] == suivante


# ---- souscription (T-S13-05, T-S13-06)


def test_souscription_fermee_par_defaut(nouveau_client, admin):
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    reponse = souscrire(apprenant_majeur(nouveau_client)["http"], offre, version)
    assert reponse.status_code == 503


def test_apprenant_majeur_souscrit(nouveau_client, admin, ouverts):
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    compte = apprenant_majeur(nouveau_client)
    reponse = souscrire(compte["http"], offre, version)
    assert reponse.status_code == 201, reponse.text
    abonnement = reponse.json()
    assert abonnement["statut"] == "EN_ATTENTE_PAIEMENT"
    assert abonnement["id_beneficiaire"] == compte["id_utilisateur"]
    assert abonnement["prix_ttc_centimes"] == 799 and abonnement["version_cgv"] == version
    assert abonnement["places_attribuees"] == 1 and abonnement["nombre_places"] == 1
    assert abonnement["date_acceptation_cgv"]
    assert souscrire(compte["http"], offre, version).status_code == 409  # déjà en cours

    # Le prix est figé : une hausse ne change pas l'abonnement.
    admin["http"].put(
        f"/admin/offres/{offre['id_offre']}",
        json={
            "libelle": "Hausse",
            "periodicite": "MENSUELLE",
            "prix_ht_centimes": 2000,
            "taux_tva": "20.00",
        },
    )
    assert compte["http"].get("/souscriptions").json()[0]["prix_ttc_centimes"] == 799
    journal = admin["http"].get("/admin/journal", params={"type_evenement": "SOUSCRIPTION"})
    assert "SOUSCRIPTION_EN_ATTENTE_PAIEMENT" in [e["action"] for e in journal.json()["evenements"]]

    annulee = compte["http"].post(f"/souscriptions/{abonnement['id_abonnement']}/annulation")
    assert annulee.json()["statut"] == "ANNULE"
    assert souscrire(compte["http"], offre, version).status_code == 201  # de nouveau possible


def test_refus_des_cgv_rien_n_est_cree(nouveau_client, admin, moteur, ouverts):
    offre = creer_offre(admin)
    ancienne = publier_cgv(admin)
    compte = apprenant_majeur(nouveau_client)
    uid = compte["id_utilisateur"]
    assert souscrire(compte["http"], offre, ancienne, acceptees=False).status_code == 422
    assert souscrire(compte["http"], offre, None).status_code == 409  # version non indiquée
    publier_cgv(admin)
    perimee = souscrire(compte["http"], offre, ancienne)
    assert perimee.status_code == 409  # les CGV ont changé
    assert compter(moteur, "abonnement", id_souscripteur=uid) == 0
    assert compter(moteur, "acceptation_cgv", id_utilisateur=uid) == 0


def test_mineur_seul_refuse(nouveau_client, admin, ouverts):
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    mineur = apprenant_actif(nouveau_client)  # 16 ans
    refus = souscrire(mineur["http"], offre, version)
    assert refus.status_code == 403 and refus.headers["x-code-eligibilite"] == "MINEUR_SEUL"


def test_parent_souscrit_pour_son_enfant_verifie(nouveau_client, admin, ouverts):
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    enfant = apprenant_actif(nouveau_client)
    parent = parent_de(nouveau_client, enfant)
    cible = {"id_beneficiaire": enfant["id_utilisateur"]}
    refus = souscrire(parent["http"], offre, version, **cible)
    assert refus.status_code == 403 and refus.headers["x-code-eligibilite"] == "LIEN_NON_VERIFIE"
    sans_enfant = souscrire(parent["http"], offre, version)
    assert sans_enfant.headers["x-code-eligibilite"] == "BENEFICIAIRE_INVALIDE"

    lien = enfant["http"].get("/liens").json()["parents"][0]
    enfant["http"].post(f"/liens/parents/{lien['id']}/confirmation")
    reponse = souscrire(parent["http"], offre, version, **cible)
    assert reponse.status_code == 201
    assert reponse.json()["id_souscripteur"] == parent["id_utilisateur"]
    assert reponse.json()["id_beneficiaire"] == enfant["id_utilisateur"]
    vue_enfant = enfant["http"].get("/souscriptions").json()
    assert [a["id_abonnement"] for a in vue_enfant] == [reponse.json()["id_abonnement"]]
    annulation = f"/souscriptions/{reponse.json()['id_abonnement']}/annulation"
    assert enfant["http"].post(annulation).status_code == 403  # seul le souscripteur


def test_roles_non_eligibles_et_offre_inactive(nouveau_client, admin, ouverts):
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    enseignant = creer_compte(nouveau_client, "ENSEIGNANT_FORMATEUR")
    enseignant["http"].put(
        "/profil/enseignant",
        json={
            "statut_enseignant": "COLLEGE",
            "niveaux_enseignes": ["6E"],
            "etablissement_nom": "Collège fictif",
            "type_etablissement": "COLLEGE",
        },
    )
    refus = souscrire(enseignant["http"], offre, version)
    assert refus.headers["x-code-eligibilite"] == "ROLE_NON_ELIGIBLE"
    sans_profil = creer_compte(nouveau_client)  # compte non activé
    assert souscrire(sans_profil["http"], offre, version).status_code == 403
    admin["http"].post(f"/admin/offres/{offre['id_offre']}/desactivation")
    assert souscrire(apprenant_majeur(nouveau_client)["http"], offre, version).status_code == 404
    assert nouveau_client().post("/souscriptions", json={}).status_code == 401


def test_etablissement_titulaire_unique(nouveau_client, admin, moteur, ouverts):
    offre = creer_offre(admin, type_titulaire="ETABLISSEMENT", nombre_places=30)
    version = publier_cgv(admin)
    compte = creer_compte(nouveau_client, "TUTEUR")
    route = f"/admin/comptes/{compte['id_utilisateur']}/role"
    assert (
        admin["http"].put(route, json={"role": "ADMINISTRATEUR_ETABLISSEMENT"}).status_code == 200
    )
    http = nouveau_client()
    connecter(http, compte["email"])
    assert souscrire(http, offre, version).status_code == 403  # profil incomplet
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
    reponse = souscrire(http, offre, version)
    assert reponse.status_code == 201, reponse.text
    abonnement = reponse.json()
    assert abonnement["id_etablissement"] and abonnement["id_beneficiaire"] is None
    assert abonnement["nombre_places"] == 30 and abonnement["places_attribuees"] == 0
    assert compter(moteur, "place", id_abonnement=abonnement["id_abonnement"]) == 30
    assert souscrire(http, offre, version).status_code == 409  # un seul en cours

    particulier = creer_offre(admin)
    refus = souscrire(http, particulier, version)
    assert refus.headers["x-code-eligibilite"] == "ROLE_NON_ELIGIBLE"
    # Titulaire unique en base : jamais un apprenant et un établissement à la fois.
    with pytest.raises(Exception), moteur.begin() as connexion:  # noqa: B017
        connexion.execute(
            text(
                "UPDATE abonnement SET id_beneficiaire = id_souscripteur WHERE id_abonnement = :a"
            ),
            {"a": abonnement["id_abonnement"]},
        )


def test_export_rgpd_inclut_les_abonnements(nouveau_client, admin, ouverts):
    offre = creer_offre(admin)
    version = publier_cgv(admin)
    compte = apprenant_majeur(nouveau_client)
    souscrire(compte["http"], offre, version)
    export = compte["http"].post("/droits-rgpd/acces").json()
    assert len(export["abonnements"]) == 1 and len(export["acceptations_cgv"]) == 1
