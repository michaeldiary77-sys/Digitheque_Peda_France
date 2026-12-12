"""0008 — référentiel pédagogique et ressources (Sprint 6, US-S6-02, ADR-15).

Révision : 0008_referentiel_ressources. Chaînée après 0007 (ADR-08).

1. Référentiel : cycle, niveau, discipline, notion, type_raisonnement, chargés ici.
   Source : programmes officiels de mathématiques de l'Éducation nationale (cycles 2, 3, 4
   et lycée), liste de notions provisoire à faire vérifier par l'équipe pédagogique (T-S6-04).
2. `profil_apprenant.niveau` devient une clé étrangère vers `niveau.code` (même ENUM
   `niveau_scolaire`) : aucune donnée n'est modifiée (T-S6-05).
3. Ressources : table commune `ressource` (+ recherche plein texte), `ressource_notion`,
   et une table 1-1 par type : livre, fiche_methode, quiz, exercice.

Les noms de contraintes sont identiques à ceux des modèles (`app/models/referentiel.py`,
`app/models/ressource.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_referentiel_ressources"
down_revision = "0007_audit_immuable"
branch_labels = None
depends_on = None

TYPES = {
    "type_ressource": ("LIVRE", "FICHE_METHODE", "QUIZ", "EXERCICE"),
    "niveau_acces": ("PUBLIC", "CONNECTE", "ABONNE"),
    "statut_ressource": ("BROUILLON", "EN_RELECTURE", "VALIDE", "REFUSE", "PUBLIE"),
}

CYCLES = (  # code, libellé, ordre
    ("CYCLE_2", "Cycle 2 — cycle des apprentissages fondamentaux", 2),
    ("CYCLE_3", "Cycle 3 — cycle de consolidation", 3),
    ("CYCLE_4", "Cycle 4 — cycle des approfondissements", 4),
    ("LYCEE", "Lycée", 5),
    ("SUPERIEUR", "Enseignement supérieur", 6),
)

NIVEAUX = (  # code (ENUM niveau_scolaire), libellé, ordre, cycle
    ("CP", "CP", 1, "CYCLE_2"),
    ("CE1", "CE1", 2, "CYCLE_2"),
    ("CE2", "CE2", 3, "CYCLE_2"),
    ("CM1", "CM1", 4, "CYCLE_3"),
    ("CM2", "CM2", 5, "CYCLE_3"),
    ("6E", "Sixième", 6, "CYCLE_3"),
    ("5E", "Cinquième", 7, "CYCLE_4"),
    ("4E", "Quatrième", 8, "CYCLE_4"),
    ("3E", "Troisième", 9, "CYCLE_4"),
    ("2NDE", "Seconde", 10, "LYCEE"),
    ("1RE", "Première", 11, "LYCEE"),
    ("TERMINALE", "Terminale", 12, "LYCEE"),
    ("POST_BAC", "Post-bac", 13, "SUPERIEUR"),
)

DISCIPLINES = (("MATHEMATIQUES", "Mathématiques"),)

NC, GM, EG, DP, FO, AL = (
    "Nombres et calculs",
    "Grandeurs et mesures",
    "Espace et géométrie",
    "Organisation et gestion de données, probabilités",
    "Fonctions",
    "Algorithmique et programmation",
)

NOTIONS = (  # code, libellé, thème, cycle
    ("C2_NOMBRES_ENTIERS", "Nombres entiers jusqu'à 1 000", NC, "CYCLE_2"),
    ("C2_ADDITION_SOUSTRACTION", "Addition et soustraction", NC, "CYCLE_2"),
    ("C2_MULTIPLICATION", "Multiplication et tables", NC, "CYCLE_2"),
    ("C2_CALCUL_MENTAL", "Calcul mental", NC, "CYCLE_2"),
    ("C2_LONGUEURS", "Longueurs et mesures", GM, "CYCLE_2"),
    ("C2_MONNAIE_DUREES", "Monnaie et durées", GM, "CYCLE_2"),
    ("C2_FIGURES_PLANES", "Figures planes usuelles", EG, "CYCLE_2"),
    ("C2_REPERAGE", "Repérage dans l'espace", EG, "CYCLE_2"),
    ("C3_FRACTIONS", "Fractions", NC, "CYCLE_3"),
    ("C3_DECIMAUX", "Nombres décimaux", NC, "CYCLE_3"),
    ("C3_DIVISION", "Division euclidienne", NC, "CYCLE_3"),
    ("C3_PROPORTIONNALITE", "Proportionnalité", NC, "CYCLE_3"),
    ("C3_PERIMETRE_AIRE", "Périmètre et aire", GM, "CYCLE_3"),
    ("C3_ANGLES", "Angles", GM, "CYCLE_3"),
    ("C3_VOLUMES", "Volumes", GM, "CYCLE_3"),
    ("C3_SYMETRIE_AXIALE", "Symétrie axiale", EG, "CYCLE_3"),
    ("C4_RELATIFS", "Nombres relatifs", NC, "CYCLE_4"),
    ("C4_PUISSANCES", "Puissances", NC, "CYCLE_4"),
    ("C4_CALCUL_LITTERAL", "Calcul littéral", NC, "CYCLE_4"),
    ("C4_EQUATIONS", "Équations du premier degré", NC, "CYCLE_4"),
    ("C4_PYTHAGORE", "Théorème de Pythagore", EG, "CYCLE_4"),
    ("C4_THALES", "Théorème de Thalès", EG, "CYCLE_4"),
    ("C4_TRIGONOMETRIE", "Trigonométrie dans le triangle rectangle", EG, "CYCLE_4"),
    ("C4_STATISTIQUES", "Statistiques", DP, "CYCLE_4"),
    ("C4_PROBABILITES", "Probabilités", DP, "CYCLE_4"),
    ("C4_FONCTIONS_AFFINES", "Fonctions linéaires et affines", FO, "CYCLE_4"),
    ("C4_ALGORITHMIQUE", "Algorithmique et programmation", AL, "CYCLE_4"),
    ("LY_FONCTIONS_REFERENCE", "Fonctions de référence", FO, "LYCEE"),
    ("LY_SECOND_DEGRE", "Second degré", FO, "LYCEE"),
    ("LY_DERIVATION", "Dérivation", FO, "LYCEE"),
    ("LY_EXPONENTIELLE", "Fonction exponentielle", FO, "LYCEE"),
    ("LY_LOGARITHME", "Fonction logarithme népérien", FO, "LYCEE"),
    ("LY_SUITES", "Suites numériques", NC, "LYCEE"),
    ("LY_LIMITES", "Limites de fonctions", FO, "LYCEE"),
    ("LY_INTEGRATION", "Intégration", FO, "LYCEE"),
    ("LY_VECTEURS", "Vecteurs", EG, "LYCEE"),
    ("LY_PRODUIT_SCALAIRE", "Produit scalaire", EG, "LYCEE"),
    ("LY_PROBA_CONDITIONNELLES", "Probabilités conditionnelles", DP, "LYCEE"),
    ("LY_ALGORITHMIQUE", "Algorithmique et programmation", AL, "LYCEE"),
)

TYPES_RAISONNEMENT = (  # code, libellé, description
    ("DEDUCTIF", "Raisonnement déductif", "Enchaîner des propriétés connues pour conclure."),
    ("INDUCTIF", "Raisonnement inductif", "Conjecturer une règle à partir d'exemples."),
    ("CONTRE_EXEMPLE", "Contre-exemple", "Montrer qu'une affirmation générale est fausse."),
    ("DISJONCTION_DES_CAS", "Disjonction des cas", "Étudier séparément tous les cas possibles."),
    ("ABSURDE", "Raisonnement par l'absurde", "Supposer le contraire et aboutir à une contradiction."),
    ("RECURRENCE", "Raisonnement par récurrence", "Initialisation, puis hérédité d'un rang au suivant."),
    ("ANALYSE_SYNTHESE", "Analyse-synthèse", "Trouver les candidats, puis vérifier qu'ils conviennent."),
)


def uuid_pk(nom: str) -> sa.Column:
    return sa.Column(
        nom,
        postgresql.UUID(as_uuid=True),
        server_default=sa.text("gen_random_uuid()"),
        nullable=False,
    )


def enum(nom: str) -> postgresql.ENUM:
    return postgresql.ENUM(name=nom, create_type=False)


def uuid(nom: str, nullable: bool = False) -> sa.Column:
    return sa.Column(nom, postgresql.UUID(as_uuid=True), nullable=nullable)


def fk_ressource(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["id_ressource"],
        ["ressource.id_ressource"],
        name=f"fk_{table}_ressource",
        ondelete="CASCADE",
    )


def index(table: str, colonne: str) -> None:
    op.create_index(f"ix_{table}_{colonne}", table, [colonne], unique=False)


def upgrade() -> None:
    for nom, valeurs in TYPES.items():
        op.execute(f"CREATE TYPE {nom} AS ENUM (" + ", ".join(f"'{v}'" for v in valeurs) + ")")

    # ---- référentiel
    cycle = op.create_table(
        "cycle",
        uuid_pk("id_cycle"),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("libelle", sa.Text(), nullable=False),
        sa.Column("ordre", sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id_cycle", name="pk_cycle"),
        sa.UniqueConstraint("code", name="uq_cycle_code"),
        sa.UniqueConstraint("ordre", name="uq_cycle_ordre"),
    )
    op.create_table(
        "niveau",
        uuid_pk("id_niveau"),
        sa.Column("code", enum("niveau_scolaire"), nullable=False),
        sa.Column("libelle", sa.Text(), nullable=False),
        sa.Column("ordre", sa.SmallInteger(), nullable=False),
        uuid("id_cycle"),
        sa.ForeignKeyConstraint(
            ["id_cycle"], ["cycle.id_cycle"], name="fk_niveau_cycle", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id_niveau", name="pk_niveau"),
        sa.UniqueConstraint("code", name="uq_niveau_code"),
        sa.UniqueConstraint("ordre", name="uq_niveau_ordre"),
    )
    index("niveau", "id_cycle")
    discipline = op.create_table(
        "discipline",
        uuid_pk("id_discipline"),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("libelle", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id_discipline", name="pk_discipline"),
        sa.UniqueConstraint("code", name="uq_discipline_code"),
    )
    op.create_table(
        "notion",
        uuid_pk("id_notion"),
        uuid("id_discipline"),
        uuid("id_cycle"),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("libelle", sa.Text(), nullable=False),
        sa.Column("theme", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["id_discipline"],
            ["discipline.id_discipline"],
            name="fk_notion_discipline",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_cycle"], ["cycle.id_cycle"], name="fk_notion_cycle", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id_notion", name="pk_notion"),
        sa.UniqueConstraint("code", name="uq_notion_code"),
    )
    index("notion", "id_discipline")
    index("notion", "id_cycle")
    type_raisonnement = op.create_table(
        "type_raisonnement",
        uuid_pk("id_type_raisonnement"),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("libelle", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id_type_raisonnement", name="pk_type_raisonnement"),
        sa.UniqueConstraint("code", name="uq_type_raisonnement_code"),
    )

    op.bulk_insert(cycle, [{"code": c, "libelle": lib, "ordre": o} for c, lib, o in CYCLES])
    for code, libelle, ordre, code_cycle in NIVEAUX:
        op.execute(
            sa.text(
                "INSERT INTO niveau (code, libelle, ordre, id_cycle) "
                "SELECT CAST(:code AS niveau_scolaire), :libelle, :ordre, id_cycle "
                "FROM cycle WHERE code = :cycle"
            ).bindparams(code=code, libelle=libelle, ordre=ordre, cycle=code_cycle)
        )
    op.bulk_insert(discipline, [{"code": c, "libelle": lib} for c, lib in DISCIPLINES])
    for code, libelle, theme, code_cycle in NOTIONS:
        op.execute(
            sa.text(
                "INSERT INTO notion (id_discipline, id_cycle, code, libelle, theme) "
                "SELECT d.id_discipline, c.id_cycle, :code, :libelle, :theme "
                "FROM discipline d, cycle c "
                "WHERE d.code = 'MATHEMATIQUES' AND c.code = :cycle"
            ).bindparams(code=code, libelle=libelle, theme=theme, cycle=code_cycle)
        )
    op.bulk_insert(
        type_raisonnement,
        [{"code": c, "libelle": lib, "description": d} for c, lib, d in TYPES_RAISONNEMENT],
    )

    # ---- profils : le niveau saisi au Sprint 2 désigne désormais une ligne du référentiel
    op.create_foreign_key(
        "fk_profil_apprenant_niveau",
        "profil_apprenant",
        "niveau",
        ["niveau"],
        ["code"],
        ondelete="RESTRICT",
    )

    # ---- ressources
    op.create_table(
        "ressource",
        uuid_pk("id_ressource"),
        sa.Column("type_ressource", enum("type_ressource"), nullable=False),
        sa.Column("titre", sa.Text(), nullable=False),
        sa.Column("resume", sa.Text(), nullable=False),
        uuid("id_discipline"),
        uuid("id_niveau"),
        sa.Column("acces", enum("niveau_acces"), server_default="CONNECTE", nullable=False),
        sa.Column("statut", enum("statut_ressource"), server_default="BROUILLON", nullable=False),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column(
            "date_creation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("date_publication", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "recherche",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('french'::regconfig, titre || ' ' || resume)", persisted=True),
            nullable=True,
        ),
        sa.CheckConstraint("length(btrim(titre)) > 0", name="ck_ressource_titre_non_vide"),
        sa.CheckConstraint("length(btrim(licence)) > 0", name="ck_ressource_licence_non_vide"),
        sa.CheckConstraint(
            "statut <> 'PUBLIE' OR date_publication IS NOT NULL",
            name="ck_ressource_publication_datee",
        ),
        sa.ForeignKeyConstraint(
            ["id_discipline"],
            ["discipline.id_discipline"],
            name="fk_ressource_discipline",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_niveau"], ["niveau.id_niveau"], name="fk_ressource_niveau", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_ressource"),
    )
    for colonne in ("type_ressource", "id_discipline", "id_niveau", "statut"):
        index("ressource", colonne)
    op.create_index(
        "ix_ressource_recherche", "ressource", ["recherche"], postgresql_using="gin"
    )

    op.create_table(
        "ressource_notion",
        uuid("id_ressource"),
        uuid("id_notion"),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_ressource_notion_ressource",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_notion"], ["notion.id_notion"], name="fk_ressource_notion_notion", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id_ressource", "id_notion", name="pk_ressource_notion"),
    )
    index("ressource_notion", "id_notion")

    op.create_table(
        "livre",
        uuid("id_ressource"),
        sa.Column("nombre_chapitres", sa.SmallInteger(), nullable=True),
        sa.Column("isbn", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "nombre_chapitres IS NULL OR nombre_chapitres >= 1",
            name="ck_livre_nombre_chapitres",
        ),
        fk_ressource("livre"),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_livre"),
    )
    op.create_table(
        "fiche_methode",
        uuid("id_ressource"),
        sa.Column("objectif", sa.Text(), nullable=False),
        sa.Column("etapes", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.CheckConstraint("cardinality(etapes) >= 1", name="ck_fiche_methode_etapes_non_vide"),
        fk_ressource("fiche_methode"),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_fiche_methode"),
    )
    op.create_table(
        "quiz",
        uuid("id_ressource"),
        sa.Column("duree_minutes", sa.SmallInteger(), nullable=True),
        sa.Column("nombre_questions", sa.SmallInteger(), nullable=True),
        sa.CheckConstraint(
            "duree_minutes IS NULL OR duree_minutes BETWEEN 1 AND 240",
            name="ck_quiz_duree_minutes",
        ),
        sa.CheckConstraint(
            "nombre_questions IS NULL OR nombre_questions >= 1", name="ck_quiz_nombre_questions"
        ),
        fk_ressource("quiz"),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_quiz"),
    )
    op.create_table(
        "exercice",
        uuid("id_ressource"),
        sa.Column("enonce", sa.Text(), nullable=False),
        sa.Column("difficulte", sa.SmallInteger(), nullable=False),
        sa.Column("indication", sa.Text(), nullable=True),
        uuid("id_type_raisonnement", nullable=True),
        sa.CheckConstraint("difficulte BETWEEN 1 AND 5", name="ck_exercice_difficulte"),
        fk_ressource("exercice"),
        sa.ForeignKeyConstraint(
            ["id_type_raisonnement"],
            ["type_raisonnement.id_type_raisonnement"],
            name="fk_exercice_type_raisonnement",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_exercice"),
    )
    index("exercice", "id_type_raisonnement")


def downgrade() -> None:
    for table in ("exercice", "quiz", "fiche_methode", "livre", "ressource_notion", "ressource"):
        op.drop_table(table)
    op.drop_constraint("fk_profil_apprenant_niveau", "profil_apprenant", type_="foreignkey")
    for table in ("type_raisonnement", "notion", "discipline", "niveau", "cycle"):
        op.drop_table(table)
    for nom in reversed(TYPES):
        op.execute(f"DROP TYPE {nom}")
