"""0019 — espace de l'enseignant : contenus de classe, invitations, copies ; fin du rôle Tuteur.

Révision : 0019_espace_enseignant. Chaînée après 0018 (ADR-08).

1. `type_ressource` reçoit `COURS`, `statut_ressource` reçoit `CLASSE` (contenu d'un enseignant,
   visible des seules classes à qui il est donné) ; table `cours`, colonne `exercice.corrige`.
2. Tables `invitation_classe` et `copie`.
3. Les comptes TUTEUR deviennent ENSEIGNANT_FORMATEUR ; leur profil d'enseignant est déduit du
   profil de tuteur, sauf s'il existe déjà. Les rattachements acceptés ne changent pas et
   `profil_tuteur` est conservé. Le retour arrière ne recrée pas le rôle : rien ne distingue
   plus ces comptes, et un enseignant est autorisé à faire tout ce que faisait un tuteur.

Noms identiques aux modèles (`app/models/classe.py`, `app/models/ressource.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0019_espace_enseignant"
down_revision = "0018_verification_email"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
TYPES_0018 = ("LIVRE", "FICHE_METHODE", "QUIZ", "EXERCICE")
STATUTS_0018 = ("BROUILLON", "COMPILE", "EN_ATTENTE_RELECTURE", "VALIDE", "REFUSE", "PUBLIE")


def date(nom: str, nullable: bool = False) -> sa.Column:
    defaut = None if nullable else sa.func.now()
    return sa.Column(nom, sa.DateTime(timezone=True), server_default=defaut, nullable=nullable)


def upgrade() -> None:
    op.execute("ALTER TYPE type_ressource ADD VALUE IF NOT EXISTS 'COURS'")
    op.execute("ALTER TYPE statut_ressource ADD VALUE IF NOT EXISTS 'CLASSE'")

    op.add_column("exercice", sa.Column("corrige", sa.Text(), nullable=True))
    op.create_table(
        "cours",
        sa.Column("id_ressource", UUID, nullable=False),
        sa.Column("contenu", sa.Text(), nullable=False),
        sa.CheckConstraint("length(btrim(contenu)) > 0", name="ck_cours_contenu_non_vide"),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_cours_ressource",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_cours"),
    )

    op.create_table(
        "invitation_classe",
        sa.Column(
            "id_invitation", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("id_enseignant", UUID, nullable=False),
        sa.Column("id_groupe", UUID, nullable=True),
        sa.Column("email", sa.Text(), nullable=False),
        date("date_envoi"),
        date("date_refus", nullable=True),
        sa.CheckConstraint("email = lower(email)", name="ck_invitation_classe_email_minuscule"),
        sa.ForeignKeyConstraint(
            ["id_enseignant"],
            ["utilisateur.id_utilisateur"],
            name="fk_invitation_classe_enseignant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_groupe"],
            ["groupe.id_groupe"],
            name="fk_invitation_classe_groupe",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id_invitation", name="pk_invitation_classe"),
        sa.UniqueConstraint("id_groupe", "email", name="uq_invitation_classe_groupe_email"),
    )
    op.create_index("ix_invitation_classe_id_enseignant", "invitation_classe", ["id_enseignant"])
    op.create_index("ix_invitation_classe_email", "invitation_classe", ["email"])

    op.create_table(
        "copie",
        sa.Column("id_copie", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_affectation", UUID, nullable=False),
        sa.Column("id_apprenant", UUID, nullable=False),
        sa.Column("texte", sa.Text(), nullable=False),
        date("date_rendu"),
        sa.Column("note", sa.Numeric(4, 2), nullable=True),
        sa.Column("commentaire", sa.Text(), nullable=True),
        date("date_correction", nullable=True),
        sa.CheckConstraint("length(btrim(texte)) > 0", name="ck_copie_texte_non_vide"),
        sa.CheckConstraint("note IS NULL OR note BETWEEN 0 AND 20", name="ck_copie_note_sur_20"),
        sa.CheckConstraint(
            "(date_correction IS NOT NULL) = (note IS NOT NULL OR commentaire IS NOT NULL)",
            name="ck_copie_correction_complete",
        ),
        sa.ForeignKeyConstraint(
            ["id_affectation"],
            ["affectation.id_affectation"],
            name="fk_copie_affectation",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_copie_apprenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_copie", name="pk_copie"),
        sa.UniqueConstraint(
            "id_affectation", "id_apprenant", name="uq_copie_affectation_apprenant"
        ),
    )
    op.create_index("ix_copie_id_apprenant", "copie", ["id_apprenant"])

    op.execute(
        "INSERT INTO profil_enseignant_formateur "
        "(id_utilisateur, statut_enseignant, niveaux_enseignes, etablissement_nom, "
        "type_etablissement) "
        "SELECT t.id_utilisateur, 'AUTRE', t.niveaux_accompagnes, "
        "coalesce(t.structure, 'Accompagnement individuel'), 'AUTRE' "
        "FROM profil_tuteur t JOIN utilisateur u USING (id_utilisateur) "
        "WHERE u.role = 'TUTEUR' ON CONFLICT (id_utilisateur) DO NOTHING"
    )
    op.execute("UPDATE utilisateur SET role = 'ENSEIGNANT_FORMATEUR' WHERE role = 'TUTEUR'")


def recreer_enum(nom: str, colonne: str, valeurs: tuple[str, ...]) -> None:
    """Un ENUM ne perd pas de valeur : on le recrée sans celles de cette migration."""
    op.execute(f"ALTER TYPE {nom} RENAME TO {nom}_0019")
    op.execute(f"CREATE TYPE {nom} AS ENUM (" + ", ".join(f"'{v}'" for v in valeurs) + ")")
    op.execute(
        f"ALTER TABLE ressource ALTER COLUMN {colonne} TYPE {nom} USING {colonne}::text::{nom}"
    )
    op.execute(f"DROP TYPE {nom}_0019")


def downgrade() -> None:
    op.drop_table("copie")
    op.drop_table("invitation_classe")
    op.drop_table("cours")
    op.drop_column("exercice", "corrige")

    op.execute("DELETE FROM ressource WHERE statut = 'CLASSE' OR type_ressource = 'COURS'")
    recreer_enum("type_ressource", "type_ressource", TYPES_0018)
    op.drop_constraint("ck_ressource_publication_datee", "ressource", type_="check")
    op.execute("ALTER TABLE ressource ALTER COLUMN statut DROP DEFAULT")
    recreer_enum("statut_ressource", "statut", STATUTS_0018)
    op.execute("ALTER TABLE ressource ALTER COLUMN statut SET DEFAULT 'BROUILLON'")
    op.create_check_constraint(
        "ck_ressource_publication_datee",
        "ressource",
        "statut <> 'PUBLIE' OR date_publication IS NOT NULL",
    )
