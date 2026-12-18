"""0023 — Battles de mathématiques : joueurs, défis, participations, réponses (BT-01 à BT-05).

Révision : 0023_battles. Chaînée après 0022 (ADR-08). Noms identiques aux modèles
(`app/models/battle.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0023_battles"
down_revision = "0022_notions_madagascar"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
DATE = sa.DateTime(timezone=True)


def identifiant(nom: str) -> sa.Column:
    return sa.Column(nom, UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)


def entier(nom: str) -> sa.Column:
    return sa.Column(nom, sa.Integer(), server_default="0", nullable=False)


def cle(table: str, colonne: str, cible: str, nom: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [colonne], [cible], name=f"fk_{table}_{nom}", ondelete="CASCADE"
    )


def upgrade() -> None:
    op.execute("CREATE TYPE format_battle AS ENUM ('DUEL', 'CLASSE', 'EQUIPES')")
    op.create_table(
        "joueur_battle",
        sa.Column("id_apprenant", UUID, nullable=False),
        sa.Column("pseudonyme", sa.Text(), nullable=False),
        sa.Column("date_inscription", DATE, server_default=sa.func.now(), nullable=False),
        cle("joueur_battle", "id_apprenant", "utilisateur.id_utilisateur", "apprenant"),
        sa.PrimaryKeyConstraint("id_apprenant", name="pk_joueur_battle"),
        sa.UniqueConstraint("pseudonyme", name="uq_joueur_battle_pseudonyme"),
    )
    op.create_table(
        "battle",
        identifiant("id_battle"),
        sa.Column(
            "format", postgresql.ENUM(name="format_battle", create_type=False), nullable=False
        ),
        sa.Column("titre", sa.Text(), nullable=False),
        sa.Column("id_niveau", UUID, nullable=False),
        sa.Column("id_groupe", UUID, nullable=True),
        sa.Column("code", sa.Text(), nullable=True),
        sa.Column("date_creation", DATE, server_default=sa.func.now(), nullable=False),
        sa.Column("date_limite", DATE, nullable=False),
        sa.Column("date_cloture", DATE, nullable=True),
        sa.CheckConstraint(
            "(format = 'DUEL') = (id_groupe IS NULL)", name="ck_battle_classe_hors_duel"
        ),
        sa.ForeignKeyConstraint(
            ["id_niveau"], ["niveau.id_niveau"], name="fk_battle_niveau", ondelete="RESTRICT"
        ),
        cle("battle", "id_groupe", "groupe.id_groupe", "groupe"),
        sa.PrimaryKeyConstraint("id_battle", name="pk_battle"),
        sa.UniqueConstraint("code", name="uq_battle_code"),
    )
    op.create_index("ix_battle_id_groupe", "battle", ["id_groupe"])
    op.create_index(
        "ix_battle_ouvertes",
        "battle",
        ["date_limite"],
        postgresql_where=sa.text("date_cloture IS NULL"),
    )
    op.create_table(
        "question_battle",
        sa.Column("id_battle", UUID, nullable=False),
        sa.Column("id_question", UUID, nullable=False),
        sa.Column("ordre", sa.SmallInteger(), nullable=False),
        cle("question_battle", "id_battle", "battle.id_battle", "battle"),
        cle("question_battle", "id_question", "question.id_question", "question"),
        sa.PrimaryKeyConstraint("id_battle", "id_question", name="pk_question_battle"),
        sa.UniqueConstraint("id_battle", "ordre", name="uq_question_battle_battle_ordre"),
    )
    op.create_index("ix_question_battle_id_question", "question_battle", ["id_question"])
    op.create_table(
        "participation_battle",
        identifiant("id_participation"),
        sa.Column("id_battle", UUID, nullable=False),
        sa.Column("id_apprenant", UUID, nullable=False),
        sa.Column("equipe", sa.SmallInteger(), nullable=True),
        sa.Column("date_inscription", DATE, server_default=sa.func.now(), nullable=False),
        sa.Column("date_debut", DATE, nullable=True),
        sa.Column("date_fin", DATE, nullable=True),
        sa.Column("question_debut", DATE, nullable=True),
        entier("points"),
        entier("justes"),
        entier("duree_ms"),
        sa.Column("victoire", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.CheckConstraint("equipe IN (1, 2)", name="ck_participation_battle_equipe"),
        sa.CheckConstraint(
            "points >= 0 AND justes >= 0 AND duree_ms >= 0",
            name="ck_participation_battle_positifs",
        ),
        cle("participation_battle", "id_battle", "battle.id_battle", "battle"),
        cle("participation_battle", "id_apprenant", "joueur_battle.id_apprenant", "joueur"),
        sa.PrimaryKeyConstraint("id_participation", name="pk_participation_battle"),
        sa.UniqueConstraint(
            "id_battle", "id_apprenant", name="uq_participation_battle_battle_apprenant"
        ),
    )
    op.create_index(
        "ix_participation_battle_id_apprenant", "participation_battle", ["id_apprenant"]
    )
    op.create_table(
        "reponse_battle",
        sa.Column("id_participation", UUID, nullable=False),
        sa.Column("id_question", UUID, nullable=False),
        sa.Column("est_correcte", sa.Boolean(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("duree_ms", sa.Integer(), nullable=False),
        cle(
            "reponse_battle",
            "id_participation",
            "participation_battle.id_participation",
            "participation",
        ),
        cle("reponse_battle", "id_question", "question.id_question", "question"),
        sa.PrimaryKeyConstraint("id_participation", "id_question", name="pk_reponse_battle"),
    )
    op.create_index("ix_reponse_battle_id_question", "reponse_battle", ["id_question"])


def downgrade() -> None:
    for table in (
        "reponse_battle",
        "participation_battle",
        "question_battle",
        "battle",
        "joueur_battle",
    ):
        op.drop_table(table)
    op.execute("DROP TYPE format_battle")
