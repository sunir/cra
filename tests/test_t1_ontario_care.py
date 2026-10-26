"""Bilingual Ontario CARE schedule-to-ON479 package transfer."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"


def _ingest(database, stem):
    pdf = SOURCES / f"{stem}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    result = ingest_pdf(pdf, manifest, database)
    return pdf, manifest, result


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_care_credit_transfers_to_on479_and_generates_package(
    tmp_path, language, suffix,
):
    database = tmp_path / f"ontario-care-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    care_pdf, care_manifest, result = _ingest(database, f"5006-tca-fill-25{suffix}")
    on479_pdf, on479_manifest, _ = _ingest(database, f"5006-tc-fill-25{suffix}")

    assert care_manifest["edition"] == "5006-TCA-2025-Ontario"
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 39, 14, 17,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    care_contract = describe_form(database, "5006-TCA", language, care_manifest["edition"])
    assert care_contract["localization"]["title"] == care_manifest["title"]
    assert care_contract["localization"]["purpose"] == care_manifest["purpose"]
    assert care_contract["localization"]["landing_url"] == care_manifest["landing_url"]
    assert care_contract["artifacts"][0]["read_status"] == "supported"
    assert care_contract["artifacts"][0]["fill_status"] == "supported"
    assert len(care_contract["semantic_fields"]) == 12
    line_8 = next(
        field for field in care_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "8"
    )
    assert line_8["value_type"] == "decimal"
    assert line_8["binding_status"] == "candidate_acroform_only"
    assert line_8["widgets"] and line_8["widgets"][0]["x0"] < line_8["widgets"][0]["x1"]
    assert "63050" in line_8["description"]
    references = [
        reference
        for artifact in care_contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_identifier"] == "8"
        and reference["target_form_id"] == "5006-TC"
        and reference["target_identifier"] == "63050"
        and reference["relationship"] == "writes_to"
    ]
    assert len(references) == 1
    line_8_rules = [
        rule for rule in care_contract["rules"]
        if any(target["field_id"] == line_8["field_id"] for target in rule["field_targets"])
    ]
    assert any(rule["rule_kind"] == "calculation_instruction" for rule in line_8_rules)
    assert all(rule["logic_status"] == "written_only" for rule in line_8_rules)

    blank = read_form(
        care_pdf, database, "5006-TCA", care_manifest["edition"], language,
        [line_8["field_id"]],
    )
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["evidence"][0]["bbox"]
    completed_care = tmp_path / f"completed-care-{language}.pdf"
    fill_form(
        care_pdf, {line_8["field_id"]: "250.00"}, completed_care, database,
        "5006-TCA", care_manifest["edition"], language,
    )
    assert read_form(
        completed_care, database, "5006-TCA", care_manifest["edition"], language,
        [line_8["field_id"]],
    )["fields"][0]["value"] == "250.00"

    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    return_line_10100 = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "10100"
    )
    on479_contract = describe_form(database, "5006-TC", language, on479_manifest["edition"])
    on479_target = next(
        field for field in on479_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "63050"
    )
    on479_line_13 = next(
        field for field in on479_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "13"
    )

    return_output = tmp_path / f"return-{language}.pdf"
    on479_output = tmp_path / f"on479-{language}.pdf"
    discovery_crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    report = fill_package(database, {
        "form_id": "5006-R",
        "edition_id": return_manifest["edition"],
        "language": language,
        "template": str(return_pdf),
        "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": discovery_crawl,
        "values": {return_line_10100["field_id"]: "40000.00"},
        "supporting_documents": [{
            "document_id": "completed-ontario-care-schedule",
            "form_id": "5006-TCA",
            "edition_id": care_manifest["edition"],
            "language": language,
            "template": str(completed_care),
            "field_ids": [line_8["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-ontario-care-schedule",
            "source_field_id": line_8["field_id"],
            "target_form_id": "5006-TC",
            "target_field_id": on479_target["field_id"],
        }],
        "schedule_outputs": [{
            "form_id": "5006-TC",
            "edition_id": on479_manifest["edition"],
            "artifact_sha256": on479_manifest["sha256"],
            "language": language,
            "template": str(on479_pdf),
            "output": str(on479_output),
            "values": {on479_line_13["field_id"]: "75.00"},
        }],
    })

    assert [(document["form_id"], document["role"]) for document in report["generated_documents"]] == [
        ("5006-R", "return"), ("5006-TC", "schedule"),
    ]
    assert report["source_documents"][0]["readback"] == {line_8["field_id"]: "250.00"}
    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["value"] == "250.00"
    assert report["generated_documents"][0]["readback"] == {
        return_line_10100["field_id"]: "40000.00",
    }
    assert report["generated_documents"][1]["readback"] == {
        on479_line_13["field_id"]: "75.00",
        on479_target["field_id"]: "250.00",
    }
    assert all(document["status"] == "written_with_readback" for document in report["generated_documents"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_care_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = SOURCES / f"5006-tca-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"ontario-care-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5006-TCA", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 12
    assert all(field["value_type"] == "decimal" and field["description"] for field in fields)
    assert all(field["widgets"] and len(field["widgets"]) == 1 for field in fields)
    for field in fields:
        widget = field["widgets"][0]
        assert widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
        assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 12
    assert counts["unmapped_widgets"] == 2
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unclassified_xfa_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 5
    for line in ("1", "3"):
        occurrences = [field["occurrence"] for field in fields
                       if field["identifier_kind"] == "line" and field["printed_identifier"] == line]
        assert occurrences == [0, 1]
    assert all(field["pdf_match_status"] == "verified_xfa_numeric_child_alias"
               for field in fields if field["printed_identifier"] == "1")

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 12
    assert blank["issues"] == []
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert {control["reason"] for control in blank["excluded_controls"]} == {
        "action_button_not_tax_data", "page_metadata_not_tax_data",
    }

    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    values_path = tmp_path / f"ontario-care-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"ontario-care-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "5006-TCA", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    result = json.loads(filled.stdout)
    assert result["status"] == "written_with_readback"
    assert len(result["written"]) == 12
    assert result["readback"] == values
    populated_process = cli("read", "--pdf", output, "--database", database)
    assert populated_process.returncode == 0, populated_process.stderr
    populated = json.loads(populated_process.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_ontario_care_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5006-tca-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "ontario-care-drift.sqlite")


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_ontario_care_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5006-tca-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "ontario-care-drift.sqlite")
