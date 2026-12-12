"""Offres, CGV, acceptations, abonnements et places (Sprint 13, migration 0015, ADR-22).

- `offre` : prix en centimes hors taxes et taux de TVA ; le prix TTC est calculé.
- `cgv` : conditions générales de vente versionnées ; seule une version validée par un
  juriste est publiée, et la plus récente publiée est en vigueur.
- `abonnement` : un **titulaire unique**, soit un apprenant soit un établissement
  (`ck_abonnement_titulaire_unique`). Le prix est figé à la souscription. Un titulaire n'a
  qu'un abonnement en cours (index unique partiel).
- `acceptation_cgv` : version acceptée, date et compte, une par abonnement.
- Sprint 14 (migration 0016, ADR-23) : `fin_periode` (fin de la période payée),
  `date_fin_grace` (délai de grâce après un échec de renouvellement, statut ACTIF
  seulement), `renouvellement_auto` et le moyen de paiement des renouvellements.
- `place` : les places de l'abonnement (1 pour un particulier, attribuée au bénéficiaire ;
  N pour un établissement, attribuées une à une ou par groupe, Sprint 15, C24).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID as PyUUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .enums import Periodicite, StatutAbonnement, TypeTitulaire
from .profil import type_enum

TAUX = Numeric(5, 2)


def uuid_pk(nom: str) -> Mapped[PyUUID]:
    return mapped_column(
        nom, PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )


class Offre(Base):
    __tablename__ = "offre"
    __table_args__ = (
        UniqueConstraint("code", name="uq_offre_code"),
        CheckConstraint("code ~ '^[A-Z0-9_]{3,40}$'", name="code_format"),
        CheckConstraint("length(btrim(libelle)) > 0", name="libelle_non_vide"),
        CheckConstraint("prix_ht_centimes > 0", name="prix_positif"),
        CheckConstraint("taux_tva >= 0 AND taux_tva <= 100", name="taux_tva"),
        CheckConstraint("nombre_places BETWEEN 1 AND 10000", name="nombre_places"),
        CheckConstraint(
            "type_titulaire = 'ETABLISSEMENT' OR nombre_places = 1", name="particulier_une_place"
        ),
    )

    id_offre: Mapped[PyUUID] = uuid_pk("id_offre")
    code: Mapped[str] = mapped_column(Text, nullable=False)
    libelle: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    type_titulaire: Mapped[TypeTitulaire] = mapped_column(
        type_enum(TypeTitulaire, "type_titulaire"), nullable=False
    )
    periodicite: Mapped[Periodicite] = mapped_column(
        type_enum(Periodicite, "periodicite"), nullable=False
    )
    prix_ht_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    taux_tva: Mapped[Decimal] = mapped_column(TAUX, nullable=False)
    nombre_places: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CGV(Base):
    __tablename__ = "cgv"
    __table_args__ = (
        UniqueConstraint("version", name="uq_cgv_version"),
        CheckConstraint("length(btrim(version)) > 0", name="version_non_vide"),
        CheckConstraint("length(btrim(contenu)) >= 100", name="contenu_minimal"),
        CheckConstraint("length(btrim(juriste)) > 0", name="juriste_non_vide"),
        CheckConstraint("date_publication >= date_validation_juridique", name="publiee_apres"),
        ForeignKeyConstraint(
            ["id_publicateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_cgv_publicateur",
            ondelete="SET NULL",
        ),
    )

    id_cgv: Mapped[PyUUID] = uuid_pk("id_cgv")
    version: Mapped[str] = mapped_column(Text, nullable=False)
    contenu: Mapped[str] = mapped_column(Text, nullable=False)
    juriste: Mapped[str] = mapped_column(Text, nullable=False)  # nom de qui a validé
    date_validation_juridique: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    date_publication: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    id_publicateur: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)


EN_COURS = "statut IN ('EN_ATTENTE_PAIEMENT', 'ACTIF', 'SUSPENDU')"


class Abonnement(Base):
    __tablename__ = "abonnement"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(id_beneficiaire, id_etablissement) = 1", name="titulaire_unique"
        ),
        CheckConstraint(
            "prix_ht_centimes > 0 AND prix_ttc_centimes >= prix_ht_centimes", name="prix"
        ),
        CheckConstraint("nombre_places >= 1", name="nombre_places"),
        CheckConstraint("date_fin IS NULL OR date_debut IS NOT NULL", name="fin_apres_debut"),
        CheckConstraint(
            "statut <> 'ACTIF' OR (date_debut IS NOT NULL AND fin_periode IS NOT NULL)",
            name="actif_avec_periode",
        ),
        CheckConstraint("date_fin_grace IS NULL OR statut = 'ACTIF'", name="grace_si_actif"),
        ForeignKeyConstraint(
            ["id_offre_suivante"],
            ["offre.id_offre"],
            name="fk_abonnement_offre_suivante",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_moyen_paiement"],
            ["moyen_paiement.id_moyen_paiement"],
            name="fk_abonnement_moyen_paiement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_offre"], ["offre.id_offre"], name="fk_abonnement_offre", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["id_souscripteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_abonnement_souscripteur",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_beneficiaire"],
            ["utilisateur.id_utilisateur"],
            name="fk_abonnement_beneficiaire",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_etablissement"],
            ["etablissement.id_etablissement"],
            name="fk_abonnement_etablissement",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_abonnement_beneficiaire_en_cours",
            "id_beneficiaire",
            unique=True,
            postgresql_where=text(EN_COURS),
        ),
        Index(
            "uq_abonnement_etablissement_en_cours",
            "id_etablissement",
            unique=True,
            postgresql_where=text(EN_COURS),
        ),
    )

    id_abonnement: Mapped[PyUUID] = uuid_pk("id_abonnement")
    id_offre: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_souscripteur: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), nullable=False, index=True
    )
    id_beneficiaire: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    id_etablissement: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    statut: Mapped[StatutAbonnement] = mapped_column(
        type_enum(StatutAbonnement, "statut_abonnement"),
        nullable=False,
        default=StatutAbonnement.EN_ATTENTE_PAIEMENT,
        server_default=StatutAbonnement.EN_ATTENTE_PAIEMENT.value,
    )
    periodicite: Mapped[Periodicite] = mapped_column(
        type_enum(Periodicite, "periodicite"), nullable=False
    )
    prix_ht_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    taux_tva: Mapped[Decimal] = mapped_column(TAUX, nullable=False)
    prix_ttc_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    nombre_places: Mapped[int] = mapped_column(Integer, nullable=False)
    date_souscription: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_debut: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    date_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fin_periode: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    date_fin_grace: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    renouvellement_auto: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    id_moyen_paiement: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    # Sprint 15 (ADR-24) : offre qui remplacera l'actuelle à la prochaine échéance.
    id_offre_suivante: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)


class AcceptationCGV(Base):
    __tablename__ = "acceptation_cgv"
    __table_args__ = (
        UniqueConstraint("id_abonnement", name="uq_acceptation_cgv_id_abonnement"),
        ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_acceptation_cgv_abonnement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_cgv"], ["cgv.id_cgv"], name="fk_acceptation_cgv_cgv", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_acceptation_cgv_utilisateur",
            ondelete="RESTRICT",
        ),
    )

    id_acceptation: Mapped[PyUUID] = uuid_pk("id_acceptation")
    id_abonnement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    id_cgv: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    date_acceptation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Place(Base):
    __tablename__ = "place"
    __table_args__ = (
        CheckConstraint("numero >= 1", name="numero_positif"),
        CheckConstraint(
            "(id_utilisateur IS NULL) = (date_attribution IS NULL)", name="attribution_datee"
        ),
        ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_place_abonnement",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_place_utilisateur",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_groupe"], ["groupe.id_groupe"], name="fk_place_groupe", ondelete="SET NULL"
        ),
        CheckConstraint("id_groupe IS NULL OR id_utilisateur IS NOT NULL", name="groupe_attribuee"),
        UniqueConstraint("id_abonnement", "numero", name="uq_place_abonnement_numero"),
        UniqueConstraint("id_abonnement", "id_utilisateur", name="uq_place_abonnement_utilisateur"),
    )

    id_place: Mapped[PyUUID] = uuid_pk("id_place")
    id_abonnement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    numero: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    id_utilisateur: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_attribution: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Sprint 15 (C24) : place attribuée par le rattachement d'un groupe.
    id_groupe: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
