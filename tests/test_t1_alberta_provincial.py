"""Bilingual read/fill pipeline for Alberta's 2025 provincial return."""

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
def test_alberta_provincial_return_complete_candidate_slice_through_cli(
    tmp_path, language, suffix,
):
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-ab-crawl-{language}.json")
        .read_text(encoding="utf-8")
    )
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"]["seed"].get("form_id") == "5009-C"
    )
    manifest_path = ROOT / f"data/sources/t1-alberta/5009-c-fill-25{suffix}.manifest.json"
    pdf = manifest_path.with_name(
        manifest_path.name.removesuffix(".manifest.json") + ".pdf"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_url = next(
        resource["url"] for resource in page["resources"]
        if resource["resource_kind"] == "fillable_pdf_candidate"
    )
    expected_manifest = manifest_from_discovery_page(
        page, "schedule", "5009-C-2025-Alberta", pdf_url,
    )
    expected_manifest["sha256"] = manifest["sha256"]
    assert {key: value for key, value in manifest.items() if key != "capability_scope"} == expected_manifest
    assert manifest["role"] == "schedule"
    assert manifest["title"] == page["page_metadata"]["title_candidate"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]

    database = tmp_path / f"5009-c-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli(
        "ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database,
    )
    assert ingest.returncode == 0, ingest.stderr
    ingest_result = json.loads(ingest.stdout)
    assert ingest_result["sha256"] == manifest["sha256"]
    assert ingest_result["read_ready"] is True
    assert ingest_result["fill_ready"] is True
    with sqlite3.connect(database) as db:
        drifted = dict(manifest)
        drifted["capability_scope"] = dict(manifest["capability_scope"])
        drifted["capability_scope"]["semantic_field_count"] -= 1
        with pytest.raises(ValueError, match="semantic_field_count mismatch"):
            _validate_declared_capability_scope(db, drifted, manifest["sha256"])

    described = cli(
        "describe", "--form", "5009-C", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 113
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_xfa_fields"] == 0
    assert coverage["unclassified_pdf_fields"] == 0
    fields = contract["semantic_fields"]
    assert len(fields) == 113
    assert all(field["description"] and field["widgets"] for field in fields)
    assert all(
        widget["canonical_x1"] > widget["canonical_x0"]
        for field in fields for widget in field["widgets"]
    )
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 22
    assert len(writable) == 91
    chart_fields = [
        field for field in fields
        if field["method_version"] == "t1-alberta-on428-tax-chart-exact-path-v1"
    ]
    assert len(chart_fields) == 42
    assert len({field["field_id"] for field in chart_fields}) == 42
    assert all(
        field["source_template_path"].startswith(("form1.Page1.Chart1.", "form1.Page1.Chart2."))
        for field in chart_fields
    )
    fixed_fields = [
        field for field in fields
        if field["method_version"] == "t1-alberta-on428-fixed-exact-path-v1"
    ]
    assert len(fixed_fields) == 8
    rules = contract["rules"]
    assert rules
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    rules_by_path = {rule["source_template_path"]: rule for rule in rules}
    donation_parent = "Donation-Gift" if language == "en" else "Donations"
    donation_rule = rules_by_path[f"form1.Page2.{donation_parent}.Line55.Amount2"]
    assert "60%" in donation_rule["rule_text"] or "60 %" in donation_rule["rule_text"]
    line32_rule = rules_by_path["form1.Page2.Line32.Amount1"]
    assert ("Add lines 27 to 31" if language == "en" else "Additionnez les lignes 27 à 31") \
        in line32_rule["rule_text"]
    line67_rule = rules_by_path["form1.Page3.PartC.Line67.Amount1"]
    assert "T691" in line67_rule["rule_text"]

    field_args = [arg for field in fields for arg in ("--field", field["field_id"])]
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database, *field_args)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_result)
    assert blank_result["status"] == "complete_for_selected_fields"
    assert {field["field_id"] for field in blank_result["fields"]} == {
        field["field_id"] for field in fields
    }

    values = {
        field["field_id"]: ("12.34" if field["value_type"] == "percentage" else "123.45")
        for field in writable
    }
    values_path = tmp_path / f"5009-c-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"5009-c-filled-{language}.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "5009-C", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert fill_result["readback"] == values

    populated = cli("read", "--pdf", output_pdf, "--database", database, *field_args)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(read_schema).validate(populated_result)
    populated_by_id = {field["field_id"]: field for field in populated_result["fields"]}
    assert all(populated_by_id[field_id]["value"] == value for field_id, value in values.items())
    assert all(
        populated_by_id[field["field_id"]]["value"]
        == {row["field_id"]: row["value"] for row in blank_result["fields"]}[field["field_id"]]
        for field in readonly
    )

    rejected_values = tmp_path / f"5009-c-readonly-{language}.json"
    rejected_values.write_text(
        json.dumps({field["field_id"]: "1.00" for field in readonly}), encoding="utf-8"
    )
    rejected_pdf = tmp_path / f"5009-c-readonly-rejected-{language}.pdf"
    rejected = cli(
        "fill", "--template", pdf, "--values", rejected_values, "--output", rejected_pdf,
        "--form", "5009-C", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert "read-only" in rejected.stderr.casefold()
    assert not rejected_pdf.exists()
