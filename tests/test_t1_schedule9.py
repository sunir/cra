"""Bilingual T1 Schedule 9 discovery, package fill, and rendering slice."""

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
from cra_forms.runtime import _normalize_decimal, fill_form, read_form


ROOT = Path(__file__).parents[1]
RETURN_EDITION = "5006-R-2025-Ontario"
SCHEDULE_EDITION = "5000-S9-2025-Ontario"


def test_localized_decimal_comparison_ignores_grouping_and_trailing_zeroes():
    assert _normalize_decimal("253,414.00", "en") == _normalize_decimal("253414", "en")
    assert _normalize_decimal("253\u00a0414,00", "fr") == _normalize_decimal("253414", "fr")
    assert _normalize_decimal("253,414.00", "en") != _normalize_decimal("253,415.00", "en")


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    schedule = ROOT / f"data/sources/t1-ontario/5000-s9-fill-25{suffix}.pdf"
    schedule_manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t1 = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    t1_manifest = json.loads(t1.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    return schedule, schedule_manifest, t1, t1_manifest, crawl


def _values(fields):
    return {
        field["field_id"]: (
            f"Class {index + 1}" if field["value_type"] == "text"
            else "0.00" if index % 2 == 0 else "1234.56"
        )
        for index, field in enumerate(fields)
    }


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_schedule9_all_writable_candidates_roundtrip_in_package(tmp_path, language):
    database = tmp_path / f"t1-s9-{language}.sqlite"
    schedule, manifest, t1, t1_manifest, crawl = _fixtures(language)
    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == SCHEDULE_EDITION
    crawl_page = next(
        page["discovery"] for page in crawl["pages"]
        if page["discovery"].get("seed", {}).get("form_id") == "5000-S9"
    )
    assert manifest["landing_url"] == crawl_page["seed"]["url"]
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in crawl_page["resources"]
    )
    assert manifest["localization_sources"][0]["source_sha256"] == crawl_page["seed"]["sha256"]
    ingest_pdf(t1, t1_manifest, database)
    result = ingest_pdf(schedule, manifest, database)
    assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (2, 42, 45)
    assert result["field_count"] == (89 if language == "en" else 91)
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "5000-S9", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 40
    assert sum(field["value_type"] == "decimal" for field in contract["semantic_fields"]) == 39
    assert sum(field["value_type"] == "text" for field in contract["semantic_fields"]) == 1
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert contract["artifacts"][0]["coverage"]["counts"]["unmapped_widgets"] == 2
    assert contract["artifacts"][0]["coverage"]["counts"]["unresolved_xfa_fields"] == 5
    calculated = next(
        field for field in contract["semantic_fields"] if field["printed_identifier"] == "18"
    )
    assert calculated["access"] == "readOnly"
    assert calculated["binding_status"] in {"candidate", "candidate_acroform_only"}
    assert len(calculated["widgets"]) == 1
    baseline_threshold = read_form(
        schedule, database, "5000-S9", manifest["edition"], language, [calculated["field_id"]]
    )["fields"][0]
    assert baseline_threshold["value_status"] == "present"
    if language == "en":
        assert baseline_threshold["value"] == "253414"
        assert baseline_threshold["raw_value"]["xfa"] == "253414"
        assert baseline_threshold["raw_value"]["pdf"]
    else:
        assert baseline_threshold["value"] == " 253\u00a0414,00"
    fields = [field for field in contract["semantic_fields"] if field["access"] != "readOnly"]
    assert len(fields) == 39
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"} for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    chart_fields = {
        (field["printed_identifier"], field["occurrence"]): field
        for field in contract["semantic_fields"]
        if field["printed_identifier"] in {"1", "2", "3", "5"}
    }
    assert {key for key in chart_fields if key[0] in {"1", "2", "3", "5"}} >= {
        ("1", 0), ("1", 1), ("1", 2), ("2", 0), ("2", 1),
        ("3", 0), ("3", 1), ("5", 0), ("5", 1),
    }
    class_field = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key" and field["printed_identifier"] == "class_of_property"
    )
    assert class_field["value_type"] == "text"
    assert class_field["source_template_path"]
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in contract["semantic_fields"] for widget in field["widgets"]
    )
    by_line = {field["printed_identifier"]: field for field in contract["semantic_fields"]}
    assert ("Line 20. Amount F multiplied by 33%." if language == "en" else "Ligne 20. Montant F multiplié par 33 %.") in by_line["20"]["description"]
    assert ("Enter this amount on line 34900" if language == "en" else "Inscrivez ce montant à la ligne 34900") in by_line["23"]["description"]

    with sqlite3.connect(database) as db:
        rule_rows = db.execute(
            "SELECT s.printed_identifier, r.rule_kind, r.logic_status, l.language, "
            "l.rule_text, rt.relationship FROM rule_field_targets rt "
            "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
            "LEFT JOIN semantic_fields s ON s.field_id=rt.field_id WHERE rt.target_sha256=?",
            (manifest["sha256"],),
        ).fetchall()
    assert len(rule_rows) == 23
    assert all(row[2] == "written_only" and row[3] == language for row in rule_rows)
    assert all(row[4] and row[5] == "applies_to_field" for row in rule_rows)
    zero_floor_lines = {row[0] for row in rule_rows if row[1] == "zero_floor_instruction"}
    assert zero_floor_lines == {"16", "19"}

    values = _values(fields)
    blank = read_form(schedule, database, "5000-S9", manifest["edition"], language, [fields[0]["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["evidence"]

    return_field = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
    schedule_output = tmp_path / f"t1-s9-{language}-filled.pdf"
    return_output = tmp_path / f"t1-{language}-with-s9.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S9", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("5006-R", "return"), ("5000-S9", "schedule"),
    ]
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    assert report["generated_documents"][1]["readback"] == values
    readback = read_form(schedule_output, database, "5000-S9", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])

    rejected_output = tmp_path / f"t1-s9-{language}-threshold-overwrite.pdf"
    with pytest.raises(ValueError, match="read-only"):
        fill_form(
            schedule, {calculated["field_id"]: "100000"}, rejected_output, database,
            "5000-S9", manifest["edition"], language,
        )
    assert not rejected_output.exists()

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_schedule9_all_writable_values_render_bilingually(tmp_path, language):
    schedule, manifest, _, _, _ = _fixtures(language)
    database = tmp_path / f"t1-s9-render-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    contract = describe_form(database, "5000-S9", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["access"] != "readOnly"]
    values = _values(fields)
    output = tmp_path / f"t1-s9-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "5000-S9", manifest["edition"], language)
    assert filled["readback"] == values

    expected_fields = []
    for field in fields:
        assert field["pdf_field_name_candidate"]
        assert field["widgets"]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s9-expectations-{language}.json"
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
    assert rendered["checked_field_count"] == 39
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_schedule9_complete_scoped_contract_through_cli(tmp_path, language):
    """Read all Schedule 9 fields and fill the 39 inputs through the CLI."""
    from jsonschema import Draft202012Validator

    schedule, manifest, _, _, _ = _fixtures(language)
    manifest_path = schedule.with_suffix(".manifest.json")
    database = tmp_path / f"t1-s9-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5000-S9", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 40
    writable = [field for field in fields if field["access"] != "readOnly"]
    readonly = [field for field in fields if field["access"] == "readOnly"]
    assert len(writable) == 39 and len(readonly) == 1
    assert readonly[0]["printed_identifier"] == "18"

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 40
    assert blank_report["issues"] == []

    values = _values(writable)
    values_path = tmp_path / f"s9-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"s9-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "5000-S9", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["status"] == "complete_for_selected_fields"
    assert read_report["issues"] == []
    observed = {field["field_id"]: field["value"] for field in read_report["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    blank_values = {field["field_id"]: field["value"] for field in blank_report["fields"]}
    assert observed[readonly[0]["field_id"]] == blank_values[readonly[0]["field_id"]]

    rejected_values = {readonly[0]["field_id"]: "100000"}
    rejected_path = tmp_path / f"s9-readonly-{language}.json"
    rejected_path.write_text(json.dumps(rejected_values), encoding="utf-8")
    rejected_output = tmp_path / f"s9-readonly-{language}.pdf"
    rejected = cli("fill", "--template", schedule, "--values", rejected_path,
                   "--output", rejected_output, "--form", "5000-S9",
                   "--edition", manifest["edition"], "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t1_schedule9_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule, manifest, _, _, _ = _fixtures("en")
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"s9-bad-scope-{invalid_scope}.sqlite")
