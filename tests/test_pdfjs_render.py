"""Optional independent-renderer appearance check for a real CRA XFA field."""

import json
import hashlib
import ctypes.util
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pypdf import PdfReader, PdfWriter
from cra_forms.batch import ingest_tree
from cra_forms.catalog import describe_form
from cra_forms.generic_intake import describe_intake, ingest_unclassified_pdf
from cra_forms.intake_coverage import intake_coverage_report
from cra_forms.generic_runtime import fill_intake_document, fill_intake_xfa_fields, read_intake_xfa_fields
from cra_forms.bilingual_xfa_pairs import (
    build_bilingual_xfa_fill_request, draft_bilingual_xfa_mappings,
    suggest_bilingual_xfa_pairs,
)
from cra_forms.ingest import ingest_pdf
from cra_forms.geometry_ingest import promote_intake_xfa_geometry
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
MANIFEST_PATH = ROOT / "data/sources/t2/t2-fill-26e.manifest.json"
PDF_PATH = ROOT / "data/sources/t2/t2-fill-26e.pdf"
FIELD_ID = "T2:T2-2025-and-later-2026-05-04:line:011:0:text"
PDF_FIELD_PATH = "form1.Page1.ID_Sub.Left_sub.Field_011"
T2SCH1_FIELD_PATH = "form1[0].Page1[0].P1_content[0].Line_101[0].Input_101[0]"
T1135_FIXTURES = {
    "en": ROOT / "data/sources/t1135/t1135-fill-23e.pdf",
    "fr": ROOT / "data/sources/t1135/t1135-fill-23f.pdf",
}
T2_FIXTURES = {
    "en": ROOT / "data/sources/t2/t2-fill-26e.pdf",
    "fr": ROOT / "data/sources/t2/t2-fill-26f.pdf",
}
T2SCH50_FIXTURES = {
    language: next((ROOT / f"data/sources/t2-indexed/T2SCH50/{language}").glob("*.pdf"))
    for language in ("en", "fr")
}
T1_NATIONAL_FIXTURES = {
    "en": ROOT / "data/sources/t1-national/5000-r-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-national/5000-r-fill-25f.pdf",
}
T1_FIXTURES = {
    "en": ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-ontario/5006-r-fill-25f.pdf",
}
ON428_FIXTURES = {
    "en": ROOT / "data/sources/t1-ontario/5006-c-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-ontario/5006-c-fill-25f.pdf",
}
ALBERTA_T1_FIXTURES = {
    "en": ROOT / "data/sources/t1-alberta/5009-r-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-alberta/5009-r-fill-25f.pdf",
}
ALBERTA_ON428_FIXTURES = {
    "en": ROOT / "data/sources/t1-alberta/5009-c-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-alberta/5009-c-fill-25f.pdf",
}
ALBERTA_WORKSHEET_FIXTURES = {
    "en": ROOT / "data/sources/t1-alberta/5009-d-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-alberta/5009-d-fill-25f.pdf",
}
BC_T1_FIXTURES = {
    "en": ROOT / "data/sources/t1-bc/5010-c-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-bc/5010-c-fill-25f.pdf",
}
BC_T1_LINE_1_FIELD_ID = "5010-C:5010-C-2025-British-Columbia:line:1:0:decimal"
BC_T1_LINE_1_PDF_PATH = "form1[0].Page1[0].PartA[0].Line1[0].Amount[0]"
BC_5010R_FIXTURES = {
    "en": ROOT / "data/sources/t1-bc/artifacts/pdfs/bb5f70aaa8293be13ebca811c88dbaf749a133112d48b04317b6326e9b2bee8b.pdf",
    "fr": ROOT / "data/sources/t1-bc/artifacts/pdfs/1f69e425887497c20631b4e6edcbf83088c98ae15893b2a899c8dc43568bd7ef.pdf",
}


def _persist_t1135_pdfjs_evidence(language: str, category: str, key: str, report: dict) -> None:
    """Optionally save verified T1135 renderer reports for source-tree replay."""
    output_root = os.environ.get("CRA_PDFJS_EVIDENCE_DIR")
    if not output_root:
        return
    report_path = Path(output_root) / "pdfjs" / language / category / f"{key}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8",
    )


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t2_line_011_is_visible_after_fill_in_pdfjs(tmp_path):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(PDF_PATH, manifest, database)
    output = tmp_path / "t2-filled.pdf"
    fill_form(
        PDF_PATH,
        {FIELD_ID: "123 Example Street"},
        output,
        database,
        "T2",
        manifest["edition"],
        "en",
    )
    screenshot = tmp_path / "line-011.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm",
            "run",
            "--silent",
            "render-check",
            "--",
            "--baseline-pdf",
            str(PDF_PATH),
            "--pdf",
            str(output),
            "--field-name",
            PDF_FIELD_PATH,
            "--expected",
            "123 Example Street",
            "--screenshot",
            str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "123 Example Street"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", (("en", "e"), ("fr", "f")))
