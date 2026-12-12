"""Le contrat d'API publié suit le code (Sprint 16, T-S16-10, ADR-25)."""

from __future__ import annotations

from scripts.export_openapi import CONTRAT, INDEX, contrat, en_json, index_routes

A_REGENERER = "Contrat d'API périmé : lancer `python -m scripts.export_openapi` et committer."


def test_openapi_publie_a_jour():
    schema = contrat()
    assert CONTRAT.read_text(encoding="utf-8") == en_json(schema), A_REGENERER
    assert INDEX.read_text(encoding="utf-8") == index_routes(schema), A_REGENERER


def test_chaque_operation_est_documentee():
    sans_resume = [
        f"{methode.upper()} {chemin}"
        for chemin, operations in contrat()["paths"].items()
        for methode, operation in operations.items()
        if not operation.get("summary")
    ]
    assert sans_resume == []
