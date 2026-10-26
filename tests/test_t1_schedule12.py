"""Bilingual T1 Schedule 12 acquisition and bounded package roundtrip."""

import hashlib
import json
import re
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
SOURCES = ROOT / "data/sources/t1-ontario"
EDITION = "5000-S12-2025-Ontario"
EXPECTED_IDENTIFIERS = {"1", "2", "3", "4", "5", "6", "7", "9", "10", "45354"}
READ_ONLY_IDENTIFIERS = {"4", "9"}


def _values(fields):
    values = {}
    for field in fields:
        path = field["source_template_path"]
        match = re.search(r"Table1\.Row(\d+)\.Cell(\d+)", path or "")
        if match:
            row, column = map(int, match.groups())
            value = {
                1: f"2025-01-{row:02d}",
                2: f"Vendor {row}",
                3: f"GST/HST {row:02d}",
                4: f"Renovation materials {row}",
                5: f"{row}.25",
            }[column]
        else:
            value = "1234.56"
        values[field["field_id"]] = value
    return values


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule12_writable_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s12-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s12", suffix)
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (3, 88, 92)
    assert result["field_count"] == 137
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S12"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert all(source["source_sha256"] == page["seed"]["sha256"]
               for source in manifest["localization_sources"])
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S12", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
    }
    assert len(contract["semantic_fields"]) == 85
    assert set(fields) == EXPECTED_IDENTIFIERS
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert all(field["identifier_kind"] == "line" for field in fields.values())
    assert all(field["description"] for field in fields.values())
    assert fields["4"]["value_type"] == "decimal"
    assert fields["9"]["value_type"] == "percentage"
    assert {line for line, field in fields.items() if field["access"] == "readOnly"} == READ_ONLY_IDENTIFIERS
    expected_acroform_paths = {
        f"form1.Page3.{'step1_sf' if language == 'en' else 'etape1_sf'}.Table1.Row{row}.Cell5"
        f"{'_sf.Amount' if language == 'en' or row != 14 else '.Amount'}"
        for row in range(1, 16)
    }
    acroform_fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] == "candidate_acroform_only"
    ]
    assert {field["source_template_path"] for field in acroform_fields
            if "Table1" in field["source_template_path"]} == expected_acroform_paths
    assert len(acroform_fields) == 16 if language == "en" else len(acroform_fields) == 15
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"}
               for field in fields.values())
    assert all(len(field["widgets"]) == 1 for field in fields.values())
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["unmapped_widgets"] == 3
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unresolved_xfa_fields"] == 7

    writable = [
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] not in READ_ONLY_IDENTIFIERS
        or field["identifier_kind"] != "line"
    ]
    values = _values(writable)
    blank = read_form(schedule, database, "5000-S12", EDITION, language, list(values))
    assert len(blank["fields"]) == len(values) == 83
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["evidence"] for field in blank["fields"])

    return_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "10100"
    )
    return_output = tmp_path / f"t1-s12-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-s12-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field["field_id"]: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S12", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [item["form_id"] for item in generated] == ["5006-R", "5000-S12"]
    assert generated[1]["readback"] == values
    assert generated[1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S12", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule12_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Exercise all Schedule 12 fields and protected outputs through the CLI."""
    from jsonschema import Draft202012Validator

    manifest_path = SOURCES / f"5000-s12-fill-25{suffix}.manifest.json"
    pdf = SOURCES / f"5000-s12-fill-25{suffix}.pdf"
    database = tmp_path / f"s12-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]

    described = cli("describe", "--form", "5000-S12", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 85
    writable = [field for field in fields if field["access"] != "readOnly"]
    readonly = [field for field in fields if field["access"] == "readOnly"]
    assert len(writable) == 83 and len(readonly) == 2

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 85
    assert blank_report["issues"] == []

    values = _values(writable)
    values_path = tmp_path / f"s12-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"s12-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S12", "--edition", EDITION, "--language", language,
                 "--database", database)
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
    assert all(observed[field["field_id"]] == blank_values[field["field_id"]]
               for field in readonly)


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t1_schedule12_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5000-s12-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(pdf, manifest, tmp_path / f"bad-scope-{invalid_scope}.sqlite")
