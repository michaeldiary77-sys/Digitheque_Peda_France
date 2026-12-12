"""T-S8-10 — cycle complet BROUILLON → PUBLIE visible au catalogue, et règles du Sprint 8.

Soumission (compilation sans erreur exigée), relecture (refus motivé), droits d'auteur
tracés, publication (VALIDE et droits renseignés), marqueur indexable. La compilation
passe par le compilateur simulé de `test_conception.py`.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.main import app
from app.models import DroitsAuteur, NiveauAcces, PerimetreAdministration, Ressource
from app.routers.conception import compilateur_latex
from scripts.ressources_depart import RESSOURCES, charger
from tests.test_conception import (
    PDF_FACTICE,
    CompilateurSimule,
    creer,
    devenir_concepteur,
)
from tests.test_connexion import connecter
from tests.test_droits_administration import apprenant_actif, creer_admin, journal
from tests.test_profils import creer_compte

PROFIL_RELECTEUR = {
    "qualification": "CAPES",
    "domaines_relecture": ["Nombres et calculs"],
    "niveaux_relus": ["6E", "5E"],
    "annees_experience": 8,
    "declaration_conflit_interets": True,
    "engagement_charte": True,
}
DROITS = {
    "nature": "CREATION_ORIGINALE",
    "titulaire": "Concepteur de test",
    "licence": "CC BY-SA 4.0",
    "justificatif": "Engagement signé dans le profil concepteur",
}
MOTIF = "La deuxième étape est fausse : il faut réduire au même dénominateur."


@pytest.fixture()
def simule():
    compilateur = CompilateurSimule()
    app.dependency_overrides[compilateur_latex] = lambda: compilateur
    yield compilateur
    app.dependency_overrides.pop(compilateur_latex, None)


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


def attribuer(admin, nouveau_client, compte, role: str):
    route = f"/admin/comptes/{compte['id_utilisateur']}/role"
    assert admin["http"].put(route, json={"role": role}).status_code == 200
    http = nouveau_client()
    assert connecter(http, compte["email"]).status_code == 200
    return http


def devenir_relecteur(nouveau_client, admin, **profil) -> dict:
    compte = creer_compte(nouveau_client, "TUTEUR")
    http = attribuer(admin, nouveau_client, compte, "RELECTEUR")
    reponse = http.put("/profil/relecteur", json={**PROFIL_RELECTEUR, **profil})
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut_compte"] == "ACTIF"
    compte["http"] = http
    return compte


@pytest.fixture()
def acteurs(nouveau_client, admin):
    return {
        "admin": admin,
        "concepteur": devenir_concepteur(nouveau_client, admin),
        "relecteur": devenir_relecteur(nouveau_client, admin),
    }


def preparer(http, **champs) -> str:
    """Brouillon compilé sans erreur (statut COMPILE) ; renvoie la base des routes."""
    base = f"/conception/ressources/{creer(http, **champs)['id_ressource']}"
    assert http.post(f"{base}/versions/1/compilation").json()["statut_ressource"] == "COMPILE"
    return base


def soumis(http, **champs) -> tuple[str, str]:
    base = preparer(http, **champs)
    assert http.post(f"{base}/soumission").status_code == 200
    return base, base.rsplit("/", 1)[1]


def statut(http, base) -> str:
    return http.get(base).json()["statut"]


# ---- cycle complet (T-S8-10)


def test_cycle_complet_jusqu_au_catalogue(acteurs, simule, boite_courriel, client):
    concepteur, relecteur, admin = (
        acteurs["concepteur"]["http"],
        acteurs["relecteur"],
        acteurs["admin"]["http"],
    )
    titre = f"Fractions égyptiennes {uuid4().hex[:8]}"
    brouillon = creer(concepteur, titre=titre, acces="PUBLIC")
    base, ident = f"/conception/ressources/{brouillon['id_ressource']}", brouillon["id_ressource"]

    # Soumission refusée tant que la dernière version n'a pas compilé (C33).
    refus = concepteur.post(f"{base}/soumission")
    assert refus.status_code == 409 and "Compilez" in refus.json()["detail"]
    assert concepteur.post(f"{base}/versions/1/compilation").json()["statut_ressource"] == "COMPILE"

    # Une nouvelle version ramène à BROUILLON ; recompiler une ancienne version ne suffit pas.
    concepteur.post(f"{base}/versions", json={"contenu_latex": "Version 2"})
    assert statut(concepteur, base) == "BROUILLON"
    assert concepteur.post(f"{base}/versions/1/compilation").json()["statut_ressource"] == (
        "BROUILLON"
    )
    concepteur.post(f"{base}/versions/2/compilation")
    assert statut(concepteur, base) == "COMPILE"

    # Soumission : le relecteur est prévenu.
    assert concepteur.post(f"{base}/soumission").json()["statut"] == "EN_ATTENTE_RELECTURE"
    assert relecteur["email"] in [c.destinataire for c in boite_courriel.envoyes]
    assert concepteur.post(f"{base}/versions", json={"contenu_latex": "x"}).status_code == 409
    assert concepteur.post(f"{base}/soumission").status_code == 409

    # Le relecteur voit la version soumise et son PDF.
    a_relire = {r["id_ressource"]: r for r in relecteur["http"].get("/relecture/ressources").json()}
    assert a_relire[ident]["numero_version"] == 2 and a_relire[ident]["dans_mes_niveaux"]
    detail = relecteur["http"].get(f"/relecture/ressources/{ident}").json()
    assert detail["contenu_latex"] == "Version 2"
    assert relecteur["http"].get(detail["url_pdf"]).content == PDF_FACTICE

    # Refus : motif obligatoire (C29), transmis au concepteur.
    decision = f"/relecture/ressources/{ident}/decision"
    assert relecteur["http"].post(decision, json={"decision": "REFUSE"}).status_code == 422
    court = relecteur["http"].post(decision, json={"decision": "REFUSE", "motif": "non"})
    assert court.status_code == 422
    reponse = relecteur["http"].post(decision, json={"decision": "REFUSE", "motif": MOTIF})
    assert reponse.status_code == 200 and reponse.json()["statut"] == "REFUSE"
    assert MOTIF in boite_courriel.envoyes[-1].corps
    assert boite_courriel.envoyes[-1].destinataire == acteurs["concepteur"]["email"]
    (relu,) = concepteur.get(base).json()["relectures"]
    assert relu["decision"] == "REFUSE" and relu["motif"] == MOTIF and relu["numero_version"] == 2
    assert admin.post(f"/admin/ressources/{ident}/publication").status_code == 409

    # Correction, recompilation, nouvelle soumission, validation.
    concepteur.post(f"{base}/versions", json={"contenu_latex": "Version 3 corrigée"})
    concepteur.post(f"{base}/versions/3/compilation")
    concepteur.post(f"{base}/soumission")
    valide = relecteur["http"].post(decision, json={"decision": "VALIDE"})
    assert valide.json()["statut"] == "VALIDE"
    assert relecteur["http"].post(decision, json={"decision": "VALIDE"}).status_code == 404

    # Publication : droits d'auteur exigés, puis visible au catalogue et indexable.
    sans_droits = admin.post(f"/admin/ressources/{ident}/publication")
    assert sans_droits.status_code == 409 and "droits d'auteur" in sans_droits.json()["detail"]
    assert ident in [r["id_ressource"] for r in admin.get("/admin/ressources").json()]
    droits = admin.put(f"/admin/ressources/{ident}/droits-auteur", json=DROITS)
    assert droits.status_code == 200 and droits.json()["licence"] == "CC BY-SA 4.0"
    assert client.get(f"/ressources/{ident}").status_code == 404  # pas encore publiée
    publiee = admin.post(f"/admin/ressources/{ident}/publication").json()
    assert publiee["statut"] == "PUBLIE" and publiee["indexable"] is True
    assert publiee["date_publication"] is not None
    assert admin.post(f"/admin/ressources/{ident}/publication").status_code == 409

    catalogue = client.get("/ressources", params={"q": titre.split()[-1]}).json()
    assert [r["id_ressource"] for r in catalogue["ressources"]] == [ident]
    fiche = client.get(f"/ressources/{ident}")
    assert fiche.status_code == 200 and fiche.json()["indexable"] is True
    assert "x-robots-tag" not in fiche.headers
    assert "est publiée" in boite_courriel.envoyes[-1].sujet

    # Journal d'audit : chaque étape est tracée avec son auteur.
    evenements = journal(
        admin, type_evenement="CONTENU", id_utilisateur=acteurs["concepteur"]["id_utilisateur"]
    )["evenements"]
    actions = [e["action"] for e in evenements if ident in (e["details"] or "")]
    assert sorted(actions) == sorted(
        ["RELECTURE_REFUSEE", "RELECTURE_VALIDEE", "DROITS_AUTEUR_RENSEIGNES", "PUBLICATION"]
    )
    auteurs = {e["action"]: e["id_utilisateur_auteur"] for e in evenements}
    assert auteurs["RELECTURE_VALIDEE"] == relecteur["id_utilisateur"]
    assert auteurs["PUBLICATION"] == acteurs["admin"]["id_utilisateur"]


def test_ressource_avec_compte_publiee_non_indexable(acteurs, simule, nouveau_client):
    base, ident = soumis(acteurs["concepteur"]["http"], acces="CONNECTE")
    acteurs["relecteur"]["http"].post(
        f"/relecture/ressources/{ident}/decision", json={"decision": "VALIDE"}
    )
    admin = acteurs["admin"]["http"]
    admin.put(f"/admin/ressources/{ident}/droits-auteur", json=DROITS)
    assert admin.post(f"/admin/ressources/{ident}/publication").json()["indexable"] is False
    lecteur = apprenant_actif(nouveau_client)["http"]
    reponse = lecteur.get(f"/ressources/{ident}")
    assert reponse.status_code == 200 and reponse.headers["x-robots-tag"] == "noindex"


# ---- notification et accès


def test_seuls_les_relecteurs_du_niveau_sont_prevenus(
    acteurs,
    simule,
    boite_courriel,
    nouveau_client,
    admin,
):
    lycee = devenir_relecteur(nouveau_client, admin, niveaux_relus=["TERMINALE"])
    soumis(acteurs["concepteur"]["http"])  # niveau 6E
    destinataires = [c.destinataire for c in boite_courriel.envoyes]
    assert acteurs["relecteur"]["email"] in destinataires
    assert lycee["email"] not in destinataires
    a_relire = lycee["http"].get("/relecture/ressources").json()
    assert a_relire and not any(
        r["dans_mes_niveaux"] for r in a_relire if r["niveau"]["code"] == "6E"
    )


def test_relecture_reservee_aux_relecteurs_actifs(nouveau_client, admin):
    assert apprenant_actif(nouveau_client)["http"].get("/relecture/ressources").status_code == 403
    compte = creer_compte(nouveau_client, "TUTEUR")
    http = attribuer(admin, nouveau_client, compte, "RELECTEUR")
    assert http.get("/relecture/ressources").status_code == 403  # profil non complété
    refus = http.put("/profil/relecteur", json={**PROFIL_RELECTEUR, "engagement_charte": False})
    assert refus.status_code == 422


def test_un_auteur_ne_relit_pas_sa_ressource(acteurs, simule, nouveau_client):
    auteur = acteurs["concepteur"]
    _, ident = soumis(auteur["http"])
    http = attribuer(acteurs["admin"], nouveau_client, auteur, "RELECTEUR")
    assert http.put("/profil/relecteur", json=PROFIL_RELECTEUR).status_code == 200
    assert ident not in [r["id_ressource"] for r in http.get("/relecture/ressources").json()]
    reponse = http.post(f"/relecture/ressources/{ident}/decision", json={"decision": "VALIDE"})
    assert reponse.status_code == 403


def test_contenus_reserves_au_perimetre(nouveau_client, moteur):
    admin_comptes = creer_admin(
        nouveau_client, moteur, perimetre=[PerimetreAdministration.COMPTES_ROLES]
    )
    assert admin_comptes["http"].get("/admin/ressources").status_code == 403
    assert (
        admin_comptes["http"].put(f"/admin/ressources/{uuid4()}/droits-auteur", json=DROITS)
    ).status_code == 403


def test_relecteur_ne_voit_pas_les_brouillons(acteurs, simule):
    base = preparer(acteurs["concepteur"]["http"])
    ident = base.rsplit("/", 1)[1]
    assert acteurs["relecteur"]["http"].get(f"/relecture/ressources/{ident}").status_code == 404


# ---- base de données et jeu de départ


def test_refus_sans_motif_impossible_en_base(acteurs, simule, moteur):
    _, ident = soumis(acteurs["concepteur"]["http"])
    with pytest.raises(IntegrityError), moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE relecture SET decision = 'REFUSE', motif = NULL, date_decision = now(), "
                "id_relecteur = :relecteur WHERE id_ressource = :id"
            ),
            {"id": ident, "relecteur": acteurs["relecteur"]["id_utilisateur"]},
        )


def test_une_seule_relecture_en_attente(acteurs, simule, moteur):
    _, ident = soumis(acteurs["concepteur"]["http"])
    with pytest.raises(IntegrityError), moteur.begin() as connexion:
        connexion.execute(
            text(
                "INSERT INTO relecture (id_ressource, id_version_document) "
                "SELECT id_ressource, id_version_document FROM version_document "
                "WHERE id_ressource = :id"
            ),
            {"id": ident},
        )


def test_ressources_de_depart_avec_droits_et_marqueur(moteur):
    with Session(moteur) as session:
        charger(session)
        session.commit()
        titres = [donnees["titre"] for donnees in RESSOURCES]
        depart = list(session.scalars(select(Ressource).where(Ressource.titre.in_(titres))))
        assert len(depart) == len(RESSOURCES)
        for ressource in depart:
            assert session.get(DroitsAuteur, ressource.id_ressource) is not None
            assert ressource.indexable is (ressource.acces is NiveauAcces.PUBLIC)
