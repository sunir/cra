"""Bilingual ON(S2) normalization and sourced ON428 package transfer."""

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
def test_ontario_schedule2_roundtrips_and_transfers_to_on428(tmp_path, language, suffix):
    database = tmp_path / f"ontario-s2-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    schedule_pdf, schedule_manifest, result = _ingest(database, f"5006-s2-fill-25{suffix}")
    on428_pdf, on428_manifest, _ = _ingest(database, f"5006-c-fill-25{suffix}")

    assert schedule_manifest["edition"] == "5006-S2-2025-Ontario"
    assert (
        result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]
    ) == (1, 30, 15, 17)
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "5006-S2", language, schedule_manifest["edition"])
    assert contract["localization"]["title"] == schedule_manifest["title"]
    assert contract["localization"]["purpose"] == schedule_manifest["purpose"]
    assert contract["localization"]["landing_url"] == schedule_manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 14

    by_line = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
    }
    line_4 = by_line["4"]
    line_11 = by_line["11"]
    assert line_4["value_type"] == line_11["value_type"] == "decimal"
    assert line_4["binding_status"] == line_11["binding_status"] == "candidate_acroform_only"
    assert line_4["widgets"] and line_11["widgets"]
    assert (
        "Add lines 1 to 3" in line_4["description"]
        if language == "en"
        else "Additionnez les lignes 1 à 3" in line_4["description"]
    )
    assert "58640" in line_11["description"]

    line_11_writes = [
        reference
        for artifact in contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_identifier"] == "11"
        and reference["target_form_id"] == "5006-C"
        and reference["target_identifier"] == "58640"
        and reference["relationship"] == "writes_to"
    ]
    assert len(line_11_writes) == 1
    line_11_rules = [
        rule for rule in contract["rules"]
        if any(target["field_id"] == line_11["field_id"] for target in rule["field_targets"])
    ]
    assert any(rule["rule_kind"] == "calculation_instruction" for rule in line_11_rules)
    assert any(
        rule["rule_kind"] == "zero_floor_instruction"
        and rule["logic_status"] == "written_only"
        for rule in line_11_rules
    )
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 14
    assert coverage["unmapped_widgets"] == 1
    assert coverage["unclassified_widgets"] == coverage["unclassified_pdf_fields"] == 0
    assert coverage["unclassified_xfa_fields"] == 0
    assert coverage["unresolved_xfa_fields"] == 3

    blank = read_form(
        schedule_pdf, database, "5006-S2", schedule_manifest["edition"], language,
        [line_4["field_id"], line_11["field_id"]],
    )
    assert [field["value_status"] for field in blank["fields"]] == ["blank", "blank"]
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    completed_source = tmp_path / f"completed-s2-source-{language}.pdf"
    fill_form(
        schedule_pdf, {line_11["field_id"]: "250.00"}, completed_source, database,
        "5006-S2", schedule_manifest["edition"], language,
    )
    source_readback = read_form(
        completed_source, database, "5006-S2", schedule_manifest["edition"], language,
        [line_11["field_id"]],
    )
    assert source_readback["fields"][0]["value"] == "250.00"

    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    return_line_10100 = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "10100"
    )
    on428_contract = describe_form(database, "5006-C", language, on428_manifest["edition"])
    on428_line_12 = next(
        field for field in on428_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "12"
    )
    on428_transfer_target = next(
        field for field in on428_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "58640"
    )

    return_output = tmp_path / f"return-{language}.pdf"
    on428_output = tmp_path / f"on428-{language}.pdf"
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
            "document_id": "completed-ontario-s2",
            "form_id": "5006-S2",
            "edition_id": schedule_manifest["edition"],
            "language": language,
            "template": str(completed_source),
            "field_ids": [line_11["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-ontario-s2",
            "source_field_id": line_11["field_id"],
            "target_form_id": "5006-C",
            "target_field_id": on428_transfer_target["field_id"],
        }],
        "schedule_outputs": [{
            "form_id": "5006-C",
            "edition_id": on428_manifest["edition"],
            "artifact_sha256": on428_manifest["sha256"],
            "language": language,
            "template": str(on428_pdf),
            "output": str(on428_output),
            "values": {on428_line_12["field_id"]: "123.45"},
        }],
    })

    assert [(document["form_id"], document["role"]) for document in report["generated_documents"]] == [
        ("5006-R", "return"), ("5006-C", "schedule"),
    ]
    assert report["source_documents"][0]["readback"] == {line_11["field_id"]: "250.00"}
    assert report["transfers"][0]["value"] == "250.00"
    assert report["transfers"][0]["status"] == "copied"
    assert report["generated_documents"][1]["readback"] == {
        on428_line_12["field_id"]: "123.45",
        on428_transfer_target["field_id"]: "250.00",
    }
    assert all(document["status"] == "written_with_readback" for document in report["generated_documents"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_schedule2_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = SOURCES / f"5006-s2-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"ontario-s2-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5006-S2", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 14
    assert all(field["value_type"] == "decimal" and field["widgets"] for field in fields)
    assert all(field["description"] for field in fields)
    for field in fields:
        for widget in field["widgets"]:
            assert widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
            assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 14
    assert counts["unmapped_widgets"] == 1
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unclassified_xfa_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 3
    line9 = [field for field in fields
             if field["identifier_kind"] == "line" and field["printed_identifier"] == "9"]
    assert [field["occurrence"] for field in line9] == [0, 1]
    assert any(field["identifier_kind"] == "field_key"
               and field["printed_identifier"] == "line_5_amount_from_on428_line8" for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 14
    assert blank["issues"] == []
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert {item["reason"] for item in blank["excluded_controls"]} == {
        "action_button_not_tax_data", "page_metadata_not_tax_data",
    }

    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    values_path = tmp_path / f"ontario-s2-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"ontario-s2-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "5006-S2", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    result = json.loads(filled.stdout)
    assert result["status"] == "written_with_readback"
    assert len(result["written"]) == 14
    assert result["readback"] == values

    readback_process = cli("read", "--pdf", output, "--database", database)
    assert readback_process.returncode == 0, readback_process.stderr
    populated = json.loads(readback_process.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_ontario_schedule2_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5006-s2-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "ontario-s2-drift.sqlite")
