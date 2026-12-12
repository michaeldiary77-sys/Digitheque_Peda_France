"""Offres de départ (Sprint 13, ADR-22) — prix **provisoires**, à fixer à l'atelier (H19).

Aucune CGV n'est chargée : le texte doit être validé par un juriste puis publié par un
administrateur (`POST /admin/cgv`). Le chargement est idempotent (même code, même offre).

Usage, depuis backend_mathevia, après `alembic upgrade head` :
    python scripts/offres_depart.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from decimal import Decimal  # noqa: E402

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import parametres  # noqa: E402
from app.models import Offre, Periodicite, TypeTitulaire  # noqa: E402

TVA = Decimal("20.00")  # taux normal français, provisoire (atelier T-S13-01)

OFFRES = (
    {
        "code": "ESSENTIEL_MENSUEL",
        "libelle": "Essentiel — mensuel",
        "description": "Toutes les ressources « abonnés » pour un apprenant, sans engagement.",
        "type_titulaire": TypeTitulaire.PARTICULIER,
        "periodicite": Periodicite.MENSUELLE,
        "prix_ht_centimes": 666,  # 7,99 € TTC
        "taux_tva": TVA,
        "nombre_places": 1,
    },
    {
        "code": "ESSENTIEL_ANNUEL",
        "libelle": "Essentiel — annuel",
        "description": "La même offre, payée une fois par an (deux mois offerts).",
        "type_titulaire": TypeTitulaire.PARTICULIER,
        "periodicite": Periodicite.ANNUELLE,
        "prix_ht_centimes": 6658,  # 79,90 € TTC
        "taux_tva": TVA,
        "nombre_places": 1,
    },
    {
        "code": "ETABLISSEMENT_30",
        "libelle": "Établissement — 30 places",
        "description": "Une classe : 30 places à attribuer à vos apprenants.",
        "type_titulaire": TypeTitulaire.ETABLISSEMENT,
        "periodicite": Periodicite.ANNUELLE,
        "prix_ht_centimes": 125000,  # 1 500,00 € TTC
        "taux_tva": TVA,
        "nombre_places": 30,
    },
)


def charger(session: Session) -> int:
    ajoutees = 0
    for donnees in OFFRES:
        if session.scalar(select(Offre.id_offre).where(Offre.code == donnees["code"])):
            continue
        session.add(Offre(**donnees))
        ajoutees += 1
    session.flush()
    return ajoutees


def main() -> None:
    moteur = create_engine(parametres.url_base_donnees)
    try:
        with Session(moteur) as session:
            ajoutees = charger(session)
            session.commit()
        print(f"{ajoutees} offre(s) ajoutée(s) ({len(OFFRES)} au total).")
    finally:
        moteur.dispose()


if __name__ == "__main__":
    main()
