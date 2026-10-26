"""Schedule 125 preserves bilingual GIFI inputs and exposes current coverage."""

import hashlib
import json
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


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule125_header_fields_roundtrip_in_return_package(tmp_path, language, suffix):
    database = tmp_path / f"t2sch125-{language}.sqlite"
    t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(t2, t2_manifest, database)

    pdf = ROOT / f"data/sources/t2-schedules/t2sch125-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(pdf, manifest, database)
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        4, 542, 337, 340
    )
    assert result["read_ready"] is True and result["fill_ready"] is True

    contract = describe_form(database, "T2SCH125", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 321
    expected = {
        "0001": ("text", "Operating Name" if language == "en" else "Nom commercial"),
        "0002": ("text", "Description of the operation" if language == "en" else "Description des activités"),
        "0003": ("decimal", "Sequence number" if language == "en" else "Numéro de séquence"),
        "corporation_name": ("text", "Corporation's name" if language == "en" else "Nom de la société"),
        "business_number": ("text", "Business number" if language == "en" else "Numéro d'entreprise"),
        "fiscal_period_end": ("text", "Tax year-end" if language == "en" else "Fin d'année d'imposition"),
    }
    fields = {field["printed_identifier"]: field for field in contract["semantic_fields"]}
    values = {
        "0001": "Example Trading Name", "0002": "Consulting services", "0003": "12",
        "corporation_name": "Northwind Example Ltd.",
        "business_number": "123456789RC0001", "fiscal_period_end": "20251231",
    }
    for identifier, (value_type, label) in expected.items():
        field = fields[identifier]
        assert field["value_type"] == value_type
        assert label in field["description"]
        assert field["widgets"]
        assert all(widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"] for widget in field["widgets"])
        blank = read_form(pdf, database, "T2SCH125", manifest["edition"], language, [field["field_id"]])
        if identifier == "0003":
            # CRA's template seeds the sequence number; retain rather than
            # misreport that source value as blank.
            assert blank["fields"][0]["value"] == "01"
            assert blank["fields"][0]["value_status"] == "present"
        else:
            assert blank["fields"][0]["value"] is None
            assert blank["fields"][0]["value_status"] == "blank"

    schedule_fields = {identifier: fields[identifier]["field_id"] for identifier in expected}
    schedule_values = {schedule_fields[key]: value for key, value in values.items()}
    gifi_row = "non_farming_revenue-row1"
    schedule_values.update({
        f"T2SCH125:{manifest['edition']}:gifi_code_slot:{gifi_row}:0:identifier": "8000",
        f"T2SCH125:{manifest['edition']}:gifi_amount_slot:{gifi_row}:0:decimal": "1234.56",
        f"T2SCH125:{manifest['edition']}:gifi_amount:8299:0:decimal": "1234.56",
    })
    outputs = [tmp_path / f"t2-{language}.pdf", tmp_path / f"t2sch125-{language}.pdf"]
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(outputs[0]), "context": {"fiscal_period_end": "2025-12-31"},
        "values": {f"T2:{t2_manifest['edition']}:line:011:0:text": "Schedule 125 package test"},
        "schedule_outputs": [{
            "form_id": "T2SCH125", "edition_id": manifest["edition"],
            "artifact_sha256": manifest["sha256"], "language": language,
            "template": str(pdf), "output": str(outputs[1]), "values": schedule_values,
        }],
    })
    assert all(path.is_file() for path in outputs)
    generated = report["generated_documents"][1]
    assert generated["readback"] == schedule_values
    assert generated["status"] == "written_with_readback"


