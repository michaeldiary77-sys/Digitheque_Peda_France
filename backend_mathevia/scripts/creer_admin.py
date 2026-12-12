"""Crée un compte ADMINISTRATEUR (Sprint 5).

Le rôle ADMINISTRATEUR ne s'attribue jamais par l'API : ce script, lancé par une personne
qui a accès au serveur, est le seul moyen de créer le premier administrateur.

Usage, depuis backend_mathevia avec l'environnement virtuel actif :
    python scripts/creer_admin.py admin@exemple.fr Nom Prenom
    python scripts/creer_admin.py admin@exemple.fr Nom Prenom --perimetre JOURNAL_AUDIT

Le mot de passe est lu dans la variable ADMIN_MOT_DE_PASSE ou demandé au clavier ; il n'est
jamais affiché ni enregistré en clair (ADR-06). Base visée : DATABASE_URL (.env).
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import parametres  # noqa: E402
from app.models import (  # noqa: E402
    PerimetreAdministration,
    ProfilAdministrateur,
    RoleUtilisateur,
    StatutCompte,
    TypeEvenementAudit,
    Utilisateur,
)
from app.security import hacher_mot_de_passe  # noqa: E402
from app.services.authentification import journaliser, maintenant  # noqa: E402
from app.services.comptes import trouver_par_email  # noqa: E402
from app.services.consentements import enregistrer_decision_rgpd  # noqa: E402

LONGUEUR_MINIMALE = 12


def creer_administrateur(
    session: Session,
    email: str,
    nom: str,
    prenom: str,
    mot_de_passe: str,
    perimetre: list[PerimetreAdministration],
    fonction: str = "Administrateur de la plateforme",
) -> Utilisateur:
    """Compte ACTIF, profil administrateur complet, consentement RGPD daté, création tracée."""
    email = email.strip().lower()
    if trouver_par_email(session, email) is not None:
        raise ValueError("Un compte existe déjà avec cette adresse e-mail.")
    if len(mot_de_passe) < LONGUEUR_MINIMALE:
        raise ValueError(f"Le mot de passe doit faire au moins {LONGUEUR_MINIMALE} caractères.")
    if not perimetre:
        raise ValueError("Le périmètre ne peut pas être vide.")

    administrateur = Utilisateur(
        email=email,
        mot_de_passe_hash=hacher_mot_de_passe(mot_de_passe),
        nom=nom.strip(),
        prenom=prenom.strip(),
        role=RoleUtilisateur.ADMINISTRATEUR,
        statut_compte=StatutCompte.ACTIF,
    )
    session.add(administrateur)
    session.flush()
    session.add(
        ProfilAdministrateur(
            id_utilisateur=administrateur.id_utilisateur,
            fonction=fonction,
            perimetre=list(dict.fromkeys(perimetre)),
            date_engagement_confidentialite=maintenant(),
        )
    )
    enregistrer_decision_rgpd(session, administrateur, True)
    journaliser(
        session,
        TypeEvenementAudit.MODIFICATION_COMPTE,
        "CREATION_ADMINISTRATEUR",
        administrateur,
        "périmètre : " + ", ".join(p.value for p in dict.fromkeys(perimetre)),
        auteur=None,  # action système, hors API
    )
    return administrateur


def lire_mot_de_passe() -> str:
    mot_de_passe = os.getenv("ADMIN_MOT_DE_PASSE")
    if mot_de_passe:
        return mot_de_passe
    premier = getpass.getpass("Mot de passe : ")
    if getpass.getpass("Confirmation : ") != premier:
        raise SystemExit("Les deux saisies sont différentes.")
    return premier


def main() -> None:
    analyse = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyse.add_argument("email")
    analyse.add_argument("nom")
    analyse.add_argument("prenom")
    analyse.add_argument(
        "--perimetre",
        nargs="+",
        choices=[p.value for p in PerimetreAdministration],
        default=[p.value for p in PerimetreAdministration],
        help="Périmètres d'administration (par défaut : tous).",
    )
    arguments = analyse.parse_args()

    moteur = create_engine(parametres.url_base_donnees)
    try:
        with Session(moteur) as session:
            administrateur = creer_administrateur(
                session,
                arguments.email,
                arguments.nom,
                arguments.prenom,
                lire_mot_de_passe(),
                [PerimetreAdministration(p) for p in arguments.perimetre],
            )
            session.commit()
            print(f"Administrateur créé : {administrateur.email}")
    except ValueError as erreur:
        raise SystemExit(str(erreur)) from erreur
    finally:
        moteur.dispose()


if __name__ == "__main__":
    main()
