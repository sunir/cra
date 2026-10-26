"""End-to-end deterministic ingestion and read/fill for T2 Schedule 25."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
FORM_ID = "T2SCH25"
EDITION = "T2SCH25-CRA-t2sch25-fill-20"


def test_schedule25_bilingual_all_fields_read_fill_readback(tmp_path):
    database = tmp_path / "schedule25.sqlite"
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed" / FORM_ID / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")

        ingested = ingest_pdf(pdf_path, manifest, database)
        assert ingested["read_ready"] is True
        assert ingested["fill_ready"] is True

        contract = describe_form(database, FORM_ID, language, EDITION)
        fields = contract["semantic_fields"]
        assert len(fields) == 78
        enum_fields = [field for field in fields if field["value_type"] == "enum"]
        assert len(enum_fields) == 25
        expected_labels = ("Controlled", "Other") if language == "en" else ("Contrôlée", "Autre")
        for field in enum_fields:
            assert [option["option_value"] for option in field["options"]] == ["", "1", "2"]
            assert [option["option_label"] for option in field["options"][1:]] == list(expected_labels)
            assert all(option["mapping_status"] == "verified_native_pdf_export_order"
                       for option in field["options"])
        artifact = contract["artifacts"][0]
        assert artifact["read_status"] == artifact["fill_status"] == "supported"
        assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0

        blank = read_form(pdf_path, database, FORM_ID, EDITION, language)
        assert len(blank["fields"]) == 78
        assert blank["coverage"]["read_capability_status"] == "supported"

        values = {}
        for index, field in enumerate(fields):
            field_id = field["field_id"]
            kind = field["value_type"]
            value = (f"{index + 1}.25" if kind in {"decimal", "percentage"} else
                     "2025" if kind == "year" else
                     "2026-12-31" if kind == "date" else
                     "123456789RC0001" if kind == "identifier" else f"P{index + 1}")
            if kind == "enum":
                value = "1" if index % 2 else "2"
            values[field_id] = value
            assert len(field["widgets"]) == 1, field_id
            widget = field["widgets"][0]
            rectangle = [widget[f"canonical_{edge}"] for edge in ("x0", "y0", "x1", "y1")]
            assert all(isinstance(coordinate, (int, float)) for coordinate in rectangle), field_id

        output = tmp_path / f"{language}-schedule25-filled.pdf"
        filled = fill_form(pdf_path, values, output, database, FORM_ID, EDITION, language)
        assert filled["readback"] == values
        observed = read_form(output, database, FORM_ID, EDITION, language)
        assert {field["field_id"]: field["value"] for field in observed["fields"]} == values
        assert observed["coverage"]["fill_capability_status"] == "supported"
        assert len(observed["excluded_controls"]) == 1
        assert observed["excluded_controls"][0]["reason"] == "action_button_not_tax_data"


def test_schedule25_option_label_drift_is_rejected(tmp_path):
    source = ROOT / "data/sources/t2-indexed" / FORM_ID / "en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["xfa_option_mappings"][0]["option_labels"][1] = "Unrelated"
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")

    with pytest.raises(ValueError, match="not present in the localized source label"):
        ingest_pdf(pdf_path, manifest, tmp_path / "drifted-schedule25.sqlite")
