"""Rapport d'activité d'un établissement (ET-04, ADR-31)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import TentativeQuiz
from app.services.conception import ErreurConception
from app.services.pdf import Page, assembler
from app.services.rapport_etablissement import Periode, periode
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_equipe import rejoindre
from tests.test_espace_enseignant import EXERCICE, QUIZ, creer_contenu, donner
from tests.test_gestion import administrateur_etablissement
from tests.test_groupes import ajouter, creer_groupe, enseignant_actif, passer
from tests.test_quiz import Q_NUM, Q_QCM

FAUX = ({"choix": [2]}, {"valeur": "1"})  # 1/3


@pytest.fixture()
def directeur(nouveau_client, moteur, boite_courriel):
    return administrateur_etablissement(nouveau_client, creer_admin(nouveau_client, moteur))["http"]


@pytest.fixture()
def prof(nouveau_client, directeur):
    compte = enseignant_actif(nouveau_client)
    rejoindre(directeur, compte)
    return compte


def classe_de(nouveau_client, prof, nom: str, effectif: int) -> tuple[dict, list[dict]]:
    classe = creer_groupe(prof["http"], nom, niveau="6E")
    eleves = [apprenant_actif(nouveau_client) for _ in range(effectif)]
    for eleve in eleves:
        assert ajouter(prof["http"], classe, eleve).status_code < 300
    return classe, eleves


def lire(http, **parametres) -> dict:
    reponse = http.get("/etablissement/rapport", params=parametres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def test_periode():
    assert periode(date(2026, 3, 1), date(2026, 3, 31)).precedente == Periode(
        date(2026, 1, 29), date(2026, 2, 28)
    )
    par_defaut = periode(None, None)
    assert par_defaut.fin - par_defaut.debut == timedelta(days=29)
    debut, fin = periode(date(2026, 3, 29), date(2026, 3, 29)).bornes  # passage à l'heure d'été
    assert fin.timestamp() - debut.timestamp() == 23 * 3600
    for debut, fin in (
        (date(2026, 2, 1), date(2026, 1, 1)),
        (date(2025, 1, 1), date(2026, 1, 2)),
        (date(1, 1, 1), date(1, 1, 2)),
        (None, date(9999, 12, 31)),
    ):
        with pytest.raises(ErreurConception):
            periode(debut, fin)


def test_rapport_moyennes_petite_classe_masquee_et_comparaison(
    nouveau_client, moteur, directeur, prof
):
    classe, eleves = classe_de(nouveau_client, prof, "6e A", 3)
    petite, (seul,) = classe_de(nouveau_client, prof, "Soutien", 1)
    quiz, exercice = creer_contenu(prof, QUIZ, Q_QCM, Q_NUM), creer_contenu(prof, EXERCICE)
    for groupe in (classe, petite):
        assert donner(prof, groupe, quiz).status_code == 201
    assert donner(prof, classe, exercice).status_code == 201
    for eleve in (*eleves, seul):
        passer(eleve["http"], quiz, *FAUX)

    r = lire(directeur)
    assert (r["enseignants"], r["eleves"], r["travaux_donnes"]) == (1, 4, 3)
    grande, soutien = r["classes"]
    assert grande["mesures"] | {"copies_rendues": 0} == {
        "actifs": 3,
        "quiz_termines": 3,
        "copies_rendues": 0,
        "copies_corrigees": 0,
        "reussite": 33,
        "reussite_precedente": None,
    }
    assert grande["a_renforcer"] == ["Fractions"]
    assert set(soutien["mesures"].values()) == {None} and soutien["a_renforcer"] == []
    # La classe masquée n'entre pas dans les totaux : impossible de la déduire.
    assert r["mesures"] == grande["mesures"]

    # Quiz reculés de 30 jours : ils passent dans la période précédente.
    with Session(moteur) as session:
        session.execute(
            update(TentativeQuiz).values(
                date_debut=TentativeQuiz.date_debut - timedelta(days=30),
                date_fin=TentativeQuiz.date_fin - timedelta(days=30),
            )
        )
        session.commit()
    mesures = lire(directeur)["classes"][0]["mesures"]
    assert mesures["actifs"] == 0 and mesures["reussite"] is None
    assert mesures["reussite_precedente"] == 33

    # Consentement retiré : plus que deux élèves visibles, la classe est masquée.
    eleves[0]["http"].post("/consentements/rgpd/retrait")
    assert set(lire(directeur)["mesures"].values()) == {None}


def test_pdf_et_acces(nouveau_client, directeur, prof):
    creer_groupe(prof["http"], "6e B (été)")
    reponse = directeur.get(
        "/etablissement/rapport/pdf", params={"debut": "2026-01-01", "fin": "2026-01-31"}
    )
    assert reponse.status_code == 200 and reponse.headers["content-type"] == "application/pdf"
    assert "rapport-2026-01-01-2026-01-31.pdf" in reponse.headers["content-disposition"]
    assert reponse.content.startswith(b"%PDF-1.4") and b"Coll\xe8ge fictif" in reponse.content
    for suite in ("", "/pdf"):
        route = f"/etablissement/rapport{suite}"
        assert prof["http"].get(route).status_code == 403
        assert nouveau_client().get(route).status_code == 401
        inverse = {"debut": "2026-02-01", "fin": "2026-01-01"}
        assert directeur.get(route, params=inverse).status_code == 422


def test_pdf_sur_plusieurs_pages():
    page = Page()
    for i in range(120):
        page.reserver(15)
        page.ligne(f"Ligne {i}")
    contenu = assembler(page.pages(), "Essai")
    assert contenu.count(b"/Type /Page ") == len(page.pages()) == 3
    assert b"/Count 3" in contenu and b"Ligne 119" in contenu
