"""Bilingual Schedule 58 date, identifier, Boolean, and amount fields."""

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import subprocess
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
RETURN_EDITION = "T2-2025-and-later-2026-05-04"
SCHEDULE_EDITION = "T2SCH58-2024-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch58-fill-24{suffix}.pdf"
    schedule_manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    return schedule, schedule_manifest, t2, t2_manifest


def _values(fields):
    values = {}
    for field in fields:
        if field["binding_status"] == "candidate_read_only_calculated":
            continue
        line = field["printed_identifier"]
        if field["value_type"] == "integer":
            value = str(field["occurrence"] + 365)
        elif field["value_type"] == "date":
            value = "2023-01-01" if line == "050" else "2024-12-31"
        elif field["value_type"] == "boolean":
            value = True
        elif field["value_type"] == "identifier":
            if line == "business_number":
                value = "012345678RC0001"
            else:
                value = f"{field['occurrence'] + 1:09d}" if line == "105" else "0123456"
        elif field["value_type"] == "decimal":
            value = {"A": "0.5000", "B": "0.2500"}.get(
                line, f"{field['occurrence'] + 1}.25" if line in {"110", "115"} else "1234.56"
            )
        elif field["value_type"] == "text":
            value = f"Eligible employee {field['occurrence'] + 1}"
        else:
            raise AssertionError(f"unexpected Schedule 58 type: {field['value_type']!r}")
        values[field["field_id"]] = value
    return values


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule58_all_candidates_roundtrip_in_bilingual_package(tmp_path, language):
    database = tmp_path / f"t2sch58-{language}.sqlite"
    schedule, manifest, t2, t2_manifest = _fixtures(language)
    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == SCHEDULE_EDITION
    assert manifest["purpose"] == "" and manifest["purpose_status"] == "unresolved"
    t2_result = ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        3, 177, 139, 144,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "T2SCH58", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    expected_lead = "Use this schedule" if language == "en" else "Utilisez cette annexe"
    assert contract["localization"]["purpose"].startswith(expected_lead)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 128
    assert {
        "A", "B", "C", "D", "E", "050", "060", "070", "095", "130", "135",
    } <= {field["printed_identifier"] for field in fields}
    assert {field["value_type"] for field in fields} == {
        "decimal", "integer", "date", "boolean", "identifier", "text",
    }
    by_identifier = {field["printed_identifier"]: field for field in fields}
    assert by_identifier["050"]["value_type"] == by_identifier["060"]["value_type"] == "date"
    assert by_identifier["070"]["value_type"] == "boolean"
    assert by_identifier["095"]["value_type"] == "identifier"
    assert by_identifier["095"]["format_picture"] == "num{zzzzzz9}"
    assert "Q plus 7" in by_identifier["095"]["description"]
    assert sum(field["binding_status"] == "candidate_read_only_calculated" for field in fields) == 70
    assert sum(field["binding_status"] == "candidate_acroform_only" for field in fields) == 48
    assert sum(field["binding_status"] in {"candidate", "candidate_acroform_only"} for field in fields) == 58
    header_fields = {
        field["printed_identifier"]: field for field in fields
        if field["method_version"] == "t2-schedule58-header-exact-path-v1"
    }
    assert set(header_fields) == {"business_number", "corporation_name", "fiscal_period_end"}
    assert header_fields["business_number"]["value_type"] == "identifier"
    assert header_fields["corporation_name"]["value_type"] == "text"
    assert header_fields["fiscal_period_end"]["value_type"] == "date"
    part3_day_counts = {
        field["printed_identifier"]: field for field in fields
        if field["method_version"] == "t2-schedule58-part3-day-count-exact-path-v1"
    }
    assert set(part3_day_counts) == {
        "A_days_before_2023", "A_qualifying_days", "B_days_after_2022", "B_qualifying_days",
    }
    assert all(field["value_type"] == "integer" for field in part3_day_counts.values())
    assert all(field["binding_status"] == "candidate_acroform_only" for field in part3_day_counts.values())
    table_fields = [
        field for field in fields
        if ".P3_table.Row" in field["source_template_path"]
        or ".P3_table.Rangée" in field["source_template_path"]
    ]
    assert len(table_fields) == 110
    assert sum(field["binding_status"] == "candidate_acroform_only" for field in table_fields) == 40
    assert sum(field["binding_status"] == "candidate_read_only_calculated" for field in table_fields) == 70
    assert all(field["dataset_match_status"] == "acroform_only_exact_path" for field in table_fields)
    assert all(field["widgets"] for field in table_fields)
    for line in ("100", "105", "110", "115", "120", "122", "125"):
        assert sorted(
            field["occurrence"] for field in table_fields
            if field["printed_identifier"] == line
        ) == list(range(10))
    assert all(field["widgets"] for field in fields)
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields for widget in field["widgets"]
    )
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 129
    assert coverage["unclassified_widgets"] == 0
    endnotes = [
        item for item in contract["artifacts"][0]["coverage"]["unmapped_pdf_fields"]
        if item["field_name"].rsplit(".", 1)[-1].split("[", 1)[0].startswith("Endnote")
    ]
    assert len(endnotes) == (7 if language == "en" else 0)
    assert all(item["status"] == "informational_endnote_not_tax_data" for item in endnotes)
    assert all(
        field["dataset_match_status"] in {
            "unique_name_candidate", "explicit_no_bind", "acroform_only_exact_path"
        }
        for field in fields
    )

    values = _values(fields)
    assert len(values) == 58
    schedule_output = tmp_path / f"t2sch58-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch58.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 58 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH58", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH58", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    readback = read_form(schedule_output, database, "T2SCH58", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])

    readonly_field = next(
        field for field in fields if field["binding_status"] == "candidate_read_only_calculated"
    )
    with pytest.raises(ValueError, match="is read-only"):
        fill_form(
            schedule, {readonly_field["field_id"]: "123.45"}, tmp_path / "rejected.pdf",
            database, "T2SCH58", manifest["edition"], language,
        )

    with sqlite3.connect(database) as db:
        dependencies = db.execute(
            "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH58'",
            (t2_result["sha256"],),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert dependencies
    assert all(row == ("T2SCH58", "T2SCH58", "written_only", "catalogued") for row in dependencies)


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule58_complete_scoped_contract_through_cli(tmp_path, language):
    from jsonschema import Draft202012Validator

    schedule, manifest, _, _ = _fixtures(language)
    manifest_path = schedule.with_suffix(".manifest.json")
    database = tmp_path / f"t2sch58-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH58", "--edition", SCHEDULE_EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 128
    writable = [field for field in fields if field["binding_status"] != "candidate_read_only_calculated"]
    read_only = [field for field in fields if field["binding_status"] == "candidate_read_only_calculated"]
    assert len(writable) == 58 and len(read_only) == 70
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 129
    assert counts["unmapped_widgets"] == 10
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 15

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 128
    assert len(blank_report["excluded_controls"]) == 17
    blank_by_id = {field["field_id"]: field for field in blank_report["fields"]}
    assert set(blank_by_id) == {field["field_id"] for field in fields}

    values = _values(fields)
    assert len(values) == 58
    values_path = tmp_path / f"sch58-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"sch58-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH58", "--edition", SCHEDULE_EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    populated_by_id = {field["field_id"]: field for field in populated["fields"]}
    assert {field_id: item["value"] for field_id, item in populated_by_id.items()
            if field_id in values} == values
    assert all(
        populated_by_id[field["field_id"]]["raw_value"] == blank_by_id[field["field_id"]]["raw_value"]
        and populated_by_id[field["field_id"]]["value_status"] == blank_by_id[field["field_id"]]["value_status"]
        for field in read_only
    )


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule58_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch58-fill-24e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"bad-sch58-{invalid_scope}.sqlite")


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule58_scalar_and_identifier_values_render_bilingually(tmp_path, language):
    schedule, manifest, _, _ = _fixtures(language)
    database = tmp_path / f"t2sch58-render-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    fields = describe_form(database, "T2SCH58", language, manifest["edition"])["semantic_fields"]
    values = _values(fields)
    render_fields = [
        field for field in fields
        if field["field_id"] in values and field["value_type"] != "boolean"
    ]
    render_values = {field["field_id"]: values[field["field_id"]] for field in render_fields}
    output = tmp_path / f"t2sch58-rendered-{language}.pdf"
    filled = fill_form(schedule, render_values, output, database, "T2SCH58", manifest["edition"], language)
    assert filled["readback"] == render_values

    expected_fields = []
    for field in render_fields:
        assert field["pdf_field_name_candidate"]
        assert field["widgets"]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": (
                render_values[field["field_id"]].replace("-", "")
                if field["value_type"] == "date" and field.get("format_picture") == "text{99999999}"
                else render_values[field["field_id"]]
            ),
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch58-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    rendered = json.loads(result.stdout)
    assert rendered["renderer"] == "Mozilla PDF.js"
    assert rendered["template_sha256"] == manifest["sha256"]
    assert rendered["checked_field_count"] == len(render_fields)
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
@pytest.mark.parametrize("value,expected_index", [(True, 0), (False, 1)])
def test_t2_schedule58_eligibility_answer_renders_bilingually(
    tmp_path, language, value, expected_index,
):
    schedule, manifest, _, _ = _fixtures(language)
    database = tmp_path / f"t2sch58-boolean-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    field = next(
        field for field in describe_form(database, "T2SCH58", language, manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "070"
    )
    assert field["pdf_field_name_candidate"]
    output = tmp_path / f"t2sch58-eligibility-{language}-{value}.pdf"
    filled = fill_form(
        schedule, {field["field_id"]: value}, output, database,
        "T2SCH58", manifest["edition"], language,
    )
    assert filled["readback"] == {field["field_id"]: value}
    screenshot = tmp_path / f"t2sch58-eligibility-{language}-{value}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output),
            "--field-name", field["pdf_field_name_candidate"],
            "--expected-radio-index", str(expected_index),
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    rendered = json.loads(result.stdout)
    assert rendered["renderer"] == "Mozilla PDF.js"
    assert rendered["template_sha256"] == manifest["sha256"]
    assert rendered["radio_selected_index"] == expected_index
    assert rendered["appearance_status"] == "visible_radio_group_selection_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0
