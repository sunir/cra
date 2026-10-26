"""Bilingual T2 Schedule 67 mixed decimal/Boolean candidate package slice."""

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
EDITION = "T2SCH67-2022-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch67-fill-22{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


def _values(fields):
    result = {}
    for index, field in enumerate(fields):
        table_match = re.search(
            r"P1_Table_row(\d+)\.cell(?:ule)?(\d+)", field["source_template_path"] or ""
        )
        if table_match:
            row, column = map(int, table_match.groups())
            result[field["field_id"]] = {
                1: f"Related Group Member {row}",
                2: f"123456789RC{row:04d}",
                3: f"{row * 1000}.25",
            }[column]
            continue
        if field["value_type"] == "boolean":
            result[field["field_id"]] = index % 2 == 0
        elif field["value_type"] == "identifier":
            result[field["field_id"]] = "123456789RC0001"
        elif field["value_type"] == "text":
            result[field["field_id"]] = {
                "corporation_name": "Example Corporation", "fiscal_period_end": "20221231",
            }.get(field["printed_identifier"], "Example Corporation")
        else:
            assert field["value_type"] == "decimal"
            result[field["field_id"]] = "0.00" if index % 2 == 0 else "1234.56"
    return result


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule67_all_candidates_roundtrip_in_package(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch67-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 99, 62, 65,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH67")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == "" and manifest["purpose_status"] == "unresolved"
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH67", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    expected_lead = "Use this schedule" if language == "en" else "Utilisez cette annexe"
    assert contract["localization"]["purpose"].startswith(expected_lead)
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 55
    assert {f["printed_identifier"] for f in fields if f["identifier_kind"] == "line"} == {
        "050", "100", "105", "110", "120", "200", "210", "220", "230", "300", "310", "320", "330", "340",
    }
    assert {f["printed_identifier"] for f in fields if f["identifier_kind"] == "amount_code"} == {
        "A", "B", "C", "D",
    }
    assert sum(f["value_type"] == "decimal" for f in fields) == 31
    for identifier, count in (("A", 3), ("B", 2), ("C", 2)):
        assert sorted(
            f["occurrence"] for f in fields
            if f["identifier_kind"] == "amount_code" and f["printed_identifier"] == identifier
        ) == list(range(count))
    for line in ("220", "230"):
        assert sorted(
            f["occurrence"] for f in fields
            if f["identifier_kind"] == "line" and f["printed_identifier"] == line
        ) == [0, 1]
    boolean_fields = [f for f in fields if f["value_type"] == "boolean"]
    assert len(boolean_fields) == 1 and boolean_fields[0]["printed_identifier"] == "050"
    assert {f["printed_identifier"] for f in fields if f["identifier_kind"] == "other"} == {
        "business_number", "corporation_name", "fiscal_period_end", "related_group_total",
    }
    table_fields = [f for f in fields if "P1_Table_row" in (f["source_template_path"] or "")]
    assert len(table_fields) == 30
    assert all(f["binding_status"] == "candidate_acroform_only" for f in table_fields)
    for line in ("100", "105", "110"):
        assert sorted(f["occurrence"] for f in table_fields if f["printed_identifier"] == line) == list(range(10))
    assert all(f["binding_status"] in {"candidate", "candidate_acroform_only"} for f in fields)
    assert all(f["description"] and f["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path"}
               for f in fields)
    assert all(f["dataset_match_status"] in {"unique_name_candidate", "acroform_only_exact_path"}
               for f in fields)
    assert all(len(f["widgets"]) == (2 if f["value_type"] == "boolean" else 1) for f in fields)
    assert all(
        w["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and w["x1"] > w["x0"] and w["y1"] > w["y0"]
        for f in fields for w in f["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 56
    assert coverage["unmapped_widgets"] == 6
    assert coverage["unresolved_xfa_fields"] == 9

    rules = contract["rules"]
    assert len(rules) == 5
    assert all(
        rule["language"] == language and rule["logic_status"] == "written_only"
        and rule["localization_status"] == "source_text_candidate"
        and rule["rule_text"] and rule["field_targets"]
        for rule in rules
    )

    values = _values(fields)
    blank = read_form(schedule, database, "T2SCH67", EDITION, language, list(values))
    assert len(blank["fields"]) == len(fields)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch67.pdf"
    schedule_output = tmp_path / f"t2sch67-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 67 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH67", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH67", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH67", EDITION, language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values
    assert all(f["value_status"] == "present" for f in readback["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule67_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch67-fill-22{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch67-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH67", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 55
    assert all(field["access"] != "readOnly" for field in fields)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 56
    assert counts["unmapped_widgets"] == 6
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 9

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 55

    values = _values(fields)
    assert len(values) == 55
    values_path = tmp_path / f"s67-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s67-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH67", "--edition", EDITION,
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
def test_t2_schedule67_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch67-fill-22e.pdf"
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
        ingest_pdf(schedule, manifest, tmp_path / f"bad-s67-{invalid_scope}.sqlite")


def test_t2_schedule67_bilingual_ingestion_preserves_both_table_contracts(tmp_path):
    database = tmp_path / "t2-sch67-bilingual.sqlite"
    for suffix in ("e", "f"):
        schedule = ROOT / f"data/sources/t2-schedules/t2sch67-fill-22{suffix}.pdf"
        manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(schedule, manifest, database)

    field_ids = {}
    for language in ("en", "fr"):
        contract = describe_form(database, "T2SCH67", language, EDITION)
        assert len(contract["semantic_fields"]) == 55
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 56
        field_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
        assert sum("P1_Table_row" in (field["source_template_path"] or "")
                   for field in contract["semantic_fields"]) == 30
        assert len(contract["rules"]) == 5
    assert field_ids["en"] == field_ids["fr"]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
