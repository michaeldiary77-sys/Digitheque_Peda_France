"""Purge des sessions et jetons échus (Sprint 16, T-S16-07, ADR-25)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import JetonReinitialisation, SessionUtilisateur
from app.services.authentification import empreinte, nouveau_jeton
from scripts.purge import purger
from tests.test_profils import creer_compte


def compter(session: Session, modele, uid) -> int:
    return session.scalar(
        select(func.count()).select_from(modele).where(modele.id_utilisateur == uid)
    )


def test_purge_des_sessions_et_jetons_echus(nouveau_client, moteur):
    compte = creer_compte(nouveau_client)
    uid = compte["id_utilisateur"]
    with Session(moteur) as session:
        session.add(
            JetonReinitialisation(
                id_utilisateur=uid,
                valeur_hash=empreinte(nouveau_jeton()),
                date_expiration=datetime.now(UTC) + timedelta(minutes=30),
                utilise=False,
            )
        )
        session.commit()
        assert compter(session, SessionUtilisateur, uid) == 1
        assert compter(session, JetonReinitialisation, uid) == 1
        # Aujourd'hui : rien n'est échu, rien n'est supprimé.
        purger(session)
        assert compter(session, SessionUtilisateur, uid) == 1
        assert compter(session, JetonReinitialisation, uid) == 1
        # Dans 40 jours : la session (12 h) est expirée depuis plus de 30 jours.
        purger(session, datetime.now(UTC) + timedelta(days=40))
        assert compter(session, SessionUtilisateur, uid) == 0
        assert compter(session, JetonReinitialisation, uid) == 0
