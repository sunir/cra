"""The multiple-jurisdiction form is catalogued even though CRA publishes only print PDFs."""

import json
import hashlib
import os
import shutil
import sqlite3
from pathlib import Path
import subprocess
import sys

import pytest
import pymupdf
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.pdf_geometry import PdfiumBackend, Rect, read_pdf_geometry
from cra_forms.package_runtime import fill_package
from cra_forms.static_layout import (
    extract_t2203_nl428_first_page_candidates,
    extract_t2203_nl428_first_page_rules,
    extract_t2203_nl428_tax_table_candidates,
    extract_t2203_nl428_tax_table_rules,
    extract_t2203_nl428_second_page_candidates,
    extract_t2203_nl428_second_page_rules,
    extract_t2203_nl428_third_page_candidates,
    extract_t2203_nl428_third_page_rules,
    extract_t2203_nls2mj_candidates,
    extract_t2203_nls2mj_rules,
    extract_t2203_nls11mj_candidates,
    extract_t2203_nls11mj_rules,
    extract_t2203_nl428_worksheet_page19_candidates,
    extract_t2203_nl428_worksheet_page19_rules,
    extract_t2203_territorial_table_candidates,
    extract_t2203_territorial_optional_rows,
    extract_t2203_nl428_caregiver_candidates,
    extract_t2203_nl428_caregiver_rules,
    extract_t2203_nl428_disability_self_candidates,
    extract_t2203_nl428_disability_self_rules,
    extract_t2203_nl428_disability_transfer_candidates,
    extract_t2203_nl428_disability_transfer_rules,
    extract_t2203_nl428_medical_candidates,
    extract_t2203_nl428_medical_rules,
    extract_t2203_nl428_dividend_candidates,
    extract_t2203_nl428_dividend_rules,
    extract_t2203_nl428_political_candidates,
    extract_t2203_nl428_political_rules,
    extract_t2203_bc428mj_donations_candidates,
    extract_t2203_bc428mj_donations_rules,
    extract_t2203_bc428mj_page83_political_candidates,
    extract_t2203_bc428mj_page83_political_rules,
    extract_t2203_pe428_tax_table_candidates,
    extract_t2203_pe428_tax_table_rules,
    extract_t2203_ns428_tax_table_candidates,
    extract_t2203_ns428_tax_table_rules,
    extract_t2203_on428_tax_table_candidates,
    extract_t2203_on428_tax_table_rules,
    extract_t2203_on428_line23_destination_candidate,
    extract_t2203_on428_page47_candidates,
    extract_t2203_on428_page47_rules,
    extract_t2203_on428_page48_candidates,
    extract_t2203_on428_page48_rules,
    extract_t2203_on428_a_mj_page49_candidates,
    extract_t2203_on428_a_mj_page49_rules,
    extract_t2203_on428_a_mj_page50_candidates,
    extract_t2203_on428_a_mj_page50_rules,
    extract_t2203_on_s2_mj_page51_candidates,
    extract_t2203_on_s2_mj_page51_rules,
    extract_t2203_on428mj_worksheet_page52_candidates,
    extract_t2203_on428mj_minimum_tax_candidates,
    extract_t2203_on428mj_minimum_tax_rules,
    extract_t2203_on428mj_health_premium_candidates,
    extract_t2203_on428mj_health_premium_rules,
    extract_t2203_mb428mj_tax_table_candidates,
    extract_t2203_mb428mj_tax_table_rules,
    extract_t2203_sk428mj_tax_table_candidates,
    extract_t2203_sk428mj_tax_table_rules,
    extract_t2203_yt428mj_tax_table_candidates,
    extract_t2203_yt428mj_tax_table_rules,
    extract_t2203_yt428mj_page90_candidates,
    extract_t2203_yt428mj_page90_rules,
    extract_t2203_yts2mj_candidates,
    extract_t2203_yts2mj_rules,
    extract_t2203_yts11mj_page92_candidates,
    extract_t2203_yts11mj_page92_rules,
    extract_t2203_yt428mj_page93_medical_candidates,
    extract_t2203_yt428mj_page93_medical_rules,
    extract_t2203_nt428mj_page94_political_candidates,
    extract_t2203_nt428mj_page94_political_rules,
    extract_t2203_nts2mj_page95_candidates,
    extract_t2203_nts2mj_page95_rules,
    extract_t2203_nts11mj_page96_candidates,
    extract_t2203_nts11mj_page96_rules,
    extract_t2203_nt428mj_page97_candidates,
    extract_t2203_nt428mj_page97_rules,
    extract_t2203_nt428mj_page98_candidates,
    extract_t2203_nt428mj_page98_rules,
    extract_t2203_nt428mj_page94_dividend_candidate,
    extract_t2203_nt428mj_page99_candidates,
    extract_t2203_nt428mj_page99_rules,
    extract_t2203_nu428mj_page100_candidates,
    extract_t2203_nu428mj_page100_rules,
    extract_t2203_nu428mj_page100_dividend_candidate,
    extract_t2203_nu428mj_page106_candidates,
    extract_t2203_nu428mj_page106_rules,
    extract_t2203_nus2mj_page101_candidates,
    extract_t2203_nus2mj_page101_rules,
    extract_t2203_nus11mj_page102_candidates,
    extract_t2203_nus11mj_page102_rules,
    extract_t2203_nus11mj_page103_candidates,
    extract_t2203_nus11mj_page103_rules,
    extract_t2203_territorial_table_candidates,
    extract_t2203_territorial_optional_rows,
    extract_t2203_sk428mj_tax_payable_candidates,
    extract_t2203_sk428mj_tax_payable_rules,
    extract_t2203_sk428mj_dependent_children_candidates,
    extract_t2203_sk428mj_dependent_children_rules,
    extract_t2203_sks2mj_page68_candidates,
    extract_t2203_sks2mj_page68_rules,
    extract_t2203_sks11mj_page69_candidates,
    extract_t2203_sks11mj_page69_rules,
    extract_t2203_sks12mj_page70_candidates,
    extract_t2203_sks12mj_page70_rules,
    extract_t2203_sk428mj_page71_candidates,
    extract_t2203_sk428mj_page71_rules,
    extract_t2203_sk428mj_page72_candidates,
    extract_t2203_sk428mj_page72_rules,
    extract_t2203_sk428mj_page66_dividend_destination,
    extract_t2203_sk428mj_page73_candidates,
    extract_t2203_sk428mj_page73_rules,
    extract_t2203_ab428mj_page74_candidates,
    extract_t2203_ab428mj_page74_rules,
    extract_t2203_ab428mj_prior_page_candidates,
    extract_t2203_ab428mj_page75_candidates,
    extract_t2203_ab428mj_page75_rules,
    extract_t2203_abs2mj_page76_candidates,
    extract_t2203_abs2mj_page76_rules,
    extract_t2203_abs11mj_page77_candidates,
    extract_t2203_abs11mj_page77_rules,
    extract_t2203_ab428mj_page78_candidates,
    extract_t2203_ab428mj_page78_rules,
    extract_t2203_ab428mj_page79_candidates,
    extract_t2203_ab428mj_page79_rules,
    extract_t2203_ab428mj_page80_medical_candidates,
    extract_t2203_ab428mj_page80_medical_rules,
    extract_t2203_ab428mj_page81_supplemental_candidates,
    extract_t2203_ab428mj_page81_supplemental_rules,
    extract_t2203_bc428mj_page82_tax_candidates,
    extract_t2203_bc428mj_page82_tax_rules,
    extract_t2203_bc428mj_page83_candidates,
    extract_t2203_bc428mj_page83_rules,
    extract_t2203_bc428mj_page83_tax_reduction_candidates,
    extract_t2203_bc428mj_page83_tax_reduction_rules,
    extract_t2203_bcs2mj_page84_candidates,
    extract_t2203_bcs2mj_page84_rules,
    extract_t2203_bcs11mj_page85_candidates,
    extract_t2203_bcs11mj_page85_rules,
    extract_t2203_bc428mj_page86_candidates,
    extract_t2203_bc428mj_page86_rules,
    extract_t2203_western_additional_inputs,
    extract_t2203_western_table_candidates,
    extract_t2203_western_subtotals,
    extract_t2203_mb428mj_adjustment_candidates,
    extract_t2203_mb428mj_adjustment_rules,
    extract_t2203_mb428mj_tax_payable_candidates,
    extract_t2203_mb428mj_tax_payable_rules,
    extract_t2203_mb428amj_family_benefit_candidates,
    extract_t2203_mb428amj_family_benefit_rules,
    extract_t2203_mb428amj_dependent_children_candidates,
    extract_t2203_mb428amj_dependent_children_rules,
    extract_t2203_mbs2mj_page60_candidates,
    extract_t2203_mbs2mj_page60_rules,
    extract_t2203_mbs11mj_page61_candidates,
    extract_t2203_mbs11mj_page61_rules,
    extract_t2203_mb428mj_page62_candidates,
    extract_t2203_mb428mj_page62_rules,
    extract_t2203_mb428mj_page63_candidates,
    extract_t2203_mb428mj_page63_rules,
    extract_t2203_central_58040_candidate,
    extract_t2203_central_58185_candidate,
    extract_t2203_central_table_candidates,
    extract_t2203_western_special_rows,
    extract_t2203_nb428_tax_table_candidates,
    extract_t2203_nb428_tax_table_rules,
    extract_t2203_nb428_family_income_candidates,
    extract_t2203_nb428_family_income_rules,
    extract_t2203_nb428_low_income_candidates,
    extract_t2203_nb428_low_income_rules,
    extract_t2203_nb428_tax_payable_candidates,
    extract_t2203_nb428_tax_payable_rules,
    extract_t2203_ns428_family_income_candidates,
    extract_t2203_ns428_family_income_rules,
    extract_t2203_ns428_adjustment_candidates,
    extract_t2203_ns428_adjustment_rules,
    extract_t2203_ns428_low_income_candidates,
    extract_t2203_ns428_low_income_rules,
    extract_t2203_ns428_page32_candidates,
    extract_t2203_ns428mj_dividend_destination_candidate,
    extract_t2203_ns428_page32_rules,
    extract_t2203_nss2mj_page33_candidates,
    extract_t2203_nss11mj_page34_candidates,
    extract_t2203_ns428mj_page35_candidates,
    extract_t2203_nss2mj_page33_rules,
    extract_t2203_part3_candidates,
    extract_t2203_pe428_family_income_candidates,
    extract_t2203_pe428_family_income_rules,
    extract_t2203_pe428_adjustments_candidates,
    extract_t2203_pe428_adjustments_rules,
    extract_t2203_pe428_young_children_candidates,
    extract_t2203_pe428_young_children_rules,
    extract_t2203_pe428_low_income_candidates,
    extract_t2203_pe428_low_income_rules,
    extract_t2203_pes2mj_candidates,
    extract_t2203_pes2mj_rules,
    extract_t2203_pes11mj_candidates,
    extract_t2203_pes11mj_rules,
    extract_t2203_central_s11mj_subtotals,
    extract_t2203_central_table_candidates,
    extract_t2203_central_58600_candidates,
    extract_t2203_central_58200_candidates,
    extract_t2203_central_58400_candidates,
    extract_t2203_nbs11mj_page42_candidates,
    extract_t2203_nbs11mj_page42_rules,
    extract_t2203_nb428mj_page43_candidates,
    extract_t2203_nb428mj_page43_rules,
    extract_t2203_nbs2mj_page41_candidates,
    extract_t2203_nbs2mj_page41_rules,
    extract_t2203_part3_candidates,
    extract_t2203_month_count_candidate,
    extract_t2203_part3_exception_candidates,
    infer_adjacent_underlined_region,
)
from cra_forms.static_discovery import review_static_field_candidates
from cra_forms.static_runtime import (
    fill_static_form as _fill_static_form,
    read_static_form,
    resolve_static_identity,
)


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-t2203"


def _digit_sequence_pattern(value: str) -> str:
    """Match exact numeric digits across backend word-token boundaries."""
    return r"\s*".join(value)


def _review_static_candidates(pdf: Path, database: Path, field_ids: list[str]) -> None:
    """Exercise the explicit approval gate before static fields become writable."""
    source_sha256 = hashlib.sha256(pdf.read_bytes()).hexdigest()
    with sqlite3.connect(database) as db:
        statuses = dict(db.execute(
            "SELECT field_id,status FROM static_field_candidates "
            "WHERE sha256=? AND field_id IN ({})".format(",".join("?" for _ in field_ids)),
            (source_sha256, *field_ids),
        )) if field_ids else {}
    assert set(statuses) == set(field_ids)
    field_ids = [field_id for field_id in field_ids
                 if statuses[field_id] == "geometry_candidate_review_required"]
    if not field_ids:
        return
    args = [
        sys.executable, "-m", "cra_forms", "review-static-candidates",
        "--source-sha256", source_sha256,
        "--reviewer", "T2203 geometry regression reviewer",
        "--rationale", "Reviewed localized label, printed identifier, and page bounding box.",
        "--database", str(database),
    ]
    for field_id in field_ids:
        args.extend(("--field-id", field_id))
    completed = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["review_status"] == "reviewed_static_mapping"
    assert result["reviewed_count"] == len(field_ids)


def fill_static_form(
    template_path, values, output_path, database_path, form_id, edition_id, language,
):
    """Explicitly review this test's selected T2203 cells before exercising fill."""
    if form_id == "T2203":
        source_sha256 = hashlib.sha256(Path(template_path).read_bytes()).hexdigest()
        requested_ids = list(values)
        with sqlite3.connect(database_path) as db:
            statuses = dict(db.execute(
                "SELECT field_id,status FROM static_field_candidates "
                "WHERE sha256=? AND field_id IN ({})".format(
                    ",".join("?" for _ in requested_ids)
                ),
                (source_sha256, *requested_ids),
            )) if requested_ids else {}
        unreviewed_ids = [field_id for field_id in requested_ids
                          if statuses.get(field_id) == "geometry_candidate_review_required"]
        if unreviewed_ids:
            review_static_field_candidates(
                database_path, source_sha256, unreviewed_ids,
                reviewer="T2203 test reviewer",
                rationale=("Verified the localized field label, printed identifier, "
                           "and exact page geometry for this roundtrip."),
            )
    return _fill_static_form(
        template_path, values, output_path, database_path, form_id, edition_id, language,
    )


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nbs2mj_page41_bilingual_geometry_rules_and_part3_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nbs2mj_page41_candidates(data, manifest["edition"], language)
    part3 = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nbs2mj_page41_rules(manifest["edition"], language, fields, part3)
    assert len(fields) == 15 and len(rules) == 17
    assert all(f["page_index"] == 40 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] is not None for f in fields)
    assert all(r["logic_status"] == "written_only" for r in rules)
    by_line = {}
    for f in fields:
        by_line.setdefault(f["printed_identifier"], {})[f["occurrence"]] = f["field_id"]
    assert by_line["6"] == {
        0: f"T2203:{manifest['edition']}:nbs2mj:line:6:0:decimal",
        1: f"T2203:{manifest['edition']}:nbs2mj:line:6:1:decimal",
    }
    rate_rule = next(r for r in rules if r["rule_id"].endswith("line6-divide-by-rate"))
    assert rate_rule["input_field_ids"] == [by_line["6"][0]]
    assert rate_rule["output_field_ids"] == [by_line["6"][1]]
    assert rate_rule["evidence"]["fixed_constants"] == (["9.4%"] if language == "en" else ["9,4 %"])
    transfer = next(r for r in rules if r["rule_id"].endswith("line12-part3-transfer"))
    assert transfer["input_field_ids"] == [by_line["12"][0]]
    assert transfer["output_field_ids"] == [f"T2203:{manifest['edition']}:line_column:58640.7:0:decimal"]
    assert any(f["field_id"] == transfer["output_field_ids"][0] for f in part3)
    (page,) = read_pdf_geometry(data, page_indices=(40,))
    for field in fields:
        box_text = " ".join(page.text_in_rect(Rect(*field["bbox"])).split())
        assert box_text not in {"+", "=", "−", "–"}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nbs11mj_page42_claims_and_three_destination_transfers(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nbs11mj_page42_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    subtotals, subtotal_rules = extract_t2203_central_s11mj_subtotals(
        data, manifest["edition"], language, central, page_index=6,
    )
    central_58600 = extract_t2203_central_58600_candidates(data, manifest["edition"], language)
    s2 = extract_t2203_nbs2mj_page41_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nbs11mj_page42_rules(
        manifest["edition"], language, fields, [*central, *subtotals, *central_58600, *s2],
    )
    assert len(fields) == 15 and len(rules) == 19
    assert len(central) == 39 and len(subtotals) == len(subtotal_rules) == 3
    assert len(central_58600) == 2
    assert {f["evidence"]["jurisdiction_code"]: f["evidence"]["printed_box_number"]
            for f in central_58600} == {"NB": "59350", "MB": "56900"}
    assert all(f["page_index"] == 41 and f["value_type"] == "decimal" for f in fields)
    assert all(r["logic_status"] == "written_only" for r in [*rules, *subtotal_rules])
    by_line = {}
    for f in fields:
        by_line.setdefault(f["printed_identifier"], {})[f["occurrence"]] = f["field_id"]
    assert len(by_line["4"]) == 2
    assert (next(r for r in rules if r["rule_id"].endswith("line11-current-year-cap"))["evidence"]["fixed_constants"]
            == (["$5,000 maximum"] if language == "en" else ["5 000 $ maximum"]))
    line5 = next(r for r in rules if r["rule_id"].endswith("line5-part3-subtotal"))
    assert line5["input_field_ids"] == [f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.7:0:decimal"]
    transfer10 = next(r for r in rules if r["rule_id"].endswith("line10-part3-58560-transfer"))
    assert transfer10["output_field_ids"] == [f"T2203:{manifest['edition']}:line_column:58560.7:0:decimal"]
    transfer14 = next(r for r in rules if r["rule_id"].endswith("line14-part3-58600-transfer"))
    assert transfer14["output_field_ids"] == [f"T2203:{manifest['edition']}:line_column:58600.7:0:decimal"]
    transfer14s2 = next(r for r in rules if r["rule_id"].endswith("line14-spouse-schedule-transfer"))
    assert transfer14s2["output_field_ids"] == [f"T2203:{manifest['edition']}:nbs2mj:line:4:0:decimal"]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page43_age_dependants_and_infirm_dependants(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nb428mj_page43_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    infirm_destinations = extract_t2203_central_58200_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nb428mj_page43_rules(
        manifest["edition"], language, fields, [*central, *infirm_destinations],
    )
    assert len(fields) == 21 and len(rules) == 25 and len(infirm_destinations) == 2
    assert {field["evidence"]["worksheet_group"] for field in fields} == {
        "age", "spouse", "eligible", "infirm1", "infirm2", "infirm3", "infirm-total",
    }
    assert all(field["page_index"] == 42 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    target_ids = {field["field_id"] for field in [*central, *infirm_destinations]}
    transfers = [rule for rule in rules if rule["rule_id"].endswith("part3-transfer")]
    assert len(transfers) == 4
    assert all(rule["output_field_ids"][0] in target_ids for rule in transfers)
    assert {field["evidence"]["jurisdiction_code"] for field in infirm_destinations} == {"NB", "MB"}
    (page42,) = read_pdf_geometry(data, page_indices=(42,))
    for field in fields:
        contents = " ".join(page42.text_in_rect(Rect(*field["bbox"])).split())
        assert contents not in {"+", "=", "−", "–"}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page43_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nb428mj_page43_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    assert len(extracted) == 21
    database = tmp_path / f"t2203-nb428-page43-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nb428mj-page43-v1"]
    rules = [rule for rule in contract["rules"] if ":nb428mj-page43:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 25
    assert {field["evidence"]["worksheet_group"] for field in fields} == {
        "age", "spouse", "eligible", "infirm1", "infirm2", "infirm3", "infirm-total",
    }
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nb428-page43-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page44_caregiver_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nl428_caregiver_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="NB",
    )
    assert len(extracted) == 13
    database = tmp_path / f"t2203-nb-caregiver-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nb428mj-caregiver-v1"]
    rules = [rule for rule in contract["rules"] if ":nb428mj-caregiver:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 14
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nb-caregiver-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page44_disability_self_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nl428_disability_self_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="NB",
    )
    assert len(extracted) == 4
    database = tmp_path / f"t2203-nb-disability-self-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nb428mj-disability-self-v1"]
    rules = [rule for rule in contract["rules"] if ":nb428mj-disability-self:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 5
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nb-disability-self-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page44_disability_transfer_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nl428_disability_transfer_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="NB",
    )
    assert len(extracted) == 9
    database = tmp_path / f"t2203-nb-disability-transfer-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nb428mj-disability-transfer-v1"]
    rules = [rule for rule in contract["rules"] if ":nb428mj-disability-transfer:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 10
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nb-disability-transfer-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page44_caregiver_and_disability_worksheets(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    edition = manifest["edition"]
    caregiver = extract_t2203_nl428_caregiver_candidates(data, edition, language, jurisdiction="NB")
    disability_self = extract_t2203_nl428_disability_self_candidates(
        data, edition, language, jurisdiction="NB",
    )
    disability_transfer = extract_t2203_nl428_disability_transfer_candidates(
        data, edition, language, jurisdiction="NB",
    )
    central = [*extract_t2203_part3_candidates(data, edition, language),
               *extract_t2203_central_table_candidates(data, edition, language),
               *extract_t2203_central_58400_candidates(data, edition, language)]
    caregiver_rules = extract_t2203_nl428_caregiver_rules(
        edition, language, caregiver, jurisdiction="NB", related_candidates=central,
    )
    self_rules = extract_t2203_nl428_disability_self_rules(
        edition, language, disability_self, jurisdiction="NB", related_candidates=central,
    )
    transfer_rules = extract_t2203_nl428_disability_transfer_rules(
        edition, language, disability_transfer, jurisdiction="NB", related_candidates=central,
    )
    assert (len(caregiver), len(disability_self), len(disability_transfer)) == (13, 4, 9)
    assert (len(caregiver_rules), len(self_rules), len(transfer_rules)) == (14, 5, 10)
    all_fields = [*caregiver, *disability_self, *disability_transfer]
    assert all(field["page_index"] == 43 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in all_fields)
    assert all(rule["logic_status"] == "written_only"
               for rule in [*caregiver_rules, *self_rules, *transfer_rules])
    central_ids = {field["field_id"] for field in central}
    for rules in (caregiver_rules, self_rules, transfer_rules):
        transfer = next(rule for rule in rules if ":transfer" in rule["rule_id"])
        assert len(transfer["output_field_ids"]) == 1
        assert transfer["output_field_ids"][0] in central_ids
        assert transfer["source_page_index"] == 43
    caregiver_max = next(rule for rule in caregiver_rules if rule["rule_id"].endswith(":allowable:3"))
    assert caregiver_max["evidence"]["fixed_constants"] == ["$25,781 base amount", "$5,839 maximum per dependant"]
    cap = "$15,849" if language == "en" else "15 849 $"
    assert any(cap in (rule["condition_text"] or "") for rule in [*self_rules, *transfer_rules])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page45_medical_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nl428_medical_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="NB",
    )
    assert len(extracted) == 13
    database = tmp_path / f"t2203-nb-medical-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nb428mj-medical-page45-v1"]
    rules = [rule for rule in contract["rules"] if ":nb428mj-medical:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 15
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nb-medical-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page45_medical_worksheet_and_part3_destinations(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    edition = manifest["edition"]
    fields = extract_t2203_nl428_medical_candidates(data, edition, language, jurisdiction="NB")
    central = extract_t2203_central_table_candidates(data, edition, language)
    rules = extract_t2203_nl428_medical_rules(
        edition, language, fields, central, jurisdiction="NB",
    )
    assert len(fields) == 13
    assert len(rules) == 15
    assert all(field["page_index"] == 44 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert {field["printed_identifier"] for field in fields} == {"1", "2", "3", "4"}
    destinations = [field for field in central if field["field_id"].split(":line_column:")[-1].startswith(("ME.", "58729."))]
    assert len(destinations) == 6
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 44
               for rule in rules)
    assert any(rule["evidence"]["fixed_constants"] == (["$2,798", "3%"] if language == "en"
                                                        else ["2 798 $", "3 %"])
               for rule in rules)
    transfers = [rule for rule in rules if rule["rule_id"].endswith((":me_out:3", ":dep_out:14"))]
    assert len(transfers) == 2
    destination_ids = {field["field_id"] for field in destinations}
    assert all(set(rule["output_field_ids"]) <= destination_ids for rule in transfers)
    (page44,) = read_pdf_geometry(data, page_indices=(44,))
    for field in fields:
        contents = " ".join(page44.text_in_rect(Rect(*field["bbox"])).split())
        assert contents not in {"−", "–", "=", "+"}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page45_dividend_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nl428_dividend_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="NB",
    )
    assert len(extracted) == 6
    database = tmp_path / f"t2203-nb-dividend-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nb428mj-dividend-page45-v1"]
    rules = [rule for rule in contract["rules"] if ":nb428mj-dividend:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 7
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nb-dividend-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428mj_page45_dividend_credit_and_line13_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    edition = manifest["edition"]
    fields = extract_t2203_nl428_dividend_candidates(data, edition, language, jurisdiction="NB")
    tax_table = extract_t2203_nb428_tax_table_candidates(data, edition, language)
    rules = extract_t2203_nl428_dividend_rules(
        edition, language, fields, tax_table, jurisdiction="NB",
    )
    destination = next(field for field in tax_table if field["field_id"].endswith(":nb428mj:line:13:0:decimal"))
    assert len(fields) == 6 and len(rules) == 7
    assert destination["printed_identifier"] == "13" and destination["page_index"] == 37
    assert all(field["page_index"] == 44 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 44
               for rule in rules)
    rates = [rule["evidence"]["fixed_constants"] for rule in rules if rule["evidence"]["fixed_constants"]]
    assert rates == ([(["2.75%"]), (["14%"])] if language == "en"
                     else [(["2,75 %"]), (["14 %"])])
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":transfer:6"))
    assert transfer["output_field_ids"] == [destination["field_id"]]
    pages = {page.page_index: page for page in read_pdf_geometry(data, page_indices=(37, 44))}
    assert "13" in pages[37].text_in_rect(Rect(*destination["label_bbox"]))
    for field in fields:
        contents = " ".join(pages[44].text_in_rect(Rect(*field["bbox"])).split())
        assert contents not in {"−", "–", "=", "+", "×"}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428mj_dividend_destination_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_ns428mj_dividend_destination_candidate(
        pdf.read_bytes(), manifest["edition"], language,
    )
    assert len(extracted) == 1
    database = tmp_path / f"t2203-ns-dividend-destination-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-ns428mj-dividend-destination-page30-v1"]
    assert [field["field_id"] for field in fields] == [extracted[0]["field_id"]]
    values = {fields[0]["field_id"]: "789.25"}
    output = tmp_path / f"t2203-ns-dividend-destination-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428mj_page36_preserves_fixed_limits_and_transfer_text(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    candidates = extract_t2203_part3_candidates(data, manifest["edition"], language)
    caregiver = extract_t2203_nl428_caregiver_candidates(
        data, manifest["edition"], language, jurisdiction="NS",
    )
    disability_self = extract_t2203_nl428_disability_self_candidates(
        data, manifest["edition"], language, jurisdiction="NS",
    )
    disability_transfer = extract_t2203_nl428_disability_transfer_candidates(
        data, manifest["edition"], language, jurisdiction="NS",
    )
    caregiver_rules = extract_t2203_nl428_caregiver_rules(
        manifest["edition"], language, caregiver, jurisdiction="NS", related_candidates=candidates,
    )
    self_rules = extract_t2203_nl428_disability_self_rules(
        manifest["edition"], language, disability_self, jurisdiction="NS",
        related_candidates=candidates,
    )
    transfer_rules = extract_t2203_nl428_disability_transfer_rules(
        manifest["edition"], language, disability_transfer, jurisdiction="NS",
        related_candidates=candidates,
    )
    caregiver_constants = {
        constant for rule in caregiver_rules for constant in rule["evidence"]["fixed_constants"]
    }
    assert caregiver_constants == {"$18,575 base amount", "$4,898 maximum per dependant"}
    assert any(rule["condition_text"] and ("4 898" if language == "fr" else "4,898")
               in rule["condition_text"]
               for rule in caregiver_rules)
    self_rule = next(rule for rule in self_rules if rule["rule_id"].endswith(":transfer"))
    assert all(constant in self_rule["evidence"]["fixed_constants"] for constant in (
        "$7,341 base amount", "$3,449 maximum", "$2,346 threshold", "$10,790 maximum",
    ))
    assert "10 790 $" in self_rule["condition_text"] if language == "fr" else "$10,790" in self_rule["condition_text"]
    step8 = next(rule for rule in transfer_rules if rule["rule_id"].endswith(":step8"))
    assert ("ligne 29 du formulaire NS428" in step8["rule_text"] if language == "fr"
            else "line 29" in step8["rule_text"] and "NS428" in step8["rule_text"])
    assert all(rule["logic_status"] == "written_only" for rule in (
        *caregiver_rules, *self_rules, *transfer_rules,
    ))


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428mj_page37_medical_fields_rules_and_geometry(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    candidates = extract_t2203_nl428_medical_candidates(
        data, manifest["edition"], language, jurisdiction="NS",
    )
    part3 = extract_t2203_part3_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nl428_medical_rules(
        manifest["edition"], language, candidates, part3, jurisdiction="NS",
    )
    assert len(candidates) == 13 and len(rules) == 15
    assert all(field["page_index"] == 36 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in candidates)
    assert candidates[0]["bbox"] == pytest.approx(
        [501.3, 63.5 if language == "en" else 60.5, 570.0, 74.5 if language == "en" else 71.5],
        abs=0.02,
    )
    fixed = {constant for rule in rules for constant in rule["evidence"]["fixed_constants"]}
    assert fixed == ({"$1,637", "3%"} if language == "en" else {"1 637 $", "3 %"})
    outputs = {target for rule in rules for target in rule["output_field_ids"]}
    assert f"T2203:{manifest['edition']}:line_column:ME.3:0:decimal" in outputs
    assert f"T2203:{manifest['edition']}:line_column:58729.3:0:decimal" in outputs
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    (page36,) = read_pdf_geometry(data, page_indices=(36,))
    for field in candidates:
        if field["section_id"] == "58729" and field["printed_identifier"] in {"2", "3"}:
            cell_text = " ".join(page36.text_in_rect(Rect(*field["bbox"])).split())
            assert cell_text not in {"–", "="}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428mj_page37_dividend_fields_rates_and_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_dividend_candidates(
        data, manifest["edition"], language, jurisdiction="NS",
    )
    part3 = extract_t2203_part3_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nl428_dividend_rules(
        manifest["edition"], language, fields, part3, jurisdiction="NS",
    )
    assert len(fields) == 6 and len(rules) == 7
    assert all(field["page_index"] == 36 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert fields[0]["bbox"] == pytest.approx(
        [291.25, 285.5 if language == "en" else 294.5,
         372.01, 296.5 if language == "en" else 305.5], abs=0.02,
    )
    rates = {constant for rule in rules for constant in rule["evidence"]["fixed_constants"]}
    assert rates == ({"1.5%", "8.85%"} if language == "en" else {"1,5 %", "8,85 %"})
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 36
               for rule in rules)
    assert rules[-1]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:ns428mj:line:13:0:decimal",
    ]
    (page36,) = read_pdf_geometry(data, page_indices=(36,))
    printed = " ".join(page36.text.split())
    assert all(rule["rule_text"] in printed for rule in rules)
    for field in fields:
        if field["printed_identifier"] in {"B", "C", "2", "3"}:
            text = " ".join(page36.text_in_rect(Rect(*field["bbox"])).split())
            assert text not in {"–", "=", "+"}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428mj_page37_dividend_ingests_and_roundtrips(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-ns-dividend-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-ns428mj-dividend-page37-v1"]
    rules = [rule for rule in contract["rules"]
             if ":ns428mj-dividend:line13:" in rule["rule_id"]]
    assert len(fields) == 6 and len(rules) == 7
    constants = {constant for rule in rules for constant in rule["evidence"]["fixed_constants"]}
    assert constants == ({"1.5%", "8.85%"} if language == "en" else {"1,5 %", "8,85 %"})
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":transfer:6"))
    assert transfer["static_field_targets"][-1]["field_id"] == (
        f"T2203:{manifest['edition']}:ns428mj:line:13:0:decimal"
    )
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-ns-dividend-{language}-filled.pdf"
    _review_static_candidates(pdf, database, list(values))
    result = fill_static_form(
        pdf, values, output, database, "T2203", manifest["edition"], language,
    )
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values
    assert result["status"] == "partial"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428_young_children_grid_geometry_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_pe428_young_children_candidates(data, manifest["edition"], language)
    count_fields, _ = extract_t2203_month_count_candidate(data, manifest["edition"], language)
    rules = extract_t2203_pe428_young_children_rules(
        manifest["edition"], language, fields, count_fields,
    )
    children = [field for field in fields if field["evidence"].get("child_index") is not None]
    assert len(fields) == 19 and len(children) == 18
    assert {field["value_type"] for field in fields} == {"text", "integer"}
    assert sum(field["value_type"] == "text" for field in fields) == 6
    assert all(field["printed_identifier"] is None for field in fields)
    assert all(field["page_index"] == 22 for field in fields)
    assert len({field["field_id"] for field in fields}) == 19
    assert [field["evidence"]["child_index"] for field in fields if field["evidence"]["child_column"] == "eligible_months"] == [1, 2, 3]
    assert len(rules) == 2 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert len(rules[0]["input_field_ids"]) == 3
    assert rules[0]["output_field_ids"] == [fields[-1]["field_id"]]
    assert rules[1]["input_field_ids"] == [fields[-1]["field_id"]]
    assert rules[1]["output_field_ids"] == [count_fields[0]["field_id"]]
    source_text = " ".join(read_pdf_geometry(data, page_indices=(22,))[0].text.split())
    assert rules[1]["evidence"]["source_text"] in source_text


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428_low_income_page24_cells_and_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_pe428_low_income_candidates(data, manifest["edition"], language)
    adjustment_fields = extract_t2203_pe428_adjustments_candidates(data, manifest["edition"], language)
    family_fields = extract_t2203_pe428_family_income_candidates(data, manifest["edition"], language)
    related = [*adjustment_fields, *family_fields, *manifest["static_field_candidates"]]
    rules = extract_t2203_pe428_low_income_rules(
        manifest["edition"], language, fields, related,
    )
    assert len(fields) == 30 and len({field["field_id"] for field in fields}) == 30
    assert sum(field["value_type"] == "decimal" for field in fields) == 28
    assert sum(field["value_type"] == "integer" for field in fields) == 1
    assert sum(field["value_type"] == "percentage" for field in fields) == 1
    by_key = {field["evidence"]["candidate_key"]: field for field in fields}
    assert by_key["line42_count"]["printed_identifier"] == "60999"
    assert by_key["line42_count"]["value_type"] == "integer"
    assert by_key["line51"]["decimal_divider_x"] is None
    assert by_key["line51"]["bbox"][2] < 454.0  # leave the printed percent sign outside the value box
    assert by_key["line64"]["bbox"][1] == pytest.approx(573.0 if language == "en" else 624.0, abs=1.0)
    assert len(rules) == 19 and all(rule["logic_status"] == "written_only" for rule in rules)
    dependent_credit = next(rule for rule in rules if rule["rule_id"].endswith(":line42-dependent-child-credit"))
    assert dependent_credit["input_field_ids"] == [by_key["line42_count"]["field_id"]]
    assert dependent_credit["output_field_ids"] == [by_key["line42"]["field_id"]]
    part5_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line62-part5-transfer"))
    assert part5_transfer["output_field_ids"] == ["T2203:T2203-2025-printed:line:2:0:decimal"]
    with pymupdf.open(pdf) as document:
        source_text = " ".join(document[23].get_text("text").split())
        operators = [word for word in document[23].get_text("words")
                     if word[4] in {"+", "×", "=", "–", "-", "%"}]
    assert part5_transfer["rule_text"] in source_text
    assert all(rule["rule_text"] in source_text for rule in rules)
    for field in fields:
        x0, y0, x1, y1 = field["bbox"]
        assert x0 < x1 and y0 < y1
        assert not any(x0 < (word[0] + word[2]) / 2 < x1
                       and y0 < (word[1] + word[3]) / 2 < y1 for word in operators)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pes2mj_page25_cells_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_pes2mj_candidates(data, manifest["edition"], language)
    part3 = extract_t2203_part3_candidates(data, manifest["edition"], language)
    rules = extract_t2203_pes2mj_rules(manifest["edition"], language, fields, part3)
    assert len(fields) == 12 and len({field["field_id"] for field in fields}) == 12
    assert [field["printed_identifier"] for field in fields] == [str(i) for i in range(1, 13)]
    assert all(field["page_index"] == 24 and field["value_type"] == "decimal" for field in fields)
    assert all(field["coordinate_space"] == "page_top_left_points" for field in fields)
    assert [field["decimal_divider_x"] for field in fields] == [552, 552, 552, 552, 552, 453, 354, 354, 354, 453, 552, 552]
    assert len(rules) == 13 and all(rule["logic_status"] == "written_only" for rule in rules)
    by_line = {field["printed_identifier"]: field["field_id"] for field in fields}
    assert next(rule for rule in rules if rule["rule_id"].endswith(":line5"))["input_field_ids"] == [by_line[str(i)] for i in range(1, 5)]
    assert next(rule for rule in rules if rule["rule_id"].endswith(":line10"))["input_field_ids"] == [by_line[str(i)] for i in range(7, 10)]
    assert next(rule for rule in rules if rule["rule_id"].endswith(":line11"))["input_field_ids"] == [by_line["6"], by_line["10"]]
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":transfer"))
    assert transfer["input_field_ids"] == [by_line["12"]]
    assert transfer["output_field_ids"] == ["T2203:T2203-2025-printed:line_column:58640.2:0:decimal"]
    assert ("$33,328" if language == "en" else "33 328 $") in next(
        rule["condition_text"] for rule in rules if rule["rule_id"].endswith(":line6")
    )
    geometry = read_pdf_geometry(data, PdfiumBackend(), page_indices=(24,))[0]
    source_text = " ".join(geometry.text.split())
    operators = [word for word in geometry.of_kind("word")
                 if word.text in {"+", "÷", "=", "–", "-", "%"}]
    assert all(rule["rule_text"] in source_text for rule in rules)
    for field in fields:
        x0, y0, x1, y1 = field["bbox"]
        assert x0 < x1 and y0 < y1
        assert not any(x0 < (word.bbox.left + word.bbox.right) / 2 < x1
                       and y0 < (word.bbox.top + word.bbox.bottom) / 2 < y1
                       for word in operators)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pes11mj_page26_cells_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_pes11mj_candidates(data, manifest["edition"], language)
    table_fields = extract_t2203_pe428_tax_table_candidates(data, manifest["edition"], language)
    part3_fields = extract_t2203_part3_candidates(data, manifest["edition"], language)
    related = [*table_fields, *part3_fields, {
        "field_id": f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.2:0:decimal",
    }]
    rules = extract_t2203_pes11mj_rules(manifest["edition"], language, fields, related)
    assert len(fields) == 12 and len({field["field_id"] for field in fields}) == 12
    assert sum(field["value_type"] == "integer" for field in fields) == 2
    assert sum(field["value_type"] == "decimal" for field in fields) == 10
    assert [(field["printed_identifier"], field["occurrence"]) for field in fields] == [
        ("1", 0), ("2", 0), ("3", 0), ("3", 1), ("4", 0), ("4", 1),
        ("5", 0), ("6", 0), ("7", 0), ("8", 0), ("9", 0), ("10", 0),
    ]
    assert [field["decimal_divider_x"] for field in fields] == [
        552, 453, None, 453, None, 453, 552, 552, 552, 552, 552, 552,
    ]
    assert all(field["page_index"] == 25 for field in fields)
    assert len(rules) == 13 and all(rule["logic_status"] == "written_only" for rule in rules)
    by_id = {field["field_id"]: field for field in fields}
    by_line = {(field["printed_identifier"], field["occurrence"]): field["field_id"] for field in fields}
    line5 = next(rule for rule in rules if rule["rule_id"].endswith(":line5-total"))
    assert line5["input_field_ids"] == [by_line[("2", 0)], by_line[("3", 1)], by_line[("4", 1)]]
    line7 = next(rule for rule in rules if rule["rule_id"].endswith(":line7-taxable-income"))
    assert len(line7["input_field_ids"]) == 5
    line8 = next(rule for rule in rules if rule["rule_id"].endswith(":line8-source"))
    assert line8["input_field_ids"] == [related[-1]["field_id"]]
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line10-transfer"))
    assert transfer["input_field_ids"] == [by_line[("10", 0)]]
    assert transfer["output_field_ids"] == [f"T2203:{manifest['edition']}:line_column:58560.2:0:decimal"]
    assert ("$33,328" if language == "en" else "33 328 $") in line7["condition_text"]
    geometry = read_pdf_geometry(data, PdfiumBackend(), page_indices=(25,))[0]
    source_text = " ".join(geometry.text.split())
    operators = [word for word in geometry.of_kind("word")
                 if word.text in {"+", "×", "=", "÷", "–", "-", "%"}]
    assert all(rule["rule_text"] in source_text for rule in rules)
    for field in fields:
        x0, y0, x1, y1 = field["bbox"]
        assert x0 < x1 and y0 < y1
        assert not any(x0 < (word.bbox.left + word.bbox.right) / 2 < x1
                       and y0 < (word.bbox.top + word.bbox.bottom) / 2 < y1
                       for word in operators)
    assert by_id[by_line[("3", 0)]]["value_type"] == "integer"
    assert by_id[by_line[("3", 1)]] ["value_type"] == "decimal"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_central_s11_subtotals_have_linked_source_cells(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    preceding = []
    for column, code, x0, x1 in ((1, "NL", 338.75, 396.5), (2, "PE", 434.75, 492.5),
                                 (3, "NS", 530.75, 588.5)):
        preceding.append({
            "field_id": f"fixture:{code}:amount", "page_index": 4, "value_type": "decimal",
            "bbox": [x0 + 1, 120, x1 - 1, 132],
        })
    fields, rules = extract_t2203_central_s11mj_subtotals(
        pdf.read_bytes(), manifest["edition"], language, preceding,
    )
    assert len(fields) == len(rules) == 3
    assert [field["field_id"] for field in fields] == [
        f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.{column}:0:decimal"
        for column in (1, 2, 3)
    ]
    assert [rule["input_field_ids"] for rule in rules] == [
        [f"fixture:{code}:amount"] for code in ("NL", "PE", "NS")
    ]
    assert [rule["output_field_ids"] for rule in rules] == [[field["field_id"]] for field in fields]
    assert all(field["page_index"] == 4 and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" for rule in rules)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nl428mj_worksheet_page19_geometry_is_bilingual(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_worksheet_page19_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_nl428_worksheet_page19_rules(
        manifest["edition"], language, fields,
    )
    with pymupdf.open(pdf) as document:
        source_text = " ".join(document[18].get_text("text").split())
    assert len(fields) == 21
    assert len(rules) == 25
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source_text for rule in rules)
    assert {field["section_id"] for field in fields} == {"58080", "58120", "58160", "58200"}
    assert all(field["page_index"] == 18 for field in fields)
    assert all(field["value_type"] == "decimal" for field in fields)
    assert len({field["field_id"] for field in fields}) == 21
    assert all(field["bbox"][0] < field["bbox"][2]
               and field["bbox"][1] < field["bbox"][3] for field in fields)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428mj_worksheet_page27_geometry_rules_and_roundtrip(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_worksheet_page19_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    part3 = extract_t2203_part3_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_nl428_worksheet_page19_rules(
        manifest["edition"], language, fields, jurisdiction="PE", related_candidates=part3,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[26].get_text("text").split())
    assert len(fields) == 21 and len(rules) == 25
    assert {field["section_id"] for field in fields} == {"58080", "58120", "58160", "58200"}
    assert all(field["page_index"] == 26 and field["value_type"] == "decimal" for field in fields)
    assert all(field["field_id"].startswith(f"T2203:{manifest['edition']}:pe428mj-worksheet:")
               for field in fields)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert any(("PE column" if language == "en" else "colonne PE") in rule["rule_text"]
               for rule in rules)
    part3_by_line = {field["printed_identifier"]: field["field_id"] for field in part3
                     if field["evidence"].get("jurisdiction_heading", "").endswith("(PE)")}
    assert {field["printed_identifier"]: field_id for rule in rules
            for field_id in rule["output_field_ids"] for field in part3
            if field["field_id"] == field_id} == {
                line: part3_by_line[line] for line in ("58080", "58120", "58160", "58200")
            }
    assert {field["occurrence"] for field in fields
            if field["section_id"] == "58200" and field["printed_identifier"] in {"2", "3", "4", "5"}} == {0, 1, 2}

    database = tmp_path / f"pe-worksheet-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 26 and "pe428mj-worksheet" in field["field_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    _review_static_candidates(pdf, database, list(values))
    output = tmp_path / f"pe-worksheet-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", "T2203-2025-printed", language)
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nu428mj_worksheet_page104_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_worksheet_page19_candidates(
        data, manifest["edition"], language, jurisdiction="NU",
    )
    destinations = [
        *extract_t2203_territorial_table_candidates(data, manifest["edition"], language),
        *extract_t2203_territorial_optional_rows(data, manifest["edition"], language),
    ]
    rules = extract_t2203_nl428_worksheet_page19_rules(
        manifest["edition"], language, fields, jurisdiction="NU", related_candidates=destinations,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[103].get_text("text").split())
    assert len(fields) == 21 and len(rules) == 25
    assert all(field["page_index"] == 103 and field["value_type"] == "decimal" for field in fields)
    assert all(field["field_id"].startswith(f"T2203:{manifest['edition']}:nu428mj-worksheet:")
               for field in fields)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert all(field["description"].startswith("NU428MJ" if language == "en" else "Feuille de travail NU428MJ")
               for field in fields)
    age_step2 = next(field for field in fields if field["section_id"] == "58080"
                     and field["printed_identifier"] == "2")
    infirm_total = next(field for field in fields if field["section_id"] == "58200"
                        and field["printed_identifier"] == "6")
    assert age_step2["bbox"][1] == (198.5 if language == "en" else 201.5)
    assert infirm_total["bbox"][1] == (609.5 if language == "en" else 624.5)
    assert {field["field_id"] for rule in rules for field in destinations
            if field["field_id"] in rule["output_field_ids"]} == {
                field["field_id"] for field in destinations
                if field["evidence"].get("jurisdiction_heading", "").endswith("(NU)")
                and field["printed_identifier"] in {"58080", "58120", "58160", "58200"}
            }

    database = tmp_path / f"nu-worksheet-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 103 and "nu428mj-worksheet" in field["field_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    persisted_rules = [rule for rule in contract["rules"] if "nu428mj-worksheet" in rule["rule_id"]]
    assert {rule["rule_id"] for rule in persisted_rules} == {rule["rule_id"] for rule in rules}
    for rule in rules:
        persisted = next(item for item in persisted_rules if item["rule_id"] == rule["rule_id"])
        assert {(target["field_id"], target["relationship"])
                for target in persisted["static_field_targets"]} == {
                    *((field_id, "input") for field_id in rule["input_field_ids"]),
                    *((field_id, "output") for field_id in rule["output_field_ids"]),
                }
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    _review_static_candidates(pdf, database, list(values))
    output = tmp_path / f"nu-worksheet-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", "T2203-2025-printed", language)
    readback = read_static_form(output, database, "T2203", "T2203-2025-printed", language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
    pdfjs = (os.environ.get("CRA_PDFJS_RENDER") == "1" and shutil.which("node") is not None
             and (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists())
    if pdfjs:
        checks = []
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            box = field["bbox"]
            divider = field["decimal_divider_x"]
            checks.extend([
                {"page_index": 103, "text": whole, "bbox": [box[0], box[1], divider, box[3]]},
                {"page_index": 103, "text": cents, "bbox": [divider, box[1], box[2], box[3]]},
            ])
        checks_path = tmp_path / f"nu-worksheet-{language}-pdfjs-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == 42
        assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
                   for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nu428mj_final_worksheets_page105_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    edition = manifest["edition"]
    caregivers = extract_t2203_nl428_caregiver_candidates(data, edition, language, jurisdiction="NU")
    disability_self = extract_t2203_nl428_disability_self_candidates(data, edition, language, jurisdiction="NU")
    disability_transfer = extract_t2203_nl428_disability_transfer_candidates(data, edition, language, jurisdiction="NU")
    fields = [*caregivers, *disability_self, *disability_transfer]
    destinations = [*extract_t2203_territorial_table_candidates(data, edition, language),
                    *extract_t2203_territorial_optional_rows(data, edition, language)]
    rules = [
        *extract_t2203_nl428_caregiver_rules(
            edition, language, caregivers, jurisdiction="NU", related_candidates=destinations,
        ),
        *extract_t2203_nl428_disability_self_rules(
            edition, language, disability_self, jurisdiction="NU", related_candidates=destinations,
        ),
        *extract_t2203_nl428_disability_transfer_rules(
            edition, language, disability_transfer, jurisdiction="NU", related_candidates=destinations,
        ),
    ]
    with pymupdf.open(pdf) as document:
        source = " ".join(document[104].get_text("text").split())
    assert (len(caregivers), len(disability_self), len(disability_transfer), len(rules)) == (13, 4, 9, 29)
    assert all(field["page_index"] == 104 and field["value_type"] == "decimal" for field in fields)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert all(rule["source_page_index"] == 104 for rule in rules)
    assert {field["field_id"] for rule in rules for field in destinations
            if field["field_id"] in rule["output_field_ids"]} == {
                field["field_id"] for field in destinations
                if field["evidence"].get("jurisdiction_heading", "").endswith("(NU)")
                and field["printed_identifier"] in {"58400", "58440", "58480"}
            }
    for value in ("26,111", "16,405", "22,319", "5,914"):
        assert value in source or value.replace(",", " ") in source

    database = tmp_path / f"nu-final-worksheets-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, edition)
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 104 and field["extraction_method"].startswith("t2203-nu428mj-")]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    persisted_rules = [rule for rule in contract["rules"]
                       if rule["extraction_method"] in {
                           "t2203-nu428mj-caregiver-v1",
                           "t2203-nu428mj-disability-self-v1",
                           "t2203-nu428mj-disability-transfer-v1",
                       }]
    assert {rule["rule_id"] for rule in persisted_rules} == {rule["rule_id"] for rule in rules}
    for rule in rules:
        persisted = next(item for item in persisted_rules if item["rule_id"] == rule["rule_id"])
        assert {(target["field_id"], target["relationship"])
                for target in persisted["static_field_targets"]} == {
                    *((field_id, "input") for field_id in rule["input_field_ids"]),
                    *((field_id, "output") for field_id in rule["output_field_ids"]),
                }
    values = {field["field_id"]: f"{index + 301}.25" for index, field in enumerate(fields)}
    _review_static_candidates(pdf, database, list(values))
    output = tmp_path / f"nu-final-worksheets-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", edition, language)
    readback = read_static_form(output, database, "T2203", edition, language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values

    pdfjs = (os.environ.get("CRA_PDFJS_RENDER") == "1" and shutil.which("node") is not None
             and (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists())
    if pdfjs:
        checks = []
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            box = field["bbox"]
            divider = field["decimal_divider_x"]
            checks.extend([
                {"page_index": 104, "text": whole, "bbox": [box[0], box[1], divider, box[3]]},
                {"page_index": 104, "text": cents, "bbox": [divider, box[1], box[2], box[3]]},
            ])
        checks_path = tmp_path / f"nu-final-worksheets-{language}-pdfjs-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == 52
        assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
                   for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nu428mj_page106_medical_dividend_inputs_and_transfers(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data, edition = pdf.read_bytes(), manifest["edition"]
    fields = extract_t2203_nu428mj_page106_candidates(data, edition, language)
    dividend_destination = extract_t2203_nu428mj_page100_dividend_candidate(data, edition, language)
    part3 = extract_t2203_territorial_optional_rows(data, edition, language)
    medical_destination = next(field for field in part3 if field["field_id"].endswith("line_column:ME.12:0:decimal"))
    rules = extract_t2203_nu428mj_page106_rules(
        edition, language, fields, [*part3, dividend_destination],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        worksheet_text = " ".join(document[105].get_text("text").split())
        form_text = " ".join(document[99].get_text("text").split())
    assert len(fields) == 9 and len(rules) == 10
    assert len({field["field_id"] for field in fields}) == 9
    assert all(field["value_type"] == "decimal" and field["page_index"] == 105
               and field["coordinate_space"] == "page_top_left_points" for field in fields)
    assert dividend_destination["page_index"] == 99 and dividend_destination["printed_identifier"] == "13"
    assert medical_destination["evidence"]["jurisdiction_code"] == "NU"
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["rule_text"] in worksheet_text for rule in rules)
    assert all(rule["source_page_index"] == 105 for rule in rules)
    assert ("Residents of Nunavut only" if language == "en" else "Résidents du Nunavut seulement") in form_text
    medical_transfer = next(rule for rule in rules if rule["rule_id"].endswith("medical-difference"))
    assert medical_destination["field_id"] in medical_transfer["output_field_ids"]
    dividend_transfer = next(rule for rule in rules if rule["rule_id"].endswith("dividend-transfer"))
    assert dividend_destination["field_id"] in dividend_transfer["output_field_ids"]

    database = tmp_path / f"nu-page106-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, edition)
    stored = contract["artifacts"][0]["static_field_candidates"]
    expected_ids = {field["field_id"] for field in fields} | {dividend_destination["field_id"], medical_destination["field_id"]}
    assert expected_ids <= {field["field_id"] for field in stored}
    persisted_rules = [rule for rule in contract["rules"] if rule["extraction_method"] == "t2203-nu428mj-page106-v1"]
    assert {rule["rule_id"] for rule in persisted_rules} == {rule["rule_id"] for rule in rules}
    for rule in rules:
        persisted = next(item for item in persisted_rules if item["rule_id"] == rule["rule_id"])
        assert {(target["field_id"], target["relationship"]) for target in persisted["static_field_targets"]} == {
            *((field_id, "input") for field_id in rule["input_field_ids"]),
            *((field_id, "output") for field_id in rule["output_field_ids"]),
        }
    all_fields = [*fields, dividend_destination, medical_destination]
    values = {field["field_id"]: f"{index + 71}.25" for index, field in enumerate(all_fields)}
    output = tmp_path / f"nu-page106-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", edition, language)
    readback = read_static_form(output, database, "T2203", edition, language, list(values))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values

    pdfjs = (os.environ.get("CRA_PDFJS_RENDER") == "1" and shutil.which("node") is not None
             and (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists())
    if pdfjs:
        checks = []
        for field in all_fields:
            whole, cents = values[field["field_id"]].split(".")
            x0, y0, x1, y1 = field["bbox"]
            divider = field["decimal_divider_x"]
            checks.extend([
                {"page_index": field["page_index"], "text": whole, "bbox": [x0, y0, divider, y1]},
                {"page_index": field["page_index"], "text": cents, "bbox": [divider, y0, x1, y1]},
            ])
        checks_path = tmp_path / f"nu-page106-{language}-pdfjs-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == 22
        assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"] for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428mj_caregiver_page28_inputs_rules_and_roundtrip(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_caregiver_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    self_fields = extract_t2203_nl428_disability_self_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    transfer_fields = extract_t2203_nl428_disability_transfer_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    all_fields = [*fields, *self_fields, *transfer_fields]
    part3 = extract_t2203_part3_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = [*extract_t2203_nl428_caregiver_rules(
        manifest["edition"], language, fields, jurisdiction="PE", related_candidates=part3,
    ), *extract_t2203_nl428_disability_self_rules(
        manifest["edition"], language, self_fields, jurisdiction="PE", related_candidates=part3,
    ), *extract_t2203_nl428_disability_transfer_rules(
        manifest["edition"], language, transfer_fields, jurisdiction="PE", related_candidates=part3,
    )]
    with pymupdf.open(pdf) as document:
        source = " ".join(document[27].get_text("text").split())
    assert (len(fields), len(self_fields), len(transfer_fields), len(rules)) == (13, 4, 9, 29)
    assert all(field["page_index"] == 27 and field["value_type"] == "decimal" for field in all_fields)
    assert {field["occurrence"] for field in fields if field["printed_identifier"] != "6"} == {0, 1, 2}
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    destination = next(field["field_id"] for field in part3
        if field["printed_identifier"] == "58400"
        and field["evidence"].get("jurisdiction_heading", "").endswith("(PE)"))
    caregiver_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":transfer:13"))
    assert caregiver_transfer["output_field_ids"] == [destination]
    for line in ("58440", "58480"):
        target = next(field["field_id"] for field in part3
            if field["printed_identifier"] == line
            and field["evidence"].get("jurisdiction_heading", "").endswith("(PE)"))
        transfer = next(rule for rule in rules if target in rule["output_field_ids"])
        assert transfer["output_field_ids"] == [target]

    database = tmp_path / f"pe-caregiver-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 27
              and field["extraction_method"].startswith("t2203-pe428mj-")]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in all_fields}
    for source_rule in rules:
        persisted = next(rule for rule in contract["rules"] if rule["rule_id"] == source_rule["rule_id"])
        assert {(target["field_id"], target["relationship"])
                for target in persisted["static_field_targets"]} == {
                    *((field_id, "input") for field_id in source_rule["input_field_ids"]),
                    *((field_id, "output") for field_id in source_rule["output_field_ids"]),
                }
    values = {field["field_id"]: f"{100 + index}.25" for index, field in enumerate(all_fields)}
    output = tmp_path / f"pe-caregiver-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", "T2203-2025-printed", language)
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_caregiver_worksheet_repeated_fields_and_rules(language, suffix):
    pdf=SOURCES/f"t2203-25{suffix}.pdf"
    manifest=json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields=extract_t2203_nl428_caregiver_candidates(pdf.read_bytes(),manifest["edition"],language)
    rules=extract_t2203_nl428_caregiver_rules(manifest["edition"],language,fields)
    with pymupdf.open(pdf) as document:
        source=" ".join(document[19].get_text("text").split())
    assert len(fields)==13 and len(rules)==14
    assert {f["occurrence"] for f in fields if f["printed_identifier"]!="6"}=={0,1,2}
    assert all(rule["logic_status"]=="written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_disability_self_worksheet_inputs_and_rules(language, suffix):
    pdf=SOURCES/f"t2203-25{suffix}.pdf"
    manifest=json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields=extract_t2203_nl428_disability_self_candidates(pdf.read_bytes(),manifest["edition"],language)
    rules=extract_t2203_nl428_disability_self_rules(manifest["edition"],language,fields)
    with pymupdf.open(pdf) as document:
        source=" ".join(document[19].get_text("text").split())
    assert len(fields)==4 and {f["printed_identifier"] for f in fields}=={"3","5","6","7"}
    assert len(rules)==5
    assert all(rule["logic_status"]=="written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_disability_transfer_worksheet_steps_and_conditions(language, suffix):
    pdf=SOURCES/f"t2203-25{suffix}.pdf"
    manifest=json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields=extract_t2203_nl428_disability_transfer_candidates(pdf.read_bytes(),manifest["edition"],language)
    rules=extract_t2203_nl428_disability_transfer_rules(manifest["edition"],language,fields)
    with pymupdf.open(pdf) as document:
        source=" ".join(document[19].get_text("text").split())
    assert len(fields)==9 and {f["printed_identifier"] for f in fields}=={"3","5","6","7","8","9","10","11","12"}
    assert all(f["occurrence"]==0 for f in fields)
    assert len(rules)==10 and all(r["logic_status"]=="written_only" for r in rules)
    assert all(r["evidence"]["localized_source_text"] in source for r in rules)
    assert all(r["condition_text"] in source for r in rules)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_medical_worksheets_bilingual_fields_rules_and_transfer(language, suffix):
    pdf=SOURCES/f"t2203-25{suffix}.pdf"
    manifest=json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields=extract_t2203_nl428_medical_candidates(pdf.read_bytes(),manifest["edition"],language)
    destination=f"T2203:{manifest['edition']}:line_column:58729.1:0:decimal"
    me_destination=f"T2203:{manifest['edition']}:line_column:ME.1:0:decimal"
    rules=extract_t2203_nl428_medical_rules(manifest["edition"],language,fields,
        [*fields,{"field_id":destination},{"field_id":me_destination}])
    with pymupdf.open(pdf) as document:
        source=" ".join(document[20].get_text("text").split())
    assert len(fields)==13 and len(rules)==15
    assert {f["section_id"] for f in fields}=={"ME","58729"}
    assert {f["occurrence"] for f in fields if f["section_id"]=="58729"}=={0,1,2}
    assert all(r["logic_status"]=="written_only" for r in rules)
    assert all(r["evidence"]["localized_source_text"] in source for r in rules)
    transfer=next(r for r in rules if r["rule_id"].endswith(":58729:dep_out:14"))
    assert transfer["output_field_ids"]==[destination]
    assert next(r for r in rules if r["rule_id"].endswith(":ME:me_out:3"))["output_field_ids"]==[me_destination]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe_medical_worksheets_bilingual_fields_rules_and_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_medical_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    destination = f"T2203:{manifest['edition']}:line_column:58729.2:0:decimal"
    me_destination = f"T2203:{manifest['edition']}:line_column:ME.2:0:decimal"
    rules = extract_t2203_nl428_medical_rules(
        manifest["edition"], language, fields,
        [*fields, {"field_id": destination}, {"field_id": me_destination}], jurisdiction="PE",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[28].get_text("text").split())
    assert len(fields) == 13 and len(rules) == 15
    assert all(field["page_index"] == 28 and field["field_id"].startswith(
        f"T2203:{manifest['edition']}:pe428mj-medical:") for field in fields)
    assert all(rule["source_page_index"] == 28 and rule["logic_status"] == "written_only"
               and rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert next(rule for rule in rules if rule["rule_id"].endswith(":ME:me_out:3"))["output_field_ids"] == [me_destination]
    assert next(rule for rule in rules if rule["rule_id"].endswith(":58729:dep_out:14"))["output_field_ids"] == [destination]
    assert all("1,678" in rule["rule_text"] or "1 678" in rule["rule_text"]
               for rule in rules if rule["rule_id"].endswith(":me2:1") or rule["rule_id"].endswith(":dep2:5"))


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_dividend_worksheet_bilingual_fields_rules_and_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_dividend_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    destination = f"T2203:{manifest['edition']}:line:20:0:decimal"
    rules = extract_t2203_nl428_dividend_rules(
        manifest["edition"], language, fields, [*fields, {"field_id": destination}],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[20].get_text("text").split())
    assert len(fields) == 6
    assert {field["printed_identifier"] for field in fields} == {"A", "B", "C", "1", "2", "3"}
    assert all(field["value_type"] == "decimal" and field["page_index"] == 20 for field in fields)
    assert all(field["bbox"][0] < field["bbox"][2] and field["bbox"][1] < field["bbox"][3]
               and field["decimal_divider_x"] is not None for field in fields)
    assert len(rules) == 7 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert rules[-1]["output_field_ids"] == [destination]
    expected_rates = (["3.2%", "6.3%"] if language == "en" else ["3,2 %", "6,3 %"])
    assert rules[3]["evidence"]["fixed_constants"] == [expected_rates[0]]
    assert rules[4]["evidence"]["fixed_constants"] == [expected_rates[1]]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_political_credit_worksheet_bilingual_branches_and_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_political_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_nl428_political_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[20].get_text("text").split())
    assert len(fields) == 12
    assert {field["printed_identifier"] for field in fields} == {"1", "3", "5", "7"}
    assert {field["occurrence"] for field in fields} == {0, 1, 2}
    assert all(field["value_type"] == "decimal" and field["page_index"] == 20
               and field["decimal_divider_x"] is not None for field in fields)
    assert {rule["rule_id"].split(":line40:", 1)[1].split(":")[0] for rule in rules
            if "transfer" in rule["rule_id"]} == {
        "up_to_100", "over_100_to_550", "over_550",
    }
    assert len(rules) == 17 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    assert all(rule["source_page_index"] == 20 for rule in rules)
    assert all(rule["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nl428mj-page15:line:40:0:decimal",
    ] for rule in rules if rule["rule_id"].endswith("high-contribution-cap")
        or rule["rule_id"].endswith(":transfer"))
    rate = "33,33 %" if language == "fr" else "33.33%"
    assert all(rate in rule["evidence"]["fixed_constants"]
               for rule in rules if rule["rule_id"].endswith("over_550:step5-rate"))


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe_dividend_worksheet_bilingual_rates_and_line13_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_dividend_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    destination = f"T2203:{manifest['edition']}:pe428mj:line:13:0:decimal"
    rules = extract_t2203_nl428_dividend_rules(
        manifest["edition"], language, fields, [*fields, {"field_id": destination}],
        jurisdiction="PE",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[28].get_text("text").split())
    assert len(fields) == 6 and len(rules) == 7
    assert {field["printed_identifier"] for field in fields} == {"A", "B", "C", "1", "2", "3"}
    assert all(field["page_index"] == 28 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 28 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert rules[-1]["output_field_ids"] == [destination]
    expected_rates = (["1.30%", "10.5%"] if language == "en" else ["1,30 %", "10,5 %"])
    assert rules[3]["evidence"]["fixed_constants"] == [expected_rates[0]]
    assert rules[4]["evidence"]["fixed_constants"] == [expected_rates[1]]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe_political_worksheet_branches_and_line57_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_political_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="PE",
    )
    rules = extract_t2203_nl428_political_rules(
        manifest["edition"], language, fields, jurisdiction="PE",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[28].get_text("text").split())
    destination = f"T2203:{manifest['edition']}:pe428mj:line:57:0:decimal"
    assert len(fields) == 12 and len(rules) == 17
    assert {field["occurrence"] for field in fields} == {0, 1, 2}
    assert {field["printed_identifier"] for field in fields} == {"1", "3", "5", "7"}
    assert all(field["page_index"] == 28 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 28 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source for rule in rules)
    assert all(target == destination for rule in rules
               if rule["rule_id"].endswith("high-contribution-cap") or rule["rule_id"].endswith(":transfer")
               for target in rule["output_field_ids"])
    assert {"up_to_100", "over_100_to_550", "over_550"} == {
        rule["rule_id"].split(":line57:", 1)[1].split(":", 1)[0]
        for rule in rules if ":transfer" in rule["rule_id"]
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb_political_worksheet_geometry_branches_and_line57_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_political_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="NB",
    )
    destination = f"T2203:{manifest['edition']}:nb428mj:line:57:0:decimal"
    rules = extract_t2203_nl428_political_rules(
        manifest["edition"], language, fields, jurisdiction="NB",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[44].get_text("text").split())
    assert len(fields) == 12 and len(rules) == 17
    assert {field["occurrence"] for field in fields} == {0, 1, 2}
    assert {field["printed_identifier"] for field in fields} == {"1", "3", "5", "7"}
    assert all(field["page_index"] == 44 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 44 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source for rule in rules)
    assert all(target == destination for rule in rules
               if rule["rule_id"].endswith("high-contribution-cap") or rule["rule_id"].endswith(":transfer")
               for target in rule["output_field_ids"])
    expected_branches = {"up_to_200", "over_200_to_550", "over_550"}
    assert expected_branches == {
        rule["rule_id"].split(":line57:", 1)[1].split(":", 1)[0]
        for rule in rules if ":transfer" in rule["rule_id"]
    }
    cap = "$1,075" if language == "en" else "1 075 $"
    assert cap in next(rule for rule in rules if rule["rule_id"].endswith("high-contribution-cap"))["evidence"]["fixed_constants"]
    rate = "33,33 %" if language == "fr" else "33.33%"
    assert rate in next(rule for rule in rules if rule["rule_id"].endswith("over_550:step5-rate"))["evidence"]["fixed_constants"]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428_tax_table_bilingual_brackets_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_pe428_tax_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_pe428_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[21].get_text("text").split())
    assert len(fields) == 22 and len(rules) == 22
    line13 = next(field for field in fields if field["printed_identifier"] == "13")
    assert line13["field_id"] == f"T2203:{manifest['edition']}:pe428mj:line:13:0:decimal"
    assert line13["page_index"] == 21 and line13["decimal_divider_x"] == 444.
    assert line13["bbox"][0] > 383.8
    assert sum(field["printed_identifier"] == "1" for field in fields) == 1
    table_fields = [field for field in fields if field["identifier_kind"] == "worksheet_step"]
    assert len(table_fields) == 20
    assert {field["printed_identifier"] for field in table_fields} == {"2", "4", "6", "8"}
    assert {field["occurrence"] for field in table_fields} == set(range(5))
    assert all(field["value_type"] == "decimal" and field["page_index"] == 21
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 21
               for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    high_bracket_rate = next(rule for rule in rules if rule["rule_id"].endswith("bracket5:step6-rate"))
    assert high_bracket_rate["evidence"]["fixed_constants"] == (["19%"] if language == "en" else ["19 %"])
    assert len([rule for rule in rules if ":bracket" in rule["rule_id"]]) == 20


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_tax_table_bilingual_brackets_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_ns428_tax_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_ns428_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[29].get_text("text").split())
    assert len(fields) == 21 and len(rules) == 22
    assert sum(field["printed_identifier"] == "1" for field in fields) == 1
    bracket_fields = [field for field in fields if field["identifier_kind"] == "worksheet_step"]
    assert len(bracket_fields) == 20
    assert {field["printed_identifier"] for field in bracket_fields} == {"2", "4", "6", "8"}
    assert {field["occurrence"] for field in bracket_fields} == set(range(5))
    assert all(field["page_index"] == 29 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 29
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or all(
        phrase in source for phrase in rule["condition_text"].split("; ")
    ) for rule in rules)
    top_rate = next(rule for rule in rules if rule["rule_id"].endswith("bracket5:step6-rate"))
    assert top_rate["evidence"]["fixed_constants"] == (["21%"] if language == "en" else ["21 %"])
    assert len([rule for rule in rules if ":bracket" in rule["rule_id"]]) == 20


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428_tax_table_bilingual_brackets_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on428_tax_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_on428_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[45].get_text("text").split())
    assert len(fields) == 21 and len(rules) == 22
    assert sum(field["printed_identifier"] == "1" for field in fields) == 1
    bracket_fields = [field for field in fields if field["identifier_kind"] == "worksheet_step"]
    assert len(bracket_fields) == 20
    assert {field["printed_identifier"] for field in bracket_fields} == {"2", "4", "6", "8"}
    assert {field["occurrence"] for field in bracket_fields} == set(range(5))
    assert all(field["page_index"] == 45 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 45
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or all(
        phrase in source for phrase in rule["condition_text"].split("; ")
    ) for rule in rules)
    top_rate = next(rule for rule in rules if rule["rule_id"].endswith("bracket5:step6-rate"))
    assert top_rate["evidence"]["fixed_constants"] == (["13.16%"] if language == "en" else ["13,16 %"])
    assert len([rule for rule in rules if ":bracket" in rule["rule_id"]]) == 20


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428_page47_surtax_cells_geometry_rules_and_constants(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on428_page47_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_on428_page47_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[46].get_text("text").split())
    assert len(fields) == len(rules) == 17
    assert {field["printed_identifier"] for field in fields} == {str(n) for n in range(30, 47)}
    assert all(field["page_index"] == 46 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] in {336.0, 444.0, 552.0} for field in fields)
    assert all(rule["source_page_index"] == 46 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert {field["printed_identifier"]: field["description"].split(": ", 1)[1] for field in fields} == {
        rule["evidence"]["printed_line"]: rule["rule_text"] for rule in rules
    }
    by_line = {field["printed_identifier"]: field for field in fields}
    assert by_line["41"]["bbox"][0] > 500
    assert by_line["42"]["bbox"][0] > 500
    assert all(by_line[line]["bbox"][0] > 392 for line in ("36", "37", "40", "43", "44", "45", "46"))
    assert all(by_line[line]["evidence"]["operator_gutter_excluded"]
               for line in ("36", "37", "40", "43", "44", "45", "46"))
    line38 = next(rule for rule in rules if rule["rule_id"].endswith("threshold38"))
    line39 = next(rule for rule in rules if rule["rule_id"].endswith("threshold39"))
    assert line38["evidence"]["fixed_constants"] == (["$5,710", "20%"] if language == "en"
                                                       else ["5 710 $", "20 %"])
    assert line39["evidence"]["fixed_constants"] == (["$7,307", "36%"] if language == "en"
                                                       else ["7 307 $", "36 %"])
    assert next(rule for rule in rules if rule["rule_id"].endswith("sum42"))["input_field_ids"] == [
        by_line["30"]["field_id"], by_line["41"]["field_id"],
    ]
    database = tmp_path / f"t2203-on428-page47-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-on428-page47-{language}-filled.pdf"
    result = fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428_page48_tax_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on428_page48_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_on428_page48_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[47].get_text("text").split())
    assert len(fields) == 12 and len(rules) == 13
    assert {field["printed_identifier"] for field in fields
            if field["identifier_kind"] == "line"} == {str(n) for n in range(59, 70)}
    assert sum(field["identifier_kind"] == "worksheet_step" for field in fields) == 1
    assert next(field for field in fields if field["printed_identifier"] == "63")["value_type"] == "percentage"
    percent = next(field for field in fields if field["printed_identifier"] == "63")
    assert percent["decimal_divider_x"] is None and percent["bbox"][2] < (454 if language == "en" else 454)
    assert all(field["page_index"] == 47 and field["value_type"] in {"decimal", "percentage"}
               for field in fields)
    assert all(rule["source_page_index"] == 47 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source for rule in rules)
    by_id = {field["field_id"]: field for field in fields}
    donation_base = next(field for field in fields if field["identifier_kind"] == "worksheet_step")
    assert donation_base["bbox"][0] > 320 and donation_base["bbox"][2] < 412
    assert next(rule for rule in rules if rule["rule_id"].endswith("donation-credit66"))["input_field_ids"] == [
        donation_base["field_id"],
    ]
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("nonresident-transfer59-to69"))
    assert transfer["input_field_ids"] == [by_id[next(
        field["field_id"] for field in fields if field["printed_identifier"] == "59")]["field_id"]]
    assert transfer["output_field_ids"] == [next(
        field["field_id"] for field in fields if field["printed_identifier"] == "69")]
    database = tmp_path / f"t2203-on428-page48-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {field["field_id"]: ("12.50" if field["value_type"] == "percentage" else f"{index + 1}.25")
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-on428-page48-{language}-filled.pdf"
    result = fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428_a_mj_page49_lift_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on428_a_mj_page49_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_on428_a_mj_page49_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[48].get_text("text").split())
    expected_lines = {"1", "2", "3", "5", "6", "7", "8", "9", "10", "11", "12", "13",
                      "14", "15", "17", "19", "20"}
    assert len(fields) == 17 and len(rules) == 24
    assert {field["printed_identifier"] for field in fields} == expected_lines
    assert not ({"4", "16", "18"} & {field["printed_identifier"] for field in fields})
    assert all(field["page_index"] == 48 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 48 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    constants = {constant for rule in rules for constant in rule["evidence"].get("fixed_constants", [])}
    assert constants == ({"5.05%", "$875", "$875 maximum", "$32,500.00", "5%"}
                         if language == "en" else
                         {"5,05 %", "875 $", "maximum 875 $", "32 500,00 $", "5 %"})
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("transfer20-to-on428-line62"))
    assert transfer["input_field_ids"] == [next(field["field_id"] for field in fields
                                                  if field["printed_identifier"] == "20")]
    assert transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:on428mj:page48:line:62:0:decimal",
    ]
    database = tmp_path / f"t2203-on428-a-page49-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-on428-a-page49-{language}-filled.pdf"
    result = fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428_a_mj_page50_spouse_credit_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on428_a_mj_page50_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_on428_a_mj_page50_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[49].get_text("text").split())
    expected_lines = {"21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "32",
                      "33", "34", "35", "37", "38", "40", "41"}
    assert len(fields) == 18 and len(rules) == 22
    assert {field["printed_identifier"] for field in fields} == expected_lines
    assert not ({"31", "36", "39"} & {field["printed_identifier"] for field in fields})
    assert all(field["page_index"] == 49 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 49 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    constants = {constant for rule in rules for constant in rule["evidence"].get("fixed_constants", [])}
    assert constants == ({"$875 maximum", "$32,500.00", "$65,000.00", "5%"}
                         if language == "en" else
                         {"maximum 875 $", "32 500,00 $", "65 000,00 $", "5 %"})
    prior5 = next(rule for rule in rules if rule["rule_id"].endswith(":source29"))
    assert prior5["input_field_ids"] == [
        f"T2203:{manifest['edition']}:on428-a-mj:page49:line:5:0:decimal",
    ]
    prior13 = next(rule for rule in rules if rule["rule_id"].endswith(":source30"))
    assert prior13["input_field_ids"] == [
        f"T2203:{manifest['edition']}:on428-a-mj:page49:line:13:0:decimal",
    ]
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("transfer41-to-on428-line62"))
    assert transfer["input_field_ids"] == [next(field["field_id"] for field in fields
                                                  if field["printed_identifier"] == "41")]
    assert transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:on428mj:page48:line:62:0:decimal",
    ]
    database = tmp_path / f"t2203-on428-a-page50-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-on428-a-page50-{language}-filled.pdf"
    result = fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on_s2_mj_page51_spouse_transfer_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on_s2_mj_page51_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_on_s2_mj_page51_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[50].get_text("text").split())
    assert len(fields) == 11 and len(rules) == 12
    assert {field["printed_identifier"] for field in fields} == {str(n) for n in range(1, 12)}
    assert all(field["page_index"] == 50 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 50 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    constants = {constant for rule in rules for constant in rule["evidence"].get("fixed_constants", [])}
    assert constants == ({"$1,762", "$52,886", "5.05%"} if language == "en"
                         else {"1 762 $", "52 886 $", "5,05 %"})
    taxable_income = next(rule for rule in rules if rule["rule_id"].endswith(":taxable-income5"))
    assert taxable_income["condition_text"] is not None
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("transfer11-to-58640-ON"))
    assert transfer["input_field_ids"] == [next(field["field_id"] for field in fields
                                                  if field["printed_identifier"] == "11")]
    assert transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58640.8:0:decimal",
    ]
    database = tmp_path / f"t2203-on-s2-page51-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-on-s2-page51-{language}-filled.pdf"
    result = fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428mj_worksheet_page52_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_on428mj_worksheet_page52_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    destination = extract_t2203_central_58185_candidate(
        pdf.read_bytes(), manifest["edition"], language,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[51].get_text("text").split())
    assert len(fields) == 21
    assert len(destination) == 1 and destination[0]["field_id"].endswith("line_column:58185.8:0:decimal")
    assert all(field["page_index"] == 51 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(field["description"].startswith(
        "ON428MJ worksheet" if language == "en" else "Feuille de travail ON428MJ",
    ) for field in fields)
    assert {(field["section_id"], field["printed_identifier"], field["occurrence"])
            for field in fields} == (
        {("58080", line, 0) for line in ("2", "4", "6", "7")}
        | {("58120", line, 0) for line in ("2", "3")}
        | {("58160", line, 0) for line in ("2", "3")}
        | {("58185", line, occurrence) for line in ("2", "3", "4", "5")
           for occurrence in range(3)}
        | {("58185", "6", 0)}
    )
    open_transfer = next(field for field in fields
                         if field["section_id"] == "58185" and field["printed_identifier"] == "6")
    assert open_transfer["evidence"]["open_cell_boundary"] == "lower"
    assert open_transfer["decimal_divider_x"] == pytest.approx(552.0)
    related = [*extract_t2203_central_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    ), *destination, *fields]
    rules = extract_t2203_nl428_worksheet_page19_rules(
        manifest["edition"], language, fields, jurisdiction="ON", related_candidates=related,
    )
    assert len(rules) == 25
    assert all(rule["source_page_index"] == 51 and rule["logic_status"] == "written_only"
               for rule in rules)
    assert all(rule["rule_text"] in source for rule in rules)
    assert {constant for rule in rules for constant in rule["evidence"]["fixed_constants"]} == (
        {"$46,330", "$87,817", "15%", "$6,223", "$11,905 base amount", "$10,823 maximum",
         "$26,562 base amount", "$6,008 per dependant"}
        if language == "en" else
        {"46 330 $", "87 817 $", "15 %", "6 223 $", "montant de base de 11 905 $", "maximum 10 823 $",
         "montant de base de 26 562 $", "6 008 $ par personne à charge"}
    )
    caregiver_transfer = next(rule for rule in rules if rule["rule_id"].endswith("dep_out:58185:24"))
    assert caregiver_transfer["output_field_ids"] == [destination[0]["field_id"]]
    database = tmp_path / f"t2203-on428mj-page52-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    artifact = describe_form(database, "T2203", language, manifest["edition"])["artifacts"][0]
    ingested = [field for field in artifact["static_field_candidates"]
                if field["extraction_method"] == "t2203-on428mj-worksheet-page52-v1"]
    assert len(ingested) == 21
    ingested_rules = [rule for rule in describe_form(
        database, "T2203", language, manifest["edition"],
    )["rules"] if ":on428mj-worksheet:" in rule["rule_id"]]
    assert len(ingested_rules) == 25
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(ingested)}
    output = tmp_path / f"t2203-on428mj-page52-{language}-filled.pdf"
    result = fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    assert {field["field_id"]: field["value"] for field in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428mj_disability_self_page53_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nl428_disability_self_candidates(
        pdf.read_bytes(), manifest["edition"], language, jurisdiction="ON",
    )
    related = [*extract_t2203_central_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    ), *fields]
    rules = extract_t2203_nl428_disability_self_rules(
        manifest["edition"], language, fields, jurisdiction="ON", related_candidates=related,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[52].get_text("text").split())
    assert len(fields) == 4
    assert {field["printed_identifier"] for field in fields} == {"3", "5", "6", "7"}
    assert all(field["page_index"] == 52 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all("ON428MJ" in field["description"] for field in fields)
    assert len(rules) == 5 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["evidence"]["localized_source_text"] in source for rule in rules)
    expected_constants = (["$10,298 base amount", "$6,007 maximum", "$3,518 threshold", "$16,305 maximum"]
                          if language == "en" else
                          ["$10,298 base amount", "$6,007 maximum", "$3,518 threshold", "$16,305 maximum"])
    assert next(rule for rule in rules if rule["rule_id"].endswith(":add7"))[
        "evidence"]["fixed_constants"] == expected_constants
    target = next(field["field_id"] for field in related
        if field.get("printed_identifier") == "58440"
        and field.get("evidence", {}).get("jurisdiction_heading", "").endswith("(ON)"))
    assert next(rule for rule in rules if rule["rule_id"].endswith(":transfer"))[
        "output_field_ids"] == [target]

    database = tmp_path / f"t2203-on-disability-self-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-on428mj-disability-self-v1"]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    persisted = next(rule for rule in contract["rules"] if rule["rule_id"].endswith(":on428mj-disability-self:transfer"))
    assert (target, "output") in {(item["field_id"], item["relationship"])
                                  for item in persisted["static_field_targets"]}
    values = {field["field_id"]: f"{index + 31}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-on-disability-self-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428mj_medical_page54_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_medical_candidates(
        data, manifest["edition"], language, jurisdiction="ON",
    )
    related = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nl428_medical_rules(
        manifest["edition"], language, fields, related, jurisdiction="ON",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[53].get_text("text").split())
    assert len(fields) == 10 and len(rules) == 12
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields} == (
        {(step, dependant) for step in ("1", "2", "3") for dependant in range(3)} | {("4", 0)}
    )
    assert all(field["page_index"] == 53 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 53 and rule["logic_status"] == "written_only"
               and rule["evidence"]["localized_source_text"] in source for rule in rules)
    constants = {value for rule in rules for value in rule["evidence"]["fixed_constants"]}
    assert constants == ({"$2,885", "3%", "$15,551 per dependant"} if language == "en"
                         else {"2 885 $", "3 %", "15 551 $ par personne à charge"})
    target = next(field["field_id"] for field in related
        if field["printed_identifier"] == "58729"
        and field["evidence"].get("jurisdiction_heading", "").endswith("(ON)"))
    assert next(rule for rule in rules if rule["rule_id"].endswith(":dep_out:10"))[
        "output_field_ids"] == [target]

    database = tmp_path / f"t2203-on-medical-page54-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-on428mj-medical-page54-v1"]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    transfer = next(rule for rule in contract["rules"]
                    if rule["rule_id"].endswith(":on428mj-medical:58729:dep_out:10"))
    assert (target, "output") in {(item["field_id"], item["relationship"])
                                  for item in transfer["static_field_targets"]}
    values = {field["field_id"]: f"{index + 71}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-on-medical-page54-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428mj_dividend_page54_cells_rules_and_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_dividend_candidates(
        data, manifest["edition"], language, jurisdiction="ON",
    )
    destination = extract_t2203_on428_line23_destination_candidate(
        data, manifest["edition"], language,
    )
    rules = extract_t2203_nl428_dividend_rules(
        manifest["edition"], language, fields, [*fields, *destination], jurisdiction="ON",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[53].get_text("text").split())
        target_source = " ".join(document[45].get_text("text").split())
    assert len(fields) == 6 and len(destination) == 1 and len(rules) == 7
    assert {field["printed_identifier"] for field in fields} == {"A", "B", "C", "1", "2", "3"}
    assert all(field["page_index"] == 53 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert destination[0]["field_id"].endswith("on428mj:line:23:0:decimal")
    assert all(rule["source_page_index"] == 53 and rule["logic_status"] == "written_only"
               and rule["evidence"]["localized_source_text"] in source for rule in rules)
    constants = {value for rule in rules for value in rule["evidence"]["fixed_constants"]}
    assert constants == ({"2.9863%", "10%"} if language == "en" else {"2,9863 %", "10 %"})
    assert destination[0]["evidence"]["localized_heading"] in target_source
    assert rules[-1]["output_field_ids"] == [destination[0]["field_id"]]

    database = tmp_path / f"t2203-on-dividend-page54-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] in {
                  "t2203-on428mj-dividend-page54-v1",
                  "t2203-on428mj-line23-destination-page46-v1",
              }]
    assert {field["field_id"] for field in stored} == {
        field["field_id"] for field in [*fields, *destination]
    }
    transfer = next(rule for rule in contract["rules"]
                    if ":on428mj-dividend:line23:transfer:" in rule["rule_id"])
    assert (destination[0]["field_id"], "output") in {
        (item["field_id"], item["relationship"]) for item in transfer["static_field_targets"]
    }
    values = {field["field_id"]: f"{index + 91}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-on-dividend-page54-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428mj_minimum_tax_page54_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_on428mj_minimum_tax_candidates(data, manifest["edition"], language)
    related = extract_t2203_on428_page47_candidates(data, manifest["edition"], language)
    rules = extract_t2203_on428mj_minimum_tax_rules(
        manifest["edition"], language, fields, related,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[53].get_text("text").split())
    assert len(fields) == 18 and len(rules) == 21
    assert {field["evidence"]["worksheet_role"] for field in fields} == {
        "t691_amount", "step1_result", "step2_percent", "step3_result", "step4_amount",
        "step5_amount", "step6_amount", "step7_line6_copy", "step7_amount",
        "step8_line6_copy", "step8_amount", "step9_amount", "step10_amount",
        "step11_amount", "step12_percent", "step13_result", "step13_line3_copy",
        "step14_result",
    }
    assert all(field["page_index"] == 53 and field["coordinate_space"]
               == "page_top_left_points" and field["bbox"][0] < field["bbox"][2]
               for field in fields)
    assert all(rule["source_page_index"] == 53 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert sum(field["value_type"] == "percentage" for field in fields) == 2
    assert {value for rule in rules for value in rule["evidence"]["fixed_constants"]} == (
        {"24.63%", "$5,710", "20%", "$7,307", "36%"} if language == "en"
        else {"24,63 %", "5 710 $", "20 %", "7 307 $", "36 %"}
    )
    targets = {rule["rule_id"].rsplit(":", 1)[-1]: rule["output_field_ids"] for rule in rules}
    for line, expected_rule in (("37", "step5-source"), ("40", "step10-source")):
        target = next(field["field_id"] for field in related
                      if field["field_id"].endswith(f"on428mj:page47:line:{line}:0:decimal"))
        matching = next(rule for rule in rules if rule["rule_id"].endswith(expected_rule))
        assert matching["input_field_ids"] == [target]
    destination = next(field["field_id"] for field in related
                       if field["field_id"].endswith("on428mj:page47:line:45:0:decimal"))
    assert targets["step14-transfer"] == [destination]
    assert targets["alternate-line3-transfer"] == [destination]

    database = tmp_path / f"t2203-on-minimum-tax-page54-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-on428mj-minimum-tax-page54-v1"]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    stored_rules = [rule for rule in contract["rules"]
                    if ":on428mj-minimum-tax-page54:" in rule["rule_id"]]
    assert len(stored_rules) == 21
    assert (destination, "output") in {
        (target["field_id"], target["relationship"])
        for rule in stored_rules for target in rule["static_field_targets"]
    }
    values = {field["field_id"]: (f"{index + 1}.25" if field["value_type"] == "decimal"
                                 else f"{index + 1}.50")
              for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-on-minimum-tax-page54-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_on428mj_health_premium_page55_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_on428mj_health_premium_candidates(data, manifest["edition"], language)
    related = extract_t2203_on428_page48_candidates(data, manifest["edition"], language)
    rules = extract_t2203_on428mj_health_premium_rules(
        manifest["edition"], language, fields, related,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[54].get_text("text").split())
    assert len(fields) == 20 and len(rules) == 32
    assert sum(field["identifier_kind"] == "worksheet_step" for field in fields) == 1
    assert sum(field["identifier_kind"] == "worksheet_cell" for field in fields) == 19
    assert all(field["page_index"] == 54 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               for field in fields)
    assert all(field["evidence"]["anchor_text"] in source for field in fields)
    assert all(field["bbox"][0] < field["bbox"][2]
               and field["bbox"][1] < field["bbox"][3] for field in fields)
    assert all(rule["source_page_index"] == 54 and rule["logic_status"] == "written_only"
               for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source
               or all(condition in source for condition in rule["condition_text"].split("; "))
               for rule in rules)
    constants = {value for rule in rules for value in rule["evidence"]["fixed_constants"]}
    assert constants == ({"$20,000", "$36,000", "$48,000", "$72,000", "$200,000",
                          "6%", "25%", "$0", "$300", "$450", "$600", "$750", "$900"}
                         if language == "en" else
                         {"20 000 $", "36 000 $", "48 000 $", "72 000 $", "200 000 $",
                          "6 %", "25 %", "0 $", "300 $", "450 $", "600 $", "750 $", "900 $"})
    destination = next(field["field_id"] for field in related
                       if field["field_id"].endswith("on428mj:page48:line:68:0:decimal"))
    assert all(rule["output_field_ids"] == [destination] for rule in rules
               if rule["rule_id"].endswith(tuple(f"fixed-band-{i}" for i in range(11)))
               or rule["rule_id"].endswith(tuple(f"band-{i}-transfer" for i in (1,3,5,7,9))))

    database = tmp_path / f"t2203-on-health-premium-page55-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-on428mj-health-premium-page55-v1"]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    stored_rules = [rule for rule in contract["rules"]
                    if ":on428mj-health-premium-page55:" in rule["rule_id"]]
    assert len(stored_rules) == 32
    assert (destination, "output") in {
        (target["field_id"], target["relationship"])
        for rule in stored_rules for target in rule["static_field_targets"]
    }
    values = {field["field_id"]: f"{index + 12}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-on-health-premium-page55-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values



@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_tax_table_page56_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mb428mj_tax_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_mb428mj_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[55].get_text("text").split())
    assert len(fields) == 14 and len(rules) == 17
    assert [(field["printed_identifier"], field["occurrence"]) for field in fields] == [
        ("1", 0), *( (step, bracket) for step in ("2", "4", "6", "8")
                       for bracket in range(3) ), ("9", 0),
    ]
    assert all(field["page_index"] == 55 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 55 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source
               or all(condition in source for condition in rule["condition_text"].split("; "))
               for rule in rules)
    constants = {value for rule in rules for value in rule["evidence"]["fixed_constants"]}
    assert constants == ({"0.00", "47,000.00", "100,000.00", "10.8%", "12.75%", "17.4%",
                          "5,076.00", "11,833.50"} if language == "en" else
                         {"0,00", "47 000,00", "100 000,00", "10,8 %", "12,75 %", "17,4 %",
                          "5 076,00", "11 833,50"})
    destination = fields[-1]["field_id"]
    assert sum(rule["output_field_ids"] == [destination] for rule in rules) == 3

    database = tmp_path / f"t2203-mb-tax-table-page56-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-tax-table-page56-v1"]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428mj-tax-table-page56:" in rule["rule_id"]]
    assert len(stored_rules) == 17
    assert (destination, "output") in {
        (target["field_id"], target["relationship"])
        for rule in stored_rules for target in rule["static_field_targets"]
    }
    values = {field["field_id"]: f"{index + 231}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb-tax-table-page56-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_adjustments_page56_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mb428mj_adjustment_candidates(data, manifest["edition"], language)
    tax_table = extract_t2203_mb428mj_tax_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_mb428mj_adjustment_rules(
        manifest["edition"], language, fields, tax_table,
    )
    assert len(fields) == 21 and len(rules) == 19
    assert {field["printed_identifier"] for field in fields} == {
        "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20",
        "21", "22", "23", "25", "26", "27", "28",
    }
    assert all(field["page_index"] == 55
               and field["coordinate_space"] == "page_top_left_points"
               and field["bbox"][0] < field["bbox"][2]
               and field["bbox"][1] < field["bbox"][3] for field in fields)
    assert {field["value_type"] for field in fields} == {"decimal", "percentage"}
    assert all(rule["source_page_index"] == 55 and rule["logic_status"] == "written_only"
               for rule in rules)
    assert any("10.8%" in rule["evidence"]["fixed_constants"] for rule in rules)
    assert any("50%" in rule["evidence"]["fixed_constants"] for rule in rules)

    database = tmp_path / f"t2203-mb-adjustments-page56-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-adjustments-page56-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428mj-adjustments-page56:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 19
    values = {field["field_id"]: f"{index + 351}.25" if field["value_type"] == "decimal"
              else f"{index + 20}.50" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb-adjustments-page56-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_tax_payable_page57_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mb428mj_tax_payable_candidates(data, manifest["edition"], language)
    previous = extract_t2203_mb428mj_adjustment_candidates(data, manifest["edition"], language)
    related = [*fields, *previous, {"field_id": f"T2203:{manifest['edition']}:line:6:1:decimal"}]
    rules = extract_t2203_mb428mj_tax_payable_rules(
        manifest["edition"], language, fields, related,
    )
    assert len(fields) == 16 and len(rules) == 17
    assert {field["printed_identifier"] for field in fields} == {str(n) for n in range(29, 45)}
    assert {field["evidence"]["printed_box_number"] for field in fields if field["evidence"]["printed_box_number"]} == {
        "61794", "60800", "60830", "60850", "60860", "60920",
    }
    assert all(field["page_index"] == 56 and field["value_type"] == "decimal"
               and field["bbox"][0] < field["bbox"][2]
               and field["bbox"][1] < field["bbox"][3] for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 56
               for rule in rules)
    assert any(rule["rule_id"].endswith("line29-transfer") and rule["input_field_ids"]
               for rule in rules)
    assert any(rule["rule_id"].endswith("line44-part5-transfer")
               and rule["output_field_ids"] == [f"T2203:{manifest['edition']}:line:6:1:decimal"]
               for rule in rules)

    database = tmp_path / f"t2203-mb-tax-payable-page57-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-tax-payable-page57-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428mj-tax-payable-page57:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 17
    values = {field["field_id"]: f"{index + 451}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb-tax-payable-page57-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428amj_family_benefit_page59_cells_rules_and_fill_readback(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mb428amj_family_benefit_candidates(
        data, manifest["edition"], language,
    )
    part3 = extract_t2203_mb428mj_tax_payable_candidates(data, manifest["edition"], language)
    related = [*fields, *part3, *extract_t2203_mb428mj_adjustment_candidates(
        data, manifest["edition"], language,
    )]
    # The actual Part 3 MB-column source cells are independently measured on page 8.
    related.extend({"field_id": f"T2203:{manifest['edition']}:line_column:{code}.9:0:decimal"}
                   for code in ("58120", "58160"))
    rules = extract_t2203_mb428amj_family_benefit_rules(
        manifest["edition"], language, fields, related,
    )
    assert len(fields) == 14 and len(rules) == 12
    assert {field["printed_identifier"] for field in fields if field["identifier_kind"] == "line"} == {
        str(n) for n in range(2, 13)
    }
    assert {field["printed_identifier"] for field in fields if field["identifier_kind"] == "box"} == {
        "60720", "60740", "60760",
    }
    assert sum(field["value_type"] == "integer" for field in fields) == 3
    assert all(field["page_index"] == 58
               and field["coordinate_space"] == "page_top_left_points"
               and field["bbox"][0] < field["bbox"][2]
               and field["bbox"][1] < field["bbox"][3] for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 58
               for rule in rules)
    assert any(rule["rule_id"].endswith("line2-part3-source") and rule["input_field_ids"]
               for rule in rules)
    assert any(rule["rule_id"].endswith("line12-zero-floor-output")
               and rule["evidence"].get("external_target_identifier") == "Part 3 Manitoba line 61470"
               for rule in rules)

    database = tmp_path / f"t2203-mb-family-benefit-page59-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428amj-family-benefit-page59-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428amj-family-benefit-page59:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 12
    values = {field["field_id"]: (str(index + 1) if field["value_type"] == "integer"
                                  else f"{index + 551}.25")
              for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb-family-benefit-page59-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428amj_dependent_children_page59_fields_ingest_and_roundtrip(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_mb428amj_dependent_children_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    assert len(fields) == 30
    assert {field["evidence"]["table_row"] for field in fields} == set(range(1, 6))
    assert {field["evidence"]["table_column"] for field in fields} == {
        "name", "relationship", "year", "month", "day", "sin",
    }
    assert all(field["printed_identifier"] is None and field["value_type"] == "text"
               and field["page_index"] == 58
               and field["coordinate_space"] == "page_top_left_points"
               and field["evidence"]["birth_year_condition"] == "2007 or later"
               for field in fields)
    assert all(field["evidence"]["optional"] is (field["evidence"]["table_column"] == "sin")
               for field in fields)
    rules = extract_t2203_mb428amj_dependent_children_rules(
        manifest["edition"], language, fields,
    )
    assert len(rules) == 1 and rules[0]["logic_status"] == "written_only"
    assert set(rules[0]["output_field_ids"]) == {field["field_id"] for field in fields}
    assert rules[0]["source_page_index"] == 58
    assert ("born in 2007 or later" if language == "en" else "nés en 2007 ou après") in rules[0]["rule_text"]

    database = tmp_path / f"t2203-dependent-children-page59-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428amj-dependent-children-page59-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428amj-dependent-children-page59:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 1
    values = {}
    for field in stored:
        row = field["evidence"]["table_row"]
        column = field["evidence"]["table_column"]
        values[field["field_id"]] = {
            "name": f"Child Example {row}" if language == "en" else f"Enfant Exemple {row}",
            "relationship": "daughter" if language == "en" else "fille",
            "year": "2012", "month": "03", "day": "07", "sin": "000-000-00" + str(row),
        }[column]
    output = tmp_path / f"t2203-dependent-children-page59-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mbs2mj_page60_fields_rules_ingest_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mbs2mj_page60_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_mbs2mj_page60_rules(
        manifest["edition"], language, fields, [*fields, *central],
    )
    assert len(fields) == 15 and len(rules) == 17
    assert all(field["page_index"] == 59 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    by_line = {}
    for field in fields:
        by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    assert len(by_line["6"]) == 2 and len(by_line["10"]) == 2 and len(by_line["11"]) == 2
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 59
               for rule in rules)
    rate_rule = next(rule for rule in rules if rule["rule_id"].endswith("line6-divide-by-rate"))
    assert rate_rule["evidence"]["fixed_constants"] == (["10.8%"] if language == "en" else ["10,8 %"])
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("line12-part3-transfer"))
    assert transfer["input_field_ids"] == [by_line["12"][0]]
    assert transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58640.9:0:decimal",
    ]
    with pymupdf.open(pdf) as doc:
        for field in fields:
            box_text = " ".join(doc[59].get_textbox(pymupdf.Rect(*field["bbox"])).split())
            assert box_text not in {"+", "=", "−", "–"}

    database = tmp_path / f"t2203-mbs2mj-page60-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mbs2mj-page60-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":mbs2mj-page60:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 17
    values = {field["field_id"]: f"{index + 701}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mbs2mj-page60-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mbs11mj_page61_fields_rules_ingest_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mbs11mj_page61_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    central_58600 = extract_t2203_central_58600_candidates(data, manifest["edition"], language)
    spouse = extract_t2203_mbs2mj_page60_candidates(data, manifest["edition"], language)
    rules = extract_t2203_mbs11mj_page61_rules(
        manifest["edition"], language, fields, [*fields, *central, *central_58600, *spouse],
    )
    assert len(fields) == 21 and len(rules) == 25
    assert all(field["page_index"] == 60 and field["value_type"] in {"decimal", "integer"}
               and field["coordinate_space"] == "page_top_left_points"
               for field in fields)
    assert sum(field["value_type"] == "integer" for field in fields) == 2
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 60
               for rule in rules)
    by_role = {(field["printed_identifier"], field["evidence"]["worksheet_role"]): field["field_id"]
               for field in fields}
    assert by_role[("3", "months")].endswith(":integer")
    assert by_role[("4", "months")].endswith(":integer")
    assert next(rule for rule in rules if rule["rule_id"].endswith("line7-divide-by-rate"))[
        "evidence"]["fixed_constants"] == (["10.8%"] if language == "en" else ["10,8 %"])
    transfers = [rule for rule in rules if rule["rule_id"].endswith((
        "line13-part3-58560-transfer", "line18-part3-58600-transfer", "line18-spouse-schedule-transfer",
    ))]
    assert {rule["output_field_ids"][0] for rule in transfers} == {
        f"T2203:{manifest['edition']}:line_column:58560.9:0:decimal",
        f"T2203:{manifest['edition']}:line_column:58600.9:0:decimal",
        f"T2203:{manifest['edition']}:mbs2mj:line:4:0:decimal",
    }

    database = tmp_path / f"t2203-mbs11mj-page61-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mbs11mj-page61-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":mbs11mj-page61:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 25
    values = {field["field_id"]: (
        str((index % 11) + 1) if field["value_type"] == "integer" else f"{index + 801}.25"
    ) for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mbs11mj-page61-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_page62_fields_rules_ingest_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mb428mj_page62_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    line58040 = extract_t2203_central_58040_candidate(data, manifest["edition"], language)
    rules = extract_t2203_mb428mj_page62_rules(
        manifest["edition"], language, fields, [*fields, *central, *line58040],
    )
    assert len(fields) == 9 and len(rules) == 14
    assert {(field["section_id"], field["printed_identifier"]) for field in fields} == {
        ("58040", step) for step in ("2", "4", "6", "8", "9")
    } | {("58080", step) for step in ("2", "4", "6", "7")}
    assert all(field["page_index"] == 61 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert line58040[0]["field_id"] == f"T2203:{manifest['edition']}:line_column:58040.9:0:decimal"
    assert line58040[0]["page_index"] == 6 and line58040[0]["decimal_divider_x"] == 570.
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 61
               for rule in rules)
    assert {target for rule in rules for target in rule["output_field_ids"] if ":line_column:" in target} == {
        f"T2203:{manifest['edition']}:line_column:58040.9:0:decimal",
        f"T2203:{manifest['edition']}:line_column:58080.9:0:decimal",
    }
    database = tmp_path / f"t2203-mb428mj-page62-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-page62-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":mb428mj-page62:" in rule["rule_id"]]
    stored_target = [field for field in contract["artifacts"][0]["static_field_candidates"]
                     if field["extraction_method"] == "t2203-part3-central-58040-v1"]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert [field["field_id"] for field in stored_target] == [line58040[0]["field_id"]]
    assert len(stored_rules) == 14
    all_stored = [*stored, *stored_target]
    values = {field["field_id"]: f"{index + 901}.25" for index, field in enumerate(all_stored)}
    output = tmp_path / f"t2203-mb428mj-page62-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_page63_dependant_worksheets_ingest_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_mb428mj_page63_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    infirm_destination = extract_t2203_central_58200_candidates(data, manifest["edition"], language)
    rules = extract_t2203_mb428mj_page63_rules(
        manifest["edition"], language, fields, [*central, *infirm_destination],
    )
    assert len(fields) == 17 and len(rules) == 20 and len(infirm_destination) == 2
    assert {field["section_id"] for field in fields} == {
        "spouse", "eligible", "infirm1", "infirm2", "infirm3", "infirm-total",
    }
    assert sum(field["section_id"].startswith("infirm") for field in fields) == 13
    assert all(field["page_index"] == 62 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 62
               for rule in rules)
    part3_targets = {target for rule in rules for target in rule["output_field_ids"]
                     if ":line_column:" in target}
    assert part3_targets == {
        f"T2203:{manifest['edition']}:line_column:{line}.9:0:decimal"
        for line in ("58120", "58160", "58200")
    }
    source_rules = [rule for rule in rules if "line4-claimed-58160-source" in rule["rule_id"]]
    assert len(source_rules) == 3
    assert all(rule["input_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58160.9:0:decimal",
    ] for rule in source_rules)
    assert sum(("$3,605 per-dependant maximum" if language == "en" else
                "maximum de 3 605 $ par personne à charge") in rule["evidence"]["fixed_constants"]
               for rule in rules) == 3

    database = tmp_path / f"t2203-mb428mj-page63-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-page63-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":mb428mj-page63:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 20
    values = {field["field_id"]: f"{index + 1001}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb428mj-page63-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_caregiver_page64_cells_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_caregiver_candidates(
        data, manifest["edition"], language, jurisdiction="MB",
    )
    destination = extract_t2203_central_58400_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nl428_caregiver_rules(
        manifest["edition"], language, fields, jurisdiction="MB", related_candidates=destination,
    )
    assert len(fields) == 13 and len(rules) == 14
    assert all(field["page_index"] == 63 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields} == (
        {(step, occurrence) for occurrence in range(3) for step in ("2", "3", "4", "5")}
        | {("6", 0)}
    )
    assert all(rule["source_page_index"] == 63 and rule["logic_status"] == "written_only"
               for rule in rules)
    assert sum("$3,605 maximum per dependant" in rule["evidence"]["fixed_constants"]
               for rule in rules) == 14
    caregiver_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":transfer:13"))
    assert caregiver_transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58400.9:0:decimal",
    ]
    database = tmp_path / f"t2203-mb428mj-caregiver-page64-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-caregiver-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428mj-caregiver:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 14
    values = {field["field_id"]: f"{index + 301}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb428mj-caregiver-page64-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_medical_page65_cells_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_medical_candidates(
        data, manifest["edition"], language, jurisdiction="MB",
    )
    part3 = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nl428_medical_rules(
        manifest["edition"], language, fields, [*fields, *part3], jurisdiction="MB",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[64].get_text("text").split())
    assert len(fields) == 13 and len(rules) == 15
    assert all(field["page_index"] == 64 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 64 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    assert sum(rule["evidence"]["fixed_constants"] ==
               (["$1,728", "3%"] if language == "en" else ["1 728 $", "3 %"])
               for rule in rules) == 4
    me_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":me_out:3"))
    dependent_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":dep_out:14"))
    assert me_transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:ME.9:0:decimal",
    ]
    assert dependent_transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58729.9:0:decimal",
    ]
    database = tmp_path / f"t2203-mb428mj-medical-page65-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-medical-page65-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428mj-medical:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 15
    values = {field["field_id"]: f"{index + 451}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb428mj-medical-page65-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_mb428mj_dividend_page65_cells_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_dividend_candidates(
        data, manifest["edition"], language, jurisdiction="MB",
    )
    adjustment = extract_t2203_mb428mj_adjustment_candidates(
        data, manifest["edition"], language,
    )
    rules = extract_t2203_nl428_dividend_rules(
        manifest["edition"], language, fields, adjustment, jurisdiction="MB",
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[64].get_text("text").split())
    assert len(fields) == 6 and len(rules) == 7
    assert all(field["page_index"] == 64 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["source_page_index"] == 64 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    rate1, rate2 = ("0.7835%", "8%") if language == "en" else ("0,7835 %", "8 %")
    assert next(rule for rule in rules if rule["rule_id"].endswith(":1:3"))["evidence"]["fixed_constants"] == [rate1]
    assert next(rule for rule in rules if rule["rule_id"].endswith(":2:4"))["evidence"]["fixed_constants"] == [rate2]
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":transfer:6"))
    assert transfer["output_field_ids"] == [
        f"T2203:{manifest['edition']}:mb428mj:adjustment:line:13:line:0:decimal",
    ]
    database = tmp_path / f"t2203-mb428mj-dividend-page65-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428mj-dividend-page65-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":mb428mj-dividend:line13" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 7
    values = {field["field_id"]: f"{index + 601}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-mb428mj-dividend-page65-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sk428mj_tax_table_page66_cells_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_sk428mj_tax_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_sk428mj_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[65].get_text("text").split())
    assert len(fields) == 14 and len(rules) == 17
    assert sum(field["printed_identifier"] == "1" for field in fields) == 1
    assert sum(field["printed_identifier"] == "9" for field in fields) == 1
    worksheet_steps = [field for field in fields if field["identifier_kind"] == "worksheet_step"]
    assert len(worksheet_steps) == 13
    assert {field["printed_identifier"] for field in worksheet_steps} == {"1", "2", "4", "6", "8"}
    assert {field["occurrence"] for field in worksheet_steps if field["printed_identifier"] != "1"} == {0, 1, 2}
    assert all(field["page_index"] == 65 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 65
               for rule in rules)
    assert all(rule["rule_text"] in source for rule in rules if rule["rule_text"] != (
        "Use the amount from line 1 to complete the appropriate column below."
        if language == "en" else
        "Utilisez le montant de la ligne 1 pour remplir la colonne appropriée ci-dessous."
    ))
    third_rate = next(rule for rule in rules if rule["rule_id"].endswith("bracket3-line6-rate"))
    assert third_rate["evidence"]["fixed_constants"] == (["14.5%"] if language == "en" else ["14,5 %"])
    third_base = next(rule for rule in rules if rule["rule_id"].endswith("bracket3-line8-sum"))
    assert third_base["evidence"]["fixed_constants"] == (["18,024.49"] if language == "en"
                                                           else ["18 024,49"])

    database = tmp_path / f"t2203-sk428mj-tax-table-page66-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-sk428mj-tax-table-page66-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":sk428mj-tax-table-page66:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == len(rules)
    values = {field["field_id"]: f"{index + 701}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-sk428mj-tax-table-page66-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yt428mj_tax_table_page89_cells_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_yt428mj_tax_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_yt428mj_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[88].get_text("text").split())
    assert len(fields) == 20 and len(rules) == 15
    assert {field["printed_identifier"] for field in fields} == {"2", "4", "6", "8"}
    assert {field["occurrence"] for field in fields} == {0, 1, 2, 3, 4}
    assert all(field["page_index"] == 88 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 88
               and rule["rule_text"] in source for rule in rules)
    line6 = next(rule for rule in rules if rule["rule_id"].endswith("bracket3-line6"))
    assert line6["condition_text"] in source
    assert line6["evidence"]["fixed_constants"] == (["10.9%"] if language == "en" else ["10,9 %"])

    database = tmp_path / f"t2203-yt428mj-tax-table-page89-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-yt428mj-tax-table-page89-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":yt428mj-tax-table-page89:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == len(rules)
    values = {field["field_id"]: f"{index + 801}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-yt428mj-tax-table-page89-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nu428mj_page100_tax_table_cells_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nu428mj_page100_candidates(pdf.read_bytes(), manifest["edition"], language)
    part5 = {"field_id": f"T2203:{manifest['edition']}:line:12:1:decimal", "page_index": 12}
    rules = extract_t2203_nu428mj_page100_rules(
        manifest["edition"], language, fields, [*fields, part5],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[99].get_text("text").split())
    assert len(fields) == 17 and len(rules) == 21
    assert {field["printed_identifier"] for field in fields} == {"2", "4", "6", "8", "9"}
    assert all(field["page_index"] == 99 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(field["evidence"]["preprinted_constants_excluded"]
               and field["evidence"]["printed_operators_excluded"] for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["rule_text"] in source for rule in rules)
    line9 = next(rule for rule in rules if rule["rule_id"].endswith(":bracket3-line9"))
    assert len(line9["input_field_ids"]) == 1 and line9["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nu428mj-page100:line:9:0:decimal"]
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line9-part5-transfer"))
    assert part5["field_id"] in transfer["output_field_ids"]
    assert transfer["evidence"]["transfer_target_field_ids"] == [part5["field_id"]]
    assert ("$54,707" if language == "en" else "54 707 $") in source

    database = tmp_path / f"t2203-nu428mj-page100-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nu428mj-page100-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nu428mj-page100:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == len(rules)
    stored_transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith(":line9-part5-transfer"))
    assert part5["field_id"] in {target["field_id"] for target in stored_transfer["static_field_targets"]
                                 if target["relationship"] == "output"}
    values = {field["field_id"]: f"{index + 1801}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nu428mj-page100-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nu428mj_page100_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nu428mj-page100-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nu428mj-page100-v1"]
    assert len(fields) == 17
    values = {field["field_id"]: f"{index + 2301}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nu428mj-page100-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 99, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 99, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-nu428mj-page100-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 34
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nus2mj_page101_spouse_transfer_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nus2mj_page101_candidates(pdf.read_bytes(), manifest["edition"], language)
    target = {"field_id": f"T2203:{manifest['edition']}:line_column:58640.12:0:decimal", "page_index": 10}
    rules = extract_t2203_nus2mj_page101_rules(manifest["edition"], language, fields, [*fields, target])
    with pymupdf.open(pdf) as document:
        source = " ".join(document[100].get_text("text").split())
    assert len(fields) == 14 and len(rules) == 15
    assert {field["printed_identifier"] for field in fields} == {
        "1", "2", "3", "4", "5", "6", "7-source", "7", "8", "9", "10", "11", "12", "13",
    }
    assert all(field["page_index"] == 100 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["rule_text"] in source for rule in rules)
    line7 = next(rule for rule in rules if rule["rule_id"].endswith(":line7-calculation"))
    assert line7["input_field_ids"] == [next(f["field_id"] for f in fields if f["printed_identifier"] == "7-source")]
    assert line7["evidence"]["fixed_constants"] == (["$54,707", "4%"] if language == "en" else ["54 707 $", "4 %"])
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line13"))
    assert target["field_id"] in transfer["output_field_ids"]

    database = tmp_path / f"t2203-nus2mj-page101-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nus2mj-page101-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nus2mj-page101:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 15
    stored_transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith(":line13"))
    assert target["field_id"] in {entry["field_id"] for entry in stored_transfer["static_field_targets"]
                                 if entry["relationship"] == "output"}
    values = {field["field_id"]: f"{index + 2701}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nus2mj-page101-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nus11mj_page102_tuition_schedule_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nus11mj_page102_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_nus11mj_page102_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[101].get_text("text").split())
    assert len(fields) == 14 and len(rules) == 11
    assert {field["printed_identifier"] for field in fields if field["printed_identifier"] is not None} == {
        "1", "2", "3", "4", "5", "6", "7", "8", "9", "10",
    }
    assert sum(field["printed_identifier"] is None for field in fields) == 4
    assert {field["value_type"] for field in fields} == {"decimal", "integer"}
    assert all(field["page_index"] == 101 and field["coordinate_space"] == "page_top_left_points"
               for field in fields)
    assert all(rule["rule_text"] in source and rule["logic_status"] == "written_only" for rule in rules)
    assert next(r for r in rules if r["rule_id"].endswith("line3-calculation"))["evidence"]["fixed_constants"] == (
        ["$120"] if language == "en" else ["120 $"])
    branch = next(rule for rule in rules if rule["rule_id"].endswith("box32005-branch"))
    assert branch["evidence"]["maximum_months"] == 12
    assert len(branch["input_field_ids"]) == 4 and len(branch["output_field_ids"]) == 4

    database = tmp_path / f"t2203-nus11mj-page102-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nus11mj-page102-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nus11mj-page102:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 11
    values = {field["field_id"]: (str(index % 11 + 1) if field["value_type"] == "integer"
                                  else f"{index + 3701}.25")
              for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nus11mj-page102-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nus11mj_page103_transfer_schedule_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    all_candidates = extract_t2203_nus11mj_page102_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    fields = extract_t2203_nus11mj_page103_candidates(pdf.read_bytes(), manifest["edition"], language)
    all_candidates.extend(fields)
    rules = extract_t2203_nus11mj_page103_rules(manifest["edition"], language, all_candidates)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[102].get_text("text").split())
    assert len(fields) == 12 and len(rules) == 11
    assert len([field for field in fields if field["printed_identifier"] is not None]) == 11
    assert sum(field["printed_identifier"] is None for field in fields) == 1
    assert all(field["page_index"] == 102 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["rule_text"] in source for rule in rules)
    line11 = next(rule for rule in rules if rule["rule_id"].endswith("line11-branch"))
    assert line11["input_field_ids"] == [next(field["field_id"] for field in fields
                                               if field["printed_identifier"] is None)]
    line14 = next(rule for rule in rules if rule["rule_id"].endswith("line14-lesser-of"))
    assert any(":nus11mj-page102:line:1:" in value for value in line14["input_field_ids"])
    assert next(rule for rule in rules if rule["rule_id"].endswith("line17-student-transfer"))[
        "evidence"]["transfer_destination"] == "T2203 Part 3 NU line 58560"
    assert next(rule for rule in rules if rule["rule_id"].endswith("line21-transfer"))[
        "evidence"]["transfer_destinations"] == ["T2203 Part 3 NU line 58600", "Schedule NU(S2)MJ line 5"]

    database = tmp_path / f"t2203-nus11mj-page103-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nus11mj-page103-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nus11mj-page103:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields if
                                                        field["extraction_method"] == "t2203-nus11mj-page103-v1"}
    assert len(stored_rules) == 11
    values = {field["field_id"]: f"{index + 4701}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nus11mj-page103-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nus2mj_page101_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nus2mj-page101-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nus2mj-page101-v1"]
    assert len(fields) == 14
    values = {field["field_id"]: f"{index + 3101}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nus2mj-page101-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 100, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 100, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-nus2mj-page101-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 28
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nus11mj_page102_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nus11mj-page102-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nus11mj-page102-v1"]
    assert len(fields) == 14
    values = {field["field_id"]: (str(index % 11 + 1) if field["value_type"] == "integer"
                                  else f"{index + 4101}.25")
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nus11mj-page102-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        if field["value_type"] == "integer":
            checks.append({"page_index": 101, "text": values[field["field_id"]], "bbox": [x0, y0, x1, y1]})
        else:
            whole, cents = values[field["field_id"]].split(".")
            divider = field["decimal_divider_x"]
            checks.extend([
                {"page_index": 101, "text": whole, "bbox": [x0, y0, divider, y1]},
                {"page_index": 101, "text": cents, "bbox": [divider, y0, x1, y1]},
            ])
    checks_path = tmp_path / f"t2203-nus11mj-page102-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    expected = 4 + 10 * 2
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == expected
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nus11mj_page103_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nus11mj-page103-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nus11mj-page103-v1"]
    assert len(fields) == 12
    values = {field["field_id"]: f"{index + 5101}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nus11mj-page103-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 102, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 102, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-nus11mj-page103-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 24
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page97_age_dependant_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nt428mj_page97_candidates(pdf.read_bytes(), manifest["edition"], language)
    targets = [
        {"field_id": f"T2203:{manifest['edition']}:line_column:{line}.11:0:decimal"}
        for line in ("58080", "58120", "58160", "58200")
    ]
    rules = extract_t2203_nt428mj_page97_rules(
        manifest["edition"], language, fields, [*fields, *targets],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[96].get_text("text").split())
    assert len(fields) == 21 and len(rules) == 27
    assert all(field["page_index"] == 96 and field["value_type"] == "decimal" and
               field["coordinate_space"] == "page_top_left_points" and
               field["decimal_divider_x"] is not None for field in fields)
    assert all(field["evidence"]["preprinted_constants_excluded"] for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["evidence"]["localized_source_text"]
               for rule in rules)
    assert ("$103,702" if language == "en" else "103 702 $") in source
    assert targets[0]["field_id"] in next(rule for rule in rules
                                          if rule["rule_id"].endswith(":age-transfer"))["output_field_ids"]
    assert targets[3]["field_id"] in next(rule for rule in rules
                                          if rule["rule_id"].endswith(":infirm-line6-transfer"))["output_field_ids"]

    database = tmp_path / f"t2203-nt428mj-page97-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page97-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nt428mj-page97:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 27
    values = {field["field_id"]: f"{index + 2201}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nt428mj-page97-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page97_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nt428mj-page97-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page97-v1"]
    assert len(fields) == 21
    values = {field["field_id"]: f"{index + 2401}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nt428mj-page97-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 96, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 96, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-nt428mj-page97-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 42
    assert all(len(page["matches"]) == 1 and page["matches"][0]["overlaps"]
               for page in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page98_caregiver_disability_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nt428mj_page98_candidates(data, manifest["edition"], language)
    destinations = [
        *extract_t2203_territorial_table_candidates(data, manifest["edition"], language),
        *extract_t2203_territorial_optional_rows(data, manifest["edition"], language),
    ]
    rules = extract_t2203_nt428mj_page98_rules(
        manifest["edition"], language, fields, destinations,
    )
    assert len(fields) == 26 and len(rules) == 30
    assert all(field["page_index"] == 97 and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None
               and field["evidence"]["printed_operators_excluded"] for field in fields)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    by_rule = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in rules}
    for line in ("58400", "58440", "58480"):
        transfer = by_rule[{"58400": "caregiver-transfer", "58440": "disability-self-transfer",
                            "58480": "disability-dependant-transfer"}[line]]
        assert f"T2203:{manifest['edition']}:line_column:{line}.11:0:decimal" in transfer["output_field_ids"]
    page = read_pdf_geometry(data, PdfiumBackend(), page_indices=(97,))[0]
    source = " ".join(page.text.split())
    assert all(rule["rule_text"] in source for rule in rules)
    assert all(("feuille de travail" in field["description"].casefold()) if language == "fr"
               else ("worksheet" in field["description"].casefold()) for field in fields)
    operators = [word for word in page.of_kind("word")
                 if word.text in {"–", "-", "=", "+", "×"}]
    for field in fields:
        x0, y0, x1, y1 = field["bbox"]
        assert x0 < x1 and y0 < y1
        assert not any(x0 < (word.bbox.left + word.bbox.right) / 2 < x1
                       and y0 < (word.bbox.top + word.bbox.bottom) / 2 < y1
                       for word in operators)
    assert ("Line 58480 – Disability amount transferred from a dependant" if language == "en"
            else "Ligne 58480 – Montant pour personnes handicapées transféré d'une personne à charge") in source

    database = tmp_path / f"t2203-nt428mj-page98-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page98-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nt428mj-page98:" in rule["rule_id"]]
    assert len(stored) == 26 and len(stored_rules) == 30
    for rule_key, line in (("caregiver-transfer", "58400"),
                           ("disability-self-transfer", "58440"),
                           ("disability-dependant-transfer", "58480")):
        rule = next(rule for rule in stored_rules if rule["rule_id"].endswith(":" + rule_key))
        assert any(target["field_id"].endswith(f":{line}.11:0:decimal")
                   and target["relationship"] == "output" for target in rule["static_field_targets"])
    values = {field["field_id"]: f"{index + 2501}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nt428mj-page98-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page99_medical_dividend_political_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nt428mj_page99_candidates(data, manifest["edition"], language)
    dividend_destination = extract_t2203_nt428mj_page94_dividend_candidate(
        data, manifest["edition"], language,
    )
    part4_political = extract_t2203_nt428mj_page94_political_candidates(
        data, manifest["edition"], language,
    )
    part3 = [*extract_t2203_territorial_table_candidates(data, manifest["edition"], language),
             *extract_t2203_territorial_optional_rows(data, manifest["edition"], language)]
    rules = extract_t2203_nt428mj_page99_rules(
        manifest["edition"], language, fields,
        [*dividend_destination, *part4_political, *part3],
    )
    assert len(fields) == 23 and len(rules) == 29
    assert sum(field["section_id"] == "NT428MJ-medical_ME" for field in fields) == 3
    assert sum(field["section_id"] == "NT428MJ-medical_58729" for field in fields) == 10
    assert sum(field["section_id"] == "NT428MJ-dividend_line13" for field in fields) == 6
    assert sum(field["section_id"] == "NT428MJ-political_line32" for field in fields) == 4
    assert all(field["page_index"] == 98 and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None
               and field["evidence"]["preprinted_constants_excluded"]
               and field["evidence"]["printed_operators_excluded"] for field in fields)
    by_rule = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in rules}
    assert f"T2203:{manifest['edition']}:line_column:ME.11:0:decimal" in by_rule["medical-me-transfer"]["output_field_ids"]
    assert f"T2203:{manifest['edition']}:line_column:58729.11:0:decimal" in by_rule["medical-dependants-transfer"]["output_field_ids"]
    assert f"T2203:{manifest['edition']}:nt428mj-page94:line:13:0:decimal" in by_rule["dividend-transfer"]["output_field_ids"]
    assert f"T2203:{manifest['edition']}:nt428mj-page94:line:32:0:decimal" in by_rule["political-transfer"]["output_field_ids"]
    assert f"T2203:{manifest['edition']}:nt428mj-page94:line:32:0:decimal" in by_rule["political-low-contribution"]["output_field_ids"]
    assert f"T2203:{manifest['edition']}:nt428mj-page94:line:32:0:decimal" in by_rule["political-high-contribution"]["output_field_ids"]
    assert f"T2203:{manifest['edition']}:nt428mj-page94:line:31:0:decimal" in by_rule["political-source"]["input_field_ids"]
    with pymupdf.open(pdf) as document:
        page = document[98]
        source = " ".join(page.get_text("text").split())
        assert all(rule["rule_text"] in source for rule in rules)
        operators = [word for word in page.get_text("words") if word[4] in {"–", "-", "=", "+", "×"}]
        for field in fields:
            x0, y0, x1, y1 = field["bbox"]
            assert x0 < x1 and y0 < y1
            assert not any(x0 < (word[0] + word[2]) / 2 < x1
                           and y0 < (word[1] + word[3]) / 2 < y1 for word in operators)

    database = tmp_path / f"t2203-nt428mj-page99-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page99-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nt428mj-page99:" in rule["rule_id"]]
    assert len(stored) == 23 and len(stored_rules) == 29
    for rule_key, target_suffix in (("medical-me-transfer", "line_column:ME.11:0:decimal"),
                                    ("medical-dependants-transfer", "line_column:58729.11:0:decimal"),
                                    ("dividend-transfer", "nt428mj-page94:line:13:0:decimal"),
                                    ("political-transfer", "nt428mj-page94:line:32:0:decimal")):
        rule = next(rule for rule in stored_rules if rule["rule_id"].endswith(":" + rule_key))
        assert any(target["field_id"].endswith(target_suffix)
                   and target["relationship"] == "output" for target in rule["static_field_targets"])
    political_source = next(rule for rule in stored_rules if rule["rule_id"].endswith(":political-source"))
    assert any(target["field_id"].endswith("nt428mj-page94:line:31:0:decimal")
               and target["relationship"] == "input" for target in political_source["static_field_targets"])
    for rule_key in ("political-low-contribution", "political-high-contribution"):
        branch = next(rule for rule in stored_rules if rule["rule_id"].endswith(":" + rule_key))
        assert any(target["field_id"].endswith("nt428mj-page94:line:32:0:decimal")
                   and target["relationship"] == "output" for target in branch["static_field_targets"])
    values = {field["field_id"]: f"{index + 3101}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nt428mj-page99-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page99_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nt428mj-page99-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page99-v1"]
    assert len(fields) == 23
    values = {field["field_id"]: f"{index + 4101}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nt428mj-page99-pdfjs-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0,y0,x1,y1 = (field[key] for key in ("x0","y0","x1","y1"))
        divider = field["decimal_divider_x"]
        checks.extend([{"page_index":98,"text":whole,"bbox":[x0,y0,divider,y1]},
                       {"page_index":98,"text":cents,"bbox":[divider,y0,x1,y1]}])
    checks_path = tmp_path / f"t2203-nt428mj-page99-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 46
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page98_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nt428mj-page98-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page98-v1"]
    assert len(fields) == 26
    values = {field["field_id"]: f"{index + 2701}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nt428mj-page98-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([{"page_index": 97, "text": whole, "bbox": [x0, y0, divider, y1]},
                       {"page_index": 97, "text": cents, "bbox": [divider, y0, x1, y1]}])
    checks_path = tmp_path / f"t2203-nt428mj-page98-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 52
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yt428mj_tax_table_page89_is_located_by_pdfjs_text_layer(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-yt428mj-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(
        database, "T2203", language, manifest["edition"],
    )["artifacts"][0]["static_field_candidates"]
        if field["extraction_method"] == "t2203-yt428mj-tax-table-page89-v1"]
    assert len(fields) == 20
    values = {field["field_id"]: f"{index + 901}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-yt428mj-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 88, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 88, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-yt428mj-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 40
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yt428mj_page90_continuation_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_yt428mj_page90_candidates(data, manifest["edition"], language)
    part5_target = {
        "field_id": f"T2203:{manifest['edition']}:line:10:1:decimal", "page_index": 12,
    }
    rules = extract_t2203_yt428mj_page90_rules(
        manifest["edition"], language, fields, [*fields, part5_target],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[89].get_text("text").split())
    assert len(fields) == 18 and len(rules) == 18
    assert {field["printed_identifier"] for field in fields} == {
        "31", "32", "33", "34", "35", "36", "37", "38", "39",
        "40", "41", "42", "43", "44", "45", "46", "47", "48",
    }
    assert all(field["page_index"] == 89 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 89
               and rule["rule_text"] in source for rule in rules)
    line48 = next(rule for rule in rules if rule["rule_id"].endswith(":line48"))
    assert len(line48["input_field_ids"]) == 2 and line48["output_field_ids"]
    assert part5_target["field_id"] in line48["output_field_ids"]

    database = tmp_path / f"t2203-yt428mj-page90-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-yt428mj-page90-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":yt428mj-page90:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == len(rules)
    stored_line48 = next(rule for rule in stored_rules if rule["rule_id"].endswith(":line48"))
    assert part5_target["field_id"] in {
        target["field_id"] for target in stored_line48["static_field_targets"]
        if target["relationship"] == "output"
    }
    values = {field["field_id"]: f"{index + 1001}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-yt428mj-page90-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yt428mj_page90_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-yt428mj-page90-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(
        database, "T2203", language, manifest["edition"],
    )["artifacts"][0]["static_field_candidates"]
        if field["extraction_method"] == "t2203-yt428mj-page90-v1"]
    assert len(fields) == 18
    values = {field["field_id"]: f"{index + 1101}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-yt428mj-page90-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 89, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 89, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-yt428mj-page90-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 36
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yts2mj_page91_spouse_transfer_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_yts2mj_candidates(data, manifest["edition"], language)
    target = {
        "field_id": f"T2203:{manifest['edition']}:line_column:58640.10:0:decimal",
        "page_index": 10,
    }
    rules = extract_t2203_yts2mj_rules(manifest["edition"], language, fields, [*fields, target])
    with pymupdf.open(pdf) as document:
        source = " ".join(document[90].get_text("text").split())
    assert len(fields) == 14 and len(rules) == 14
    assert {field["printed_identifier"] for field in fields} == {
        "1", "2", "3", "4", "5", "6", "7-source", "7", "8", "9", "10", "11", "12", "13",
    }
    assert all(field["page_index"] == 90 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 90
               and rule["rule_text"] in source for rule in rules)
    line13 = next(rule for rule in rules if rule["rule_id"].endswith(":line13"))
    assert target["field_id"] in line13["output_field_ids"]

    database = tmp_path / f"t2203-yts2mj-page91-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-yts2mj-page91-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":yts2mj:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == len(rules)
    stored_line13 = next(rule for rule in stored_rules if rule["rule_id"].endswith(":line13"))
    assert target["field_id"] in {
        item["field_id"] for item in stored_line13["static_field_targets"]
        if item["relationship"] == "output"
    }
    values = {field["field_id"]: f"{index + 1201}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-yts2mj-page91-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yts2mj_page91_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-yts2mj-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(
        database, "T2203", language, manifest["edition"],
    )["artifacts"][0]["static_field_candidates"]
        if field["extraction_method"] == "t2203-yts2mj-page91-v1"]
    assert len(fields) == 14
    values = {field["field_id"]: f"{index + 1301}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-yts2mj-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 90, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 90, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-yts2mj-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 28
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yts11mj_page92_tuition_transfer_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_yts11mj_page92_candidates(data, manifest["edition"], language)
    related = [
        *extract_t2203_territorial_table_candidates(data, manifest["edition"], language),
        *extract_t2203_territorial_optional_rows(data, manifest["edition"], language),
        {"field_id": f"T2203:{manifest['edition']}:yts2mj:line:5:0:decimal", "page_index": 90},
    ]
    territorial_subtotals, _ = extract_t2203_central_s11mj_subtotals(
        data, manifest["edition"], language, related, page_index=10,
    )
    related.extend(territorial_subtotals)
    rules = extract_t2203_yts11mj_page92_rules(
        manifest["edition"], language, fields, [*fields, *related],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[91].get_text("text").split())
    assert len(fields) == 17 and len(rules) == 20
    assert all(field["page_index"] == 91 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 91
               and rule["rule_text"] in source for rule in rules)
    student_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":student-transfer"))
    designated_transfer = next(rule for rule in rules if rule["rule_id"].endswith(":designated-transfer"))
    line7 = next(rule for rule in rules if rule["rule_id"].endswith(":line7"))
    assert line7["input_field_ids"] == [
        f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.10:0:decimal"
    ]
    assert f"T2203:{manifest['edition']}:line_column:58560.10:0:decimal" in student_transfer["output_field_ids"]
    assert f"T2203:{manifest['edition']}:line_column:58600.10:0:decimal" in designated_transfer["output_field_ids"]
    assert f"T2203:{manifest['edition']}:yts2mj:line:5:0:decimal" in designated_transfer["output_field_ids"]

    database = tmp_path / f"t2203-yts11mj-page92-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-yts11mj-page92-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":yts11mj-page92:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == len(rules)
    persisted_line7 = next(rule for rule in stored_rules if rule["rule_id"].endswith(":line7"))
    assert any(item["field_id"].endswith(":worksheet_result:subtotal_s11mj.10:0:decimal")
               for item in persisted_line7["static_field_targets"] if item["relationship"] == "input")
    for suffix, targets in ((":student-transfer", {"58560.10"}),
                            (":designated-transfer", {"58600.10", "yts2mj:line:5"})):
        rule = next(rule for rule in stored_rules if rule["rule_id"].endswith(suffix))
        persisted = {item["field_id"] for item in rule["static_field_targets"]
                     if item["relationship"] == "output"}
        assert all(any(target in field_id for field_id in persisted) for target in targets)
    values = {field["field_id"]: f"{index + 1401}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-yts11mj-page92-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yt428mj_page93_medical_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_yt428mj_page93_medical_candidates(data, manifest["edition"], language)
    destinations = extract_t2203_territorial_optional_rows(data, manifest["edition"], language)
    rules = extract_t2203_yt428mj_page93_medical_rules(
        manifest["edition"], language, fields, [*fields, *destinations],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[92].get_text("text").split())
    assert len(fields) == 3 and len(rules) == 4
    assert all(field["page_index"] == 92 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 92
               and rule["rule_text"] in source for rule in rules)
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line3-transfer"))
    assert f"T2203:{manifest['edition']}:line_column:ME.10:0:decimal" in transfer["output_field_ids"]

    database = tmp_path / f"t2203-yt428mj-page93-medical-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-yt428mj-page93-medical-v1"]
    me_destination = next(field for field in artifact["static_field_candidates"]
                          if field["field_id"].endswith(":line_column:ME.10:0:decimal"))
    stored_rules = [rule for rule in contract["rules"]
                    if ":yt428mj-page93-medical:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert me_destination["page_index"] == 10
    assert len(stored_rules) == len(rules)
    persisted = {target["field_id"] for rule in stored_rules
                 for target in rule["static_field_targets"] if target["relationship"] == "output"}
    assert me_destination["field_id"] in persisted

    writable = [*stored, me_destination]
    values = {field["field_id"]: f"{index + 901}.25" for index, field in enumerate(writable)}
    output = tmp_path / f"t2203-yt428mj-page93-medical-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page94_political_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nt428mj_page94_political_candidates(data, manifest["edition"], language)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[93].get_text("text").split())
    destination = f"T2203:{manifest['edition']}:line:11:1:decimal"
    related = [{"field_id": destination}]
    rules = extract_t2203_nt428mj_page94_political_rules(
        manifest["edition"], language, fields, [*fields, *related],
    )
    assert len(fields) == 3 and len(rules) == 4
    assert all(field["page_index"] == 93 and field["value_type"] == "decimal" for field in fields)
    assert [field["decimal_divider_x"] for field in fields] == [None, 552.0, 552.0]
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 93
               and rule["rule_text"] in source for rule in rules)
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line33-part5-transfer"))
    assert destination in transfer["output_field_ids"]
    assert "30" in next(rule for rule in rules if rule["rule_id"].endswith(":line33-zero-floor"))[
        "evidence"]["unmapped_input_identifiers"]

    database = tmp_path / f"t2203-nt428mj-page94-political-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page94-political-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":nt428mj-page94-political:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 4
    persisted = {target["field_id"] for rule in stored_rules
                 for target in rule["static_field_targets"] if target["relationship"] == "output"}
    assert destination in persisted
    target = next(field for field in artifact["static_field_candidates"] if field["field_id"] == destination)
    writable = [*stored, target]
    values = {field["field_id"]: f"{index + 611}.25" for index, field in enumerate(writable)}
    output = tmp_path / f"t2203-nt428mj-page94-political-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yts11mj_page92_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-yts11mj-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(
        database, "T2203", language, manifest["edition"],
    )["artifacts"][0]["static_field_candidates"]
        if field["extraction_method"] == "t2203-yts11mj-page92-v1"]
    assert len(fields) == 17
    values = {field["field_id"]: f"{index + 1501}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-yts11mj-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": 91, "text": whole, "bbox": [x0, y0, divider, y1]},
            {"page_index": 91, "text": cents, "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-yts11mj-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 34
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_yt428mj_page93_medical_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-yt428mj-page93-medical-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(
        database, "T2203", language, manifest["edition"],
    )["artifacts"][0]["static_field_candidates"]
        if field["extraction_method"] == "t2203-yt428mj-page93-medical-v1"
        or field["field_id"].endswith(":line_column:ME.10:0:decimal")]
    assert len(fields) == 4
    values = {field["field_id"]: f"{index + 1201}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-yt428mj-page93-medical-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0, y0, x1, y1 = (field[key] for key in ("x0", "y0", "x1", "y1"))
        divider = field["decimal_divider_x"]
        checks.extend([
            {"page_index": field["page_index"], "text": whole,
             "bbox": [x0, y0, divider, y1]},
            {"page_index": field["page_index"], "text": cents,
             "bbox": [divider, y0, x1, y1]},
        ])
    checks_path = tmp_path / f"t2203-yt428mj-page93-medical-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 8
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nt428mj_page94_political_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nt428mj-page94-political-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    artifact = describe_form(database, "T2203", language, manifest["edition"])["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nt428mj-page94-political-v1"
              or field["field_id"] == f"T2203:{manifest['edition']}:line:11:1:decimal"]
    assert len(fields) == 4
    values = {field["field_id"]: f"{index + 712}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nt428mj-page94-political-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        value = values[field["field_id"]]
        divider = field["decimal_divider_x"]
        if divider is None:
            checks.append({"page_index": field["page_index"], "text": value,
                           "bbox": [field["x0"], field["y0"], field["x1"], field["y1"]]})
        else:
            whole, cents = value.split(".")
            checks.extend([
                {"page_index": field["page_index"], "text": whole,
                 "bbox": [field["x0"], field["y0"], divider, field["y1"]]},
                {"page_index": field["page_index"], "text": cents,
                 "bbox": [divider, field["y0"], field["x1"], field["y1"]]},
            ])
    checks_path = tmp_path / f"t2203-nt428mj-page94-political-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 7
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nts11mj_page96_tuition_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nts11mj_page96_candidates(pdf.read_bytes(), manifest["edition"], language)
    targets = [
        {"field_id": f"T2203:{manifest['edition']}:line_column:58560.11:0:decimal"},
        {"field_id": f"T2203:{manifest['edition']}:line_column:58600.11:0:decimal"},
        {"field_id": f"T2203:{manifest['edition']}:nts2mj:line:4:0:decimal"},
        {"field_id": f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.11:0:decimal"},
    ]
    rules = extract_t2203_nts11mj_page96_rules(
        manifest["edition"], language, fields, [*fields, *targets],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[95].get_text("text").split())
    assert len(fields) == 20 and len(rules) == 22
    assert sum(field["value_type"] == "integer" for field in fields) == 2
    assert all(field["page_index"] == 95 and field["coordinate_space"] ==
               "page_top_left_points" for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["evidence"]["localized_source_text"]
               for rule in rules)
    assert all(any(token.casefold() in source.casefold() for token in
                   (rule["evidence"]["fixed_constants"] + [str(line) for line in rule["evidence"]["printed_lines"]]))
               for rule in rules)
    assert targets[0]["field_id"] in next(rule for rule in rules if rule["rule_id"].endswith(":student-transfer"))["output_field_ids"]
    designated = next(rule for rule in rules if rule["rule_id"].endswith(":designated-transfer"))
    assert all(target["field_id"] in designated["output_field_ids"] for target in targets[1:3])

    database = tmp_path / f"t2203-nts11mj-page96-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nts11mj-page96-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":nts11mj-page96:" in rule["rule_id"]]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    assert len(stored_rules) == 22
    values = {field["field_id"]: (str(index + 1) if field["value_type"] == "integer"
                                   else f"{index + 1201}.25")
              for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-nts11mj-page96-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nts11mj_page96_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nts11mj-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-nts11mj-page96-v1"]
    assert len(fields) == 20
    values = {field["field_id"]: (str(index + 11) if field["value_type"] == "integer"
                                   else f"{index + 1401}.25")
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nts11mj-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        value = values[field["field_id"]]
        bbox = [field[key] for key in ("x0", "y0", "x1", "y1")]
        if field["value_type"] == "integer":
            checks.append({"page_index": 95, "text": value, "bbox": bbox})
        else:
            whole, cents = value.split(".")
            divider = field["decimal_divider_x"]
            checks.extend([
                {"page_index": 95, "text": whole, "bbox": [bbox[0], bbox[1], divider, bbox[3]]},
                {"page_index": 95, "text": cents, "bbox": [divider, bbox[1], bbox[2], bbox[3]]},
            ])
    checks_path = tmp_path / f"t2203-nts11mj-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 38
    assert all(len(page["matches"]) == 1 and page["matches"][0]["overlaps"]
               for page in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nts2mj_page95_spouse_transfer_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nts2mj_page95_candidates(pdf.read_bytes(), manifest["edition"], language)
    target = {"field_id": f"T2203:{manifest['edition']}:line_column:58640.11:0:decimal", "page_index": 10}
    rules = extract_t2203_nts2mj_page95_rules(manifest["edition"], language, fields, [*fields, target])
    with pymupdf.open(pdf) as document:
        source = " ".join(document[94].get_text("text").split())
    assert len(fields) == len(rules) == 13
    assert {f["printed_identifier"] for f in fields} == {
        "1", "2", "3", "4", "5", "6-source", "6", "7", "8", "9", "10", "11", "12",
    }
    assert all(f["page_index"] == 94 and f["value_type"] == "decimal" and
               f["decimal_divider_x"] is not None for f in fields)
    assert all(r["logic_status"] == "written_only" and r["source_page_index"] == 94 and
               r["rule_text"] in source for r in rules)
    line12 = next(r for r in rules if r["rule_id"].endswith(":line12"))
    assert target["field_id"] in line12["output_field_ids"]

    database = tmp_path / f"t2203-nts2mj-page95-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [f for f in contract["artifacts"][0]["static_field_candidates"]
              if f["extraction_method"] == "t2203-nts2mj-page95-v1"]
    stored_rules = [r for r in contract["rules"] if ":nts2mj:" in r["rule_id"]]
    assert {f["field_id"] for f in stored} == {f["field_id"] for f in fields}
    assert len(stored_rules) == len(rules)
    stored_line12 = next(r for r in stored_rules if r["rule_id"].endswith(":line12"))
    assert target["field_id"] in {item["field_id"] for item in stored_line12["static_field_targets"]
                                  if item["relationship"] == "output"}
    values = {f["field_id"]: f"{i + 1501}.25" for i, f in enumerate(stored)}
    output = tmp_path / f"t2203-nts2mj-page95-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nts2mj_page95_is_located_by_pdfjs_text_layer(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-nts2mj-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [f for f in describe_form(database, "T2203", language, manifest["edition"])
              ["artifacts"][0]["static_field_candidates"]
              if f["extraction_method"] == "t2203-nts2mj-page95-v1"]
    assert len(fields) == 13
    values = {f["field_id"]: f"{i + 1601}.25" for i, f in enumerate(fields)}
    output = tmp_path / f"t2203-nts2mj-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks = []
    for field in fields:
        whole, cents = values[field["field_id"]].split(".")
        x0,y0,x1,y1=(field[k] for k in ("x0","y0","x1","y1"))
        divider=field["decimal_divider_x"]
        checks.extend([{"page_index":94,"text":whole,"bbox":[x0,y0,divider,y1]},
                       {"page_index":94,"text":cents,"bbox":[divider,y0,x1,y1]}])
    checks_path=tmp_path/f"t2203-nts2mj-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks),encoding="utf-8")
    rendered=subprocess.run(["node","check_static_text.mjs","--pdf",str(output),"--checks-json",str(checks_path)],
        cwd=ROOT/"tools/pdfjs-xfa-renderer",capture_output=True,text=True,check=False)
    assert rendered.returncode==0,rendered.stderr+rendered.stdout
    report=json.loads(rendered.stdout)
    assert report["renderer"]=="pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"])==26
    assert all(len(item["matches"])==1 and item["matches"][0]["overlaps"] for item in report["pages"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sk428mj_tax_payable_and_dependent_children_page67_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    amounts = extract_t2203_sk428mj_tax_payable_candidates(data, manifest["edition"], language)
    amount_rules = extract_t2203_sk428mj_tax_payable_rules(
        manifest["edition"], language, amounts, [*amounts,
            {"field_id": f"T2203:{manifest['edition']}:line:7:1:decimal"}],
    )
    children = extract_t2203_sk428mj_dependent_children_candidates(
        data, manifest["edition"], language,
    )
    child_rules = extract_t2203_sk428mj_dependent_children_rules(
        manifest["edition"], language, children,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[66].get_text("text").split())
    assert len(amounts) == 14 and len(amount_rules) == 15
    assert len(children) == 12 and len(child_rules) == 1
    assert {field["printed_identifier"] for field in amounts} == {
        str(line) for line in range(33, 47)
    }
    assert all(field["page_index"] == 66 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in amounts)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 66
               for rule in amount_rules)
    assert all(rule["rule_text"] in source for rule in amount_rules)
    rule_by_key = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in amount_rules}
    field_by_line = {field["printed_identifier"]: field for field in amounts}
    assert field_by_line["34"]["evidence"]["box_number"] == "63554"
    assert field_by_line["39"]["evidence"]["box_number"] == "63557"
    assert field_by_line["43"]["evidence"]["box_number"] == "63640"
    assert rule_by_key["line35-political-credit"]["evidence"]["fixed_constants"] == [
        "maximum $650" if language == "en" else "maximum 650 $",
    ]
    assert rule_by_key["line37-source"]["condition_text"] == (
        "Residents of Saskatchewan only" if language == "en"
        else "Résidents de la Saskatchewan seulement"
    )
    assert rule_by_key["line43-source"]["condition_text"] == rule_by_key["line37-source"]["condition_text"]
    assert rule_by_key["line46-zero-floor"]["input_field_ids"] == [
        field_by_line["44"]["field_id"], field_by_line["45"]["field_id"],
    ]
    assert amount_rules[-1]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line:7:1:decimal",
    ]
    assert {field["evidence"]["table_row"] for field in children} == {1, 2}
    assert {field["evidence"]["table_column"] for field in children} == {
        "name", "relationship", "year", "month", "day", "sin",
    }
    assert all(field["value_type"] == "text" and field["evidence"]["preserve_as_text"]
               for field in children)
    assert children[-1]["evidence"]["optional"] is True
    assert child_rules[0]["logic_status"] == "written_only"
    assert child_rules[0]["rule_text"] in source

    database = tmp_path / f"t2203-sk428mj-page67-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] in {
                  "t2203-sk428mj-tax-payable-page67-v1",
                  "t2203-sk428mj-dependent-children-page67-v1",
              }]
    rules = [rule for rule in contract["rules"] if ":sk428mj-tax-payable-page67:" in rule["rule_id"]
             or ":sk428mj-dependent-children-page67:" in rule["rule_id"]]
    assert len(stored) == 26
    assert len(rules) == 16
    values = {field["field_id"]: (f"{index + 801}.25" if field["value_type"] == "decimal"
                                  else f"child-{index + 1:02d}")
              for index, field in enumerate(stored)}
    # SIN is a textual identifier; leading zeroes must survive the static-PDF roundtrip.
    sin = next(field["field_id"] for field in stored
               if field["extraction_method"] == "t2203-sk428mj-dependent-children-page67-v1"
               and field["evidence"]["table_column"] == "sin" and field["evidence"]["table_row"] == 1)
    values[sin] = "001234567"
    output = tmp_path / f"t2203-sk428mj-page67-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sks2mj_page68_spouse_transfer_and_part3_link_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_sks2mj_page68_candidates(pdf.read_bytes(), manifest["edition"], language)
    part3 = {"field_id": f"T2203:{manifest['edition']}:line_column:58640.7:0:decimal"}
    rules = extract_t2203_sks2mj_page68_rules(
        manifest["edition"], language, fields, [part3],
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[67].get_text("text").split())
    assert len(fields) == 14 and len(rules) == 19
    assert {field["printed_identifier"] for field in fields} == {str(n) for n in range(1, 14)}
    assert all(field["page_index"] == 67 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 67
               and rule["rule_text"] in source for rule in rules)
    by_key = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in rules}
    assert by_key["line4-source"]["evidence"]["fixed_constants"] == [
        "maximum $1,000" if language == "en" else "maximum 1 000 $",
    ]
    line7_occurrences = {field["occurrence"] for field in fields if field["printed_identifier"] == "7"}
    assert line7_occurrences == {0, 1}
    source_field = next(field for field in fields
                        if field["printed_identifier"] == "7" and field["occurrence"] == 0)
    result_field = next(field for field in fields
                        if field["printed_identifier"] == "7" and field["occurrence"] == 1)
    assert by_key["line7-sk428-line8-source"]["output_field_ids"] == [source_field["field_id"]]
    assert by_key["line7-divide-by-10_5-percent"]["input_field_ids"] == [source_field["field_id"]]
    assert by_key["line7-divide-by-10_5-percent"]["output_field_ids"] == [result_field["field_id"]]
    assert by_key["line12-zero-floor"]["input_field_ids"][0] == result_field["field_id"]
    assert by_key["line6-sum"]["input_field_ids"] == [
        next(f["field_id"] for f in fields if f["printed_identifier"] == str(n))
        for n in range(1, 6)
    ]
    assert by_key["line13-zero-floor"]["input_field_ids"] == [
        next(f["field_id"] for f in fields if f["printed_identifier"] == n) for n in ("6", "12")
    ]
    assert by_key["line13-part3-transfer"]["output_field_ids"] == [part3["field_id"]]

    database = tmp_path / f"t2203-sks2mj-page68-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-sks2mj-page68-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":sks2mj-page68:" in rule["rule_id"]]
    assert len(stored) == 14 and len(stored_rules) == 19
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith("line13-part3-transfer"))
    assert {(target["field_id"], target["relationship"])
            for target in transfer["static_field_targets"]} == {
                (next(field["field_id"] for field in stored if field["printed_identifier"] == "13"), "input"),
                (part3["field_id"], "output"),
            }
    values = {field["field_id"]: f"{index + 1501}.25" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-sks2mj-page68-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sks11mj_page69_tuition_branch_and_part3_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_sks11mj_page69_candidates(data, manifest["edition"], language)
    central = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    subtotals, subtotal_rules = extract_t2203_central_s11mj_subtotals(
        data, manifest["edition"], language, central, page_index=6,
    )
    rules = extract_t2203_sks11mj_page69_rules(
        manifest["edition"], language, fields, [*central, *subtotals],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[68]
        source = " ".join(page.get_text("text").split())
        visible_cells = [
            " ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
            for field in fields
        ]
    assert len(fields) == 6 and len(rules) == 11
    assert {field["printed_identifier"] for field in fields} == {"1", "2", "3", "4", "5"}
    assert {field["occurrence"] for field in fields if field["printed_identifier"] == "2"} == {0, 1}
    assert all(field["page_index"] == 68 and field["decimal_divider_x"] is not None
               for field in fields)
    assert all(rule["rule_text"] in source for rule in rules)
    assert all(visible not in {"-", "–", "−", "="} for visible in visible_cells)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 68
               for rule in rules)
    assert all(rule["logic_status"] == "written_only" for rule in subtotal_rules)
    by_key = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in rules}
    source_field = next(field for field in fields
                        if field["printed_identifier"] == "2" and field["occurrence"] == 0)
    result_field = next(field for field in fields
                        if field["printed_identifier"] == "2" and field["occurrence"] == 1)
    assert by_key["line2-sk428mj-source"]["output_field_ids"] == [source_field["field_id"]]
    assert by_key["line2-divide-by-rate"]["input_field_ids"] == [source_field["field_id"]]
    assert by_key["line2-divide-by-rate"]["output_field_ids"] == [result_field["field_id"]]
    assert by_key["line3-part3-subtotal"]["input_field_ids"] == [
        f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.7:0:decimal"]
    assert by_key["line5-part3-transfer"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58560.7:0:decimal"]

    database = tmp_path / f"t2203-sks11mj-page69-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    resolved = resolve_static_identity(pdf, database, backend=PdfiumBackend())
    assert resolved[1:] == ("T2203", manifest["edition"], language)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-sks11mj-page69-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":sks11mj-page69:" in rule["rule_id"]]
    assert len(stored) == 6 and len(stored_rules) == 11
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith("line5-part3-transfer"))
    assert {(target["field_id"], target["relationship"])
            for target in transfer["static_field_targets"]} == {
                (next(field["field_id"] for field in stored if field["printed_identifier"] == "5"), "input"),
                (f"T2203:{manifest['edition']}:line_column:58560.7:0:decimal", "output"),
            }
    values = {field["field_id"]: f"{index + 1701}.45" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-sks11mj-page69-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    pdfium_readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
        backend=PdfiumBackend(),
    )
    assert {field["field_id"]: field["value"] for field in pdfium_readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix", "row_count", "total_count"),
                         [("en", "e", 21, 109), ("fr", "f", 24, 124)])
def test_t2203_sks12mj_page70_receipt_grid_and_credit_roundtrip(
    tmp_path, language, suffix, row_count, total_count,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_sks12mj_page70_candidates(data, manifest["edition"], language)
    central = extract_t2203_western_special_rows(data, manifest["edition"], language)
    rules = extract_t2203_sks12mj_page70_rules(
        manifest["edition"], language, fields, central,
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[69]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
    receipt_fields = [field for field in fields if field["section_id"] == "SK(S12)MJ-receipts"]
    assert len(fields) == total_count == row_count * 5 + 4
    assert len(receipt_fields) == row_count * 5
    assert {field["value_type"] for field in receipt_fields} == {"text", "decimal"}
    assert {field["evidence"]["row"] for field in receipt_fields} == set(range(1, row_count + 1))
    assert all(field["page_index"] == 69 and field["label_bbox"]
               and field["coordinate_space"] == "page_top_left_points" for field in fields)
    assert all(text not in {"+", "−", "–", "="} for text in visible)
    assert len(rules) == 9 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["rule_text"] in source for rule in rules)
    by_suffix = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in rules}
    amount_ids = [field["field_id"] for field in receipt_fields
                  if field["printed_identifier"].endswith("-amount")]
    assert by_suffix["line1-receipt-total"]["input_field_ids"] == amount_ids
    assert by_suffix["line3-base-amount"]["evidence"]["fixed_constants"]
    assert by_suffix["line5-zero-floor"]["input_field_ids"] == [
        next(field["field_id"] for field in fields if field.get("printed_identifier") == "3"),
        next(field["field_id"] for field in fields if field.get("printed_identifier") == "4"),
    ]
    assert by_suffix["line5-part3-transfer"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58340.4:0:decimal"]

    database = tmp_path / f"t2203-sks12mj-page70-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-sks12mj-page70-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":sks12mj-page70:" in rule["rule_id"]]
    assert len(stored) == total_count and len(stored_rules) == 9
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith("line5-part3-transfer"))
    assert {(target["field_id"], target["relationship"])
            for target in transfer["static_field_targets"]} == {
        (next(field["field_id"] for field in stored if field.get("printed_identifier") == "5"), "input"),
        (f"T2203:{manifest['edition']}:line_column:58340.4:0:decimal", "output"),
    }
    values = {}
    for field in stored:
        if ":receipt:row:" in field["field_id"]:
            row = field["evidence"]["row"]
            key = field["printed_identifier"].rsplit("-", 1)[-1]
            values[field["field_id"]] = ({"date": "2025-02-15", "supplier": f"Vendor {row}",
                                          "gst_hst": "123456789RT0001", "description": "Roof repair",
                                          "amount": f"{row + 100}.25"}[key])
        else:
            values[field["field_id"]] = "1500.25"
    output = tmp_path / f"t2203-sks12mj-page70-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sk428mj_page71_worksheets_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_sk428mj_page71_candidates(data, manifest["edition"], language)
    western, _ = extract_t2203_western_additional_inputs(data, manifest["edition"], language)
    western_table = extract_t2203_western_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_sk428mj_page71_rules(
        manifest["edition"], language, fields, [*western, *western_table],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[70]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
    assert len(fields) == 21 and len(rules) == 25
    assert {field["section_id"] for field in fields} == {"58080", "58120", "58160", "58200"}
    infirm = [field for field in fields if field["section_id"] == "58200"]
    assert len(infirm) == 13
    assert {(field["printed_identifier"], field["occurrence"]) for field in infirm} == {
        (step, occurrence) for step in ("2", "3", "4", "5") for occurrence in range(3)
    } | {("6", 0)}
    assert all(field["page_index"] == 70 and field["label_bbox"]
               and field["coordinate_space"] == "page_top_left_points" for field in fields)
    assert all(text not in {"+", "−", "–", "×", "="} for text in visible)
    assert all(rule["rule_text"] in source and rule["logic_status"] == "written_only" for rule in rules)
    assert {rule["output_field_ids"][0] for rule in rules if rule["rule_id"].endswith("transfer")} == {
        f"T2203:{manifest['edition']}:line_column:{line}.4:0:decimal"
        for line in ("58080", "58120", "58160", "58200")
    }

    database = tmp_path / f"t2203-sk428mj-page71-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-sk428mj-page71-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":sk428mj-page71:" in rule["rule_id"]]
    assert len(stored) == 21 and len(stored_rules) == 25
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith("infirm-transfer"))
    assert {(target["field_id"], target["relationship"])
            for target in transfer["static_field_targets"]} == {
        (next(field["field_id"] for field in stored
              if ":sk428mj-page71:58200:6:" in field["field_id"]), "input"),
        (f"T2203:{manifest['edition']}:line_column:58200.4:0:decimal", "output"),
    }
    values = {field["field_id"]: f"{2400 + index}.37" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-sk428mj-page71-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 70, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 70, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-sk428mj-page71-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sk428mj_page72_caregiver_and_disability_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_sk428mj_page72_candidates(data, manifest["edition"], language)
    related = [
        *extract_t2203_western_special_rows(data, manifest["edition"], language),
        *extract_t2203_western_table_candidates(data, manifest["edition"], language),
    ]
    rules = extract_t2203_sk428mj_page72_rules(
        manifest["edition"], language, fields, related,
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[71]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
                   for field in fields)
    assert len(fields) == 26 and len(rules) == 33
    assert len({field["field_id"] for field in fields}) == len(fields)
    assert {field["section_id"] for field in fields} == {"58400", "58440", "58480"}
    assert sum(field["section_id"] == "58400" for field in fields) == 13
    assert sum(field["section_id"] == "58440" for field in fields) == 4
    assert sum(field["section_id"] == "58480" for field in fields) == 9
    assert all(field["page_index"] == 71 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["label_bbox"] and field["decimal_divider_x"] is not None
               for field in fields)
    assert all(text not in {"–", "−", "=", "+", "Ż"} for text in visible)
    assert all(rule["rule_text"] in source and rule["logic_status"] == "written_only"
               and rule["source_page_index"] == 71 for rule in rules)
    by_suffix = {rule["rule_id"].split(":sk428mj-page72:", 1)[1].split(":", 1)[0]: rule
                 for rule in rules}
    assert by_suffix["caregiver_transfer"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58400.4:0:decimal"]
    assert by_suffix["self_transfer"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58440.4:0:decimal"]
    assert by_suffix["transfer_total"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58480.4:0:decimal"]

    database = tmp_path / f"t2203-sk428mj-page72-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-sk428mj-page72-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":sk428mj-page72:" in rule["rule_id"]]
    assert len(stored) == 26 and len(stored_rules) == 33
    transfer_rule = next(rule for rule in stored_rules if ":caregiver_transfer:" in rule["rule_id"])
    assert {(target["field_id"], target["relationship"])
            for target in transfer_rule["static_field_targets"]} == {
        (next(field["field_id"] for field in stored
              if ":sk428mj-page72:58400:step:6:" in field["field_id"]), "input"),
        (f"T2203:{manifest['edition']}:line_column:58400.4:0:decimal", "output"),
    }
    values = {field["field_id"]: f"{3200 + index}.47" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-sk428mj-page72-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 71, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 71, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-sk428mj-page72-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_sk428mj_page73_medical_dividend_political_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    destination = extract_t2203_sk428mj_page66_dividend_destination(
        data, manifest["edition"], language,
    )
    fields = extract_t2203_sk428mj_page73_candidates(data, manifest["edition"], language)
    additional_candidates, _ = extract_t2203_western_additional_inputs(
        data, manifest["edition"], language,
    )
    related = [*destination,
        *extract_t2203_part3_candidates(data, manifest["edition"], language),
        *additional_candidates,
        *extract_t2203_western_special_rows(data, manifest["edition"], language),
        *extract_t2203_western_table_candidates(data, manifest["edition"], language),
        *extract_t2203_sk428mj_tax_payable_candidates(data, manifest["edition"], language),
    ]
    rules = extract_t2203_sk428mj_page73_rules(
        manifest["edition"], language, fields, related,
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        source66 = " ".join(document[65].get_text("text").split())
        source73 = " ".join(document[72].get_text("text").split())
        source73_words = [word[4] for word in document[72].get_text("words")]
        visible = [" ".join(document[field["page_index"]].get_textbox(
            pymupdf.Rect(*field["bbox"])).split()) for field in [*destination, *fields]]
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= document[field["page_index"]].rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= document[field["page_index"]].rect.height
                   for field in [*destination, *fields])
    assert len(destination) == 1 and destination[0]["page_index"] == 65
    assert len(fields) == 21 and len(rules) == 28
    assert len({field["field_id"] for field in [*destination, *fields]}) == 22
    assert sum(field["section_id"] == "ME" for field in fields) == 3
    assert sum(field["section_id"] == "SK428MJ-line15" for field in fields) == 6
    assert sum(field["section_id"].startswith("SK428MJ-line35-") for field in fields) == 12
    assert all(field["value_type"] == "decimal" and field["decimal_divider_x"] is not None
               and field["label_bbox"] for field in [*destination, *fields])
    assert destination[0]["coordinate_space"] == "page_top_left_points"
    assert all(field["coordinate_space"] == "page_top_left_points" for field in fields)
    assert all(text not in {"–", "−", "=", "+", "×"} for text in visible)
    for rule in rules:
        assert rule["logic_status"] == "written_only" and rule["source_page_index"] == 72
        if rule["rule_id"].split(":sk428mj-page73:", 1)[1].startswith("dividend_3:"):
            # The PDF's separate printed step marker 2 is omitted from its text layer.
            assert ("Line 1 plus line" if language == "en" else "Ligne 1 plus ligne") in source73
            assert "2" in source73_words
        else:
            assert rule["rule_text"] in source73
    assert all(rule["condition_text"] is None or rule["condition_text"] in source73
               for rule in rules)
    by_key = {rule["rule_id"].split(":sk428mj-page73:", 1)[1].split(":", 1)[0]: rule
              for rule in rules}
    assert by_key["medical_transfer"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:ME.4:0:decimal"]
    assert by_key["dividend_transfer"]["output_field_ids"] == [destination[0]["field_id"]]
    assert by_key["political_select"]["input_field_ids"] == [
        f"T2203:{manifest['edition']}:sk428mj:tax-payable:line:34:0:decimal"]
    assert by_key["political_high"]["evidence"]["fixed_constants"] == (
        ["$1,275 threshold", "$650 credit"] if language == "en"
        else ["1 275 $ seuil", "650 $ crédit"])
    assert source66.find(destination[0]["evidence"]["localized_instruction"]) >= 0

    database = tmp_path / f"t2203-sk428mj-page73-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    stored = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] in {
                  "t2203-sk428mj-dividend-destination-page66-v1",
                  "t2203-sk428mj-page73-v1",
              }]
    stored_rules = [rule for rule in contract["rules"] if ":sk428mj-page73:" in rule["rule_id"]]
    assert len(stored) == 22 and len(stored_rules) == 28
    values = {field["field_id"]: f"{5100 + index}.63" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-sk428mj-page73-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": field["page_index"], "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": field["page_index"], "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-sk428mj-page73-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ab428mj_page74_six_bracket_tax_table_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_ab428mj_page74_candidates(data, manifest["edition"], language)
    rules = extract_t2203_ab428mj_page74_rules(manifest["edition"], language, fields)
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[73]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
                   for field in fields)
    assert len(fields) == 26 and len(rules) == 27
    assert len({field["field_id"] for field in fields}) == len(fields)
    assert sum(field["section_id"] == "AB428MJ-line1" for field in fields) == 1
    assert sum(field["section_id"] == "AB428MJ-line16" for field in fields) == 1
    for branch in (
        "up_to_60000", "over_60000_to_151234", "over_151234_to_181481",
        "over_181481_to_241974", "over_241974_to_362961", "over_362961",
    ):
        assert sum(field["section_id"] == f"AB428MJ-{branch}" for field in fields) == 4
    assert all(field["page_index"] == 73 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["decimal_divider_x"] is not None and field["label_bbox"]
               for field in fields)
    assert all(text not in {"–", "−", "=", "+", "×"} for text in visible)
    assert all(rule["rule_text"] in source and rule["logic_status"] == "written_only"
               and rule["source_page_index"] == 73 for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source
               for rule in rules)
    by_suffix = {rule["rule_id"].split(":ab428mj-page74:", 1)[1].split(":", 1)[0]: rule
                 for rule in rules}
    assert by_suffix["up_to_60000-sum"]["evidence"]["fixed_constants"] == (
        ["0.00"] if language == "en" else ["0,00"])
    assert by_suffix["over_362961-rate"]["evidence"]["fixed_constants"] == (
        ["15%"] if language == "en" else ["15 %"])
    assert by_suffix["transfer_first"]["output_field_ids"] == [
        f"T2203:{manifest['edition']}:ab428mj:part4:line:16:0:decimal"]

    database = tmp_path / f"t2203-ab428mj-page74-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-ab428mj-page74-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":ab428mj-page74:" in rule["rule_id"]]
    assert len(stored) == 26 and len(stored_rules) == 27
    transfer = next(rule for rule in stored_rules if ":transfer_first:" in rule["rule_id"])
    assert {target["field_id"]: target["relationship"]
            for target in transfer["static_field_targets"]} == {
        field["field_id"]: "input" for field in stored
        if ":ab428mj:tax-table:" in field["field_id"]
        and ":line:8:0:decimal" in field["field_id"]
    } | {f"T2203:{manifest['edition']}:ab428mj:part4:line:16:0:decimal": "output"}
    values = {field["field_id"]: f"{7100 + index}.28" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-ab428mj-page74-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 73, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 73, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-ab428mj-page74-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ab428mj_page75_adjustments_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    prior = extract_t2203_ab428mj_prior_page_candidates(data, manifest["edition"], language)
    fields = extract_t2203_ab428mj_page75_candidates(data, manifest["edition"], language)
    rules = extract_t2203_ab428mj_page75_rules(
        manifest["edition"], language, [*prior, *fields],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        prior_page, page = document[73], document[74]
        prior_text = " ".join(prior_page.get_text("text").split())
        source = " ".join(page.get_text("text").split())
        prior_visible = [" ".join(prior_page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                         for field in prior]
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
        for field in [*prior, *fields]:
            target_page = document[field["page_index"]]
            assert 0 <= field["bbox"][0] < field["bbox"][2] <= target_page.rect.width
            assert 0 <= field["bbox"][1] < field["bbox"][3] <= target_page.rect.height
    assert len(prior) == 3 and len(fields) == 16 and len(rules) == 17
    assert {(field["printed_identifier"], field["occurrence"], field["value_type"])
            for field in fields} == {
        ("28", 0, "decimal"), ("29", 0, "decimal"), ("30", 0, "decimal"),
        ("31", 0, "decimal"), ("33", 0, "percentage"), ("34", 0, "percentage"),
        ("34", 1, "percentage"), ("35", 0, "decimal"), ("36", 0, "decimal"),
        ("37", 0, "decimal"), ("38", 0, "decimal"), ("39", 0, "decimal"),
        ("40", 0, "decimal"), ("41", 0, "decimal"), ("42", 0, "decimal"),
        ("43", 0, "decimal"),
    }
    assert {field["printed_identifier"] for field in prior} == {"20", "26", "27"}
    assert all(operator not in text for text in prior_visible for operator in ("+", "–", "−", "=", "×", "%"))
    assert next(field for field in prior if field["printed_identifier"] == "26")["bbox"][2] < 562.
    assert {field["printed_identifier"]: field["evidence"]["printed_box_number"]
            for field in fields if field["printed_identifier"] in {"39", "42"}} == {
        "39": "60030", "42": "61545",
    }
    assert all(field["page_index"] == 74 and field["coordinate_space"] ==
               "page_top_left_points" and field["label_bbox"] for field in fields)
    assert all(operator not in text for text in visible for operator in ("+", "–", "−", "=", "×", "%"))
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 74
               for rule in rules)
    for rule in rules:
        if rule["rule_id"].endswith(":copy34:6"):
            assert rule["rule_text"] == ("Line 34 percentage is used in the following multiplication"
                if language == "en" else "Le pourcentage de la ligne 34 est utilisé dans la multiplication suivante")
            continue
        assert rule["rule_text"] in source
        assert rule["condition_text"] is None or rule["condition_text"] in source
    line29 = next(rule for rule in rules if ":total29:" in rule["rule_id"])
    assert line29["input_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58330.5:0:decimal",
        f"T2203:{manifest['edition']}:line_column:58360.5:0:decimal",
    ]
    transfer = next(rule for rule in rules if ":transfer43:" in rule["rule_id"])
    assert transfer["output_field_ids"] == [f"T2203:{manifest['edition']}:line:8:1:decimal"]
    credit40 = next(rule for rule in rules if ":credit40:" in rule["rule_id"])
    assert credit40["evidence"]["fixed_constants"] == (
        ["maximum $1,000"] if language == "en" else ["maximum 1 000 $"])

    database = tmp_path / f"t2203-ab428mj-page75-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    static = contract["artifacts"][0]["static_field_candidates"]
    stored_prior = [field for field in static
                    if field["extraction_method"] == "t2203-ab428mj-carryforward-v1"]
    stored = [field for field in static
              if field["extraction_method"] == "t2203-ab428mj-page75-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":ab428mj-page75:" in rule["rule_id"]]
    assert len(stored_prior) == 3 and len(stored) == 16 and len(stored_rules) == 17
    stored_transfer = next(rule for rule in stored_rules if ":transfer43:" in rule["rule_id"])
    assert {target["field_id"]: target["relationship"]
            for target in stored_transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:ab428mj:part4:line:43:0:decimal": "input",
        f"T2203:{manifest['edition']}:line:8:1:decimal": "output",
    }
    values = {field["field_id"]: f"{7400 + index}.28" for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-ab428mj-page75-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            if field["decimal_divider_x"] is not None:
                whole, cents = values[field["field_id"]].split(".")
                checks.extend([
                    {"page_index": 74, "text": whole,
                     "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                    {"page_index": 74, "text": cents,
                     "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
                ])
            else:
                checks.append({"page_index": 74, "text": values[field["field_id"]],
                               "bbox": [field["x0"], field["y0"], field["x1"], field["y1"]]})
        checks_path = tmp_path / f"t2203-ab428mj-page75-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_abs2mj_page76_spouse_transfer_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_abs2mj_page76_candidates(data, manifest["edition"], language)
    part3_line58640 = {
        "field_id": f"T2203:{manifest['edition']}:line_column:58640.7:0:decimal",
    }
    rules = extract_t2203_abs2mj_page76_rules(
        manifest["edition"], language, fields, [*fields, part3_line58640],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[75]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
                   for field in fields)
    assert len(fields) == 12 and len(rules) == 19
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields} == {
        ("1", 0), ("2", 0), ("3", 0), ("4", 0), ("5", 0), ("5", 1),
        ("6", 0), ("7", 0), ("8", 0), ("9", 0), ("10", 0), ("11", 0),
    }
    assert all(field["page_index"] == 75 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["label_bbox"] for field in fields)
    assert all(operator not in text for text in visible for operator in ("+", "–", "−", "=", "÷", "×"))
    line5_source = next(field for field in fields
                        if field["printed_identifier"] == "5" and field["occurrence"] == 0)
    assert line5_source["evidence"]["branch_role"] == "high_income_source_amount"
    assert line5_source["evidence"]["fixed_constants"] == (
        ["8% divisor"] if language == "en" else ["diviseur de 8 %"])
    assert next(field for field in fields if field["printed_identifier"] == "2")["evidence"]["fixed_constants"] == (
        ["maximum $1,719"] if language == "en" else ["maximum 1 719 $"])
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 75
               for rule in rules)
    assert all(rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in source
               for rule in rules)
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line11-part3-transfer"))
    assert transfer["input_field_ids"] == [
        f"T2203:{manifest['edition']}:abs2mj:page76:line:11:0:decimal",
    ]
    assert transfer["output_field_ids"] == [part3_line58640["field_id"]]

    database = tmp_path / f"t2203-abs2mj-page76-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored_fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
                     if field["extraction_method"] == "t2203-abs2mj-page76-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":abs2mj-page76:" in rule["rule_id"]]
    assert len(stored_fields) == 12 and len(stored_rules) == 19
    stored_transfer = next(rule for rule in stored_rules
                           if rule["rule_id"].endswith(":line11-part3-transfer"))
    assert {target["field_id"]: target["relationship"]
            for target in stored_transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:abs2mj:page76:line:11:0:decimal": "input",
        part3_line58640["field_id"]: "output",
    }
    values = {field["field_id"]: f"{7600 + index}.41" for index, field in enumerate(stored_fields)}
    output = tmp_path / f"t2203-abs2mj-page76-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored_fields:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 75, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 75, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-abs2mj-page76-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_abs11mj_page77_tuition_transfer_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_abs11mj_page77_candidates(data, manifest["edition"], language)
    part3_line58560 = {"field_id": f"T2203:{manifest['edition']}:line_column:58560.5:0:decimal"}
    rules = extract_t2203_abs11mj_page77_rules(
        manifest["edition"], language, fields, [*fields, part3_line58560],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[76]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
                   for field in fields)
    assert len(fields) == 6 and len(rules) == 11
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields} == {
        ("1", 0), ("2", 0), ("2", 1), ("3", 0), ("4", 0), ("5", 0),
    }
    assert all(field["page_index"] == 76 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["label_bbox"] for field in fields)
    assert all(operator not in text for text in visible for operator in ("–", "−", "=", "÷", "×"))
    line2_source = next(field for field in fields
                        if field["printed_identifier"] == "2" and field["occurrence"] == 0)
    assert line2_source["evidence"]["fixed_constants"] == (
        ["$60,000 threshold"] if language == "en" else ["seuil de 60 000 $"])
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 76
               and rule["rule_text"] in source for rule in rules)
    transfer = next(rule for rule in rules if rule["rule_id"].endswith(":line5-part3-transfer"))
    assert transfer["input_field_ids"] == [
        f"T2203:{manifest['edition']}:abs11mj:page77:line:5:0:decimal",
    ]
    assert transfer["output_field_ids"] == [part3_line58560["field_id"]]

    database = tmp_path / f"t2203-abs11mj-page77-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored_fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
                     if field["extraction_method"] == "t2203-abs11mj-page77-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":abs11mj-page77:" in rule["rule_id"]]
    assert len(stored_fields) == 6 and len(stored_rules) == 11
    stored_transfer = next(rule for rule in stored_rules
                           if rule["rule_id"].endswith(":line5-part3-transfer"))
    assert {target["field_id"]: target["relationship"]
            for target in stored_transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:abs11mj:page77:line:5:0:decimal": "input",
        part3_line58560["field_id"]: "output",
    }
    values = {field["field_id"]: f"7700.{index + 21}" for index, field in enumerate(stored_fields)}
    output = tmp_path / f"t2203-abs11mj-page77-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored_fields:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 76, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 76, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-abs11mj-page77-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ab428mj_page78_age_dependant_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_ab428mj_page78_candidates(data, manifest["edition"], language)
    destinations = [
        {"field_id": f"T2203:{manifest['edition']}:line_column:{line}.5:0:decimal"}
        for line in ("58080", "58120", "58160", "58200")
    ]
    rules = extract_t2203_ab428mj_page78_rules(
        manifest["edition"], language, fields, [*fields, *destinations],
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[77]
        source = " ".join(page.get_text("text").split())
        visible = [" ".join(page.get_textbox(pymupdf.Rect(*field["bbox"])).split())
                   for field in fields]
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
                   for field in fields)
    assert len(fields) == 21 and len(rules) == 25
    assert {(field["section_id"], field["printed_identifier"], field["occurrence"])
            for field in fields} == (
        {("58080", step, 0) for step in ("2", "4", "6", "7")}
        | {("58120", step, 0) for step in ("2", "3")}
        | {("58160", step, 0) for step in ("2", "3")}
        | {("58200", step, occurrence) for step in ("2", "3", "4", "5")
           for occurrence in range(3)}
        | {("58200", "6", 0)}
    )
    assert all(field["page_index"] == 77 and field["value_type"] == "decimal"
               and field["coordinate_space"] == "page_top_left_points"
               and field["label_bbox"] for field in fields)
    assert all(operator not in text for text in visible for operator in ("–", "−", "=", "÷", "×"))
    table_fields = [field for field in fields if field["section_id"] == "58200"
                    and field["printed_identifier"] in {"2", "3", "4", "5"}]
    assert {field["evidence"]["occurrence_context"] for field in table_fields} == {
        "dependant_1", "dependant_2", "dependant_3",
    }
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 77
               and rule["rule_text"] in source for rule in rules)
    transfer_keys = {"58080": "age-transfer", "58120": "spouse-transfer",
                     "58160": "eligible-transfer", "58200": "infirm-line58200-transfer"}
    for line, key in transfer_keys.items():
        transfer = next(rule for rule in rules if rule["rule_id"].endswith(f":{key}"))
        assert transfer["output_field_ids"] == [
            f"T2203:{manifest['edition']}:line_column:{line}.5:0:decimal",
        ]

    database = tmp_path / f"t2203-ab428mj-page78-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored_fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
                     if field["extraction_method"] == "t2203-ab428mj-page78-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":ab428mj-page78:" in rule["rule_id"]]
    assert len(stored_fields) == 21 and len(stored_rules) == 25
    for line, key in transfer_keys.items():
        transfer_key = f":{key}"
        stored_transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith(transfer_key))
        target = f"T2203:{manifest['edition']}:line_column:{line}.5:0:decimal"
        outputs = {item["field_id"]: item["relationship"]
                   for item in stored_transfer["static_field_targets"]}
        assert outputs[target] == "output"
    values = {field["field_id"]: f"7800.{index + 31}" for index, field in enumerate(stored_fields)}
    output = tmp_path / f"t2203-ab428mj-page78-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language,
                                list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored_fields:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 77, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 77, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-ab428mj-page78-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_report = json.loads(rendered.stdout)
        assert render_report["renderer"] == "pdfjs-dist/5.4.624"
        assert render_report["pass"] is True and len(render_report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ab428mj_page79_caregiver_disability_medical_roundtrip(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_ab428mj_page79_candidates(data, manifest["edition"], language)
    related = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    related += extract_t2203_western_table_candidates(data, manifest["edition"], language)
    related += extract_t2203_central_58400_candidates(data, manifest["edition"], language)
    related += extract_t2203_western_special_rows(data, manifest["edition"], language)
    rules = extract_t2203_ab428mj_page79_rules(manifest["edition"], language, fields, [*fields, *related])
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page=document[78]
        text=" ".join(page.get_text("text").split())
        assert all(0 <= f["bbox"][0] < f["bbox"][2] <= page.rect.width
                   and 0 <= f["bbox"][1] < f["bbox"][3] <= page.rect.height for f in fields)
        assert all(f["bbox"][0] < f["decimal_divider_x"] < f["bbox"][2]
                   and f["label_bbox"] for f in fields)
    assert len(fields)==29 and len(rules)==36
    assert {(f["section_id"],f["printed_identifier"],f["occurrence"]) for f in fields} == (
        {("58400",step,occ) for step in ("2","3","4","5") for occ in range(3)}
        | {("58400","6",0)}
        | {("58440",step,0) for step in ("3","5","6","7")}
        | {("58480",step,0) for step in ("3","5","6","7","8","9","10","11","12")}
        | {(("ME" if language=="en" else "FM"),step,0) for step in ("1","2","3")})
    assert all(r["logic_status"]=="written_only" and r["source_page_index"]==78
               and r["rule_text"] in text for r in rules)
    database=tmp_path/f"t2203-ab428mj-page79-{language}.sqlite"
    ingest_pdf(pdf,manifest,database)
    contract=describe_form(database,"T2203",language,manifest["edition"])
    stored=[f for f in contract["artifacts"][0]["static_field_candidates"]
            if f["extraction_method"]=="t2203-ab428mj-page79-v1"]
    stored_rules=[r for r in contract["rules"] if ":ab428mj-page79:" in r["rule_id"]]
    assert len(stored)==29 and len(stored_rules)==36
    for line in ("58400","58440","58480"):
        transfer=next(r for r in stored_rules if r["rule_id"].endswith(f"part3-{line}-transfer"))
        targets={item["field_id"]:item["relationship"] for item in transfer["static_field_targets"]}
        assert targets[f"T2203:{manifest['edition']}:line_column:{line}.5:0:decimal"]=="output"
    values={f["field_id"]:f"6200.{i+41}" for i,f in enumerate(stored)}
    output=tmp_path/f"t2203-ab428mj-page79-{language}-filled.pdf"
    fill_static_form(pdf,values,output,database,"T2203",manifest["edition"],language)
    readback=read_static_form(output,database,"T2203",manifest["edition"],language,list(values))
    assert {f["field_id"]:f["value"] for f in readback["fields"]}==values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks=[]
        for field in stored:
            whole,cents=values[field["field_id"]].split(".")
            checks.extend([
                {"page_index":78,"text":whole,
                 "bbox":[field["x0"],field["y0"],field["decimal_divider_x"],field["y1"]]},
                {"page_index":78,"text":cents,
                 "bbox":[field["decimal_divider_x"],field["y0"],field["x1"],field["y1"]]},
            ])
        checks_path=tmp_path/f"t2203-ab428mj-page79-{language}-checks.json"
        checks_path.write_text(json.dumps(checks),encoding="utf-8")
        rendered=subprocess.run(
            ["node","check_static_text.mjs","--pdf",str(output),"--checks-json",str(checks_path)],
            cwd=ROOT/"tools/pdfjs-xfa-renderer",capture_output=True,text=True,check=False,
        )
        assert rendered.returncode==0, rendered.stderr+rendered.stdout
        report=json.loads(rendered.stdout)
        assert report["renderer"]=="pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"])==len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ab428mj_page80_other_dependant_medical_roundtrip(tmp_path, language, suffix):
    pdf=SOURCES/f"t2203-25{suffix}.pdf"
    manifest=json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data=pdf.read_bytes()
    fields=extract_t2203_ab428mj_page80_medical_candidates(data,manifest["edition"],language)
    related=extract_t2203_central_table_candidates(data,manifest["edition"],language)
    rules=extract_t2203_ab428mj_page80_medical_rules(
        manifest["edition"],language,fields,[*fields,*related])
    assert len(fields)==10 and len(rules)==11
    assert {(f["printed_identifier"],f["occurrence"]) for f in fields} == (
        {(step,occ) for step in ("1","2","3") for occ in range(3)} | {("4",0)})
    assert ("Frais médicaux" in fields[0]["description"] if language=="fr"
            else "medical expenses" in fields[0]["description"])
    with pymupdf.open(stream=data,filetype="pdf") as document:
        page=document[79]
        assert all(0<=f["bbox"][0]<f["bbox"][2]<=page.rect.width
                   and 0<=f["bbox"][1]<f["bbox"][3]<=page.rect.height for f in fields)
        assert all(f["bbox"][0]<f["decimal_divider_x"]<f["bbox"][2] for f in fields)
        text=" ".join(page.get_text("text").split())
    assert all(r["logic_status"]=="written_only" and r["source_page_index"]==79
               and r["rule_text"] in text for r in rules)
    database=tmp_path/f"t2203-ab428mj-page80-{language}.sqlite"
    ingest_pdf(pdf,manifest,database)
    contract=describe_form(database,"T2203",language,manifest["edition"])
    stored=[f for f in contract["artifacts"][0]["static_field_candidates"]
            if f["extraction_method"]=="t2203-ab428mj-page80-v1"]
    stored_rules=[r for r in contract["rules"] if ":ab428mj-page80:" in r["rule_id"]]
    assert len(stored)==10 and len(stored_rules)==11
    transfer=next(r for r in stored_rules if r["rule_id"].endswith("58729-part3-transfer"))
    targets={item["field_id"]:item["relationship"] for item in transfer["static_field_targets"]}
    assert targets[f"T2203:{manifest['edition']}:line_column:58729.5:0:decimal"]=="output"
    values={f["field_id"]:f"8300.{i+11}" for i,f in enumerate(stored)}
    output=tmp_path/f"t2203-ab428mj-page80-{language}-filled.pdf"
    fill_static_form(pdf,values,output,database,"T2203",manifest["edition"],language)
    readback=read_static_form(output,database,"T2203",manifest["edition"],language,list(values))
    assert {f["field_id"]:f["value"] for f in readback["fields"]}==values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ab428mj_page81_supplemental_credit_roundtrip(tmp_path, language, suffix):
    pdf=SOURCES/f"t2203-25{suffix}.pdf"
    manifest=json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data=pdf.read_bytes()
    fields=extract_t2203_ab428mj_page81_supplemental_candidates(data,manifest["edition"],language)
    related=extract_t2203_central_table_candidates(data,manifest["edition"],language)
    related+=extract_t2203_ab428mj_page75_candidates(data,manifest["edition"],language)
    related+=extract_t2203_ab428mj_page78_candidates(data,manifest["edition"],language)
    related+=extract_t2203_ab428mj_page79_candidates(data,manifest["edition"],language)
    related+=extract_t2203_ab428mj_page80_medical_candidates(data,manifest["edition"],language)
    rules=extract_t2203_ab428mj_page81_supplemental_rules(
        manifest["edition"],language,fields,[*fields,*related])
    assert len(fields)==32 and len(rules)==33
    assert {(str(f["printed_identifier"]),f["occurrence"],f["value_type"]) for f in fields} == (
        {(str(line),0,"decimal") for line in (*range(1,20),21,22,23,24,28,29,31,33,35)}
        | {(str(line),0,"percentage") for line in (20,26,27)} | {("27",1,"percentage")})
    assert all(f["page_index"]==80 and f["bbox"][0]<f["bbox"][2]
               and f["bbox"][1]<f["bbox"][3] for f in fields)
    with pymupdf.open(stream=data,filetype="pdf") as document:
        page=document[80]
        assert all(f["bbox"][0]>=0 and f["bbox"][2]<=page.rect.width
                   and f["bbox"][1]>=0 and f["bbox"][3]<=page.rect.height for f in fields)
        text=" ".join(page.get_text("text").split())
    assert all(r["logic_status"]=="written_only" and r["source_page_index"]==80
               and r["rule_text"] in text for r in rules)
    database=tmp_path/f"t2203-ab428mj-page81-{language}.sqlite"
    ingest_pdf(pdf,manifest,database)
    contract=describe_form(database,"T2203",language,manifest["edition"])
    stored=[f for f in contract["artifacts"][0]["static_field_candidates"]
            if f["extraction_method"]=="t2203-ab428mj-page81-v1"]
    stored_rules=[r for r in contract["rules"] if ":ab428mj-page81:" in r["rule_id"]]
    assert len(stored)==32 and len(stored_rules)==33
    transfer=next(r for r in stored_rules if r["rule_id"].endswith("line35-credit-and-transfer"))
    targets={item["field_id"]:item["relationship"] for item in transfer["static_field_targets"]}
    assert targets[f"T2203:{manifest['edition']}:ab428mj:part4:line:42:0:decimal"]=="output"
    values={f["field_id"]:("13.40" if f["value_type"]=="percentage" else f"7600.{i+12}")
            for i,f in enumerate(stored)}
    output=tmp_path/f"t2203-ab428mj-page81-{language}-filled.pdf"
    fill_static_form(pdf,values,output,database,"T2203",manifest["edition"],language)
    readback=read_static_form(output,database,"T2203",manifest["edition"],language,list(values))
    assert {f["field_id"]:f["value"] for f in readback["fields"]}==values
    if os.environ.get("CRA_PDFJS_RENDER")=="1":
        checks=[]
        for field in stored:
            value=values[field["field_id"]]
            if field["value_type"]=="percentage":
                checks.append({"page_index":80,"text":value,
                    "bbox":[field["x0"],field["y0"],field["x1"],field["y1"]]})
            else:
                whole,cents=value.split(".")
                checks.extend([
                    {"page_index":80,"text":whole,
                     "bbox":[field["x0"],field["y0"],field["decimal_divider_x"],field["y1"]]},
                    {"page_index":80,"text":cents,
                     "bbox":[field["decimal_divider_x"],field["y0"],field["x1"],field["y1"]]},
                ])
        checks_path=tmp_path/f"t2203-ab428mj-page81-{language}-checks.json"
        checks_path.write_text(json.dumps(checks),encoding="utf-8")
        rendered=subprocess.run(
            ["node","check_static_text.mjs","--pdf",str(output),"--checks-json",str(checks_path)],
            cwd=ROOT/"tools/pdfjs-xfa-renderer",capture_output=True,text=True,check=False,
        )
        assert rendered.returncode==0, rendered.stderr+rendered.stdout
        report=json.loads(rendered.stdout)
        assert report["renderer"]=="pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"])==len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc428mj_page82_tax_table_and_summary_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_bc428mj_page82_tax_candidates(data, manifest["edition"], language)
    rules = extract_t2203_bc428mj_page82_tax_rules(manifest["edition"], language, fields)
    assert len(fields) == 43 and len({field["field_id"] for field in fields}) == 43
    assert len(rules) == 43 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert sum(field["value_type"] == "percentage" for field in fields) == 1
    assert {(str(field["printed_identifier"]), field["occurrence"])
            for field in fields if field["section_id"].startswith("tax-table-")} == (
        {(line, bracket) for line in ("2", "4", "6", "8") for bracket in range(4)}
        | {(line, bracket) for line in ("9", "11", "13", "15") for bracket in range(3)})
    assert {(str(field["printed_identifier"]), field["occurrence"])
            for field in fields if field["printed_identifier"] in {"21", "24"}} == {
                ("21", 0), ("21", 1), ("24", 0), ("24", 1)}
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[81]
        text = " ".join(page.get_text("text").split())
        assert all(0 <= f["bbox"][0] < f["bbox"][2] <= page.rect.width
                   and 0 <= f["bbox"][1] < f["bbox"][3] <= page.rect.height for f in fields)
        assert all(f["decimal_divider_x"] is None or f["bbox"][0] < f["decimal_divider_x"] < f["bbox"][2]
                   for f in fields)
    assert all(" ".join(rule["rule_text"].split()) in text for rule in rules)
    assert all(rule["source_page_index"] == 81 for rule in rules)
    database = tmp_path / f"t2203-bc428mj-page82-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [f for f in contract["artifacts"][0]["static_field_candidates"]
              if f["extraction_method"] == "t2203-bc428mj-page82-v1"]
    stored_rules = [r for r in contract["rules"] if ":bc428mj-page82:" in r["rule_id"]]
    assert len(stored) == 43 and len(stored_rules) == 43
    values = {field["field_id"]: ("13.40" if field["value_type"] == "percentage"
                                   else f"7600.{i+12:02d}")
              for i, field in enumerate(stored)}
    output = tmp_path / f"t2203-bc428mj-page82-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            value = values[field["field_id"]]
            if field["value_type"] == "percentage":
                checks.append({"page_index": 81, "text": value,
                    "bbox": [field["x0"],field["y0"],field["x1"],field["y1"]]})
            else:
                whole, cents = value.split(".")
                checks.extend([
                    {"page_index": 81, "text": whole,
                     "bbox": [field["x0"],field["y0"],field["decimal_divider_x"],field["y1"]]},
                    {"page_index": 81, "text": cents,
                     "bbox": [field["decimal_divider_x"],field["y0"],field["x1"],field["y1"]]},
                ])
        checks_path = tmp_path / f"t2203-bc428mj-page82-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc428mj_page83_adjustments_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_bc428mj_page83_candidates(data, manifest["edition"], language)
    rules = extract_t2203_bc428mj_page83_rules(manifest["edition"], language, fields, [])
    assert len(fields) == 11 and len({field["field_id"] for field in fields}) == 11
    assert len(rules) == 11 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert sum(field["value_type"] == "percentage" for field in fields) == 2
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields} >= {("29", 0), ("29", 1)}
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[82]
        text = " ".join(page.get_text("text").split())
        assert all(0 <= f["bbox"][0] < f["bbox"][2] <= page.rect.width
                   and 0 <= f["bbox"][1] < f["bbox"][3] <= page.rect.height for f in fields)
        assert all(f["decimal_divider_x"] is None or f["bbox"][0] < f["decimal_divider_x"] < f["bbox"][2]
                   for f in fields)
    assert all(" ".join(rule["rule_text"].split()) in text for rule in rules)
    assert all(rule["source_page_index"] == 82 for rule in rules)
    database = tmp_path / f"t2203-bc428mj-page83-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [f for f in contract["artifacts"][0]["static_field_candidates"]
              if f["extraction_method"] == "t2203-bc428mj-page83-v1"]
    stored_rules = [r for r in contract["rules"] if ":bc428mj-page83:" in r["rule_id"]]
    assert len(stored) == 11 and len(stored_rules) == 11
    rule_by_suffix = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in stored_rules}
    bc_part3_ids = {f"T2203:{manifest['edition']}:line_column:{line}.6:0:decimal"
                    for line in ("58315", "58316", "58330", "58360")}
    assert {target["field_id"] for target in rule_by_suffix["line29-part3-source"]["static_field_targets"]
            if target["relationship"] == "input"} == bc_part3_ids
    for suffix, expected_source in (
        ("line28-source", f"T2203:{manifest['edition']}:bc428mj-page82:bc-tax-summary:27:0:decimal"),
        ("line30-source", f"T2203:{manifest['edition']}:bc428mj-page82:bc-tax-credits:20:0:decimal"),
        ("line33-source", f"T2203:{manifest['edition']}:bc428mj-page82:bc-tax-summary:26:0:percentage"),
    ):
        assert expected_source in {target["field_id"] for target in rule_by_suffix[suffix]["static_field_targets"]
                                   if target["relationship"] == "input"}
    values = {field["field_id"]: ("13.40" if field["value_type"] == "percentage"
                                  else f"7600.{i+12:02d}")
              for i, field in enumerate(stored)}
    output = tmp_path / f"t2203-bc428mj-page83-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            value = values[field["field_id"]]
            if field["value_type"] == "percentage":
                checks.append({"page_index": 82, "text": value,
                    "bbox": [field["x0"],field["y0"],field["x1"],field["y1"]]})
            else:
                whole, cents = value.split(".")
                checks.extend([
                    {"page_index": 82, "text": whole,
                     "bbox": [field["x0"],field["y0"],field["decimal_divider_x"],field["y1"]]},
                    {"page_index": 82, "text": cents,
                     "bbox": [field["decimal_divider_x"],field["y0"],field["x1"],field["y1"]]},
                ])
        checks_path = tmp_path / f"t2203-bc428mj-page83-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc428mj_page83_tax_reduction_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_bc428mj_page83_tax_reduction_candidates(
        data, manifest["edition"], language,
    )
    rules = extract_t2203_bc428mj_page83_tax_reduction_rules(
        manifest["edition"], language, fields,
    )
    assert len(fields) == 11 and len({f["field_id"] for f in fields}) == 11
    assert len(rules) == 11 and all(r["logic_status"] == "written_only" for r in rules)
    assert sum(f["value_type"] == "percentage" for f in fields) == 1
    assert {(f["printed_identifier"], f["occurrence"]) for f in fields if f["printed_identifier"] == "47"} == {
        ("47", 0), ("47", 1),
    }
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[82]
        text = " ".join(page.get_text("text").split())
        assert all(0 <= f["bbox"][0] < f["bbox"][2] <= page.rect.width
                   and 0 <= f["bbox"][1] < f["bbox"][3] <= page.rect.height for f in fields)
        assert all(f["decimal_divider_x"] is None or f["bbox"][0] < f["decimal_divider_x"] < f["bbox"][2]
                   for f in fields)
    assert all(" ".join(r["rule_text"].split()) in text for r in rules)
    assert all(r["condition_text"] is None or " ".join(r["condition_text"].split()) in text for r in rules)
    database = tmp_path / f"t2203-bc-tax-reduction-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [f for f in contract["artifacts"][0]["static_field_candidates"]
              if f["extraction_method"] == "t2203-bc428mj-page83-tax-reduction-v1"]
    stored_rules = [r for r in contract["rules"] if ":bc428mj-page83-tax-reduction:" in r["rule_id"]]
    assert len(stored) == len(stored_rules) == 11
    by_rule = {r["rule_id"].rsplit(":",1)[-1]: r for r in stored_rules}
    line38_id = f"T2203:{manifest['edition']}:bc428mj-page83:bc-adjustments:38:0:decimal"
    assert line38_id in {t["field_id"] for t in by_rule["line48-floor"]["static_field_targets"]
                         if t["relationship"] == "input"}
    line47_outputs = {t["field_id"] for t in by_rule["line47-allocation"]["static_field_targets"]
                      if t["relationship"] == "output" and t["printed_identifier"] == "47"}
    assert line47_outputs == {
        f"T2203:{manifest['edition']}:bc428mj-page83:bc-tax-reduction:47:0:decimal",
        f"T2203:{manifest['edition']}:bc428mj-page83:bc-tax-reduction-result:47:1:decimal",
    }
    values = {f["field_id"]: ("12.34" if f["value_type"] == "percentage" else f"6200.{i+10:02d}")
              for i, f in enumerate(stored)}
    output = tmp_path / f"t2203-bc-tax-reduction-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for f in stored:
            value = values[f["field_id"]]
            if f["value_type"] == "percentage":
                checks.append({"page_index":82,"text":value,"bbox":[f["x0"],f["y0"],f["x1"],f["y1"]]})
            else:
                whole,cents=value.split(".")
                checks.extend([
                    {"page_index":82,"text":whole,"bbox":[f["x0"],f["y0"],f["decimal_divider_x"],f["y1"]]},
                    {"page_index":82,"text":cents,"bbox":[f["decimal_divider_x"],f["y0"],f["x1"],f["y1"]]},
                ])
        checks_path=tmp_path/f"t2203-bc-tax-reduction-{language}-checks.json"
        checks_path.write_text(json.dumps(checks),encoding="utf-8")
        rendered=subprocess.run(
            ["node","check_static_text.mjs","--pdf",str(output),"--checks-json",str(checks_path)],
            cwd=ROOT/"tools/pdfjs-xfa-renderer",capture_output=True,text=True,check=False,
        )
        assert rendered.returncode==0,rendered.stderr+rendered.stdout
        report=json.loads(rendered.stdout)
        assert report["renderer"]=="pdfjs-dist/5.4.624" and report["pass"] is True
        assert len(report["pages"])==len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bcs2mj_page84_spouse_transfer_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_bcs2mj_page84_candidates(data, manifest["edition"], language)
    related = extract_t2203_central_table_candidates(data, manifest["edition"], language)
    rules = extract_t2203_bcs2mj_page84_rules(
        manifest["edition"], language, fields, related,
    )
    assert len(fields) == 13 and len({field["field_id"] for field in fields}) == 13
    assert len(rules) == 23 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields
            if field["printed_identifier"] == "6"} == {("6", 0), ("6", 1)}
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[83]
        text = " ".join(page.get_text("text").split())
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height for field in fields)
        assert all(field["bbox"][0] < field["decimal_divider_x"] < field["bbox"][2]
                   for field in fields)
        verticals = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l" and abs(item[1].x-item[2].x) < .2:
                    verticals.append((float(item[1].x), min(float(item[1].y), float(item[2].y)),
                                      max(float(item[1].y), float(item[2].y))))
        for field in fields:
            x = field["decimal_divider_x"]
            y0, y1 = field["evidence"]["cell_bounds"][1], field["evidence"]["cell_bounds"][3]
            assert any(abs(x-vx) < .6 and top <= y0+.6 and bottom >= y1-.6
                       for vx, top, bottom in verticals)
    assert all(" ".join(rule["rule_text"].split()) in text for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in text for rule in rules)
    database = tmp_path / f"t2203-bcs2mj-page84-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-bcs2mj-page84-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":bc-s2mj-page84:" in rule["rule_id"]]
    assert len(stored) == 13 and len(stored_rules) == 23
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith(":line12-transfer"))
    assert any(target["relationship"] == "input" and target["printed_identifier"] == "12"
               for target in transfer["static_field_targets"])
    assert any(target["relationship"] == "output" and target["printed_identifier"] == "58640"
               for target in transfer["static_field_targets"])
    values = {field["field_id"]: f"{7100+i}.{i+21:02d}" for i, field in enumerate(stored)}
    output = tmp_path / f"t2203-bcs2mj-page84-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 83, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 83, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-bcs2mj-page84-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bcs11mj_page85_tuition_transfer_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_bcs11mj_page85_candidates(data, manifest["edition"], language)
    western = extract_t2203_western_table_candidates(data, manifest["edition"], language)
    western_additional, _ = extract_t2203_western_additional_inputs(data, manifest["edition"], language)
    western_subtotals, _ = extract_t2203_western_subtotals(
        data, manifest["edition"], language, [*western, *western_additional],
    )
    bc_tax_candidates = extract_t2203_bc428mj_page82_tax_candidates(
        data, manifest["edition"], language,
    )
    related = [
        *western, *western_additional, *western_subtotals, *bc_tax_candidates,
        *extract_t2203_central_table_candidates(data, manifest["edition"], language),
        *extract_t2203_bcs2mj_page84_candidates(data, manifest["edition"], language),
    ]
    rules = extract_t2203_bcs11mj_page85_rules(manifest["edition"], language, fields, related)
    assert len(fields) == 15 and len({field["field_id"] for field in fields}) == 15
    assert len(rules) == 24 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert {(field["printed_identifier"], field["occurrence"]) for field in fields
            if field["printed_identifier"] == "4"} == {("4", 0), ("4", 1)}
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[84]
        text = " ".join(page.get_text("text").split())
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height for field in fields)
        verticals = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l" and abs(item[1].x-item[2].x) < .2:
                    verticals.append((float(item[1].x), min(float(item[1].y), float(item[2].y)),
                                      max(float(item[1].y), float(item[2].y))))
        for field in fields:
            x = field["decimal_divider_x"]
            y0, y1 = field["evidence"]["cell_bounds"][1], field["evidence"]["cell_bounds"][3]
            assert field["bbox"][0] < x < field["bbox"][2]
            assert any(abs(x-vx) < .6 and top <= y0+.6 and bottom >= y1-.6
                       for vx, top, bottom in verticals)
    assert all(" ".join(rule["rule_text"].split()) in text for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in text for rule in rules)
    database = tmp_path / f"t2203-bcs11mj-page85-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-bcs11mj-page85-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":bc-s11mj-page85:" in rule["rule_id"]]
    assert len(stored) == 15 and len(stored_rules) == 24
    targets = {rule["rule_id"].rsplit(":", 1)[-1]: rule["static_field_targets"] for rule in stored_rules}
    line5_sources = {target["field_id"] for target in targets["line5-part3-source"]
                     if target["relationship"] == "input"}
    assert line5_sources == {
        f"T2203:{manifest['edition']}:worksheet_result:subtotal_s11mj.6:0:decimal",
    }
    line4_sources = {target["field_id"] for target in targets["line4-high-income-numerator"]
                     if target["relationship"] == "input"}
    assert line4_sources == {field["field_id"] for field in bc_tax_candidates
                             if field["printed_identifier"] in {"8", "15"}}
    assert any(target["relationship"] == "output" and target["printed_identifier"] == "58560"
               for target in targets["line10-student-transfer"])
    line14_outputs = {target["field_id"] for target in targets["line14-transfer-destinations"]
                      if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:58600.6:0:decimal" in line14_outputs
    assert f"T2203:{manifest['edition']}:bc-s2mj-page84:bc-s2mj-spouse-transfer:4:0:decimal" in line14_outputs
    values = {field["field_id"]: f"{7200+i}.{i+11:02d}" for i, field in enumerate(stored)}
    output = tmp_path / f"t2203-bcs11mj-page85-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 84, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 84, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-bcs11mj-page85-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc428mj_page86_age_dependant_caregiver_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_bc428mj_page86_candidates(data, manifest["edition"], language)
    rules = extract_t2203_bc428mj_page86_rules(manifest["edition"], language, fields, [])
    assert len(fields) == 21 and len({field["field_id"] for field in fields}) == 21
    assert len(rules) == 28 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert {(f["section_id"], f["printed_identifier"], f["occurrence"]) for f in fields
            if f["section_id"] == "58175" and f["printed_identifier"] != "6"} == {
                ("58175", step, occurrence) for step in ("2", "3", "4", "5")
                for occurrence in range(3)}
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[85]
        text = " ".join(page.get_text("text").split())
        assert all(0 <= f["bbox"][0] < f["bbox"][2] <= page.rect.width
                   and 0 <= f["bbox"][1] < f["bbox"][3] <= page.rect.height for f in fields)
        verticals = []
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "l" and abs(item[1].x-item[2].x) < .2:
                    verticals.append((float(item[1].x), min(float(item[1].y), float(item[2].y)),
                                      max(float(item[1].y), float(item[2].y))))
        for field in fields:
            x = field["decimal_divider_x"]
            y0, y1 = field["evidence"]["cell_bounds"][1], field["evidence"]["cell_bounds"][3]
            assert field["bbox"][0] < x < field["bbox"][2]
            assert any(abs(x-vx) < .6 and top <= y0+.6 and bottom >= y1-.6
                       for vx, top, bottom in verticals)
    assert all(" ".join(rule["rule_text"].split()) in text for rule in rules)
    assert all(rule["condition_text"] is None or rule["condition_text"] in text for rule in rules)

    database = tmp_path / f"t2203-bc428mj-page86-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-bc428mj-page86-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":bc428mj-page86:" in rule["rule_id"]]
    assert len(stored) == 21 and len(stored_rules) == 28
    rules_by_key = {rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in stored_rules}
    assert rules_by_key["age-line4-subtraction"]["evidence"]["fixed_constants"] == (
        ["$43,169", "0"] if language == "en" else ["43 169 $", "0"]
    )
    assert rules_by_key["spouse-line3-result"]["evidence"]["fixed_constants"] == (
        ["$12,181", "0"] if language == "en" else ["12 181 $", "0"]
    )
    assert rules_by_key["dependant-1-allowable-amount"]["evidence"]["fixed_constants"] == (
        ["0", "$5,659"] if language == "en" else ["0", "5 659 $"]
    )
    targets = {rule["rule_id"].rsplit(":", 1)[-1]: rule["static_field_targets"] for rule in stored_rules}
    age_outputs = {target["field_id"] for target in targets["age-line7-destination"]
                   if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:58080.6:0:decimal" in age_outputs
    caregiver_outputs = {target["field_id"] for target in targets["caregiver-total"]
                         if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:58175.6:0:decimal" in caregiver_outputs
    values = {field["field_id"]: f"{1200+i}.{i+11:02d}" for i, field in enumerate(stored)}
    output = tmp_path / f"t2203-bc428mj-page86-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 85, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 85, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-bc428mj-page86-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc_medical_and_dividend_page87_88_roundtrip(tmp_path, monkeypatch, language, suffix):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_medical_candidates(
        data, manifest["edition"], language, jurisdiction="BC",
    )
    related = [
        {"field_id": f"T2203:{manifest['edition']}:line_column:ME.6:0:decimal"},
        {"field_id": f"T2203:{manifest['edition']}:line_column:58729.6:0:decimal"},
    ]
    rules = extract_t2203_nl428_medical_rules(
        manifest["edition"], language, fields, related, jurisdiction="BC",
    )
    dividend_fields = extract_t2203_nl428_dividend_candidates(
        data, manifest["edition"], language, jurisdiction="BC",
    )
    dividend_rules = extract_t2203_nl428_dividend_rules(
        manifest["edition"], language, dividend_fields, [], jurisdiction="BC",
    )
    donation_fields = extract_t2203_bc428mj_donations_candidates(data, manifest["edition"], language)
    donation_rules = extract_t2203_bc428mj_donations_rules(manifest["edition"], language, donation_fields)
    page83_political_fields = extract_t2203_bc428mj_page83_political_candidates(
        data, manifest["edition"], language,
    )
    political_fields = extract_t2203_nl428_political_candidates(
        data, manifest["edition"], language, jurisdiction="BC",
    )
    political_rules = extract_t2203_nl428_political_rules(
        manifest["edition"], language, political_fields, jurisdiction="BC",
        related_candidates=page83_political_fields,
    )
    page83_political_rules = extract_t2203_bc428mj_page83_political_rules(
        manifest["edition"], language, page83_political_fields,
    )
    assert len(fields) == 13 and len(rules) == 15
    assert [(field["section_id"], field["printed_identifier"], field["occurrence"])
            for field in fields[:4]] == [
                ("ME", "1", 0), ("ME", "2", 0), ("ME", "3", 0),
                ("58729", "1", 0),
            ]
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[86]
        source = " ".join(page.get_text("text").split())
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
                   and field["decimal_divider_x"] is not None for field in fields)
        assert all(" ".join(rule["rule_text"].split()) in source for rule in rules)
        dividend_source = " ".join(document[87].get_text("text").split())
        assert all(" ".join(rule["rule_text"].split()) in dividend_source
                   for rule in dividend_rules)
        assert len(dividend_fields) == 6 and len(dividend_rules) == 7
        assert len(donation_fields) == 13 and len(donation_rules) == 14
        assert len(political_fields) == 12 and len(political_rules) == 17
        assert len(page83_political_fields) == 3 and len(page83_political_rules) == 2
        page88_source = " ".join(document[87].get_text("text").split())
        page83_source = " ".join(document[82].get_text("text").split())
        assert all(" ".join(rule["rule_text"].split()) in page88_source
                   for rule in [*donation_rules, *political_rules])
        assert all(" ".join(rule["condition_text"].split()) in page88_source
                   for rule in political_rules if rule["condition_text"])
        assert all(" ".join(rule["rule_text"].split()) in page83_source
                   for rule in page83_political_rules)
        assert all(0 <= field["bbox"][0] < field["bbox"][2] <= document[field["page_index"]].rect.width
                   and 0 <= field["bbox"][1] < field["bbox"][3] <= document[field["page_index"]].rect.height
                   and field["decimal_divider_x"] is not None
                   for field in [*donation_fields, *political_fields, *page83_political_fields])

    database = tmp_path / f"t2203-bc-medical-page87-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-bc428mj-medical-page87-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":bc428mj-medical:" in rule["rule_id"]]
    assert len(stored) == 13 and len(stored_rules) == 15
    stored_dividend = [field for field in contract["artifacts"][0]["static_field_candidates"]
                       if field["extraction_method"] == "t2203-bc428mj-dividend-page88-v1"]
    stored_dividend_rules = [rule for rule in contract["rules"]
                             if ":bc428mj-dividend:line20:" in rule["rule_id"]]
    assert len(stored_dividend) == 6 and len(stored_dividend_rules) == 7
    stored_donations = [field for field in contract["artifacts"][0]["static_field_candidates"]
                        if field["extraction_method"] == "t2203-bc428mj-donations-page88-v1"]
    stored_donation_rules = [rule for rule in contract["rules"]
                             if ":bc428mj-donations:line58969:" in rule["rule_id"]]
    stored_political = [field for field in contract["artifacts"][0]["static_field_candidates"]
                        if field["extraction_method"] == "t2203-bc428mj-political-page88-v1"]
    stored_political_rules = [rule for rule in contract["rules"]
                              if ":bc428mj-political:line52:" in rule["rule_id"]]
    stored_page83_political = [field for field in contract["artifacts"][0]["static_field_candidates"]
                               if field["extraction_method"] == "t2203-bc428mj-page83-political-v1"]
    stored_page83_political_rules = [rule for rule in contract["rules"]
                                     if ":bc428mj-page83-political:" in rule["rule_id"]]
    assert len(stored_donations) == 13 and len(stored_donation_rules) == 14
    assert len(stored_political) == 12 and len(stored_political_rules) == 17
    assert len(stored_page83_political) == 3 and len(stored_page83_political_rules) == 2
    targets = {target["field_id"] for rule in stored_rules for target in rule["static_field_targets"]
               if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:ME.6:0:decimal" in targets
    assert f"T2203:{manifest['edition']}:line_column:58729.6:0:decimal" in targets
    dividend_targets = {target["field_id"] for rule in stored_dividend_rules
                        for target in rule["static_field_targets"]
                        if target["relationship"] == "output"}
    assert "T2203:T2203-2025-printed:bc428mj-page82:bc-tax-credits:20:0:decimal" in dividend_targets
    donation_targets = {target["field_id"] for rule in stored_donation_rules
                        for target in rule["static_field_targets"] if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:58969.6:0:decimal" in donation_targets
    political_targets = {target["field_id"] for rule in stored_political_rules
                         for target in rule["static_field_targets"] if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:bc428mj-page83:bc-political:52:0:decimal" in political_targets
    assert any(target["field_id"] == f"T2203:{manifest['edition']}:bc428mj-page83:bc-political:51:0:decimal"
               and target["relationship"] == "input"
               for rule in stored_political_rules for target in rule["static_field_targets"])
    all_stored = [*stored,*stored_dividend,*stored_donations,*stored_political,*stored_page83_political]
    values = {field["field_id"]: f"{7300 + index}.{index + 41:02d}"
              for index, field in enumerate(all_stored)}
    output = tmp_path / f"t2203-bc-medical-page87-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values

    values_path = tmp_path / f"t2203-bc-medical-page87-{language}-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    cli_output = tmp_path / f"t2203-bc-medical-page87-{language}-cli-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-static", "--template", str(pdf),
         "--values", str(values_path), "--output", str(cli_output), "--form", "T2203",
         "--edition", manifest["edition"], "--language", language, "--database", str(database)],
        capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    assert {field["field_id"]: field["value"] for field in json.loads(filled.stdout)["fields"]} == values
    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(cli_output),
         "--form", "T2203", "--edition", manifest["edition"], "--language", language,
         "--database", str(database),
         *[arg for field_id in values for arg in ("--field", field_id)]],
        capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    assert {field["field_id"]: field["value"] for field in json.loads(read.stdout)["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in all_stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": field["page_index"], "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": field["page_index"], "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-bc-medical-page87-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc_disability_transfer_page87_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_disability_transfer_candidates(
        data, manifest["edition"], language, jurisdiction="BC",
    )
    rules = extract_t2203_nl428_disability_transfer_rules(
        manifest["edition"], language, fields, jurisdiction="BC",
    )
    assert [field["printed_identifier"] for field in fields] == [
        "3", "5", "6", "7", "8", "9", "10", "11", "12",
    ]
    assert len(rules) == 10 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert rules[0]["condition_text"] is not None
    assert rules[0]["evidence"]["fixed_constants"] == (
        ["$9,699 base amount", "$5,659 maximum", "$3,285 threshold", "$15,358 cap"]
        if language == "en" else
        ["9 699 $ montant de base", "5 659 $ maximum", "3 285 $ seuil", "15 358 $ maximum"]
    )
    with pymupdf.open(stream=data, filetype="pdf") as document:
        page = document[86]
        source = " ".join(page.get_text("text").split())
        for field in fields:
            assert 0 <= field["bbox"][0] < field["bbox"][2] <= page.rect.width
            assert 0 <= field["bbox"][1] < field["bbox"][3] <= page.rect.height
            assert field["decimal_divider_x"] is not None
        assert all(" ".join(rule["rule_text"].split()) in source for rule in rules)
        assert all(rule["condition_text"] is None or rule["condition_text"] in source
                   for rule in rules)

    database = tmp_path / f"t2203-bc-disability-transfer-page87-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-bc428mj-disability-transfer-v1"]
    stored_rules = [rule for rule in contract["rules"]
                    if ":bc428mj-disability-transfer:" in rule["rule_id"]]
    assert len(stored) == 9 and len(stored_rules) == 10
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith(":transfer"))
    assert any(target["field_id"] == f"T2203:{manifest['edition']}:line_column:58480.6:0:decimal"
               and target["relationship"] == "output" for target in transfer["static_field_targets"])
    values = {field["field_id"]: f"{6200 + index}.{index + 31:02d}"
              for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-bc-disability-transfer-page87-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 86, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 86, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-bc-disability-transfer-page87-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_bc_disability_self_page87_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nl428_disability_self_candidates(
        data, manifest["edition"], language, jurisdiction="BC",
    )
    rules = extract_t2203_nl428_disability_self_rules(
        manifest["edition"], language, fields, jurisdiction="BC",
    )
    assert [field["printed_identifier"] for field in fields] == ["3", "5", "6", "7"]
    assert len(rules) == 5 and all(rule["logic_status"] == "written_only" for rule in rules)
    assert rules[0]["rule_text"] in (" ".join(pymupdf.open(stream=data, filetype="pdf")[86].get_text().split()))
    assert all(" ".join(rule["rule_text"].split()) in
               " ".join(pymupdf.open(stream=data, filetype="pdf")[86].get_text().split())
               for rule in rules)
    assert rules[0]["evidence"]["fixed_constants"] == (
        ["$9,699 base amount", "$5,659 maximum", "$3,285 threshold", "$15,358 maximum"]
        if language == "en" else
        ["9 699 $ montant de base", "5 659 $ maximum", "3 285 $ seuil", "15 358 $ maximum"]
    )
    database = tmp_path / f"t2203-bc-disability-page87-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    stored = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-bc428mj-disability-self-v1"]
    stored_rules = [rule for rule in contract["rules"] if ":bc428mj-disability-self:" in rule["rule_id"]]
    assert len(stored) == 4 and len(stored_rules) == 5
    transfer = next(rule for rule in stored_rules if rule["rule_id"].endswith(":transfer"))
    assert any(target["field_id"] == f"T2203:{manifest['edition']}:line_column:58440.6:0:decimal"
               and target["relationship"] == "output" for target in transfer["static_field_targets"])
    values = {field["field_id"]: f"{4100 + index}.{index + 21:02d}"
              for index, field in enumerate(stored)}
    output = tmp_path / f"t2203-bc-disability-page87-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(output, database, "T2203", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        checks = []
        for field in stored:
            whole, cents = values[field["field_id"]].split(".")
            checks.extend([
                {"page_index": 86, "text": whole,
                 "bbox": [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]]},
                {"page_index": 86, "text": cents,
                 "bbox": [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]]},
            ])
        checks_path = tmp_path / f"t2203-bc-disability-page87-{language}-checks.json"
        checks_path.write_text(json.dumps(checks), encoding="utf-8")
        rendered = subprocess.run(
            ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        report = json.loads(rendered.stdout)
        assert report["renderer"] == "pdfjs-dist/5.4.624"
        assert report["pass"] is True and len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428_tax_table_bilingual_brackets_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nb428_tax_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_nb428_tax_table_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[37].get_text("text").split())
    assert len(fields) == 18 and len(rules) == 18
    assert sum(field["printed_identifier"] == "1" for field in fields) == 1
    assert sum(field["printed_identifier"] == "13" for field in fields) == 1
    steps = [field for field in fields if field["identifier_kind"] == "worksheet_step"]
    assert len(steps) == 16
    assert {field["printed_identifier"] for field in steps} == {"2", "4", "6", "8"}
    assert {field["occurrence"] for field in steps} == set(range(4))
    assert all(field["page_index"] == 37 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 37
               and rule["rule_text"] in source for rule in rules)
    assert all(rule["condition_text"] is None or all(
        phrase in source for phrase in rule["condition_text"].split("; ")
    ) for rule in rules)
    last_rate = next(rule for rule in rules if rule["rule_id"].endswith("bracket4:step6-rate"))
    assert last_rate["evidence"]["fixed_constants"] == (["19.50%"] if language == "en"
                                                            else ["19,50 %"])
    assert len([rule for rule in rules if ":bracket" in rule["rule_id"]]) == 16


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428_family_income_bilingual_fields_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nb428_family_income_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_nb428_family_income_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[38].get_text("text").split())
    assert len(fields) == len(rules) == 11
    assert [(f["printed_identifier"], f["occurrence"]) for f in fields] == [
        ("34", 0), ("34", 1), ("35", 0), ("35", 1), ("36", 0), ("36", 1),
        ("37", 0), ("37", 1), ("38", 0), ("38", 1), ("39", 0),
    ]
    assert all(f["page_index"] == 38 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] is not None for f in fields)
    assert all(r["source_page_index"] == 38 and r["logic_status"] == "written_only"
               and r["rule_text"] in source for r in rules)
    by_line = {}
    for field in fields:
        by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    total = next(r for r in rules if r["rule_id"].endswith("line39-columns-sum"))
    assert total["input_field_ids"] == [by_line["38"][0], by_line["38"][1]]
    assert total["output_field_ids"] == [by_line["39"][0]]
    assert "line 45" in total["rule_text"] if language == "en" else "ligne 45" in total["rule_text"]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428_page39_and_tax_payable_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_nb428_family_income_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    low_income_fields = extract_t2203_nb428_low_income_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    tax_payable_fields = extract_t2203_nb428_tax_payable_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    fields = [*fields, *low_income_fields, *tax_payable_fields]
    database = tmp_path / f"nb-sections-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    expected_ids = {field["field_id"] for field in fields}
    stored = [field for artifact in contract["artifacts"]
              for field in artifact.get("static_field_candidates", [])
              if field["field_id"] in expected_ids]
    assert {field["field_id"] for field in stored} == {field["field_id"] for field in fields}
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"nb-sections-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428_low_income_page39_geometry_and_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    family = extract_t2203_nb428_family_income_candidates(data, manifest["edition"], language)
    fields = extract_t2203_nb428_low_income_candidates(data, manifest["edition"], language)
    rules = extract_t2203_nb428_low_income_rules(manifest["edition"], language, fields, family)
    with pymupdf.open(pdf) as document:
        page = document[38]
        source = " ".join(page.get_text("text").split())
        operators = [w for w in page.get_text("words") if w[4] in {"+", "−", "-", "=", "×"}]
    assert len(fields) == len(rules) == 13
    assert [f["printed_identifier"] for f in fields] == [
        "31", "32", "33", "40", "41", "42", "43", "44", "45", "47", "49", "50", "51",
    ]
    assert all(f["page_index"] == 38 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] is not None for f in fields)
    assert all(rule["source_page_index"] == 38 and rule["logic_status"] == "written_only"
               and rule["rule_text"] in source for rule in rules)
    by_line = {f["printed_identifier"]: f for f in fields}
    assert by_line["41"]["evidence"]["printed_box_number"] == "61570"
    assert by_line["42"]["evidence"]["printed_box_number"] == "61580"
    assert by_line["43"]["evidence"]["printed_box_number"] == "61590"
    assert by_line["49"]["evidence"]["fixed_constants"] == "3%"
    family_transfer = next(r for r in rules if r["rule_id"].endswith("line45-family-income-transfer"))
    assert family_transfer["input_field_ids"] == [next(f["field_id"] for f in family if f["printed_identifier"] == "39")]
    assert family_transfer["output_field_ids"] == [by_line["45"]["field_id"]]
    for field in fields:
        if field["evidence"]["operator_excluded"]:
            x0, y0, x1, y1 = field["bbox"]
            assert all(not (x0 < (w[0]+w[2])/2 < x1 and y0 < (w[1]+w[3])/2 < y1)
                       for w in operators)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nb428_tax_payable_page40_geometry_rules_and_part5_transfer(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = extract_t2203_nb428_tax_payable_candidates(data, manifest["edition"], language)
    edition = manifest["edition"]
    related = [
        {"field_id": f"T2203:{edition}:nb428mj:line:51:0:decimal", "printed_identifier": "51"},
        {"field_id": f"T2203:{edition}:nb428mj:line:40:0:decimal", "printed_identifier": "40"},
        {"field_id": f"T2203:{edition}:line:4:1:decimal", "printed_identifier": "4"},
    ]
    rules = extract_t2203_nb428_tax_payable_rules(edition, language, fields, related)
    with pymupdf.open(pdf) as document:
        page = document[39]
        source = " ".join(page.get_text("text").split())
        operators = [w for w in page.get_text("words") if w[4] in {"+", "−", "-", "=", "×"}]
    assert len(fields) == len(rules) == 11
    assert [f["printed_identifier"] for f in fields] == [str(n) for n in range(52, 63)]
    assert all(f["page_index"] == 39 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] is not None for f in fields)
    assert all(r["source_page_index"] == 39 and r["logic_status"] == "written_only"
               and r["rule_text"] in source for r in rules)
    by_line = {f["printed_identifier"]: f for f in fields}
    assert by_line["57"]["evidence"]["fixed_constants"] == "$500 maximum"
    assert by_line["59"]["evidence"]["fixed_constants"] == "$2,000 maximum"
    assert by_line["61"]["evidence"]["fixed_constants"] == "$125,000 maximum"
    line62 = next(r for r in rules if r["rule_id"].endswith("line62-zero-floor-and-part5-transfer"))
    assert line62["input_field_ids"] == [by_line["60"]["field_id"], by_line["61"]["field_id"]]
    assert line62["output_field_ids"] == [by_line["62"]["field_id"], related[-1]["field_id"]]
    for field in fields:
        if field["evidence"]["operator_excluded"]:
            x0, y0, x1, y1 = field["bbox"]
            assert all(not (x0 < (w[0]+w[2])/2 < x1 and y0 < (w[1]+w[3])/2 < y1)
                       for w in operators)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_adjusted_family_income_two_column_worksheet(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_ns428_family_income_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_ns428_family_income_rules(manifest["edition"], language, fields)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[30].get_text("text").split())
    assert len(fields) == 11 and len(rules) == 11
    assert [(f["printed_identifier"], f["occurrence"]) for f in fields] == [
        ("34", 0), ("34", 1), ("35", 0), ("35", 1), ("36", 0), ("36", 1),
        ("37", 0), ("37", 1), ("38", 0), ("38", 1), ("39", 0),
    ]
    assert all(f["page_index"] == 30 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] is not None for f in fields)
    assert all(r["source_page_index"] == 30 and r["logic_status"] == "written_only"
               and r["rule_text"] in source for r in rules)
    by_line = {}
    for f in fields:
        by_line.setdefault(f["printed_identifier"], {})[f["occurrence"]] = f["field_id"]
    total = next(r for r in rules if r["rule_id"].endswith("line39-columns-sum"))
    assert total["input_field_ids"] == [by_line["38"][0], by_line["38"][1]]
    assert total["output_field_ids"] == [by_line["39"][0]]
    assert all(r["evidence"]["localized_source_text"] in source for r in rules)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_family_income_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_ns428_family_income_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    database = tmp_path / f"ns-family-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    expected_ids = {field["field_id"] for field in fields}
    stored = [field for artifact in contract["artifacts"]
              for field in artifact.get("static_field_candidates", [])
              if field["field_id"] in expected_ids]
    assert {field["field_id"] for field in stored} == expected_ids
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"ns-family-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_adjustments_lines29_to33(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_ns428_adjustment_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_ns428_adjustment_rules(manifest["edition"], language, fields)
    page = read_pdf_geometry(pdf.read_bytes(), PdfiumBackend(), page_indices=(30,))[0]
    source = " ".join(page.text.split())
    operators = [word for word in page.of_kind("word")
                 if word.text in {"+", "−", "-", "=", "–"}]
    assert len(fields) == len(rules) == 5
    assert [f["printed_identifier"] for f in fields] == ["29", "30", "31", "32", "33"]
    assert all(f["page_index"] == 30 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] == 552. for f in fields)
    by_line = {f["printed_identifier"]: f for f in fields}
    assert by_line["32"]["evidence"]["printed_box_number"] == "52480"
    for field in fields:
        x0, y0, x1, y1 = field["bbox"]
        if field["printed_identifier"] in {"30", "31", "32", "33"}:
            assert all(not (x0 < (word.bbox.left + word.bbox.right) / 2 < x1
                            and y0 < (word.bbox.top + word.bbox.bottom) / 2 < y1)
                       for word in operators)
    assert all(rule["rule_text"] in source and rule["logic_status"] == "written_only"
               and rule["source_page_index"] == 30 for rule in rules)
    diff = next(rule for rule in rules if rule["rule_id"].endswith("line31-zero-floor"))
    assert diff["input_field_ids"] == [by_line["29"]["field_id"], by_line["30"]["field_id"]]
    assert diff["output_field_ids"] == [by_line["31"]["field_id"]]
    foreign = next(rule for rule in rules if rule["rule_id"].endswith("line30-foreign-tax-credit"))
    assert foreign["condition_text"] == ("Residents of Nova Scotia only" if language == "en"
                                         else "Résidents de la Nouvelle-Écosse seulement")


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_adjustments_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    fields = extract_t2203_ns428_adjustment_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    database = tmp_path / f"ns-adjustments-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    expected_ids = {field["field_id"] for field in fields}
    stored = [field for artifact in contract["artifacts"]
              for field in artifact.get("static_field_candidates", [])
              if field["field_id"] in expected_ids]
    assert {field["field_id"] for field in stored} == expected_ids
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"ns-adjustments-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_low_income_reduction_page31(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    adjustment = extract_t2203_ns428_adjustment_candidates(pdf.read_bytes(), manifest["edition"], language)
    family = extract_t2203_ns428_family_income_candidates(pdf.read_bytes(), manifest["edition"], language)
    fields = extract_t2203_ns428_low_income_candidates(pdf.read_bytes(), manifest["edition"], language)
    rules = extract_t2203_ns428_low_income_rules(
        manifest["edition"], language, fields, [*adjustment, *family],
    )
    page = read_pdf_geometry(pdf.read_bytes(), PdfiumBackend(), page_indices=(30,))[0]
    source = " ".join(page.text.split())
    operators = [word for word in page.of_kind("word")
                 if word.text in {"+", "−", "-", "=", "×"}]
    assert len(fields) == 13 and len(rules) == 14
    assert [(f["printed_identifier"], f["value_type"], f["occurrence"]) for f in fields] == [
        ("40", "decimal", 0), ("41", "decimal", 0), ("42", "decimal", 0),
        ("43", "decimal", 0), ("44", "decimal", 0), ("45", "integer", 0),
        ("45", "decimal", 1), ("46", "decimal", 0), ("47", "decimal", 0),
        ("49", "decimal", 0), ("51", "decimal", 0), ("52", "decimal", 0),
        ("53", "decimal", 0),
    ]
    by_key = {(f["printed_identifier"], f["value_type"]): f for f in fields}
    for line, box in (("41", "61950"), ("42", "61970"), ("43", "61990")):
        assert by_key[(line, "decimal")]["evidence"]["printed_box_number"] == box
    assert by_key[("45", "integer")]["evidence"]["printed_box_number"] == "60999"
    assert by_key[("47", "decimal")]["decimal_divider_x"] is None
    assert by_key[("49", "decimal")]["decimal_divider_x"] is None
    for field in fields:
        x0, y0, x1, y1 = field["bbox"]
        if field["evidence"]["operator_excluded"]:
            assert all(not (x0 < (word.bbox.left + word.bbox.right) / 2 < x1
                            and y0 < (word.bbox.top + word.bbox.bottom) / 2 < y1)
                       for word in operators)
    assert all(r["logic_status"] == "written_only" and r["source_page_index"] == 30 for r in rules)
    count_rule = next(r for r in rules if r["rule_id"].endswith("line45-child-credit"))
    assert count_rule["input_field_ids"] == [by_key[("45", "integer")]["field_id"]]
    assert count_rule["output_field_ids"] == [by_key[("45", "decimal")]["field_id"]]
    transfer = next(r for r in rules if r["rule_id"].endswith("line47-transfer"))
    assert transfer["input_field_ids"] == [next(f["field_id"] for f in family if f["printed_identifier"] == "39")]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_page31_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    fields = [
        *extract_t2203_ns428_adjustment_candidates(data, manifest["edition"], language),
        *extract_t2203_ns428_family_income_candidates(data, manifest["edition"], language),
        *extract_t2203_ns428_low_income_candidates(data, manifest["edition"], language),
    ]
    assert len(fields) == len({field["field_id"] for field in fields}) == 29
    database = tmp_path / f"ns-page31-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    expected_ids = {field["field_id"] for field in fields}
    stored = [field for artifact in contract["artifacts"]
              for field in artifact.get("static_field_candidates", [])
              if field["field_id"] in expected_ids]
    assert {field["field_id"] for field in stored} == expected_ids
    values = {field["field_id"]: (
        str(index + 1) if field["value_type"] == "integer" else f"{index + 1}.25"
    ) for index, field in enumerate(fields)}
    output = tmp_path / f"ns-page31-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_eligible_dependant_rule_links_nova_scotia_line58160(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-ns-dependant-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    rule = next(rule for rule in contract["rules"]
                if rule["rule_id"].endswith("ns428mj-low-income:line43-claim"))
    assert {target["field_id"]: target["relationship"]
            for target in rule["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:line_column:58160.3:0:decimal": "input",
        f"T2203:{manifest['edition']}:ns428mj:line:43:0:decimal": "output",
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_page32_credit_rows_and_written_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    adjustment = extract_t2203_ns428_adjustment_candidates(data, manifest["edition"], language)
    family = extract_t2203_ns428_family_income_candidates(data, manifest["edition"], language)
    low = extract_t2203_ns428_low_income_candidates(data, manifest["edition"], language)
    fields = extract_t2203_ns428_page32_candidates(data, manifest["edition"], language)
    part5 = {"field_id": f"T2203:{manifest['edition']}:line:3:0:decimal",
             "printed_identifier": "3", "occurrence": 0}
    taxable_income = {"field_id": f"T2203:{manifest['edition']}:ns428mj:line:1:0:decimal",
                      "printed_identifier": "1", "occurrence": 0,
                      "extraction_method": "t2203-ns428mj-tax-table-page30-v1"}
    all_candidates = [*adjustment, *family, *low, part5, taxable_income]
    rules = extract_t2203_ns428_page32_rules(
        manifest["edition"], language, fields, all_candidates,
    )
    with pymupdf.open(pdf) as document:
        page = document[31]
        source = " ".join(page.get_text("text").split())
        operators = [w for w in page.get_text("words") if w[4] in {"−", "-", "×", "="}]
    assert len(fields) == 18 and len(rules) == 19
    assert [(f["printed_identifier"], f["occurrence"]) for f in fields] == [
        ("54",0),("55",0),("55",1),("56",0),("57",0),("57",1),("58",0),
        ("59",0),("59",1),("60",0),("61",0),("62",0),("63",0),("64",0),
        ("65",0),("66",0),("67",0),("68",0),
    ]
    assert all(f["page_index"] == 31 and f["value_type"] == "decimal"
               and f["decimal_divider_x"] is not None for f in fields)
    by_line = {}
    for field in fields:
        by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field
    assert by_line["55"][0]["evidence"]["printed_box_number"] == "62100"
    assert by_line["57"][0]["evidence"]["printed_box_number"] == "62150"
    assert by_line["59"][1]["evidence"]["printed_box_number"] == "62180"
    assert by_line["55"][1]["evidence"]["fixed_constants"] == "75% and $750 maximum"
    assert by_line["57"][1]["evidence"]["fixed_constants"] == "25%"
    assert by_line["59"][1]["evidence"]["fixed_constants"] == "20% and $2,000 maximum"
    assert by_line["67"][0]["evidence"]["fixed_constants"] == "$1,000"
    assert by_line["55"][0]["decimal_divider_x"] == (318. if language == "en" else 321.)
    for field in fields:
        if field["evidence"]["operator_excluded"]:
            x0,y0,x1,y1=field["bbox"]
            assert all(not (x0 < (w[0]+w[2])/2 < x1 and y0 < (w[1]+w[3])/2 < y1)
                       for w in operators)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 31
               for rule in rules)
    for rule in rules:
        if rule["rule_id"].endswith(("line54-transfer","line55-credit","line57-food-bank-credit",
                                    "line59-labour-credit","line68-zero-floor")):
            assert rule["rule_text"]
    output_transfer = next(r for r in rules if r["rule_id"].endswith("line68-part5-transfer"))
    assert output_transfer["input_field_ids"] == [by_line["68"][0]["field_id"]]
    assert output_transfer["output_field_ids"] == [part5["field_id"]]
    age_rule = next(r for r in rules if r["rule_id"].endswith("line67-age-credit"))
    assert age_rule["input_field_ids"] == [taxable_income["field_id"]]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428_page32_fields_ingest_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-ns-page32-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    artifact = describe_form(database, "T2203", language, manifest["edition"])["artifacts"][0]
    fields = [f for f in artifact["static_field_candidates"]
              if f["extraction_method"] == "t2203-ns428mj-page32-v1"]
    rules = [r for r in describe_form(database, "T2203", language, manifest["edition"])["rules"]
             if ":ns428mj-page32:" in r["rule_id"]]
    assert len(fields) == 18 and len(rules) == 19
    assert len(artifact["static_field_candidates"]) == (2292 if language == "en" else 2307)
    nb_medical = [f for f in artifact["static_field_candidates"]
                  if f["extraction_method"] == "t2203-nb428mj-medical-page45-v1"]
    nb_medical_rules = [r for r in describe_form(
        database, "T2203", language, manifest["edition"],
    )["rules"] if ":nb428mj-medical:" in r["rule_id"]]
    assert len(nb_medical) == 13 and len(nb_medical_rules) == 15
    medical_transfers = [r for r in nb_medical_rules if r["rule_id"].endswith((":me_out:3", ":dep_out:14"))]
    assert len(medical_transfers) == 2
    assert all(r["static_field_targets"] for r in medical_transfers)
    assert {target["field_id"] for rule in medical_transfers
            for target in rule["static_field_targets"] if target["relationship"] == "output"} == {
        f"T2203:{manifest['edition']}:line_column:ME.7:0:decimal",
        f"T2203:{manifest['edition']}:line_column:58729.7:0:decimal",
    }
    all_rules = describe_form(database, "T2203", language, manifest["edition"])["rules"]
    nb_dividend = [f for f in artifact["static_field_candidates"]
                   if f["extraction_method"] == "t2203-nb428mj-dividend-page45-v1"]
    nb_dividend_rules = [r for r in all_rules if ":nb428mj-dividend:line13:" in r["rule_id"]]
    assert len(nb_dividend) == 6 and len(nb_dividend_rules) == 7
    dividend_transfer = next(r for r in nb_dividend_rules if r["rule_id"].endswith(":transfer:6"))
    assert {target["field_id"] for target in dividend_transfer["static_field_targets"]
            if target["relationship"] == "output"} == {
        f"T2203:{manifest['edition']}:nb428mj:line:13:0:decimal",
    }
    nb_political = [f for f in artifact["static_field_candidates"]
                    if f["extraction_method"] == "t2203-nb428mj-political-page45-v1"]
    nb_political_rules = [r for r in all_rules if ":nb428mj-political:line57:" in r["rule_id"]]
    assert len(nb_political) == 12 and len(nb_political_rules) == 17
    political_transfer = next(r for r in nb_political_rules if r["rule_id"].endswith(":transfer"))
    assert {target["field_id"] for target in political_transfer["static_field_targets"]
            if target["relationship"] == "output"} == {
        f"T2203:{manifest['edition']}:nb428mj:line:57:0:decimal",
    }
    on_tax_fields = [f for f in artifact["static_field_candidates"]
                     if f["extraction_method"] == "t2203-on428mj-tax-table-page46-v1"]
    on_tax_rules = [r for r in all_rules if ":on428mj-tax-table:" in r["rule_id"]]
    assert len(on_tax_fields) == 21 and len(on_tax_rules) == 22
    on_tax_table_outputs = {target["field_id"] for rule in on_tax_rules
                            for target in rule["static_field_targets"]
                            if target["relationship"] == "output"}
    assert {field["field_id"] for field in on_tax_fields} <= on_tax_table_outputs
    on_surtax_fields = [f for f in artifact["static_field_candidates"]
                        if f["extraction_method"] == "t2203-on428mj-page47-surtax-v1"]
    on_surtax_rules = [r for r in all_rules if ":on428mj-page47:" in r["rule_id"]]
    assert len(on_surtax_fields) == 17 and len(on_surtax_rules) == 17
    on_surtax_targets = {target["field_id"] for rule in on_surtax_rules
                         for target in rule["static_field_targets"]
                         if target["relationship"] == "output"}
    assert {field["field_id"] for field in on_surtax_fields} == on_surtax_targets
    on_tax_fields_page48 = [f for f in artifact["static_field_candidates"]
                            if f["extraction_method"] == "t2203-on428mj-page48-tax-v1"]
    on_tax_rules_page48 = [r for r in all_rules if ":on428mj-page48:" in r["rule_id"]]
    assert len(on_tax_fields_page48) == 12 and len(on_tax_rules_page48) == 13
    page48_outputs = {target["field_id"] for rule in on_tax_rules_page48
                      for target in rule["static_field_targets"]
                      if target["relationship"] == "output"}
    assert {field["field_id"] for field in on_tax_fields_page48} <= page48_outputs
    donation_transfer = next(rule for rule in on_tax_rules_page48
                             if rule["rule_id"].endswith("nonresident-transfer59-to69"))
    assert donation_transfer["condition_text"] is not None
    lift_fields = [f for f in artifact["static_field_candidates"]
                   if f["extraction_method"] == "t2203-on428-a-mj-page49-lift-v1"]
    lift_rules = [r for r in all_rules if ":on428-a-mj-page49:" in r["rule_id"]]
    assert len(lift_fields) == 17 and len(lift_rules) == 24
    lift_outputs = {target["field_id"] for rule in lift_rules
                    for target in rule["static_field_targets"]
                    if target["relationship"] == "output"}
    assert {field["field_id"] for field in lift_fields} <= lift_outputs
    lift_transfer = next(rule for rule in lift_rules
                         if rule["rule_id"].endswith("transfer20-to-on428-line62"))
    assert {target["field_id"]: target["relationship"]
            for target in lift_transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:on428-a-mj:page49:line:20:0:decimal": "input",
        f"T2203:{manifest['edition']}:on428mj:page48:line:62:0:decimal": "output",
    }
    spouse_lift_fields = [f for f in artifact["static_field_candidates"]
                          if f["extraction_method"] == "t2203-on428-a-mj-page50-lift-v1"]
    spouse_lift_rules = [r for r in all_rules if ":on428-a-mj-page50:" in r["rule_id"]]
    assert len(spouse_lift_fields) == 18 and len(spouse_lift_rules) == 22
    spouse_lift_outputs = {target["field_id"] for rule in spouse_lift_rules
                            for target in rule["static_field_targets"]
                            if target["relationship"] == "output"}
    assert {field["field_id"] for field in spouse_lift_fields} <= spouse_lift_outputs
    final_lift_transfer = next(rule for rule in spouse_lift_rules
                               if rule["rule_id"].endswith("transfer41-to-on428-line62"))
    assert {target["field_id"]: target["relationship"]
            for target in final_lift_transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:on428-a-mj:page50:line:41:0:decimal": "input",
        f"T2203:{manifest['edition']}:on428mj:page48:line:62:0:decimal": "output",
    }
    on_s2_fields = [f for f in artifact["static_field_candidates"]
                    if f["extraction_method"] == "t2203-on-s2-mj-page51-v1"]
    on_s2_rules = [r for r in all_rules if ":on-s2-mj-page51:" in r["rule_id"]]
    assert len(on_s2_fields) == 11 and len(on_s2_rules) == 12
    on_s2_outputs = {target["field_id"] for rule in on_s2_rules
                     for target in rule["static_field_targets"]
                     if target["relationship"] == "output"}
    assert {field["field_id"] for field in on_s2_fields} <= on_s2_outputs
    spouse_transfer = next(rule for rule in on_s2_rules
                           if rule["rule_id"].endswith("transfer11-to-58640-ON"))
    assert {target["field_id"]: target["relationship"]
            for target in spouse_transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:on-s2-mj:page51:line:11:0:decimal": "input",
        f"T2203:{manifest['edition']}:line_column:58640.8:0:decimal": "output",
    }
    on_worksheet_fields = [f for f in artifact["static_field_candidates"]
                           if f["extraction_method"] == "t2203-on428mj-worksheet-page52-v1"]
    on_worksheet_rules = [r for r in all_rules if ":on428mj-worksheet:" in r["rule_id"]]
    on_worksheet_destination = [f for f in artifact["static_field_candidates"]
                                if f["extraction_method"] == "t2203-part3-central-58185-v1"]
    assert len(on_worksheet_fields) == 21 and len(on_worksheet_rules) == 25
    assert len(on_worksheet_destination) == 1
    assert on_worksheet_destination[0]["field_id"] == f"T2203:{manifest['edition']}:line_column:58185.8:0:decimal"
    assert {on_worksheet_destination[0]["field_id"]} <= {
        target["field_id"] for rule in on_worksheet_rules
        for target in rule["static_field_targets"] if target["relationship"] == "output"
    }
    transfer = next(r for r in rules if r["rule_id"].endswith("line68-part5-transfer"))
    assert {t["field_id"]: t["relationship"] for t in transfer["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:ns428mj:line:68:0:decimal": "input",
        f"T2203:{manifest['edition']}:line:3:0:decimal": "output",
    }
    age_rule = next(r for r in rules if r["rule_id"].endswith("line67-age-credit"))
    assert {t["field_id"]: t["relationship"] for t in age_rule["static_field_targets"]} == {
        f"T2203:{manifest['edition']}:ns428mj:line:1:0:decimal": "input",
        f"T2203:{manifest['edition']}:ns428mj:line:67:0:decimal": "output",
    }
    values = {f["field_id"]: f"{i+1}.25" for i,f in enumerate(fields)}
    output = tmp_path / f"t2203-ns-page32-{language}-filled.pdf"
    result = fill_static_form(
        pdf, values, output, database, "T2203", manifest["edition"], language,
    )
    assert {f["field_id"]: f["value"] for f in result["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428_family_income_two_column_geometry_and_rules(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    candidates = extract_t2203_pe428_family_income_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = extract_t2203_pe428_family_income_rules(manifest["edition"], language, candidates)
    assert len(candidates) == 11
    assert len(rules) == 11
    assert all(candidate["value_type"] == "decimal" and candidate["page_index"] == 22
               for candidate in candidates)
    assert all(candidate["decimal_divider_x"] in {444.0, 552.0} for candidate in candidates)
    assert [candidate["printed_identifier"] for candidate in candidates[-3:]] == ["34", "34", "35"]
    assert candidates[-1]["bbox"][1] == pytest.approx(477.5 if language == "fr" else 444.5)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 22
               for rule in rules)
    with pymupdf.open(pdf) as document:
        source = " ".join(document[22].get_text("text").split())
    assert all(" ".join(rule["evidence"]["localized_source_text"].split()) in source
               for rule in rules)
    assert {field_id for rule in rules for field_id in rule["output_field_ids"]} == {
        candidate["field_id"] for candidate in candidates
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_pe428_adjustment_lines_21_to_29_bilingual(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    candidates = extract_t2203_pe428_adjustments_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    source_candidates = [{
        "field_id": f"T2203:{manifest['edition']}:line_column:{line}.2:0:{'integer' if line == '58230' else 'decimal'}",
        "printed_identifier": line, "evidence": {"jurisdiction_code": "PE"},
    } for line in ("58230", "58360", "58365", "58500")]
    rules = extract_t2203_pe428_adjustments_rules(
        manifest["edition"], language, candidates, source_candidates,
    )
    with pymupdf.open(pdf) as document:
        source = " ".join(document[22].get_text("text").split())
    assert len(candidates) == 9 and len(rules) == 10
    assert [(field["printed_identifier"], field["occurrence"]) for field in candidates[:2]] == [
        ("21", 0), ("21", 1),
    ]
    assert {field["value_type"] for field in candidates} == {"decimal", "percentage"}
    assert [field["value_type"] for field in candidates].count("percentage") == 2
    assert candidates[-2]["bbox"][1] == pytest.approx(159.5 if language == "fr" else 147.5)
    assert candidates[-1]["bbox"][1] == pytest.approx(267.5 if language == "fr" else 246.5)
    assert all(" ".join(rule["rule_text"].split()) in source for rule in rules)
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("line29-transfer"))
    assert transfer["input_field_ids"] == [candidates[-1]["field_id"]]
    line21_source = next(rule for rule in rules if rule["rule_id"].endswith("line21-source"))
    assert line21_source["input_field_ids"] == [field["field_id"] for field in source_candidates]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nl428_rules_preserve_exact_localized_source_text(language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    candidates = extract_t2203_nl428_first_page_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    table_candidates = extract_t2203_nl428_tax_table_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    rules = (extract_t2203_nl428_first_page_rules(
        manifest["edition"], language, candidates + table_candidates,
    ) + extract_t2203_nl428_tax_table_rules(
        manifest["edition"], language, table_candidates,
    ))
    with pymupdf.open(pdf) as document:
        page_text = " ".join(document[13].get_text("text").split())
    assert len(candidates) == 15
    assert len(table_candidates) == 32
    assert len(rules) == 44
    assert all(rule["evidence"]["localized_source_text"] in page_text for rule in rules)
    selection_rules = [rule for rule in rules if rule["rule_id"].endswith((
        "line16-from-lines2-8", "line16-from-lines9-15",
    ))]
    assert len(selection_rules) == 2
    assert all(rule["logic_status"] == "written_only" for rule in rules)
    assert all(rule["input_field_ids"] == [
        f"T2203:T2203-2025-printed:nl428mj:line:8:{column}:decimal"
        for column in range(4)
    ] and rule["output_field_ids"] == [
        "T2203:T2203-2025-printed:line:16:0:decimal",
    ] for rule in [selection_rules[0]])
    assert all(rule["input_field_ids"] == [
        f"T2203:T2203-2025-printed:nl428mj:line:15:{column}:decimal"
        for column in range(4)
    ] and rule["output_field_ids"] == [
        "T2203:T2203-2025-printed:line:16:0:decimal",
    ] for rule in [selection_rules[1]])
    assert {c["printed_identifier"] for c in table_candidates} == {
        "2", "4", "6", "8", "9", "11", "13", "15",
    }
    assert all(c["value_type"] == "decimal" and c["page_index"] == 13
               and c["decimal_divider_x"] is not None for c in table_candidates)
    assert len({c["field_id"] for c in table_candidates}) == 32
    assert all(field["evidence"]["bracket_header"] in field["description"]
               and field["evidence"]["localized_row_description"] in field["description"]
               for field in table_candidates)
    assert ("Montant de la ligne 1" if language == "fr" else "Amount from line 1") in next(
        field["description"] for field in table_candidates
        if field["printed_identifier"] == "2" and field["occurrence"] == 0
    )
    table_rules = extract_t2203_nl428_tax_table_rules(
        manifest["edition"], language, table_candidates,
    )
    line4_column1 = next(rule for rule in table_rules if rule["rule_id"].endswith("table-line4-column1"))
    assert line4_column1["input_field_ids"] == [
        f"T2203:{manifest['edition']}:nl428mj:line:2:0:decimal",
    ]
    assert line4_column1["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nl428mj:line:4:0:decimal",
    ]
    page15_candidates = extract_t2203_nl428_second_page_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    source_candidates = (
        extract_t2203_part3_candidates(pdf.read_bytes(), manifest["edition"], language)
        + extract_t2203_part3_exception_candidates(pdf.read_bytes(), manifest["edition"], language)
    )
    page15_rules = extract_t2203_nl428_second_page_rules(
        manifest["edition"], language, page15_candidates,
        candidates + table_candidates + page15_candidates + source_candidates,
    )
    with pymupdf.open(pdf) as document:
        page15_text = " ".join(document[14].get_text("text").split())
        page15_words = document[14].get_text("words")
    assert len(page15_candidates) == 21
    assert len(page15_rules) == 20
    assert all(rule["evidence"]["localized_source_text"] in page15_text
               for rule in page15_rules)
    assert {(field["printed_identifier"], field["occurrence"]) for field in page15_candidates} >= {
        ("29", 0), ("29", 1), ("34", 0), ("34", 1), ("49", 0),
    }
    for field in page15_candidates:
        if field["value_type"] != "percentage":
            continue
        percent_words = [word for word in page15_words if word[4] == "%"
                         and field["bbox"][1] - 1 <= word[1] <= field["bbox"][3] + 1
                         and field["bbox"][2] < word[0] < field["bbox"][2] + 5]
        assert percent_words
    line29_sum = next(rule for rule in page15_rules if rule["rule_id"].endswith("line29-sum"))
    assert len(line29_sum["input_field_ids"]) == 5
    assert line29_sum["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nl428mj-page15:line:29:0:decimal",
    ]
    line48_rule = next(rule for rule in page15_rules if rule["rule_id"].endswith("line48"))
    assert "61750" in line48_rule["condition_text"] and "61820" in line48_rule["condition_text"]

    page16_candidates = extract_t2203_nl428_third_page_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    page16_rules = extract_t2203_nl428_third_page_rules(
        manifest["edition"], language, page16_candidates, page15_candidates,
    )
    with pymupdf.open(pdf) as document:
        page16_text = " ".join(document[15].get_text("text").split())
    assert len(page16_candidates) == 27
    assert {field["printed_identifier"] for field in page16_candidates} == {
        "50", "51", "52", "53", "54", "55", "56", "57", "58", "59", "60",
        "61", "62", "63", "64", "65", "67", "68", "69", "70", "71", "72",
    }
    assert sum(field["printed_identifier"] in {"52", "53", "54", "55", "56"}
               for field in page16_candidates) == 10
    assert len(page16_rules) == 21
    assert len({rule["rule_id"] for rule in page16_rules}) == len(page16_rules)
    assert all(rule["evidence"]["localized_source_text"] in page16_text
               for rule in page16_rules)
    assert all(rule["logic_status"] == "written_only" for rule in page16_rules)
    assert not any(field["printed_identifier"] == "66" for field in page16_candidates)
    line54_column1 = next(rule for rule in page16_rules
                          if rule["rule_id"].endswith("line54-column1"))
    assert line54_column1["input_field_ids"] == [
        f"T2203:{manifest['edition']}:nl428mj-page16:line:52:0:decimal",
        f"T2203:{manifest['edition']}:nl428mj-page16:line:53:0:decimal",
    ]
    assert line54_column1["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nl428mj-page16:line:54:0:decimal",
    ]
    line67_rule = next(rule for rule in page16_rules if rule["rule_id"].endswith("line67"))
    assert "16%" in line67_rule["condition_text"] if language == "en" else "16 %" in line67_rule["condition_text"]

    nls2_candidates = extract_t2203_nls2mj_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    nls2_rules = extract_t2203_nls2mj_rules(
        manifest["edition"], language, nls2_candidates,
        nls2_candidates + source_candidates,
    )
    with pymupdf.open(pdf) as document:
        nls2_text = " ".join(document[16].get_text("text").split())
    assert len(nls2_candidates) == 12
    assert {field["printed_identifier"] for field in nls2_candidates} == {str(n) for n in range(1, 13)}
    assert len(nls2_rules) == 13
    assert len({rule["rule_id"] for rule in nls2_rules}) == 13
    assert all(rule["evidence"]["localized_source_text"] in nls2_text for rule in nls2_rules)
    assert all(rule["logic_status"] == "written_only" for rule in nls2_rules)
    line5_rule = next(rule for rule in nls2_rules if rule["rule_id"].endswith("line5"))
    assert len(line5_rule["input_field_ids"]) == 4
    transfer_rule = next(rule for rule in nls2_rules if rule["rule_id"].endswith("transfer"))
    assert transfer_rule["input_field_ids"] == [
        f"T2203:{manifest['edition']}:nls2mj:line:12:0:decimal",
    ]
    assert transfer_rule["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58640.1:0:decimal",
    ]

    nls11_candidates = extract_t2203_nls11mj_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    nls11_rules = extract_t2203_nls11mj_rules(
        manifest["edition"], language, nls11_candidates,
        nls11_candidates + nls2_candidates + source_candidates,
    )
    with pymupdf.open(pdf) as document:
        nls11_text = " ".join(document[17].get_text("text").split())
    assert len(nls11_candidates) == 19
    assert len(nls11_rules) == 20
    assert {field["printed_identifier"] for field in nls11_candidates} == {str(n) for n in range(1, 18)}
    assert {(field["printed_identifier"],field["occurrence"],field["value_type"])
            for field in nls11_candidates if field["printed_identifier"] in {"3","4"}} == {
        ("3",0,"integer"),("3",1,"decimal"),("4",0,"integer"),("4",1,"decimal"),
    }
    assert all(rule["evidence"]["localized_source_text"] in nls11_text for rule in nls11_rules)
    assert all(rule["logic_status"] == "written_only" for rule in nls11_rules)
    assert not any(constant in field["description"] for field in nls11_candidates
                   for constant in ("32005", "$60", "$200", "8.7%", "5,000"))
    assert next(rule for rule in nls11_rules if rule["rule_id"].endswith("line3"))["input_field_ids"] == [
        f"T2203:{manifest['edition']}:nls11mj:line:3:0:integer",
    ]
    assert next(rule for rule in nls11_rules if rule["rule_id"].endswith("line3"))["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nls11mj:line:3:1:decimal",
    ]
    line3_instruction = next(rule for rule in nls11_rules if rule["rule_id"].endswith("line3"))
    line4_instruction = next(rule for rule in nls11_rules if rule["rule_id"].endswith("line4"))
    assert "32005" in line3_instruction["condition_text"]
    assert "32005" in line4_instruction["condition_text"] and "12" in line4_instruction["condition_text"]
    assert ("$200" if language == "en" else "200 $") in line4_instruction["condition_text"]
    assert "44,192" in next(rule for rule in nls11_rules if rule["rule_id"].endswith("line7"))["condition_text"] if language == "en" else "44 192" in next(rule for rule in nls11_rules if rule["rule_id"].endswith("line7"))["condition_text"]
    assert ("$5,000" if language == "en" else "5 000 $") in next(rule for rule in nls11_rules if rule["rule_id"].endswith("line14"))["condition_text"]
    transfer17_part3 = next(rule for rule in nls11_rules if rule["rule_id"].endswith("transfer17-part3"))
    transfer17_nls2 = next(rule for rule in nls11_rules if rule["rule_id"].endswith("transfer17-nls2"))
    assert transfer17_part3["output_field_ids"] == [
        f"T2203:{manifest['edition']}:line_column:58600.1:0:decimal",
    ]
    assert transfer17_nls2["output_field_ids"] == [
        f"T2203:{manifest['edition']}:nls2mj:line:4:0:decimal",
    ]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nss2mj_page33_ingest_rules_and_roundtrip(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    data = pdf.read_bytes()
    extracted = extract_t2203_nss2mj_page33_candidates(
        data, manifest["edition"], language,
    )
    assert len(extracted) == 15
    database = tmp_path / f"t2203-nss2mj-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nss2mj-page33-v1"]
    rules = [rule for rule in contract["rules"] if ":nss2mj-page33:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 17
    line6 = next(rule for rule in rules if rule["rule_id"].endswith("line6-divide-by-rate"))
    assert line6["logic_status"] == "written_only" and len(line6["static_field_targets"]) == 2
    transfer = next(rule for rule in rules if rule["rule_id"].endswith("line12-part3-transfer"))
    assert any(target["relationship"] == "input"
               and target["field_id"] == f"T2203:{manifest['edition']}:nss2mj:line:12:0:decimal"
               for target in transfer["static_field_targets"])
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-nss2mj-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_nss11mj_page34_geometry_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_nss11mj_page34_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    assert len(extracted) == 21
    database = tmp_path / f"t2203-nss11mj-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-nss11mj-page34-v1"]
    rules = [rule for rule in contract["rules"] if ":nss11mj-page34:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 23
    assert sum(field["value_type"] == "integer" for field in fields) == 2
    values = {
        field["field_id"]: (str(index + 1) if field["value_type"] == "integer" else f"{index + 1}.25")
        for index, field in enumerate(fields)
    }
    output = tmp_path / f"t2203-nss11mj-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ns428mj_page35_pdfplumber_ingest_fill_readback(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    extracted = extract_t2203_ns428mj_page35_candidates(
        pdf.read_bytes(), manifest["edition"], language,
    )
    assert len(extracted) == 21
    database = tmp_path / f"t2203-ns428-page35-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    fields = [field for field in artifact["static_field_candidates"]
              if field["extraction_method"] == "t2203-ns428mj-page35-v1"]
    rules = [rule for rule in contract["rules"] if ":ns428mj-page35:" in rule["rule_id"]]
    assert {field["field_id"] for field in fields} == {field["field_id"] for field in extracted}
    assert len(rules) == 25
    assert {field["evidence"]["worksheet_group"] for field in fields} == {
        "age", "spouse", "eligible", "dependant1", "dependant2", "dependant3", "dependant-total",
    }
    values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-ns428-page35-{language}-filled.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    readback = read_static_form(
        output, database, "T2203", manifest["edition"], language, list(values),
    )
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_standard_print_pdf_is_catalogued_without_claiming_fillable_support(
    tmp_path, language, suffix,
):
    offline_env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        offline_env.pop(key, None)
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    discovery = json.loads(
        (ROOT / f"specs/evidence/discovery-t2203-{language}.json").read_text(encoding="utf-8")
    )
    assert manifest["resource_kind"] == "standard_print_pdf_candidate"
    assert not any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        for resource in discovery["resources"]
    )

    database = tmp_path / f"t2203-{language}.sqlite"
    result = ingest_pdf(pdf, manifest, database)
    assert result["status"] == "catalogued_review_required"
    assert result["page_count"] == 106
    assert result["widget_count"] == 0
    assert result["has_xfa"] is False

    contract = describe_form(
        database, "T2203", language, "T2203-2025-printed",
        include_text_spans=True, include_vector_items=True,
    )
    artifact = contract["artifacts"][0]
    pe_medical_fields = [field for field in artifact["static_field_candidates"]
                         if field["extraction_method"] == "t2203-pe428mj-medical-page29-v1"]
    pe_medical_rules = [rule for rule in contract["rules"] if ":pe428mj-medical:" in rule["rule_id"]]
    assert len(pe_medical_fields) == 13 and len(pe_medical_rules) == 15
    assert all(rule["source_page_index"] == 28 and rule["logic_status"] == "written_only"
               for rule in pe_medical_rules)
    medical_outputs = {target["field_id"] for rule in pe_medical_rules
                       for target in rule["static_field_targets"]
                       if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:ME.2:0:decimal" in medical_outputs
    assert f"T2203:{manifest['edition']}:line_column:58729.2:0:decimal" in medical_outputs
    ns_medical_fields = [field for field in artifact["static_field_candidates"]
                         if field["extraction_method"] == "t2203-ns428mj-medical-page37-v1"]
    ns_medical_rules = [rule for rule in contract["rules"] if ":ns428mj-medical:" in rule["rule_id"]]
    assert len(ns_medical_fields) == 13 and len(ns_medical_rules) == 15
    assert all(rule["source_page_index"] == 36 and rule["logic_status"] == "written_only"
               for rule in ns_medical_rules)
    ns_medical_constants = {constant for rule in ns_medical_rules
                            for constant in rule["evidence"]["fixed_constants"]}
    assert ns_medical_constants == ({"$1,637", "3%"} if language == "en"
                                    else {"1 637 $", "3 %"})
    ns_medical_outputs = {target["field_id"] for rule in ns_medical_rules
                          for target in rule["static_field_targets"]
                          if target["relationship"] == "output"}
    assert f"T2203:{manifest['edition']}:line_column:ME.3:0:decimal" in ns_medical_outputs
    assert f"T2203:{manifest['edition']}:line_column:58729.3:0:decimal" in ns_medical_outputs
    ns_dividend_fields = [field for field in artifact["static_field_candidates"]
                          if field["extraction_method"] == "t2203-ns428mj-dividend-page37-v1"]
    ns_dividend_rules = [rule for rule in contract["rules"]
                         if ":ns428mj-dividend:line13:" in rule["rule_id"]]
    assert len(ns_dividend_fields) == 6 and len(ns_dividend_rules) == 7
    assert all(rule["source_page_index"] == 36 and rule["logic_status"] == "written_only"
               for rule in ns_dividend_rules)
    ns_dividend_rates = {constant for rule in ns_dividend_rules
                         for constant in rule["evidence"]["fixed_constants"]}
    assert ns_dividend_rates == ({"1.5%", "8.85%"} if language == "en"
                                 else {"1,5 %", "8,85 %"})
    assert f"T2203:{manifest['edition']}:ns428mj:line:13:0:decimal" in {
        target["field_id"] for rule in ns_dividend_rules
        for target in rule["static_field_targets"] if target["relationship"] == "output"
    }
    ns_dividend_destinations = [field for field in artifact["static_field_candidates"]
                               if field["extraction_method"] == "t2203-ns428mj-dividend-destination-page30-v1"]
    assert len(ns_dividend_destinations) == 1
    assert ns_dividend_destinations[0]["field_id"] == (
        f"T2203:{manifest['edition']}:ns428mj:line:13:0:decimal"
    )
    pe_dividend_fields = [field for field in artifact["static_field_candidates"]
                          if field["extraction_method"] == "t2203-pe428mj-dividend-page29-v1"]
    pe_political_fields = [field for field in artifact["static_field_candidates"]
                           if field["extraction_method"] == "t2203-pe428mj-political-page29-v1"]
    pe_dividend_rules = [rule for rule in contract["rules"] if ":pe428mj-dividend:line13:" in rule["rule_id"]]
    pe_political_rules = [rule for rule in contract["rules"] if ":pe428mj-political:line57:" in rule["rule_id"]]
    assert len(pe_dividend_fields) == 6 and len(pe_dividend_rules) == 7
    assert len(pe_political_fields) == 12 and len(pe_political_rules) == 17
    assert f"T2203:{manifest['edition']}:pe428mj:line:13:0:decimal" in {
        target["field_id"] for rule in pe_dividend_rules for target in rule["static_field_targets"]
        if target["relationship"] == "output"
    }
    assert f"T2203:{manifest['edition']}:pe428mj:line:57:0:decimal" in {
        target["field_id"] for rule in pe_political_rules for target in rule["static_field_targets"]
        if target["relationship"] == "output"
    }
    ns_table_fields = [field for field in artifact["static_field_candidates"]
                       if field["extraction_method"] == "t2203-ns428mj-tax-table-page30-v1"]
    ns_table_rules = [rule for rule in contract["rules"]
                      if ":ns428mj-tax-table:" in rule["rule_id"]]
    assert len(ns_table_fields) == 21 and len(ns_table_rules) == 22
    assert all(field["page_index"] == 29 for field in ns_table_fields)
    ns_steps = {field["printed_identifier"]: field["field_id"] for field in ns_table_fields
                if field["identifier_kind"] == "worksheet_step" and field["occurrence"] == 4}
    ns_high_rate_field = next(field for field in ns_table_fields
                              if field["printed_identifier"] == "6" and field["occurrence"] == 4)
    assert ns_high_rate_field["evidence"]["fixed_rate"] == ("21%" if language == "en" else "21 %")
    ns_high_rate_rule = next(rule for rule in ns_table_rules
                             if rule["rule_id"].endswith("bracket5:step6-rate"))
    assert ns_high_rate_rule["condition_text"] == ns_high_rate_field["evidence"]["localized_branch_heading"]
    assert ns_steps["8"] in {target["field_id"] for rule in ns_table_rules
                             for target in rule["static_field_targets"]
                             if target["relationship"] == "output"}
    ns_family_fields = [field for field in artifact["static_field_candidates"]
                        if field["extraction_method"] == "t2203-ns428mj-family-income-page31-v1"]
    ns_family_rules = [rule for rule in contract["rules"]
                       if ":ns428mj-family-income:" in rule["rule_id"]]
    assert len(ns_family_fields) == 11 and len(ns_family_rules) == 11
    ns_by_line = {}
    for field in ns_family_fields:
        ns_by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    family_total = next(rule for rule in ns_family_rules if rule["rule_id"].endswith("line39-columns-sum"))
    family_targets = family_total["static_field_targets"]
    assert {target["field_id"] for target in family_targets if target["relationship"] == "input"} == {
        ns_by_line["38"][0], ns_by_line["38"][1],
    }
    assert {target["field_id"] for target in family_targets if target["relationship"] == "output"} == {
        ns_by_line["39"][0],
    }
    ns_adjustment_fields = [field for field in artifact["static_field_candidates"]
                             if field["extraction_method"] == "t2203-ns428mj-adjustments-page31-v1"]
    ns_adjustment_rules = [rule for rule in contract["rules"]
                           if ":ns428mj-adjustments:" in rule["rule_id"]]
    assert len(ns_adjustment_fields) == len(ns_adjustment_rules) == 5
    ns_adjustment_by_line = {field["printed_identifier"]: field["field_id"]
                             for field in ns_adjustment_fields}
    ns31_rule = next(rule for rule in ns_adjustment_rules if rule["rule_id"].endswith("line31-zero-floor"))
    ns31_targets = {target["field_id"]: target["relationship"]
                    for target in ns31_rule["static_field_targets"]}
    assert ns31_targets == {ns_adjustment_by_line["29"]: "input",
                            ns_adjustment_by_line["30"]: "input",
                            ns_adjustment_by_line["31"]: "output"}
    ns_low_fields = [field for field in artifact["static_field_candidates"]
                     if field["extraction_method"] == "t2203-ns428mj-low-income-page31-v1"]
    ns_low_rules = [rule for rule in contract["rules"]
                    if ":ns428mj-low-income:" in rule["rule_id"]]
    assert len(ns_low_fields) == 13 and len(ns_low_rules) == 14
    ns_low_by_line = {}
    for field in ns_low_fields:
        ns_low_by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    child_rule = next(rule for rule in ns_low_rules if rule["rule_id"].endswith("line45-child-credit"))
    assert {target["field_id"]: target["relationship"] for target in child_rule["static_field_targets"]} == {
        ns_low_by_line["45"][0]: "input", ns_low_by_line["45"][1]: "output",
    }
    low_total = next(rule for rule in ns_low_rules if rule["rule_id"].endswith("line53-zero-floor"))
    assert {target["field_id"]: target["relationship"] for target in low_total["static_field_targets"]} == {
        ns_low_by_line["40"][0]: "input", ns_low_by_line["52"][0]: "input",
        ns_low_by_line["53"][0]: "output",
    }
    nss2_fields = [field for field in artifact["static_field_candidates"]
                   if field["extraction_method"] == "t2203-nss2mj-page33-v1"]
    nss2_rules = [rule for rule in contract["rules"]
                  if ":nss2mj-page33:" in rule["rule_id"]]
    assert len(nss2_fields) == 15 and len(nss2_rules) == 17
    assert all(field["page_index"] == 32 and field["value_type"] == "decimal"
               for field in nss2_fields)
    nss2_by_line = {}
    for field in nss2_fields:
        nss2_by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    assert nss2_by_line["6"] == {
        0: f"T2203:{manifest['edition']}:nss2mj:line:6:0:decimal",
        1: f"T2203:{manifest['edition']}:nss2mj:line:6:1:decimal",
    }
    line6_rule = next(rule for rule in nss2_rules
                      if rule["rule_id"].endswith("line6-divide-by-rate"))
    assert {target["field_id"]: target["relationship"]
            for target in line6_rule["static_field_targets"]} == {
        nss2_by_line["6"][0]: "input", nss2_by_line["6"][1]: "output",
    }
    nss2_transfer = next(rule for rule in nss2_rules
                         if rule["rule_id"].endswith("line12-part3-transfer"))
    assert {target["field_id"]: target["relationship"]
            for target in nss2_transfer["static_field_targets"]} == {
        nss2_by_line["12"][0]: "input",
        f"T2203:{manifest['edition']}:line_column:58640.3:0:decimal": "output",
    }
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 32
               for rule in nss2_rules)
    nss11_fields = [field for field in artifact["static_field_candidates"]
                    if field["extraction_method"] == "t2203-nss11mj-page34-v1"]
    nss11_rules = [rule for rule in contract["rules"]
                   if ":nss11mj-page34:" in rule["rule_id"]]
    assert len(nss11_fields) == 21 and len(nss11_rules) == 23
    assert sum(field["value_type"] == "integer" for field in nss11_fields) == 2
    nss11_by_line = {}
    for field in nss11_fields:
        nss11_by_line.setdefault(field["printed_identifier"], {})[field["occurrence"]] = field["field_id"]
    assert nss11_by_line["3"][0].endswith(":integer")
    assert nss11_by_line["4"][0].endswith(":integer")
    for suffix in ("line3-month-credit", "line4-month-credit", "line7-divide-by-rate"):
        rule = next(rule for rule in nss11_rules if rule["rule_id"].endswith(suffix))
        line = {"line3-month-credit":"3", "line4-month-credit":"4",
                "line7-divide-by-rate":"7"}[suffix]
        assert {target["field_id"]: target["relationship"]
                for target in rule["static_field_targets"]} == {
            nss11_by_line[line][0]: "input", nss11_by_line[line][1]: "output",
        }
    transfer17 = next(rule for rule in nss11_rules
                      if rule["rule_id"].endswith("line17-spouse-schedule-transfer"))
    assert any(target["field_id"] ==
               f"T2203:{manifest['edition']}:nss2mj:line:4:0:decimal"
               and target["relationship"] == "output"
               for target in transfer17["static_field_targets"])
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 33
               for rule in nss11_rules)
    ns_page35_fields = [field for field in artifact["static_field_candidates"]
                        if field["extraction_method"] == "t2203-ns428mj-page35-v1"]
    ns_page35_rules = [rule for rule in contract["rules"]
                       if ":ns428mj-page35:" in rule["rule_id"]]
    assert len(ns_page35_fields) == 21 and len(ns_page35_rules) == 25
    assert {field["evidence"]["worksheet_group"] for field in ns_page35_fields} == {
        "age", "spouse", "eligible", "dependant1", "dependant2", "dependant3", "dependant-total",
    }
    assert all(field["page_index"] == 34 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in ns_page35_fields)
    assert len({field["field_id"] for field in ns_page35_fields}) == 21
    page35_targets = {target["field_id"] for rule in ns_page35_rules
                      for target in rule["static_field_targets"]}
    assert {
        f"T2203:{manifest['edition']}:line_column:{line}.3:0:decimal"
        for line in ("58080", "58120", "58160", "58200")
    }.issubset(page35_targets)
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 34
               for rule in ns_page35_rules)
    ns_page36_fields = [field for field in artifact["static_field_candidates"]
                        if field["page_index"] == 35
                        and field["extraction_method"] in {
                            "t2203-ns428mj-caregiver-v1",
                            "t2203-ns428mj-disability-self-v1",
                            "t2203-ns428mj-disability-transfer-v1",
                        }]
    ns_page36_rules = [rule for rule in contract["rules"]
                       if rule["source_page_index"] == 35
                       and rule["extraction_method"] in {
                           "t2203-ns428mj-caregiver-v1",
                           "t2203-ns428mj-disability-self-v1",
                           "t2203-ns428mj-disability-transfer-v1",
                       }]
    assert len(ns_page36_fields) == 26 and len(ns_page36_rules) == 29
    assert {field["extraction_method"]: sum(
        item["extraction_method"] == field["extraction_method"] for item in ns_page36_fields
    ) for field in ns_page36_fields} == {
        "t2203-ns428mj-caregiver-v1": 13,
        "t2203-ns428mj-disability-self-v1": 4,
        "t2203-ns428mj-disability-transfer-v1": 9,
    }
    ns_page36_targets = {target["field_id"] for rule in ns_page36_rules
                        for target in rule["static_field_targets"]}
    assert {
        f"T2203:{manifest['edition']}:line_column:{line}.3:0:decimal"
        for line in ("58400", "58440", "58480")
    }.issubset(ns_page36_targets)
    assert all(rule["logic_status"] == "written_only"
               and rule["static_field_targets"] for rule in ns_page36_rules)
    assert all(rule["rule_text"] for rule in ns_page36_rules)
    eligible_dependant = next(rule for rule in ns_low_rules if rule["rule_id"].endswith("line43-claim"))
    assert {target["field_id"]: target["relationship"] for target in eligible_dependant["static_field_targets"]} == {
        "T2203:T2203-2025-printed:line_column:58160.3:0:decimal": "input",
        ns_low_by_line["43"][0]: "output",
    }
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert artifact["source_url"] == manifest["source_url"]
    assert artifact["resource_kind"] == "standard_print_pdf_candidate"
    assert artifact["read_status"] == artifact["fill_status"] == "structure_only"
    assert artifact["counts"]["pages"] == 106
    assert not artifact["semantic_fields"]
    assert artifact["text_span_count"] == result["text_span_count"] > 1000
    printed_line_number = next(
        span for span in artifact["pages"][4]["text_spans"] if span["text"].strip() == "59200"
    )
    assert printed_line_number["coordinate_space"] == "pymupdf_page_top_left_points"
    assert printed_line_number["extraction_method"] == "pymupdf-text-dict-v1"
    assert 0 <= printed_line_number["x0"] < printed_line_number["x1"] <= artifact["pages"][4]["width"]
    assert 0 <= printed_line_number["y0"] < printed_line_number["y1"] <= artifact["pages"][4]["height"]
    region = infer_adjacent_underlined_region(
        [printed_line_number["x0"], printed_line_number["y0"],
         printed_line_number["x1"], printed_line_number["y1"]],
        artifact["pages"][4]["vector_items"],
    )
    assert region is not None
    assert region["status"] == "geometry_candidate_review_required"
    assert region["extraction_method"] == "label-adjacent-underlined-cell-v1"
    assert region["bbox"] == pytest.approx([
        518.75, 63.0 if language == "en" else 66.0,
        588.51, 87.0 if language == "en" else 90.0,
    ], abs=0.02)
    assert len(artifact["pages"][4]["vector_items"]) > 100
    assert len(artifact["static_field_candidates"]) == (2292 if language == "en" else 2307)
    stale_field_id = "T2203:T2203-2025-printed:line:7:0:decimal"
    stale_rule_id = "T2203:T2203-2025-printed:nl428mj:line16-source-selection"
    with sqlite3.connect(database) as db:
        db.execute(
            "INSERT INTO static_field_candidates(sha256, field_id, page_index, identifier_kind, "
            "printed_identifier, occurrence, value_type, description, x0, y0, x1, y1, "
            "decimal_divider_x, label_x0, label_y0, label_x1, label_y1, coordinate_space, "
            "extraction_method, evidence_json, status) "
            "SELECT sha256, ?, page_index, identifier_kind, printed_identifier, 0, value_type, "
            "description, x0, y0, x1, y1, decimal_divider_x, label_x0, label_y0, label_x1, "
            "label_y1, coordinate_space, extraction_method, evidence_json, status "
            "FROM static_field_candidates WHERE sha256=? AND field_id=?",
            (stale_field_id, artifact["sha256"],
             "T2203:T2203-2025-printed:line:7:1:decimal"),
        )
        db.execute(
            "INSERT INTO rules(rule_id, form_id, edition_id, rule_kind, logic_status, extraction_method) "
            "VALUES (?, 'T2203', 'T2203-2025-printed', 'calculation_instruction', 'written_only', "
            "'t2203-nl428mj-summary-v1')",
            (stale_rule_id,),
        )
        db.execute(
            "INSERT INTO rule_localizations(rule_id, language, sha256, source_page_index, rule_text, "
            "condition_text, localization_status) VALUES (?, ?, ?, 13, ?, NULL, 'source_text_candidate')",
            (stale_rule_id, language, artifact["sha256"], "obsolete combined line-16 instruction"),
        )
        db.execute(
            "INSERT INTO rule_static_field_targets(rule_id, sha256, field_id, relationship) "
            "VALUES (?, ?, 'T2203:T2203-2025-printed:line:16:0:decimal', 'output')",
            (stale_rule_id, artifact["sha256"]),
        )
    ingest_pdf(pdf, manifest, database)
    replayed = describe_form(database, "T2203", language, "T2203-2025-printed")
    assert len(replayed["artifacts"][0]["static_field_candidates"]) == (2292 if language == "en" else 2307)
    assert stale_field_id not in {
        field["field_id"] for field in replayed["artifacts"][0]["static_field_candidates"]
    }
    assert stale_rule_id not in {rule["rule_id"] for rule in replayed["rules"]}
    nl_summary = [field for field in artifact["static_field_candidates"]
                  if field["page_index"] == 13
                  and field["extraction_method"] == "t2203-nl428mj-summary-v1"]
    assert len(nl_summary) == 15
    assert {(field["printed_identifier"], field["occurrence"]) for field in nl_summary} == {
        ("1", 1), ("16", 0), ("17", 0), ("18", 0), ("19", 0), ("20", 0),
        ("21", 0), ("21", 1), ("22", 0), ("23", 0), ("24", 0), ("24", 1),
        ("25", 0), ("26", 0), ("27", 0),
    }
    assert next(field for field in nl_summary if field["printed_identifier"] == "26")["value_type"] == "percentage"
    nl_rules = {
        rule["rule_id"].rsplit(":", 1)[-1]: rule for rule in contract["rules"]
        if ":nl428mj:" in rule["rule_id"] and ":table-line" not in rule["rule_id"]
    }
    assert len(nl_rules) == 12
    assert all(rule["logic_status"] == "written_only" for rule in nl_rules.values())
    line18_rule = nl_rules["line18-sum"]
    assert {(target["field_id"], target["relationship"])
            for target in line18_rule["static_field_targets"]} == {
        ("T2203:T2203-2025-printed:line:16:0:decimal", "input"),
        ("T2203:T2203-2025-printed:line:17:0:decimal", "input"),
        ("T2203:T2203-2025-printed:line:18:0:decimal", "output"),
    }
    line21_rule = nl_rules["line21-sixty-percent"]
    assert {target["relationship"] for target in line21_rule["static_field_targets"]} == {
        "input", "output",
    }
    assert ("60 %" if language == "fr" else "60%") in line21_rule["rule_text"]
    nl_table_rules = [rule for rule in contract["rules"]
                      if ":nl428mj:table-line" in rule["rule_id"]]
    assert len(nl_table_rules) == 32
    assert all(rule["logic_status"] == "written_only" and len(rule["static_field_targets"]) >= 1
               for rule in nl_table_rules)
    political_fields = [field for field in artifact["static_field_candidates"]
                        if field["extraction_method"] == "t2203-nl428mj-political-page21-v1"]
    political_rules = [rule for rule in contract["rules"]
                       if rule["extraction_method"] == "t2203-nl428mj-political-page21-v1"]
    assert len(political_fields) == 12 and len(political_rules) == 17
    political_transfer_targets = {
        target["field_id"]
        for rule in political_rules
        if rule["rule_id"].endswith("high-contribution-cap") or rule["rule_id"].endswith(":transfer")
        for target in rule["static_field_targets"] if target["relationship"] == "output"
    }
    assert political_transfer_targets == {
        "T2203:T2203-2025-printed:nl428mj-page15:line:40:0:decimal",
    }
    pe_fields = [field for field in artifact["static_field_candidates"]
                 if field["extraction_method"] == "t2203-pe428mj-tax-table-page22-v1"]
    pe_rules = [rule for rule in contract["rules"]
                if rule["extraction_method"] == "t2203-pe428mj-tax-table-page22-v1"]
    assert len(pe_fields) == 22 and len(pe_rules) == 22
    assert len([field for field in pe_fields if field["identifier_kind"] == "worksheet_step"]) == 20
    assert f"T2203:{manifest['edition']}:pe428mj:line:13:0:decimal" in {
        field["field_id"] for field in pe_fields
    }
    pe_adjustment_rules = [rule for rule in contract["rules"]
                           if rule["extraction_method"] == "t2203-pe428mj-adjustments-page23-v1"]
    assert len(pe_adjustment_rules) == 10
    line21_source = next(rule for rule in pe_adjustment_rules if rule["rule_id"].endswith("line21-source"))
    assert {(target["field_id"], target["relationship"])
            for target in line21_source["static_field_targets"]} == {
        (f"T2203:T2203-2025-printed:line_column:{line}.2:0:{'integer' if line == '58230' else 'decimal'}",
         "input") for line in ("58230", "58360", "58365", "58500")
    } | {
        ("T2203:T2203-2025-printed:pe428mj-adjustments:line:21:0:decimal", "output"),
    }
    low_income_fields = [field for field in artifact["static_field_candidates"]
                         if field["extraction_method"] == "t2203-pe428mj-low-income-v1"]
    low_income_rules = [rule for rule in contract["rules"]
                        if rule["extraction_method"] == "t2203-pe428mj-low-income-v1"]
    assert len(low_income_fields) == 30 and len(low_income_rules) == 19
    low_by_key = {field["evidence"]["candidate_key"]: field for field in low_income_fields}
    dependent_credit = next(rule for rule in low_income_rules
                            if rule["rule_id"].endswith(":line42-dependent-child-credit"))
    assert {target["field_id"] for target in dependent_credit["static_field_targets"]
            if target["relationship"] == "input"} == {low_by_key["line42_count"]["field_id"]}
    assert {target["field_id"] for target in dependent_credit["static_field_targets"]
            if target["relationship"] == "output"} == {low_by_key["line42"]["field_id"]}
    final_transfer = next(rule for rule in low_income_rules
                          if rule["rule_id"].endswith(":line62-part5-transfer"))
    assert any(target["field_id"] == "T2203:T2203-2025-printed:line:2:0:decimal"
               and target["relationship"] == "output"
               for target in final_transfer["static_field_targets"])
    assert final_transfer["rule_text"] == (
        "Enter this amount on line 2 in Part 5 of your Form T2203." if language == "en"
        else "Inscrivez ce montant à la ligne 2 de la partie 5 de votre formulaire T2203."
    )
    pes2_fields = [field for field in artifact["static_field_candidates"]
                   if field["extraction_method"] == "t2203-pes2mj-page25-v1"]
    pes2_rules = [rule for rule in contract["rules"]
                  if rule["extraction_method"] == "t2203-pes2mj-page25-v1"]
    assert len(pes2_fields) == 12 and len(pes2_rules) == 13
    pes2_transfer = next(rule for rule in pes2_rules if rule["rule_id"].endswith(":transfer"))
    assert {(target["field_id"], target["relationship"])
            for target in pes2_transfer["static_field_targets"]} == {
        ("T2203:T2203-2025-printed:pes2mj:line:12:0:decimal", "input"),
        ("T2203:T2203-2025-printed:line_column:58640.2:0:decimal", "output"),
    }
    pes2_line6 = next(rule for rule in pes2_rules if rule["rule_id"].endswith(":line6"))
    assert ("$33,328" if language == "en" else "33 328 $") in pes2_line6["condition_text"]
    pes11_fields = [field for field in artifact["static_field_candidates"]
                    if field["extraction_method"] == "t2203-pes11mj-page26-v1"]
    pes11_rules = [rule for rule in contract["rules"]
                   if rule["extraction_method"] == "t2203-pes11mj-page26-v1"]
    assert len(pes11_fields) == 12 and len(pes11_rules) == 13
    pes11_transfer = next(rule for rule in pes11_rules if rule["rule_id"].endswith(":line10-transfer"))
    assert {(target["field_id"], target["relationship"])
            for target in pes11_transfer["static_field_targets"]} == {
        ("T2203:T2203-2025-printed:pes11mj:line:10:0:decimal", "input"),
        ("T2203:T2203-2025-printed:line_column:58560.2:0:decimal", "output"),
    }
    pes11_line8 = next(rule for rule in pes11_rules if rule["rule_id"].endswith(":line8-source"))
    assert any(target["field_id"] == "T2203:T2203-2025-printed:worksheet_result:subtotal_s11mj.2:0:decimal"
               and target["relationship"] == "input" for target in pes11_line8["static_field_targets"])
    central_s11_fields = [field for field in artifact["static_field_candidates"]
                          if field["extraction_method"] == "t2203-part3-central-s11-subtotal-v1"]
    central_s11_rules = [rule for rule in contract["rules"]
                         if rule["extraction_method"] == "t2203-part3-central-s11-subtotal-v1"]
    assert len(central_s11_fields) == len(central_s11_rules) == 9
    assert {field["field_id"] for field in central_s11_fields} == {
        f"T2203:T2203-2025-printed:worksheet_result:subtotal_s11mj.{column}:0:decimal"
        for column in (1, 2, 3, 7, 8, 9, 10, 11, 12)
    }
    yt_line7 = next(rule for rule in contract["rules"]
                    if rule["rule_id"].endswith(":yts11mj-page92:line7"))
    nt_line8 = next(rule for rule in contract["rules"]
                    if rule["rule_id"].endswith(":nts11mj-page96:line8-source"))
    assert any(target["field_id"].endswith(":subtotal_s11mj.10:0:decimal")
               and target["relationship"] == "input" for target in yt_line7["static_field_targets"])
    assert any(target["field_id"].endswith(":subtotal_s11mj.11:0:decimal")
               and target["relationship"] == "input" for target in nt_line8["static_field_targets"])
    nl_page15 = [field for field in artifact["static_field_candidates"]
                 if field["page_index"] == 14
                 and field["extraction_method"] == "t2203-nl428mj-page15-v1"]
    assert len(nl_page15) == 21
    assert {(field["printed_identifier"], field["occurrence"]) for field in nl_page15} >= {
        ("29", 0), ("29", 1), ("34", 0), ("34", 1), ("49", 0),
    }
    nl_page15_rules = [rule for rule in contract["rules"]
                       if ":nl428mj-page15:" in rule["rule_id"]]
    assert len(nl_page15_rules) == 20
    assert all(rule["logic_status"] == "written_only" for rule in nl_page15_rules)
    line48_page15_rule = next(rule for rule in nl_page15_rules if rule["rule_id"].endswith("line48"))
    assert "61750" in line48_page15_rule["condition_text"]
    assert "61820" in line48_page15_rule["condition_text"]
    continuation_field = next(
        field for field in nl_page15
        if field["printed_identifier"] == "29" and field["occurrence"] == 0
    )
    nl_page16 = [field for field in artifact["static_field_candidates"]
                 if field["page_index"] == 15
                 and field["extraction_method"] == "t2203-nl428mj-page16-v1"]
    assert len(nl_page16) == 27
    low_income_field = next(
        field for field in nl_page16 if field["printed_identifier"] == "72"
    )
    part1_fields = [
        field for field in artifact["static_field_candidates"]
        if field["identifier_kind"] == "line_column" and field["page_index"] == 2
    ]
    assert len(part1_fields) == 28
    assert {field["printed_identifier"] for field in part1_fields} == {
        "52100", "52110", "52120", "52130", "52140", "52150", "52160",
        "52170", "52180", "52190", "52200", "52210", "52220", "52230",
    }
    assert all(field["page_index"] == 2 and field["value_type"] == "decimal" for field in part1_fields)
    assert all(field["decimal_divider_x"] is not None for field in part1_fields)
    assert all(field["evidence"]["column_header"] and field["evidence"]["jurisdiction_label"]
               for field in part1_fields)
    allocation_rules = [rule for rule in contract["rules"]
                        if rule["rule_kind"] == "allocation_instruction"]
    assert len(allocation_rules) == 2
    assert all(rule["logic_status"] == "written_only" and rule["rule_text"] for rule in allocation_rules)
    assert all(len(rule["static_field_targets"]) == 14 for rule in allocation_rules)
    static_field = next(
        field for field in artifact["static_field_candidates"]
        if field["printed_identifier"] == "59200"
    )
    assert static_field["field_id"] == "T2203:T2203-2025-printed:line:59200:0:decimal"
    assert static_field["value_type"] == "decimal"
    assert static_field["status"] == "geometry_candidate_review_required"
    assert static_field["decimal_divider_x"] == pytest.approx(570.0)
    assert static_field["evidence"]["label_bbox"] == pytest.approx(
        region["evidence"]["label_bbox"], abs=0.2,
    )
    assert [static_field[key] for key in ("x0", "y0", "x1", "y1")] == pytest.approx(region["bbox"])

    _review_static_candidates(pdf, database, [
        static_field["field_id"], continuation_field["field_id"], low_income_field["field_id"],
    ])
    blank = read_static_form(
        pdf, database, "T2203", "T2203-2025-printed", language, [static_field["field_id"]],
    )
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    Draft202012Validator(read_schema).validate(blank)
    assert blank["excluded_controls"] == []
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["value"] is None

    unrelated_pdf = tmp_path / f"unrelated-106-page-{language}.pdf"
    unrelated_document = pymupdf.open()
    for _ in range(106):
        unrelated_document.new_page()
    unrelated_document.save(unrelated_pdf)
    unrelated_document.close()
    mismatched_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(unrelated_pdf),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
        env=offline_env,
    )
    assert mismatched_read.returncode == 2
    assert mismatched_read.stdout == ""
    mismatch_error = json.loads(mismatched_read.stderr)
    assert mismatch_error["error"]["code"] == "INVALID_INPUT"
    assert "does not align with the selected form edition" in mismatch_error["error"]["message"]

    output_pdf = tmp_path / f"t2203-overlay-{language}.pdf"
    values_path = tmp_path / f"values-{language}.json"
    fill_values = {
        static_field["field_id"]: "1234.56",
        continuation_field["field_id"]: "6789.01",
        low_income_field["field_id"]: "2468.02",
    }
    values_path.write_text(json.dumps(fill_values), encoding="utf-8")
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-static", "--template", str(pdf),
         "--values", str(values_path), "--output", str(output_pdf), "--form", "T2203",
         "--edition", "T2203-2025-printed", "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
        env=offline_env,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    filled = json.loads(filled_process.stdout)
    assert filled["status"] == "partial"
    filled_by_id = {field["field_id"]: field for field in filled["fields"]}
    assert set(filled_by_id) == set(fill_values)
    assert all(field["value_status"] == "present" for field in filled_by_id.values())
    assert {field_id: field["value"] for field_id, field in filled_by_id.items()} == fill_values
    assert filled_by_id[static_field["field_id"]]["evidence"][0]["decimal_divider_x"] == pytest.approx(570.0)
    assert filled["document"]["template_sha256"] == result["sha256"]
    assert filled["document"]["output_sha256"] != result["sha256"]
    read_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(output_pdf),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), "--field", static_field["field_id"],
             "--field", continuation_field["field_id"],
             "--field", low_income_field["field_id"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
        env=offline_env,
    )
    assert read_process.returncode == 0, read_process.stderr
    read_report = json.loads(read_process.stdout)
    read_by_id = {field["field_id"]: field for field in read_report["fields"]}
    assert {field_id: field["value"] for field_id, field in read_by_id.items()} == fill_values
    assert all(field["value_status"] == "present" for field in read_by_id.values())
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == result["sha256"]
    zero_pdf = tmp_path / f"t2203-zero-{language}.pdf"
    zero_report = fill_static_form(
        pdf, {static_field["field_id"]: "0.00"}, zero_pdf,
        database, "T2203", "T2203-2025-printed", language,
    )
    assert zero_report["fields"][0]["value_status"] == "present"
    assert zero_report["fields"][0]["value"] == "0.00"
    with pymupdf.open(output_pdf) as output_document:
        visible_whole = output_document[4].search_for("1234")
        visible_fraction = [
            rect for rect in output_document[4].search_for("56")
            if static_field["decimal_divider_x"] < rect.x0 < rect.x1 <= static_field["x1"]
            and static_field["y0"] <= rect.y0 < rect.y1 <= static_field["y1"]
        ]
        continuation_whole = [
            rect for rect in output_document[14].search_for("6789")
            if continuation_field["x0"] <= rect.x0 < rect.x1 < continuation_field["decimal_divider_x"]
            and continuation_field["y0"] <= rect.y0 < rect.y1 <= continuation_field["y1"]
        ]
        continuation_fraction = [
            rect for rect in output_document[14].search_for("01")
            if continuation_field["decimal_divider_x"] < rect.x0 < rect.x1 <= continuation_field["x1"]
            and continuation_field["y0"] <= rect.y0 < rect.y1 <= continuation_field["y1"]
        ]
        low_income_whole = [
            rect for rect in output_document[15].search_for("2468")
            if low_income_field["x0"] <= rect.x0 < rect.x1 < low_income_field["decimal_divider_x"]
            and low_income_field["y0"] <= rect.y0 < rect.y1 <= low_income_field["y1"]
        ]
        low_income_fraction = [
            rect for rect in output_document[15].search_for("02")
            if low_income_field["decimal_divider_x"] < rect.x0 < rect.x1 <= low_income_field["x1"]
            and low_income_field["y0"] <= rect.y0 < rect.y1 <= low_income_field["y1"]
        ]
    assert len(visible_whole) == len(visible_fraction) == 1
    assert static_field["x0"] <= visible_whole[0].x0 < visible_whole[0].x1 < static_field["decimal_divider_x"]
    assert static_field["decimal_divider_x"] < visible_fraction[0].x0 < visible_fraction[0].x1 <= static_field["x1"]
    assert static_field["y0"] <= visible_whole[0].y0 < visible_whole[0].y1 <= static_field["y1"]
    assert static_field["y0"] <= visible_fraction[0].y0 < visible_fraction[0].y1 <= static_field["y1"]
    assert len(continuation_whole) == len(continuation_fraction) == 1
    assert len(low_income_whole) == len(low_income_fraction) == 1

    rejected_output = tmp_path / f"invalid-t2203-overlay-{language}.pdf"
    with pytest.raises(ValueError, match="at most two fractional digits"):
        fill_static_form(
            pdf, {static_field["field_id"]: "1234.567"}, rejected_output,
            database, "T2203", "T2203-2025-printed", language,
        )
    assert not rejected_output.exists()

    with sqlite3.connect(database) as db:
        pages = db.execute(
            "SELECT page_index, width, height, text_content FROM pages "
            "WHERE sha256=? ORDER BY page_index", (result["sha256"],),
        ).fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(pages) == 106
    assert all(width > 0 and height > 0 for _, width, height, _ in pages)
    assert sum(bool(text.strip()) for _, _, _, text in pages) > 80
    assert result["text_span_count"] > 1000
    assert result["vector_item_count"] > 1000

    # Exercise the whole currently mapped static slice through the public CLI,
    # including the distinct integer and percentage adapters. This is a
    # machine-readable overlay/readback gate, not a claim that handwriting can
    # be extracted from a completed paper form.
    all_candidates = artifact["static_field_candidates"]
    all_values = {
        field["field_id"]: (
            f"Child {index + 1}" if field["value_type"] == "text"
            else str((index % 12) + 1) if field["value_type"] == "integer"
            else f"{index + 1}.25"
        )
        for index, field in enumerate(all_candidates)
    }
    all_values_path = tmp_path / f"t2203-all-values-{language}.json"
    all_values_path.write_text(json.dumps(all_values), encoding="utf-8")
    all_output = tmp_path / f"t2203-all-fields-{language}.pdf"
    _review_static_candidates(pdf, database, list(all_values))
    all_filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-static", "--template", str(pdf),
         "--values", str(all_values_path), "--output", str(all_output), "--form", "T2203",
         "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
        env=offline_env,
    )
    assert all_filled.returncode == 0, all_filled.stderr
    all_fill_report = json.loads(all_filled.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/command-result.schema.json").read_text(encoding="utf-8")
    )).validate(all_fill_report)
    assert all_fill_report["status"] == "partial"
    expected_candidate_count = 2292 if language == "en" else 2307
    assert len(all_fill_report["fields"]) == len(all_candidates) == expected_candidate_count
    assert {field["field_id"]: field["value"] for field in all_fill_report["fields"]} == all_values

    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(all_output),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert all_read.returncode == 0, all_read.stderr
    all_read_report = json.loads(all_read.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )).validate(all_read_report)
    assert len(all_read_report["fields"]) == expected_candidate_count
    assert {field["field_id"]: field["value"] for field in all_read_report["fields"]} == all_values
    assert all(field["value_status"] == "present" for field in all_read_report["fields"])
    assert all(field["method"] == "static_pdf_text" and field["evidence"]
               for field in all_read_report["fields"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ocr_reads_a_rasterized_mapped_page(tmp_path, language, suffix):
    if shutil.which("tesseract") is None:
        pytest.skip("Tesseract is required for the optional OCR integration test")
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t2203-ocr-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    candidates = contract["artifacts"][0]["static_field_candidates"]
    selected = []
    for identifier, value_type, page_index in (
        ("59200", "decimal", None), ("58230", "integer", 4), ("7", "percentage", None),
    ):
        selected.append(next(field for field in candidates
                             if field["printed_identifier"] == identifier
                             and field["value_type"] == value_type
                             and (page_index is None or field["page_index"] == page_index)))
    field_ids = [field["field_id"] for field in selected]
    values = dict(zip(field_ids, ("1234.24", "24", "12.5"), strict=True))
    selected_pages = {field["page_index"] for field in selected}
    filled_path = tmp_path / f"filled-{language}.pdf"
    fill_static_form(pdf, values, filled_path, database,
                     "T2203", "T2203-2025-printed", language)

    # Keep the catalogued page count, but replace the selected page with pixels
    # so the test exercises OCR rather than native PDF text extraction.
    raster_path = tmp_path / f"raster-{language}.pdf"
    with pymupdf.open(filled_path) as filled, pymupdf.open(pdf) as source:
        raster = pymupdf.open()
        for page_index in range(len(source)):
            original = source[page_index]
            output_page = raster.new_page(width=original.rect.width, height=original.rect.height)
            if page_index in selected_pages:
                pixmap = filled[page_index].get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False)
                output_page.insert_image(output_page.rect, pixmap=pixmap)
        raster.save(raster_path)
        raster.close()

    field_arguments = [argument for field_id in field_ids for argument in ("--field", field_id)]
    process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(raster_path),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), *field_arguments, "--ocr"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert process.returncode == 0, process.stderr
    report = json.loads(process.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )).validate(report)
    assert report["coverage"]["read_capability_status"] == "structure_only"
    assert report["coverage"]["semantic_coverage_status"] == "partial_static"
    assert report["coverage"]["semantic_field_count"] == len(candidates)
    assert report["coverage"]["returned_field_count"] == len(field_ids)
    assert report["coverage"]["accounting_status"] == "complete"
    result_fields = {field["field_id"]: field for field in report["fields"]}
    assert {field_id: result_fields[field_id]["value"] for field_id in field_ids} == {
        field_ids[0]: "1234.24", field_ids[1]: "24", field_ids[2]: "12.50",
    }
    assert all(result_fields[field_id]["value_status"] == "present" for field_id in field_ids)
    assert all(result_fields[field_id]["method"] == "static_pdf_ocr" for field_id in field_ids)
    assert all(field["evidence"][0]["ocr_dpi"] == 300
               and field["evidence"][0]["ocr_confidence"] is None for field in report["fields"])
    assert all(result_fields[field_id]["evidence"][0]["ocr_value_dpi"] == 600
               for field_id in field_ids)
    assert all(result_fields[field_id]["evidence"][0]["page_transform"]["scale_x"] == pytest.approx(1.0)
               and result_fields[field_id]["evidence"][0]["page_transform"]["scale_y"] == pytest.approx(1.0)
               and result_fields[field_id]["evidence"][0]["page_transform"]["offset_x"] == pytest.approx(0.0)
               and result_fields[field_id]["evidence"][0]["page_transform"]["offset_y"] == pytest.approx(0.0)
               for field_id in field_ids)

    # A scan embedded with independent horizontal/vertical scaling and an offset still maps OCR boxes
    # back to catalog coordinates, and the form anchor is checked after mapping.
    translated_path = tmp_path / f"translated-scaled-{language}.pdf"
    with pymupdf.open(filled_path) as filled, pymupdf.open(pdf) as source:
        translated = pymupdf.open()
        for page_index in range(len(source)):
            original = source[page_index]
            output_page = translated.new_page(width=original.rect.width, height=original.rect.height)
            if page_index in selected_pages:
                pixmap = filled[page_index].get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False)
                scale_x, scale_y, offset_x, offset_y = 0.97, 0.95, 10.0, 12.0
                scan_rect = pymupdf.Rect(
                    offset_x, offset_y,
                    offset_x + original.rect.width * scale_x,
                    offset_y + original.rect.height * scale_y,
                )
                output_page.insert_image(scan_rect, pixmap=pixmap, keep_proportion=False)
        translated.save(translated_path)
        translated.close()
    transformed_field_ids = [field_ids[0], field_ids[2]]
    transformed_arguments = [argument for field_id in transformed_field_ids
                             for argument in ("--field", field_id)]
    transformed_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(translated_path),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), *transformed_arguments, "--ocr"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert transformed_process.returncode == 0, transformed_process.stderr
    transformed_report = json.loads(transformed_process.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )).validate(transformed_report)
    transformed_fields = {field["field_id"]: field for field in transformed_report["fields"]}
    assert {field_id: transformed_fields[field_id]["value"] for field_id in transformed_field_ids} == {
        field_ids[0]: "1234.24", field_ids[2]: "12.50",
    }
    for field_id in transformed_field_ids:
        evidence = transformed_fields[field_id]["evidence"][0]
        assert evidence["page_transform"]["method"] == "embedded_page_image_transform"
        assert evidence["page_transform"]["scale_x"] == pytest.approx(0.97)
        assert evidence["page_transform"]["scale_y"] == pytest.approx(0.95)
        assert evidence["page_transform"]["offset_x"] == pytest.approx(10.0)
        assert evidence["page_transform"]["offset_y"] == pytest.approx(12.0)
        original_field = selected[field_ids.index(field_id)]
        assert evidence["input_bbox"] == pytest.approx([
            10.0 + 0.97 * original_field["x0"], 12.0 + 0.95 * original_field["y0"],
            10.0 + 0.97 * original_field["x1"], 12.0 + 0.95 * original_field["y1"],
        ])

    # A quarter-turned scan has a rotated image transform even though its
    # bounding rectangle still covers the page. OCR uses the embedded pixels
    # in catalog orientation, while evidence retains the input-space box.
    rotated_path = tmp_path / f"rotated-{language}.pdf"
    with pymupdf.open(filled_path) as filled, pymupdf.open(pdf) as source:
        rotated = pymupdf.open()
        for page_index in range(len(source)):
            original = source[page_index]
            output_page = rotated.new_page(width=original.rect.width, height=original.rect.height)
            if page_index in selected_pages:
                pixmap = filled[page_index].get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False)
                output_page.insert_image(output_page.rect, pixmap=pixmap, rotate=90, keep_proportion=False)
        rotated.save(rotated_path)
        rotated.close()
    rotated_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(rotated_path),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), *transformed_arguments, "--ocr"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rotated_process.returncode == 0, rotated_process.stderr
    rotated_report = json.loads(rotated_process.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )).validate(rotated_report)
    rotated_fields = {field["field_id"]: field for field in rotated_report["fields"]}
    assert {field_id: rotated_fields[field_id]["value"] for field_id in transformed_field_ids} == {
        field_ids[0]: "1234.24", field_ids[2]: "12.50",
    }
    for field_id in transformed_field_ids:
        evidence = rotated_fields[field_id]["evidence"][0]
        assert evidence["page_transform"]["matrix"][0] == pytest.approx(0.0)
        assert evidence["page_transform"]["matrix"][4] == pytest.approx(0.0)
        assert evidence["page_transform"]["matrix"][1] > 0
        assert evidence["page_transform"]["matrix"][3] < 0
        assert evidence["input_coordinate_space"] == "pdfium_page_top_left_points"

    unrelated_path = tmp_path / f"unrelated-raster-{language}.pdf"
    with pymupdf.open(pdf) as source:
        unrelated = pymupdf.open()
        for original in source:
            unrelated.new_page(width=original.rect.width, height=original.rect.height)
        unrelated.save(unrelated_path)
        unrelated.close()
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(unrelated_path),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), *field_arguments, "--ocr"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert rejected.stdout == ""
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_ocr_registers_shifted_page_content(tmp_path, language, suffix):
    if shutil.which("tesseract") is None:
        pytest.skip("Tesseract is required for the optional OCR integration test")
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t2203-shifted-ocr-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    candidates = contract["artifacts"][0]["static_field_candidates"]
    selected = [
        next(field for field in candidates
             if field["printed_identifier"] == identifier and field["value_type"] == value_type
             and field["page_index"] == 4)
        for identifier, value_type in (("59200", "decimal"),)
    ]
    field_ids = [field["field_id"] for field in selected]
    values = {field_ids[0]: "1234.24"}
    filled_path = tmp_path / f"filled-shift-source-{language}.pdf"
    fill_static_form(pdf, values, filled_path, database,
                     "T2203", "T2203-2025-printed", language)

    shifted_path = tmp_path / f"shifted-content-{language}.pdf"
    shift_x, shift_y = 6.0, 4.0
    with pymupdf.open(filled_path) as filled, pymupdf.open(pdf) as source:
        shifted = pymupdf.open()
        for page_index, original in enumerate(source):
            output_page = shifted.new_page(width=original.rect.width, height=original.rect.height)
            if page_index != 4:
                continue
            source_pixmap = filled[page_index].get_pixmap(
                matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False,
            )
            canvas = pymupdf.open()
            canvas_page = canvas.new_page(width=original.rect.width, height=original.rect.height)
            shifted_rect = pymupdf.Rect(
                shift_x, shift_y, original.rect.width + shift_x, original.rect.height + shift_y,
            )
            canvas_page.insert_image(shifted_rect, pixmap=source_pixmap, keep_proportion=False)
            shifted_pixmap = canvas_page.get_pixmap(
                matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False,
            )
            output_page.insert_image(output_page.rect, pixmap=shifted_pixmap, keep_proportion=False)
            canvas.close()
        shifted.save(shifted_path)
        shifted.close()

    arguments = [argument for field_id in field_ids for argument in ("--field", field_id)]
    process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(shifted_path),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), *arguments, "--ocr"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert process.returncode == 0, process.stderr
    report = json.loads(process.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )).validate(report)
    observed = {field["field_id"]: field for field in report["fields"]}
    assert {field_id: observed[field_id]["value"] for field_id in field_ids} == values
    evidence = observed[field_ids[0]]["evidence"][0]
    registration = evidence["page_transform"]["content_translation"]
    assert registration["x"] == pytest.approx(shift_x, abs=2.0)
    assert registration["y"] == pytest.approx(shift_y, abs=2.0)
    assert evidence["input_bbox"][0] == pytest.approx(selected[0]["x0"] + shift_x, abs=2.0)

    overbound_path = tmp_path / f"overbound-content-shift-{language}.pdf"
    with pymupdf.open(filled_path) as filled, pymupdf.open(pdf) as source:
        overbound = pymupdf.open()
        for page_index, original in enumerate(source):
            output_page = overbound.new_page(width=original.rect.width, height=original.rect.height)
            if page_index == 4:
                pixmap = filled[page_index].get_pixmap(
                    matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False,
                )
                rect = pymupdf.Rect(30, 4, original.rect.width + 30, original.rect.height + 4)
                canvas = pymupdf.open()
                canvas_page = canvas.new_page(width=original.rect.width, height=original.rect.height)
                canvas_page.insert_image(rect, pixmap=pixmap, keep_proportion=False)
                shifted_pixmap = canvas_page.get_pixmap(
                    matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False,
                )
                output_page.insert_image(output_page.rect, pixmap=shifted_pixmap, keep_proportion=False)
                canvas.close()
        overbound.save(overbound_path)
        overbound.close()
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(overbound_path),
         "--form", "T2203", "--edition", "T2203-2025-printed", "--language", language,
         "--database", str(database), *arguments, "--ocr"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert rejected.stdout == ""
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part5_provincial_amounts_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-part5-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = {
        field["printed_identifier"]: field
        for field in contract["artifacts"][0]["static_field_candidates"]
        if field["page_index"] == 12
    }
    assert set(fields) == {str(number) for number in range(1, 14)}
    assert all(fields[str(number)]["value_type"] == "decimal" for number in range(1, 14))
    assert all(fields[str(number)]["status"] == "geometry_candidate_review_required" for number in range(1, 14))
    assert all(fields[str(number)]["decimal_divider_x"] == pytest.approx(552.002) for number in range(1, 14))
    assert "line 69 of Form ON428MJ" in fields["5"]["description"] if language == "en" else (
        "ligne 69 du formulaire ON428MJ" in fields["5"]["description"]
    )
    rule = next(
        item for item in contract["rules"]
        if item["rule_id"] == "T2203:T2203-2025-printed:part5:sum-lines-1-12"
    )
    assert rule["logic_status"] == "written_only"
    assert rule["rule_kind"] == "calculation_instruction"
    assert rule["rule_text"] == (
        "Add lines 1 to 12." if language == "en" else "Additionnez les lignes 1 à 12."
    )
    assert rule["source_page_index"] == 12
    assert {
        target["field_id"] for target in rule["static_field_targets"]
        if target["relationship"] == "input"
    } == {fields[str(number)]["field_id"] for number in range(1, 13)}
    assert [
        target["field_id"] for target in rule["static_field_targets"]
        if target["relationship"] == "output"
    ] == [fields["13"]["field_id"]]

    values = {
        fields[str(number)]["field_id"]: f"{number * 100}.25"
        for number in range(1, 13)
    }
    output = tmp_path / f"t2203-part5-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert report["status"] == "partial"
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    completed_page = read_pdf_geometry(
        output.read_bytes(), PdfiumBackend(), page_indices=(12,),
    )[0]
    for number in range(1, 13):
        amount = f"{number * 100}.25"
        whole, cents = amount.split(".")
        whole_rects = completed_page.find_word_pattern(
            rf"\b{_digit_sequence_pattern(whole)}\b",
        )
        cents_rects = completed_page.find_word_pattern(
            rf"\b{_digit_sequence_pattern(cents)}\b",
        )
        field = fields[str(number)]
        assert sum(
            field["x0"] <= rect.left < rect.right < field["decimal_divider_x"]
            and field["y0"] <= rect.top < rect.bottom <= field["y1"]
            for rect in whole_rects
        ) == 1
        assert any(
            field["decimal_divider_x"] < rect.left < rect.right <= field["x1"]
            and field["y0"] <= rect.top < rect.bottom <= field["y1"]
            for rect in cents_rects
        )


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_dependent_children_page59_cells_are_located_by_pdfjs(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-dependent-children-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = [field for field in describe_form(
        database, "T2203", language, manifest["edition"],
    )["artifacts"][0]["static_field_candidates"]
              if field["extraction_method"] == "t2203-mb428amj-dependent-children-page59-v1"]
    assert len(fields) == 30
    values = {}
    checks = []
    for field in fields:
        row = field["evidence"]["table_row"]
        column = field["evidence"]["table_column"]
        value = {
            "name": f"Child Example {row}" if language == "en" else f"Enfant Exemple {row}",
            "relationship": "daughter" if language == "en" else "fille",
            "year": "2012", "month": "03", "day": "07", "sin": f"000-000-00{row}",
        }[column]
        values[field["field_id"]] = value
        checks.append({"page_index": 58, "text": value,
                       "bbox": [field["x0"], field["y0"], field["x1"], field["y1"]]})
    output = tmp_path / f"t2203-dependent-children-pdfjs-{language}.pdf"
    fill_static_form(pdf, values, output, database, "T2203", manifest["edition"], language)
    checks_path = tmp_path / f"t2203-dependent-children-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    rendered = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert rendered.returncode == 0, rendered.stderr + rendered.stdout
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pass"] is True and len(report["pages"]) == 30
    assert all(len(item["matches"]) == 1 and item["matches"][0]["overlaps"]
               for item in report["pages"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
    or not (ROOT / "tools/pdfjs-xfa-renderer/node_modules/pdfjs-dist/legacy/build/pdf.mjs").exists(),
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_static_overlay_is_located_by_independent_pdfjs_text_layer(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-pdfjs-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    fields = describe_form(
        database, "T2203", language, "T2203-2025-printed",
    )["artifacts"][0]["static_field_candidates"]
    assert len(fields) == (2292 if language == "en" else 2307)
    values = {
        field["field_id"]: (
            f"Child {index + 1}" if field["value_type"] == "text"
            else str((index % 12) + 1) if field["value_type"] == "integer"
            else f"{index + 1}.25"
        )
        for index, field in enumerate(fields)
    }
    output = tmp_path / f"t2203-pdfjs-{language}.pdf"
    fill_static_form(
        pdf, values, output, database,
        "T2203", "T2203-2025-printed", language,
    )
    checks = []
    for field in fields:
        value = values[field["field_id"]]
        bbox = [field["x0"], field["y0"], field["x1"], field["y1"]]
        if field["value_type"] == "decimal" and field["decimal_divider_x"] is not None:
            divider = field["decimal_divider_x"]
            whole, cents = value.split(".")
            checks.extend([
                {"page_index": field["page_index"], "text": whole,
                 "bbox": [bbox[0], bbox[1], divider, bbox[3]]},
                {"page_index": field["page_index"], "text": cents,
                 "bbox": [divider, bbox[1], bbox[2], bbox[3]]},
            ])
        elif field["value_type"] == "decimal":
            checks.append({"page_index": field["page_index"], "text": value, "bbox": bbox})
        else:
            checks.append({"page_index": field["page_index"], "text": value, "bbox": bbox})
    checks_path = tmp_path / f"t2203-pdfjs-{language}-checks.json"
    checks_path.write_text(json.dumps(checks), encoding="utf-8")
    result = subprocess.run(
        ["node", "check_static_text.mjs", "--pdf", str(output), "--checks-json", str(checks_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    assert report["renderer"] == "pdfjs-dist/5.4.624"
    assert report["pdf_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert report["pass"] is True
    # The three Manitoba percentage cells each produce one placement; decimal
    # fields split into whole and cents placements when a divider is printed.
    assert len(report["pages"]) == len(checks)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part1_allocation_cells_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-part1-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = {
        field["field_id"]: field
        for field in contract["artifacts"][0]["static_field_candidates"]
        if field["identifier_kind"] == "line_column" and field["page_index"] == 2
    }
    assert len(fields) == 28
    expected_codes = {
        "52100", "52110", "52120", "52130", "52140", "52150", "52160",
        "52170", "52180", "52190", "52200", "52210", "52220", "52230",
    }
    assert {field["printed_identifier"] for field in fields.values()} == expected_codes
    assert all(sum(field["printed_identifier"] == code for field in fields.values()) == 2
               for code in expected_codes)
    assert all(field["page_index"] == 2 and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields.values())
    rules = [rule for rule in contract["rules"] if rule["rule_kind"] == "allocation_instruction"]
    assert len(rules) == 2
    assert all(rule["logic_status"] == "written_only" and len(rule["static_field_targets"]) == 14
               for rule in rules)

    values = {
        field["field_id"]: f"{index % 9 + 1}.{index % 97:02d}"
        for index, field in enumerate(fields.values())
    }
    output = tmp_path / f"t2203-part1-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert report["status"] == "partial"
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    completed_page = read_pdf_geometry(
        output.read_bytes(), PdfiumBackend(), page_indices=(2,),
    )[0]
    for field in fields.values():
        whole, cents = values[field["field_id"]].split(".")
        whole_rects = completed_page.find_word_pattern(rf"\b{whole}\b")
        cents_rects = completed_page.find_word_pattern(rf"\b{cents}\b")
        assert sum(
            field["x0"] <= rect.left < rect.right < field["decimal_divider_x"]
            and field["y0"] <= rect.top < rect.bottom <= field["y1"]
            for rect in whole_rects
        ) == 1
        assert sum(
            field["decimal_divider_x"] < rect.left < rect.right <= field["x1"]
            and field["y0"] <= rect.top < rect.bottom <= field["y1"]
            for rect in cents_rects
        ) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part2_inputs_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-part2-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    candidates = [
        field for field in contract["artifacts"][0]["static_field_candidates"]
        if field["page_index"] == 3
    ]
    fields = {field["printed_identifier"]: field for field in candidates}
    assert set(fields) == {"4", "5", "6", "7", "8", "10", "11", "12", "13", "15"}
    assert {line for line, field in fields.items() if field["value_type"] == "percentage"} == {"7", "12"}
    assert all(field["status"] == "geometry_candidate_review_required" for field in fields.values())
    rules = [rule for rule in contract["rules"] if rule["rule_id"].startswith(
        "T2203:T2203-2025-printed:part2:")]
    assert len(rules) == 6
    assert all(rule["logic_status"] == "written_only" and rule["source_page_index"] == 3
               for rule in rules)
    line11_rule = next(rule for rule in rules if rule["rule_id"].endswith("select-line11"))
    assert ("Form T691 instead" in line11_rule["rule_text"] if language == "en"
            else "formulaire T691" in line11_rule["rule_text"])

    values = {
        field["field_id"]: f"{int(line) + 1}.25"
        for line, field in fields.items()
    }
    output = tmp_path / f"t2203-part2-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    completed_page = read_pdf_geometry(
        output.read_bytes(), PdfiumBackend(), page_indices=(3,),
    )[0]
    for line, field in fields.items():
        numeric = values[field["field_id"]]
        if field["value_type"] == "percentage":
            whole, cents = numeric.split(".")
            matches = completed_page.find_word_pattern(
                rf"\b{_digit_sequence_pattern(whole)}\s*\.\s*{_digit_sequence_pattern(cents)}\b",
            )
            visible = [rect for rect in matches
                       if field["x0"] <= rect.left < rect.right <= field["x1"]
                       and field["y0"] <= rect.top < rect.bottom <= field["y1"]]
            assert len(visible) == 1, line
        else:
            whole, cents = numeric.split(".")
            whole_rects = completed_page.find_word_pattern(
                rf"\b{_digit_sequence_pattern(whole)}\b",
            )
            cents_rects = completed_page.find_word_pattern(
                rf"\b{_digit_sequence_pattern(cents)}\b",
            )
            assert sum(field["x0"] <= rect.left < rect.right < field["decimal_divider_x"]
                       and field["y0"] <= rect.top < rect.bottom <= field["y1"]
                       for rect in whole_rects) == 1
            assert sum(field["decimal_divider_x"] < rect.left < rect.right <= field["x1"]
                       and field["y0"] <= rect.top < rect.bottom <= field["y1"]
                       for rect in cents_rects) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part3_worksheet_rows_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-part3-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    candidates = [
        field for field in contract["artifacts"][0]["static_field_candidates"]
        if field["page_index"] == 4 and field["identifier_kind"] == "line_column"
        and field["printed_identifier"] not in {
            "58230", "58360", "58365", "58500", "57890", "57900", "57910",
        }
    ]
    fields = {field["field_id"]: field for field in candidates}
    assert len(fields) == 55
    expected_lines = {
        "58080", "58120", "58160", "58200", "58240", "58280", "58300", "58305",
        "58400", "58440", "58480", "58520", "58560", "58600", "58640", "58729",
        "58315", "58316", "58320", "58330", ("ME" if language=="en" else "FM"),
    }
    assert {field["printed_identifier"] for field in fields.values()} == expected_lines
    nl_only = {"58315", "58316", "58320", "58330"}
    assert all(sum(field["printed_identifier"] == code for field in fields.values())
               == (1 if code in nl_only else 3) for code in expected_lines)
    assert all(field["identifier_kind"] == "line_column" and field["value_type"] == "decimal"
               and field["decimal_divider_x"] is not None for field in fields.values())
    assert all(field["status"] == "geometry_candidate_review_required" for field in fields.values())
    jurisdiction_prefix = "Jurisdiction: " if language == "en" else "Administration: "
    assert {field["description"].split(jurisdiction_prefix, 1)[1].split(" (")[0]
            for field in fields.values()} == (
                {"Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia"}
                if language == "en" else
                {"Terre-Neuve-et-Labrador", "Île-du-Prince-Édouard", "Nouvelle-Écosse"}
            )
    assert all(("Part 3, line " if language == "en" else "Partie 3, ligne ")
               in field["description"] for field in fields.values())

    values = {
        field["field_id"]: f"{120 + index}.{index + 1:02d}"
        for index, field in enumerate(fields.values())
    }
    output = tmp_path / f"t2203-part3-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields.values():
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[4].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                for rect in completed[4].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part3_month_count_is_an_integer_input(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-month-count-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    field = next(
        candidate for candidate in contract["artifacts"][0]["static_field_candidates"]
        if candidate["printed_identifier"] == "58229"
    )
    assert field["value_type"] == "integer"
    assert field["extraction_method"] == "t2203-part3-month-count-v1"
    assert field["evidence"]["source_label"] == ("Number of months" if language == "en" else "Nombre de mois")
    rule = next(rule for rule in contract["rules"]
                if rule["rule_id"].endswith(":part3:young-children-amount"))
    output_ids = {item["field_id"] for item in rule["static_field_targets"]
                  if item["relationship"] == "output"}
    amount_fields = [
        candidate for candidate in contract["artifacts"][0]["static_field_candidates"]
        if candidate["field_id"] in output_ids
    ]
    assert len(amount_fields) == 2
    assert {candidate["printed_identifier"] for candidate in amount_fields} == {"58230"}
    assert {candidate["value_type"] for candidate in amount_fields} == {"integer"}
    assert rule["logic_status"] == "written_only"
    assert {item["field_id"] for item in rule["static_field_targets"]
            if item["relationship"] == "input"} == {field["field_id"]}
    assert {item["field_id"] for item in rule["static_field_targets"]
            if item["relationship"] == "output"} == {candidate["field_id"] for candidate in amount_fields}
    value = {field["field_id"]: "7", **{candidate["field_id"]: "700" for candidate in amount_fields}}
    output = tmp_path / f"t2203-month-count-{language}-filled.pdf"
    filled = fill_static_form(
        pdf, value, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {item["field_id"]: item["value"] for item in filled["fields"]} == value
    assert {item["field_id"]: item["value"] for item in read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, [field["field_id"]],
    )["fields"]} == {field["field_id"]: "7"}
    with pymupdf.open(output) as completed:
        for candidate in [field, *amount_fields]:
            visible = [rect for rect in completed[4].search_for(value[candidate["field_id"]])
                       if candidate["x0"] <= rect.x0 < rect.x1 <= candidate["x1"]
                       and candidate["y0"] <= rect.y0 < rect.y1 <= candidate["y1"]]
            assert len(visible) == 1
    for index, candidate in enumerate([field, *amount_fields]):
        with pytest.raises(ValueError, match="whole number"):
            fill_static_form(
                pdf, {candidate["field_id"]: "7.5"},
                tmp_path / f"invalid-month-count-{index}-{language}.pdf",
                database, "T2203", "T2203-2025-printed", language,
            )


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_territorial_young_children_count_roundtrips_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-territorial-children-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    candidates = [candidate for candidate in contract["artifacts"][0]["static_field_candidates"]
                  if candidate["extraction_method"] == "t2203-territorial-child-count-v1"]
    assert len(candidates) == 2
    count_field = next(candidate for candidate in candidates if candidate["printed_identifier"] == "63710")
    amount_field = next(candidate for candidate in candidates if candidate["printed_identifier"] == "58230")
    assert count_field["value_type"] == amount_field["value_type"] == "integer"
    assert count_field["page_index"] == amount_field["page_index"] == 10
    assert amount_field["field_id"].endswith("line_column:58230.14:0:integer")
    assert count_field["evidence"]["source_label"] == (
        "Number of children" if language == "en" else "Nombre d'enfants"
    )
    assert amount_field["evidence"]["jurisdiction_code"] == "NU"
    assert [count_field[key] for key in ("x0", "y0", "x1", "y1")] == pytest.approx(
        [204.25, 258.46 if language == "en" else 270.46, 224.5,
         269.5 if language == "en" else 281.5], abs=0.1,
    )
    assert amount_field["decimal_divider_x"] is None
    rule = next(rule for rule in contract["rules"]
                if rule["rule_id"].endswith(":territorial:young-children-amount"))
    assert rule["logic_status"] == "written_only"
    assert ("$1,200" in rule["rule_text"] if language == "en" else "1 200 $" in rule["rule_text"])
    targets = {(target["field_id"], target["relationship"])
               for target in rule["static_field_targets"]}
    assert targets == {(count_field["field_id"], "input"), (amount_field["field_id"], "output")}

    values = {count_field["field_id"]: "2", amount_field["field_id"]: "2400"}
    output = tmp_path / f"t2203-territorial-children-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for candidate in candidates:
            visible = [rect for rect in completed[10].search_for(values[candidate["field_id"]])
                       if candidate["x0"] <= rect.x0 < rect.x1 <= candidate["x1"]
                       and candidate["y0"] <= rect.y0 < rect.y1 <= candidate["y1"]]
            assert len(visible) == 1
    with pytest.raises(ValueError, match="whole number"):
        fill_static_form(
            pdf, {count_field["field_id"]: "2.5"}, tmp_path / "invalid-child-count.pdf",
            database, "T2203", "T2203-2025-printed", language,
        )


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_repeated_dependant_income_occurrences_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-dependant-income-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["printed_identifier"] == "56120"]
    assert {(field["page_index"], field["occurrence"], field["value_type"])
            for field in fields} == {(8, 0, "decimal"), (10, 1, "decimal")}
    territorial = next(field for field in fields if field["page_index"] == 10)
    assert territorial["field_id"].endswith("line:56120:1:decimal")
    assert territorial["evidence"]["source_label"] == (
        "Dependant's net income" if language == "en" else "Revenu net de la personne à charge"
    )
    assert territorial["decimal_divider_x"] == pytest.approx(255.0)
    values = {field["field_id"]: ("1234.56" if field["page_index"] == 8 else "7890.12")
              for field in fields}
    output = tmp_path / f"t2203-dependant-income-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            page = completed[field["page_index"]]
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in page.search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in page.search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part3_exception_credit_cells_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-exception-credits-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    candidates = [
        field for field in contract["artifacts"][0]["static_field_candidates"]
        if field["page_index"] == 4
        and field["printed_identifier"] in {"58360", "58365", "58500"}
    ]
    assert len(candidates) == 5
    assert all(field["value_type"] == "decimal" and field["decimal_divider_x"] is not None
               for field in candidates)
    assert sum(field["printed_identifier"] == "58360" for field in candidates) == 3
    assert sum(field["printed_identifier"] in {"58365", "58500"} for field in candidates) == 2
    assert all(f"({code})" in " ".join(field["description"] for field in candidates)
               for code in ("NL", "PE", "NS"))
    pe_line = next(field["description"] for field in candidates
                   if field["printed_identifier"] == "58360" and "(PE)" in field["description"])
    assert ("maximum $1,000" if language == "en" else "maximum 1 000 $") in pe_line
    if language == "en":
        assert any("Children's wellness credit" in field["description"] for field in candidates)
        assert any("maximum $500" in field["description"] for field in candidates)
    else:
        assert any("bien-être des enfants" in field["description"] for field in candidates)
        assert any("maximum 500 $" in field["description"] for field in candidates)

    values = {field["field_id"]: f"{180 + index}.{index + 1:02d}"
              for index, field in enumerate(candidates)}
    output = tmp_path / f"t2203-exception-credits-{language}-filled.pdf"
    filled = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in filled["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in candidates:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[4].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                for rect in completed[4].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part3_final_credit_totals_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-final-credit-totals-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    expected = {"57890": "NL", "57900": "PE", "57910": "NS"}
    candidates = [
        field for field in contract["artifacts"][0]["static_field_candidates"]
        if field["printed_identifier"] in expected
    ]
    assert len(candidates) == 3
    assert all(field["description"].endswith(f"({expected[field['printed_identifier']]})" + ".")
               for field in candidates)
    assert all(field["value_type"] == "decimal" and field["decimal_divider_x"] is not None
               and ("line B plus line C" if language == "en" else "ligne B plus ligne C")
               in field["description"] for field in candidates)
    assert all(field["evidence"]["formula_text"] for field in candidates)
    values = {field["field_id"]: f"{480 + index}.{index + 1:02d}"
              for index, field in enumerate(candidates)}
    output = tmp_path / f"t2203-final-credit-totals-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in candidates:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[4].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[4].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_part3_lettered_credit_rows_and_rules_roundtrip_bilingually(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-lettered-credit-rows-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    lettered = [field for field in contract["artifacts"][0]["static_field_candidates"]
                if field["identifier_kind"] == "letter_column" and field["page_index"] == 4]
    assert len(lettered) == 9
    assert {field["printed_identifier"] for field in lettered} == {"A", "B", "C"}
    assert all(field["value_type"] == "decimal" and field["decimal_divider_x"] is not None
               for field in lettered)
    rules = [rule for rule in contract["rules"]
             if rule["rule_id"].endswith(("line-c-copy:NL", "line-c-copy:PE", "line-c-copy:NS",
                                         "line-d-sum:NL", "line-d-sum:PE", "line-d-sum:NS"))]
    assert len(rules) == 6
    fields_by_letter_and_jurisdiction = {
        (field["printed_identifier"], next(
            code for code in ("NL", "PE", "NS") if f"({code})" in field["description"]
        )): field for field in lettered
    }
    for jurisdiction in ("NL", "PE", "NS"):
        copy_rule = next(rule for rule in rules if rule["rule_id"].endswith(f"line-c-copy:{jurisdiction}"))
        sum_rule = next(rule for rule in rules if rule["rule_id"].endswith(f"line-d-sum:{jurisdiction}"))
        assert copy_rule["logic_status"] == sum_rule["logic_status"] == "written_only"
        copy_targets = {(item["field_id"], item["relationship"])
                        for item in copy_rule["static_field_targets"]}
        assert copy_targets == {
            (fields_by_letter_and_jurisdiction[("A", jurisdiction)]["field_id"], "input"),
            (fields_by_letter_and_jurisdiction[("C", jurisdiction)]["field_id"], "output"),
        }
        d_code = {"NL": "57890", "PE": "57900", "NS": "57910"}[jurisdiction]
        d_field = next(field for field in contract["artifacts"][0]["static_field_candidates"]
                       if field["printed_identifier"] == d_code)
        sum_targets = {(item["field_id"], item["relationship"])
                       for item in sum_rule["static_field_targets"]}
        assert sum_targets == {
            (fields_by_letter_and_jurisdiction[("B", jurisdiction)]["field_id"], "input"),
            (fields_by_letter_and_jurisdiction[("C", jurisdiction)]["field_id"], "input"),
            (d_field["field_id"], "output"),
        }

    rate_bases = [field for field in contract["artifacts"][0]["static_field_candidates"]
                  if field["identifier_kind"] == "calculation_input" and field["page_index"] == 4]
    assert len(rate_bases) == 6
    assert {field["evidence"]["printed_rate"] for field in rate_bases} == (
        {"8.7%", "9.5%", "8.79%", "21.8%", "19%", "21%"} if language == "en"
        else {"8,7 %", "9,5 %", "8,79 %", "21,8 %", "19 %", "21 %"}
    )
    rate_rules = [rule for rule in contract["rules"]
                  if ":part3:line-a-rate:" in rule["rule_id"]
                  or ":part3:line-b-rate:" in rule["rule_id"]]
    assert len(rate_rules) == 6
    for rule in rate_rules:
        assert rule["logic_status"] == "written_only"
        assert len(rule["static_field_targets"]) == 2
        assert {item["relationship"] for item in rule["static_field_targets"]} == {"input", "output"}
        inputs = [item["field_id"] for item in rule["static_field_targets"]
                  if item["relationship"] == "input"]
        outputs = [item["field_id"] for item in rule["static_field_targets"]
                   if item["relationship"] == "output"]
        assert len(inputs) == len(outputs) == 1
        input_field = next(field for field in rate_bases if field["field_id"] == inputs[0])
        output_field = next(field for field in lettered if field["field_id"] == outputs[0])
        assert input_field["evidence"]["output_letter"] == output_field["printed_identifier"]
        assert input_field["evidence"]["jurisdiction_code"] in rule["rule_id"]
        assert input_field["evidence"]["printed_rate"] in rule["rule_text"]
    all_fields = [*lettered, *rate_bases]
    all_fields.extend(
        field for field in contract["artifacts"][0]["static_field_candidates"]
        if field["printed_identifier"] in {"57890", "57900", "57910"}
    )
    values = {field["field_id"]: f"{520 + index}.{index + 1:02d}"
              for index, field in enumerate(all_fields)}
    output = tmp_path / f"t2203-lettered-credit-rows-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in all_fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[4].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[4].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_western_worksheet_rows_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-western-rows-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 8
              and field["extraction_method"] == "t2203-part3-western-table-v1"]
    assert len(fields) == 30
    assert {field["printed_identifier"] for field in fields} == {
        "58080", "58120", "58240", "58280", "58300", "58305", "58440", "58480", "58520", "58560",
    }
    assert {field["evidence"]["jurisdiction_code"] for field in fields} == {"SK", "AB", "BC"}
    values = {field["field_id"]: f"{9000 + index}.{index + 41:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-western-rows-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_central_worksheet_rows_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-central-rows-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 6
              and field["extraction_method"] == "t2203-part3-central-table-v1"]
    assert len(fields) == 39
    assert {field["printed_identifier"] for field in fields} == {
        "58080", "58120", "58160", "58240", "58280", "58300", "58305",
        "58440", "58480", "58560", "58640", "58729",
        ("ME" if language == "en" else "FM"),
    }
    assert {field["evidence"]["jurisdiction_code"] for field in fields} == {"NB", "ON", "MB"}
    assert {field["identifier_kind"] for field in fields} == {"line_column"}
    assert {field["value_type"] for field in fields} == {"decimal"}
    values = {field["field_id"]: f"{7000 + index}.{index + 21:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-central-rows-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[6].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[6].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_territorial_worksheet_rows_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-territorial-rows-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 10
              and field["extraction_method"] == "t2203-part3-territorial-table-v1"]
    assert len(fields) == 45
    assert {field["printed_identifier"] for field in fields} == {
        "58080", "58120", "58160", "58240", "58280", "58300", "58305", "58360", "58440",
        "58480", "58520", "58560", "58600", "58640", "58729",
    }
    assert {field["evidence"]["jurisdiction_code"] for field in fields} == {"YT", "NT", "NU"}
    assert {field["value_type"] for field in fields} == {"decimal"}
    assert {field["coordinate_space"] for field in fields} == {"page_top_left_points"}
    line_58160 = [field for field in fields if field["printed_identifier"] == "58160"]
    assert {field["evidence"]["jurisdiction_code"] for field in line_58160} == {"YT", "NT", "NU"}
    assert all(field["y0"] == pytest.approx(162.5, abs=0.1) for field in line_58160)
    assert all("30400" in field["evidence"]["source_row_label"]
               and "58160" in field["evidence"]["source_row_label"] for field in line_58160)
    line_58360 = [field for field in fields if field["printed_identifier"] == "58360"]
    assert {field["evidence"]["jurisdiction_code"] for field in line_58360} == {"YT", "NT", "NU"}
    assert all(field["y0"] == pytest.approx(354.5 if language == "en" else 402.5, abs=0.1)
               for field in line_58360)
    assert all("maximum $2,000" in field["evidence"]["source_row_label"]
               if language == "en" else "maximum 2 000 $" in field["evidence"]["source_row_label"]
               for field in line_58360)
    assert all("maximum $1,000" in field["evidence"]["source_row_label"]
               if language == "en" else "maximum 1 000 $" in field["evidence"]["source_row_label"]
               for field in line_58360)
    values = {field["field_id"]: f"{5000 + index}.{index + 11:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-territorial-rows-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[10].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[10].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_territorial_optional_rows_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-territorial-optional-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 10
              and field["extraction_method"] in {
                  "t2203-part3-territorial-yukon-row-v1",
                  "t2203-part3-territorial-nt-nu-row-v1",
              }]
    assert len(fields) == 13
    assert {field["printed_identifier"] for field in fields} == {
        "58170", "58180", "58189", "58200", "58310", "58326", "58330", "58400",
        "ME" if language == "en" else "FM",
    }
    assert {field["value_type"] for field in fields} == {"decimal"}
    jurisdiction_by_line = {}
    for field in fields:
        key = "ME" if ":line_column:ME." in field["field_id"] else field["printed_identifier"]
        jurisdiction_by_line.setdefault(key, set()).add(
            field["evidence"]["jurisdiction_code"]
        )
    assert jurisdiction_by_line == {
        "58170": {"YT"}, "58180": {"YT"}, "58189": {"YT"},
        "58200": {"NT", "NU"}, "58310": {"YT"}, "58326": {"YT"},
        "58330": {"YT"}, "58400": {"NT", "NU"}, "ME": {"YT", "NT", "NU"},
    }
    line_58200 = {field["evidence"]["jurisdiction_code"]: field for field in fields
                  if field["printed_identifier"] == "58200"}
    assert {code: field["evidence"]["printed_identifier_aliases"][0]["printed_identifier"]
            for code, field in line_58200.items()} == {"NT": "56760", "NU": "56770"}
    assert all(field["evidence"]["printed_identifier_aliases"][0]["relationship"]
               == "same_value_cell_identifier" for field in line_58200.values())
    assert not any(field["printed_identifier"] in {"56760", "56770"} for field in fields)
    values = {field["field_id"]: f"{4000 + index}.{index + 31:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-territorial-optional-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(
        output, database, "T2203", "T2203-2025-printed", language, list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[10].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[10].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_western_special_rows_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-western-special-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 8
              and field["extraction_method"] == "t2203-part3-western-special-row-v1"]
    assert len(fields) == 17
    assert {field["printed_identifier"] for field in fields} == {
        "58315", "58316", "58317", "58330", "58340", "58357", "58400", "58640", "58729",
    }
    assert {field["evidence"]["jurisdiction_code"] for field in fields} == {"SK", "AB", "BC"}
    values = {field["field_id"]: f"{9400 + index}.{index + 21:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-western-special-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(output, database, "T2203", "T2203-2025-printed", language)
    assert {field["field_id"]: field["value"] for field in readback["fields"]
            if field["value_status"] == "present"} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_western_remaining_inputs_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-western-additional-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 8
              and field["extraction_method"] == "t2203-part3-western-additional-input-v1"]
    assert len(fields) == 18
    assert {(field["printed_identifier"], field["evidence"]["jurisdiction_code"])
            for field in fields} == {
        ("58160", "SK"), ("58160", "AB"), ("58160", "BC"), ("58175", "BC"),
        ("58200", "SK"), ("58200", "AB"), ("58209", "SK"), ("58210", "SK"),
        ("58220", "SK"), ("58360", "SK"), ("58360", "AB"), ("58360", "BC"),
        ("58600", "BC"), ("56120", None), ("ME" if language == "en" else "FM", "SK"),
        ("ME" if language == "en" else "FM", "AB"),
        ("ME" if language == "en" else "FM", "BC"), ("13", "SK"),
    }
    assert len({field["field_id"] for field in fields}) == 18
    localized_lettered_fields = [field for field in fields
                                 if field["printed_identifier"] in {"ME", "FM"}]
    assert {field["field_id"].split(":")[3] for field in localized_lettered_fields} == {
        "ME.4", "ME.5", "ME.6",
    }
    count_field = next(field for field in fields if field["printed_identifier"] == "58209")
    assert count_field["value_type"] == "integer"
    assert count_field["decimal_divider_x"] is None
    child_amount_field = next(field for field in fields if field["printed_identifier"] == "58210")
    child_rule = next(rule for rule in contract["rules"]
                      if rule["rule_id"].endswith(":part3:western-child-count-amount"))
    assert child_rule["logic_status"] == "written_only"
    assert "7,704" in child_rule["rule_text"] if language == "en" else "7 704" in child_rule["rule_text"]
    assert {target["field_id"] for target in child_rule["static_field_targets"]} == {
        count_field["field_id"], child_amount_field["field_id"],
    }
    s9_field = next(field for field in fields if field["printed_identifier"] == "13")
    assert s9_field["y0"] < s9_field["y1"]
    assert s9_field["evidence"]["source_row_bbox"][1] == pytest.approx(
        605.92 if language == "en" else 594.0, abs=0.1,
    )
    values = {
        field["field_id"]: ("Child name" if field["value_type"] == "text"
                             else "4" if field["value_type"] == "integer"
                             else f"9600.{index + 17:02d}")
        for index, field in enumerate(fields)
    }
    output = tmp_path / f"t2203-western-additional-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(output, database, "T2203", "T2203-2025-printed", language)
    assert {field["field_id"]: field["value"] for field in readback["fields"]
            if field["value_status"] == "present"} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            value = values[field["field_id"]]
            parts = value.split(".")
            whole = parts[0]
            assert sum(field["x0"] <= rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(whole)) == 1
            if len(parts) == 2:
                cents = parts[1]
                assert field["decimal_divider_x"] is not None
                assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                           and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                           for rect in completed[8].search_for(cents)) == 1
    invalid_output = tmp_path / f"t2203-western-additional-{language}-invalid.pdf"
    with pytest.raises(ValueError, match="integer"):
        fill_static_form(
            pdf, {count_field["field_id"]: "4.5"}, invalid_output,
            database, "T2203", "T2203-2025-printed", language,
        )
    assert not invalid_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_western_subtotals_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-western-subtotals-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 8
              and field["extraction_method"] == "t2203-part3-western-subtotal-v1"]
    assert len(fields) == 6
    assert {field["evidence"]["jurisdiction_code"] for field in fields} == {"SK", "AB", "BC"}
    assert {field["field_id"].split(":")[3] for field in fields} == {
        "subtotal_s11mj.4", "subtotal_s11mj.5", "subtotal_s11mj.6",
        "subtotal_final.4", "subtotal_final.5", "subtotal_final.6",
    }
    rules = [rule for rule in contract["rules"]
             if rule["extraction_method"] == "t2203-part3-western-subtotal-v1"]
    assert len(rules) == 6
    candidate_ids = {field["field_id"] for field in contract["artifacts"][0]["static_field_candidates"]}
    for rule in rules:
        assert rule["logic_status"] == "written_only"
        assert rule["rule_text"].startswith("Add" if language == "en" else "Additionnez")
        targets = rule["static_field_targets"]
        assert len([target for target in targets if target["relationship"] == "output"]) == 1
        assert len([target for target in targets if target["relationship"] == "input"]) >= 1
        assert all(target["field_id"] in candidate_ids for target in targets)
    values = {field["field_id"]: f"{13000 + index}.{index + 13:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-western-subtotals-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    readback = read_static_form(output, database, "T2203", "T2203-2025-printed", language)
    assert {field["field_id"]: field["value"] for field in readback["fields"]
            if field["value_status"] == "present"} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[8].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_western_credit_block_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2203-western-credit-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    fields = [field for field in contract["artifacts"][0]["static_field_candidates"]
              if field["page_index"] == 9
              and field["extraction_method"] == "t2203-part3-western-calculation-v1"]
    assert len(fields) == 17
    assert {field["printed_identifier"] for field in fields
            if field["identifier_kind"] == "line_column"} == {"57930", "57940", "57950", "58969", "58980"}
    rate_fields = [field for field in fields if field["evidence"]["printed_rate"]]
    assert {field["evidence"]["printed_rate"] for field in rate_fields} == (
        {"10.5%", "8%", "5.06%", "60%", "14.5%", "21%"} if language == "en"
        else {"10,5 %", "8 %", "5,06 %", "60 %", "14,5 %", "21 %"}
    )
    rules = [rule for rule in contract["rules"]
             if rule["extraction_method"] == "t2203-part3-western-calculation-v1"]
    assert len(rules) == 9
    field_ids = {field["field_id"] for field in fields}
    for rule in rules:
        assert rule["logic_status"] == "written_only"
        targets = rule["static_field_targets"]
        assert {target["relationship"] for target in targets} == {"input", "output"}
        assert all(target["field_id"] in field_ids for target in targets)

    values = {field["field_id"]: f"{8000 + index}.{index + 31:02d}"
              for index, field in enumerate(fields)}
    output = tmp_path / f"t2203-western-credit-{language}-filled.pdf"
    report = fill_static_form(
        pdf, values, output, database, "T2203", "T2203-2025-printed", language,
    )
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values
    with pymupdf.open(output) as completed:
        for field in fields:
            whole, cents = values[field["field_id"]].split(".")
            assert sum(field["x0"] <= rect.x0 < rect.x1 < field["decimal_divider_x"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[9].search_for(whole)) == 1
            assert sum(field["decimal_divider_x"] < rect.x0 < rect.x1 <= field["x1"]
                       and field["y0"] <= rect.y0 < rect.y1 <= field["y1"]
                       for rect in completed[9].search_for(cents)) == 1


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_line13_transfers_to_t1_line42800_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t2203-package-{language}.sqlite"
    return_pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    return_manifest = json.loads(
        (ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    ingest_pdf(return_pdf, return_manifest, database)
    source_pdf = SOURCES / f"t2203-25{suffix}.pdf"
    source_manifest = json.loads(
        SOURCES.joinpath(f"t2203-25{suffix}.manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(source_pdf, source_manifest, database)

    source_contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    source_field = next(
        field for field in source_contract["artifacts"][0]["static_field_candidates"]
        if field["printed_identifier"] == "13" and field["page_index"] == 12
    )
    refs = source_contract["artifacts"][0]["static_field_references"]
    assert refs == [{
        "source_field_id": source_field["field_id"], "target_form_id": "T1",
        "target_identifier": "42800", "target_identifier_kind": "line",
        "language": language, "relationship": "writes_to",
        "evidence_text": (
            "Enter this amount on line 42800 of your return." if language == "en"
            else "Inscrivez ce montant à la ligne 42800 de votre déclaration."
        ),
    }]

    completed_t2203 = tmp_path / f"completed-t2203-{language}.pdf"
    fill_static_form(
        source_pdf, {source_field["field_id"]: "9876.54"}, completed_t2203,
        database, "T2203", "T2203-2025-printed", language,
    )
    return_contract = describe_form(
        database, "5006-R", language, return_manifest["edition"],
    )
    return_fields = {
        field["printed_identifier"]: field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line"
    }
    output_return = tmp_path / f"return-{language}.pdf"
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json")
        .read_text(encoding="utf-8")
    )
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": return_manifest["edition"],
        "language": language, "template": str(return_pdf), "output": str(output_return),
        "context": {"tax_year": 2025, "province": "ON"}, "discovery_crawl": crawl,
        "values": {return_fields["10100"]["field_id"]: "40000.00"},
        "supporting_documents": [{
            "document_id": "completed-t2203", "form_id": "T2203",
            "edition_id": "T2203-2025-printed", "language": language,
            "template": str(completed_t2203), "field_ids": [source_field["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-t2203",
            "source_field_id": source_field["field_id"],
            "target_field_id": return_fields["42800"]["field_id"],
        }],
    })
    result_schema = json.loads(
        (ROOT / "specs/schemas/package-fill-result.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator(result_schema).validate(report)
    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["source_form_id"] == "T2203"
    assert report["transfers"][0]["value"] == "9876.54"
    assert report["transfers"][0]["reference"] == {
        "artifact_sha256": source_manifest["sha256"],
        "language": language,
        "relationship": "writes_to",
        "evidence_text": refs[0]["evidence_text"],
        "assertion_template_path": None,
        "source_field_id": source_field["field_id"],
        "source_identifier": "13",
        "source_identifier_kind": "line",
        "target_form_id": "T1",
        "target_identifier": "42800",
        "target_identifier_kind": "line",
    }
    assert report["source_documents"][0]["readback"][source_field["field_id"]] == "9876.54"
    assert report["generated_documents"][0]["readback"][return_fields["42800"]["field_id"]] == "9876.54"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2203_read_static_infers_identity_for_completed_pdf_without_llm(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"t2203-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2203-identity-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2203", language, "T2203-2025-printed")
    field = next(field for field in contract["artifacts"][0]["static_field_candidates"]
                 if field["printed_identifier"] == "59200" and field["value_type"] == "decimal")
    filled = tmp_path / f"t2203-identity-filled-{language}.pdf"
    fill_static_form(pdf, {field["field_id"]: "1234.56"}, filled, database,
                     "T2203", "T2203-2025-printed", language)

    process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(filled),
         "--database", str(database), "--field", field["field_id"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
        env={key: value for key, value in os.environ.items()
             if key not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}},
    )
    assert process.returncode == 0, process.stderr
    report = json.loads(process.stdout)
    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(report)
    assert report["document"]["form_id"] == "T2203"
    assert report["document"]["edition_id"] == "T2203-2025-printed"
    assert report["document"]["language"] == language
    assert report["document"]["identity_method"] == "catalogued_content_fingerprint"
    assert report["fields"][0]["value"] == "1234.56"
    conflicting_language = "fr" if language == "en" else "en"
    with pytest.raises(ValueError, match="identity unresolved by catalogued content fingerprint"):
        read_static_form(filled, database, language=conflicting_language,
                         field_ids=[field["field_id"]])


def test_t2203_read_static_reports_unresolved_unknown_pdf_identity(tmp_path):
    pdf = SOURCES / "t2203-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "t2203-unknown-identity.sqlite"
    ingest_pdf(pdf, manifest, database)
    unknown_pdf = tmp_path / "unrelated.pdf"
    with pymupdf.open() as document:
        document.new_page(width=612, height=792)
        document.save(unknown_pdf)
    with pytest.raises(ValueError, match="identity unresolved by catalogued content fingerprint"):
        read_static_form(unknown_pdf, database)
