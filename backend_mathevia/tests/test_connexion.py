"""Sprint 3 — scénario DS_04 : connexion, session HttpOnly, déconnexion, droits par rôle."""

from __future__ import annotations

from sqlalchemy import text

from app.services.authentification import empreinte, nouveau_jeton
from tests.test_inscription import MOT_DE_PASSE, inscription, nouvel_email
from tests.test_profils import creer_compte, profil_apprenant

COOKIE = "autoped_session"


def inscrire(http, role: str = "APPRENANT") -> str:
    """Crée un compte ; le cookie posé par l'inscription est retiré pour tester la connexion."""
    email = nouvel_email(role.lower())
    assert http.post("/auth/inscription", json=inscription(email, role=role)).status_code == 201
    http.cookies.clear()
    return email


def connecter(http, email: str, mot_de_passe: str = MOT_DE_PASSE):
    return http.post("/auth/connexion", json={"email": email, "mot_de_passe": mot_de_passe})


def evenements(moteur, email: str) -> list[tuple[str, str | None]]:
    with moteur.connect() as connexion:
        return [
            tuple(ligne)
            for ligne in connexion.execute(
                text(
                    "SELECT e.action, e.details FROM evenement_audit e "
                    "JOIN utilisateur u ON u.id_utilisateur = e.id_utilisateur "
                    "WHERE u.email = :email ORDER BY e.date_heure"
                ),
                {"email": email},
            )
        ]


def sessions(moteur, email: str) -> list[tuple]:
    with moteur.connect() as connexion:
        return list(
            connexion.execute(
                text(
                    "SELECT s.jeton_hash, s.date_fermeture FROM session s "
                    "JOIN utilisateur u ON u.id_utilisateur = s.id_utilisateur "
                    "WHERE u.email = :email"
                ),
                {"email": email},
            )
        )


# ---- identifiants


def test_connexion_reussie_profil_a_completer(nouveau_client, moteur):
    http = nouveau_client()
    email = inscrire(http)
    reponse = connecter(http, email)
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["role"] == "APPRENANT"
    assert corps["etape_suivante"] == "COMPLETER_PROFIL"
    assert "jeton" not in reponse.text

    cookie = reponse.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert "HttpOnly" in cookie
    assert "samesite=lax" in cookie.lower()

    jeton = http.cookies.get(COOKIE)
    ouvertes = dict(sessions(moteur, email))
    assert len(ouvertes) == 2  # celle de l'inscription et celle de la connexion
    assert jeton not in ouvertes  # seule l'empreinte est stockée
    assert ouvertes[empreinte(jeton)] is None


def test_email_insensible_a_la_casse(nouveau_client):
    http = nouveau_client()
    email = inscrire(http)
    assert connecter(http, email.upper()).status_code == 200


def test_mauvais_mot_de_passe_401_et_trace(nouveau_client, moteur):
    http = nouveau_client()
    email = inscrire(http)
    premier = connecter(http, email, "Mauvais!mot42")
    second = connecter(http, email, "Encore!faux42")
    assert premier.status_code == second.status_code == 401
    assert premier.json()["detail"] == "E-mail ou mot de passe incorrect."
    assert COOKIE not in http.cookies
    assert evenements(moteur, email) == [
        ("CONSENTEMENT_RGPD_DONNE", None),  # Sprint 4 : accord tracé à l'inscription
        ("CONNEXION_ECHOUEE", "échec n° 1 sur 15 minutes"),
        ("CONNEXION_ECHOUEE", "échec n° 2 sur 15 minutes"),
    ]
    assert "Mauvais" not in str(evenements(moteur, email))


def test_compte_inconnu_meme_message(client, moteur):
    email = nouvel_email("fantome")
    reponse = connecter(client, email)
    assert reponse.status_code == 401
    assert reponse.json()["detail"] == "E-mail ou mot de passe incorrect."
    with moteur.connect() as connexion:
        details = connexion.scalar(
            text(
                "SELECT count(*) FROM evenement_audit WHERE details LIKE :motif "
                "OR action LIKE :motif"
            ),
            {"motif": f"%{email}%"},
        )
    assert details == 0  # l'adresse inconnue n'est jamais enregistrée


