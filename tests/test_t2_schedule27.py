"""Bilingual T2 Schedule 27 candidate slice through package fill and readback."""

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
RETURN_DIR = ROOT / "data/sources/t2"
SCHEDULE_DIR = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH27-2022-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = RETURN_DIR / f"t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    schedule = SCHEDULE_DIR / f"t2sch27-fill-22{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    return t2, t2_manifest, schedule, manifest, inventory


def _values(fields):
    return {
        field["field_id"]: (
            "123456789RC0001" if field["printed_identifier"] == "business_number"
            else "Example Manufacturing Ltd." if field["printed_identifier"] == "corporation_name"
            else "2025-12-31" if field["value_type"] == "date"
            else "0.00" if index % 2 == 0 else "1234.56"
        )
        for index, field in enumerate(fields)
    }


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule27_full_scoped_contract_through_cli(tmp_path, language):
    _, _, schedule, manifest, _ = _fixtures(language)
    manifest_path = schedule.with_suffix(".manifest.json")
    database = tmp_path / f"t2sch27-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH27", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 148
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 148
    assert coverage["unmapped_widgets"] == 45
    assert coverage["unresolved_xfa_fields"] == 55
    assert coverage["unclassified_widgets"] == coverage["unclassified_pdf_fields"] == 0
    assert all(field["description"] and field["widgets"] for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_result = cli("read", "--pdf", schedule, "--database", database)
    assert blank_result.returncode == 0, blank_result.stderr
    blank = json.loads(blank_result.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 148
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == {
        "action_button_not_tax_data": 1,
        "informational_note_button_not_tax_data": 14,
        "warning_button_not_tax_data": 22,
        "page_metadata_not_tax_data": 18,
    }
    assert blank["issues"] == []
    assert all(item["value_status"] == "blank" and item["evidence"] for item in blank["fields"])

    values = _values(fields)
    assert len(values) == 148
    values_path = tmp_path / f"t2sch27-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch27-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH27", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    readback_result = cli("read", "--pdf", output, "--database", database)
    assert readback_result.returncode == 0, readback_result.stderr
    readback = json.loads(readback_result.stdout)
    Draft202012Validator(schema).validate(readback)
    assert {item["field_id"]: item["value"] for item in readback["fields"]} == values
    assert all(item["value_status"] == "present" for item in readback["fields"])


@pytest.mark.parametrize("drift", ["field_count", "excluded_path"])
def test_t2_schedule27_capability_scope_rejects_drift(tmp_path, drift):
    _, _, schedule, manifest, _ = _fixtures("en")
    if drift == "field_count":
        manifest["capability_scope"]["semantic_field_count"] += 1
    else:
        manifest["capability_scope"]["excluded_xfa_paths"][0] += ".changed"
    manifest_path = tmp_path / f"t2sch27-drift-{drift}.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", manifest_path,
         "--pdf", schedule, "--database", tmp_path / f"{drift}.sqlite"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert "capability scope" in result.stderr.lower() or "unclassified" in result.stderr.lower()


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule27_all_candidates_roundtrip_in_package(tmp_path, language):
    t2, t2_manifest, schedule, manifest, inventory = _fixtures(language)
    database = tmp_path / f"t2-sch27-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)
    replay = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        9, 343, 193, 203,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    assert replay["read_ready"] is True and replay["fill_ready"] is True
    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH27")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    source_pdf = next(
        resource["url"] for resource in page["resources"]
        if resource["resource_kind"] == "fillable_pdf_candidate"
    )
    assert manifest["source_url"] == source_pdf

    contract = describe_form(database, "T2SCH27", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["normalized_widgets"] == 148
    assert coverage["counts"]["accounted_widgets"] == 193
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unclassified_pdf_fields"] == 0
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
    note_buttons = [
        item for item in coverage["unmapped_pdf_fields"]
        if item["status"] == "informational_note_button_not_tax_data"
    ]
    assert len(note_buttons) == 14
    fields = contract["semantic_fields"]
    assert len(fields) == 148
    assert sum(field["value_type"] == "decimal" for field in fields) == 145
    assert sum(field["identifier_kind"] == "amount_code" for field in fields) == 105
    assert {
        field["printed_identifier"] for field in fields if field["identifier_kind"] == "line"
    } == {"100", "105", "110", "120", "125", "130", "140", "150", "160", "170", "200", "205", "206", "210", "305", "306", "310", "350", "636"}
    assert all(field["binding_status"] == "candidate" for field in fields)
    assert all(field["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path"} for field in fields)
    assert all(field["dataset_match_status"] == "unique_name_candidate" for field in fields)
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    standalone = {
        field["printed_identifier"]: field for field in fields
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] in {"130", "150", "160", "170", "205", "206", "305", "306"}
        and field["occurrence"] == 0
    }
    assert set(standalone) == {"130", "150", "160", "170", "205", "206", "305", "306"}
    assert all(field["occurrence"] == 0 and field["value_type"] == "decimal"
               and field["binding_status"] == "candidate"
               and field["pdf_match_status"] == "unique_exact_path"
               and field["dataset_match_status"] == "unique_name_candidate"
               and len(field["widgets"]) == 1 for field in standalone.values())
    localized_prefix = "Line" if language == "en" else "Ligne"
    assert all(field["description"].startswith(f"{localized_prefix} {identifier}.")
               for identifier, field in standalone.items())
    expected_line_occurrences = {
        "130": [0, 1, 2], "150": [0, 1], "160": [0, 1, 2, 3], "170": [0, 1],
        "205": [0, 1], "206": [0, 1], "305": [0, 1], "306": [0, 1],
    }
    for identifier, expected in expected_line_occurrences.items():
        occurrences = sorted(
            [field for field in fields
             if field["identifier_kind"] == "line" and field["printed_identifier"] == identifier],
            key=lambda field: field["occurrence"],
        )
        assert [field["occurrence"] for field in occurrences] == expected
        assert all(field["value_type"] == "decimal" and field["binding_status"] == "candidate"
                   and field["pdf_match_status"] == "unique_exact_path"
                   and field["dataset_match_status"] == "unique_name_candidate"
                   and len(field["widgets"]) == 1 for field in occurrences)
    headers = {field["printed_identifier"]: field for field in fields if field["identifier_kind"] == "other"}
    assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
    assert headers["business_number"]["value_type"] == "identifier"
    assert headers["corporation_name"]["value_type"] == "text"
    assert headers["fiscal_period_end"]["value_type"] == "date"
    assert all(field["binding_status"] == "candidate" for field in headers.values())
    unprinted_cells = {
        field["printed_identifier"]: field for field in fields if field["identifier_kind"] == "field_key"
    }
    assert set(unprinted_cells) == {
        "subtotal_4G", "lesser_amount_9I", "calculated_amount_MP", "calculated_amount_MPA",
    }
    assert all(field["value_type"] == "decimal" and field["binding_status"] == "candidate"
               and field["pdf_match_status"] == "unique_exact_path"
               and field["dataset_match_status"] == "unique_name_candidate"
               and len(field["widgets"]) == 1 for field in unprinted_cells.values())
    if language == "en":
        assert unprinted_cells["subtotal_4G"]["description"].startswith("Subtotal.")
        assert unprinted_cells["lesser_amount_9I"]["description"].startswith("Lesser of amount 9B")
    else:
        assert unprinted_cells["subtotal_4G"]["description"].startswith("Total partiel.")
        assert unprinted_cells["lesser_amount_9I"]["description"].startswith("Le moins élevé")
        assert unprinted_cells["calculated_amount_MP"]["description"].startswith("Montant BFT.")
        assert "ligne 200" in unprinted_cells["calculated_amount_MP"]["description"]
        assert unprinted_cells["calculated_amount_MPA"]["description"].startswith("Montant BFT-T.")
        assert "ligne 210" in unprinted_cells["calculated_amount_MPA"]["description"]
    if language == "en":
        assert unprinted_cells["calculated_amount_MP"]["description"].startswith("Amount MP.")
        assert "line 200" in unprinted_cells["calculated_amount_MP"]["description"]
        assert unprinted_cells["calculated_amount_MPA"]["description"].startswith("Amount MPA.")
        assert "line 210" in unprinted_cells["calculated_amount_MPA"]["description"]
    line140 = sorted(
        (field for field in fields if field["identifier_kind"] == "line"
         and field["printed_identifier"] == "140"),
        key=lambda field: field["occurrence"],
    )
    assert len(line140) == 4
    assert [field["occurrence"] for field in line140] == [0, 1, 2, 3]
    assert all(field["value_type"] == "decimal" and field["binding_status"] == "candidate"
               and field["pdf_match_status"] == "unique_exact_path" for field in line140)
    assert all(field["description"] and field["widgets"] for field in line140)
    for identifier, expected_occurrences in (("125", [0, 1]), ("636", [0, 1, 2])):
        repeated_lines = sorted(
            (field for field in fields if field["identifier_kind"] == "line"
             and field["printed_identifier"] == identifier),
            key=lambda field: field["occurrence"],
        )
        assert [field["occurrence"] for field in repeated_lines] == expected_occurrences
        assert all(field["value_type"] == "decimal" and field["binding_status"] == "candidate"
                   and field["pdf_match_status"] == "unique_exact_path"
                   and field["dataset_match_status"] == "unique_name_candidate"
                   and len(field["widgets"]) == 1 for field in repeated_lines)
    repeated_amounts = {}
    for field in fields:
        if field["identifier_kind"] == "amount_code" and field["printed_identifier"] in {
            "3C", "6F", "6M", "6R", "8F", "9B", "9G", "13B", "13G", "13K", "17C", "17H"
        }:
            repeated_amounts.setdefault(field["printed_identifier"], []).append(field)
    assert set(repeated_amounts) == {
        "3C", "6F", "6M", "6R", "8F", "9B", "9G", "13B", "13G", "13K", "17C", "17H"
    }
    assert all(sorted(field["occurrence"] for field in instances) == [0, 1]
               for instances in repeated_amounts.values())
    assert all(field["pdf_match_status"] == "unique_exact_path"
               and field["dataset_match_status"] == "unique_name_candidate"
               and len(field["widgets"]) == 1
               for instances in repeated_amounts.values() for field in instances)
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields for widget in field["widgets"]
    )
    by_code = {field["printed_identifier"]: field for field in fields}
    assert "4G" in by_code and "13C" in by_code and "17L" in by_code
    assert "10%" in by_code["4G"]["description"] if language == "en" else "10 %" in by_code["4G"]["description"]

    with sqlite3.connect(database) as db:
        rule_rows = db.execute(
            "SELECT s.printed_identifier, r.rule_kind, r.logic_status, l.language, l.rule_text, t.field_id "
            "FROM rule_field_targets t LEFT JOIN semantic_fields s USING(field_id) "
            "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
            "WHERE t.target_sha256=? AND l.language=?",
            (manifest["sha256"], language),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        if language == "fr":
            false_positive = db.execute(
                "SELECT COUNT(*) FROM rule_localizations l JOIN rules r USING(rule_id) "
                "WHERE l.sha256=? AND l.language='fr' "
                "AND l.source_template_path='form1.Page7.Part14_content.Amount_14D.Input_14D' "
                "AND r.rule_kind='calculation_instruction'",
                (manifest["sha256"],),
            ).fetchone()[0]
            assert false_positive == 0
    assert len(rule_rows) == (69 if language == "en" else 64)
    assert all(row[2] == "written_only" and row[3] == language and row[4] for row in rule_rows)
    assert any(row[0] == "4G" and row[1] == "calculation_instruction" for row in rule_rows)
    assert sum(row[5] is None for row in rule_rows) == 0

    values = _values(fields)
    blank = read_form(schedule, database, "T2SCH27", EDITION, language, list(values))
    assert len(blank["fields"]) == 148
    assert all(field["value_status"] == "blank" and field["evidence"] for field in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch27.pdf"
    schedule_output = tmp_path / f"t2sch27-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 27 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH27", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH27", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH27", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule27_all_candidates_render_bilingually(tmp_path, language):
    _, _, schedule, manifest, _ = _fixtures(language)
    database = tmp_path / f"t2-sch27-render-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    contract = describe_form(database, "T2SCH27", language, EDITION)
    fields = contract["semantic_fields"]
    values = _values(fields)
    output = tmp_path / f"t2sch27-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "T2SCH27", EDITION, language)
    assert filled["readback"] == values
    expectations = [{
        "field_name": field["pdf_field_name_candidate"],
        "expected_value": (
            values[field["field_id"]].replace("-", "")
            if field["value_type"] == "date" else values[field["field_id"]]
        ),
        "page_index": min(widget["page_index"] for widget in field["widgets"]),
        "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
    } for field in fields]
    assert all(item["field_name"] for item in expectations)
    expectations.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch27-expectations-{language}.json"
    expected_path.write_text(json.dumps(expectations, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    rendered = json.loads(result.stdout)
    assert rendered["renderer"] == "Mozilla PDF.js"
    assert rendered["template_sha256"] == manifest["sha256"]
    assert rendered["checked_field_count"] == len(values)
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])
