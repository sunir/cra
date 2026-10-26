"""Bilingual Schedule 31 fields use the T2 package output contract."""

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


@pytest.mark.parametrize(("language", "suffix", "field_count", "semantic_count"), [
    ("en", "e", 385, 278),
    ("fr", "f", 388, 278),
])
def test_t2_schedule31_all_semantic_fields_roundtrip_and_generate_in_package(
    tmp_path, language, suffix, field_count, semantic_count,
):
    database = tmp_path / f"t2sch31-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2_result = ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch31-fill-26{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        11, field_count, 310, 301 if language == "en" else 300
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "T2SCH31", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["landing_url"] == manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == semantic_count
    repeated = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-row-occurrence-v1"
    ]
    assert len(repeated) == 64
    expected_repeated_types = {
        "105": "text", "110": "text", "115": "date", "120": "text",
        "125": "decimal", "601": "text", "602": "text",
        "603": "decimal", "604": "decimal", "605": "decimal",
        "700": "decimal", "710": "decimal", "720": "percentage",
        "730": "decimal", "740": "decimal", "750": "decimal",
    }
    row_word = "Row" if language == "en" else "Rangée"
    for printed_line, expected_type in expected_repeated_types.items():
        rows = [field for field in repeated if field["printed_identifier"] == printed_line]
        assert [field["occurrence"] for field in rows] == list(range(4))
        assert all(field["value_type"] == expected_type for field in rows)
        expected_dataset_status = (
            "explicit_no_bind" if printed_line in {
                "125", "603", "604", "605", "700", "710", "720", "730", "740", "750",
            }
            else "unique_name_candidate"
        )
        assert all(field["dataset_match_status"] == expected_dataset_status for field in rows)
        assert all(field["pdf_match_status"] == "unique_name_candidate" for field in rows)
        assert all(f"{row_word} {index}" in field["description"] for index, field in enumerate(rows, 1))
    instances = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-instance-occurrence-v1"
    ]
    assert len(instances) == 26
    expected_instance_codes = {"5B", "5C", "5F", "11I", "12B", "12C", "12F", "18B", "20B", "20C", "20F", "22B", "22C"}
    instance_word = "Instance" if language == "en" else "Cas"
    for code in expected_instance_codes:
        fields = [field for field in instances if field["printed_identifier"] == code]
        assert [field["occurrence"] for field in fields] == [0, 1]
        assert all(field["value_type"] == "decimal" for field in fields)
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in fields)
        assert all(field["pdf_match_status"] == "unique_name_candidate" for field in fields)
        assert all(f"{instance_word} {index}" in field["description"] for index, field in enumerate(fields, 1))
    calculated_cells = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule31-part16-formula-cell-v1"
    ]
    assert len(calculated_cells) == 12
    expected_calculated_keys = {
        "part16_table1_column4_amount",
        "part16_table2_column_d_amount",
        "part16_table2_column_f_amount",
    }
    for key in expected_calculated_keys:
        fields = [field for field in calculated_cells if field["printed_identifier"] == key]
        assert [field["occurrence"] for field in fields] == list(range(4))
        assert all(field["value_type"] == "decimal" for field in fields)
        assert all(field["binding_status"] == "candidate_acroform_only" for field in fields)
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in fields)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in fields)
    part10 = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule31-part10-amount-v1"
    ]
    assert len(part10) == 16
    assert {field["printed_identifier"] for field in part10} == {
        f"part10_{part}_{code}"
        for part in ("part10a", "part10b")
        for code in ("10a", "10b", "10c", "10d_1", "10d_2", "10d_3", "400", "410")
    }
    assert all(field["value_type"] == "decimal" for field in part10)
    assert all(field["dataset_match_status"] == "explicit_no_bind" for field in part10)
    assert all(field["pdf_match_status"] == "unique_exact_path" for field in part10)
    assert all(field["binding_status"] == "candidate_acroform_only" for field in part10)
    identity_and_amounts = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule31-identity-and-amount-v1"
    ]
    assert len(identity_and_amounts) == 7
    assert {field["printed_identifier"]: field["value_type"] for field in identity_and_amounts} == {
        "business_number": "identifier", "corporation_name": "text", "fiscal_period_end": "date",
        "part3_line_103_agricultural_organization_contributions": "decimal",
        "part5_line_240_qualified_property": "decimal", "part8_line_370_repayments": "decimal",
        "part11_repayments_from_line_370": "decimal",
    }
    assert all(field["pdf_match_status"] == "unique_exact_path" for field in identity_and_amounts)
    assert all(field["binding_status"] == "candidate_acroform_only"
               for field in identity_and_amounts if field["value_type"] == "decimal")
    previous_year_dates = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule31-previous-tax-year-date-v1"
    ]
    assert len(previous_year_dates) == 9
    assert {field["printed_identifier"] for field in previous_year_dates} == {
        "part6_previous_tax_year_end", "part13_previous_tax_year_end", "part21_previous_tax_year_end"
    }
    for key in {field["printed_identifier"] for field in previous_year_dates}:
        group = [field for field in previous_year_dates if field["printed_identifier"] == key]
        assert [field["occurrence"] for field in group] == [0, 1, 2]
        assert all(field["value_type"] == "date" for field in group)
        assert all(field["dataset_match_status"] == "acroform_only_exact_path" for field in group)
        assert all(field["binding_status"] == "candidate_acroform_only" for field in group)
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in group)
    repeated_values = {}
    repeated_text = {
        "105": lambda row: str(row),
        "110": lambda row: f"Investment {row}",
        "120": lambda row: "NS" if row == 1 else f"Province {row}",
        "601": lambda row: f"Apprentice {row}",
        "602": lambda row: "Carpenter" if row == 1 else f"Trade {row}",
    }
    for field in repeated:
        row = field["occurrence"] + 1
        if field["printed_identifier"] == "115":
            value = f"2025-0{row}-15"
        elif field["value_type"] in {"decimal", "percentage"}:
            value = "12.50" if field["value_type"] == "percentage" else f"{row * 100}.75"
        else:
            value = repeated_text[field["printed_identifier"]](row)
        repeated_values[field["field_id"]] = value

    line = next(field for field in contract["semantic_fields"] if field["printed_identifier"] == "140")
    boolean_fields = [field for field in contract["semantic_fields"] if field["value_type"] == "boolean"]
    assert len(boolean_fields) == 7
    raw_fields = {field["template_path"]: field for field in contract["artifacts"][0]["fields"]}
    yes_label, no_label = ("Yes", "No") if language == "en" else ("Oui", "Non")
    for field in boolean_fields:
        raw = raw_fields[field["source_template_path"]]
        assert raw["control_type"] == "exclusiveGroup"
        assert [(state["label"], state["value"]) for state in raw["control_states"]] == [
            (yes_label, "1"), (no_label, "2"),
        ]
        assert len(field["widgets"]) == 2
    assert line["identifier_kind"] == "line"
    assert line["value_type"] == "decimal"
    assert line["binding_status"] == "candidate_acroform_only"
    assert line["pdf_match_status"] == "unique_name_candidate"
    assert line["description"] == (
        "Line 140. Clean hydrogen ITC. From schedule 74."
        if language == "en" else "Ligne 140. CII pour l'hydrogène propre. Annexe 74."
    )
    assert len(line["widgets"]) == 1
    widget = line["widgets"][0]
    assert widget["page_index"] == 10
    assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]

    blank_ids = [field["field_id"] for field in contract["semantic_fields"]]
    blank = read_form(schedule, database, "T2SCH31", manifest["edition"], language, blank_ids)
    assert len(blank["fields"]) == semantic_count
    assert all(item["value"] is None and item["value_status"] == "blank" for item in blank["fields"])

    schedule_output = tmp_path / f"t2sch31-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch31.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    schedule_values = {}
    for index, field in enumerate(contract["semantic_fields"]):
        field_type = field["value_type"]
        if field_type == "identifier":
            value = "123456789RC0001"
        elif field_type == "decimal":
            value = f"{index + 1}.25"
        elif field_type == "percentage":
            value = "12.50"
        elif field_type == "date":
            value = "2025-12-31" if field["printed_identifier"] == "fiscal_period_end" else f"2025-0{field['occurrence'] + 1}-15"
        elif field_type == "boolean":
            value = index % 2 == 0
        elif field["field_id"] in repeated_values:
            value = repeated_values[field["field_id"]]
        else:
            value = f"S31-{index + 1}"
        schedule_values[field["field_id"]] = value
    schedule_values[line["field_id"]] = "123.45"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 31 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH31", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": schedule_values,
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH31", "schedule")
    ]
    assert report["generated_documents"][1]["readback"] == schedule_values
    readback = read_form(
        schedule_output, database, "T2SCH31", manifest["edition"], language, list(schedule_values)
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == schedule_values
    for field in readback["fields"]:
        if field["value_type"] == "boolean":
            expected_xfa = "1" if field["value"] else "2"
            expected_pdf = "/0" if field["value"] else "/1"
            assert field["raw_value"] == {"xfa": expected_xfa, "pdf": expected_pdf}

    zero_output = tmp_path / f"t2sch31-{language}-zero.pdf"
    zero = fill_form(
        schedule, {line["field_id"]: "0"}, zero_output, database,
        "T2SCH31", manifest["edition"], language,
    )
    assert zero["readback"] == {line["field_id"]: "0"}
    with sqlite3.connect(database) as db:
        dependencies = db.execute(
            "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH31'",
            (t2_result["sha256"],),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert dependencies
    assert all(row == ("T2SCH31", "T2SCH31", "written_only", "catalogued") for row in dependencies)


@pytest.mark.parametrize(("language", "suffix", "unresolved_xfa_count"), [
    ("en", "e", 16), ("fr", "f", 15),
])
def test_t2_schedule31_complete_scoped_contract_through_cli(
    tmp_path, language, suffix, unresolved_xfa_count,
):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch31-fill-26{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch31-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH31", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 278
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 285
    assert counts["unmapped_widgets"] == 25
    assert counts["unresolved_xfa_fields"] == unresolved_xfa_count
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert all(field["description"] and field["widgets"] for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 278 and blank["issues"] == []
    assert all(field["value_status"] == "blank" and field["evidence"] for field in blank["fields"])
    expected_exclusions = {
        "action_button_not_tax_data": 1,
        "choice_option": 14,
    }
    if language == "en":
        expected_exclusions.update({
            "warning_button_not_tax_data": 14,
            "internal_layout_metadata": 1,
        })
    else:
        expected_exclusions.update({
            "warning_button_not_tax_data": 12,
            "informational_note_button_not_tax_data": 2,
        })
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == expected_exclusions

    values = {}
    for index, field in enumerate(fields):
        field_type = field["value_type"]
        if field_type == "identifier":
            value = "123456789RC0001"
        elif field_type == "decimal":
            value = f"{index + 1}.25"
        elif field_type == "percentage":
            value = "12.50"
        elif field_type == "date":
            value = "2025-12-31" if field["printed_identifier"] == "fiscal_period_end" else "2025-01-15"
        elif field_type == "boolean":
            value = index % 2 == 0
        elif field_type == "text":
            value = f"S31-{index + 1}"
        else:
            raise AssertionError(f"unexpected Schedule 31 value type {field_type!r}")
        values[field["field_id"]] = value
    assert len(values) == 278
    values_path = tmp_path / f"t2sch31-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch31-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH31", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    readback_process = cli("read", "--pdf", output, "--database", database)
    assert readback_process.returncode == 0, readback_process.stderr
    readback = json.loads(readback_process.stdout)
    Draft202012Validator(schema).validate(readback)
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])


@pytest.mark.parametrize("drift", ["field_count", "excluded_path"])
def test_t2_schedule31_capability_scope_rejects_drift(tmp_path, drift):
    pdf = ROOT / "data/sources/t2-schedules/t2sch31-fill-26e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if drift == "field_count":
        manifest["capability_scope"]["semantic_field_count"] += 1
    else:
        manifest["capability_scope"]["excluded_xfa_paths"][0] += ".changed"
    manifest_path = tmp_path / f"t2sch31-drift-{drift}.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", manifest_path,
         "--pdf", pdf, "--database", tmp_path / f"{drift}.sqlite"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert "capability scope" in result.stderr.lower() or "unclassified" in result.stderr.lower()
