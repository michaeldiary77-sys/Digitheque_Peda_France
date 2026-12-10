"""Tests d'integration des droits RGPD et de l'audit (T-S1-16)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError


def creer_utilisateur(cnx, email="rgpd@exemple.invalid", role="APPRENANT"):
    return cnx.execute(
        text(
            """
            INSERT INTO utilisateur (email, mot_de_passe_hash, nom, prenom, role)
            VALUES (:email, 'hash_fictif', 'Rakoto', 'Aina', CAST(:role AS role_utilisateur))
            RETURNING id_utilisateur
            """
        ),
        {"email": email, "role": role},
    ).scalar_one()


def inserer_demande(
    cnx,
    *,
    id_utilisateur,
    type_droit="ACCES",
    statut="ENREGISTREE",
    date_demande="2026-12-01T10:00:00+00:00",
    date_traitement=None,
):
    cnx.execute(
        text(
            """
            INSERT INTO demande_droit_rgpd
                (id_utilisateur, type_droit, statut, date_demande, date_traitement)
            VALUES (:id_utilisateur, CAST(:type_droit AS type_droit),
                    CAST(:statut AS statut_demande_rgpd),
                    CAST(:date_demande AS timestamptz), CAST(:date_traitement AS timestamptz))
            """
        ),
        {
            "id_utilisateur": id_utilisateur,
            "type_droit": type_droit,
            "statut": statut,
            "date_demande": date_demande,
            "date_traitement": date_traitement,
        },
    )


def inserer_audit(
    cnx,
    *,
    type_evenement="CONNEXION_ECHOUEE",
    action="CONNEXION_REFUSEE",
    id_utilisateur=None,
    id_utilisateur_auteur=None,
    details=None,
):
    cnx.execute(
        text(
            """
            INSERT INTO evenement_audit
                (id_utilisateur, id_utilisateur_auteur, type_evenement, action, details)
            VALUES (:id_utilisateur, :id_utilisateur_auteur,
                    CAST(:type_evenement AS type_evenement_audit), :action, :details)
            """
        ),
        {
            "id_utilisateur": id_utilisateur,
            "id_utilisateur_auteur": id_utilisateur_auteur,
            "type_evenement": type_evenement,
            "action": action,
            "details": details,
        },
    )


def test_demande_enregistree_avec_date_traitement_nulle(cnx):
    user_id = creer_utilisateur(cnx)
    inserer_demande(cnx, id_utilisateur=user_id)
    statut, date_traitement = cnx.execute(
        text("SELECT statut::text, date_traitement FROM demande_droit_rgpd WHERE id_utilisateur = :id"),
        {"id": user_id},
    ).one()
    assert statut == "ENREGISTREE"
    assert date_traitement is None


def test_demande_traitee_sans_date_refuse(cnx):
    user_id = creer_utilisateur(cnx, email="rgpd2@exemple.invalid")
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer_demande(cnx, id_utilisateur=user_id, type_droit="EFFACEMENT", statut="TRAITEE")


def test_demande_date_traitement_avant_demande_refuse(cnx):
    user_id = creer_utilisateur(cnx, email="rgpd3@exemple.invalid")
    with pytest.raises(IntegrityError), cnx.begin_nested():
        inserer_demande(
            cnx,
            id_utilisateur=user_id,
            type_droit="RECTIFICATION",
            statut="TRAITEE",
            date_demande="2026-12-01T10:00:00+00:00",
            date_traitement="2026-11-30T10:00:00+00:00",
        )


def test_demande_fk_utilisateur_obligatoire(cnx):
    with pytest.raises(IntegrityError), cnx.begin_nested():
        cnx.execute(
            text(
                """
                INSERT INTO demande_droit_rgpd (id_utilisateur, type_droit)
                VALUES ('00000000-0000-0000-0000-000000000000', CAST('ACCES' AS type_droit))
                """
            )
        )


def test_audit_sans_utilisateur_ni_auteur_autorise(cnx):
    inserer_audit(cnx)
    row = cnx.execute(
        text(
            """
            SELECT id_utilisateur, id_utilisateur_auteur
            FROM evenement_audit
            WHERE action = 'CONNEXION_REFUSEE'
            """
        )
    ).one()
    assert row[0] is None
    assert row[1] is None


def test_audit_avec_utilisateur_et_auteur(cnx):
    apprenant = creer_utilisateur(cnx, email="audit-apprenant@exemple.invalid")
    admin = creer_utilisateur(cnx, email="audit-admin@exemple.invalid", role="ADMINISTRATEUR")
    inserer_audit(
        cnx,
        type_evenement="MODIFICATION_COMPTE",
        action="CHANGEMENT_ROLE",
        id_utilisateur=apprenant,
        id_utilisateur_auteur=admin,
        details="APPRENANT -> TUTEUR",
    )
    row = cnx.execute(
        text(
            """
            SELECT id_utilisateur, id_utilisateur_auteur, action
            FROM evenement_audit
            WHERE action = 'CHANGEMENT_ROLE'
            """
        )
    ).one()
    assert row[0] == apprenant
    assert row[1] == admin


def test_audit_type_hors_enum_refuse(cnx):
    with pytest.raises(DataError), cnx.begin_nested():
        cnx.execute(
            text("INSERT INTO evenement_audit (type_evenement, action) VALUES ('TYPE_INCONNU', 'ACTION')")
        )


def test_type_evenement_audit_a_neuf_valeurs(cnx):
    valeurs = cnx.execute(text("SELECT unnest(enum_range(NULL::type_evenement_audit))::text")).scalars().all()
    assert set(valeurs) == {
        "MODIFICATION_COMPTE",
        "DROIT_RGPD",
        "OFFRE",
        "SOUSCRIPTION",
        "PAIEMENT",
        "ECHEC_PAIEMENT",
        "RESILIATION",
        "REMBOURSEMENT",
        "CONNEXION_ECHOUEE",
    }
    assert len(valeurs) == 9
