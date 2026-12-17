"""Copies manuscrites en photo (0020) : EV-03, EN-05, IA-07, NF-04, NF-05."""

from __future__ import annotations

import base64
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Affectation, PageCopie
from app.services import pages_copie
from app.services.authentification import maintenant
from app.services.conception import ErreurConception
from app.services.pages_copie import OCTETS_MAX, PAGES_MAX, sans_metadonnees
from scripts.purge import purger
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_espace_enseignant import COURS, effacer, travail_donne
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif


def segment(marqueur: int, contenu: bytes) -> bytes:
    return bytes([0xFF, marqueur]) + (len(contenu) + 2).to_bytes(2) + contenu


JFIF, TABLE = segment(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0"), segment(0xDB, b"\0" + bytes(64))
IMAGE = segment(0xDA, b"\1\1\0\0\x3f\0") + b"\x12\xff\0\x34" + b"\xff\xd9"
PHOTO = b"\xff\xd8" + JFIF + TABLE + IMAGE
GPS = segment(0xE1, b"Exif\0\0position GPS secrete")


@pytest.fixture()
def prof(nouveau_client, boite_courriel):
    return enseignant_actif(nouveau_client)


@pytest.fixture()
def classe(prof):
    return creer_groupe(prof["http"])


@pytest.fixture()
def eleve(nouveau_client, prof, classe):
    compte = apprenant_actif(nouveau_client)
    assert ajouter(prof["http"], classe, compte).status_code == 204
    return compte


def photographier(compte: dict, route: str, image: bytes = PHOTO):
    return compte["http"].post(
        f"{route}/copie/pages", content=image, headers={"Content-Type": "image/jpeg"}
    )


def test_metadonnees_retirees_et_fichiers_refuses():
    avec_gps = b"\xff\xd8" + JFIF + GPS + segment(0xFE, b"commentaire") + TABLE + IMAGE
    assert sans_metadonnees(avec_gps + b"donnees cachees") == PHOTO
    assert sans_metadonnees(PHOTO) == PHOTO
    for faux in (b"", b"\x89PNG\r\n", b"<svg onload=x>", PHOTO[:-2], PHOTO[:30], b"\xff\xd8\xff"):
        with pytest.raises(ErreurConception):
            sans_metadonnees(faux)


def test_copie_en_photo_rendue_et_lue_par_l_enseignant(moteur, prof, classe, eleve):
    route = travail_donne(prof, classe, eleve)
    assert eleve["http"].put(f"{route}/copie", json={"texte": ""}).status_code == 422
    vue = photographier(eleve, route, b"\xff\xd8" + GPS + PHOTO[2:])
    assert vue.status_code == 201, vue.text
    (page,) = vue.json()["pages"]
    assert vue.json()["copie"] is None and vue.json()["statut"] == "A_FAIRE"
    assert prof["http"].get("/enseignant/copies").json() == []  # brouillon : invisible
    with Session(moteur) as session:
        assert b"GPS" not in session.scalar(select(PageCopie.image))

    assert eleve["http"].put(f"{route}/copie", json={"texte": ""}).json()["statut"] == "FAIT"
    (copie,) = prof["http"].get("/enseignant/copies").json()
    ma_copie = f"/enseignant/copies/{copie['id_copie']}"
    assert prof["http"].get(ma_copie).json()["pages"] == [page]
    image = prof["http"].get(f"{ma_copie}/pages/{page}")
    assert image.headers["content-type"] == "image/jpeg" and image.content == PHOTO
    assert "no-store" in image.headers["cache-control"]
    assert eleve["http"].get(f"{route}/copie/pages/{page}").content == PHOTO

    # Seule page d'une copie rendue sans texte : elle ne peut pas être retirée.
    assert eleve["http"].delete(f"{route}/copie/pages/{page}").status_code == 409
    assert len(photographier(eleve, route).json()["pages"]) == 2
    assert eleve["http"].delete(f"{route}/copie/pages/{page}").status_code == 200

    prof["http"].put(f"{ma_copie}/correction", json={"note": "12"})
    (restante,) = eleve["http"].get(route).json()["pages"]
    assert photographier(eleve, route).status_code == 409  # corrigée : elle ne change plus
    assert eleve["http"].delete(f"{route}/copie/pages/{restante}").status_code == 409


def test_photos_visibles_des_seules_personnes_autorisees(nouveau_client, prof, classe, eleve):
    route = travail_donne(prof, classe, eleve)
    (page,) = photographier(eleve, route).json()["pages"]
    eleve["http"].put(f"{route}/copie", json={"texte": "Voir la photo."})
    (copie,) = prof["http"].get("/enseignant/copies").json()
    recue = f"/enseignant/copies/{copie['id_copie']}/pages/{page}"

    camarade = apprenant_actif(nouveau_client)
    ajouter(prof["http"], classe, camarade)  # même classe, même travail
    assert camarade["http"].get(route).json()["pages"] == []
    for methode in ("get", "delete"):
        reponse = getattr(camarade["http"], methode)(f"{route}/copie/pages/{page}")
        assert reponse.status_code == 404
    assert camarade["http"].get(recue).status_code == 403
    assert enseignant_actif(nouveau_client)["http"].get(recue).status_code == 404
    assert nouveau_client().get(recue).status_code == 401

    membre = f"/groupes/{classe['id_groupe']}/apprenants/{eleve['id_utilisateur']}"
    assert prof["http"].get(recue).status_code == 200
    assert prof["http"].delete(membre).status_code == 204
    assert prof["http"].get(recue).status_code == 404


def test_limites_des_photos(prof, classe, eleve):
    route = travail_donne(prof, classe, eleve)
    assert photographier(eleve, route, b"%PDF-1.7").status_code == 422
    assert photographier(eleve, route, PHOTO + bytes(OCTETS_MAX)).status_code == 413
    for _ in range(PAGES_MAX):
        assert photographier(eleve, route).status_code == 201
    assert photographier(eleve, route).status_code == 409


def test_pas_de_photo_pour_un_cours(prof, classe, eleve):
    route = travail_donne(prof, classe, eleve, donnees=COURS)
    assert photographier(eleve, route).status_code == 422


def test_photo_ajoutee_apres_l_echeance_signalee_en_retard(moteur, prof, classe, eleve):
    route = travail_donne(prof, classe, eleve, jours=1)
    eleve["http"].put(f"{route}/copie", json={"texte": "3/4"})
    with Session(moteur) as session:
        session.execute(
            update(Affectation)
            .where(Affectation.id_affectation == route.rsplit("/", 1)[1])
            .values(
                date_affectation=maintenant() - timedelta(days=3),
                date_echeance=maintenant() - timedelta(days=1),
            )
        )
        session.commit()
    assert photographier(eleve, route).json()["copie"]["en_retard"] is True


def test_rgpd_export_effacement_et_purge(moteur, nouveau_client, prof, classe, eleve):
    def nombre() -> int:
        with Session(moteur) as session:
            return session.scalar(
                select(func.count())
                .select_from(PageCopie)
                .where(PageCopie.id_apprenant == eleve["id_utilisateur"])
            )

    route = travail_donne(prof, classe, eleve)
    photographier(eleve, route)
    (photo,) = eleve["http"].post("/droits-rgpd/acces").json()["photos_de_copies"]
    assert base64.b64decode(photo["image_jpeg_base64"]) == PHOTO

    with Session(moteur) as session:
        assert purger(session).pages == 0
        # Seule la purge des photos avance de 31 jours : purger() fermerait aussi les sessions.
        assert pages_copie.purger(session, maintenant() + timedelta(days=31)) >= 1
        session.commit()
    assert nombre() == 0

    photographier(eleve, route)
    effacer(eleve, creer_admin(nouveau_client, moteur)["http"])
    assert nombre() == 0
