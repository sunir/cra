"""Bilingual ON(S11) read/fill and ON428-sourced package input."""

import hashlib
import json
from pathlib import Path

import pytest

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
def test_ontario_tuition_schedule_reads_and_uses_on428_source(tmp_path, language, suffix):
    database = tmp_path / f"ontario-s11-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    schedule_pdf, schedule_manifest, result = _ingest(database, f"5006-s11-fill-25{suffix}")
    on428_pdf, on428_manifest, _ = _ingest(database, f"5006-c-fill-25{suffix}")

    assert schedule_manifest["edition"] == "5006-S11-2025-Ontario"
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        1, 22, 10, 12,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    schedule_contract = describe_form(database, "5006-S11", language, schedule_manifest["edition"])
    assert schedule_contract["localization"]["title"] == schedule_manifest["title"]
    assert schedule_contract["localization"]["purpose"] == schedule_manifest["purpose"]
    assert schedule_contract["localization"]["landing_url"] == schedule_manifest["landing_url"]
    assert schedule_contract["artifacts"][0]["read_status"] == "supported"
    assert schedule_contract["artifacts"][0]["fill_status"] == "supported"
    assert len(schedule_contract["semantic_fields"]) == 9
    fields = {
        field["printed_identifier"]: field
        for field in schedule_contract["semantic_fields"]
        if field["identifier_kind"] == "line"
    }
    line_3 = fields["3"]
    line_4 = fields["4"]
    line_8 = fields["8"]
    on428_line_8_input = next(
        field for field in schedule_contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"] == "on428_line8_amount"
    )
    assert line_3["value_type"] == line_4["value_type"] == "decimal"
    assert line_3["binding_status"] == line_4["binding_status"] == "candidate_acroform_only"
    assert line_3["widgets"] and line_3["widgets"][0]["x0"] < line_3["widgets"][0]["x1"]
    assert "31" in line_3["description"]
    assert "line 8" in on428_line_8_input["description"].lower() if language == "en" else (
        "ligne 8" in on428_line_8_input["description"].lower()
    )
    assert on428_line_8_input["source_template_path"] == "form1.Page1.Line2.Amount1"
    assert line_8["source_template_path"] == "form1.Page1.Line8.Amount"
    assert on428_line_8_input["field_id"] != line_8["field_id"]
    assert len(on428_line_8_input["widgets"]) == len(line_8["widgets"]) == 1
    references = [
        reference
        for artifact in schedule_contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_identifier"] == "3"
        and reference["target_form_id"] == "5006-C"
        and reference["target_identifier"] == "31"
        and reference["relationship"] == "supported_by"
    ]
    assert len(references) == 1
    operand_references = [
        reference for artifact in schedule_contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_template_path"] == "form1.Page1.Line2.Amount1"
        and reference["target_form_id"] == "5006-C"
        and reference["target_identifier"] == "8"
        and reference["relationship"] == "supported_by"
    ]
    assert len(operand_references) == 1

    rules = [
        rule for rule in schedule_contract["rules"]
        if any(target["field_id"] == line_4["field_id"] for target in rule["field_targets"])
    ]
    assert any(rule["rule_kind"] == "calculation_instruction" for rule in rules)
    assert any(
        rule["rule_kind"] == "zero_floor_instruction" and rule["logic_status"] == "written_only"
        for rule in rules
    )
    carryforward_rules = [
        rule for rule in schedule_contract["rules"]
        if any(target["field_id"] == line_8["field_id"] for target in rule["field_targets"])
    ]
    assert any(rule["logic_status"] == "written_only" for rule in carryforward_rules)

    blank = read_form(
        schedule_pdf, database, "5006-S11", schedule_manifest["edition"], language,
        [line_3["field_id"], line_4["field_id"]],
    )
    assert [field["value_status"] for field in blank["fields"]] == ["blank", "blank"]
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    completed_on428 = tmp_path / f"completed-on428-{language}.pdf"
    on428_line_31 = next(
        field for field in describe_form(database, "5006-C", language, on428_manifest["edition"])["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "31"
    )
    fill_form(
        on428_pdf, {on428_line_31["field_id"]: "250.00"}, completed_on428, database,
        "5006-C", on428_manifest["edition"], language,
    )

    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    line_10100 = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "10100"
    )
    return_output = tmp_path / f"return-{language}.pdf"
    schedule_output = tmp_path / f"s11-{language}.pdf"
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
        "values": {line_10100["field_id"]: "40000.00"},
        "supporting_documents": [{
            "document_id": "completed-ontario-on428",
            "form_id": "5006-C",
            "edition_id": on428_manifest["edition"],
            "language": language,
            "template": str(completed_on428),
            "field_ids": [on428_line_31["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-ontario-on428",
            "source_field_id": on428_line_31["field_id"],
            "target_form_id": "5006-S11",
            "target_field_id": line_3["field_id"],
        }],
        "schedule_outputs": [{
            "form_id": "5006-S11",
            "edition_id": schedule_manifest["edition"],
            "artifact_sha256": schedule_manifest["sha256"],
            "language": language,
            "template": str(schedule_pdf),
            "output": str(schedule_output),
            "values": {fields["1"]["field_id"]: "500.00"},
        }],
    })

    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("5006-R", "return"), ("5006-S11", "schedule"),
    ]
    assert report["source_documents"][0]["readback"] == {on428_line_31["field_id"]: "250.00"}
    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["value"] == "250.00"
    assert report["generated_documents"][0]["readback"] == {line_10100["field_id"]: "40000.00"}
    assert report["generated_documents"][1]["readback"] == {
        fields["1"]["field_id"]: "500.00",
        line_3["field_id"]: "250.00",
    }
    assert all(doc["status"] == "written_with_readback" for doc in report["generated_documents"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_s11_all_nine_mapped_inputs_roundtrip(tmp_path, language, suffix):
    database = tmp_path / f"ontario-s11-all-{language}.sqlite"
    pdf, manifest, result = _ingest(database, f"5006-s11-fill-25{suffix}")
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "5006-S11", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 9
    values = {field["field_id"]: f"{index * 125 + 250}.75" for index, field in enumerate(fields)}

    blank = read_form(pdf, database, "5006-S11", manifest["edition"], language, list(values))
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 9
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    output = tmp_path / f"ontario-s11-all-{language}-filled.pdf"
    written = fill_form(pdf, values, output, database, "5006-S11", manifest["edition"], language)
    assert written["status"] == "written_with_readback"
    assert written["readback"] == values
    populated = read_form(output, database, "5006-S11", manifest["edition"], language, list(values))
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values