def test_compte_suspendu_403_sans_session(nouveau_client, moteur):
    http = nouveau_client()
    email = inscrire(http)
    with moteur.begin() as connexion:
        connexion.execute(
            text("UPDATE utilisateur SET statut_compte = 'SUSPENDU' WHERE email = :email"),
            {"email": email},
        )
    reponse = connecter(http, email)
    assert reponse.status_code == 403
    assert COOKIE not in http.cookies
    assert len(sessions(moteur, email)) == 1  # celle de l'inscription, aucune nouvelle
    assert evenements(moteur, email)[-1][0] == "CONNEXION_REFUSEE_COMPTE_SUSPENDU"


def test_mineur_en_attente_de_consentement(nouveau_client):
    compte = creer_compte(nouveau_client)
    profil = profil_apprenant(age=13, email_parent=nouvel_email("parent"))
    assert compte["http"].put("/profil/apprenant", json=profil).status_code == 200
    autre = nouveau_client()
    etat = connecter(autre, compte["email"]).json()
    assert etat["etape_suivante"] == "ATTENTE_CONSENTEMENT_PARENTAL"


def test_compte_actif_va_a_son_espace(nouveau_client):
    compte = creer_compte(nouveau_client)
    assert compte["http"].put("/profil/apprenant", json=profil_apprenant(age=16)).status_code == 200
    etat = connecter(nouveau_client(), compte["email"]).json()
    assert etat["statut_compte"] == "ACTIF"
    assert etat["etape_suivante"] == "ESPACE"


# ---- session


def test_deconnexion_ferme_la_session(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    http = compte["http"]
    jeton = http.cookies.get(COOKIE)
    reponse = http.post("/auth/deconnexion")
    assert reponse.status_code == 204
    assert COOKIE not in http.cookies
    ((_, fermeture),) = sessions(moteur, compte["email"])
    assert fermeture is not None

    http.cookies.set(COOKIE, jeton)  # rejouer l'ancien cookie ne sert à rien
    assert http.get("/profil").status_code == 401


def test_deconnexion_sans_session_neutre(client):
    assert client.post("/auth/deconnexion").status_code == 204


def test_session_expiree_401(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    with moteur.begin() as connexion:
        connexion.execute(
            text(
                "UPDATE session SET date_ouverture = now() - interval '13 hours', "
                "date_expiration = now() - interval '1 hour' "
                "WHERE id_utilisateur = (SELECT id_utilisateur FROM utilisateur "
                "WHERE email = :email)"
            ),
            {"email": compte["email"]},
        )
    assert compte["http"].get("/profil").status_code == 401


def test_cookie_falsifie_401(client):
    client.cookies.set(COOKIE, nouveau_jeton())
    try:
        assert client.get("/profil").status_code == 401
    finally:
        client.cookies.clear()


def test_compte_suspendu_apres_connexion_403(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    with moteur.begin() as connexion:
        connexion.execute(
            text("UPDATE utilisateur SET statut_compte = 'SUSPENDU' WHERE email = :email"),
            {"email": compte["email"]},
        )
    assert compte["http"].get("/profil").status_code == 403


def test_deux_sessions_independantes(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    second = nouveau_client()
    assert connecter(second, compte["email"]).status_code == 200
    assert second.post("/auth/deconnexion").status_code == 204
    assert compte["http"].get("/profil").status_code == 200
    assert len(sessions(moteur, compte["email"])) == 2


# ---- droits par rôle


def test_apprenant_refuse_sur_route_enseignant(nouveau_client):
    compte = creer_compte(nouveau_client)
    reponse = compte["http"].put("/profil/enseignant", json={})
    assert reponse.status_code == 403


def test_routes_documentees_dans_openapi(client):
    chemins = client.get("/openapi.json").json()["paths"]
    for chemin in (
        "/auth/connexion",
        "/auth/deconnexion",
        "/auth/mot-de-passe/demande",
        "/auth/mot-de-passe/reinitialiser",
    ):
        assert chemin in chemins


def test_inscription_ouvre_la_session(nouveau_client, moteur):
    """Après l'inscription, le formulaire de profil est accessible sans se connecter."""
    http = nouveau_client()
    reponse = http.post("/auth/inscription", json=inscription(nouvel_email("direct")))
    assert reponse.status_code == 201
    cookie = reponse.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=") and "HttpOnly" in cookie
    assert http.cookies[COOKIE] not in reponse.text
    assert http.get("/profil").json()["etape_suivante"] == "COMPLETER_PROFIL"
    assert len(sessions(moteur, reponse.json()["email"])) == 1
