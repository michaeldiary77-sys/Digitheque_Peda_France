"""T-S1-17 (mis à jour en S2, S6–S15, 0018 à 0024) — 66 tables, aucun secret, une tête."""

from __future__ import annotations

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

from app.models import Base
from tests.conftest import config_alembic

TABLES_ATTENDUES = {
    "utilisateur",
    "consentement_rgpd",
    "refus_consentement_rgpd",
    "consentement_parental",
    "session",
    "jeton_reinitialisation",
    "demande_droit_rgpd",
    "evenement_audit",
}

# Sprint 2 : annexe A du livrable 1, migration 0005.
TABLES_PROFIL = {
    "etablissement",
    "profil_apprenant",
    "profil_parent",
    "lien_parent_enfant",
    "profil_enseignant_formateur",
    "profil_tuteur",
    "rattachement_tuteur_apprenant",
    "profil_concepteur",
    "profil_relecteur",
    "profil_administrateur",
    "profil_administrateur_etablissement",
}

# Sprint 6 : référentiel et ressources, migration 0008.
TABLES_S6 = {
    "cycle",
    "niveau",
    "discipline",
    "notion",
    "type_raisonnement",
    "ressource",
    "ressource_notion",
    "livre",
    "fiche_methode",
    "quiz",
    "exercice",
}

# Sprint 7 : versions LaTeX et compilations, migration 0009.
TABLES_S7 = {"version_document", "compilation"}

# Sprint 8 : relecture et droits d'auteur, migration 0010.
TABLES_S8 = {"relecture", "droits_auteur"}

# Sprint 9 : quiz, migration 0011.
TABLES_S9 = {"question", "tentative_quiz", "reponse_apprenant"}

# Sprint 10 : corrections détaillées, migration 0012.
TABLES_S10 = {"correction"}

# Sprint 11 : groupes et affectations, migration 0013.
TABLES_S11 = {"groupe", "appartenance_groupe", "affectation"}

# Sprint 12 : parcours et orientations, migration 0014.
TABLES_S12 = {"parcours", "element_parcours", "orientation"}

# Sprint 13 : offres et abonnements, migration 0015.
TABLES_S13 = {"offre", "cgv", "abonnement", "acceptation_cgv", "place"}

# Sprint 14 : paiements et factures, migration 0016.
TABLES_S14 = {"moyen_paiement", "paiement", "facture"}

# Sprint 15 : remboursements, avoirs, litiges, migration 0017.
TABLES_S15 = {"remboursement", "avoir", "litige"}

# Vérification de l'adresse e-mail avant l'inscription, migration 0018.
TABLES_VERIFICATION = {"verification_email"}

# Espace de l'enseignant, migration 0019.
TABLES_ENSEIGNANT = {"cours", "invitation_classe", "copie"}

# Copies en photo, migration 0020.
TABLES_PHOTOS = {"page_copie"}

# Équipe d'un établissement, migration 0021.
TABLES_EQUIPE = {"membre_etablissement"}

# Battles, migration 0023.
TABLES_BATTLES = {
    "joueur_battle",
    "battle",
    "question_battle",
    "participation_battle",
    "reponse_battle",
}


def test_soixante_six_tables_existent(moteur):
    tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
    assert (
        tables
        == TABLES_ATTENDUES
        | TABLES_PROFIL
        | TABLES_S6
        | TABLES_S7
        | TABLES_S8
        | TABLES_S9
        | TABLES_S10
        | TABLES_S11
        | TABLES_S12
        | TABLES_S13
        | TABLES_S14
        | TABLES_S15
        | TABLES_VERIFICATION
        | TABLES_ENSEIGNANT
        | TABLES_PHOTOS
        | TABLES_EQUIPE
        | TABLES_BATTLES
    )


def test_colonnes_au_total():
    # 46 colonnes du Sprint 1 + 77 de profil (annexe A) + 2 du Sprint 4 (0006)
    # + 51 du Sprint 6 (22 du référentiel, 29 des ressources, 0008)
    # + 16 du Sprint 7 (ressource.id_auteur, 7 de version_document, 8 de compilation, 0009)
    # + 16 du Sprint 8 (ressource.indexable, 8 de relecture, 7 de droits_auteur, 0010)
    # + 29 du Sprint 9 (12 de question, 8 de tentative_quiz, 9 de reponse_apprenant, 0011)
    # + 9 du Sprint 10 (tentative_quiz.mode, reponse_apprenant.auto_evaluation, 7 de correction)
    # + 14 du Sprint 11 (5 de groupe, 3 d'appartenance_groupe, 6 d'affectation, 0013)
    # + 23 du Sprint 12 (3 × 2 de vérification des liens, 5 de parcours, 4 d'element_parcours,
    #   affectation.id_parcours, 7 d'orientation, 0014)
    # + 43 du Sprint 13 (12 d'offre, 7 de cgv, 14 d'abonnement, 5 d'acceptation_cgv,
    #   5 de place, 0015)
    # + 45 du Sprint 14 (4 d'abonnement, 12 de moyen_paiement, 13 de paiement, 16 de facture,
    #   0016)
    # + 39 du Sprint 15 (12 de remboursement, 15 d'avoir, 9 de litige,
    #   abonnement.id_offre_suivante, place.id_groupe, groupe.id_abonnement, 0017)
    # + 9 de verification_email (0018)
    # + 17 de l'espace enseignant (exercice.corrige, 2 de cours, 6 d'invitation_classe,
    #   8 de copie, 0019)
    # + 5 de page_copie (0020)
    # + 8 de membre_etablissement (0021)
    # + 32 des Battles (3 de joueur, 9 de battle, 3 de question, 12 de participation,
    #   5 de reponse, 0023)
    # + 3 appréciations de copie (0024).
    assert sum(len(table.columns) for table in Base.metadata.tables.values()) == 484


def test_modeles_conformes_aux_migrations(moteur):
    """Aucun écart entre les modèles SQLAlchemy et le schéma créé par les migrations."""
    with moteur.connect() as connexion:
        ecarts = compare_metadata(
            MigrationContext.configure(connexion, opts={"compare_type": True}), Base.metadata
        )
    assert ecarts == []


def test_aucune_colonne_de_secret_en_clair():
    interdites = {"mot_de_passe", "jeton", "valeur"}
    colonnes = [
        colonne.name for table in Base.metadata.tables.values() for colonne in table.columns
    ]
    assert not [nom for nom in colonnes if nom in interdites]
    for attendue in ("mot_de_passe_hash", "jeton_hash", "valeur_hash"):
        assert attendue in colonnes


def test_une_seule_tete_alembic():
    tetes = ScriptDirectory.from_config(config_alembic()).get_heads()
    assert tetes == ["0024_criteres_copie"]
