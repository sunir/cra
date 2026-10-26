"""Schedule 21 preserves its printed amount IDs separately from T2 line references."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "field_count"), [
    ("en", "e", 385),
    ("fr", "f", 385),
])
def test_t2_schedule21_amount_total_roundtrips_with_destination_line_evidence(
    tmp_path, language, suffix, field_count,
):
    database = tmp_path / f"t2sch21-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2_result = ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch21-fill-26{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        5, field_count, 265, 271
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "T2SCH21", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["landing_url"] == manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["xfa_fields"] == 271
    assert coverage["normalized_xfa_fields"] == 247
    assert coverage["accounted_xfa_fields"] == 271
    assert coverage["unresolved_xfa_fields"] == 24
    assert coverage["unclassified_xfa_fields"] == 0
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0
    assert len(contract["semantic_fields"]) == 247
    repeated_lines = {"110", "120", "130", "180", "210", "220", "230", "280", "348", "350", "360", "380", "901", "902", "903"}
    repeated = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-row-occurrence-v1"
    ]
    assert len(repeated) == 75
    row_word = "Row" if language == "en" else "Rangée"
    for printed_line in repeated_lines:
        rows = [field for field in repeated if field["printed_identifier"] == printed_line]
        assert [field["occurrence"] for field in rows] == list(range(5))
        assert all(field["value_type"] == "decimal" for field in rows)
        assert all(field["dataset_match_status"] == "unique_name_candidate" for field in rows)
        assert all(field["pdf_match_status"] == "unique_name_candidate" for field in rows)
        assert all(f"{row_word} {index}" in field["description"] for index, field in enumerate(rows, 1))

    # These identifiers belong to the Schedule 21 fields. References to T2
    # return lines stay in source evidence and do not become printed IDs here.
    fields_by_key = {
        (field["identifier_kind"], field["printed_identifier"]): field
        for field in contract["semantic_fields"]
    }
    headers = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "other"
        and field["printed_identifier"] in {"business_number", "corporation_name", "fiscal_period_end"}
    }
    assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
    assert headers["business_number"]["value_type"] == "identifier"
    assert headers["corporation_name"]["value_type"] == "text"
    assert headers["fiscal_period_end"]["value_type"] == "date"
    assert all(
        field["description"] and field["binding_status"] == "candidate"
        and len(field["widgets"]) == 1
        for field in headers.values()
    )
    extra_fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "other"
        and field["printed_identifier"] in {"foreign_source_country", "claiming_province_or_territory"}
    }
    assert set(extra_fields) == {"foreign_source_country", "claiming_province_or_territory"}
    assert all(
        field["value_type"] == "text" and field["binding_status"] == "candidate"
        and field["dataset_match_status"] == "unique_name_candidate"
        and field["pdf_match_status"] == "unique_exact_path"
        and field["description"] and len(field["widgets"]) == 1
        for field in extra_fields.values()
    )
    table_columns = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule21-line-column-v1"
    ]
    assert len(table_columns) == 70
    assert {field["printed_identifier"] for field in table_columns} == {
        f"{line}.{column}" for line, columns in {
            "100": ("1E", "1F", "1G", "1H"),
            "200": ("2E", "2F", "2G", "2H", "2I"),
            "345": ("3L", "3P", "3Q", "3R"),
            "900": ("4U",),
        }.items() for column in columns
    }
    assert all(
        field["identifier_kind"] == "line_column" and field["value_type"] == "decimal"
        and field["binding_status"] == "candidate"
        and field["dataset_match_status"] == "unique_name_candidate"
        and field["pdf_match_status"] == "unique_exact_path"
        and field["description"] and len(field["widgets"]) == 1
        for field in table_columns
    )
    for printed_identifier in {field["printed_identifier"] for field in table_columns}:
        fields = [field for field in table_columns if field["printed_identifier"] == printed_identifier]
        assert [field["occurrence"] for field in fields] == list(range(5))
    provincial_columns = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule21-provincial-column-v1"
    ]
    assert len(provincial_columns) == 6
    assert {field["printed_identifier"] for field in provincial_columns} == {
        f"province_{province}_column_{column}"
        for province in ("BC", "QC") for column in ("5C", "5E", "5F")
    }
    assert all(
        field["value_type"] == "decimal" and field["binding_status"] == "candidate"
        and field["dataset_match_status"] == "unique_name_candidate"
        and field["pdf_match_status"] == "unique_exact_path"
        and field["description"] and len(field["widgets"]) == 1
        for field in provincial_columns
    )
    calculation_fields = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule21-calculation-path-v1"
    ]
    assert len(calculation_fields) == 25
    assert all(
        field["binding_status"] == "candidate" and field["value_type"] == "decimal"
        and field["description"] and len(field["widgets"]) == 1
        for field in calculation_fields
    )
    rate_field = fields_by_key[("other", "provincial_territorial_tax_rate")]
    assert rate_field["value_type"] == "percentage"
    assert rate_field["method_version"] == "t2-schedule21-province-rate-exact-path-v1"
    assert rate_field["description"]
    assert {field["printed_identifier"] for field in calculation_fields
            if field["identifier_kind"] == "line"} == {"600", "610", "620"}
    assert all(("amount_code", code) in fields_by_key for code in ("6I", "7A", "8A"))
    rule_source = (
        "form1.Page1.P1_content.P1_table.Row1.Cell5" if language == "en"
        else "form1.Page1.P1_content.P1_table.Rangée1.Cellule5"
    )
    column_rule = next(
        rule for rule in contract["rules"]
        if rule["rule_kind"] == "calculation_instruction"
        and rule["source_template_path"] == rule_source
    )
    assert column_rule["logic_status"] == "written_only"
    assert "1C" in column_rule["rule_text"] and "1D" in column_rule["rule_text"]
    subtotal_source = (
        "form1.Page3.P6_content.Amount_6F.Input1_6F" if language == "en"
        else "form1.Page3.P6_content.Amount_6F.Input1_6F"
    )
    subtotal_rule = next(
        rule for rule in contract["rules"]
        if rule["rule_kind"] == "calculation_instruction"
        and rule["source_template_path"] == subtotal_source
    )
    assert subtotal_rule["logic_status"] == "written_only"
    country_rows = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule21-country-row-v1"
    ]
    assert len(country_rows) == 20
    assert {field["printed_identifier"] for field in country_rows} == {"100", "200", "345", "900"}
    assert all(
        field["value_type"] == "text" and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "acroform_only_exact_path"
        and field["pdf_match_status"] == "unique_exact_path"
        and field["description"] and len(field["widgets"]) == 1
        and field["widgets"][0]["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and field["widgets"][0]["x1"] > field["widgets"][0]["x0"]
        and field["widgets"][0]["y1"] > field["widgets"][0]["y0"]
        for field in country_rows
    )
    assert ("amount_code", "6B") in fields_by_key
    assert ("amount_code", "8C") in fields_by_key
    assert ("column_total", "1I") in fields_by_key
    assert not {
        ("line", printed) for printed in ("332", "352", "604", "608", "632", "636", "638")
    } & fields_by_key.keys()
    total = fields_by_key[("column_total", "1I")]
    assert total["value_type"] == "decimal"
    assert total["binding_status"] == "candidate"
    assert total["description"] == (
        "Total deductible federal foreign non-business income tax credit. Total of column 1I. "
        "Enter the total deductible federal foreign non-business income tax credit, or a lesser amount, "
        "on line 632 of the T2 return."
        if language == "en" else
        "Total du crédit fédéral déductible pour impôt étranger sur le revenu non tiré d'une entreprise. "
        "Total de la colonne 1I. Inscrivez à la ligne 632 de la déclaration T2, le montant total du "
        "crédit fédéral déductible pour impôt étranger sur le revenu non tiré d'une entreprise ou un montant moins élevé."
    )
    assert len(total["widgets"]) == 1
    assert total["widgets"][0]["page_index"] == 0
    assert total["widgets"][0]["coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert total["widgets"][0]["x1"] > total["widgets"][0]["x0"]
    assert total["widgets"][0]["y1"] > total["widgets"][0]["y0"]

    line_reference = next(
        ref for ref in contract["artifacts"][0]["field_references"]
        if ref["source_identifier"] == "1I" and ref["target_identifier"] == "632"
    )
    assert line_reference["target_form_id"] == "T2"
    assert line_reference["target_identifier_kind"] == "line"
    assert line_reference["relationship"] == "label_mentions_t2_line"

    blank = read_form(schedule, database, "T2SCH21", manifest["edition"], language, [total["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"
    schedule_output = tmp_path / f"t2sch21-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch21.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    values = {
        total["field_id"]: "456.78",
        headers["business_number"]["field_id"]: "123456789RC0001",
        headers["corporation_name"]["field_id"]: "Example Corporation",
        headers["fiscal_period_end"]["field_id"]: "2025-12-31",
        extra_fields["foreign_source_country"]["field_id"]: "Canada",
        extra_fields["claiming_province_or_territory"]["field_id"]: "Ontario",
    }
    values.update({
        field["field_id"]: f"Country {field['printed_identifier']} row {field['occurrence'] + 1}"
        for field in country_rows
    })
    values.update({
        field["field_id"]: f"{1000 + field['occurrence']}.25"
        for field in table_columns
    })
    values.update({field["field_id"]: "25.50" for field in provincial_columns})
    for field in contract["semantic_fields"]:
        field_id = field["field_id"]
        if field_id in values:
            continue
        if field["value_type"] == "decimal":
            values[field_id] = f"{2000 + field['occurrence']}.75"
        elif field["value_type"] == "text":
            values[field_id] = f"Sample {field['printed_identifier']} {field['occurrence'] + 1}"
        elif field["value_type"] == "date":
            values[field_id] = "2025-12-31"
        elif field["value_type"] == "identifier":
            values[field_id] = "123456789RC0001"
        elif field["value_type"] == "percentage":
            values[field_id] = "12.50"
        else:
            pytest.fail(f"No Schedule 21 roundtrip sample for {field['value_type']!r}")
    assert len(values) == len(contract["semantic_fields"]) == 247
    assert all(
        field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and len(field["widgets"]) == 1
        and field["widgets"][0]["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and field["widgets"][0]["x1"] > field["widgets"][0]["x0"]
        and field["widgets"][0]["y1"] > field["widgets"][0]["y0"]
        for field in contract["semantic_fields"]
    )
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 21 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH21", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": values,
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert report["generated_documents"][1]["readback"] == values
    readback = read_form(schedule_output, database, "T2SCH21", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert next(field for field in readback["fields"]
                if field["field_id"] == headers["fiscal_period_end"]["field_id"])["raw_value"] == "20251231"

    zero_output = tmp_path / f"t2sch21-{language}-zero.pdf"
    filled_zero = fill_form(
        schedule, {total["field_id"]: "0"}, zero_output, database,
        "T2SCH21", manifest["edition"], language,
    )
    assert filled_zero["readback"] == {total["field_id"]: "0"}

    # Ingesting the same edition and artifact again refreshes fields/references
    # without restoring the erroneous T2-line-as-Schedule-21-identifier mapping.
    repeat = ingest_pdf(schedule, manifest, database)
    assert repeat["sha256"] == result["sha256"]
    with sqlite3.connect(database) as db:
        stale = db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T2SCH21' AND edition_id=? "
            "AND identifier_kind='line' AND printed_identifier IN ('332','352','604','608','632','636','638')",
            (manifest["edition"],),
        ).fetchone()[0]
        references = db.execute(
            "SELECT count(*) FROM field_references WHERE sha256=? AND relationship='label_mentions_t2_line'",
            (manifest["sha256"],),
        ).fetchone()[0]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert stale == 0
    assert references == len(contract["artifacts"][0]["field_references"])
    assert t2_result["sha256"]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule21_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch21-fill-26{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch21-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", schedule,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]

    described = cli("describe", "--form", "T2SCH21", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 247
    assert all(field["access"] != "readOnly" for field in fields)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 247
    assert counts["unmapped_widgets"] == 18
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 24

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 247
    assert len(blank_report["excluded_controls"]) == 24

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.37"
        elif field["value_type"] == "percentage":
            value = "12.50"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        else:
            assert field["value_type"] == "text"
            value = f"Schedule 21 field {index + 1}"
        values[field["field_id"]] = value
    assert len(values) == 247

    values_path = tmp_path / f"sch21-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"sch21-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH21", "--edition", manifest["edition"],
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
def test_t2_schedule21_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch21-fill-26e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"bad-sch21-{invalid_scope}.sqlite")