@pytest.mark.parametrize(("language", "suffix"), [("en", "23e"), ("fr", "23f")])
def test_t2_schedule125_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch125-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch125-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH125", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 321
    writable = [field for field in fields if field.get("access") != "readOnly"]
    read_only = [field for field in fields if field.get("access") == "readOnly"]
    assert len(writable) == 314 and len(read_only) == 7
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 321
    assert counts["unmapped_widgets"] == 16
    assert counts["unresolved_xfa_fields"] == 19
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert all(field["description"] and field["widgets"] for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_process = cli("read", "--pdf", pdf, "--database", database)
    assert blank_process.returncode == 0, blank_process.stderr
    blank = json.loads(blank_process.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 321 and blank["issues"] == []
    assert all(field["evidence"] for field in blank["fields"])
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == {
        "action_button_not_tax_data": 1,
        "warning_button_not_tax_data": 12,
        "page_metadata_not_tax_data": 6,
    }
    blank_by_id = {field["field_id"]: field for field in blank["fields"]}
    assert all(blank_by_id[field["field_id"]]["value_status"] == "present" for field in read_only)

    values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "identifier":
            value = "8000"
        elif field["value_type"] == "text":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
                "0001": "Northwind Trading",
                "0002": "Consulting",
            }[field["printed_identifier"]]
        else:
            raise AssertionError(f"unexpected Schedule 125 value type {field['value_type']!r}")
        values[field["field_id"]] = value
    assert len(values) == 314
    values_path = tmp_path / f"t2sch125-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch125-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH125", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    readback_process = cli("read", "--pdf", output, "--database", database)
    assert readback_process.returncode == 0, readback_process.stderr
    readback = json.loads(readback_process.stdout)
    Draft202012Validator(schema).validate(readback)
    readback_by_id = {field["field_id"]: field for field in readback["fields"]}
    assert {field_id: readback_by_id[field_id]["value"] for field_id in values} == values
    assert all(readback_by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
               for field in read_only)


@pytest.mark.parametrize("drift", ["field_count", "excluded_path"])
def test_t2_schedule125_capability_scope_rejects_drift(tmp_path, drift):
    pdf = ROOT / "data/sources/t2-schedules/t2sch125-fill-23e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if drift == "field_count":
        manifest["capability_scope"]["semantic_field_count"] += 1
    else:
        manifest["capability_scope"]["excluded_xfa_paths"][0] += ".changed"
    manifest_path = tmp_path / f"t2sch125-drift-{drift}.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", manifest_path,
         "--pdf", pdf, "--database", tmp_path / f"{drift}.sqlite"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert "capability scope" in result.stderr.lower() or "unclassified" in result.stderr.lower()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule125_gifi_rows_normalize_and_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"t2sch125-gifi-{language}.sqlite"
    pdf = ROOT / f"data/sources/t2-schedules/t2sch125-fill-23{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    digest = ingest_pdf(pdf, manifest, database)["sha256"]
    contract = describe_form(database, "T2SCH125", language, manifest["edition"])
    artifact = next(item for item in contract["artifacts"] if item["sha256"] == digest)
    slots = artifact["gifi_row_slots"]
    coverage = artifact["coverage"]["counts"]
    assert coverage["widgets"] == 337
    assert coverage["normalized_widgets"] == 321
    assert coverage["unmapped_widgets"] == 16
    assert coverage["gifi_layout_widgets"] == 315
    assert coverage["unresolved_xfa_fields"] == 19
    unmapped = artifact["coverage"]["unmapped_pdf_fields"]
    assert sum(item["status"] == "warning_button_not_tax_data" for item in unmapped) == 12
    assert sum(item["status"] == "action_button_not_tax_data" for item in unmapped) == 4
    assert sum(item["status"] == "semantic_mapping_unreviewed" for item in unmapped) == 0
    assert all(item["field_type"] == "/Btn" for item in unmapped
               if item["status"] == "warning_button_not_tax_data")
    assert len(slots) == 163
    assert {slot["section_key"] for slot in slots} == {
        "non_farming_revenue", "non_farming_cost_of_sales", "non_farming_operating_expenses",
        "farming_revenue", "farming_expenses", "farming_expenses_continued",
        "extraordinary_items_and_income_taxes", "other_comprehensive_income",
        "schedule140_net_income_before_tax", "schedule140_extraordinary_items_and_income_taxes",
    }
    assert sum(slot["code_template_path"] is not None for slot in slots) == 152
    assert sum(slot["fixed_gifi_code"] is not None for slot in slots) == 11
    fixed = {slot["fixed_gifi_code"] for slot in slots if slot["fixed_gifi_code"] is not None}
    assert fixed == {"8299", "9368", "9369", "9659", "9898", "9899", "9970", "9998", "9999"}
    assert all(slot["binding_status"] == "layout_candidate_unbound_xfa" for slot in slots)
    assert all(slot["amount_widget"] and slot["amount_widget"]["x1"] > slot["amount_widget"]["x0"] for slot in slots)
    dynamic = next(
        slot for slot in slots if slot["section_key"] == "non_farming_revenue" and slot["row_number"] == 1
    )
    assert dynamic["code_widget"] and dynamic["code_widget"]["page_index"] == 0
    assert dynamic["code_reference"]["list_scope"] is None

    row_keys = (
        "non_farming_revenue-row1", "farming_expenses_continued-row1",
        "schedule140_extraordinary_items_and_income_taxes-row1",
    )
    values = {}
    for index, row_key in enumerate(row_keys):
        values[f"T2SCH125:{manifest['edition']}:gifi_code_slot:{row_key}:0:identifier"] = (
            "8000" if index in {0, 2} else "9970"
        )
        values[f"T2SCH125:{manifest['edition']}:gifi_amount_slot:{row_key}:0:decimal"] = (
            f"{index + 10}.25"
        )
    values[f"T2SCH125:{manifest['edition']}:gifi_amount:8299:0:decimal"] = "120.50"
    values[f"T2SCH125:{manifest['edition']}:gifi_amount:9970:1:decimal"] = "130.50"
    values[f"T2SCH125:{manifest['edition']}:gifi_amount:9999:1:decimal"] = "140.50"
    before = read_form(pdf, database, "T2SCH125", manifest["edition"], language, list(values))
    assert all(field["value_status"] == "blank" for field in before["fields"])
    first_code = next(field for field in before["fields"] if field["identifier_kind"] == "gifi_code_slot")
    assert first_code["gifi_code_lookup"]["status"] == "not_evaluated_blank"

    output = tmp_path / f"t2sch125-gifi-filled-{language}.pdf"
    fill_form(pdf, values, output, database, "T2SCH125", manifest["edition"], language)
    after = read_form(output, database, "T2SCH125", manifest["edition"], language, list(values))
    assert {field["field_id"]: field["value"] for field in after["fields"]} == values
    assert all(field["method"] == "acroform_only" for field in after["fields"])
    code_result = next(field for field in after["fields"] if field["identifier_kind"] == "gifi_code_slot")
    assert code_result["gifi_code_lookup"]["status"] == "not_evaluated_no_catalog"
    assert code_result["gifi_code_lookup"]["list_scope"] is None
