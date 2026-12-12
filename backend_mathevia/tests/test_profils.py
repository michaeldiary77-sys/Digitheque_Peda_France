"""Sprint 2 — profils par rôle (C64, C66, C7, H26 v2) et rattachements.

Depuis le Sprint 3, chaque utilisateur se connecte et garde son cookie de session."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from sqlalchemy import text

from tests.test_inscription import MOT_DE_PASSE, inscription, nouvel_email


def creer_compte(nouveau_client, role: str = "APPRENANT") -> dict:
    """Inscrit puis connecte un utilisateur ; `compte["http"]` porte son cookie de session."""
    http = nouveau_client()
    email = nouvel_email(role.lower())
    reponse = http.post("/auth/inscription", json=inscription(email, role=role))
    assert reponse.status_code == 201
    connexion = http.post("/auth/connexion", json={"email": email, "mot_de_passe": MOT_DE_PASSE})
    assert connexion.status_code == 200
    compte = reponse.json()
    compte["http"] = http
    return compte


def naissance(age: int) -> str:
    aujourd_hui = date.today()
    return aujourd_hui.replace(year=aujourd_hui.year - age - 1, month=1, day=1).isoformat()


def profil_apprenant(age: int = 16, **champs) -> dict:
    return {"date_naissance": naissance(age), "niveau": "4E", **champs}


# ---- accès


def test_sans_utilisateur_401(client):
    assert client.get("/profil").status_code == 401


def test_jeton_inconnu_401(client):
    client.cookies.set("autoped_session", "jeton-inconnu-" + uuid4().hex)
    assert client.get("/profil").status_code == 401
    client.cookies.clear()


def test_profil_incomplet_apres_inscription(nouveau_client):
    compte = creer_compte(nouveau_client)
    etat = compte["http"].get("/profil").json()
    assert etat["profil_complet"] is False
    assert etat["statut_compte"] == "EN_ATTENTE_ACTIVATION"


def test_formulaire_d_un_autre_role_403(nouveau_client):
    parent = creer_compte(nouveau_client, "PARENT")
    reponse = parent["http"].put("/profil/apprenant", json=profil_apprenant())
    assert reponse.status_code == 403


# ---- apprenant


def test_apprenant_de_16_ans_active(nouveau_client):
    compte = creer_compte(nouveau_client)
    reponse = compte["http"].put(
        "/profil/apprenant",
        json=profil_apprenant(16, objectif="SOUTIEN", notions_a_renforcer=["Fractions"]),
    )
    assert reponse.status_code == 200
    etat = reponse.json()
    assert etat["profil_complet"] is True
    assert etat["statut_compte"] == "ACTIF"
    assert etat["consentement_parental_requis"] is False


def test_apprenant_de_13_ans_reste_en_attente(nouveau_client):
    compte = creer_compte(nouveau_client)
    profil = profil_apprenant(13, email_parent=nouvel_email("parent"))
    etat = compte["http"].put("/profil/apprenant", json=profil).json()
    assert etat["profil_complet"] is True
    assert etat["statut_compte"] == "EN_ATTENTE_ACTIVATION"
    assert etat["consentement_parental_requis"] is True
    assert etat["consentement_parental"] == "EN_ATTENTE"


def test_apprenant_date_future_ou_age_hors_limites_422(nouveau_client):
    compte = creer_compte(nouveau_client)
    futur = {"date_naissance": "2999-01-01", "niveau": "4E"}
    assert compte["http"].put("/profil/apprenant", json=futur).status_code == 422
    trop_jeune = profil_apprenant(3)
    assert compte["http"].put("/profil/apprenant", json=trop_jeune).status_code == 422


def test_apprenant_niveau_inconnu_422(nouveau_client):
    compte = creer_compte(nouveau_client)
    donnees = profil_apprenant(niveau="12E")
    assert compte["http"].put("/profil/apprenant", json=donnees).status_code == 422


def test_apprenant_date_naissance_enregistree(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    compte["http"].put("/profil/apprenant", json=profil_apprenant(16, niveau="6E"))
    with moteur.connect() as connexion:
        ligne = connexion.execute(
            text(
                "SELECT u.date_naissance, p.niveau::text FROM utilisateur u "
                "JOIN profil_apprenant p USING (id_utilisateur) WHERE u.id_utilisateur = :id"
            ),
            {"id": compte["id_utilisateur"]},
        ).one()
    assert ligne[0] is not None
    assert ligne[1] == "6E"  # la base stocke la valeur de l'ENUM, pas le nom Python


def test_apprenant_resaisie_met_a_jour(nouveau_client):
    compte = creer_compte(nouveau_client)
    compte["http"].put("/profil/apprenant", json=profil_apprenant(16))
    reponse = compte["http"].put("/profil/apprenant", json=profil_apprenant(16, niveau="3E"))
    assert reponse.status_code == 200


# ---- parent


def profil_parent(*emails: str, **champs) -> dict:
    enfants = [
        {"email": e, "lien_parente": "MERE", "attestation_autorite_parentale": True} for e in emails
    ]
    return {"enfants": enfants, **champs}


def test_parent_rattache_ses_enfants(nouveau_client, moteur):
    enfant1, enfant2 = creer_compte(nouveau_client), creer_compte(nouveau_client)
    parent = creer_compte(nouveau_client, "PARENT")
    reponse = parent["http"].put(
        "/profil/parent",
        json=profil_parent(enfant1["email"], enfant2["email"].upper(), telephone="+261340000000"),
    )
    assert reponse.status_code == 200
    assert reponse.json()["statut_compte"] == "ACTIF"
    with moteur.connect() as connexion:
        total = connexion.scalar(
            text("SELECT count(*) FROM lien_parent_enfant WHERE id_parent = :id"),
            {"id": parent["id_utilisateur"]},
        )
    assert total == 2


def test_parent_enfant_inconnu_422(nouveau_client):
    parent = creer_compte(nouveau_client, "PARENT")
    reponse = parent["http"].put("/profil/parent", json=profil_parent(nouvel_email("inconnu")))
    assert reponse.status_code == 422


def test_parent_enfant_qui_n_est_pas_apprenant_422(nouveau_client):
    autre_parent = creer_compte(nouveau_client, "PARENT")
    parent = creer_compte(nouveau_client, "PARENT")
    reponse = parent["http"].put("/profil/parent", json=profil_parent(autre_parent["email"]))
    assert reponse.status_code == 422


def test_parent_sans_enfant_ou_sans_attestation_422(nouveau_client):
    parent = creer_compte(nouveau_client, "PARENT")
    assert parent["http"].put("/profil/parent", json={"enfants": []}).status_code == 422
    enfant = creer_compte(nouveau_client)
    sans_attestation = {
        "enfants": [
            {
                "email": enfant["email"],
                "lien_parente": "PERE",
                "attestation_autorite_parentale": False,
            }
        ]
    }
    assert parent["http"].put("/profil/parent", json=sans_attestation).status_code == 422


def test_parent_meme_enfant_deux_fois_422(nouveau_client):
    enfant = creer_compte(nouveau_client)
    parent = creer_compte(nouveau_client, "PARENT")
    donnees = profil_parent(enfant["email"], enfant["email"])
    assert parent["http"].put("/profil/parent", json=donnees).status_code == 422


def test_parent_telephone_non_international_422(nouveau_client):
    enfant = creer_compte(nouveau_client)
    parent = creer_compte(nouveau_client, "PARENT")
    donnees = profil_parent(enfant["email"], telephone="0340000000")
    assert parent["http"].put("/profil/parent", json=donnees).status_code == 422


# ---- enseignant et tuteur


def test_enseignant_formateur(nouveau_client, moteur):
    enseignant = creer_compte(nouveau_client, "ENSEIGNANT_FORMATEUR")
    reponse = enseignant["http"].put(
        "/profil/enseignant",
        json={
            "statut_enseignant": "COLLEGE",
            "niveaux_enseignes": ["6E", "5E", "6E"],
            "etablissement_nom": "Collège fictif",
            "type_etablissement": "COLLEGE",
            "pays": "mg",
            "annees_experience": 12,
            "usage_prevu": ["SUIVRE_CLASSES", "ASSIGNER_QUIZ"],
        },
    )
    assert reponse.status_code == 200
    assert reponse.json()["profil_complet"] is True
    with moteur.connect() as connexion:
        niveaux, pays = connexion.execute(
            text(
                "SELECT niveaux_enseignes::text[], pays FROM profil_enseignant_formateur "
                "WHERE id_utilisateur = :id"
            ),
            {"id": enseignant["id_utilisateur"]},
        ).one()
    assert niveaux == ["6E", "5E"]  # doublons retirés, valeurs de l'ENUM
    assert pays == "MG"


def test_enseignant_sans_niveau_422(nouveau_client):
    enseignant = creer_compte(nouveau_client, "ENSEIGNANT_FORMATEUR")
    donnees = {
        "statut_enseignant": "LYCEE",
        "niveaux_enseignes": [],
        "etablissement_nom": "Lycée fictif",
        "type_etablissement": "LYCEE",
    }
    assert enseignant["http"].put("/profil/enseignant", json=donnees).status_code == 422


def test_tuteur_rattache_ses_apprenants(nouveau_client, moteur):
    apprenant = creer_compte(nouveau_client)
    tuteur = creer_compte(nouveau_client, "TUTEUR")
    reponse = tuteur["http"].put(
        "/profil/tuteur",
        json={
            "type_accompagnement": "ASSOCIATION",
            "niveaux_accompagnes": ["4E"],
            "apprenants": [apprenant["email"]],
            "attestation_legitimite": True,
        },
    )
    assert reponse.status_code == 200
    with moteur.connect() as connexion:
        total = connexion.scalar(
            text("SELECT count(*) FROM rattachement_tuteur_apprenant WHERE id_tuteur = :id"),
            {"id": tuteur["id_utilisateur"]},
        )
    assert total == 1


def test_tuteur_sans_attestation_422(nouveau_client):
    apprenant = creer_compte(nouveau_client)
    tuteur = creer_compte(nouveau_client, "TUTEUR")
    donnees = {
        "type_accompagnement": "AUTRE",
        "niveaux_accompagnes": ["4E"],
        "apprenants": [apprenant["email"]],
        "attestation_legitimite": False,
    }
    assert tuteur["http"].put("/profil/tuteur", json=donnees).status_code == 422


def test_routes_documentees_dans_openapi(client):
    chemins = client.get("/openapi.json").json()["paths"]
    for chemin in (
        "/auth/inscription",
        "/profil",
        "/profil/apprenant",
        "/profil/parent",
        "/profil/enseignant",
        "/profil/tuteur",
    ):
        assert chemin in chemins
