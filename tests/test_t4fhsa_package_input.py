"""Transfer a sourced T4FHSA box into the generated Schedule 15."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "T4FHSA-2025"
SCHEDULE_EDITION = "5000-S15-2025-Ontario"


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4fhsa_complete_scoped_contract_through_public_cli(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t4fhsa-scoped-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    assert json.loads(ingest.stdout)["read_ready"] is True
    describe = cli("describe", "--form", "T4FHSA", "--edition", EDITION,
                   "--language", language, "--database", database)
    assert describe.returncode == 0, describe.stderr
    contract = json.loads(describe.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 21
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert len(contract["artifacts"][0]["coverage"]["accounted_xfa_aliases"]) == 21
    fields = contract["semantic_fields"]
    assert len(fields) == 21
    assert all(field["access"] != "readOnly" and len(field["widgets"]) == 1 for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert {field["field_id"] for field in blank_report["fields"]} >= {
        field["field_id"] for field in fields
    }

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "identifier":
            value = "012345678"
        elif field["value_type"] == "year":
            value = "2025"
        else:
            value = {
                "recipient_first_name": "Alex", "recipient_initial": "Q",
                "recipient_last_name": "Example", "recipient_address": "10 Main Street",
            }.get(field["printed_identifier"], "A")
        values[field["field_id"]] = value
    values_path = tmp_path / f"t4fhsa-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t4fhsa-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "T4FHSA", "--edition", EDITION, "--language", language,
                 "--database", database)
    assert filled.returncode == 0, filled.stderr
    assert json.loads(filled.stdout)["readback"] == values
    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(schema).validate(read_report)
    observed = {field["field_id"]: field["value"] for field in read_report["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4fhsa_box18_flows_into_schedule15_through_t1_package(tmp_path, language, suffix):
    database = tmp_path / f"t4fhsa-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(
        database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    )
    schedule, schedule_manifest, schedule_result = _ingest(
        database, f"data/sources/t1-ontario/5000-s15-fill-25{suffix}.pdf"
    )
    slip, slip_manifest, slip_result = _ingest(
        database, f"data/sources/t4fhsa/t4fhsa-fill-25{suffix}.pdf"
    )
    assert slip_manifest["role"] == "supporting_input"
    assert slip_manifest["edition"] == EDITION
    assert schedule_manifest["edition"] == SCHEDULE_EDITION
    assert (slip_result["page_count"], slip_result["widget_count"], slip_result["xfa_field_count"]) == (2, 44, 43)
    assert (schedule_result["page_count"], schedule_result["widget_count"]) == (4, 70)

    slip_contract = describe_form(database, "T4FHSA", language, EDITION)
    schedule_contract = describe_form(database, "5000-S15", language, SCHEDULE_EDITION)
    assert slip_contract["localization"]["title"] == slip_manifest["title"]
    assert slip_contract["localization"]["purpose"] == slip_manifest["purpose"]
    assert slip_contract["localization"]["purpose_status"] == "source_text_candidate"
    purpose_source = next(source for source in slip_contract["localization_sources"]
                          if source["metadata_key"] == "purpose")
    configured_purpose = next(source for source in slip_manifest["localization_sources"]
                              if source["metadata_key"] == "purpose")
    assert purpose_source["source_text"] == slip_manifest["purpose"]
    assert purpose_source["source_url"] == configured_purpose["source_url"]
    assert purpose_source["source_sha256"] == configured_purpose["source_sha256"]
    assert purpose_source["extraction_method"] == "t4fhsa-reporting-guide-purpose-v1"
    assert slip_contract["artifacts"][0]["read_status"] == "supported"
    assert slip_contract["artifacts"][0]["fill_status"] == "supported"
    assert len(slip_contract["semantic_fields"]) == 21
    assert slip_contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 21
    assert slip_contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    aliases = slip_contract["artifacts"][0]["coverage"]["accounted_xfa_aliases"]
    assert len(aliases) == 21
    assert {alias["field_id"] for alias in aliases} == {
        field["field_id"] for field in slip_contract["semantic_fields"]
    }
    assert {alias["method"] for alias in aliases} == {
        "verified_protected_global_slip_copy_alias_v1"
    }
    slip_box18 = next(
        field for field in slip_contract["semantic_fields"]
        if field["identifier_kind"] == "box" and field["printed_identifier"] == "18"
    )
    assert slip_box18["value_type"] == "decimal"
    assert "Contributions" in slip_box18["description"] or "cotisations" in slip_box18["description"].casefold()
    assert slip_box18["widgets"][0]["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
    identity = [field for field in slip_contract["semantic_fields"]
                if field["identifier_kind"] == "field_key"]
    assert {field["printed_identifier"] for field in identity} == {
        "recipient_first_name", "recipient_initial", "recipient_last_name",
        "recipient_address", "tax_year",
    }
    assert next(field for field in identity if field["printed_identifier"] == "tax_year")["value_type"] == "year"
    assert {field["printed_identifier"]: field["max_length"] for field in identity} == {
        "recipient_first_name": 20, "recipient_initial": None, "recipient_last_name": 30,
        "recipient_address": None, "tax_year": None,
    }

    schedule_line1 = next(
        field for field in schedule_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "1"
    )
    schedule_line18 = next(
        field for field in schedule_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "18"
    )
    assert "18" in schedule_line1["description"] and "T4FHSA" in schedule_line1["description"]
    with sqlite3.connect(database) as db:
        refs = db.execute(
            "SELECT target_form_id, target_identifier, target_identifier_kind, language, "
            "relationship, evidence_text, source_identifier FROM field_references "
            "WHERE sha256=? AND target_form_id='T4FHSA'",
            (schedule_manifest["sha256"],),
        ).fetchall()
    actual_box_references = {
        (row[6], row[1]) for row in refs
        if row[0] == "T4FHSA" and row[2] == "box" and row[3] == language
        and row[4] == "supported_by" and "T4FHSA" in row[5]
    }
    assert {
        ("1", "18"), ("6", "38"), ("18", "32"), ("18", "34"),
        ("21", "36"), ("59", "20"),
    } <= actual_box_references

    source_output = tmp_path / f"t4fhsa-{language}-completed.pdf"
    source_value = "2480.35"
    source_values = {}
    for index, field in enumerate(slip_contract["semantic_fields"]):
        if field["value_type"] == "decimal":
            value = source_value if field["field_id"] == slip_box18["field_id"] else f"{index + 1}.00"
        elif field["value_type"] == "identifier":
            value = "012345678"
        elif field["value_type"] == "year":
            value = "2025"
        else:
            value = {
                "recipient_first_name": "Alex", "recipient_initial": "Q",
                "recipient_last_name": "Example", "recipient_address": "10 Main Street",
            }.get(field["printed_identifier"], "A")
        source_values[field["field_id"]] = value
    source_fill = fill_form(
        slip, source_values, source_output, database,
        "T4FHSA", EDITION, language, slip_manifest["sha256"],
    )
    assert source_fill["readback"] == source_values
    output_fields = PdfReader(source_output).get_fields()
    for field_id, value in source_values.items():
        source_field = next(field for field in slip_contract["semantic_fields"]
                            if field["field_id"] == field_id)
        primary_name = source_field["pdf_field_name_candidate"]
        duplicate_name = primary_name.replace(".Slip1[0].", ".Slip2[0].", 1)
        assert duplicate_name != primary_name
        assert str(output_fields[duplicate_name]["/V"]) == value

    return_field = next(
        field for field in describe_form(
            database, "5006-R", language, t1_manifest["edition"]
        )["semantic_fields"]
        if field["printed_identifier"] == "10100"
    )
    package_return = tmp_path / f"t1-{language}-with-t4fhsa.pdf"
    package_schedule = tmp_path / f"schedule15-{language}-with-t4fhsa.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"],
        "language": language, "template": str(t1), "output": str(package_return),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": json.loads(
            (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
        ),
        "values": {return_field["field_id"]: "500.00"},
        "supporting_documents": [{
            "document_id": "fhsa-slip-1", "form_id": "T4FHSA",
            "edition_id": EDITION, "language": language,
            "template": str(source_output), "field_ids": list(source_values),
            "artifact_sha256": slip_manifest["sha256"],
        }],
        "schedule_outputs": [{
            "form_id": "5000-S15", "edition_id": SCHEDULE_EDITION,
            "language": language, "template": str(schedule), "output": str(package_schedule),
            "artifact_sha256": schedule_manifest["sha256"],
            "values": {
                "5000-S15:5000-S15-2025-Ontario:line:57:0:decimal": "2000.00"
            },
        }],
        "transfers": [{
            "source_document_id": "fhsa-slip-1", "source_field_id": slip_box18["field_id"],
            "target_form_id": "5000-S15", "target_field_id": schedule_line1["field_id"],
        }],
    })
    result_schema = json.loads(
        (ROOT / "specs/schemas/package-fill-result.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator(result_schema).validate(report)
    assert package_return.is_file() and package_schedule.is_file()
    assert report["source_documents"][0]["readback"] == source_values
    transfer = report["transfers"][0]
    assert transfer["source_document_id"] == "fhsa-slip-1"
    assert transfer["source_field_id"] == slip_box18["field_id"]
    assert transfer["target_form_id"] == "5000-S15"
    assert transfer["target_field_id"] == schedule_line1["field_id"]
    assert transfer["source_form_id"] == "T4FHSA"
    assert transfer["value"] == source_value and transfer["status"] == "copied"
    reference = transfer["reference"]
    assert reference["artifact_sha256"] == schedule_manifest["sha256"]
    assert reference["language"] == language
    assert reference["relationship"] == "supported_by"
    assert reference["assertion_template_path"]
    assert reference["target_form_id"] == "T4FHSA"
    assert reference["target_identifier"] == "18"
    assert reference["target_identifier_kind"] == "box"
    assert "18" in reference["evidence_text"]
    generated = {item["form_id"]: item for item in report["generated_documents"]}
    assert generated["5000-S15"]["readback"] == {
        "5000-S15:5000-S15-2025-Ontario:line:57:0:decimal": "2000.00",
        schedule_line1["field_id"]: source_value,
    }
    assert read_form(
        package_schedule, database, "5000-S15", SCHEDULE_EDITION, language,
        [schedule_line1["field_id"]], schedule_manifest["sha256"],
    )["fields"][0]["value"] == source_value
    assert report["tax_validation_status"] == "not_implemented"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    # Two source boxes feed Schedule 15 line 18. Until a sourced aggregation
    # rule is implemented, unequal box values must not be silently summed.
    slip_box32 = next(field for field in slip_contract["semantic_fields"]
                      if field["identifier_kind"] == "box" and field["printed_identifier"] == "32")
    slip_box34 = next(field for field in slip_contract["semantic_fields"]
                      if field["identifier_kind"] == "box" and field["printed_identifier"] == "34")
    multi_source = tmp_path / f"t4fhsa-{language}-multi-box.pdf"
    fill_form(
        slip, {slip_box32["field_id"]: "100.00", slip_box34["field_id"]: "50.00"},
        multi_source, database, "T4FHSA", EDITION, language, slip_manifest["sha256"],
    )
    rejected_return = tmp_path / f"t1-{language}-rejected-multi-box.pdf"
    rejected_schedule = tmp_path / f"schedule15-{language}-rejected-multi-box.pdf"
    with pytest.raises(ValueError, match="conflicts with explicitly supplied value"):
        fill_package(database, {
            "form_id": "5006-R", "edition_id": t1_manifest["edition"],
            "language": language, "template": str(t1), "output": str(rejected_return),
            "context": {"tax_year": 2025, "province": "ON"},
            "discovery_crawl": json.loads(
                (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
            ),
            "values": {return_field["field_id"]: "500.00"},
            "supporting_documents": [{
                "document_id": "fhsa-multi-slip", "form_id": "T4FHSA",
                "edition_id": EDITION, "language": language,
                "template": str(multi_source),
                "field_ids": [slip_box32["field_id"], slip_box34["field_id"]],
                "artifact_sha256": slip_manifest["sha256"],
            }],
            "schedule_outputs": [{
                "form_id": "5000-S15", "edition_id": SCHEDULE_EDITION,
                "language": language, "template": str(schedule), "output": str(rejected_schedule),
                "artifact_sha256": schedule_manifest["sha256"],
                "values": {"5000-S15:5000-S15-2025-Ontario:line:57:0:decimal": "2000.00"},
            }],
            "transfers": [
                {"source_document_id": "fhsa-multi-slip", "source_field_id": slip_box32["field_id"],
                 "target_form_id": "5000-S15", "target_field_id": schedule_line18["field_id"]},
                {"source_document_id": "fhsa-multi-slip", "source_field_id": slip_box34["field_id"],
                 "target_form_id": "5000-S15", "target_field_id": schedule_line18["field_id"]},
            ],
        })
    assert not rejected_return.exists() and not rejected_schedule.exists()


@pytest.mark.parametrize("scope_key", ["semantic_field_count", "excluded_xfa_paths"])
def test_t4fhsa_capability_scope_rejects_drift(tmp_path, scope_key):
    pdf = ROOT / "data/sources/t4fhsa/t4fhsa-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if scope_key == "excluded_xfa_paths":
        manifest["capability_scope"][scope_key] = list(
            manifest["capability_scope"][scope_key]
        ) + ["form1.Page1.UnexpectedControl"]
    else:
        manifest["capability_scope"][scope_key] += 1
    with pytest.raises(ValueError, match="T4FHSA"):
        ingest_pdf(pdf, manifest, tmp_path / f"t4fhsa-scope-drift-{scope_key}.sqlite")
