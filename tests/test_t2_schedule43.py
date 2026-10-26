"""Bilingual T2 Schedule 43 candidate slice through package fill and readback."""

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
from cra_forms.runtime import read_form


ROOT = Path(__file__).parents[1]
EDITION = "T2SCH43-2019-fillable"


def _value(field, index):
    if field["value_type"] == "identifier":
        return "123456789RC0001"
    if field["value_type"] == "decimal":
        return "0.00" if index % 2 == 0 else "1234.56"
    if field["value_type"] == "boolean":
        return index % 2 == 0
    assert field["value_type"] == "text", field
    if field["printed_identifier"] == "fiscal_period_end":
        return "20221231"
    return f"S43-{index}"


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule43_all_writable_candidates_roundtrip_in_package(tmp_path, language, suffix):
    schedule = ROOT / f"data/sources/t2-schedules/t2sch43-fill-19{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch43-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        3, 128 if language == "en" else 136, 72, 76,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH43")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH43", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    rules = contract["rules"]
    assert len(rules) == (26 if language == "en" else 24)
    assert all(
        rule["language"] == language
        and rule["logic_status"] == "written_only"
        and rule["localization_status"] == "source_text_candidate"
        and rule["rule_text"]
        and rule["field_targets"]
        for rule in rules
    )
    assert sum(rule["rule_kind"] == "calculation_instruction" for rule in rules) == 20
    assert sum(rule["rule_kind"] == "conditional_instruction" for rule in rules) == 3
    assert sum(rule["rule_kind"] == "read_only_instruction" for rule in rules) == 1
    if language == "en":
        assert sum(rule["rule_kind"] == "zero_floor_instruction" for rule in rules) == 2
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 68
    readonly = [f for f in fields if f["binding_status"] == "candidate_read_only_instruction"]
    assert len(readonly) == 1 and readonly[0]["printed_identifier"] == "116"
    assert "do not use this area" in readonly[0]["description"].lower() if language == "en" else "n'inscrivez rien ici" in readonly[0]["description"].lower()
    writable = [
        f for f in fields
        if f["binding_status"] in {"candidate", "candidate_acroform_only"}
        and f.get("access") not in {"protected", "readOnly"}
    ]
    assert len(writable) == 65
    assert sum(f["identifier_kind"] == "amount_code" for f in fields) == 26
    assert sum(f["identifier_kind"] == "line" for f in fields) == 38
    assert all(f["description"] for f in fields)
    assert all(
        len(f["widgets"]) == (2 if f["printed_identifier"] == "117" else 1)
        for f in fields
    )
    assert all(
        w["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and w["x1"] > w["x0"] and w["y1"] > w["y0"]
        for f in fields for w in f["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 69
    assert coverage["unmapped_widgets"] == 3

    values = {field["field_id"]: _value(field, i) for i, field in enumerate(writable)}
    blank = read_form(schedule, database, "T2SCH43", EDITION, language, [f["field_id"] for f in fields])
    assert len(blank["fields"]) == len(fields)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])
    prepopulated = {
        field["field_id"]: field["value"] for field in blank["fields"]
        if field["value_status"] == "present"
    }
    assert {field["printed_identifier"] for field in fields if field["field_id"] in prepopulated} == {"1A", "1C"}
    assert {field["printed_identifier"] for field in fields if field.get("access") == "readOnly"} == {"1A", "1C"}

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch43.pdf"
    schedule_output = tmp_path / f"t2sch43-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 43 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH43", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH43", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH43", EDITION, language, list(values))
    assert {f["field_id"]: f["value"] for f in readback["fields"]} == values
    assert all(f["value_status"] == "present" for f in readback["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2_schedule43_semantic_field_ids_align_across_languages(tmp_path):
    database = tmp_path / "t2-sch43-bilingual.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        schedule = ROOT / f"data/sources/t2-schedules/t2sch43-fill-19{suffix}.pdf"
        manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(schedule, manifest, database)
    contracts = {
        language: describe_form(database, "T2SCH43", language, EDITION)
        for language in ("en", "fr")
    }
    ids = {
        language: {field["field_id"] for field in contract["semantic_fields"]}
        for language, contract in contracts.items()
    }
    assert ids["en"] == ids["fr"]
    for contract in contracts.values():
        fields = contract["semantic_fields"]
        assert len(fields) == 68
        assert sorted(
            field["occurrence"] for field in fields
            if field["identifier_kind"] == "amount_code" and field["printed_identifier"] == "3M"
        ) == [0, 1]
        assert sorted(
            field["occurrence"] for field in fields
            if field["identifier_kind"] == "line" and field["printed_identifier"] == "110"
        ) == [0, 1]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_t2_schedule43_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch43-fill-19{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2-sch43-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", schedule,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]

    described = cli("describe", "--form", "T2SCH43", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 68
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    writable = [
        field for field in fields
        if field["access"] != "readOnly"
        and field["binding_status"] not in {
            "candidate_read_only_instruction", "candidate_read_only_calculated",
            "candidate_read_only_static",
        }
    ]
    protected = [field for field in fields if field not in writable]
    assert len(writable) == 65
    assert len(protected) == 3
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 69
    assert counts["unmapped_widgets"] == 3
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 7

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 68
    assert len(blank_report["excluded_controls"]) == 9
    choice_options = [
        item for item in blank_report["excluded_controls"]
        if item["reason"] == "choice_option"
    ]
    assert len(choice_options) == 2
    line117_id = next(
        field["field_id"] for field in fields
        if field["printed_identifier"] == "117" and field["value_type"] == "boolean"
    )
    assert {item["parent_field_id"] for item in choice_options} == {line117_id}
    blank_values = {item["field_id"]: item["value"] for item in blank_report["fields"]}

    values = {
        field["field_id"]: _value(field, index)
        for index, field in enumerate(writable)
    }
    values_path = tmp_path / f"s43-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s43-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH43", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["issues"] == []
    actual = {item["field_id"]: item["value"] for item in populated["fields"]}
    expected = {**blank_values, **values}
    assert actual == expected
    assert all(actual[field["field_id"]] == blank_values[field["field_id"]]
               for field in protected)

    protected_write = {**values, protected[0]["field_id"]: "999.00"}
    protected_path = tmp_path / f"s43-protected-values-{language}.json"
    protected_path.write_text(json.dumps(protected_write), encoding="utf-8")
    rejected_output = tmp_path / f"s43-protected-filled-{language}.pdf"
    rejected = cli("fill", "--template", schedule, "--values", protected_path,
                   "--output", rejected_output, "--form", "T2SCH43", "--edition", EDITION,
                   "--language", language, "--database", database)
    assert rejected.returncode != 0
    assert not rejected_output.exists()


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule43_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch43-fill-19e.pdf"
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
        ingest_pdf(schedule, manifest, tmp_path / f"bad-s43-{invalid_scope}.sqlite")
