"""T2 Schedule 91 bilingual field roundtrip and complete structure accounting."""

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
EDITION = "T2SCH91-2021-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch91-fill-21{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


def _values(fields):
    values = {}
    for index, field in enumerate(fields):
        kind = field["value_type"]
        if kind == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif kind == "boolean":
            value = index % 2 == 0
        elif kind == "enum":
            value = field["options"][index % len(field["options"])]["option_value"]
        elif kind == "identifier":
            value = "123456789RC0001"
        elif kind == "text" and ("Date." in field["description"] or "Date :" in field["description"]):
            value = "20250101"
        else:
            assert kind == "text"
            value = f"S91-{index}"
        values[field["field_id"]] = value
    return values


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule91_writable_candidates_roundtrip_and_account_all_fields(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch91-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 134, 96, 100 if language == "en" else 99,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH91")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["purpose_status"] == "source_text_candidate"
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    contract = describe_form(database, "T2SCH91", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 77
    writable = [
        field for field in fields
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    partial = [field for field in fields if field["binding_status"] == "partial_candidate"]
    assert len(writable) == 77 and len(partial) == 0
    assert all(field["value_type"] in {"decimal", "text", "boolean", "enum", "identifier"} for field in fields)
    assert all(field["identifier_kind"] in {"line", "field_key"} for field in fields)
    assert {
        field["printed_identifier"] for field in fields if field["identifier_kind"] == "field_key"
    } == {
        "business_number", "corporation_name", "fiscal_period_end",
        "business_activity_sports_recreation", "business_activity_construction",
        "business_activity_petroleum_gas", "business_activity_transportation",
        "business_activity_communications", "business_activity_business",
        "business_activity_architecture_engineering_science_technology",
        "business_activity_education", "business_activity_health", "business_activity_other",
    }
    assert all(
        field["description"]
        and field["dataset_match_status"] in {"unique_name_candidate", "acroform_only_exact_path"}
        and field["pdf_match_status"] in {
            "unique_name_candidate", "unique_structural_path_candidate", "unique_exact_path",
            "verified_checkbox_group",
        }
        for field in writable
    )
    assert all(field["widgets"] == [] for field in partial)
    assert len({field["field_id"] for field in fields}) == 77
    assert len({field["field_id"] for field in writable}) == 77
    assert all(len(field["widgets"]) in {1, 2, 14} for field in writable)
    assert sum(len(field["widgets"]) for field in writable) == 93
    assert sum(len(field["widgets"]) == 2 for field in writable) == 3
    province = next(field for field in writable if field["printed_identifier"] == "111")
    assert province["value_type"] == "enum"
    assert province["binding_status"] == "candidate_acroform_only"
    assert province["pdf_match_status"] == "verified_checkbox_group"
    assert len(province["options"]) == len(province["widgets"]) == 14
    assert [option["option_value"] for option in province["options"]] == [str(i) for i in range(1, 15)]
    assert all(option["mapping_status"] == "verified_repeated_checkbox_enum" for option in province["options"])
    headers = {field["printed_identifier"]: field for field in fields if field["identifier_kind"] == "field_key"}
    assert headers["business_number"]["value_type"] == "identifier"
    assert headers["business_number"]["pdf_match_status"] == "unique_name_candidate"
    assert headers["corporation_name"]["value_type"] == "text"
    assert headers["fiscal_period_end"]["value_type"] == "text"
    assert headers["fiscal_period_end"]["pdf_match_status"] == "unique_structural_path_candidate"
    assert all(len(field["widgets"]) == 1 for field in headers.values())
    activities = [
        field for field in fields if field["printed_identifier"].startswith("business_activity_")
    ]
    assert len(activities) == 10
    assert all(
        field["value_type"] == "boolean" and field["binding_status"] == "candidate"
        and field["dataset_match_status"] == "unique_name_candidate"
        and field["pdf_match_status"] == "unique_exact_path"
        and len(field["widgets"]) == 1
        for field in activities
    )
    structural_date_fields = [
        field for field in writable if field["identifier_kind"] == "line"
        and field["source_template_path"].endswith(".DateYYYYMMDD_Comb")
    ]
    assert len(structural_date_fields) == 15
    assert all(
        field["pdf_match_status"] == "unique_structural_path_candidate"
        and len(field["widgets"]) == 1
        for field in structural_date_fields
    )
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in writable for widget in field["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 93
    assert coverage["unmapped_widgets"] == 3
    assert coverage["unresolved_xfa_fields"] == (7 if language == "en" else 6)
    assert artifact["coverage"]["accounting_status"] == "complete"
    assert artifact["coverage"]["semantic_coverage_status"] == "complete"
    assert coverage["unclassified_xfa_fields"] == 0
    assert all(
        ".P1_Ln111_rdo.Option" not in item["template_path"]
        for item in artifact["coverage"]["unresolved_xfa_fields"]
    )

    rules = contract["rules"]
    assert len(rules) == 2
    assert all(
        rule["language"] == language and rule["logic_status"] == "written_only"
        and rule["localization_status"] == "source_text_candidate"
        and rule["rule_text"] and rule["field_targets"]
        for rule in rules
    )

    values = _values(writable)
    blank = read_form(schedule, database, "T2SCH91", EDITION, language, list(values))
    assert len(blank["fields"]) == len(writable)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2-{language}-with-sch91.pdf"
    schedule_output = tmp_path / f"t2sch91-{language}-filled.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 91 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH91", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH91", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH91", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])
    activity_values = {field["field_id"]: True for field in activities}
    for activity_state in (True, False):
        selected_activities = {
            field_id: activity_state for field_id in activity_values
        }
        activity_output = tmp_path / f"t2sch91-{language}-activities-{activity_state}.pdf"
        activity_fill = fill_form(
            schedule, selected_activities, activity_output, database,
            "T2SCH91", EDITION, language,
        )
        assert activity_fill["readback"] == selected_activities
        activity_readback = read_form(
            activity_output, database, "T2SCH91", EDITION, language, list(selected_activities),
        )
        assert {item["field_id"]: item["value"] for item in activity_readback["fields"]} == selected_activities
        assert all(
            item["raw_value"] == {
                "xfa": "1" if activity_state else "0",
                "pdf": "/1" if activity_state else "/Off",
            }
            for item in activity_readback["fields"]
        )
    province_values = [option["option_value"] for option in province["options"]]
    for selected_index, province_value in enumerate(province_values):
        option_output = tmp_path / f"t2sch91-{language}-line111-{province_value}.pdf"
        filled_option = fill_form(
            schedule, {province["field_id"]: province_value}, option_output,
            database, "T2SCH91", EDITION, language,
        )
        assert filled_option["readback"] == {province["field_id"]: province_value}
        option_readback = read_form(
            option_output, database, "T2SCH91", EDITION, language, [province["field_id"]],
        )["fields"][0]
        assert option_readback["value"] == province_value
        selected_states = [item["state"] for item in option_readback["raw_value"]]
        assert selected_states == [
            f"/{index}" if index == selected_index else "/Off" for index in range(14)
        ]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2_schedule91_jurisdiction_enum_keeps_localizations_in_one_catalog(tmp_path):
    database = tmp_path / "t2-sch91-bilingual.sqlite"
    for suffix in ("e", "f"):
        pdf = ROOT / f"data/sources/t2-schedules/t2sch91-fill-21{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
    contracts = {
        language: describe_form(database, "T2SCH91", language, EDITION)
        for language in ("en", "fr")
    }
    fields = {
        language: next(
            field for field in contract["semantic_fields"]
            if field["printed_identifier"] == "111" and field["value_type"] == "enum"
        )
        for language, contract in contracts.items()
    }
    assert fields["en"]["field_id"] == fields["fr"]["field_id"]
    english = [option["option_label"] for option in fields["en"]["options"]]
    french = [option["option_label"] for option in fields["fr"]["options"]]
    assert len(english) == len(french) == 14
    assert english[0] == french[0] == "Alberta"
    assert english != french
    assert all(
        [option["option_value"] for option in fields[language]["options"]]
        == [str(index) for index in range(1, 15)]
        for language in ("en", "fr")
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule91_complete_scoped_contract_through_cli(tmp_path, language):
    from jsonschema import Draft202012Validator

    _, _, schedule, manifest = _fixtures(language)
    manifest_path = schedule.with_suffix(".manifest.json")
    database = tmp_path / f"t2-sch91-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH91", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 77
    assert all(field["access"] != "readOnly" for field in fields)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 93
    assert counts["unmapped_widgets"] == 3
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == (7 if language == "en" else 6)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 77
    # Six true control paths plus English internal layout metadata and 19
    # option nodes across the jurisdiction enum and Boolean radio groups.
    assert len(blank_report["excluded_controls"]) == (26 if language == "en" else 25)
    choice_options = [
        item for item in blank_report["excluded_controls"]
        if item["reason"] == "choice_option"
    ]
    assert len(choice_options) == 19
    enum_field_id = next(
        field["field_id"] for field in fields
        if field["printed_identifier"] == "111" and field["value_type"] == "enum"
    )
    assert enum_field_id in {item["parent_field_id"] for item in choice_options}

    values = _values(fields)
    values_path = tmp_path / f"s91-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"s91-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH91", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    report = json.loads(read.stdout)
    Draft202012Validator(schema).validate(report)
    assert report["issues"] == []
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule91_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    _, _, schedule, manifest = _fixtures("en")
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"bad-s91-{invalid_scope}.sqlite")
