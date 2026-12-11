"""Jeu d'essai fictif — 8 tables remplies, e-mails .invalid, aucun secret en clair.

Par défaut, la base `plateforme_test` est ciblée (jamais `autoped_dev` pendant
le Sprint 1). Une URL explicite peut être passée à `seeder(url)`.
Usage : python scripts/seed_dev.py   (après `alembic upgrade head`)
"""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import parametres  # noqa: E402
from app.models import (  # noqa: E402
    ConsentementParental,
    ConsentementRGPD,
    DemandeDroitRGPD,
    EvenementAudit,
    JetonReinitialisation,
    RefusConsentementRGPD,
    RoleUtilisateur,
    SessionUtilisateur,
    StatutConsentementParental,
    TypeDroit,
    TypeEvenementAudit,
    Utilisateur,
)

HASH_ARGON2_FICTIF = "$argon2id$v=19$m=19456,t=2,p=1$c2FsdA$ZmFrZUVtcHJlaW50ZQ"
TABLES = (
    "utilisateur",
    "consentement_rgpd",
    "refus_consentement_rgpd",
    "consentement_parental",
    "session",
    "jeton_reinitialisation",
    "demande_droit_rgpd",
    "evenement_audit",
)


def seeder(url: str | None = None) -> dict[str, int]:
    """Charge les données fictives et renvoie le nombre de lignes par table."""
    moteur = create_engine(url or parametres.url_base_donnees_test)
    maintenant = datetime.now(UTC)
    try:
        with Session(moteur) as session:
            apprenant = Utilisateur(
                email="apprenant1@exemple.invalid",
                mot_de_passe_hash=HASH_ARGON2_FICTIF,
                nom="Rakoto",
                prenom="Aina",
                role=RoleUtilisateur.APPRENANT,
                date_naissance=date(2012, 5, 20),
            )
            parent = Utilisateur(
                email="parent1@exemple.invalid",
                mot_de_passe_hash=HASH_ARGON2_FICTIF,
                nom="Rakoto",
                prenom="Hery",
                role=RoleUtilisateur.PARENT,
            )
            session.add_all([apprenant, parent])
            session.flush()

            session.add_all(
                [
                    ConsentementRGPD(id_utilisateur=apprenant.id_utilisateur, decision=True),
                    ConsentementRGPD(id_utilisateur=parent.id_utilisateur, decision=True),
                    RefusConsentementRGPD(),
                    ConsentementParental(
                        id_utilisateur=apprenant.id_utilisateur,
                        id_parent=parent.id_utilisateur,
                        email_parent=parent.email,
                        statut=StatutConsentementParental.CONFIRME,
                        date_decision=maintenant - timedelta(days=1),
                    ),
                    SessionUtilisateur(
                        id_utilisateur=apprenant.id_utilisateur,
                        jeton_hash="1" * 64,
                        date_expiration=maintenant + timedelta(hours=12),
                    ),
                    JetonReinitialisation(
                        id_utilisateur=parent.id_utilisateur,
                        valeur_hash="2" * 64,
                        date_expiration=maintenant + timedelta(minutes=30),
                    ),
                    DemandeDroitRGPD(
                        id_utilisateur=apprenant.id_utilisateur, type_droit=TypeDroit.ACCES
                    ),
                    EvenementAudit(
                        id_utilisateur=apprenant.id_utilisateur,
                        id_utilisateur_auteur=parent.id_utilisateur,
                        type_evenement=TypeEvenementAudit.MODIFICATION_COMPTE,
                        action="CHANGEMENT_ROLE",
                        details="APPRENANT -> TUTEUR",
                    ),
                ]
            )
            session.commit()

            return {
                table: session.scalar(text(f"SELECT count(*) FROM {table}")) for table in TABLES
            }
    finally:
        moteur.dispose()


if __name__ == "__main__":
    resultats = seeder()
    for table, total in resultats.items():
        print(f"{table}: {total} ligne(s)")
