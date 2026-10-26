"""Bilingual T1 Schedule 6 acquisition and package write/readback slice."""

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
EDITION = "5000-S6-2025-Ontario"
EXPECTED_LINES = {
    "6", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23",
    "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36",
    "37", "38", "39", "38100", "38101", "38102", "38103", "38104", "38105", "38120",
    "38121", "38122", "40", "41", "42", "43", "46", "48", "49",
}
READ_ONLY_LINES = {"17", "19", "26", "30", "32"}
EXPECTED_CHART_CELLS = {
    f"{line}.{column}"
    for line in (1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12)
    for column in (1, 2)
}


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


def _synthetic_value(field):
    if field["value_type"] == "enum":
        return field["options"][0]["option_value"]
    return "12.5" if field["value_type"] == "percentage" else "1234.56"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule6_all_writable_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s6-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s6", suffix)
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert result["page_count"] == 5
    assert result["widget_count"] == 82
    assert result["xfa_field_count"] == 88
    assert result["field_count"] == (185 if language == "en" else 186)
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S6"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert all(source["source_sha256"] == page["seed"]["sha256"]
               for source in manifest["localization_sources"])
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S6", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert len(contract["semantic_fields"]) == len(EXPECTED_LINES) + len(EXPECTED_CHART_CELLS) + 2
    line_fields = [field for field in contract["semantic_fields"] if field["identifier_kind"] == "line"]
    chart_fields = [field for field in contract["semantic_fields"] if field["identifier_kind"] == "line_column"]
    yes_no_fields = [field for field in line_fields if field["value_type"] == "enum"]
    assert {field["printed_identifier"] for field in line_fields} == EXPECTED_LINES
    assert {field["printed_identifier"] for field in chart_fields} == EXPECTED_CHART_CELLS
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 74
    assert coverage["unmapped_widgets"] == 8
    assert all(field["description"] for field in contract["semantic_fields"])

    fields = {
        (field["identifier_kind"], field["printed_identifier"], field["occurrence"]): field
        for field in contract["semantic_fields"]
    }
    assert all(field["binding_status"] == "candidate_acroform_only" for field in fields.values())
    assert all(len(field["widgets"]) == (2 if field["value_type"] == "enum" else 1)
               for field in fields.values())
    assert {field["printed_identifier"] for field in yes_no_fields} == {
        "38100", "38101", "38102", "38103", "38104", "38105",
    }
    assert all(field["pdf_match_status"] == "verified_checkbox_group" for field in yes_no_fields)
    assert all([option["option_value"] for option in field["options"]] == ["yes", "no"]
               and [option["mapping_status"] for option in field["options"]]
               == ["verified_repeated_checkbox_enum"] * 2 for field in yes_no_fields)
    assert {field["printed_identifier"] for field in fields.values() if field["access"] == "readOnly"} == READ_ONLY_LINES
    assert sum(field["value_type"] == "percentage" for field in fields.values()) == 4
    step_amounts = [field for field in line_fields if field["printed_identifier"] in {"27", "39"}]
    assert {(field["printed_identifier"], field["occurrence"]) for field in step_amounts} == {
        ("27", 0), ("27", 1), ("39", 0), ("39", 1),
    }
    assert all(field["value_type"] == "decimal" and field["binding_status"] == "candidate_acroform_only"
               and field["pdf_match_status"] == "unique_exact_path" for field in step_amounts)
    assert all(
        widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
        and widget["canonical_x1"] > widget["canonical_x0"]
        and widget["canonical_y1"] > widget["canonical_y0"]
        for field in fields.values() for widget in field["widgets"]
    )
    assert all(field["value_type"] == "decimal" for field in chart_fields)
    assert all(field["binding_status"] == "candidate_acroform_only" for field in chart_fields)
    assert all(len(field["widgets"]) == 1 for field in chart_fields)
    assert all(
        (f"Column {field['printed_identifier'].split('.')[1]}" in field["description"]
         or f"Colonne {field['printed_identifier'].split('.')[1]}" in field["description"])
        for field in chart_fields
    )

    writable = [field for field in fields.values() if field["access"] != "readOnly"]
    values = {field["field_id"]: _synthetic_value(field) for field in writable}
    for field in yes_no_fields:
        if int(field["printed_identifier"]) % 2:
            values[field["field_id"]] = "no"
    assert len(writable) == 63
    blank = read_form(schedule, database, "5000-S6", EDITION, language, list(values))
    assert len(blank["fields"]) == len(values)
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["evidence"] for field in blank["fields"])

    return_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "10100"
    )
    return_output = tmp_path / f"t1-s6-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-s6-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_field["field_id"]: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S6", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [item["form_id"] for item in generated] == ["5006-R", "5000-S6"]
    assert generated[1]["readback"] == values
    assert generated[1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S6", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        sha256 = manifest["sha256"]
        unbound_widgets = [row[0] for row in db.execute(
            "SELECT w.field_name FROM widgets w WHERE w.sha256=? AND NOT EXISTS ("
            "SELECT 1 FROM field_binding_widgets b WHERE b.sha256=w.sha256 "
            "AND b.widget_index=w.widget_index) ORDER BY w.widget_index", (sha256,),
        )]
        assert len(unbound_widgets) == 8
        assert all(any(token in name.casefold() for token in ("cleardata", "footnote", "note_de_bas"))
                   for name in unbound_widgets)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule6_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Exercise read/fill/readback for every Schedule 6 semantic field."""
    pdf = SOURCES / f"5000-s6-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s6-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5000-S6", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 68
    writable = [field for field in fields if field["access"] != "readOnly"]
    readonly = [field for field in fields if field["access"] == "readOnly"]
    assert len(writable) == 63 and len(readonly) == 5
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 74
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    from jsonschema import Draft202012Validator
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 68 and blank["issues"] == []

    values = {field["field_id"]: _synthetic_value(field) for field in writable}
    values_path = tmp_path / f"t1-s6-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t1-s6-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S6", "--edition", EDITION, "--language", language,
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
    assert all(observed[field["field_id"]] == initial[field["field_id"]]
               for field in readonly)

    readonly_value = {readonly[0]["field_id"]: "100"}
    rejected_values = tmp_path / f"t1-s6-readonly-{language}.json"
    rejected_values.write_text(json.dumps(readonly_value), encoding="utf-8")
    rejected_output = tmp_path / f"t1-s6-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_values,
                   "--output", rejected_output, "--form", "5000-S6", "--edition", EDITION,
                   "--language", language, "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule6_scope_rejects_manifest_drift(tmp_path, language, suffix):
    pdf = SOURCES / f"5000-s6-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["unresolved_xfa_field_count"] += 1
    with pytest.raises(ValueError, match="unresolved_xfa_field_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"t1-s6-bad-scope-{language}.sqlite")
