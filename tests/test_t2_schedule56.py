"""Bilingual Schedule 56 catalog and package-fill slice."""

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
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
RETURN_EDITION = "T2-2025-and-later-2026-05-04"
SCHEDULE_EDITION = "T2SCH56-2024-fillable"
AMOUNT_CODES = list("ABCDEFG")
PRINTED_LINES = ["200", "205", "205", "210", "210"]


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch56-fill-24{suffix}.pdf"
    schedule_manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    return schedule, schedule_manifest, t2, t2_manifest


def _candidate_values(fields):
    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            values[field["field_id"]] = "0.00" if index % 2 == 0 else f"{index * 137}.42"
        elif field["value_type"] == "text":
            values[field["field_id"]] = "Schedule 56 test corporation"
        elif field["value_type"] == "identifier":
            values[field["field_id"]] = "123456789RC0001"
        elif field["value_type"] == "date":
            values[field["field_id"]] = "2025-12-31"
        else:
            raise AssertionError(f"unexpected Schedule 56 value type {field['value_type']}")
    return values


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule56_all_candidates_roundtrip_in_bilingual_package(tmp_path, language):
    database = tmp_path / f"t2sch56-{language}.sqlite"
    schedule, manifest, t2, t2_manifest = _fixtures(language)
    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["source_url"].endswith(f"t2sch56-fill-24{'e' if language == 'en' else 'f'}.pdf")
    assert manifest["edition"] == SCHEDULE_EDITION
    assert manifest["purpose"] == "" and manifest["purpose_status"] == "unresolved"
    t2_result = ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        1, 38, 21, 23,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "T2SCH56", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    expected_lead = "Use this schedule" if language == "en" else "Utilisez cette annexe"
    assert contract["localization"]["purpose"].startswith(expected_lead)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["normalized_widgets"] == 15
    assert coverage["counts"]["unmapped_widgets"] == 6
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert sum(item["status"] == "informational_note_button_not_tax_data"
               for item in coverage["unmapped_pdf_fields"]) == 5
    assert sum(item["status"] == "action_button_not_tax_data"
               for item in coverage["unmapped_pdf_fields"]) == 1
    fields = contract["semantic_fields"]
    assert len(fields) == 15
    assert [field["printed_identifier"] for field in fields if field["identifier_kind"] == "amount_code"] == AMOUNT_CODES
    assert [field["printed_identifier"] for field in fields if field["identifier_kind"] == "line"] == PRINTED_LINES
    assert {field["value_type"] for field in fields} == {"decimal", "text", "identifier", "date"}
    assert {field["printed_identifier"] for field in fields if field["identifier_kind"] == "line"} == {
        "200", "205", "210",
    }
    assert {field["occurrence"] for field in fields if field["printed_identifier"] in {"205", "210"}} == {0, 1}
    assert {field["printed_identifier"] for field in fields if field["identifier_kind"] == "other"} == {
        "business_number", "corporation_name", "fiscal_period_end",
    }
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"} for field in fields)
    assert all(field["dataset_match_status"] in {"unique_name_candidate", "acroform_only_exact_path"} for field in fields)
    assert all(field["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path"} for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields for widget in field["widgets"]
    )
    descriptions = {field["printed_identifier"]: field["description"] for field in fields}
    assert descriptions["A"].startswith("Amount A.") if language == "en" else descriptions["A"].startswith("Montant A.")
    assert descriptions["200"].startswith("Line 200.") if language == "en" else descriptions["200"].startswith("Ligne 200.")
    assert any("Subtotal" in field["description"] for field in fields if field["printed_identifier"] == "205") if language == "en" else any("Total partiel" in field["description"] for field in fields if field["printed_identifier"] == "205")
    written_rules = [rule for rule in contract["rules"] if rule["logic_status"] == "written_only"]
    assert written_rules
    assert any("2%" in rule["rule_text"] for rule in written_rules) if language == "en" else any("2 %" in rule["rule_text"] for rule in written_rules)
    assert any("If negative" in rule["condition_text"] for rule in written_rules if rule["condition_text"]) if language == "en" else any("Si négatif" in rule["condition_text"] for rule in written_rules if rule["condition_text"])

    blank = read_form(schedule, database, "T2SCH56", manifest["edition"], language, [fields[0]["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["evidence"]

    values = _candidate_values(fields)
    schedule_output = tmp_path / f"t2sch56-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch56.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 56 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH56", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH56", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    readback = read_form(schedule_output, database, "T2SCH56", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    date_field = next(field for field in fields if field["value_type"] == "date")
    date_readback = next(field for field in readback["fields"] if field["field_id"] == date_field["field_id"])
    assert date_readback["value"] == "2025-12-31"
    assert date_readback["raw_value"] == "20251231"
    with sqlite3.connect(database) as db:
        dependencies = db.execute(
            "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH56'",
            (t2_result["sha256"],),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert dependencies
    assert all(row == ("T2SCH56", "T2SCH56", "written_only", "catalogued") for row in dependencies)


def test_t2_schedule56_bilingual_artifacts_keep_separate_bindings_in_one_catalog(tmp_path):
    database = tmp_path / "t2sch56-bilingual.sqlite"
    for language in ("en", "fr"):
        schedule, manifest, _, _ = _fixtures(language)
        ingest_pdf(schedule, manifest, database)
    for language in ("en", "fr"):
        contract = describe_form(database, "T2SCH56", language, SCHEDULE_EDITION)
        assert len(contract["semantic_fields"]) == 15
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 15
        assert len(contract["rules"]) >= 4
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule56_all_candidate_values_render_bilingually(tmp_path, language):
    schedule, manifest, _, _ = _fixtures(language)
    database = tmp_path / f"t2sch56-render-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    fields = describe_form(database, "T2SCH56", language, manifest["edition"])["semantic_fields"]
    values = _candidate_values(fields)
    output = tmp_path / f"t2sch56-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "T2SCH56", manifest["edition"], language)
    assert filled["readback"] == values

    expected_fields = []
    for field in fields:
        assert field["pdf_field_name_candidate"]
        assert field["widgets"]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": (
                values[field["field_id"]].replace("-", "")
                if field["value_type"] == "date"
                and field.get("format_picture") == "text{99999999}"
                else values[field["field_id"]]
            ),
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch56-expectations-{language}.json"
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
    assert rendered["checked_field_count"] == 15
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule56_complete_scoped_contract_through_cli(tmp_path, language):
    from jsonschema import Draft202012Validator

    schedule, manifest, _, _ = _fixtures(language)
    manifest_path = schedule.with_suffix(".manifest.json")
    database = tmp_path / f"t2sch56-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH56", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 15 and all(field["description"] for field in fields)
    assert all(field["access"] != "readOnly" and len(field["widgets"]) == 1 for field in fields)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 15
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", schedule, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 15 and blank["issues"] == []
    assert len(blank["excluded_controls"]) == 8
    assert {control["reason"] for control in blank["excluded_controls"]} == {
        "action_button_not_tax_data", "informational_note_button_not_tax_data",
        "page_metadata_not_tax_data",
    }
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank["fields"])

    values = _candidate_values(fields)
    value_path = tmp_path / f"t2sch56-values-{language}.json"
    value_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch56-filled-{language}.pdf"
    fill_run = cli("fill", "--template", schedule, "--values", value_path, "--output", output,
                   "--form", "T2SCH56", "--edition", manifest["edition"],
                   "--language", language, "--database", database)
    assert fill_run.returncode == 0, fill_run.stderr
    filled = json.loads(fill_run.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback_run = cli("read", "--pdf", output, "--database", database)
    assert readback_run.returncode == 0, readback_run.stderr
    readback = json.loads(readback_run.stdout)
    validator.validate(readback)
    assert readback["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert any(field["value_type"] == "date" and field["raw_value"] == "20251231"
               and field["value"] == "2025-12-31" for field in readback["fields"])


@pytest.mark.parametrize("invalid_scope", ["semantic_field_count", "excluded_xfa_paths"])
def test_t2_schedule56_capability_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch56-fill-24e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "semantic_field_count":
        manifest["capability_scope"][invalid_scope] -= 1
        error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"][invalid_scope] = manifest["capability_scope"][invalid_scope][:-1]
        error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"t2sch56-drift-{invalid_scope}.sqlite")
