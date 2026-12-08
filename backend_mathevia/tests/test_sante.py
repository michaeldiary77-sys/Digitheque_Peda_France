"""Premier test automatisé du Sprint 0 : « /sante renvoie 200 »."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_sante_renvoie_200() -> None:
    reponse = client.get("/sante")
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "ok"


def test_sante_est_documente_dans_openapi() -> None:
    schema = client.get("/openapi.json").json()
    assert "/sante" in schema["paths"]


def test_docs_est_disponible() -> None:
    assert client.get("/docs").status_code == 200
