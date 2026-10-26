"""Schedule 7's selected decimal fields run through bilingual T2 package output."""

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
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "field_count"), [
    ("en", "e", 406),
    ("fr", "f", 411),
])
def test_t2_schedule7_line_009_roundtrips_and_generates_in_bilingual_package(
    tmp_path, language, suffix, field_count,
):
    database = tmp_path / f"t2sch7-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2_result = ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch7-fill-25{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        7, field_count, 261, 270
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "T2SCH7", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["landing_url"] == manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 235
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 235
    assert coverage["unresolved_xfa_fields"] == 35
    assert coverage["unclassified_widgets"] == 0
    repeated = [
        field for field in contract["semantic_fields"]
        if field["method_version"] == "printed-identifier-explicit-row-occurrence-v1"
    ]
    repeated_types = {
        "200": "text", "405": "text", "406": "text", "410": "text", "411": "identifier", "412": "text",
        "415": "date", "416": "date", "425": "text", "426": "text", "430": "text",
        "435": "date", "436": "date", "600": "text", "610": "decimal", "620": "decimal",
    }
    assert len(repeated) == 80
    row_word = "Row" if language == "en" else "Rangée"
    for printed_line, expected_type in repeated_types.items():
        rows = [field for field in repeated if field["printed_identifier"] == printed_line]
        assert [field["occurrence"] for field in rows] == list(range(5))
        assert all(field["value_type"] == expected_type for field in rows)
        assert all(field["dataset_match_status"] == "unique_name_candidate" for field in rows)
        assert all(field["pdf_match_status"] == "unique_name_candidate" for field in rows)
        assert all(f"{row_word} {index}" in field["description"] for index, field in enumerate(rows, 1))

    line = next(field for field in contract["semantic_fields"] if field["printed_identifier"] == "009")
    assert line["value_type"] == "decimal"
    assert line["binding_status"] == "candidate_acroform_only"
    assert line["pdf_match_status"] == "unique_name_candidate"
    assert line["description"] == (
        "Line 009. Eligible portion of allowable capital losses for the year, including allowable business investment losses."
        if language == "en" else
        "Ligne 009. Fraction admissible des pertes en capital déductibles de l'année, "
        "incluant les pertes déductibles au titre d'un placement d'entreprise."
    )
    assert len(line["widgets"]) == 1
    assert line["widgets"][0]["page_index"] == 1
    assert line["widgets"][0]["coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert line["widgets"][0]["x1"] > line["widgets"][0]["x0"]
    assert line["widgets"][0]["y1"] > line["widgets"][0]["y0"]

    blank = read_form(schedule, database, "T2SCH7", manifest["edition"], language, [line["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"
    schedule_output = tmp_path / f"t2sch7-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch7.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 7 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH7", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": {line["field_id"]: "9876.54"},
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH7", "schedule")
    ]
    assert report["generated_documents"][1]["readback"] == {line["field_id"]: "9876.54"}
    assert read_form(
        schedule_output, database, "T2SCH7", manifest["edition"], language, [line["field_id"]]
    )["fields"][0]["value"] == "9876.54"

    zero_output = tmp_path / f"t2sch7-{language}-zero.pdf"
    filled_zero = fill_form(
        schedule, {line["field_id"]: "0"}, zero_output, database,
        "T2SCH7", manifest["edition"], language,
    )
    assert filled_zero["readback"] == {line["field_id"]: "0"}
    with sqlite3.connect(database) as db:
        dependencies = db.execute(
            "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH7'",
            (t2_result["sha256"],),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert dependencies
    assert all(row == ("T2SCH7", "T2SCH7", "written_only", "catalogued") for row in dependencies)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule7_all_mapped_candidates_roundtrip_in_package(tmp_path, language, suffix):
    """Roundtrip every mapped Schedule 7 candidate and its occurrence-specific values."""
    database = tmp_path / f"t2sch7-all-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch7-fill-25{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(schedule, manifest, database)
    contract = describe_form(database, "T2SCH7", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 235
    read_validator = Draft202012Validator(json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    ))
    blank_read = read_form(schedule, database, "T2SCH7", manifest["edition"], language)
    read_validator.validate(blank_read)
    assert blank_read["status"] == "complete_for_selected_fields"
    assert all(field["value_status"] == "blank" for field in blank_read["fields"])
    with sqlite3.connect(database) as db:
        expected_xfa_inventory = {
            row[0] for row in db.execute(
                "SELECT DISTINCT COALESCE(s.field_id, x.template_path) "
                "FROM xfa_fields x LEFT JOIN field_bindings b "
                "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                "LEFT JOIN semantic_fields s ON s.field_id=b.field_id WHERE x.sha256=?",
                (manifest["sha256"],),
            )
        }
    excluded_ids = {item["field_id"] for item in blank_read["excluded_controls"]}
    assert {field["field_id"] for field in blank_read["fields"]} | excluded_ids == expected_xfa_inventory
    assert len(blank_read["fields"]) == len(fields) == 235
    assert len(blank_read["excluded_controls"]) == 35
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["unclassified_widgets"] == 0
    endnotes = [
        item for item in coverage["unmapped_pdf_fields"]
        if item["field_name"].rsplit(".", 1)[-1].split("[", 1)[0].startswith(
            "Endnote" if language == "en" else "Notes_de_fin"
        )
    ]
    assert all(item["status"] == "informational_endnote_not_tax_data" for item in endnotes)
    if language == "en":
        assert "Endnote2_3" in [item["field_name"].rsplit(".", 1)[-1].split("[", 1)[0] for item in endnotes]
    repeated_codes = {"A", "C", "D", "G", "H", "K", "L", "U", "X"}
    repeated = [
        field for field in fields
        if field["identifier_kind"] == "amount_code"
        and field["printed_identifier"] in repeated_codes
    ]
    assert len(repeated) == 18
    assert {
        code: sorted(field["occurrence"] for field in repeated if field["printed_identifier"] == code)
        for code in repeated_codes
    } == {code: [0, 1] for code in repeated_codes}
    assert all(
        field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in repeated
    )
    part4_fields = [
        field for field in fields
        if field["method_version"].startswith("t2-schedule7-part4-")
    ]
    assert len(part4_fields) == 71
    assert sum(field["identifier_kind"] == "line" for field in part4_fields) == 61
    assert sum(field["identifier_kind"] == "field_key" for field in part4_fields) == 10
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in part4_fields
    )
    for printed_line in {"300", "310", "311", "315", "320", "325", "330", "335", "336", "340", "420", "440"}:
        rows = [field for field in part4_fields if field["printed_identifier"] == printed_line]
        assert [field["occurrence"] for field in rows] == list(range(5))
    assert [field["occurrence"] for field in part4_fields
            if field["printed_identifier"] == "400"] == [0]
    assert all(field["occurrence"] == 0 for field in part4_fields if field["identifier_kind"] == "field_key")
    headers = {
        field["printed_identifier"]: field for field in fields
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"] in {"business_number", "tax_year_end", "corporation_name"}
    }
    assert set(headers) == {"business_number", "tax_year_end", "corporation_name"}
    parts5_7 = [field for field in fields if field["method_version"] == "t2-schedule7-parts5-7-totals-v1"]
    assert len(parts5_7) == 8
    assert {(field["identifier_kind"], field["printed_identifier"], field["occurrence"])
            for field in parts5_7} == {
        ("amount_code", "AA", 0), ("amount_code", "BB", 0), ("amount_code", "BB", 1),
        ("amount_code", "CC", 0), ("amount_code", "DD", 0),
        ("line", "530", 0), ("line", "615", 0), ("line", "625", 0),
    }
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and field["dataset_match_status"] == "explicit_no_bind"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in parts5_7
    )
    values = {}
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
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value

    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch7-all.pdf"
    schedule_output = tmp_path / f"t2sch7-{language}-all.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 7 all-fields test"},
        "schedule_outputs": [{
            "form_id": "T2SCH7", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    generated = next(item for item in report["generated_documents"] if item["form_id"] == "T2SCH7")
    assert generated["readback"] == values
    populated_read = read_form(schedule_output, database, "T2SCH7", manifest["edition"], language)
    read_validator.validate(populated_read)
    assert populated_read["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in populated_read["fields"]} == values
    readback = read_form(schedule_output, database, "T2SCH7", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule7_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch7-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch7-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH7", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 235
    assert all(field["description"] and field["access"] != "readOnly" for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 235
    assert counts["unmapped_widgets"] == 26
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 35

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 235
    assert len(blank_report["excluded_controls"]) == 35
    assert all(field["value_status"] == "blank" and field["evidence"]
               for field in blank_report["fields"])

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "year":
            value = "2025"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001" if field["printed_identifier"] == "business_number" else "123456789"
        else:
            assert field["value_type"] == "text"
            value = f"Field {index + 1}"
        values[field["field_id"]] = value
    values_path = tmp_path / f"t2sch7-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch7-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH7", "--edition", manifest["edition"],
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
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule7_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = ROOT / "data/sources/t2-schedules/t2sch7-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch7-drift.sqlite")
