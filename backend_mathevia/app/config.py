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


def normaliser_url_bd(url: str) -> str:
    """Les hébergeurs (Railway, Render, Heroku…) fournissent `postgres://` ou `postgresql://` ;
    SQLAlchemy y chercherait le pilote psycopg2, absent : on impose psycopg 3."""
    for prefixe in ("postgres://", "postgresql://"):
        if url.startswith(prefixe):
            return "postgresql+psycopg://" + url[len(prefixe) :]
    return url

# Alias conservé pour compatibilité (anciens imports/tests).
_forcer_pilote_psycopg = normaliser_url_bd


def nettoyer_reglage(valeur: str, a_retirer: str = "\"'") -> str:
    """Retire les espaces, retours à la ligne et guillemets autour d'une valeur collée."""
    return valeur.strip().strip(a_retirer).strip()


@dataclass(frozen=True)
class Parametres:
    nom_application: str = os.getenv("APP_NAME", "AutoPed")
    environnement: str = os.getenv("ENVIRONNEMENT", "developpement")
    url_base_donnees: str = normaliser_url_bd(
        os.getenv(
            "DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/autoped_dev"
        )
    )
    url_base_donnees_test: str = normaliser_url_bd(
        os.getenv(
            "TEST_DATABASE_URL",
            "postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test",
        )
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
    # Envoi d'e-mails (SMTP). Compatible Scaleway Transactional Email (ou tout SMTP).
    # Utilisé quand COURRIEL_PRESTATAIRE=smtp. Non configuré par défaut.
    smtp_hote: str = nettoyer_reglage(os.getenv("SMTP_HOST", ""))
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_utilisateur: str = nettoyer_reglage(os.getenv("SMTP_USERNAME", ""))
    smtp_mot_de_passe: str = os.getenv("SMTP_PASSWORD", "")
    smtp_tls: bool = os.getenv("SMTP_TLS", "oui").strip().lower() in {
        "1",
        "oui",
        "true",
        "vrai",
    }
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
    # Paiement (Sprint 14, ADR-23, conditionnel). PAIEMENT_PRESTATAIRE : « aucun » (défaut,
    # paiement refusé en 503) ou « simulateur » (hors ligne, jamais en production). Le
    # prestataire réel et son bac à sable s'ajoutent après l'atelier T-S14-01 (H22).
    paiement_prestataire: str = os.getenv("PAIEMENT_PRESTATAIRE", "aucun").strip().lower()
    # Après un renouvellement échoué, l'accès reste ouvert pendant ce délai (provisoire).
    delai_grace_jours: int = int(os.getenv("DELAI_GRACE_JOURS", "7"))
    # Sprint 15 (ADR-24) : rétractation d'un particulier, remboursée en entier (provisoire, H24).
    delai_retractation_jours: int = int(os.getenv("DELAI_RETRACTATION_JOURS", "14"))
    # Mentions de l'émetteur sur les factures (à fixer en atelier T-S14-01).
    facture_raison_sociale: str = os.getenv("FACTURE_RAISON_SOCIALE") or "AutoPed (à compléter)"
    facture_adresse: str = os.getenv("FACTURE_ADRESSE") or "Adresse à compléter"
    facture_siren: str = os.getenv("FACTURE_SIREN") or "à compléter"
    facture_tva_intracommunautaire: str = (
        os.getenv("FACTURE_TVA_INTRACOMMUNAUTAIRE") or "à compléter"
    )
    # Sprint 16 (ADR-25) : durcissement. Limitation des requêtes par adresse IP (désactivée
    # par les tests), verrou de connexion par compte, taille maximale d'une requête.
    limitation_requetes: bool = os.getenv("LIMITATION_REQUETES", "oui").strip().lower() in {
        "1",
        "oui",
        "true",
        "vrai",
    }
    limite_authentification_par_minute: int = int(
        os.getenv("LIMITE_AUTHENTIFICATION_PAR_MINUTE", "10")
    )
    limite_paiement_par_minute: int = int(os.getenv("LIMITE_PAIEMENT_PAR_MINUTE", "20"))
    limite_generale_par_minute: int = int(os.getenv("LIMITE_GENERALE_PAR_MINUTE", "300"))
    # Derrière un proxy (nginx) : l'adresse du client est lue dans X-Forwarded-For.
    proxy_de_confiance: bool = os.getenv("PROXY_DE_CONFIANCE", "non").strip().lower() in {
        "1",
        "oui",
        "true",
        "vrai",
    }
    # Échecs de connexion sur un même compte en 15 minutes avant blocage temporaire (429).
    connexion_max_echecs: int = int(os.getenv("CONNEXION_MAX_ECHECS", "10"))
    taille_max_requete_ko: int = int(os.getenv("TAILLE_MAX_REQUETE_KO", "1024"))
    # Documentation interactive (/docs) : fermée en production sauf demande explicite.
    docs_en_production: bool = os.getenv("DOCS_EN_PRODUCTION", "non").strip().lower() in {
        "1",
        "oui",
        "true",
        "vrai",
    }
        # Envoi d'e-mails : COURRIEL_PRESTATAIRE "aucun" (console en développement, rien en
    # production), "resend" (API web de Resend, recommandé), "brevo" (API web de Brevo),
    # "gmail" (API web de Gmail) ou "smtp" (SMTP, ex. Scaleway TEM).
    # Railway bloque le SMTP sortant sur ses offres d'entrée de gamme : préférer une API.
    courriel_prestataire: str = os.getenv("COURRIEL_PRESTATAIRE", "aucun").strip().lower()
    # Espaces et guillemets autour des valeurs retirés : un collage dans l'interface de
    # l'hébergeur en ajoute souvent, et Brevo refuse alors l'expéditeur ou la clé.
    brevo_cle_api: str = nettoyer_reglage(os.getenv("BREVO_CLE_API", ""))
    resend_cle_api: str = nettoyer_reglage(os.getenv("RESEND_API_KEY", ""))
    courriel_expediteur: str = nettoyer_reglage(
        os.getenv("COURRIEL_EXPEDITEUR", os.getenv("EMAIL_FROM", "")), "\"'<>"
    ).lower()
    courriel_expediteur_nom: str = (
        nettoyer_reglage(os.getenv("COURRIEL_EXPEDITEUR_NOM", os.getenv("EMAIL_FROM_NAME", "")))
        or "AutoPed"
    )
    # COURRIEL_PRESTATAIRE=gmail : envoi par l'API de Gmail (OAuth 2.0, droit « gmail.send »
    # seulement). Jeton de rafraîchissement obtenu une fois par scripts/gmail_autoriser.py.
    gmail_client_id: str = nettoyer_reglage(os.getenv("GMAIL_CLIENT_ID", ""))
    gmail_client_secret: str = nettoyer_reglage(os.getenv("GMAIL_CLIENT_SECRET", ""))
    gmail_jeton_rafraichissement: str = nettoyer_reglage(os.getenv("GMAIL_REFRESH_TOKEN", ""))
    # Inscription : l'adresse doit d'abord être prouvée par un code envoyé par e-mail.
    # Désactivé temporairement par défaut (remettre "oui" quand l'envoi e-mail est en place).
    verification_email_obligatoire: bool = os.getenv(
        "VERIFICATION_EMAIL_OBLIGATOIRE", "non"
    ).strip().lower() in {"1", "oui", "true", "vrai"}
    # Assistant IA (ADR-11, plan de sprints B8) : désactivé tant que l'IA n'est pas intégrée.
    # IA_FOURNISSEUR : « aucun » (défaut) ou « simule » (réponses fictives, jamais en production).
    ia_fournisseur: str = os.getenv("IA_FOURNISSEUR", "aucun").strip().lower()
    # Valeur provisoire en attendant le quota par offre (S13, H8).
    ia_quota_journalier: int = int(os.getenv("IA_QUOTA_JOURNALIER", "10"))


parametres = Parametres()
