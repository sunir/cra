"""T2 Schedule 38's bilingual AcroForm-only amount candidate slice."""

import hashlib
import json
import os
import shutil
import sqlite3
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
RETURN_DIR = ROOT / "data/sources/t2"
SCHEDULE_DIR = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH38-2023-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = RETURN_DIR / f"t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    schedule = SCHEDULE_DIR / f"t2sch38-fill-23{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    return t2, t2_manifest, schedule, manifest, inventory


def _values(fields):
    return {
        field["field_id"]: (
            "123456789RC0001" if field["value_type"] == "identifier"
            else "Example Capital Corporation" if field["value_type"] == "text"
            else "365" if field["value_type"] == "integer"
            else "2025-12-31" if field["value_type"] == "date"
            else "0.00" if index % 2 == 0 else "1234.56"
        )
        for index, field in enumerate(fields)
        if field["binding_status"] not in {"candidate_read_only_calculated", "candidate_read_only_static"}
    }


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule38_all_candidates_roundtrip_in_package(tmp_path, language):
    t2, t2_manifest, schedule, manifest, inventory = _fixtures(language)
    database = tmp_path / f"t2-sch38-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        6, 384, 255, 263,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH38")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH38", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 236
    amount_fields = [field for field in fields if field["identifier_kind"] in {"amount_code", "line"}]
    part1_amounts = {field["printed_identifier"]: field for field in fields
                     if field["identifier_kind"] == "field_key"}
    headers = {field["printed_identifier"]: field for field in fields if field["identifier_kind"] == "other"}
    table_fields = [field for field in fields if field["identifier_kind"] == "field_key"]
    assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
    assert headers["business_number"]["value_type"] == "identifier"
    assert headers["corporation_name"]["value_type"] == "text"
    assert headers["fiscal_period_end"]["value_type"] == "date"
    assert all(field["value_type"] == "decimal" for field in amount_fields)
    calculated = [field for field in amount_fields
                  if field["binding_status"] == "candidate_read_only_calculated"]
    assert {(field["printed_identifier"], field["occurrence"]) for field in calculated} == {
        ("501", 0), ("501", 1),
    }
    assert all(field["pdf_match_status"] == "unique_exact_path" and len(field["widgets"]) == 1
               for field in calculated)
    static_fields = [field for field in fields if field["binding_status"] == "candidate_read_only_static"]
    assert {field["printed_identifier"] for field in static_fields} == {
        "standard_year_day_denominator", "line_825_rate",
    }
    assert all(field["value_type"] == "decimal" and field["pdf_match_status"] == "unique_exact_path"
               and len(field["widgets"]) == 1 for field in static_fields)
    day_count = next(field for field in fields if field["printed_identifier"] == "tax_year_day_count")
    assert day_count["value_type"] == "integer" and day_count["binding_status"] == "candidate_acroform_only"
    assert day_count["pdf_match_status"] == "unique_exact_path" and len(day_count["widgets"]) == 1
    assert all(field["binding_status"] == "candidate_acroform_only"
               for field in amount_fields if field not in calculated)
    assert all(field["dataset_match_status"] == "explicit_no_bind" for field in amount_fields)
    assert all(field["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path"}
               for field in amount_fields)
    repeated_lines = {(field["printed_identifier"], field["occurrence"]): field for field in amount_fields}
    assert {(line, occurrence) for line in ("815", "825") for occurrence in (0, 1)} <= set(repeated_lines)
    assert all(repeated_lines[(line, occurrence)]["binding_status"] == "candidate_acroform_only"
               and repeated_lines[(line, occurrence)]["pdf_match_status"] == "unique_exact_path"
               and len(repeated_lines[(line, occurrence)]["widgets"]) == 1
               for line in ("815", "825") for occurrence in (0, 1))
    assert {"amount_1a_subtotal", "amount_1a_case2", "amount_1b_deductions", "amount_1b_case2",
            "amount_1c_subtotal", "amount_1c_case2", "amount_1d_case1", "amount_1d_case2",
            "amount_2a_subtotal", "amount_2a_case2", "amount_7b_case1", "amount_7b_case2",
            "amount_4c_case1", "amount_4c_case2"} <= set(part1_amounts)
    if language == "fr":
        assert "part3_capital_source" in part1_amounts
        assert part1_amounts["part3_capital_source"]["value_type"] == "decimal"
        assert part1_amounts["part3_capital_source"]["printed_identifier"] == "part3_capital_source"
        assert part1_amounts["part3_capital_source"]["description"].startswith("Capital pour l'année.")
    assert all(part1_amounts[key]["value_type"] == "decimal"
               and part1_amounts[key]["pdf_match_status"] == "unique_exact_path"
               and len(part1_amounts[key]["widgets"]) == 1
               for key in ("amount_1a_subtotal", "amount_1a_case2", "amount_1b_deductions",
                           "amount_1b_case2", "amount_1c_subtotal", "amount_1c_case2",
                           "amount_1d_case1", "amount_1d_case2", "amount_2a_subtotal",
                           "amount_2a_case2", "amount_7b_case1", "amount_7b_case2",
                           "amount_4c_case1", "amount_4c_case2"))
    assert all(field["binding_status"] == "candidate"
               and field["dataset_match_status"] == "unique_name_candidate"
               and field["pdf_match_status"] == "unique_exact_path" for field in headers.values())
    table_fields = [field for field in table_fields
                    if field["printed_identifier"].startswith(("table1_", "table2_"))]
    assert len(table_fields) == 147
    assert all(field["pdf_match_status"] == "unique_exact_path" and len(field["widgets"]) == 1
               for field in table_fields)
    assert sum(field["value_type"] == "text" for field in table_fields) == 16
    assert sum(field["value_type"] == "decimal" for field in table_fields) == 131
    table_keys = {field["printed_identifier"] for field in table_fields}
    assert {
        *(f"table1_row{row}_subsidiary_name" for row in range(1, 9)),
        *(f"table1_row{row}_capital_stock" for row in range(1, 9)),
        *(f"table1_row{row}_long_term_debt" for row in range(1, 9)),
        *(f"table1_row{row}_column{column}" for row in range(1, 9)
          for column in (2, 4, 5, 6, 7)),
        *(f"table1_total_column{column}" for column in (5, 6, 7)),
        *(f"table2_row{row}_column{column}" for row in range(1, 9) for column in range(1, 11)),
    } == table_keys
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields for widget in field["widgets"]
    )
    kinds = {field["identifier_kind"] for field in fields}
    assert kinds == {"amount_code", "line", "other", "field_key"}
    codes = {field["printed_identifier"] for field in fields if field["identifier_kind"] == "amount_code"}
    if language == "en":
        assert len(codes) == 13 and "3A" in codes
    else:
        assert len(codes) == 12 and "3A" not in codes
    assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == len(fields)
    assert contract["artifacts"][0]["coverage"]["counts"]["unmapped_widgets"] == 19

    with sqlite3.connect(database) as db:
        rule_rows = db.execute(
            "SELECT s.printed_identifier, r.rule_kind, r.logic_status, l.language, l.rule_text, t.field_id "
            "FROM rule_field_targets t LEFT JOIN semantic_fields s USING(field_id) "
            "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
            "WHERE t.target_sha256=? AND l.language=?",
            (manifest["sha256"], language),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(rule_rows) == (69 if language == "en" else 66)
    assert all(row[2] == "written_only" and row[3] == language and row[4] for row in rule_rows)
    assert sum(row[5] is None for row in rule_rows) == 0
    rule_rows_by_field = {}
    for row in rule_rows:
        if row[5] is not None:
            rule_rows_by_field.setdefault(row[5], []).append(row)
    for key, phrase in (
        ("table1_total_column5", "Total of column 5" if language == "en" else "Total de la colonne 5"),
        ("table2_row1_column8", "Subtotal" if language == "en" else "Total partiel"),
        ("table2_row1_column10", "Enter in column 2 in table 1" if language == "en"
         else "Inscrivez à la colonne 2 du tableau 1"),
    ):
        field_id = f"T2SCH38:{EDITION}:field_key:{key}:0:decimal"
        assert any(row[1] == "calculation_instruction" and row[2] == "written_only"
                   and phrase in row[4] for row in rule_rows_by_field.get(field_id, []))

    values = _values(fields)
    blank = read_form(schedule, database, "T2SCH38", EDITION, language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == len(fields)
    blank_by_id = {field["field_id"]: field for field in blank["fields"]}
    readonly_ids = [field["field_id"] for field in [*calculated, *static_fields]]
    assert all(field["value_status"] == "blank" and field["evidence"]
               for field in blank["fields"] if field["field_id"] not in readonly_ids)
    static_values = {field["printed_identifier"]: blank_by_id[field["field_id"]]["value"]
                     for field in static_fields}
    assert static_values["standard_year_day_denominator"].strip() == "365"
    assert static_values["line_825_rate"].replace(",", ".").strip() == "0.0125"
    assert all(blank_by_id[field_id]["value_status"] == "present" for field_id in readonly_ids
               if field_id in {field["field_id"] for field in static_fields})
    for index, field_id in enumerate(readonly_ids):
        readonly_output = tmp_path / f"t2sch38-readonly-{language}-{index}.pdf"
        with pytest.raises(ValueError, match="is read-only"):
            fill_form(schedule, {field_id: "1.00"}, readonly_output,
                      database, "T2SCH38", EDITION, language)
        assert not readonly_output.exists()
    line190 = next(field for field in fields
                   if field["identifier_kind"] == "line" and field["printed_identifier"] == "190")
    assert line190["binding_status"] == "candidate_acroform_only"
    assert line190["description"].startswith("Line 190." if language == "en" else "Ligne 190.")
    assert line190["field_id"] in blank_by_id

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch38.pdf"
    schedule_output = tmp_path / f"t2sch38-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 38 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH38", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH38", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH38", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    readonly_after = read_form(schedule_output, database, "T2SCH38", EDITION, language, readonly_ids)
    assert {field["field_id"]: (field["value_status"], field["value"]) for field in readonly_after["fields"]} == {
        field_id: (blank_by_id[field_id]["value_status"], blank_by_id[field_id]["value"])
        for field_id in readonly_ids
    }


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule38_all_candidates_render_bilingually(tmp_path, language):
    _, _, schedule, manifest, _ = _fixtures(language)
    database = tmp_path / f"t2-sch38-render-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    fields = describe_form(database, "T2SCH38", language, EDITION)["semantic_fields"]
    values = _values(fields)
    output = tmp_path / f"t2sch38-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "T2SCH38", EDITION, language)
    assert filled["readback"] == values
    expected = [{
        "field_name": field["pdf_field_name_candidate"],
        "expected_value": (
            values[field["field_id"]].replace("-", "") if field["value_type"] == "date"
            else values[field["field_id"]]
        ),
        "page_index": min(widget["page_index"] for widget in field["widgets"]),
        "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
    } for field in fields if field["field_id"] in values]
    assert all(item["field_name"] for item in expected)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch38-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    rendered = json.loads(result.stdout)
    assert rendered["renderer"] == "Mozilla PDF.js"
    assert rendered["template_sha256"] == manifest["sha256"]
    assert rendered["checked_field_count"] == len(values)
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule38_complete_scoped_contract_through_cli(tmp_path, language):
    _, _, pdf, manifest, _ = _fixtures(language)
    manifest_path = pdf.with_suffix(".manifest.json")
    database = tmp_path / f"t2sch38-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH38", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 236
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    readonly = [field for field in fields if field["binding_status"] in {
        "candidate_read_only_calculated", "candidate_read_only_static",
    }]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 4 and len(writable) == 232
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 236
    assert counts["unmapped_widgets"] == 19
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 27

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 236
    assert len(blank_report["excluded_controls"]) == 27
    assert blank_report["issues"] == []
    assert all(field["evidence"] for field in blank_report["fields"])
    blank_by_id = {field["field_id"]: field for field in blank_report["fields"]}
    values = _values(writable)
    assert len(values) == 232

    values_path = tmp_path / f"t2sch38-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch38-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH38", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert len(fill_report["written"]) == 232

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    populated_by_id = {field["field_id"]: field for field in populated["fields"]}
    assert {field["field_id"]: field["value"] for field in populated["fields"]
            if field["field_id"] in values} == values
    assert {field["field_id"]: (field["value_status"], field["value"])
            for field in populated["fields"] if field["field_id"] not in values} == {
        field_id: (blank_by_id[field_id]["value_status"], blank_by_id[field_id]["value"])
        for field_id in (field["field_id"] for field in readonly)
    }


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule38_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    _, _, pdf, manifest, _ = _fixtures("en")
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch38-drift.sqlite")
