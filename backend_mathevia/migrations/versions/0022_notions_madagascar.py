"""0022 — notions des programmes de Madagascar, 4e (T8) et 2nde (T10) (ADR-30).

Révision : 0022_notions_madagascar. Chaînée après 0021 (ADR-08).

Le référentiel 0008 suit les programmes français. Les notions qui existaient déjà (puissances,
proportionnalité, second degré, vecteurs…) sont réutilisées ; seules les manquantes s'ajoutent.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022_notions_madagascar"
down_revision = "0021_equipe_etablissement"
branch_labels = None
depends_on = None

NC, GM, EG, DP, FO, LO = (
    "Nombres et calculs",
    "Grandeurs et mesures",
    "Espace et géométrie",
    "Organisation et gestion de données, probabilités",
    "Fonctions",
    "Logique et raisonnement",
)

NOTIONS = (  # code, libellé, thème, cycle
    ("C4_PUISSANCES_DE_10", "Puissances de 10 et notation scientifique", NC, "CYCLE_4"),
    ("C4_RAPPORTS_TAUX", "Rapports et taux", NC, "CYCLE_4"),
    ("C4_PRIORITES", "Priorités des opérations", NC, "CYCLE_4"),
    ("C4_CALCUL_MENTAL", "Calcul mental", NC, "CYCLE_4"),
    ("C4_SYMETRIE_CENTRALE", "Symétrie centrale", EG, "CYCLE_4"),
    ("C4_TRANSLATION", "Translation", EG, "CYCLE_4"),
    ("C4_HOMOTHETIE", "Homothétie, agrandissement et réduction", EG, "CYCLE_4"),
    ("C4_PYRAMIDE_CONE", "Pyramide et cône de révolution", GM, "CYCLE_4"),
    ("C4_CONVERSIONS", "Conversions et grandeurs composées", GM, "CYCLE_4"),
    ("LY_ENSEMBLES_NOMBRES", "Ensembles de nombres et calcul dans ℝ", NC, "LYCEE"),
    ("LY_VALEUR_ABSOLUE", "Intervalles, valeur absolue et distance", NC, "LYCEE"),
    ("LY_ENCADREMENTS", "Encadrements et écritures d'un réel", NC, "LYCEE"),
    ("LY_TROISIEME_DEGRE", "Troisième degré et équations rationnelles", FO, "LYCEE"),
    ("LY_LOGIQUE", "Propositions, connecteurs et quantificateurs", LO, "LYCEE"),
    ("LY_DROITES_CERCLES", "Équations de droites et de cercles", EG, "LYCEE"),
    ("LY_TRIGONOMETRIE", "Cercle trigonométrique", EG, "LYCEE"),
    ("LY_STATISTIQUES", "Statistiques", DP, "LYCEE"),
)


def upgrade() -> None:
    for code, libelle, theme, code_cycle in NOTIONS:
        op.execute(
            sa.text(
                "INSERT INTO notion (id_discipline, id_cycle, code, libelle, theme) "
                "SELECT d.id_discipline, c.id_cycle, :code, :libelle, :theme "
                "FROM discipline d, cycle c "
                "WHERE d.code = 'MATHEMATIQUES' AND c.code = :cycle"
            ).bindparams(code=code, libelle=libelle, theme=theme, cycle=code_cycle)
        )


def downgrade() -> None:
    """Les ressources restent ; elles perdent seulement le lien vers ces notions."""
    codes = sa.bindparam("codes", [n[0] for n in NOTIONS], expanding=True)
    op.execute(
        sa.text(
            "DELETE FROM ressource_notion WHERE id_notion IN "
            "(SELECT id_notion FROM notion WHERE code IN :codes)"
        ).bindparams(codes)
    )
    op.execute(sa.text("DELETE FROM notion WHERE code IN :codes").bindparams(codes))
