"""Bilingual ON479 (5006-TC) output mapping to the Ontario T1 return."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.package_runtime import fill_package


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"


def _ingest(database, stem):
    pdf = SOURCES / f"{stem}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    result = ingest_pdf(pdf, manifest, database)
    return pdf, manifest, result


def _cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_credits_transfer_to_t1_line_47900(tmp_path, language, suffix):
    database = tmp_path / f"ontario-credits-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    credits_pdf, credits_manifest, result = _ingest(database, f"5006-tc-fill-25{suffix}")

    assert credits_manifest["edition"] == "5006-TC-2025-Ontario"
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 68 if language == "en" else 69, 32, 35,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "5006-TC", language, credits_manifest["edition"])
    assert contract["localization"]["title"] == credits_manifest["title"]
    assert contract["localization"]["purpose"] == credits_manifest["purpose"]
    assert contract["localization"]["landing_url"] == credits_manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 29
    drifted_manifest = dict(credits_manifest)
    drifted_manifest["capability_scope"] = dict(credits_manifest["capability_scope"])
    drifted_manifest["capability_scope"]["semantic_field_count"] -= 1
    with sqlite3.connect(database) as db, pytest.raises(ValueError, match="semantic_field_count mismatch"):
        _validate_declared_capability_scope(db, drifted_manifest, credits_manifest["sha256"])
    line_21 = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "21"
    )
    assert line_21["value_type"] == "decimal"
    assert line_21["binding_status"] == "candidate_acroform_only"
    assert line_21["widgets"] and line_21["widgets"][0]["x0"] < line_21["widgets"][0]["x1"]
    assert "47900" in line_21["description"]
    line_12_fields = sorted(
        (field for field in contract["semantic_fields"]
         if field["identifier_kind"] == "line" and field["printed_identifier"] == "12"),
        key=lambda field: field["occurrence"],
    )
    partnership = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "63265"
    )
    assert len(line_12_fields) == 2
    assert [field["value_type"] for field in line_12_fields] == ["decimal", "decimal"]
    assert partnership["value_type"] == "enum"
    assert [option["option_label"] for option in partnership["options"]] == (
        ["Yes", "No"] if language == "en" else ["Oui", "Non"]
    )
    references = [
        reference
        for artifact in contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_identifier"] == "21"
        and reference["target_form_id"] == "5006-R"
        and reference["target_identifier"] == "47900"
        and reference["relationship"] == "writes_to"
    ]
    assert len(references) == 1
    rules = [
        rule for rule in contract["rules"]
        if any(target["field_id"] == line_21["field_id"] for target in rule["field_targets"])
    ]
    assert any(rule["rule_kind"] == "calculation_instruction" for rule in rules)
    assert all(rule["logic_status"] == "written_only" for rule in rules)

    blank = _cli(
        "read", "--pdf", credits_pdf, "--database", database,
        "--form", "5006-TC", "--edition", credits_manifest["edition"],
        "--language", language, "--field", line_21["field_id"],
    )
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    assert blank_report["fields"][0]["value_status"] == "blank"
    assert blank_report["fields"][0]["evidence"][0]["bbox"]
    completed_credits = tmp_path / f"completed-credits-{language}.pdf"
    writable_fields = [
        field for field in contract["semantic_fields"]
        if field["access"] != "readOnly"
        and field["binding_status"] not in {
            "candidate_read_only_instruction", "candidate_read_only_calculated",
            "candidate_read_only_static", "candidate_shared_xfa_alias_unwritable",
        }
    ]
    credit_values = {}
    for field in writable_fields:
        if field["value_type"] in {"decimal", "percentage"}:
            value = "250.00"
        elif field["value_type"] == "text":
            value = "TEST"
        elif field["value_type"] == "enum":
            value = next(option["option_value"] for option in field["options"]
                         if not option["is_placeholder"] and not option["is_separator"])
        else:
            raise AssertionError(f"unhandled ON479 writable value type {field['value_type']!r}")
        credit_values[field["field_id"]] = value
    credit_values[line_21["field_id"]] = "250.00"
    credit_values[line_12_fields[0]["field_id"]] = "375.25"
    credit_values[line_12_fields[1]["field_id"]] = "125.50"
    credit_values[partnership["field_id"]] = "1"
    assert len(credit_values) == 26
    assert all(field["widgets"] for field in writable_fields)
    values_path = tmp_path / f"credits-values-{language}.json"
    values_path.write_text(json.dumps(credit_values), encoding="utf-8")
    filled = _cli(
        "fill", "--template", credits_pdf, "--values", values_path,
        "--output", completed_credits, "--database", database,
        "--form", "5006-TC", "--edition", credits_manifest["edition"],
        "--language", language,
    )
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == credit_values
    source_readback = _cli(
        "read", "--pdf", completed_credits, "--database", database,
        "--form", "5006-TC", "--edition", credits_manifest["edition"],
        "--language", language,
        *[argument for field_id in credit_values for argument in ("--field", field_id)],
    )
    assert source_readback.returncode == 0, source_readback.stderr
    source_report = json.loads(source_readback.stdout)
    assert {field["field_id"]: field["value"] for field in source_report["fields"]} == credit_values
    assert len(source_report["fields"]) == 26
    assert all(field["evidence"] and field["evidence"][0]["bbox"]
               for field in source_report["fields"])

    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    return_field = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "47900"
    )
    line_10100 = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "10100"
    )
    output = tmp_path / f"return-{language}.pdf"
    discovery_crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    report = fill_package(database, {
        "form_id": "5006-R",
        "edition_id": return_manifest["edition"],
        "language": language,
        "template": str(return_pdf),
        "output": str(output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": discovery_crawl,
        "values": {line_10100["field_id"]: "40000.00"},
        "supporting_documents": [{
            "document_id": "completed-ontario-credits",
            "form_id": "5006-TC",
            "edition_id": credits_manifest["edition"],
            "language": language,
            "template": str(completed_credits),
            "field_ids": [line_21["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-ontario-credits",
            "source_field_id": line_21["field_id"],
            "target_field_id": return_field["field_id"],
        }],
    })

    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["value"] == "250.00"
    assert report["generated_documents"][0]["readback"] == {
        line_10100["field_id"]: "40000.00",
        return_field["field_id"]: "250.00",
    }
    assert report["generated_documents"][0]["status"] == "written_with_readback"
