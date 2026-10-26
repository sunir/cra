"""Bilingual T1 Schedule 8 input fields, rules, and package roundtrip."""

import hashlib
import json
import os
import re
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
SOURCES = ROOT / "data/sources/t1-ontario"
EDITION = "5000-S8-2025-Ontario"
SELECTED_LINES = {
    "50339", "50340", "50341", "50399", "50372", "50374", "50373",
    "A", "B", "C", "D", "E",
}


def _ingest(database, form, suffix):
    pdf = SOURCES / f"{form}-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


def _values(fields):
    return {
        field["field_id"]: (
            "05" if field["printed_identifier"] in {"50372", "50374"}
            else "12.00" if field["printed_identifier"] == "A"
            else "1234.56"
        )
        for field in fields
    }


def _is_part5_field(field):
    return re.match(
        r"form1\.Page(?:7|8|9|10|11)\.(?:Part5|Partie5)",
        field["source_template_path"],
    ) is not None


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule8_selected_inputs_roundtrip_in_package(tmp_path, language, suffix):
    database = tmp_path / f"t1-s8-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, result = _ingest(database, "5000-s8", suffix)
    replay = ingest_pdf(schedule, manifest, database)
    assert replay["widget_count"] == result["widget_count"] == 212
    assert replay["xfa_field_count"] == result["xfa_field_count"] == 202
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    assert manifest["edition"] == EDITION
    assert result["page_count"] == 11
    assert result["widget_count"] == 212
    assert result["xfa_field_count"] == 202
    assert result["field_count"] == (411 if language == "en" else 410)
    assert result["read_ready"] is True and result["fill_ready"] is True
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"].get("seed", {}).get("form_id") == "5000-S8"
    )
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert any(
        resource["resource_kind"] == "fillable_pdf_candidate"
        and resource["url"] == manifest["source_url"]
        for resource in page["resources"]
    )

    contract = describe_form(database, "5000-S8", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    expected_candidate_count = 199
    assert len(contract["semantic_fields"]) == expected_candidate_count
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    read_schema = json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )
    read_validator = Draft202012Validator(read_schema)
    full_read = read_form(schedule, database, "5000-S8", EDITION, language)
    read_validator.validate(full_read)
    with sqlite3.connect(database) as db:
        expected_xfa_inventory = {
            row[0] for row in db.execute(
                "SELECT DISTINCT COALESCE(s.field_id, x.template_path) "
                "FROM xfa_fields x LEFT JOIN field_bindings b "
                "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                "LEFT JOIN semantic_fields s ON s.field_id=b.field_id WHERE x.sha256=?",
                (manifest["sha256"],),
            )
        }
    excluded_ids = {item["field_id"] for item in full_read["excluded_controls"]}
    assert {field["field_id"] for field in full_read["fields"]} | excluded_ids == expected_xfa_inventory
    assert len(full_read["fields"]) == expected_candidate_count
    assert len(full_read["excluded_controls"]) == 3
    assert full_read["status"] == "complete_for_selected_fields"
    assert full_read["issues"] == []
    assert all(field["value_status"] == "blank" for field in full_read["fields"])
    assert all(
        field["evidence"]
        and all(
            evidence["bbox"] and len(evidence["bbox"]) == 4
            and evidence["canonical_bbox"]
            and evidence["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
            for evidence in field["evidence"]
        )
        for field in full_read["fields"]
    )
    fields = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["printed_identifier"] in SELECTED_LINES
    }
    assert set(fields) == SELECTED_LINES
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"} for field in fields.values())
    assert all(len(field["widgets"]) == 1 for field in fields.values())
    assert all(field["description"] for field in fields.values())
    assert fields["50339"]["value_type"] == "decimal"
    assert fields["50340"]["value_type"] == "decimal"
    assert fields["50341"]["value_type"] == "decimal"
    assert fields["50399"]["value_type"] == "decimal"
    assert fields["50372"]["value_type"] == "text"
    assert fields["50374"]["value_type"] == "text"
    for letter in "ABCDE":
        assert fields[letter]["value_type"] == "decimal"
        assert fields[letter]["source_template_path"] == f"form1.Page3.Part2.Line{letter}." + (
            "Number" if letter == "A" else "Amount"
        )
        assert fields[letter]["binding_status"] == "candidate_acroform_only"
    part3_fields = [
        field for field in contract["semantic_fields"]
        if field["source_template_path"].startswith((
            "form1.Page4.Part3.", "form1.Page5.Part3_Cont.",
            "form1.Page6.Part3.", "form1.Page6.Part3Cont.",
        ))
    ]
    assert len(part3_fields) == 59  # includes four copied-source amount cells
    assert sum(field["printed_identifier"] not in {"50339", "50340", "50341"}
               for field in part3_fields) == 56
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and len(field["widgets"]) == 1
        and field["description"]
        for field in part3_fields
    )
    copied_part3 = {
        field["source_template_path"]: (field["printed_identifier"], field["occurrence"])
        for field in part3_fields
        if field["source_template_path"] in {
            "form1.Page4.Part3.Line9.Amount1",
            "form1.Page4.Part3.Line11.Amount1",
            "form1.Page4.Part3.Line12.Amount1",
            "form1.Page4.Part3.Line22.Amount1",
        }
    }
    assert copied_part3 == {
        "form1.Page4.Part3.Line9.Amount1": ("8", 2),
        "form1.Page4.Part3.Line11.Amount1": ("7", 3),
        "form1.Page4.Part3.Line12.Amount1": ("7", 4),
        "form1.Page4.Part3.Line22.Amount1": ("4", 5),
    }
    repeated_part3 = {
        line: {field["occurrence"] for field in part3_fields if field["printed_identifier"] == line}
        for line in ("2", "4", "19", "23", "32", "39", "47")
    }
    assert all({0, 1} <= occurrences for occurrences in repeated_part3.values())
    part4_fields = [
        field for field in contract["semantic_fields"]
        if field["source_template_path"].startswith("form1.Page6.Part4.")
    ]
    assert len(part4_fields) == 11
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and len(field["widgets"]) == 1
        and field["description"]
        for field in part4_fields
    )
    assert {
        field["occurrence"] for field in part4_fields if field["printed_identifier"] == "4"
    } == {2, 3}
    assert {
        field["occurrence"] for field in part4_fields if field["printed_identifier"] == "6"
    } == {1, 2}
    line_50373_fields = [
        field for field in contract["semantic_fields"] if field["printed_identifier"] == "50373"
    ]
    assert {field["source_template_path"] for field in line_50373_fields} == {
        "form1.Page6.Part4.Line2.Amount",
        "form1.Page7.Part5.Line2.Amount",
    }
    assert {field["occurrence"] for field in line_50373_fields} == {0, 1}
    amount_a = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "amount_code" and field["printed_identifier"] == "A"
    )
    assert amount_a["source_template_path"] == (
        "form1.Page10.Part5_Cont.Line75.AmountA.Amount1" if language == "en"
        else "form1.Page10.Part5_Continued.Line75.AmountA.Amount"
    )
    assert amount_a["value_type"] == "decimal"
    assert amount_a["binding_status"] == "candidate_acroform_only"
    part4_cont_fields = [
        field for field in contract["semantic_fields"]
        if field["source_template_path"].startswith("form1.Page7.Part4.")
    ]
    assert len(part4_cont_fields) == 13
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and len(field["widgets"]) == 1
        and field["description"]
        for field in part4_cont_fields
    )
    assert len({field["field_id"] for field in part4_cont_fields}) == 13
    part5_fields = [field for field in contract["semantic_fields"] if _is_part5_field(field)]
    assert len(part5_fields) == 109
    assert all(
        field["value_type"] == "decimal"
        and field["binding_status"] == "candidate_acroform_only"
        and len(field["widgets"]) == 1
        and field["description"]
        for field in part5_fields
    )
    copied_part5_paths = {
        "form1.Page8.Part5.Line20.Amount1",
        "form1.Page8.Part5.Line35.Amount1",
    }
    if language == "en":
        copied_part5_paths.update({
            "form1.Page9.Part5_Cont.Line43.Amount1",
            "form1.Page9.Part5_Cont.Line44.Amount1",
            "form1.Page9.Part5_Cont.Line45.Amount1",
            "form1.Page9.Part5_Cont.Line48.Amount1",
            "form1.Page9.Part5_Cont.Line50.Amount1",
            "form1.Page10.Part5_Cont.Line70.Amount1",
            "form1.Page10.Part5_Cont.Line71.Amount1",
            "form1.Page11.Part5-Cont.Line85.Amount1",
        })
    else:
        copied_part5_paths.update({
            "form1.Page9.Part5_Cont.Line43.Amount",
            "form1.Page9.Part5_Cont.Line44.Amount",
            "form1.Page9.Part5_Cont.Line45.Amount",
            "form1.Page9.Part5_Cont.Line48.Amount",
            "form1.Page9.Part5_Cont.Line50.Amount",
            "form1.Page10.Part5_Continued.Line70.Amount",
            "form1.Page10.Part5_Continued.Line71.Amount1",
            "form1.Page11.Partie5Cont.Line84.Amount1",
        })
    copied_part5 = {
        field["source_template_path"]: field
        for field in part5_fields if field["source_template_path"] in copied_part5_paths
    }
    assert set(copied_part5) == copied_part5_paths
    assert {field["printed_identifier"] for field in copied_part5.values()} == {
        "10", "16", "30", "42", "24", "49", "43", "44", "45"
    }
    assert {
        field["occurrence"] for field in copied_part5.values()
        if field["printed_identifier"] == "30"
    } == {2, 3}
    expected_instance_paths = (
        {
            "80": ("form1.Page11.Part5-Cont.Line81.Amount1", "form1.Page11.Part5-Cont.Line81.Amount"),
            "81": ("form1.Page11.Part5-Cont.Line82.Amount2", "form1.Page11.Part5-Cont.Line82.Amount"),
            "83": ("form1.Page11.Part5-Cont.Line84.Amount1", "form1.Page11.Part5-Cont.Line84.Amount"),
            "87": ("form1.Page11.Part5-Cont.Line88.Amount1", "form1.Page11.Part5-Cont.Line88.Amount"),
        } if language == "en" else {
            "80": ("form1.Page11.Partie5Cont.Line80.Amount1", "form1.Page11.Partie5Cont.Line80.Amount"),
            "81": ("form1.Page11.Partie5Cont.Line81.Amount2", "form1.Page11.Partie5Cont.Line81.Amount"),
            "83": ("form1.Page11.Partie5Cont.Line83.Amount1", "form1.Page11.Partie5Cont.Line83.Amount"),
            "87": ("form1.Page11.Partie5Cont.Line87.Amount1", "form1.Page11.Partie5Cont.Line87.Amount"),
        }
    )
    for printed, paths in expected_instance_paths.items():
        fields_for_line = [field for field in part5_fields if field["printed_identifier"] == printed]
        assert {field["source_template_path"] for field in fields_for_line
                if field["occurrence"] in {0, 1}} >= set(paths)
        assert {field["occurrence"] for field in fields_for_line
                if field["source_template_path"] in paths} == {0, 1}
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields.values() for widget in field["widgets"]
    )

    with sqlite3.connect(database) as db:
        rules = db.execute(
            "SELECT s.printed_identifier, r.rule_kind, r.logic_status, l.language, l.rule_text "
            "FROM rule_field_targets t JOIN semantic_fields s USING(field_id) "
            "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
            "WHERE t.target_sha256=? AND l.language=?",
            (manifest["sha256"], language),
        ).fetchall()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(rules) >= 21
    assert all(rule[2] == "written_only" and rule[3] == language and rule[4] for rule in rules)
    assert any(rule[0] == "21" and rule[1] == "zero_floor_instruction" for rule in rules)
    assert any(rule[0] == "50" and "44800" in rule[4] for rule in rules)
    assert any(rule[0] == "10" and rule[1] == "calculation_instruction" for rule in rules)
    assert any(
        rule[0] == "A" and rule[1] == "conditional_instruction"
        and rule[2] == "written_only" and rule[3] == language
        and ("whichever is less" in rule[4] if language == "en" else "moins élevé" in rule[4])
        for rule in rules
    )
    assert {
        rule[1] for rule in rules if rule[0] == "63"
    } == {"calculation_instruction", "conditional_instruction"}

    selected = [
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] in SELECTED_LINES
        or field["source_template_path"].startswith((
            "form1.Page4.Part3.", "form1.Page5.Part3_Cont.",
            "form1.Page6.Part3.", "form1.Page6.Part3Cont.",
            "form1.Page6.Part4.",
            "form1.Page7.Part4.",
        ))
        or _is_part5_field(field)
    ]
    values = _values(selected)
    assert len(values) == expected_candidate_count
    blank = read_form(schedule, database, "5000-S8", EDITION, language, list(values))
    assert all(field["value_status"] == "blank" and field["evidence"] for field in blank["fields"])

    return_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
    return_output = tmp_path / f"t1-{language}-with-s8.pdf"
    schedule_output = tmp_path / f"t1-s8-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_id: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5000-S8", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [item["form_id"] for item in report["generated_documents"]] == ["5006-R", "5000-S8"]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "5000-S8", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    completed_read = read_form(schedule_output, database, "5000-S8", EDITION, language)
    read_validator.validate(completed_read)
    assert completed_read["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in completed_read["fields"]} == values
    assert completed_read["excluded_controls"] == full_read["excluded_controls"]


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule8_selected_inputs_render_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"t1-s8-render-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, "5006-r", suffix)
    schedule, manifest, _ = _ingest(database, "5000-s8", suffix)
    contract = describe_form(database, "5000-S8", language, EDITION)
    fields = [
        field for field in contract["semantic_fields"]
        if field["printed_identifier"] in SELECTED_LINES
        or field["source_template_path"].startswith((
            "form1.Page4.Part3.", "form1.Page5.Part3_Cont.",
            "form1.Page6.Part3.", "form1.Page6.Part3Cont.",
            "form1.Page6.Part4.",
            "form1.Page7.Part4.",
        ))
        or _is_part5_field(field)
    ]
    values = _values(fields)
    output = tmp_path / f"t1-s8-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "5000-S8", EDITION, language)
    assert filled["readback"] == values
    expected = []
    for field in fields:
        assert field["pdf_field_name_candidate"] and field["widgets"]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": values[field["field_id"]],
            "page_index": min(widget["page_index"] for widget in field["widgets"]),
            "widget_index": min(widget["widget_index"] for widget in field["widgets"]),
        })
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s8-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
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
    assert rendered["checked_field_count"] == len(fields)
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule8_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Verify the public CLI roundtrips all 199 Schedule 8 values."""
    pdf = SOURCES / f"5000-s8-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s8-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]
    described = cli("describe", "--form", "5000-S8", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 199
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_pdf_fields"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    from jsonschema import Draft202012Validator
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 199 and len(blank["excluded_controls"]) == 3
    assert blank["issues"] == []

    values = _values(fields)
    assert len(values) == 199
    values_path = tmp_path / f"t1-s8-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t1-s8-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S8", "--edition", EDITION, "--language", language,
                 "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read_run = cli("read", "--pdf", output, "--database", database)
    assert read_run.returncode == 0, read_run.stderr
    populated = json.loads(read_run.stdout)
    validator.validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values
    assert populated["excluded_controls"] == blank["excluded_controls"]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule8_scope_rejects_manifest_drift(tmp_path, language, suffix):
    pdf = SOURCES / f"5000-s8-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["unresolved_xfa_field_count"] -= 1
    with pytest.raises(ValueError, match="unresolved_xfa_field_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"t1-s8-bad-scope-{language}.sqlite")


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_schedule8_all_mapped_fields_render_bilingually(tmp_path, language, suffix):
    """Check visible output for every mapped Schedule 8 field."""
    database = tmp_path / f"t1-s8-all-render-{language}.sqlite"
    schedule, manifest, _ = _ingest(database, "5000-s8", suffix)
    contract = describe_form(database, "5000-S8", language, EDITION)
    fields = contract["semantic_fields"]
    assert len(fields) == 199

    values = {}
    expected = []
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "text" and field["printed_identifier"] in {"50372", "50374"}:
            value = "05"
        else:
            raise AssertionError(f"unexpected Schedule 8 field type/line: {field['value_type']}/{field['printed_identifier']}")
        assert field["pdf_field_name_candidate"] and len(field["widgets"]) == 1
        values[field["field_id"]] = value
        widget = field["widgets"][0]
        expected.append({
            "field_name": field["pdf_field_name_candidate"],
            "expected_value": value,
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        })

    output = tmp_path / f"t1-s8-all-rendered-{language}.pdf"
    filled = fill_form(schedule, values, output, database, "5000-S8", EDITION, language)
    assert filled["readback"] == values
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"t1-s8-all-expectations-{language}.json"
    expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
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
    assert rendered["checked_field_count"] == len(fields)
    assert rendered["appearance_status"] == "all_expected_values_visible"
    assert all(field["visible"] for field in rendered["fields"])
