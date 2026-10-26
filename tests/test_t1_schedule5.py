"""T1 Schedule 5 repeated printed-line normalization and package output."""

import json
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


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


def _cli_value(field):
    kind = field["value_type"]
    if kind == "decimal":
        return "1234.56"
    if kind == "identifier":
        return "123456789"
    if kind == "year":
        return "2004"
    if kind == "boolean":
        return True
    if kind == "text":
        return "0102" if field.get("format_picture") == "text{9999}" else "Dependent"
    raise AssertionError(f"unhandled value type {kind!r}")


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule5_writable_candidates_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s5-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
    schedule, manifest, result = _ingest(
        database, f"data/sources/t1-ontario/5000-s5-fill-25{suffix}.pdf"
    )
    assert result["field_count"] == (101 if language == "en" else 99)
    assert result["widget_count"] == 45 and result["xfa_field_count"] == 52
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "5000-S5", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    spouse_rows = {
        item["occurrence"]: item for item in contract["semantic_fields"]
        if item["printed_identifier"] == "30300" and item["value_type"] == "decimal"
    }
    assert set(spouse_rows) == set(range(5))
    assert len(contract["semantic_fields"]) == 33
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    detail_keys = {
        "eligible_dependant_address", "eligible_dependant_name",
        "eligible_dependant_relationship", "eligible_dependant_year_of_birth",
        "caregiver_dependant_address", "caregiver_dependant_name",
        "caregiver_dependant_relationship", "caregiver_dependant_year_of_birth",
    }
    dependant_fields = {
        item["printed_identifier"]: item for item in contract["semantic_fields"]
        if item["identifier_kind"] == "field_key" and item["printed_identifier"] in detail_keys
    }
    assert set(dependant_fields) == detail_keys
    assert all(field["binding_status"] == "candidate_acroform_only"
               and len(field["widgets"]) == 1 for field in dependant_fields.values())
    assert all(field["value_type"] == "year" for key, field in dependant_fields.items()
               if key.endswith("year_of_birth"))
    line_51120 = next(
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] == "51120"
    )
    assert line_51120["value_type"] == "decimal"
    assert line_51120["binding_status"] == "candidate_acroform_only"
    dependant_sin = next(
        field for field in contract["semantic_fields"] if field["value_type"] == "identifier"
    )
    assert dependant_sin["format_picture"] == "text{999999999}"
    status_controls = {
        item["printed_identifier"]: item for item in contract["semantic_fields"]
        if item["identifier_kind"] == "field_key" and item["printed_identifier"] in {
            "eligible_dependant_status_change", "eligible_dependant_status_change_date",
            "eligible_dependant_has_infirmity",
        }
    }
    assert set(status_controls) == {
        "eligible_dependant_status_change", "eligible_dependant_status_change_date",
        "eligible_dependant_has_infirmity",
    }
    assert status_controls["eligible_dependant_has_infirmity"]["pdf_match_status"] == "verified_checkbox_group"
    spouse_status = {
        field["value_type"]: field for field in contract["semantic_fields"]
        if field["printed_identifier"] == "30300"
        and field["source_template_path"]
        and "Line55220" in field["source_template_path"]
    }
    assert set(spouse_status) == {"boolean", "text"}
    for date_field in (spouse_status["text"], status_controls["eligible_dependant_status_change_date"]):
        assert date_field["format_picture"] == "text{9999}"
        assert date_field["filling_instructions"] == (
            "Month 2 digits. Day 2 digits." if language == "en" else "Mois 2 chiffres. Jour 2 chiffres."
        )
    for occurrence, subline in enumerate(range(1, 6)):
        field = spouse_rows[occurrence]
        assert f"Line {subline}." in field["description"] if language == "en" else f"Ligne {subline}." in field["description"]
        assert field["pdf_match_status"] == "unique_exact_path"
        assert field["widgets"] and all(widget["page_index"] == 1 for widget in field["widgets"])
        expected_binding = "candidate_read_only_calculated" if subline in {3, 5} else "candidate_acroform_only"
        assert field["binding_status"] == expected_binding

    caregiver_rows = {
        printed: {
            field["occurrence"] + 1: field
            for field in contract["semantic_fields"]
            if field["printed_identifier"] == printed and field["value_type"] == "decimal"
        }
        for printed in ("30400", "30425", "30450")
    }
    assert {key: set(rows) for key, rows in caregiver_rows.items()} == {
        "30400": {1, 2, 3, 4, 5}, "30425": {1, 2, 3, 4, 5}, "30450": {1, 2, 3},
    }
    expected_read_only = {"30400": {3, 5}, "30425": {1, 3, 5}, "30450": {1, 3}}
    expected_formulas = {"30400": {3, 5}, "30425": {3, 5}, "30450": {3}}
    for printed, rows in caregiver_rows.items():
        for subline, field in rows.items():
            localized_prefix = f"Line {printed}." if language == "en" else f"Ligne {printed}."
            assert field["description"].startswith(localized_prefix)
            assert field["pdf_match_status"] == "unique_exact_path"
            assert len(field["widgets"]) == 1
            assert field["binding_status"] == (
                "candidate_read_only_calculated" if subline in expected_read_only[printed]
                else "candidate_acroform_only"
            )

    with sqlite3.connect(database) as db:
        rule_rows = db.execute(
            "SELECT t.field_id, r.rule_kind, r.logic_status, l.language, l.rule_text "
            "FROM rule_field_targets t JOIN rules r USING(rule_id) "
            "JOIN rule_localizations l USING(rule_id) WHERE t.target_sha256=?",
            (manifest["sha256"],),
        ).fetchall()
    rules_by_field = {}
    for field_id, rule_kind, status, rule_language, text in rule_rows:
        rules_by_field.setdefault(field_id, []).append((rule_kind, status, rule_language, text))
    assert {row[0] for row in rules_by_field[spouse_rows[2]["field_id"]]} == {
        "calculation_instruction",
    }
    assert {row[0] for row in rules_by_field[spouse_rows[4]["field_id"]]} == {
        "calculation_instruction", "zero_floor_instruction",
    }
    assert all(row[1] == "written_only" and row[2] == language and row[3]
               for field_id in (spouse_rows[2]["field_id"], spouse_rows[4]["field_id"])
               for row in rules_by_field[field_id])
    for printed, rows in caregiver_rows.items():
            for subline, field in rows.items():
                kinds = {row[0] for row in rules_by_field.get(field["field_id"], [])}
                if subline in expected_formulas[printed]:
                    assert "calculation_instruction" in kinds
                else:
                    assert "calculation_instruction" not in kinds

    writable_values = {spouse_rows[index]["field_id"]: value for index, value in {
        0: "15000.00", 1: "2687.00", 3: "10000.00",
    }.items()}
    for printed, sublines in {"30400": {1, 2, 4}, "30425": {2, 4}, "30450": {2}}.items():
        for subline in sublines:
            writable_values[caregiver_rows[printed][subline]["field_id"]] = (
                "15000.00" if subline == 1 else "2687.00" if subline == 2 else "10000.00"
            )
    for key, field in dependant_fields.items():
        writable_values[field["field_id"]] = (
            "2004" if key.endswith("year_of_birth") else f"Dependant {key}"
        )
    writable_values[line_51120["field_id"]] = "987.65"
    writable_values[dependant_sin["field_id"]] = "123456789"
    writable_values[spouse_status["boolean"]["field_id"]] = True
    writable_values[spouse_status["text"]["field_id"]] = "0102"
    writable_values[status_controls["eligible_dependant_status_change"]["field_id"]] = False
    writable_values[status_controls["eligible_dependant_status_change_date"]["field_id"]] = "1125"
    writable_values[status_controls["eligible_dependant_has_infirmity"]["field_id"]] = True
    blank = read_form(
        schedule, database, "5000-S5", manifest["edition"], language, list(writable_values)
    )
    def is_blank_or_default_false(field):
        if not field["evidence"]:
            return False
        if field["value_type"] == "boolean":
            if field.get("pdf_match_status") == "verified_checkbox_group":
                return field["value_status"] == "blank" and field["value"] is None
            return field["value_status"] == "present" and field["value"] is False
        return field["value_status"] == "blank" and field["value"] is None

    assert all(is_blank_or_default_false(field) for field in blank["fields"]), [
        (field["field_id"], field["value_status"], field["value"])
        for field in blank["fields"] if not is_blank_or_default_false(field)
    ]

    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    return_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
    return_output = tmp_path / f"t1-{language}-with-s5.pdf"
    schedule_output = tmp_path / f"t1-s5-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_id: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S5", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": writable_values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [item["form_id"] for item in report["generated_documents"]] == ["5006-R", "5000-S5"]
    assert len(writable_values) == 24
    assert report["generated_documents"][1]["readback"] == writable_values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    readback = read_form(
        schedule_output, database, "5000-S5", manifest["edition"], language, list(writable_values)
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == writable_values

    boolean_fields = [spouse_status["boolean"], *[
        status_controls[key] for key in (
            "eligible_dependant_status_change", "eligible_dependant_has_infirmity",
        )
    ]]
    for selected in (True, False):
        boolean_values = {field["field_id"]: selected for field in boolean_fields}
        boolean_output = tmp_path / f"t1-s5-{language}-booleans-{selected}.pdf"
        boolean_result = fill_form(
            schedule, boolean_values, boolean_output, database,
            "5000-S5", manifest["edition"], language,
        )
        assert boolean_result["readback"] == boolean_values
    for index, date_field in enumerate((
        spouse_status["text"], status_controls["eligible_dependant_status_change_date"],
    )):
        invalid_output = tmp_path / f"t1-s5-{language}-invalid-month-day-{index}.pdf"
        with pytest.raises(ValueError, match="four-digit month/day"):
            fill_form(
                schedule, {date_field["field_id"]: "1A02"}, invalid_output, database,
                "5000-S5", manifest["edition"], language,
            )
        assert not invalid_output.exists()

    calculated_fields = [
        spouse_rows[subline]["field_id"] for subline in (2, 4)
    ] + [
        caregiver_rows[printed][subline]["field_id"]
        for printed, sublines in expected_read_only.items() for subline in sublines
    ]
    for index, calculated_id in enumerate(calculated_fields):
        rejected_output = tmp_path / f"t1-s5-{language}-calculated-{index}.pdf"
        with pytest.raises(ValueError, match="read-only"):
            fill_form(
                schedule, {calculated_id: "17687.00"}, rejected_output, database,
                "5000-S5", manifest["edition"], language,
            )
        assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule5_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Exercise the full 33-field Schedule 5 contract through the CLI."""
    pdf = ROOT / f"data/sources/t1-ontario/5000-s5-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s5-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "5000-S5", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 33
    readonly = [field for field in fields if field["access"] == "readOnly"
                or field["binding_status"].startswith("candidate_read_only")]
    writable = [field for field in fields if field not in readonly]
    assert len(writable) == 24 and len(readonly) == 9
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 34
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 33 and blank["issues"] == []

    values = {field["field_id"]: _cli_value(field) for field in writable}
    assert len(values) == 24
    values_path = tmp_path / f"t1-s5-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t1-s5-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S5", "--edition", manifest["edition"], "--language", language,
                 "--database", database)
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
    rejected_path = tmp_path / f"t1-s5-readonly-{language}.json"
    rejected_path.write_text(json.dumps(rejected_values), encoding="utf-8")
    rejected_output = tmp_path / f"t1-s5-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_path,
                   "--output", rejected_output, "--form", "5000-S5",
                   "--edition", manifest["edition"], "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule5_scope_rejects_manifest_drift(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t1-ontario/5000-s5-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["unmapped_widget_count"] -= 1
    with pytest.raises(ValueError, match="unmapped_widget_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"t1-s5-bad-scope-{language}.sqlite")
