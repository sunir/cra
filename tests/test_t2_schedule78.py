"""Schedule 78 remains catalogued when CRA provides no purpose text."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "field_count", "xfa_field_count"), [
    ("en", "e", 320, 231),
    ("fr", "f", 321, 232),
])
def test_t2_schedule78_unresolved_purpose_and_amount_a_package_roundtrip(
    tmp_path, language, suffix, field_count, xfa_field_count,
):
    database = tmp_path / f"t2sch78-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2_result = ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch78-fill-25{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "" and manifest["purpose_status"] == "unresolved"
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        5, field_count, 224, xfa_field_count
    )
    replay = ingest_pdf(schedule, manifest, database)
    assert (replay["sha256"], replay["page_count"], replay["field_count"], replay["widget_count"]) == (
        result["sha256"], result["page_count"], result["field_count"], result["widget_count"]
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "T2SCH78", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    expected_lead = "Use this schedule" if language == "en" else "Utilisez cette annexe"
    assert contract["localization"]["purpose"].startswith(expected_lead)
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    assert contract["localization"]["landing_url"] == manifest["landing_url"]
    assert {source["metadata_key"] for source in contract["localization_sources"]} == {"title", "purpose"}
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 201
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 203
    assert coverage["unclassified_widgets"] == 0
    repeated_types = {
        "105": "enum", "110": "enum", "115": "enum", "120": "enum", "122": "text",
        "125": "decimal", "130": "decimal",
        "135": "decimal", "140": "decimal", "145": "decimal", "150": "decimal", "155": "percentage",
        "160": "decimal", "165": "enum", "415": "enum", "420": "enum", "425": "decimal",
        "430": "decimal", "435": "decimal", "440": "decimal", "445": "decimal", "450": "decimal",
        "500": "text", "505": "text", "510": "decimal", "515": "decimal", "520": "decimal",
    }
    repeated = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-row-occurrence-v1"
    ]
    assert len(repeated) == 135
    row_word = "Row" if language == "en" else "Rangée"
    for printed_line, expected_type in repeated_types.items():
        rows = [field for field in repeated if field["printed_identifier"] == printed_line]
        assert [field["occurrence"] for field in rows] == list(range(5))
        assert all(field["value_type"] == expected_type for field in rows)
        if printed_line in {"115", "120", "165", "425", "430", "435", "500", "515", "520"}:
            assert all(field["dataset_match_status"] == "explicit_no_bind" for field in rows)
            assert all(field["binding_status"] == "candidate_acroform_only" for field in rows)
        else:
            assert all(field["dataset_match_status"] == "unique_name_candidate" for field in rows)
        assert all(field["pdf_match_status"] == "unique_name_candidate" for field in rows)
        assert all(f"{row_word} {index}" in field["description"] for index, field in enumerate(rows, 1))

    annual_rows = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-calendar-year-row-v1"
    ]
    assert len(annual_rows) == 20
    annual_labels = (
        ["First calendar year", "Second calendar year", "Third calendar year",
         "Fourth calendar year", "Fifth calendar year"]
        if language == "en" else
        ["Première année civile", "Deuxième année civile", "Troisième année civile",
         "Quatrième année civile", "Cinquième année civile"]
    )
    for printed_line, expected_type in {"002": "percentage", "003": "percentage", "004": "decimal", "005": "decimal"}.items():
        rows = [field for field in annual_rows if field["printed_identifier"] == printed_line]
        assert [field["occurrence"] for field in rows] == list(range(5))
        assert all(field["value_type"] == expected_type for field in rows)
        assert all(year in field["description"] for year, field in zip(annual_labels, rows, strict=True))
        assert all(field["dataset_match_status"] == "unique_name_candidate" for field in rows)
        assert all(field["binding_status"] == "candidate" for field in rows)
        assert all(len(field["widgets"]) == 1 for field in rows)

    # These repeated columns explicitly declare bind match="none". Their exact
    # one-widget PDF paths and localized row labels support reviewed AcroForm-
    # only mappings, without claiming an XFA dataset binding.
    unbound_enum_rows = [
        field for field in repeated
        if field["printed_identifier"] in {"115", "120", "165"}
    ]
    assert len(unbound_enum_rows) == 15
    assert all(field["binding_status"] == "candidate_acroform_only" for field in unbound_enum_rows)
    assert all(field["dataset_match_status"] == "explicit_no_bind" for field in unbound_enum_rows)
    assert all(len(field["widgets"]) == 1 for field in unbound_enum_rows)
    unbound_rows = [
        field for field in repeated
        if field["printed_identifier"] in {"115", "120", "165", "425", "430", "435", "500", "515", "520"}
        and field["dataset_match_status"] == "explicit_no_bind"
    ]
    assert len(unbound_rows) == 45
    table_values = {}
    for index, field in enumerate(unbound_rows):
        if field["value_type"] == "enum":
            selectable = [
                option["option_value"] for option in field["options"]
                if not option["is_placeholder"] and not option["is_separator"]
            ]
            assert selectable, field["field_id"]
            value = selectable[index % len(selectable)]
        elif field["value_type"] == "decimal":
            value = "0" if index % 2 == 0 else "2345.67"
        elif field["value_type"] == "text":
            value = f"Partnership {index + 1}"
        else:
            raise AssertionError(field["value_type"])
        table_values[field["field_id"]] = value
    for index, field in enumerate(annual_rows):
        value = "12.34" if field["value_type"] == "percentage" else ("0" if index % 2 == 0 else "456.78")
        table_values[field["field_id"]] = value
    header_fields = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule78-header-date-exact-path-v1"
    ]
    assert len(header_fields) == 5
    header_values = {}
    for field in header_fields:
        identifier = field["printed_identifier"]
        if identifier == "business_number":
            value = "012345678AB0001"
        elif identifier == "corporation_name":
            value = "Example Schedule 78 Corporation"
        elif identifier == "fiscal_period_end":
            value = "2025-12-31"
        elif identifier == "101":
            value = "2020-01-01"
        elif identifier == "103":
            value = "2024-12-15"
        else:
            raise AssertionError(identifier)
        header_values[field["field_id"]] = value
        assert field["normalization_status"] == "candidate"
        assert len(field["widgets"]) == 1
        if language == "fr" and identifier in {"business_number", "corporation_name", "fiscal_period_end"}:
            assert field["binding_status"] == "candidate_acroform_only"
            assert field["dataset_match_status"] == "explicit_no_bind"
        else:
            assert field["binding_status"] == "candidate"
            assert field["dataset_match_status"] == "unique_name_candidate"
        if identifier in {"101", "103"}:
            assert field["value_type"] == "date"
            assert field["binding_status"] == "candidate"
            assert field["format_picture"] == "text{99999999}"
    table_values.update(header_values)
    assert len(table_values) == 70
    table_output = tmp_path / f"t2sch78-{language}-enum-table.pdf"
    table_fill = fill_form(
        schedule, table_values, table_output, database, "T2SCH78", manifest["edition"], language,
    )
    assert table_fill["readback"] == table_values
    table_read = read_form(
        table_output, database, "T2SCH78", manifest["edition"], language, list(table_values),
    )
    assert {item["field_id"]: item["value"] for item in table_read["fields"]} == table_values

    amount_a = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "amount_code" and field["printed_identifier"] == "A"
    )
    assert amount_a["field_id"] == f"T2SCH78:{manifest['edition']}:amount_code:A:0:decimal"
    assert amount_a["value_type"] == "decimal"
    assert amount_a["binding_status"] == "candidate"
    assert amount_a["description"] == (
        "Amount A. CCUS ITC. Total of lines 180, 185, and 190. Enter amount A on line 200 of Schedule 31, "
        "Investment Tax Credit – Corporations."
        if language == "en" else
        "Montant A. CII pour le CUSC. Total des lignes 180, 185 et 190. Inscrivez le montant A à la ligne 200 "
        "de l'annexe 31, Crédit d'impôt à l'investissement – Sociétés."
    )
    assert len(amount_a["widgets"]) == 1
    widget = amount_a["widgets"][0]
    assert widget["page_index"] == 1
    assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
    percentage = next(
        field for field in repeated
        if field["printed_identifier"] == "155" and field["occurrence"] == 0
    )
    percentage_output = tmp_path / f"t2sch78-{language}-percentage.pdf"
    percentage_fill = fill_form(
        schedule, {percentage["field_id"]: "12.34"}, percentage_output, database,
        "T2SCH78", manifest["edition"], language,
    )
    assert percentage_fill["readback"] == {percentage["field_id"]: "12.34"}
    percentage_read = read_form(
        percentage_output, database, "T2SCH78", manifest["edition"], language,
        [percentage["field_id"]],
    )["fields"][0]
    assert percentage_read["value"] == "12.34"
    assert percentage_read["raw_value"] == "12.34"
    assert not any(
        field["identifier_kind"] == "line" and field["printed_identifier"] == "200"
        and field["value_type"] == "decimal"
        for field in contract["semantic_fields"]
    )

    blank = read_form(schedule, database, "T2SCH78", manifest["edition"], language, [amount_a["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"

    schedule_output = tmp_path / f"t2sch78-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch78.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 78 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH78", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": {amount_a["field_id"]: "456.78", **table_values},
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    package_values = {amount_a["field_id"]: "456.78", **table_values}
    assert report["generated_documents"][1]["readback"] == package_values
    package_read = read_form(
        schedule_output, database, "T2SCH78", manifest["edition"], language,
        list(package_values),
    )
    assert {item["field_id"]: item["value"] for item in package_read["fields"]} == package_values

    zero_output = tmp_path / f"t2sch78-{language}-zero.pdf"
    zero = fill_form(
        schedule, {amount_a["field_id"]: "0"}, zero_output, database,
        "T2SCH78", manifest["edition"], language,
    )
    assert zero["readback"] == {amount_a["field_id"]: "0"}
    with sqlite3.connect(database) as db:
        dependencies = db.execute(
            "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH78'",
            (t2_result["sha256"],),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert dependencies
    assert all(row == ("T2SCH78", "T2SCH78", "written_only", "catalogued") for row in dependencies)


@pytest.mark.parametrize(("language", "suffix", "excluded_xfa_count"), [
    ("en", "e", 28), ("fr", "f", 29),
])
def test_t2_schedule78_complete_scoped_contract_through_cli(
    tmp_path, language, suffix, excluded_xfa_count,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch78-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch78-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH78", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 201
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert all(field["description"] and field["widgets"] for field in fields)
    enum_fields = [field for field in fields if field["value_type"] == "enum"]
    assert enum_fields
    assert all(
        any(option["mapping_status"] in {
            "mapped_by_xfa_saved_item_order",
            "verified_pdfjs_rendered_option",
            "verified_native_pdf_export_order",
        } for option in field["options"] if option["option_value"]
           and not option["is_placeholder"] and not option["is_separator"])
        for field in enum_fields
    )
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 203
    assert counts["unmapped_widgets"] == 21
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == excluded_xfa_count

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 201
    expected_exclusions = {
        "action_button_not_tax_data": 2,
        "informational_note_button_not_tax_data": 16,
        "page_metadata_not_tax_data": 10,
        "choice_option": 4,
    }
    if language == "fr":
        expected_exclusions["internal_layout_metadata"] = 1
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == expected_exclusions
    assert blank["issues"] == []
    assert all(field["value_status"] == "blank" and field["evidence"] for field in blank["fields"])

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] in {"decimal", "percentage"}:
            value = f"{(index + 1) * 3}.25"
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "enum":
            options = [option["option_value"] for option in field["options"]
                       if option["option_value"] and not option["is_placeholder"]]
            assert options
            value = options[0]
        else:
            assert field["value_type"] == "text"
            value = "A"
        values[field["field_id"]] = value
    assert len(values) == 201
    values_path = tmp_path / f"t2sch78-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch78-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH78", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert len(fill_report["written"]) == 201

    populated_process = cli("read", "--pdf", output, "--database", database)
    assert populated_process.returncode == 0, populated_process.stderr
    populated = json.loads(populated_process.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule78_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = ROOT / "data/sources/t2-schedules/t2sch78-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch78-drift.sqlite")