def test_t776_area_a_to_e_charts_a_b_and_area_g_render_bilingually(tmp_path, language, suffix):
    """Verify all mapped Area A row slices visibly roundtrip in PDF.js."""
    base = ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}"
    pdf = base.with_suffix(".pdf")
    manifest = json.loads(base.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t776-class-number-{language}.sqlite"
    digest = ingest_pdf(pdf, manifest, database)["sha256"]
    values = {
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_class_number_row_1:0:text": "10.1",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_ucc_start_of_year_row_1:0:decimal": "1200.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_cost_of_additions_row_1:0:decimal": "3500.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_1:0:decimal": "800.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_1:0:decimal": "250.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1:0:decimal": "100.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1:0:decimal": "4450.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_ucc_of_dieps_row_1:0:decimal": "700.00",
        "T776:T776-2025:field_key:"
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1:0:decimal": "500.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_1:0:decimal": "3000.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_1:0:decimal": "450.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_1:0:decimal": "250.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_1:0:decimal": "3950.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_1:0:decimal": "725.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_1:0:decimal": "175.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_1:0:decimal": "275.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_1:0:decimal": "120.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_half_year_rule_adjustment_row_1:0:decimal": "550.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_base_amount_for_cca_row_1:0:decimal": "3720.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_cca_rate_row_1:0:percentage": "10.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_available_cca_for_year_row_1:0:decimal": "870.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_non_compliant_cca_amount_row_1:0:decimal": "0.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_cca_claim_for_year_row_1:0:decimal": "870.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_end_of_year_row_1:0:decimal": "3580.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_class_number_row_2:0:text": "10.2",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_start_of_year_row_2:0:decimal": "900.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_cost_of_additions_row_2:0:decimal": "2000.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_dieps_cost_of_additions_row_2:0:decimal": "500.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_proceeds_of_dispositions_row_2:0:decimal": "150.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2:0:decimal": "50.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2:0:decimal": "2750.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_of_dieps_row_2:0:decimal": "450.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2:0:decimal": "300.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_class_number_row_3:0:text": "10.3",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_start_of_year_row_3:0:decimal": "750.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_cost_of_additions_row_3:0:decimal": "1800.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_dieps_cost_of_additions_row_3:0:decimal": "400.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_proceeds_of_dispositions_row_3:0:decimal": "125.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_3:0:decimal": "25.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_3:0:decimal": "2425.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_ucc_of_dieps_row_3:0:decimal": "375.00",
        "T776:T776-2025:field_key:capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_3:0:decimal": "200.00",
    }
    repeated_columns = {
        10: "remaining_additions_after_immediate_expensing",
        11: "remaining_additions_aiips_or_zevs_before_2025",
        12: "remaining_additions_riips_or_zevs_after_2024",
        13: "ucc_after_immediate_expensing",
        14: "proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions",
        15: "ucc_adjustment_for_aiips_zevs_before_2025",
        16: "proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024",
        17: "ucc_adjustment_for_riips_zevs_after_2024",
        18: "half_year_rule_adjustment",
        19: "base_amount_for_cca",
        20: "cca_rate",
        21: "available_cca_for_year",
        22: "non_compliant_cca_amount",
        23: "cca_claim_for_year",
        24: "ucc_end_of_year",
    }
    for row in (2, 3):
        for column, semantic_suffix in repeated_columns.items():
            value_type = "percentage" if column == 20 else "decimal"
            field_id = (
                "T776:T776-2025:field_key:"
                f"capital_cost_allowance_area_a_{semantic_suffix}_row_{row}:0:{value_type}"
            )
            values[field_id] = f"{row * 100 + column}.00"
    row4_columns = {
        1: "class_number",
        2: "ucc_start_of_year",
        3: "cost_of_additions",
        4: "dieps_cost_of_additions",
        5: "proceeds_of_dispositions",
        6: "dieps_proceeds_of_dispositions",
        7: "ucc_after_additions_and_dispositions",
        8: "ucc_of_dieps",
        9: "immediate_expensing_for_dieps",
        **repeated_columns,
    }
    for row in (4, 5, 6):
        for column, semantic_suffix in row4_columns.items():
            value_type = "text" if column == 1 else (
                "percentage" if column == 20 else "decimal"
            )
            field_id = (
                "T776:T776-2025:field_key:"
                f"capital_cost_allowance_area_a_{semantic_suffix}_row_{row}:0:{value_type}"
            )
            values[field_id] = (
                f"10.{row}" if column == 1 else f"{row * 100 + column * 123}.00"
            )
    additions_columns = (
        "class_number", "property_details", "total_cost", "personal_portion",
        "rental_portion",
    )
    for area, category in (("b", "equipment"), ("c", "building")):
        for row in range(1, 4):
            for column, semantic_suffix in enumerate(additions_columns, start=1):
                value_type = "text" if column <= 2 else "decimal"
                semantic_key = (
                    f"capital_cost_allowance_area_{area}_{category}_additions_"
                    f"{semantic_suffix}_row_{row}"
                )
                field_id = (
                    f"T776:T776-2025:field_key:{semantic_key}:0:{value_type}"
                )
                values[field_id] = (
                    f"Class {row}.{area.upper()}" if column == 1
                    else f"Property details {row} {area.upper()}" if column == 2
                    else f"{row * 100 + column * 17}.00"
                )
    for area, category in (("d", "equipment"), ("e", "building")):
        for row in range(1, 4):
            for column, semantic_suffix in enumerate((
                "class_number", "property_details", "proceeds_of_disposition",
                "personal_portion", "rental_portion",
            ), start=1):
                value_type = "text" if column <= 2 else "decimal"
                semantic_key = (
                    f"capital_cost_allowance_area_{area}_{category}_dispositions_"
                    f"{semantic_suffix}_row_{row}"
                )
                field_id = (
                    f"T776:T776-2025:field_key:{semantic_key}:0:{value_type}"
                )
                values[field_id] = (
                    f"Class {row}.{area.upper()}" if column == 1
                    else f"Disposition details {row} {area.upper()}" if column == 2
                    else f"{row * 100 + column * 19}.00"
                )
    chart_a_columns = (
        ("rental_property_address", "text"),
        ("rental_property_unit_number", "text"),
        ("related_line_9365_amount", "decimal"),
        ("non_compliant_short_term_rental_days", "integer"),
        ("short_term_rental_days", "integer"),
        ("non_compliant_amount", "decimal"),
    )
    for row in range(1, 10):
        for column, value_type in chart_a_columns:
            semantic_key = f"t776_short_term_rental_chart_a_{column}_row_{row}"
            field_id = f"T776:T776-2025:field_key:{semantic_key}:0:{value_type}"
            values[field_id] = (
                f"{row} Example Unit" if value_type == "text"
                else str(row * 10 + 2) if value_type == "integer"
                else f"{row * 100 + 25}.00"
            )
    chart_b_columns = (
        ("class_number", "text"),
        ("rental_property_address", "text"),
        ("rental_property_unit_number", "text"),
        ("related_available_cca_amount", "decimal"),
        ("non_compliant_short_term_rental_days", "integer"),
        ("short_term_rental_days", "integer"),
        ("non_compliant_amount", "decimal"),
    )
    for row in range(1, 10):
        for column, value_type in chart_b_columns:
            semantic_key = f"t776_capital_cost_allowance_chart_b_{column}_row_{row}"
            field_id = f"T776:T776-2025:field_key:{semantic_key}:0:{value_type}"
            values[field_id] = (
                f"Class {row}" if column == "class_number"
                else f"{row} Example Rental Unit" if value_type == "text"
                else str(row * 10 + 3) if value_type == "integer"
                else f"{row * 100 + 35}.00"
            )
    area_g_columns = (
        ("eligible_person_or_partnership_name", "text"),
        ("identification_number", "text"),
        ("allocated_percentage", "percentage"),
    )
    for row in range(1, 9):
        for column, value_type in area_g_columns:
            semantic_key = f"area_g_agreement_allocation_{column}_row_{row}"
            field_id = f"T776:T776-2025:field_key:{semantic_key}:0:{value_type}"
            values[field_id] = (
                f"Eligible partnership {row}" if column != "allocated_percentage"
                else f"{row * 5}.00"
            )
    for semantic_key, value_type, value in (
        ("area_g_total_percentage_assigned", "percentage", "100.00"),
        ("area_g_allocated_immediate_expensing_limit_amount", "decimal", "1500000.00"),
    ):
        field_id = f"T776:T776-2025:field_key:{semantic_key}:0:{value_type}"
        values[field_id] = value
    assert len(values) == 347
    with sqlite3.connect(database) as db:
        pdf_names = {
            field_id: db.execute(
                "SELECT w.field_name FROM field_binding_widgets b JOIN widgets w "
                "ON w.sha256=b.sha256 AND w.widget_index=b.widget_index "
                "WHERE b.field_id=? AND b.sha256=?",
                (field_id, digest),
            ).fetchone()[0]
            for field_id in values
        }
    output = tmp_path / f"t776-class-number-filled-{language}.pdf"
    filled = fill_form(
        pdf, values, output, database, "T776", manifest["edition"], language,
    )
    assert filled["readback"] == values
    for field_id, expected_value in values.items():
        field_name = field_id.split(":")[3]
        screenshot = tmp_path / f"t776-area-a-{language}-{field_name}.png"
        rendered = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(output),
                "--field-name", pdf_names[field_id], "--expected", expected_value,
                "--screenshot", str(screenshot),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True,
            text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "Mozilla PDF.js"
        assert report["template_sha256"] == digest
        assert report["baseline_display_value"] == ""
        assert report["value"] == expected_value
        assert report["visible"] is True
        assert report["appearance_status"] == "visible_value_matched"
        assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_generic_t1_text_and_line_candidates_are_visible_after_fill(tmp_path, language):
    """Independently render manifest-free text and printed-line candidates on T1."""
    pdf = T1_NATIONAL_FIXTURES[language]
    database = tmp_path / f"t1-generic-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="5000-R", source_title="Income Tax and Benefit Return",
        source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = {
        "first_name": next(
            field for field in description["field_candidates"]
            if field["source_ref"] == "form1.Page1.Identification.ID_FirstNameInitial"
        ),
        "last_name": next(
            field for field in description["field_candidates"]
            if field["source_ref"] == "form1.Page1.Identification.ID_LastName"
        ),
        "province": next(
            field for field in description["field_candidates"]
            if field["source_ref"] == "form1.Page1.Identification.Prov_DropDown"
        ),
        "employment_income": next(
            field for field in description["field_candidates"]
            if field["printed_identifier"] == "10100"
            and field["identifier_kind"] == "line"
            and field["value_type_candidate"] == "decimal"
        ),
    }
    values = {
        candidates["first_name"]["candidate_id"]: "Visible",
        candidates["last_name"]["candidate_id"]: "T1 Pipeline",
        candidates["province"]["candidate_id"]: "BC" if language == "en" else "1",
        candidates["employment_income"]["candidate_id"]: "1234.56",
    }
    for candidate in candidates.values():
        assert candidate["review_status"] == "review_required"
        assert candidate["localization"]["language"] == language
    output = tmp_path / f"t1-generic-filled-{language}.pdf"
    fill_result = fill_intake_document(
        pdf, database, digest, values, output,
    )
    assert {item["candidate_id"]: item["readback_value"]
            for item in fill_result["written"]} == values
    expected_fields = [
        {
            "field_name": candidate["native_pdf_field_candidates"][0],
            "expected_value": values[candidate["candidate_id"]],
            "expected_initial_value": " " if candidate is candidates["province"] else "",
            "page_index": candidate["widget_candidates"][0]["page_index"],
        }
        for candidate in candidates.values()
    ]
    expected_fields.sort(key=lambda item: item["page_index"])
    expected_path = tmp_path / f"t1-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 4
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])
    assert {field["field_name"]: field["value"] for field in report["fields"]} == {
        item["field_name"]: item["expected_value"] for item in expected_fields
    }


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t5007_boxes_10_and_11_render_bilingually(tmp_path, language):
    """Independently render two generic XFA candidates from a new CRA T1 input."""
    suffix = "e" if language == "en" else "f"
    pdf = ROOT / f"data/sources/t5007/t5007-fill-26{suffix}.pdf"
    source = json.loads((ROOT / "data/sources/t5007/source.json").read_text(encoding="utf-8"))
    source_language = source["languages"][language]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == source_language["pdf_sha256"]
    database = tmp_path / f"t5007-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T5007", source_title=source_language["title"],
        source_landing_url=source_language["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = {
        box: next(field for field in description["field_candidates"]
                  if field["printed_identifier"] == box
                  and field["value_type_candidate"] == "decimal"
                  and "slip1" in field["source_ref"].casefold())
        for box in ("10", "11")
    }
    values = {field["candidate_id"]: value for field, value in zip(
        candidates.values(), ("1234.56", "0.00"), strict=True,
    )}
    for field in candidates.values():
        assert field["review_status"] == "review_required"
        assert field["widget_candidates"][0]["display_bbox"]
    output = tmp_path / f"t5007-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected_fields = []
    for field in candidates.values():
        widget = field["widget_candidates"][0]
        expected_fields.append({
            "field_name": field["native_pdf_field_candidates"][0],
            "expected_value": values[field["candidate_id"]],
            "page_index": widget["page_index"],
        })
    expected_fields.sort(key=lambda item: item["page_index"])
    expected_path = tmp_path / f"t5007-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 2
    assert report["appearance_status"] == "all_expected_values_visible"
    assert {field["field_name"]: field["value"] for field in report["fields"]} == {
        item["field_name"]: item["expected_value"] for item in expected_fields
    }


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule16_fields_render_bilingually(tmp_path, language):
    """Confirm a new generic T2 identity/amount slice appears in PDF.js output."""
    source_dir = ROOT / f"data/sources/t2-indexed/T2SCH16/{language}"
    manifest = json.loads(next(source_dir.glob("*.manifest.json")).read_text(encoding="utf-8"))
    pdf = next(source_dir.glob("*.pdf"))
    database = tmp_path / f"t2sch16-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2SCH16", source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    source_paths = (
        "form1.Page1.Ident_bar.Corp_name",
        "form1.Page1.Ident_bar.BN",
        "form1.Page1.Part1_content.Prt1_Tbl_sf.Table1.Row1.Amt_Ln_101",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == source_path)
        for source_path in source_paths
    ]
    values = dict(zip(
        (field["candidate_id"] for field in candidates),
        ("Example Cooperative", "123456789RC0001", "1234.56"), strict=True,
    ))
    output = tmp_path / f"t2sch16-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {item["candidate_id"]: item["readback_value"] for item in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t2sch16-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule101_all_writable_fields_render_bilingually(tmp_path, language):
    source_dir = ROOT / f"data/sources/t2-indexed/T2SCH101/{language}"
    manifest = json.loads(next(source_dir.glob("*.manifest.json")).read_text(encoding="utf-8"))
    pdf = next(source_dir.glob("*.pdf"))
    database = tmp_path / f"t2sch101-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2SCH101", source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    writable = {
        candidate_id: field for candidate_id, field in candidates.items()
        if len(field["widget_candidates"]) == 1
        and field["value_type_candidate"] in {"text", "identifier", "decimal", "date"}
        and field["access_candidate"] != "readOnly"
    }
    assert len(writable) == 220
    example_path = ROOT / f"specs/examples/t2sch101-generic-fill.{language}.json"
    examples = json.loads(example_path.read_text(encoding="utf-8"))["values"]
    values = {}
    for candidate_id, field in writable.items():
        value_type = field["value_type_candidate"]
        if candidate_id in examples:
            value = examples[candidate_id]
        elif value_type == "decimal":
            value = "1234.56"
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "text":
            value = "Synthetic T2 input"
        else:
            value = "0100"
        values[candidate_id] = value
    output = tmp_path / f"t2sch101-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {item["candidate_id"]: item["readback_value"] for item in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "widget_index": field["widget_candidates"][0]["control_index"],
        "expected_value": (
            values[candidate_id].replace("-", "")
            if field["value_type_candidate"] == "date"
            and field.get("format_picture") == "text{99999999}"
            else values[candidate_id]
        ),
    } for candidate_id, field in writable.items()]
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch101-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 220
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule301_identity_and_amount_render_bilingually(tmp_path, language):
    """Verify generic XFA writes for T2SCH301 are visible in independent PDF.js output."""
    form_id = "T2SCH301"
    source_dir = ROOT / f"data/sources/t2-indexed/{form_id}/{language}"
    manifest_path = source_dir / "T2SCH301-CRA-t2sch301-fill-10.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = source_dir / "T2SCH301-CRA-t2sch301-fill-10.pdf"
    database = tmp_path / f"t2sch301-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id=form_id, source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    source_paths = (
        "form1.Page1.CorpInfo_Sub.NameOfCorp_TextField",
        "form1.Page1.CorpInfo_Sub.BusinessNumber",
        "form1.Page1.Calculation_Sub.Line103_Sub.AmountA_Box",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == source_path)
        for source_path in source_paths
    ]
    assert [field["value_type_candidate"] for field in candidates] == [
        "text", "identifier", "decimal",
    ]
    values = dict(zip(
        (field["candidate_id"] for field in candidates),
        ("Example Corporation", "123456789RC0001", "1234.56"), strict=True,
    ))
    output = tmp_path / f"t2sch301-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected_fields = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t2sch301-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule6_fields_render_bilingually(tmp_path, language):
    """Verify disposition and no-bind summary writes appear in independent PDF.js output."""
    form_id = "T2SCH6"
    source_dir = ROOT / f"data/sources/t2-indexed/{form_id}/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    request_path = ROOT / f"specs/examples/t2sch6-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert request["template_sha256"] == digest == manifest["sha256"]
    database = tmp_path / f"t2sch6-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id=form_id, source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    values = request["values"]
    output = tmp_path / f"t2sch6-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected_fields = [{
        "field_name": candidates[field_id]["native_pdf_field_candidates"][0],
        "page_index": candidates[field_id]["widget_candidates"][0]["page_index"],
        "expected_value": (
            value.replace("-", "")
            if candidates[field_id]["value_type_candidate"] == "date"
            and candidates[field_id].get("format_picture") == "text{99999999}"
            else value
        ),
    } for field_id, value in values.items()]
    expected_path = tmp_path / f"t2sch6-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == len(values)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule17_three_page_fields_render_bilingually(tmp_path, language):
    """Check table and tax inputs across all three pages in independent PDF.js output."""
    form_id = "T2SCH17"
    source_dir = ROOT / f"data/sources/t2-indexed/{form_id}/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    request_path = ROOT / f"specs/examples/t2sch17-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert request["template_sha256"] == digest == manifest["sha256"]
    database = tmp_path / f"t2sch17-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id=form_id, source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    values = request["values"]
    output = tmp_path / f"t2sch17-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {item["candidate_id"]: item["readback_value"]
            for item in filled["written"]} == values
    expected_fields = [{
        "field_name": candidates[field_id]["native_pdf_field_candidates"][0],
        "page_index": candidates[field_id]["widget_candidates"][0]["page_index"],
        "expected_value": value,
    } for field_id, value in values.items()]
    expected_fields.sort(key=lambda item: item["page_index"])
    assert {field["page_index"] for field in expected_fields} == {0, 1, 2}
    expected_path = tmp_path / f"t2sch17-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == len(values)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule502_three_page_credit_renders_bilingually(tmp_path, language):
    """Check Schedule 502's selected page 1–3 inputs in independent PDF.js output."""
    form_id = "T2SCH502"
    source_dir = ROOT / f"data/sources/t2-indexed/{form_id}/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    request_path = ROOT / f"specs/examples/t2sch502-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert request["template_sha256"] == digest == manifest["sha256"]
    database = tmp_path / f"t2sch502-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id=form_id, source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    values = request["values"]
    output = tmp_path / f"t2sch502-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {item["candidate_id"]: item["readback_value"]
            for item in filled["written"]} == values
    expected_fields = [{
        "field_name": candidates[field_id]["native_pdf_field_candidates"][0],
        "page_index": candidates[field_id]["widget_candidates"][0]["page_index"],
        "expected_value": (
            value.replace("-", "")
            if candidates[field_id]["value_type_candidate"] == "date"
            and candidates[field_id].get("format_picture") == "text{99999999}"
            else value
        ),
    } for field_id, value in values.items()]
    expected_fields.sort(key=lambda item: item["page_index"])
    assert {field["page_index"] for field in expected_fields} == {0, 1, 2}
    expected_path = tmp_path / f"t2sch502-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == len(values)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2201_identity_fields_render_bilingually(tmp_path, language):
    """Check the T2201 generic XFA fill appears in independent PDF.js renders."""
    source = json.loads(
        (ROOT / "data/sources/t1-supporting/t2201/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t2201-generic-render-{language}.sqlite"
    ingest = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2201", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert ingest["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1_PartA1.PartA_Q1_sf.PartA_Q1_FirstName",
        "form1.Page1_PartA1.PartA_Q1_sf.PartA_Q1_LastName",
        "form1.Page1_PartA1.PartA_Q1_sf.PartA_Q1_City",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    values = dict(zip(
        (field["candidate_id"] for field in candidates),
        ("Alex", "Example", "Ottawa"), strict=True,
    ))
    output = tmp_path / f"t2201-generic-filled-{language}.pdf"
    fill_result = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t2201-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t4_slip_boxes_render_bilingually(tmp_path, language):
    """Check the current T4 generic box fill is visible in independent PDF.js renders."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t4-generic-render-{language}.sqlite"
    ingest = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert ingest["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.EmployersName.Slip1EmployersName",
        "form1.Page1.Slip1.EmployersAccount.Slip1Box54",
        "form1.Page1.Slip1.Box14.Slip1Box14",
        "form1.Page1.Slip1.Box22.Slip1Box22",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t4-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert set(values) == {field["candidate_id"] for field in candidates}
    output = tmp_path / f"t4-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t4-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 4
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t4a_slip_boxes_render_bilingually(tmp_path, language):
    """Check the current T4A payer and pension/tax amount fields render visibly."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4a/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t4a-generic-render-{language}.sqlite"
    ingest = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4A", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert ingest["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.EmployersName.Slip1EmployersName",
        "form1.Page1.Slip1.Line16.Slip1Line16",
        "form1.Page1.Slip1.Line22.Slip1Line22",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t4a-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert set(values) == {field["candidate_id"] for field in candidates}
    output = tmp_path / f"t4a-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t4a-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t4fhsa_boxes_render_bilingually(tmp_path, language):
    """Check generic FHSA payer and taxpayer amount-box values in PDF.js."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4fhsa/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t4fhsa-generic-render-{language}.sqlite"
    ingest = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4FHSA", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert ingest["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.Background.Box18.Slip1Box18",
        "form1.Page1.Slip1.Background.Box20.Slip1Box20",
        "form1.Page1.Slip1.Background.Box30.Slip1Box30",
        "form1.Page1.Slip1.Background.Box60.Slip1Box60",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t4fhsa-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert set(values) == {field["candidate_id"] for field in candidates}
    output = tmp_path / f"t4fhsa-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t4fhsa-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 4
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t4rsp_boxes_render_bilingually(tmp_path, language):
    """Verify generic RRSP payer and amount-box values are visible in PDF.js."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4rsp/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t4rsp-generic-render-{language}.sqlite"
    ingest = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4RSP", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert ingest["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.Background.Box22.Slip1Box22",
        "form1.Page1.Slip1.Background.Box30.Slip1Box30",
        "form1.Page1.Slip1.Background.Box60.Slip1Box60",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t4rsp-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert set(values) == {field["candidate_id"] for field in candidates}
    output = tmp_path / f"t4rsp-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t4rsp-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t4rif_boxes_render_bilingually(tmp_path, language):
    """Verify generic RRIF payer and amount-box values render in PDF.js."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4rif/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t4rif-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4RIF", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.Background.Box16.Slip1Box16",
        "form1.Page1.Slip1.Background.Box28.Slip1Box28",
        "form1.Page1.Slip1.Background.Box60.Slip1Box60",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t4rif-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert {field["candidate_id"] for field in candidates} == set(values)
    output = tmp_path / f"t4rif-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t4rif-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t5008_transaction_fields_render_bilingually(tmp_path, language):
    """Verify generic T5008 security and disposition values render in PDF.js."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t5008/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t5008-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T5008", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = [
        field for field in description["field_candidates"]
        if field["source_ref"].startswith("form1.Page1.Slip")
        and any(f".Box{box}." in field["source_ref"] for box in (16, 18, 20, 21))
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t5008-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert len(candidates) == 12
    box_to_value = {
        box: values[field_id]
        for field_id, box in (("xfa:00010", "16"), ("xfa:00012", "18"),
                              ("xfa:00014", "20"), ("xfa:00015", "21"))
    }
    assert all(".Slip1." in field["source_ref"] for field in candidates
               if field["candidate_id"] in values)
    assert {field["candidate_id"] for field in candidates
            if ".Slip1." in field["source_ref"]} == set(values)
    output = tmp_path / f"t5008-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = []
    for field in candidates:
        box = next(number for number in box_to_value
                   if f".Box{number}." in field["source_ref"])
        expected.append({
            "field_name": field["native_pdf_field_candidates"][0],
            "page_index": field["widget_candidates"][0]["page_index"],
            "expected_value": box_to_value[box],
        })
    expected_path = tmp_path / f"t5008-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 12
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2202_certificate_fields_render_bilingually(tmp_path, language):
    """Verify generic student, session-date, and tuition inputs render on both copies."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t2202/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t2202-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2202", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    part2_account_group = "Part1_15" if language == "fr" else "Part1_box15"
    source_refs = (
        "form1.Page1.Part1_form.Year.Slip1Year",
        "form1.Page1.Part1_form.Part1_Form.Part1_Name_Address.Part1_Name_Address",
        "form1.Page1.Part1_form.Part1_Form.Part1_box13.Part1_box13_nameProgram",
        "form1.Page1.Part1_form.Part1_Form.Part1_box14.Part1_box14_StudentNumber",
        "form1.Page1.Part1_form.Part1_Form.Part1_15.Account_Number_RT1",
        "form1.Page1.Part1_form.Part1_Form.Part1_15.Account_Number_RT",
        "form1.Page1.Part1_form.Part1_Form.Part1_15.Account_Number_RT2",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.box21_row1",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.box22_row1",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.box23_row1",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.Row1_Date_1",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.Row1_Date_2",
        "form1.Page1.Part2_form.Year.Slip1Year",
        "form1.Page1.Part2_form.Part1_Form.Part1_Name_Address.Part1_Name_Address",
        "form1.Page1.Part2_form.Part1_Form.Part1_box13.Part1_box13_nameProgram",
        "form1.Page1.Part2_form.Part1_Form.Part1_box14.Part1_box14_StudentNumber",
        f"form1.Page1.Part2_form.Part1_Form.{part2_account_group}.Account_Number_RT1",
        f"form1.Page1.Part2_form.Part1_Form.{part2_account_group}.Account_Number_RT",
        f"form1.Page1.Part2_form.Part1_Form.{part2_account_group}.Account_Number_RT2",
        "form1.Page1.Part2_form.Part1_Form.Part1_session1.box21_row1",
        "form1.Page1.Part2_form.Part1_Form.Part1_session1.box22_row1",
        "form1.Page1.Part2_form.Part1_Form.Part1_session1.box23_row1",
        "form1.Page1.Part2_form.Part1_Form.Part1_session1.Row1_Date_1",
        "form1.Page1.Part2_form.Part1_Form.Part1_session1.Row1_Date_2",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == source_ref)
        for source_ref in source_refs
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t2202-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert len(candidates) == 24
    output = tmp_path / f"t2202-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    by_box = {
        "Slip1Year": values["xfa:00001"],
        "Part1_Name_Address": values["xfa:00002"],
        "Part1_box13_nameProgram": values["xfa:00005"],
        "Part1_box14_StudentNumber": values["xfa:00006"],
        "Account_Number_RT1": values["xfa:00007"],
        "Account_Number_RT": values["xfa:00008"],
        "Account_Number_RT2": values["xfa:00009"],
        "box21_row1": values["xfa:00015"],
        "box22_row1": values["xfa:00016"],
        "box23_row1": values["xfa:00017"],
        "Row1_Date_1": values["xfa:00013"],
        "Row1_Date_2": values["xfa:00014"],
    }
    expected = []
    for field in candidates:
        value = next(value for suffix, value in by_box.items()
                     if field["source_ref"].endswith(suffix))
        expected.append({
            "field_name": field["native_pdf_field_candidates"][0],
            "page_index": field["widget_candidates"][0]["page_index"],
            "expected_value": value,
                "visibility_required": "Part2_form" not in field["source_ref"],
        })
    expected_path = tmp_path / f"t2202-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 24
    assert report["appearance_status"] == "expected_values_match_with_hidden_controls"
    assert all(field["visible"] for field in report["fields"][:12])
    assert not any(field["visible"] for field in report["fields"][12:])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t4e_boxes_render_bilingually(tmp_path, language):
    """Verify generic T4E payer and benefits values render in PDF.js."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4e/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t4e-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4E", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.Box14.Slip1Box14",
        "form1.Page1.Slip1.Box22.Slip1Box22",
        "form1.Page1.Slip1.PayersName.Slip1PayersName",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t4e-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert {field["candidate_id"] for field in candidates} == set(values)
    output = tmp_path / f"t4e-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t4e-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule16_all_mapped_fields_render_bilingually(tmp_path, language):
    """Verify visible values and radio choices for all 69 writable fields."""
    form_id, edition = "T2SCH16", "T2SCH16-CRA-t2sch16-fill-26"
    source_dir = ROOT / f"data/sources/t2-indexed/{form_id}/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    database = tmp_path / f"t2sch16-all-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, form_id, language, edition)["semantic_fields"]
    assert len(fields) == 70

    values = {}
    expected = []
    decimal_index = 0
    for field in fields:
        if field.get("access") == "readOnly":
            assert field["field_id"].endswith(":amount_code:1E:1:percentage")
            value = None
        elif field["value_type"] == "boolean":
            value = field["printed_identifier"] == "150"
            widget = field["widgets"][0]
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                # In this PDF, the Yes button is the first widget (index 0).
                "expected_radio_index": 0 if value else 1,
            })
        elif field["value_type"] == "decimal":
            decimal_index += 1
            value = "0.00" if decimal_index % 2 == 0 else "1234.56"
            widget = field["widgets"][0]
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })
        elif field["value_type"] == "percentage":
            value = "45.67"
            widget = field["widgets"][0]
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })
        elif field["value_type"] == "text":
            value = "Example Cooperative"
            widget = field["widgets"][0]
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
            widget = field["widgets"][0]
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })
        elif field["value_type"] == "date":
            value = "2025-12-31"
            widget = field["widgets"][0]
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value.replace("-", ""),
            })
        else:
            raise AssertionError(f"unexpected Schedule 16 value type: {field['value_type']!r}")
        if value is not None:
            values[field["field_id"]] = value
    assert decimal_index == 61

    output = tmp_path / f"t2sch16-all-filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, form_id, edition, language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item.get("widget_index", -1)))
    expected_path = tmp_path / f"t2sch16-all-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 69
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_reviewed_t5007_fields_render_bilingually(tmp_path, language, suffix):
    """Independently render all reviewed semantic fields in the T5007 primary slip."""
    form_id, edition = "T5007", "T5007-2026"
    pdf = ROOT / f"data/sources/t5007/t5007-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t5007-reviewed-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, form_id, language, edition)
    fields = contract["semantic_fields"]
    values_by_key = {
        "box:10": "1234.56", "box:11": "0.00", "box:12": "012345678",
        "box:13": "R", "field_key:recipient_first_name": "Avery",
        "field_key:recipient_initials": "Q", "field_key:recipient_last_name": "Example",
        "field_key:recipient_address": "123 Example Rd, Ottawa ON",
        "field_key:payer_name_address": "Example Agency, Ottawa ON",
        "field_key:tax_year": "2025",
    }
    values = {}
    for field in fields:
        key = f"{field['identifier_kind']}:{field['printed_identifier']}"
        values[field["field_id"]] = values_by_key[key]
    assert len(values) == 10
    output = tmp_path / f"t5007-reviewed-filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, form_id, edition, language)
    assert filled["readback"] == values
    expected = [{
        "field_name": field["pdf_field_name_candidate"],
        "page_index": field["widgets"][0]["page_index"],
        "widget_index": field["widgets"][0]["widget_index"],
        "expected_value": values[field["field_id"]],
    } for field in fields]
    expected_path = tmp_path / f"t5007-reviewed-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 10
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t5_box13_duplicate_copies_render_bilingually(tmp_path, language):
    """Check generic Slip 1 T5 values render while retaining the three-copy relationship."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t5/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == item["pdf_sha256"]
    database = tmp_path / f"t5-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T5", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.Box13.Slip1Box13",
        "form1.Page1.Slip1.Box22.Slip1Box22",
        "form1.Page1.Slip1.PayersName.Slip1PayersName",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    assert all(field["review_status"] == "review_required" for field in candidates)
    values = json.loads(
        (ROOT / f"specs/examples/t5-generic-fill.{language}.json").read_text(encoding="utf-8")
    )["values"]
    assert {field["candidate_id"] for field in candidates} == set(values)
    output = tmp_path / f"t5-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    written = {field["candidate_id"]: field for field in filled["written"]}
    assert {field_id: field["readback_value"] for field_id, field in written.items()} == values
    assert len(written["xfa:00007"]["shared_dataset_pdf_field_names"]) == 3
    expected_fields = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t5-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), (("en", "e"), ("fr", "f")))
def test_manifest_free_t2_schedule432_rows_render_bilingually(tmp_path, language, suffix):
    """Verify generic certificate-number rows and amounts appear in PDF.js."""
    manifest_path = ROOT / f"data/sources/t2-indexed/T2SCH432/{language}/T2SCH432-CRA-t2sch432-fill-22.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t2-indexed/T2SCH432/{language}/T2SCH432-CRA-t2sch432-fill-22.pdf"
    database = tmp_path / f"t2sch432-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2SCH432", source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = [
        next(field for field in description["field_candidates"]
             if field["printed_identifier"] == box
             and field["value_type_candidate"] == value_type
             and (row is None or f".row{row}." in field["source_ref"].casefold()))
        for box, value_type, row in (
            ("100", "text", 1), ("200", "decimal", 1),
            ("100", "text", 19), ("200", "decimal", 19),
            ("300", "decimal", None),
        )
    ]
    values = dict(zip((field["candidate_id"] for field in candidates), (
        "BC-CERT-0001", "1234.56", "BC-CERT-0019", "0.00", "1234.56",
    ), strict=True))
    output = tmp_path / f"t2sch432-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected_fields = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t2sch432-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 5
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), (("en", "e"), ("fr", "f")))
def test_manifest_free_t2_schedule49_candidates_render_bilingually(tmp_path, language, suffix):
    """Check generic T2 Schedule 49 text rows and decimal visibly render."""
    manifest_path = ROOT / f"data/sources/t2-indexed/T2SCH49/{language}/T2SCH49-CRA-t2sch49-fill-26.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t2-indexed/T2SCH49/{language}/T2SCH49-CRA-t2sch49-fill-26.pdf"
    database = tmp_path / f"t2sch49-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2SCH49", source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidates = [
        next(field for field in description["field_candidates"]
             if field["printed_identifier"] == "100"
             and field.get("occurrence", 0) == 0
             and field["value_type_candidate"] == "text"
             and "row1" in field["source_ref"].casefold()),
        next(field for field in description["field_candidates"]
             if field["printed_identifier"] == "100"
             and field["value_type_candidate"] == "text"
             and "row2" in field["source_ref"].casefold()),
        next(field for field in description["field_candidates"]
             if field["printed_identifier"] == "400"
             and field["value_type_candidate"] == "decimal"
             and "row1" in field["source_ref"].casefold()),
    ]
    values = {
        candidates[0]["candidate_id"]: "Example Associated Corporation",
        candidates[1]["candidate_id"]: "Second Associated Corporation",
        candidates[2]["candidate_id"]: "1234.56",
    }
    assert all(field["review_status"] == "review_required"
               and field["widget_candidates"][0]["display_bbox"]
               for field in candidates)
    output = tmp_path / f"t2sch49-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected_fields = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t2sch49-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule525_candidates_render_bilingually(tmp_path, language):
    """Check generic corporation identity and line 190 visibly render."""
    form_id = "T2SCH525"
    edition = "T2SCH525-CRA-t2sch525-fill-17"
    pdf = ROOT / f"data/sources/t2-indexed/{form_id}/{language}/{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    database = tmp_path / f"t2sch525-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id=form_id, source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    digest = intake["sha256"]
    document = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest], cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    fields = document["field_candidates"]
    candidates = [
        next(field for field in fields
                 if field["widget_candidates"]
                 and field["widget_candidates"][0]["field_name"].endswith("Corp_Name[0]")),
        next(field for field in fields
                 if field["widget_candidates"]
                 and field["widget_candidates"][0]["field_name"].endswith("BusinessNumber[0]")),
        next(field for field in fields
             if field["printed_identifier"] == "190"
             and field["occurrence_candidate"] == 0
             and field["value_type_candidate"] == "decimal"),
    ]
    values = {
        candidates[0]["candidate_id"]: "Example Corporation" if language == "en" else "Société Exemple",
        candidates[1]["candidate_id"]: "123456789RT0001",
        candidates[2]["candidate_id"]: "1234.56",
    }
    assert all(
        candidate["review_status"] == "review_required"
        and candidate["widget_candidates"][0]["display_bbox"]
        for candidate in candidates
    )
    output = tmp_path / f"t2sch525-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected_fields = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t2sch525-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule524_native_checkbox_read_matches_pdfjs(tmp_path, language):
    """Generic shared-checkbox fill and native reads must match rendered appearance."""
    form_id = "T2SCH524"
    edition = "T2SCH524-CRA-t2sch524-fill-08"
    pdf = ROOT / f"data/sources/t2-indexed/{form_id}/{language}/{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    checked_pdf = tmp_path / f"t2sch524-option02-checked-{language}.pdf"
    reader = PdfReader(pdf)
    field_name = next(
        (name for name in reader.get_fields() if name.endswith("TypesBox_1[1]")), None,
    )
    assert field_name is not None
    writer = PdfWriter(clone_from=reader)
    for page in writer.pages:
        annotations = page.get("/Annots", [])
        if any(str(annotation.get_object().get("/T", "")).endswith("TypesBox_1[1]")
               for annotation in annotations):
            writer.update_page_form_field_values(
                page, {field_name: "/2"}, auto_regenerate=False,
            )
            break
    else:
        raise AssertionError("the target checkbox has no page annotation")
    with checked_pdf.open("wb") as stream:
        writer.write(stream)

    database = tmp_path / f"t2sch524-checkbox-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id=form_id, source_title=manifest["title"],
        source_landing_url=manifest["landing_url"], source_language=language,
    )
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", intake["sha256"]], cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    candidate = next(field for field in description["field_candidates"]
                     if field["printed_option_identifier_candidate"] == "02")
    read_result = read_intake_xfa_fields(
        checked_pdf, database, intake["sha256"], [candidate["candidate_id"]],
    )
    assert read_result["fields"][0]["value"] == "2"
    assert read_result["fields"][0]["value_source_method"] == "native_xfa_checkbox_appearance_v1"

    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(checked_pdf),
         "--field-name", field_name, "--expected-checked", "true"],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == intake["sha256"]
    assert report["checked"] is True
    assert report["appearance_status"] == "visible_checkbox_state_matched"

    option_03 = next(field for field in description["field_candidates"]
                     if field["printed_option_identifier_candidate"] == "03")
    filled_pdf = tmp_path / f"t2sch524-option03-filled-{language}.pdf"
    fill_result = fill_intake_document(
        pdf, database, intake["sha256"], {option_03["candidate_id"]: "3"}, filled_pdf,
    )
    assert fill_result["written"][0]["readback_value"] == "3"
    option_03_name = option_03["widget_candidates"][0]["field_name"]
    filled_render = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(filled_pdf),
         "--field-name", option_03_name, "--expected-checked", "true"],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert filled_render.returncode == 0, filled_render.stderr
    filled_report = json.loads(filled_render.stdout)
    assert filled_report["renderer"] == "Mozilla PDF.js"
    assert filled_report["template_sha256"] == intake["sha256"]
    assert filled_report["checked"] is True
    assert filled_report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_reviewed_t2_schedule49_line495_renders_bilingually(tmp_path, language):
    """Check the reviewed AcroForm-only decimal field appears in the PDF."""
    form_id = "T2SCH49"
    edition = "T2SCH49-CRA-t2sch49-fill-26"
    pdf = ROOT / f"data/sources/t2-indexed/{form_id}/{language}/{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"{form_id}:{edition}:line:495:0:decimal"
    field = next(item for item in describe_form(database, form_id, language, edition)["semantic_fields"]
                 if item["field_id"] == field_id)
    output = tmp_path / f"{language}-line495.pdf"
    fill_form(pdf, {field_id: "234.56"}, output, database, form_id, edition, language)
    widget = field["widgets"][0]
    expected_path = tmp_path / f"{language}-expected.json"
    expected_path.write_text(json.dumps([{
        "field_name": field["pdf_field_name_candidate"],
        "page_index": widget["page_index"],
        "widget_index": widget["widget_index"],
        "expected_value": "234.56",
    }]), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 1
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("choice", "radio_index"), [("1", 0), ("2", 1)])
def test_reviewed_t2_schedule49_line075_radio_renders_selected_option(
    tmp_path, language, suffix, choice, radio_index,
):
    """Check each reviewed line 075 choice renders as the selected native radio."""
    form_id = "T2SCH49"
    edition = "T2SCH49-CRA-t2sch49-fill-26"
    pdf = ROOT / f"data/sources/t2-indexed/{form_id}/{language}/{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}-radio.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"{form_id}:{edition}:line:075:0:enum"
    output = tmp_path / f"{language}-line075-{choice}.pdf"
    filled = fill_form(pdf, {field_id: choice}, output, database, form_id, edition, language)
    assert filled["readback"] == {field_id: choice}
    field_path = manifest["xfa_repeated_checkbox_group_mappings"][0]["options"][0]["pdf_field_path"]
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field_path, "--expected-radio-index", str(radio_index)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == radio_index
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_reviewed_t2_schedule49_all_writable_fields_render_bilingually(tmp_path, language):
    """Independently render every mapped Schedule 49 value and line 075 radio."""
    form_id = "T2SCH49"
    edition = "T2SCH49-CRA-t2sch49-fill-26"
    pdf = ROOT / f"data/sources/t2-indexed/{form_id}/{language}/{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}-all-fields.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, form_id, language, edition)["semantic_fields"]
    writable = [field for field in fields if field["binding_status"] != "candidate_read_only_instruction"]
    assert len(writable) == 24
    values = {}
    for field in writable:
        line, occurrence = field["printed_identifier"], field["occurrence"]
        values[field["field_id"]] = {
            "075": "1", "050": "2025", "100": f"Associated Corp {occurrence + 1}",
            "200": f"12345678{occurrence}RC0001", "300": "1",
            "400": f"{100 + occurrence}.25", "410": "501.25", "495": "234.56",
        }[line]
    output = tmp_path / f"{language}-all-fields.pdf"
    filled = fill_form(pdf, values, output, database, form_id, edition, language)
    assert filled["readback"] == values

    expected = []
    for field in writable:
        widget = field["widgets"][0]
        if field["value_type"] == "enum":
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "expected_radio_index": 0,
            })
        else:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": values[field["field_id"]],
            })
    expected_path = tmp_path / f"{language}-all-fields-expected.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(writable)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_bilingual_xfa_draft_fill_is_visible_in_pdfjs(tmp_path, language):
    source_pdfs = {"en": T2_FIXTURES["en"], "fr": T2_FIXTURES["fr"]}
    hashes = {}
    database = tmp_path / "t2-generic.sqlite"
    for source_language, suffix in (("en", "e"), ("fr", "f")):
        manifest = json.loads(
            (ROOT / f"data/sources/t2/t2-fill-26{suffix}.manifest.json").read_text()
        )
        hashes[source_language] = ingest_unclassified_pdf(
            source_pdfs[source_language], database, source_form_id="T2",
            source_title=manifest["title"], source_landing_url=manifest["landing_url"],
            source_language=source_language,
        )["sha256"]
    crosswalk = suggest_bilingual_xfa_pairs(database, hashes["en"], hashes["fr"])
    draft = draft_bilingual_xfa_mappings(crosswalk, "T2-2026")
    text_field = next(
        candidate for candidate in draft["mapping_candidates"]
        if candidate["language"] == language and candidate["printed_identifier"] == "002"
        and candidate["source_evidence"]["template_path"].casefold().endswith(
            "field_002_line1"
        )
    )
    decimal_field = next(
        candidate for candidate in draft["mapping_candidates"]
        if candidate["language"] == language and candidate["printed_identifier"] == "300"
        and candidate["value_type_candidate"] == "decimal"
        and candidate["source_evidence"]["template_path"].casefold().endswith(
            "amount_300"
        )
    )
    choice_field = next(
        candidate for candidate in draft["mapping_candidates"]
        if candidate["language"] == language and candidate["printed_identifier"] == "010"
        and candidate["value_type_candidate"] == "boolean"
        and candidate["source_evidence"]["template_path"].casefold().endswith(
            "radiobuttongroup_010"
        )
    )
    text_value = "Visible XFA Pipeline Ltd."
    decimal_value = "1234.56"
    choice_value = "1"
    request = build_bilingual_xfa_fill_request(
        draft, language, {
            text_field["field_id_candidate"]: text_value,
            decimal_field["field_id_candidate"]: decimal_value,
            choice_field["field_id_candidate"]: choice_value,
        },
    )
    output = tmp_path / "filled-t2-generic.pdf"
    result = fill_intake_document(
        source_pdfs[language], database, request["template_sha256"],
        request["values"], output,
    )
    readbacks = {item["candidate_id"]: item["readback_value"] for item in result["written"]}
    assert readbacks == {
        text_field["candidate_id"]: text_value,
        decimal_field["candidate_id"]: decimal_value,
        choice_field["candidate_id"]: choice_value,
    }

    no_choice_value = "2"
    no_choice_request = build_bilingual_xfa_fill_request(
        draft, language, {choice_field["field_id_candidate"]: no_choice_value},
    )
    no_choice_output = tmp_path / "filled-t2-generic-no.pdf"
    no_choice_result = fill_intake_document(
        source_pdfs[language], database, no_choice_request["template_sha256"],
        no_choice_request["values"], no_choice_output,
    )
    assert no_choice_result["written"][0]["readback_value"] == no_choice_value

    for key, pdf_path, field, expected_args, expected_appearance, radio_index in (
        ("line-002", output, text_field, ["--expected", text_value], "visible_value_matched", None),
        ("line-300", output, decimal_field, ["--expected", decimal_value], "visible_value_matched", None),
        ("line-010-yes", output, choice_field,
         ["--expected-radio-index", "0"], "visible_radio_group_selection_matched", 0),
        ("line-010-no", no_choice_output, choice_field,
         ["--expected-radio-index", "1"], "visible_radio_group_selection_matched", 1),
    ):
        widget = field["source_evidence"]["widgets"][0]
        screenshot = tmp_path / f"t2-generic-{key}.png"
        rendered = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(source_pdfs[language]), "--pdf", str(pdf_path),
                "--field-name", widget["field_name"], *expected_args,
                "--screenshot", str(screenshot),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True,
            text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "Mozilla PDF.js"
        assert report["template_sha256"] == hashes[language]
        assert report["visible"] is True
        assert report["appearance_status"] == expected_appearance
        if radio_index is not None:
            assert report["control_type"] == "radio_group"
            assert report["radio_selected_index"] == radio_index
        else:
            assert report["baseline_display_value"] == ""
            assert report["value"] == (text_value if key == "line-002" else decimal_value)
        assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", (("en", "25e"), ("fr", "25f")))
def test_generic_t2_schedule1_mapped_candidates_are_visible_in_pdfjs(tmp_path, language, suffix):
    source_root = ROOT / "data/sources/t2-schedules"
    source_pdf = source_root / f"t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(source_pdf.with_suffix(".manifest.json").read_text())
    database = tmp_path / f"t2sch1-generic-{language}.sqlite"
    source_hash = ingest_unclassified_pdf(
        source_pdf, database, source_form_id=manifest["form_id"],
        source_title=manifest["title"], source_landing_url=manifest["landing_url"],
        source_language=language,
    )["sha256"]
    other_language, other_suffix = ("fr", "25f") if language == "en" else ("en", "25e")
    other_pdf = source_root / f"t2sch1-fill-{other_suffix}.pdf"
    other_manifest = json.loads(other_pdf.with_suffix(".manifest.json").read_text())
    other_hash = ingest_unclassified_pdf(
        other_pdf, database, source_form_id=other_manifest["form_id"],
        source_title=other_manifest["title"], source_landing_url=other_manifest["landing_url"],
        source_language=other_language,
    )["sha256"]
    hashes = {language: source_hash, other_language: other_hash}
    draft = draft_bilingual_xfa_mappings(
        suggest_bilingual_xfa_pairs(database, hashes["en"], hashes["fr"]),
        manifest["edition"],
    )
    field = next(
        candidate for candidate in draft["mapping_candidates"]
        if candidate["language"] == language and candidate["printed_identifier"] == "101"
        and candidate["value_type_candidate"] == "decimal"
    )
    language_candidates = [item for item in draft["mapping_candidates"]
                           if item["language"] == language]
    assert len(language_candidates) == 144
    candidate_values = {}
    for item in language_candidates:
        if item["value_type_candidate"] == "decimal":
            value = "1234.56"
        elif item["source_evidence"]["template_path"].casefold().endswith(".bn"):
            value = "123456789RC0001"
        elif item["source_evidence"]["template_path"].casefold().endswith(".corp_name"):
            value = "Example Corp"
        else:
            value = "Adjustment"
        candidate_values[item["field_id_candidate"]] = value
    request = build_bilingual_xfa_fill_request(
        draft, language, candidate_values,
    )
    output_pdf = tmp_path / f"t2sch1-generic-filled-{language}.pdf"
    result = fill_intake_document(
        source_pdf, database, request["template_sha256"], request["values"], output_pdf,
    )
    assert len(result["written"]) == len(language_candidates)
    assert {item["candidate_id"]: item["readback_value"] for item in result["written"]} == {
        item["candidate_id"]: candidate_values[item["field_id_candidate"]]
        for item in language_candidates
    }
    assert field["field_id_candidate"] in {
        item["field_id_candidate"] for item in language_candidates
    }
    expected_fields = [
        {
            "field_name": item["source_evidence"]["widgets"][0]["field_name"],
            "page_index": item["source_evidence"]["widgets"][0]["page_index"],
            "expected_value": candidate_values[item["field_id_candidate"]],
        }
        for item in language_candidates
    ]
    expected_fields.sort(key=lambda item: item["page_index"])
    expected_path = tmp_path / f"t2sch1-expected-fields-{language}.json"
    expected_path.write_text(json.dumps(expected_fields))
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(source_pdf), "--pdf", str(output_pdf),
            "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True,
        text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == source_hash
    assert report["checked_field_count"] == len(language_candidates)
    assert report["appearance_status"] == "all_expected_values_visible"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule572_all_supported_candidates_render_in_pdfjs(tmp_path, language):
    """Check every supported Schedule 572 candidate in the independent renderer."""
    pdf = next((ROOT / f"data/sources/t2-indexed/T2SCH572/{language}").glob("*.pdf"))
    database = tmp_path / f"t2sch572-{language}.sqlite"
    digest = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2SCH572", source_language=language,
    )["sha256"]
    document = describe_intake(database, sha256=digest)["documents"][0]
    candidates = {item["candidate_id"]: item for item in document["field_candidates"]}
    blank = read_intake_xfa_fields(pdf, database, digest)
    writable_bindings = {
        "candidate", "native_candidate", "native_radio_option_candidate",
        "choice_list_candidate",
    }
    writable = [item for item in blank["fields"]
                if item["value_status"] == "blank"
                and item["binding_status_candidate"] in writable_bindings]
    assert len(writable) == (151 if language == "en" else 150)
    values = {}
    for index, field in enumerate(writable, start=1):
        candidate_id = field["candidate_id"]
        binding = field["binding_status_candidate"]
        value_type = field["value_type_candidate"]
        if binding == "native_radio_option_candidate":
            label = field["description_candidate"].casefold()
            values[candidate_id] = "true" if re.search(r"\b(?:yes|oui)\b", label) else "false"
        elif binding == "choice_list_candidate":
            options = field["state_options"]
            values[candidate_id] = next(option["value"] for option in options
                                        if option.get("label"))
        elif value_type == "text":
            values[candidate_id] = f"A{index % 10}"
        elif value_type == "identifier":
            values[candidate_id] = "000123456RC0001"
        elif value_type == "date":
            values[candidate_id] = "2026-12-31"
        elif value_type in {"decimal", "percentage"}:
            values[candidate_id] = "1234.56"
        elif value_type == "integer":
            values[candidate_id] = "365"
        else:
            pytest.fail(f"unhandled Schedule 572 writable type {value_type}: {candidate_id}")
    zero_id = "xfa:00075" if language == "en" else "xfa:00074"
    values[zero_id] = "0.00"
    output = tmp_path / f"t2sch572-{language}-filled.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert len(filled["written"]) == len(writable)
    assert {item["candidate_id"]: item["readback_value"] for item in filled["written"]} == values
    populated = read_intake_xfa_fields(output, database, digest, list(values))
    assert {item["candidate_id"]: item["value"] for item in populated["fields"]} == values
    assert all(item["value_status"] == "present" for item in populated["fields"])

    expected = []
    radio_fields = [field for field in writable
                    if field["binding_status_candidate"] == "native_radio_option_candidate"]
    radio_groups = {}
    for field in radio_fields:
        candidate = candidates[field["candidate_id"]]
        path = candidate["native_pdf_field_candidates"][0]
        radio_groups.setdefault(path, []).append(field)
    visual_radio_groups = set()
    for field in writable:
        candidate_id = field["candidate_id"]
        candidate = candidates[candidate_id]
        if field["binding_status_candidate"] == "native_radio_option_candidate":
            path = candidate["native_pdf_field_candidates"][0]
            if path in visual_radio_groups:
                continue
            options = sorted(radio_groups[path], key=lambda item:
                             candidates[item["candidate_id"]]["widget_candidates"][0]["control_index"])
            selected_index = next(i for i, option in enumerate(options)
                                  if values[option["candidate_id"]] == "true")
            widget = candidate["widget_candidates"][0]
            expected.append({
                "field_name": path, "page_index": widget["page_index"],
                "widget_index": widget["control_index"],
                "expected_radio_index": selected_index,
            })
            visual_radio_groups.add(path)
            continue

        paths = candidate["native_pdf_field_candidates"]
        occurrence = candidate.get("occurrence_candidate")
        if len(paths) > 1:
            path = next(path for path in paths
                        if (match := re.search(r"\[(\d+)\]$", path))
                        and int(match.group(1)) == occurrence)
            widget_occurrence = occurrence
        else:
            path = paths[0]
            widget_occurrence = None
        widget = next(item for item in candidate["widget_candidates"]
                      if item["field_name"] == path)
        expected_value = values[candidate_id]
        if field["value_type_candidate"] == "date":
            expected_value = expected_value.replace("-", "")
        expected.append({
            "field_name": path, "page_index": widget["page_index"],
            "widget_index": widget["control_index"], "expected_value": expected_value,
            **({"widget_occurrence": widget_occurrence} if widget_occurrence is not None else {}),
        })
    assert len(expected) == (150 if language == "en" else 149)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch572-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == len(expected)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_bc_t1_line_1_candidate_is_visible_after_fill_in_pdfjs(tmp_path, language):
    """Check the isolated AcroForm candidate without claiming whole-form XFA support."""
    pdf = BC_T1_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5010-c-{language}.sqlite"
    for source_pdf in BC_T1_FIXTURES.values():
        source_manifest = json.loads(
            source_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
        )
        ingest_pdf(source_pdf, source_manifest, database)

    contract = describe_form(database, "5010-C", language, manifest["edition"])
    field = next(item for item in contract["semantic_fields"]
                 if item["field_id"] == BC_T1_LINE_1_FIELD_ID)
    assert field["binding_status"] == "candidate_acroform_only"
    assert field["dataset_match_status"] == "explicit_no_bind"
    output = tmp_path / f"5010-c-line-1-{language}.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: "1234.56"}, output, database,
        "5010-C", manifest["edition"], language,
    )
    assert filled["readback"] == {field["field_id"]: "1234.56"}

    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", BC_T1_LINE_1_PDF_PATH, "--expected", "1234.56",
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None
    or ctypes.util.find_library("atk-1.0") is None,
    reason="set CRA_PDFJS_RENDER=1 and install the PDF.js renderer's Chromium system dependencies",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_bc_5010r_line_10100_is_visible_after_fill_in_pdfjs(tmp_path, language):
    """Verify the 5010-R mapped slice in PDF.js's XFA-enabled viewer."""
    pdf = BC_5010R_FIXTURES[language]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-bc/5010-r-fill-25{'e' if language == 'en' else 'f'}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"5010-r-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5010-R", language, manifest["edition"])
    field = next(item for item in contract["semantic_fields"]
                 if item["printed_identifier"] == "10100")
    assert field["binding_status"] == "candidate_acroform_only"
    assert len(field["widgets"]) == 1
    output = tmp_path / f"5010-r-line-10100-{language}.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: "1234.56"}, output, database,
        "5010-R", manifest["edition"], language,
    )
    assert filled["readback"] == {field["field_id"]: "1234.56"}

    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", field["widgets"][0]["field_name"], "--expected", "1234.56",
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_current_t2_all_writable_fields_render_bilingually(tmp_path, language):
    """Verify every writable T2 return candidate against PDF.js after readback."""
    pdf = T2_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-all-render-{language}.sqlite"
    for source_pdf in T2_FIXTURES.values():
        source_manifest = json.loads(source_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(source_pdf, source_manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])

    verified_boolean_paths = set()
    raw_by_path = {
        field["template_path"]: field for field in contract["artifacts"][0]["fields"]
    }
    for raw in raw_by_path.values():
        states = raw.get("control_states") or []
        if raw["control_type"] == "exclusiveGroup" or (
            raw["control_type"] == "checkButton" and len(states) > 2
            and sum(state.get("is_default") is True for state in states) == 1
            and not states[0].get("is_default")
        ):
            verified_boolean_paths.add(raw["template_path"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and (field["value_type"] != "boolean"
             or field["source_template_path"] in verified_boolean_paths)
    ]
    assert len(fields) == 317

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "date":
            value = "2025-01-01"
        elif value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "identifier":
            value = "000123456" if field["occurrence"] == 0 else "0042"
        elif value_type == "text":
            value = f"X{index}"
        elif value_type == "enum":
            selectable = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {
                    "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                } and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert selectable, field["field_id"]
            value = selectable[0]
        else:
            raise AssertionError(f"unexpected writable T2 field type {value_type!r}")
        values[field["field_id"]] = value
        assert field["widgets"]
        expectation = {
            "field_name": field["pdf_field_name_candidate"] or field["widgets"][0]["field_name"],
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        }
        raw = raw_by_path[field["source_template_path"]]
        if value_type == "boolean":
            if raw["control_type"] == "exclusiveGroup":
                expectation["expected_radio_index"] = 0 if value else 1
            else:
                expectation["expected_checked"] = value
        elif value_type == "enum" and raw["control_type"] == "exclusiveGroup":
            if field["pdf_field_name_candidate"]:
                expectation["expected_radio_index"] = selectable.index(value)
            else:
                expectation.pop("field_name")
                expectation["field_names"] = [
                    widget["field_name"] for widget in sorted(
                        field["widgets"], key=lambda widget: widget["widget_index"]
                    )
                ]
                expectation["expected_selected_index"] = selectable.index(value)
        elif value_type == "enum" and len(field["widgets"]) > 1:
            expectation["expected_selected_index"] = selectable.index(value)
        else:
            expectation["expected_value"] = value
        expected_fields.append(expectation)

    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2-all-render-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback = read_form(output, database, "T2", manifest["edition"], language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values

    expected_path = tmp_path / f"t2-all-render-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 317
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_rc431_all_mapped_inputs_render_bilingually(tmp_path, language):
    """Independently check visible values and choice states for the entire RC431 scope."""
    pdf = ROOT / f"data/sources/rc431/rc431-fill-21{'e' if language == 'en' else 'f'}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"rc431-render-{language}.sqlite"
    for source_pdf in (
        ROOT / "data/sources/rc431/rc431-fill-21e.pdf",
        ROOT / "data/sources/rc431/rc431-fill-21f.pdf",
    ):
        ingest_pdf(source_pdf, json.loads(source_pdf.with_suffix(".manifest.json").read_text()), database)
    contract = describe_form(database, "RC431", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 43
    values = {}
    expected = []
    for index, field in enumerate(fields):
        key, value_type = field["printed_identifier"], field["value_type"]
        if value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "enum":
            options = [option["option_value"] for option in field["options"]]
            value = options[index % len(options)]
        elif value_type == "date":
            value = "2024-12-31"
        elif value_type == "decimal":
            value = "0" if key == "statute_barred_credit_amount" and field["occurrence"] == 0 else "1234.56"
        elif value_type == "identifier":
            value = "123456789RC0001"
        elif key == "postal_code":
            value = "K1A 0B1"
        elif "telephone" in key:
            value = "613-555-0100"
        elif key == "subsequent_review_file_number":
            value = "123456789012"
        else:
            value = f"RC431 value {index}"
        values[field["field_id"]] = value
        assert field["widgets"], field["field_id"]
        first_widget = min(field["widgets"], key=lambda widget: widget["widget_index"])
        check = {
            "field_name": field["pdf_field_name_candidate"] or first_widget["field_name"],
            "page_index": first_widget["page_index"],
            "widget_index": first_widget["widget_index"],
        }
        if value_type == "boolean":
            check["expected_checked"] = value
        elif value_type == "enum":
            check["expected_radio_index"] = [option["option_value"] for option in field["options"]].index(value)
        else:
            check["expected_value"] = (
                value.replace("-", "")
                if value_type == "date" and field.get("format_picture") == "text{99999999}"
                else value
            )
        expected.append(check)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"rc431-rendered-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "RC431", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback = read_form(output, database, "RC431", manifest["edition"], language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
    expected_path = tmp_path / f"rc431-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 43
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_ontario_t1_all_writable_fields_render_bilingually(tmp_path, language):
    """Verify the complete mapped Ontario T1 writable slice with PDF.js."""
    pdf = T1_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-all-render-{language}.sqlite"
    for source_pdf in T1_FIXTURES.values():
        source_manifest = json.loads(source_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(source_pdf, source_manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    raw_by_path = {
        field["template_path"]: field for field in contract["artifacts"][0]["fields"]
    }
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {
            "candidate", "candidate_acroform_only", "candidate_read_only_calculated",
        } and field.get("access") != "readOnly"
    ]
    assert len(fields) == 256

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "text":
            value = "20251231" if field.get("format_picture") == "text{99999999}" else f"T{index}"
        elif value_type == "identifier":
            value = "012345678"
        elif value_type == "enum":
            selectable = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {
                    "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                } and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert selectable, field["field_id"]
            value = selectable[0]
        elif value_type == "boolean":
            value = True
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "month_day":
            value = "1231"
        else:
            raise AssertionError(f"unexpected writable T1 field type {value_type!r}")
        values[field["field_id"]] = value
        assert field["widgets"]
        expectation = {
            "field_name": field["pdf_field_name_candidate"] or field["widgets"][0]["field_name"],
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        }
        raw = raw_by_path[field["source_template_path"]]
        if value_type == "boolean":
            expectation["expected_checked"] = value
        elif value_type == "enum" and raw["control_type"] == "exclusiveGroup":
            if field["pdf_field_name_candidate"]:
                expectation["expected_radio_index"] = selectable.index(value)
            else:
                expectation.pop("field_name")
                expectation["field_names"] = [
                    widget["field_name"] for widget in sorted(
                        field["widgets"], key=lambda widget: widget["widget_index"]
                    )
                ]
                expectation["expected_selected_index"] = selectable.index(value)
        elif value_type == "enum" and len(field["widgets"]) > 1:
            expectation["expected_selected_index"] = selectable.index(value)
        else:
            expectation["expected_value"] = value
        expected_fields.append(expectation)

    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t1-all-render-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback = read_form(output, database, "5006-R", manifest["edition"], language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values

    expected_path = tmp_path / f"t1-all-render-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 256
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule78_incremental_inputs_render_bilingually(tmp_path, language):
    """Check visible output for the newly mapped Schedule 78 inputs."""
    suffix = "e" if language == "en" else "f"
    pdf = ROOT / f"data/sources/t2-schedules/t2sch78-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch78-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH78", language, manifest["edition"])
    annual_fields = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-calendar-year-row-v1"
    ]
    assert len(annual_fields) == 20
    repeated_fields = [
        field for field in contract["semantic_fields"]
        if (
            field["method_version"] == "printed-identifier-explicit-row-occurrence-v1"
            and field["printed_identifier"] in {"115", "120", "165", "425", "430", "435", "500", "515", "520"}
            and field["binding_status"] == "candidate_acroform_only"
        ) or field["method_version"] == "printed-identifier-explicit-calendar-year-row-v1"
    ]
    assert len(repeated_fields) == 65
    header_fields = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule78-header-date-exact-path-v1"
    ]
    assert len(header_fields) == 5
    values = {}
    expected_fields = []
    for index, field in enumerate(repeated_fields):
        value_type = field["value_type"]
        if value_type == "enum":
            choices = [
                option["option_value"] for option in field["options"]
                if not option["is_placeholder"] and not option["is_separator"]
            ]
            assert choices, field["field_id"]
            value = choices[index % len(choices)]
        elif value_type in {"decimal", "percentage"}:
            value = "0" if index % 2 == 0 else "2345.67"
        else:
            value = f"Partnership {index + 1}"
        values[field["field_id"]] = value
        assert len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    for field in header_fields:
        identifier = field["printed_identifier"]
        value = {
            "business_number": "012345678AB0001",
            "corporation_name": "Example Schedule 78 Corporation",
            "fiscal_period_end": "2025-12-31",
            "101": "2020-01-01",
            "103": "2024-12-15",
        }[identifier]
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value.replace("-", "") if field["value_type"] == "date" else value,
        })
    output = tmp_path / f"t2sch78-render-{language}.pdf"
    filled = fill_form(
        pdf, values, output, database, "T2SCH78", manifest["edition"], language,
    )
    assert filled["readback"] == values
    readback = read_form(
        output, database, "T2SCH78", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch78-render-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 70
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule68_all_normalized_candidates_render_bilingually(tmp_path, language):
    """Verify all Schedule 68 semantic candidates in the generated PDF appearance."""
    suffix = "e" if language == "en" else "f"
    pdf = ROOT / f"data/sources/t2-schedules/t2sch68-fill-22{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch68-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH68", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 45
    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        identifier = field["printed_identifier"]
        if identifier == "business_number":
            value = "012345678RC0001"
        elif identifier == "corporation_name":
            value = "Example Schedule 68 Corporation"
        elif identifier == "fiscal_period_end":
            value = "2025-12-31"
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif identifier == "025":
            value = "20230630"
        elif identifier == "050":
            value = "2022"
        elif field["value_type"] == "text":
            value = f"Schedule 68 entry {index + 1}"
        else:
            raise AssertionError(f"unexpected Schedule 68 field type: {field}")
        values[field["field_id"]] = value
        assert len(field["widgets"]) == (2 if field["value_type"] == "boolean" else 1)
        widget = min(field["widgets"], key=lambda item: item["widget_index"])
        expected = {
            "field_name": widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if field["value_type"] == "boolean":
            expected["expected_radio_index"] = 0 if value else 1
        else:
            expected["expected_value"] = (
                value.replace("-", "") if field["value_type"] == "date" else value
            )
        expected_fields.append(expected)

    output = tmp_path / f"t2sch68-render-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH68", manifest["edition"], language)
    assert filled["readback"] == values
    readback = read_form(output, database, "T2SCH68", manifest["edition"], language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch68-render-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 45
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1135_pure_xfa_geometry_roundtrip_bilingually(tmp_path, language):
    pdf = T1135_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1135-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T1135", language, manifest["edition"])
    expected_values = {
        "reporting_entity_city": "Ottawa",
        "reporting_entity_street_number": "123",
        "reporting_entity_street": "Main Street",
        "reporting_entity_province_or_territory": "ON",
        "reporting_entity_postal_code": "K1A 0B1",
        "taxation_period_from": "2025-01-01",
        "taxation_period_to": "2025-12-31",
        "certification_date": "2025-12-31",
        "certification_phone": "6135550123",
        "certification_position": "Director",
        "certification_name": "Example Contact",
        "certification_other_address": "123 Main Street",
        "certification_other_phone": "4165550123",
        "certification_other_postal_code": "K1A0B1",
        "certification_other_name": "Other Contact",
        "amended_return": True,
    }
    contract_fields = {item["printed_identifier"]: item for item in contract["semantic_fields"]}
    row_fields = [
        item for item in contract["semantic_fields"]
        if item["printed_identifier"].startswith("table")
        and item["value_type"] in {"text", "decimal"}
        and item["binding_status"] == "candidate_pure_xfa"
    ]
    assert len(row_fields) == 14
    for index, item in enumerate(row_fields):
        expected_values[item["printed_identifier"]] = (
            f"Foreign entity {index + 1}" if item["value_type"] == "text"
            else f"{index + 1}.25"
        )
    fields = {key: contract_fields[key] for key in expected_values}
    assert len(fields) == 30
    values = {fields[key]["field_id"]: value for key, value in expected_values.items()}
    output = tmp_path / f"t1135-filled-{language}.pdf"
    fill_form(pdf, values, output, database, "T1135", manifest["edition"], language)

    reports = {}
    for printed_identifier, field in fields.items():
        expected = expected_values[printed_identifier]
        render_expectation = ["--expected", expected]
        if field["value_type"] == "date":
            if printed_identifier != "certification_date":
                expected = expected.replace("-", "")
            render_expectation = ["--expected", expected]
        elif printed_identifier in {"certification_phone", "certification_other_phone"}:
            expected = f"{expected[:3]}-{expected[3:6]}-{expected[6:]}"
        elif printed_identifier == "certification_other_postal_code":
            expected = "K1A 0B1"
        elif printed_identifier == "amended_return":
            render_expectation = ["--expected-checked", "true"]
        rendered = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(output),
                "--field-label", field["description"],
                "--template-path", field["source_template_path"],
                *render_expectation,
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer",
            capture_output=True,
            text=True,
            check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report = json.loads(rendered.stdout)
        assert report["xfa_mode"] == "pure_xfa"
        assert report["page_count"] == 6
        assert report["appearance_status"] == (
            "visible_checkbox_state_matched" if printed_identifier == "amended_return"
            else "visible_value_matched"
        )
        assert report["geometry_coordinate_space"] == "xfa_page_top_left_pdf_points"
        assert report["page_size_pdf_points"] == [612, 792]
        assert report["bbox_page_top_left_pdf_points"][2:] != [0, 0]
        geometry_report = tmp_path / f"t1135-geometry-{printed_identifier}-{language}.json"
        geometry_report.write_text(rendered.stdout, encoding="utf-8")
        _persist_t1135_pdfjs_evidence(language, "geometry", printed_identifier, report)
        imported = subprocess.run(
            [
                sys.executable, "-m", "cra_forms", "ingest-xfa-geometry",
                "--database", str(database), "--report", str(geometry_report),
            ],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert imported.returncode == 0, imported.stderr
        assert json.loads(imported.stdout)["status"] == "geometry_candidate_imported"
        reports[printed_identifier] = report
    read_command = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "read", "--pdf", str(output),
            "--database", str(database), "--form", "T1135", "--edition", manifest["edition"],
            "--language", language,
            *[part for field in fields.values() for part in ("--field", field["field_id"])],
        ],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read_command.returncode == 0, read_command.stderr
    readback = json.loads(read_command.stdout)
    assert {item["field_id"] for item in readback["fields"]} == set(values)
    for printed_identifier, field in fields.items():
        read_field = next(item for item in readback["fields"] if item["field_id"] == field["field_id"])
        evidence = read_field["evidence"][0]
        report = reports[printed_identifier]
        bbox = report["bbox_page_top_left_pdf_points"]
        assert evidence["coordinate_space"] == "xfa_page_top_left_pdf_points"
        assert evidence["page_index"] == report["page_index"]
        assert evidence["bbox"] == pytest.approx([bbox[0], bbox[1], bbox[0] + bbox[2], bbox[1] + bbox[3]])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1135_pure_xfa_batch_render_and_geometry_import(tmp_path, language):
    pdf = T1135_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1135-batch-{language}.sqlite"
    ingest_tree(ROOT / "data/sources/t1135", database)
    contract = describe_form(database, "T1135", language, manifest["edition"])
    by_identifier = {item["printed_identifier"]: item for item in contract["semantic_fields"]}
    selected = [by_identifier[name] for name in ("reporting_entity_city", "certification_name")]
    values_by_identifier = {
        "reporting_entity_city": "Ottawa",
        "certification_name": "Batch appearance test",
    }
    values = {item["field_id"]: values_by_identifier[item["printed_identifier"]]
              for item in selected}
    output = tmp_path / f"t1135-batch-filled-{language}.pdf"
    fill_form(pdf, values, output, database, "T1135", manifest["edition"], language)
    expected = []
    for item in selected:
        assert item["binding_status"] == "candidate_pure_xfa"
        assert len(item["xfa_geometry"]) == 1
        expected.append({
            "field_label": item["description"],
            "template_path": item["source_template_path"],
            "page_index": item["xfa_geometry"][0]["page_index"],
            "expected_value": values_by_identifier[item["printed_identifier"]],
        })
    expected.sort(key=lambda item: item["page_index"])
    expected_path = tmp_path / f"t1135-batch-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["xfa_mode"] == "pure_xfa"
    assert report["checked_field_count"] == 2
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])
    report_path = tmp_path / f"t1135-batch-report-{language}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry-batch",
         "--database", str(database), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    result = json.loads(imported.stdout)
    assert result["geometry_count"] == result["checked_field_count"] == 2
    assert result["mapping_status"] == "review_required"
    refreshed = describe_form(database, "T1135", language, manifest["edition"])
    assert all(item["xfa_geometry"] for item in refreshed["semantic_fields"]
               if item["field_id"] in values)


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_generic_t1135_xfa_bbox_intake_fill_and_readback(tmp_path, language):
    """Prove hash-pinned generic intake can add rendered boxes and expose them at read/fill."""
    pdf = T1135_FIXTURES[language]
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    database = tmp_path / f"t1135-generic-geometry-{language}.sqlite"
    ingest_unclassified_pdf(pdf, database, source_form_id="T1135", source_language=language)

    keys = ("reporting_entity_city", "certification_name")
    selected = []
    for key in keys:
        evidence = json.loads((ROOT / f"data/sources/t1135/pdfjs/{language}/geometry/{key}.json")
                              .read_text(encoding="utf-8"))
        with sqlite3.connect(database) as db:
            rows = db.execute(
                "SELECT c.candidate_id,x.field_index FROM intake_xfa_fields x "
                "JOIN intake_field_candidates c ON c.sha256=x.sha256 AND c.source_kind='xfa' "
                "AND c.source_index=x.field_index WHERE x.sha256=? AND x.template_path=? "
                "AND x.accessible_label=?",
                (digest, evidence["template_path"], evidence["field_label"]),
            ).fetchall()
        assert len(rows) == 1
        selected.append((evidence, rows[0][0]))

    values = {selected[0][1]: "Ottawa", selected[1][1]: "Batch appearance test"}
    filled_pdf = tmp_path / f"t1135-generic-filled-{language}.pdf"
    filled = fill_intake_xfa_fields(pdf, database, digest, values, filled_pdf)
    assert {field["candidate_id"]: field["readback_value"] for field in filled["written"]} == values

    expected = [{
        "field_label": evidence["field_label"],
        "template_path": evidence["template_path"],
        "page_index": evidence["page_index"],
        "expected_value": values[candidate_id],
    } for evidence, candidate_id in selected]
    expected.sort(key=lambda field: field["page_index"])
    expected_path = tmp_path / f"t1135-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(filled_pdf), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    report_path = tmp_path / f"t1135-generic-geometry-{language}.json"
    malformed = json.loads(json.dumps(report))
    malformed["fields"][1]["bbox_page_top_left_pdf_points"] = [9999, 0, 20, 10]
    malformed_path = tmp_path / f"t1135-generic-malformed-geometry-{language}.json"
    malformed_path.write_text(json.dumps(malformed, ensure_ascii=False), encoding="utf-8")
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-intake-xfa-geometry-batch",
         "--database", str(database), "--report", str(malformed_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode != 0
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_xfa_rendered_geometry").fetchone()[0] == 0
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-intake-xfa-geometry-batch",
         "--database", str(database), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    assert json.loads(imported.stdout)["geometry_count"] == 2

    described = describe_intake(database, sha256=digest)
    Draft202012Validator(json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json")
                                    .read_text(encoding="utf-8"))).validate(described)
    document = described["documents"][0]
    candidates = {item["candidate_id"]: item for item in document["field_candidates"]}
    for evidence, candidate_id in selected:
        geometry = candidates[candidate_id]["rendered_geometry_candidates"]
        assert len(geometry) == 1
        assert geometry[0]["page_index"] == evidence["page_index"]
        rendered_field = next(field for field in report["fields"]
                              if field["template_path"] == evidence["template_path"])
        x, y, width, height = rendered_field["bbox_page_top_left_pdf_points"]
        assert geometry[0]["bbox"] == pytest.approx([x, y, x + width, y + height])
        assert geometry[0]["review_status"] == "review_required"

    readback = read_intake_xfa_fields(filled_pdf, database, digest, list(values))
    runtime_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
                                .read_text(encoding="utf-8"))
    Draft202012Validator(runtime_schema).validate(readback)
    by_id = {field["candidate_id"]: field for field in readback["fields"]}
    for candidate_id, value in values.items():
        assert by_id[candidate_id]["value"] == value
        assert len(by_id[candidate_id]["rendered_geometry_candidates"]) == 1


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_generic_t1135_xfa_geometry_discovery_without_field_manifest(tmp_path, language):
    """Discover and store XFA control boxes from a blank PDF without field selectors or values."""
    pdf = T1135_FIXTURES[language]
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    database = tmp_path / f"t1135-geometry-discovery-{language}.sqlite"
    ingest_unclassified_pdf(pdf, database, source_form_id="T1135", source_language=language)
    report_path = tmp_path / f"t1135-discovered-geometry-{language}.json"
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--discover-controls", "true", "--output-json", str(report_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["template_sha256"] == digest
    assert report["geometry_discovery_status"] == "controls_discovered"
    assert report["xfa_mode"] == "pure_xfa"
    assert report["discovered_control_count"] == 125
    assert sum(bool(field["field_label"]) for field in report["fields"]) == {
        "en": 120, "fr": 121,
    }[language]
    assert all(field["visible"] and len(field["bbox_page_top_left_pdf_points"]) == 4
               for field in report["fields"])
    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-intake-xfa-geometry-discovery",
         "--database", str(database), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    result = json.loads(imported.stdout)
    assert result["geometry_count"] == 125
    assert result["unmatched_control_count"] == 0
    assert result["unmapped_xfa_candidate_count"] == 0
    assert result["order_anchored_mapping_count"] == {"en": 5, "fr": 8}[language]
    described = describe_intake(database, sha256=digest)
    Draft202012Validator(json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json")
                                    .read_text(encoding="utf-8"))).validate(described)
    mapped = [field for field in described["documents"][0]["field_candidates"]
              if field["rendered_geometry_candidates"]]
    assert len(mapped) == 125
    assert all(geometry["review_status"] == "review_required"
               and geometry["coordinate_space"] == "xfa_page_top_left_pdf_points"
               for field in mapped for geometry in field["rendered_geometry_candidates"])
    readback = read_intake_xfa_fields(
        pdf, database, digest, [field["candidate_id"] for field in mapped],
    )
    runtime_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
                                .read_text(encoding="utf-8"))
    Draft202012Validator(runtime_schema).validate(readback)
    assert len(readback["fields"]) == 125
    assert all(len(field["rendered_geometry_candidates"]) == 1 for field in readback["fields"])

    # The no-manifest intake run should feed the normalized catalog geometry
    # store without inventing semantic mappings or requiring a second renderer pass.
    catalog_database = tmp_path / f"t1135-catalog-geometry-{language}.sqlite"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, catalog_database)
    promoted = promote_intake_xfa_geometry(database, catalog_database, digest)
    assert promoted["promoted_geometry_count"] == 125
    assert promoted["unresolved_geometry_count"] == 0
    catalog_contract = describe_form(
        catalog_database, "T1135", language, manifest["edition"],
    )
    assert sum(bool(field["xfa_geometry"]) for field in catalog_contract["semantic_fields"]) > 52
    assert next(
        field for field in catalog_contract["semantic_fields"]
        if field["printed_identifier"] == "reporting_entity_city"
    )["xfa_geometry"]


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_generic_t2_geometry_discovery_without_field_manifest(tmp_path):
    """Discover T2 XFA widget boxes by PDF.js names and option structure without selectors."""
    pdf = T2_FIXTURES["en"]
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    database = tmp_path / "t2-geometry-discovery.sqlite"
    ingest_unclassified_pdf(pdf, database, source_form_id="T2", source_language="en")
    report_path = tmp_path / "t2-discovered-geometry.json"
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--discover-controls", "true", "--output-json", str(report_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["template_sha256"] == digest
    assert report["xfa_mode"] == "hybrid_pdf_with_xfa"
    assert report["discovered_control_count"] == 338
    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-intake-xfa-geometry-discovery",
         "--database", str(database), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    result = json.loads(imported.stdout)
    assert result["geometry_count"] == 338
    assert result["unmatched_control_count"] == 0
    assert result["unmapped_xfa_candidate_count"] == 30
    assert len(result["unmapped_xfa_candidates"]) == 30
    assert all(item["status"] == "unmapped_after_conservative_control_matching"
               and item["template_path"] and item["control_type"]
               for item in result["unmapped_xfa_candidates"])
    assert all("native_widget_geometry_candidates" in item
               for item in result["unmapped_xfa_candidates"])
    assert result["combined_geometry_candidate_count"] + result["candidates_without_any_bbox_count"] == (
        result["raw_xfa_candidate_count"]
    )
    assert result["raw_xfa_candidate_count"] == 368
    assert result["native_widget_geometry_candidate_count"] == 368
    assert result["candidates_without_any_bbox_count"] == 0
    described = describe_intake(database, sha256=digest)
    intake_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json")
                               .read_text(encoding="utf-8"))
    Draft202012Validator(intake_schema).validate(described)
    mapped = [field for field in described["documents"][0]["field_candidates"]
              if field["rendered_geometry_candidates"]]
    assert len(mapped) == 338
    candidate = next(field for field in mapped
                     if field["source_ref"] == "form1.Page1.ID_Sub.Left_sub.Field_011")
    assert candidate["printed_identifier"] == "011"
    assert candidate["identifier_kind"] == "line"
    assert candidate["value_type_candidate"] == "text"
    assert candidate["localization"]["language"] == "en"
    assert candidate["localization"]["description_candidate"] == "Line 011. Address of head office."
    assert candidate["widget_candidates"] and candidate["rendered_geometry_candidates"]
    coverage = intake_coverage_report(database)
    coverage_row = next(item for item in coverage["document_coverage"] if item["sha256"] == digest)
    assert coverage_row["xfa_control_candidate_count"] == 368
    assert coverage_row["xfa_control_with_native_widget_bbox_count"] == 368
    assert coverage_row["xfa_control_with_rendered_bbox_count"] == 338
    assert coverage_row["xfa_control_with_any_bbox_count"] == 368
    assert coverage_row["xfa_control_without_bbox_count"] == 0
    values = {candidate["candidate_id"]: "123 Example Street"}
    filled_pdf = tmp_path / "t2-geometry-discovery-filled.pdf"
    filled = fill_intake_xfa_fields(pdf, database, digest, values, filled_pdf)
    assert {field["candidate_id"]: field["readback_value"] for field in filled["written"]} == values
    with sqlite3.connect(database) as db:
        geometry_row = db.execute(
            "SELECT evidence_json FROM intake_xfa_rendered_geometry "
            "WHERE sha256=? AND candidate_id=? ORDER BY renderer_version LIMIT 1",
            (digest, candidate["candidate_id"]),
        ).fetchone()
    geometry_field = json.loads(geometry_row[0])["field"]
    expected_path = tmp_path / "t2-geometry-discovery-expected.json"
    expected_path.write_text(json.dumps([{
        "field_name": geometry_field["field_name"],
        "page_index": geometry_field["page_index"],
        "expected_value": values[candidate["candidate_id"]],
    }]), encoding="utf-8")
    appearance = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(filled_pdf), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert appearance.returncode == 0, appearance.stderr
    appearance_report = json.loads(appearance.stdout)
    assert appearance_report["appearance_status"] == "all_expected_values_visible"
    readback = read_intake_xfa_fields(
        filled_pdf, database, digest, [field["candidate_id"] for field in mapped],
    )
    runtime_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
                                .read_text(encoding="utf-8"))
    Draft202012Validator(runtime_schema).validate(readback)
    assert len(readback["fields"]) == 338
    assert all(len(field["rendered_geometry_candidates"]) == 1 for field in readback["fields"])
    assert next(field for field in readback["fields"]
                if field["candidate_id"] == candidate["candidate_id"])["value"] == values[candidate["candidate_id"]]

    catalog_database = tmp_path / "t2-catalog-geometry.sqlite"
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, catalog_database)
    promoted = promote_intake_xfa_geometry(database, catalog_database, digest)
    assert promoted["promoted_geometry_count"] == 338
    assert promoted["unresolved_geometry_count"] == 0
    catalog_contract = describe_form(
        catalog_database, "T2", "en", manifest["edition"],
    )
    assert any(
        field["source_template_path"] == candidate["source_ref"] and field["xfa_geometry"]
        for field in catalog_contract["semantic_fields"]
    )


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_generic_t1_geometry_discovery_without_field_manifest(tmp_path, language):
    """Discover federal T1 widget boxes by XFA paths and choice structure, without selectors."""
    pdf = T1_NATIONAL_FIXTURES[language]
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    database = tmp_path / f"t1-geometry-discovery-{language}.sqlite"
    ingest_unclassified_pdf(pdf, database, source_form_id="5000-R", source_language=language)
    report_path = tmp_path / f"t1-discovered-geometry-{language}.json"
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--discover-controls", "true", "--output-json", str(report_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["template_sha256"] == digest
    assert report["xfa_mode"] == "hybrid_pdf_with_xfa"
    assert report["discovered_control_count"] == 262
    assert all(not field["field_label"] and field["visible"] for field in report["fields"])
    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-intake-xfa-geometry-discovery",
         "--database", str(database), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    result = json.loads(imported.stdout)
    assert result["geometry_count"] == report["discovered_control_count"]
    assert result["unmatched_control_count"] == 0
    assert result["unmapped_xfa_candidate_count"] == 32
    assert len(result["unmapped_xfa_candidates"]) == 32
    assert all(item["status"] == "unmapped_after_conservative_control_matching"
               and item["template_path"] and item["control_type"]
               for item in result["unmapped_xfa_candidates"])
    assert all("native_widget_geometry_candidates" in item
               for item in result["unmapped_xfa_candidates"])
    assert result["combined_geometry_candidate_count"] + result["candidates_without_any_bbox_count"] == (
        result["raw_xfa_candidate_count"]
    )
    assert result["raw_xfa_candidate_count"] == 294
    assert result["combined_geometry_candidate_count"] == 278
    assert result["candidates_without_any_bbox_count"] == 16
    assert result["page_counter_without_bbox_candidate_count"] == 16
    assert result["unclassified_without_bbox_candidate_count"] == 0
    assert all(item["role_candidate"] == "page_counter"
               and item["role_review_status"] == "review_required"
               for item in result["candidates_without_any_bbox"])
    coverage = intake_coverage_report(database)
    coverage_row = next(item for item in coverage["document_coverage"] if item["sha256"] == digest)
    assert coverage_row["xfa_control_candidate_count"] == 294
    assert coverage_row["xfa_control_with_native_widget_bbox_count"] == 276
    assert coverage_row["xfa_control_with_rendered_bbox_count"] == 262
    assert coverage_row["xfa_control_with_any_bbox_count"] == 278
    assert coverage_row["xfa_control_without_bbox_count"] == 16
    described = describe_intake(database, sha256=digest)
    intake_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json")
                               .read_text(encoding="utf-8"))
    Draft202012Validator(intake_schema).validate(described)
    page_counter_candidates = [
        field for field in described["documents"][0]["field_candidates"]
        if field["bbox_role_candidate"] == "page_counter"
    ]
    assert len(page_counter_candidates) == 16
    assert all(field["bbox_role_method"] == "xfa_page_counter_path_candidate_v1"
               and field["bbox_role_review_status"] == "review_required"
               and not field["widget_candidates"]
               and not field["rendered_geometry_candidates"]
               for field in page_counter_candidates)
    mapped = [field for field in described["documents"][0]["field_candidates"]
              if field["rendered_geometry_candidates"]]
    assert len(mapped) == report["discovered_control_count"]
    candidates_by_ref = {field["source_ref"]: field for field in mapped}
    selected = [
        candidates_by_ref[f"form1.Page1.Identification.{suffix}"]
        for suffix in ("ID_FirstNameInitial", "ID_LastName")
    ]
    employment_income = next(
        field for field in mapped
        if field["printed_identifier"] == "10100"
        and field["identifier_kind"] == "line"
        and field["value_type_candidate"] == "decimal"
    )
    assert employment_income["localization"]["language"] == language
    assert employment_income["localization"]["description_candidate"]
    assert employment_income["widget_candidates"] and employment_income["rendered_geometry_candidates"]
    selected.append(employment_income)
    values = {
        selected[0]["candidate_id"]: "Ada",
        selected[1]["candidate_id"]: "Lovelace",
        employment_income["candidate_id"]: "1234.56",
    }
    filled_pdf = tmp_path / f"t1-geometry-discovery-filled-{language}.pdf"
    filled = fill_intake_xfa_fields(pdf, database, digest, values, filled_pdf)
    assert {field["candidate_id"]: field["readback_value"] for field in filled["written"]} == values
    with sqlite3.connect(database) as db:
        geometry_evidence = {
            candidate_id: json.loads(row[0])["field"]
            for candidate_id, row in (
                (candidate["candidate_id"], db.execute(
                    "SELECT evidence_json FROM intake_xfa_rendered_geometry "
                    "WHERE sha256=? AND candidate_id=? ORDER BY renderer_version LIMIT 1",
                    (digest, candidate["candidate_id"]),
                ).fetchone()) for candidate in selected
            )
        }
    expected_fields = [{
        "field_name": geometry_evidence[candidate["candidate_id"]]["field_name"],
        "page_index": geometry_evidence[candidate["candidate_id"]]["page_index"],
        "expected_value": values[candidate["candidate_id"]],
    } for candidate in selected]
    expected_fields.sort(key=lambda field: field["page_index"])
    expected_path = tmp_path / f"t1-geometry-discovery-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    appearance = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(filled_pdf), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert appearance.returncode == 0, appearance.stderr
    appearance_report = json.loads(appearance.stdout)
    assert appearance_report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in appearance_report["fields"])
    readback = read_intake_xfa_fields(
        filled_pdf, database, digest, [field["candidate_id"] for field in mapped],
    )
    runtime_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
                                .read_text(encoding="utf-8"))
    Draft202012Validator(runtime_schema).validate(readback)
    assert len(readback["fields"]) == report["discovered_control_count"]
    assert all(len(field["rendered_geometry_candidates"]) == 1 for field in readback["fields"])
    readback_by_id = {field["candidate_id"]: field for field in readback["fields"]}
    assert {candidate_id: readback_by_id[candidate_id]["value"] for candidate_id in values} == values

    catalog_database = tmp_path / f"t1-catalog-geometry-{language}.sqlite"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, catalog_database)
    promoted = promote_intake_xfa_geometry(database, catalog_database, digest)
    assert promoted["promoted_geometry_count"] == 262
    assert promoted["unresolved_geometry_count"] == 0
    catalog_contract = describe_form(
        catalog_database, "5000-R", language, manifest["edition"],
    )
    assert any(
        field["printed_identifier"] == "10100" and field["xfa_geometry"]
        for field in catalog_contract["semantic_fields"]
    )


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
@pytest.mark.parametrize(
    "field_key", ["reporting_entity_type", "reporting_method", "foreign_property_cost_band"],
)
def test_t1135_reporting_exclusive_group_renders_bilingually(tmp_path, language, field_key):
    pdf = T1135_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1135-entity-type-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field = next(
        item for item in describe_form(database, "T1135", language, manifest["edition"])["semantic_fields"]
        if item["printed_identifier"] == field_key
    )
    output = tmp_path / f"t1135-entity-type-{language}.pdf"
    fill_form(pdf, {field["field_id"]: "2"}, output, database,
              "T1135", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-label", field["description"], "--radio-group", "true",
            "--template-path", field["source_template_path"],
            "--expected-radio-index", "1",
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["template_path"] == field["source_template_path"]
    assert report["appearance_status"] == "visible_radio_group_selection_matched"
    assert report["radio_selected_index"] == 1
    _persist_t1135_pdfjs_evidence(language, "radio", field_key, report)


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1135_country_and_currency_choice_labels_render_then_fillable(tmp_path, language):
    pdf = T1135_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1135-country-options-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T1135", language, manifest["edition"])
    country_fields = [
        field for field in contract["semantic_fields"]
        if (field["printed_identifier"].startswith("table")
            and field["printed_identifier"].endswith("_cell2"))
        or field["printed_identifier"].startswith("part_a_country_code_")
        or field["printed_identifier"] == "reporting_entity_country_code"
    ]
    assert len(country_fields) == 11
    currency_field = next(
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] == "functional_currency_code"
    )

    def render(template_path, label, source_pdf, expected, report_path):
        result = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(source_pdf),
                "--field-label", label, "--template-path", template_path,
                "--expected", expected,
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer",
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stderr
        report_path.write_text(result.stdout, encoding="utf-8")
        report = json.loads(result.stdout)
        assert report["rendered_options"]
        return report

    # Inspect the blank XFA controls through PDF.js. The importer only promotes
    # choices after their rendered value/label sequence matches the XFA source.
    for field in country_fields:
        report_path = tmp_path / f"country-options-{field['printed_identifier']}.json"
        report = render(
            field["source_template_path"], field["description"], pdf, "", report_path,
        )
        _persist_t1135_pdfjs_evidence(
            language, "choices", field["printed_identifier"], report,
        )
        extracted_values = [option["option_value"] for option in field["options"]]
        rendered_options = report["rendered_options"]
        rendered_values = [option["value"].strip() for option in rendered_options]
        if len(rendered_values) == len(extracted_values) + 1:
            placeholder = rendered_options[1]
            assert placeholder["value"].strip() == ""
            assert placeholder["label"] == "" and not placeholder["selected"]
            rendered_values.pop(1)
        assert rendered_values == extracted_values
        assert all(
            option["label"] for option in report["rendered_options"]
            if option["value"].strip()
        )
        imported = subprocess.run(
            [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry",
             "--database", str(database), "--report", str(report_path)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert imported.returncode == 0, imported.stderr
        assert json.loads(imported.stdout)["verified_option_count"] > 0

    currency_options_path = tmp_path / f"functional-currency-options-{language}.json"
    currency_options = render(
        currency_field["source_template_path"], currency_field["description"],
        pdf, "", currency_options_path,
    )
    _persist_t1135_pdfjs_evidence(
        language, "choices", currency_field["printed_identifier"], currency_options,
    )
    assert [option["value"].strip() for option in currency_options["rendered_options"]] == [
        "", "AUD", "EUR", "GBP", "JPY", "USD",
    ]
    assert all(option["label"] for option in currency_options["rendered_options"] if option["value"].strip())
    currency_import = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry",
         "--database", str(database), "--report", str(currency_options_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert currency_import.returncode == 0, currency_import.stderr
    assert json.loads(currency_import.stdout)["verified_option_count"] == 5

    mapped_contract = describe_form(database, "T1135", language, manifest["edition"])
    mapped_fields = [
        field for field in mapped_contract["semantic_fields"]
        if (field["printed_identifier"].startswith("table")
            and field["printed_identifier"].endswith("_cell2"))
        or field["printed_identifier"].startswith("part_a_country_code_")
        or field["printed_identifier"] == "reporting_entity_country_code"
    ]
    mapped_currency = next(
        field for field in mapped_contract["semantic_fields"]
        if field["printed_identifier"] == "functional_currency_code"
    )
    verified_dropdown_values = {field["field_id"]: "USA" for field in mapped_fields}
    verified_dropdown_values[mapped_currency["field_id"]] = "USD"
    assert all(
        any(option["option_value"] == "USA"
            and option["mapping_status"] == "verified_pdfjs_rendered_option"
            for option in field["options"])
        for field in mapped_fields
    )
    assert any(
        option["option_value"] == "USD"
        and option["mapping_status"] == "verified_pdfjs_rendered_option"
        for option in mapped_currency["options"]
    )
    values = {}
    unbound_semantic_ids = set()
    for index, field in enumerate(mapped_contract["semantic_fields"]):
        field_id = field["field_id"]
        if field["binding_status"] == "candidate_unbound_xfa":
            unbound_semantic_ids.add(field_id)
            continue
        if field["binding_status"] == "candidate_read_only_static":
            continue
        if field_id in verified_dropdown_values:
            value = verified_dropdown_values[field_id]
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "date":
            value = "2025-01-01" if field["printed_identifier"] == "taxation_period_from" else "2025-12-31"
        elif field["value_type"] == "decimal":
            value = str(index + 1)
        elif field["value_type"] == "enum":
            if field["printed_identifier"] in {
                "reporting_entity_type", "reporting_method", "foreign_property_cost_band",
            }:
                # The three XFA exclGroups have dedicated bilingual PDF.js
                # radio-selection tests; use their source-mapped value here.
                value = "2"
            else:
                pytest.fail(f"enum has no rendered choice evidence: {field['printed_identifier']}")
        else:
            identifier = field["printed_identifier"]
            if "phone" in identifier:
                value = "6135550123"
            elif "postal_code" in identifier:
                value = "K1A0B1"
            else:
                value = "X"
        values[field_id] = value
    assert len(values) == 52

    values_path = tmp_path / f"country-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t1135-country-filled-{language}.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(values_path), "--output", str(output), "--form", "T1135",
         "--edition", manifest["edition"], "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    assert json.loads(filled.stdout)["readback"] == values
    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    read_result = json.loads(read.stdout)
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(read_schema).validate(read_result)
    assert read_result["status"] == "partial"
    read_fields = {field["field_id"]: field for field in read_result["fields"]}
    all_semantic_ids = {field["field_id"] for field in mapped_contract["semantic_fields"]}
    assert len(all_semantic_ids) == 89
    assert all_semantic_ids <= set(read_fields)
    assert set(values) <= set(read_fields)
    assert {field_id: read_fields[field_id]["value"] for field_id in values} == values
    for field_id in unbound_semantic_ids:
        assert read_fields[field_id]["value_status"] == "explicit_no_bind"
        assert read_fields[field_id]["value"] is None

    for field in [*mapped_fields, mapped_currency]:
        report_path = tmp_path / f"country-filled-{field['printed_identifier']}.json"
        report = render(
            field["source_template_path"], field["description"], output,
            values[field["field_id"]], report_path,
        )
        assert report["appearance_status"] == "visible_value_matched"
        assert report["display_value"] == values[field["field_id"]]
        imported = subprocess.run(
            [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry",
             "--database", str(database), "--report", str(report_path)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert imported.returncode == 0, imported.stderr


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1135_property_checkboxes_render_and_import_geometry_bilingually(tmp_path, language):
    pdf = T1135_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1135-property-checkboxes-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T1135", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["printed_identifier"].startswith("property_type_")
    ]
    assert len(fields) == 7
    values = {field["field_id"]: index % 2 == 0 for index, field in enumerate(fields)}
    output = tmp_path / f"t1135-property-checkboxes-filled-{language}.pdf"
    fill_form(pdf, values, output, database, "T1135", manifest["edition"], language)

    for field in fields:
        expected_checked = values[field["field_id"]]
        report_path = tmp_path / f"{field['printed_identifier']}-{language}.json"
        rendered = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(output),
                "--field-label", field["description"],
                "--template-path", field["source_template_path"],
                "--expected-checked", str(expected_checked).lower(),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer",
            capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report_path.write_text(rendered.stdout, encoding="utf-8")
        report = json.loads(rendered.stdout)
        _persist_t1135_pdfjs_evidence(
            language, "property-checks", field["printed_identifier"], report,
        )
        assert report["checked"] is expected_checked
        assert report["value"] == ("1" if expected_checked else "0")
        assert report["appearance_status"] == "visible_checkbox_state_matched"
        imported = subprocess.run(
            [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry",
             "--database", str(database), "--report", str(report_path)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert imported.returncode == 0, imported.stderr

    readback = read_form(output, database, "T1135", manifest["edition"], language, list(values))
    observed = {field["field_id"]: field for field in readback["fields"]}
    assert {field_id: field["value"] for field_id, field in observed.items()} == values
    assert all(field["evidence"] for field in observed.values())


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_certification_date_and_telephone_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-certification-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["printed_identifier"] in {
            "taxpayer_certification_date", "taxpayer_telephone",
            "taxpayer_marital_status_change_date", "taxpayer_canada_residency_entry_date",
            "taxpayer_canada_residency_departure_date",
        }
    }
    assert len(fields) == 5
    values = {
        fields["taxpayer_certification_date"]["field_id"]: "2025-12-31",
        fields["taxpayer_telephone"]["field_id"]: "613-555-0199",
        fields["taxpayer_marital_status_change_date"]["field_id"]: "0615",
        fields["taxpayer_canada_residency_entry_date"]["field_id"]: "0102",
        fields["taxpayer_canada_residency_departure_date"]["field_id"]: "1201",
    }
    output = tmp_path / f"t1-certification-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == values
    observed = read_form(output, database, "5006-R", manifest["edition"], language, list(values))["fields"]
    assert {field["field_id"]: field["value"] for field in observed} == values
    expected = []
    for field_key, value in (
        ("taxpayer_certification_date", "2025-12-31"),
        ("taxpayer_telephone", "613-555-0199"),
        ("taxpayer_marital_status_change_date", "0615"),
        ("taxpayer_canada_residency_entry_date", "0102"),
        ("taxpayer_canada_residency_departure_date", "1201"),
    ):
        field = fields[field_key]
        assert field["format_picture"] == (
            "text{9999-99-99}" if field_key == "taxpayer_certification_date"
            else "text{999-999-9999}" if field_key == "taxpayer_telephone"
            else "text{9999}"
        )
        page_index = 7 if field_key in {
            "taxpayer_certification_date", "taxpayer_telephone",
        } else 0
        assert len(field["widgets"]) == 1 and field["widgets"][0]["page_index"] == page_index
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": page_index,
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-certification-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 5
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule50_all_mapped_fields_render_bilingually(tmp_path, language):
    """PDF.js confirms every header and shareholder row value is visible."""
    pdf = T2SCH50_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch50-{language}-appearance.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH50", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 63

    values = {}
    expected = []
    for field in fields:
        identifier = field["printed_identifier"]
        occurrence = field["occurrence"]
        if field["identifier_kind"] == "field_key":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Example Corporation",
                "tax_year_end": "2025-12-31",
            }[identifier]
        elif identifier == "100":
            value = f"Shareholder {occurrence + 1}"
        elif identifier == "200":
            value = "NR"
        elif identifier == "300":
            value = f"{occurrence + 1:09d}"
        elif identifier == "350":
            value = f"T{occurrence + 1:08d}"
        elif identifier in {"400", "500"}:
            value = "0.00" if occurrence == 0 else "12.50"
        else:
            raise AssertionError(f"unexpected Schedule 50 field {field['field_id']}")
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            # PDF.js displays the compact date required by the source widget's
            # YYYYMMDD picture while the public contract accepts ISO dates.
            "expected_value": "20251231" if field["value_type"] == "date" else value,
        })

    output = tmp_path / f"t2sch50-{language}-all-fields.pdf"
    filled = fill_form(
        pdf, values, output, database, "T2SCH50", manifest["edition"], language,
    )
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch50-{language}-expected.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 63
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_paid_preparer_contacts_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-preparer-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["printed_identifier"] in {"paid_preparer_name", "paid_preparer_telephone"}
    }
    assert set(fields) == {"paid_preparer_name", "paid_preparer_telephone"}
    assert "10 digits" in fields["paid_preparer_telephone"]["filling_instructions"] if language == "en" else (
        "10 chiffres" in fields["paid_preparer_telephone"]["filling_instructions"]
    )
    values = {
        fields["paid_preparer_name"]["field_id"]: "Preparer Example",
        fields["paid_preparer_telephone"]["field_id"]: "613-555-0123",
    }
    output = tmp_path / f"t1-preparer-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields = []
    for key, value in (("paid_preparer_name", "Preparer Example"),
                       ("paid_preparer_telephone", "613-555-0123")):
        field = fields[key]
        assert len(field["widgets"]) == 1 and field["widgets"][0]["page_index"] == 7
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": 7,
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expected_path = tmp_path / f"t1-preparer-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 2
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_date_of_death_and_repeated_line_amounts_render_bilingually(
    tmp_path, language, suffix,
):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-review-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    fields = {
        field["field_id"]: field
        for field in contract["semantic_fields"]
        if (
            field["identifier_kind"] == "field_key"
            and field["printed_identifier"] == "taxpayer_date_of_death"
        ) or (
            field["identifier_kind"] == "line"
            and field["printed_identifier"] in {"27", "96", "108", "125"}
        )
    }
    assert len(fields) == 9
    values = {}
    expected_fields = []
    for index, field in enumerate(fields.values()):
        if field["printed_identifier"] == "taxpayer_date_of_death":
            value = "20251231"
            page_index = 0
        else:
            value = "0.00" if index % 2 == 0 else "1234.56"
            page_index = {"27": 2, "96": 5, "108": 5, "125": 6}[field["printed_identifier"]]
        values[field["field_id"]] = value
        assert len(field["widgets"]) == 1
        assert field["widgets"][0]["page_index"] == page_index
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": page_index,
            "widget_index": field["widgets"][0]["widget_index"],
        })
    output = tmp_path / f"t1-review-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == values
    readback = read_form(output, database, "5006-R", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-review-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 9
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("value", "selected_index"), [("yes", 0), ("no", 1)])
def test_t1_paid_preparer_fee_choice_renders_selected_checkbox(
    tmp_path, language, suffix, value, selected_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-{language}-preparer-fee.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:line:49000:0:enum"
    field = next(item for item in describe_form(
        database, "5006-R", language, manifest["edition"]
    )["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t1-{language}-preparer-fee-{value}.pdf"
    filled = fill_form(pdf, {field_id: value}, output, database,
                       "5006-R", manifest["edition"], language)
    assert filled["readback"] == {field_id: value}
    assert len(field["widgets"]) == 2
    assert [widget["field_name"].rsplit("[", 1)[0] for widget in field["widgets"]] == [
        field["widgets"][0]["field_name"].rsplit("[", 1)[0]
    ] * 2
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["widgets"][0]["field_name"],
         "--expected-checked-index", str(selected_index)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_indices"] == [selected_index]
    assert report["appearance_status"] == "visible_checkbox_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_tax_reduction_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-tax-reduction-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    wanted = {"J": [0], "K": [0], "L": [0], "N": [0, 1], "O": [0], "P": [0]}
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"] in wanted
        and field["source_template_path"].startswith("form1.Page5.Tax_Reduction_sub.")
    ]
    fields.sort(key=lambda field: (field["printed_identifier"], field["occurrence"]))
    assert [(field["printed_identifier"], field["occurrence"]) for field in fields] == [
        (code, occurrence) for code, occurrences in wanted.items() for occurrence in occurrences
    ]
    values = {field["field_id"]: f"{index + 501}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-tax-reduction-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 4,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected.sort(key=lambda item: item["widget_index"])
    expected_path = tmp_path / f"t2-{language}-tax-reduction-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 7
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_refundable_portion_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-refundable-portion-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["field_id"].startswith(f"T2:{manifest['edition']}:field_key:refundable_portion_")
    ]
    fields.sort(key=lambda field: field["widgets"][0]["widget_index"])
    assert len(fields) == 17
    values = {field["field_id"]: f"{index + 701}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-refundable-portion-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 5,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected_path = tmp_path / f"t2-{language}-refundable-portion-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 17
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_dividend_refund_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-dividend-refund-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["field_id"].startswith(f"T2:{manifest['edition']}:field_key:dividend_refund_amount_")
    ]
    fields.sort(key=lambda field: field["widgets"][0]["widget_index"])
    assert len(fields) == 10
    values = {field["field_id"]: f"{index + 901}.75" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-dividend-refund-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 6,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected_path = tmp_path / f"t2-{language}-dividend-refund-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 10
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_refundable_dividend_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-refundable-dividend-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["field_id"].startswith(f"T2:{manifest['edition']}:field_key:refundable_dividend_")
    ]
    fields.sort(key=lambda field: field["widgets"][0]["widget_index"])
    assert len(fields) == 14
    values = {field["field_id"]: f"{index + 1101}.50" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-refundable-dividend-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 6,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected_path = tmp_path / f"t2-{language}-refundable-dividend-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 14
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_part1_tax_amounts_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-part1-tax-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    line_ids = {
        f"T2:{manifest['edition']}:line:632:0:decimal",
        f"T2:{manifest['edition']}:line:636:0:decimal",
    }
    fields = [
        field for field in contract["semantic_fields"]
        if field["field_id"].startswith(f"T2:{manifest['edition']}:field_key:part1_tax_amount_")
        or field["field_id"] in line_ids
    ]
    fields.sort(key=lambda field: field["widgets"][0]["widget_index"])
    assert len(fields) == 12
    values = {field["field_id"]: f"{index + 1301}.50" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-part1-tax-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 7,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected_path = tmp_path / f"t2-{language}-part1-tax-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 12
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "25e"), ("fr", "25f")])
def test_t2sch1_line_101_decimal_is_visible_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH1:{manifest['edition']}:line:101:0:decimal"
    output = tmp_path / f"t2sch1-{language}-line101.pdf"
    fill_form(
        pdf, {field_id: "1234.56"}, output, database,
        "T2SCH1", manifest["edition"], language,
    )
    screenshot = tmp_path / f"t2sch1-{language}-line101.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", T2SCH1_FIELD_PATH, "--expected", "1234.56",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix,cell", [
    ("en", "25e", "Cell1"), ("fr", "25f", "Cellule1"),
])
def test_t2sch1_other_table_description_and_amount_render_bilingually(tmp_path, language, suffix, cell):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-table-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {
        f"T2SCH1:{manifest['edition']}:line:605:0:text": "Other costs",
        f"T2SCH1:{manifest['edition']}:line:295:0:decimal": "123.45",
    }
    output = tmp_path / f"t2sch1-table-{language}.pdf"
    fill_form(pdf, values, output, database, "T2SCH1", manifest["edition"], language)
    paths_and_values = [
        (f"form1[0].Page3[0].P3_content[0].P3_table[0].Row1[0].{cell}[0]", "Other costs"),
        (f"form1[0].Page3[0].P3_content[0].P3_table[0].Row1[0].{cell[:-1]}2[0]", "123.45"),
    ]
    for index, (field_path, expected) in enumerate(paths_and_values):
        screenshot = tmp_path / f"t2sch1-table-{language}-{index}.png"
        result = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(output),
                "--field-name", field_path, "--expected", expected,
                "--screenshot", str(screenshot),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer",
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        report = json.loads(result.stdout)
        assert report["renderer"] == "Mozilla PDF.js"
        assert report["template_sha256"] == manifest["sha256"]
        assert report["baseline_display_value"] == ""
        assert report["value"] == expected
        assert report["visible"] is True
        assert report["appearance_status"] == "visible_value_matched"
        assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "25e"), ("fr", "25f")])
