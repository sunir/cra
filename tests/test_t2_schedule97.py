"""Bilingual T2 Schedule 97 currently recognized candidate package slice."""

import copy
import hashlib
import json
import os
import shutil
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
EDITION = "T2SCH97-2021-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch97-fill-21{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


def test_t2_schedule97_bilingual_artifacts_keep_date_binding_in_one_catalog(tmp_path):
    database = tmp_path / "t2-sch97-bilingual.sqlite"
    for language in ("en", "fr"):
        _, _, schedule, manifest = _fixtures(language)
        ingest_pdf(schedule, manifest, database)
    for language in ("en", "fr"):
        contract = describe_form(database, "T2SCH97", language, EDITION)
        assert len(contract["semantic_fields"]) == 6
        assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 17
        assert any(field["printed_identifier"] == "fiscal_period_end"
                   and field["value_type"] == "date"
                   for field in contract["semantic_fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule97_all_candidates_render_bilingually(tmp_path, language):
    _, _, schedule, manifest = _fixtures(language)
    database = tmp_path / f"t2sch97-render-{language}.sqlite"
    ingest_pdf(schedule, manifest, database)
    fields = describe_form(database, "T2SCH97", language, manifest["edition"])["semantic_fields"]
    assert len(fields) == 6

    values = {}
    expected = []
    for field in fields:
        if field["value_type"] == "text":
            value = "Schedule 97 renderer test"
        elif field["value_type"] == "boolean":
            value = True
        elif field["value_type"] == "enum":
            value = field["options"][0]["option_value"]
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        else:
            raise AssertionError(f"unexpected Schedule 97 value type {field['value_type']!r}")
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        item = {
            "field_name": widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
            "template_path": field["source_template_path"] if len(field["widgets"]) == 1 else None,
            "field_label": field["description"] if len(field["widgets"]) == 1 else None,
        }
        if field["value_type"] == "enum":
            item["expected_selected_index"] = 0
        elif field["value_type"] == "boolean":
            item["expected_radio_index"] = 0
        else:
            item["expected_value"] = (
                value.replace("-", "")
                if field["value_type"] == "date"
                and field.get("format_picture") == "text{99999999}"
                else value
            )
        expected.append(item)

    output = tmp_path / f"t2sch97-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "T2SCH97", manifest["edition"], language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t2sch97-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(schedule), "--pdf", str(output), "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(fields)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(field["visible"] for field in report["fields"])
    for field in report["fields"]:
        assert isinstance(field["page_index"], int)
        assert len(field["bbox_page_top_left_pdf_points"]) == 4
        assert len(field["page_size_pdf_points"]) == 2
        x, y, width, height = field["bbox_page_top_left_pdf_points"]
        page_width, page_height = field["page_size_pdf_points"]
        assert 0 <= x < page_width and 0 <= y < page_height
        assert width > 0 and height > 0
        assert x + width <= page_width + 0.5
        assert y + height <= page_height + 0.5

    report_path = tmp_path / f"t2sch97-geometry-{language}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry-batch",
         "--database", str(database), "--report", str(report_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    imported_result = json.loads(imported.stdout)
    assert imported_result["status"] == "geometry_candidates_imported"
    assert imported_result["geometry_count"] == 4
    assert imported_result["checked_field_count"] == len(fields)
    assert imported_result["mapping_status"] == "review_required"
    described = describe_form(database, "T2SCH97", language, manifest["edition"])
    assert sum(bool(field["xfa_geometry"]) for field in described["semantic_fields"]) == 4

    malformed_report = copy.deepcopy(report)
    malformed_report["fields"][1]["bbox_page_top_left_pdf_points"][0] = -1
    malformed_path = tmp_path / f"t2sch97-invalid-geometry-{language}.json"
    malformed_path.write_text(json.dumps(malformed_report, ensure_ascii=False), encoding="utf-8")
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry-batch",
         "--database", str(database), "--report", str(malformed_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM xfa_rendered_geometry").fetchone()[0] == 4


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule97_recognized_candidates_roundtrip_and_keep_review_gap(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch97-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 31, 19, 22,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH97")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["purpose_status"] == "source_text_candidate"
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH97", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 6
    by_line = {
        field["printed_identifier"]: field for field in fields
        if field["identifier_kind"] == "line"
    }
    by_identifier = {field["printed_identifier"]: field for field in fields}
    assert set(by_line) == {"200", "210", "300"}
    assert by_line["200"]["value_type"] == "text"
    assert by_line["210"]["value_type"] == "boolean"
    assert by_line["300"]["value_type"] == "enum"
    expected_options = ["01", "02", "03", "04", "06", "07", "08", "09", "10", "11", "12"]
    assert [option["option_value"] for option in by_line["300"]["options"]] == expected_options
    assert all(option["option_label"] for option in by_line["300"]["options"])
    assert (
        "société en commandite à responsabilité limitée (SECRL)"
        in by_line["300"]["options"][6]["option_label"]
    ) if language == "fr" else "limited liability limited partnership (LLLP)" in by_line["300"]["options"][6]["option_label"]
    assert by_line["300"]["binding_status"] == "candidate_acroform_only"
    assert by_line["300"]["dataset_match_status"] == "acroform_only_exact_path"
    assert by_line["300"]["pdf_match_status"] == "verified_checkbox_group"
    assert by_identifier["business_number"]["value_type"] == "identifier"
    assert by_identifier["corporation_name"]["value_type"] == "text"
    assert by_identifier["fiscal_period_end"]["value_type"] == "date"
    assert by_identifier["fiscal_period_end"]["binding_status"] == "candidate"
    assert by_identifier["fiscal_period_end"]["pdf_field_name_candidate"].endswith(
        ".Tax_y-e[0].DateYYYYMMDD_Comb[0]"
    )
    expected_business_number_description = (
        "9 digits, 2 letters, and 4 digits" if language == "en"
        else "9 chiffres, 2 lettres et 4 chiffres"
    )
    assert expected_business_number_description in by_identifier["business_number"]["description"]
    assert all(field["identifier_kind"] == "line" for field in by_line.values())
    assert all(
        field["binding_status"] == "candidate"
        and field["dataset_match_status"] == "unique_name_candidate"
        and field["description"] and field["widgets"]
        for field in (by_line["200"], by_line["210"],
                      by_identifier["business_number"], by_identifier["corporation_name"])
    )
    assert by_line["300"]["description"] and len(by_line["300"]["widgets"]) == 11
    assert all(
        field["pdf_match_status"] in {"unique_name_candidate", "unique_exact_path", "verified_checkbox_group"}
        for field in fields
    )
    assert len(by_line["200"]["widgets"]) == 1
    assert len(by_line["210"]["widgets"]) == 2
    assert all(
        w["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and w["x1"] > w["x0"] and w["y1"] > w["y0"]
        for field in fields for w in field["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 17
    assert coverage["unmapped_widgets"] == 2
    assert coverage["unresolved_xfa_fields"] == 5
    assert coverage["unclassified_xfa_fields"] == 0
    alias = artifact["coverage"]["accounted_xfa_aliases"]
    assert alias == [{
        "template_path": "form1.Page2.Part2_content_contd.CheckBox",
        "field_id": by_line["300"]["field_id"],
        "option_value": "06",
        "source_template_path": "form1.Page1.Part2_content.CheckBox",
        "method": "verified_global_checkbox_enum_option_alias_v1",
    }]
    assert len(contract["rules"]) == 1
    rule = contract["rules"][0]
    assert rule["logic_status"] == "written_only"
    assert rule["condition_text"]
    assert rule["field_targets"][0]["field_id"] == by_line["300"]["field_id"]
    assert "T4A-NR" in rule["rule_text"]
    assert ("Schedule 91" in rule["rule_text"] if language == "en" else "annexe 91" in rule["rule_text"])

    values = {
        by_line["200"]["field_id"]: "Schedule 97 candidate test",
        by_line["210"]["field_id"]: True,
        by_line["300"]["field_id"]: "12",
        by_identifier["business_number"]["field_id"]: "123456789RC0001",
        by_identifier["corporation_name"]["field_id"]: "Example Corporation",
        by_identifier["fiscal_period_end"]["field_id"]: "2025-12-31",
    }
    blank = read_form(schedule, database, "T2SCH97", EDITION, language, list(values))
    assert len(blank["fields"]) == 6
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch97.pdf"
    schedule_output = tmp_path / f"t2sch97-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 97 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH97", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH97", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH97", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])

    from cra_forms.runtime import fill_form

    for option_value in expected_options:
        choice_output = tmp_path / f"t2sch97-{language}-choice-{option_value}.pdf"
        fill_form(
            schedule, {by_line["300"]["field_id"]: option_value}, choice_output,
            database, "T2SCH97", EDITION, language,
        )
        choice_readback = read_form(
            choice_output, database, "T2SCH97", EDITION, language, [by_line["300"]["field_id"]]
        )
        assert choice_readback["fields"][0]["value"] == option_value
        assert choice_readback["fields"][0]["value_status"] == "present"
        selected_states = [
            item["state"] for item in choice_readback["fields"][0]["raw_value"]
            if item["state"] != "/Off"
        ]
        assert len(selected_states) == 1

    with pytest.raises(ValueError, match="requires one of its verified choice values"):
        fill_form(
            schedule, {by_line["300"]["field_id"]: "05"}, tmp_path / f"invalid-{language}.pdf",
            database, "T2SCH97", EDITION, language,
        )

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule97_scoped_cli_read_fill_roundtrip(tmp_path, language, suffix):
    _, _, schedule, manifest = _fixtures(language)
    manifest_path = schedule.with_suffix(".manifest.json")
    database = tmp_path / f"t2sch97-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", schedule,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_result = json.loads(ingested.stdout)
    assert ingest_result["read_ready"] and ingest_result["fill_ready"]

    described = cli("describe", "--form", "T2SCH97", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert len(contract["semantic_fields"]) == 6
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["normalized_widgets"] == 17
    assert coverage["counts"]["unmapped_widgets"] == 2
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
    assert coverage["counts"]["unresolved_xfa_fields"] == 5
    assert coverage["accounted_xfa_aliases"][0]["option_value"] == "06"

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", schedule, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 6
    assert blank["issues"] == []
    assert all(field["value_status"] == "blank" for field in blank["fields"])

    fields = {field["printed_identifier"]: field for field in contract["semantic_fields"]
              if field["identifier_kind"] == "line"}
    by_id = {field["printed_identifier"]: field for field in contract["semantic_fields"]}
    values = {
        fields["200"]["field_id"]: "Schedule 97 CLI test",
        fields["210"]["field_id"]: True,
        fields["300"]["field_id"]: "06",
        by_id["business_number"]["field_id"]: "123456789RC0001",
        by_id["corporation_name"]["field_id"]: "Example Corporation Ltd.",
        by_id["fiscal_period_end"]["field_id"]: "2025-12-31",
    }
    values_path = tmp_path / f"t2sch97-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch97-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH97", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert len(fill_result["written"]) == 6
    assert fill_result["readback"] == values

    readback_process = cli("read", "--pdf", output, "--database", database)
    assert readback_process.returncode == 0, readback_process.stderr
    populated = json.loads(readback_process.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule97_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    _, _, schedule, manifest = _fixtures("en")
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(schedule, manifest, tmp_path / "t2sch97-drift.sqlite")
