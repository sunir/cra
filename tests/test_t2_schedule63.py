"""Bilingual archived T2 Schedule 63 candidate slice through package fill/readback."""

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "T2SCH63-2025-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch63-fill-25{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule63_all_candidates_roundtrip_in_package(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch63-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        8, 360, 208, 218,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH63")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH63", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert "ARCHIV" in manifest["title"].upper()
    assert "no longer current" in manifest["purpose"].lower() if language == "en" else "n'est plus à jour" in manifest["purpose"].lower()
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 186
    assert sum(field["value_type"] == "decimal" for field in fields) == 177
    assert sum(field["value_type"] == "integer" for field in fields) == 6
    headers = {field["printed_identifier"]: field for field in fields
               if field["identifier_kind"] == "other"}
    assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
    assert headers["business_number"]["value_type"] == "identifier"
    assert headers["corporation_name"]["value_type"] == "text"
    assert headers["fiscal_period_end"]["value_type"] == "date"
    assert all(field["binding_status"] == "candidate"
               and field["dataset_match_status"] == "unique_name_candidate"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in headers.values())
    amount1c = sorted((field for field in fields
                       if field["identifier_kind"] == "amount_code"
                       and field["printed_identifier"] == "1C"), key=lambda field: field["occurrence"])
    assert [field["occurrence"] for field in amount1c] == [0, 1]
    assert all(field["value_type"] == "decimal"
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in amount1c)
    gross_expense_amounts = {field["printed_identifier"]: field for field in fields
                             if field["identifier_kind"] == "amount_code"
                             and field["printed_identifier"] in {f"{code}A" for code in range(2, 10)}}
    assert set(gross_expense_amounts) == {f"{code}A" for code in range(2, 10)}
    assert all(field["value_type"] == "decimal"
               and field["occurrence"] == 0
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in gross_expense_amounts.values())
    amount_g = [field for field in fields
                if field["identifier_kind"] == "amount_code"
                and field["printed_identifier"] in {f"{code}G" for code in range(2, 10)}]
    assert len(amount_g) == 16
    assert {(field["printed_identifier"], field["occurrence"]) for field in amount_g} == {
        (f"{code}G", occurrence) for code in range(2, 10) for occurrence in (0, 1)
    }
    assert all(field["value_type"] == "decimal"
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in amount_g)
    amounts_bcef = [field for field in fields
                    if field["identifier_kind"] == "amount_code"
                    and len(field["printed_identifier"]) == 2
                    and field["printed_identifier"][0] in "23456789"
                    and field["printed_identifier"][1] in "BCEF"]
    assert len(amounts_bcef) == 32
    assert {(field["printed_identifier"], field["occurrence"]) for field in amounts_bcef} == {
        (f"{code}{suffix}", 0) for code in range(2, 10) for suffix in "BCEF"
    }
    assert all(field["value_type"] == "decimal"
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in amounts_bcef)
    amounts_d = [field for field in fields
                 if field["identifier_kind"] == "amount_code"
                 and field["printed_identifier"] in {f"{code}D" for code in range(2, 10)}]
    expected_d = {(f"{code}D", occurrence) for code in range(2, 10) for occurrence in (0, 1)}
    assert {(field["printed_identifier"], field["occurrence"]) for field in amounts_d} == expected_d
    assert all(field["value_type"] == "decimal"
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in amounts_d)
    if language == "fr":
        corrected_2d = next(field for field in amounts_d
                            if field["printed_identifier"] == "2D" and field["occurrence"] == 0)
        assert corrected_2d["description"].startswith("Montant 2C.")
        assert corrected_2d["source_template_path"].endswith("Amount_2D.Input1_2D")
        with sqlite3.connect(database) as db:
            page_text = db.execute(
                "SELECT text_content FROM pages WHERE sha256=? AND page_index=1",
                (manifest["sha256"],),
            ).fetchone()[0]
        assert "2DProportion des revenus bruts gagnés à NL" in page_text.replace("\n", "")
    part10_days = [field for field in fields
                   if field["identifier_kind"] == "amount_code"
                   and field["printed_identifier"] in {"10A", "10B", "10C"}]
    assert {(field["printed_identifier"], field["occurrence"]) for field in part10_days} == {
        (f"10{letter}", occurrence) for letter in "ABC" for occurrence in range(3)
    }
    assert all(field["value_type"] == ("decimal" if field["occurrence"] == 2 else "integer")
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               for field in part10_days)
    part10_payment_inputs = [field for field in fields
                             if field["identifier_kind"] == "amount_code"
                             and field["printed_identifier"] in {f"10{letter}" for letter in "DEFGHIJKLMNOPQRSTUVW"}
                             and field["occurrence"] in {1, 2}]
    assert len(part10_payment_inputs) == 40
    assert {(field["printed_identifier"], field["occurrence"])
            for field in part10_payment_inputs} == {
        (f"10{letter}", occurrence)
        for letter in "DEFGHIJKLMNOPQRSTUVW" for occurrence in (1, 2)
    }
    assert all(field["value_type"] == "decimal"
               and field["binding_status"] == "candidate_acroform_only"
               and field["dataset_match_status"] == "explicit_no_bind"
               and field["pdf_match_status"] == "unique_exact_path"
               and len(field["widgets"]) == 1
               for field in part10_payment_inputs)
    assert all(field["value_type"] == "decimal"
               for field in fields if field not in amount1c
               and field not in headers.values() and field not in gross_expense_amounts.values()
               and field not in amount_g and field not in amounts_bcef and field not in amounts_d
               and field not in part10_days and field not in part10_payment_inputs)
    assert all(field["description"] and field["pdf_field_name_candidate"] for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields for widget in field["widgets"]
    )
    invalid_integer_output = tmp_path / f"t2sch63-{language}-invalid-day-count.pdf"
    with pytest.raises(ValueError, match="integer"):
        fill_form(
            schedule, {next(field["field_id"] for field in part10_days
                            if field["printed_identifier"] == "10A" and field["occurrence"] == 0): "365.5"},
            invalid_integer_output, database, "T2SCH63", EDITION, language,
        )
    assert not invalid_integer_output.exists()
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 186
    assert coverage["unmapped_widgets"] == 22
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unresolved_xfa_fields"] == 32
    note_controls = [item for item in artifact["coverage"]["unmapped_pdf_fields"]
                     if "Notes11" in item["field_name"]]
    assert note_controls
    assert all(item["status"] == "informational_note_button_not_tax_data" for item in note_controls)

    rules = contract["rules"]
    assert len(rules) == 68
    assert all(
        rule["language"] == language and rule["logic_status"] == "written_only"
        and rule["localization_status"] == "source_text_candidate"
        and rule["rule_kind"] == "calculation_instruction"
        and rule["rule_text"] and rule["field_targets"]
        for rule in rules
    )

    values = {
        field["field_id"]: (
            "123456789RC0001" if field["value_type"] == "identifier"
            else "Schedule 63 Test Corporation" if field["value_type"] == "text"
            else "2025-12-31" if field["value_type"] == "date"
            else "365" if field["value_type"] == "integer"
            else "0.00" if index % 2 == 0 else "1234.56"
        )
        for index, field in enumerate(fields)
    }
    blank = read_form(schedule, database, "T2SCH63", EDITION, language, list(values))
    assert len(blank["fields"]) == len(fields)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch63.pdf"
    schedule_output = tmp_path / f"t2sch63-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 63 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH63", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH63", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH63", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule63_new_inputs_render_bilingually(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    database = tmp_path / f"t2-sch63-render-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    ingest_pdf(schedule, manifest, database)
    fields = describe_form(database, "T2SCH63", language, EDITION)["semantic_fields"]
    selected = [
        field for field in fields
        if (field["identifier_kind"] == "other"
            and field["printed_identifier"] in {"business_number", "corporation_name", "fiscal_period_end"})
                or (field["identifier_kind"] == "amount_code"
                    and field["printed_identifier"] in {
                        "1C", *(f"{code}A" for code in range(2, 10)),
                        *(f"{code}{suffix}" for code in range(2, 10) for suffix in "BCEF"),
                        *(f"{code}D" for code in range(2, 10)),
                        *(f"{code}G" for code in range(2, 10)),
                        "10A", "10B", "10C",
                    })
                or (field["identifier_kind"] == "amount_code"
                    and field["printed_identifier"] in {
                        f"10{letter}" for letter in "DEFGHIJKLMNOPQRSTUVW"
                    } and field["occurrence"] in {1, 2})
    ]
    selected.sort(key=lambda field: field["widgets"][0]["widget_index"])
    assert len(selected) == 126
    values = {
        field["field_id"]: (
            "123456789RC0001" if field["value_type"] == "identifier"
            else "Schedule 63 Rendering Corporation" if field["value_type"] == "text"
            else "2025-12-31" if field["value_type"] == "date"
            else "365" if field["value_type"] == "integer"
            else "987.65" if field["occurrence"] == 0 else "432.10"
        )
        for field in selected
    }
    output = tmp_path / f"t2-sch63-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "T2SCH63", EDITION, language)
    assert filled["readback"] == values
    expected = [{
        "field_name": field["widgets"][0]["field_name"],
        "expected_value": values[field["field_id"]].replace("-", "")
        if field["value_type"] == "date" else values[field["field_id"]],
        "page_index": field["widgets"][0]["page_index"],
        "widget_index": field["widgets"][0]["widget_index"],
    } for field in selected]
    expected_path = tmp_path / f"t2-sch63-render-expected-{language}.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
         "--baseline-pdf", str(schedule), "--pdf", str(output), "--fields-json", str(expected_path)],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    rendered = json.loads(result.stdout)
    assert rendered["template_sha256"] == manifest["sha256"]
    assert rendered["checked_field_count"] == len(selected)
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule63_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    schedule = ROOT / f"data/sources/t2-schedules/t2sch63-fill-25{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch63-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH63", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 186
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 186
    assert counts["unmapped_widgets"] == 22
    assert counts["unresolved_xfa_fields"] == 32
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert all(field["description"] and field["widgets"] for field in fields)
    # This is a retained archived edition; support describes the pinned artifact,
    # while its localized metadata continues to say it is no longer current.
    assert "ARCHIV" in contract["localization"]["title"].upper()
    assert contract["localization"]["purpose"] == manifest["purpose"]

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", schedule, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 186 and blank["issues"] == []
    assert all(field["value_status"] == "blank" and field["evidence"] for field in blank["fields"])
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == {
        "action_button_not_tax_data": 1,
        "informational_note_button_not_tax_data": 14,
        "page_metadata_not_tax_data": 16,
        "internal_layout_metadata": 1,
    }

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "text":
            value = "Schedule 63 Test Corporation"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "integer":
            value = "365"
        elif field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        else:
            raise AssertionError(f"unexpected Schedule 63 value type {field['value_type']!r}")
        values[field["field_id"]] = value
    assert len(values) == 186
    values_path = tmp_path / f"t2sch63-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch63-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH63", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    readback_process = cli("read", "--pdf", output, "--database", database)
    assert readback_process.returncode == 0, readback_process.stderr
    readback = json.loads(readback_process.stdout)
    Draft202012Validator(schema).validate(readback)
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])


@pytest.mark.parametrize("drift", ["field_count", "excluded_path"])
def test_t2_schedule63_capability_scope_rejects_drift(tmp_path, drift):
    schedule = ROOT / "data/sources/t2-schedules/t2sch63-fill-25e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if drift == "field_count":
        manifest["capability_scope"]["semantic_field_count"] += 1
    else:
        manifest["capability_scope"]["excluded_xfa_paths"][0] += ".changed"
    manifest_path = tmp_path / f"t2sch63-drift-{drift}.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", manifest_path,
         "--pdf", schedule, "--database", tmp_path / f"{drift}.sqlite"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert "capability scope" in result.stderr.lower() or "unclassified" in result.stderr.lower()
