"""Bilingual T2 Schedule 55 candidate slice through package fill and readback."""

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
EDITION = "T2SCH55-2019-fillable"
EXPECTED_LINES = {"100", "150", "160", "180", "190", "200", "280", "290"}


def _candidate_values(fields):
    values = {}
    decimal_index = 0
    for field in fields:
        field_id = field["field_id"]
        if field["value_type"] == "decimal":
            values[field_id] = "0.00" if decimal_index % 2 == 0 else f"{(decimal_index + 1) * 137}.42"
            decimal_index += 1
        elif field["value_type"] == "text":
            values[field_id] = "Schedule 55 test corporation"
        elif field["value_type"] == "identifier":
            values[field_id] = "123456789RC0001"
        elif field["value_type"] == "date":
            values[field_id] = "2025-12-31"
        else:
            raise AssertionError(f"unexpected Schedule 55 value type {field['value_type']}")
    return values


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch55-fill-19{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule55_all_candidates_roundtrip_in_package(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch55-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        1, 38, 18, 18,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH55")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH55", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 15
    assert {f["printed_identifier"] for f in fields if f["identifier_kind"] == "line"} == EXPECTED_LINES
    assert {f["printed_identifier"] for f in fields if f["identifier_kind"] == "amount_code"} == {"A", "B", "C", "D"}
    assert {f["value_type"] for f in fields} == {"decimal", "text", "identifier", "date"}
    assert {f["printed_identifier"] for f in fields if f["identifier_kind"] == "other"} == {
        "business_number", "corporation_name", "fiscal_period_end",
    }
    assert all(f["binding_status"] == "candidate" for f in fields)
    assert all(f["description"] and f["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path"} for f in fields)
    assert all(f["dataset_match_status"] == "unique_name_candidate" for f in fields)
    assert all(len(f["widgets"]) == 1 for f in fields)
    assert all(
        w["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and w["x1"] > w["x0"] and w["y1"] > w["y0"]
        for f in fields for w in f["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 15
    assert coverage["unmapped_widgets"] == 3
    assert coverage["unclassified_widgets"] == 0
    assert sum(item["status"] == "warning_button_not_tax_data"
               for item in artifact["coverage"]["unmapped_pdf_fields"]) == 2
    assert sum(item["status"] == "action_button_not_tax_data"
               for item in artifact["coverage"]["unmapped_pdf_fields"]) == 1

    rules = contract["rules"]
    assert len(rules) == 6
    assert all(
        r["language"] == language and r["logic_status"] == "written_only"
        and r["localization_status"] == "source_text_candidate" and r["rule_text"]
        and r["field_targets"]
        for r in rules
    )

    values = _candidate_values(fields)
    blank = read_form(schedule, database, "T2SCH55", EDITION, language, list(values))
    assert len(blank["fields"]) == len(fields)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])
    blank_all = read_form(schedule, database, "T2SCH55", EDITION, language)
    assert blank_all["status"] == "complete_for_selected_fields"
    assert len(blank_all["fields"]) == len(fields)
    assert len(blank_all["excluded_controls"]) == 3
    assert all(item["value_status"] == "blank" for item in blank_all["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch55.pdf"
    schedule_output = tmp_path / f"t2sch55-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 55 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH55", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH55", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH55", EDITION, language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values
    assert all(f["value_status"] == "present" for f in readback["fields"])
    unfiltered_readback = read_form(schedule_output, database, "T2SCH55", EDITION, language)
    assert unfiltered_readback["status"] == "complete_for_selected_fields"
    assert len(unfiltered_readback["fields"]) == len(fields)
    assert len(unfiltered_readback["excluded_controls"]) == 3
    assert {f["field_id"]: f["value"] for f in unfiltered_readback["fields"]} == values

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2_schedule55_bilingual_artifacts_keep_header_bindings_in_one_catalog(tmp_path):
    database = tmp_path / "t2sch55-bilingual.sqlite"
    for language in ("en", "fr"):
        _, _, schedule, manifest = _fixtures(language)
        ingest_pdf(schedule, manifest, database)
    for language in ("en", "fr"):
        contract = describe_form(database, "T2SCH55", language, EDITION)
        assert len(contract["semantic_fields"]) == 15
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 15
        assert len(contract["rules"]) == 6
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), (("en", "e"), ("fr", "f")))
def test_t2_schedule55_all_candidates_render_bilingually(tmp_path, language, suffix):
    schedule = ROOT / f"data/sources/t2-schedules/t2sch55-fill-19{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch55-{language}-appearance.sqlite"
    ingest_pdf(schedule, manifest, database)
    contract = describe_form(database, "T2SCH55", language, EDITION)
    fields = contract["semantic_fields"]
    assert len(fields) == 15
    assert contract["artifacts"][0]["coverage"]["semantic_coverage_status"] == "complete"
    values = _candidate_values(fields)
    output = tmp_path / f"t2sch55-{language}-all-values.pdf"
    filled = fill_form(schedule, values, output, database, "T2SCH55", EDITION, language)
    assert filled["readback"] == values

    expectations = []
    for field in fields:
        assert field["pdf_field_name_candidate"]
        assert len(field["widgets"]) == 1
        expectations.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": (
                values[field["field_id"]].replace("-", "")
                if field.get("value_type") == "date"
                and field.get("format_picture") == "text{99999999}"
                else values[field["field_id"]]
            ),
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expectations.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch55-{language}-appearance.json"
    expected_path.write_text(json.dumps(expectations, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output),
            "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "19e"), ("fr", "19f")])
def test_t2_schedule55_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch55-fill-{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch55-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH55", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 15 and all(field["description"] for field in fields)
    assert all(field["access"] != "readOnly" and len(field["widgets"]) == 1 for field in fields)
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 15
    assert coverage["unclassified_widgets"] == coverage["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", schedule, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 15 and blank["issues"] == []
    assert len(blank["excluded_controls"]) == 3
    assert {control["reason"] for control in blank["excluded_controls"]} == {
        "action_button_not_tax_data", "warning_button_not_tax_data",
    }
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    values = _candidate_values(fields)
    value_path = tmp_path / f"t2sch55-values-{language}.json"
    value_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch55-filled-{language}.pdf"
    filled_run = cli("fill", "--template", schedule, "--values", value_path, "--output", output,
                     "--form", "T2SCH55", "--edition", EDITION, "--language", language,
                     "--database", database)
    assert filled_run.returncode == 0, filled_run.stderr
    filled = json.loads(filled_run.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    populated_run = cli("read", "--pdf", output, "--database", database)
    assert populated_run.returncode == 0, populated_run.stderr
    populated = json.loads(populated_run.stdout)
    validator.validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["semantic_field_count", "excluded_xfa_paths"])
def test_t2_schedule55_capability_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch55-fill-19e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "semantic_field_count":
        manifest["capability_scope"][invalid_scope] -= 1
        error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"][invalid_scope] = manifest["capability_scope"][invalid_scope][:-1]
        error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"t2sch55-drift-{invalid_scope}.sqlite")
