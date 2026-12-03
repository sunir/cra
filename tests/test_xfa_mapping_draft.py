"""Review-only automatic XFA mapping proposals from native form evidence."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
import re
from pypdf import PdfReader

from cra_forms.generic_intake import _widget_rows
from cra_forms.pdf_geometry import read_pdf_geometry
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.catalog import _field_accounting_reason, describe_form
from cra_forms.runtime import fill_form, read_form
from cra_forms.xfa_mapping_draft import _candidate_value_type, draft_xfa_mapping_proposal
from cra_forms.xfa_mapping_review import (
    merge_reviewed_xfa_fragment,
    review_xfa_mapping_proposal,
)

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("form_id", "language", "filename", "template_path", "printed_label"), [
    ("t4sum", "en", "t4sum-fill-26e.pdf",
     "form1.Page1.Border.MiddleFields.AmountEnclosed.AmountEnclosed", "Internal use only"),
    ("t4sum", "fr", "t4sum-fill-26f.pdf",
     "form1.Page1.Border.MiddleFields.AmountEnclosed.AmountEnclosed", "Internal use only"),
    ("t4asum", "en", "t4asum-fill-25e.pdf",
     "form1.Page1.Totals.AmountEnclosed.AmountEnclosed", "Agency use only"),
    ("t4asum", "fr", "t4asum-fill-25f.pdf",
     "form1.Page1.Totals.AmountEnclosed.AmountEnclosed", "Agency use only"),
])
def test_employer_summary_amount_enclosed_is_cra_only_layout_metadata(
    form_id, language, filename, template_path, printed_label,
):
    source_dir = ROOT / "data/sources/t1-inputs" / form_id
    manifest_path = source_dir / language / filename.replace(".pdf", ".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scope = manifest["capability_scope"]
    assert scope["excluded_xfa_statuses"][template_path] == "cra_internal_use_not_taxpayer_input"
    assert "cra_internal_use_not_taxpayer_input" in scope["excluded_widget_reasons"]
    assert _field_accounting_reason(template_path) == "cra_internal_use_not_taxpayer_input"

    localized = json.loads((source_dir / "source.json").read_text(encoding="utf-8"))
    pdf_path = ROOT / localized["languages"][language]["pdf_path"]
    reader = PdfReader(pdf_path, strict=True)
    raw_fields = reader.get_fields() or {}
    widgets = [widget for widget in _widget_rows(reader.pages[0], 0, raw_fields)
               if "AmountEnclosed" in widget["field_name"]]
    assert len(widgets) == 1
    widget = widgets[0]
    assert _field_accounting_reason(widget["field_name"]) == "cra_internal_use_not_taxpayer_input"
    (page,) = read_pdf_geometry(pdf_path.read_bytes(), page_indices=[0])
    labels = page.find_word_pattern(re.escape(printed_label))
    assert len(labels) == 1
    label = labels[0]
    x0, y0, x1, y1 = widget["display_bbox"]
    assert label.bottom <= y0
    assert y0 - label.bottom <= 12
    assert label.right > x0 and label.left < x1


def test_decimal_xfa_picture_with_cents_stays_decimal_but_count_label_is_integer():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE fields(input_type TEXT, accessible_label TEXT, format_picture TEXT)"
    )
    amount_picture = "num{s z,zzz,zzz,zzz,zz9.99}"
    cases = [
        ("decimal", "Rental income amount", amount_picture,
         ("decimal", "xfa_numeric_input")),
        ("decimal", "Number of units", "num{s z,zzz,zzz,zz9}",
         ("integer", "localized_label_count_cue")),
        ("decimal", "Rental amount", None, ("decimal", "xfa_numeric_input")),
        (None, "Votre numéro d'assurance sociale. 9 chiffres.", "text{999999999}",
         ("identifier", "localized_label_identifier_cue")),
        ("text", "Fiscal period. To date. Year 4 digits.", None,
         ("year", "localized_label_four_digit_year_cue")),
        ("text", "Tax shelter identification number. 8 characters.", None,
         ("identifier", "localized_label_identifier_cue")),
        ("decimal", "Partnership business number. 9 digits.", "num{zzzzzzzzzzz9}",
         ("identifier", "localized_label_identifier_cue")),
        ("decimal", "Votre quote-part de la société de personnes.", "num{zz9.99}",
         ("percentage", "localized_label_quote_part_cue")),
        ("decimal", "Inscrivez votre quote-part du montant.", "num{zz9.99}",
         ("decimal", "xfa_numeric_input")),
        ("text", "Fiscal period. To date. Year 4 digits.", None,
         ("year", "localized_label_four_digit_year_cue")),
        ("text", "Fiscal period from date. Year 4 digits. Month 2 digits. Day 2 digits.", None,
         ("date", "localized_label_calendar_date_components")),
    ]
    for input_type, label, picture, expected in cases:
        db.execute("DELETE FROM fields")
        db.execute("INSERT INTO fields VALUES(?, ?, ?)", (input_type, label, picture))
        row = db.execute("SELECT * FROM fields").fetchone()
        assert _candidate_value_type(row) == expected


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_candidate_types_match_all_reviewed_mappings(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    """Keep deterministic type proposals aligned with the bilingual reviewed slice."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    manifest["sha256"] = localized["pdf_sha256"]
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, tmp_path / f"t776-{language}.sqlite")
    proposal = draft_xfa_mapping_proposal(tmp_path / f"t776-{language}.sqlite", intake["sha256"])

    proposed_by_path = {item["template_path"]: item for item in proposal["mappings"]}
    reviewed = manifest["xfa_field_mappings"]
    assert len(reviewed) == 462
    assert len(proposed_by_path) == len(proposal["mappings"])
    assert all(item["template_path"] in proposed_by_path for item in reviewed)
    reviewed_by_path = {item["template_path"]: item for item in reviewed}
    type_overrides = {
        path: (item["value_type_candidate"], reviewed_by_path[path]["value_type"])
        for path, item in proposed_by_path.items()
        if path in reviewed_by_path
        and item["value_type_candidate"] != reviewed_by_path[path]["value_type"]
    }
    # These controls are intentionally specialized beyond generic XFA typing:
    # a calendar date fragment is a month/day, and a numeric industry code is
    # an identifier even though their raw UI controls look like date/text.
    month_day_path = next(
        item["template_path"] for item in reviewed
        if item["value_type"] == "month_day"
    )
    industry_code_path = next(
        item["template_path"] for item in reviewed
        if item.get("semantic_key") == "industry_code"
    )
    assert type_overrides == {
        month_day_path: ("date", "month_day"),
        industry_code_path: ("text", "identifier"),
    }
    assert reviewed_by_path[month_day_path]["read_only"] is True
    assert reviewed_by_path[industry_code_path]["read_only"] is True
    first_cca_cell = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1" in item["template_path"]
        and item["template_path"].endswith(("cell1", "cellule1"))
    )
    widget = first_cca_cell["pdf_binding_candidates"][0]["widgets"][0]
    assert proposal["contract_version"] == "2"
    assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
    with sqlite3.connect(tmp_path / f"t776-{language}.sqlite") as db:
        page_height = db.execute(
            "SELECT height FROM pages WHERE sha256=? AND page_index=2",
            (localized["pdf_sha256"],),
        ).fetchone()[0]
    x0, y0, x1, y1 = widget["bbox"]
    assert widget["canonical_bbox"] == pytest.approx([x0, page_height - y1, x1, page_height - y0])
    header_text = " ".join(
        candidate["text"].casefold()
        for candidate in first_cca_cell["aligned_above_page_text_candidates"]
    )
    required_header_terms = ("class", "number") if language == "en" else (
        "numéro", "de la", "catégorie"
    )
    assert all(term in header_text for term in required_header_terms)
    expected_description = (
        "Class number (row 1)" if language == "en"
        else "Numéro de la catégorie (rangée 1)"
    )
    assert first_cca_cell["description_candidate"] == expected_description
    assert first_cca_cell["description_method"] == "xfa_table_column_header_v1"
    assert all(item["horizontal_overlap_ratio"] >= 0.5
               for item in first_cca_cell["aligned_above_page_text_candidates"])
    reviewed_candidate = review_xfa_mapping_proposal(
        {**proposal, "mappings": [first_cca_cell]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": first_cca_cell["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_class_number_row_1",
            "value_type": "text",
            "binding_mode": "xfa_dataset",
        }],
    )["xfa_field_mappings"][0]
    reviewed_candidate["description"] = first_cca_cell["description_candidate"]
    pinned_candidate = next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_class_number_row_1"
    )
    assert reviewed_candidate == pinned_candidate
    opening_ucc = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell2", "cellule2"))
    )
    expected_ucc_description = (
        "Undepreciated capital cost (UCC) at the start of the year (row 1)"
        if language == "en" else
        "Fraction non amortie du coût en capital (FNACC) au début de l'année (rangée 1)"
    )
    assert opening_ucc["description_candidate"] == expected_ucc_description
    assert opening_ucc["value_type_candidate"] == "decimal"
    assert opening_ucc["dataset_match_status"] == "explicit_no_bind"
    ucc_pdf_name = opening_ucc["pdf_binding_candidates"][0]["pdf_field_name"]
    reviewed_ucc = review_xfa_mapping_proposal(
        {**proposal, "mappings": [opening_ucc]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": opening_ucc["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_ucc_start_of_year_row_1",
            "value_type": "decimal",
            "binding_mode": "acroform_only",
            "pdf_field_name": ucc_pdf_name,
        }],
    )["xfa_field_mappings"][0]
    reviewed_ucc["description"] = opening_ucc["description_candidate"]
    assert reviewed_ucc == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_ucc_start_of_year_row_1"
    )
    additions = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell3", "cellule3"))
    )
    expected_additions_description = (
        "Cost of additions in the year (see Areas B and C below) (row 1)"
        if language == "en" else
        "Coût des acquisitions de l'année (consultez les sections B et C ci-dessous) (rangée 1)"
    )
    assert additions["description_candidate"] == expected_additions_description
    assert additions["description_method"] == "xfa_table_column_header_v1"
    assert additions["value_type_candidate"] == "decimal"
    assert additions["dataset_match_status"] == "explicit_no_bind"
    assert len(additions["pdf_binding_candidates"]) == 1
    additions_pdf_name = additions["pdf_binding_candidates"][0]["pdf_field_name"]
    reviewed_additions = review_xfa_mapping_proposal(
        {**proposal, "mappings": [additions]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": additions["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_cost_of_additions_row_1",
            "value_type": "decimal",
            "binding_mode": "acroform_only",
            "pdf_field_name": additions_pdf_name,
        }],
    )["xfa_field_mappings"][0]
    reviewed_additions["description"] = additions["description_candidate"]
    assert reviewed_additions == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_cost_of_additions_row_1"
    )
    dieps = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell4", "cellule4"))
    )
    expected_dieps_description = (
        "Cost of additions from column 3 that are DIEPs (property must be available for use before 2025) (row 1)"
        if language == "en" else
        "Coût des acquisitions de la colonne 3 qui sont des BPCID (les biens doivent être prêts à être mis en service avant 2025) (rangée 1)"
    )
    assert dieps["description_candidate"] == expected_dieps_description
    assert dieps["description_method"] == "xfa_table_column_header_v1"
    assert dieps["value_type_candidate"] == "decimal"
    assert dieps["dataset_match_status"] == "unique_name_candidate"
    assert len(dieps["pdf_binding_candidates"]) == 1
    dieps_pdf = dieps["pdf_binding_candidates"][0]
    assert len(dieps_pdf["widgets"]) == 1
    assert dieps_pdf["widgets"][0]["canonical_bbox"]
    reviewed_dieps = review_xfa_mapping_proposal(
        {**proposal, "mappings": [dieps]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": dieps["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_dieps_cost_of_additions_row_1",
            "value_type": "decimal",
            "binding_mode": "xfa_dataset",
        }],
    )["xfa_field_mappings"][0]
    reviewed_dieps["description"] = dieps["description_candidate"]
    assert reviewed_dieps == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_dieps_cost_of_additions_row_1"
    )
    dispositions = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell5", "cellule5"))
    )
    expected_dispositions_description = (
        "Proceeds of dispositions in the year (see Areas D and E below) (row 1)"
        if language == "en" else
        "Produit des dispositions de l'année (consultez les sections D et E ci-dessous) (rangée 1)"
    )
    assert dispositions["description_candidate"] == expected_dispositions_description
    assert dispositions["description_method"] == "xfa_table_column_header_v1"
    assert dispositions["value_type_candidate"] == "decimal"
    assert dispositions["dataset_match_status"] == "explicit_no_bind"
    dispositions_pdf_name = dispositions["pdf_binding_candidates"][0]["pdf_field_name"]
    reviewed_dispositions = review_xfa_mapping_proposal(
        {**proposal, "mappings": [dispositions]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": dispositions["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_proceeds_of_dispositions_row_1",
            "value_type": "decimal",
            "binding_mode": "acroform_only",
            "pdf_field_name": dispositions_pdf_name,
        }],
    )["xfa_field_mappings"][0]
    reviewed_dispositions["description"] = dispositions["description_candidate"]
    assert reviewed_dispositions == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_proceeds_of_dispositions_row_1"
    )
    diep_dispositions = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell6", "cellule6"))
    )
    expected_diep_dispositions_description = (
        "Proceeds of dispositions of DIEP (enter amount from col. 5 that relates to DIEP from col. 4) (row 1)"
        if language == "en" else
        "Produits de disposition de BPCID (inscrivez le montant de la col. 5 qui se rapporte aux BPCID de la col. 4) (rangée 1)"
    )
    assert diep_dispositions["description_candidate"] == expected_diep_dispositions_description
    assert diep_dispositions["description_method"] == "xfa_table_column_header_v1"
    assert diep_dispositions["value_type_candidate"] == "decimal"
    assert diep_dispositions["dataset_match_status"] == "explicit_no_bind"
    diep_dispositions_pdf_name = diep_dispositions["pdf_binding_candidates"][0]["pdf_field_name"]
    reviewed_diep_dispositions = review_xfa_mapping_proposal(
        {**proposal, "mappings": [diep_dispositions]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": diep_dispositions["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1",
            "value_type": "decimal",
            "binding_mode": "acroform_only",
            "pdf_field_name": diep_dispositions_pdf_name,
        }],
    )["xfa_field_mappings"][0]
    reviewed_diep_dispositions["description"] = diep_dispositions["description_candidate"]
    assert reviewed_diep_dispositions == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1"
    )
    ucc_after = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell7", "cellule7"))
    )
    expected_ucc_after_description = (
        "UCC after additions and dispositions (col. 2 plus col. 3 minus col. 5) (row 1)"
        if language == "en" else
        "FNACC après les acquisitions et les dispositions (col. 2 plus col. 3 moins col. 5) (rangée 1)"
    )
    assert ucc_after["description_candidate"] == expected_ucc_after_description
    assert ucc_after["description_method"] == "xfa_table_column_header_v1"
    assert ucc_after["value_type_candidate"] == "decimal"
    assert ucc_after["dataset_match_status"] == "unique_name_candidate"
    assert len(ucc_after["pdf_binding_candidates"]) == 1
    assert len(ucc_after["pdf_binding_candidates"][0]["widgets"]) == 1
    reviewed_ucc_after = review_xfa_mapping_proposal(
        {**proposal, "mappings": [ucc_after]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": ucc_after["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1",
            "value_type": "decimal",
            "binding_mode": "xfa_dataset",
        }],
    )["xfa_field_mappings"][0]
    reviewed_ucc_after["description"] = ucc_after["description_candidate"]
    assert reviewed_ucc_after == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1"
    )
    ucc_dieps = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell8", "cellule8"))
    )
    expected_ucc_dieps_description = (
        "UCC of DIEP (col. 4 minus col. 6) (row 1)" if language == "en" else
        "FNACC des BPCID (col. 4 moins col. 6) (rangée 1)"
    )
    assert ucc_dieps["description_candidate"] == expected_ucc_dieps_description
    assert ucc_dieps["description_method"] == "xfa_table_column_header_v1"
    assert ucc_dieps["value_type_candidate"] == "decimal"
    assert ucc_dieps["dataset_match_status"] == "unique_name_candidate"
    reviewed_ucc_dieps = review_xfa_mapping_proposal(
        {**proposal, "mappings": [ucc_dieps]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": ucc_dieps["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_ucc_of_dieps_row_1",
            "value_type": "decimal",
            "binding_mode": "xfa_dataset",
        }],
    )["xfa_field_mappings"][0]
    reviewed_ucc_dieps["description"] = ucc_dieps["description_candidate"]
    assert reviewed_ucc_dieps == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_ucc_of_dieps_row_1"
    )
    immediate_expensing = next(
        item for item in proposal["mappings"]
        if "AreaA_Frm_table1_row1.cell" in item["template_path"]
        and item["template_path"].endswith(("cell9", "cellule9"))
    )
    expected_immediate_description = (
        "Immediate expensing amount for DIEPs (row 1)" if language == "en" else
        "Passation en charges immédiate pour les BPCID (rangée 1)"
    )
    assert immediate_expensing["description_candidate"] == expected_immediate_description
    assert immediate_expensing["description_method"] == "xfa_table_column_header_v1"
    assert immediate_expensing["value_type_candidate"] == "decimal"
    assert immediate_expensing["dataset_match_status"] == "explicit_no_bind"
    immediate_pdf_name = immediate_expensing["pdf_binding_candidates"][0]["pdf_field_name"]
    reviewed_immediate = review_xfa_mapping_proposal(
        {**proposal, "mappings": [immediate_expensing]},
        "codex-source-evidence-review-2026-10-29",
        [{
            "template_path": immediate_expensing["template_path"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1",
            "value_type": "decimal",
            "binding_mode": "acroform_only",
            "pdf_field_name": immediate_pdf_name,
        }],
    )["xfa_field_mappings"][0]
    reviewed_immediate["description"] = immediate_expensing["description_candidate"]
    assert reviewed_immediate == next(
        mapping for mapping in reviewed
        if mapping.get("semantic_key") == "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1"
    )
    row2_expected = {
        1: (
            "capital_cost_allowance_area_a_class_number_row_2", "text", "xfa_dataset",
            "Class number (row 2)" if language == "en" else "Numéro de la catégorie (rangée 2)",
        ),
        2: (
            "capital_cost_allowance_area_a_ucc_start_of_year_row_2", "decimal", "acroform_only",
            "Undepreciated capital cost (UCC) at the start of the year (row 2)" if language == "en"
            else "Fraction non amortie du coût en capital (FNACC) au début de l'année (rangée 2)",
        ),
        3: (
            "capital_cost_allowance_area_a_cost_of_additions_row_2", "decimal", "acroform_only",
            "Cost of additions in the year (see Areas B and C below) (row 2)" if language == "en"
            else "Coût des acquisitions de l'année (consultez les sections B et C ci-dessous) (rangée 2)",
        ),
        4: (
            "capital_cost_allowance_area_a_dieps_cost_of_additions_row_2", "decimal", "xfa_dataset",
            "Cost of additions from column 3 that are DIEPs (property must be available for use before 2025) (row 2)" if language == "en"
            else "Coût des acquisitions de la colonne 3 qui sont des BPCID (les biens doivent être prêts à être mis en service avant 2025) (rangée 2)",
        ),
        5: (
            "capital_cost_allowance_area_a_proceeds_of_dispositions_row_2", "decimal", "acroform_only",
            "Proceeds of dispositions in the year (see Areas D and E below) (row 2)" if language == "en"
            else "Produit des dispositions de l'année (consultez les sections D et E ci-dessous) (rangée 2)",
        ),
        6: (
            "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2", "decimal", "acroform_only",
            "Proceeds of dispositions of DIEP (enter amount from col. 5 that relates to DIEP from col. 4) (row 2)" if language == "en"
            else "Produits de disposition de BPCID (inscrivez le montant de la col. 5 qui se rapporte aux BPCID de la col. 4) (rangée 2)",
        ),
        7: (
            "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2", "decimal", "xfa_dataset",
            "UCC after additions and dispositions (col. 2 plus col. 3 minus col. 5) (row 2)" if language == "en"
            else "FNACC après les acquisitions et les dispositions (col. 2 plus col. 3 moins col. 5) (rangée 2)",
        ),
        8: (
            "capital_cost_allowance_area_a_ucc_of_dieps_row_2", "decimal", "xfa_dataset",
            "UCC of DIEP (col. 4 minus col. 6) (row 2)" if language == "en"
            else "FNACC des BPCID (col. 4 moins col. 6) (rangée 2)",
        ),
        9: (
            "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2", "decimal", "acroform_only",
            "Immediate expensing amount for DIEPs (row 2)" if language == "en"
            else "Passation en charges immédiate pour les BPCID (rangée 2)",
        ),
    }
    pinned_by_key = {item["semantic_key"]: item for item in reviewed if item.get("semantic_key")}
    for column, (key, value_type, binding_mode, description) in row2_expected.items():
        candidate = next(
            item for item in proposal["mappings"]
            if "AreaA_Frm_table1_row2" in item["template_path"]
            and item["template_path"].endswith((f"cell{column}", f"cellule{column}"))
        )
        assert candidate["description_candidate"] == description
        assert candidate["value_type_candidate"] == value_type
        assert candidate["dataset_match_status"] == (
            "unique_name_candidate" if binding_mode == "xfa_dataset" else "explicit_no_bind"
        )
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        mapping = pinned_by_key[key]
        assert mapping["template_path"] == candidate["template_path"]
        assert mapping["value_type"] == value_type
        assert mapping["binding_mode"] == binding_mode
        assert mapping["description"] == description
        if binding_mode == "acroform_only":
            assert mapping["pdf_field_name"] == candidate["pdf_binding_candidates"][0]["pdf_field_name"]


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_a_row3_mapping_follows_candidate_evidence(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t776-row3-{language}.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    proposal = draft_xfa_mapping_proposal(database, intake["sha256"])
    pinned_by_path = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    key_suffix = {
        1: "class_number", 2: "ucc_start_of_year", 3: "cost_of_additions",
        4: "dieps_cost_of_additions", 5: "proceeds_of_dispositions",
        6: "dieps_proceeds_of_dispositions", 7: "ucc_after_additions_and_dispositions",
        8: "ucc_of_dieps", 9: "immediate_expensing_for_dieps",
    }
    xfa_columns = {1, 7, 8}
    if language == "fr":
        xfa_columns.add(4)
    for column in range(1, 10):
        candidate = next(
            item for item in proposal["mappings"]
            if "AreaA_Frm_table1_row3" in item["template_path"]
            and item["template_path"].endswith((f"cell{column}", f"cellule{column}"))
        )
        expected_status = "unique_name_candidate" if column in xfa_columns else "explicit_no_bind"
        assert candidate["dataset_match_status"] == expected_status
        assert candidate["value_type_candidate"] == ("text" if column == 1 else "decimal")
        assert candidate["description_method"] == "xfa_table_column_header_v1"
        assert f"row 3" in candidate["description_candidate"] if language == "en" else (
            "rangée 3" in candidate["description_candidate"]
        )
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        mapping = pinned_by_path[candidate["template_path"]]
        assert mapping["semantic_key"] == f"capital_cost_allowance_area_a_{key_suffix[column]}_row_3"
        assert mapping["description"] == candidate["description_candidate"]
        assert mapping["value_type"] == candidate["value_type_candidate"]
        expected_mode = "xfa_dataset" if column in xfa_columns else "acroform_only"
        assert mapping["binding_mode"] == expected_mode
        if expected_mode == "acroform_only":
            assert mapping["pdf_field_name"] == candidate["pdf_binding_candidates"][0]["pdf_field_name"]


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_a_row1_columns10_through13_map_bilingually(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads((ROOT / "data/sources/t1-inputs/t776/source.json").read_text())
    localized = source["languages"][language]
    manifest = json.loads((ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t776-columns10-13-{language}.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    proposal = draft_xfa_mapping_proposal(database, intake["sha256"])
    pinned = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    expected = {
        10: ("remaining_additions_after_immediate_expensing", "Cost of remaining additions after immediate expensing (col. 3 minus col. 9) (row 1)", "Coût des acquisitions restantes après la PCI (col. 3 moins col. 9) (rangée 1)"),
        11: ("remaining_additions_aiips_or_zevs_before_2025", "Cost of remaining additions from column 10 that are AIIPs or ZEVs acquired before 2025 (row 1)", "Coût des acquisitions restantes de la colonne 10 qui sont des BIIA ou des VZE acquis avant 2025 (rangée 1)"),
        12: ("remaining_additions_riips_or_zevs_after_2024", "Cost of remaining additions from column 10 that are RIIPs or ZEVs acquired after 2024 (row 1)", "Coût des acquisitions restantes de la colonne 10 qui sont des BIIR ou des VZE acquis après 2024 (rangée 1)"),
        13: ("ucc_after_immediate_expensing", "Remaining UCC after immediate expensing (col. 7 minus col. 9) (row 1)", "FNACC restante après la PCI (col. 7 moins col. 9) (rangée 1)"),
    }
    for column, (key_suffix, english, french) in expected.items():
        candidate = next(item for item in proposal["mappings"]
                         if ("AreaA_Frm_table2" in item["template_path"] or "AreaA_Frm_tabl2" in item["template_path"])
                         and "row1." in item["template_path"]
                         and item["template_path"].endswith((f"cell{column}", f"cellule{column}")))
        assert candidate["description_candidate"] == (english if language == "en" else french)
        assert candidate["description_method"] == "xfa_table_column_header_v1"
        assert candidate["value_type_candidate"] == "decimal"
        expected_dataset_path = (column == 12 or (language == "en" and column == 13))
        expected_xfa_binding = language == "fr" and column == 12
        assert candidate["dataset_match_status"] == (
            "unique_name_candidate" if expected_dataset_path else "explicit_no_bind"
        )
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        mapping = pinned[candidate["template_path"]]
        assert mapping["semantic_key"] == f"capital_cost_allowance_area_a_{key_suffix}_row_1"
        assert mapping["description"] == candidate["description_candidate"]
        assert mapping["value_type"] == "decimal"
        assert mapping["binding_mode"] == ("xfa_dataset" if expected_xfa_binding else "acroform_only")


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_a_row1_columns14_through16_preserve_source_text_and_bindings(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads((ROOT / "data/sources/t1-inputs/t776/source.json").read_text())
    localized = source["languages"][language]
    manifest = json.loads((ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t776-columns14-16-{language}.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    proposal = draft_xfa_mapping_proposal(database, intake["sha256"])
    pinned = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    expected = {
        14: (
            "proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions",
            "Proceeds of dispositions available to reduce additions of AIIPs, RIIPs, and ZEVs (col. 5 minus col. 10 plus col. 11 plus col. 12). If negative, enter (row 1)",
            "Produits de disposition disponibles pour réduire les acquisitions de BIIA, de BIIR et de VZE (col. 5 moins col. 10 plus col. 11 plus col. 12). Si le résultat est négatif, inscrivez « 0 ». (rangée 1)",
            'Proceeds of dispositions available to reduce additions of AIIPs, RIIPs, and ZEVs (col. 5 minus col. 10 plus col. 11 plus col. 12). If negative, enter "0" (row 1)',
        ),
        15: (
            "ucc_adjustment_for_aiips_zevs_before_2025",
            'UCC adjustment for current-year additions of AIIPs and ZEVs acquired before 2025 (col. 11 minus col. 14) multiplied by the relevant factor. If negative, enter "0" (row 1)',
            'FNACC rajustée pour les BIIA et les VZE acquis avant 2025 de l\'année courante (col. 11 moins col. 14) multiplié facteur de référence. Si le résultat est négatif, inscrivez « 0 ». (rangée 1)',
            'FNACC rajustée pour les BIIA et les VZE acquis avant 2025 de l\'année courante (col. 11 moins col. 14) multiplié par le facteur de référence. Si le résultat est négatif, inscrivez « 0 ». (rangée 1)',
        ),
        16: (
            "proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024",
            'Proceeds of dispositions available to reduce additions of RIIPs and ZEVs acquired after 2024 (col. 14 minus col. 11). If negative, enter "0" (row 1)',
            'Produits de disposition disponibles pour réduire les acquisitions de BIIR et de VZE acquis après 2024 (col. 14 moins col. 11). Si le résultat est négatif, inscrivez « 0 ». (rangée 1)',
            None,
        ),
    }
    for column, (key_suffix, english_candidate, french_candidate, reviewed_english) in expected.items():
        candidate = next(item for item in proposal["mappings"]
                         if ("AreaA_Frm_table2" in item["template_path"] or "AreaA_Frm_tabl2" in item["template_path"])
                         and "row1." in item["template_path"]
                         and item["template_path"].endswith((f"cell{column}", f"cellule{column}")))
        assert candidate["description_candidate"] == (english_candidate if language == "en" else french_candidate)
        assert candidate["description_method"] == "xfa_table_column_header_v1"
        assert candidate["value_type_candidate"] == "decimal"
        expected_xfa = language == "fr" and column == 15
        assert candidate["dataset_match_status"] == (
            "unique_name_candidate" if expected_xfa else "explicit_no_bind"
        )
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        mapping = pinned[candidate["template_path"]]
        assert mapping["semantic_key"] == f"capital_cost_allowance_area_a_{key_suffix}_row_1"
        expected_description = reviewed_english if language == "en" and column == 14 else (
            french_candidate.replace("multiplié facteur de référence", "multiplié par le facteur de référence")
            if language == "fr" and column == 15 else
            english_candidate if language == "en" else french_candidate
        )
        assert mapping["description"] == expected_description
        assert mapping["binding_mode"] == ("xfa_dataset" if expected_xfa else "acroform_only")
        if language == "en" and column == 14:
            assert any(span["text"].strip() == '"0"'
                       for span in candidate["aligned_above_page_text_candidates"])
        if language == "fr" and column == 15:
            assert any(span["text"].strip() == "par le"
                       for span in candidate["aligned_above_page_text_candidates"])


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_a_row1_columns17_through19_keep_formula_text_source_backed(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads((ROOT / "data/sources/t1-inputs/t776/source.json").read_text())
    localized = source["languages"][language]
    manifest = json.loads((ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t776-columns17-19-{language}.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    proposal = draft_xfa_mapping_proposal(database, intake["sha256"])
    pinned = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    key_suffixes = {
        17: "ucc_adjustment_for_riips_zevs_after_2024",
        18: "half_year_rule_adjustment",
        19: "base_amount_for_cca",
    }
    for column, key_suffix in key_suffixes.items():
        candidate = next(item for item in proposal["mappings"]
                         if "AreaA_Frm_table" in item["template_path"]
                         and "row1." in item["template_path"]
                         and item["template_path"].endswith((f"cell{column}", f"cellule{column}")))
        assert candidate["description_method"] == "xfa_table_column_header_v1"
        assert candidate["value_type_candidate"] == "decimal"
        assert candidate["dataset_match_status"] == "explicit_no_bind"
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        mapping = pinned[candidate["template_path"]]
        assert mapping["semantic_key"] == f"capital_cost_allowance_area_a_{key_suffix}_row_1"
        assert mapping["value_type"] == "decimal"
        assert mapping["binding_mode"] == "acroform_only"
        if column == 17:
            if language == "en":
                assert candidate["description_candidate"].startswith(
                    "UCC adjustment for current-year additions of RIIPs and ZEVs"
                )
                assert mapping["description"] == candidate["description_candidate"]
            else:
                assert any(span["text"].strip() == "moins"
                           for span in candidate["aligned_above_page_text_candidates"])
                assert "col. 12 moins col. 16) multiplié par le facteur" in mapping["description"]
        elif column == 18:
            if language == "en":
                assert "col. 11 col. 12" in candidate["description_candidate"]
                assert "col. 11 minus col. 12 minus col. 5" in mapping["description"]
            else:
                assert "col. 10 col. 11 moins col. 12 moins Si" in candidate["description_candidate"]
                assert all(any(span["text"].strip() == expected
                               for span in candidate["aligned_above_page_text_candidates"])
                           for expected in ("moins", "col. 5)."))
                assert "col. 10 moins col. 11 moins col. 12 moins col. 5)." in mapping["description"]
        else:
            assert mapping["description"] == candidate["description_candidate"]


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_a_row1_columns20_through24_use_header_types_and_exact_bindings(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads((ROOT / "data/sources/t1-inputs/t776/source.json").read_text())
    localized = source["languages"][language]
    manifest = json.loads((ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t776-columns20-24-{language}.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    proposal = draft_xfa_mapping_proposal(database, intake["sha256"])
    pinned = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    expected = {
        20: ("cca_rate", "CCA rate % (row 1)", "Taux de DPA % (rangée 1)", "percentage"),
        21: ("available_cca_for_year", "Available CCA for the year (col. 19 multiplied by col. 20, or a lower amount, plus col. 9) (row 1)", "DPA disponible pour l'année (col. 19 multipliée par col. 20, ou un montant moins élevé, plus col. 9) (rangée 1)", "decimal"),
        22: ("non_compliant_cca_amount", "Non-compliant amount of CCA (see Chart B below) (row 1)", "Montant non conforme de la DPA (consultez le tableau B ci-dessous) (rangée 1)", "decimal"),
        23: ("cca_claim_for_year", "CCA claim for the year (col. 21 minus col. 22) (row 1)", "DPA demandée pour l'année (col. 21 moins col. 22) (rangée 1)", "decimal"),
        24: ("ucc_end_of_year", "UCC at the end of the year (col. 7 minus col. 23) (row 1)", "FNACC à la fin de l'année (col. 7 moins col. 23) (rangée 1)", "decimal"),
    }
    for column, (key_suffix, english, french, value_type) in expected.items():
        candidate = next(item for item in proposal["mappings"]
                         if "AreaA_Frm_table3" in item["template_path"]
                         and "row1." in item["template_path"]
                         and item["template_path"].endswith((f"cell{column}", f"cellule{column}")))
        assert candidate["description_candidate"] == (english if language == "en" else french)
        assert candidate["description_method"] == "xfa_table_column_header_v1"
        assert candidate["value_type_candidate"] == value_type
        if column == 20:
            assert candidate["value_type_method"] == "xfa_table_column_header_percentage_cue"
        expected_xfa = language == "fr" and column == 23
        assert candidate["dataset_match_status"] == (
            "unique_name_candidate" if expected_xfa else "explicit_no_bind"
        )
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        mapping = pinned[candidate["template_path"]]
        assert mapping["semantic_key"] == f"capital_cost_allowance_area_a_{key_suffix}_row_1"
        assert mapping["description"] == candidate["description_candidate"]
        assert mapping["value_type"] == value_type
        assert mapping["binding_mode"] == ("xfa_dataset" if expected_xfa else "acroform_only")


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize("row_number", [2, 3, 4, 5, 6])
def test_t776_area_a_repeated_rows_retain_reviewed_labels_and_bindings(
    tmp_path: Path, language: str, suffix: str, row_number: int,
) -> None:
    source = json.loads((ROOT / "data/sources/t1-inputs/t776/source.json").read_text())
    localized = source["languages"][language]
    manifest = json.loads((ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json").read_text())
    database = tmp_path / f"t776-row2-columns10-24-{language}.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    proposal = draft_xfa_mapping_proposal(database, intake["sha256"])
    pinned = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    by_key = {item["semantic_key"]: item for item in manifest["xfa_field_mappings"]
              if item.get("semantic_key")}
    fields = {
        1: "class_number",
        2: "ucc_start_of_year",
        3: "cost_of_additions",
        4: "dieps_cost_of_additions",
        5: "proceeds_of_dispositions",
        6: "dieps_proceeds_of_dispositions",
        7: "ucc_after_additions_and_dispositions",
        8: "ucc_of_dieps",
        9: "immediate_expensing_for_dieps",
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
    for column, suffix_key in fields.items():
        if column < 10 and row_number not in {4, 5}:
            continue
        candidate = next(item for item in proposal["mappings"]
                         if f"row{row_number}." in item["template_path"]
                         and item["template_path"].endswith((f"cell{column}", f"cellule{column}")))
        row_key = f"capital_cost_allowance_area_a_{suffix_key}_row_{row_number}"
        row1_key = f"capital_cost_allowance_area_a_{suffix_key}_row_1"
        mapping = pinned[candidate["template_path"]]
        row1_mapping = by_key[row1_key]
        row_suffix = f"(row {row_number})" if language == "en" else f"(rangée {row_number})"
        row1_suffix = "(row 1)" if language == "en" else "(rangée 1)"
        expected_description = row1_mapping["description"].replace(row1_suffix, row_suffix)
        expected_type = "text" if column == 1 else (
            "percentage" if column == 20 else "decimal"
        )
        expected_dataset = candidate["dataset_match_status"] == "unique_name_candidate"
        expected_xfa = expected_dataset and not (language == "en" and column in {12, 13})
        assert candidate["description_method"] == "xfa_table_column_header_v1"
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["dataset_match_status"] == (
            "unique_name_candidate" if expected_dataset else "explicit_no_bind"
        )
        assert mapping["semantic_key"] == row_key
        assert mapping["description"] == expected_description
        assert mapping["value_type"] == expected_type
        assert mapping["binding_mode"] == ("xfa_dataset" if expected_xfa else "acroform_only")
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        if (language == "en" and column in {12, 13}
                and candidate["dataset_match_status"] == "unique_name_candidate"):
            assert mapping["pdf_field_name"] == candidate["pdf_binding_candidates"][0]["pdf_field_name"]
        if language == "en" and column == 14:
            assert any(('"0"' in span["text"] if row_number == 6
                        else span["text"].strip() == '"0"')
                       for span in candidate["aligned_above_page_text_candidates"])
        if language == "fr" and column == 15 and row_number < 6:
            assert any(span["text"].strip() == "par le"
                       for span in candidate["aligned_above_page_text_candidates"])
        if language == "fr" and column == 17 and row_number < 6:
            assert any(span["text"].strip() == "moins"
                       for span in candidate["aligned_above_page_text_candidates"])
        if column == 18:
            assert any(span["text"].strip() in {"minus", "moins"}
                       for span in candidate["aligned_above_page_text_candidates"])


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_b_to_e_property_tables_roundtrip_bilingually(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t776-areas-bc-{language}.sqlite"
    intake = ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T776", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
    }
    tables = (
        ("b", "equipment", "additions", ("class_number", "property_details",
                                             "total_cost", "personal_portion", "rental_portion")),
        ("c", "building", "additions", ("class_number", "property_details",
                                             "total_cost", "personal_portion", "rental_portion")),
        ("d", "equipment", "dispositions", ("class_number", "property_details",
                                                 "proceeds_of_disposition", "personal_portion", "rental_portion")),
        ("e", "building", "dispositions", ("class_number", "property_details",
                                                 "proceeds_of_disposition", "personal_portion", "rental_portion")),
    )
    expected = {
        f"capital_cost_allowance_area_{area}_{category}_{operation}_{column}_row_{row}":
        ("text" if index < 2 else "decimal")
        for area, category, operation, columns in tables
        for row in range(1, 4)
        for index, column in enumerate(columns)
    }
    assert len(expected) == 60
    assert set(expected).issubset(fields)
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    identifiers = {}
    for semantic_key, value_type in expected.items():
        field = fields[semantic_key]
        assert field["value_type"] == value_type
        assert field["description"]
        assert len(field["widgets"]) == 1
        assert field["widgets"][0]["canonical_coordinate_space"]
        assert field["binding_status"] in {"candidate", "candidate_acroform_only"}
        identifiers[field["field_id"]] = value_type

    blank = read_form(pdf, database, "T776", manifest["edition"], language,
                      list(identifiers))
    assert {field["field_id"]: field["value_status"] for field in blank["fields"]} == {
        field_id: "blank" for field_id in identifiers
    }
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    values = {}
    for index, (field_id, value_type) in enumerate(sorted(identifiers.items()), start=1):
        values[field_id] = (
            f"{index}.25" if value_type == "decimal"
            else f"Class {index}" if index % 5 == 1
            else f"Rental asset details {index}"
        )
    output = tmp_path / f"t776-areas-bc-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "T776", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    reread = read_form(output, database, "T776", manifest["edition"], language,
                       list(values))
    assert {field["field_id"]: field["value"] for field in reread["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in reread["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_chart_a_short_term_rental_table_roundtrips_bilingually(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t776-chart-a-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T776", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("t776_short_term_rental_chart_a_")
    }
    types = {
        "rental_property_address": "text",
        "rental_property_unit_number": "text",
        "related_line_9365_amount": "decimal",
        "non_compliant_short_term_rental_days": "integer",
        "short_term_rental_days": "integer",
        "non_compliant_amount": "decimal",
    }
    expected = {
        f"t776_short_term_rental_chart_a_{column}_row_{row}": value_type
        for row in range(1, 10) for column, value_type in types.items()
    }
    assert len(expected) == 54
    assert set(fields) == set(expected)
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    field_ids = {}
    for key, value_type in expected.items():
        field = fields[key]
        assert field["value_type"] == value_type
        assert field["description"]
        assert len(field["widgets"]) == 1
        assert field["widgets"][0]["canonical_coordinate_space"]
        field_ids[field["field_id"]] = value_type
    blank = read_form(
        pdf, database, "T776", manifest["edition"], language, list(field_ids)
    )
    assert {row["field_id"] for row in blank["fields"]} == set(field_ids)
    assert all(row["evidence"][0]["bbox"] for row in blank["fields"])
    values = {
        field_id: (
            str(index) if value_type == "integer"
            else f"{index}.25" if value_type == "decimal"
            else f"{index} Example Rental Unit"
        )
        for index, (field_id, value_type) in enumerate(sorted(field_ids.items()), start=1)
    }
    output = tmp_path / f"t776-chart-a-{language}-filled.pdf"
    result = fill_form(pdf, values, output, database, "T776", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    assert {field["field_id"]: field["value"] for field in read_form(
        output, database, "T776", manifest["edition"], language, list(values)
    )["fields"]} == values
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_chart_b_cca_short_term_rental_table_roundtrips_bilingually(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t776-chart-b-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T776", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith(
            "t776_capital_cost_allowance_chart_b_"
        )
    }
    columns = {
        "class_number": "text",
        "rental_property_address": "text",
        "rental_property_unit_number": "text",
        "related_available_cca_amount": "decimal",
        "non_compliant_short_term_rental_days": "integer",
        "short_term_rental_days": "integer",
        "non_compliant_amount": "decimal",
    }
    expected = {
        f"t776_capital_cost_allowance_chart_b_{column}_row_{row}": value_type
        for row in range(1, 10) for column, value_type in columns.items()
    }
    assert len(expected) == 63
    assert set(fields) == set(expected)
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    field_ids = {}
    for key, value_type in expected.items():
        field = fields[key]
        assert field["value_type"] == value_type
        assert field["description"]
        assert len(field["widgets"]) == 1
        assert field["widgets"][0]["canonical_coordinate_space"]
        field_ids[field["field_id"]] = value_type
    blank = read_form(pdf, database, "T776", manifest["edition"], language, list(field_ids))
    assert {field["field_id"] for field in blank["fields"]} == set(field_ids)
    values = {
        field_id: (
            f"Class {index}" if value_type == "text" and index % 3 == 1
            else f"{index} Rental Unit" if value_type == "text"
            else str(index) if value_type == "integer"
            else f"{index}.25"
        )
        for index, (field_id, value_type) in enumerate(sorted(field_ids.items()), start=1)
    }
    output = tmp_path / f"t776-chart-b-{language}-filled.pdf"
    result = fill_form(pdf, values, output, database, "T776", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    assert {field["field_id"]: field["value"] for field in read_form(
        output, database, "T776", manifest["edition"], language, list(values)
    )["fields"]} == values
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_area_g_allocations_roundtrip_and_review_exact_ambiguous_bindings(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t776-area-g-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T776", language, manifest["edition"])
    fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and (field["printed_identifier"].startswith("area_g_agreement_allocation_")
             or field["printed_identifier"].startswith("area_g_total_percentage_")
             or field["printed_identifier"].startswith("area_g_allocated_immediate_")
             or field["printed_identifier"] == "area_g_associated_with_eligible_person_or_partnership")
    }
    expected = {
        f"area_g_agreement_allocation_{column}_row_{row}": value_type
        for row in range(1, 9)
        for column, value_type in (
            ("eligible_person_or_partnership_name", "text"),
            ("identification_number", "text"),
            ("allocated_percentage", "percentage"),
        )
    }
    expected.update({
        "area_g_total_percentage_assigned": "percentage",
        "area_g_allocated_immediate_expensing_limit_amount": "decimal",
        "area_g_associated_with_eligible_person_or_partnership": "boolean",
    })
    assert len(expected) == 27
    assert set(fields) == set(expected)
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    field_ids = {}
    for key, value_type in expected.items():
        field = fields[key]
        assert field["value_type"] == value_type
        assert field["description"]
        widget_count = 2 if value_type == "boolean" else 1
        assert len(field["widgets"]) == widget_count
        assert all(widget["canonical_coordinate_space"] for widget in field["widgets"])
        field_ids[field["field_id"]] = value_type
    blank = read_form(pdf, database, "T776", manifest["edition"], language, list(field_ids))
    assert {field["field_id"] for field in blank["fields"]} == set(field_ids)
    values = {
        field_id: (
            f"Eligible partnership {index}" if value_type == "text"
            else True if value_type == "boolean"
            else f"{index}.25"
        )
        for index, (field_id, value_type) in enumerate(sorted(field_ids.items()), start=1)
    }
    output = tmp_path / f"t776-area-g-{language}-filled.pdf"
    result = fill_form(pdf, values, output, database, "T776", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    assert {field["field_id"]: field["value"] for field in read_form(
        output, database, "T776", manifest["edition"], language, list(values)
    )["fields"]} == values

    boolean_id = next(field_id for field_id, value_type in field_ids.items()
                      if value_type == "boolean")
    false_output = tmp_path / f"t776-area-g-{language}-no-filled.pdf"
    false_result = fill_form(
        pdf, {boolean_id: False}, false_output, database, "T776", manifest["edition"], language
    )
    assert false_result["readback"] == {boolean_id: False}
    assert read_form(
        false_output, database, "T776", manifest["edition"], language, [boolean_id]
    )["fields"][0]["value"] is False

    proposal = draft_xfa_mapping_proposal(database, localized["pdf_sha256"])
    exact_path = next(
        path for path in ("cell2", "cellule2")
        if any(item["template_path"].endswith(f"AreaG_Frm_table_row1.{path}")
               for item in proposal["mappings"])
    )
    candidate = next(
        item for item in proposal["mappings"]
        if item["template_path"].endswith(f"AreaG_Frm_table_row1.{exact_path}")
    )
    assert candidate["dataset_match_status"] == "ambiguous_name_candidates"
    pdf_name = candidate["pdf_binding_candidates"][0]["pdf_field_name"]
    decisions = [{
        "template_path": item["template_path"],
        "decision": "approve" if item is candidate else "exclude",
        **({
            "identifier_kind": "field_key",
            "semantic_key": "area_g_review_exact_ambiguous_binding",
            "value_type": "text",
            "binding_mode": "acroform_only",
            "pdf_field_name": pdf_name,
        } if item is candidate else {
            "rationale": "Outside the single exact ambiguous-name binding review.",
        }),
    } for item in proposal["mappings"]]
    reviewed = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-29", decisions
    )
    assert len(reviewed["xfa_field_mappings"]) == 1
    assert reviewed["xfa_field_mappings"][0]["pdf_field_name"] == pdf_name

    radio_candidate = next(
        item for item in proposal["mappings"]
        if item["template_path"].endswith("AreaG_Frm_Ln1_rdb")
    )
    assert radio_candidate["control_type"] == "exclusiveGroup"
    assert len(radio_candidate["pdf_binding_candidates"][0]["widgets"]) == 2
    radio_decisions = [{
        "template_path": item["template_path"],
        "decision": "approve" if item is radio_candidate else "exclude",
        **({
            "identifier_kind": "field_key",
            "semantic_key": "area_g_review_association_boolean_group",
            "value_type": "boolean",
            "binding_mode": "xfa_dataset",
        } if item is radio_candidate else {
            "rationale": "Outside the two-widget Area G Boolean-group review.",
        }),
    } for item in proposal["mappings"]]
    radio_review = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-29", radio_decisions
    )
    assert len(radio_review["xfa_field_mappings"]) == 1
    assert radio_review["xfa_field_mappings"][0]["control_type"] == "exclusiveGroup"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_header_ownership_and_property_fields_roundtrip_through_mapped_catalog(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / f"t776-identity-{language}.sqlite"
    result = ingest_pdf(pdf, manifest, database)
    assert result["sha256"] == localized["pdf_sha256"]

    contract = describe_form(database, "T776", language, manifest["edition"])
    identity_fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
    }
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    assert set(identity_fields) == {
        "taxpayer_name", "taxpayer_sin", "taxpayer_address", "taxpayer_city",
        "taxpayer_province_or_territory", "taxpayer_postal_code",
        "fiscal_period_start_date", "fiscal_period_end_year",
        "fiscal_period_end_month_day", "industry_code",
        "rental_operation_final_year",
        "tax_shelter_identification_number",
        "partnership_percentage", "partnership_business_number",
        "tax_preparer_name", "tax_preparer_business_number",
        "tax_preparer_address", "tax_preparer_city",
        "tax_preparer_province_or_territory", "tax_preparer_postal_code",
        *{
            f"co_owner_{owner}_{part}"
            for owner in range(1, 4)
            for part in ("name_address", "net_income_share", "ownership_percentage")
        },
        *{
            f"rental_property_{row}_{part}"
            for row in range(1, 4)
            for part in ("address", "unit_count")
        },
        *{
            f"rental_property_{row}_gross_rents_{part}"
            for row in range(1, 4)
            for part in ("short_term_rentals", "all_units")
        },
        "capital_cost_allowance_area_a_amount_ii",
        "capital_cost_allowance_area_a_class_number_row_1",
        "capital_cost_allowance_area_a_ucc_start_of_year_row_1",
        "capital_cost_allowance_area_a_cost_of_additions_row_1",
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_1",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_1",
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1",
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1",
        "capital_cost_allowance_area_a_ucc_of_dieps_row_1",
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1",
        "capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_1",
        "capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_1",
        "capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_1",
        "capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_1",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_1",
        "capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_1",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_1",
        "capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_1",
        "capital_cost_allowance_area_a_half_year_rule_adjustment_row_1",
        "capital_cost_allowance_area_a_base_amount_for_cca_row_1",
        "capital_cost_allowance_area_a_cca_rate_row_1",
        "capital_cost_allowance_area_a_available_cca_for_year_row_1",
        "capital_cost_allowance_area_a_non_compliant_cca_amount_row_1",
        "capital_cost_allowance_area_a_cca_claim_for_year_row_1",
        "capital_cost_allowance_area_a_ucc_end_of_year_row_1",
        "capital_cost_allowance_area_a_class_number_row_2",
        "capital_cost_allowance_area_a_ucc_start_of_year_row_2",
        "capital_cost_allowance_area_a_cost_of_additions_row_2",
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_2",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_2",
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2",
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2",
        "capital_cost_allowance_area_a_ucc_of_dieps_row_2",
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2",
        "capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_2",
        "capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_2",
        "capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_2",
        "capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_2",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_2",
        "capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_2",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_2",
        "capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_2",
        "capital_cost_allowance_area_a_half_year_rule_adjustment_row_2",
        "capital_cost_allowance_area_a_base_amount_for_cca_row_2",
        "capital_cost_allowance_area_a_cca_rate_row_2",
        "capital_cost_allowance_area_a_available_cca_for_year_row_2",
        "capital_cost_allowance_area_a_non_compliant_cca_amount_row_2",
        "capital_cost_allowance_area_a_cca_claim_for_year_row_2",
        "capital_cost_allowance_area_a_ucc_end_of_year_row_2",
        "capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_3",
        "capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_3",
        "capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_3",
        "capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_3",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_3",
        "capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_3",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_3",
        "capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_3",
        "capital_cost_allowance_area_a_half_year_rule_adjustment_row_3",
        "capital_cost_allowance_area_a_base_amount_for_cca_row_3",
        "capital_cost_allowance_area_a_cca_rate_row_3",
        "capital_cost_allowance_area_a_available_cca_for_year_row_3",
        "capital_cost_allowance_area_a_non_compliant_cca_amount_row_3",
        "capital_cost_allowance_area_a_cca_claim_for_year_row_3",
        "capital_cost_allowance_area_a_ucc_end_of_year_row_3",
        "capital_cost_allowance_area_a_class_number_row_3",
        "capital_cost_allowance_area_a_ucc_start_of_year_row_3",
        "capital_cost_allowance_area_a_cost_of_additions_row_3",
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_3",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_3",
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_3",
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_3",
        "capital_cost_allowance_area_a_ucc_of_dieps_row_3",
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_3",
        *{
            f"capital_cost_allowance_area_a_{suffix}_row_{row}"
            for row in (4, 5, 6)
            for suffix in (
                "class_number", "ucc_start_of_year", "cost_of_additions",
                "dieps_cost_of_additions", "proceeds_of_dispositions",
                "dieps_proceeds_of_dispositions", "ucc_after_additions_and_dispositions",
                "ucc_of_dieps", "immediate_expensing_for_dieps",
                "remaining_additions_after_immediate_expensing",
                "remaining_additions_aiips_or_zevs_before_2025",
                "remaining_additions_riips_or_zevs_after_2024",
                "ucc_after_immediate_expensing",
                "proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions",
                "ucc_adjustment_for_aiips_zevs_before_2025",
                "proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024",
                "ucc_adjustment_for_riips_zevs_after_2024", "half_year_rule_adjustment",
                "base_amount_for_cca", "cca_rate", "available_cca_for_year",
                "non_compliant_cca_amount", "cca_claim_for_year", "ucc_end_of_year",
            )
        },
        *{
            f"t776_short_term_rental_chart_a_{suffix}_row_{row}"
            for row in range(1, 10)
            for suffix in (
                "rental_property_address", "rental_property_unit_number",
                "related_line_9365_amount", "non_compliant_short_term_rental_days",
                "short_term_rental_days", "non_compliant_amount",
            )
        },
        *{
            f"capital_cost_allowance_area_{area}_{category}_{operation}_{suffix}_row_{row}"
            for area, category, operation, columns in (
                ("b", "equipment", "additions", (
                    "class_number", "property_details", "total_cost",
                    "personal_portion", "rental_portion",
                )),
                ("c", "building", "additions", (
                    "class_number", "property_details", "total_cost",
                    "personal_portion", "rental_portion",
                )),
                ("d", "equipment", "dispositions", (
                    "class_number", "property_details", "proceeds_of_disposition",
                    "personal_portion", "rental_portion",
                )),
                ("e", "building", "dispositions", (
                    "class_number", "property_details", "proceeds_of_disposition",
                    "personal_portion", "rental_portion",
                )),
            )
            for row in range(1, 4)
            for suffix in columns
        },
        *{
            f"t776_capital_cost_allowance_chart_b_{suffix}_row_{row}"
            for row in range(1, 10)
            for suffix in (
                "class_number", "rental_property_address", "rental_property_unit_number",
                "related_available_cca_amount", "non_compliant_short_term_rental_days",
                "short_term_rental_days", "non_compliant_amount",
            )
        },
        "area_g_total_percentage_assigned",
        "area_g_allocated_immediate_expensing_limit_amount",
        "area_g_associated_with_eligible_person_or_partnership",
        *{
            f"area_g_agreement_allocation_{suffix}_row_{row}"
            for row in range(1, 9)
            for suffix in (
                "eligible_person_or_partnership_name", "identification_number",
                "allocated_percentage",
            )
        },
    }
    final_year = identity_fields["rental_operation_final_year"]
    assert final_year["value_type"] == "boolean"
    assert final_year["description"] == (
        "Was this the final year of your rental operation?" if language == "en"
        else "Était-ce votre dernière année d'activité?"
    )
    assert len(final_year["widgets"]) == 2
    assert all(widget["canonical_coordinate_space"] for widget in final_year["widgets"])
    assert all(field["description"] and field["widgets"][0]["canonical_coordinate_space"]
               for field in identity_fields.values())
    assert all(field["binding_status"] in {
        "candidate", "candidate_acroform_only", "candidate_read_only_calculated",
    }
               for field in identity_fields.values())
    month_day = identity_fields["fiscal_period_end_month_day"]
    industry_code = identity_fields["industry_code"]
    assert month_day["value_type"] == "month_day"
    assert industry_code["value_type"] == "identifier"
    assert month_day["binding_status"] == industry_code["binding_status"] == "candidate_read_only_calculated"
    assert month_day["description"] == (
        "Fiscal period end month and day." if language == "en"
        else "Mois et jour de fin de l’exercice."
    )
    assert industry_code["description"] == (
        "Industry code." if language == "en" else "Code d'activité économique."
    )
    for row in range(1, 4):
        short_label = (
            f"Gross rents for short-term rentals. Row {row}." if language == "en" else
            f"Loyers bruts pour les locations à court terme. Rangée {row}."
        )
        all_units_label = (
            f"Gross rents for all units. Row {row}." if language == "en" else
            f"Loyers bruts pour tous les logements. Rangée {row}."
        )
        for key, expected_label in [
            (f"rental_property_{row}_gross_rents_short_term_rentals", short_label),
            (f"rental_property_{row}_gross_rents_all_units", all_units_label),
        ]:
            assert identity_fields[key]["description"] == expected_label
            assert identity_fields[key]["value_type"] == "decimal"
            assert len(identity_fields[key]["widgets"]) == 1
    cca_label = (
        "Amount ii. Total capital cost allowance claim for the year. Total of column 23. "
        "Enter on line 9936 of Part 4 amount ii minus any personal part and any capital "
        "cost allowance for business-use-of-home expenses."
        if language == "en" else
        "Montant ii. Total de la déduction pour amortissement pour l'année. Total de la "
        "colonne 23. Inscrivez à la ligne 9936 de la partie 4 le montant ii moins toute "
        "partie personnelle et toute déduction pour amortissement pour les frais "
        "d'utilisation de la résidence aux fins de l'entreprise."
    )
    cca_field = identity_fields["capital_cost_allowance_area_a_amount_ii"]
    assert cca_field["description"] == cca_label
    assert cca_field["value_type"] == "decimal"
    assert len(cca_field["widgets"]) == 1
    class_number = identity_fields["capital_cost_allowance_area_a_class_number_row_1"]
    assert class_number["description"] == (
        "Class number (row 1)" if language == "en"
        else "Numéro de la catégorie (rangée 1)"
    )
    assert class_number["value_type"] == "text"
    assert class_number["widgets"][0]["canonical_coordinate_space"]
    opening_ucc = identity_fields["capital_cost_allowance_area_a_ucc_start_of_year_row_1"]
    assert opening_ucc["description"] == (
        "Undepreciated capital cost (UCC) at the start of the year (row 1)"
        if language == "en" else
        "Fraction non amortie du coût en capital (FNACC) au début de l'année (rangée 1)"
    )
    assert opening_ucc["value_type"] == "decimal"
    assert opening_ucc["binding_status"] == "candidate_acroform_only"
    assert len(opening_ucc["widgets"]) == 1
    additions = identity_fields["capital_cost_allowance_area_a_cost_of_additions_row_1"]
    assert additions["description"] == (
        "Cost of additions in the year (see Areas B and C below) (row 1)"
        if language == "en" else
        "Coût des acquisitions de l'année (consultez les sections B et C ci-dessous) (rangée 1)"
    )
    assert additions["value_type"] == "decimal"
    assert additions["binding_status"] == "candidate_acroform_only"
    assert len(additions["widgets"]) == 1
    assert additions["widgets"][0]["canonical_coordinate_space"]
    dieps = identity_fields["capital_cost_allowance_area_a_dieps_cost_of_additions_row_1"]
    assert dieps["description"] == (
        "Cost of additions from column 3 that are DIEPs (property must be available for use before 2025) (row 1)"
        if language == "en" else
        "Coût des acquisitions de la colonne 3 qui sont des BPCID (les biens doivent être prêts à être mis en service avant 2025) (rangée 1)"
    )
    assert dieps["value_type"] == "decimal"
    assert dieps["binding_status"] == "candidate"
    assert len(dieps["widgets"]) == 1
    assert dieps["widgets"][0]["canonical_coordinate_space"]
    dispositions = identity_fields["capital_cost_allowance_area_a_proceeds_of_dispositions_row_1"]
    assert dispositions["description"] == (
        "Proceeds of dispositions in the year (see Areas D and E below) (row 1)"
        if language == "en" else
        "Produit des dispositions de l'année (consultez les sections D et E ci-dessous) (rangée 1)"
    )
    assert dispositions["value_type"] == "decimal"
    assert dispositions["binding_status"] == "candidate_acroform_only"
    assert len(dispositions["widgets"]) == 1
    diep_dispositions = identity_fields["capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1"]
    assert diep_dispositions["description"] == (
        "Proceeds of dispositions of DIEP (enter amount from col. 5 that relates to DIEP from col. 4) (row 1)"
        if language == "en" else
        "Produits de disposition de BPCID (inscrivez le montant de la col. 5 qui se rapporte aux BPCID de la col. 4) (rangée 1)"
    )
    assert diep_dispositions["value_type"] == "decimal"
    assert diep_dispositions["binding_status"] == "candidate_acroform_only"
    assert len(diep_dispositions["widgets"]) == 1
    ucc_after = identity_fields["capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1"]
    assert ucc_after["description"] == (
        "UCC after additions and dispositions (col. 2 plus col. 3 minus col. 5) (row 1)"
        if language == "en" else
        "FNACC après les acquisitions et les dispositions (col. 2 plus col. 3 moins col. 5) (rangée 1)"
    )
    assert ucc_after["value_type"] == "decimal"
    assert ucc_after["binding_status"] == "candidate"
    assert len(ucc_after["widgets"]) == 1
    ucc_dieps = identity_fields["capital_cost_allowance_area_a_ucc_of_dieps_row_1"]
    assert ucc_dieps["description"] == (
        "UCC of DIEP (col. 4 minus col. 6) (row 1)" if language == "en" else
        "FNACC des BPCID (col. 4 moins col. 6) (rangée 1)"
    )
    assert ucc_dieps["value_type"] == "decimal"
    assert ucc_dieps["binding_status"] == "candidate"
    assert len(ucc_dieps["widgets"]) == 1
    immediate_expensing = identity_fields["capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1"]
    assert immediate_expensing["description"] == (
        "Immediate expensing amount for DIEPs (row 1)" if language == "en" else
        "Passation en charges immédiate pour les BPCID (rangée 1)"
    )
    assert immediate_expensing["value_type"] == "decimal"
    assert immediate_expensing["binding_status"] == "candidate_acroform_only"
    assert len(immediate_expensing["widgets"]) == 1
    row2_descriptions = {
        "capital_cost_allowance_area_a_class_number_row_2": (
            "Class number (row 2)" if language == "en" else "Numéro de la catégorie (rangée 2)"),
        "capital_cost_allowance_area_a_ucc_start_of_year_row_2": (
            "Undepreciated capital cost (UCC) at the start of the year (row 2)" if language == "en"
            else "Fraction non amortie du coût en capital (FNACC) au début de l'année (rangée 2)"),
        "capital_cost_allowance_area_a_cost_of_additions_row_2": (
            "Cost of additions in the year (see Areas B and C below) (row 2)" if language == "en"
            else "Coût des acquisitions de l'année (consultez les sections B et C ci-dessous) (rangée 2)"),
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_2": (
            "Cost of additions from column 3 that are DIEPs (property must be available for use before 2025) (row 2)" if language == "en"
            else "Coût des acquisitions de la colonne 3 qui sont des BPCID (les biens doivent être prêts à être mis en service avant 2025) (rangée 2)"),
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_2": (
            "Proceeds of dispositions in the year (see Areas D and E below) (row 2)" if language == "en"
            else "Produit des dispositions de l'année (consultez les sections D et E ci-dessous) (rangée 2)"),
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2": (
            "Proceeds of dispositions of DIEP (enter amount from col. 5 that relates to DIEP from col. 4) (row 2)" if language == "en"
            else "Produits de disposition de BPCID (inscrivez le montant de la col. 5 qui se rapporte aux BPCID de la col. 4) (rangée 2)"),
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2": (
            "UCC after additions and dispositions (col. 2 plus col. 3 minus col. 5) (row 2)" if language == "en"
            else "FNACC après les acquisitions et les dispositions (col. 2 plus col. 3 moins col. 5) (rangée 2)"),
        "capital_cost_allowance_area_a_ucc_of_dieps_row_2": (
            "UCC of DIEP (col. 4 minus col. 6) (row 2)" if language == "en"
            else "FNACC des BPCID (col. 4 moins col. 6) (rangée 2)"),
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2": (
            "Immediate expensing amount for DIEPs (row 2)" if language == "en"
            else "Passation en charges immédiate pour les BPCID (rangée 2)"),
    }
    for key, description in row2_descriptions.items():
        field = identity_fields[key]
        assert field["description"] == description
        assert field["value_type"] == ("text" if "class_number" in key else "decimal")
        assert len(field["widgets"]) == 1
    row3_descriptions = {
        key.replace("_row_2", "_row_3"): description.replace("(row 2)", "(row 3)")
        .replace("(rangée 2)", "(rangée 3)")
        for key, description in row2_descriptions.items()
    }
    for key, description in row3_descriptions.items():
        field = identity_fields[key]
        assert field["description"] == description
        assert field["value_type"] == ("text" if "class_number" in key else "decimal")
        acroform_keys = {
            "capital_cost_allowance_area_a_ucc_start_of_year_row_3",
            "capital_cost_allowance_area_a_cost_of_additions_row_3",
            "capital_cost_allowance_area_a_proceeds_of_dispositions_row_3",
            "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_3",
            "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_3",
        }
        if language == "en":
            acroform_keys.add("capital_cost_allowance_area_a_dieps_cost_of_additions_row_3")
        expected_binding = "candidate_acroform_only" if key in acroform_keys else "candidate"
        assert field["binding_status"] == expected_binding
        assert len(field["widgets"]) == 1
    line_9936 = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "9936"
        and field["occurrence"] == 0
    ]
    assert len(line_9936) == 1
    line_9936 = line_9936[0]
    line_9936_label = (
        "Line 9936. Total capital cost allowance claim for the year. Amount ii from Area A "
        "minus any personal part of CCA, and any CCA for business-use-of-home expenses."
        if language == "en" else
        "Ligne 9936. Total de la déduction pour amortissement pour l'année. Montant ii de la "
        "partie A moins toute partie personnelle de déduction pour amortissement et toute "
        "déduction pour amortissement pour les frais d'utilisation de la résidence aux fins "
        "de l'entreprise."
    )
    assert line_9936["description"] == line_9936_label
    assert line_9936["value_type"] == "decimal"
    assert len(line_9936["widgets"]) == 1
    assert line_9936["widgets"][0]["canonical_coordinate_space"]

    sample = {
        "taxpayer_name": "Ada Example" if language == "en" else "Élodie Exemple",
        "taxpayer_sin": "001234567",
        "taxpayer_address": "1 Main Street" if language == "en" else "1 rue Principale",
        "taxpayer_city": "Ottawa" if language == "en" else "Montréal",
        "taxpayer_province_or_territory": "ON" if language == "en" else "QC",
        "taxpayer_postal_code": "K1A0B1" if language == "en" else "H2Y1C6",
        "fiscal_period_start_date": "2025-01-01",
        "fiscal_period_end_year": "2025",
        "rental_operation_final_year": True,
        "tax_shelter_identification_number": "12345678",
        "capital_cost_allowance_area_a_amount_ii": "4567.89",
        "capital_cost_allowance_area_a_class_number_row_1": "10.1",
        "capital_cost_allowance_area_a_ucc_start_of_year_row_1": "1200.00",
        "capital_cost_allowance_area_a_cost_of_additions_row_1": "3500.00",
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_1": "800.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_1": "250.00",
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1": "100.00",
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1": "4450.00",
        "capital_cost_allowance_area_a_ucc_of_dieps_row_1": "700.00",
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1": "500.00",
        "capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_1": "3000.00",
        "capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_1": "450.00",
        "capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_1": "250.00",
        "capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_1": "3950.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_1": "725.00",
        "capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_1": "175.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_1": "275.00",
        "capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_1": "120.00",
        "capital_cost_allowance_area_a_half_year_rule_adjustment_row_1": "550.00",
        "capital_cost_allowance_area_a_base_amount_for_cca_row_1": "3720.00",
        "capital_cost_allowance_area_a_cca_rate_row_1": "10.00",
        "capital_cost_allowance_area_a_available_cca_for_year_row_1": "870.00",
        "capital_cost_allowance_area_a_non_compliant_cca_amount_row_1": "0.00",
        "capital_cost_allowance_area_a_cca_claim_for_year_row_1": "870.00",
        "capital_cost_allowance_area_a_ucc_end_of_year_row_1": "3580.00",
        "capital_cost_allowance_area_a_class_number_row_2": "10.2",
        "capital_cost_allowance_area_a_ucc_start_of_year_row_2": "900.00",
        "capital_cost_allowance_area_a_cost_of_additions_row_2": "2000.00",
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_2": "500.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_2": "150.00",
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2": "50.00",
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2": "2750.00",
        "capital_cost_allowance_area_a_ucc_of_dieps_row_2": "450.00",
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2": "300.00",
        "capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_2": "1800.00",
        "capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_2": "300.00",
        "capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_2": "100.00",
        "capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_2": "2100.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_2": "650.00",
        "capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_2": "150.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_2": "450.00",
        "capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_2": "50.00",
        "capital_cost_allowance_area_a_half_year_rule_adjustment_row_2": "250.00",
        "capital_cost_allowance_area_a_base_amount_for_cca_row_2": "2000.00",
        "capital_cost_allowance_area_a_cca_rate_row_2": "20.00",
        "capital_cost_allowance_area_a_available_cca_for_year_row_2": "800.00",
        "capital_cost_allowance_area_a_non_compliant_cca_amount_row_2": "0.00",
        "capital_cost_allowance_area_a_cca_claim_for_year_row_2": "800.00",
        "capital_cost_allowance_area_a_ucc_end_of_year_row_2": "1950.00",
        "capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_3": "1500.00",
        "capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_3": "250.00",
        "capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_3": "125.00",
        "capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_3": "1900.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_3": "500.00",
        "capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_3": "125.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_3": "375.00",
        "capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_3": "75.00",
        "capital_cost_allowance_area_a_half_year_rule_adjustment_row_3": "200.00",
        "capital_cost_allowance_area_a_base_amount_for_cca_row_3": "1700.00",
        "capital_cost_allowance_area_a_cca_rate_row_3": "30.00",
        "capital_cost_allowance_area_a_available_cca_for_year_row_3": "700.00",
        "capital_cost_allowance_area_a_non_compliant_cca_amount_row_3": "0.00",
        "capital_cost_allowance_area_a_cca_claim_for_year_row_3": "700.00",
        "capital_cost_allowance_area_a_ucc_end_of_year_row_3": "1675.00",
        "capital_cost_allowance_area_a_class_number_row_3": "10.3",
        "capital_cost_allowance_area_a_ucc_start_of_year_row_3": "750.00",
        "capital_cost_allowance_area_a_cost_of_additions_row_3": "1800.00",
        "capital_cost_allowance_area_a_dieps_cost_of_additions_row_3": "400.00",
        "capital_cost_allowance_area_a_proceeds_of_dispositions_row_3": "125.00",
        "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_3": "25.00",
        "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_3": "2425.00",
        "capital_cost_allowance_area_a_ucc_of_dieps_row_3": "375.00",
        "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_3": "200.00",
        "partnership_percentage": "50.00",
        "partnership_business_number": "001234567",
        "tax_preparer_name": "North Star Tax" if language == "en" else "Impôt Étoile du Nord",
        "tax_preparer_business_number": "123456789RC0001",
        "tax_preparer_address": "2 Main Street" if language == "en" else "2 rue Principale",
        "tax_preparer_city": "Ottawa" if language == "en" else "Montréal",
        "tax_preparer_province_or_territory": "ON" if language == "en" else "QC",
        "tax_preparer_postal_code": "K1A0B1" if language == "en" else "H2Y1C6",
    }
    row4_and_5_fields = (
        "class_number", "ucc_start_of_year", "cost_of_additions",
        "dieps_cost_of_additions", "proceeds_of_dispositions",
        "dieps_proceeds_of_dispositions", "ucc_after_additions_and_dispositions",
        "ucc_of_dieps", "immediate_expensing_for_dieps",
        "remaining_additions_after_immediate_expensing",
        "remaining_additions_aiips_or_zevs_before_2025",
        "remaining_additions_riips_or_zevs_after_2024",
        "ucc_after_immediate_expensing",
        "proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions",
        "ucc_adjustment_for_aiips_zevs_before_2025",
        "proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024",
        "ucc_adjustment_for_riips_zevs_after_2024", "half_year_rule_adjustment",
        "base_amount_for_cca", "cca_rate", "available_cca_for_year",
        "non_compliant_cca_amount", "cca_claim_for_year", "ucc_end_of_year",
    )
    for row in (4, 5, 6):
        for column, suffix in enumerate(row4_and_5_fields, start=1):
            sample[f"capital_cost_allowance_area_a_{suffix}_row_{row}"] = (
                f"10.{row}" if column == 1 else f"{row * 100 + column * 123}.00"
            )
    for owner in range(1, 4):
        sample[f"co_owner_{owner}_name_address"] = f"Partner {owner}; address {owner}"
        sample[f"co_owner_{owner}_net_income_share"] = f"{owner * 100}.25"
        sample[f"co_owner_{owner}_ownership_percentage"] = f"{owner * 10}.00"
        sample[f"rental_property_{owner}_address"] = f"{owner} Main Street, Ottawa ON"
        sample[f"rental_property_{owner}_unit_count"] = str(owner)
        sample[f"rental_property_{owner}_gross_rents_short_term_rentals"] = f"{owner * 1000}.25"
        sample[f"rental_property_{owner}_gross_rents_all_units"] = f"{owner * 2000}.50"
    values = {
        identity_fields[key]["field_id"]: value for key, value in sample.items()
    }
    values[line_9936["field_id"]] = "1234.56"
    blank = read_form(pdf, database, "T776", manifest["edition"], language,
                      list(values))
    blank_statuses = {field["field_id"]: field["value_status"] for field in blank["fields"]}
    expected_blank_statuses = {field_id: "blank" for field_id in values}
    assert blank_statuses == expected_blank_statuses
    assert all(field["evidence"] and field["evidence"][0]["bbox"]
               for field in blank["fields"] if field["value_status"] == "blank")

    output = tmp_path / f"t776-identity-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, "T776", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback = read_form(output, database, "T776", manifest["edition"], language,
                         list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    readonly_read = read_form(
        pdf, database, "T776", manifest["edition"], language,
        [month_day["field_id"], industry_code["field_id"]],
    )
    assert {field["field_id"]: field["value"] for field in readonly_read["fields"]} == {
        month_day["field_id"]: "1231",
        industry_code["field_id"]: "531111",
    }
    with pytest.raises(ValueError, match="read-only"):
        fill_form(
            pdf, {industry_code["field_id"]: "999999"},
            tmp_path / f"t776-readonly-reject-{language}.pdf", database,
            "T776", manifest["edition"], language,
        )
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_scoped_capability_runs_through_public_read_fill_read_cli(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    """The reviewed T776 field scope is usable while excluded controls stay visible."""
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    database = tmp_path / f"t776-scoped-{language}.sqlite"
    ingested = ingest_pdf(pdf, manifest, database)
    assert ingested["sha256"] == manifest["sha256"]

    contract = describe_form(database, "T776", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    assert len(contract["semantic_fields"]) == 462
    assert artifact["read_status"] == "supported"
    assert artifact["fill_status"] == "supported"
    assert artifact["coverage"]["counts"]["unresolved_xfa_fields"] == 31
    assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
    assert artifact["coverage"]["counts"]["unclassified_pdf_fields"] == 0
    assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0

    fields_by_key = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
    }
    selected_keys = (
        "taxpayer_name",
        "fiscal_period_start_date",
        "rental_operation_final_year",
        "rental_property_1_gross_rents_all_units",
        "area_g_associated_with_eligible_person_or_partnership",
    )
    selected = {key: fields_by_key[key] for key in selected_keys}
    values = {
        selected["taxpayer_name"]["field_id"]: "Pipeline Scope Test",
        selected["fiscal_period_start_date"]["field_id"]: "2025-01-01",
        selected["rental_operation_final_year"]["field_id"]: True,
        selected["rental_property_1_gross_rents_all_units"]["field_id"]: "1250.50",
        selected["area_g_associated_with_eligible_person_or_partnership"]["field_id"]: True,
    }

    environment = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        environment.pop(key, None)
    prefix = [sys.executable, "-m", "cra_forms"]
    identity = [
        "--database", str(database), "--form", "T776",
        "--edition", manifest["edition"], "--language", language,
    ]
    before = subprocess.run(
        prefix + ["read", "--pdf", str(pdf)] + sum(
            (["--field", field["field_id"]] for field in selected.values()), []
        ) + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert before.returncode == 0, before.stderr
    before_result = json.loads(before.stdout)
    assert before_result["coverage"]["read_capability_status"] == "supported"
    assert len(before_result["fields"]) == len(selected)
    assert all(field["value_status"] == "blank" for field in before_result["fields"])

    values_path = tmp_path / f"t776-scoped-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t776-scoped-filled-{language}.pdf"
    filled = subprocess.run(
        prefix + ["fill", "--template", str(pdf), "--values", str(values_path),
                  "--output", str(output)] + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    filled_result = json.loads(filled.stdout)
    assert filled_result["status"] == "written_with_readback"
    assert filled_result["readback"] == values

    after = subprocess.run(
        prefix + ["read", "--pdf", str(output)] + sum(
            (["--field", field["field_id"]] for field in selected.values()), []
        ) + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert after.returncode == 0, after.stderr
    after_result = json.loads(after.stdout)
    assert after_result["coverage"]["read_capability_status"] == "supported"
    assert {field["field_id"]: field["value"] for field in after_result["fields"]} == values

    false_values = {selected["rental_operation_final_year"]["field_id"]: False}
    false_values_path = tmp_path / f"t776-final-year-no-{language}.json"
    false_values_path.write_text(json.dumps(false_values), encoding="utf-8")
    false_output = tmp_path / f"t776-final-year-no-{language}.pdf"
    false_filled = subprocess.run(
        prefix + ["fill", "--template", str(pdf), "--values", str(false_values_path),
                  "--output", str(false_output)] + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert false_filled.returncode == 0, false_filled.stderr
    assert json.loads(false_filled.stdout)["readback"] == false_values

    with sqlite3.connect(database) as db:
        for key, drift in (
            ("semantic_field_count", 1),
            ("excluded_xfa_paths", ["form1.Page1.unknown"]),
            ("excluded_widget_names", ["unknown_widget"]),
        ):
            changed = {**manifest, "capability_scope": dict(manifest["capability_scope"])}
            if key == "semantic_field_count":
                changed["capability_scope"][key] -= drift
            else:
                changed["capability_scope"][key] = drift
            with pytest.raises(ValueError, match="capability scope|excluded XFA|excluded widget|out-of-scope"):
                _validate_declared_capability_scope(db, changed, manifest["sha256"])


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t1032_scoped_capability_runs_through_public_read_fill_read_cli(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    """The reviewed T1032 fields roundtrip while unresolved controls stay excluded."""
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t1032/{language}/t1032-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    database = tmp_path / f"t1032-scoped-{language}.sqlite"
    ingested = ingest_pdf(pdf, manifest, database)
    assert ingested["sha256"] == manifest["sha256"]

    contract = describe_form(database, "T1032", language, manifest["edition"])
    artifact = contract["artifacts"][0]
    assert len(contract["semantic_fields"]) == 59
    assert artifact["read_status"] == "supported"
    assert artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["unresolved_xfa_fields"] == 11
    assert counts["unclassified_widgets"] == 0
    assert counts["unclassified_pdf_fields"] == 0

    fields_by_key = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
    }
    selected_keys = (
        "transferring_spouse_first_name",
        "transferring_spouse_sin",
        "transferring_spouse_signature_date",
    )
    selected = {key: fields_by_key[key] for key in selected_keys}
    line_30 = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "30"
        and field["occurrence"] == 0
    )
    line_30_instance_2 = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "30"
        and field["occurrence"] == 1
    )
    months_married = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "68030"
        and field["value_type"] == "integer"
    )
    line_35_proration = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "35"
        and field["occurrence"] == 0
    )
    line_17_proration_operand = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "17"
        and field["occurrence"] == 1
    )
    line_22_proration_operand = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "22"
        and field["occurrence"] == 1
    )
    line_17_month_proration_operand = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] == "17"
        and field["occurrence"] == 2
    )
    selected["line_30_formula_result"] = line_30
    selected["line_30_instance_2"] = line_30_instance_2
    selected["line_68030_months_married"] = months_married
    selected["line_35_proration_amount"] = line_35_proration
    selected["line_17_proration_operand"] = line_17_proration_operand
    selected["line_22_proration_operand"] = line_22_proration_operand
    selected["line_17_month_proration_operand"] = line_17_month_proration_operand
    values = {
        selected["transferring_spouse_first_name"]["field_id"]: "Jordan Pipeline",
        selected["transferring_spouse_sin"]["field_id"]: "000123456",
        selected["transferring_spouse_signature_date"]["field_id"]: "2025-12-31",
        selected["line_30_formula_result"]["field_id"]: "30.42",
        selected["line_30_instance_2"]["field_id"]: "31.43",
        selected["line_68030_months_married"]["field_id"]: "9",
        selected["line_35_proration_amount"]["field_id"]: "35.75",
        selected["line_17_proration_operand"]["field_id"]: "17.17",
        selected["line_22_proration_operand"]["field_id"]: "22.22",
        selected["line_17_month_proration_operand"]["field_id"]: "17.71",
    }

    environment = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        environment.pop(key, None)
    prefix = [sys.executable, "-m", "cra_forms"]
    identity = [
        "--database", str(database), "--form", "T1032",
        "--edition", manifest["edition"], "--language", language,
    ]
    selected_args = sum(
        (["--field", field["field_id"]] for field in selected.values()), []
    )
    before = subprocess.run(
        prefix + ["read", "--pdf", str(pdf)] + selected_args + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert before.returncode == 0, before.stderr
    before_result = json.loads(before.stdout)
    assert before_result["coverage"]["read_capability_status"] == "supported"
    assert all(field["value_status"] == "blank" for field in before_result["fields"])
    line_30_before = next(
        field for field in before_result["fields"]
        if field["field_id"] == line_30["field_id"]
    )
    assert line_30_before["value"] is None
    assert line_30_before["evidence"][0]["bbox"]
    line_30_instance_2_before = next(
        field for field in before_result["fields"]
        if field["field_id"] == line_30_instance_2["field_id"]
    )
    assert line_30_instance_2_before["value"] is None
    assert line_30_instance_2_before["description"] == (
        "Line 30. Instance 2." if language == "en" else "Ligne 30. Cas 2."
    )
    assert line_30_instance_2_before["evidence"][0]["bbox"]
    months_before = next(
        field for field in before_result["fields"]
        if field["field_id"] == months_married["field_id"]
    )
    assert months_before["value"] is None
    assert months_before["value_type"] == "integer"
    assert months_before["evidence"][0]["bbox"]
    proration_before = next(
        field for field in before_result["fields"]
        if field["field_id"] == line_35_proration["field_id"]
    )
    assert proration_before["value"] is None
    assert proration_before["value_type"] == "decimal"
    assert proration_before["evidence"][0]["bbox"]
    for operand in (line_17_proration_operand, line_22_proration_operand,
                    line_17_month_proration_operand):
        field = next(item for item in before_result["fields"]
                     if item["field_id"] == operand["field_id"])
        assert field["value"] is None
        assert field["value_type"] == "decimal"
        assert field["evidence"][0]["bbox"]

    values_path = tmp_path / f"t1032-scoped-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t1032-scoped-filled-{language}.pdf"
    filled = subprocess.run(
        prefix + ["fill", "--template", str(pdf), "--values", str(values_path),
                  "--output", str(output)] + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    filled_result = json.loads(filled.stdout)
    assert filled_result["status"] == "written_with_readback"
    assert filled_result["readback"] == values

    after = subprocess.run(
        prefix + ["read", "--pdf", str(output)] + selected_args + identity,
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert after.returncode == 0, after.stderr
    after_result = json.loads(after.stdout)
    assert after_result["coverage"]["read_capability_status"] == "supported"
    assert {field["field_id"]: field["value"] for field in after_result["fields"]} == values
    line_30_after = next(
        field for field in after_result["fields"]
        if field["field_id"] == line_30["field_id"]
    )
    assert line_30_after["evidence"][0]["bbox"]
    line_30_instance_2_after = next(
        field for field in after_result["fields"]
        if field["field_id"] == line_30_instance_2["field_id"]
    )
    assert line_30_instance_2_after["value"] == "31.43"
    assert line_30_instance_2_after["evidence"][0]["bbox"]
    months_after = next(
        field for field in after_result["fields"]
        if field["field_id"] == months_married["field_id"]
    )
    assert months_after["value"] == "9"
    assert months_after["value_type"] == "integer"
    assert months_after["evidence"][0]["bbox"]
    proration_after = next(
        field for field in after_result["fields"]
        if field["field_id"] == line_35_proration["field_id"]
    )
    assert proration_after["value"] == "35.75"
    assert proration_after["value_type"] == "decimal"
    assert proration_after["evidence"][0]["bbox"]
    for operand, expected in (
        (line_17_proration_operand, "17.17"),
        (line_22_proration_operand, "22.22"),
        (line_17_month_proration_operand, "17.71"),
    ):
        field = next(item for item in after_result["fields"]
                     if item["field_id"] == operand["field_id"])
        assert field["value"] == expected
        assert field["value_type"] == "decimal"
        assert field["evidence"][0]["bbox"]


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t776_cca_area_a_transfer_is_bilingual_written_only_rule(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    """Retain the reviewed Area A-to-line 9936 direction without executing it."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    manifest = json.loads(
        (ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json")
        .read_text(encoding="utf-8")
    )
    candidate = manifest["written_rule_candidates"][0]
    database = tmp_path / f"t776-cca-rule-{language}.sqlite"

    first = ingest_pdf(pdf, manifest, database)
    second = ingest_pdf(pdf, manifest, database)
    assert first["sha256"] == second["sha256"] == localized["pdf_sha256"]

    with sqlite3.connect(database) as db:
        rule = db.execute(
            "SELECT r.rule_id,r.rule_kind,r.logic_status,r.extraction_method,"
            "l.language,l.source_page_index,l.source_template_path,l.rule_text,"
            "l.localization_status,l.evidence_json "
            "FROM rules r JOIN rule_localizations l USING(rule_id) "
            "WHERE r.form_id='T776' AND r.edition_id='T776-2025' "
            "AND r.extraction_method='manifest-reviewed-written-rule-v1' "
            "AND l.sha256=?",
            (localized["pdf_sha256"],),
        ).fetchall()
        assert len(rule) == 1
        (rule_id, kind, logic_status, extraction_method, rule_language, page_index,
         source_path, rule_text, localization_status, evidence_json) = rule[0]
        assert kind == "calculation_instruction"
        assert logic_status == "written_only"
        assert extraction_method == "manifest-reviewed-written-rule-v1"
        assert rule_language == language
        assert page_index == 2
        assert source_path == candidate["source_template_path"]
        assert rule_text == candidate["rule_text"]
        assert localization_status == "source_text_candidate"
        evidence = json.loads(evidence_json)
        assert evidence["source_quote_verified"] is True
        assert evidence["target_reference"] == candidate["target_reference"]

        assert db.execute(
            "SELECT source_identifier,target_form_id,target_identifier,target_identifier_kind,"
            "language,relationship,evidence_text FROM field_references "
            "WHERE sha256=? AND source_template_path=?",
            (localized["pdf_sha256"], source_path),
        ).fetchall() == [(
            "capital_cost_allowance_area_a_amount_ii", "T776", "9936", "line",
            language, "writes_to", rule_text,
        )]
        assert db.execute(
            "SELECT target_form_id,target_form_id_candidate,relationship,resolution_status "
            "FROM rule_targets WHERE rule_id=?",
            (rule_id,),
        ).fetchall() == [("T776", "T776", "writes_to", "catalogued")]
        assert db.execute(
            "SELECT count(*) FROM rules WHERE form_id='T776' AND edition_id='T776-2025' "
            "AND extraction_method='manifest-reviewed-written-rule-v1'"
        ).fetchone() == (1,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_review_accepts_date_value_type_for_native_xfa_date_input():
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "a" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page1.DateField",
            "input_type": "date",
            "control_type": "dateTimeEdit",
            "format_picture": "text{9999-99-99}",
            "accessible_label": "Effective date. Year 4 digits. Month 2 digits. Day 2 digits.",
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page1[0].DateField[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 1}],
            }],
            "dataset_match_status": "unique_name_candidate",
            "access": "open",
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page1.DateField",
        "decision": "approve",
        "identifier_kind": "line",
        "printed_identifier": "102",
        "occurrence": 0,
        "value_type": "date",
    }])
    assert fragment["xfa_field_mappings"][0]["value_type"] == "date"


def test_review_accepts_identifier_value_type_for_native_identifier_input():
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "c" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page1.SIN",
            "input_type": "identifier",
            "control_type": "textEdit",
            "accessible_label": "Social insurance number. 9 digits.",
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page1[0].SIN[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 1}],
            }],
            "dataset_match_status": "unique_name_candidate",
            "access": "open",
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page1.SIN",
        "decision": "approve",
        "identifier_kind": "line",
        "printed_identifier": "74",
        "value_type": "identifier",
    }])
    assert fragment["xfa_field_mappings"][0]["value_type"] == "identifier"


@pytest.mark.parametrize("label", ["Position or office.", "Titre ou poste."])
def test_review_accepts_text_semantics_for_misdeclared_signer_role(label):
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "d" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page1.Certification.Position",
            "input_type": "date",
            "control_type": "dateTimeEdit",
            "format_picture": "text{9999-99-99}",
            "accessible_label": label,
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page1[0].Certification[0].Position[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 1}],
            }],
            "dataset_match_status": "unique_name_candidate",
            "access": "open",
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page1.Certification.Position",
        "decision": "approve",
        "identifier_kind": "field_key",
        "semantic_key": "certifier_position",
        "value_type": "text",
    }])
    mapping = fragment["xfa_field_mappings"][0]
    assert mapping["input_type"] == "date"
    assert mapping["value_type"] == "text"


def test_review_preserves_global_dataset_path_and_binding_evidence():
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "e" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page1.ContactInfo.Name.Name",
            "input_type": "text",
            "control_type": "textEdit",
            "format_picture": None,
            "accessible_label": "Name.",
            "dataset_path_candidate": "form1.Name",
            "dataset_match_status": "unique_name_candidate",
            "bind_match": "global",
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page1[0].ContactInfo[0].Name[0].Name[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 1}],
            }],
            "access": None,
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page1.ContactInfo.Name.Name",
        "decision": "approve",
        "identifier_kind": "field_key",
        "semantic_key": "payer_name",
        "value_type": "text",
    }])
    mapping = fragment["xfa_field_mappings"][0]
    assert mapping["dataset_path"] == "form1.Name"
    assert mapping["bind_match"] == "global"


def test_review_accepts_numeric_amount_identifier_for_xfa_field():
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "b" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page2.CoownerAmount",
            "input_type": "decimal",
            "control_type": "numericEdit",
            "format_picture": "num{zz,zzz,zz9.99}",
            "accessible_label": "Amount 2. Co-owners. Calculate your share from line 9369.",
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page2[0].CoownerAmount[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 2}],
            }],
            "dataset_match_status": "unique_name_candidate",
            "access": "open",
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page2.CoownerAmount",
        "decision": "approve",
        "identifier_kind": "amount",
        "printed_identifier": "2",
        "occurrence": 0,
        "value_type": "decimal",
    }])
    assert fragment["xfa_field_mappings"][0]["identifier_kind"] == "amount"
    assert fragment["xfa_field_mappings"][0]["printed_identifier"] == "2"


def test_t776_amount_two_can_be_reviewed_into_the_normalized_catalog(tmp_path):
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"]["en"]
    manifest_path = ROOT / "data/sources/t1-inputs/t776/en/t776-fill-25e.manifest.json"
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {
        key: value for key, value in pinned_manifest.items()
        if key not in {
            "xfa_field_mappings", "mapping_review_evidence", "capability_scope",
            "written_rule_candidates",
        }
    }
    manifest["sha256"] = localized["pdf_sha256"]
    pdf = ROOT / localized["pdf_path"]

    structural_db = tmp_path / "t776-structural.sqlite"
    intake = ingest_pdf(pdf, manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    amount_two = next(
        item for item in proposal["mappings"]
        if (item.get("accessible_label") or "").casefold().startswith("amount 2")
    )
    assert amount_two["identifier_kind_candidate"] == "amount"
    assert amount_two["printed_identifier_candidate"] == "2"
    assert amount_two["pdf_binding_status"] == "unique_canonical_path_candidate"

    decisions = []
    for candidate in proposal["mappings"]:
        if candidate["template_path"] == amount_two["template_path"]:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "approve",
                "identifier_kind": "amount",
                "printed_identifier": "2",
                "occurrence": 0,
                "value_type": "decimal",
                "binding_mode": "acroform_only",
            })
        else:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "exclude",
                "rationale": "Outside the focused T776 amount-two normalization regression.",
            })
    fragment = review_xfa_mapping_proposal(proposal, "test-reviewer", decisions)
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / "t776-normalized.sqlite"
    normalized = ingest_pdf(pdf, reviewed_manifest, normalized_db)
    assert normalized["sha256"] == intake["sha256"]
    assert normalized["read_ready"] is False
    assert normalized["fill_ready"] is False

    with sqlite3.connect(normalized_db) as db:
        field = db.execute(
            "SELECT s.field_id,s.normalization_status,b.template_path,b.pdf_match_status "
            "FROM semantic_fields s JOIN field_bindings b USING(field_id) "
            "WHERE s.form_id='T776' AND s.edition_id='T776-2025' "
            "AND s.identifier_kind='amount' AND s.printed_identifier='2' AND s.occurrence=0",
        ).fetchone()
        assert field is not None
        assert field[1] == "candidate"
        assert field[2] == amount_two["template_path"]
        assert field[3] == "unique_exact_path"
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

@pytest.mark.parametrize(("language", "suffix", "label_prefix", "label_fragments"), [
    ("en", "e", "Line ", {
        "8140": "gross rents for short-term rentals",
        "8141": "Total of all your gross rents",
        "8230": "Other income",
        "8299": "Total gross rental income",
        "9365": "Total for short-term rental portion",
        "9369": "Net income or loss before adjustments",
        "9943": "Partners, other expenses of the partner",
        "9945": "Other expenses of the co-owner",
        "9946": "Your net income or loss",
        "9949": "Total for personal portion",
        "9974": "Goods and services tax",
        "9923": "Total cost of all land additions",
        "9924": "Total proceeds from all land dispositions",
        "9925": "Total equipment additions",
        "9926": "Total equipment dispositions",
        "9927": "Total building additions",
        "9928": "Total building dispositions",
    }),
    ("fr", "f", "Ligne ", {
        "8140": "loyers bruts reçus dans l'année pour vos locations à court terme",
        "8141": "Total de tous vos loyers bruts",
        "8230": "Autres revenus",
        "8299": "Revenus de location bruts",
        "9365": "Total de la partie liée aux locations à court terme",
        "9369": "Revenu net ou perte nette avant rajustements",
        "9943": "Autres dépenses de l'associé",
        "9945": "Autres dépenses du copropriétaire",
        "9946": "Revenu net ou perte nette",
        "9949": "Total de la partie personnelle",
        "9974": "Remboursement de la taxe sur les produits et services",
        "9923": "Coût total de toutes les acquisitions de terrains",
        "9924": "Produit total de toutes les dispositions de terrains",
        "9925": "Total des acquisitions d'équipement",
        "9926": "Total des dispositions d'équipement",
        "9927": "Total des acquisitions d'immeubles",
        "9928": "Total des dispositions d'immeubles",
    }),
])
def test_t776_reviewed_line_slice_normalizes_from_source_evidence(
    tmp_path, language, suffix, label_prefix, label_fragments,
):
    """Reviewed line identity, localized label, and PDF binding survive SQLite load."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"] = localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["source_sha256"] == localized["pdf_sha256"]
    expense_lines = (
        "8521", "8690", "8710", "8810", "8860", "8871", "8960",
        "9060", "9180", "9200", "9220", "9270", "9281",
    )
    expected_occurrences = (
        {(line, 0) for line in label_fragments}
        | {(line, occurrence) for line in expense_lines for occurrence in range(3)}
    )
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    assert {
        (item["printed_identifier"], item.get("occurrence", 0))
        for item in manifest["xfa_field_mappings"]
        if item.get("identifier_kind") == "line"
        and (item["printed_identifier"], item.get("occurrence", 0)) in expected_occurrences
    } == expected_occurrences
    assert all(item["value_type"] == "decimal" for item in manifest["xfa_field_mappings"]
               if item.get("identifier_kind") in {"line", "amount", "amount_code"})
    pdf = ROOT / localized["pdf_path"]

    structural_db = tmp_path / f"t776-{language}-structural.sqlite"
    intake = ingest_pdf(pdf, manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    targets = {}
    for line, fragment in label_fragments.items():
        candidates = [
            item for item in proposal["mappings"]
            if item.get("identifier_kind_candidate") == "line"
            and item.get("printed_identifier_candidate") == line
        ]
        assert len(candidates) == 1
        candidate = candidates[0]
        assert candidate["input_type"] == "decimal"
        assert candidate["value_type_candidate"] == "decimal"
        assert candidate["dataset_match_status"] == "explicit_no_bind"
        assert candidate["pdf_binding_status"] == "unique_canonical_path_candidate"
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        assert candidate["accessible_label"].startswith(f"{label_prefix}{line}.")
        assert fragment in candidate["accessible_label"]
        targets[candidate["template_path"]] = (line, 0)

    expense_column_markers = (
        ("total expenses", "personal portion", "short-term rental portion")
        if language == "en"
        else ("dépenses totales", "partie personnelle", "locations à court terme")
    )
    expense_candidates = {line: {} for line in expense_lines}
    for candidate in proposal["mappings"]:
        line = candidate.get("printed_identifier_candidate")
        if line not in expense_candidates:
            continue
        label = candidate["accessible_label"].casefold()
        if expense_column_markers[1] in label:
            occurrence = 1
        elif expense_column_markers[2] in label:
            occurrence = 2
        elif expense_column_markers[0] in label:
            occurrence = 0
        else:
            raise AssertionError(f"unrecognized T776 expense column: {candidate['accessible_label']}")
        assert occurrence not in expense_candidates[line]
        assert candidate["input_type"] == "decimal"
        assert candidate["value_type_candidate"] == "decimal"
        assert candidate["dataset_match_status"] == "explicit_no_bind"
        assert candidate["pdf_binding_status"] == "unique_canonical_path_candidate"
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        assert candidate["accessible_label"].startswith(f"{label_prefix}{line}.")
        expense_candidates[line][occurrence] = candidate
        targets[candidate["template_path"]] = (line, occurrence)
    assert all(set(columns) == {0, 1, 2} for columns in expense_candidates.values())

    decisions = []
    for candidate in proposal["mappings"]:
        if candidate["template_path"] in targets:
            line, occurrence = targets[candidate["template_path"]]
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "approve",
                "identifier_kind": "line",
                "printed_identifier": line,
                "occurrence": occurrence,
                "value_type": "decimal",
                "binding_mode": "acroform_only",
            })
        else:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "exclude",
                "rationale": "Outside the reviewed T776 income and rental expense slice.",
            })
    fragment = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-28", decisions
    )
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / f"t776-{language}-normalized.sqlite"
    normalized = ingest_pdf(pdf, reviewed_manifest, normalized_db)
    assert normalized["read_ready"] is True
    assert normalized["fill_ready"] is True

    with sqlite3.connect(normalized_db) as db:
        fields = db.execute(
            "SELECT s.printed_identifier,s.occurrence,s.value_type,s.normalization_status,"
            "b.template_path,b.pdf_match_status,l.language,l.description "
            "FROM semantic_fields s JOIN field_bindings b USING(field_id) "
            "JOIN field_localizations l USING(field_id) "
            "WHERE s.form_id='T776' AND s.edition_id='T776-2025' "
            "AND s.identifier_kind='line' AND s.printed_identifier IN ("
            + ",".join("?" for _ in (tuple(label_fragments) + expense_lines)) + ") "
            "ORDER BY s.printed_identifier,s.occurrence",
            tuple(label_fragments) + expense_lines,
        ).fetchall()
        assert len(fields) == 56
        assert {(row[0], row[1]) for row in fields} == expected_occurrences
        assert all(row[2] == "decimal" and row[3] == "candidate" for row in fields)
        assert all(row[5] == "unique_exact_path" for row in fields)
        assert {row[6] for row in fields} == {language}
        for line, label_fragment in label_fragments.items():
            assert label_fragment in next(row[7] for row in fields if row[0] == line)
        for line, occurrence in expected_occurrences:
            row = next(row for row in fields if row[0] == line and row[1] == occurrence)
            assert row[7].startswith(f"{label_prefix}{line}.")
            if line in expense_lines:
                assert expense_column_markers[occurrence] in row[7].casefold()
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values = {
        f"T776:T776-2025:{mapping['identifier_kind']}:{mapping['printed_identifier']}:"
        f"{mapping.get('occurrence', 0)}:decimal":
        f"{index + 1}.25"
        for index, mapping in enumerate(manifest["xfa_field_mappings"])
        if mapping.get("identifier_kind") in {"line", "amount", "amount_code"}
    }
    values_path = tmp_path / f"t776-{language}-semantic-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"t776-{language}-semantic-filled.pdf"
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(values_path), "--output", str(output_pdf), "--form", "T776",
         "--edition", "T776-2025", "--language", language, "--database", str(normalized_db),
         "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    filled = json.loads(filled_process.stdout)
    assert filled["readback"] == values
    reread_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(normalized_db), "--form", "T776", "--edition", "T776-2025",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reread_process.returncode == 0, reread_process.stderr
    reread = json.loads(reread_process.stdout)
    reread_values = {field["field_id"]: field["value"] for field in reread["fields"]}
    assert {field_id: reread_values[field_id] for field_id in values} == values
    reread_fields = {field["field_id"]: field for field in reread["fields"]}
    for mapping in manifest["xfa_field_mappings"]:
        if mapping.get("identifier_kind") not in {"line", "amount", "amount_code"}:
            continue
        field_id = (
            f"T776:T776-2025:{mapping['identifier_kind']}:{mapping['printed_identifier']}:"
            f"{mapping.get('occurrence', 0)}:decimal"
        )
        field = reread_fields[field_id]
        assert field["value_type"] == mapping["value_type"]
        assert mapping["accessible_label"] == field["description"]
        assert field["evidence"][0]["bbox"]

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        render_fields = [{
            "field_name": reread_fields[field_id]["pdf_field_name"],
            "expected_value": value,
            "page_index": reread_fields[field_id]["evidence"][0]["page_index"],
            "widget_index": reread_fields[field_id]["evidence"][0]["widget_index"],
        } for field_id, value in values.items()]
        render_fields.sort(key=lambda field: (field["page_index"], field["widget_index"]))
        render_json = tmp_path / f"t776-{language}-semantic-render.json"
        render_json.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            ["npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output_pdf),
             "--fields-json", str(render_json)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])


@pytest.mark.parametrize(("language", "suffix", "label_prefix"), [
    ("en", "e", "Line 30. Line 24 minus line 29."),
    ("fr", "f", "Ligne 30. Ligne 24 moins ligne 29."),
])
def test_t1032_line30_formula_occurrence_uses_exact_acroform_instance(
    tmp_path, language, suffix, label_prefix,
):
    """Pin line 30's formula result to its one exact native widget in both editions."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t1032/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t1032/{language}/t1032-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # This test adds a new line-30 mapping outside the pinned 55-field scope.
    manifest.pop("capability_scope", None)
    structural_db = tmp_path / f"t1032-{language}-line30-structure.sqlite"
    intake = ingest_pdf(ROOT / localized["pdf_path"], manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    candidates = [
        item for item in proposal["mappings"]
        if item.get("identifier_kind_candidate") == "line"
        and item.get("printed_identifier_candidate") == "30"
        and item["accessible_label"].startswith(label_prefix)
    ]
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["input_type"] == "decimal"
    assert candidate["dataset_match_status"] in {
        "explicit_no_bind", "ambiguous_template_instances",
    }
    assert label_prefix.casefold() in candidate["accessible_label"].casefold()

    # English has one exact no-bind field. French's repeated canonical XFA path
    # resolves to two side-by-side native fields; the source label and geometry
    # identify the first (formula-result) widget, which is pinned explicitly.
    if language == "fr":
        pdf_binding = next(
            item for item in candidate["pdf_binding_candidates"]
            if item["pdf_field_name"].endswith("Amount_Line4[0]")
        )
        assert len(candidate["pdf_binding_candidates"]) == 2
        assert len(pdf_binding["widgets"]) == 1
        assert pdf_binding["widgets"][0]["bbox"][0] < next(
            item["widgets"][0]["bbox"][0]
            for item in candidate["pdf_binding_candidates"]
            if item is not pdf_binding
        )
    else:
        pdf_binding = candidate["pdf_binding_candidates"][0]
        assert len(candidate["pdf_binding_candidates"]) == 1

    alternate_label = "Line 30. Instance 2." if language == "en" else "Ligne 30. Cas 2."
    alternate_candidate = next(
        item for item in proposal["mappings"]
        if item.get("identifier_kind_candidate") == "line"
        and item.get("printed_identifier_candidate") == "30"
        and item["accessible_label"].startswith(alternate_label)
    ) if language == "en" else None
    if language == "fr":
        alternate_pdf_binding = next(
            item for item in candidate["pdf_binding_candidates"]
            if item["pdf_field_name"].endswith("Amount_Line4[1]")
        )
    else:
        alternate_pdf_binding = alternate_candidate["pdf_binding_candidates"][0]

    decisions = []
    for item in proposal["mappings"]:
        if item["template_path"] == candidate["template_path"]:
            decision = {
                "template_path": item["template_path"],
                "decision": "approve",
                "identifier_kind": "line",
                "printed_identifier": "30",
                "occurrence": 0,
                "value_type": "decimal",
                "binding_mode": "acroform_only",
            }
            if language == "fr":
                decision["pdf_field_name"] = pdf_binding["pdf_field_name"]
                decision["additional_instances"] = [{
                    "pdf_field_name": alternate_pdf_binding["pdf_field_name"],
                    "occurrence": 1,
                    "description": alternate_label,
                }]
            decisions.append(decision)
        elif alternate_candidate and item["template_path"] == alternate_candidate["template_path"]:
            decisions.append({
                "template_path": item["template_path"],
                "decision": "approve",
                "identifier_kind": "line",
                "printed_identifier": "30",
                "occurrence": 1,
                "value_type": "decimal",
                "binding_mode": "acroform_only",
                "pdf_field_name": alternate_pdf_binding["pdf_field_name"],
                "description": alternate_label,
            })
        else:
            decisions.append({
                "template_path": item["template_path"],
                "decision": "exclude",
                "rationale": "Outside the reviewed T1032 line 30 formula-result mapping.",
            })
    if language == "fr":
        invalid_decisions = [dict(item) for item in decisions]
        invalid_decision = next(
            item for item in invalid_decisions
            if item["template_path"] == candidate["template_path"]
        )
        invalid_decision["pdf_field_name"] += ".unreviewed"
        with pytest.raises(ValueError, match="exact PDF field selection"):
            review_xfa_mapping_proposal(
                proposal, "codex-source-evidence-review-2026-10-28", invalid_decisions
            )
    fragment = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-28", decisions
    )
    assert len(fragment["xfa_field_mappings"]) == 2
    if language == "fr":
        assert fragment["xfa_field_mappings"][0]["pdf_field_name"] == pdf_binding["pdf_field_name"]
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / f"t1032-{language}-line30-normalized.sqlite"
    normalized = ingest_pdf(ROOT / localized["pdf_path"], reviewed_manifest, normalized_db)
    assert normalized["read_ready"] is False
    assert normalized["fill_ready"] is False
    field_id = "T1032:T1032-2025:line:30:0:decimal"
    with sqlite3.connect(normalized_db) as db:
        row = db.execute(
            "SELECT b.dataset_match_status,b.pdf_field_name_candidate,b.binding_status,"
            "w.widget_index,w.x0,w.y0,w.x1,w.y1,l.description "
            "FROM field_bindings b JOIN field_binding_widgets bw USING(field_id,sha256) "
            "JOIN widgets w USING(sha256,widget_index) "
            "JOIN field_localizations l USING(field_id,sha256) WHERE b.field_id=?",
            (field_id,),
        ).fetchone()
        assert row is not None
        assert row[0] == candidate["dataset_match_status"]
        assert row[1] == pdf_binding["pdf_field_name"]
        assert row[2] == "candidate_acroform_only"
        assert row[4] < row[6] and row[5] < row[7]
        assert label_prefix.casefold() in row[8].casefold()
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    alternate_field_id = "T1032:T1032-2025:line:30:1:decimal"
    values = {field_id: "30.42", alternate_field_id: "31.43"}
    values_path = tmp_path / f"t1032-{language}-line30-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"t1032-{language}-line30-filled.pdf"
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(ROOT / localized["pdf_path"]),
         "--values", str(values_path), "--output", str(output_pdf), "--form", "T1032",
         "--edition", "T1032-2025", "--language", language, "--database", str(normalized_db),
         "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    assert json.loads(filled_process.stdout)["readback"] == values
    reread_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(normalized_db), "--form", "T1032", "--edition", "T1032-2025",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reread_process.returncode == 0, reread_process.stderr
    reread_fields = {item["field_id"]: item for item in json.loads(reread_process.stdout)["fields"]}
    for selected_id, selected_binding, expected_value in (
        (field_id, pdf_binding, "30.42"),
        (alternate_field_id, alternate_pdf_binding, "31.43"),
    ):
        field = reread_fields[selected_id]
        assert field["value"] == expected_value
        assert field["evidence"][0]["bbox"]
        assert field["pdf_field_name"] == selected_binding["pdf_field_name"]


@pytest.mark.parametrize(("language", "suffix", "label_fragments"), [
    ("en", "e", {
        "transferring_spouse_sin": "Information about you. Social insurance number",
        "transferring_spouse_postal_code": "Information about you. Postal code",
        "transferring_spouse_first_name": "Information about you. First name",
        "transferring_spouse_home_address": "Information about you. Home address",
        "transferring_spouse_last_name": "Information about you. Last name",
        "receiving_spouse_sin": "Information about your spouse or common-law partner. Social insurance number",
        "receiving_spouse_postal_code": "Information about your spouse or common-law partner. Postal code",
        "receiving_spouse_home_address": "Information about your spouse or common-law partner. Home address",
        "receiving_spouse_first_name": "Information about your spouse or common-law partner. First name",
        "receiving_spouse_last_name": "Information about your spouse or common-law partner. Last name",
        "transferring_spouse_signature_date": "Signature of transferring spouse or common-law partner. Date of signature",
        "receiving_spouse_signature_date": "Signature of receiving spouse or common-law partner. Date of signature",
    }),
    ("fr", "f", {
        "transferring_spouse_sin": "Renseignements sur vous. Numéro d'assurance sociale",
        "transferring_spouse_postal_code": "Renseignements sur vous. Code postal",
        "transferring_spouse_first_name": "Renseignements sur vous. Prénom",
        "transferring_spouse_home_address": "Renseignements sur vous. Adresse du domicile",
        "transferring_spouse_last_name": "Renseignements sur vous. Nom légal",
        "receiving_spouse_sin": "Renseignements sur votre époux ou conjoint de fait. Numéro d'assurance sociale",
        "receiving_spouse_postal_code": "Renseignements sur votre époux ou conjoint de fait. Code postal",
        "receiving_spouse_home_address": "Renseignements sur votre époux ou conjoint de fait. Adresse du domicile",
        "receiving_spouse_first_name": "Renseignements sur votre époux ou conjoint de fait. Prénom",
        "receiving_spouse_last_name": "Renseignements sur votre époux ou conjoint de fait. Nom légal",
        "transferring_spouse_signature_date": "Signature de l'époux ou conjoint de fait qui fait le transfert. Date de signature",
        "receiving_spouse_signature_date": "Signature de l'époux ou conjoint de fait qui reçoit. Date de signature",
    }),
])
def test_t1032_spouse_identity_and_signature_fields_roundtrip(
    tmp_path, language, suffix, label_fragments,
):
    """Party identity, SIN, address, and signature date use typed bilingual IDs."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t1032/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t1032/{language}/t1032-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"] = localized["pdf_sha256"]
    value_types = {
        key: ("identifier" if key.endswith("_sin") else
              "date" if key.endswith("_signature_date") else "text")
        for key in label_fragments
    }
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 59
    pdf = ROOT / localized["pdf_path"]

    structural_db = tmp_path / f"t1032-parties-{language}-structural.sqlite"
    intake = ingest_pdf(pdf, manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    targets = {}
    for semantic_key, label_fragment in label_fragments.items():
        candidates = [
            item for item in proposal["mappings"]
            if item.get("identifier_kind_candidate") == "field_key"
            and label_fragment.casefold() in (item.get("accessible_label") or "").casefold()
        ]
        assert len(candidates) == 1
        candidate = candidates[0]
        assert candidate["input_type"] == value_types[semantic_key]
        assert candidate["dataset_match_status"] == "unique_name_candidate"
        assert candidate["pdf_binding_status"] == "unique_canonical_path_candidate"
        assert candidate.get("dataset_path_candidate")
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        targets[candidate["template_path"]] = semantic_key

    existing = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    decisions = []
    for candidate in proposal["mappings"]:
        path = candidate["template_path"]
        old = existing.get(path)
        if old:
            decision = {
                "template_path": path,
                "decision": "approve",
                "identifier_kind": old["identifier_kind"],
                "value_type": old["value_type"],
                "binding_mode": old["binding_mode"],
            }
            if old.get("pdf_field_name"):
                decision["pdf_field_name"] = old["pdf_field_name"]
            if old["identifier_kind"] == "field_key":
                decision["semantic_key"] = old["semantic_key"]
            else:
                decision["printed_identifier"] = old["printed_identifier"]
                decision["occurrence"] = old.get("occurrence", 0)
            decisions.append(decision)
        elif path in targets:
            decisions.append({
                "template_path": path,
                "decision": "approve",
                "identifier_kind": "field_key",
                "semantic_key": targets[path],
                "value_type": value_types[targets[path]],
                "binding_mode": "xfa_dataset",
            })
        else:
            decisions.append({
                "template_path": path,
                "decision": "exclude",
                "rationale": "Outside the reviewed T1032 identity and signature slice.",
            })
    fragment = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-28", decisions
    )
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / f"t1032-parties-{language}-normalized.sqlite"
    normalized = ingest_pdf(pdf, reviewed_manifest, normalized_db)
    assert normalized["read_ready"] is True
    assert normalized["fill_ready"] is True

    with sqlite3.connect(normalized_db) as db:
        fields = db.execute(
            "SELECT s.printed_identifier,s.value_type,s.normalization_status,l.language,"
            "l.description,b.dataset_match_status,b.pdf_match_status "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b USING(field_id) "
            "WHERE s.form_id='T1032' AND s.edition_id='T1032-2025' "
            "AND s.identifier_kind='field_key' ORDER BY s.printed_identifier"
        ).fetchall()
        assert len(fields) == 12
        assert {row[0] for row in fields} == set(label_fragments)
        assert {row[0]: row[1] for row in fields} == value_types
        assert all(row[2] == "candidate" and row[3] == language for row in fields)
        assert all(row[5] == "unique_name_candidate" for row in fields)
        assert all(row[6] == "unique_exact_path" for row in fields)
        for row in fields:
            assert label_fragments[row[0]].casefold() in row[4].casefold()
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values_by_key = {
        "transferring_spouse_sin": "000123456",
        "transferring_spouse_postal_code": "K1A0B1",
        "transferring_spouse_first_name": "Taylor",
        "transferring_spouse_home_address": "10 Test Rd",
        "transferring_spouse_last_name": "Sample",
        "receiving_spouse_sin": "001234567",
        "receiving_spouse_postal_code": "H2Y1C6",
        "receiving_spouse_home_address": "20 Test Ave",
        "receiving_spouse_first_name": "Jordan",
        "receiving_spouse_last_name": "Example",
        "transferring_spouse_signature_date": "2025-12-30",
        "receiving_spouse_signature_date": "2025-12-31",
    }
    values = {
        f"T1032:T1032-2025:field_key:{key}:0:{value_types[key]}": value
        for key, value in values_by_key.items()
    }
    values_path = tmp_path / f"t1032-parties-{language}-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"t1032-parties-{language}-filled.pdf"
    fill_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(values_path), "--output", str(output_pdf), "--form", "T1032",
         "--edition", "T1032-2025", "--language", language, "--database", str(normalized_db),
         "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert fill_process.returncode == 0, fill_process.stderr
    assert json.loads(fill_process.stdout)["readback"] == values
    read_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(normalized_db), "--form", "T1032", "--edition", "T1032-2025",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read_process.returncode == 0, read_process.stderr
    read_result = json.loads(read_process.stdout)
    read_fields = {field["field_id"]: field for field in read_result["fields"]}
    assert {key: read_fields[key]["value"] for key in values} == values
    for semantic_key, label_fragment in label_fragments.items():
        field_id = f"T1032:T1032-2025:field_key:{semantic_key}:0:{value_types[semantic_key]}"
        assert label_fragment.casefold() in read_fields[field_id]["description"].casefold()
        assert read_fields[field_id]["evidence"][0]["bbox"]

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        render_fields = [{
            "field_name": read_fields[field_id]["pdf_field_name"],
            "expected_value": value,
            "page_index": read_fields[field_id]["evidence"][0]["page_index"],
            "widget_index": read_fields[field_id]["evidence"][0]["widget_index"],
        } for field_id, value in values.items()]
        render_fields.sort(key=lambda field: (field["page_index"], field["widget_index"]))
        render_json = tmp_path / f"t1032-parties-{language}-render.json"
        render_json.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            ["npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output_pdf),
             "--fields-json", str(render_json)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])


@pytest.mark.parametrize(("language", "suffix", "label_fragments"), [
    ("en", "e", {
        ("amount", "1"): "Deductible expenses",
        ("amount", "2"): "Co-owners",
        ("amount", "3"): "Subtotal",
        ("amount", "4"): "Subtotal",
        ("amount", "5"): "Subtotal",
        ("amount", "6"): "Net income or loss",
        ("amount", "7"): "Partners",
        ("line", "9366"): "Non-compliant amount for short-term rentals",
        ("line", "9367"): "Non-compliant amount of capital cost allowance",
        ("line", "9947"): "Recaptured capital cost allowance",
        ("line", "9948"): "Terminal loss",
        ("amount_code", "A"): "Total expenses. Add amounts listed under Total expenses",
        ("amount_code", "B"): "Total non-compliant amount of expenses for short-term rentals",
        ("amount_code", "C"): "Total non-compliant amount of capital cost allowance",
        ("amount_code", "I"): "Total immediate expensing claim for the year",
    }),
    ("fr", "f", {
        ("amount", "1"): "Dépenses déductibles",
        ("amount", "2"): "Copropriétaires",
        ("amount", "3"): "Total partiel",
        ("amount", "4"): "Total partiel",
        ("amount", "5"): "Total partiel",
        ("amount", "6"): "Revenu net ou perte nette",
        ("amount", "7"): "Associés",
        ("line", "9366"): "Montant non conforme lié aux locations à court terme",
        ("line", "9367"): "Montant non conforme de la déduction pour amortissement",
        ("line", "9947"): "Récupération de la déduction pour amortissement",
        ("line", "9948"): "Perte finale",
        ("amount_code", "A"): "Total des dépenses. Additionnez les montants sous Dépenses totales",
        ("amount_code", "B"): "Total du montant non conforme des dépenses lié aux locations à court terme",
        ("amount_code", "C"): "Total du montant non conforme de la déduction pour amortissement",
        ("amount_code", "I"): "Total de la passation en charges immédiate pour l'année",
    }),
])
def test_t776_rental_amounts_and_adjustments_normalize_and_roundtrip(
    tmp_path, language, suffix, label_fragments,
):
    """Part 4 amounts, adjustment lines, and chart totals retain bilingual PDF I/O."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t776/{language}/t776-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"] = localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 462
    pdf = ROOT / localized["pdf_path"]

    structural_db = tmp_path / f"t776-part4-{language}-structural.sqlite"
    intake = ingest_pdf(pdf, manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    targets = {}
    for (identifier_kind, printed_identifier), fragment in label_fragments.items():
        candidates = [
            item for item in proposal["mappings"]
            if item.get("identifier_kind_candidate") == identifier_kind
            and item.get("printed_identifier_candidate") == printed_identifier
        ]
        assert len(candidates) == 1
        candidate = candidates[0]
        assert candidate["input_type"] == "decimal"
        assert candidate["dataset_match_status"] == "explicit_no_bind"
        assert candidate["pdf_binding_status"] == "unique_canonical_path_candidate"
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        assert fragment.casefold() in candidate["accessible_label"].casefold()
        targets[candidate["template_path"]] = (identifier_kind, printed_identifier)

    existing = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    decisions = []
    for candidate in proposal["mappings"]:
        path = candidate["template_path"]
        old = existing.get(path)
        if old and old.get("identifier_kind", "field_key") == "field_key":
            decisions.append({
                "template_path": path,
                "decision": "exclude",
                "rationale": "The reviewed identity mapping is outside this printed-line review slice.",
            })
            continue
        if old:
            decision = {
                "template_path": path,
                "decision": "approve",
                "identifier_kind": old["identifier_kind"],
                "printed_identifier": old["printed_identifier"],
                "occurrence": old.get("occurrence", 0),
                "value_type": old["value_type"],
                "binding_mode": old["binding_mode"],
            }
            if old.get("pdf_field_name"):
                decision["pdf_field_name"] = old["pdf_field_name"]
            decisions.append(decision)
        elif path in targets:
            identifier_kind, printed_identifier = targets[path]
            decisions.append({
                "template_path": path,
                "decision": "approve",
                "identifier_kind": identifier_kind,
                "printed_identifier": printed_identifier,
                "occurrence": 0,
                "value_type": "decimal",
                "binding_mode": "acroform_only",
            })
        else:
            decisions.append({
                "template_path": path,
                "decision": "exclude",
                "rationale": "Outside the reviewed T776 rental amount and adjustment slice.",
            })
    fragment = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-28", decisions
    )
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / f"t776-part4-{language}-normalized.sqlite"
    normalized = ingest_pdf(pdf, reviewed_manifest, normalized_db)
    assert normalized["read_ready"] is True
    assert normalized["fill_ready"] is True

    with sqlite3.connect(normalized_db) as db:
        fields = db.execute(
            "SELECT s.identifier_kind,s.printed_identifier,s.value_type,s.normalization_status,"
            "b.pdf_match_status,l.language,l.description "
            "FROM semantic_fields s JOIN field_bindings b USING(field_id) "
            "JOIN field_localizations l USING(field_id) "
            "WHERE s.form_id='T776' AND s.edition_id='T776-2025' AND "
            "((s.identifier_kind='amount' AND s.printed_identifier BETWEEN '1' AND '7') OR "
            "(s.identifier_kind='line' AND s.printed_identifier IN ('9366','9367','9947','9948')) OR "
            "(s.identifier_kind='amount_code' AND s.printed_identifier IN ('A','B','C','I'))) "
            "ORDER BY s.identifier_kind,s.printed_identifier"
        ).fetchall()
        assert len(fields) == 15
        assert all(row[2] == "decimal" and row[3] == "candidate" for row in fields)
        assert all(row[4] == "unique_exact_path" and row[5] == language for row in fields)
        for row in fields:
            assert label_fragments[(row[0], row[1])].casefold() in row[6].casefold()
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values = {
        f"T776:T776-2025:{kind}:{line}:0:decimal": f"{index + 1}.17"
        for index, (kind, line) in enumerate(label_fragments)
    }
    values_path = tmp_path / f"t776-part4-{language}-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"t776-part4-{language}-filled.pdf"
    fill_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(values_path), "--output", str(output_pdf), "--form", "T776",
         "--edition", "T776-2025", "--language", language, "--database", str(normalized_db),
         "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert fill_process.returncode == 0, fill_process.stderr
    assert json.loads(fill_process.stdout)["readback"] == values
    read_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(normalized_db), "--form", "T776", "--edition", "T776-2025",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read_process.returncode == 0, read_process.stderr
    result = json.loads(read_process.stdout)
    fields_by_id = {field["field_id"]: field for field in result["fields"]}
    assert {key: fields_by_id[key]["value"] for key in values} == values
    for (kind, line), label in label_fragments.items():
        field_id = f"T776:T776-2025:{kind}:{line}:0:decimal"
        assert label.casefold() in fields_by_id[field_id]["description"].casefold()
        assert fields_by_id[field_id]["evidence"][0]["bbox"]

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        render_fields = [{
            "field_name": fields_by_id[field_id]["pdf_field_name"],
            "expected_value": value,
            "page_index": fields_by_id[field_id]["evidence"][0]["page_index"],
            "widget_index": fields_by_id[field_id]["evidence"][0]["widget_index"],
        } for field_id, value in values.items()]
        render_fields.sort(key=lambda field: (field["page_index"], field["widget_index"]))
        render_json = tmp_path / f"t776-part4-{language}-render.json"
        render_json.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            ["npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output_pdf),
             "--fields-json", str(render_json)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])


@pytest.mark.parametrize(("language", "suffix", "line22_prefix", "label_fragments"), [
    ("en", "e", "Line 22.", {
        "22": "split-pension amount for the year",
        "68020": "eligible pension income",
        "68025": "T4A slip",
        "68026": "box 17 of the transferring spouse's",
        "68030": "Number of months married",
        "68040": "total tax deducted from the transferring spouse's",
        "68050": "Line 36. Amount from line 35 multiplied",
        "18": "number of months married or living common-law divided",
        "19": "Enter the amount from line 18",
        "21": "Maximum split-pension amount",
        "37": "Total tax deducted from all of the transferring spouse's",
        "38": "Line 38. Amount from line 36",
        "39": "Line 37 minus line 38",
        "40": "Total tax deducted from all of the receiving spouse's",
        "41": "Line 41. Amount from line 36",
        "42": "Line 40 plus line 41",
        "3": "Line 1 minus line 2",
        "6": "Enter the amount from line 3",
        "8": "Enter whichever is less: line 4 or line 7",
        "9": "Enter the amount from line 2",
        "10": "Enter the amount from line 3",
        "11": "Enter the amount from line 8",
        "12": "Line 10 plus line 11",
        "14": "Enter the amount from line 12",
        "15": "Line 13 minus line 14",
        "16": "Enter whichever is less: line 9 or line 15",
        "17": "Add lines 3, 8, and 16",
        "23": "Amount from line 1",
        "24": "Amount from line 22",
        "25": "Amount from line 8",
        "26": "Amount from line 17",
        "27": "Line 25 divided by line 26",
        "28": "Amount from line 24",
        "31": "Line 23 minus line 30",
        "32": "amount on line 11500 or line 12900",
        "33": "Otherwise, enter the amount from line 30",
        "34": "Line 32 plus line 33",
    }),
    ("fr", "f", "Ligne 22.", {
        "22": "montant de pension fractionné",
        "68020": "revenu de pension admissible",
        "68025": "feuillet T4A",
        "68026": "case 17 des feuillets T4A-RCA",
        "68030": "Nombre de mois",
        "68040": "impôt total retenu à la source",
        "68050": "Ligne 36. Montant de la ligne 35 multiplié",
        "18": "Nombre de mois où vous étiez marié",
        "19": "Inscrivez le montant de la ligne 18",
        "21": "Montant de pension fractionné maximal",
        "37": "Impôt total retenu selon tous les feuillets de renseignements",
        "38": "Ligne 38. Montant de la ligne 36",
        "39": "Ligne 39. Ligne 37 moins ligne 38",
        "40": "Impôt total retenu selon tous les feuillets de renseignements",
        "41": "Ligne 41. Montant de la ligne 36",
        "42": "Ligne 42. Ligne 40 plus ligne 41",
        "3": "Ligne 1 moins ligne 2",
        "6": "Inscrivez le montant de la ligne 3",
        "8": "Inscrivez le montant le moins élevé",
        "9": "Inscrivez le montant de la ligne 2",
        "10": "Inscrivez le montant de la ligne 3",
        "11": "Inscrivez le montant de la ligne 8",
        "12": "Ligne 10 plus ligne 11",
        "14": "Inscrivez le montant de la ligne 12",
        "15": "Ligne 13 moins ligne 14",
        "16": "Inscrivez le montant le moins élevé. Ligne 9 ou ligne 15",
        "17": "Additionnez les lignes 3, 8 et 16",
        "23": "Montant de la ligne 1",
        "24": "Montant de la ligne 22",
        "25": "Montant de la ligne 8",
        "26": "Montant de la ligne 17",
        "27": "Ligne 25 divisée par ligne 26",
        "28": "Montant de la ligne 24",
        "31": "Ligne 23 moins ligne 30",
        "32": "montant à la ligne 11500 ou 12900",
        "33": "Sinon, inscrivez le montant de la ligne 30",
        "34": "Ligne 32 plus ligne 33",
    }),
])
def test_t1032_split_pension_lines_normalize_from_reviewed_source_evidence(
    tmp_path, language, suffix, line22_prefix, label_fragments,
):
    """Normalize the election amount and its two source lines with exact localization."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t1032/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t1032/{language}/t1032-fill-25{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"] = localized["pdf_sha256"]
    value_types = {line: ("integer" if line == "68030" else "decimal")
                   for line in label_fragments}
    assert manifest["mapping_review_evidence"]["source_sha256"] == localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 59
    assert {
        (item["printed_identifier"], item["occurrence"])
        for item in manifest["xfa_field_mappings"]
        if item["identifier_kind"] == "line" and item["printed_identifier"] in {"7", "29"}
    } == {(line, occurrence) for line in ("7", "29") for occurrence in (0, 1)}
    assert {
        (item["identifier_kind"], item["printed_identifier"], item["value_type"])
        for item in manifest["xfa_field_mappings"]
        if item["identifier_kind"] == "line" and item["printed_identifier"] in label_fragments
    } == {("line", line, value_types[line]) for line in label_fragments}
    pdf = ROOT / localized["pdf_path"]

    structural_db = tmp_path / f"t1032-{language}-structural.sqlite"
    intake = ingest_pdf(pdf, manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    targets = {}
    for line, label_fragment in label_fragments.items():
        candidates = [
            item for item in proposal["mappings"]
            if item.get("identifier_kind_candidate") == "line"
            and item.get("printed_identifier_candidate") == line
            and (line != "22" or item["accessible_label"].startswith(line22_prefix))
            and (line != "17" or item["accessible_label"].startswith(
                "Line 17." if language == "en" else "Ligne 17."
            ))
        ]
        assert len(candidates) == 1
        candidate = candidates[0]
        assert candidate["input_type"] == "decimal"
        assert candidate["dataset_match_status"] == "explicit_no_bind"
        assert candidate["pdf_binding_status"] == "unique_canonical_path_candidate"
        assert len(candidate["pdf_binding_candidates"]) == 1
        assert len(candidate["pdf_binding_candidates"][0]["widgets"]) == 1
        assert label_fragment.casefold() in candidate["accessible_label"].casefold()
        targets[line] = candidate

    selected_paths = {item["template_path"] for item in targets.values()}
    decisions = []
    for candidate in proposal["mappings"]:
        if candidate["template_path"] in selected_paths:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "approve",
                "identifier_kind": "line",
                "printed_identifier": candidate["printed_identifier_candidate"],
                "occurrence": 0,
                "value_type": value_types[candidate["printed_identifier_candidate"]],
                "binding_mode": "acroform_only",
            })
        else:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "exclude",
                "rationale": "Outside the reviewed T1032 pension-splitting input slice.",
            })
    fragment = review_xfa_mapping_proposal(
        proposal, "codex-source-evidence-review-2026-10-28", decisions
    )
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / f"t1032-{language}-normalized.sqlite"
    normalized = ingest_pdf(pdf, reviewed_manifest, normalized_db)
    assert normalized["read_ready"] is True
    assert normalized["fill_ready"] is True

    with sqlite3.connect(normalized_db) as db:
        fields = db.execute(
            "SELECT s.printed_identifier,s.occurrence,s.value_type,s.normalization_status,"
            "b.template_path,b.pdf_match_status,l.language,l.description "
            "FROM semantic_fields s JOIN field_bindings b USING(field_id) "
            "JOIN field_localizations l USING(field_id) "
            "WHERE s.form_id='T1032' AND s.edition_id='T1032-2025' "
            "AND s.identifier_kind='line' AND s.printed_identifier IN ("
            + ",".join("?" for _ in label_fragments) + ") "
            "ORDER BY s.printed_identifier,s.occurrence",
            tuple(label_fragments),
        ).fetchall()
        assert len(fields) == 40
        assert {(row[0], row[1]) for row in fields} == {
            (line, occurrence)
            for line in label_fragments
            for occurrence in (
                (0, 1, 2) if line == "17" else
                (0, 1) if line == "22" else (0,)
            )
        }
        assert {row[0] for row in fields} == set(label_fragments)
        assert {row[0]: row[2] for row in fields} == value_types
        assert all(row[3] == "candidate" for row in fields)
        assert all(row[5] == "unique_exact_path" for row in fields)
        assert {row[6] for row in fields} == {language}
        for row in fields:
            expected_label = (
                (f"Amount from line {row[0]}." if language == "en"
                 else f"Montant de la ligne {row[0]}.")
                if row[1] > 0 and row[0] in {"17", "22"}
                else label_fragments[row[0]]
            )
            assert expected_label.casefold() in row[7].casefold()
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values_by_line = {
        "22": "1200.01", "68020": "2200.02", "68025": "33.03",
        "68026": "44.04", "68030": "9", "68040": "55.05", "68050": "66.06",
        "18": "18.01", "19": "19.02", "21": "21.03", "37": "37.04",
        "38": "38.05", "39": "39.06", "40": "40.07", "41": "41.08",
        "42": "42.09",
        "3": "3.10", "6": "6.11", "8": "8.12", "9": "9.13",
        "10": "10.14", "11": "11.15", "12": "12.16", "14": "14.17",
        "15": "15.18", "16": "16.19", "17": "17.20", "23": "23.21",
        "24": "24.22", "25": "25.23", "26": "26.24", "27": "27.25",
        "28": "28.26", "31": "31.27", "32": "32.28", "33": "33.29",
        "34": "34.30",
    }
    values = {
        f"T1032:T1032-2025:line:{line}:0:{value_types[line]}": value
        for line, value in values_by_line.items()
    }
    values.update({
        f"T1032:T1032-2025:line:{line}:{occurrence}:decimal": value
        for line, occurrence, value in (
            ("7", 0, "7.01"), ("7", 1, "7.02"),
            ("29", 0, "29.01"), ("29", 1, "29.02"),
        )
    })
    values_path = tmp_path / f"t1032-{language}-semantic-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"t1032-{language}-semantic-filled.pdf"
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(values_path), "--output", str(output_pdf), "--form", "T1032",
         "--edition", "T1032-2025", "--language", language, "--database", str(normalized_db),
         "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    filled = json.loads(filled_process.stdout)
    assert filled["readback"] == values
    reread_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(normalized_db), "--form", "T1032", "--edition", "T1032-2025",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reread_process.returncode == 0, reread_process.stderr
    reread = json.loads(reread_process.stdout)
    reread_values = {field["field_id"]: field["value"] for field in reread["fields"]}
    assert {field_id: reread_values[field_id] for field_id in values} == values
    reread_fields = {field["field_id"]: field for field in reread["fields"]}
    for line, label_fragment in label_fragments.items():
        field = reread_fields[f"T1032:T1032-2025:line:{line}:0:{value_types[line]}"]
        assert field["value_type"] == value_types[line]
        assert label_fragment.casefold() in field["description"].casefold()
        assert field["evidence"][0]["bbox"]
    for line, occurrence in (("7", 0), ("7", 1), ("29", 0), ("29", 1)):
        field = reread_fields[f"T1032:T1032-2025:line:{line}:{occurrence}:decimal"]
        assert field["evidence"][0]["bbox"]
        assert field["description"].startswith("Line " if language == "en" else "Ligne ")

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        render_fields = [{
            "field_name": reread_fields[field_id]["pdf_field_name"],
            "expected_value": value,
            "page_index": reread_fields[field_id]["evidence"][0]["page_index"],
            "widget_index": reread_fields[field_id]["evidence"][0]["widget_index"],
        } for field_id, value in values.items()]
        render_fields.sort(key=lambda field: (field["page_index"], field["widget_index"]))
        render_json = tmp_path / f"t1032-{language}-semantic-render.json"
        render_json.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            ["npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output_pdf),
             "--fields-json", str(render_json)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])


