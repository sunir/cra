"""Bilingual Schedule 2 ingestion and package output slice."""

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


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


def test_t2_schedule2_donation_total_roundtrips_in_bilingual_package(tmp_path):
    expected_counts = {"en": (179, 123, 129), "fr": (179, 123, 128)}
    # Amount 1A/2A/etc. are source amount codes, not T2 return lines. Exact
    # AcroForm paths also expose explicit no-bind fields and the carryforward table.
    expected_semantics = {"en": 114, "fr": 114}
    for language, suffix in (("en", "e"), ("fr", "f")):
        database = tmp_path / f"t2sch2-{language}.sqlite"
        t2, t2_manifest, _ = _ingest(database, f"data/sources/t2/t2-fill-26{suffix}.pdf")
        pdf, manifest, result = _ingest(
            database, f"data/sources/t2-schedules/t2sch2-fill-23{suffix}.pdf"
        )
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH2", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        assert len(contract["semantic_fields"]) == expected_semantics[language]
        fields = contract["semantic_fields"]
        assert {item["value_type"] for item in fields} == {"decimal", "date", "identifier", "text"}
        assert all(item["description"] and item["widgets"] for item in fields)
        assert all(item["binding_status"] in {"candidate", "candidate_acroform_only"} for item in fields)
        carryforward_fields = [
            item for item in fields if item["method_version"] == "t2-schedule2-carryforward-exact-path-v1"
        ]
        assert len(carryforward_fields) == 34
        assert sum(item["value_type"] == "date" for item in carryforward_fields) == 6
        assert sum(item["value_type"] == "decimal" for item in carryforward_fields) == 28
        assert {item["printed_identifier"] for item in fields if item["identifier_kind"] == "other"} >= {
            "business_number", "corporation_name", "fiscal_period_end",
        }
        coverage = contract["artifacts"][0]["coverage"]["counts"]
        assert coverage["normalized_widgets"] == 114
        assert coverage["unmapped_widgets"] == 9
        assert coverage["unclassified_widgets"] == 0
        assert sum(item["status"] == "action_button_not_tax_data"
                   for item in contract["artifacts"][0]["coverage"]["unmapped_pdf_fields"]) == 4
        assert sum(item["status"] == "informational_note_button_not_tax_data"
                   for item in contract["artifacts"][0]["coverage"]["unmapped_pdf_fields"]) == 5
        assert len(contract["rules"]) >= 30
        assert all(rule["logic_status"] == "written_only" for rule in contract["rules"])

        donation_total = next(
            item for item in contract["semantic_fields"] if item["printed_identifier"] == "210"
        )
        assert donation_total["binding_status"] == "candidate_acroform_only"
        assert donation_total["pdf_match_status"] == "unique_name_candidate"
        linked_schedule = "Schedule 1" if language == "en" else "annexe 1"
        assert linked_schedule in donation_total["description"]
        assert "112" in donation_total["description"]
        field_id = donation_total["field_id"]

        values = {}
        decimal_index = 0
        for field in fields:
            if field["value_type"] == "decimal":
                values[field["field_id"]] = (
                    "0.00" if decimal_index % 2 == 0 else f"{(decimal_index + 1) * 137}.42"
                )
                decimal_index += 1
            elif field["value_type"] == "date":
                values[field["field_id"]] = "2020-12-31"
            elif field["value_type"] == "identifier":
                values[field["field_id"]] = "123456789RC0001"
            else:
                values[field["field_id"]] = "Schedule 2 test corporation"
        values[field_id] = "900.00"

        blank = read_form(pdf, database, "T2SCH2", manifest["edition"], language, list(values))
        assert len(blank["fields"]) == len(values)
        assert all(item["value_status"] in {"blank", "present"} and item["evidence"]
                   for item in blank["fields"])

        t2_field_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
        return_output = tmp_path / f"t2-{language}-with-sch2.pdf"
        schedule_output = tmp_path / f"t2sch2-{language}-filled.pdf"
        report = fill_package(database, {
            "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
            "template": str(t2), "output": str(return_output),
            "context": {"fiscal_period_end": "2025-12-31"},
            "values": {t2_field_id: "Schedule 2 package test"},
            "schedule_outputs": [{
                "form_id": "T2SCH2", "edition_id": manifest["edition"],
                "artifact_sha256": manifest["sha256"], "language": language,
                "template": str(pdf), "output": str(schedule_output),
                "values": values,
            }],
        })
        assert return_output.is_file() and schedule_output.is_file()
        assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
            ("T2", "return"), ("T2SCH2", "schedule")
        ]
        assert report["generated_documents"][1]["readback"] == values
        assert report["generated_documents"][1]["status"] == "written_with_readback"
        readback = read_form(
            schedule_output, database, "T2SCH2", manifest["edition"], language, list(values)
        )
        assert {item["field_id"]: item["value"] for item in readback["fields"]} == values


