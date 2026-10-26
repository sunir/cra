"""Bilingual T1 Schedule 11 acquisition and package roundtrip."""

import hashlib
import json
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
EDITION = "5000-S11-2025-Ontario"
EXPECTED_IDENTIFIERS = {
    "1", "2", "3", "4", "5", "6", "8", "9", "10", "11", "12", "13", "14", "15",
    "16", "17", "18", "19", "20", "21", "22", "23", "25", "76", "32000", "32001",
    "32005", "32010", "32020", "32700",
}


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


def _values(fields):
    return {
        field["field_id"]: (True if field["value_type"] == "boolean" else "1234.56")
        for field in fields
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule11_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s11-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s11", suffix)
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (2, 34, 33)
    assert result["field_count"] == (72 if language == "en" else 71)
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S11"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert all(source["source_sha256"] == page["seed"]["sha256"]
               for source in manifest["localization_sources"])
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S11", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = contract["semantic_fields"]
    assert {field["printed_identifier"] for field in fields} == EXPECTED_IDENTIFIERS
    line14 = [field for field in fields if field["printed_identifier"] == "14"]
    assert sorted(field["occurrence"] for field in line14) == [0, 1]
    assert len(fields) == 31
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert all(field["description"] for field in fields)
    assert next(field for field in fields if field["printed_identifier"] == "32005")["value_type"] == "boolean"
    assert sum(field["value_type"] == "decimal" for field in fields) == 30
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"}
               for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 31
    assert coverage["unmapped_widgets"] == 3
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unresolved_xfa_fields"] == 2

    values = _values(fields)
    blank = read_form(schedule, database, "5000-S11", EDITION, language, list(values))
    initial = {field["field_id"]: field for field in blank["fields"]}
    assert len(initial) == len(values)
    boolean = next(field for field in fields if field["printed_identifier"] == "32005")
    assert initial[boolean["field_id"]]["value"] is False
    assert initial[boolean["field_id"]]["value_status"] == "present"
    assert all(initial[field["field_id"]]["value_status"] == "blank"
               for field in fields if field["printed_identifier"] != "32005")
    assert all(field["evidence"] for field in initial.values())

    return_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "10100"
    )
    return_output = tmp_path / f"t1-s11-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-s11-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field["field_id"]: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S11", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [item["form_id"] for item in generated] == ["5006-R", "5000-S11"]
    assert generated[1]["readback"] == values
    assert generated[1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S11", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t1_schedule11_semantic_ids_align_across_languages(tmp_path):
    database = tmp_path / "t1-s11-bilingual.sqlite"
    field_ids = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        _, manifest, _ = _ingest(database, "5000-s11", suffix)
        contract = describe_form(database, "5000-S11", language, manifest["edition"])
        field_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
    assert field_ids["en"] == field_ids["fr"]
    assert len(field_ids["en"]) == 31
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule11_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Exercise every Schedule 11 field through public CLI read and fill."""
    from jsonschema import Draft202012Validator

    manifest_path = SOURCES / f"5000-s11-fill-25{suffix}.manifest.json"
    pdf = SOURCES / f"5000-s11-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"s11-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]

    described = cli("describe", "--form", "5000-S11", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 31
    assert all(field["access"] != "readOnly" for field in fields)

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 31
    assert {item["reason"] for item in blank_report["excluded_controls"]} == {
        "action_button_not_tax_data",
        "informational_note_button_not_tax_data" if language == "en" else "warning_button_not_tax_data",
    }
    boolean = next(field for field in blank_report["fields"] if field["value_type"] == "boolean")
    assert boolean["value"] is False and boolean["value_status"] == "present"
    assert all(field["value_status"] == "blank" for field in blank_report["fields"]
               if field["value_type"] != "boolean")

    values = _values(fields)
    values_path = tmp_path / f"s11-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s11-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S11", "--edition", EDITION, "--language", language,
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
    assert {field["field_id"]: field["value"] for field in read_report["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t1_schedule11_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5000-s11-fill-25e.pdf"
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
