"""Schedule 12's normalized bilingual decimal slice reads and fills end to end."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SCHEDULES = ROOT / "data/sources/t2-schedules"


def test_t2sch12_all_semantic_fields_roundtrip_bilingually(tmp_path):
    database = tmp_path / "catalog.sqlite"
    semantic_ids_by_language = {}
    for suffix, language in (("e", "en"), ("f", "fr")):
        pdf = SCHEDULES / f"t2sch12-fill-26{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]

        result = ingest_pdf(pdf, manifest, database)
        assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
            9, 793 if language == "en" else 785, 565, 576,
        )
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH12", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["localization"]["purpose_status"] == "source_text_candidate"
        purpose = next(source for source in contract["localization_sources"]
                       if source["metadata_key"] == "purpose")
        configured = next(source for source in manifest["localization_sources"]
                          if source["metadata_key"] == "purpose")
        assert purpose["source_url"] == configured["source_url"]
        assert purpose["source_sha256"] == configured["source_sha256"]
        assert purpose["source_text"] == configured["source_text"]

        fields = contract["semantic_fields"]
        assert len(fields) == 525
        assert {field["value_type"] for field in fields} == {"decimal", "identifier", "text", "date"}
        bindings = {status: sum(field["binding_status"] == status for field in fields)
                    for status in {field["binding_status"] for field in fields}}
        assert bindings == (
            {"candidate": 375, "candidate_acroform_only": 150} if language == "en"
            else {"candidate": 374, "candidate_acroform_only": 151}
        )
        headers = {field["printed_identifier"]: field for field in fields
                   if field["method_version"] == "t2-schedule12-header-fields-v1"}
        assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
        assert headers["business_number"]["value_type"] == "identifier"
        assert headers["corporation_name"]["value_type"] == "text"
        assert headers["fiscal_period_end"]["value_type"] == "date"
        assert all(headers[key]["pdf_match_status"] == "unique_exact_path" for key in headers)
        part1_fields = [field for field in fields
                        if field["method_version"] == "t2-schedule12-part1-opening-and-totals-v1"]
        assert len(part1_fields) == 4
        assert {field["printed_identifier"] for field in part1_fields} == {
            "part1_regular_expenses_available_amount_a",
            "part1_successor_expenses_available_amount_b",
            "part1_line_101_regular_expenses_opening_balance",
            "part1_line_126_successor_expenses_opening_balance",
        }
        assert all(field["value_type"] == "decimal" for field in part1_fields)
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in part1_fields)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in part1_fields)
        assert all(field["binding_status"] == "candidate_acroform_only" for field in part1_fields)
        part8_fields = [field for field in fields
                        if field["method_version"] == "t2-schedule12-part8-regular-table-v1"]
        assert len(part8_fields) == 90
        assert {field["value_type"] for field in part8_fields} == {"decimal", "text"}
        assert {field["printed_identifier"] for field in part8_fields
                if field["identifier_kind"] == "line"} == {
            "600", "601", "610", "611", "615", "620", "625", "630",
        }
        assert {field["printed_identifier"] for field in part8_fields
                if field["identifier_kind"] == "field_key"} == {"part8_regular_amount_available"}
        assert {field["occurrence"] for field in part8_fields} == set(range(10))
        assert all(field["widgets"][0]["page_index"] == 5 for field in part8_fields)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in part8_fields)
        assert all("Part 8 regular expenses, row " in field["description"]
                   for field in part8_fields if language == "en")
        assert all("Section 8, frais réguliers, rangée " in field["description"]
                   for field in part8_fields if language == "fr")
        successor_fields = [field for field in fields
                            if field["method_version"] == "t2-schedule12-part8-successor-table-v1"]
        assert len(successor_fields) == 90
        assert {field["printed_identifier"] for field in successor_fields
                if field["identifier_kind"] == "line"} == {
            "650", "651", "655", "660", "665", "670", "675", "680",
        }
        assert {field["printed_identifier"] for field in successor_fields
                if field["identifier_kind"] == "field_key"} == {"part8_successor_amount_available"}
        assert {field["occurrence"] for field in successor_fields} == set(range(10))
        assert all(field["widgets"][0]["page_index"] == 6 for field in successor_fields)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in successor_fields)
        assert all("Part 8 successor expenses, row " in field["description"]
                   for field in successor_fields if language == "en")
        assert all("Section 8, frais d'une société remplaçante, rangée " in field["description"]
                   for field in successor_fields if language == "fr")
        part9_fields = [field for field in fields
                        if field["method_version"] == "t2-schedule12-part9-regular-table-v1"]
        assert len(part9_fields) == 100
        assert sum(field["value_type"] == "decimal" for field in part9_fields) == 90
        assert sum(field["value_type"] == "text" for field in part9_fields) == 10
        assert {field["printed_identifier"] for field in part9_fields
                if field["identifier_kind"] == "line"} == {
            "700", "701", "705", "710", "711", "715", "720", "725", "730",
        }
        assert {field["printed_identifier"] for field in part9_fields
                if field["identifier_kind"] == "field_key"} == {"part9_regular_amount_available"}
        assert {field["occurrence"] for field in part9_fields} == set(range(10))
        assert all(field["widgets"][0]["page_index"] == 7 for field in part9_fields)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in part9_fields)
        assert all("Part 9 regular expenses, row " in field["description"]
                   for field in part9_fields if language == "en")
        assert all("Section 9, frais réguliers, rangée " in field["description"]
                   for field in part9_fields if language == "fr")
        part9_successor_fields = [field for field in fields
                                  if field["method_version"] == "t2-schedule12-part9-successor-table-v1"]
        assert len(part9_successor_fields) == 90
        assert sum(field["value_type"] == "decimal" for field in part9_successor_fields) == 80
        assert sum(field["value_type"] == "text" for field in part9_successor_fields) == 10
        assert {field["printed_identifier"] for field in part9_successor_fields
                if field["identifier_kind"] == "line"} == {
            "750", "751", "755", "760", "765", "770", "775", "780",
        }
        assert {field["printed_identifier"] for field in part9_successor_fields
                if field["identifier_kind"] == "field_key"} == {"part9_successor_amount_available"}
        assert {field["occurrence"] for field in part9_successor_fields} == set(range(10))
        assert all(field["widgets"][0]["page_index"] == 8 for field in part9_successor_fields)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in part9_successor_fields)
        assert all("Part 9 successor expenses, row " in field["description"]
                   for field in part9_successor_fields if language == "en")
        assert all("Section 9, frais d'une société remplaçante, rangée " in field["description"]
                   for field in part9_successor_fields if language == "fr")
        widget_order_fields = [field for field in fields
                               if field["method_version"] ==
                               "printed-identifier-explicit-widget-order-occurrence-v1"]
        assert len(widget_order_fields) == 36
        expected_occurrences = {
            "200": 2, "250": 2, "347": 3, "370": 3, "372": 2, "300": 2,
            "350": 2, "346": 2, "451": 3, "447": 3, "453": 2, "400": 2,
            "450": 2, "446": 2, "500": 2, "550": 2,
        }
        assert {key: len([f for f in widget_order_fields if f["printed_identifier"] == key])
                for key in expected_occurrences} == expected_occurrences
        for key, count in expected_occurrences.items():
            group = [f for f in widget_order_fields if f["printed_identifier"] == key]
            assert [field["occurrence"] for field in group] == list(range(count))
            assert all(field["value_type"] == "decimal" for field in group)
            assert all(field["dataset_match_status"] == "explicit_no_bind" for field in group)
            assert all(field["pdf_match_status"] == "unique_name_candidate" for field in group)
            assert all(field["binding_status"] == "candidate_acroform_only" for field in group)
        amount_2a = [field for field in fields
                     if field["method_version"] == "printed-identifier-explicit-instance-occurrence-v1"]
        assert len(amount_2a) == 2
        assert [field["occurrence"] for field in amount_2a] == [0, 1]
        assert all(field["printed_identifier"] == "2A" for field in amount_2a)
        assert all(field["value_type"] == "decimal" for field in amount_2a)
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in amount_2a)
        assert all(field["pdf_match_status"] == "unique_name_candidate" for field in amount_2a)
        assert all(field["widgets"] for field in fields)
        assert all(
            0 <= widget["page_index"] < 9
            and widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
            and widget["canonical_x1"] > widget["canonical_x0"]
            and widget["canonical_y1"] > widget["canonical_y0"]
            for field in fields for widget in field["widgets"]
        )

        values = {}
        for index, field in enumerate(fields):
            if field["value_type"] == "decimal":
                value = f"{(index + 1) * 17}.25"
            elif field["value_type"] == "identifier":
                value = "123456789RC0001"
            elif field["value_type"] == "date":
                value = "2025-12-31"
            else:
                value = "Example Resource Corporation"
            values[field["field_id"]] = value
        blank = read_form(pdf, database, "T2SCH12", manifest["edition"], language, list(values))
        assert blank["status"] == "complete_for_selected_fields"
        assert len(blank["fields"]) == 525
        assert all(field["value_status"] == "blank" for field in blank["fields"])

        output = tmp_path / f"T2SCH12-{language}-all-fields.pdf"
        filled = fill_form(
            pdf, values, output, database, "T2SCH12", manifest["edition"], language,
        )
        assert filled["status"] == "written_with_readback"
        assert len(filled["written"]) == 525
        assert filled["readback"] == values
        assert filled["tax_validation_status"] == "not_implemented"

        readback = read_form(output, database, "T2SCH12", manifest["edition"], language, list(values))
        assert readback["status"] == "complete_for_selected_fields"
        assert readback["issues"] == []
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
        semantic_ids_by_language[language] = {field["field_id"] for field in fields}

    assert semantic_ids_by_language["en"] == semantic_ids_by_language["fr"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule12_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = SCHEDULES / f"t2sch12-fill-26{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch12-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH12", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 525
    assert all(field["description"] and field["access"] != "readOnly" for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 525
    assert counts["unmapped_widgets"] == 40
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 51

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 525
    assert len(blank_report["excluded_controls"]) == 51
    assert all(field["value_status"] == "blank" and field["evidence"]
               for field in blank_report["fields"])

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{(index + 1) * 13}.25"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        else:
            assert field["value_type"] == "text"
            value = f"Resource {index + 1}"
        values[field["field_id"]] = value
    values_path = tmp_path / f"t2sch12-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch12-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH12", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert len(fill_report["written"]) == 525

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule12_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SCHEDULES / "t2sch12-fill-26e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch12-drift.sqlite")
