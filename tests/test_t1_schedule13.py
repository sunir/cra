"""Bilingual T1 Schedule 13 acquisition and bounded package roundtrip."""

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
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"
EDITION = "5000-S13-2025-Ontario"
EXPECTED_IDENTIFIERS = {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10"}


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule13_writable_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s13-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s13", suffix)
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (2, 17, 20)
    assert result["field_count"] in {33, 34}  # CRA's localized PDFs expose a different raw field count.
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S13"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert all(source["source_sha256"] == page["seed"]["sha256"]
               for source in manifest["localization_sources"])
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S13", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = contract["semantic_fields"]
    fields_by_line = {
        field["printed_identifier"]: field for field in fields
        if field["printed_identifier"] not in {"9", "10"}
    }
    assert set(fields_by_line) == EXPECTED_IDENTIFIERS - {"9", "10"}
    assert len(fields) == 12
    for line in ("9", "10"):
        assert sorted(field["occurrence"] for field in fields if field["printed_identifier"] == line) == [0, 1]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert all(field["identifier_kind"] == "line" for field in fields)
    assert all(field["value_type"] == "decimal" for field in fields)
    assert all(field["description"] and field["widgets"] for field in fields)
    assert fields_by_line["5"]["access"] == "readOnly"
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"}
               for field in fields if field["printed_identifier"] != "5")
    assert "54493" in fields_by_line["2"]["description"]
    assert "54494" in fields_by_line["3"]["description"]
    assert "54780" in fields_by_line["6"]["description"]
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 12
    assert coverage["unmapped_widgets"] == 5
    assert coverage["unresolved_xfa_fields"] == 8

    writable = [field for field in fields if field["printed_identifier"] != "5"]
    values = {field["field_id"]: "1234.56" for field in writable}
    blank = read_form(schedule, database, "5000-S13", EDITION, language, list(values))
    assert len(blank["fields"]) == len(values) == 11
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["evidence"] for field in blank["fields"])

    return_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "10100"
    )
    return_output = tmp_path / f"t1-s13-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-s13-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field["field_id"]: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S13", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [item["form_id"] for item in generated] == ["5006-R", "5000-S13"]
    assert generated[1]["readback"] == values
    assert generated[1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S13", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t1_schedule13_semantic_ids_align_across_languages(tmp_path):
    database = tmp_path / "t1-s13-bilingual.sqlite"
    field_ids = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        _, manifest, _ = _ingest(database, "5000-s13", suffix)
        contract = describe_form(database, "5000-S13", language, manifest["edition"])
        field_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
    assert field_ids["en"] == field_ids["fr"]
    assert len(field_ids["en"]) == 12
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule13_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Read all Schedule 13 fields and fill all writable values via the CLI."""
    pdf = SOURCES / f"5000-s13-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s13-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5000-S13", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 12
    writable = [field for field in fields if field["access"] != "readOnly"]
    readonly = [field for field in fields if field["access"] == "readOnly"]
    assert len(writable) == 11 and len(readonly) == 1
    assert readonly[0]["printed_identifier"] == "5"
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 12
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 12 and blank["issues"] == []

    values = {field["field_id"]: "1234.56" for field in writable}
    values_path = tmp_path / f"t1-s13-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t1-s13-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S13", "--edition", EDITION, "--language", language,
                 "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read_run = cli("read", "--pdf", output, "--database", database)
    assert read_run.returncode == 0, read_run.stderr
    populated = json.loads(read_run.stdout)
    validator.validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    observed = {field["field_id"]: field["value"] for field in populated["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    initial = {field["field_id"]: field["value"] for field in blank["fields"]}
    assert observed[readonly[0]["field_id"]] == initial[readonly[0]["field_id"]]

    rejected_values = {readonly[0]["field_id"]: "1.00"}
    rejected_path = tmp_path / f"t1-s13-readonly-{language}.json"
    rejected_path.write_text(json.dumps(rejected_values), encoding="utf-8")
    rejected_output = tmp_path / f"t1-s13-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_path,
                   "--output", rejected_output, "--form", "5000-S13", "--edition", EDITION,
                   "--language", language, "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule13_scope_rejects_manifest_drift(tmp_path, language, suffix):
    pdf = SOURCES / f"5000-s13-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["unresolved_xfa_field_count"] -= 1
    with pytest.raises(ValueError, match="unresolved_xfa_field_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"t1-s13-bad-scope-{language}.sqlite")
