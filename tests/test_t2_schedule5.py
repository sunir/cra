"""Schedule 5's bilingual jurisdiction rows feed the T2 package output path."""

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
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "field_count"), [
    ("en", "e", 515),
    ("fr", "f", 507),
])
def test_t2_schedule5_line_103_roundtrips_and_generates_in_bilingual_package(
    tmp_path, language, suffix, field_count,
):
    database = tmp_path / f"t2sch5-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t2_result = ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        8, field_count, 349, 358
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    contract = describe_form(database, "T2SCH5", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["landing_url"] == manifest["landing_url"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 322
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["unresolved_xfa_fields"] == 36
    assert coverage["unclassified_xfa_fields"] == 0
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0

    line = next(field for field in contract["semantic_fields"] if field["printed_identifier"] == "103")
    assert line["value_type"] == "decimal"
    assert line["binding_status"] == "candidate"
    assert line["description"] == (
        "Column B. Total salaries and wages paid in jurisdiction. Line 103. Newfoundland and Labrador."
        if language == "en" else
        "Colonne B. Total des traitements et salaires payés dans l'administration. "
        "Ligne 103. Terre-Neuve-et-Labrador."
    )
    assert len(line["widgets"]) == 1
    assert line["widgets"][0]["page_index"] == 1
    assert line["widgets"][0]["x1"] > line["widgets"][0]["x0"]
    blank = read_form(schedule, database, "T2SCH5", manifest["edition"], language, [line["field_id"]])
    assert blank["fields"][0]["value"] is None
    assert blank["fields"][0]["value_status"] == "blank"

    schedule_output = tmp_path / f"t2sch5-{language}-filled.pdf"
    t2_output = tmp_path / f"t2-{language}-with-sch5.pdf"
    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 5 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH5", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output),
            "values": {line["field_id"]: "12345.67"},
        }],
    })
    assert t2_output.is_file() and schedule_output.is_file()
    assert report["generated_documents"][1]["readback"] == {line["field_id"]: "12345.67"}
    assert read_form(
        schedule_output, database, "T2SCH5", manifest["edition"], language, [line["field_id"]]
    )["fields"][0]["value"] == "12345.67"

    zero_output = tmp_path / f"t2sch5-{language}-zero.pdf"
    filled_zero = fill_form(
        schedule, {line["field_id"]: "0"}, zero_output, database,
        "T2SCH5", manifest["edition"], language,
    )
    assert filled_zero["readback"] == {line["field_id"]: "0"}
    with sqlite3.connect(database) as db:
        dependencies = db.execute(
            "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH5'",
            (t2_result["sha256"],),
        ).fetchall()
    assert dependencies
    assert all(row == ("T2SCH5", "T2SCH5", "written_only", "catalogued") for row in dependencies)
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule5_all_writable_candidates_roundtrip_in_package(
    tmp_path, language, suffix,
):
    """Roundtrip every mapped Schedule 5 value and header in a T2 package."""
    database = tmp_path / f"t2sch5-all-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(t2, t2_manifest, database)
    schedule = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(schedule, manifest, database)
    replay = ingest_pdf(schedule, manifest, database)
    assert replay["sha256"] == manifest["sha256"]
    contract = describe_form(database, "T2SCH5", language, manifest["edition"])

    writable_candidates = list(contract["semantic_fields"])
    assert len(contract["semantic_fields"]) == 322
    assert len(writable_candidates) == 322
    table_fields = [
        field for field in writable_candidates
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("part1_")
    ]
    assert len(table_fields) == 51
    assert all(field["value_type"] == "decimal" and len(field["widgets"]) == 1
               for field in table_fields)
    assert all(field["pdf_match_status"] == "unique_exact_path" for field in table_fields)
    provincial_instances = [
        field for field in writable_candidates
        if field["identifier_kind"] == "amount_code"
        and field["printed_identifier"] in {
            "1A", "1B", "1E", "2A", "3A", "3B", "3E", "4A", "4B", "4D",
            "5A", "5B", "5D", "5H", "5J", "6A", "6C", "7A", "7C", "8A",
            "8B", "8D", "9A", "9C", "10A", "11A",
        }
    ]
    assert len(provincial_instances) == 52
    assert {
        code: sorted(field["occurrence"] for field in provincial_instances
                     if field["printed_identifier"] == code)
        for code in {field["printed_identifier"] for field in provincial_instances}
    } == {
        code: [0, 1] for code in {
            "1A", "1B", "1E", "2A", "3A", "3B", "3E", "4A", "4B", "4D",
            "5A", "5B", "5D", "5H", "5J", "6A", "6C", "7A", "7C", "8A",
            "8B", "8D", "9A", "9C", "10A", "11A",
        }
    }
    assert all(
        len(field["widgets"]) == 1
        and field["pdf_match_status"] == "unique_exact_path"
        and ("Instance" in field["description"] or "Cas" in field["description"])
        for field in provincial_instances
    )
    headers = {
        field["printed_identifier"]: field for field in writable_candidates
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"] in {"business_number", "corporation_name", "tax_year_end"}
    }
    assert {field["printed_identifier"] for field in headers.values()} == {
        "business_number", "corporation_name", "tax_year_end"
    }
    assert headers["business_number"]["value_type"] == "identifier"
    assert headers["corporation_name"]["value_type"] == "text"
    assert headers["tax_year_end"]["value_type"] == "date"
    values = {}
    for index, field in enumerate(writable_candidates):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["printed_identifier"] == "100":
            value = "402"
        elif field["printed_identifier"] == "corporation_name":
            value = "Northwind Example Ltd."
        elif field["value_type"] == "text":
            value = "A1"
        else:
            assert field["value_type"] == "boolean"
            value = index % 2 == 0
            assert field["pdf_match_status"] == "verified_single_checkbox"
        assert field["pdf_field_name_candidate"]
        assert len(field["widgets"]) == 1
        values[field["field_id"]] = value

    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    t2_output = tmp_path / f"t2-{language}-all-sch5.pdf"
    schedule_output = tmp_path / f"t2sch5-{language}-all.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(t2_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 5 full mapped-input test"},
        "schedule_outputs": [{
            "form_id": "T2SCH5", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    generated = next(
        item for item in report["generated_documents"] if item["form_id"] == "T2SCH5"
    )
    assert generated["readback"] == values
    readback = read_form(
        schedule_output, database, "T2SCH5", manifest["edition"], language,
        list(values),
    )
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    with sqlite3.connect(database) as db:
        calculation_rules = db.execute(
            "SELECT COUNT(DISTINCT r.rule_id), MIN(r.logic_status), MAX(r.logic_status), "
            "COUNT(DISTINCT rl.language) FROM rules r "
            "JOIN rule_localizations rl USING(rule_id) "
            "JOIN rule_field_targets rt USING(rule_id) "
            "JOIN semantic_fields s ON s.field_id=rt.field_id "
            "WHERE rl.sha256=? AND rt.target_sha256=? AND s.identifier_kind='field_key' "
            "AND s.printed_identifier LIKE 'part1_%'",
            (manifest["sha256"], manifest["sha256"]),
        ).fetchone()
        assert calculation_rules == (48, "written_only", "written_only", 1)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2_schedule5_bilingual_catalog_has_matching_repeated_amount_ids(tmp_path):
    """Keep repeated provincial cells aligned across the English and French editions."""
    database = tmp_path / "t2sch5-bilingual.sqlite"
    contracts = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        contracts[language] = describe_form(
            database, "T2SCH5", language, manifest["edition"]
        )

    english = {field["field_id"]: field for field in contracts["en"]["semantic_fields"]}
    french = {field["field_id"]: field for field in contracts["fr"]["semantic_fields"]}
    assert set(english) == set(french)
    assert len(english) == 322
    repeated_ids = [
        field_id for field_id, field in english.items()
        if field["identifier_kind"] == "amount_code"
        and field["printed_identifier"] in {
            "1A", "1B", "1E", "2A", "3A", "3B", "3E", "4A", "4B", "4D",
            "5A", "5B", "5D", "5H", "5J", "6A", "6C", "7A", "7C", "8A",
            "8B", "8D", "9A", "9C", "10A", "11A",
        }
    ]
    assert len(repeated_ids) == 52
    for field_id in repeated_ids:
        assert english[field_id]["occurrence"] == french[field_id]["occurrence"]
        assert "Instance" in english[field_id]["description"]
        assert "Cas" in french[field_id]["description"]
        assert len(english[field_id]["widgets"]) == len(french[field_id]["widgets"]) == 1
        for language in ("en", "fr"):
            field = (english if language == "en" else french)[field_id]
            widget = field["widgets"][0]
            assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule5_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    pdf = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch5-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]

    described = cli("describe", "--form", "T2SCH5", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 322
    assert all(field["description"] and field["access"] != "readOnly" for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 322
    assert coverage["unmapped_widgets"] == 27
    assert coverage["unclassified_widgets"] == coverage["unclassified_pdf_fields"] == 0
    assert coverage["unresolved_xfa_fields"] == 36

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 322

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["printed_identifier"] == "100":
            value = "402"
        elif field["printed_identifier"] == "corporation_name":
            value = "Northwind Example Ltd."
        elif field["value_type"] == "text":
            value = f"Field {index + 1}"
        else:
            assert field["value_type"] == "boolean"
            value = index % 2 == 0
        values[field["field_id"]] = value
    values_path = tmp_path / f"t2sch5-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch5-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH5", "--edition", manifest["edition"],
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
def test_t2_schedule5_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = ROOT / "data/sources/t2-schedules/t2sch5-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch5-drift.sqlite")
