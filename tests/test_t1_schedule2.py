"""T1 Schedule 2 spouse-transfer inputs and calculated output mapping."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule2_spouse_transfer_roundtrips_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s2-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
    schedule, manifest, result = _ingest(
        database, f"data/sources/t1-ontario/5000-s2-fill-25{suffix}.pdf"
    )
    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        39 if language == "en" else 37, 19, 21,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "5000-S2", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    semantic_fields = contract["semantic_fields"]
    assert len(semantic_fields) == 16
    line11 = [item for item in semantic_fields if item["printed_identifier"] == "11"]
    assert sorted(item["occurrence"] for item in line11) == [0, 1]
    fields = {
        item["printed_identifier"]: item for item in semantic_fields
        if item["printed_identifier"] != "11"
    }
    calculated = {"6", "13", "36100"}
    assert all(fields[line]["binding_status"] == "candidate_read_only_calculated" for line in calculated)
    assert all(fields[line]["binding_status"] == "candidate_acroform_only"
               for line in ("35200", "35300", "35500", "35700", "36000", "8", "9", "10", "12", "76"))
    assert all(item["binding_status"] == "candidate_acroform_only" for item in line11)
    assert fields["7"]["binding_status"] == "candidate_acroform_only"
    assert fields["7"]["pdf_match_status"] == "unique_exact_path"
    assert fields["7"]["source_template_path"] == "form1.Page1.Line7.Line7" if language == "en" else fields["7"]["source_template_path"] == "form1.Page1.Line7.Line7Amount"
    assert "32600" in fields["13"]["description"]
    destination_references = [
        reference for artifact in contract["artifacts"]
        for reference in artifact["field_references"]
        if reference["source_template_path"] == fields["13"]["source_template_path"]
        and reference["source_identifier"] == "13"
        and reference["target_identifier"] == "32600"
    ]
    assert len(destination_references) == 1
    assert destination_references[0]["target_form_id"] == "T1"
    assert destination_references[0]["target_identifier_kind"] == "line"
    assert destination_references[0]["relationship"] == "writes_to"
    assert destination_references[0]["language"] == language
    assert destination_references[0]["evidence_text"] == fields["13"]["description"]
    assert all(field["description"] for field in [*fields.values(), *line11])
    assert all(field["widgets"] for field in fields.values())
    assert all(field["widgets"] for field in line11)
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 16
    assert coverage["unmapped_widgets"] == 3
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unresolved_xfa_fields"] == 5

    with sqlite3.connect(database) as db:
        rules = db.execute(
            "SELECT s.printed_identifier, r.rule_kind, r.logic_status, l.language, l.rule_text "
            "FROM semantic_fields s JOIN rule_field_targets t USING(field_id) "
            "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
            "WHERE s.form_id='5000-S2' AND t.target_sha256=?",
            (manifest["sha256"],),
        ).fetchall()
    rules_by_line = {}
    for printed_identifier, kind, status, rule_language, text in rules:
        rules_by_line.setdefault(printed_identifier, []).append((kind, status, rule_language, text))
    assert "calculation_instruction" in {item[0] for item in rules_by_line["6"]}
    assert "calculation_instruction" in {item[0] for item in rules_by_line["36100"]}
    assert {"calculation_instruction", "zero_floor_instruction"} <= {
        item[0] for item in rules_by_line["13"]
    }
    assert "calculation_instruction" in {item[0] for item in rules_by_line["11"]}
    assert all(item[1] == "written_only" and item[2] == language and item[3]
               for line in calculated for item in rules_by_line[line])

    writable_fields = [
        field for field in semantic_fields
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    input_values = {
        field["field_id"]: f"{1000 + index}.25"
        for index, field in enumerate(writable_fields)
    }
    assert len(input_values) == 13
    blank = read_form(schedule, database, "5000-S2", manifest["edition"], language, list(input_values))
    assert len(blank["fields"]) == len(input_values)
    assert all(field["value_status"] == "blank" and field["evidence"] for field in blank["fields"])

    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    return_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
    return_output = tmp_path / f"t1-{language}-with-s2.pdf"
    schedule_output = tmp_path / f"t1-s2-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_id: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S2", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": input_values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [item["form_id"] for item in report["generated_documents"]] == ["5006-R", "5000-S2"]
    assert report["generated_documents"][1]["readback"] == input_values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    readback = read_form(
        schedule_output, database, "5000-S2", manifest["edition"], language, list(input_values)
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == input_values

    # Line 13 is a calculated/read-only output: obtain it from a caller-supplied
    # completed schedule, then copy it to the sourced T1 line 32600 destination.
    completed_schedule = tmp_path / f"t1-s2-{language}-completed.pdf"
    reader = PdfReader(schedule)
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    writer.update_page_form_field_values(
        writer.pages[0], {fields["13"]["pdf_field_name_candidate"]: "3500.00"},
        auto_regenerate=False,
    )
    writer.write(completed_schedule)
    target_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["printed_identifier"] == "32600" and field["identifier_kind"] == "line"
    )
    transfer_output = tmp_path / f"t1-{language}-with-s2-transfer.pdf"
    transfer_report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(transfer_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_id: "4321.09"},
        "supporting_documents": [{
            "document_id": "completed-schedule-2", "form_id": "5000-S2",
            "edition_id": manifest["edition"], "language": language,
            "template": str(completed_schedule), "field_ids": [fields["13"]["field_id"]],
            "artifact_sha256": manifest["sha256"],
        }],
        "transfers": [{
            "source_document_id": "completed-schedule-2",
            "source_field_id": fields["13"]["field_id"],
            "target_field_id": target_field["field_id"],
        }],
    })
    assert transfer_report["source_documents"][0]["readback"] == {
        fields["13"]["field_id"]: "3500.00",
    }
    assert transfer_report["transfers"][0]["status"] == "copied"
    assert transfer_report["transfers"][0]["reference"] == {
        "artifact_sha256": manifest["sha256"],
        "language": language,
        "relationship": "writes_to",
        "evidence_text": fields["13"]["description"],
        "assertion_template_path": fields["13"]["source_template_path"],
        "source_field_id": None,
        "source_identifier": "13",
        "source_identifier_kind": "line",
        "target_form_id": "T1",
        "target_identifier": "32600",
        "target_identifier_kind": "line",
    }
    assert transfer_report["generated_documents"][0]["readback"][target_field["field_id"]] == "3500.00"

    rejected_output = tmp_path / f"t1-s2-{language}-calculated.pdf"
    with pytest.raises(ValueError, match="read-only"):
        fill_form(
            schedule, {fields["13"]["field_id"]: "3500.00"}, rejected_output, database,
            "5000-S2", manifest["edition"], language,
        )
    assert not rejected_output.exists()


def test_t1_schedule2_semantic_ids_align_across_languages(tmp_path):
    database = tmp_path / "t1-s2-bilingual.sqlite"
    field_ids = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        _, manifest, _ = _ingest(
            database, f"data/sources/t1-ontario/5000-s2-fill-25{suffix}.pdf"
        )
        contract = describe_form(database, "5000-S2", language, manifest["edition"])
        field_ids[language] = {field["field_id"] for field in contract["semantic_fields"]}
    assert field_ids["en"] == field_ids["fr"]
    assert len(field_ids["en"]) == 16
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule2_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Read, fill, and protect all Schedule 2 fields through the public CLI."""
    from jsonschema import Draft202012Validator

    relative = f"data/sources/t1-ontario/5000-s2-fill-25{suffix}.pdf"
    pdf = ROOT / relative
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"s2-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]
    described = cli("describe", "--form", "5000-S2", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 16
    writable = [field for field in fields if field["binding_status"] in {
        "candidate", "candidate_acroform_only",
    }]
    readonly = [field for field in fields if field["binding_status"] == "candidate_read_only_calculated"]
    assert len(writable) == 13 and len(readonly) == 3
    assert {field["printed_identifier"] for field in readonly} == {"6", "13", "36100"}

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 16
    assert blank_report["issues"] == []

    values = {field["field_id"]: "4321.09" for field in writable}
    values_path = tmp_path / f"s2-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s2-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S2", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["status"] == "complete_for_selected_fields"
    assert read_report["issues"] == []
    observed = {field["field_id"]: field["value"] for field in read_report["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    blank_values = {field["field_id"]: field["value"] for field in blank_report["fields"]}
    assert all(observed[field["field_id"]] == blank_values[field["field_id"]]
               for field in readonly)

    readonly_values = {readonly[0]["field_id"]: "3500.00"}
    readonly_path = tmp_path / f"s2-readonly-{language}.json"
    readonly_path.write_text(json.dumps(readonly_values), encoding="utf-8")
    rejected_output = tmp_path / f"s2-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", readonly_path,
                   "--output", rejected_output, "--form", "5000-S2",
                   "--edition", manifest["edition"], "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t1_schedule2_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = ROOT / "data/sources/t1-ontario/5000-s2-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(pdf, manifest, tmp_path / f"bad-scope-{invalid_scope}.sqlite")
