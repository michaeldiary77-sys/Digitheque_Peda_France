"""Codes à 6 chiffres envoyés par e-mail : inscription et mot de passe oublié.

1. `demander_code` : un code à 6 chiffres, valable 15 minutes, est créé pour l'adresse
   (un renvoi par minute au plus, 5 par heure).
2. `confirmer_code` : 5 essais au plus ; un code juste donne un jeton valable 30 minutes.
3. `consommer_jeton` : l'inscription utilise le jeton une seule fois, pour cette adresse.

Mot de passe oublié : `utiliser_code` vérifie le code et le consomme en une seule étape.
Un code ne vaut que pour l'usage demandé. Les limites d'envoi sont communes aux deux usages.

Seules les empreintes sont stockées. Le code est lié à l'adresse et à son
usage dans son empreinte.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import VerificationEmail
from app.services.authentification import empreinte, maintenant, nouveau_jeton

DUREE_CODE = timedelta(minutes=15)
DUREE_JETON = timedelta(minutes=30)
ESSAIS_MAX = 5
DELAI_RENVOI = timedelta(seconds=60)
ENVOIS_PAR_HEURE = 5
INSCRIPTION = "inscription"
MOT_DE_PASSE = "mot-de-passe"


class TropDeDemandes(Exception):
    """`CODE_RECENT` : un code part il y a moins d'une minute (il reste valable) ;
    `TROP_DE_CODES` : 5 codes déjà envoyés dans l'heure pour cette adresse."""

    def __init__(self, secondes: int, code: str) -> None:
        super().__init__(secondes, code)
        self.secondes = secondes
        self.code = code


def _empreinte_code(email: str, code: str, usage: str) -> str:
    return hashlib.sha256(f"{usage}:{email}:{code}".encode()).hexdigest()


def nouveau_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def demander_code(session: Session, email: str, usage: str = INSCRIPTION) -> str:
    """Crée un code pour l'adresse et le renvoie (à envoyer par e-mail, jamais à journaliser).

    Lève `TropDeDemandes` si un code a été demandé il y a moins d'une minute, ou si
    5 codes ont déjà été envoyés dans l'heure."""
    instant = maintenant()
    recentes = list(
        session.scalars(
            select(VerificationEmail.date_creation)
            .where(
                VerificationEmail.email == email,
                VerificationEmail.date_creation > instant - timedelta(hours=1),
            )
            .order_by(VerificationEmail.date_creation.desc())
        )
    )
    if recentes and recentes[0] > instant - DELAI_RENVOI:
        attente = recentes[0] + DELAI_RENVOI - instant
        raise TropDeDemandes(max(1, int(attente.total_seconds()) + 1), "CODE_RECENT")
    if len(recentes) >= ENVOIS_PAR_HEURE:
        attente = recentes[-1] + timedelta(hours=1) - instant
        raise TropDeDemandes(max(1, int(attente.total_seconds()) + 1), "TROP_DE_CODES")

    code = nouveau_code()
    session.add(
        VerificationEmail(
            email=email,
            code_hash=_empreinte_code(email, code, usage),
            date_creation=instant,
            date_expiration=instant + DUREE_CODE,
            tentatives=0,
        )
    )
    session.flush()
    return code


def _verifier_code(session: Session, email: str, code: str, usage: str) -> VerificationEmail | None:
    """La vérification si le code est juste ; sinon None.

    Seul le dernier code demandé compte. Un essai faux est décompté (et enregistré). La ligne
    est verrouillée : des essais simultanés ne contournent pas la limite."""
    instant = maintenant()
    verification = session.scalars(
        select(VerificationEmail)
        .where(VerificationEmail.email == email)
        .order_by(VerificationEmail.date_creation.desc())
        .limit(1)
        .with_for_update()
    ).first()
    if (
        verification is None
        or verification.utilise
        or verification.jeton_hash is not None
        or verification.date_expiration <= instant
        or verification.tentatives >= ESSAIS_MAX
    ):
        return None
    if not hmac.compare_digest(verification.code_hash, _empreinte_code(email, code, usage)):
        verification.tentatives += 1
        session.flush()
        return None
    return verification


def utiliser_code(session: Session, email: str, code: str, usage: str) -> bool:
    """Vrai si le code est juste pour cet usage ; il ne pourra plus resservir."""
    verification = _verifier_code(session, email, code, usage)
    if verification is None:
        return False
    verification.utilise = True
    session.flush()
    return True


def confirmer_code(session: Session, email: str, code: str) -> tuple[str, datetime] | None:
    """Jeton d'inscription et sa date d'expiration si le code est juste ; sinon None."""
    verification = _verifier_code(session, email, code, INSCRIPTION)
    if verification is None:
        return None
    jeton = nouveau_jeton()
    verification.jeton_hash = empreinte(jeton)
    verification.date_expiration_jeton = maintenant() + DUREE_JETON
    session.flush()
    return jeton, verification.date_expiration_jeton


def consommer_jeton(session: Session, email: str, jeton: str) -> bool:
    """Vrai si le jeton est valable pour cette adresse ; il ne pourra plus resservir."""
    verification = session.scalars(
        select(VerificationEmail).where(VerificationEmail.jeton_hash == empreinte(jeton))
    ).first()
    if (
        verification is None
        or verification.utilise
        or verification.email != email
        or verification.date_expiration_jeton is None
        or verification.date_expiration_jeton <= maintenant()
    ):
        return False
    verification.utilise = True
    session.flush()
    return True


def purger_verifications(session: Session, instant: datetime) -> int:
    """Supprime les vérifications de plus d'un jour (codes et jetons tous expirés)."""
    return session.execute(
        delete(VerificationEmail).where(
            VerificationEmail.date_creation < instant - timedelta(days=1)
        )
    ).rowcount
