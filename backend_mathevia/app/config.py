"""Paramètres de l'application, lus depuis les variables d'environnement.

En Sprint 0, une classe dataclass suffit ; `pydantic-settings` pourra être
introduit plus tard si la configuration devient plus complexe.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Le fichier .env est ignoré par Git : jamais de mot de passe dans le code.
load_dotenv()


@dataclass(frozen=True)
class Parametres:
    nom_application: str = os.getenv("APP_NAME", "AutoPed")
    environnement: str = os.getenv("ENVIRONNEMENT", "developpement")
    url_base_donnees: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/autoped_dev",
    )
    url_base_donnees_test: str = os.getenv(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test",
    )
    # Sessions et réinitialisation (Sprint 3, ADR-12). Durées provisoires (Q-10, Q-11, H29).
    session_duree_heures: int = int(os.getenv("SESSION_DUREE_HEURES", "12"))
    reinitialisation_duree_minutes: int = int(os.getenv("REINITIALISATION_DUREE_MINUTES", "30"))
    reinitialisation_max_par_heure: int = int(os.getenv("REINITIALISATION_MAX_PAR_HEURE", "5"))
    # Consentement parental (Sprint 4) : lien valable 7 jours (Q-26), 3 envois par 24 h au plus.
    consentement_parental_duree_jours: int = int(
        os.getenv("CONSENTEMENT_PARENTAL_DUREE_JOURS", "7")
    )
    consentement_parental_max_par_jour: int = int(
        os.getenv("CONSENTEMENT_PARENTAL_MAX_PAR_JOUR", "3")
    )
    # Droits RGPD (Sprint 5) : délai de traitement d'une demande (H2, provisoire).
    droits_rgpd_delai_jours: int = int(os.getenv("DROITS_RGPD_DELAI_JOURS", "30"))
    cookie_session: str = os.getenv("COOKIE_SESSION", "autoped_session")
    # Adresse du frontend, pour construire le lien envoyé par e-mail.
    url_frontend: str = os.getenv("URL_FRONTEND", "http://localhost:5173").rstrip("/")
    # Compilation LaTeX (Sprint 7, ADR-16). LATEX_COMPILATEUR : « aucun » (défaut, compilation
    # refusée en 503) ou « local » (TeX Live sur le serveur, dans le bac à sable bubblewrap).
    latex_compilateur: str = os.getenv("LATEX_COMPILATEUR", "aucun").strip().lower()
    latex_commande: str = os.getenv("LATEX_COMMANDE", "pdflatex")
    # « bwrap » (défaut) ; « aucun » seulement hors production, pour un poste sans bubblewrap.
    latex_bac_a_sable: str = os.getenv("LATEX_BAC_A_SABLE", "bwrap").strip().lower()
    latex_delai_secondes: int = int(os.getenv("LATEX_DELAI_SECONDES", "20"))
    latex_memoire_mo: int = int(os.getenv("LATEX_MEMOIRE_MO", "1024"))
    latex_source_max_ko: int = int(os.getenv("LATEX_SOURCE_MAX_KO", "200"))
    # Quiz (Sprint 10, ADR-19) : une tentative EN_COURS se reprend pendant ce délai, puis
    # elle est terminée d'office (questions sans réponse : 0 point). Provisoire (H6).
    quiz_reprise_jours: int = int(os.getenv("QUIZ_REPRISE_JOURS", "7"))
    # Sprint 13 (ADR-22, conditionnel : paiement en v1 ou v2, H17 à H25) : les offres et les
    # CGV se consultent toujours ; la souscription n'est ouverte que si ce drapeau est vrai.
    abonnements_ouverts: bool = os.getenv("ABONNEMENTS_OUVERTS", "non").strip().lower() in {
        "1",
        "oui",
        "true",
        "vrai",
    }
    # Assistant IA (ADR-11, plan de sprints B8) : désactivé tant que l'IA n'est pas intégrée.
    # IA_FOURNISSEUR : « aucun » (défaut) ou « simule » (réponses fictives, jamais en production).
    ia_fournisseur: str = os.getenv("IA_FOURNISSEUR", "aucun").strip().lower()
    # Valeur provisoire en attendant le quota par offre (S13, H8).
    ia_quota_journalier: int = int(os.getenv("IA_QUOTA_JOURNALIER", "10"))


parametres = Parametres()