def test_t2_schedule2_bilingual_artifacts_keep_exact_path_contracts_in_one_catalog(tmp_path):
    database = tmp_path / "t2sch2-bilingual.sqlite"
    manifests = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf, manifest, _ = _ingest(
            database, f"data/sources/t2-schedules/t2sch2-fill-23{suffix}.pdf"
        )
        manifests[language] = manifest
    semantic_ids = {}
    for language in ("en", "fr"):
        contract = describe_form(database, "T2SCH2", language, manifests[language]["edition"])
        assert len(contract["semantic_fields"]) == 114
        semantic_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 114
        assert len([field for field in contract["semantic_fields"]
                    if field["method_version"] == "t2-schedule2-carryforward-exact-path-v1"]) == 34
        assert len(contract["rules"]) >= 30
        assert all(rule["language"] == language and rule["logic_status"] == "written_only"
                   for rule in contract["rules"])
    assert semantic_ids["en"] == semantic_ids["fr"]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule2_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch2-fill-23{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch2-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH2", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 114
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    assert all(field["access"] != "readOnly" for field in fields)
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 114
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", schedule, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 114 and blank["issues"] == []
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    expected_controls = 15 if language == "en" else 14
    assert len(blank["excluded_controls"]) == expected_controls
    expected_reasons = {
        "action_button_not_tax_data", "informational_note_button_not_tax_data",
        "page_metadata_not_tax_data",
    }
    if language == "en":
        expected_reasons.add("internal_layout_metadata")
    assert {item["reason"] for item in blank["excluded_controls"]} == expected_reasons
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    values = {}
    decimal_index = 0
    for field in fields:
        if field["value_type"] == "decimal":
            values[field["field_id"]] = (
                "0.00" if decimal_index % 2 == 0 else f"{(decimal_index + 1) * 137}.42"
            )
            decimal_index += 1
        elif field["value_type"] == "date":
            values[field["field_id"]] = "2020-12-31"
        elif field["value_type"] == "identifier":
            values[field["field_id"]] = "123456789RC0001"
        else:
            assert field["value_type"] == "text"
            values[field["field_id"]] = "Schedule 2 test corporation"
    assert len(values) == 114
    donation_total = next(field for field in fields if field["printed_identifier"] == "210")
    values[donation_total["field_id"]] = "900.00"
    values_path = tmp_path / f"t2sch2-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch2-filled-{language}.pdf"
    fill_run = cli("fill", "--template", schedule, "--values", values_path, "--output", output,
                   "--form", "T2SCH2", "--edition", manifest["edition"],
                   "--language", language, "--database", database)
    assert fill_run.returncode == 0, fill_run.stderr
    filled = json.loads(fill_run.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    readback_run = cli("read", "--pdf", output, "--database", database)
    assert readback_run.returncode == 0, readback_run.stderr
    readback = json.loads(readback_run.stdout)
    validator.validate(readback)
    assert readback["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["semantic_field_count", "excluded_xfa_paths"])
def test_t2_schedule2_capability_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch2-fill-23e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "semantic_field_count":
        manifest["capability_scope"][invalid_scope] -= 1
        error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"][invalid_scope] = manifest["capability_scope"][invalid_scope][:-1]
        error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"t2sch2-drift-{invalid_scope}.sqlite")