def test_t2sch1_all_tax_fields_roundtrip_and_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-all-fields-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH1", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["value_type"] in {"decimal", "text"}
        and field["binding_status"] == "candidate_acroform_only"
    ]
    assert len(fields) == 145
    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.37"
        else:
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
                "line": f"Item {index + 1}",
            }[field["identifier_kind"]]
        assert field["pdf_field_name_candidate"]
        assert field["widgets"]
        values[field["field_id"]] = value
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2sch1-all-fields-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH1", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback = read_form(output, database, "T2SCH1", manifest["edition"], language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
    assert all(item["value_status"] == "present" for item in readback["fields"])
    expected_path = tmp_path / f"t2sch1-render-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 145
    assert report["appearance_status"] == "all_expected_values_visible"
    assert len(report["fields"]) == 145
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix,pdf_field", [
    ("en", "e", "form1[0].Page2[0].P1_ctnd[0].inpt130[0]"),
    ("fr", "f", "form1[0].Page2[0].Part1_cont_Subform[0].inpt130[0]"),
])
def test_t2sch4_line_130_decimal_is_visible_bilingually(tmp_path, language, suffix, pdf_field):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH4:{manifest['edition']}:line:130:0:decimal"
    output = tmp_path / f"t2sch4-{language}-line130.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database,
              "T2SCH4", manifest["edition"], language)
    screenshot = tmp_path / f"t2sch4-{language}-line130.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field,
            "--expected", "1234.56", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize("checked", [False, True])
