"""Bilingual Ontario LIFT worksheet input and sourced ON428 transfer path."""

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"


def _ingest(database, stem):
    pdf = SOURCES / f"{stem}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(pdf, manifest, database)
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, result


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_lift_schedule_roundtrips_and_transfers_to_on428(
    tmp_path, language, suffix,
):
    database = tmp_path / f"ontario-lift-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    lift_pdf, lift_manifest, result = _ingest(database, f"5006-a-fill-25{suffix}")
    on428_pdf, on428_manifest, _ = _ingest(database, f"5006-c-fill-25{suffix}")

    assert lift_manifest["edition"] == "5006-A-2025-Ontario"
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 101, 49, 52,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "5006-A", language, lift_manifest["edition"])
    assert contract["localization"]["title"] == lift_manifest["title"]
    assert contract["localization"]["purpose"] == lift_manifest["purpose"]
    assert contract["localization"]["landing_url"] == lift_manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 47
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 47
    assert coverage["unmapped_widgets"] == 2
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0
    assert coverage["unresolved_xfa_fields"] == 5
    drifted_manifest = dict(lift_manifest)
    drifted_manifest["capability_scope"] = dict(lift_manifest["capability_scope"])
    drifted_manifest["capability_scope"]["semantic_field_count"] -= 1
    with sqlite3.connect(database) as db, pytest.raises(ValueError, match="semantic_field_count mismatch"):
        _validate_declared_capability_scope(db, drifted_manifest, lift_manifest["sha256"])

    by_line = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
    }
    line_1 = by_line["1"]
    line_20 = by_line["20"]
    unresolved_line_21 = by_line["21"]
    assert line_1["value_type"] == line_20["value_type"] == "decimal"
    assert line_1["binding_status"] == line_20["binding_status"] == "candidate_acroform_only"
    assert line_1["widgets"] and line_20["widgets"]
    assert "10100" in line_1["description"]
    assert "62140" in line_20["description"]
    assert unresolved_line_21["binding_status"] == "candidate"
    assert unresolved_line_21["pdf_match_status"] == "verified_xfa_numeric_child_alias"
    assert len(unresolved_line_21["widgets"]) == 1

    references = [
        reference
        for artifact in contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_identifier"] == "20"
        and reference["target_form_id"] == "5006-C"
        and reference["target_identifier"] == "62140"
        and reference["relationship"] == "writes_to"
    ]
    assert len(references) == 1
    return_references = [
        reference
        for artifact in contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_identifier"] == "1"
        and reference["target_form_id"] == "5006-R"
        and reference["target_identifier"] == "10100"
        and reference["relationship"] == "supported_by"
    ]
    assert len(return_references) == 1

    blank = read_form(
        lift_pdf, database, "5006-A", lift_manifest["edition"], language,
        [line_1["field_id"], line_20["field_id"]],
    )
    assert [field["value_status"] for field in blank["fields"]] == ["blank", "blank"]
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    completed_lift = tmp_path / f"completed-lift-{language}.pdf"
    writable_fields = [
        field for field in contract["semantic_fields"]
        if field["access"] != "readOnly"
        and field["binding_status"] not in {
            "candidate_read_only_instruction", "candidate_read_only_calculated",
            "candidate_read_only_static", "candidate_shared_xfa_alias_unwritable",
        }
    ]
    assert len(writable_fields) == 41
    lift_values = {field["field_id"]: "250.00" for field in writable_fields}
    lift_values[line_1["field_id"]] = "4321.09"
    lift_values[line_20["field_id"]] = "250.00"
    fill_form(
        lift_pdf, lift_values, completed_lift, database,
        "5006-A", lift_manifest["edition"], language,
    )
    source_readback = read_form(
        completed_lift, database, "5006-A", lift_manifest["edition"], language,
        list(lift_values),
    )
    assert {field["field_id"]: field["value"] for field in source_readback["fields"]} == lift_values
    assert len(source_readback["fields"]) == 41
    assert all(field["evidence"] and field["evidence"][0]["bbox"]
               for field in source_readback["fields"])

    on428_contract = describe_form(database, "5006-C", language, on428_manifest["edition"])
    on428_line_12 = next(
        field for field in on428_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "12"
    )
    on428_lift_credit = next(
        field for field in on428_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "62140"
    )
    return_field = f"5006-R:{return_manifest['edition']}:line:10100:0:decimal"
    return_output = tmp_path / f"return-{language}.pdf"
    lift_output = tmp_path / f"lift-output-{language}.pdf"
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
        "values": {return_field: "4321.09"},
        "supporting_documents": [{
            "document_id": "ontario-lift-worksheet",
            "form_id": "5006-A",
            "edition_id": lift_manifest["edition"],
            "language": language,
            "template": str(completed_lift),
            "field_ids": [line_20["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "primary-return",
            "source_field_id": return_field,
            "target_form_id": "5006-A",
            "target_field_id": line_1["field_id"],
        }, {
            "source_document_id": "ontario-lift-worksheet",
            "source_field_id": line_20["field_id"],
            "target_form_id": "5006-C",
            "target_field_id": on428_lift_credit["field_id"],
        }],
        "schedule_outputs": [{
            "form_id": "5006-A",
            "edition_id": lift_manifest["edition"],
            "artifact_sha256": lift_manifest["sha256"],
            "language": language,
            "template": str(lift_pdf),
            "output": str(lift_output),
            "values": {line_20["field_id"]: "250.00"},
        }, {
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
        ("5006-R", "return"), ("5006-A", "schedule"), ("5006-C", "schedule"),
    ]
    assert report["source_documents"][0]["readback"] == {line_20["field_id"]: "250.00"}
    assert [transfer["status"] for transfer in report["transfers"]] == ["copied", "copied"]
    assert [transfer["value"] for transfer in report["transfers"]] == ["4321.09", "250.00"]
    assert report["generated_documents"][1]["readback"] == {
        line_1["field_id"]: "4321.09",
        line_20["field_id"]: "250.00",
    }
    assert report["generated_documents"][2]["readback"] == {
        on428_line_12["field_id"]: "123.45",
        on428_lift_credit["field_id"]: "250.00",
    }
    assert all(document["status"] == "written_with_readback" for document in report["generated_documents"])
