"""Sécurité : hachage des mots de passe (ADR-06). Les jetons de session arrivent en S3.

Argon2id au format PHC, paramètres de l'ADR-06 : m = 19 Mo, t = 2, p = 1.
Le mot de passe en clair n'est jamais stocké, renvoyé ni journalisé.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hacheur = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return _hacheur.hash(mot_de_passe)


def verifier_mot_de_passe(empreinte: str, mot_de_passe: str) -> bool:
    try:
        return _hacheur.verify(empreinte, mot_de_passe)
    except VerificationError, InvalidHashError:
        return False
