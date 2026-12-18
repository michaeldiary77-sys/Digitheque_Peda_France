"""Purge des données techniques échues (Sprint 16, T-S16-07, ADR-25).

À planifier une fois par jour, comme les échéances :

    python -m scripts.purge

Supprime les sessions expirées ou fermées depuis plus de `PURGE_SESSIONS_JOURS` jours (30 par
défaut, le temps d'une enquête sur un incident) et les jetons de réinitialisation expirés,
ainsi que les invitations (classe, établissement) de plus de 30 jours ou annulées,
et les photos de copies jamais rendues, après 30 jours. Termine les Battles dont la date limite
est passée et supprime celles de plus d'un an.
Le journal d'audit n'est pas concerné : il est immuable (ADR-14) et sa durée de conservation
reste à décider (voir docs/VERIFICATION_RGPD_S16.md).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.db import moteur
from app.models import JetonReinitialisation, SessionUtilisateur
from app.services import battles, equipe, invitations, pages_copie
from app.services.verification_email import purger_verifications

SESSIONS_JOURS = int(os.getenv("PURGE_SESSIONS_JOURS", "30"))


@dataclass(frozen=True)
class Bilan:
    sessions: int
    jetons: int
    verifications: int = 0
    invitations: int = 0
    pages: int = 0
    battles: int = 0


def purger(session: Session, maintenant: datetime | None = None, jours: int = SESSIONS_JOURS):
    maintenant = maintenant or datetime.now(UTC)
    limite = maintenant - timedelta(days=jours)
    sessions = session.execute(
        delete(SessionUtilisateur).where(
            or_(
                SessionUtilisateur.date_expiration < limite,
                SessionUtilisateur.date_fermeture < limite,
            )
        )
    ).rowcount
    jetons = session.execute(
        delete(JetonReinitialisation).where(JetonReinitialisation.date_expiration < maintenant)
    ).rowcount
    verifications = purger_verifications(session, maintenant)
    invitees = invitations.purger(session, maintenant) + equipe.purger(session, maintenant)
    pages = pages_copie.purger(session, maintenant)
    battles.cloturer_echues(session)
    anciennes = battles.purger(session, maintenant)
    session.commit()
    return Bilan(sessions, jetons, verifications, invitees, pages, anciennes)


def main() -> None:
    with Session(moteur()) as session:
        bilan = purger(session)
    print(
        f"Sessions supprimées : {bilan.sessions} ; jetons supprimés : {bilan.jetons} ; "
        f"vérifications d'e-mail supprimées : {bilan.verifications} ; "
        f"invitations supprimées : {bilan.invitations} ; "
        f"photos de copies jamais rendues supprimées : {bilan.pages} ; "
        f"anciennes Battles supprimées : {bilan.battles}."
    )


if __name__ == "__main__":
    main()
