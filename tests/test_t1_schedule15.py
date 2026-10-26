"""Bilingual T1 Schedule 15 acquisition and package-level writable slice."""

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"
EDITION = "5000-S15-2025-Ontario"
INTERNAL_TO_PRINTED = {"68935": "1", "68940": "2", "68945": "6",
                       "68950": "18", "68955": "21", "68960": "59"}


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule15_writable_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s15-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s15", suffix)
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (4, 70, 67)
    assert result["field_count"] == 146
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S15"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert all(source["source_sha256"] == page["seed"]["sha256"]
               for source in manifest["localization_sources"])
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S15", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = contract["semantic_fields"]
    assert len(fields) == 66
    by_identifier = {field["printed_identifier"]: field for field in fields}
    for line in ("11", "12", "19", "22", "35"):
        assert sorted(
            field["occurrence"] for field in fields if field["printed_identifier"] == line
        ) == [0, 1]
    assert {field["value_type"] for field in fields} == {"decimal", "boolean"}
    assert [field["printed_identifier"] for field in fields if field["access"] == "readOnly"] == ["14", "30", "46"]
    assert all(field["description"] and field["widgets"] for field in fields)
    assert all(by_identifier[printed]["value_type"] == "decimal"
               for printed in INTERNAL_TO_PRINTED.values())
    assert all(INTERNAL_TO_PRINTED[internal] in by_identifier
               for internal in INTERNAL_TO_PRINTED)
    assert all(internal not in by_identifier for internal in INTERNAL_TO_PRINTED)
    assert by_identifier["68930"]["value_type"] == "boolean"
    assert by_identifier["68965"]["value_type"] == "boolean"
    assert all(
        widget["canonical_x1"] > widget["canonical_x0"]
        and widget["canonical_y1"] > widget["canonical_y0"]
        and widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
        for field in fields for widget in field["widgets"]
    )
    assert "20805" in by_identifier["57"]["description"]
    rules = [rule for rule in contract["rules"] if rule["language"] == language]
    assert rules and all(rule["logic_status"] == "written_only" for rule in rules)
    assert any(rule["rule_kind"] == "calculation_instruction" for rule in rules)
    formula_targets = {
        target["field_id"]
        for rule in rules if rule["rule_kind"] == "calculation_instruction"
        for target in rule["field_targets"]
    }
    for line in ("11", "12", "19", "22", "35"):
        assert f"5000-S15:{EDITION}:line:{line}:0:decimal" in formula_targets
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 66
    assert coverage["unmapped_widgets"] == 4
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unresolved_xfa_fields"] == 1

    writable = [field for field in fields if field["access"] != "readOnly"]
    values = {
        field["field_id"]: (
            field["printed_identifier"] == "68930"
            if field["value_type"] == "boolean"
            else "1234.56"
        )
        for field in writable
    }
    values[by_identifier["68965"]["field_id"]] = False
    blank = read_form(schedule, database, "5000-S15", EDITION, language, list(values))
    assert len(blank["fields"]) == len(values) == 63
    assert all(
        field["value_status"] == ("present" if field["value_type"] == "boolean" else "blank")
        for field in blank["fields"]
    )
    assert {field["printed_identifier"]: field["value"] for field in blank["fields"]
            if field["value_type"] == "boolean"} == {"68930": False, "68965": False}
    assert all(field["evidence"] for field in blank["fields"])

    return_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "20805"
    )
    return_output = tmp_path / f"t1-s15-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-s15-schedule-{language}.pdf"
    return_value = values[by_identifier["57"]["field_id"]]
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field["field_id"]: return_value},
        "schedule_outputs": [{
            "form_id": "5000-S15", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [item["form_id"] for item in generated] == ["5006-R", "5000-S15"]
    assert generated[1]["readback"] == values
    assert generated[1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S15", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t1_schedule15_semantic_ids_align_across_languages(tmp_path):
    database = tmp_path / "t1-s15-bilingual.sqlite"
    field_ids = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        _, manifest, _ = _ingest(database, "5000-s15", suffix)
        contract = describe_form(database, "5000-S15", language, manifest["edition"])
        field_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
    assert field_ids["en"] == field_ids["fr"]
    assert len(field_ids["en"]) == 66
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule15_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Exercise all Schedule 15 fields through the public ingest/read/fill CLI."""
    import subprocess
    import sys
    from jsonschema import Draft202012Validator

    manifest_path = SOURCES / f"5000-s15-fill-25{suffix}.manifest.json"
    pdf = SOURCES / f"5000-s15-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"s15-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    ingested = json.loads(ingest.stdout)
    assert ingested["read_ready"] is True and ingested["fill_ready"] is True

    described = cli("describe", "--form", "5000-S15", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 66
    writable = [field for field in fields if field["access"] != "readOnly"]
    readonly = [field for field in fields if field["access"] == "readOnly"]
    assert len(writable) == 63 and len(readonly) == 3

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 66
    assert {item["reason"] for item in blank_report["excluded_controls"]} == {
        "action_button_not_tax_data",
    }

    values = {}
    for i, field in enumerate(writable):
        if field["value_type"] == "boolean":
            value = i % 2 == 0
        elif field["value_type"] == "decimal":
            value = "0.00" if i % 2 == 0 else "1234.56"
        else:
            raise AssertionError(f"unexpected Schedule 15 type {field['value_type']!r}")
        values[field["field_id"]] = value
    values_path = tmp_path / f"s15-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"s15-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S15", "--edition", EDITION, "--language", language,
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
    assert len(read_report["fields"]) == 66
    read_values = {field["field_id"]: field["value"] for field in read_report["fields"]}
    assert {field_id: read_values[field_id] for field_id in values} == values
    blank_values = {field["field_id"]: field["value"] for field in blank_report["fields"]}
    assert all(read_values[field["field_id"]] == blank_values[field["field_id"]]
               for field in readonly)
