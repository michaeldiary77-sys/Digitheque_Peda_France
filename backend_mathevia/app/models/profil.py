"""Tables de profil par rôle (Sprint 2, annexe A du livrable 1, migration 0005).

Chaque profil est en relation 1-1 avec `utilisateur` (ADR-01) : sa clé primaire est
`id_utilisateur`. La conformité « rôle du compte = table de profil » est contrôlée par
l'application (Q-16). Le cycle est dérivé du niveau et n'est pas stocké.

Contraintes : les clés étrangères et les UNIQUE composites portent un nom explicite,
identique à celui de la migration 0005 (ADR-07). Les CHECK reçoivent un nom court que la
convention de `base.py` préfixe en `ck_<table>_<nom>`.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum as PyEnum
from uuid import UUID as PyUUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKeyConstraint,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, CHAR, INTEGER
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .enums import (
    FonctionEtablissement,
    LienParente,
    MaitriseLatex,
    MoyenVerificationLien,
    NiveauScolaire,
    ObjectifApprentissage,
    PerimetreAdministration,
    QualificationRelecteur,
    StatutEnseignant,
    StatutLien,
    TypeAccompagnement,
    TypeEtablissement,
)


def type_enum(enum: type[PyEnum], nom: str) -> Enum:
    """ENUM natif déjà créé par la migration ; la base stocke les valeurs (ex. « 6E »)."""
    return Enum(
        enum,
        name=nom,
        create_type=False,
        values_callable=lambda e: [m.value for m in e],
    )


NIVEAU = type_enum(NiveauScolaire, "niveau_scolaire")


def fk_utilisateur(table: str, colonne: str = "id_utilisateur", ondelete: str = "CASCADE"):
    return ForeignKeyConstraint(
        [colonne],
        ["utilisateur.id_utilisateur"],
        name=f"fk_{table}_{colonne}",
        ondelete=ondelete,
    )


def date_completion() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Etablissement(Base):
    __tablename__ = "etablissement"
    __table_args__ = (
        CheckConstraint("length(btrim(nom)) > 0", name="nom_non_vide"),
        CheckConstraint(
            "nombre_apprenants_estime IS NULL OR nombre_apprenants_estime BETWEEN 1 AND 100000",
            name="nombre_apprenants",
        ),
    )

    id_etablissement: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    nom: Mapped[str] = mapped_column(Text, nullable=False)
    type_etablissement: Mapped[TypeEtablissement] = mapped_column(
        type_enum(TypeEtablissement, "type_etablissement"), nullable=False
    )
    adresse: Mapped[str] = mapped_column(Text, nullable=False)
    code_postal: Mapped[str | None] = mapped_column(Text, nullable=True)
    ville: Mapped[str] = mapped_column(Text, nullable=False)
    pays: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    identifiant_officiel: Mapped[str | None] = mapped_column(Text, nullable=True)
    nombre_apprenants_estime: Mapped[int | None] = mapped_column(INTEGER, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProfilApprenant(Base):
    __tablename__ = "profil_apprenant"
    __table_args__ = (
        fk_utilisateur("profil_apprenant"),
        # Sprint 6 (migration 0008) : le niveau désigne une ligne du référentiel.
        ForeignKeyConstraint(
            ["niveau"], ["niveau.code"], name="fk_profil_apprenant_niveau", ondelete="RESTRICT"
        ),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    niveau: Mapped[NiveauScolaire] = mapped_column(NIVEAU, nullable=False)
    etablissement_frequente: Mapped[str | None] = mapped_column(Text, nullable=True)
    objectif: Mapped[ObjectifApprentissage | None] = mapped_column(
        type_enum(ObjectifApprentissage, "objectif_apprentissage"), nullable=True
    )
    notions_a_renforcer: Mapped[list[str] | None] = mapped_column(ARRAY(Text), nullable=True)
    date_completion: Mapped[datetime] = date_completion()


class ProfilParent(Base):
    __tablename__ = "profil_parent"
    __table_args__ = (fk_utilisateur("profil_parent"),)

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    telephone: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_completion: Mapped[datetime] = date_completion()


class LienParentEnfant(Base):
    __tablename__ = "lien_parent_enfant"
    __table_args__ = (
        fk_utilisateur("lien_parent_enfant", "id_parent"),
        fk_utilisateur("lien_parent_enfant", "id_enfant"),
        UniqueConstraint("id_parent", "id_enfant", name="uq_lien_parent_enfant_parent_enfant"),
        CheckConstraint("id_parent <> id_enfant", name="parent_different"),
        # Sprint 12 (migration 0014, ADR-21) : vérification du lien.
        CheckConstraint(
            "(statut = 'VERIFIE') = (date_verification IS NOT NULL "
            "AND moyen_verification IS NOT NULL)",
            name="verification_complete",
        ),
    )

    id_lien_parent_enfant: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_parent: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_enfant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    lien_parente: Mapped[LienParente] = mapped_column(
        type_enum(LienParente, "lien_parente"), nullable=False
    )
    date_lien: Mapped[date] = mapped_column(
        Date, nullable=False, server_default=func.current_date()
    )
    date_attestation_autorite: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    statut: Mapped[StatutLien] = mapped_column(
        type_enum(StatutLien, "statut_lien"),
        nullable=False,
        default=StatutLien.EN_ATTENTE,
        server_default=StatutLien.EN_ATTENTE.value,
    )
    moyen_verification: Mapped[MoyenVerificationLien | None] = mapped_column(
        type_enum(MoyenVerificationLien, "moyen_verification_lien"), nullable=True
    )
    date_verification: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ProfilEnseignantFormateur(Base):
    __tablename__ = "profil_enseignant_formateur"
    __table_args__ = (
        fk_utilisateur("profil_enseignant_formateur"),
        CheckConstraint("cardinality(niveaux_enseignes) >= 1", name="niveaux_non_vide"),
        CheckConstraint(
            "annees_experience IS NULL OR annees_experience BETWEEN 0 AND 50",
            name="annees_experience",
        ),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    statut_enseignant: Mapped[StatutEnseignant] = mapped_column(
        type_enum(StatutEnseignant, "statut_enseignant"), nullable=False
    )
    niveaux_enseignes: Mapped[list[NiveauScolaire]] = mapped_column(ARRAY(NIVEAU), nullable=False)
    etablissement_nom: Mapped[str] = mapped_column(Text, nullable=False)
    type_etablissement: Mapped[TypeEtablissement] = mapped_column(
        type_enum(TypeEtablissement, "type_etablissement"), nullable=False
    )
    ville: Mapped[str | None] = mapped_column(Text, nullable=True)
    pays: Mapped[str | None] = mapped_column(CHAR(2), nullable=True)
    annees_experience: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    usage_prevu: Mapped[list[str] | None] = mapped_column(ARRAY(Text), nullable=True)
    date_completion: Mapped[datetime] = date_completion()


class ProfilTuteur(Base):
    """Ancien rôle Tuteur, fusionné avec l'enseignant (0019) : conservé, plus jamais rempli."""

    __tablename__ = "profil_tuteur"
    __table_args__ = (
        fk_utilisateur("profil_tuteur"),
        CheckConstraint("cardinality(niveaux_accompagnes) >= 1", name="niveaux_non_vide"),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    type_accompagnement: Mapped[TypeAccompagnement] = mapped_column(
        type_enum(TypeAccompagnement, "type_accompagnement"), nullable=False
    )
    structure: Mapped[str | None] = mapped_column(Text, nullable=True)
    niveaux_accompagnes: Mapped[list[NiveauScolaire]] = mapped_column(ARRAY(NIVEAU), nullable=False)
    date_attestation_legitimite: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    date_completion: Mapped[datetime] = date_completion()


class RattachementTuteurApprenant(Base):
    __tablename__ = "rattachement_tuteur_apprenant"
    __table_args__ = (
        fk_utilisateur("rattachement_tuteur_apprenant", "id_tuteur"),
        fk_utilisateur("rattachement_tuteur_apprenant", "id_apprenant"),
        UniqueConstraint(
            "id_tuteur", "id_apprenant", name="uq_rattachement_tuteur_apprenant_tuteur_apprenant"
        ),
        CheckConstraint("id_tuteur <> id_apprenant", name="tuteur_different"),
        CheckConstraint(
            "(statut = 'VERIFIE') = (date_verification IS NOT NULL "
            "AND moyen_verification IS NOT NULL)",
            name="verification_complete",
        ),
    )

    id_rattachement: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_tuteur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_apprenant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    date_rattachement: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # Sprint 12 (ADR-21) : accepté par l'apprenant, ou par son parent avant 15 ans.
    statut: Mapped[StatutLien] = mapped_column(
        type_enum(StatutLien, "statut_lien"),
        nullable=False,
        default=StatutLien.EN_ATTENTE,
        server_default=StatutLien.EN_ATTENTE.value,
    )
    moyen_verification: Mapped[MoyenVerificationLien | None] = mapped_column(
        type_enum(MoyenVerificationLien, "moyen_verification_lien"), nullable=True
    )
    date_verification: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ProfilConcepteur(Base):
    __tablename__ = "profil_concepteur"
    __table_args__ = (
        fk_utilisateur("profil_concepteur"),
        CheckConstraint("cardinality(niveaux_vises) >= 1", name="niveaux_non_vide"),
        CheckConstraint(
            "presentation IS NULL OR char_length(presentation) <= 500", name="presentation"
        ),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    qualification: Mapped[str] = mapped_column(Text, nullable=False)
    notions_maitrisees: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    niveaux_vises: Mapped[list[NiveauScolaire]] = mapped_column(ARRAY(NIVEAU), nullable=False)
    maitrise_latex: Mapped[MaitriseLatex] = mapped_column(
        type_enum(MaitriseLatex, "maitrise_latex"), nullable=False
    )
    organisation_origine: Mapped[str | None] = mapped_column(Text, nullable=True)
    presentation: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_engagement_droits_auteur: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    date_completion: Mapped[datetime] = date_completion()


class ProfilRelecteur(Base):
    __tablename__ = "profil_relecteur"
    __table_args__ = (
        fk_utilisateur("profil_relecteur"),
        CheckConstraint("cardinality(niveaux_relus) >= 1", name="niveaux_non_vide"),
        CheckConstraint(
            "annees_experience IS NULL OR annees_experience BETWEEN 0 AND 50",
            name="annees_experience",
        ),
        CheckConstraint(
            "disponibilite_heures_semaine IS NULL OR disponibilite_heures_semaine BETWEEN 1 AND 40",
            name="disponibilite",
        ),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    qualification: Mapped[QualificationRelecteur] = mapped_column(
        type_enum(QualificationRelecteur, "qualification_relecteur"), nullable=False
    )
    domaines_relecture: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    niveaux_relus: Mapped[list[NiveauScolaire]] = mapped_column(ARRAY(NIVEAU), nullable=False)
    annees_experience: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    disponibilite_heures_semaine: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    date_declaration_conflit_interets: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    date_engagement_charte: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    date_completion: Mapped[datetime] = date_completion()


class ProfilAdministrateur(Base):
    __tablename__ = "profil_administrateur"
    __table_args__ = (
        fk_utilisateur("profil_administrateur"),
        CheckConstraint("cardinality(perimetre) >= 1", name="perimetre_non_vide"),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    fonction: Mapped[str] = mapped_column(Text, nullable=False)
    perimetre: Mapped[list[PerimetreAdministration]] = mapped_column(
        ARRAY(type_enum(PerimetreAdministration, "perimetre_administration")), nullable=False
    )
    telephone_professionnel: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_engagement_confidentialite: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    authentification_renforcee: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    date_completion: Mapped[datetime] = date_completion()


class ProfilAdministrateurEtablissement(Base):
    __tablename__ = "profil_administrateur_etablissement"
    __table_args__ = (
        fk_utilisateur("profil_administrateur_etablissement"),
        ForeignKeyConstraint(
            ["id_etablissement"],
            ["etablissement.id_etablissement"],
            name="fk_profil_administrateur_etablissement_id_etablissement",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "email_professionnel IS NULL OR email_professionnel = lower(email_professionnel)",
            name="email_minuscule",
        ),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    id_etablissement: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), nullable=False, index=True
    )
    fonction: Mapped[FonctionEtablissement] = mapped_column(
        type_enum(FonctionEtablissement, "fonction_etablissement"), nullable=False
    )
    email_professionnel: Mapped[str | None] = mapped_column(Text, nullable=True)
    telephone: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_habilitation: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    date_completion: Mapped[datetime] = date_completion()


# Table de profil attendue pour chaque rôle (C64, C66) : « profil complet » = la ligne existe.
PROFIL_PAR_ROLE = {
    "APPRENANT": ProfilApprenant,
    "PARENT": ProfilParent,
    "ENSEIGNANT_FORMATEUR": ProfilEnseignantFormateur,
    "CONCEPTEUR": ProfilConcepteur,
    "RELECTEUR": ProfilRelecteur,
    "ADMINISTRATEUR": ProfilAdministrateur,
    "ADMINISTRATEUR_ETABLISSEMENT": ProfilAdministrateurEtablissement,
}
