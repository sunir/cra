"""New T2 schedule editions resolve return references and retain metadata evidence."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form
from cra_forms.xfa_runtime import fill_xfa_values


ROOT = Path(__file__).parents[1]
SCHEDULES = ROOT / "data/sources/t2-schedules"


def test_t2sch130_indexed_schedule_read_fill_slice_bilingually(tmp_path):
    """The first index-only T2 schedule has sourced metadata and a working bilingual IO slice."""
    database = tmp_path / "catalog.sqlite"
    for suffix, language, amount in (("e", "en", "1250.75"), ("f", "fr", "2345.67")):
        pdf = SCHEDULES / f"t2sch130-fill-24{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text())
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]

        result = ingest_pdf(pdf, manifest, database)
        assert (result["page_count"], result["widget_count"], result["xfa_field_count"]) == (14, 486, 501)
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH130", language, manifest["edition"])
        assert len(contract["semantic_fields"]) == 466
        notes = {item["rule_kind"]: item for item in contract["rules"]
                 if item["extraction_method"] == "t2-sch130-page-note-spans-v1"}
        assert set(notes) == {f"written_note_{number}" for number in range(1, 5)}
        expected_notes = (
            ("IFE determined as if the description of variable A in the definition of IFE were read without reference to exempt IFE.",
             "Les DIF déterminées comme si la description de l'élément A dans la définition des DIF était lue sans tenir compte des DIF exonérées."),
            ("If no property is left in the class at the end of the year and there is still a positive amount in column 4, you have a terminal loss. If applicable, enter the positive amount from column 4 in column 5.",
             "S'il ne reste aucun bien dans la catégorie à la fin de l'année et qu'il y a encore un montant positif dans la colonne 4, vous avez une perte finale. Le cas échéant, inscrivez le montant positif de la colonne 4 dans la colonne 5."),
            ("Expenses incurred by the corporation are referred to as regular expenses and expenses incurred by the predecessor corporation that a successor corporation is entitled to claim are referred to as successor expenses.",
             "Les frais engagés par la société sont appelés frais réguliers et les frais engagés par la société remplacée qu'une société remplaçante a le droit de déduire sont appelés frais de la société remplaçante."),
            ("Paragraph (i) of variable B of ATI in subsection 18.2(1) requires that a specified pre-regime loss election form (T2228) be filed.",
             "L'alinéa i) de l'élément B du RIR au paragraphe 18.2(1) exige qu'un formulaire de choix concernant la perte antérieure au régime déterminée (T2228), soit rempli."),
        )
        for number, (en_text, fr_text) in enumerate(expected_notes, start=1):
            rule = notes[f"written_note_{number}"]
            assert rule["logic_status"] == "written_only"
            assert rule["localization_status"] == "source_text_candidate"
            assert rule["condition_text"] is None
            assert rule["source_page_index"] == {1: 1, 2: 4, 3: 4, 4: 7}[number]
            assert rule["source_template_path"].endswith(f"Note{number}")
            assert rule["rule_text"] == (en_text if language == "en" else fr_text)
            assert rule["targets"] == [{
                "target_form_id": "T2SCH130", "target_form_id_candidate": "T2SCH130",
                "relationship": "informational_note_on_schedule", "resolution_status": "catalogued",
                "target_title": contract["localization"]["title"],
            }]
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose_status"] == "source_text_candidate"
        purpose_phrase = (
            "deductibility of interest and financing expenses"
            if language == "en" else "déductibilité des dépenses d'intérêts et de financement"
        )
        assert purpose_phrase in contract["localization"]["purpose"]
        sources = {item["metadata_key"]: item for item in contract["localization_sources"]}
        purpose_source = sources["purpose"]
        assert purpose_source["source_url"] == manifest["source_url"]
        assert purpose_source["source_sha256"] == manifest["sha256"]
        assert purpose_source["extraction_method"] == "pdf-first-page-purpose-bullet-v1"

        yes = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "001")
        expense = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "027")
        assert (yes["value_type"], yes["binding_status"]) == ("boolean", "candidate")
        assert (expense["value_type"], expense["binding_status"]) == ("decimal", "candidate_acroform_only")
        for field in (yes, expense):
            assert field["widgets"]
            assert all(widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
                       for widget in field["widgets"])

        received_table = [item for item in contract["semantic_fields"]
                          if item["method_version"] == "t2-schedule130-part1a-received-capacity-table-v1"]
        assert len(received_table) == 20
        assert {item["printed_identifier"] for item in received_table} == {"002", "003", "004", "005"}
        assert {item["occurrence"] for item in received_table} == set(range(5))
        by_line = {line: [item for item in received_table if item["printed_identifier"] == line]
                   for line in ("002", "003", "004", "005")}
        assert all(len(items) == 5 for items in by_line.values())
        assert {item["value_type"] for item in by_line["002"]} == {"text"}
        assert {item["value_type"] for item in by_line["003"]} == {"text"}
        assert {item["max_length"] for item in by_line["003"]} == ({15} if language == "en" else {None})
        assert {item["value_type"] for item in by_line["004"]} == {"date"}
        assert {item["value_type"] for item in by_line["005"]} == {"decimal"}
        date_candidates = by_line["004"]
        assert all(item["dataset_match_status"] == "acroform_only_exact_path"
                   for item in date_candidates)
        assert all(item["dataset_match_status"] == "explicit_no_bind"
                   for item in received_table if item["printed_identifier"] != "004")
        assert all(item["binding_status"] == "candidate_acroform_only"
                   and item["pdf_match_status"] == "verified_group_date_child_path"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 0
                   for item in date_candidates)
        writable_table = received_table
        assert len(writable_table) == 20
        assert all(item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 0
                   for item in writable_table)
        capacity_total = next(item for item in contract["semantic_fields"]
                              if item["method_version"] == "t2-schedule130-part1a-capacity-total-v1")
        assert (capacity_total["identifier_kind"], capacity_total["printed_identifier"],
                capacity_total["value_type"], capacity_total["binding_status"]) == (
                    "field_key", "part1a_capacity_total", "decimal", "candidate_acroform_only")
        assert capacity_total["dataset_match_status"] == "explicit_no_bind"
        assert len(capacity_total["widgets"]) == 1 and capacity_total["widgets"][0]["page_index"] == 0
        part1b = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part1b-exempt-ife-table-v1",
                      "t2-schedule130-part1b-exempt-ife-total-v1",
                  }]
        assert len(part1b) == 28
        p1b_table = [item for item in part1b
                     if item["method_version"] == "t2-schedule130-part1b-exempt-ife-table-v1"]
        p1b_totals = [item for item in part1b
                      if item["method_version"] == "t2-schedule130-part1b-exempt-ife-total-v1"]
        assert len(p1b_table) == 25 and len(p1b_totals) == 3
        assert {item["printed_identifier"] for item in p1b_table} == {"007", "008", "009", "010", "011"}
        assert {item["occurrence"] for item in p1b_table} == set(range(5))
        assert all(len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 1
                   and item["binding_status"] == "candidate_acroform_only" for item in p1b_table)
        assert {item["value_type"] for item in p1b_table if item["printed_identifier"] == "007"} == {"text"}
        assert {item["value_type"] for item in p1b_table if item["printed_identifier"] != "007"} == {"decimal"}
        assert {item["printed_identifier"] for item in p1b_totals} == {
            "part1b_amount_a", "part1b_amount_b", "part1b_amount_c"
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 1
                   for item in p1b_totals)
        part1c = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part1c-relationship-table-v1",
                      "t2-schedule130-part1c-relationship-total-v1",
                  }]
        assert len(part1c) == 23
        p1c_table = [item for item in part1c
                     if item["method_version"] == "t2-schedule130-part1c-relationship-table-v1"]
        p1c_totals = [item for item in part1c
                      if item["method_version"] == "t2-schedule130-part1c-relationship-total-v1"]
        assert len(p1c_table) == 20 and len(p1c_totals) == 3
        assert {item["printed_identifier"] for item in p1c_table} == {"012", "013", "014", "015", "016"}
        assert {item["occurrence"] for item in p1c_table} == set(range(4))
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 1
                   for item in p1c_table + p1c_totals)
        with sqlite3.connect(database) as conn:
            raw_line_012_types = {row[0] for row in conn.execute(
                "SELECT x.input_type FROM xfa_fields x JOIN field_bindings b "
                "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                "WHERE b.sha256=? AND b.field_id IN (SELECT field_id FROM semantic_fields "
                "WHERE method_version='t2-schedule130-part1c-relationship-table-v1' "
                "AND printed_identifier='012')", (result["sha256"],))}
        assert raw_line_012_types == {"text"}
        part1d = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part1d-loan-relationship-table-v1",
                      "t2-schedule130-part1d-loan-relationship-total-v1",
                  }]
        assert len(part1d) == 18
        p1d_table = [item for item in part1d
                     if item["method_version"] == "t2-schedule130-part1d-loan-relationship-table-v1"]
        p1d_totals = [item for item in part1d
                      if item["method_version"] == "t2-schedule130-part1d-loan-relationship-total-v1"]
        assert len(p1d_table) == 16 and len(p1d_totals) == 2
        assert {item["printed_identifier"] for item in p1d_table} == {"017", "018", "019", "020"}
        assert {item["occurrence"] for item in p1d_table} == set(range(4))
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 2
                   for item in p1d_table + p1d_totals)
        with sqlite3.connect(database) as conn:
            raw_line_017_types = {row[0] for row in conn.execute(
                "SELECT x.input_type FROM xfa_fields x JOIN field_bindings b "
                "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                "WHERE b.sha256=? AND b.field_id IN (SELECT field_id FROM semantic_fields "
                "WHERE method_version='t2-schedule130-part1d-loan-relationship-table-v1' "
                "AND printed_identifier='017')", (result["sha256"],))}
        assert raw_line_017_types == {"text"}
        part2b = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part2b-capitalized-ife-table-v1",
                      "t2-schedule130-part2b-capitalized-ife-total-v1",
                  }]
        assert len(part2b) == 37
        p2b_table = [item for item in part2b
                     if item["method_version"] == "t2-schedule130-part2b-capitalized-ife-table-v1"]
        p2b_totals = [item for item in part2b
                      if item["method_version"] == "t2-schedule130-part2b-capitalized-ife-total-v1"]
        assert len(p2b_table) == 35 and len(p2b_totals) == 2
        assert {item["printed_identifier"] for item in p2b_table} == {
            "046", "047", "048", "049", "050", "051", "052"
        }
        assert {item["occurrence"] for item in p2b_table} == set(range(5))
        assert {item["value_type"] for item in p2b_table if item["printed_identifier"] == "046"} == {"text"}
        assert {item["value_type"] for item in p2b_table if item["printed_identifier"] != "046"} == {"decimal"}
        assert all(item["binding_status"] == "candidate_acroform_only" and len(item["widgets"]) == 1
                   and item["widgets"][0]["page_index"] == 4 for item in part2b)
        assert {item["printed_identifier"] for item in p2b_totals} == {
            "part2b_amount_a", "part2b_amount_b"
        }
        part2c = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part2c-resource-expense-table-v1",
                      "t2-schedule130-part2c-resource-total-v1",
                  }]
        assert len(part2c) == 51
        p2c_table = [item for item in part2c
                     if item["method_version"] == "t2-schedule130-part2c-resource-expense-table-v1"]
        p2c_total = [item for item in part2c
                     if item["method_version"] == "t2-schedule130-part2c-resource-total-v1"]
        assert len(p2c_table) == 50 and len(p2c_total) == 1
        assert {item["printed_identifier"] for item in p2c_table} == {
            "053", "054", "055", "056", "057"
        }
        assert {item["occurrence"] for item in p2c_table} == set(range(10))
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 4
                   for item in part2c)
        assert p2c_total[0]["printed_identifier"] == "part2c_amount_a"
        part2d_totals = [item for item in contract["semantic_fields"]
                         if item["method_version"] ==
                         "t2-schedule130-part2d-interest-financing-revenue-total-v1"]
        assert len(part2d_totals) == 2
        assert {item["printed_identifier"] for item in part2d_totals} == {
            "part2d_amount_a", "part2d_amount_b"
        }
        part2d_lines = [item for item in contract["semantic_fields"]
                        if item["identifier_kind"] == "line"
                        and item["printed_identifier"] in {f"{line:03d}" for line in range(58, 73)}]
        assert len(part2d_lines) == 15
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 5
                   for item in part2d_lines + part2d_totals)
        part2e = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part2e-noncapital-loss-table-v1",
                      "t2-schedule130-part2e-noncapital-loss-total-v1",
                  }]
        assert len(part2e) == 31
        p2e_table = [item for item in part2e
                     if item["method_version"] == "t2-schedule130-part2e-noncapital-loss-table-v1"]
        p2e_total = [item for item in part2e
                     if item["method_version"] == "t2-schedule130-part2e-noncapital-loss-total-v1"]
        assert len(p2e_table) == 30 and len(p2e_total) == 1
        assert {item["printed_identifier"] for item in p2e_table} == {
            "073", "074", "075", "076", "077", "078"
        }
        assert {item["occurrence"] for item in p2e_table} == set(range(5))
        assert {item["value_type"] for item in p2e_table if item["printed_identifier"] == "073"} == {"year"}
        assert {item["value_type"] for item in p2e_table if item["printed_identifier"] != "073"} == {"decimal"}
        assert all(item["binding_status"] == "candidate_acroform_only" and len(item["widgets"]) == 1
                   and item["widgets"][0]["page_index"] == 6 for item in part2e)
        assert p2e_total[0]["printed_identifier"] == "part2e_amount_a"
        part2f = [item for item in contract["semantic_fields"]
                  if item["method_version"] ==
                  "t2-schedule130-part2f-adjusted-taxable-income-total-v1"]
        assert len(part2f) == 4
        assert {item["printed_identifier"] for item in part2f} == {
            "part2f_amount_a_case1", "part2f_amount_a_case2",
            "part2f_amount_b", "part2f_amount_c",
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 7
                   for item in part2f)
        line092_matches = [item for item in contract["semantic_fields"]
                           if item["identifier_kind"] == "line" and item["printed_identifier"] == "092"]
        assert len(line092_matches) == 1
        line092 = line092_matches[0]
        assert line092["value_type"] == "decimal" and line092["binding_status"] == "candidate_acroform_only"
        assert len(line092["widgets"]) == 1 and line092["widgets"][0]["page_index"] == 7
        if language == "fr":
            assert line092["source_template_path"] == "form1.Page8.S2F.Ln092.numInpt"
            assert line092["description"].startswith("Ligne 101.")
            assert line092["method_version"] == "t2-schedule130-line092-widget-label-reconciliation-v1"
        part2f_continued_lines = [item for item in contract["semantic_fields"]
                                  if item["identifier_kind"] == "line"
                                  and item["printed_identifier"] in {f"{line:03d}" for line in range(96, 107)}]
        assert len(part2f_continued_lines) == 11
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 8
                   for item in part2f_continued_lines)
        if language == "fr":
            french_line101 = next(item for item in part2f_continued_lines
                                  if item["printed_identifier"] == "101")
            assert french_line101["source_template_path"] == "form1.Page9.S2F_Suite.Ln101.numInpt"
            assert french_line101["description"].startswith("Ligne 101.")
            assert french_line101["method_version"] == "t2-schedule130-line101-french-continued-page-v1"
        part2f_total_d = [item for item in contract["semantic_fields"] if item["method_version"] ==
                          "t2-schedule130-part2f-continued-total-d-v1"]
        assert len(part2f_total_d) == 1
        assert part2f_total_d[0]["printed_identifier"] == "part2f_amount_d"
        assert part2f_total_d[0]["value_type"] == "decimal"
        assert part2f_total_d[0]["binding_status"] == "candidate_acroform_only"
        assert len(part2f_total_d[0]["widgets"]) == 1 and part2f_total_d[0]["widgets"][0]["page_index"] == 8
        part2g = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2g-excess-capacity-total-v1"]
        assert len(part2g) == 9
        assert {item["printed_identifier"] for item in part2g} == {
            "part2g_amount_a_case1", "part2g_amount_a_case2", "part2g_amount_b",
            "part2g_amount_c_case1", "part2g_amount_c_case2", "part2g_amount_d_case1",
            "part2g_amount_d_case2", "part2g_amount_e", "part2g_amount_f",
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 9
                   for item in part2g)
        part2h = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2h-absorbed-capacity-amount-v1"]
        assert len(part2h) == 7
        assert {item["printed_identifier"] for item in part2h} == {
            "part2h_amount_a_case1", "part2h_amount_a_case2",
            "part2h_amount_b_case1", "part2h_amount_b_case2",
            "part2h_amount_c_case1", "part2h_amount_c_case2", "part2h_amount_d",
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 9
                   for item in part2h)
        part2i = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2i-cuec-table-v1"]
        assert len(part2i) == 18
        p2i_rows = [item for item in part2i if item["identifier_kind"] == "line"
                    and item["printed_identifier"] in {"122", "123", "124", "125"}]
        p2i_other_lines = [item for item in part2i if item["identifier_kind"] == "line"
                           and item["printed_identifier"] in {"126", "127"}]
        p2i_amounts = [item for item in part2i if item["identifier_kind"] == "field_key"]
        assert len(p2i_rows) == 12 and len(p2i_other_lines) == 2 and len(p2i_amounts) == 4
        assert {item["printed_identifier"] for item in p2i_rows} == {"122", "123", "124", "125"}
        assert {item["occurrence"] for item in p2i_rows} == {0, 1, 2}
        assert all(len([item for item in p2i_rows if item["printed_identifier"] == code]) == 3
                   for code in {"122", "123", "124", "125"})
        assert {item["printed_identifier"] for item in p2i_amounts} == {
            "part2i_amount_a", "part2i_amount_b_case1", "part2i_amount_b_case2", "part2i_amount_c"
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 10
                   for item in part2i)
        part2j = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2j-rife-amounts-v1"]
        assert len(part2j) == 3
        assert {item["printed_identifier"] for item in part2j} == {
            "part2j_amount_a_case1", "part2j_amount_a_case2", "part2j_amount_b"
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 10
                   for item in part2j)
        part2k = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2k-proportion-amounts-v1"]
        assert len(part2k) == 9
        part2k_line131 = [item for item in part2k if item["identifier_kind"] == "line"]
        part2k_amounts = [item for item in part2k if item["identifier_kind"] == "field_key"]
        assert len(part2k_line131) == 1 and part2k_line131[0]["printed_identifier"] == "131"
        assert len(part2k_amounts) == 8
        assert {item["printed_identifier"] for item in part2k_amounts} == {
            "part2k_amount_a_case1", "part2k_amount_a_case2", "part2k_amount_b",
            "part2k_amount_c_case1", "part2k_amount_c_case2", "part2k_amount_d",
            "part2k_amount_e", "part2k_amount_f",
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 11
                   for item in part2k)
        p2k_g_path = ("form1.Page12.P2K.LnH.numInpt" if language == "en"
                      else "form1.Page12.S2K.LnG.numInpt")
        part2k_g = [item for item in contract["semantic_fields"]
                    if item["source_template_path"] == p2k_g_path]
        assert len(part2k_g) == 1 and part2k_g[0]["value_type"] == "percentage"
        assert part2k_g[0]["binding_status"] == "candidate_acroform_only"
        assert len(part2k_g[0]["widgets"]) == 1 and part2k_g[0]["widgets"][0]["page_index"] == 11
        part2l = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2l-excess-ife-amounts-v1"]
        assert len(part2l) == 3
        assert {item["printed_identifier"] for item in part2l} == {
            "part2l_amount_a_case1", "part2l_amount_a_case2", "part2l_amount_b"
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 11
                   for item in part2l)
        part2l_lines = [item for item in contract["semantic_fields"]
                        if item["identifier_kind"] == "line"
                        and item["printed_identifier"] in {"141", "142", "143"}
                        and item["source_template_path"].startswith(
                            "form1.Page12.P2L." if language == "en" else "form1.Page12.S2L."
                        )]
        assert len(part2l_lines) == 3
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 11
                   for item in part2l_lines)
        part2m = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2m-affiliate-tables-v1"]
        assert len(part2m) == 50
        p2m_table1 = [item for item in part2m if item["source_template_path"].startswith(
            "form1.Page13.P2M.table1." if language == "en" else "form1.Page13.S2M.table1."
        )]
        p2m_table2 = [item for item in part2m if item["source_template_path"].startswith(
            "form1.Page13.P2M.table2." if language == "en" else "form1.Page13.S2M.table2."
        )]
        assert len(p2m_table1) == 30 and len(p2m_table2) == 20
        assert {item["occurrence"] for item in part2m} == {0, 1, 2, 3, 4}
        assert {item["value_type"] for item in p2m_table1
                if item["printed_identifier"] == "144"} == {"text"}
        assert {item["value_type"] for item in p2m_table2
                if item["printed_identifier"] == "151"} == {"text"}
        assert {item["value_type"] for item in p2m_table1
                if item["printed_identifier"] in {"146", "148"}} == {"percentage"}
        assert {item["value_type"] for item in p2m_table2
                if item["printed_identifier"] == "153"} == {"percentage"}
        assert all(item["binding_status"] == "candidate_acroform_only" and len(item["widgets"]) == 1
                   and item["widgets"][0]["page_index"] == 12 for item in part2m)
        p2m_totals = [item for item in contract["semantic_fields"]
                      if item["identifier_kind"] == "line"
                      and item["printed_identifier"] in {"150", "155"}
                      and item["source_template_path"].startswith(
                          "form1.Page13.P2M." if language == "en" else "form1.Page13.S2M."
                      )]
        assert len(p2m_totals) == 2
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 12
                   for item in p2m_totals)
        part2n_2o = [item for item in contract["semantic_fields"]
                     if item["method_version"] == "t2-schedule130-part2n-2o-amounts-v1"]
        assert len(part2n_2o) == 8
        assert {item["printed_identifier"] for item in part2n_2o} == {
            "156", "157", "158", "159", "160", "161", "162", "part2o_amount_a"
        }
        assert sum(item["value_type"] == "percentage" for item in part2n_2o) == 1
        assert all(item["binding_status"] == "candidate_acroform_only" and len(item["widgets"]) == 1
                   and item["widgets"][0]["page_index"] == 13 for item in part2n_2o)
        part2a = [item for item in contract["semantic_fields"]
                  if item["method_version"] == "t2-schedule130-part2a-ife-lines-v1"]
        assert len(part2a) == 21
        assert {item["printed_identifier"] for item in part2a if item["identifier_kind"] == "line"} == {
            f"{line:03d}" for line in range(27, 46)
        }
        assert {item["printed_identifier"] for item in part2a if item["identifier_kind"] == "field_key"} == {
            "part2a_amount_a", "part2a_amount_b"
        }
        assert all(item["value_type"] == "decimal" and item["binding_status"] == "candidate_acroform_only"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 3
                   for item in part2a)
        header_identity = [item for item in contract["semantic_fields"]
                           if item["method_version"] == "t2-schedule130-header-identity-v1"]
        assert len(header_identity) == 3
        assert {item["printed_identifier"]: item["value_type"] for item in header_identity} == {
            "corporation_name": "text", "business_number": "text", "tax_year_end": "date"
        }
        header_by_key = {item["printed_identifier"]: item for item in header_identity}
        assert all(header_by_key[key]["binding_status"] == "candidate_acroform_only"
                   and len(header_by_key[key]["widgets"]) == 1
                   and header_by_key[key]["widgets"][0]["page_index"] == 0
                   for key in ("corporation_name", "business_number"))
        assert header_by_key["business_number"]["max_length"] == 15
        assert (header_by_key["tax_year_end"]["binding_status"] == "candidate_acroform_only"
                and header_by_key["tax_year_end"]["pdf_match_status"] == "verified_group_date_child_path"
                and header_by_key["tax_year_end"]["dataset_match_status"] == "acroform_only_exact_path"
                and len(header_by_key["tax_year_end"]["widgets"]) == 1
                and header_by_key["tax_year_end"]["widgets"][0]["page_index"] == 0)
        part1e = [item for item in contract["semantic_fields"]
                  if item["method_version"] in {
                      "t2-schedule130-part1e-partnership-table-v1",
                      "t2-schedule130-part1e-partnership-total-v1",
                  }]
        assert len(part1e) == 36
        p1e_table = [item for item in part1e
                     if item["method_version"] == "t2-schedule130-part1e-partnership-table-v1"]
        p1e_total = next(item for item in part1e
                         if item["method_version"] == "t2-schedule130-part1e-partnership-total-v1")
        assert len(p1e_table) == 35
        line_fields = [item for item in p1e_table if item["identifier_kind"] == "line"]
        account_segments = [item for item in p1e_table if item["identifier_kind"] == "field_key"]
        assert len(line_fields) == 25 and len(account_segments) == 10
        assert {item["printed_identifier"] for item in line_fields} == {
            "021", "023", "024", "025", "026"
        }
        assert all(len([field for field in line_fields if field["printed_identifier"] == line]) == 5
                   for line in ("021", "023", "024", "025", "026"))
        assert {item["printed_identifier"] for item in account_segments} == {
            "partnership_account_number_first_9_digits",
            "partnership_account_number_last_4_digits",
        }
        assert all(item["value_type"] == "text" and item["binding_status"] == "candidate"
                   and item["dataset_match_status"] == "unique_name_candidate"
                   and item["dataset_path_candidate"] and len(item["widgets"]) == 1
                   and item["widgets"][0]["page_index"] == 2 for item in account_segments)
        assert all(item["binding_status"] == "candidate_acroform_only" and len(item["widgets"]) == 1
                   and item["widgets"][0]["page_index"] == 2
                   for item in line_fields + [p1e_total])
        p1e_literals = [item for item in contract["semantic_fields"]
                        if item["method_version"] == "t2-schedule130-part1e-account-number-literal-v1"]
        assert len(p1e_literals) == 5
        assert {item["printed_identifier"] for item in p1e_literals} == {
            "part1e_account_number_program_literal"
        }
        assert all(item["value_type"] == "text" and item["access"] == "readOnly"
                   and item["binding_status"] == "candidate_read_only_static"
                   and item["pdf_match_status"] == "unique_exact_path"
                   and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 2
                   for item in p1e_literals)
        literal_read = read_form(pdf, database, "T2SCH130", manifest["edition"], language,
                                 [item["field_id"] for item in p1e_literals])
        assert literal_read["status"] == "complete_for_selected_fields"
        assert all(item["value"] == "RZ" and item["value_status"] == "present"
                   for item in literal_read["fields"])
        literal_rejection = tmp_path / f"T2SCH130-{language}-literal-write.pdf"
        with pytest.raises(ValueError, match="read-only"):
            fill_form(pdf, {p1e_literals[0]["field_id"]: "RC"}, literal_rejection,
                      database, "T2SCH130", manifest["edition"], language)
        assert not literal_rejection.exists()
        if language == "en":
            assert all("Row " in item["description"] for item in received_table)
        else:
            assert all("Rangée " in item["description"] for item in received_table)

        fillable_ids = [yes["field_id"], expense["field_id"], capacity_total["field_id"],
                        *[item["field_id"] for item in part1b],
                        *[item["field_id"] for item in part1c],
                        *[item["field_id"] for item in part1d],
                        *[item["field_id"] for item in part1e],
                        *[item["field_id"] for item in part2b],
                        *[item["field_id"] for item in part2c],
                        *[item["field_id"] for item in part2d_lines + part2d_totals],
                        *[item["field_id"] for item in part2e],
                        *[item["field_id"] for item in part2f],
                        line092["field_id"],
                        *[item["field_id"] for item in part2f_continued_lines],
                        *[item["field_id"] for item in part2f_total_d],
                        *[item["field_id"] for item in part2g],
                        *[item["field_id"] for item in part2h],
                        *[item["field_id"] for item in part2i],
                        *[item["field_id"] for item in part2j],
                        *[item["field_id"] for item in part2k],
                        part2k_g[0]["field_id"],
                        *[item["field_id"] for item in part2l_lines + part2l],
                        *[item["field_id"] for item in part2m + p2m_totals],
                        *[item["field_id"] for item in part2n_2o],
                        *[item["field_id"] for item in part2a if item["field_id"] != expense["field_id"]],
                        *[item["field_id"] for item in writable_table]]
        fillable_ids.extend(item["field_id"] for item in header_identity
                            if item["binding_status"] == "candidate_acroform_only")
        duplicates = sorted({field_id for field_id in fillable_ids if fillable_ids.count(field_id) > 1})
        assert len(fillable_ids) == len(set(fillable_ids)) == 417, duplicates
        blank = read_form(pdf, database, "T2SCH130", manifest["edition"], language, fillable_ids)
        assert blank["status"] == "complete_for_selected_fields"
        assert all(item["value_status"] == "blank" for item in blank["fields"])

        values = {yes["field_id"]: True, expense["field_id"]: amount,
                  capacity_total["field_id"]: "3625.50"}
        for item in part1b:
            if item in p1b_table and item["printed_identifier"] == "007":
                value = f"Public Authority {item['occurrence'] + 1}"
            elif item in p1b_table:
                value = f"{(int(item['printed_identifier']) - 6) * 325 + item['occurrence']}.75"
            else:
                value = f"{(ord(item['printed_identifier'][-1]) - 96) * 450}.25"
            values[item["field_id"]] = value
        for item in part1c:
            if item["identifier_kind"] == "line":
                value = f"{(int(item['printed_identifier']) - 11) * 100 + item['occurrence']}.50"
            else:
                value = f"{(ord(item['printed_identifier'][-1]) - 96) * 700}.25"
            values[item["field_id"]] = value
        for item in part1d:
            if item["identifier_kind"] == "line":
                value = f"{(int(item['printed_identifier']) - 16) * 110 + item['occurrence']}.75"
            else:
                value = f"{(ord(item['printed_identifier'][-1]) - 96) * 850}.50"
            values[item["field_id"]] = value
        for item in p1e_table:
            if item["printed_identifier"] == "021":
                value = f"Partnership {item['occurrence'] + 1} Ltd."
            elif item["printed_identifier"] == "partnership_account_number_first_9_digits":
                value = f"00{1234567 + item['occurrence']:07d}"
            elif item["printed_identifier"] == "partnership_account_number_last_4_digits":
                value = f"00{71 + item['occurrence']:02d}"
            elif item["identifier_kind"] == "line":
                value = f"{(int(item['printed_identifier']) - 20) * 150 + item['occurrence']}.75"
            else:
                value = "5825.50"
            values[item["field_id"]] = value
        values[p1e_total["field_id"]] = "7125.25"
        for item in p2b_table:
            if item["printed_identifier"] == "046":
                value = str(10 + item["occurrence"])
            else:
                value = f"{(int(item['printed_identifier']) - 46) * 1000 + item['occurrence'] + 1}.10"
            values[item["field_id"]] = value
        for item in p2b_totals:
            values[item["field_id"]] = "12345.67" if item["printed_identifier"].endswith("a") else "23456.78"
        for item in p2c_table:
            values[item["field_id"]] = f"{(int(item['printed_identifier']) - 52) * 100 + item['occurrence']}.45"
        values[p2c_total[0]["field_id"]] = "34567.89"
        for item in part2d_lines:
            values[item["field_id"]] = f"{(int(item['printed_identifier']) - 57) * 125 + 1}.25"
        for item in part2d_totals:
            values[item["field_id"]] = "45678.90" if item["printed_identifier"].endswith("a") else "56789.01"
        for item in p2e_table:
            if item["printed_identifier"] == "073":
                value = str(2018 + item["occurrence"])
            else:
                value = f"{(int(item['printed_identifier']) - 72) * 250 + item['occurrence'] + 1}.60"
            values[item["field_id"]] = value
        values[p2e_total[0]["field_id"]] = "67890.12"
        for item in part2f:
            values[item["field_id"]] = {
                "part2f_amount_a_case1": "78901.23",
                "part2f_amount_a_case2": "89012.34",
                "part2f_amount_b": "-90123.45",
                "part2f_amount_c": "90123.45",
            }[item["printed_identifier"]]
        values[line092["field_id"]] = "10234.56"
        for item in part2f_continued_lines:
            values[item["field_id"]] = f"{(int(item['printed_identifier']) - 95) * 100 + 0.25:.2f}"
        values[part2f_total_d[0]["field_id"]] = "10987.65"
        for index, item in enumerate(part2g):
            values[item["field_id"]] = f"{(index + 1) * 321}.87"
        for index, item in enumerate(part2h):
            values[item["field_id"]] = f"{(index + 1) * 654}.32"
        for index, item in enumerate(part2i):
            values[item["field_id"]] = f"{(index + 1) * 876}.54"
        for index, item in enumerate(part2j):
            values[item["field_id"]] = f"{(index + 1) * 987}.65"
        for index, item in enumerate(part2k):
            values[item["field_id"]] = f"{(index + 1) * 1098}.76"
        values[part2k_g[0]["field_id"]] = "47.50"
        for index, item in enumerate(part2l_lines + part2l):
            values[item["field_id"]] = f"{(index + 1) * 1209}.87"
        for item in part2m:
            if item["value_type"] == "text":
                value = f"CFA {item['printed_identifier']} Row {item['occurrence'] + 1}"
            elif item["value_type"] == "percentage":
                value = f"{(item['occurrence'] + 1) * 7}.25"
            else:
                value = f"{(int(item['printed_identifier']) - 143) * 300 + item['occurrence'] + 1}.48"
            values[item["field_id"]] = value
        for item in p2m_totals:
            values[item["field_id"]] = "87654.32" if item["printed_identifier"] == "150" else "98765.43"
        for item in part2n_2o:
            values[item["field_id"]] = "45.25" if item["printed_identifier"] == "157" else "11223.45"
        for index, item in enumerate(part2a):
            values[item["field_id"]] = f"{(index + 1) * 1357}.91"
        values[header_by_key["corporation_name"]["field_id"]] = "Example Holdings Ltd."
        values[header_by_key["business_number"]["field_id"]] = "001234567RC0001"
        values[header_by_key["tax_year_end"]["field_id"]] = "2025-12-31"
        for item in writable_table:
            if item["printed_identifier"] == "002":
                value = f"Group Entity {item['occurrence'] + 1} Ltd."
            elif item["printed_identifier"] == "003":
                value = f"123456789RC{item['occurrence']:04d}"
            elif item["printed_identifier"] == "004":
                value = f"202{item['occurrence'] + 1}-12-31"
            else:
                value = f"{(item['occurrence'] + 1) * 725}.50"
            values[item["field_id"]] = value

        output = tmp_path / f"T2SCH130-{language}-filled.pdf"
        filled = fill_form(
            pdf, values, output,
            database, "T2SCH130", manifest["edition"], language,
        )
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values
        assert filled["tax_validation_status"] == "not_implemented"
        readback = read_form(output, database, "T2SCH130", manifest["edition"], language,
                             fillable_ids)
        assert readback["status"] == "complete_for_selected_fields"
        assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
        invalid_date_output = tmp_path / f"T2SCH130-{language}-invalid-date.pdf"
        with pytest.raises(ValueError, match="requires an ISO date string"):
            fill_form(pdf, {header_by_key["tax_year_end"]["field_id"]: "2025-02-30"}, invalid_date_output,
                      database, "T2SCH130", manifest["edition"], language)
        assert not invalid_date_output.exists()
        if language == "en":
            repeated = ingest_pdf(pdf, manifest, database)
            assert repeated["sha256"] == result["sha256"]
            repeated_contract = describe_form(database, "T2SCH130", language, manifest["edition"])
            assert len(repeated_contract["semantic_fields"]) == 466
            assert len([item for item in repeated_contract["rules"]
                        if item["extraction_method"] == "t2-sch130-page-note-spans-v1"]) == 4
            rule_db = sqlite3.connect(database)
            localized_note_count = rule_db.execute(
                "SELECT count(*) FROM rule_localizations WHERE sha256=? "
                "AND rule_id LIKE 'T2SCH130:%:written-note-%'", (manifest["sha256"],)
            ).fetchone()[0]
            rule_db.close()
            assert localized_note_count == 4
            assert sum(item["method_version"] == "t2-schedule130-part2a-ife-lines-v1"
                       for item in repeated_contract["semantic_fields"]) == 21
            assert sum(item["method_version"] ==
                       "t2-schedule130-part1a-received-capacity-table-v1"
                       for item in repeated_contract["semantic_fields"]) == 20
            assert sum(item["method_version"] in {
                       "t2-schedule130-part1b-exempt-ife-table-v1",
                       "t2-schedule130-part1b-exempt-ife-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 28
            assert sum(item["method_version"] in {
                       "t2-schedule130-part1c-relationship-table-v1",
                       "t2-schedule130-part1c-relationship-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 23
            assert sum(item["method_version"] in {
                       "t2-schedule130-part1d-loan-relationship-table-v1",
                       "t2-schedule130-part1d-loan-relationship-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 18
            assert sum(item["method_version"] in {
                       "t2-schedule130-part1e-partnership-table-v1",
                       "t2-schedule130-part1e-partnership-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 36
            assert sum(item["method_version"] in {
                       "t2-schedule130-part2b-capitalized-ife-table-v1",
                       "t2-schedule130-part2b-capitalized-ife-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 37
            assert sum(item["method_version"] in {
                       "t2-schedule130-part2c-resource-expense-table-v1",
                       "t2-schedule130-part2c-resource-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 51
            assert sum(item["method_version"] ==
                       "t2-schedule130-part2d-interest-financing-revenue-total-v1"
                       for item in repeated_contract["semantic_fields"]) == 2
            assert sum(item["method_version"] in {
                       "t2-schedule130-part2e-noncapital-loss-table-v1",
                       "t2-schedule130-part2e-noncapital-loss-total-v1",
                   } for item in repeated_contract["semantic_fields"]) == 31
            assert sum(item["method_version"] ==
                       "t2-schedule130-part2f-adjusted-taxable-income-total-v1"
                       for item in repeated_contract["semantic_fields"]) == 4
            assert sum(item["method_version"] ==
                       "t2-schedule130-part2f-continued-total-d-v1"
                       for item in repeated_contract["semantic_fields"]) == 1


def test_t2sch125_and_141_ingest_bilingually_with_sources_and_capability_status(tmp_path):
    database = tmp_path / "catalog.sqlite"
    return_results = {}
    for suffix, language in (("e", "en"), ("f", "fr")):
        pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text())
        return_results[language] = ingest_pdf(pdf, manifest, database)

    expected_counts = {
        ("T2SCH125", "en"): (4, 542, 337, 340),
        ("T2SCH125", "fr"): (4, 542, 337, 340),
        ("T2SCH141", "en"): (2, 72, 58, 61),
        ("T2SCH141", "fr"): (2, 72, 58, 61),
    }
    for form_id in ("T2SCH125", "T2SCH141"):
        for suffix, language in (("e", "en"), ("f", "fr")):
            pdf = SCHEDULES / f"{form_id.lower()}-fill-23{suffix}.pdf"
            manifest = json.loads(pdf.with_suffix(".manifest.json").read_text())
            assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
            result = ingest_pdf(pdf, manifest, database)
            assert (
                result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]
            ) == expected_counts[(form_id, language)]
            ready = form_id in {"T2SCH125", "T2SCH141"}
            assert result["read_ready"] is ready and result["fill_ready"] is ready

            contract = describe_form(database, form_id, language, manifest["edition"])
            assert contract["localization"]["title"] == manifest["title"]
            assert contract["localization"]["purpose"] == manifest["purpose"]
            sources = {item["metadata_key"]: item for item in contract["localization_sources"]}
            assert set(sources) == {"title", "purpose"}
            for key, source in sources.items():
                configured = next(item for item in manifest["localization_sources"] if item["metadata_key"] == key)
                assert source["source_url"] == configured["source_url"]
                assert source["source_sha256"] == configured["source_sha256"]
                assert source["source_text"] == configured["source_text"]
                assert source["review_status"] == "source_text_candidate"
            assert contract["artifacts"][0]["has_xfa"] is True
            expected_status = "supported" if ready else "unsupported_xfa"
            assert contract["artifacts"][0]["read_status"] == expected_status
            assert contract["artifacts"][0]["fill_status"] == expected_status
            widgets = contract["artifacts"][0]["widgets"]
            assert widgets
            assert all(0 <= item["page_index"] < result["page_count"] for item in widgets)
            assert all(item["x1"] > item["x0"] and item["y1"] > item["y0"] for item in widgets)

            if form_id == "T2SCH125":
                text_field = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "0001")
                sequence_field = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "0003")
                assert text_field["value_type"] == "text"
                assert text_field["description"] == (
                    "Line 0001. Operating Name." if language == "en" else "Ligne 0001. Nom commercial."
                )
                assert text_field["binding_status"] == "candidate"
                assert sequence_field["value_type"] == "decimal"
                assert sequence_field["binding_status"] == "candidate_acroform_only"
                values = {"en": ("Northstar Foods Ltd.", "12"), "fr": ("Aliments Northstar Ltée", "34")}
                output = tmp_path / f"{form_id}-{language}-filled.pdf"
                filled = fill_form(
                    pdf, {text_field["field_id"]: values[language][0],
                          sequence_field["field_id"]: values[language][1]},
                    output, database, form_id, manifest["edition"], language,
                )
                assert filled["status"] == "written_with_readback"
                readback = read_form(
                    output, database, form_id, manifest["edition"], language,
                    [text_field["field_id"], sequence_field["field_id"]],
                )
                assert {item["field_id"]: item["value"] for item in readback["fields"]} == {
                    text_field["field_id"]: values[language][0],
                    sequence_field["field_id"]: values[language][1],
                }
            else:
                checkbox = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "300")
                assert checkbox["value_type"] == "boolean"
                assert checkbox["binding_status"] == "candidate"
                raw_checkbox = next(
                    item for item in contract["artifacts"][0]["fields"]
                    if item["printed_identifier"] == "300"
                )
                assert raw_checkbox["control_type"] == "checkButton"
                assert all(state["mapping_status"] == "raw_xfa_state_unmapped" for state in raw_checkbox["control_states"])
                assert [state["value"] for state in raw_checkbox["control_states"]] == ["1", "0", "2"]
                supported_lines = {"en": {"300", "301", "302", "303", "304", "310", "311", "312", "313"},
                                   "fr": {"300", "301", "302", "303", "304", "310", "311", "312", "313"}}
                for printed_identifier in sorted(supported_lines[language]):
                    candidate = next(
                        item for item in contract["semantic_fields"]
                        if item["printed_identifier"] == printed_identifier
                    )
                    raw_candidate = next(
                        item for item in contract["artifacts"][0]["fields"]
                        if item["printed_identifier"] == printed_identifier
                    )
                    assert candidate["value_type"] == "boolean"
                    assert candidate["binding_status"] == "candidate"
                    assert len(raw_candidate["control_states"]) in {2, 3}
                    if len(raw_candidate["control_states"]) == 3:
                        assert sum(state["is_default"] for state in raw_candidate["control_states"]) == 1
                    for value in (True, False):
                        output = tmp_path / f"T2SCH141-{language}-{printed_identifier}-{value}.pdf"
                        filled = fill_form(
                            pdf, {candidate["field_id"]: value}, output, database,
                            form_id, manifest["edition"], language,
                        )
                        assert filled["status"] == "written_with_readback"
                        readback = read_form(
                            output, database, form_id, manifest["edition"], language,
                            [candidate["field_id"]],
                        )
                        assert readback["fields"][0]["value"] == value

                radio_groups = [
                    item for item in contract["artifacts"][0]["fields"]
                    if item["control_type"] == "exclusiveGroup"
                ]
                assert len(radio_groups) == 15
                blank_radio = next(
                    item for item in contract["semantic_fields"] if item["printed_identifier"] == "095"
                )
                blank_read = read_form(
                    pdf, database, form_id, manifest["edition"], language, [blank_radio["field_id"]]
                )
                assert blank_read["fields"][0]["value"] is None
                assert blank_read["fields"][0]["value_status"] == "blank"
                for raw_group in radio_groups:
                    candidate = next(
                        item for item in contract["semantic_fields"]
                        if item["printed_identifier"] == raw_group["printed_identifier"]
                    )
                    assert raw_group["dataset_match_status"] == "unique_name_candidate"
                    assert candidate["binding_status"] == "candidate"
                    assert [state["label"] for state in raw_group["control_states"]] == (
                        ["Yes", "No"] if language == "en" else ["Oui", "Non"]
                    )
                    for value in (True, False):
                        output = tmp_path / f"T2SCH141-{language}-radio-{raw_group['printed_identifier']}-{value}.pdf"
                        filled = fill_form(
                            pdf, {candidate["field_id"]: value}, output, database,
                            form_id, manifest["edition"], language,
                        )
                        assert filled["status"] == "written_with_readback"
                        readback = read_form(
                            output, database, form_id, manifest["edition"], language,
                            [candidate["field_id"]],
                        )
                        assert readback["fields"][0]["value"] is value

                extra_state_lines = {"en": {"300", "311", "312", "313"},
                                     "fr": {"300", "311"}}
                for printed_identifier in sorted(extra_state_lines[language]):
                    candidate = next(
                        item for item in contract["semantic_fields"]
                        if item["printed_identifier"] == printed_identifier
                    )
                    raw_candidate = next(
                        item for item in contract["artifacts"][0]["fields"]
                        if item["printed_identifier"] == printed_identifier
                    )
                    assert len(raw_candidate["control_states"]) == 3
                    assert [state["value"] for state in raw_candidate["control_states"]] == ["1", "0", "2"]
                    assert [state["is_default"] for state in raw_candidate["control_states"]] == [False, True, False]
                    unknown_pdf = tmp_path / f"T2SCH141-{language}-{printed_identifier}-extra-state.pdf"
                    fill_xfa_values(pdf, unknown_pdf, {candidate["dataset_path_candidate"]: "2"})
                    unknown_read = read_form(
                        unknown_pdf, database, form_id, manifest["edition"], language,
                        [candidate["field_id"]],
                    )
                    assert unknown_read["fields"][0]["value"] is None
                    assert unknown_read["fields"][0]["value_status"] == "unmapped_control_state"

            if form_id == "T2SCH125" and language == "en":
                repeat = ingest_pdf(pdf, manifest, database)
                assert repeat["sha256"] == result["sha256"]
                after_repeat = describe_form(database, form_id, language, manifest["edition"])
                assert len(after_repeat["localization_sources"]) == 2

    with sqlite3.connect(database) as db:
        for language, source_result in return_results.items():
            resolved = db.execute(
                "SELECT target_form_id, target_form_id_candidate, resolution_status "
                "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate IN (?, ?) "
                "ORDER BY target_form_id_candidate",
                (source_result["sha256"], "T2SCH125", "T2SCH141"),
            ).fetchall()
            assert resolved == [
                ("T2SCH125", "T2SCH125", "catalogued"),
                ("T2SCH141", "T2SCH141", "catalogued"),
            ]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "25e"), ("fr", "25f")])
def test_t2sch1_line_101_decimal_roundtrips_and_keeps_zero_distinct_from_blank(
    tmp_path, language, suffix,
):
    return_suffix = "e" if language == "en" else "f"
    return_pdf = ROOT / f"data/sources/t2/t2-fill-26{return_suffix}.pdf"
    return_manifest = json.loads(return_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    pdf = SCHEDULES / f"t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-{language}.sqlite"
    return_result = ingest_pdf(return_pdf, return_manifest, database)
    result = ingest_pdf(pdf, manifest, database)

    assert result["has_xfa"] is True
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "T2SCH1", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    source_rows = {item["metadata_key"]: item for item in contract["localization_sources"]}
    for source in manifest["localization_sources"]:
        stored = source_rows[source["metadata_key"]]
        assert stored["source_url"] == source["source_url"]
        assert stored["source_sha256"] == source["source_sha256"]
        assert stored["source_text"] == source["source_text"]
    field = next(
        item for item in contract["semantic_fields"]
        if item["printed_identifier"] == "101"
    )
    expected_description = {
        "en": "Line 101. Provision for income taxes – current.",
        "fr": "Ligne 101. Provision pour impôts sur le revenu – courants.",
    }
    assert field["value_type"] == "decimal"
    assert field["description"] == expected_description[language]
    assert field["binding_status"] == "candidate_acroform_only"

    blank = read_form(pdf, database, "T2SCH1", manifest["edition"], language, [field["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"

    output = tmp_path / f"t2sch1-{language}-line101-zero.pdf"
    filled = fill_form(
        pdf, {field["field_id"]: "0.00"}, output, database,
        "T2SCH1", manifest["edition"], language,
    )
    assert filled["status"] == "written_with_readback"
    assert filled["readback"][field["field_id"]] == "0.00"
    readback = read_form(output, database, "T2SCH1", manifest["edition"], language, [field["field_id"]])
    assert readback["fields"][0]["value"] == "0.00"
    assert readback["fields"][0]["value_status"] == "present"
    assert readback["fields"][0]["evidence"][0]["page_index"] == 0
    expected_bbox = {
        "en": [361.0, 553.002, 431.0, 563.001],
        "fr": [370.0, 547.001, 440.0, 557.0],
    }
    assert readback["fields"][0]["evidence"][0]["bbox"] == expected_bbox[language]
    with sqlite3.connect(database) as db:
        dependency = db.execute(
            "SELECT target_form_id, target_form_id_candidate, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH1'",
            (return_result["sha256"],),
        ).fetchall()
    assert dependency == [("T2SCH1", "T2SCH1", "catalogued")]


@pytest.mark.parametrize("language,suffix", [("en", "25e"), ("fr", "25f")])
def test_t2sch1_all_decimal_lines_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SCHEDULES / f"t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-all-lines-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH1", language, manifest["edition"])
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["accounting_status"] == "complete"
    assert coverage["semantic_coverage_status"] == "complete"
    assert coverage["counts"]["widgets"] == 149
    assert coverage["counts"]["normalized_widgets"] == 145
    assert coverage["counts"]["accounted_widgets"] == 149
    assert coverage["counts"]["unmapped_widgets"] == 4
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["accounted_xfa_fields"] == coverage["counts"]["xfa_fields"]
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
    assert coverage["counts"]["unmapped_pdf_fields"] == 4
    fields = [
        item for item in contract["semantic_fields"]
        if item["value_type"] == "decimal"
    ]
    assert len(fields) == 134
    assert len({item["field_id"] for item in fields}) == len(fields)
    assert all(item["binding_status"] == "candidate_acroform_only" for item in fields)
    assert all(item["description"] for item in fields)
    assert sum(item["method_version"] == "printed-identifier-unique-v1" for item in fields) == 118
    assert sum(item["method_version"] in {
        "t2-schedule1-repeated-total-instance-v1", "t2-schedule1-other-table-exact-path-v1"
    } for item in fields) == 16
    assert contract["artifacts"][0]["fill_status"] == "supported"

    expected = {
        item["field_id"]: f"{index + 1}.37"
        for index, item in enumerate(fields)
    }
    output = tmp_path / f"t2sch1-all-lines-{language}.pdf"
    filled = fill_form(
        pdf, expected, output, database, "T2SCH1", manifest["edition"], language,
    )
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == expected
    readback = read_form(
        output, database, "T2SCH1", manifest["edition"], language, list(expected),
    )
    actual = {item["field_id"]: item["value"] for item in readback["fields"]}
    assert actual == expected
    assert all(item["value_status"] == "present" for item in readback["fields"])
    assert all(item["evidence"] and item["evidence"][0]["bbox"] for item in readback["fields"])


@pytest.mark.parametrize("language,suffix", [("en", "25e"), ("fr", "25f")])
def test_t2sch1_header_and_other_table_text_fields_roundtrip_bilingually(tmp_path, language, suffix):
    pdf = SCHEDULES / f"t2sch1-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-text-{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH1", language, manifest["edition"])
    fields = [
        item for item in contract["semantic_fields"]
        if item["method_version"] in {
            "t2-schedule1-header-exact-path-v1", "t2-schedule1-other-table-exact-path-v1"
        } and item["value_type"] == "text"
    ]
    assert len(fields) == 11
    assert all(item["binding_status"] == "candidate_acroform_only" for item in fields)
    assert all(item["description"] for item in fields)
    assert {item["identifier_kind"] for item in fields} == {"business_number", "corporation_name", "fiscal_period_end", "line"}

    expected = {}
    for index, item in enumerate(fields):
        kind = item["identifier_kind"]
        expected[item["field_id"]] = {
            "business_number": "123456789RC0001",
            "corporation_name": "Exemple Société Ltée" if language == "fr" else "Example Corporation Ltd.",
            "fiscal_period_end": "20251231",
            "line": f"Élément {index + 1}" if language == "fr" else f"Item {index + 1}",
        }[kind]
    output = tmp_path / f"t2sch1-text-{language}.pdf"
    filled = fill_form(pdf, expected, output, database, "T2SCH1", manifest["edition"], language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == expected
    readback = read_form(output, database, "T2SCH1", manifest["edition"], language, list(expected))
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == expected
    assert all(item["evidence"] and item["evidence"][0]["bbox"] for item in readback["fields"])


@pytest.mark.parametrize("language,suffix", [("en", "25e"), ("fr", "25f")])
def test_t2sch1_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    pdf = SCHEDULES / f"t2sch1-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch1-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH1", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 145
    assert all(field["access"] != "readOnly" for field in fields)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 145
    assert counts["unmapped_widgets"] == 4
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == (10 if language == "en" else 9)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 145
    assert len(blank_report["excluded_controls"]) == (10 if language == "en" else 9)

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.37"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        else:
            assert field["value_type"] == "text"
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Example Corporation Ltd.",
                "fiscal_period_end": "20251231",
            }.get(field["printed_identifier"], f"Table item {index + 1}")
        values[field["field_id"]] = value
    assert len(values) == 145

    values_path = tmp_path / f"t2sch1-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch1-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH1", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {item["field_id"]: item["value"] for item in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2sch1_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SCHEDULES / "t2sch1-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(pdf, manifest, tmp_path / f"bad-sch1-{invalid_scope}.sqlite")
def test_localization_source_hash_mismatch_fails_before_catalog_write(tmp_path):
    pdf = SCHEDULES / "t2sch125-fill-23e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text())
    manifest["localization_sources"][0]["source_sha256"] = "0" * 64
    database = tmp_path / "catalog.sqlite"
    with pytest.raises(ValueError, match="localization source hash does not match"):
        ingest_pdf(pdf, manifest, database)
    assert not database.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2sch130_complete_semantic_contract_through_cli(tmp_path, language, suffix):
    pdf = SCHEDULES / f"t2sch130-fill-24{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch130-cli-{language}.sqlite"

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
    contract = json.loads(cli("describe", "--form", "T2SCH130", "--edition", manifest["edition"],
                              "--language", language, "--database", database).stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 466
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert all(field["description"] and field["widgets"] for field in fields)
    readonly = [field for field in fields
                if field["binding_status"] == "candidate_read_only_static"]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 5 and len(writable) == 461
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 468
    assert counts["unmapped_widgets"] == 18
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 33

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 466 and len(blank["excluded_controls"]) == 37
    assert blank["issues"] == []
    assert all(field["evidence"] for field in blank["fields"])
    blank_by_id = {field["field_id"]: field for field in blank["fields"]}
    assert all(blank_by_id[field["field_id"]]["value"] == "RZ"
               and blank_by_id[field["field_id"]]["value_status"] == "present"
               for field in readonly)

    values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "decimal":
            value = f"{(index + 1) * 17}.25"
        elif field["value_type"] == "percentage":
            value = "5.25"
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "year":
            value = "2025"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        else:
            assert field["value_type"] == "text"
            value = "A"
        values[field["field_id"]] = value
    assert len(values) == 461
    values_path = tmp_path / f"t2sch130-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch130-filled-{language}.pdf"
    fill_process = cli("fill", "--template", pdf, "--values", values_path,
                       "--output", output, "--form", "T2SCH130", "--edition", manifest["edition"],
                       "--language", language, "--database", database)
    assert fill_process.returncode == 0, fill_process.stderr
    fill_report = json.loads(fill_process.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert len(fill_report["written"]) == 461

    read_process = cli("read", "--pdf", output, "--database", database)
    assert read_process.returncode == 0, read_process.stderr
    populated = json.loads(read_process.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    populated_by_id = {field["field_id"]: field for field in populated["fields"]}
    assert {field_id: field["value"] for field_id, field in populated_by_id.items()
            if field_id in values} == values
    assert all(populated_by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
               for field in readonly)


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2sch130_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SCHEDULES / "t2sch130-fill-24e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch130-drift.sqlite")
