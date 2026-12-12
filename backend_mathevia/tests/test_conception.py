"""T-S7-09 et T-S7-10 — profil concepteur, brouillons, versions, alignement, compilation.

La compilation passe par un compilateur simulé (`dependency_overrides`) : ces tests ne
demandent pas TeX. La compilation réelle et sa sécurité sont dans `test_latex.py` ; un
test de bout en bout ci-dessous utilise le vrai pdfTeX s'il est présent.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.main import app
from app.routers.conception import compilateur_latex
from app.services.latex import CompilateurDesactive, Execution
from tests.test_connexion import connecter
from tests.test_droits_administration import apprenant_actif, creer_admin
from tests.test_latex import compilateur as compilateur_reel
from tests.test_profils import creer_compte

PROFIL_CONCEPTEUR = {
    "qualification": "Professeur certifié de mathématiques",
    "notions_maitrisees": ["Fractions", "Géométrie"],
    "niveaux_vises": ["6E", "5E"],
    "maitrise_latex": "INTERMEDIAIRE",
    "engagement_droits_auteur": True,
}
FICHE = {
    "type_ressource": "FICHE_METHODE",
    "titre": "Additionner deux fractions",
    "resume": "Méthode pas à pas pour additionner des fractions.",
    "niveau": "6E",
    "notions": ["C3_FRACTIONS"],
    "contenu_latex": "\\section{Méthode}\nRéduire au même dénominateur.",
    "commentaire": "Premier jet",
    "objectif": "Additionner deux fractions",
    "etapes": ["Trouver un dénominateur commun", "Additionner les numérateurs"],
}
LIVRE = {
    "type_ressource": "LIVRE",
    "titre": "Les décimaux",
    "resume": "Un petit livre sur les nombres décimaux.",
    "niveau": "6E",
    "notions": ["C3_DECIMAUX", "C3_FRACTIONS"],
    "contenu_latex": "\\chapter{Écrire un décimal}\nTexte.",
}
PDF_FACTICE = b"%PDF-1.5\n% faux PDF de test\n%%EOF\n"


class CompilateurSimule:
    """Répond comme pdfTeX : PDF, ou journal avec une erreur à la 2e ligne du contenu."""

    actif = True
    delai = 20

    def __init__(self) -> None:
        self.appels = 0

    def executer(self, document):
        self.appels += 1
        if "\\erreur" in document.source:
            ligne = document.decalage + 2
            return Execution(None, f"./document.tex:{ligne}: Undefined control sequence.\n")
        return Execution(PDF_FACTICE, "Output written on document.pdf (1 page).")


@pytest.fixture()
def simule():
    compilateur = CompilateurSimule()
    app.dependency_overrides[compilateur_latex] = lambda: compilateur
    yield compilateur
    app.dependency_overrides.pop(compilateur_latex, None)


@pytest.fixture()
def admin(nouveau_client, moteur):
    return creer_admin(nouveau_client, moteur)


def devenir_concepteur(nouveau_client, admin) -> dict:
    """Rôle attribué par un administrateur (C65), puis profil complété : compte ACTIF."""
    compte = creer_compte(nouveau_client, "TUTEUR")
    route = f"/admin/comptes/{compte['id_utilisateur']}/role"
    assert admin["http"].put(route, json={"role": "CONCEPTEUR"}).status_code == 200
    http = nouveau_client()
    assert connecter(http, compte["email"]).json()["etape_suivante"] == "COMPLETER_PROFIL"
    reponse = http.put("/profil/concepteur", json=PROFIL_CONCEPTEUR)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut_compte"] == "ACTIF"
    compte["http"] = http
    return compte


@pytest.fixture()
def concepteur(nouveau_client, admin):
    return devenir_concepteur(nouveau_client, admin)


def creer(http, **champs) -> dict:
    reponse = http.post("/conception/ressources", json={**FICHE, **champs})
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


# ---- profil concepteur


def test_engagement_droits_auteur_obligatoire(nouveau_client, admin):
    compte = creer_compte(nouveau_client, "TUTEUR")
    admin["http"].put(
        f"/admin/comptes/{compte['id_utilisateur']}/role", json={"role": "CONCEPTEUR"}
    )
    http = nouveau_client()
    connecter(http, compte["email"])
    refus = http.put(
        "/profil/concepteur", json={**PROFIL_CONCEPTEUR, "engagement_droits_auteur": False}
    )
    assert refus.status_code == 422
    assert http.get("/conception/ressources").status_code == 403  # compte pas encore actif


def test_profil_concepteur_reserve_au_role(nouveau_client):
    tuteur = creer_compte(nouveau_client, "TUTEUR")
    assert tuteur["http"].put("/profil/concepteur", json=PROFIL_CONCEPTEUR).status_code == 403


# ---- accès (T-S7-10 : 403)


def test_conception_sans_connexion_401(client):
    assert client.get("/conception/ressources").status_code == 401


def test_conception_interdite_aux_autres_roles(nouveau_client):
    apprenant = apprenant_actif(nouveau_client)
    assert apprenant["http"].get("/conception/ressources").status_code == 403
    assert apprenant["http"].post("/conception/ressources", json=FICHE).status_code == 403


def test_ressource_d_un_autre_concepteur_403(nouveau_client, admin, concepteur, simule):
    brouillon = creer(concepteur["http"])
    autre = devenir_concepteur(nouveau_client, admin)["http"]
    base = f"/conception/ressources/{brouillon['id_ressource']}"
    assert autre.get(base).status_code == 403
    assert autre.post(f"{base}/versions", json={"contenu_latex": "x"}).status_code == 403
    assert autre.post(f"{base}/versions/1/compilation").status_code == 403
    compilation = concepteur["http"].post(f"{base}/versions/1/compilation").json()
    assert autre.get(compilation["url_pdf"]).status_code == 403
    assert autre.get("/conception/ressources").json() == []


def test_ressource_publiee_du_catalogue_introuvable(concepteur, moteur):
    with moteur.connect() as connexion:
        quiz = connexion.scalar(text("SELECT gen_random_uuid()"))
    assert concepteur["http"].get(f"/conception/ressources/{quiz}").status_code == 404


# ---- brouillons et versions (US-S7-02)


def test_brouillon_cree_avec_version_1(concepteur):
    brouillon = creer(concepteur["http"])
    assert brouillon["statut"] == "BROUILLON"
    assert brouillon["niveau"]["code"] == "6E"
    assert [n["code"] for n in brouillon["notions"]] == ["C3_FRACTIONS"]
    assert brouillon["licence"].startswith("CC BY-SA")
    assert brouillon["detail"]["etapes"][0] == "Trouver un dénominateur commun"
    (version,) = brouillon["versions"]
    assert version["numero"] == 1 and version["commentaire"] == "Premier jet"
    assert version["derniere_compilation"] is None

    (resume,) = concepteur["http"].get("/conception/ressources").json()
    assert resume["id_ressource"] == brouillon["id_ressource"] and resume["nombre_versions"] == 1


def test_livre_cree(concepteur):
    livre = creer(concepteur["http"], **{k: v for k, v in LIVRE.items()}, objectif=None, etapes=[])
    assert livre["type_ressource"] == "LIVRE" and livre["detail"] is None
    assert len(livre["notions"]) == 2


def test_chaque_enregistrement_cree_une_version(concepteur):
    http = concepteur["http"]
    base = f"/conception/ressources/{creer(http)['id_ressource']}"
    for numero in (2, 3):
        reponse = http.post(f"{base}/versions", json={"contenu_latex": f"Version {numero}"})
        assert reponse.status_code == 201 and reponse.json()["numero"] == numero
    assert http.get(f"{base}/versions/1").json()["contenu_latex"] == FICHE["contenu_latex"]
    assert http.get(f"{base}/versions/3").json()["contenu_latex"] == "Version 3"
    assert [v["numero"] for v in http.get(base).json()["versions"]] == [1, 2, 3]
    assert http.get(f"{base}/versions/9").status_code == 404


def test_version_refusee_hors_brouillon(concepteur, moteur):
    http = concepteur["http"]
    brouillon = creer(http)
    with moteur.begin() as connexion:
        connexion.execute(
            text("UPDATE ressource SET statut = 'EN_ATTENTE_RELECTURE' WHERE id_ressource = :id"),
            {"id": brouillon["id_ressource"]},
        )
    base = f"/conception/ressources/{brouillon['id_ressource']}"
    assert http.post(f"{base}/versions", json={"contenu_latex": "x"}).status_code == 409
    alignement = {"niveau": "5E", "notions": ["C3_FRACTIONS"]}
    assert http.put(f"{base}/alignement", json=alignement).status_code == 409


def test_fiche_sans_etapes_refusee(concepteur):
    reponse = concepteur["http"].post("/conception/ressources", json={**FICHE, "etapes": []})
    assert reponse.status_code == 422


def test_quiz_pas_encore_en_latex(concepteur):
    reponse = concepteur["http"].post(
        "/conception/ressources", json={**FICHE, "type_ressource": "QUIZ"}
    )
    assert reponse.status_code == 422


def test_contenu_trop_long_refuse(concepteur):
    reponse = concepteur["http"].post(
        "/conception/ressources", json={**FICHE, "contenu_latex": "x" * 300 * 1024}
    )
    assert reponse.status_code == 413


# ---- alignement (T-S7-06)


def test_alignement_un_niveau_et_au_moins_une_notion(concepteur):
    http = concepteur["http"]
    base = f"/conception/ressources/{creer(http)['id_ressource']}/alignement"
    reponse = http.put(base, json={"niveau": "5E", "notions": ["c3_decimaux", "C3_FRACTIONS"]})
    assert reponse.status_code == 200
    assert reponse.json()["niveau"]["code"] == "5E"
    assert {n["code"] for n in reponse.json()["notions"]} == {"C3_DECIMAUX", "C3_FRACTIONS"}

    assert http.put(base, json={"niveau": "5E", "notions": []}).status_code == 422
    assert http.put(base, json={"notions": ["C3_FRACTIONS"]}).status_code == 422
    inconnue = http.put(base, json={"niveau": "5E", "notions": ["NOTION_INVENTEE"]})
    assert inconnue.status_code == 422 and "NOTION_INVENTEE" in inconnue.json()["detail"]


def test_creation_refusee_si_notion_inconnue(concepteur):
    reponse = concepteur["http"].post(
        "/conception/ressources", json={**FICHE, "notions": ["INCONNUE"]}
    )
    assert reponse.status_code == 422
    assert concepteur["http"].get("/conception/ressources").json() == []


# ---- compilation (T-S7-07, T-S7-08, T-S7-10)


def test_compilation_reussie_et_pdf_telecharge(concepteur, simule):
    http = concepteur["http"]
    base = f"/conception/ressources/{creer(http)['id_ressource']}"
    reponse = http.post(f"{base}/versions/1/compilation")
    assert reponse.status_code == 201
    compilation = reponse.json()
    assert compilation["statut"] == "COMPILE" and compilation["erreurs"] == []
    assert "journal" not in compilation

    pdf = http.get(compilation["url_pdf"])
    assert pdf.status_code == 200 and pdf.content == PDF_FACTICE
    assert pdf.headers["content-type"] == "application/pdf"
    assert "attachment" in pdf.headers["content-disposition"]

    version = http.get(f"{base}/versions/1").json()
    assert version["derniere_compilation"]["id_compilation"] == compilation["id_compilation"]


def test_compilation_en_erreur_latex(concepteur, simule):
    http = concepteur["http"]
    base = f"/conception/ressources/{creer(http)['id_ressource']}"
    http.post(f"{base}/versions", json={"contenu_latex": "Bonjour\n\\erreur"})
    compilation = http.post(f"{base}/versions/2/compilation").json()
    assert compilation["statut"] == "ERREUR" and compilation["url_pdf"] is None
    assert compilation["erreurs"] == ["Ligne 2 : Undefined control sequence."]


def test_commande_dangereuse_refusee_sans_compiler(concepteur, simule):
    http = concepteur["http"]
    brouillon = creer(http, contenu_latex="Texte\n\\immediate\\write18{id}")
    base = f"/conception/ressources/{brouillon['id_ressource']}"
    compilation = http.post(f"{base}/versions/1/compilation").json()
    assert compilation["statut"] == "ERREUR"
    assert "Ligne 2 : commande interdite \\write18." in compilation["erreurs"]
    assert simule.appels == 0


def test_compilation_desactivee_503(concepteur):
    app.dependency_overrides[compilateur_latex] = CompilateurDesactive
    try:
        base = f"/conception/ressources/{creer(concepteur['http'])['id_ressource']}"
        assert concepteur["http"].post(f"{base}/versions/1/compilation").status_code == 503
    finally:
        app.dependency_overrides.pop(compilateur_latex, None)


def test_compilation_reelle_de_bout_en_bout(concepteur):
    reel = compilateur_reel()  # ignoré sans TeX ni bubblewrap
    app.dependency_overrides[compilateur_latex] = lambda: reel
    try:
        http = concepteur["http"]
        base = f"/conception/ressources/{creer(http)['id_ressource']}"
        compilation = http.post(f"{base}/versions/1/compilation").json()
        assert compilation["statut"] == "COMPILE", compilation["erreurs"]
        assert http.get(compilation["url_pdf"]).content.startswith(b"%PDF")
    finally:
        app.dependency_overrides.pop(compilateur_latex, None)
