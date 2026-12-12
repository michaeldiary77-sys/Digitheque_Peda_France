"""T-S16-05 — durcissement : limitation des requêtes, verrou de connexion, taille des
requêtes et en-têtes de sécurité."""

from __future__ import annotations

import pytest
from starlette.requests import Request

from app.securite import FAMILLES, Limiteur, familles_de, limiteur
from tests.test_inscription import MOT_DE_PASSE
from tests.test_profils import creer_compte


@pytest.fixture()
def limitation():
    """Réactive la limitation (désactivée pour le reste de la suite)."""
    limiteur.vider()
    limiteur.actif = True
    yield limiteur
    limiteur.actif = False
    limiteur.vider()


def requete(methode: str, chemin: str) -> Request:
    return Request({"type": "http", "method": methode, "path": chemin, "headers": []})


# ---- règles pures


def test_familles_par_route():
    def noms(methode, chemin):
        return {f.nom for f in familles_de(requete(methode, chemin))}

    assert noms("POST", "/auth/connexion") == {"authentification", "general"}
    assert noms("POST", "/auth/mot-de-passe/demande") == {"authentification", "general"}
    assert noms("POST", "/auth/deconnexion") == {"general"}
    assert noms("POST", "/souscriptions/abc/paiement") == {"paiement", "general"}
    assert noms("POST", "/souscriptions/abc/retractation") == {"paiement", "general"}
    assert noms("POST", "/moyens-paiement") == {"paiement", "general"}
    assert noms("GET", "/ressources") == {"general"}
    assert noms("GET", "/auth/connexion") == {"general"}


def test_fenetre_glissante():
    famille = FAMILLES[0]  # authentification : 10 par minute
    compteur = Limiteur()
    for seconde in range(famille.limite):
        assert compteur.attente(famille, "10.0.0.1", instant=1000.0 + seconde) == 0
    attente = compteur.attente(famille, "10.0.0.1", instant=1010.0)
    assert 1 <= attente <= 60
    assert compteur.attente(famille, "10.0.0.2", instant=1010.0) == 0  # autre adresse
    assert compteur.attente(famille, "10.0.0.1", instant=1060.5) == 0  # la fenêtre a glissé


# ---- de bout en bout


def test_trop_de_tentatives_de_connexion(nouveau_client, limitation):
    http = nouveau_client()
    corps = {"email": "personne@exemple.invalid", "mot_de_passe": "mauvais-mot-de-passe"}
    codes = [http.post("/auth/connexion", json=corps).status_code for _ in range(10)]
    assert set(codes) == {401}
    refus = http.post("/auth/connexion", json=corps)
    assert refus.status_code == 429
    assert int(refus.headers["retry-after"]) >= 1
    assert refus.headers["x-limite"] == "authentification"
    assert refus.headers["x-content-type-options"] == "nosniff"  # en-têtes aussi sur 429
    assert http.get("/sante").status_code == 200  # les autres routes restent ouvertes


def test_verrou_du_compte_apres_echecs_repetes(nouveau_client):
    compte = creer_compte(nouveau_client)
    http = nouveau_client()
    faux = {"email": compte["email"], "mot_de_passe": "mauvais-mot-de-passe"}
    for _ in range(10):
        assert http.post("/auth/connexion", json=faux).status_code == 401
    bon = {"email": compte["email"], "mot_de_passe": MOT_DE_PASSE}
    bloque = http.post("/auth/connexion", json=bon)  # même le bon mot de passe
    assert bloque.status_code == 429 and bloque.headers["retry-after"] == "900"


def test_verrou_identique_pour_une_adresse_inconnue(nouveau_client):
    """Sinon la 11e réponse dirait si l'adresse est inscrite (énumération des comptes)."""
    http = nouveau_client()
    faux = {"email": "personne-s16@exemple.invalid", "mot_de_passe": "mauvais-mot-de-passe"}
    for _ in range(10):
        assert http.post("/auth/connexion", json=faux).status_code == 401
    bloque = http.post("/auth/connexion", json=faux)
    assert bloque.status_code == 429 and bloque.headers["retry-after"] == "900"


def test_requete_trop_volumineuse(nouveau_client):
    contenu = b"x" * (1024 * 1024 + 1)
    reponse = nouveau_client().post(
        "/auth/connexion", content=contenu, headers={"content-type": "application/json"}
    )
    assert reponse.status_code == 413


def test_entetes_de_securite(nouveau_client):
    http = nouveau_client()
    reponse = http.get("/sante")
    assert reponse.headers["x-content-type-options"] == "nosniff"
    assert reponse.headers["x-frame-options"] == "DENY"
    assert reponse.headers["referrer-policy"] == "no-referrer"
    assert reponse.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in reponse.headers["content-security-policy"]
    assert "strict-transport-security" not in reponse.headers  # production seulement
    docs = http.get("/docs")
    assert docs.status_code == 200 and "content-security-policy" not in docs.headers


def test_cookie_de_session_protege(nouveau_client):
    compte = creer_compte(nouveau_client)
    http = nouveau_client()
    reponse = http.post(
        "/auth/connexion", json={"email": compte["email"], "mot_de_passe": MOT_DE_PASSE}
    )
    cookie = reponse.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
