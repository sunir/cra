"""Exact row bindings for the repeated T2 line 505 business-limit table."""

import json
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
EDITION = "T2-2025-and-later-2026-05-04"
FIXTURES = {
    "en": ROOT / "data/sources/t2/t2-fill-26e.pdf",
    "fr": ROOT / "data/sources/t2/t2-fill-26f.pdf",
}


def test_t2_assigned_business_limit_rows_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-assigned-limit.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = sorted(
            (field for field in contract["semantic_fields"]
             if field["printed_identifier"] == "505"),
            key=lambda field: field["occurrence"],
        )
        assert len(fields) == 4
        assert [field["occurrence"] for field in fields] == [0, 1, 2, 3]
        expected_row_word = "Row" if language == "en" else "Rangée"
        for index, field in enumerate(fields, 1):
            assert field["field_id"] == f"T2:{EDITION}:line:505:{index - 1}:decimal"
            assert field["value_type"] == "decimal"
            assert f"{expected_row_word} {index}" in field["description"]
            column_text = "column l" if language == "en" else "colonne l"
            assert column_text in field["description"].lower()
            assert field["binding_status"] == "candidate_acroform_only"
            assert field["dataset_match_status"] == "explicit_no_bind"
            assert field["pdf_match_status"] == "unique_exact_path"
            assert len(field["widgets"]) == 1
            assert field["widgets"][0]["page_index"] == 4

        field_ids = [field["field_id"] for field in fields]
        blank = read_form(pdf, database, "T2", EDITION, language, field_ids)
        assert all(field["value"] is None and field["value_status"] == "blank"
                   for field in blank["fields"])
        values = {field_id: f"{10000 + i * 1250}.50" for i, field_id in enumerate(field_ids)}
        output = tmp_path / f"t2-assigned-limit-{language}.pdf"
        result = fill_form(pdf, values, output, database, "T2", EDITION, language)
        assert result["status"] == "written_with_readback"
        readback = read_form(output, database, "T2", EDITION, language, field_ids)
        assert [field["value"] for field in readback["fields"]] == list(values.values())
        assert all(field["value_status"] == "present" for field in readback["fields"])
