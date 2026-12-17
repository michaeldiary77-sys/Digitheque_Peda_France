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

from sqlalchemy import delete, select, update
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


class CodePerime(Exception):
    """Aucun code utilisable pour cette adresse : il faut en demander un nouveau."""


def _empreinte_code(email: str, code: str, usage: str) -> str:
    return hashlib.sha256(f"{usage}:{email}:{code}".encode()).hexdigest()


def nouveau_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def demander_code(session: Session, email: str, usage: str = INSCRIPTION) -> str:
    """Crée un code pour l'adresse et le renvoie (à envoyer par e-mail, jamais à journaliser).

    Lève `TropDeDemandes` si un code encore utilisable a été demandé il y a moins d'une
    minute, ou si 5 codes ont déjà été envoyés dans l'heure."""
    instant = maintenant()
    recentes = list(
        session.scalars(
            select(VerificationEmail)
            .where(
                VerificationEmail.email == email,
                VerificationEmail.date_creation > instant - timedelta(hours=1),
            )
            .order_by(VerificationEmail.date_creation.desc())
        )
    )
    # Un code déjà confirmé, utilisé ou bloqué ne doit pas empêcher d'en recevoir un autre.
    dernier = recentes[0] if recentes else None
    if (
        dernier is not None
        and dernier.date_creation > instant - DELAI_RENVOI
        and dernier.jeton_hash is None
        and not dernier.utilise
        and dernier.tentatives < ESSAIS_MAX
    ):
        attente = dernier.date_creation + DELAI_RENVOI - instant
        raise TropDeDemandes(max(1, int(attente.total_seconds()) + 1), "CODE_RECENT")
    if len(recentes) >= ENVOIS_PAR_HEURE:
        attente = recentes[-1].date_creation + timedelta(hours=1) - instant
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


def _verifier_code(
    session: Session, email: str, code: str, usage: str, *, dernier_seulement: bool
) -> VerificationEmail | None:
    """La vérification si le code est juste ; sinon None. Lève `CodePerime` si plus aucun
    code n'est utilisable pour l'adresse (expiré, déjà utilisé ou trop d'essais).

    Un essai faux est décompté sur tous les codes encore valables (et enregistré). Les lignes
    sont verrouillées : des essais simultanés ne contournent pas la limite."""
    instant = maintenant()
    requete = (
        select(VerificationEmail)
        .where(VerificationEmail.email == email)
        .order_by(VerificationEmail.date_creation.desc())
        .with_for_update()
    )
    if dernier_seulement:
        requete = requete.limit(1)
    valables = [
        v
        for v in session.scalars(requete)
        if not v.utilise and v.date_expiration > instant and v.tentatives < ESSAIS_MAX
    ]
    if not valables:
        raise CodePerime
    attendu = _empreinte_code(email, code, usage)
    for verification in valables:
        if hmac.compare_digest(verification.code_hash, attendu):
            return verification
    for verification in valables:
        verification.tentatives += 1
    session.flush()
    return None


def utiliser_code(session: Session, email: str, code: str, usage: str) -> bool:
    """Vrai si le code est juste pour cet usage ; il ne pourra plus resservir. Seul le
    dernier code demandé est accepté."""
    verification = _verifier_code(session, email, code, usage, dernier_seulement=True)
    if verification is None:
        return False
    verification.utilise = True
    session.flush()
    return True


def confirmer_code(session: Session, email: str, code: str) -> tuple[str, datetime] | None:
    """Jeton d'inscription et sa date d'expiration si le code est juste ; sinon None.

    Tout code encore valable est accepté, pas seulement le dernier : les e-mails peuvent
    arriver en retard ou dans le désordre. Le même code peut être confirmé de nouveau tant que
    le compte n'est pas créé (création refusée, réponse perdue) : un nouveau jeton remplace
    l'ancien."""
    verification = _verifier_code(session, email, code, INSCRIPTION, dernier_seulement=False)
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
    # Le compte va être créé : aucun autre code de cette adresse ne doit resservir.
    session.execute(
        update(VerificationEmail).where(VerificationEmail.email == email).values(utilise=True)
    )
    return True


def purger_verifications(session: Session, instant: datetime) -> int:
    """Supprime les vérifications de plus d'un jour (codes et jetons tous expirés)."""
    return session.execute(
        delete(VerificationEmail).where(
            VerificationEmail.date_creation < instant - timedelta(days=1)
        )
    ).rowcount