def test_t2sch4_line_190_single_checkbox_renders_bilingually(tmp_path, language, suffix, checked):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH4:{manifest['edition']}:line:190:0:boolean"
    contract = describe_form(database, "T2SCH4", language, manifest["edition"])
    field = next(item for item in contract["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t2sch4-{language}-line190-{checked}.pdf"
    fill_form(pdf, {field_id: checked}, output, database,
              "T2SCH4", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", field["pdf_field_name_candidate"],
            "--expected-checked", "true" if checked else "false",
            "--screenshot", str(tmp_path / f"t2sch4-{language}-line190-{checked}.png"),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked"] is checked
    assert report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch4_loss_table_sample_cells_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", language, manifest["edition"])
    selected = ["P6-R01-C01", "P6-R01-C02", "P6-R10-C01", "P6-R10-C02", "P6-R20-C01", "P6-R20-C02"]
    fields = {item["printed_identifier"]: item for item in contract["semantic_fields"]}
    values = {}
    expected_fields = []
    for key in selected:
        field = fields[key]
        _, row_part, column_part = key.split("-")
        row_number = int(row_part[1:])
        column_number = int(column_part[1:])
        value = str(2000 + row_number) if column_number == 1 else f"{row_number * 1000 + column_number}.25"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2sch4-{language}-loss-samples.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH4", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2sch4-{language}-loss-expectations.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch4_partnership_table_sample_cells_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", language, manifest["edition"])
    fields = {item["printed_identifier"]: item for item in contract["semantic_fields"]}
    sample_ids = [
        "P7-T1-R01-C01-L600-S1", "P7-T1-R01-C01-L600-S2",
        "P7-T1-R03-C04-L606", "P7-T2-R03-C03-L634",
        "P7-T3-R03-C02-L662", "P7-T3-R05-C06-L680",
    ]
    values = {}
    expected_fields = []
    for printed in sample_ids:
        field = fields[printed]
        value = "123456789" if printed.endswith("-S1") else (
            "0001" if printed.endswith("-S2") else f"{len(expected_fields) + 1}234.75"
        )
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2sch4-{language}-partnership-samples.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH4", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2sch4-{language}-partnership-expectations.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch4_parts1_to5_repeated_amounts_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", language, manifest["edition"])
    fields = {
        (item["identifier_kind"], item["printed_identifier"], item["occurrence"]): item
        for item in contract["semantic_fields"]
    }
    keys = [
        ("line", "102", 0), ("line", "102", 1),
        ("amount_code", "1H", 0),
        ("amount_code", "1Q", 0), ("amount_code", "1Q", 1),
        ("line", "485", 0), ("line", "485", 1),
    ]
    values = {}
    expected_fields = []
    for index, key in enumerate(keys):
        field = fields[key]
        value = f"{index + 1}234.75"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2sch4-{language}-parts1-to5-samples.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH4", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2sch4-{language}-parts1-to5-expectations.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "expected_count"), [
    ("en", "e", 258), ("fr", "f", 255),
])
def test_t2_schedule4_all_package_inputs_render_bilingually(
    tmp_path, language, suffix, expected_count,
):
    """Verify every caller-supplied Schedule 4 package value in PDF.js."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-{language}-all-inputs.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] in {"130", "190", "602", "632"}
        and field["identifier_kind"] == "line"
        or field["printed_identifier"].startswith("P6-R")
        or field["printed_identifier"].startswith("P7-T")
        or (field["method_version"] == "t2-schedule4-unbound-amount-exact-path-v1"
            and not (
                (language == "fr" and field["printed_identifier"] in {"4B", "4I"})
                or (language == "en" and field["printed_identifier"] == "3F")
            ))
        or field["method_version"] == "t2-schedule4-header-exact-path-v1"
        or field["method_version"] == "t2-schedule4-part7-current-year-total-v1"
        or (field["method_version"] == "t2-schedule4-label-aligned-alias-v1"
            and field["printed_identifier"] != "1I")
        or (language == "en" and field["identifier_kind"] == "amount_code"
            and field["printed_identifier"] == "1H" and field["occurrence"] == 1)
    ]
    assert len(fields) == expected_count

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        printed = field["printed_identifier"]
        if value_type == "boolean":
            value = language == "en"
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "year":
            row_match = re.search(r"-R(\d+)-", printed)
            value = str(2000 + int(row_match.group(1))) if row_match else "2020"
        elif value_type == "decimal":
            value = f"{index + 1}.75"
        elif value_type == "identifier":
            value = "123456789RC0001"
        elif value_type == "text":
            if printed.startswith("P7-T") and "-S" in printed:
                value = "123456789" if printed.endswith("-S1") else "0001"
            else:
                value = "Schedule 4 test corporation"
        else:
            raise AssertionError(f"unexpected Schedule 4 input type {value_type!r}")

        assert len(field["widgets"]) == 1
        assert field["pdf_field_name_candidate"]
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if value_type == "boolean":
            expected["expected_checked"] = value
        else:
            expected_value = str(value)
            if (
                field["method_version"] == "t2-schedule4-header-exact-path-v1"
                and field["printed_identifier"] == "tax_year_end"
            ):
                expected_value = expected_value.replace("-", "")
            expected["expected_value"] = expected_value
        expected_fields.append(expected)

    assert len(values) == expected_count
    output = tmp_path / f"t2sch4-{language}-all-inputs.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH4", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch4-{language}-all-inputs.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t2sch4_english_line_1i_alias_renders_when_filled_alone(tmp_path):
    """Check the repeated XFA alias independently of the adjacent 1G instance."""
    pdf = ROOT / "data/sources/t2-schedules/t2sch4-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "t2sch4-en-1i.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", "en", manifest["edition"])
    field = next(
        item for item in contract["semantic_fields"]
        if item["method_version"] == "t2-schedule4-label-aligned-alias-v1"
        and item["printed_identifier"] == "1I"
    )
    output = tmp_path / "t2sch4-en-1i.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: "1234.56"}, output, database,
        "T2SCH4", manifest["edition"], "en",
    )
    assert filled["readback"] == {field["field_id"]: "1234.56"}
    screenshot = tmp_path / "t2sch4-en-1i.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--field-name", field["pdf_field_name_candidate"], "--expected", "1234.56",
             "--field-match-index", "1",
             "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["visible"] is True


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("printed_identifier", "occurrence"), [
    ("4B", 0), ("4B", 1), ("4I", 0), ("4I", 1),
])
def test_t2sch4_french_part4_repeated_amounts_render_by_instance(
    tmp_path, printed_identifier, occurrence,
):
    """Verify each French Case 1/2 value independently in its repeated PDF.js field."""
    pdf = ROOT / "data/sources/t2-schedules/t2sch4-fill-25f.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-fr-{printed_identifier}-{occurrence}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", "fr", manifest["edition"])
    field = next(
        item for item in contract["semantic_fields"]
        if item["identifier_kind"] == "amount_code"
        and item["printed_identifier"] == printed_identifier
        and item["occurrence"] == occurrence
    )
    value = f"{4200 + occurrence * 100}.75"
    output = tmp_path / f"t2sch4-fr-{printed_identifier}-{occurrence}.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: value}, output, database,
        "T2SCH4", manifest["edition"], "fr",
    )
    assert filled["readback"] == {field["field_id"]: value}
    screenshot = tmp_path / f"t2sch4-fr-{printed_identifier}-{occurrence}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["pdf_field_name_candidate"], "--expected", value,
         "--field-match-index", str(occurrence), "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["value"] == value and report["visible"] is True


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("occurrence", [0, 1])
def test_t2sch4_english_part3f_repeated_amounts_render_by_instance(tmp_path, occurrence):
    """Verify each English 3F occurrence in its separately positioned PDF widget."""
    pdf = ROOT / "data/sources/t2-schedules/t2sch4-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-en-3f-{occurrence}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", "en", manifest["edition"])
    field = next(
        item for item in contract["semantic_fields"]
        if item["identifier_kind"] == "amount_code"
        and item["printed_identifier"] == "3F"
        and item["occurrence"] == occurrence
    )
    value = f"6100.{occurrence + 25}"
    output = tmp_path / f"t2sch4-en-3f-{occurrence}.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: value}, output, database,
        "T2SCH4", manifest["edition"], "en",
    )
    assert filled["readback"] == {field["field_id"]: value}
    screenshot = tmp_path / f"t2sch4-en-3f-{occurrence}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["pdf_field_name_candidate"], "--expected", value,
         "--field-match-index", str(occurrence), "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["value"] == value and report["visible"] is True


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t2sch4_english_part1h_subtotal_render_by_instance(tmp_path):
    """Verify the pre-arrow 1H subtotal in the first of two shared-path widgets."""
    pdf = ROOT / "data/sources/t2-schedules/t2sch4-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "t2sch4-en-1h-subtotal.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH4", "en", manifest["edition"])
    field = next(
        item for item in contract["semantic_fields"]
        if item["identifier_kind"] == "amount_code"
        and item["printed_identifier"] == "1H" and item["occurrence"] == 0
    )
    value = "7654.32"
    output = tmp_path / "t2sch4-en-1h-subtotal.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: value}, output, database,
        "T2SCH4", manifest["edition"], "en",
    )
    assert filled["readback"] == {field["field_id"]: value}
    screenshot = tmp_path / "t2sch4-en-1h-subtotal.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["pdf_field_name_candidate"], "--expected", value,
         "--field-match-index", "1", "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["value"] == value and report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_path",
    [
        ("en", "e", "form1[0].Page2[0].Part1_SF[0].Province_Table_sf[0].Table[0].Row1[0].Cell2[0].Box103Field[0]"),
        ("fr", "f", "form1[0].Page2[0].Sect1_SF[0].Sect1_table_sf[0].Table[0].Rangée1[0].Cellule2[0].Ligne_103[0]"),
    ],
)
def test_t2sch5_line_103_decimal_is_visible_bilingually(tmp_path, language, suffix, field_path):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch5-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH5:{manifest['edition']}:line:103:0:decimal"
    output = tmp_path / f"t2sch5-{language}-line103.pdf"
    fill_form(
        pdf, {field_id: "12345.67"}, output, database,
        "T2SCH5", manifest["edition"], language,
    )
    screenshot = tmp_path / f"t2sch5-{language}-line103.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", field_path, "--expected", "12345.67",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "12345.67"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule5_all_writable_candidates_render_bilingually(
    tmp_path, language, suffix,
):
    """Verify every mapped Schedule 5 input and calculation-table value."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch5-{language}-all-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH5", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(contract["semantic_fields"]) == 322
    assert len(fields) == 322
    assert sum(
        field["identifier_kind"] == "amount_code"
        and field["occurrence"] in {0, 1}
        and ("Instance" in field["description"] or "Cas" in field["description"])
        for field in fields
    ) == 52

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "text":
            value = (
                "402" if field["printed_identifier"] == "100"
                else "Northwind Example Ltd." if field["printed_identifier"] == "corporation_name"
                else "A1"
            )
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
            assert field["pdf_match_status"] == "verified_single_checkbox"
        else:
            raise AssertionError(f"unexpected Schedule 5 value type {field['value_type']!r}")
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if field["value_type"] == "boolean":
            expected["expected_checked"] = value
        elif field["value_type"] == "date":
            expected["expected_value"] = value.replace("-", "")
        else:
            expected["expected_value"] = value
        expected_fields.append(expected)

    output = tmp_path / f"t2sch5-{language}-all-supported.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH5", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch5-{language}-all-supported.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch7_line_009_decimal_is_visible_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch7-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch7-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH7:{manifest['edition']}:line:009:0:decimal"
    output = tmp_path / f"t2sch7-{language}-line009.pdf"
    fill_form(
        pdf, {field_id: "9876.54"}, output, database,
        "T2SCH7", manifest["edition"], language,
    )
    screenshot = tmp_path / f"t2sch7-{language}-line009.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page2[0].Part3_sf[0].Ln009_sf[0].Amount_009[0]",
            "--expected", "9876.54", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "9876.54"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch7_all_mapped_candidates_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch7-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch7-{language}-all.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, "T2SCH7", language, manifest["edition"])["semantic_fields"]
    assert len(fields) == 235
    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "year":
            value = "2025"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001" if field["printed_identifier"] == "business_number" else "123456789"
        elif field["value_type"] == "text":
            value = "A"
        else:
            raise AssertionError(f"unexpected Schedule 7 value type {field['value_type']!r}")
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_value = (
            value.replace("-", "")
            if field["printed_identifier"] == "tax_year_end" else value
        )
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": expected_value,
        })

    output = tmp_path / f"t2sch7-{language}-all.pdf"
    fill = fill_form(pdf, values, output, database, "T2SCH7", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch7-{language}-all.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch18_line_101_decimal_is_visible_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch18-fill-19{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch18-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH18:{manifest['edition']}:line:101:0:decimal"
    contract = describe_form(database, "T2SCH18", language, manifest["edition"])
    line = next(field for field in contract["semantic_fields"] if field["field_id"] == field_id)
    output = tmp_path / f"t2sch18-{language}-line101.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database, "T2SCH18", manifest["edition"], language)
    screenshot = tmp_path / f"t2sch18-{language}-line101.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", line["widgets"][0]["field_name"], "--expected", "1234.56",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule18_all_candidates_render_bilingually(tmp_path, language, suffix):
    """Verify visible output for the full mapped Schedule 18 value slice."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch18-fill-19{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch18-{language}-all-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH18", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 154
    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if field["printed_identifier"] == "101":
            value = "1234.56"
        elif value_type == "identifier":
            value = "123456789RC0001"
        elif value_type == "text":
            value = "Example Capital Corporation"
        elif value_type == "date":
            value = "2025-12-31"
        else:
            value = f"{index + 10}.25"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value.replace("-", "") if value_type == "date" else value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })

    output = tmp_path / f"t2sch18-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH18", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch18-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule43_all_writable_candidates_render_bilingually(tmp_path, language, suffix):
    """Verify all 65 Schedule 43 writable amounts, identifiers, text, and controls."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch43-fill-19{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch43-{language}-all-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH43", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and field.get("access") not in {"protected", "readOnly"}
    ]
    assert len(fields) == 65

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "identifier":
            value = "123456789RC0001"
        elif value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "text":
            value = "20221231" if field["printed_identifier"] == "fiscal_period_end" else "A"
        else:
            raise AssertionError(f"unexpected Schedule 43 value type {value_type!r}")
        assert field["pdf_field_name_candidate"] and field["widgets"]
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if value_type == "boolean" and len(field["widgets"]) > 1:
            expected["expected_radio_index"] = 0 if value else 1
        elif value_type == "boolean":
            expected["expected_checked"] = value
        else:
            expected["expected_value"] = str(value)
        expected_fields.append(expected)

    output = tmp_path / f"t2sch43-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH43", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch43-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch21_column_1i_total_is_visible_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch21-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch21-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH21:{manifest['edition']}:column_total:1I:0:decimal"
    output = tmp_path / f"t2sch21-{language}-column1i.pdf"
    fill_form(
        pdf, {field_id: "456.78"}, output, database,
        "T2SCH21", manifest["edition"], language,
    )
    screenshot = tmp_path / f"t2sch21-{language}-column1i.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page1[0].P1_content[0].Line_180_total[0].Input_180_total[0]",
            "--expected", "456.78", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "456.78"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch31_line_140_decimal_is_visible_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch31-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch31-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH31:{manifest['edition']}:line:140:0:decimal"
    output = tmp_path / f"t2sch31-{language}-line140.pdf"
    fill_form(
        pdf, {field_id: "123.45"}, output, database,
        "T2SCH31", manifest["edition"], language,
    )
    screenshot = tmp_path / f"t2sch31-{language}-line140.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page11[0].Part23[0].Field_140[0]",
            "--expected", "123.45", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "123.45"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch31_all_semantic_candidates_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch31-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch31-rows-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH31", language, manifest["edition"])
    semantic_fields = contract["semantic_fields"]
    assert len(semantic_fields) == 278
    values = {}
    expected = []
    raw_by_path = {field["template_path"]: field for field in contract["artifacts"][0]["fields"]}
    for index, field in enumerate(semantic_fields):
        field_type = field["value_type"]
        if field_type == "identifier":
            value = "123456789RC0001"
        elif field_type == "decimal":
            value = f"{index + 1}.25"
        elif field_type == "percentage":
            value = "12.50"
        elif field_type == "date":
            value = f"2025-0{field['occurrence'] + 1}-15"
        elif field_type == "boolean":
            value = index % 2 == 0
        else:
            value = f"S31-{index + 1}"
        values[field["field_id"]] = value
        widgets = field["widgets"]
        assert widgets
        expectation = {
            "field_name": field["pdf_field_name_candidate"] or widgets[0]["field_name"],
            "page_index": min(widget["page_index"] for widget in widgets),
            "widget_index": min(widget["widget_index"] for widget in widgets),
        }
        if field_type == "boolean":
            assert raw_by_path[field["source_template_path"]]["control_type"] == "exclusiveGroup"
            expectation["expected_radio_index"] = 0 if value else 1
        else:
            expectation["expected_value"] = (
                value.replace("-", "")
                if field["printed_identifier"] == "fiscal_period_end"
                or (field_type == "date" and field["binding_status"] == "candidate_acroform_only"
                    and field.get("format_picture") == "text{99999999}")
                else value
            )
        expected.append(expectation)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2sch31-all-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH31", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback = read_form(output, database, "T2SCH31", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values

    expected_path = tmp_path / f"t2sch31-all-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 278
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule91_writable_scalar_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch91-fill-21{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch91-dates-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH91", language, manifest["edition"])
    scalar_fields = [
        field for field in contract["semantic_fields"]
        if field["value_type"] in {"decimal", "text", "identifier"}
        and field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(scalar_fields) == 62
    checkbox_fields = [
        field for field in contract["semantic_fields"]
        if field["value_type"] == "boolean" and len(field["widgets"]) == 1
    ]
    assert len(checkbox_fields) == 11
    radio_boolean_fields = [
        field for field in contract["semantic_fields"]
        if field["value_type"] == "boolean" and len(field["widgets"]) == 2
    ]
    assert len(radio_boolean_fields) == 3
    values = {}
    expected_fields = []
    for index, field in enumerate(scalar_fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.37"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["source_template_path"].endswith(".DateYYYYMMDD_Comb"):
            value = "20250101"
        else:
            value = f"S91-{index:02}"
        assert field["pdf_field_name_candidate"] and field["widgets"]
        values[field["field_id"]] = value
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    for field in checkbox_fields:
        assert field["pdf_field_name_candidate"]
        values[field["field_id"]] = True
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_checked": True,
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    for field in radio_boolean_fields:
        assert field["pdf_field_name_candidate"]
        values[field["field_id"]] = True
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_radio_index": 0,
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    province = next(
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] == "111" and field["value_type"] == "enum"
    )
    values[province["field_id"]] = "14"
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t2sch91-scalars-{language}.pdf"
    filled = fill_form(
        pdf, values, output, database, "T2SCH91", manifest["edition"], language,
    )
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2sch91-scalar-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 76
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])
    unchecked_values = {
        field["field_id"]: False for field in [*checkbox_fields, *radio_boolean_fields]
    }
    unchecked_output = tmp_path / f"t2sch91-controls-unchecked-{language}.pdf"
    unchecked = fill_form(
        pdf, unchecked_values, unchecked_output, database,
        "T2SCH91", manifest["edition"], language,
    )
    assert unchecked["readback"] == unchecked_values
    unchecked_expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_checked": False,
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        }
        for field in checkbox_fields
    ]
    unchecked_expected.extend({
        "field_name": field["pdf_field_name_candidate"],
        "expected_radio_index": 1,
        "page_index": min(widget["page_index"] for widget in field["widgets"]),
        "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
    } for field in radio_boolean_fields)
    unchecked_expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    unchecked_expected_path = tmp_path / f"t2sch91-unchecked-expectations-{language}.json"
    unchecked_expected_path.write_text(json.dumps(unchecked_expected), encoding="utf-8")
    unchecked_result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(unchecked_output),
            "--fields-json", str(unchecked_expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert unchecked_result.returncode == 0, unchecked_result.stderr
    unchecked_report = json.loads(unchecked_result.stdout)
    assert unchecked_report["checked_field_count"] == 14
    assert all(field["visible"] for field in unchecked_report["fields"])
    assert all(
        field["checked"] is False for field in unchecked_report["fields"]
        if field["control_type"] == "checkbox"
    )
    assert all(
        field["radio_selected_index"] == 1 for field in unchecked_report["fields"]
        if field["control_type"] == "radio_group"
    )
    radio_screenshot = tmp_path / f"t2sch91-radio-{language}.png"
    radio_result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", province["pdf_field_name_candidate"],
            "--expected-radio-index", "13", "--screenshot", str(radio_screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert radio_result.returncode == 0, radio_result.stderr
    radio_report = json.loads(radio_result.stdout)
    assert radio_report["renderer"] == "Mozilla PDF.js"
    assert radio_report["radio_selected_index"] == 13
    assert radio_report["visible"] is True
    assert radio_report["appearance_status"] == "visible_radio_group_selection_matched"
    assert radio_screenshot.is_file() and radio_screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_path",
    [
        ("en", "25e", "form1[0].Page2[0].Part2_content[0].P2_Ln100_sf[0].RadioButtonGroup[0]"),
        ("fr", "25f", "form1[0].Page2[0].Part2_content[0].Line100_sf[0].RadioButtonGroup[0]"),
    ],
)
@pytest.mark.parametrize("value,radio_index", [(True, "0"), (False, "1")])
def test_t2sch3_line_100_yes_no_group_renders_selected_option(
    tmp_path, language, suffix, field_path, value, radio_index,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH3:{manifest['edition']}:line:100:0:boolean"
    output = tmp_path / f"t2sch3-{language}-line100-{value}.pdf"
    fill_form(pdf, {field_id: value}, output, database, "T2SCH3", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", field_path, "--expected-radio-index", radio_index,
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == int(radio_index)
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_t2sch3_line230_all_rows_render_bilingually(tmp_path, language, suffix):
    """Verify every independently writable line 230 value in PDF.js rendering."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch3-{language}-line230.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH3", language, manifest["edition"])
    fields = sorted(
        (field for field in contract["semantic_fields"]
         if field["identifier_kind"] == "line" and field["printed_identifier"] == "230"),
        key=lambda field: field["occurrence"],
    )
    assert len(fields) == 5
    values = {field["field_id"]: f"230.{index + 1:02d}" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        assert len(field["widgets"]) == 1
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"t2sch3-{language}-line230.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH3", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2sch3-{language}-line230.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 5
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_path",
    [
        ("en", "25e", "form1[0].Page1[0].Part_B[0].Spouse-Amount[0].Line12[0].Amount[0]"),
        ("fr", "25f", "form1[0].Page1[0].Spouse-Commun-Law[0].Line12[0].Amount[0]"),
    ],
)
def test_t1_5006c_line_12_decimal_renders_bilingually(tmp_path, language, suffix, field_path):
    pdf = ROOT / f"data/sources/t1-ontario/5006-c-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-C:{manifest['edition']}:line:12:0:decimal"
    output = tmp_path / f"5006-c-{language}-line12.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database, "5006-C", manifest["edition"], language)
    screenshot = tmp_path / f"5006-c-{language}-line12.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
            "--expected", "1234.56", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_5006c_tax_chart_writable_cells_render_bilingually(tmp_path, language):
    pdf = ON428_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-chart-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-C", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] in {"2", "4", "6", "8"}
        and field["source_template_path"].startswith(
            "form1.Page1.Chart.Column" if language == "en" else "form1.Page1.Table.Column"
        )
    ]
    assert len(fields) == 20
    values = {field["field_id"]: f"{field['occurrence'] + 1}234.56" for field in fields}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-c-chart-{language}-rendered.pdf"
    filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"5006-c-chart-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 20
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_t1_5006c_all_writable_tax_fields_render_bilingually(tmp_path, language, suffix):
    """Check visible output for every writable 5006-C semantic field."""
    pdf = ROOT / f"data/sources/t1-ontario/5006-c-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-all-fields-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-C", language, manifest["edition"])
    readonly_statuses = {
        "candidate_read_only_instruction", "candidate_read_only_calculated",
        "candidate_read_only_static",
    }
    fields = [
        field for field in contract["semantic_fields"]
        if field["access"] != "readOnly" and field["binding_status"] not in readonly_statuses
    ]
    assert len(fields) == 134
    values = {field["field_id"]: "1234.56" for field in fields}
    expected_fields = []
    for field in fields:
        assert field["value_type"] == "decimal"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })

    output = tmp_path / f"5006-c-all-fields-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5006-c-all-fields-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 134
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_5006c_health_premium_cells_render_bilingually(tmp_path, language):
    pdf = ON428_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-health-premium-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-C", language, manifest["edition"])
    fields = sorted(
        (field for field in contract["semantic_fields"]
         if field["identifier_kind"] == "field_key"
         and field["printed_identifier"].startswith("on_health_premium_line")),
        key=lambda field: field["printed_identifier"],
    )
    assert len(fields) == 19
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-c-health-premium-{language}-rendered.pdf"
    filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"5006-c-health-premium-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 19
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_5006c_page3_repeated_lines_render_bilingually(tmp_path, language):
    pdf = ON428_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-page3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-C", language, manifest["edition"])
    paths = {
        "form1.Page3.Line66.Amount1", "form1.Page3.Line67.Amount1",
        "form1.Page3.ON-Surtax.Line65.Amount", "form1.Page3.Line68.Amount1",
        "form1.Page3.Line68.Amount2", "form1.Page3.Line77.Amount",
        "form1.Page3.Line78.Amount1", "form1.Page3.Line80.Amount1",
        "form1.Page3.Line80.Amount2",
    }
    fields = [field for field in contract["semantic_fields"]
              if field["source_template_path"] in paths]
    assert len(fields) == 9
    values = {field["field_id"]: f"{index + 1}25.50" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-c-page3-{language}-rendered.pdf"
    filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"5006-c-page3-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 9
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_5006c_remaining_writable_fields_render_bilingually(tmp_path, language):
    pdf = ON428_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-remaining-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-C", language, manifest["edition"])
    source_paths = {
        "form1.Page1.Line1.Amount",
        "form1.Page1.Part_B.Line24.Amount1" if language == "en" else "form1.Page1.Line24.Amount1",
        "form1.Page1.Part_B.Line24.Amount2" if language == "en" else "form1.Page1.Line24.Amount2",
        "form1.Page1.Part_B.Spouse-Amount.Line13.Amount2"
        if language == "en" else "form1.Page1.Spouse-Commun-Law.Line13.Amount2",
        "form1.Page2.Donations.Line47.Amount1" if language == "en" else "form1.Page2.Line47.Amount1",
        "form1.Page2.Donations.Line48.Amount1" if language == "en" else "form1.Page2.Line48.Amount1",
        "form1.Page4.Line89.Amount",
        "form1.Page4.ON_Health_Prenium-worksheet.ON_Health_Prenium_Sub.Line1.Amount"
        if language == "en" else "form1.Page4.ON_HealthPrenium.Line1.Amount",
    }
    fields = [field for field in contract["semantic_fields"]
              if field["source_template_path"] in source_paths]
    assert len(fields) == 8
    values = {field["field_id"]: f"{index + 1}75.25" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-c-remaining-{language}-rendered.pdf"
    filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
    assert filled["readback"] == values
    expected_path = tmp_path / f"5006-c-remaining-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 8
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006s2_line_11_transfer_amount_renders_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-s2-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-s2-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-S2:{manifest['edition']}:line:11:0:decimal"
    output = tmp_path / f"5006-s2-{language}-line11.pdf"
    fill_form(pdf, {field_id: "250.00"}, output, database, "5006-S2", manifest["edition"], language)
    screenshot = tmp_path / f"5006-s2-{language}-line11.png"
    field_path = "form1[0].Page1[0].Line11[0].Amount[0]"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
            "--expected", "250.00", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "250.00"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_5006s2_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-s2-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-s2-{language}-all-appearance.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, "5006-S2", language, manifest["edition"])["semantic_fields"]
    assert len(fields) == 14
    values = {field["field_id"]: "4321.09" for field in fields}
    expected = []
    for field in fields:
        assert field["value_type"] == "decimal"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })

    output = tmp_path / f"5006-s2-{language}-all-appearance.pdf"
    filled = fill_form(pdf, values, output, database, "5006-S2", manifest["edition"], language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5006-s2-{language}-all-appearance.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 14
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006s11_line_3_on428_amount_renders_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-s11-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-s11-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-S11:{manifest['edition']}:line:3:0:decimal"
    output = tmp_path / f"5006-s11-{language}-line3.pdf"
    fill_form(pdf, {field_id: "250.00"}, output, database, "5006-S11", manifest["edition"], language)
    screenshot = tmp_path / f"5006-s11-{language}-line3.png"
    field_path = "form1[0].Page1[0].Line3[0].Amount[0]"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
            "--expected", "250.00", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "250.00"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d1_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d1-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D1", language, manifest["edition"])
    writable = [field for field in contract["semantic_fields"] if field["access"] != "readOnly"]
    assert len(writable) == 25
    values = {
        field["field_id"]: ("0.00" if index % 2 == 0 else "123.45")
        for index, field in enumerate(writable)
    }
    output = tmp_path / f"5006-d1-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5006-D1", manifest["edition"], language)
    assert filled["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in writable
    ]
    expected.sort(key=lambda field: (field["page_index"], field["widget_index"]))
    expected_path = tmp_path / f"5006-d1-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(writable)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_line_72_additional_tax_renders_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-D:{manifest['edition']}:line:72:0:decimal"
    output = tmp_path / f"5006-d-{language}-line72.pdf"
    fill_form(pdf, {field_id: "250.00"}, output, database, "5006-D", manifest["edition"], language)
    screenshot = tmp_path / f"5006-d-{language}-line72.png"
    field_path = "form1[0].Page3[0].Line72[0].Line9[0].Amount[0]"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
            "--expected", "250.00", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "250.00"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_age_amount_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-age-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58080_step")
        and field["access"] != "readOnly"
    ]
    assert len(fields) == 4
    values = {field["field_id"]: f"{index + 1}50.25" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-age-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-age-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 4
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_dependant_table_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-dependants-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58185_dependant")
        and field["access"] != "readOnly"
    ]
    assert len(fields) == 12
    values = {field["field_id"]: f"{index + 1}25.75" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-dependants-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-dependants-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 12
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_dependant_care_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-dependant-care-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58480_line")
        and field["access"] != "readOnly"
    ]
    assert len(fields) == 11
    values = {field["field_id"]: f"{index + 1}45.50" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-dependant-care-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-dependant-care-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 11
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_childcare_expense_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-childcare-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58440_line")
        and field["access"] != "readOnly"
    ]
    assert len(fields) == 5
    values = {field["field_id"]: f"{index + 1}35.75" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-childcare-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-childcare-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 5
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_medical_dependant_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-medical-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58729_dependant")
    ]
    assert len(fields) == 9
    values = {field["field_id"]: f"{index + 1}85.25" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-medical-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-medical-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 9
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_surtax_credit_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-surtax-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line61520_")
    ]
    assert len(fields) == 5
    values = {field["field_id"]: f"{index + 1}20.00" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-surtax-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-surtax-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 5
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_additional_tax_inputs_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-additional-tax-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line72_")
    ]
    assert len(fields) == 13
    values = {field["field_id"]: f"{index + 1}10.50" for index, field in enumerate(fields)}
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in fields
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-d-additional-tax-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_path = tmp_path / f"5006-d-additional-tax-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 13
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006d_all_catalogued_tax_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-d-all-tax-fields-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 77
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(writable) == 65
    values = {
        field["field_id"]: (
            "12.50" if field["value_type"] == "percentage" else f"{index + 1}.25"
        )
        for index, field in enumerate(writable)
    }
    output = tmp_path / f"5006-d-all-tax-fields-{language}-rendered.pdf"
    result = fill_form(pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    expected_fields = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
            "expected_value": values[field["field_id"]],
        }
        for field in writable
    ]
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5006-d-all-tax-fields-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values) == 65
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_path",
    [
        ("en", "e", "form1[0].Page2[0].PartB[0].Table[0].Row1[0].Cell3[0]"),
        ("fr", "f", "form1[0].Page2[0].PartB[0].Table[0].Row1[0].Cellule3_Numeric-Float[0]"),
    ],
)
def test_t1_5006tg_onben_month_count_renders_bilingually(tmp_path, language, suffix, field_path):
    pdf = ROOT / f"data/sources/t1-ontario/5006-tg-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-tg-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-TG:{manifest['edition']}:table_cell:1.3:0:integer"
    output = tmp_path / f"5006-tg-{language}-months.pdf"
    fill_form(pdf, {field_id: "12"}, output, database, "5006-TG", manifest["edition"], language)
    screenshot = tmp_path / f"5006-tg-{language}-months.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
            "--expected", "12", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "12"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_path",
    [
        ("en", "e", "form1[0].Page1[0].Line12000_12010[0].Group2[0].Line10[0].Line7_Amount[0]"),
        ("fr", "f", "form1[0].Page1[0].Line12000_12010[0].Line10[0].Amount[0]"),
    ],
)
def test_t1_5000d1_line_10_dividend_amount_renders_bilingually(tmp_path, language, suffix, field_path):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5000-D1:{manifest['edition']}:line:10:0:decimal"
    output = tmp_path / f"5000-d1-{language}-line10.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database, "5000-D1", manifest["edition"], language)
    screenshot = tmp_path / f"5000-d1-{language}-line10.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
            "--expected", "1234.56", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line23500_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line23500.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-23500-v1"
    ]
    assert len(fields) == 23
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    expected = []
    for index, field in enumerate(fields):
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": f"{index + 1}.25",
        })
    output = tmp_path / f"5000-d1-{language}-line23500.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line23500.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 23
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line45200_mapped_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line45200.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-45200-v1"
    ]
    assert len(fields) == 20
    values = {field["field_id"]: f"{index + 101}.75" for index, field in enumerate(fields)}
    expected = []
    for index, field in enumerate(fields):
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": f"{index + 101}.75",
        })
    output = tmp_path / f"5000-d1-{language}-line45200.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line45200.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line31285_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line31285.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31285-v1"
    ]
    assert len(fields) == 29
    values = {}
    expected = []
    text_index = 0
    decimal_index = 0
    date_index = 0
    for field in fields:
        if field["value_type"] == "date":
            date_index += 1
            value = f"2025-02-{date_index:02d}"
        elif field["value_type"] == "decimal":
            decimal_index += 1
            value = f"{400 + decimal_index}.50"
        else:
            text_index += 1
            value = f"Receipt {text_index}"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })
    output = tmp_path / f"5000-d1-{language}-line31285.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line31285.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line40425_all_mapped_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line40425.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-40425-v1"
    ]
    assert len(fields) == 14
    values = {field["field_id"]: f"{index + 701}.25" for index, field in enumerate(fields)}
    expected = []
    for index, field in enumerate(fields):
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": f"{index + 701}.25",
        })
    output = tmp_path / f"5000-d1-{language}-line40425.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line40425.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line41000_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line41000.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-41000-v1"
    ]
    assert len(fields) == 12
    values = {field["field_id"]: f"{index + 901}.50" for index, field in enumerate(fields)}
    expected = []
    for index, field in enumerate(fields):
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": f"{index + 901}.50",
        })
    output = tmp_path / f"5000-d1-{language}-line41000.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line41000.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line25000_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line25000.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-25000-v1"
    ]
    assert len(fields) == 11
    values = {field["field_id"]: f"{index + 1101}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line25000.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line25000.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line30000_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line30000.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-30000-v1"
    ]
    assert len(fields) == 8
    values = {field["field_id"]: f"{index + 1301}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line30000.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line30000.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line22100_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line22100.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-22100-v1"
    ]
    assert len(fields) == 4
    values = {field["field_id"]: f"{index + 1501}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line22100.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line22100.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line31400_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line31400.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31400-v1"
    ]
    assert len(fields) == 9
    values = {field["field_id"]: f"{index + 1701}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line31400.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line31400.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line31600_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line31600.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31600-v1"
    ]
    assert len(fields) == 6
    values = {field["field_id"]: f"{index + 1901}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line31600.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line31600.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line30100_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line30100.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-30100-v1"
    ]
    assert len(fields) == 5
    values = {field["field_id"]: f"{index + 2101}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line30100.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line30100.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line31800_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line31800.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-31800-v1"
    ]
    assert len(fields) == 11
    values = {field["field_id"]: f"{index + 2301}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line31800.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line31800.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line33199_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line33199.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-33199-v1"
    ]
    assert len(fields) == 10
    values = {field["field_id"]: f"{index + 2501}.25" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line33199.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line33199.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_line34990_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-line34990.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-34990-v1"
    ]
    assert len(fields) == 5
    values = {field["field_id"]: f"{index + 2701}.25" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5000-d1-{language}-line34990.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-line34990.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_dividend_repeated_instances_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-dividend-instances.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["method_version"] == "t1-federal-worksheet-dividend-instances-v1"
    ]
    assert len(fields) == 5
    values = {field["field_id"]: f"{index + 3101}.25" for index, field in enumerate(fields)}
    expected = [{
        "field_name": field["pdf_field_name_candidate"],
        "page_index": field["widgets"][0]["page_index"],
        "widget_index": field["widgets"][0]["widget_index"],
        "expected_value": values[field["field_id"]],
    } for field in fields]
    output = tmp_path / f"5000-d1-{language}-dividend-instances.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-dividend-instances.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5000d1_all_writable_semantic_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-d1-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-d1-{language}-all.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [
        field for field in describe_form(database, "5000-D1", language, manifest["edition"])["semantic_fields"]
        if field["access"] != "readOnly"
        and not field["binding_status"].startswith("candidate_read_only")
    ]
    assert len(fields) == 195

    values = {}
    expected = []
    for index, field in enumerate(fields):
        kind = field["value_type"]
        if kind in {"decimal", "percentage"}:
            value = "12.34"
        elif kind == "date":
            value = "2025-04-15"
        elif kind == "text":
            description = (field.get("description") or "").casefold()
            value = "123456789RT0001" if (
                "goods and services tax" in description or "taxe sur les produits" in description
            ) else f"WS{index}"
        else:
            raise AssertionError(f"unhandled Federal Worksheet value type {kind!r}")
        values[field["field_id"]] = value
        assert len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"5000-d1-{language}-all.pdf"
    fill = fill_form(pdf, values, output, database, "5000-D1", manifest["edition"], language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-d1-{language}-all.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006tc_line_21_credit_renders_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-tc-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-tc-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-TC:{manifest['edition']}:line:21:0:decimal"
    output = tmp_path / f"5006-tc-{language}-line21.pdf"
    fill_form(pdf, {field_id: "250.00"}, output, database, "5006-TC", manifest["edition"], language)
    screenshot = tmp_path / f"5006-tc-{language}-line21.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page2[0].Line21[0].Amount[0]",
            "--expected", "250.00", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "250.00"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_5006tca_line_8_care_credit_renders_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-tca-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-tca-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-TCA:{manifest['edition']}:line:8:0:decimal"
    output = tmp_path / f"5006-tca-{language}-line8.pdf"
    fill_form(pdf, {field_id: "250.00"}, output, database, "5006-TCA", manifest["edition"], language)
    screenshot = tmp_path / f"5006-tca-{language}-line8.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page2[0].Familyincome[0].Line8[0].Amount[0]",
            "--expected", "250.00", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "250.00"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_5006tca_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-tca-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-tca-{language}-all-appearance.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, "5006-TCA", language, manifest["edition"])["semantic_fields"]
    assert len(fields) == 12
    values = {field["field_id"]: "4321.09" for field in fields}
    expected = []
    for field in fields:
        assert field["value_type"] == "decimal"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })
    output = tmp_path / f"5006-tca-{language}-all-appearance.pdf"
    filled = fill_form(pdf, values, output, database, "5006-TCA", manifest["edition"], language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5006-tca-{language}-appearance.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 12
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_5006a_lift_amounts_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-a-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5006-a-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-A", language, manifest["edition"])
    writable_fields = [
        item for item in contract["semantic_fields"]
        if item["access"] != "readOnly"
        and item["binding_status"] not in {
            "candidate_read_only_instruction", "candidate_read_only_calculated",
            "candidate_read_only_static", "candidate_shared_xfa_alias_unwritable",
        }
    ]
    values = {field["field_id"]: "123.45" for field in writable_fields}
    fields_by_line = {
        item["printed_identifier"]: item for item in writable_fields
        if item["identifier_kind"] == "line"
    }
    values[fields_by_line["1"]["field_id"]] = "4321.09"
    values[fields_by_line["20"]["field_id"]] = "250.00"
    expected_fields = []
    for field in writable_fields:
        value = values[field["field_id"]]
        assert len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"5006-a-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "5006-A", manifest["edition"], language)
    assert filled["readback"] == values
    expectations = tmp_path / f"5006-a-{language}-expectations.json"
    expectations.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expectations),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 41
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "20e"), ("fr", "20f")])
def test_t2sch100_total_assets_renders_after_fill(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch100-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH100:{manifest['edition']}:gifi_amount:2599:0:decimal"
    output = tmp_path / f"schedule-{language}-filled.pdf"
    fill_form(pdf, {field_id: "98765.43"}, output, database,
              "T2SCH100", manifest["edition"], language)
    field_path = (
        "form1[0].Page1[0].P1_sf[0].P1_table1-Assets[0].P1_table1_row40[0]."
        f"{'cell2' if language == 'en' else 'cellule2'}[0]"
    )
    screenshot = tmp_path / f"schedule-{language}-total-assets.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
         "--expected", "98765.43", "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "20e"), ("fr", "20f")])
@pytest.mark.parametrize(("kind", "pdf_path", "expected"), [
    ("corporation_name", "form1[0].Page1[0].Info_sf[0].Info_inpt1-Name[0]", "Northwind Example Ltd."),
    ("business_number", "form1[0].Page1[0].Info_sf[0].Info_inpt2-BN[0]", "123456789RC0001"),
    ("fiscal_period_end", "form1[0].Page1[0].Info_sf[0].Info_grp-FYE[0].Info_grp_inpt3[0]", "20251231"),
])
def test_t2sch100_corporation_header_field_renders_bilingually(tmp_path, language, suffix, kind, pdf_path, expected):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch100-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}-{kind}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {
        f"T2SCH100:{manifest['edition']}:corporation_name:0:text": "Northwind Example Ltd.",
        f"T2SCH100:{manifest['edition']}:business_number:0:text": "123456789RC0001",
        f"T2SCH100:{manifest['edition']}:fiscal_period_end:0:text": "20251231",
    }
    output = tmp_path / f"schedule-header-{language}-{kind}.pdf"
    fill_form(pdf, values, output, database, "T2SCH100", manifest["edition"], language)
    screenshot = tmp_path / f"schedule-header-{language}-{kind}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", pdf_path,
         "--expected", expected, "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "cell"), [("en", "20e", "cell2"), ("fr", "20f", "cellule2")])
@pytest.mark.parametrize(("section", "table", "gifi_code"), [
    ("assets", 1, "1000"),
    ("liabilities", 2, "2600"),
    ("shareholder_equity", 3, "3500"),
    ("retained_earnings", 4, "3660"),
])
def test_t2sch100_dynamic_row_amount_renders_in_each_section(tmp_path, language, suffix, cell, section, table, gifi_code):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch100-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}-{section}.sqlite"
    ingest_pdf(pdf, manifest, database)
    row_key = f"{section}-row1"
    code_id = f"T2SCH100:{manifest['edition']}:gifi_code_slot:{row_key}:0:identifier"
    amount_id = f"T2SCH100:{manifest['edition']}:gifi_amount_slot:{row_key}:0:decimal"
    output = tmp_path / f"schedule-{language}-{section}.pdf"
    fill_form(pdf, {code_id: gifi_code, amount_id: "1000.25"}, output, database,
              "T2SCH100", manifest["edition"], language)
    field_path = (
        f"form1[0].Page1[0].P1_sf[0].P1_table{table}-"
        f"{'Assets' if table == 1 else 'Liabilities' if table == 2 else 'ShareholderEquity' if table == 3 else 'RetainedEarnings'}[0]."
        f"P1_table{table}_row1[0].{cell}[0]"
    )
    screenshot = tmp_path / f"schedule-{language}-{section}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
         "--expected", "1000.25", "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "table_path", "code_cell", "amount_cell"), [
    ("en", "23e", "Pg2_Sch140_tables", "cell1", "cell2"),
    ("fr", "23f", "Pg2_Sch140_Tables", "cellule1", "cellule2"),
])
@pytest.mark.parametrize(("cell_key", "expected"), [("code", "8000"), ("amount", "1234.56")])
def test_t2sch125_dynamic_gifi_row_code_and_amount_render_bilingually(
    tmp_path, language, suffix, table_path, code_cell, amount_cell, cell_key, expected,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch125-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule125-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    row_key = "non_farming_revenue-row1"
    code_id = f"T2SCH125:{manifest['edition']}:gifi_code_slot:{row_key}:0:identifier"
    amount_id = f"T2SCH125:{manifest['edition']}:gifi_amount_slot:{row_key}:0:decimal"
    output = tmp_path / f"schedule125-{language}-row1.pdf"
    fill_form(
        pdf, {code_id: "8000", amount_id: "1234.56"}, output, database,
        "T2SCH125", manifest["edition"], language,
    )
    cell = code_cell if cell_key == "code" else amount_cell
    field_path = (
        "form1[0].Page1[0].Pg1_tables[0].Pg1_table1[0].Row1[0]."
        f"{cell}[0]"
    )
    screenshot = tmp_path / f"schedule125-{language}-{cell_key}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
         "--expected", expected, "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "table_path", "code_cell", "amount_cell"), [
    ("en", "23e", "Pg2_Sch140_tables", "cell1", "cell2"),
    ("fr", "23f", "Pg2_Sch140_Tables", "cellule1", "cellule2"),
])
@pytest.mark.parametrize(("cell_key", "expected"), [("code", "8000"), ("amount", "1234.56")])
def test_t2sch125_schedule140_gifi_row_renders_bilingually(
    tmp_path, language, suffix, table_path, code_cell, amount_cell, cell_key, expected,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch125-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule140-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    row_key = "schedule140_extraordinary_items_and_income_taxes-row1"
    code_id = f"T2SCH125:{manifest['edition']}:gifi_code_slot:{row_key}:0:identifier"
    amount_id = f"T2SCH125:{manifest['edition']}:gifi_amount_slot:{row_key}:0:decimal"
    output = tmp_path / f"schedule140-{language}-row1.pdf"
    fill_form(pdf, {code_id: "8000", amount_id: "1234.56"}, output, database,
              "T2SCH125", manifest["edition"], language)
    cell = code_cell if cell_key == "code" else amount_cell
    field_path = (
        f"form1[0].Page2[0].Pg2_Sch140[0].{table_path}[0]."
        f"Pg2_Sch140_Table2[0].Row1[0].{cell}[0]"
    )
    screenshot = tmp_path / f"schedule140-{language}-{cell_key}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
         "--expected", expected, "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "cell"), [("en", "20e", "cell1"), ("fr", "20f", "cellule1")])
@pytest.mark.parametrize(("section", "table", "gifi_code"), [
    ("assets", 1, "1000"),
    ("liabilities", 2, "2600"),
    ("shareholder_equity", 3, "3500"),
    ("retained_earnings", 4, "3660"),
])
def test_t2sch100_dynamic_row_code_renders_in_each_section(tmp_path, language, suffix, cell, section, table, gifi_code):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch100-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}-{section}.sqlite"
    ingest_pdf(pdf, manifest, database)
    row_key = f"{section}-row1"
    code_id = f"T2SCH100:{manifest['edition']}:gifi_code_slot:{row_key}:0:identifier"
    amount_id = f"T2SCH100:{manifest['edition']}:gifi_amount_slot:{row_key}:0:decimal"
    output = tmp_path / f"schedule-{language}-{section}.pdf"
    fill_form(pdf, {code_id: gifi_code, amount_id: "1000.25"}, output, database,
              "T2SCH100", manifest["edition"], language)
    section_name = {
        1: "Assets", 2: "Liabilities", 3: "ShareholderEquity", 4: "RetainedEarnings",
    }[table]
    field_path = (
        f"form1[0].Page1[0].P1_sf[0].P1_table{table}-{section_name}[0]."
        f"P1_table{table}_row1[0].{cell}[0]"
    )
    screenshot = tmp_path / f"schedule-{language}-{section}-code.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
         "--expected", gifi_code, "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("box", "value"), [
    ("12", "012345678"),
    ("36", "087654321"),
    ("61", "123456789AB1234"),
])
def test_t4rsp_identifier_boxes_render_with_leading_zeroes_and_format(
    tmp_path, language, suffix, box, value
):
    pdf = ROOT / f"data/sources/t4rsp/t4rsp-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t4rsp-{language}-{box}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T4RSP:{manifest['edition']}:box:{box}:0:identifier"
    contract = describe_form(database, "T4RSP", language, manifest["edition"])
    field = next(item for item in contract["semantic_fields"] if item["field_id"] == field_id)
    assert field["value_type"] == "identifier"
    assert field["pdf_field_name_candidate"]
    output = tmp_path / f"t4rsp-{language}-{box}-filled.pdf"
    fill_form(pdf, {field_id: value}, output, database, "T4RSP", manifest["edition"], language)
    screenshot = tmp_path / f"t4rsp-{language}-{box}.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["pdf_field_name_candidate"],
         "--expected", value, "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "box24_value", "box24_index"),
    [("en", "e", "1", 0), ("en", "e", "2", 1),
     ("fr", "f", "1", 0), ("fr", "f", "2", 1)],
)
def test_t4rsp_all_mapped_inputs_render_bilingually(
    tmp_path, language, suffix, box24_value, box24_index,
):
    """Check visible output for all 19 mapped boxes and five identity inputs."""
    pdf = ROOT / f"data/sources/t4rsp/t4rsp-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t4rsp-{language}-all-boxes.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4RSP", language, manifest["edition"])
    box_fields = sorted(
        (field for field in contract["semantic_fields"]
         if field["identifier_kind"] == "box"),
        key=lambda field: int(field["printed_identifier"]),
    )
    identity_fields = [
        field for field in contract["semantic_fields"] if field["identifier_kind"] == "field_key"
    ]
    fields = box_fields + identity_fields
    assert len(box_fields) == 19 and len(identity_fields) == 5

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        box = field["printed_identifier"]
        if field["value_type"] == "enum":
            assert field["printed_identifier"] == "24"
            assert [option["option_value"] for option in field["options"]] == ["1", "2"]
            value = box24_value
        elif field["value_type"] == "decimal":
            value = f"{index + 100}.50"
        elif box == "12":
            value = "012345678"
        elif box == "36":
            value = "087654321"
        elif box == "61":
            value = "123456789AB1234"
        elif box == "14":
            value = "Contract001"
        elif box == "60":
            value = "Example RRSP Issuer"
        else:
            key = field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]
            value = {
                "recipient_first_name": "Ada",
                "recipient_initial": "L",
                "recipient_last_name": "Lovelace",
                "recipient_address": "12 Analytical Engine Way",
                "tax_year": "2026",
            }[key]
        values[field["field_id"]] = value
        if field["value_type"] == "enum":
            assert field["pdf_match_status"] == "verified_checkbox_group"
            assert len(field["widgets"]) == 2
            expected_fields.append({
                "field_names": [widget["field_name"] for widget in field["widgets"]],
                "page_index": field["widgets"][0]["page_index"],
                "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
                "expected_selected_index": box24_index,
            })
        else:
            assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
            widget = field["widgets"][0]
            expected_fields.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })

    output = tmp_path / f"t4rsp-{language}-all-boxes.pdf"
    filled = fill_form(pdf, values, output, database, "T4RSP", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4rsp-{language}-all-inputs.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4e_all_mapped_slip1_inputs_render_bilingually(tmp_path, language, suffix):
    """Check visible output for all 24 T4E first-slip input values."""
    pdf = ROOT / f"data/sources/t4e/t4e-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t4e-{language}-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4E", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 24

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["identifier_kind"] == "field_key":
            value = {
                "payer_name": "Employment Insurance Commission",
                "recipient_name_and_address": "Ada Lovelace\n12 Analytical Engine Way",
                "tax_year": "2026",
            }[field["printed_identifier"]]
        elif field["identifier_kind"] == "other_information_slot" and field["value_type"] == "identifier":
            value = "18"
        elif field["value_type"] == "identifier":
            value = "012345678"
        elif field["value_type"] == "percentage":
            value = "30"
        else:
            value = f"{index + 100}.25"
        values[field["field_id"]] = value
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"t4e-{language}-all-inputs.pdf"
    filled = fill_form(pdf, values, output, database, "T4E", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4e-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 24
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "23e"), ("fr", "23f")])
def test_t2_schedule125_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    """Check all caller-writable GIFI and header values in PDF.js."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch125-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch125-{language}-all-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH125", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field.get("access") != "readOnly"]
    assert len(fields) == 314

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "decimal":
            value = "12" if field["printed_identifier"] == "0003" else f"{index + 1}.25"
        elif value_type == "identifier":
            value = "8000"
        elif value_type == "text":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
                "0001": "Northwind Trading",
                "0002": "Consulting",
            }[field["printed_identifier"]]
        else:
            raise AssertionError(f"unexpected Schedule 125 value type {value_type!r}")
        assert field["widgets"] and len(field["widgets"]) == 1
        assert field["pdf_field_name_candidate"]
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if field["printed_identifier"] == "0003":
            expected["expected_initial_value"] = "01"
        expected_fields.append(expected)

    assert len(values) == 314
    output = tmp_path / f"t2sch125-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH125", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch125-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4_global_box14_is_visible_in_the_editable_slip_path(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4/t4-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T4:{manifest['edition']}:box:14:0:decimal"
    output = tmp_path / f"t4-box14-{language}-filled.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database, "T4", manifest["edition"], language)
    screenshot = tmp_path / f"t4-box14-{language}-slip1.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page1[0].Slip1[0].Box14[0].Slip1Box14[0]",
            "--expected", "1234.56", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4a_other_information_code_and_amount_render_in_slip1(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.pdf"
    database = tmp_path / f"{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    code_id = f"T4A:{manifest['edition']}:other_information_code_slot:1:0:identifier"
    amount_id = f"T4A:{manifest['edition']}:other_information_amount_slot:1:0:decimal"
    output = tmp_path / f"t4a-other-info-{language}.pdf"
    fill_form(
        pdf, {code_id: "034", amount_id: "1234.56"}, output, database,
        "T4A", manifest["edition"], language,
    )
    for name, expected, label in (
        ("Slip1Box1", "034", "box-code"),
        ("Slip1Amount1", "1234.56", "amount"),
    ):
        field_path = (
            "form1[0].Page1[0].Slip1[0].OtherInformation[0]."
            f"{'Box1[0]' if name == 'Slip1Box1' else 'Amount1[0]'}.{name}[0]"
        )
        screenshot = tmp_path / f"t4a-{language}-{label}.png"
        result = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(output),
                "--field-name", field_path, "--expected", expected, "--screenshot", str(screenshot),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer",
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        report = json.loads(result.stdout)
        assert report["template_sha256"] == manifest["sha256"]
        assert report["baseline_display_value"] == ""
        assert report["value"] == expected
        assert report["visible"] is True
        assert report["appearance_status"] == "visible_value_matched"
        assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4a_identity_fields_render_bilingually(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.pdf"
    database = tmp_path / f"t4a-identity-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4A", language, manifest["edition"])
    identity = [field for field in contract["semantic_fields"]
                if field["identifier_kind"] == "field_key"]
    assert len(identity) == 6
    values = {
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_first_name"): "Alex",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_initial"): "Q",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_last_name"): "Example",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_address"): "10 Main Street",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "payer_name"): "Example Payer",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "tax_year"): "2025",
    }
    output = tmp_path / f"t4a-identity-filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T4A", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields = []
    for field in identity:
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4a-identity-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(identity)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4fhsa_all_mapped_input_candidates_render_bilingually(tmp_path, language, suffix):
    """Check the complete mapped first-slip T4FHSA slice in PDF.js."""
    manifest_path = ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{suffix}.pdf"
    database = tmp_path / f"t4fhsa-{language}-all-candidates.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4FHSA", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 21

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        identifier = field["printed_identifier"]
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "identifier":
            value = "012345678"
        elif field["value_type"] == "year":
            value = "2025"
        else:
            value = {
                "recipient_first_name": "Alex",
                "recipient_initial": "Q",
                "recipient_last_name": "Example",
                "recipient_address": "10 Main St",
                "tax_year": "2025",
            }.get(identifier, "A")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"t4fhsa-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T4FHSA", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4fhsa-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4fhsa_identity_fields_render_bilingually(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{suffix}.pdf"
    database = tmp_path / f"t4fhsa-identity-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4FHSA", language, manifest["edition"])
    identity = [field for field in contract["semantic_fields"]
                if field["identifier_kind"] == "field_key"]
    assert len(identity) == 5
    values = {
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_first_name"): "Alex",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_initial"): "Q",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_last_name"): "Example",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_address"): "10 Main Street",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "tax_year"): "2025",
    }
    output = tmp_path / f"t4fhsa-identity-filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T4FHSA", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields = []
    for field in identity:
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4fhsa-identity-expected-{language}.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(identity)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4_other_information_code_and_amount_render_in_slip1(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4/t4-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    database = tmp_path / f"{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    code_id = f"T4:{manifest['edition']}:other_information_code_slot:1:0:identifier"
    amount_id = f"T4:{manifest['edition']}:other_information_amount_slot:1:0:decimal"
    output = tmp_path / f"t4-other-info-{language}.pdf"
    fill_form(
        pdf, {code_id: "42", amount_id: "123.45"}, output, database,
        "T4", manifest["edition"], language,
    )
    for field_name, expected, label in (("Slip1Box1", "42", "box-code"), ("Slip1Amount1", "123.45", "amount")):
        field_path = (
            "form1[0].Page1[0].Slip1[0].OtherInformation[0]."
            f"{'Box1[0]' if field_name == 'Slip1Box1' else 'Amount1[0]'}.{field_name}[0]"
        )
        screenshot = tmp_path / f"t4-{language}-{label}.png"
        result = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(output),
                "--field-name", field_path, "--expected", expected, "--screenshot", str(screenshot),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer",
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        report = json.loads(result.stdout)
        assert report["template_sha256"] == manifest["sha256"]
        assert report["baseline_display_value"] == ""
        assert report["value"] == expected
        assert report["visible"] is True
        assert report["appearance_status"] == "visible_value_matched"
        assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4a_all_mapped_input_candidates_render_bilingually(tmp_path, language, suffix):
    """Check all mapped T4A Slip 1 fields, including the sourced Box 015 choice."""
    manifest_path = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.pdf"
    database = tmp_path / f"t4a-{language}-all-candidates.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4A", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 40

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        kind = field["identifier_kind"]
        identifier = field["printed_identifier"]
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "enum":
            options = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] == "mapped_by_official_cra_t4a_box015_code_list"
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert options
            value = options[2]
        elif field["value_type"] == "identifier" and kind == "other_information_slot":
            value = "034" if identifier == "1" else f"0{int(identifier) % 99:02d}"
        elif field["value_type"] == "identifier":
            value = "012345678" if identifier == "012" else "000123456AB0001"
        elif field["value_type"] == "year":
            value = "2025"
        elif identifier == "061":
            value = "A"
        elif identifier == "recipient_first_name":
            value = "Alex"
        elif identifier == "recipient_initial":
            value = "Q"
        elif identifier == "recipient_last_name":
            value = "Example"
        elif identifier == "recipient_address":
            value = "1 Main St"
        elif identifier == "payer_name":
            value = "Payer"
        else:
            raise AssertionError(f"unexpected T4A field {field['field_id']}")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"t4a-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T4A", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4a-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t3_all_mapped_input_candidates_render_bilingually(tmp_path, language, suffix):
    """Check visible rendering for all mapped fields on the editable T3 slip."""
    manifest_path = ROOT / f"data/sources/t3/t3-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t3/t3-fill-25{suffix}.pdf"
    database = tmp_path / f"t3-{language}-all-candidates.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T3", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 33

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        kind = field["identifier_kind"]
        identifier = field["printed_identifier"]
        if kind == "box" and identifier == "12":
            value = "123456789"
        elif kind == "box" and identifier == "14":
            value = "00001234"
        elif kind == "box" and identifier == "16":
            value = "A"
        elif kind == "box" and identifier == "18":
            value = "01"
        elif kind == "box":
            value = f"{int(identifier)}.25"
        elif kind == "other_information_slot" and field["value_type"] == "identifier":
            value = f"10{identifier}"
        elif kind == "other_information_slot":
            value = f"{identifier}.75"
        else:
            value = {
                "box14_indicator": "T", "footnotes": "Note",
                "recipient_address": "1 Main St", "recipient_name": "A Beneficiary",
                "tax_year": "2025", "trust_name_address": "Example Trust",
                "trust_year_end_month": "12", "trust_year_end_year": "2025",
            }[identifier]
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"t3-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T3", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t3-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t3_slip_boxes_render_bilingually(tmp_path, language):
    """Verify generic trust name and dividend-box values render through PDF.js."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t3/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t3-generic-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T3", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    paths = (
        "form1.Page1.Slip1.Boxes.Box49.Slip1Box49",
        "form1.Page1.Slip1.Boxes.Box50.Slip1Box50",
        "form1.Page1.Slip1.TrustName.Slip1TrustName",
    )
    candidates = [
        next(field for field in description["field_candidates"]
             if field["source_ref"] == path)
        for path in paths
    ]
    request = json.loads(
        (ROOT / f"specs/examples/t3-generic-fill.{language}.json").read_text(encoding="utf-8")
    )
    values = request["values"]
    assert request["template_sha256"] == digest
    assert {field["candidate_id"] for field in candidates} == set(values)
    output = tmp_path / f"t3-generic-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    expected = [{
        "field_name": field["native_pdf_field_candidates"][0],
        "page_index": field["widget_candidates"][0]["page_index"],
        "expected_value": values[field["candidate_id"]],
    } for field in candidates]
    expected_path = tmp_path / f"t3-generic-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t5_all_mapped_input_candidates_render_bilingually(tmp_path, language, suffix):
    """Check visible rendering for every mapped first-slip T5 field."""
    manifest_path = ROOT / f"data/sources/t5/t5-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t5/t5-fill-25{suffix}.pdf"
    database = tmp_path / f"t5-{language}-all-candidates.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T5", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 23

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["identifier_kind"] == "other_information_slot":
            value = "42"
        elif field["printed_identifier"] == "tax_year":
            value = "2025"
        elif field["printed_identifier"] == "payer_name_address":
            value = "Payer"
        elif field["printed_identifier"] == "recipient_name_address":
            value = "Recipient"
        else:
            value = "A"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"t5-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T5", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t5-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "expected_count"), [
    ("en", "e", 42),
    ("fr", "f", 42),
])
def test_t4_all_mapped_input_candidates_render_bilingually(
    tmp_path, language, suffix, expected_count,
):
    manifest_path = ROOT / f"data/sources/t4/t4-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    database = tmp_path / f"t4-{language}-all-candidates.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == expected_count
    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "identifier":
            value = (
                "42" if "other_information_code_slot" in field["field_id"]
                else "012345678" if field["printed_identifier"] == "12"
                else "123456789RC0001"
            )
        elif field["value_type"] == "text":
            value = {
                "employee_first_name": "Alex",
                "employee_initial": "Q",
                "employee_last_name": "Example",
                "employee_address": "10 Main Street",
                "employer_name": "Example Company",
            }.get(field["printed_identifier"], "123456789RC0001")
        elif field["value_type"] == "year":
            value = "2025"
        elif field["value_type"] == "enum":
            options = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] == "mapped_by_xfa_saved_item_order"
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert options, field["field_id"]
            value = options[0]
        elif field["value_type"] == "boolean":
            value = field["occurrence"] != 1
        else:
            raise AssertionError(f"unexpected T4 type {field['value_type']!r}")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        }
        expected["expected_checked" if field["value_type"] == "boolean" else "expected_value"] = value
        expected_fields.append(expected)
    output = tmp_path / f"t4-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T4", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t4-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == expected_count
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert len(report["fields"]) == expected_count
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_generic_t4_shared_xfa_candidates_render_and_sync_native_mirrors(
    tmp_path, language, suffix,
):
    """Verify generic shared dataset fills appear in both visible T4 slips."""
    pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    database = tmp_path / "generic-t4.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4", source_title="T4 Statement of Remuneration Paid",
        source_language=language,
    )
    output = tmp_path / "generic-t4-filled.pdf"
    values = {
        "xfa:00001": "Generic XFA Mirror Smoke Test Inc.",
        "xfa:00004": "123456789",
        "xfa:00009": "ON",
    }
    filled = fill_intake_document(
        pdf, database, intake["sha256"], values, output,
    )
    assert {item["candidate_id"]: item["readback_value"]
            for item in filled["written"]} == values
    assert all(len(item["native_pdf_field_mirror_names"]) == 1
               and len(item["shared_dataset_pdf_field_names"]) == 2
               for item in filled["written"])
    acroform_fields = PdfReader(output, strict=True).get_fields()
    assert acroform_fields is not None
    assert {
        field_name: str(acroform_fields[field_name]["/V"])
        for item in filled["written"]
        for field_name in item["shared_dataset_pdf_field_names"]
    } == {
        field_name: item["readback_value"]
        for item in filled["written"]
        for field_name in item["shared_dataset_pdf_field_names"]
    }
    expected_fields = []
    with sqlite3.connect(database) as db:
        for item in filled["written"]:
            # PDF.js renders the shared XFA dataset control once. The separate
            # AcroForm assertion above verifies both native visible mirrors.
            field_name = item["native_pdf_field_mirror_names"][0]
            control = db.execute(
                "SELECT control_index,page_index FROM intake_controls "
                "WHERE sha256=? AND field_name=?",
                (intake["sha256"], field_name),
            ).fetchone()
            assert control is not None
            expected_fields.append({
                "field_name": field_name,
                "page_index": control[1],
                "widget_index": control[0],
                "expected_value": item["readback_value"],
            })
    expected_path = tmp_path / "generic-t4-fields.json"
    expected_path.write_text(json.dumps(expected_fields))
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])
    assert {item["value"] for item in report["fields"]} == set(values.values())


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t1_residence_dropdown_renders_its_localized_label(tmp_path):
    manifest = json.loads((ROOT / "data/sources/t1-ontario/5006-r-fill-25e.manifest.json").read_text())
    pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    output = tmp_path / "t1-filled.pdf"
    field_id = f"5006-R:{manifest['edition']}:field_key:province_of_residence_dec31:0:enum"
    fill_form(
        pdf,
        {field_id: "ON"},
        output,
        database,
        "5006-R",
        manifest["edition"],
        "en",
    )
    screenshot = tmp_path / "residence-province.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm",
            "run",
            "--silent",
            "render-check",
            "--",
            "--baseline-pdf",
            str(pdf),
            "--pdf",
            str(output),
            "--field-name",
            "form1.Page1.Residence_Info.Prov_DropDown-Residence",
            "--expected",
            "ON",
            "--expected-display",
            "Ontario",
            "--screenshot",
            str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["baseline_display_value"] == ""
    assert report["value"] == "ON"
    assert report["display_value"] == "Ontario"
    assert report["appearance_status"] == "visible_value_and_label_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("value", "selected_index"), [("yes", 0), ("no", 1)])
def test_t1_schedule6_yes_no_answer_renders_selected_widget(
    tmp_path, language, suffix, value, selected_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s6-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s6-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5000-S6:{manifest['edition']}:line:38100:0:enum"
    field = next(item for item in describe_form(
        database, "5000-S6", language, manifest["edition"]
    )["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t1-s6-{language}-38100-{value}.pdf"
    fill = fill_form(pdf, {field_id: value}, output, database, "5000-S6", manifest["edition"], language)
    assert fill["readback"] == {field_id: value}
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["widgets"][0]["field_name"],
         "--expected-checked-indices", str(selected_index)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_indices"] == [selected_index]
    assert report["appearance_status"] == "visible_checkbox_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule6_repeated_step_amounts_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s6-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s6-amounts-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S6", language, manifest["edition"])
    expected = {}
    fields = {}
    for line, occurrence in (("27", 0), ("27", 1), ("39", 0), ("39", 1)):
        field_id = f"5000-S6:{manifest['edition']}:line:{line}:{occurrence}:decimal"
        expected[field_id] = f"{int(line)}{occurrence}.56"
        fields[field_id] = next(item for item in contract["semantic_fields"]
                                if item["field_id"] == field_id)
    output = tmp_path / f"t1-s6-amounts-{language}.pdf"
    filled = fill_form(pdf, expected, output, database, "5000-S6", manifest["edition"], language)
    assert filled["readback"] == expected
    field_batch = tmp_path / f"t1-s6-amounts-{language}.json"
    field_batch.write_text(json.dumps([
        {"field_name": field["widgets"][0]["field_name"],
         "expected_value": expected[field_id], "page_index": 3}
        for field_id, field in fields.items()
    ]), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(field_batch)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["appearance_status"] == "all_expected_values_visible"
    assert report["checked_field_count"] == 4
    assert all(field["visible"] for field in report["fields"])
    assert {field["value"] for field in report["fields"]} == set(expected.values())


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule6_all_writable_candidates_render_bilingually(tmp_path, language, suffix):
    """Check the complete mapped writable Schedule 6 slice after readback."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s6-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s6-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S6", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["access"] != "readOnly"]
    assert len(fields) == 63

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "enum":
            value = "yes" if index % 2 == 0 else "no"
            expected = {
                "field_name": field["widgets"][0]["field_name"],
                "page_index": field["widgets"][0]["page_index"],
                "widget_index": field["widgets"][0]["widget_index"],
                "expected_selected_index": 0 if value == "yes" else 1,
            }
        else:
            value = "12.50" if field["value_type"] == "percentage" else (
                "0.00" if index % 2 == 0 else "1234.56"
            )
            assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
            widget = field["widgets"][0]
            expected = {
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            }
        values[field["field_id"]] = value
        expected_fields.append(expected)

    output = tmp_path / f"t1-s6-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S6", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s6-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule5_all_writable_candidates_render_bilingually(tmp_path, language, suffix):
    """Check every Schedule 5 writable amount, identity, date, and control."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s5-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s5-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S5", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] != "candidate_read_only_calculated"
    ]
    assert len(fields) == 24

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "enum":
            value = field["options"][index % len(field["options"])]["option_value"]
        elif value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "year":
            value = "2004"
        elif value_type == "identifier":
            value = "123456789"
        elif value_type == "text":
            value = "0102" if field.get("format_picture") == "text{9999}" else f"Dependant {index}"
        else:
            raise AssertionError(f"unexpected Schedule 5 value type {value_type!r}")

        values[field["field_id"]] = value
        if value_type == "enum" or (value_type == "boolean" and len(field["widgets"]) > 1):
            widget = field["widgets"][0]
            expected = {
                "field_name": widget["field_name"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_selected_index": (
                    index % len(field["options"]) if value_type == "enum"
                    else 0 if value else 1
                ),
            }
        else:
            assert len(field["widgets"]) == 1
            widget = field["widgets"][0]
            expected = {
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            }
            expected["expected_checked" if value_type == "boolean" else "expected_value"] = (
                value if value_type == "boolean" else str(value)
            )
        expected_fields.append(expected)

    output = tmp_path / f"t1-s5-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S5", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s5-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule12_all_writable_candidates_render_bilingually(tmp_path, language, suffix):
    """Check all 83 supported Schedule 12 return and receipt-table inputs."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s12-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s12-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S12", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] != "line"
        or field["printed_identifier"] not in {"4", "9"}
    ]
    assert len(fields) == 83

    values = {}
    expected_fields = []
    for field in fields:
        match = re.search(r"Table1\.Row(\d+)\.Cell(\d+)", field["source_template_path"] or "")
        if match:
            row, column = map(int, match.groups())
            value = {
                1: f"2025-01-{row:02d}",
                2: f"Vendor {row}",
                3: f"GST/HST {row:02d}",
                4: f"Renovation materials {row}",
                5: f"{row}.25",
            }[column]
        else:
            value = "1234.56"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })

    output = tmp_path / f"t1-s12-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S12", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s12-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t1_decimal_field_is_visible_after_fill(tmp_path):
    manifest_path = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    output = tmp_path / "t1-decimal-filled.pdf"
    field_id = "5006-R:5006-R-2025-Ontario:line:10130:0:decimal"
    fill_form(
        pdf,
        {field_id: "725.50"},
        output,
        database,
        "5006-R",
        manifest["edition"],
        "en",
    )
    screenshot = tmp_path / "t1-line-10130.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm",
            "run",
            "--silent",
            "render-check",
            "--",
            "--baseline-pdf",
            str(pdf),
            "--pdf",
            str(output),
            "--field-name",
            "form1.Page3.Line10130.Line_10130_Amount",
            "--expected",
            "725.50",
            "--screenshot",
            str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "725.50"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "field_key", "pdf_field", "saved_value", "display_value"),
    [
        (
            "en", "e", "mailing_address_province",
            "form1[0].Page1[0].Identification[0].Prov_DropDown[0]", "ON", "ON",
        ),
        (
            "fr", "f", "mailing_address_province",
            "form1[0].Page1[0].Return-pg1-f[0].Identification[0].Prov_DropDown[0]", "8", "ON",
        ),
        (
            "en", "e", "current_residence_province",
            "form1[0].Page1[0].Residence_Info[0].Prov_DropDown[0]", "ON", "Ontario",
        ),
        (
            "fr", "f", "current_residence_province",
            "form1[0].Page1[0].Return-pg1-f[0].Residence_Info[0].Prov_DropDown[0]", "ON", "Ontario",
        ),
        (
            "en", "e", "business_jurisdictions",
            "form1[0].Page1[0].Residence_Info[0].Prov_DropDown-Business[0]",
            "1", "Multiple Jurisdictions",
        ),
        (
            "fr", "f", "business_jurisdictions",
            "form1[0].Page1[0].Return-pg1-f[0].Residence_Info[0].Prov_DropDown_business[0]",
            "1", "Plusieurs juridictions",
        ),
    ],
)
def test_t1_address_province_dropdowns_render_bilingually(
    tmp_path, language, suffix, field_key, pdf_field, saved_value, display_value
):
    manifest = json.loads(
        (ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json").read_text()
    )
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"t1-{field_key}-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:{field_key}:0:enum"
    output = tmp_path / f"t1-{field_key}-{language}-filled.pdf"
    fill_form(pdf, {field_id: saved_value}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-{field_key}-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected", saved_value,
            "--expected-display", display_value, "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == saved_value
    assert report["display_value"] == display_value
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_and_label_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "field_name"),
    [
        (
            "en", "e",
            "form1[0].Page1[0].Identification[0].MaritalStatus_Checkbox[0].MaritalStatus[0]",
        ),
        (
            "fr", "f",
            "form1[0].Page1[0].Return-pg1-f[0].Identification[0].MaritalStatus_Checkbox[0].MaritalStatus[0]",
        ),
    ],
)
def test_t1_marital_status_enum_renders_selected_option(tmp_path, language, suffix, field_name):
    manifest = json.loads(
        (ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json").read_text()
    )
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"t1-marital-status-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:marital_status:0:enum"
    output = tmp_path / f"t1-marital-status-{language}.pdf"
    fill_form(pdf, {field_id: "2"}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-marital-status-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", field_name, "--expected-checked-index", "1",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_indices"] == [1]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_checkbox_selection_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "pdf_field"),
    [
        ("en", "e", "form1[0].Page3[0].Line1[0].Line_10100_Amount[0]"),
        ("fr", "f", "form1[0].Page3[0].Step2[0].Line10100[0].Line_10100_Amount[0]"),
    ],
)
def test_t1_line10100_acroform_only_value_is_visible(tmp_path, language, suffix, pdf_field):
    manifest_path = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:line:10100:0:decimal"
    output = tmp_path / f"t1-line10100-{language}.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-line10100-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected", "1234.56", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "pdf_field"),
    [
        (
            "en", "e",
            "form1[0].Page1[0].Identification[0].DateBirth_Comb_BordersAll[0].DateBirth_Comb[0]",
        ),
        (
            "fr", "f",
            "form1[0].Page1[0].Return-pg1-f[0].Identification[0].Date_birth_Comb_BordersAll[0].Date_Birth[0]",
        ),
    ],
)
def test_t1_date_of_birth_nested_widget_renders_bilingually(tmp_path, language, suffix, pdf_field):
    manifest = json.loads(
        (ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json").read_text()
    )
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"t1-dob-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:taxpayer_date_of_birth:0:text"
    output = tmp_path / f"t1-dob-{language}-filled.pdf"
    fill_form(pdf, {field_id: "19900102"}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-dob-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected", "19900102",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "19900102"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "pdf_field"),
    [
        (
            "en", "e",
            "form1[0].Page1[0].Identification[0].PostalCode_Comb_BordersAll[0].PostalCode[0]",
        ),
        (
            "fr", "f",
            "form1[0].Page1[0].Return-pg1-f[0].Identification[0].PostalCode_Comb_BordersAll[0].PostalCode[0]",
        ),
    ],
)
def test_t1_postal_code_nested_widget_renders_bilingually(tmp_path, language, suffix, pdf_field):
    manifest = json.loads(
        (ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json").read_text()
    )
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"t1-postal-code-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:taxpayer_postal_code:0:text"
    output = tmp_path / f"t1-postal-code-{language}-filled.pdf"
    fill_form(pdf, {field_id: "K1A0B1"}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-postal-code-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected", "K1A0B1",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "K1A0B1"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_named_candidate_slice_roundtrips_and_renders_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-scalar-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and field["value_type"] in {"decimal", "text", "identifier", "enum"}
        and not field["source_template_path"].startswith("form1.Page5.PartA.")
        and field.get("pdf_field_name_candidate")
        and field.get("access") not in {"readOnly", "protected"}
        and field["field_id"] != f"5006-R:{manifest['edition']}:field_key:correspondence_language:0:enum"
    ]
    assert len(fields) == 223

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "identifier":
            value = "012345678"
        elif field["value_type"] == "enum":
            selectable = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] == "mapped_by_xfa_saved_item_order"
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert selectable, field["field_id"]
            value = selectable[0]
        else:
            value = "19900102" if field["printed_identifier"] == "taxpayer_date_of_birth" else f"T{index}"
        assert field["pdf_field_name_candidate"]
        assert field["widgets"]
        values[field["field_id"]] = value
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))

    output = tmp_path / f"t1-{language}-all-named-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == values
    readback = read_form(output, database, "5006-R", manifest["edition"], language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values

    expected_path = tmp_path / f"t1-render-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 223
    assert report["appearance_status"] == "all_expected_values_visible"
    assert len(report["fields"]) == 223
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_federal_tax_table_writable_occurrences_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-federal-tax-table-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["source_template_path"].startswith("form1.Page5.PartA.")
        and field["printed_identifier"] in {"70", "72", "74", "76"}
        and field["binding_status"] == "candidate_acroform_only"
    ]
    assert len(fields) == 20
    values = {field["field_id"]: "123.45" for field in fields}
    expected_fields = []
    for field in fields:
        assert field["value_type"] == "decimal"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": "123.45",
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        })
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    output = tmp_path / f"t1-federal-tax-table-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == values
    readback = read_form(output, database, "5006-R", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    expected_path = tmp_path / f"t1-federal-tax-table-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 20
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "pdf_field"),
    [
        (
            "en", "e",
            "form1[0].Page1[0].Identification[0].NumericField_Comb9_CaptionTop[0].NumericField_Comb9_CaptionTop_Field[0]",
        ),
        (
            "fr", "f",
            "form1[0].Page1[0].Return-pg1-f[0].Identification[0].NumericField_Comb9_CaptionTop[0].NumericField_Comb9_CaptionTop_Field[0]",
        ),
    ],
)
def test_t1_tax_identifier_preserves_leading_zero_and_renders(tmp_path, language, suffix, pdf_field):
    manifest = json.loads(
        (ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json").read_text()
    )
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"t1-tax-id-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:taxpayer_tax_identifier:0:identifier"
    output = tmp_path / f"t1-tax-id-{language}-filled.pdf"
    fill_form(pdf, {field_id: "012345678"}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-tax-id-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected", "012345678",
            "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "012345678"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "pdf_field"),
    [
        ("en", "e", "form1[0].Page4[0].Line20600[0].Line_20600_Amount[0]"),
        ("fr", "f", "form1[0].Page4[0].Step3[0].Line20600[0].Line_20600_Amount[0]"),
    ],
)
def test_t1_line20600_acroform_only_value_is_visible(tmp_path, language, suffix, pdf_field):
    manifest_path = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    database = tmp_path / f"{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:line:20600:0:decimal"
    output = tmp_path / f"t1-line20600-{language}.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database, "5006-R", manifest["edition"], language)
    screenshot = tmp_path / f"t1-line20600-{language}.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", pdf_field,
            "--expected", "1234.56", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "1234.56"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch141_identity_header_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch141-header-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH141", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule141-header-exact-path-v1"
    ]
    assert len(fields) == 3
    values = {}
    expected = []
    for field in fields:
        value = {
            "business_number": "012345678RC0001",
            "corporation_name": "Schedule 141 Corporation",
            "fiscal_period_end": "2025-12-31",
        }[field["printed_identifier"]]
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value.replace("-", "") if field["value_type"] == "date" else value,
        })
    output = tmp_path / f"t2sch141-header-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH141", manifest["edition"], language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch141-header-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch141_all_candidates_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch141-all-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH141", language, manifest["edition"])
    fields = contract["semantic_fields"]
    raw_by_path = {
        field["template_path"]: field for field in contract["artifacts"][0]["fields"]
    }
    assert len(fields) == 39
    values = {}
    expected = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        identifier = field["printed_identifier"]
        if identifier == "business_number":
            value = "012345678RC0001"
        elif identifier == "corporation_name":
            value = "Schedule 141 Corporation"
        elif identifier == "fiscal_period_end":
            value = "2025-12-31"
        elif value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif identifier in {"305", "314"}:
            value = "Other asset"
        else:
            raise AssertionError(f"unexpected Schedule 141 field: {field}")
        values[field["field_id"]] = value
        assert field["widgets"]
        widget = min(field["widgets"], key=lambda item: item["widget_index"])
        item = {
            "field_name": field["pdf_field_name_candidate"] or widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if value_type == "boolean":
            raw = raw_by_path[field["source_template_path"]]
            if raw["control_type"] == "exclusiveGroup":
                item["expected_radio_index"] = 0 if value else 1
            else:
                item["expected_checked"] = value
        else:
            item["expected_value"] = value.replace("-", "") if value_type == "date" else value
        expected.append(item)

    output = tmp_path / f"t2sch141-all-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH141", manifest["edition"], language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch141-all-{language}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 39
    assert all(field["visible"] for field in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize("value,expected_checked", [("true", "true"), ("false", "false")])
def test_t2sch141_line301_boolean_renders_bilingually(tmp_path, language, suffix, value, expected_checked):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH141:{manifest['edition']}:line:301:0:boolean"
    output = tmp_path / f"schedule-{language}-{value}.pdf"
    fill_form(pdf, {field_id: value}, output, database, "T2SCH141", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page1[0].P2_sf[0].P2_Ln301_sf[0].CheckBox301[0]",
            "--expected-checked", expected_checked,
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked"] is (expected_checked == "true")
    assert report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,printed_line,value,pdf_field",
    [
        ("en", "e", "001", True, "form1[0].Page1[0].P1A[0].Ln019[0].cbGrp[0]"),
        ("fr", "f", "001", True, "form1[0].Page1[0].P1A[0].S1A[0].Ln001[0].cbGrp[0]"),
        ("en", "e", "027", "1250.75", "form1[0].Page4[0].P2A[0].Ln027[0].numInpt[0]"),
        ("fr", "f", "027", "2345.67", "form1[0].Page4[0].P2A[0].Ln027[0].numInpt[0]"),
    ],
)
def test_t2sch130_boolean_and_amount_render_bilingually(
    tmp_path, language, suffix, printed_line, value, pdf_field,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    value_type = "boolean" if printed_line == "001" else "decimal"
    field_id = f"T2SCH130:{manifest['edition']}:line:{printed_line}:0:{value_type}"
    output = tmp_path / f"schedule-{language}-line-{printed_line}-filled.pdf"
    fill_form(pdf, {field_id: value}, output, database, "T2SCH130", manifest["edition"], language)

    if printed_line == "001":
        command = [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", pdf_field,
            "--expected-checked", "true",
        ]
    else:
        command = [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", pdf_field,
            "--expected", value,
        ]
    result = subprocess.run(
        command, cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    if printed_line == "001":
        assert report["checked"] is True
        assert report["appearance_status"] == "visible_radio_group_selection_matched"
    else:
        assert report["baseline_display_value"] == ""
        assert report["value"] == value
        assert report["visible"] is True
        assert report["appearance_status"] == "visible_value_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part1a_received_capacity_table_render_bilingually(tmp_path, language, suffix):
    """Independently verify visible values in every widget-backed Part 1A cell."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part1a-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"]
              if field["method_version"] == "t2-schedule130-part1a-received-capacity-table-v1"]
    assert len(fields) == 20
    capacity_total = next(field for field in contract["semantic_fields"]
                          if field["method_version"] == "t2-schedule130-part1a-capacity-total-v1")
    values = {}
    expected = []
    for field in fields:
        if field["printed_identifier"] == "002":
            value = f"Received Entity {field['occurrence'] + 1} Ltd."
        elif field["printed_identifier"] == "003":
            value = f"123456789RC{field['occurrence']:04d}"
        elif field["printed_identifier"] == "004":
            value = f"202{field['occurrence'] + 1}-12-31"
        else:
            value = f"{(field['occurrence'] + 1) * 610}.25"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value.replace("-", "") if field["value_type"] == "date" else value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    total_value = "3625.50"
    values[capacity_total["field_id"]] = total_value
    total_widget = capacity_total["widgets"][0]
    expected.append({
        "field_name": capacity_total["pdf_field_name_candidate"],
        "expected_value": total_value,
        "page_index": total_widget["page_index"],
        "widget_index": total_widget["widget_index"],
    })
    output = tmp_path / f"t2sch130-part1a-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part1a-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 21
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part1b_exempt_ife_table_render_bilingually(tmp_path, language, suffix):
    """Independently check all writable Part 1B table cells and totals."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part1b-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part1b-exempt-ife-table-v1",
        "t2-schedule130-part1b-exempt-ife-total-v1",
    }]
    assert len(fields) == 28
    values = {}
    expected = []
    for field in fields:
        if field["printed_identifier"] == "007":
            value = f"Public Authority {field['occurrence'] + 1}"
        elif field["identifier_kind"] == "line":
            value = f"{(int(field['printed_identifier']) - 6) * 325 + field['occurrence']}.75"
        else:
            value = f"{(ord(field['printed_identifier'][-1]) - 96) * 450}.25"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    output = tmp_path / f"t2sch130-part1b-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part1b-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 28
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part1c_relationship_table_render_bilingually(tmp_path, language, suffix):
    """Independently check every Part 1C amount and total in both templates."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part1c-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part1c-relationship-table-v1",
        "t2-schedule130-part1c-relationship-total-v1",
    }]
    assert len(fields) == 23
    values = {}
    expected = []
    for field in fields:
        if field["identifier_kind"] == "line":
            value = f"{(int(field['printed_identifier']) - 11) * 100 + field['occurrence']}.50"
        else:
            value = f"{(ord(field['printed_identifier'][-1]) - 96) * 700}.25"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    output = tmp_path / f"t2sch130-part1c-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part1c-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 23
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part1d_loan_relationship_table_render_bilingually(tmp_path, language, suffix):
    """Independently check every Part 1D amount and total in both templates."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part1d-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part1d-loan-relationship-table-v1",
        "t2-schedule130-part1d-loan-relationship-total-v1",
    }]
    assert len(fields) == 18
    values = {}
    expected = []
    for field in fields:
        if field["identifier_kind"] == "line":
            value = f"{(int(field['printed_identifier']) - 16) * 110 + field['occurrence']}.75"
        else:
            value = f"{(ord(field['printed_identifier'][-1]) - 96) * 850}.50"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    output = tmp_path / f"t2sch130-part1d-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part1d-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 18
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part1e_partnership_table_render_bilingually(tmp_path, language, suffix):
    """Verify visible values in every Part 1E cell, split account field, and total."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part1e-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part1e-partnership-table-v1",
        "t2-schedule130-part1e-partnership-total-v1",
    }]
    assert len(fields) == 36
    literals = [field for field in contract["semantic_fields"]
                if field["method_version"] == "t2-schedule130-part1e-account-number-literal-v1"]
    assert len(literals) == 5
    values = {}
    expected = []
    for field in fields:
        if field["printed_identifier"] == "021":
            value = f"Partnership {field['occurrence'] + 1} Ltd."
        elif field["printed_identifier"] == "partnership_account_number_first_9_digits":
            value = f"00{1234567 + field['occurrence']:07d}"
        elif field["printed_identifier"] == "partnership_account_number_last_4_digits":
            value = f"00{71 + field['occurrence']:02d}"
        elif field["identifier_kind"] == "line":
            value = f"{(int(field['printed_identifier']) - 20) * 150 + field['occurrence']}.75"
        else:
            value = "7125.25"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
        output = tmp_path / f"t2sch130-part1e-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part1e-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 36
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2b_capitalized_ife_table_render_bilingually(tmp_path, language, suffix):
    """Verify visible values in every Part 2B cell and both totals."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2b-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part2b-capitalized-ife-table-v1",
        "t2-schedule130-part2b-capitalized-ife-total-v1",
    }]
    assert len(fields) == 37
    values = {}
    expected = []
    for field in fields:
        if field["printed_identifier"] == "046":
            value = str(10 + field["occurrence"])
        elif field["identifier_kind"] == "line":
            value = f"{(int(field['printed_identifier']) - 46) * 1000 + field['occurrence'] + 1}.10"
        else:
            value = "12345.67" if field["printed_identifier"].endswith("a") else "23456.78"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2sch130-part2b-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part2b-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 37
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2c_resource_expense_table_render_bilingually(tmp_path, language, suffix):
    """Verify visible values in every Part 2C amount cell and its total."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2c-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part2c-resource-expense-table-v1",
        "t2-schedule130-part2c-resource-total-v1",
    }]
    assert len(fields) == 51
    values = {}
    expected = []
    for field in fields:
        value = ("34567.89" if field["identifier_kind"] == "field_key" else
                 f"{(int(field['printed_identifier']) - 52) * 100 + field['occurrence']}.45")
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2sch130-part2c-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part2c-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 51
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2d_interest_financing_revenue_render_bilingually(tmp_path, language, suffix):
    """Verify all line inputs and A/B totals for Part 2D in both languages."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2d-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    line_fields = [field for field in contract["semantic_fields"]
                   if field["identifier_kind"] == "line"
                   and field["printed_identifier"] in {f"{line:03d}" for line in range(58, 73)}]
    total_fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
                    "t2-schedule130-part2d-interest-financing-revenue-total-v1"]
    fields = line_fields + total_fields
    assert len(line_fields) == 15 and len(total_fields) == 2
    values = {}
    expected = []
    for field in fields:
        value = ("45678.90" if field["printed_identifier"].endswith("a") else "56789.01") \
            if field["identifier_kind"] == "field_key" else \
            f"{(int(field['printed_identifier']) - 57) * 125 + 1}.25"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2sch130-part2d-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part2d-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 17
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2e_noncapital_loss_table_render_bilingually(tmp_path, language, suffix):
    """Verify every year/amount cell and the Part 2E total in both languages."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2e-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] in {
        "t2-schedule130-part2e-noncapital-loss-table-v1",
        "t2-schedule130-part2e-noncapital-loss-total-v1",
    }]
    assert len(fields) == 31
    values = {}
    expected = []
    for field in fields:
        if field["identifier_kind"] == "field_key":
            value = "67890.12"
        elif field["printed_identifier"] == "073":
            value = str(2018 + field["occurrence"])
        else:
            value = f"{(int(field['printed_identifier']) - 72) * 250 + field['occurrence'] + 1}.60"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2sch130-part2e-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part2e-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 31
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2f_adjusted_taxable_income_totals_render_bilingually(tmp_path, language, suffix):
    """Verify duplicate A totals and B/C result fields in both Part 2F templates."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2f-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    total_fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
                    "t2-schedule130-part2f-adjusted-taxable-income-total-v1"]
    line092_fields = [field for field in contract["semantic_fields"]
                      if field["identifier_kind"] == "line" and field["printed_identifier"] == "092"]
    fields = total_fields + line092_fields
    assert len(total_fields) == 4 and len(line092_fields) == 1
    if language == "fr":
        assert line092_fields[0]["source_template_path"] == "form1.Page8.S2F.Ln092.numInpt"
        assert line092_fields[0]["description"].startswith("Ligne 101.")
    supplied = {
        "part2f_amount_a_case1": "78901.23",
        "part2f_amount_a_case2": "89012.34",
        "part2f_amount_b": "-90123.45",
        "part2f_amount_c": "90123.45",
        "092": "10234.56",
    }
    values = {}
    expected = []
    for field in fields:
        key = field["printed_identifier"] if field["identifier_kind"] == "field_key" else field["printed_identifier"]
        value = supplied[key]
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2sch130-part2f-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part2f-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 5
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2g_amounts_render_bilingually(tmp_path, language, suffix):
    """Check that all Part 2G amount controls visibly render in both languages."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2g-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2g-excess-capacity-total-v1"]
    assert len(fields) == 9
    values, expected = {}, []
    for index, field in enumerate(fields, 1):
        value = f"{index * 321}.87"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2g-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2g-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 9
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2h_amounts_render_bilingually(tmp_path, language, suffix):
    """Check visible rendering for Part 2H's seven bilingual amount values."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2h-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2h-absorbed-capacity-amount-v1"]
    assert len(fields) == 7
    values, expected = {}, []
    for index, field in enumerate(fields, 1):
        value = f"{index * 654}.32"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2h-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2h-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 7
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2i_cuec_table_and_totals_render_bilingually(tmp_path, language, suffix):
    """Confirm the three-year table and calculations render across all 18 mapped values."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2i-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2i-cuec-table-v1"]
    assert len(fields) == 18
    values, expected = {}, []
    for index, field in enumerate(fields, 1):
        value = f"{index * 876}.54"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2i-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2i-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 18
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2j_rife_amounts_render_bilingually(tmp_path, language, suffix):
    """Verify the three bilingual Part 2J amount fields render visibly."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2j-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2j-rife-amounts-v1"]
    assert len(fields) == 3
    values, expected = {}, []
    for index, field in enumerate(fields, 1):
        value = f"{index * 987}.65"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2j-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2j-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2k_proportion_amounts_render_bilingually(tmp_path, language, suffix):
    """Check visible appearance of the Part 2K proportion outputs in both templates."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2k-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2k-proportion-amounts-v1"]
    g_path = "form1.Page12.P2K.LnH.numInpt" if language == "en" else "form1.Page12.S2K.LnG.numInpt"
    fields += [field for field in contract["semantic_fields"] if field["source_template_path"] == g_path]
    assert len(fields) == 10
    values, expected = {}, []
    for index, field in enumerate(fields, 1):
        value = "47.50" if field["source_template_path"] == g_path else f"{index * 1098}.76"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2k-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2k-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 10
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2l_excess_ife_render_bilingually(tmp_path, language, suffix):
    """Render-check Part 2L's three input lines and three calculated amounts."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2l-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    section = "P2L" if language == "en" else "S2L"
    lines = [field for field in contract["semantic_fields"]
             if field["source_template_path"].startswith(f"form1.Page12.{section}.Ln")
             and field["printed_identifier"] in {"141", "142", "143"}]
    totals = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2l-excess-ife-amounts-v1"]
    fields = lines + totals
    assert len(lines) == 3 and len(totals) == 3
    values, expected = {}, []
    for index, field in enumerate(fields, 1):
        value = f"{index * 1209}.87"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2l-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2l-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 6
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2m_affiliate_tables_render_bilingually(tmp_path, language, suffix):
    """Verify all 50 affiliate table cells and both totals render in both templates."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2m-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    tables = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2m-affiliate-tables-v1"]
    section = "P2M" if language == "en" else "S2M"
    totals = [field for field in contract["semantic_fields"]
              if field["identifier_kind"] == "line"
              and field["printed_identifier"] in {"150", "155"}
              and field["source_template_path"].startswith(f"form1.Page13.{section}.")]
    fields = tables + totals
    assert len(tables) == 50 and len(totals) == 2
    values, expected = {}, []
    for field in fields:
        if field["value_type"] == "text":
            value = f"CFA {field['printed_identifier']} Row {field['occurrence'] + 1}"
        elif field["value_type"] == "percentage":
            value = f"{(field['occurrence'] + 1) * 7}.25"
        elif field["printed_identifier"] == "150":
            value = "87654.32"
        elif field["printed_identifier"] == "155":
            value = "98765.43"
        else:
            value = f"{(int(field['printed_identifier']) - 143) * 300 + field['occurrence'] + 1}.48"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2m-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2m-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 52
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2n_2o_amounts_render_bilingually(tmp_path, language, suffix):
    """Verify all Part 2N/2O line and total values appear on page 14."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2n-2o-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2n-2o-amounts-v1"]
    assert len(fields) == 8
    values, expected = {}, []
    for field in fields:
        value = "45.25" if field["printed_identifier"] == "157" else "11223.45"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2n-2o-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2n-2o-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 8
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2a_all_ife_lines_render_bilingually(tmp_path, language, suffix):
    """Verify Part 2A lines 027–045 and Amount A/B render on page 4."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2a-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-part2a-ife-lines-v1"]
    assert len(fields) == 21
    values, expected = {}, []
    for index, field in enumerate(fields):
        value = f"{(index + 1) * 1357}.91"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-part2a-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-part2a-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 21
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_header_identity_render_bilingually(tmp_path, language, suffix):
    """Verify corporation name, business number, and year-end date render on page one."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-header-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    header = [field for field in contract["semantic_fields"] if field["method_version"] ==
              "t2-schedule130-header-identity-v1"]
    fields = [field for field in header if field["binding_status"] == "candidate_acroform_only"]
    assert len(fields) == 3
    values = {
        next(field["field_id"] for field in fields if field["printed_identifier"] == "corporation_name"):
            "Example Holdings Ltd.",
        next(field["field_id"] for field in fields if field["printed_identifier"] == "business_number"):
            "001234567RC0001",
        next(field["field_id"] for field in fields if field["printed_identifier"] == "tax_year_end"):
            "2025-12-31",
    }
    expected = []
    for field in fields:
        value = values[field["field_id"]]
        for widget in field["widgets"]:
            expected_value = value.replace("-", "") if field["value_type"] == "date" else value
            expected.append({"field_name": field["pdf_field_name_candidate"], "expected_value": expected_value,
                             "page_index": widget["page_index"], "widget_index": widget["widget_index"]})
    output = tmp_path / f"t2sch130-header-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    fields_path = tmp_path / f"t2sch130-header-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_part2f_continued_lines_and_total_d_render_bilingually(tmp_path, language, suffix):
    """Verify continued Part 2F lines 096–106 and its total D in both templates."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch130-fill-24{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-part2f-continued-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH130", language, manifest["edition"])
    line_fields = [field for field in contract["semantic_fields"]
                   if field["identifier_kind"] == "line"
                   and field["printed_identifier"] in {f"{line:03d}" for line in range(96, 107)}]
    total_fields = [field for field in contract["semantic_fields"] if field["method_version"] ==
                    "t2-schedule130-part2f-continued-total-d-v1"]
    fields = line_fields + total_fields
    assert len(line_fields) == 11 and len(total_fields) == 1
    if language == "fr":
        line101 = next(field for field in line_fields if field["printed_identifier"] == "101")
        assert line101["source_template_path"] == "form1.Page9.S2F_Suite.Ln101.numInpt"
        assert line101["description"].startswith("Ligne 101.")
    values = {}
    expected = []
    for field in fields:
        value = "10987.65" if field["identifier_kind"] == "field_key" else \
            f"{(int(field['printed_identifier']) - 95) * 100}.25"
        values[field["field_id"]] = value
        for widget in field["widgets"]:
            expected.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2sch130-part2f-continued-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH130", manifest["edition"], language)
    assert filled["status"] == "written_with_readback" and filled["readback"] == values
    expected_path = tmp_path / f"t2sch130-part2f-continued-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 12
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch12_all_semantic_fields_render_bilingually(tmp_path, language, suffix):
    """Independently check visible appearance for all Schedule 12 mapped values."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch12-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch12-{language}-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH12", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 525

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        assert field["widgets"] and len(field["widgets"]) == 1
        assert field["pdf_field_name_candidate"]
        if field["value_type"] == "decimal":
            value = f"{(index + 1) * 17}.25"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        else:
            value = "Example Resource Corporation"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value.replace("-", "") if field["value_type"] == "date" else value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })

    output = tmp_path / f"t2sch12-{language}-all-fields.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH12", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch12-{language}-all-fields.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 525
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch8_all_nonboolean_candidates_render_bilingually(tmp_path, language, suffix):
    """Check every one-widget Schedule 8 table and output value in PDF.js."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch8-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch8-{language}-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH8", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["value_type"] != "boolean"]
    assert len(fields) == 182

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["printed_identifier"] == "business_number":
            value = "123456789RC0001"
        elif field["printed_identifier"] == "corporation_name":
            value = "Example Corporation Ltd."
        elif field["printed_identifier"] == "tax_year_end":
            value = "2025-12-31"
        elif field["value_type"] == "percentage":
            value = "12.5"
        elif field["value_type"] == "text":
            value = f"{field['printed_identifier']}.{field['occurrence'] + 1}"
        else:
            value = f"{index + 1}.25"
        values[field["field_id"]] = value
        if field["printed_identifier"] == "tax_year_end":
            raw_field = next(
                item for item in contract["artifacts"][0]["raw_pdf_fields"]
                if "info_grp_inpt-FYE" in item["field_name"]
            )
            expected_fields.append({
                "field_name": raw_field["field_name"],
                "expected_value": value.replace("-", ""),
                "page_index": 0,
                "widget_index": -1,
            })
        elif field["pdf_field_name_candidate"] and len(field["widgets"]) == 1:
            widget = field["widgets"][0]
            expected_fields.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
        else:
            raise AssertionError(f"unrenderable Schedule 8 candidate {field['field_id']}")

    output = tmp_path / f"t2sch8-{language}-all-nonboolean.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH8", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch8-{language}-all-nonboolean.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 182
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("form_id,edition", [
    ("T2SCH348", "T2SCH348-CRA-t2sch348-fill-20"),
    ("T2SCH351", "T2SCH351-CRA-t2sch351-fill-21"),
    ("T2SCH432", "T2SCH432-CRA-t2sch432-fill-22"),
])
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_additional_certificate_schedule_all_mapped_candidates_render_bilingually(
    tmp_path, form_id, edition, language,
):
    """Check all header and repeated certificate-table values in PDF.js."""
    pdf = ROOT / f"data/sources/t2-indexed/{form_id}/{language}/{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{form_id}-{language}-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, form_id, language, manifest["edition"])["semantic_fields"]
    assert len(fields) == 42

    values = {}
    expected_fields = []
    for field in fields:
        if field["identifier_kind"] == "field_key":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Exemple Societe" if language == "fr" else "Example Corporation",
                "tax_year_end": "2025-12-31",
            }[field["printed_identifier"]]
        elif field["printed_identifier"] == "100":
            value = f"CERT-{field['occurrence'] + 1:04d}"
        elif field["printed_identifier"] == "200":
            value = f"{field['occurrence'] + 1}.25"
        else:
            assert field["printed_identifier"] == "300"
            value = "237.50"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value.replace("-", "") if field["value_type"] == "date" else value,
        })

    output = tmp_path / f"{form_id}-{language}-all-mapped.pdf"
    filled = fill_form(pdf, values, output, database, form_id, manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"{form_id}-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields) == 42
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    ("language", "suffix", "field_name"),
    [
        ("en", "e", "form1[0].Page1[0].Ins1_Ln3_sf[0].grp[0]"),
        ("fr", "f", "form1[0].Page1[0].Ins3_Ln1_sf[0].grp[0]"),
    ],
)
def test_t2sch8_line101_boolean_renders_selected_option(tmp_path, language, suffix, field_name):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch8-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch8-{language}-boolean.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH8:{manifest['edition']}:line:101:0:boolean"
    output = tmp_path / f"t2sch8-{language}-line101-true.pdf"
    fill_form(pdf, {field_id: True}, output, database, "T2SCH8", manifest["edition"], language)
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs", "--baseline-pdf", str(pdf),
         "--pdf", str(output), "--field-name", field_name, "--expected-radio-index", "0"],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == 0
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2sch141_line302_export_state_3_renders_checked(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH141:{manifest['edition']}:line:302:0:boolean"
    output = tmp_path / f"schedule-{language}-line302-true.pdf"
    fill_form(pdf, {field_id: "true"}, output, database, "T2SCH141", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page1[0].P2_sf[0].P2_Ln302_sf[0].CheckBox302[0]",
            "--expected-checked", "true",
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked"] is True
    assert report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "form_id,suffix,printed_line,pdf_field",
    [
        ("T2", "26e", "150", "form1[0].Page2[0].Attachements_sub[0].CheckBox_150[0]"),
        ("T2", "26f", "150", "form1[0].Page2[0].Attachements_sub[0].CheckBox_150[0]"),
        ("T2SCH141", "23e", "300", "form1[0].Page1[0].P2_sf[0].P2_Ln300_sf[0].CheckBox300[0]"),
        ("T2SCH141", "23f", "300", "form1[0].Page1[0].P2_sf[0].P2_Ln300_sf[0].CheckBox300[0]"),
    ],
)
@pytest.mark.parametrize("checked", [False, True])
def test_three_item_t2_checkbuttons_render_from_verified_default_mapping(
    tmp_path, form_id, suffix, printed_line, pdf_field, checked,
):
    if form_id == "T2":
        pdf = ROOT / f"data/sources/t2/t2-fill-{suffix}.pdf"
    else:
        pdf = ROOT / f"data/sources/t2-schedules/t2sch141-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{form_id}-{suffix}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"{form_id}:{manifest['edition']}:line:{printed_line}:0:boolean"
    output = tmp_path / f"{form_id}-{suffix}-line{printed_line}-{checked}.pdf"
    fill_form(pdf, {field_id: checked}, output, database, form_id, manifest["edition"], manifest["language"])
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field,
            "--expected-checked", "true" if checked else "false",
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked"] is checked
    assert report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,pdf_field",
    [
        ("en", "e", "form1[0].Page1[0].P1_sf[0].Line_095_sf[0].P1_Frm_Ln095_cbGrp[0]"),
        ("fr", "f", "form1[0].Page1[0].P1_sf[0].Ligne095_sf[0].P1_Frm_Ln095_cbGrp[0]"),
    ],
)
@pytest.mark.parametrize("value,radio_index", [(True, "0"), (False, "1")])
def test_t2sch141_line095_yes_no_group_renders_selected_option(
    tmp_path, language, suffix, pdf_field, value, radio_index,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"schedule-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SCH141:{manifest['edition']}:line:095:0:boolean"
    output = tmp_path / f"schedule-{language}-line095-{value}.pdf"
    fill_form(pdf, {field_id: value}, output, database, "T2SCH141", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected-radio-index", radio_index,
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == int(radio_index)
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,pdf_field",
    [
        ("en", "e", "form1[0].Page1[0].ID_Sub[0].Left_sub[0].RadioButtonGroup_010[0]"),
        ("fr", "f", "form1[0].Page1[0].ID_sub[0].Left_sub[0].RadioButtonGroup_010[0]"),
    ],
)
@pytest.mark.parametrize("value,radio_index", [(True, "0"), (False, "1")])
def test_t2_line010_yes_no_group_renders_selected_option(
    tmp_path, language, suffix, pdf_field, value, radio_index,
):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-{language}-catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2:{manifest['edition']}:line:010:0:boolean"
    output = tmp_path / f"t2-{language}-line010-{value}.pdf"
    fill_form(pdf, {field_id: value}, output, database, "T2", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected-radio-index", radio_index,
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == int(radio_index)
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("line", "value", "radio_index"), [
    ("040", "1", 0), ("040", "2", 1), ("040", "3", 2),
    ("040", "4", 3), ("040", "5", 4),
    ("085", "1", 0), ("085", "2", 1), ("085", "4", 2),
    ("896", "1", 0), ("896", "2", 1),
    ("957", "1", 0), ("957", "2", 1),
])
def test_t2_native_radio_enum_choices_render_selected_option(
    tmp_path, language, suffix, line, value, radio_index,
):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-radio-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2:{manifest['edition']}:line:{line}:0:enum"
    output = tmp_path / f"t2-radio-{language}-{line}-{value}.pdf"
    filled = fill_form(pdf, {field_id: value}, output, database, "T2", manifest["edition"], language)
    assert filled["readback"][field_id] == value
    group = f"RadioButtonGroup_{line}"
    if line in {"040", "085"}:
        parent = "Left_sub" if line == "040" else "Right_sun"
        id_sub = "ID_Sub" if language == "en" else "ID_sub"
        field_path = f"form1[0].Page1[0].{id_sub}[0].{parent}[0].{group}[0]"
    else:
        parent = "Summary_sub" if line == "896" else "Certification_sub"
        field_path = f"form1[0].Page9[0].{parent}[0].{group}[0]"
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field_path, "--expected-radio-index", str(radio_index)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert report["radio_selected_index"] == radio_index
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_manifest_free_t2_section149_boolean_vectors_render_bilingually(
    tmp_path, language, suffix,
):
    """Verify generic intake Boolean vectors render all three section 149 choices."""
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    database = tmp_path / f"t2-section149-render-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2", source_language=language,
    )
    digest = intake["sha256"]
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    options = {
        candidate["source_ref"].rsplit(".", 1)[-1]: candidate
        for candidate in description["field_candidates"]
        if ".RadioButtonGroup_085.Option" in candidate["source_ref"]
    }
    option_names = ("Option1", "Option2", "Option4")
    assert set(options) == set(option_names)
    native_name = options["Option1"]["native_pdf_field_candidates"][0]
    assert all(candidate["native_pdf_field_candidates"] == [native_name]
               and len(candidate["widget_candidates"]) == 1
               for candidate in options.values())

    for selected_index, selected_name in enumerate(option_names):
        values = {
            options[name]["candidate_id"]: ("true" if name == selected_name else "false")
            for name in option_names
        }
        output = tmp_path / f"t2-section149-{language}-{selected_name}.pdf"
        filled = fill_intake_document(pdf, database, digest, values, output)
        assert filled["status"] == "complete"
        assert {item["candidate_id"]: item["readback_value"]
                for item in filled["written"]} == values
        rendered = subprocess.run(
            [shutil.which("node") or "node", "render_check.mjs",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--field-name", native_name,
             "--expected-radio-index", str(selected_index)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "Mozilla PDF.js"
        assert report["template_sha256"] == digest
        assert report["radio_selected_index"] == selected_index
        assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("line", "value", "radio_index"), [
    ("040", "1", 0), ("040", "2", 1), ("040", "3", 2), ("040", "4", 3), ("040", "5", 4),
    ("085", "1", 0), ("085", "2", 1), ("085", "4", 2),
])
def test_t2short_native_radio_choices_render_selected_option(
    tmp_path, language, suffix, line, value, radio_index,
):
    pdf = ROOT / f"data/sources/t2short/t2short-fill-19{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2short-radio-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T2SHORT:{manifest['edition']}:line:{line}:0:enum"
    output = tmp_path / f"t2short-radio-{language}-{line}-{value}.pdf"
    filled = fill_form(
        pdf, {field_id: value}, output, database, "T2SHORT", manifest["edition"], language,
    )
    assert filled["readback"][field_id] == value
    group = f"RadioButtonGroup_{line}"
    parent = "Line_040" if line == "040" else "Line_085"
    page3 = "form1[0].Page3[0]" if language == "en" else "form1[0].Page3[0].Identification_section[0]"
    field_path = f"{page3}.{parent}[0].{group}[0]"
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field_path, "--expected-radio-index", str(radio_index)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert report["radio_selected_index"] == radio_index
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2short_schedule1_summary_values_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2short/t2short-fill-19{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2short-summary-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SHORT", language, manifest["edition"])
    fields_by_id = {field["field_id"]: field for field in contract["semantic_fields"]}
    values = {}
    expected_fields = []
    for index, line in enumerate(("296", "396", "500", "510")):
        for occurrence in (0, 1):
            field_id = f"T2SHORT:{manifest['edition']}:line:{line}:{occurrence}:decimal"
            field = fields_by_id[field_id]
            value = f"{index + occurrence + 1}.25"
            values[field_id] = value
            widget = field["widgets"][0]
            expected_fields.append({
                "field_name": field["pdf_field_name_candidate"],
                "expected_value": value,
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
            })
    output = tmp_path / f"t2short-summary-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "T2SHORT", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2short-summary-{language}-expected.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(values)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2short_page2_identity_copies_render_bilingually(tmp_path, language, suffix):
    """Verify the three repeated page-two identity values appear after fill."""
    pdf = ROOT / f"data/sources/t2short/t2short-fill-19{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2short-page2-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SHORT", language, manifest["edition"])
    fields = {
        field["field_id"].split(":field_key:", 1)[1].rsplit(":", 2)[0]: field
        for field in contract["semantic_fields"]
        if any(key in field["field_id"] for key in (
            "business_number_page2_copy", "corporation_name_page2_copy", "tax_year_end_page2_copy"
        ))
    }
    expected_values = {
        "business_number_page2_copy": "123456789RC0001",
        "corporation_name_page2_copy": "Example Widgets Ltd",
        "tax_year_end_page2_copy": "2025-12-31",
    }
    assert set(fields) == set(expected_values)
    values = {fields[key]["field_id"]: value for key, value in expected_values.items()}
    expected = [{
        "field_name": fields[key]["pdf_field_name_candidate"],
        "page_index": fields[key]["widgets"][0]["page_index"],
        "widget_index": fields[key]["widgets"][0]["widget_index"],
        "expected_value": value.replace("-", "") if key == "tax_year_end_page2_copy" else value,
    } for key, value in expected_values.items()]
    output = tmp_path / f"t2short-page2-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "T2SHORT", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_path = tmp_path / f"t2short-page2-{language}-expected.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_values)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("value", "selected_index"), [("yes", 0), ("no", 1)])
def test_t1_line26600_independent_buttons_render_selected_and_cleared(
    tmp_path, language, suffix, value, selected_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-{language}-foreign-property.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:line:26600:0:enum"
    field = next(item for item in describe_form(
        database, "5006-R", language, manifest["edition"]
    )["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t1-{language}-line26600-{value}.pdf"
    fill_form(pdf, {field_id: value}, output, database, "5006-R", manifest["edition"], language)
    for index, widget in enumerate(field["widgets"]):
        checked = index == selected_index
        result = subprocess.run(
            [shutil.which("node") or "node", "render_check.mjs",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--field-name", widget["field_name"],
             "--expected-checked", "true" if checked else "false"],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stderr
        report = json.loads(result.stdout)
        assert report["template_sha256"] == manifest["sha256"]
        assert report["checked"] is checked
        assert report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("value", "expected_checked"), [(True, "true"), (False, "false")])
@pytest.mark.parametrize("field_key", ["spouse_self_employed", "taxpayer_indian_act_exempt_income"])
def test_t1_boolean_identity_inputs_render_bilingually(
    tmp_path, language, suffix, value, expected_checked, field_key,
):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-{language}-{field_key}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:{field_key}:0:boolean"
    field = next(item for item in describe_form(
        database, "5006-R", language, manifest["edition"]
    )["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t1-{language}-{field_key}-{expected_checked}.pdf"
    filled = fill_form(pdf, {field_id: value}, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == {field_id: value}
    readback = read_form(output, database, "5006-R", manifest["edition"], language, [field_id])
    assert readback["fields"][0]["value"] is value
    assert readback["fields"][0]["raw_value"] == {
        "xfa": "1" if value else "0", "pdf": "/1" if value else "/Off",
    }
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["pdf_field_name_candidate"],
         "--expected-checked", expected_checked],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked"] is value
    assert report["appearance_status"] == "visible_checkbox_state_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize("field_key", [
    "canadian_citizenship", "authorize_elections_canada_sharing", "organ_donor_consent",
])
@pytest.mark.parametrize(("value", "selected_index"), [("yes", 0), ("no", 1)])
def test_t1_independent_yes_no_buttons_render_bilingually(
    tmp_path, language, suffix, field_key, value, selected_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-{language}-{field_key}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:{field_key}:0:enum"
    field = next(item for item in describe_form(
        database, "5006-R", language, manifest["edition"]
    )["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t1-{language}-{field_key}-{value}.pdf"
    filled = fill_form(pdf, {field_id: value}, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"] == {field_id: value}
    readback = read_form(output, database, "5006-R", manifest["edition"], language, [field_id])
    assert readback["fields"][0]["value"] == value
    expected = [
        {
            "field_name": widget["field_name"],
            "expected_checked": index == selected_index,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        for index, widget in enumerate(field["widgets"])
    ]
    expected_path = tmp_path / f"t1-{language}-{field_key}-{value}-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 2
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert [item["checked"] for item in report["fields"]] == [
        index == selected_index for index in range(2)
    ]


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_taxable_income_subtotals_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-taxable-income-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    wanted = {"B": [0, 1], "C": [0]}
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "amount_code"
        and field["printed_identifier"] in wanted
        and field["source_template_path"].startswith("form1.Page3.Tax_income_sub.Amount_")
    ]
    fields.sort(key=lambda field: (field["printed_identifier"], field["occurrence"]))
    assert [(field["printed_identifier"], field["occurrence"]) for field in fields] == [
        ("B", 0), ("B", 1), ("C", 0),
    ]
    values = {field["field_id"]: value for field, value in zip(fields, ("123.45", "22.25", "87.65"), strict=True)}
    output = tmp_path / f"t2-{language}-taxable-income-filled.pdf"
    filled = fill_form(pdf, values, output, database, "T2", manifest["edition"], language)
    assert filled["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 2,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected_path = tmp_path / f"t2-{language}-taxable-income-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 3
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_summary_output_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-summary-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    target_paths = {
        "form1.Page9.Summary_sub.Amount_784",
        "form1.Page9.Summary_sub.Amount_890",
        "form1.Page9.Summary_sub.Amount_B",
        "form1.Page9.Summary_sub.Amount_Fed_tax",
        "form1.Page9.Summary_sub.Amount_Balance",
        "form1.Page9.Summary_sub.Amount_Refund",
        "form1.Page9.Summary_sub.Amount_BO",
        "form1.Page9.Summary_sub.Field_894",
    }
    values = {
        f"T2:{manifest['edition']}:line:784:0:decimal": "12.00",
        f"T2:{manifest['edition']}:line:890:0:decimal": "100.00",
        f"T2:{manifest['edition']}:line:890:1:decimal": "101.00",
        f"T2:{manifest['edition']}:field_key:federal_tax_total:0:decimal": "42.00",
        f"T2:{manifest['edition']}:field_key:balance_result:0:decimal": "1.00",
        f"T2:{manifest['edition']}:field_key:refund_amount:0:decimal": "2.00",
        f"T2:{manifest['edition']}:field_key:balance_owing:0:decimal": "3.00",
        f"T2:{manifest['edition']}:line:894:0:identifier": "0042",
    }
    fields = {field["field_id"]: field for field in contract["semantic_fields"]}
    assert {fields[field_id]["source_template_path"] for field_id in values} == target_paths
    output = tmp_path / f"t2-{language}-summary-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": fields[field_id]["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": 8,
            "widget_index": fields[field_id]["widgets"][0]["widget_index"],
        }
        for field_id, value in values.items()
    ]
    expected.sort(key=lambda item: item["widget_index"])
    expected_path = tmp_path / f"t2-{language}-summary-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 8
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_small_business_deduction_helpers_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-small-business-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    expected_paths = {
        "form1.Page4.Small_bus_deduct_sub.Amount_ABCK",
        "form1.Page4.Small_bus_deduct_sub.Amount_C2",
        "form1.Page4.Small_bus_deduct_sub.Amount_C3",
        "form1.Page4.Small_bus_deduct_sub.Amount_E",
        "form1.Page4.Small_bus_deduct_sub.Amount_F1",
        "form1.Page4.Small_bus_deduct_sub.Amount_F2",
        "form1.Page4.Small_bus_deduct_sub.Amount_G",
        "form1.Page4.Small_bus_deduct_sub.Amount_J",
    }
    values = {
        f"T2:{manifest['edition']}:field_key:small_business_deduction_limit:0:decimal": "1.25",
        f"T2:{manifest['edition']}:line:410:1:decimal": "2.25",
        f"T2:{manifest['edition']}:line:410:2:decimal": "3.25",
        f"T2:{manifest['edition']}:amount_code:E:0:decimal": "4.25",
        f"T2:{manifest['edition']}:amount_code:F:0:decimal": "5.25",
        f"T2:{manifest['edition']}:amount_code:F:1:decimal": "0.00",
        f"T2:{manifest['edition']}:amount_code:G:0:decimal": "7.25",
        f"T2:{manifest['edition']}:amount_code:J:0:decimal": "8.25",
    }
    fields = {field["field_id"]: field for field in contract["semantic_fields"]}
    assert {fields[field_id]["source_template_path"] for field_id in values} == expected_paths
    output = tmp_path / f"t2-{language}-small-business-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": fields[field_id]["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": 3,
            "widget_index": fields[field_id]["widgets"][0]["widget_index"],
        }
        for field_id, value in values.items()
    ]
    expected.sort(key=lambda item: item["widget_index"])
    expected_path = tmp_path / f"t2-{language}-small-business-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 8
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_assigned_business_limit_rows_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-assigned-limit-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    fields = sorted(
        (field for field in contract["semantic_fields"]
         if field["printed_identifier"] == "505"),
        key=lambda field: field["occurrence"],
    )
    assert len(fields) == 4
    values = {field["field_id"]: f"{index + 1101}.50" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-assigned-limit-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 4,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected_path = tmp_path / f"t2-{language}-assigned-limit-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 4
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_all_writable_semantic_fields_render_bilingually(tmp_path, language, suffix):
    """Render the complete writable T2 return contract, not a page sample."""
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-full-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    verified_boolean_paths = set()
    for raw in contract["artifacts"][0]["fields"]:
        states = raw.get("control_states") or []
        if raw["control_type"] == "exclusiveGroup" or (
            raw["control_type"] == "checkButton"
            and len(states) > 2
            and sum(state.get("is_default") is True for state in states) == 1
            and not states[0].get("is_default")
        ):
            verified_boolean_paths.add(raw["template_path"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and (
            field["value_type"] != "boolean"
            or field["source_template_path"] in verified_boolean_paths
        )
    ]
    assert len(fields) == 317
    raw_by_path = {field["template_path"]: field for field in contract["artifacts"][0]["fields"]}
    values = {}
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "date":
            value = "2025-01-01"
        elif value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "identifier":
            value = "000123456" if field["occurrence"] == 0 else "0042"
        elif value_type == "text":
            value = f"X{index}"
        elif value_type == "enum":
            selectable = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {"mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum"}
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert selectable, field["field_id"]
            value = selectable[0]
        else:
            raise AssertionError(f"unexpected writable T2 field type {value_type!r}")
        values[field["field_id"]] = value

    output = tmp_path / f"t2-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "T2", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values

    expected = []
    for field in fields:
        value = values[field["field_id"]]
        item = {
            "field_name": field["widgets"][0]["field_name"],
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        }
        if field["value_type"] == "boolean" and len(field["widgets"]) > 1:
            group = raw_by_path[field["source_template_path"]]
            states = group.get("control_states") or []
            yes_index = next(
                (i for i, state in enumerate(states)
                 if re.search(r"\b(?:yes|oui)\b", state.get("label", ""), re.IGNORECASE)),
                None,
            )
            no_index = next(
                (i for i, state in enumerate(states)
                 if re.search(r"\b(?:no|non)\b", state.get("label", ""), re.IGNORECASE)),
                None,
            )
            assert yes_index is not None and no_index is not None, field["field_id"]
            item["expected_radio_index"] = yes_index if value else no_index
        elif field["pdf_match_status"] == "verified_checkbox_group":
            options = [
                option for option in field["options"]
                if option["mapping_status"] == "verified_repeated_checkbox_enum"
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            item["expected_radio_index"] = next(
                index for index, option in enumerate(options) if option["option_value"] == value
            )
        elif field["value_type"] == "boolean":
            item["expected_checked"] = value
        else:
            item["expected_value"] = str(value)
        expected.append(item)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2-{language}-all-writable-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 317
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule21_all_semantic_candidates_render_bilingually(tmp_path, language, suffix):
    """Independently render every mapped writable Schedule 21 candidate."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch21-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch21-full-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH21", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 247
    values = {}
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "decimal":
            value = f"{index + 1}.25"
        elif value_type == "percentage":
            value = "12.50"
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "identifier":
            value = "123456789RC0001"
        elif value_type == "text":
            value = f"S{index}"
        else:
            raise AssertionError(f"unexpected Schedule 21 type {value_type!r}")
        values[field["field_id"]] = value
    output = tmp_path / f"t2sch21-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH21", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected = [
        {
            "field_name": field["widgets"][0]["field_name"],
            # The public date value is ISO, while these XFA inputs use the
            # source PDF's compact YYYYMMDD mask.
            "expected_value": (
                values[field["field_id"]].replace("-", "")
                if field["value_type"] == "date"
                else str(values[field["field_id"]])
            ),
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch21-{language}-all-candidates-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 247
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule2_all_candidates_render_bilingually(tmp_path, language, suffix):
    """Check all amount, carryforward, and corporation fields in Schedule 2."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch2-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch2-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH2", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 114

    values = {}
    expected_fields = []
    decimal_index = 0
    for field in fields:
        value_type = field["value_type"]
        if value_type == "decimal":
            value = "0.00" if decimal_index % 2 == 0 else f"{(decimal_index + 1) * 137}.42"
            decimal_index += 1
        elif value_type == "date":
            value = "2020-12-31"
        elif value_type == "identifier":
            value = "123456789RC0001"
        elif value_type == "text":
            value = "Schedule 2 test corporation"
        else:
            raise AssertionError(f"unexpected Schedule 2 value type {value_type!r}")
        assert len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": widget["field_name"],
            "expected_value": (
                value.replace("-", "")
                if value_type == "date" and field["printed_identifier"] == "fiscal_period_end"
                else str(value)
            ),
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })

    output = tmp_path / f"t2sch2-{language}-all-candidates.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH2", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch2-{language}-all-candidates.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule20_regulation808_table_renders_bilingually(tmp_path, language, suffix):
    """Render Regulation 808 table, header, and repeated line/amount fields."""
    pdf = ROOT / f"data/sources/t2-schedules/t2sch20-fill-17{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch20-table-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH20", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["field_id"].split(":field_key:", 1)[-1].startswith("regulation808_column_")
    ]
    assert len(fields) == 99
    values = {}
    for field in fields:
        if field["value_type"] == "date":
            values[field["field_id"]] = f"2025-{field['occurrence'] + 1:02d}-15"
        else:
            values[field["field_id"]] = f"{1000 + field['occurrence']}.{field['occurrence'] + 25:02d}"
    headers = [
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] in {"corporation_name", "business_number", "fiscal_period_end"}
    ]
    assert len(headers) == 3
    header_values = {
        "corporation_name": "Example Non-Resident Corporation",
        "business_number": "123456789AB1234",
        "fiscal_period_end": "2025-12-31",
    }
    values.update({field["field_id"]: header_values[field["printed_identifier"]] for field in headers})
    repeated_fields = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule20-repeated-instance-v1"
    ]
    assert len(repeated_fields) == 23
    values.update({field["field_id"]: f"{3000 + index}.25" for index, field in enumerate(repeated_fields)})
    base_fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] in {"line", "amount_code"}
        and field["method_version"] != "t2-schedule20-repeated-instance-v1"
    ]
    assert len(base_fields) == 51
    values.update({field["field_id"]: f"{4000 + index}.75" for index, field in enumerate(base_fields)})
    render_fields = fields + headers + repeated_fields + base_fields
    output = tmp_path / f"t2sch20-table-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T2SCH20", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    expected = [
        {
            "field_name": field["widgets"][0]["field_name"],
            "expected_value": (
                values[field["field_id"]].replace("-", "")
                if field["printed_identifier"] == "fiscal_period_end"
                else values[field["field_id"]]
            ),
            "page_index": field["widgets"][0]["page_index"],
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in render_fields
    ]
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch20-table-{language}-expected.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 176
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1_all_writable_semantic_fields_render_bilingually(tmp_path, language, suffix):
    """Render the complete current writable T1 return contract, not a page sample."""
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-full-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5006-R", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and field.get("access") not in {"readOnly", "protected"}
    ]
    assert len(fields) == 256
    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        value_type = field["value_type"]
        if value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "text":
            value = "20251231" if field.get("format_picture") == "text{99999999}" else f"T{index}"
        elif value_type == "identifier":
            value = "012345678"
        elif value_type == "enum":
            selectable = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {
                    "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                }
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert selectable, field["field_id"]
            value = selectable[0]
        elif value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "month_day":
            value = "1231"
        else:
            raise AssertionError(f"unexpected writable T1 field type {value_type!r}")
        assert field["widgets"], field["field_id"]
        values[field["field_id"]] = value
        if field["value_type"] == "enum" and field["pdf_match_status"] == "verified_checkbox_group":
            options = [
                option for option in field["options"]
                if option["mapping_status"] == "verified_repeated_checkbox_enum"
                and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert len(options) == len(field["widgets"]), field["field_id"]
            widget_names = [widget["field_name"] for widget in field["widgets"]]
            normalized_widget_names = [re.sub(r"\[\d+\]", "", name) for name in widget_names]
            if len(set(normalized_widget_names)) != len(normalized_widget_names):
                selected_index = next(
                    option_index for option_index, option in enumerate(options)
                    if option["option_value"] == value
                )
                widget = min(field["widgets"], key=lambda item: (item["page_index"], item["widget_index"]))
                expected_fields.append({
                    "field_name": widget["field_name"],
                    "page_index": widget["page_index"],
                    "widget_index": widget["widget_index"],
                    "expected_selected_index": selected_index,
                })
                continue
            for option, widget in zip(options, field["widgets"], strict=True):
                expected_fields.append({
                    "field_name": widget["field_name"],
                    "page_index": widget["page_index"],
                    "widget_index": widget["widget_index"],
                    "expected_checked": option["option_value"] == value,
                })
            continue
        widget = min(field["widgets"], key=lambda item: (item["page_index"], item["widget_index"]))
        expected = {
            "field_name": widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if field["value_type"] == "boolean":
            expected["expected_checked"] = value
        else:
            expected["expected_value"] = str(value)
        expected_fields.append(expected)

    output = tmp_path / f"t1-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    assert len(expected_fields) == 260
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-{language}-all-writable-expected.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule15_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    """Check all 63 mapped writable Schedule 15 fields and both controls."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s15-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s15-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S15", language, manifest["edition"])
    fields = [field for field in contract["semantic_fields"] if field["access"] != "readOnly"]
    assert len(fields) == 63

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "boolean":
            value = field["printed_identifier"] == "68930"
        elif field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        else:
            raise AssertionError(f"unexpected Schedule 15 value type {field['value_type']!r}")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        expected["expected_checked" if field["value_type"] == "boolean" else "expected_value"] = (
            value if field["value_type"] == "boolean" else str(value)
        )
        expected_fields.append(expected)

    output = tmp_path / f"t1-s15-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S15", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s15-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule11_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    """Check all 31 mapped Schedule 11 values and its Boolean control."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s11-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s11-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S11", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and field.get("access") not in {"readOnly", "protected"}
    ]
    assert len(fields) == 31

    values = {}
    expected_fields = []
    for index, field in enumerate(fields):
        if field["value_type"] == "boolean":
            value = True
        elif field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        else:
            raise AssertionError(f"unexpected Schedule 11 value type {field['value_type']!r}")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        expected["expected_checked" if field["value_type"] == "boolean" else "expected_value"] = (
            value if field["value_type"] == "boolean" else str(value)
        )
        expected_fields.append(expected)

    output = tmp_path / f"t1-s11-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S11", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s11-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_ontario_schedule11_all_nine_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5006-s11-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-ontario-s11-{language}-renderer.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, "5006-S11", language, manifest["edition"])["semantic_fields"]
    assert len(fields) == 9
    values = {field["field_id"]: f"{index * 100 + 125}.50" for index, field in enumerate(fields)}
    expected = []
    for field in fields:
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })
    output = tmp_path / f"t1-ontario-s11-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "5006-S11", manifest["edition"], language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: item["widget_index"])
    expected_path = tmp_path / f"t1-ontario-s11-{language}-expected.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 9
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule7_all_mapped_fields_render_bilingually(tmp_path, language, suffix):
    """Check all 31 mapped Schedule 7 values, including both Boolean states."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s7-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s7-{language}-full-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S7", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 31

    values = {}
    expected_fields = []
    for field in fields:
        identifier = field["printed_identifier"]
        if field["value_type"] == "boolean":
            value = identifier == "25900"
        elif field["value_type"] == "decimal":
            value = "1234.56"
        else:
            raise AssertionError(f"unexpected Schedule 7 value type {field['value_type']!r}")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        expected["expected_checked" if field["value_type"] == "boolean" else "expected_value"] = (
            value if field["value_type"] == "boolean" else str(value)
        )
        expected_fields.append(expected)

    output = tmp_path / f"t1-s7-{language}-all-mapped.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S7", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s7-{language}-all-mapped.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule2_all_writable_fields_render_bilingually(tmp_path, language, suffix):
    """Check visible PDF.js output for all 13 writable Schedule 2 inputs."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s2-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s2-{language}-appearance.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S2", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == 13
    values = {field["field_id"]: "4321.09" for field in fields}
    expected_fields = []
    for field in fields:
        assert field["value_type"] == "decimal"
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": values[field["field_id"]],
        })

    output = tmp_path / f"t1-s2-{language}-appearance.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S2", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s2-{language}-appearance.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 13
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_general_tax_reduction_fields_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2-general-tax-reduction-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2", language, manifest["edition"])
    wanted = {"A": [0], "B": [0], "C": [0], "E": [0], "F": [0], "G": [0, 1], "H": [0], "I": [0]}
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"] in wanted
        and field["source_template_path"].startswith("form1.Page5.Gen_tax_red_sub.")
    ]
    fields.sort(key=lambda field: (field["printed_identifier"], field["occurrence"]))
    assert [(field["printed_identifier"], field["occurrence"]) for field in fields] == [
        (code, occurrence) for code, occurrences in wanted.items() for occurrence in occurrences
    ]
    values = {field["field_id"]: f"{index + 301}.75" for index, field in enumerate(fields)}
    output = tmp_path / f"t2-{language}-general-tax-reduction-render.pdf"
    assert fill_form(pdf, values, output, database, "T2", manifest["edition"], language)["readback"] == values
    expected = [
        {
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": 4,
            "widget_index": field["widgets"][0]["widget_index"],
        }
        for field in fields
    ]
    expected.sort(key=lambda item: item["widget_index"])
    expected_path = tmp_path / f"t2-{language}-general-tax-reduction-expected.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 9
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("value", "radio_index"), [("en", 0), ("fr", 1)])
def test_t1_correspondence_language_radio_renders_selected_option(
    tmp_path, language, suffix, value, radio_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t1-{language}-correspondence-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:correspondence_language:0:enum"
    field = next(item for item in describe_form(
        database, "5006-R", language, manifest["edition"]
    )["semantic_fields"] if item["field_id"] == field_id)
    output = tmp_path / f"t1-{language}-correspondence-{value}.pdf"
    filled = fill_form(pdf, {field_id: value}, output, database, "5006-R", manifest["edition"], language)
    assert filled["readback"][field_id] == value
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", field["pdf_field_name_candidate"],
         "--expected-radio-index", str(radio_index)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == radio_index
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,pdf_field",
    [
        ("en", "25e", "form1[0].Page1[0].LIine17905[0].Line17905[0].RadioButtonGroup[0]"),
        ("fr", "25f", "form1[0].Page1[0].Part1[0].Line17905[0].RadioButtonGroup[0]"),
    ],
)
@pytest.mark.parametrize("value,radio_index", [(True, "0"), (False, "1")])
def test_t1_5000_s3_line17905_yes_no_group_renders_selected_option(
    tmp_path, language, suffix, pdf_field, value, radio_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-s3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5000-S3:{manifest['edition']}:line:17905:0:boolean"
    output = tmp_path / f"5000-s3-{language}-line17905-{value}.pdf"
    fill_form(pdf, {field_id: value}, output, database, "5000-S3", manifest["edition"], language)
    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", pdf_field, "--expected-radio-index", radio_index,
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["radio_selected_index"] == int(radio_index)
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_prefix",
    [
        ("en", "25e", "form1[0].Page2[0].Part2[0].line17900[0].Line17900[0].Line179_CheckBox"),
        ("fr", "25f", "form1[0].Page2[0].Part2[0].Line17900[0].List[0].Line179_CheckBox"),
    ],
)
@pytest.mark.parametrize("selected_index", [0, 1, 2])
def test_t1_5000_s3_line17900_three_widget_choice_renders_selected_option(
    tmp_path, language, suffix, field_prefix, selected_index,
):
    """Verify the product enum writer visibly selects the requested checkbox."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-s3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    output = tmp_path / f"5000-s3-{language}-line17900-option{selected_index + 1}.pdf"
    field_id = f"5000-S3:{manifest['edition']}:line:17900:0:enum"
    filled = fill_form(pdf, {field_id: str(selected_index + 1)}, output, database,
                       "5000-S3", manifest["edition"], language)
    assert filled["readback"][field_id] == str(selected_index + 1)

    result = subprocess.run(
        [
            shutil.which("node") or "node", "render_check.mjs",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", f"{field_prefix}[0]",
            "--expected-checked-index", str(selected_index),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_indices"] == [selected_index]
    assert report["appearance_status"] == "visible_checkbox_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(
    "language,suffix,field_prefix",
    [
        ("en", "25e", "form1[0].Page2[0].Part2[0].line17900[0].Line17900[0].Line179_CheckBox"),
        ("fr", "25f", "form1[0].Page2[0].Part2[0].Line17900[0].List[0].Line179_CheckBox"),
    ],
)
def test_manifest_free_t1_s3_line17900_option3_renders_selected_widget(
    tmp_path, language, suffix, field_prefix,
):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    database = tmp_path / f"generic-t1-s3-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="5000-S3", source_language=language,
    )
    blank = read_intake_xfa_fields(pdf, database, intake["sha256"])
    option = next(field for field in blank["fields"]
                  if field["candidate_id"] == "xfa:00015")
    assert option["printed_option_identifier_candidate"] == "3"
    output = tmp_path / f"generic-t1-s3-{language}-line17900-option3.pdf"
    filled = fill_intake_document(
        pdf, database, intake["sha256"], {option["candidate_id"]: "3"}, output,
    )
    assert filled["written"][0]["readback_value"] == "3"
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", f"{field_prefix}[0]", "--expected-checked-index", "2"],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == intake["sha256"]
    assert report["checked_indices"] == [2]
    assert report["appearance_status"] == "visible_checkbox_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix", "expected_sha256", "expected_bbox"), [
    ("en", "25e", "15c0e42a494d59580da868c6e2c25e98d50caa45b5a5fd8b9816a9c7a2d0d0e4",
     [132.0, 488.5, 459.0, 500.3]),
    ("fr", "25f", "9f5432638662ef7e999681db49f94846a8682b9bf3e1206d012452dd11419afc",
     [150.0, 494.24, 459.0, 506.04]),
])
def test_manifest_free_5000r_static_cell_is_visible_in_pdfjs(
    tmp_path, monkeypatch, language, suffix, expected_sha256, expected_bbox,
):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    pdf = ROOT / f"data/sources/t1-national/5000-r-{suffix}.pdf"
    database = tmp_path / f"generic-5000r-static-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--include-static-layout"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    assert intake_result["sha256"] == expected_sha256
    description = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", intake_result["sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    document = json.loads(description.stdout)["documents"][0]
    candidate = next(
        field for page in document["static_layout"]["pages"] for field in page["candidates"]
        if field["bbox"] == expected_bbox
    )
    assert candidate["review_status"] == "review_required"
    assert candidate["value_type_guess"] == "decimal"
    request_path = tmp_path / "static-fill-request.json"
    request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": intake_result["sha256"],
        "values": {candidate["candidate_id"]: "100.00"},
    }), encoding="utf-8")
    output = tmp_path / "filled-5000r-static.pdf"
    fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(fill.stdout)
    assert fill_result["written"][0]["readback_value"] == "100.00"
    checks_path = tmp_path / "pdfjs-checks.json"
    checks_path.write_text(json.dumps([{
        "page_index": 2, "bbox": candidate["bbox"], "text": "100.00",
    }]), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output),
         "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"].startswith("pdfjs-dist/")
    assert report["pdf_sha256"] == fill_result["document"]["output_sha256"]
    assert report["pass"] is True
    assert len(report["pages"]) == 1 and len(report["pages"][0]["matches"]) == 1
    visual = subprocess.run(
        ["node", "check_static_visual.mjs", "--baseline-pdf", str(pdf),
         "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert visual.returncode == 0, visual.stderr + visual.stdout
    visual_report = json.loads(visual.stdout)
    assert visual_report["renderer"].startswith("Mozilla PDF.js ")
    assert visual_report["pdf_sha256"] == fill_result["document"]["output_sha256"]
    assert visual_report["baseline_sha256"] == intake_result["sha256"]
    assert visual_report["pass"] is True
    assert visual_report["pages"][0]["changed_pixels_inside_bbox"] > 0
    assert visual_report["pages"][0]["changed_pixels_outside_bbox"] <= max(
        8, visual_report["pages"][0]["changed_pixels"] * 0.01,
    )


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
@pytest.mark.parametrize(("option_number", "value", "radio_index"), [
    (1, "true", "0"), (1, "false", "1"),
    (2, "true", "1"), (2, "false", "0"),
])
def test_manifest_free_t1_s3_line17905_radio_options_render(
    tmp_path, language, suffix, option_number, value, radio_index,
):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    database = tmp_path / f"generic-t1-s3-radio-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="5000-S3", source_language=language,
    )
    blank = read_intake_xfa_fields(pdf, database, intake["sha256"])
    option = next(field for field in blank["fields"]
                  if field["source_ref"].endswith(
                      f"Line17905.RadioButtonGroup.Option{option_number}"
                  ))
    output = tmp_path / f"generic-t1-s3-radio-{language}-option{option_number}-{value}.pdf"
    filled = fill_intake_document(
        pdf, database, intake["sha256"], {option["candidate_id"]: value}, output,
    )
    assert filled["written"][0]["readback_value"] == value
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", option["native_pdf_field_candidates"][0],
         "--expected-radio-index", radio_index],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == intake["sha256"]
    assert report["radio_selected_index"] == int(radio_index)
    assert report["appearance_status"] == "visible_radio_group_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
