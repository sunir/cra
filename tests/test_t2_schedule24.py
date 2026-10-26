"""Schedule 24's bilingual repeated rows and return package output are normalized."""

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import read_form


ROOT = Path(__file__).parents[1]


def _values(fields):
    values = {}
    for index, field in enumerate(fields):
        identifier = field["identifier_kind"]
        if identifier == "business_number":
            value = "123456789RC0001"
        elif identifier == "corporation_name":
            value = "Example Parent Ltd."
        elif identifier == "tax_year_end":
            value = "20251231"
        elif field["value_type"] == "text":
            value = f"Predecessor {field['occurrence'] + 1} Ltd."
        elif field["value_type"] == "date":
            value = "2024-12-31"
        else:
            assert field["value_type"] == "boolean"
            value = index % 2 == 0
        values[field["field_id"]] = value
    return values


def test_t2_schedule24_repeated_row_roundtrips_in_bilingual_package(tmp_path):
    expected_counts = {"en": (81, 57, 59), "fr": (81, 57, 59)}
    expected_line_200 = {
        "en": "Line 200. Name of predecessor corporation(s). Row 1.",
        "fr": "Ligne 200. Nom de la (des) société(s) remplacée(s). Rangée 1.",
    }

    for language, suffix in (("en", "e"), ("fr", "f")):
        database = tmp_path / f"t2sch24-{language}.sqlite"
        t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
        t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        return_result = ingest_pdf(t2, t2_manifest, database)

        schedule = ROOT / f"data/sources/t2-schedules/t2sch24-fill-23{suffix}.pdf"
        manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        result = ingest_pdf(schedule, manifest, database)
        assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH24", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        assert len(contract["semantic_fields"]) == 56

        rows = [field for field in contract["semantic_fields"] if field["printed_identifier"] == "200"]
        assert [field["occurrence"] for field in rows] == list(range(6))
        line = rows[0]
        assert line["value_type"] == "text"
        assert line["description"] == expected_line_200[language]
        assert line["method_version"] == "printed-identifier-explicit-row-occurrence-v1"
        assert line["dataset_match_status"] == "unique_name_candidate"
        assert line["pdf_match_status"] == "unique_name_candidate"
        assert line["description_extraction_method"] == "xfa-assist-speak-v1"
        assert len(line["widgets"]) == 1
        widget = line["widgets"][0]
        assert widget["page_index"] == 0
        assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]

        # Header fields have no printed line identifier, so their semantic keys
        # come from localized CRA labels and exact template/PDF paths.
        assert {field["identifier_kind"] for field in contract["semantic_fields"]} >= {
            "business_number", "corporation_name", "tax_year_end", "line", "option"
        }
        assert {field["printed_identifier"] for field in contract["semantic_fields"]
                if field["identifier_kind"] == "option"} == {
            "01", "02", "03", "04", "05", "06", "07", "09", "10", "11", "12",
            "13", "14", "15", "16", "17", "99",
        }
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 56

        field_id = line["field_id"]
        blank = read_form(schedule, database, "T2SCH24", manifest["edition"], language, [field_id])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"
        assert blank["fields"][0]["evidence"]

        values = _values(contract["semantic_fields"])
        assert len(values) == 56
        blank_all = read_form(schedule, database, "T2SCH24", manifest["edition"], language)
        assert blank_all["status"] == "complete_for_selected_fields"
        assert len(blank_all["fields"]) == 56
        assert len(blank_all["excluded_controls"]) == 3
        assert sum(field["value_status"] == "blank" for field in blank_all["fields"]) == 39
        blank_present = {
            field["field_id"]: field["value"] for field in blank_all["fields"]
            if field["value_status"] == "present"
        }
        boolean_ids = {
            field["field_id"] for field in contract["semantic_fields"]
            if field["value_type"] == "boolean"
        }
        assert set(blank_present) == boolean_ids
        assert set(blank_present.values()) == {False}

        schedule_output = tmp_path / f"t2sch24-{language}-filled.pdf"
        t2_output = tmp_path / f"t2-{language}-with-sch24.pdf"
        return_field_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
        header_fields = {
            field["identifier_kind"]: field
            for field in contract["semantic_fields"]
            if field["identifier_kind"] in {"business_number", "corporation_name", "tax_year_end"}
        }
        expected_header_keys = {"business_number", "corporation_name", "tax_year_end"}
        assert set(header_fields) == expected_header_keys
        company_id = header_fields["corporation_name"]["field_id"]
        business_number_id = header_fields["business_number"]["field_id"]
        tax_year_end_id = header_fields["tax_year_end"]["field_id"]
        report = fill_package(database, {
            "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
            "template": str(t2), "output": str(t2_output),
            "context": {"fiscal_period_end": "2025-12-31"},
            "values": {return_field_id: "Schedule 24 package test"},
            "schedule_outputs": [{
                "form_id": "T2SCH24", "edition_id": manifest["edition"],
                "artifact_sha256": manifest["sha256"], "language": language,
                "template": str(schedule), "output": str(schedule_output),
                "values": values,
            }],
        })
        assert t2_output.is_file() and schedule_output.is_file()
        assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
            ("T2", "return"), ("T2SCH24", "schedule")
        ]
        assert report["generated_documents"][1]["readback"] == values
        schedule_readback = read_form(
            schedule_output, database, "T2SCH24", manifest["edition"], language, list(values),
        )
        assert {field["field_id"]: field["value"] for field in schedule_readback["fields"]} == values
        assert all(field["value_status"] == "present" for field in schedule_readback["fields"])
        all_schedule_readback = read_form(schedule_output, database, "T2SCH24", manifest["edition"], language)
        assert all_schedule_readback["status"] == "complete_for_selected_fields"
        assert len(all_schedule_readback["fields"]) == 56
        assert len(all_schedule_readback["excluded_controls"]) == 3
        assert {field["field_id"]: field["value"] for field in all_schedule_readback["fields"]} == values

        with sqlite3.connect(database) as db:
            dependencies = db.execute(
                "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
                "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH24'",
                (return_result["sha256"],),
            ).fetchall()
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert dependencies
        assert all(row == ("T2SCH24", "T2SCH24", "written_only", "catalogued") for row in dependencies)


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), (("en", "e"), ("fr", "f")))
def test_t2_schedule24_all_candidates_render_bilingually(tmp_path, language, suffix):
    schedule = ROOT / f"data/sources/t2-schedules/t2sch24-fill-23{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch24-{language}-appearance.sqlite"
    ingest_pdf(schedule, manifest, database)
    contract = describe_form(database, "T2SCH24", language, manifest["edition"])
    assert contract["artifacts"][0]["coverage"]["semantic_coverage_status"] == "complete"
    fields = contract["semantic_fields"]
    assert len(fields) == 56
    values = _values(fields)
    output = tmp_path / f"t2sch24-{language}-all-values.pdf"
    from cra_forms.runtime import fill_form
    filled = fill_form(schedule, values, output, database, "T2SCH24", manifest["edition"], language)
    assert filled["readback"] == values

    expectations = []
    for field in fields:
        value = values[field["field_id"]]
        assert field["pdf_field_name_candidate"]
        assert len(field["widgets"]) == 1
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        }
        if field["value_type"] == "boolean":
            expected["expected_checked"] = value
        else:
            expected["expected_value"] = value
        expectations.append(expected)
    expectations.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expectations_path = tmp_path / f"t2sch24-{language}-appearance.json"
    expectations_path.write_text(json.dumps(expectations, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output),
            "--fields-json", str(expectations_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule24_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch24-fill-23{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch24-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", schedule,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]
    described = cli("describe", "--form", "T2SCH24", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 56
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 56
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", schedule, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 56 and blank["issues"] == []
    assert len(blank["excluded_controls"]) == 3
    assert {control["reason"] for control in blank["excluded_controls"]} == {
        "action_button_not_tax_data", "page_metadata_not_tax_data",
    }
    assert sum(field["value_status"] == "blank" for field in blank["fields"]) == 39
    assert {field["value"] for field in blank["fields"] if field["value_type"] == "boolean"} == {False}
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    values = _values(fields)
    assert len(values) == 56
    values_path = tmp_path / f"t2sch24-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch24-filled-{language}.pdf"
    filled_run = cli("fill", "--template", schedule, "--values", values_path, "--output", output,
                     "--form", "T2SCH24", "--edition", manifest["edition"],
                     "--language", language, "--database", database)
    assert filled_run.returncode == 0, filled_run.stderr
    filled = json.loads(filled_run.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback_run = cli("read", "--pdf", output, "--database", database)
    assert readback_run.returncode == 0, readback_run.stderr
    readback = json.loads(readback_run.stdout)
    validator.validate(readback)
    assert readback["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["semantic_field_count", "excluded_xfa_paths"])
def test_t2_schedule24_capability_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch24-fill-23e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "semantic_field_count":
        manifest["capability_scope"][invalid_scope] -= 1
        error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"][invalid_scope] = manifest["capability_scope"][invalid_scope][:-1]
        error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"t2sch24-drift-{invalid_scope}.sqlite")