@pytest.mark.parametrize(("language", "suffix", "label_fragments"), [
    ("en", "e", {"14": "Employment income", "22": "Income tax deducted"}),
    ("fr", "f", {"14": "Revenus d'emploi", "22": "Impôt sur le revenu retenu"}),
])
def test_t4sum_pinned_line_mappings_load_with_localizations_and_bindings(
    tmp_path, language, suffix, label_fragments,
):
    """The complete employer-facing T4 Summary slice enters the normalized catalog."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4sum/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/t4sum/{language}/t4sum-fill-26{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["source_sha256"] == localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 26
    assert manifest["mapping_review_evidence"]["excluded_candidate_count"] == 1
    assert len(manifest["xfa_field_mappings"]) == 26
    mapped_lines = {
        (item["printed_identifier"], item["occurrence"], item["value_type"])
        for item in manifest["xfa_field_mappings"] if item["identifier_kind"] == "line"
    }
    assert mapped_lines == {
        (line, occurrence, value_type)
        for line, value_type in [
            ("14", "decimal"), ("16", "decimal"), ("16A", "decimal"),
            ("18", "decimal"), ("19", "decimal"), ("20", "decimal"),
            ("22", "decimal"), ("27", "decimal"), ("27A", "decimal"),
            ("52", "decimal"), ("74", "identifier"), ("75", "identifier"),
            ("76", "text"), ("78", "text"), ("78", "text"),
            ("80", "decimal"), ("82", "decimal"), ("84", "decimal"),
            ("86", "decimal"), ("88", "integer"),
        ]
        for occurrence in ([0, 1] if line == "78" else [0])
    }
    assert {
        item["semantic_key"] for item in manifest["xfa_field_mappings"]
        if item["identifier_kind"] == "field_key"
    } == {
        "certifier_position", "certification_date", "employer_account_number",
        "employer_name_address", "remittance_difference", "tax_year_reference",
    }

    database = tmp_path / f"t4sum-{language}.sqlite"
    result = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    assert result["read_ready"] is True
    assert result["fill_ready"] is True
    contract = describe_form(database, "T4SUM", language, "T4SUM-2026")
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    with sqlite3.connect(database) as db:
        fields = db.execute(
            "SELECT s.identifier_kind,s.printed_identifier,s.occurrence,"
            "s.value_type,s.normalization_status,l.language,l.description,"
            "b.dataset_match_status,b.pdf_match_status "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b USING(field_id,sha256) "
            "WHERE s.form_id='T4SUM' AND s.edition_id='T4SUM-2026'",
        ).fetchall()
        assert len(fields) == 26
        line_rows = [row for row in fields if row[0] == "line"]
        assert {(row[1], row[2]) for row in line_rows} == {
            (line, occurrence) for line in
            ("14", "16", "16A", "18", "19", "20", "22", "27", "27A",
             "52", "74", "75", "76", "78", "80", "82", "84", "86", "88")
            for occurrence in ([0, 1] if line == "78" else [0])
        }
        assert {row[1] for row in fields if row[0] == "field_key"} == {
            "certifier_position", "certification_date", "employer_account_number",
            "employer_name_address", "remittance_difference", "tax_year_reference",
        }
        assert all(row[4] == "candidate" and row[5] == language for row in fields)
        assert all(row[8] == "unique_exact_path" for row in fields)
        assert {row[7] for row in fields} == {"unique_name_candidate", "explicit_no_bind"}
        for row in fields:
            if row[0] == "line" and row[1] in label_fragments:
                assert row[3] == "decimal"
                assert label_fragments[row[1]].casefold() in row[6].casefold()
        assert db.execute(
            "SELECT count(*) FROM field_bindings WHERE sha256=? "
            "AND template_path LIKE '%AmountEnclosed%'",
            (localized["pdf_sha256"],),
        ).fetchone() == (0,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values = {}
    for mapping in manifest["xfa_field_mappings"]:
        identity = (mapping["semantic_key"] if mapping["identifier_kind"] == "field_key"
                    else mapping["printed_identifier"])
        field_id = (
            f"T4SUM:T4SUM-2026:{mapping['identifier_kind']}:{identity}:"
            f"{mapping.get('occurrence', 0)}:{mapping['value_type']}"
        )
        values[field_id] = {
            "decimal": "123.45", "integer": "3", "identifier": "123456789",
            "text": "Synthetic value", "date": "2026-04-21",
        }[mapping["value_type"]]
    values_path = tmp_path / f"t4sum-{language}-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output_pdf = tmp_path / f"t4sum-{language}-semantic-filled.pdf"
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template",
         str(ROOT / localized["pdf_path"]), "--values", str(values_path),
         "--output", str(output_pdf), "--form", "T4SUM", "--edition", "T4SUM-2026",
         "--language", language, "--database", str(database), "--artifact-sha256",
         localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    filled = json.loads(filled_process.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    reread_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(database), "--form", "T4SUM", "--edition", "T4SUM-2026",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reread_process.returncode == 0, reread_process.stderr
    reread = json.loads(reread_process.stdout)
    reread_values = {field["field_id"]: field["value"] for field in reread["fields"]}
    assert {field_id: reread_values[field_id] for field_id in values} == values


@pytest.mark.parametrize((
    "form_id", "language", "suffix", "line", "label_fragment", "binding_mode",
    "binding_status", "pdf_match_status",
), [
    ("T4ASUM", "en", "25e", "048", "Fees for services", "acroform_only",
     "candidate_acroform_only", "unique_exact_path"),
    ("T4ASUM", "fr", "25f", "048", "Honoraires ou autres sommes pour services rendus",
     "acroform_only", "candidate_acroform_only", "unique_exact_path"),
    ("T5SUM", "en", "26e", "10", "Actual amount of dividends other than eligible dividends",
     "xfa_dataset", "candidate", "unique_exact_path"),
    ("T5SUM", "fr", "26f", "10", "Montant réel des dividendes autres que des dividendes déterminés",
     "xfa_dataset", "candidate", "unique_exact_path"),
])
def test_employer_summary_pinned_line_mapping_loads_into_normalized_catalog(
    tmp_path, form_id, language, suffix, line, label_fragment, binding_mode,
    binding_status, pdf_match_status,
):
    """T4A and T5 summary lines retain exact localized source identity."""
    source = json.loads(
        (ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest_path = (
        ROOT / f"data/sources/t1-inputs/{form_id.lower()}/{language}/"
        f"{form_id.lower()}-fill-{suffix}.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["source_sha256"] == localized["pdf_sha256"]
    if form_id == "T4ASUM":
        assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 32
        mappings = [item for item in manifest["xfa_field_mappings"]
                    if item.get("printed_identifier") == line]
        assert len(mappings) == 1
        mapping = mappings[0]
    else:
        assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 29
        mappings = [item for item in manifest["xfa_field_mappings"]
                    if item.get("printed_identifier") == line]
        assert len(mappings) == 1
        mapping = mappings[0]
    assert (mapping["identifier_kind"], mapping["printed_identifier"], mapping["value_type"]) == (
        "line", line, "decimal"
    )
    assert mapping["binding_mode"] == binding_mode

    database = tmp_path / f"{form_id}-{language}.sqlite"
    result = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    assert result["read_ready"] is True
    assert result["fill_ready"] is True
    contract = describe_form(database, form_id, language, manifest["edition"])
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT s.printed_identifier,s.value_type,s.normalization_status,"
            "l.language,l.description,b.binding_status,b.dataset_match_status,b.pdf_match_status "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b USING(field_id,sha256) "
            "WHERE s.form_id=? AND s.identifier_kind='line' AND s.printed_identifier=?",
            (form_id, line),
        ).fetchone()
        assert row is not None
        assert row[:3] == (line, "decimal", "candidate")
        assert row[3] == language and label_fragment in row[4]
        assert row[5] == binding_status
        assert row[6] == ("explicit_no_bind" if binding_mode == "acroform_only"
                          else "unique_name_candidate")
        assert row[7] == pdf_match_status
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_t4asum_all_reviewed_semantic_fields_roundtrip(tmp_path, language, suffix):
    """Every T4A Summary employer field roundtrips by normalized field identity."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4asum/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest = json.loads((
        ROOT / f"data/sources/t1-inputs/t4asum/{language}/t4asum-fill-{suffix}.manifest.json"
    ).read_text(encoding="utf-8"))
    assert manifest["sha256"] == localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 32
    assert manifest["mapping_review_evidence"]["excluded_candidate_count"] == 1
    assert len(manifest["xfa_field_mappings"]) == 32
    assert any(
        mapping.get("semantic_key") == "certifier_position"
        and mapping["input_type"] == "date" and mapping["value_type"] == "text"
        for mapping in manifest["xfa_field_mappings"]
    )
    assert any(
        mapping.get("semantic_key") == "reporting_year_suffix"
        and mapping["value_type"] == "integer"
        and mapping["binding_mode"] == "acroform_only"
        for mapping in manifest["xfa_field_mappings"]
    )

    database = tmp_path / f"t4asum-{language}.sqlite"
    result = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    assert result["read_ready"] is True
    assert result["fill_ready"] is True
    contract = describe_form(database, "T4ASUM", language, "T4ASUM-2025")
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    with sqlite3.connect(database) as db:
        bindings = db.execute(
            "SELECT s.identifier_kind,s.printed_identifier,s.occurrence,s.value_type,"
            "s.normalization_status,l.language,l.description,b.dataset_match_status,"
            "b.pdf_match_status,b.template_path "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b USING(field_id,sha256) "
            "WHERE s.form_id='T4ASUM' AND s.edition_id='T4ASUM-2025'",
        ).fetchall()
        assert len(bindings) == 32
        assert all(row[4] == "candidate" and row[5] == language for row in bindings)
        assert all(row[8] == "unique_exact_path" for row in bindings)
        assert {row[7] for row in bindings} == {"unique_name_candidate", "explicit_no_bind"}
        assert not any("AmountEnclosed" in row[9] for row in bindings)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values = {}
    for mapping in manifest["xfa_field_mappings"]:
        identity = (mapping["semantic_key"] if mapping["identifier_kind"] == "field_key"
                    else mapping["printed_identifier"])
        field_id = (
            f"T4ASUM:T4ASUM-2025:{mapping['identifier_kind']}:{identity}:"
            f"{mapping.get('occurrence', 0)}:{mapping['value_type']}"
        )
        values[field_id] = {
            "decimal": "234.56", "integer": "3", "identifier": "123456789",
            "text": "Synthetic value", "date": "2026-04-21",
        }[mapping["value_type"]]
    values_path = tmp_path / f"t4asum-{language}-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t4asum-{language}-semantic-filled.pdf"
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template",
         str(ROOT / localized["pdf_path"]), "--values", str(values_path),
         "--output", str(output), "--form", "T4ASUM", "--edition", "T4ASUM-2025",
         "--language", language, "--database", str(database), "--artifact-sha256",
         localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    filled = json.loads(filled_process.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    read_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output),
         "--database", str(database), "--form", "T4ASUM", "--edition", "T4ASUM-2025",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read_process.returncode == 0, read_process.stderr
    readback = json.loads(read_process.stdout)
    returned = {field["field_id"]: field["value"] for field in readback["fields"]}
    assert {field_id: returned[field_id] for field_id in values} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "26e"), ("fr", "26f")])
