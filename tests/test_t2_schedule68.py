"""Bilingual T2 Schedule 68 input candidates and localized ambiguous-field coverage."""

import hashlib
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import read_form


ROOT = Path(__file__).parents[1]
EDITION = "T2SCH68-2022-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch68-fill-22{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


def _values(fields):
    values = {}
    for index, field in enumerate(fields):
        table_match = re.search(
            r"P3_Table_row(\d+)\.cell(?:ule)?(\d+)", field["source_template_path"] or ""
        )
        if table_match:
            row, column = map(int, table_match.groups())
            values[field["field_id"]] = {
                1: f"Member Corporation {row}",
                2: f"123456789RC{row:04d}",
                3: f"{row * 100}.50",
            }[column]
            continue
        if field["value_type"] == "decimal":
            values[field["field_id"]] = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "boolean":
            values[field["field_id"]] = index % 2 == 0
        elif field["value_type"] == "identifier":
            values[field["field_id"]] = "123456789RC0001"
        elif field["value_type"] == "date":
            values[field["field_id"]] = "2023-06-30"
        else:
            assert field["value_type"] == "text"
            values[field["field_id"]] = {
                "025": "20230630", "050": "2022", "corporation_name": "Example Corporation",
            }.get(field["printed_identifier"], "2022")
    return values


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule68_writable_candidates_roundtrip_and_keep_localized_gap(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch68-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 81, 51, 54,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH68")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == "" and manifest["purpose_status"] == "unresolved"
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH68", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    expected_lead = "Use this schedule" if language == "en" else "Utilisez cette annexe"
    assert contract["localization"]["purpose"].startswith(expected_lead)
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 45
    field_by_id = {field["printed_identifier"]: field for field in fields}
    assert {"1A", "010", "025", "050", "075", "250", "275", "300"} <= set(field_by_id)
    table_fields = [
        field for field in fields
        if "P3_Table_row" in (field["source_template_path"] or "")
    ]
    assert len(table_fields) == 30
    assert all(field["binding_status"] == "candidate_acroform_only" for field in table_fields)
    assert all(field["dataset_match_status"] == "acroform_only_exact_path" for field in table_fields)
    for line in ("100", "110", "120"):
        assert sorted(field["occurrence"] for field in table_fields
                      if field["printed_identifier"] == line) == list(range(10))
    assert field_by_id["1A"]["identifier_kind"] == "amount_code"
    amount_2a_fields = [field for field in fields
                        if field["identifier_kind"] == "amount_code"
                        and field["printed_identifier"] == "2A"]
    assert len(amount_2a_fields) == 2
    assert {field["occurrence"] for field in amount_2a_fields} == {0, 1}
    amount_2a_instance1 = next(field for field in amount_2a_fields if field["occurrence"] == 0)
    assert field_by_id["010"]["value_type"] == field_by_id["075"]["value_type"] == "boolean"
    assert all(f["value_type"] == "decimal" for f in (field_by_id[x] for x in ("1A", "250", "275", "300")))
    assert all(f["value_type"] == "text" for f in (field_by_id[x] for x in ("025", "050")))
    assert field_by_id["fiscal_period_end"]["value_type"] == "date"
    assert all(f["description"] for f in fields)
    assert all(
        f["dataset_match_status"] in {"unique_name_candidate", "acroform_only_exact_path"}
        for f in fields
    )
    assert all(
        f["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path"}
        for f in fields
    )

    writable = [field for field in fields if field["binding_status"] in {"candidate", "candidate_acroform_only"}]
    assert len(writable) == 45
    assert field_by_id["025"]["binding_status"] == "candidate"
    assert field_by_id["025"]["pdf_match_status"] == "unique_exact_path"
    assert len(field_by_id["025"]["widgets"]) == 1
    assert all(
        len(field["widgets"]) == (2 if field["printed_identifier"] in {"010", "075"} else 1)
        for field in writable
    )
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in writable for widget in field["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 47
    assert coverage["unmapped_widgets"] == 4
    assert coverage["unresolved_xfa_fields"] == 7
    assert coverage["unclassified_widgets"] == 0

    rules = contract["rules"]
    assert len(rules) >= 2
    assert any(
        any(target.get("field_id") == amount_2a_instance1["field_id"] for target in rule["field_targets"])
        and rule["rule_kind"] == "calculation_instruction"
        for rule in rules
    )
    assert all(
        rule["language"] == language and rule["logic_status"] == "written_only"
        and rule["localization_status"] == "source_text_candidate"
        and rule["rule_text"] and rule["field_targets"]
        for rule in rules
    )

    values = _values(writable)
    blank = read_form(schedule, database, "T2SCH68", EDITION, language, list(values))
    assert len(blank["fields"]) == len(writable)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch68.pdf"
    schedule_output = tmp_path / f"t2sch68-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 68 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH68", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH68", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH68", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2_schedule68_bilingual_ingestion_preserves_each_artifact_binding(tmp_path):
    database = tmp_path / "t2-sch68-bilingual.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        schedule = ROOT / f"data/sources/t2-schedules/t2sch68-fill-22{suffix}.pdf"
        manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(schedule, manifest, database)

    for language in ("en", "fr"):
        contract = describe_form(database, "T2SCH68", language, EDITION)
        fields = contract["semantic_fields"]
        assert len(fields) == 45
        filing_date = next(field for field in fields if field["printed_identifier"] == "025")
        assert filing_date["binding_status"] == "candidate"
        assert filing_date["pdf_match_status"] == "unique_exact_path"
        assert len(filing_date["widgets"]) == 1
        assert any(field["printed_identifier"] == "fiscal_period_end"
                   and field["value_type"] == "date" for field in fields)
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 47


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule68_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch68-fill-22{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch68-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH68", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 45
    assert all(field["access"] != "readOnly" for field in fields)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 47
    assert counts["unmapped_widgets"] == 4
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 7

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 45

    values = _values(fields)
    assert len(values) == 45
    values_path = tmp_path / f"s68-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s68-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH68", "--edition", EDITION,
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
def test_t2_schedule68_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch68-fill-22e.pdf"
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
        ingest_pdf(schedule, manifest, tmp_path / f"bad-s68-{invalid_scope}.sqlite")
