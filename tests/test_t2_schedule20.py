"""Bilingual T2 Schedule 20 candidate slice through package fill and readback."""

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
EDITION = "T2SCH20-2017-fillable"


def _fixtures(language):
    suffix = "e" if language == "en" else "f"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    schedule = ROOT / f"data/sources/t2-schedules/t2sch20-fill-17{suffix}.pdf"
    return (
        t2,
        json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")),
        schedule,
        json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_schedule20_all_candidates_roundtrip_in_package(tmp_path, language):
    t2, t2_manifest, schedule, manifest = _fixtures(language)
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-t2-schedules.json").read_text(encoding="utf-8")
    )
    database = tmp_path / f"t2-sch20-{language}.sqlite"
    ingest_pdf(t2, t2_manifest, database)
    result = ingest_pdf(schedule, manifest, database)

    assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
    assert manifest["edition"] == EDITION
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        4, 289, 187, 181,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    record = next(row for row in inventory["schedules"] if row["form_id"] == "T2SCH20")
    page = record["languages"][language]["landing_page"]
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["source_url"] == next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
    )

    replay = ingest_pdf(schedule, manifest, database)
    assert replay["widget_count"] == result["widget_count"]

    contract = describe_form(database, "T2SCH20", language, EDITION)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 176
    table_fields = [
        field for field in fields
        if field["method_version"] == "t2-schedule20-regulation808-table-header-v1"
    ]
    table2_fields = [
        field for field in fields
        if field["method_version"] == "t2-schedule20-regulation808-table2-header-v1"
    ]
    repeated_fields = [field for field in fields if field["method_version"] == "t2-schedule20-repeated-instance-v1"]
    header_fields = [field for field in fields if field["printed_identifier"] in {
        "corporation_name", "business_number", "fiscal_period_end",
    }]
    existing_fields = [
        field for field in fields
        if field["identifier_kind"] in {"line", "amount_code"}
        and field["method_version"] != "t2-schedule20-repeated-instance-v1"
    ]
    assert len(existing_fields) == 51
    assert all(field["identifier_kind"] in {"line", "amount_code"} for field in existing_fields)
    assert all(field["value_type"] == "decimal" for field in existing_fields)
    assert all(field["binding_status"] == "candidate_acroform_only" for field in existing_fields)
    assert all(field["dataset_match_status"] == "explicit_no_bind" for field in existing_fields)
    assert all(field["pdf_match_status"] == "unique_name_candidate" for field in existing_fields)
    assert all(field["description"] and field["pdf_field_name_candidate"] for field in existing_fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    assert len(table_fields) == 54
    assert len(table2_fields) == 45
    assert len(header_fields) == 3
    assert len(repeated_fields) == 23
    assert all(field["binding_status"] == "candidate_acroform_only" for field in repeated_fields)
    assert all(field["dataset_match_status"] == "explicit_no_bind" for field in repeated_fields)
    assert all(field["pdf_match_status"] == "unique_exact_path" for field in repeated_fields)
    assert all(
        ("Instance" in field["description"] or "Cas" in field["description"])
        and len(field["widgets"]) == 1 for field in repeated_fields
    )
    expected_repetitions = {
        ("line", "100"): [0, 1, 2], ("line", "106"): [0, 1],
        ("line", "107"): [0, 1], ("line", "111"): [0, 1],
        ("line", "123"): [0, 1], ("line", "125"): [0, 1],
        ("line", "221"): [0, 1], ("amount_code", "A"): [0, 1],
        ("amount_code", "B"): [0, 1], ("amount_code", "C"): [0, 1],
        ("amount_code", "F"): [0, 1],
    }
    assert {
        (field["identifier_kind"], field["printed_identifier"]): sorted(
            item["occurrence"] for item in repeated_fields
            if item["identifier_kind"] == field["identifier_kind"]
            and item["printed_identifier"] == field["printed_identifier"]
        ) for field in repeated_fields
    } == expected_repetitions
    assert {field["printed_identifier"]: field["value_type"] for field in header_fields} == {
        "corporation_name": "text", "business_number": "identifier", "fiscal_period_end": "date",
    }
    assert all(field["binding_status"] == "candidate" for field in header_fields)
    assert all(field["description"] and len(field["widgets"]) == 1 for field in header_fields)
    line126 = next(field for field in fields if field["identifier_kind"] == "line"
                   and field["printed_identifier"] == "126")
    line126_references = [
        reference for reference in artifact["field_references"]
        if reference["source_identifier"] == "126"
        and reference["source_template_path"] == line126["source_template_path"]
        and reference["target_form_id"] == "T2"
        and reference["target_identifier"] == "728"
    ]
    assert len(line126_references) == 1
    assert line126_references[0]["target_identifier_kind"] == "line"
    assert line126_references[0]["relationship"] == "writes_to"
    assert line126_references[0]["language"] == language
    assert line126["description"] in line126_references[0]["evidence_text"]
    assert {field["value_type"] for field in table_fields} == {"date", "decimal"}
    assert {field["value_type"] for field in table2_fields} == {"decimal"}
    assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"} for field in table_fields)
    assert all(field["method_version"] == "t2-schedule20-regulation808-table-header-v1" for field in table_fields)
    assert all(field["description"] and field["pdf_field_name_candidate"] for field in table_fields)
    assert all(field["binding_status"] == "candidate_acroform_only" for field in table2_fields)
    assert all(field["dataset_match_status"] == "acroform_only_exact_path" for field in table2_fields)
    assert all(field["method_version"] == "t2-schedule20-regulation808-table2-header-v1" for field in table2_fields)
    assert all(field["description"] and field["pdf_field_name_candidate"] for field in table2_fields)
    table2_headers = {
        "en": {
            "regulation808_column_g_amount_e_plus_f": "Amount E plus amount F",
            "regulation808_column_h_amount_claimed_under_clause_20_2": "Amount claimed by the bank under clause 20.2(3)(b)(ii)(A)",
            "regulation808_column_i_amount_g_plus_h": "Amount G plus amount H",
            "regulation808_column_j_amount_d_minus_i": "Amount D minus amount I",
            "regulation808_column_k_greater_of_c_or_j": "Greater of amount C and amount J",
        },
        "fr": {
            "regulation808_column_g_amount_e_plus_f": "Le montant E plus le montant F",
            "regulation808_column_h_amount_claimed_under_clause_20_2": "Le montant demandé par la banque",
            "regulation808_column_i_amount_g_plus_h": "Le montant G plus le montant H",
            "regulation808_column_j_amount_d_minus_i": "Le montant D moins le montant I",
            "regulation808_column_k_greater_of_c_or_j": "Le montant le plus élevé entre les montants C et J",
        },
    }
    for field_key, heading in table2_headers[language].items():
        column_fields = [field for field in table2_fields if field["printed_identifier"] == field_key]
        assert len(column_fields) == 9
        assert sorted(field["occurrence"] for field in column_fields) == list(range(9))
        assert all(heading in field["description"] for field in column_fields)
    for column, field_key, value_type in (
        ("A", "regulation808_column_a_calculation_period_end", "date"),
        ("B", "regulation808_column_b_bank_assets", "decimal"),
        ("C", "regulation808_column_c_five_percent_of_assets", "decimal"),
        ("D", "regulation808_column_d_cost_amount", "decimal"),
        ("E", "regulation808_column_e_bank_liabilities", "decimal"),
        ("F", "regulation808_column_f_branch_advances", "decimal"),
    ):
        column_fields = [field for field in table_fields if field["printed_identifier"] == field_key]
        assert len(column_fields) == 9
        assert all(field["value_type"] == value_type for field in column_fields)
        assert sorted(field["occurrence"] for field in column_fields) == list(range(9))
        assert all(f"Column {column}" in field["description"] or f"Colonne {column}" in field["description"] for field in column_fields)
        source_fragments = {
            "en": {
                "A": "Calculation period*", "B": "Bank's assets", "C": "5% of amount B",
                "D": "Cost amount", "E": "Bank's liabilities", "F": "Bank's branch advances",
            },
            "fr": {
                "A": "Fin de la période de calcul*", "B": "Éléments d'actif", "C": "5% du montant B",
                "D": "Total des coûts indiqués", "E": "d’autres personnes", "F": "Avances de succursale",
            },
        }
        assert all(source_fragments[language][column] in field["description"] for field in column_fields)
    assert all(
        widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for field in fields for widget in field["widgets"]
    )
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 176
    assert coverage["unmapped_widgets"] == 11
    assert coverage["unresolved_xfa_fields"] == 5
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unclassified_pdf_fields"] == 0
    assert coverage["unclassified_xfa_fields"] == 0

    rules = contract["rules"]
    assert len(rules) == (37 if language == "en" else 33)
    assert all(
        rule["language"] == language
        and rule["logic_status"] == "written_only"
        and rule["localization_status"] == "source_text_candidate"
        and rule["rule_text"] and rule["field_targets"]
        for rule in rules
    )

    values = {
        field["field_id"]: "0.00" if index % 2 == 0 else "1234.56"
        for index, field in enumerate(existing_fields)
    }
    values.update({field["field_id"]: f"{3000 + index}.25" for index, field in enumerate(repeated_fields)})
    values.update({
        next(field["field_id"] for field in header_fields if field["printed_identifier"] == "corporation_name"):
            "Example Non-Resident Corporation",
        next(field["field_id"] for field in header_fields if field["printed_identifier"] == "business_number"):
            "123456789AB1234",
        next(field["field_id"] for field in header_fields if field["printed_identifier"] == "fiscal_period_end"):
            "2025-12-31",
    })
    for field in table_fields:
        if field["value_type"] == "date":
            values[field["field_id"]] = f"2025-{field['occurrence'] + 1:02d}-15"
        else:
            values[field["field_id"]] = f"{field['occurrence'] + 100}.{len(values):02d}"
    for field in table2_fields:
        values[field["field_id"]] = f"{field['occurrence'] + 200}.{len(values):02d}"
    blank = read_form(schedule, database, "T2SCH20", EDITION, language, list(values))
    assert len(blank["fields"]) == len(fields)
    assert all(item["value_status"] in {"blank", "present"} and item["evidence"] for item in blank["fields"])

    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_line728_id = f"T2:{t2_manifest['edition']}:line:728:0:decimal"
    return_output = tmp_path / f"t2-{language}-with-sch20.pdf"
    schedule_output = tmp_path / f"t2sch20-{language}-filled.pdf"
    source_schedule = tmp_path / f"t2sch20-{language}-completed-source.pdf"
    source_fill = fill_form(
        schedule, {line126["field_id"]: values[line126["field_id"]]}, source_schedule,
        database, "T2SCH20", EDITION, language,
    )
    assert source_fill["readback"] == {line126["field_id"]: values[line126["field_id"]]}
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: "Schedule 20 package test"},
        "supporting_documents": [{
            "document_id": "completed-schedule-20", "form_id": "T2SCH20",
            "edition_id": EDITION, "language": language, "template": str(source_schedule),
            "artifact_sha256": manifest["sha256"], "field_ids": [line126["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-schedule-20",
            "source_field_id": line126["field_id"],
            "target_field_id": return_line728_id,
        }],
        "schedule_outputs": [{
            "form_id": "T2SCH20", "edition_id": EDITION,
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(schedule), "output": str(schedule_output), "values": values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH20", "schedule"),
    ]
    assert report["generated_documents"][1]["readback"] == values
    assert report["generated_documents"][1]["status"] == "written_with_readback"
    assert report["source_documents"][0]["readback"] == {
        line126["field_id"]: values[line126["field_id"]],
    }
    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["value"] == values[line126["field_id"]]
    assert report["transfers"][0]["reference"] == {
        "artifact_sha256": manifest["sha256"],
        "language": language,
        "relationship": "writes_to",
        "evidence_text": line126["description"],
        "assertion_template_path": line126["source_template_path"],
        "source_field_id": None,
        "source_identifier": "126",
        "source_identifier_kind": "line",
        "target_form_id": "T2",
        "target_identifier": "728",
        "target_identifier_kind": "line",
    }
    assert report["generated_documents"][0]["readback"][return_line728_id] == values[line126["field_id"]]
    assert report["applicability_status"] == "not_evaluated"
    assert report["tax_validation_status"] == "not_implemented"
    readback = read_form(schedule_output, database, "T2SCH20", EDITION, language, list(values))
    assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["value_status"] == "present" for field in readback["fields"])

    # The sourced relation authorizes line 728 specifically; a valid field
    # elsewhere on the T2 return must not become an implicit transfer target.
    wrong_target_id = f"T2:{t2_manifest['edition']}:line:784:0:decimal"
    rejected_return = tmp_path / f"t2-{language}-wrong-sch20-destination.pdf"
    with pytest.raises(ValueError, match="sourced field cross-reference"):
        fill_package(database, {
            "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
            "template": str(t2), "output": str(rejected_return),
            "context": {"fiscal_period_end": "2025-12-31"},
            "values": {return_id: "Schedule 20 wrong destination test"},
            "supporting_documents": [{
                "document_id": "completed-schedule-20", "form_id": "T2SCH20",
                "edition_id": EDITION, "language": language, "template": str(source_schedule),
                "artifact_sha256": manifest["sha256"], "field_ids": [line126["field_id"]],
            }],
            "transfers": [{
                "source_document_id": "completed-schedule-20",
                "source_field_id": line126["field_id"],
                "target_field_id": wrong_target_id,
            }],
        })
    assert not rejected_return.exists()

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t2_schedule20_destination_reference_is_localized_in_shared_catalog(tmp_path):
    database = tmp_path / "t2sch20-bilingual-reference.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
        schedule = ROOT / f"data/sources/t2-schedules/t2sch20-fill-17{suffix}.pdf"
        ingest_pdf(t2, json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8")), database)
        ingest_pdf(
            schedule,
            json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8")),
            database,
        )

    for language in ("en", "fr"):
        schedule_contract = describe_form(database, "T2SCH20", language, EDITION)
        return_contract = describe_form(database, "T2", language, "T2-2025-and-later-2026-05-04")
        source_field = next(
            field for field in schedule_contract["semantic_fields"]
            if field["identifier_kind"] == "line" and field["printed_identifier"] == "126"
        )
        target_field = next(
            field for field in return_contract["semantic_fields"]
            if field["identifier_kind"] == "line" and field["printed_identifier"] == "728"
        )
        reference = next(
            item for item in schedule_contract["artifacts"][0]["field_references"]
            if item["source_template_path"] == source_field["source_template_path"]
            and item["target_identifier"] == "728"
        )
        assert reference["source_identifier"] == source_field["printed_identifier"] == "126"
        assert reference["target_form_id"] == target_field["field_id"].split(":", 1)[0] == "T2"
        assert reference["target_identifier_kind"] == target_field["identifier_kind"] == "line"
        assert reference["language"] == language
        assert reference["relationship"] == "writes_to"
        assert reference["evidence_text"] == source_field["description"]


@pytest.mark.parametrize("language,suffix", [("en", "17e"), ("fr", "17f")])
def test_t2_schedule20_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch20-fill-{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch20-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH20", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 176
    assert all(field["access"] != "readOnly" for field in fields)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 176
    assert counts["unmapped_widgets"] == 11
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 5

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 176
    assert len(blank_report["excluded_controls"]) == 5

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.37"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "identifier":
            value = "123456789AB1234"
        else:
            assert field["value_type"] == "text"
            value = {
                "business_number": "123456789AB1234",
                "corporation_name": "Example Non-Resident Corporation",
            }.get(field["printed_identifier"], f"Schedule 20 item {index + 1}")
        values[field["field_id"]] = value
    assert len(values) == 176

    values_path = tmp_path / f"sch20-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"sch20-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH20", "--edition", EDITION,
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
    assert {item["field_id"]: item["value"] for item in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule20_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch20-fill-17e.pdf"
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
        ingest_pdf(schedule, manifest, tmp_path / f"bad-sch20-{invalid_scope}.sqlite")
