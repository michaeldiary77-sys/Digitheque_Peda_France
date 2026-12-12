"""Traite les échéances des abonnements (Sprint 14, T-S14-08, ADR-23).

À planifier une fois par jour (cron, minuteur systemd) :

    python -m scripts.echeances

Renouvelle les abonnements arrivés à échéance (s'ils ne sont pas résiliés), suspend ceux dont
le délai de grâce est écoulé et termine ceux qui ne se renouvellent pas. Idempotent : le
relancer ne débite rien deux fois. Le prestataire vient de PAIEMENT_PRESTATAIRE.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import parametres
from app.db import moteur
from app.services.paiements import traiter_echeances
from app.services.prestataire import PrestataireAucun, creer_prestataire


def main() -> None:
    prestataire = creer_prestataire(parametres.paiement_prestataire, parametres.environnement)
    if isinstance(prestataire, PrestataireAucun):
        raise SystemExit("Aucun prestataire de paiement configuré (PAIEMENT_PRESTATAIRE).")
    with Session(moteur()) as session:
        bilan = traiter_echeances(session, prestataire)
    print(
        f"Renouvelés : {bilan.renouveles} ; échecs : {bilan.echecs} ; suspendus : "
        f"{bilan.suspendus} ; terminés : {bilan.resilies} ; prestataire injoignable : "
        f"{bilan.injoignables}"
    )


if __name__ == "__main__":
    main()