def test_t5sum_supported_semantic_fields_roundtrip(tmp_path, language, suffix):
    """The T5 Summary's uniquely bound data slice roundtrips by semantic ID."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t5sum/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    manifest = json.loads((
        ROOT / f"data/sources/t1-inputs/t5sum/{language}/t5sum-fill-{suffix}.manifest.json"
    ).read_text(encoding="utf-8"))
    assert manifest["sha256"] == localized["pdf_sha256"]
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 29
    assert manifest["mapping_review_evidence"]["approved_repeated_checkbox_group_count"] == 2
    assert manifest["mapping_review_evidence"]["excluded_candidate_count"] == 1
    assert len(manifest["xfa_field_mappings"]) == 29
    assert len(manifest["xfa_repeated_checkbox_group_mappings"]) == 2
    assert {item["printed_identifier"] for item in manifest["xfa_field_mappings"]
            if item["identifier_kind"] == "line"} == {
        "10", "11", "12", "13", "14", "15", "16", "17", "18", "19",
        "24", "25", "26", "31", "32", "33", "41", "42",
    }
    mapped_paths = {item["template_path"] for item in manifest["xfa_field_mappings"]}
    position_path = "form1.Page1.Certification.Position.Position"
    position_mapping = next(item for item in manifest["xfa_field_mappings"]
                            if item["template_path"] == position_path)
    assert position_mapping["identifier_kind"] == "field_key"
    assert position_mapping["semantic_key"] == "certification_position"
    assert position_mapping["value_type"] == "text"
    assert position_mapping["binding_mode"] == "acroform_only"
    assert {
        "form1.Page1.ContactPerson.Line41.Line41",
        "form1.Page1.Additional.Additional_CheckBox",
    } <= mapped_paths
    assert {mapping["semantic_key"] for mapping in manifest["xfa_repeated_checkbox_group_mappings"]} == {
        "previous_t5_information_return_filed", "correspondence_language",
    }
    assert all(mapping["value_type"] == "enum" and mapping["binding_mode"] == "xfa_dataset"
               for mapping in manifest["xfa_repeated_checkbox_group_mappings"])
    assert all([option["option_value"] for option in mapping["options"]] == ["1", "2"]
               for mapping in manifest["xfa_repeated_checkbox_group_mappings"])

    database = tmp_path / f"t5sum-{language}.sqlite"
    result = ingest_pdf(ROOT / localized["pdf_path"], manifest, database)
    assert result["read_ready"] is True
    assert result["fill_ready"] is True
    contract = describe_form(database, "T5SUM", language, "T5SUM-2026")
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 31
    for drift_key, change, message in (
        ("excluded_widget_names", lambda names: names[:-1], "excluded widget names"),
        ("excluded_xfa_statuses", lambda statuses: {**statuses, next(iter(statuses)): "wrong"},
         "excluded XFA status evidence"),
    ):
        drifted = {**manifest, "capability_scope": {
            **manifest["capability_scope"],
            drift_key: change(manifest["capability_scope"][drift_key]),
        }}
        with pytest.raises(ValueError, match=message):
            ingest_pdf(ROOT / localized["pdf_path"], drifted,
                       tmp_path / f"t5sum-{language}-{drift_key}-drift.sqlite")
    drifted_group = json.loads(json.dumps(manifest))
    drifted_group["xfa_repeated_checkbox_group_mappings"][0]["dataset_path"] = "form1.WrongChoiceNode"
    with pytest.raises(ValueError, match="pinned XFA dataset binding"):
        ingest_pdf(
            ROOT / localized["pdf_path"], drifted_group,
            tmp_path / f"t5sum-{language}-wrong-choice-dataset.sqlite",
        )
    with sqlite3.connect(database) as db:
        bindings = db.execute(
            "SELECT s.identifier_kind,s.printed_identifier,s.occurrence,s.value_type,"
            "s.normalization_status,l.language,l.description,b.dataset_match_status,"
            "b.pdf_match_status,b.template_path "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b USING(field_id,sha256) "
            "WHERE s.form_id='T5SUM' AND s.edition_id='T5SUM-2026' "
            "AND s.method_version='manifest-xfa-field-mappings-v2'",
        ).fetchall()
        assert len(bindings) == 29
        assert all(row[4] == "candidate" and row[5] == language for row in bindings)
        assert all(row[7] == (
            "unmapped" if row[9] in {
                position_path, "form1.Page1.ContactPerson.Line41.Line41",
            } else "unique_name_candidate"
        ) and row[8] == "unique_exact_path" for row in bindings)
        grouped = db.execute(
            "SELECT s.field_id,b.template_path,b.dataset_path_candidate,b.dataset_match_status,"
            "b.pdf_match_status,count(DISTINCT bw.widget_index) "
            "FROM semantic_fields s JOIN field_bindings b ON b.field_id=s.field_id "
            "JOIN field_binding_widgets bw ON bw.field_id=b.field_id AND bw.sha256=b.sha256 "
            "WHERE s.form_id='T5SUM' AND s.edition_id='T5SUM-2026' "
            "AND s.method_version='manifest-checkbox-choice-groups-v2' "
            "GROUP BY s.field_id,b.template_path,b.dataset_path_candidate,b.dataset_match_status,b.pdf_match_status",
        ).fetchall()
        assert len(grouped) == 2
        assert all(row[2] in {"form1.Filing_CheckBox", "form1.Language_CheckBox"}
                   and row[3] == "unique_name_candidate"
                   and row[4] == "verified_checkbox_group" and row[5] == 2 for row in grouped)
        assert db.execute(
            "SELECT count(*) FROM field_options WHERE sha256=? AND mapping_status='verified_widget_order_label'",
            (localized["pdf_sha256"],),
        ).fetchone() == (4,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    values = {}
    for mapping in manifest["xfa_field_mappings"]:
        identity = (mapping["semantic_key"] if mapping["identifier_kind"] == "field_key"
                    else mapping["printed_identifier"])
        field_id = (
            f"T5SUM:T5SUM-2026:{mapping['identifier_kind']}:{identity}:"
            f"{mapping.get('occurrence', 0)}:{mapping['value_type']}"
        )
        semantic_key = mapping.get("semantic_key")
        if semantic_key == "program_account_number": value = "123456789RP0001"
        elif semantic_key == "additional_t5_summary": value = True
        elif semantic_key == "certification_date": value = "2026-04-21"
        elif semantic_key == "payer_address_line_1": value = "123 Main St"
        elif semantic_key == "payer_address_line_2": value = "Suite 10"
        elif semantic_key == "payer_city": value = "Ottawa"
        elif semantic_key == "payer_name": value = "Example Corp"
        elif semantic_key == "payer_postal_code": value = "K1A 0B1"
        elif semantic_key == "payer_province_territory": value = "ON"
        elif semantic_key == "information_return_year": value = "2026"
        elif semantic_key == "certification_position": value = "Director of Finance"
        elif mapping.get("printed_identifier") in {"41", "42"}: value = "Example Contact" if mapping["printed_identifier"] == "41" else "6135550123"
        else:
            value = {"decimal": "345.67", "integer": "3"}[mapping["value_type"]]
        values[field_id] = value
    for mapping in manifest["xfa_repeated_checkbox_group_mappings"]:
        field_id = (
            f"T5SUM:T5SUM-2026:field_key:{mapping['semantic_key']}:"
            f"{mapping['occurrence']}:enum"
        )
        # The saved XFA values are 1/2; localized labels in field_options keep
        # their Yes/No and English/French meanings for the selected choice.
        values[field_id] = "1"
    values_path = tmp_path / f"t5sum-{language}-values.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t5sum-{language}-semantic-filled.pdf"
    filled_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template",
         str(ROOT / localized["pdf_path"]), "--values", str(values_path),
         "--output", str(output), "--form", "T5SUM", "--edition", "T5SUM-2026",
         "--language", language, "--database", str(database), "--artifact-sha256",
         localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled_process.returncode == 0, filled_process.stderr
    filled = json.loads(filled_process.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    read_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output),
         "--database", str(database), "--form", "T5SUM", "--edition", "T5SUM-2026",
         "--language", language, "--artifact-sha256", localized["pdf_sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read_process.returncode == 0, read_process.stderr
    readback = json.loads(read_process.stdout)
    returned = {field["field_id"]: field["value"] for field in readback["fields"]}
    assert {field_id: returned[field_id] for field_id in values} == values
    account_field = next(
        field_id for field_id in values if ":program_account_number:" in field_id
    )
    invalid_output = tmp_path / f"t5sum-{language}-invalid-business-number.pdf"
    with pytest.raises(ValueError, match="9 digits, 2 letters, and 4 digits"):
        fill_form(
            ROOT / localized["pdf_path"], {account_field: "1234567891P0001"},
            invalid_output, database, "T5SUM", "T5SUM-2026", language,
            localized["pdf_sha256"],
        )
    assert not invalid_output.exists()


def test_draft_xfa_mapping_proposal_cli_is_review_only_and_schema_valid(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH301/en"
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "proposal.sqlite"
    ingested = ingest_pdf(pdf_path, manifest, database)
    assert ingested["has_xfa"] is True
    assert ingested["read_ready"] is False

    with sqlite3.connect(database) as db:
        before = db.execute("select count(*) from semantic_fields").fetchone()[0]
    output = tmp_path / "proposals.json"
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-xfa-mappings",
         "--database", str(database), "--sha256", manifest["sha256"],
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    proposal = json.loads(output.read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "cra_forms/schemas/xfa-mapping-proposal.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(proposal, schema)

    assert proposal["operation"] == "draft_xfa_mapping_proposal"
    assert proposal["artifact"]["form_id"] == "T2SCH301"
    assert proposal["source_sha256"] == manifest["sha256"]
    assert proposal["counts"] == {
        "xfa_fields": 12,
        "mapping_candidates": 10,
        "excluded_controls": 2,
        "unique_pdf_binding_candidates": 10,
        "exact_path_pdf_bindings": 9,
        "nested_path_pdf_bindings": 1,
        "unresolved_pdf_binding_candidates": 0,
    }
    assert proposal["semantic_mappings_created"] is False
    assert proposal["writable"] is False
    assert all(field["review_status"] == "review_required" and field["writable"] is False
               for field in proposal["mappings"])
    line120 = next(field for field in proposal["mappings"]
                   if field["printed_identifier_candidate"] == "120")
    assert line120["value_type_candidate"] == "decimal"
    assert any(field["pdf_binding_status"] == "unique_nested_path_candidate"
               for field in proposal["mappings"])
    assert line120["nearby_page_text_candidates"]
    assert all(item["distance_points"] <= 48
               for item in line120["nearby_page_text_candidates"])
    assert all(item["coordinate_space"] == "pymupdf_page_top_left_points"
               for item in line120["nearby_page_text_candidates"])
    assert line120["nearby_page_text_candidates"] == sorted(
        line120["nearby_page_text_candidates"], key=lambda item: item["distance_points"]
    )

    with sqlite3.connect(database) as db:
        after = db.execute("select count(*) from semantic_fields").fetchone()[0]
    assert after == before


def test_unlabeled_t2_schedule14_cells_include_nearby_printed_text_evidence(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH14/en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(
        manifest_path.name.removesuffix(".manifest.json") + ".pdf"
    )
    database = tmp_path / "schedule14-structural.sqlite"
    result = ingest_pdf(pdf_path, manifest, database)
    assert result["has_xfa"] is True
    assert result["read_ready"] is False

    proposal = draft_xfa_mapping_proposal(database, manifest["sha256"])
    assert proposal["counts"]["mapping_candidates"] == 108
    candidate = next(
        item for item in proposal["mappings"]
        if item["accessible_label"] == "Cell3"
        and any(span["text"] == "Royalties"
                for span in item["nearby_page_text_candidates"])
    )
    nearby_text = {span["text"] for span in candidate["nearby_page_text_candidates"]}
    assert "300" in nearby_text
    assert "Royalties" in nearby_text
    assert any(
        item["printed_identifier_text_candidate"] == "300"
        and item["localized_label_text_candidate"] == "Royalties"
        and item["review_status"] == "review_required"
        for item in candidate["page_text_identity_candidates"]
    )
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False
    assert proposal["semantic_mappings_created"] is False

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM semantic_fields").fetchone()[0] == 0


def test_xfa_mapping_queue_batches_catalogued_artifacts_without_promoting_them(tmp_path):
    database = tmp_path / "queue.sqlite"
    manifests = []
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed/T2SCH301" / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Start from structural evidence only, as the batch stage does for new forms.
        manifest = {key: value for key, value in manifest.items()
                    if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
        ingest_pdf(pdf_path, manifest, database)
        manifests.append(manifest)

    with sqlite3.connect(database) as db:
        before = {
            table: db.execute(f"select count(*) from {table}").fetchone()[0]
            for table in ("semantic_fields", "edition_capabilities")
        }

    output_dir = tmp_path / "review-queue"
    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-xfa-mapping-queue",
         "--database", str(database), "--output-dir", str(output_dir)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads((output_dir / "index.json").read_text(encoding="utf-8"))
    summary = json.loads(command.stdout)

    assert result["status"] == "review_required"
    assert result["counts"]["xfa_artifacts"] == 2
    assert result["counts"]["proposals_written"] == 2
    assert result["counts"]["failed"] == 0
    assert result["counts"]["mapping_candidates"] == 20
    assert result["semantic_mappings_created"] is False
    assert result["capabilities_promoted"] is False
    assert summary["counts"] == result["counts"]
    assert (output_dir / "index.json").is_file()
    assert {item["language"] for item in result["artifacts"]} == {"en", "fr"}
    for item in result["artifacts"]:
        proposal = json.loads((output_dir / item["proposal"]).read_text(encoding="utf-8"))
        assert proposal["source_sha256"] == item["sha256"]
        assert proposal["semantic_mappings_created"] is False
        assert all(candidate["review_status"] == "review_required"
                   and candidate["writable"] is False for candidate in proposal["mappings"])

    with sqlite3.connect(database) as db:
        after = {
            table: db.execute(f"select count(*) from {table}").fetchone()[0]
            for table in before
        }
    assert after == before


@pytest.mark.parametrize("language", ["en", "fr"])
def test_unreviewed_xfa_pdf_can_be_structurally_read_without_llm(tmp_path, language):
    source = ROOT / "data/sources/t2-indexed/T2SCH301" / language
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "unreviewed-read.sqlite"
    ingest_result = ingest_pdf(pdf_path, manifest, database)
    assert ingest_result["read_ready"] is False

    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        field = dict(db.execute(
            "SELECT template_path, dataset_path_candidate, accessible_label, input_type "
            "FROM xfa_fields WHERE template_path LIKE '%BusinessNumber' "
            "AND dataset_match_status='unique_name_candidate' LIMIT 1"
        ).fetchone())
    assert field["dataset_path_candidate"]
    assert field["accessible_label"]

    # Fill by the exact raw XFA path and exercise the public fill/readback path.
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({field["template_path"]: "123456789RC0001"}), encoding="utf-8")
    completed_pdf = tmp_path / "completed.pdf"
    fill_command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf_path),
         "--values", str(values_path), "--output", str(completed_pdf),
         "--form", manifest["form_id"], "--edition", manifest["edition"],
         "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert fill_command.returncode == 0, fill_command.stderr
    fill_result = json.loads(fill_command.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert fill_result["readback"] == {field["template_path"]: "123456789RC0001"}

    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(completed_pdf),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads(command.stdout)

    assert result["status"] == "partial"
    assert result["coverage"]["read_capability_status"] == "unsupported_xfa"
    extracted = next(item for item in result["fields"] if item["field_id"] == field["template_path"])
    assert extracted["description"] == field["accessible_label"]
    assert extracted["value_type"] == field["input_type"]
    assert extracted["value"] == "123456789RC0001"
    assert extracted["value_status"] == "present"
    assert extracted["dataset_path"] == field["dataset_path_candidate"]
    assert extracted["evidence"]
    assert extracted["evidence"][0]["bbox"]


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_unreviewed_t1_schedule3_field_can_be_described_filled_and_read_back(
    tmp_path, language, suffix,
):
    manifest_path = ROOT / f"data/sources/t1-ontario/5000-s3-fill-25{suffix}.manifest.json"
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / f"t1-schedule3-{language}.sqlite"
    ingest_result = ingest_pdf(pdf_path, manifest, database)
    assert ingest_result["read_ready"] is False

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe", "--form", "5000-S3",
         "--edition", manifest["edition"], "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    candidate = next(
        field for field in contract["semantic_fields"]
        if field["field_id"].endswith("transaction_detail:qualified_shares_name:text")
    )
    assert candidate["value_type"] == "text"
    assert candidate["description"]

    values_path = tmp_path / f"t1-values-{language}.json"
    values_path.write_text(json.dumps({candidate["field_id"]: "Acme Corporation"}), encoding="utf-8")
    output_pdf = tmp_path / f"t1-filled-{language}.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf_path),
         "--values", str(values_path), "--output", str(output_pdf),
         "--form", manifest["form_id"], "--edition", manifest["edition"],
         "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert fill_result["readback"] == {candidate["field_id"]: "Acme Corporation"}

    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    read_result = json.loads(read.stdout)
    assert read_result["coverage"]["read_capability_status"] == "unsupported_xfa"
    extracted = next(field for field in read_result["fields"]
                     if field["field_id"] == candidate["field_id"])
    assert extracted["value"] == "Acme Corporation"
    assert extracted["value_status"] == "present"
    assert extracted["description"] == candidate["description"]
    assert extracted["evidence"]
    assert extracted["evidence"][0]["bbox"]


@pytest.mark.parametrize(("form_id", "template_path"), [
    ("T2SCH346", "form1.Page1.Prt1_SF.Higher_rate_sf.Amt_1G"),
    ("T2SCH322", "form1.Page3.P3.ID_2B_sf.Amt_3C_Inst_1"),
])
def test_unreadable_xfa_dataset_path_does_not_abort_other_fields(
    tmp_path, form_id, template_path,
):
    source = ROOT / "data/sources/t2-indexed" / form_id / "en"
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / f"{form_id}.sqlite"
    ingest_pdf(pdf_path, manifest, database)

    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf_path),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads(command.stdout)
    assert result["fields"]
    failed_field = next(field for field in result["fields"]
                        if field["template_path"] == template_path)
    assert failed_field["value"] is None
    assert failed_field["value_status"] == "dataset_value_unavailable"
    assert failed_field["checks"][0]["code"] == "xfa_dataset_read_failed"
    assert "missing or ambiguous" in failed_field["checks"][0]["detail"]
    assert result["status"] == "partial"
    assert result["coverage"]["read_capability_status"] == "unsupported_xfa"
    assert any(
        field["field_id"] != failed_field["field_id"]
        and field["value_status"] in {"blank", "present"}
        for field in result["fields"]
    )


def test_draft_xfa_type_and_binding_candidates_match_schedule88_reviewed_contract(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH88/en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "schedule88-proposal.sqlite"
    ingest_pdf(pdf_path, manifest, database)

    proposal = draft_xfa_mapping_proposal(database, manifest["sha256"])
    schema = json.loads((ROOT / "cra_forms/schemas/xfa-mapping-proposal.schema.json").read_text())
    jsonschema.validate(proposal, schema)
    declared_types = {
        item["template_path"]: item["value_type"]
        for item in manifest["xfa_field_mappings"]
    }
    proposed_types = {
        item["template_path"]: item["value_type_candidate"]
        for item in proposal["mappings"]
    }
    assert proposed_types == declared_types
    assert proposal["counts"]["mapping_candidates"] == 10
    assert proposal["counts"]["unique_pdf_binding_candidates"] == 10
    assert proposal["counts"]["nested_path_pdf_bindings"] == 1
    assert proposal["semantic_mappings_created"] is False


def test_draft_xfa_value_types_align_across_t2_schedule301_languages(tmp_path):
    database = tmp_path / "schedule301-bilingual.sqlite"
    proposals = {}
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed/T2SCH301" / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
        ingest_pdf(pdf_path, manifest, database)
        proposals[language] = draft_xfa_mapping_proposal(database, manifest["sha256"])

    english = {item["template_path"]: item["value_type_candidate"]
               for item in proposals["en"]["mappings"]}
    french = {item["template_path"]: item["value_type_candidate"]
              for item in proposals["fr"]["mappings"]}
    assert english == french
    assert len(english) == 10
    line120 = next(item for item in proposals["fr"]["mappings"]
                   if item["printed_identifier_candidate"] == "120")
    assert line120["value_type_candidate"] == "decimal"


def test_reviewed_xfa_proposal_cli_emits_ingestible_manifest_fragment(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH88/en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    proposal_db = tmp_path / "proposal.sqlite"
    ingest_pdf(pdf_path, manifest, proposal_db)
    proposal = draft_xfa_mapping_proposal(proposal_db, manifest["sha256"])
    proposal_path = tmp_path / "proposal.json"
    proposal_path.write_text(json.dumps(proposal), encoding="utf-8")

    reviewed_by_path = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    decisions = []
    for index, candidate in enumerate(proposal["mappings"]):
        expected = reviewed_by_path[candidate["template_path"]]
        decision = {
            "template_path": candidate["template_path"],
            "decision": "approve",
            "value_type": expected["value_type"],
        }
        if index == 0:
            # Exercise the printed-box identifier path through review and ingest.
            decision.update(identifier_kind="box", printed_identifier="A1", occurrence=0)
        else:
            decision["semantic_key"] = expected["semantic_key"]
        decisions.append(decision)
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({"reviewer": "test-reviewer", "decisions": decisions}),
                           encoding="utf-8")
    fragment_path = tmp_path / "manifest-fragment.json"
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--output", str(fragment_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    assert fragment["approved_mapping_count"] == 10
    assert fragment["applied_to_catalog"] is False
    assert fragment["capability_promoted"] is False

    # The reviewer command can merge only matching, hash-pinned decisions into a
    # manifest that is immediately consumable by the normal ingestion CLI.
    reviewed_manifest_path = tmp_path / "reviewed.manifest.json"
    merged = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--manifest-input", str(manifest_path), "--output", str(reviewed_manifest_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert merged.returncode == 0, merged.stderr
    reviewed_manifest = json.loads(reviewed_manifest_path.read_text(encoding="utf-8"))
    assert reviewed_manifest["mapping_review_evidence"]["reviewer"] == "test-reviewer"
    assert len(reviewed_manifest["xfa_field_mappings"]) == 10

    mismatched_manifest_path = tmp_path / "mismatched.manifest.json"
    mismatched_manifest = {**manifest, "sha256": "0" * 64}
    mismatched_manifest_path.write_text(json.dumps(mismatched_manifest), encoding="utf-8")
    rejected_output = tmp_path / "must-not-exist.manifest.json"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--manifest-input", str(mismatched_manifest_path), "--output", str(rejected_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert "artifact identity does not match" in rejected.stderr
    assert not rejected_output.exists()

    reviewed_database = tmp_path / "reviewed.sqlite"
    ingested = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(reviewed_manifest_path),
         "--pdf", str(pdf_path), "--database", str(reviewed_database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ingested.returncode == 0, ingested.stderr
    ingest_result = json.loads(ingested.stdout)
    assert ingest_result["read_ready"] is True
    assert ingest_result["fill_ready"] is True
    contract = describe_form(reviewed_database, "T2SCH88", "en", manifest["edition"])
    assert len(contract["semantic_fields"]) == 10
    assert any(field["field_id"].endswith(":box:A1:0:" + field["value_type"])
               for field in contract["semantic_fields"])


def test_bilingual_reuse_suggests_source_reviewed_meaning_for_exact_target_paths(tmp_path):
    source_path = next((ROOT / "data/sources/t2-indexed/T2SCH88/en").glob("*.manifest.json"))
    target_path = next((ROOT / "data/sources/t2-indexed/T2SCH88/fr").glob("*.manifest.json"))
    source_manifest = json.loads(source_path.read_text(encoding="utf-8"))
    target_manifest = json.loads(target_path.read_text(encoding="utf-8"))
    source_pdf = source_path.with_name(source_path.name.removesuffix(".manifest.json") + ".pdf")
    target_pdf = target_path.with_name(target_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "bilingual-reuse.sqlite"
    ingest_pdf(source_pdf, source_manifest, database)
    # Keep target semantic mappings out so only target-native structure is proposed.
    target_unmapped = {key: value for key, value in target_manifest.items()
                       if key not in {"xfa_field_mappings", "capability_scope"}}
    target_ingested = ingest_pdf(target_pdf, target_unmapped, database)
    assert target_ingested["read_ready"] is False
    source_proposal = draft_xfa_mapping_proposal(database, source_manifest["sha256"])
    target_proposal = draft_xfa_mapping_proposal(database, target_manifest["sha256"])
    source_proposal_path = tmp_path / "source-proposal.json"
    source_proposal_path.write_text(json.dumps(source_proposal), encoding="utf-8")
    proposal_path = tmp_path / "target-proposal.json"
    proposal_path.write_text(json.dumps(target_proposal), encoding="utf-8")
    output_path = tmp_path / "reuse-suggestions.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-xfa-reuse",
         "--source-manifest", str(source_path), "--target-proposal", str(proposal_path),
         "--source-proposal", str(source_proposal_path),
         "--output", str(output_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["status"] == "review_required"
    assert result["semantic_mappings_created"] is False
    assert result["capability_promoted"] is False
    assert result["counts"] == {"mapping_suggestions": 10, "unresolved_candidates": 0}
    assert {item["suggested_semantic_key"] for item in result["suggestions"]} == {
        item["semantic_key"] for item in source_manifest["xfa_field_mappings"]
    }
    assert sum(item["match_method"] == "unique_same_page_widget_geometry"
               for item in result["suggestions"]) == 7
    assert all(item["source_template_path"] != item["template_path"]
               for item in result["suggestions"]
               if item["match_method"] == "unique_same_page_widget_geometry")
    assert all(item.get("geometry_max_edge_delta_points", 0) <= 10
               for item in result["suggestions"])
    assert all(item["review_status"] == "review_required" for item in result["suggestions"])
    assert all(item["target_accessible_label"] for item in result["suggestions"])

    # Explicit reviewer acceptance feeds the ordinary manifest and capability gate.
    review_path = tmp_path / "accepted-reuse.json"
    review_path.write_text(json.dumps({
        "reviewer": "bilingual-review-test",
        "decisions": [item["review_decision_candidate"] for item in result["suggestions"]],
    }), encoding="utf-8")
    fragment_path = tmp_path / "reviewed-fragment.json"
    reviewed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--output", str(fragment_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reviewed.returncode == 0, reviewed.stderr
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    reviewed_manifest = {**target_manifest, "xfa_field_mappings": fragment["xfa_field_mappings"]}
    final_database = tmp_path / "promoted-french.sqlite"
    result_ingest = ingest_pdf(target_pdf, reviewed_manifest, final_database)
    assert result_ingest["read_ready"] is True
    assert result_ingest["fill_ready"] is True

    contract = describe_form(final_database, "T2SCH88", "fr", target_manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 10
    assert all(field["description"].startswith(("Nom", "Numéro", "Fin", "Quel", "Combien", "Adresse"))
               for field in fields)
    values_by_key = {
        "business_number": "123456789RC0001", "corporation_name": "Société Exemple",
        "tax_year_end": "2025-12-31", "internet_revenue_percentage": "12.34",
        "income_earning_website_count": "7",
        **{f"website_address_{index}": f"https://exemple{index}.test" for index in range(1, 6)},
    }
    values = {field["field_id"]: values_by_key[field["printed_identifier"]] for field in fields}
    output_pdf = tmp_path / "schedule88-fr-filled.pdf"
    filled = fill_form(target_pdf, values, output_pdf, final_database,
                       "T2SCH88", target_manifest["edition"], "fr")
    assert filled["readback"] == values
    reread = read_form(output_pdf, final_database, "T2SCH88", target_manifest["edition"], "fr")
    assert {field["field_id"]: field["value"] for field in reread["fields"]} == values


def test_schedule301_unmapped_form_flows_through_generic_bilingual_review_pipeline(tmp_path):
    manifests = {}
    pinned_manifests = {}
    pdfs = {}
    for language in ("en", "fr"):
        directory = ROOT / "data/sources/t2-indexed/T2SCH301" / language
        manifest_path = next(directory.glob("*.manifest.json"))
        pinned_manifests[language] = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifests[language] = {
            key: value for key, value in pinned_manifests[language].items()
            if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}
        }
        pdfs[language] = manifest_path.with_name(
            manifest_path.name.removesuffix(".manifest.json") + ".pdf"
        )

    database = tmp_path / "schedule301-structure.sqlite"
    for language in ("en", "fr"):
        ingest_pdf(pdfs[language], manifests[language], database)
    proposals = {
        language: draft_xfa_mapping_proposal(database, manifests[language]["sha256"])
        for language in ("en", "fr")
    }
    assert all(proposal["counts"]["mapping_candidates"] == 10 for proposal in proposals.values())

    en_review = json.loads(
        (ROOT / "specs/evidence/t2sch301-xfa-review-en.json").read_text(encoding="utf-8")
    )
    en_decisions = en_review["decisions"]
    en_decisions_by_path = {item["template_path"]: item for item in en_decisions}
    assert set(en_decisions_by_path) == {item["template_path"] for item in proposals["en"]["mappings"]}
    for candidate in proposals["en"]["mappings"]:
        assert candidate["value_type_candidate"] == en_decisions_by_path[candidate["template_path"]]["value_type"]

    def run_cli(*args: str) -> None:
        completed = subprocess.run(
            [sys.executable, "-m", "cra_forms", *args],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert completed.returncode == 0, completed.stderr

    proposal_paths = {}
    for language in ("en", "fr"):
        proposal_paths[language] = tmp_path / f"{language}-proposal.json"
        proposal_paths[language].write_text(json.dumps(proposals[language]), encoding="utf-8")

    invalid_default_binding = [dict(decision) for decision in en_decisions]
    acroform_decision = next(item for item in invalid_default_binding
                             if item["binding_mode"] == "acroform_only")
    del acroform_decision["binding_mode"]
    with pytest.raises(ValueError, match="unique writable dataset path"):
        review_xfa_mapping_proposal(
            proposals["en"], "schedule301-review", invalid_default_binding,
        )
    en_review_path = tmp_path / "en-review.json"
    en_review_path.write_text(json.dumps(en_review), encoding="utf-8")
    en_fragment_path = tmp_path / "en-fragment.json"
    run_cli("review-xfa-mappings", "--proposal", str(proposal_paths["en"]),
            "--review", str(en_review_path), "--output", str(en_fragment_path))
    en_fragment = json.loads(en_fragment_path.read_text(encoding="utf-8"))
    assert en_fragment["approved_mapping_count"] == 10
    assert en_fragment["excluded_candidate_count"] == 0
    reviewed_en_manifest = {
        **manifests["en"], "xfa_field_mappings": en_fragment["xfa_field_mappings"],
    }
    assert en_fragment["xfa_field_mappings"] == pinned_manifests["en"]["xfa_field_mappings"]
    en_manifest_path = tmp_path / "reviewed-en.manifest.json"
    en_manifest_path.write_text(json.dumps(reviewed_en_manifest), encoding="utf-8")

    source_proposal_path = tmp_path / "reviewed-en-proposal.json"
    source_proposal_path.write_text(json.dumps(proposals["en"]), encoding="utf-8")
    reuse_path = tmp_path / "fr-reuse.json"
    run_cli("suggest-bilingual-xfa-reuse", "--source-manifest", str(en_manifest_path),
            "--source-proposal", str(source_proposal_path),
            "--target-proposal", str(proposal_paths["fr"]), "--output", str(reuse_path))
    reuse = json.loads(reuse_path.read_text(encoding="utf-8"))
    assert reuse["counts"] == {"mapping_suggestions": 10, "unresolved_candidates": 0}
    assert all(item["match_method"] == "exact_template_path" for item in reuse["suggestions"])

    fr_suggestions_by_path = {item["template_path"]: item for item in reuse["suggestions"]}
    fr_review_path = tmp_path / "fr-review.json"
    fr_review_evidence = json.loads(
        (ROOT / "specs/evidence/t2sch301-xfa-review-fr.json").read_text(encoding="utf-8")
    )
    fr_decisions = [item["review_decision_candidate"] for item in reuse["suggestions"]]
    assert fr_decisions == fr_review_evidence["mapping_decisions"]
    fr_review_path.write_text(json.dumps({
        "reviewer": fr_review_evidence["reviewer"],
        "decisions": fr_decisions,
    }), encoding="utf-8")
    fr_fragment_path = tmp_path / "fr-fragment.json"
    run_cli("review-xfa-mappings", "--proposal", str(proposal_paths["fr"]),
            "--review", str(fr_review_path), "--output", str(fr_fragment_path))
    fr_fragment = json.loads(fr_fragment_path.read_text(encoding="utf-8"))
    assert fr_fragment["approved_mapping_count"] == 10
    assert fr_fragment["excluded_candidate_count"] == 0
    assert fr_fragment["xfa_field_mappings"] == pinned_manifests["fr"]["xfa_field_mappings"]

    final_database = tmp_path / "schedule301-reviewed.sqlite"
    final_results = {}
    contracts = {}
    for language in ("en", "fr"):
        fragment = en_fragment if language == "en" else fr_fragment
        capability_scope = pinned_manifests[language]["capability_scope"]
        assert capability_scope["verification_mode"] == "catalog-evidence-v1"
        reviewed_manifest = {
            **manifests[language], "xfa_field_mappings": fragment["xfa_field_mappings"],
            "mapping_review_evidence": pinned_manifests[language]["mapping_review_evidence"],
            "capability_scope": capability_scope,
        }
        final_results[language] = ingest_pdf(pdfs[language], reviewed_manifest, final_database)
        contracts[language] = describe_form(
            final_database, "T2SCH301", language, manifests[language]["edition"],
        )
        assert len(contracts[language]["semantic_fields"]) == 10
        assert final_results[language]["read_ready"] is True
        assert final_results[language]["fill_ready"] is True
        assert contracts[language]["artifacts"][0]["read_status"] == "supported"
        assert contracts[language]["artifacts"][0]["fill_status"] == "supported"
        if language == "en":
            invalid_scope_manifest = dict(reviewed_manifest)
            invalid_scope_manifest["capability_scope"] = {
                **capability_scope, "excluded_widget_reasons": ["semantic_mapping_unreviewed"],
            }
            with pytest.raises(ValueError, match="catalog-evidence capability scope"):
                ingest_pdf(pdfs[language], invalid_scope_manifest, tmp_path / "invalid-scope.sqlite")
        assert {field["printed_identifier"] for field in contracts[language]["semantic_fields"]} == {
            "C", "subtotal_amount", "103", "120", "130", "140", "160",
            "business_number", "corporation_name", "tax_year_end",
        }
    assert final_results["en"]["has_xfa"] is True
    assert final_results["fr"]["has_xfa"] is True

    values_by_key = {
        "C": "10.00", "subtotal_amount": "3.00",
        "103": "100.00", "120": "15.00", "130": "1.00", "140": "2.00", "160": "18.00",
        "business_number": "123456789RC0001",
        "corporation_name": "Example Corporation",
        "tax_year_end": "2025-12-31",
    }
    for language in ("en", "fr"):
        fields = contracts[language]["semantic_fields"]
        values = {field["field_id"]: values_by_key[field["printed_identifier"]] for field in fields}
        output_pdf = tmp_path / f"schedule301-{language}-filled.pdf"
        filled = fill_form(pdfs[language], values, output_pdf, final_database,
                           "T2SCH301", manifests[language]["edition"], language)
        assert filled["readback"] == values
        reread = read_form(output_pdf, final_database, "T2SCH301",
                           manifests[language]["edition"], language)
        assert {field["field_id"]: field["value"] for field in reread["fields"]} == values
