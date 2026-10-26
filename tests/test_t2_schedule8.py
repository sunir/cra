"""Schedule 8 table headers and fixed row slots normalize and roundtrip bilingually."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SCHEDULES = ROOT / "data/sources/t2-schedules"


def test_t2sch8_all_table_cells_and_outputs_roundtrip_bilingually(tmp_path):
    database = tmp_path / "catalog.sqlite"
    contracts = {}
    for suffix, language in (("e", "en"), ("f", "fr")):
        pdf = SCHEDULES / f"t2sch8-fill-26{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]

        result = ingest_pdf(pdf, manifest, database)
        assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
            4, 263 if language == "en" else 262, 204, 209,
        )
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH8", language, manifest["edition"])
        contracts[language] = contract
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        counts = contract["artifacts"][0]["coverage"]["counts"]
        assert counts["normalized_widgets"] == 184
        assert counts["unmapped_widgets"] == 20
        assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
        assert counts["unresolved_xfa_fields"] == 25
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["localization"]["purpose_status"] == "source_text_candidate"
        fields = contract["semantic_fields"]
        assert len(fields) == 183
        assert {field["value_type"] for field in fields} == {
            "boolean", "date", "decimal", "identifier", "percentage", "text",
        }
        assert {
            value_type: sum(field["value_type"] == value_type for field in fields)
            for value_type in ("boolean", "date", "decimal", "identifier", "percentage", "text")
        } == {"boolean": 1, "date": 1, "decimal": 163, "identifier": 1, "percentage": 8, "text": 9}
        header_fields = {field["printed_identifier"]: field for field in fields
                         if field["identifier_kind"] == "field_key"}
        assert set(header_fields) == {"business_number", "corporation_name", "tax_year_end"}
        assert header_fields["business_number"]["value_type"] == "identifier"
        assert header_fields["tax_year_end"]["value_type"] == "date"
        assert all(header_fields[key]["dataset_match_status"] == "unique_name_candidate"
                   for key in header_fields)
        assert header_fields["tax_year_end"]["pdf_match_status"] == "verified_exact_dataset_pdf_alias"
        assert all(header_fields[key]["description"] for key in header_fields)
        for field in header_fields.values():
            assert len(field["widgets"]) == 1
            widget = field["widgets"][0]
            assert all(isinstance(widget[key], (int, float)) for key in ("x0", "y0", "x1", "y1"))
            assert widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"

        cells = [field for field in fields if field["identifier_kind"] == "column"]
        assert len(cells) == 176
        assert {field["printed_identifier"] for field in cells} == {str(n) for n in range(1, 23)}
        for column in range(1, 23):
            column_fields = [field for field in cells if field["printed_identifier"] == str(column)]
            assert len(column_fields) == 8
            assert [field["occurrence"] for field in column_fields] == list(range(8))
            for occurrence, field in enumerate(column_fields, 1):
                assert f"row {occurrence}" in field["description"].lower() if language == "en" else (
                    f"rangée {occurrence}" in field["description"].lower()
                )
                assert field["widgets"] and len(field["widgets"]) == 1
                assert all(widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
                           for widget in field["widgets"])
        column10_row1 = next(field for field in cells
                             if field["printed_identifier"] == "10" and field["occurrence"] == 0)
        assert "note 9" not in column10_row1["description"].lower()

        final_ucc_rule = next(
            rule for rule in contract["rules"]
            if rule["source_template_path"].endswith((".P2_table_row1.cell22", ".P2_table_row1.cellule22"))
        )
        assert final_ucc_rule["rule_kind"] == "calculation_instruction"
        assert final_ucc_rule["logic_status"] == "written_only"
        assert final_ucc_rule["field_targets"][0]["field_id"] == (
            f"T2SCH8:{manifest['edition']}:column:22:0:decimal"
        )
        if language == "en":
            assert "column 10 minus column 21" in final_ucc_rule["rule_text"]
        else:
            assert "colonne 10 moins colonne 21" in final_ucc_rule["rule_text"]

        values = {}
        for index, field in enumerate(fields):
            if field["value_type"] == "boolean":
                value = True
            elif field["printed_identifier"] == "business_number":
                value = "123456789RC0001"
            elif field["printed_identifier"] == "corporation_name":
                value = "Example Corporation Ltd."
            elif field["printed_identifier"] == "tax_year_end":
                value = "2025-12-31"
            elif field["value_type"] == "percentage":
                value = "12.5"
            elif field["value_type"] == "text":
                value = f"{field['printed_identifier']}.{field['occurrence'] + 1}"
            else:
                value = f"{index + 1}.25"
            values[field["field_id"]] = value

        blank = read_form(pdf, database, "T2SCH8", manifest["edition"], language, list(values))
        assert blank["status"] == "complete_for_selected_fields"
        assert len(blank["fields"]) == 183
        assert all(field["value_status"] == "blank" for field in blank["fields"])

        output = tmp_path / f"T2SCH8-{language}-all-mapped-fields.pdf"
        filled = fill_form(pdf, values, output, database, "T2SCH8", manifest["edition"], language)
        assert filled["status"] == "written_with_readback"
        assert len(filled["written"]) == 183
        assert filled["readback"] == values
        assert filled["tax_validation_status"] == "not_implemented"
        readback = read_form(output, database, "T2SCH8", manifest["edition"], language, list(values))
        assert readback["status"] == "complete_for_selected_fields"
        assert readback["issues"] == []
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values

    for identifier in ("1", "2", "18", "22"):
        english = [f["field_id"] for f in contracts["en"]["semantic_fields"]
                   if f["identifier_kind"] == "column" and f["printed_identifier"] == identifier]
        french = [f["field_id"] for f in contracts["fr"]["semantic_fields"]
                  if f["identifier_kind"] == "column" and f["printed_identifier"] == identifier]
        assert english == french

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2sch8_reingest_refreshes_generated_localization_but_preserves_reviewed_text(tmp_path):
    database = tmp_path / "catalog.sqlite"
    pdf = SCHEDULES / "t2sch8-fill-26e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH8:{manifest['edition']}:column:10:0:decimal"

    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE field_localizations SET description='stale generated text' "
            "WHERE field_id=? AND language='en' AND sha256=?",
            (field_id, manifest["sha256"]),
        )
    ingest_pdf(pdf, manifest, database)
    generated = next(
        field for field in describe_form(database, "T2SCH8", "en", manifest["edition"])["semantic_fields"]
        if field["field_id"] == field_id
    )
    assert "UCC" in generated["description"]
    assert "note 9" not in generated["description"].lower()

    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE field_localizations SET description='reviewed description', "
            "localization_status='reviewed' WHERE field_id=? AND language='en' AND sha256=?",
            (field_id, manifest["sha256"]),
        )
    ingest_pdf(pdf, manifest, database)
    reviewed = next(
        field for field in describe_form(database, "T2SCH8", "en", manifest["edition"])["semantic_fields"]
        if field["field_id"] == field_id
    )
    assert reviewed["description"] == "reviewed description"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch8_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = SCHEDULES / f"t2sch8-fill-26{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch8-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]
    described = cli("describe", "--form", "T2SCH8", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 183
    assert all(field["description"] and field["widgets"] for field in fields)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 184
    assert counts["unmapped_widgets"] == 20
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 25

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 183
    assert blank["issues"] == []
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == {
        "action_button_not_tax_data": 1,
        "informational_note_button_not_tax_data": 16,
        "page_metadata_not_tax_data": 8,
        "choice_option": 2,
    }

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "boolean":
            value = True
        elif field["printed_identifier"] == "business_number":
            value = "123456789RC0001"
        elif field["printed_identifier"] == "corporation_name":
            value = "Example Corporation Ltd."
        elif field["printed_identifier"] == "tax_year_end":
            value = "2025-12-31"
        elif field["value_type"] == "percentage":
            value = "12.5"
        elif field["value_type"] == "text":
            value = f"{field['printed_identifier']}.{field['occurrence'] + 1}"
        else:
            value = f"{index + 1}.25"
        values[field["field_id"]] = value
    values_path = tmp_path / f"t2sch8-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch8-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH8", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert len(fill_report["written"]) == 183
    assert fill_report["readback"] == values

    populated_process = cli("read", "--pdf", output, "--database", database)
    assert populated_process.returncode == 0, populated_process.stderr
    populated = json.loads(populated_process.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2sch8_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SCHEDULES / "t2sch8-fill-26e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch8-drift.sqlite")
