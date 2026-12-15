"""Tests unitaires du hachage des mots de passe."""

from app.services.auth import hasher_mot_de_passe, verifier_mot_de_passe


def test_hash_verifie_le_bon_mot_de_passe():
    hash_stocke = hasher_mot_de_passe("Secret123!")
    assert hash_stocke.startswith("pbkdf2_sha256$")
    assert verifier_mot_de_passe("Secret123!", hash_stocke) is True


def test_hash_refuse_le_mauvais_mot_de_passe():
    hash_stocke = hasher_mot_de_passe("Secret123!")
    assert verifier_mot_de_passe("incorrect", hash_stocke) is False


def test_hash_refuse_un_format_inconnu():
    assert verifier_mot_de_passe("Secret123!", "$argon2id$v=19$sel$hash") is False
