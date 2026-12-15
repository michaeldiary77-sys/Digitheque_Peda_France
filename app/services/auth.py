"""Authentification : mots de passe PBKDF2 et sessions opaques stockées en base."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from sqlalchemy import text
from sqlalchemy.engine import Connection

ALGORITHME = "pbkdf2_sha256"
ITERATIONS = 600_000
DUREE_SESSION_HEURES = 24

_SELECT_UTILISATEUR = text(
    """
    SELECT id_utilisateur, mot_de_passe_hash,
           statut_compte::text AS statut, role::text AS role
    FROM utilisateur
    WHERE email = lower(:email)
    """
)
_INSERT_SESSION = text(
    """
    INSERT INTO session (id_utilisateur, jeton_hash, date_expiration)
    VALUES (:id_utilisateur, :jeton_hash, now() + (:heures * interval '1 hour'))
    """
)
_SELECT_SESSION = text(
    """
    SELECT u.id_utilisateur, u.email, u.nom, u.prenom,
           u.role::text AS role, u.statut_compte::text AS statut
    FROM session s
    JOIN utilisateur u ON u.id_utilisateur = s.id_utilisateur
    WHERE s.jeton_hash = :jeton_hash
      AND s.date_fermeture IS NULL
      AND s.date_expiration > now()
      AND u.statut_compte::text = 'ACTIF'
    """
)
_FERMER_SESSION = text(
    """
    UPDATE session
    SET date_fermeture = now()
    WHERE jeton_hash = :jeton_hash AND date_fermeture IS NULL
    """
)


def hasher_mot_de_passe(mot_de_passe: str) -> str:
    """Renvoie un hash PBKDF2-SHA256 au format ``pbkdf2_sha256$...``."""
    sel = secrets.token_bytes(16)
    cle = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), sel, ITERATIONS)
    return "$".join(
        (
            ALGORITHME,
            str(ITERATIONS),
            base64.b64encode(sel).decode("ascii"),
            base64.b64encode(cle).decode("ascii"),
        )
    )


def verifier_mot_de_passe(mot_de_passe: str, hash_stocke: str) -> bool:
    """Vérifie un mot de passe contre un hash PBKDF2-SHA256 stocké."""
    try:
        algorithme, iterations, sel_b64, cle_b64 = hash_stocke.split("$")
        if algorithme != ALGORITHME:
            return False
        nombre_iterations = int(iterations)
        sel = base64.b64decode(sel_b64, validate=True)
        cle_attendue = base64.b64decode(cle_b64, validate=True)
    except (ValueError, TypeError):
        return False
    cle_calculee = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), sel, nombre_iterations)
    return hmac.compare_digest(cle_calculee, cle_attendue)


def _hash_jeton(jeton: str) -> str:
    """Le jeton est stocké uniquement sous forme de hash SHA-256 (64 caractères)."""
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


def authentifier(cnx: Connection, email: str, mot_de_passe: str) -> dict[str, str] | None:
    """Vérifie les identifiants et ouvre une session. Renvoie None si refusé."""
    utilisateur = cnx.execute(_SELECT_UTILISATEUR, {"email": email}).first()
    if utilisateur is None or utilisateur.statut != "ACTIF":
        return None
    if not verifier_mot_de_passe(mot_de_passe, utilisateur.mot_de_passe_hash):
        return None

    jeton = secrets.token_urlsafe(32)
    cnx.execute(
        _INSERT_SESSION,
        {
            "id_utilisateur": utilisateur.id_utilisateur,
            "jeton_hash": _hash_jeton(jeton),
            "heures": DUREE_SESSION_HEURES,
        },
    )
    return {
        "access_token": jeton,
        "token_type": "bearer",
        "id_utilisateur": str(utilisateur.id_utilisateur),
        "role": utilisateur.role,
    }


def session_active(cnx: Connection, jeton: str) -> dict[str, str] | None:
    """Renvoie l'identité associée à un jeton valide, ou None."""
    utilisateur = cnx.execute(_SELECT_SESSION, {"jeton_hash": _hash_jeton(jeton)}).first()
    if utilisateur is None:
        return None
    return {
        "id_utilisateur": str(utilisateur.id_utilisateur),
        "email": utilisateur.email,
        "nom": utilisateur.nom,
        "prenom": utilisateur.prenom,
        "role": utilisateur.role,
        "statut": utilisateur.statut,
    }


def fermer_session(cnx: Connection, jeton: str) -> bool:
    """Ferme la session. Renvoie False si le jeton était déjà invalide."""
    resultat = cnx.execute(_FERMER_SESSION, {"jeton_hash": _hash_jeton(jeton)})
    return resultat.rowcount > 0