@pytest.mark.parametrize("line_number", [1, 5, 10])
def test_t1_5000_s3_transaction_proceeds_renders_across_sections(
    tmp_path, language, suffix, line_number,
):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-s3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5000-S3:{manifest['edition']}:line_column:{line_number}.2:0:decimal"
    contract = describe_form(database, "5000-S3", language, manifest["edition"])
    semantic_field = next(item for item in contract["semantic_fields"] if item["field_id"] == field_id)
    field_path = semantic_field["widgets"][0]["field_name"]
    output = tmp_path / f"5000-s3-{language}-line{line_number}-proceeds.pdf"
    fill_form(pdf, {field_id: "1234.56"}, output, database,
              "5000-S3", manifest["edition"], language)
    screenshot = tmp_path / f"5000-s3-{language}-line{line_number}-proceeds.png"
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--field-name", field_path,
         "--expected", "1234.56", "--screenshot", str(screenshot)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_t1_5000_s3_all_transaction_inputs_render_bilingually(tmp_path, language, suffix):
    """Verify visible output for every taxpayer-entered property table cell."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-s3-{language}-all-transactions.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S3", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line_column"
    }
    values = {}
    expected_fields = []
    for row in range(1, 11):
        for column in range(1, 5):
            identifier = f"{row}.{column}"
            field = fields[identifier]
            value = f"202{row - 1}" if column == 1 else f"{row * 100 + column}.25"
            assert field["binding_status"] != "candidate_read_only_calculated"
            assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
            values[field["field_id"]] = value
            widget = field["widgets"][0]
            expected_fields.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })

    detail_fields = [field for field in contract["semantic_fields"]
                     if field["method_version"] == "t1-s3-transaction-detail-v1"]
    assert len(detail_fields) == 20
    for index, field in enumerate(detail_fields, start=1):
        key = field["field_id"].split(":transaction_detail:", 1)[1].rsplit(":", 1)[0]
        if key.endswith("_province"):
            value, rendered_value = "ON", "ON"
        elif field["value_type"] == "date":
            value = rendered_value = "2025-04-15"
        elif field["value_type"] == "decimal":
            value = rendered_value = f"{index * 10}.25"
        else:
            value = rendered_value = f"Detail {index}"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": rendered_value,
        })

    assert len(values) == 60
    output = tmp_path / f"5000-s3-{language}-all-transactions.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S3", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-s3-{language}-all-transactions.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_t1_5000_s3_all_writable_scalar_fields_render_bilingually(tmp_path, language, suffix):
    """Check rendered output for every writable scalar field in the full scope."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-s3-{language}-all-writable.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5000-S3", language, manifest["edition"])
    values = {}
    expected_fields = []
    for field in contract["semantic_fields"]:
        if (field.get("access") == "readOnly"
                or field["binding_status"].startswith("candidate_read_only")):
            continue
        if field["value_type"] in {"boolean", "enum", "multi_enum"}:
            continue  # Dedicated renderer tests verify checkbox and choice states.
        assert len(field["widgets"]) == 1, field["field_id"]
        kind = field["value_type"]
        if kind in {"decimal", "percentage"}:
            value = "12.34"
        elif kind == "year":
            value = "2025"
        elif kind == "date":
            value = "2025-01-15"
        elif "province" in field["pdf_field_name_candidate"].casefold():
            # Province/territory cells are two-letter codes, not free text.
            value = "ON"
        else:
            assert kind == "text", (field["field_id"], kind)
            value = "Test"
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected_fields.append({
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "expected_value": value,
        })
    assert len(values) == 93
    output = tmp_path / f"5000-s3-{language}-all-writable.pdf"
    filled = fill_form(pdf, values, output, database, "5000-S3", manifest["edition"], language)
    assert filled["readback"] == values
    expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"5000-s3-{language}-all-writable.json"
    expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected_fields)
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix", "field_prefix"), [
    ("en", "25e", "form1[0].Page2[0].Line17906[0].CheckBox"),
    ("fr", "25f", "form1[0].Page2[0].Part1[0].List[0].CheckBox1"),
])
def test_t1_5000_s3_line17906_multiselect_renders_selected_options(
    tmp_path, language, suffix, field_prefix,
):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"5000-s3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5000-S3:{manifest['edition']}:line:17906:0:multi_enum"
    output = tmp_path / f"5000-s3-{language}-line17906-multiselect.pdf"
    fill_form(pdf, {field_id: ["2", "5", "9"]}, output, database,
              "5000-S3", manifest["edition"], language)
    result = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(output),
         "--field-name", f"{field_prefix}[0]", "--expected-checked-indices", "1,4,8"],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_indices"] == [1, 4, 8]
    assert report["appearance_status"] == "visible_checkbox_selection_matched"

    generic_database = tmp_path / f"5000-s3-generic-{language}.sqlite"
    generic_intake = ingest_unclassified_pdf(
        pdf, generic_database, source_form_id="5000-S3", source_language=language,
    )
    generic_read = read_intake_xfa_fields(pdf, generic_database, generic_intake["sha256"])
    generic_options = {
        field["printed_option_identifier_candidate"]: field for field in generic_read["fields"]
        if field["candidate_id"] in {f"xfa:{index:05d}" for index in range(4, 13)}
    }
    generic_values = {}
    for option in ("2", "5", "9"):
        field = generic_options[option]
        on_state = next(state for state in field["state_options"]
                        if state.get("pdf_option_export") not in {None, "/Off"})
        generic_values[field["candidate_id"]] = on_state["value"]
    generic_output = tmp_path / f"5000-s3-{language}-generic-line17906.pdf"
    generic_fill = fill_intake_document(
        pdf, generic_database, generic_intake["sha256"], generic_values, generic_output,
    )
    assert {field["candidate_id"]: field["readback_value"]
            for field in generic_fill["written"]} == generic_values
    generic_render = subprocess.run(
        [shutil.which("node") or "node", "render_check.mjs",
         "--baseline-pdf", str(pdf), "--pdf", str(generic_output),
         "--field-name", f"{field_prefix}[0]", "--expected-checked-indices", "1,4,8"],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert generic_render.returncode == 0, generic_render.stderr
    generic_report = json.loads(generic_render.stdout)
    assert generic_report["template_sha256"] == generic_intake["sha256"]
    assert generic_report["checked_indices"] == [1, 4, 8]
    assert generic_report["appearance_status"] == "visible_checkbox_selection_matched"


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t4_box52_is_visible_in_its_consistent_english_field_path(tmp_path):
    manifest_path = ROOT / "data/sources/t4/t4-fill-25e.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / "data/sources/t4/t4-fill-25e.pdf"
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"T4:{manifest['edition']}:box:52:0:decimal"
    output = tmp_path / "t4-box52-filled.pdf"
    fill_form(pdf, {field_id: "765.43"}, output, database, "T4", manifest["edition"], "en")
    screenshot = tmp_path / "t4-box52.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--field-name", "form1[0].Page1[0].Slip1[0].Box52[0].Slip1Box52[0]",
            "--expected", "765.43", "--screenshot", str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "765.43"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_t2_date_field_uses_documented_iso_format_and_renders(tmp_path):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(PDF_PATH, manifest, database)
    output = tmp_path / "t2-date-filled.pdf"
    field_id = "T2:T2-2025-and-later-2026-05-04:line:060:0:date"
    fill_form(
        PDF_PATH,
        {field_id: "2025-01-01"},
        output,
        database,
        "T2",
        manifest["edition"],
        "en",
    )
    screenshot = tmp_path / "t2-line-060-date.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm",
            "run",
            "--silent",
            "render-check",
            "--",
            "--baseline-pdf",
            str(PDF_PATH),
            "--pdf",
            str(output),
            "--field-name",
            "form1.Page1.ID_Sub.Right_sun.FromToDates_BordersAll_Adv_EN.FromDate",
            "--expected",
            "2025-01-01",
            "--screenshot",
            str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "2025-01-01"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_french_t2_date_field_uses_its_localized_binding_and_renders(tmp_path):
    manifest_path = ROOT / "data/sources/t2/t2-fill-26f.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / "data/sources/t2/t2-fill-26f.pdf"
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    output = tmp_path / "t2-fr-date-filled.pdf"
    field_id = f"T2:{manifest['edition']}:line:060:0:date"
    fill_form(
        pdf,
        {field_id: "2025-01-01"},
        output,
        database,
        "T2",
        manifest["edition"],
        "fr",
    )
    screenshot = tmp_path / "t2-fr-ligne-060-date.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm",
            "run",
            "--silent",
            "render-check",
            "--",
            "--baseline-pdf",
            str(pdf),
            "--pdf",
            str(output),
            "--field-name",
            "form1.Page1.ID_sub.Right_sun.FromToDates_060_061.FromDate",
            "--expected",
            "2025-01-01",
            "--screenshot",
            str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "2025-01-01"
    assert report["visible"] is True
    assert report["appearance_status"] == "visible_value_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
def test_french_t1_residence_dropdown_renders_its_label(tmp_path):
    manifest_path = ROOT / "data/sources/t1-ontario/5006-r-fill-25f.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25f.pdf"
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    field_id = f"5006-R:{manifest['edition']}:field_key:province_of_residence_dec31:0:enum"
    output = tmp_path / "t1-fr-filled.pdf"
    fill_form(
        pdf,
        {field_id: "ON"},
        output,
        database,
        "5006-R",
        manifest["edition"],
        "fr",
    )
    screenshot = tmp_path / "t1-fr-residence-province.png"
    result = subprocess.run(
        [
            shutil.which("npm") or "npm",
            "run",
            "--silent",
            "render-check",
            "--",
            "--baseline-pdf",
            str(pdf),
            "--pdf",
            str(output),
            "--field-name",
            "form1.Page1.Return-pg1-f.Residence_Info.Prov_DropDown_Residence",
            "--expected",
            "ON",
            "--expected-display",
            "Ontario",
            "--screenshot",
            str(screenshot),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["baseline_display_value"] == ""
    assert report["value"] == "ON"
    assert report["display_value"] == "Ontario"
    assert report["appearance_status"] == "visible_value_and_label_matched"
    assert screenshot.is_file() and screenshot.stat().st_size > 0


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "19e"), ("fr", "19f")])
def test_t2_schedule23_all_writable_fields_and_radio_states_render_bilingually(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch23-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch23-{language}-render.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, "T2SCH23", language, manifest["edition"])["semantic_fields"]
    writable = [field for field in fields if not field["binding_status"].startswith("candidate_read_only")]
    assert len(writable) == 33

    def value_for(field, index):
        description = field["description"].lower()
        if field["value_type"] == "percentage":
            return "12.34"
        if field["value_type"] == "decimal":
            return "2" if "association code" in description or "code d'association" in description else "1234.56"
        if field["value_type"] == "text":
            if field["printed_identifier"] == "050":
                return "2025"
            if "business number" in description or "numéro d'entreprise" in description:
                return "123456789"
            return f"Corp{index}"
        if field["value_type"] == "boolean":
            return True
        raise AssertionError(f"unhandled T2SCH23 value type {field['value_type']!r}")

    scalar_values = {
        field["field_id"]: value_for(field, index)
        for index, field in enumerate(writable) if field["value_type"] != "boolean"
    }
    radio = next(field for field in writable if field["value_type"] == "boolean")
    for state, radio_index in ((True, 1), (False, 0)):
        values = {**scalar_values, radio["field_id"]: state}
        output = tmp_path / f"t2sch23-{language}-radio-{state}.pdf"
        filled = fill_form(pdf, values, output, database, "T2SCH23", manifest["edition"], language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values

        expected = []
        for field in writable:
            widget = field["widgets"][0]
            if field["value_type"] == "boolean":
                expected.append({
                    "field_name": field["pdf_field_name_candidate"],
                    "page_index": widget["page_index"],
                    "expected_radio_index": radio_index,
                })
            else:
                expected.append({
                    "field_name": field["pdf_field_name_candidate"],
                    "page_index": widget["page_index"],
                    "widget_index": widget["widget_index"],
                    "expected_value": values[field["field_id"]],
                })
        expected.sort(key=lambda item: (item["page_index"], item.get("widget_index", -1)))
        expected_path = tmp_path / f"t2sch23-{language}-radio-{state}.json"
        expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
        rendered = subprocess.run(
            [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report = json.loads(rendered.stdout)
        assert report["template_sha256"] == manifest["sha256"]
        assert report["checked_field_count"] == len(writable)
        assert report["appearance_status"] == "all_expected_values_and_states_visible"
        assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_t1_identity_slice_renders_bilingually(tmp_path, language, suffix):
    """Verify the Alberta return's mapped identity slice in independent PDF.js rendering."""
    pdf = ALBERTA_T1_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"alberta-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "5009-R", language, manifest["edition"])
    keys = {
        "current_residence_province": "AB",
        "mailing_address_province": "0" if language == "fr" else "AB",
        "province_of_residence_dec31": "AB",
        "spouse_first_name": "Taylor",
        "spouse_self_employed": True,
        "spouse_tax_identifier": "987654321",
        "taxpayer_certification_date": "2025-03-01",
        "taxpayer_city": "Edmonton",
        "taxpayer_date_of_birth": "20010203",
        "taxpayer_date_of_death": "20250301",
        "taxpayer_email": "person@example.ca",
        "taxpayer_first_name": "Avery",
        "taxpayer_last_name": "Sample",
        "taxpayer_mailing_address": "10 Test Avenue",
        "taxpayer_po_box": "P.O. Box 1",
        "taxpayer_postal_code": "T5J1N3",
        "taxpayer_rural_route": "RR 1",
        "taxpayer_tax_identifier": "012345678",
        "taxpayer_telephone": "780-555-0100",
    }
    fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
    }
    selected = [fields[key] for key in keys]
    assert len(selected) == 19
    values = {fields[key]["field_id"]: value for key, value in keys.items()}
    output = tmp_path / f"alberta-filled-{language}.pdf"
    result = fill_form(pdf, values, output, database, "5009-R", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values

    expected = []
    for key, value in keys.items():
        field = fields[key]
        widget = field["widgets"][0]
        item = {
            "field_name": field["pdf_field_name_candidate"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if field["value_type"] == "boolean":
            item["expected_checked"] = value
        else:
            item["expected_value"] = value
            if field["value_type"] == "enum":
                # PDF.js exposes the blank XFA dropdown display state as a space,
                # even though the source export value is a numeric placeholder.
                item["expected_initial_value"] = " "
        expected.append(item)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"alberta-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(selected)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_t1_all_normalized_writable_fields_render_bilingually(tmp_path, language, suffix):
    """Verify appearance for every normalized writable Alberta return field."""
    pdf = ALBERTA_T1_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"alberta-all-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(database, "5009-R", language, manifest["edition"])["semantic_fields"]
    preparer_fee = next(
        field for field in fields
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "49000"
    )
    readonly = [
        field for field in fields
        if field["binding_status"] == "candidate_read_only_calculated"
        or (field["identifier_kind"] == "line" and field["printed_identifier"] == "114")
    ]
    assert len(readonly) == 16
    writable = [field for field in fields if field not in readonly]
    assert len(writable) == 253

    values = {}
    for field in writable:
        value_type = field["value_type"]
        if value_type == "decimal":
            value = "123.45"
        elif value_type == "percentage":
            value = "12.34"
        elif value_type == "text":
            text_values = {
                "spouse_first_name": "Taylor",
                "taxpayer_city": "Edmonton",
                "taxpayer_date_of_birth": "20010203",
                "taxpayer_date_of_death": "20250301",
                "taxpayer_email": "a@example.ca",
                "taxpayer_first_name": "Avery",
                "taxpayer_last_name": "Sample",
                "taxpayer_mailing_address": "10 Test Avenue",
                "taxpayer_po_box": "P.O. Box 1",
                "taxpayer_postal_code": "T5J1N3",
                "taxpayer_rural_route": "RR 1",
                "taxpayer_telephone": "780-555-0100",
                "13000": "Other income",
                "23200": "Other deduction",
                "25600": "Other deduction",
                "48900": "AB123",
            }
            value = text_values.get(field["printed_identifier"], "Example")
        elif value_type == "identifier":
            value = "012345678"
        elif value_type == "date":
            value = "2025-03-01"
        elif value_type == "month_day":
            value = {
                "taxpayer_marital_status_change_date": "0615",
                "taxpayer_canada_residency_entry_date": "0102",
                "taxpayer_canada_residency_departure_date": "1201",
            }[field["printed_identifier"]]
        elif value_type == "boolean":
            value = True
        elif value_type == "enum":
            if field["printed_identifier"] == "correspondence_language":
                value = "en" if language == "en" else "fr"
                values[field["field_id"]] = value
                continue
            choices = [
                option["option_value"] for option in field["options"]
                if not option["is_placeholder"] and not option["is_separator"]
            ]
            assert choices, field["field_id"]
            value = choices[0]
        else:
            raise AssertionError(f"unexpected 5009-R value type {value_type!r}")
        values[field["field_id"]] = value
    assert values[preparer_fee["field_id"]] == "yes"

    output = tmp_path / f"alberta-all-filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "5009-R", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values

    expected = []
    for field in writable:
        widget = field["widgets"][0]
        value = values[field["field_id"]]
        item = {
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        if field["value_type"] == "enum" and len(field["widgets"]) > 1:
            item["field_names"] = [
                control["field_name"]
                for control in sorted(field["widgets"], key=lambda control: control["widget_index"])
            ]
            item["expected_selected_index"] = next(
                option["option_index"] for option in field["options"]
                if option["option_value"] == value
            )
        elif field["value_type"] == "boolean":
            item["field_name"] = field["pdf_field_name_candidate"]
            item["expected_checked"] = value
        else:
            item["field_name"] = field["pdf_field_name_candidate"]
            item["expected_value"] = value
            if field["value_type"] == "enum":
                item["expected_initial_value"] = " "
        expected.append(item)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"alberta-all-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 253
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])

    fee_no_output = tmp_path / f"alberta-fee-no-filled-{language}.pdf"
    fee_no_fill = fill_form(
        pdf, {preparer_fee["field_id"]: "no"}, fee_no_output,
        database, "5009-R", manifest["edition"], language,
    )
    assert fee_no_fill["readback"] == {preparer_fee["field_id"]: "no"}
    fee_widgets = sorted(preparer_fee["widgets"], key=lambda widget: widget["widget_index"])
    fee_no_expected = [{
        "page_index": fee_widgets[0]["page_index"],
        "widget_index": fee_widgets[0]["widget_index"],
        "field_names": [widget["field_name"] for widget in fee_widgets],
        "expected_selected_index": next(
            option["option_index"] for option in preparer_fee["options"]
            if option["option_value"] == "no"
        ),
    }]
    fee_no_expected_path = tmp_path / f"alberta-fee-no-expected-{language}.json"
    fee_no_expected_path.write_text(json.dumps(fee_no_expected), encoding="utf-8")
    fee_no_rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(fee_no_output),
         "--fields-json", str(fee_no_expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert fee_no_rendered.returncode == 0, fee_no_rendered.stderr
    fee_no_report = json.loads(fee_no_rendered.stdout)
    assert fee_no_report["checked_field_count"] == 1
    assert fee_no_report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in fee_no_report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_alberta_on428_all_mapped_amounts_render_bilingually(tmp_path, language):
    """Check all mapped 5009-C amount appearances independently with PDF.js."""
    pdf = ALBERTA_ON428_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"alberta-on428-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(
        database, "5009-C", language, manifest["edition"],
    )["semantic_fields"]
    assert len(fields) == 113
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 22 and len(writable) == 91
    assert all(field["value_type"] in {"decimal", "percentage"} for field in writable)

    values = {
        field["field_id"]: ("12.34" if field["value_type"] == "percentage" else "123.45")
        for field in writable
    }
    output = tmp_path / f"alberta-on428-filled-{language}.pdf"
    filled = fill_form(
        pdf, values, output, database, "5009-C", manifest["edition"], language,
    )
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values

    expected = [{
        "page_index": field["widgets"][0]["page_index"],
        "widget_index": field["widgets"][0]["widget_index"],
        "field_name": field["pdf_field_name_candidate"],
        "expected_value": values[field["field_id"]],
    } for field in writable]
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"alberta-on428-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 91
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_alberta_worksheet_scoped_slices_render_bilingually(tmp_path, language):
    """Check every mapped 5009-D writable field in PDF.js."""
    pdf = ALBERTA_WORKSHEET_FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"alberta-worksheet-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(
        database, "5009-D", language, manifest["edition"],
    )["semantic_fields"]
    assert len(fields) == 109
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(writable) == 82
    values = {field["field_id"]: "123.45" for field in writable}
    output = tmp_path / f"alberta-worksheet-filled-{language}.pdf"
    filled = fill_form(
        pdf, values, output, database, "5009-D", manifest["edition"], language,
    )
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values

    expected = [{
        "page_index": field["widgets"][0]["page_index"],
        "widget_index": field["widgets"][0]["widget_index"],
        "field_name": field["pdf_field_name_candidate"],
        "expected_value": values[field["field_id"]],
    } for field in writable]
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"alberta-worksheet-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == 82
    assert report["appearance_status"] == "all_expected_values_visible"
    assert all(item["visible"] for item in report["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ("en", "fr"))
def test_t3sum_integer_count_is_visible_in_pdfjs(tmp_path, language):
    """The generic integer writer renders T3SUM box 10 in both languages."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t3sum/source.json").read_text(encoding="utf-8")
    )
    item = source["languages"][language]
    pdf = ROOT / item["pdf_path"]
    digest = item["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t3sum-pdfjs-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T3SUM", source_title=item["title"],
        source_landing_url=item["landing_url"], source_language=language,
    )
    assert intake["sha256"] == digest
    description = json.loads(subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)["documents"][0]
    count = next(field for field in description["field_candidates"]
                 if field["printed_identifier"] == "10"
                 and field["identifier_kind"] == "box")
    assert count["value_type_candidate"] == "integer"
    values = {count["candidate_id"]: "3"}
    output = tmp_path / f"t3sum-pdfjs-filled-{language}.pdf"
    filled = fill_intake_document(pdf, database, digest, values, output)
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values

    expected = [{
        "field_name": count["native_pdf_field_candidates"][0],
        "page_index": count["widget_candidates"][0]["page_index"],
        "expected_value": "3",
    }]
    expected_path = tmp_path / f"t3sum-pdfjs-expected-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == digest
    assert report["checked_field_count"] == 1
    assert report["appearance_status"] == "all_expected_values_visible"
    assert report["fields"][0]["visible"]


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language,suffix", [("en", "26e"), ("fr", "26f")])
def test_t5sum_shared_checkbox_enums_and_contact_name_render_bilingually(
    tmp_path, language, suffix,
):
    """Verify shared-dataset choices update their distinct native checkbox widgets."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t5sum/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t5sum/{language}/t5sum-fill-{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t5sum-choice-render-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {
        "T5SUM:T5SUM-2026:line:41:0:text": "Mina Example",
        "T5SUM:T5SUM-2026:field_key:additional_t5_summary:0:boolean": True,
        "T5SUM:T5SUM-2026:field_key:previous_t5_information_return_filed:0:enum": "1",
        "T5SUM:T5SUM-2026:field_key:correspondence_language:0:enum": "2",
    }
    output = tmp_path / f"t5sum-choice-render-filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T5SUM", "T5SUM-2026", language)
    assert filled["readback"] == values
    expected = [{
        "field_name": "form1[0].Page1[0].ContactPerson[0].Line41[0].Line41[0]",
        "page_index": 0,
        "expected_value": "Mina Example",
    }, {
        "field_name": "form1[0].Page1[0].Additional[0].Additional_CheckBox[0]",
        "page_index": 0,
        "expected_checked": True,
    }]
    for group in manifest["xfa_repeated_checkbox_group_mappings"]:
        selected = values[
            f"T5SUM:T5SUM-2026:field_key:{group['semantic_key']}:0:enum"
        ]
        expected.append({
            "field_names": [option["pdf_field_path"] for option in group["options"]],
            "page_index": 0,
            "expected_selected_index": next(
                index for index, option in enumerate(group["options"])
                if option["option_value"] == selected
            ),
        })
    fields_path = tmp_path / f"t5sum-choice-render-expected-{language}.json"
    fields_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    rendered = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(pdf), "--pdf", str(output), "--fields-json", str(fields_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == localized["pdf_sha256"]
    assert report["checked_field_count"] == 4
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])
