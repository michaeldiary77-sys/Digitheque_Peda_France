"""Autorise AutoPed à envoyer des e-mails avec votre compte Gmail (à lancer une seule fois).

Usage, sur votre ordinateur (Python 3 suffit, aucune bibliothèque à installer) :

    python scripts/gmail_autoriser.py

Le script demande l'identifiant et le secret du client OAuth (type « Application de bureau »,
créé dans Google Cloud), ouvre votre navigateur pour que vous autorisiez le droit
« envoyer des e-mails en votre nom » (gmail.send, rien d'autre : ni lecture, ni suppression),
puis affiche le jeton de rafraîchissement à mettre dans la variable GMAIL_REFRESH_TOKEN
de Railway. Ce jeton est un secret : ne le mettez ni dans le dépôt, ni dans un message.
Voir docs/DEPLOIEMENT_RAILWAY.md, « E-mails avec Gmail ».
"""

from __future__ import annotations

import base64
import getpass
import hashlib
import http.server
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

URL_AUTORISATION = "https://accounts.google.com/o/oauth2/v2/auth"
URL_JETON = "https://oauth2.googleapis.com/token"
DROIT = "https://www.googleapis.com/auth/gmail.send"


def paire_pkce() -> tuple[str, str]:
    """Vérificateur et défi PKCE (S256) : le code reçu ne sert qu'à ce script."""
    verificateur = secrets.token_urlsafe(64)
    defi = base64.urlsafe_b64encode(hashlib.sha256(verificateur.encode()).digest())
    return verificateur, defi.decode().rstrip("=")


def adresse_autorisation(client_id: str, redirection: str, etat: str, defi: str) -> str:
    return (
        URL_AUTORISATION
        + "?"
        + urllib.parse.urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirection,
                "response_type": "code",
                "scope": DROIT,
                "access_type": "offline",  # pour obtenir un jeton de rafraîchissement
                "prompt": "consent",
                "state": etat,
                "code_challenge": defi,
                "code_challenge_method": "S256",
            }
        )
    )


def demarrer_serveur() -> tuple[http.server.HTTPServer, dict[str, str], str]:
    """Petit serveur local (127.0.0.1, port libre) qui reçoit le retour de Google."""
    recu: dict[str, str] = {}

    class Retour(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parametres = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if "code" in parametres or "error" in parametres:
                recu.update(parametres)
            texte = (
                "Autorisation reçue : vous pouvez fermer cette page et revenir au terminal."
                if "code" in parametres
                else "Autorisation non accordée : revenez au terminal."
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<p style='font:18px sans-serif'>{texte}</p>".encode())

        def log_message(self, *args: object) -> None:  # pas de journal : le code y figurerait
            pass

    serveur = http.server.HTTPServer(("127.0.0.1", 0), Retour)
    serveur.timeout = 5
    return serveur, recu, f"http://127.0.0.1:{serveur.server_port}"


def echanger(client_id: str, secret: str, code: str, verificateur: str, redirection: str) -> dict:
    donnees = urllib.parse.urlencode(
        {
            "grant_type": "authorization_code",
            "client_id": client_id,
            "client_secret": secret,
            "code": code,
            "code_verifier": verificateur,
            "redirect_uri": redirection,
        }
    ).encode()
    requete = urllib.request.Request(URL_JETON, data=donnees, method="POST")
    try:
        with urllib.request.urlopen(requete, timeout=30) as reponse:
            return json.load(reponse)
    except urllib.error.HTTPError as erreur:
        corps = erreur.read().decode(errors="replace")
        raise SystemExit(f"Google a refusé l'échange (statut {erreur.code}) : {corps}") from erreur


def main() -> None:
    print("Autorisation d'envoi d'e-mails par Gmail pour AutoPed.\n")
    client_id = os.getenv("GMAIL_CLIENT_ID") or input("Identifiant du client (Client ID) : ")
    secret = os.getenv("GMAIL_CLIENT_SECRET") or getpass.getpass(
        "Secret du client (Client secret, la saisie reste cachée) : "
    )
    client_id, secret = client_id.strip(), secret.strip()
    if not client_id.endswith(".apps.googleusercontent.com") or not secret:
        raise SystemExit("Identifiant ou secret invalide : recopiez-les depuis Google Cloud.")

    serveur, recu, redirection = demarrer_serveur()
    etat = secrets.token_urlsafe(24)
    verificateur, defi = paire_pkce()
    adresse = adresse_autorisation(client_id, redirection, etat, defi)

    print("\nVotre navigateur va s'ouvrir. Choisissez le compte Gmail qui enverra les codes,")
    print("puis autorisez l'envoi. Si Google affiche « Google n'a pas validé cette application »,")
    print("cliquez sur « Paramètres avancés », puis « Accéder à … (non sécurisé) » : c'est votre")
    print("propre application.\n")
    print("Si le navigateur ne s'ouvre pas, copiez cette adresse dans le navigateur :\n")
    print(adresse + "\n")
    webbrowser.open(adresse)

    limite = time.monotonic() + 600  # dix minutes pour autoriser
    while "code" not in recu and "error" not in recu:
        if time.monotonic() > limite:
            serveur.server_close()
            raise SystemExit("Délai dépassé (10 minutes) : relancez le script.")
        serveur.handle_request()
    serveur.server_close()

    if "error" in recu:
        raise SystemExit(f"Autorisation refusée par Google : {recu['error']}")
    if recu.get("state") != etat:
        raise SystemExit("Réponse inattendue (état différent) : relancez le script.")

    jetons = echanger(client_id, secret, recu["code"], verificateur, redirection)
    rafraichissement = jetons.get("refresh_token")
    if not rafraichissement:
        raise SystemExit(
            "Google n'a pas donné de jeton de rafraîchissement. Retirez l'accès d'AutoPed sur "
            "https://myaccount.google.com/permissions puis relancez le script."
        )
    if DROIT not in jetons.get("scope", ""):
        raise SystemExit("Le droit « envoyer des e-mails » n'a pas été accordé : relancez.")

    print("C'est fait. Mettez cette valeur dans la variable GMAIL_REFRESH_TOKEN de Railway")
    print(
        "(service backend). Ne la partagez avec personne et ne l'enregistrez pas dans le dépôt.\n"
    )
    print(rafraichissement)
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrompu.")
