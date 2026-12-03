"""Federal worksheet results feed the selected T1 return bilingually."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pypdf import PdfWriter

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


def _worksheet_cli_value(field, index):
    kind = field["value_type"]
    if kind in {"decimal", "percentage"}:
        return "12.34"
    if kind == "date":
        return "2025-04-15"
    if kind == "text":
        description = (field.get("description") or "").casefold()
        if "goods and services tax" in description or "taxe sur les produits" in description:
            return "123456789RT0001"
        return f"Worksheet value {index}"
    raise AssertionError(f"unhandled federal worksheet value type {kind!r}")


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t5_box30_through_federal_worksheet_transfers_to_t1_return(tmp_path, language, suffix):
    database = tmp_path / f"federal-worksheet-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    worksheet_pdf, worksheet_manifest, result = _ingest(database, f"5000-d1-fill-25{suffix}")
    t5_pdf = ROOT / "data/sources/t5" / f"t5-fill-25{suffix}.pdf"
    t5_manifest = json.loads(t5_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(t5_pdf, t5_manifest, database)
    assert worksheet_manifest["edition"] == "5000-D1-2025-Federal"
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        9, 484 if language == "en" else 471, 237, 247,
    )
    worksheet = describe_form(database, "5000-D1", language, worksheet_manifest["edition"])
    assert worksheet["localization"]["title"] == worksheet_manifest["title"]
    assert worksheet["localization"]["purpose"] == worksheet_manifest["purpose"]
    assert worksheet["artifacts"][0]["read_status"] == worksheet["artifacts"][0]["fill_status"] == "supported"
    coverage = worksheet["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 226
    assert coverage["unresolved_xfa_fields"] == 21
    assert coverage["unclassified_widgets"] == 0
    source_lines = {
        number: next(
            field for field in worksheet["semantic_fields"]
            if field["identifier_kind"] == "line" and field["printed_identifier"] == number
        )
        for number in ("5", "10")
    }
    source_line_5 = source_lines["5"]
    source_line_10 = source_lines["10"]
    assert source_line_10["value_type"] == "decimal"
    assert source_line_10["binding_status"] == "candidate_acroform_only"
    assert source_line_10["widgets"]
    assert source_line_5["value_type"] == "decimal"
    assert source_line_5["binding_status"] == "candidate_acroform_only"
    assert source_line_5["widgets"]

    interest_rows = [
        field for field in worksheet["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "12100"
    ]
    assert len(interest_rows) == 11
    assert {field["occurrence"] for field in interest_rows} == set(range(11))
    interest_row_2 = next(field for field in interest_rows if field["occurrence"] == 1)
    interest_row_11 = next(field for field in interest_rows if field["occurrence"] == 10)
    assert "13" in interest_row_2["description"]
    assert interest_row_2["binding_status"] == "candidate_acroform_only"
    assert interest_row_11["binding_status"] == "candidate_acroform_only"
    line23500_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-23500-v1"
    ]
    assert len(line23500_fields) == 23
    assert {(field["printed_identifier"], field["occurrence"]) for field in line23500_fields} == {
        (f"worksheet_line_23500_{line:02d}", occurrence)
        for line in range(1, 22) if line != 16
        for occurrence in (range(2) if line in {10, 14, 18} else range(1))
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line23500_fields
    )
    readonly_line23500 = next(
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-23500-readonly-v1"
    )
    assert readonly_line23500["printed_identifier"] == "worksheet_line_23500_16"
    assert readonly_line23500["value_type"] == "decimal"
    assert readonly_line23500["access"] == "readOnly"
    assert readonly_line23500["binding_status"] == "candidate_read_only_calculated"
    assert readonly_line23500["dataset_match_status"] == "explicit_no_bind"
    assert readonly_line23500["pdf_match_status"] == "unique_exact_path"
    assert len(readonly_line23500["widgets"]) == 1
    completed_readonly = tmp_path / f"5000-d1-{language}-readonly-input.pdf"
    writer = PdfWriter(clone_from=str(worksheet_pdf))
    writer.update_page_form_field_values(
        writer.pages[1], {readonly_line23500["pdf_field_name_candidate"]: "789.25"},
        auto_regenerate=False,
    )
    with completed_readonly.open("wb") as stream:
        writer.write(stream)
    readonly_result = read_form(
        completed_readonly, database, "5000-D1", worksheet_manifest["edition"],
        language, [readonly_line23500["field_id"]],
    )
    assert readonly_result["fields"][0]["value"] == "789.25"
    assert readonly_result["fields"][0]["value_status"] == "present"
    with pytest.raises(ValueError, match="is read-only"):
        fill_form(
            worksheet_pdf, {readonly_line23500["field_id"]: "789.25"},
            tmp_path / f"5000-d1-{language}-readonly-write-rejected.pdf",
            database, "5000-D1", worksheet_manifest["edition"], language,
        )
    readonly_calculation_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-readonly-calculations-v1"
    ]
    assert len(readonly_calculation_fields) == 25
    assert all(
        field["value_type"] in {"decimal", "percentage"}
        and field["access"] == "readOnly"
        and field["binding_status"] == "candidate_read_only_calculated"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in readonly_calculation_fields
    )
    assert sum(field["value_type"] == "percentage" for field in readonly_calculation_fields) == 4
    readonly_values = {
        field["field_id"]: ("12.50" if field["value_type"] == "percentage" else f"{index + 1}.25")
        for index, field in enumerate(readonly_calculation_fields)
    }
    readonly_writer = PdfWriter(clone_from=str(worksheet_pdf))
    page_values = {}
    for field in readonly_calculation_fields:
        page_index = field["widgets"][0]["page_index"]
        page_values.setdefault(page_index, {})[field["pdf_field_name_candidate"]] = (
            readonly_values[field["field_id"]]
        )
    for page_index, values in page_values.items():
        readonly_writer.update_page_form_field_values(
            readonly_writer.pages[page_index], values, auto_regenerate=False,
        )
    readonly_calculation_pdf = tmp_path / f"5000-d1-{language}-readonly-calculations.pdf"
    with readonly_calculation_pdf.open("wb") as stream:
        readonly_writer.write(stream)
    readonly_calculation_read = read_form(
        readonly_calculation_pdf, database, "5000-D1", worksheet_manifest["edition"],
        language, list(readonly_values),
    )
    read_values = {field["field_id"]: field for field in readonly_calculation_read["fields"]}
    for field in readonly_calculation_fields:
        read_value = read_values[field["field_id"]]
        if field["value_type"] == "percentage":
            if field["printed_identifier"].endswith("_15_percentage"):
                assert read_value["value"] == readonly_values[field["field_id"]]
                assert read_value["value_status"] == "present"
            else:
                # These calculated percentage widgets have exact PDF bindings
                # and explicit no-XFA-bind status, so read the serialized PDF
                # value even when synthetic input is outside the CRA table.
                assert read_value["value"] == readonly_values[field["field_id"]]
                assert read_value["value_status"] == "present"
        else:
            assert read_value["value"] == readonly_values[field["field_id"]]
            assert read_value["value_status"] == "present"
    source_percentages = [
        field for field in readonly_calculation_fields if field["value_type"] == "percentage"
    ]
    source_percentage_read = read_form(
        worksheet_pdf, database, "5000-D1", worksheet_manifest["edition"], language,
        [field["field_id"] for field in source_percentages],
    )
    assert {
        field["field_id"]: field["value"] for field in source_percentage_read["fields"]
    } == {
        field["field_id"]: (
            "5" if field["printed_identifier"].endswith("_15_percentage")
            else {1: "75", 2: "50", 3: "33.33"}[
                int(field["printed_identifier"].split("column_")[1].split("_")[0])
            ]
        )
        for field in source_percentages
    }
    assert all(field["value_status"] == "present" for field in source_percentage_read["fields"])
    with pytest.raises(ValueError, match="is read-only"):
        first_readonly = readonly_calculation_fields[0]
        fill_form(
            worksheet_pdf, {first_readonly["field_id"]: readonly_values[first_readonly["field_id"]]},
            tmp_path / f"5000-d1-{language}-readonly-calculation-write-rejected.pdf",
            database, "5000-D1", worksheet_manifest["edition"], language,
        )
    line45200_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-45200-v1"
    ]
    assert len(line45200_fields) == 20
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line45200_fields
    )
    if language == "en":
        spouse_row_2 = next(
            field for field in line45200_fields
            if field["printed_identifier"] == "worksheet_line_45200_02_column_2"
        )
        spouse_you_row_2 = next(
            field for field in line45200_fields
            if field["printed_identifier"] == "worksheet_line_45200_02_column_1"
        )
        assert ".Line2." in spouse_row_2["source_template_path"]
        assert "Line 11." in spouse_row_2["description"]
        assert spouse_row_2["widgets"][0]["page_index"] == 8
        assert abs(
            spouse_row_2["widgets"][0]["canonical_y0"]
            - spouse_you_row_2["widgets"][0]["canonical_y0"]
        ) < 0.1
    else:
        assert any(
            field["printed_identifier"] == "worksheet_line_45200_02_column_2"
            for field in line45200_fields
        )
    line31285_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31285-v1"
    ]
    assert len(line31285_fields) == 29
    assert sum(field["identifier_kind"] == "line" for field in line31285_fields) == 4
    assert sum(field["identifier_kind"] == "field_key" for field in line31285_fields) == 25
    assert {(field["value_type"], sum(1 for item in line31285_fields if item["value_type"] == field["value_type"]))
            for field in line31285_fields} == {("decimal", 9), ("date", 5), ("text", 15)}
    assert all(
        field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line31285_fields
    )
    line40425_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-40425-v1"
    ]
    assert len(line40425_fields) == 14
    assert {(field["printed_identifier"], field["occurrence"]) for field in line40425_fields} == {
        *((f"worksheet_40425_line_{line:02d}", 0) for line in (1, 2, 3, 4, 5, 6, 7, 8, 9)),
        ("worksheet_40425_line_05", 1), ("worksheet_40425_line_08", 1),
        ("worksheet_40425_amount_A", 0), ("worksheet_40425_amount_B", 0),
        ("worksheet_40425_amount_C", 0),
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line40425_fields
    )
    line41000_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-41000-v1"
    ]
    assert len(line41000_fields) == 12
    assert {field["printed_identifier"] for field in line41000_fields} == {
        f"worksheet_41000_column_{column}_line_{line:02d}"
        for column in range(1, 4) for line in (1, 3, 5, 7)
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line41000_fields
    )
    line25000_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-25000-v1"
    ]
    assert len(line25000_fields) == 11
    assert {(field["printed_identifier"], field["occurrence"]) for field in line25000_fields} == {
        (f"worksheet_25000_line_{line:02d}", occurrence)
        for line in range(1, 10) for occurrence in (range(2) if line in {4, 8} else range(1))
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line25000_fields
    )
    line30000_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-30000-v1"
    ]
    assert len(line30000_fields) == 8
    assert {(field["printed_identifier"], field["occurrence"]) for field in line30000_fields} == {
        (f"worksheet_30000_line_{line:02d}", occurrence)
        for line in (3, 5, 7, 11) for occurrence in range(1)
    } | {
        (f"worksheet_30000_line_{line:02d}", occurrence)
        for line in (9, 10) for occurrence in range(2)
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line30000_fields
    )
    line22100_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-22100-v1"
    ]
    assert len(line22100_fields) == 4
    assert {field["printed_identifier"] for field in line22100_fields} == {
        f"worksheet_22100_line_{line:02d}" for line in range(1, 5)
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line22100_fields
    )
    line31400_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31400-v1"
    ]
    assert len(line31400_fields) == 9
    assert {(field["printed_identifier"], field["occurrence"]) for field in line31400_fields} == {
        (f"worksheet_31400_line_{line:02d}", occurrence)
        for line in range(1, 9) for occurrence in (range(2) if line == 5 else range(1))
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line31400_fields
    )
    line31400_subtotal = next(
        field for field in line31400_fields
        if field["printed_identifier"] == "worksheet_31400_line_05" and field["occurrence"] == 0
    )
    line31400_rule = next(
        rule for rule in worksheet["rules"]
        if rule["source_template_path"] == line31400_subtotal["source_template_path"]
        and rule["rule_kind"] == "calculation_instruction"
    )
    assert line31400_rule["logic_status"] == "written_only"
    assert ("Add lines 2 to 4" in line31400_rule["rule_text"] if language == "en"
            else "Additionnez les lignes 2 à 4" in line31400_rule["rule_text"])
    assert any(
        target["field_id"] == line31400_subtotal["field_id"]
        and target["relationship"] == "applies_to_field"
        for target in line31400_rule["field_targets"]
    )
    line31600_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31600-v1"
    ]
    assert len(line31600_fields) == 6
    assert {(field["printed_identifier"], field["occurrence"]) for field in line31600_fields} == {
        (f"worksheet_31600_line_{line:02d}", occurrence)
        for line, occurrence in ((3, 0), (5, 0), (5, 1), (6, 0), (6, 1), (7, 0))
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line31600_fields
    )
    line31600_row5 = next(
        field for field in line31600_fields
        if field["printed_identifier"] == "worksheet_31600_line_05" and field["occurrence"] == 0
    )
    line31600_rule = next(
        rule for rule in worksheet["rules"]
        if rule["source_template_path"] == line31600_row5["source_template_path"]
        and rule["rule_kind"] == "calculation_instruction"
    )
    assert line31600_rule["logic_status"] == "written_only"
    assert ("Line 3 minus line 4" in line31600_rule["rule_text"] if language == "en"
            else "Ligne 3 moins ligne 4" in line31600_rule["rule_text"])
    line31600_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "31600"
    ]
    assert any(
        reference["target_form_id"] == "T1"
        and reference["target_identifier"] == "31600"
        and reference["relationship"] == "writes_to"
        for reference in line31600_references
    )
    line30100_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-30100-v1"
    ]
    assert len(line30100_fields) == 5
    assert {(field["printed_identifier"], field["occurrence"]) for field in line30100_fields} == {
        (f"worksheet_30100_line_{line:02d}", occurrence)
        for line, occurrence in ((2, 0), (4, 0), (6, 0), (6, 1), (7, 0))
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line30100_fields
    )
    line31800_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31800-v1"
    ]
    assert len(line31800_fields) == 11
    assert {(field["printed_identifier"], field["occurrence"]) for field in line31800_fields} == {
        (f"worksheet_31800_line_{line:02d}", occurrence)
        for line in (*range(3, 4), *range(5, 14))
        for occurrence in (range(2) if line == 5 else range(1))
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line31800_fields
    )
    line31800_total = next(
        field for field in line31800_fields if field["printed_identifier"] == "worksheet_31800_line_13"
    )
    line31800_rule = next(
        rule for rule in worksheet["rules"]
        if rule["source_template_path"] == line31800_total["source_template_path"]
        and rule["rule_kind"] == "conditional_instruction"
    )
    assert line31800_rule["logic_status"] == "written_only"
    assert ("whichever is less" in line31800_rule["rule_text"] if language == "en"
            else "montant le moins élevé" in line31800_rule["rule_text"])
    assert any(
        target["field_id"] == line31800_total["field_id"]
        and target["relationship"] == "applies_to_field"
        for target in line31800_rule["field_targets"]
    )
    line33199_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-33199-v1"
    ]
    assert len(line33199_fields) == 10
    assert {(field["printed_identifier"], field["occurrence"]) for field in line33199_fields} == {
        (f"worksheet_33199_dependant_{column}_line_{line:02d}", 0)
        for column in range(1, 4) for line in range(1, 4)
    } | {("worksheet_33199_line_04", 0)}
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line33199_fields
    )
    line33199_total = next(
        field for field in line33199_fields if field["printed_identifier"] == "worksheet_33199_line_04"
    )
    line33199_rule = next(
        rule for rule in worksheet["rules"]
        if rule["source_template_path"] == line33199_total["source_template_path"]
        and rule["rule_kind"] == "calculation_instruction"
    )
    assert line33199_rule["logic_status"] == "written_only"
    assert ("Add the amounts from line 3" in line33199_rule["rule_text"] if language == "en"
            else "Additionnez les montants de la ligne 3" in line33199_rule["rule_text"])
    assert any(
        target["field_id"] == line33199_total["field_id"]
        and target["relationship"] == "applies_to_field"
        for target in line33199_rule["field_targets"]
    )
    line33199_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "33199"
    ]
    assert any(
        reference["target_form_id"] == "T1"
        and reference["target_identifier"] == "33199"
        and reference["relationship"] == "writes_to"
        for reference in line33199_references
    )
    line34990_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-34990-v1"
    ]
    assert len(line34990_fields) == 5
    assert {field["printed_identifier"] for field in line34990_fields} == {
        f"worksheet_34990_line_{line:02d}" for line in (1, 2, 3, 5, 7)
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in line34990_fields
    )
    line34990_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "34990"
    ]
    assert {
        (reference["target_form_id"], reference["target_identifier"], reference["relationship"])
        for reference in line34990_references
    } >= {("T1", "33800", "supported_by"), ("5000-S9", "22", "supported_by"),
          ("T1", "34990", "writes_to")}
    line34990_subtotal = next(
        field for field in line34990_fields if field["printed_identifier"] == "worksheet_34990_line_03"
    )
    line34990_rule = next(
        rule for rule in worksheet["rules"]
        if rule["source_template_path"] == line34990_subtotal["source_template_path"]
        and rule["rule_kind"] == "calculation_instruction"
    )
    assert line34990_rule["logic_status"] == "written_only"
    assert ("Line 1 plus line 2" in line34990_rule["rule_text"] if language == "en"
            else "Ligne 1 plus ligne 2" in line34990_rule["rule_text"])
    dividend_instance_fields = [
        field for field in worksheet["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-dividend-instances-v1"
    ]
    assert len(dividend_instance_fields) == 5
    assert {(field["printed_identifier"], field["occurrence"]) for field in dividend_instance_fields} == {
        ("13", 0), ("13", 1), ("16", 0), ("16", 1), ("17", 0),
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in dividend_instance_fields
    )
    for row_number, phrase in ((13, "multiplied" if language == "en" else "multipliée"),
                               (16, "multiplied" if language == "en" else "multipliée"),
                               (17, "plus")):
        field = next(item for item in dividend_instance_fields
                     if item["printed_identifier"] == str(row_number) and item["occurrence"] == 0)
        rule = next(item for item in worksheet["rules"]
                    if item["source_template_path"] == field["source_template_path"]
                    and item["rule_kind"] == "calculation_instruction")
        assert rule["logic_status"] == "written_only"
        assert phrase in rule["rule_text"].lower()
        assert any(target["field_id"] == field["field_id"] for target in rule["field_targets"])
    dividend_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] in {"16", "17"}
    ]
    assert {
        (reference["source_identifier"], reference["target_identifier"], reference["relationship"])
        for reference in dividend_references
    } >= {("16", "12010", "writes_to"), ("17", "12000", "writes_to")}
    line23500_values = {
        field["field_id"]: f"{index + 1}.25" for index, field in enumerate(line23500_fields)
    }
    line45200_values = {
        field["field_id"]: f"{index + 101}.75" for index, field in enumerate(line45200_fields)
    }
    line31285_values = {}
    for index, field in enumerate(line31285_fields):
        if field["value_type"] == "date":
            value = f"2025-01-{index + 1:02d}"
        elif field["value_type"] == "decimal":
            value = f"{index + 301}.50"
        else:
            value = f"Receipt {index + 1}"
        line31285_values[field["field_id"]] = value
    line40425_values = {
        field["field_id"]: f"{index + 601}.75" for index, field in enumerate(line40425_fields)
    }
    line41000_values = {
        field["field_id"]: f"{index + 801}.25" for index, field in enumerate(line41000_fields)
    }
    line25000_values = {
        field["field_id"]: f"{index + 1001}.25" for index, field in enumerate(line25000_fields)
    }
    line30000_values = {
        field["field_id"]: f"{index + 1201}.75" for index, field in enumerate(line30000_fields)
    }
    line22100_values = {
        field["field_id"]: f"{index + 1401}.50" for index, field in enumerate(line22100_fields)
    }
    line31400_values = {
        field["field_id"]: f"{index + 1601}.25" for index, field in enumerate(line31400_fields)
    }
    line31600_values = {
        field["field_id"]: f"{index + 1801}.75" for index, field in enumerate(line31600_fields)
    }
    line30100_values = {
        field["field_id"]: f"{index + 2001}.25" for index, field in enumerate(line30100_fields)
    }
    line31800_values = {
        field["field_id"]: f"{index + 2201}.75" for index, field in enumerate(line31800_fields)
    }
    line33199_values = {
        field["field_id"]: f"{index + 2401}.50" for index, field in enumerate(line33199_fields)
    }
    line34990_values = {
        field["field_id"]: f"{index + 2601}.75" for index, field in enumerate(line34990_fields)
    }
    dividend_instance_values = {
        field["field_id"]: f"{index + 2801}.50" for index, field in enumerate(dividend_instance_fields)
    }
    line12100_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "12100"
    ]
    assert {(ref["target_form_id"], ref["target_identifier"], ref["relationship"])
            for ref in line12100_references} >= {
        ("T5", "13", "supported_by"),
        ("T5", "14", "supported_by"),
        ("T5", "15", "supported_by"),
        ("T5", "30", "supported_by"),
        ("T1", "12100", "writes_to"),
    }
    references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["target_form_id"] == "T1" and reference["relationship"] == "writes_to"
    ]
    assert {(ref["source_identifier"], ref["target_identifier"]) for ref in references} >= {
        ("5", "12010"), ("10", "12000"),
    }

    t5_contract = describe_form(database, "T5", language, t5_manifest["edition"])
    t5_box_13 = next(
        field for field in t5_contract["semantic_fields"]
        if field["identifier_kind"] == "box" and field["printed_identifier"] == "13"
    )
    t5_box_30_amount = next(
        field for field in t5_contract["semantic_fields"]
        if field["field_id"].endswith(":other_information_amount_slot:3:0:decimal")
    )
    t5_other_information = {}
    for slot, code, amount in ((1, "14", "0.00"), (2, "15", "0.00"), (3, "30", "321.00")):
        code_field = next(
            field for field in t5_contract["semantic_fields"]
            if field["field_id"].endswith(
                f":other_information_code_slot:{slot}:0:identifier"
            )
        )
        amount_field = next(
            field for field in t5_contract["semantic_fields"]
            if field["field_id"].endswith(
                f":other_information_amount_slot:{slot}:0:decimal"
            )
        )
        t5_other_information[code_field["field_id"]] = code
        t5_other_information[amount_field["field_id"]] = amount
    completed_t5 = tmp_path / f"completed-t5-{language}.pdf"
    t5_fill = fill_form(
        # This fixture exercises the worksheet's Box 30 input via the T5
        # repeated code/amount pair. Boxes 14 and 15 are also present with
        # zero amounts; Box 13 is zero, so row 2 below represents Box 30 alone.
        t5_pdf, {
            t5_box_13["field_id"]: "0.00",
            **t5_other_information,
        }, completed_t5,
        database, "T5", t5_manifest["edition"], language,
    )
    t5_interest = t5_fill["readback"][t5_box_30_amount["field_id"]]
    assert t5_interest == "321.00"
    assert t5_fill["readback"] == {
        t5_box_13["field_id"]: "0.00",
        **t5_other_information,
    }

    completed_worksheet = tmp_path / f"completed-federal-worksheet-{language}.pdf"
    worksheet_values = {
        source_line_5["field_id"]: "234.56",
        source_line_10["field_id"]: "1234.56",
        # This calculation output is supplied by the caller; the pipeline
        # preserves it and transfers it without executing the worksheet rule.
        interest_row_11["field_id"]: t5_interest,
        **line23500_values,
        **line45200_values,
        **line31285_values,
        **line40425_values,
        **line41000_values,
        **line25000_values,
        **line30000_values,
        **line22100_values,
        **line31400_values,
        **line31600_values,
        **line30100_values,
        **line31800_values,
        **line33199_values,
        **line34990_values,
        **dividend_instance_values,
    }
    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    return_fields = {
        field["printed_identifier"]: field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line"
    }
    return_output = tmp_path / f"return-{language}.pdf"
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    worksheet_output_id = "generated-federal-worksheet"
    package_request = {
        "form_id": "5006-R",
        "edition_id": return_manifest["edition"],
        "language": language,
        "template": str(return_pdf),
        "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_fields["10100"]["field_id"]: "40000.00"},
        "supporting_documents": [{
            "document_id": "completed-t5",
            "form_id": "T5",
            "edition_id": t5_manifest["edition"],
            "language": language,
            "template": str(completed_t5),
            "field_ids": [t5_box_13["field_id"], *t5_other_information],
        }],
        "document_outputs": [{
            "document_id": worksheet_output_id,
            "form_id": "5000-D1",
            "edition_id": worksheet_manifest["edition"],
            "language": language,
            "template": str(worksheet_pdf),
            "output": str(completed_worksheet),
            "artifact_sha256": worksheet_manifest["sha256"],
            "values": worksheet_values,
        }],
        "transfers": [{
            "source_document_id": "completed-t5",
            "source_field_id": t5_box_30_amount["field_id"],
            "source_identifier_field_id": next(
                field_id for field_id in t5_other_information
                if field_id.endswith(":other_information_code_slot:3:0:identifier")
            ),
            "source_identifier_value": "30",
            "target_field_id": interest_row_2["field_id"],
            "target_form_id": "5000-D1",
        }, {
            "source_document_id": worksheet_output_id,
            "source_field_id": source_line_5["field_id"],
            "target_field_id": return_fields["12010"]["field_id"],
        }, {
            "source_document_id": worksheet_output_id,
            "source_field_id": source_line_10["field_id"],
            "target_field_id": return_fields["12000"]["field_id"],
        }, {
            "source_document_id": worksheet_output_id,
            "source_field_id": interest_row_11["field_id"],
            "target_field_id": return_fields["12100"]["field_id"],
        }],
    }
    request_path = tmp_path / f"t5-to-t1-package-{language}.json"
    request_path.write_text(json.dumps(package_request, ensure_ascii=False), encoding="utf-8")
    cli_result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-package", "--request", str(request_path),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert cli_result.returncode == 0, cli_result.stderr
    t1_package_output = json.loads(cli_result.stdout)
    result_schema = json.loads(
        (ROOT / "specs/schemas/package-fill-result.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator(result_schema).validate(t1_package_output)

    transfer_results = {
        (row["target_form_id"], row["target_field_id"]): row
        for row in t1_package_output["transfers"]
    }
    t5_to_worksheet = transfer_results[("5000-D1", interest_row_2["field_id"])]
    assert t5_to_worksheet["status"] == "copied"
    assert t5_to_worksheet["value"] == "321.00"
    assert t5_to_worksheet["reference"]["target_identifier"] == "30"
    assert t5_to_worksheet["reference"]["relationship"] == "supported_by"
    assert t1_package_output["generated_documents"][1]["role"] == "schedule"
    assert t1_package_output["generated_documents"][1]["readback"][interest_row_2["field_id"]] == "321.00"
    assert t1_package_output["generated_documents"][1]["readback"][interest_row_11["field_id"]] == "321.00"
    assert transfer_results[("5006-R", return_fields["12010"]["field_id"])]["status"] == "copied"
    assert transfer_results[("5006-R", return_fields["12010"]["field_id"])]["value"] == "234.56"
    assert transfer_results[("5006-R", return_fields["12000"]["field_id"])]["status"] == "copied"
    assert transfer_results[("5006-R", return_fields["12000"]["field_id"])]["value"] == "1234.56"
    assert transfer_results[("5006-R", return_fields["12100"]["field_id"])]["status"] == "copied"
    assert transfer_results[("5006-R", return_fields["12100"]["field_id"])]["value"] == "321.00"
    assert t1_package_output["source_documents"][0]["readback"] == {
        t5_box_13["field_id"]: "0.00",
        **t5_other_information,
    }
    assert t1_package_output["generated_documents"][0]["readback"] == {
        return_fields["10100"]["field_id"]: "40000.00",
        return_fields["12010"]["field_id"]: "234.56",
        return_fields["12000"]["field_id"]: "1234.56",
        return_fields["12100"]["field_id"]: "321.00",
    }

    rejected_schedule = tmp_path / f"rejected-t5-output-{language}.pdf"
    rejected_return = tmp_path / f"rejected-return-{language}.pdf"
    with pytest.raises(ValueError, match="not a catalogued schedule or worksheet"):
        fill_package(database, {
            "form_id": "5006-R",
            "edition_id": return_manifest["edition"],
            "language": language,
            "template": str(return_pdf),
            "output": str(rejected_return),
            "context": {"tax_year": 2025, "province": "ON"},
            "discovery_crawl": crawl,
            "values": {return_fields["10100"]["field_id"]: "40000.00"},
            "document_outputs": [{
                "document_id": "invalid-t5-output",
                "form_id": "T5",
                "edition_id": t5_manifest["edition"],
                "language": language,
                "template": str(t5_pdf),
                "output": str(rejected_schedule),
                "values": {t5_box_13["field_id"]: "10.00"},
            }],
        })
    assert not rejected_return.exists()
    assert not rejected_schedule.exists()
    line30100_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "30100"
    ]
    assert any(
        reference["target_form_id"] == "T1"
        and reference["target_identifier"] == "30100"
        and reference["relationship"] == "writes_to"
        for reference in line30100_references
    )
    line31400_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "31400"
    ]
    assert any(
        reference["target_form_id"] == "T4RSP"
        and reference["target_identifier"] == "16"
        and reference["target_identifier_kind"] == "box"
        and reference["relationship"] == "supported_by"
        for reference in line31400_references
    )
    line22100_references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "22100"
    ]
    assert any(
        reference["target_form_id"] == "T1"
        and reference["target_identifier"] == "22100"
        and reference["relationship"] == "writes_to"
        for reference in line22100_references
    )
    line22100_total = next(
        field for field in line22100_fields if field["printed_identifier"] == "worksheet_22100_line_04"
    )
    line22100_rule = next(
        rule for rule in worksheet["rules"]
        if rule["source_template_path"] == line22100_total["source_template_path"]
        and rule["rule_kind"] == "calculation_instruction"
    )
    assert line22100_rule["logic_status"] == "written_only"
    assert ("Add lines 1 to 3" in line22100_rule["rule_text"] if language == "en"
            else "Additionnez les lignes 1 à 3" in line22100_rule["rule_text"])
    assert any(
        target["field_id"] == line22100_total["field_id"]
        and target["relationship"] == "applies_to_field"
        for target in line22100_rule["field_targets"]
    )
    assert t1_package_output["generated_documents"][0]["readback"] == {
        return_fields["10100"]["field_id"]: "40000.00",
        return_fields["12010"]["field_id"]: "234.56",
        return_fields["12000"]["field_id"]: "1234.56",
        return_fields["12100"]["field_id"]: "321.00",
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_federal_worksheet_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Read all 226 worksheet fields and roundtrip all 195 writable values."""
    pdf = SOURCES / f"5000-d1-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"federal-worksheet-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5000-D1", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 226
    readonly = [field for field in fields if field["access"] == "readOnly"
                or field["binding_status"].startswith("candidate_read_only")]
    writable = [field for field in fields if field not in readonly]
    assert len(writable) == 195 and len(readonly) == 31
    assert all(field["description"] and field["widgets"] for field in fields)
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 226
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 226 and blank["issues"] == []

    values = {field["field_id"]: _worksheet_cli_value(field, index)
              for index, field in enumerate(writable)}
    assert len(values) == 195
    values_path = tmp_path / f"federal-worksheet-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"federal-worksheet-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-D1", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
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

    rejected_values = {readonly[0]["field_id"]: "1.00"}
    rejected_path = tmp_path / f"federal-worksheet-readonly-{language}.json"
    rejected_path.write_text(json.dumps(rejected_values), encoding="utf-8")
    rejected_output = tmp_path / f"federal-worksheet-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_path,
                   "--output", rejected_output, "--form", "5000-D1",
                   "--edition", manifest["edition"], "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_federal_worksheet_scope_rejects_manifest_drift(tmp_path, language, suffix):
    pdf = SOURCES / f"5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["unresolved_xfa_field_count"] -= 1
    with pytest.raises(ValueError, match="unresolved_xfa_field_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"federal-worksheet-bad-scope-{language}.sqlite")
