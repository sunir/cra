"""Scoped bilingual read/fill coverage for Alberta Worksheet AB428 (5009-D)."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.discover import manifest_from_discovery_page
from cra_forms.ingest import _validate_declared_capability_scope

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_worksheet_scoped_slices_roundtrip_through_public_cli(
    tmp_path, language, suffix,
):
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-ab-crawl-{language}.json")
        .read_text(encoding="utf-8")
    )
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"]["seed"].get("form_id") == "5009-D"
    )
    manifest_path = ROOT / f"data/sources/t1-alberta/5009-d-fill-25{suffix}.manifest.json"
    pdf = manifest_path.with_name(
        manifest_path.name.removesuffix(".manifest.json") + ".pdf"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_url = next(
        resource["url"] for resource in page["resources"]
        if resource["resource_kind"] == "fillable_pdf_candidate"
    )
    expected_manifest = manifest_from_discovery_page(
        page, "schedule", "5009-D-2025-Alberta", pdf_url,
    )
    expected_manifest["sha256"] = manifest["sha256"]
    assert {key: value for key, value in manifest.items() if key != "capability_scope"} == expected_manifest
    assert manifest["title"] == page["page_metadata"]["title_candidate"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]

    database = tmp_path / f"5009-d-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli(
        "ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database,
    )
    assert ingested.returncode == 0, ingested.stderr
    ingest_result = json.loads(ingested.stdout)
    assert ingest_result["sha256"] == manifest["sha256"]
    assert ingest_result["read_ready"] is True and ingest_result["fill_ready"] is True
    with sqlite3.connect(database) as db:
        drifted = dict(manifest)
        drifted["capability_scope"] = dict(manifest["capability_scope"])
        drifted["capability_scope"]["semantic_field_count"] -= 1
        with pytest.raises(ValueError, match="semantic_field_count mismatch"):
            _validate_declared_capability_scope(db, drifted, manifest["sha256"])

    described = cli(
        "describe", "--form", "5009-D", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 109
    assert all(field["description"] and field["widgets"] for field in fields)
    assert all(
        widget["canonical_x1"] > widget["canonical_x0"]
        and widget["canonical_y1"] > widget["canonical_y0"]
        for field in fields for widget in field["widgets"]
    )
    worksheet_steps = {
        field["printed_identifier"]: field
        for field in fields if field["method_version"] == "t1-alberta-worksheet-58080-exact-path-v1"
    }
    assert len(worksheet_steps) == 7
    assert all(field["identifier_kind"] == "field_key" for field in worksheet_steps.values())
    dependant_cells = [
        field for field in fields
        if field["method_version"] == "t1-alberta-worksheet-dependant-tables-exact-path-v1"
    ]
    assert len(dependant_cells) == 32
    assert len({field["printed_identifier"] for field in dependant_cells}) == 32
    assert all(field["identifier_kind"] == "field_key" for field in dependant_cells)
    remaining_fields = [
        field for field in fields
        if field["method_version"] == "t1-alberta-worksheet-remaining-exact-path-v1"
    ]
    assert len(remaining_fields) == 69
    assert all(field["identifier_kind"] == "field_key" for field in remaining_fields)
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 27
    assert len(writable) == 82
    assert any(field["value_type"] == "percentage" for field in readonly)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 109
    assert counts["unclassified_widgets"] == 0
    assert counts["unclassified_xfa_fields"] == 0
    assert counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 7
    rules = contract["rules"]
    assert rules and all(rule["logic_status"] == "written_only" for rule in rules)
    rules_by_path = {rule["source_template_path"]: rule for rule in rules}
    totals = [
        field for field in dependant_cells
        if field["printed_identifier"].endswith("_total_step_6")
    ]
    assert len(totals) == 2
    assert all(field["source_template_path"] in rules_by_path for field in totals)

    field_args = [arg for field in fields for arg in ("--field", field["field_id"])]
    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database, *field_args)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_result)
    assert blank_result["status"] == "complete_for_selected_fields"
    assert {field["field_id"] for field in blank_result["fields"]} == {
        field["field_id"] for field in fields
    }

    values = {field["field_id"]: "123.45" for field in writable}
    values_path = tmp_path / f"5009-d-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"5009-d-filled-{language}.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "5009-D", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert fill_result["readback"] == values

    populated = cli("read", "--pdf", output_pdf, "--database", database, *field_args)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(schema).validate(populated_result)
    populated_by_id = {field["field_id"]: field for field in populated_result["fields"]}
    assert all(populated_by_id[field_id]["value"] == value for field_id, value in values.items())
    blank_by_id = {field["field_id"]: field for field in blank_result["fields"]}
    assert all(
        populated_by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
        for field in readonly
    )

    readonly_values_path = tmp_path / f"5009-d-readonly-{language}.json"
    readonly_values_path.write_text(
        json.dumps({field["field_id"]: "1.00" for field in readonly}), encoding="utf-8"
    )
    rejected = cli(
        "fill", "--template", pdf, "--values", readonly_values_path,
        "--output", tmp_path / f"5009-d-rejected-{language}.pdf",
        "--form", "5009-D", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert "read-only" in rejected.stderr.casefold()
