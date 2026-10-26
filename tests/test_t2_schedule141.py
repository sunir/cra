"""Schedule 141 bilingual controls fill and read back in a T2 package."""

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


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule141_boolean_controls_generate_with_t2_package(tmp_path, language, suffix):
    database = tmp_path / f"t2sch141-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2_result = ingest_pdf(t2, t2_manifest, database)

    schedule = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(schedule, manifest, database)
    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 72, 58, 61
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "T2SCH141", language, manifest["edition"])
    assert len(contract["semantic_fields"]) == 39
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    yes_no = next(field for field in contract["semantic_fields"] if field["printed_identifier"] == "301")
    radio = next(field for field in contract["semantic_fields"] if field["printed_identifier"] == "095")
    headers = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["method_version"] == "t2-schedule141-header-exact-path-v1"
    }
    assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
    assert {field["value_type"] for field in headers.values()} == {"identifier", "text", "date"}
    assert all(field["description"] and len(field["widgets"]) == 1 for field in headers.values())
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 54
    assert coverage["unclassified_widgets"] == 0
    raw_radio = next(
        field for field in contract["artifacts"][0]["fields"]
        if field["printed_identifier"] == "095" and field["control_type"] == "exclusiveGroup"
    )
    assert yes_no["value_type"] == radio["value_type"] == "boolean"
    assert yes_no["binding_status"] == radio["binding_status"] == "candidate"
    assert yes_no["widgets"] and radio["widgets"]
    assert all(widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
               for field in (yes_no, radio) for widget in field["widgets"])
    assert [state["label"] for state in raw_radio["control_states"]] == (
        ["Yes", "No"] if language == "en" else ["Oui", "Non"]
    )
    blank = read_form(
        schedule, database, "T2SCH141", manifest["edition"], language,
        [yes_no["field_id"], radio["field_id"]],
    )
    blank_by_id = {field["field_id"]: field for field in blank["fields"]}
    assert blank_by_id[radio["field_id"]]["value"] is None
    assert blank_by_id[radio["field_id"]]["value_status"] == "blank"
    # The blank template seeds this checkbox to No (stored XFA value "0").
    assert blank_by_id[yes_no["field_id"]]["value"] is False
    assert blank_by_id[yes_no["field_id"]]["value_status"] == "present"

    t2_contract = describe_form(database, "T2", language, t2_manifest["edition"])
    return_yes_no = next(
        field for field in t2_contract["semantic_fields"]
        if field["printed_identifier"] == "010" and field["value_type"] == "boolean"
    )

    t2_output = tmp_path / f"t2-{language}.pdf"
    schedule_output = tmp_path / f"t2sch141-{language}.pdf"
    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    values = {}
    for index, field in enumerate(contract["semantic_fields"]):
        if field["identifier_kind"] == "other":
            value = {
                "business_number": "012345678RC0001",
                "corporation_name": "Example Schedule 141 Corporation",
                "fiscal_period_end": "2025-12-31",
            }[field["printed_identifier"]]
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["printed_identifier"] in {"305", "314"}:
            value = "Other asset"
        else:
            raise AssertionError(f"unexpected Schedule 141 field: {field}")
        values[field["field_id"]] = value
    # Exercise the radio choice and the explicitly three-state checkbox in both
    # directions regardless of their position in the sorted contract.
    values[yes_no["field_id"]] = True
    values[radio["field_id"]] = False
    assert len(values) == len(contract["semantic_fields"])
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 141 package test", return_yes_no["field_id"]: True},
        "schedule_outputs": [{
            "form_id": "T2SCH141", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH141", "schedule"),
    ]
    generated = report["generated_documents"][1]
    assert generated["readback"] == values
    assert generated["status"] == "written_with_readback"
    assert report["generated_documents"][0]["readback"] == {
        return_id: "Schedule 141 package test", return_yes_no["field_id"]: True,
    }
    after = read_form(
        schedule_output, database, "T2SCH141", manifest["edition"], language, list(values)
    )["fields"]
    assert {field["field_id"]: field["value"] for field in after} == values

    with sqlite3.connect(database) as db:
        dependency = db.execute(
            "SELECT target_form_id, target_form_id_candidate, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH141'",
            (t2_result["sha256"],),
        ).fetchone()
        assert dependency == ("T2SCH141", "T2SCH141", "catalogued")
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule141_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch141-fill-23{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch141-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH141", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 39
    assert all(field["access"] != "readOnly" for field in fields)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 54
    assert counts["unmapped_widgets"] == 4
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 7

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 39
    excluded_reasons = {}
    for control in blank_report["excluded_controls"]:
        excluded_reasons[control["reason"]] = excluded_reasons.get(control["reason"], 0) + 1
    assert excluded_reasons == {
        "action_button_not_tax_data": 1,
        "warning_button_not_tax_data": 2,
        "page_metadata_not_tax_data": 4,
        "choice_option": 15,
    }

    values = {}
    for index, field in enumerate(fields):
        if field["identifier_kind"] == "other":
            value = {
                "business_number": "012345678RC0001",
                "corporation_name": "Example Schedule 141 Corporation",
                "fiscal_period_end": "2025-12-31",
            }[field["printed_identifier"]]
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "text":
            value = f"Schedule 141 line {field['printed_identifier']}"
        else:
            pytest.fail(f"No Schedule 141 CLI sample for {field['value_type']!r}")
        values[field["field_id"]] = value
    assert len(values) == 39

    values_path = tmp_path / f"sch141-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"sch141-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH141", "--edition", manifest["edition"],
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
def test_t2_schedule141_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch141-fill-23e.pdf"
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
        ingest_pdf(schedule, manifest, tmp_path / f"bad-sch141-{invalid_scope}.sqlite")
