"""Bilingual T1 Schedule 7 acquisition and package roundtrip."""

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
EDITION = "5000-S7-2025-Ontario"
EXPECTED_LINES = {
    "1", "2", "3", "4", "5", "6", "9", "10", "11", "12", "13", "14", "15", "16",
    "17", "18", "19", "20", "21", "22", "23", "24500", "24600", "24620", "24640",
    "24700", "25900", "26300", "26400", "26700",
}


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


def _values(fields):
    return {
        field["field_id"]: (
            field["printed_identifier"] == "25900"
            if field["value_type"] == "boolean"
            else "1234.56"
        )
        for field in fields
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule7_all_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s7-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s7", suffix)
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (4, 36, 33)
    assert result["field_count"] == 79
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S7"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert all(source["source_sha256"] == page["seed"]["sha256"]
               for source in manifest["localization_sources"])
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S7", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = contract["semantic_fields"]
    fields_by_line = {
        field["printed_identifier"]: field for field in fields if field["printed_identifier"] != "9"
    }
    assert set(fields_by_line) == EXPECTED_LINES - {"9"}
    line9 = [field for field in fields if field["printed_identifier"] == "9"]
    assert sorted(field["occurrence"] for field in line9) == [0, 1]
    assert len(fields) == 31
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert all(field["identifier_kind"] == "line" for field in fields)
    assert all(field["description"] for field in fields)
    assert fields_by_line["25900"]["value_type"] == fields_by_line["26400"]["value_type"] == "boolean"
    assert sum(field["value_type"] == "decimal" for field in fields) == 29
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"}
               for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    assert sum(len(field["widgets"]) for field in fields) == 31
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["normalized_widgets"] == 31
    assert coverage["counts"]["unmapped_widgets"] == 5
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unresolved_xfa_fields"] == 2
    assert all(
        name.rsplit(".", 1)[-1].startswith(("ClearData", "Note", "Remarque"))
        for page in coverage["pages"] for name in page["unmapped_field_names"]
    )

    values = _values(fields)
    blank = read_form(schedule, database, "5000-S7", EDITION, language, list(values))
    assert len(blank["fields"]) == len(values)
    initial = {field["field_id"]: field for field in blank["fields"]}
    assert all(initial[field["field_id"]]["value_status"] == "blank"
               for field in fields if field["printed_identifier"] not in {"25900", "26400"})
    assert all(initial[field["field_id"]]["value"] is False
               for field in fields if field["printed_identifier"] in {"25900", "26400"})
    assert all(initial[field["field_id"]]["value_status"] == "present"
               for field in fields if field["printed_identifier"] in {"25900", "26400"})
    assert all(field["evidence"] for field in blank["fields"])

    return_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "10100"
    )
    return_output = tmp_path / f"t1-s7-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-s7-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field["field_id"]: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S7", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [item["form_id"] for item in generated] == ["5006-R", "5000-S7"]
    assert generated[1]["readback"] == values
    assert generated[1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S7", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t1_schedule7_semantic_ids_align_across_languages(tmp_path):
    database = tmp_path / "t1-s7-bilingual.sqlite"
    field_ids = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        _, manifest, _ = _ingest(database, "5000-s7", suffix)
        contract = describe_form(database, "5000-S7", language, manifest["edition"])
        field_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
    assert field_ids["en"] == field_ids["fr"]
    assert len(field_ids["en"]) == 31
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule7_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Exercise every Schedule 7 field through public CLI read and fill."""
    from jsonschema import Draft202012Validator

    manifest_path = SOURCES / f"5000-s7-fill-25{suffix}.manifest.json"
    pdf = SOURCES / f"5000-s7-fill-25{suffix}.pdf"
    database = tmp_path / f"s7-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]

    described = cli("describe", "--form", "5000-S7", "--edition", EDITION,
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
    assert len(blank_report["excluded_controls"]) == 2
    booleans = [field for field in blank_report["fields"] if field["value_type"] == "boolean"]
    assert len(booleans) == 2
    assert all(field["value"] is False and field["value_status"] == "present" for field in booleans)
    assert all(field["value_status"] == "blank" for field in blank_report["fields"]
               if field["value_type"] != "boolean")

    values = _values(fields)
    values_path = tmp_path / f"s7-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s7-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S7", "--edition", EDITION, "--language", language,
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
def test_t1_schedule7_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5000-s7-fill-25e.pdf"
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
