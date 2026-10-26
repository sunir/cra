"""Story: a non-Ontario T1 return flows from discovery through SQLite."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.discover import manifest_from_discovery_page
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.report import catalog_report

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_t1_return_discovery_manifest_and_sqlite_ingestion(tmp_path, language, suffix):
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-ab-crawl-{language}.json")
        .read_text(encoding="utf-8")
    )
    page = next(
        item["discovery"] for item in crawl["pages"]
        if item["discovery"]["seed"]["form_id"] == "5009-R"
    )
    pdf_url = next(
        resource["url"] for resource in page["resources"]
        if resource["resource_kind"] == "fillable_pdf_candidate"
    )
    manifest_path = ROOT / f"data/sources/t1-alberta/5009-r-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = manifest_from_discovery_page(
        page, "return", "5009-R-2025-Alberta", pdf_url,
    )
    expected["sha256"] = manifest["sha256"]
    assert {key: value for key, value in manifest.items() if key != "capability_scope"} == expected
    assert manifest["family"] == "T1"
    assert manifest["language"] == language
    assert manifest["role"] == "return"
    assert manifest["landing_url"] == page["seed"]["url"]
    assert manifest["title"] == page["page_metadata"]["title_candidate"]
    assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
    assert manifest["localization_sources"][0]["source_sha256"] == page["seed"]["sha256"]

    pdf = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    database = tmp_path / f"alberta-{language}.sqlite"
    result = ingest_pdf(pdf, manifest, database)
    assert result["status"] == "catalogued_review_required"
    assert result["read_ready"] is True
    assert result["fill_ready"] is True
    assert result["widget_count"] > 0
    assert result["xfa_field_count"] > 0

    contract = describe_form(database, "5009-R", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["artifacts"][0]["sha256"] == manifest["sha256"]
    assert any(
        field["identifier_kind"] == "line"
        and field["printed_identifier"] == "10100"
        for field in contract["semantic_fields"]
    )
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_pdf_fields"] == 0
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_xfa_fields"] == 0
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    with sqlite3.connect(database) as db:
        drifted = dict(manifest)
        drifted["capability_scope"] = dict(manifest["capability_scope"])
        drifted["capability_scope"]["semantic_field_count"] -= 1
        with pytest.raises(ValueError, match="semantic_field_count mismatch"):
            _validate_declared_capability_scope(db, drifted, manifest["sha256"])
    family_summary = catalog_report(database)["summary"]["by_family"]["T1"]
    assert family_summary["artifacts_by_language"][language] == 1
    assert family_summary["capabilities_by_language"][language]["read"] == {"supported": 1}
    assert family_summary["capabilities_by_language"][language]["fill"] == {
        "supported": 1
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_t1_identity_slice_roundtrips_through_public_cli(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t1-alberta/5009-r-fill-25{suffix}.manifest.json"
    pdf = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"alberta-catalog-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    ingest_result = json.loads(ingest.stdout)
    assert ingest_result["operation"] == "ingest"
    assert ingest_result["read_ready"] is True and ingest_result["fill_ready"] is True

    described = cli(
        "describe", "--form", "5009-R", "--edition", edition,
        "--language", language, "--database", database,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields_by_key = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
    }
    keys = [
        "current_residence_province", "mailing_address_province", "province_of_residence_dec31", "spouse_first_name",
        "spouse_self_employed", "spouse_tax_identifier", "taxpayer_certification_date",
        "taxpayer_city",
        "taxpayer_date_of_birth", "taxpayer_date_of_death", "taxpayer_email",
        "taxpayer_first_name", "taxpayer_last_name", "taxpayer_mailing_address",
        "taxpayer_po_box", "taxpayer_postal_code", "taxpayer_rural_route",
        "taxpayer_tax_identifier", "taxpayer_telephone",
    ]
    assert set(keys) <= fields_by_key.keys()
    selected = [fields_by_key[key] for key in keys]
    assert all(field["description"] for field in selected)
    assert all(field["binding_status"] == "candidate" for field in selected)
    assert all(field["widgets"] for field in selected)
    assert all(field["widgets"][0]["canonical_x1"] > field["widgets"][0]["canonical_x0"]
               for field in selected)

    field_ids = [field["field_id"] for field in selected]
    field_args = [arg for field_id in field_ids for arg in ("--field", field_id)]
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database, *field_args)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_result)
    assert blank_result["status"] == "complete_for_selected_fields"
    assert {field["field_id"] for field in blank_result["fields"]} == set(field_ids)
    blank_by_id = {field["field_id"]: field for field in blank_result["fields"]}
    spouse_employment = fields_by_key["spouse_self_employed"]["field_id"]
    assert blank_by_id[spouse_employment]["value_status"] == "present"
    assert blank_by_id[spouse_employment]["value"] is False
    assert all(
        field["value_status"] == "blank"
        for field_id, field in blank_by_id.items() if field_id != spouse_employment
    )

    values_by_key = {
        "current_residence_province": "AB",
        "province_of_residence_dec31": "AB",
        "spouse_first_name": "Taylor",
        "spouse_self_employed": True,
        "spouse_tax_identifier": "987654321",
        "taxpayer_certification_date": "2025-03-01",
        "taxpayer_city": "Edmonton",
        "taxpayer_date_of_birth": "20010203",
        "taxpayer_date_of_death": "20250301",
        "taxpayer_email": "person@example.ca",
        "taxpayer_first_name": "Avery",
        "taxpayer_last_name": "Sample",
        "taxpayer_mailing_address": "10 Test Avenue",
        "taxpayer_po_box": "P.O. Box 1",
        "taxpayer_postal_code": "T5J1N3",
        "taxpayer_rural_route": "RR 1",
        "taxpayer_tax_identifier": "012345678",
        "taxpayer_telephone": "780-555-0100",
    }
    values_by_key["mailing_address_province"] = "0" if language == "fr" else "AB"
    values = {fields_by_key[key]["field_id"]: value for key, value in values_by_key.items()}
    values_path = tmp_path / f"alberta-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / f"alberta-filled-{language}.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "5009-R", "--edition", edition, "--language", language,
        "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert set(fill_result["written"]) == set(field_ids)
    assert fill_result["appearance_status"] == "unverified"

    populated = cli("read", "--pdf", output_pdf, "--database", database, *field_args)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(read_schema).validate(populated_result)
    assert populated_result["status"] == "complete_for_selected_fields"
    populated_fields = {field["field_id"]: field for field in populated_result["fields"]}
    for key, expected in values_by_key.items():
        result = populated_fields[fields_by_key[key]["field_id"]]
        assert result["value"] == expected
        assert result["value_status"] == "present"
        assert result["evidence"]
        assert len(result["evidence"][0]["bbox"]) == 4


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_t1_all_normalized_candidates_roundtrip_through_cli(tmp_path, language, suffix):
    """Exercise all normalized 5009-R fields, preserving calculated outputs."""
    manifest_path = ROOT / f"data/sources/t1-alberta/5009-r-fill-25{suffix}.manifest.json"
    pdf = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"alberta-all-candidates-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    described = cli(
        "describe", "--form", "5009-R", "--edition", edition,
        "--language", language, "--database", database,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 269
    assert all(field["binding_status"] in {
        "candidate", "candidate_acroform_only", "candidate_read_only_calculated",
    } for field in fields)
    assert all(field["description"] for field in fields)
    assert all(field["widgets"] for field in fields)
    field_keys = {
        field["printed_identifier"]: field
        for field in fields if field["identifier_kind"] == "field_key"
    }
    assert {
        "taxpayer_indian_act_exempt_income", "paid_preparer_name", "paid_preparer_telephone",
    } <= field_keys.keys()
    assert field_keys["taxpayer_indian_act_exempt_income"]["value_type"] == "boolean"
    assert field_keys["paid_preparer_name"]["value_type"] == "text"
    assert field_keys["paid_preparer_telephone"]["value_type"] == "text"
    widget_indexes = [widget["widget_index"] for field in fields for widget in field["widgets"]]
    assert len(widget_indexes) == len(set(widget_indexes)) == 280
    assert all(
        widget["canonical_x1"] > widget["canonical_x0"]
        for field in fields for widget in field["widgets"]
    )
    repeated_amounts = [
        field for field in fields
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] in {"27", "96", "125"}
        and field["value_type"] == "decimal"
    ]
    assert {
        (field["printed_identifier"], field["occurrence"])
        for field in repeated_amounts
    } == {(line, occurrence) for line in ("27", "96", "125") for occurrence in range(2)}
    main_return_amounts = [
        field for field in fields
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] in {"11700", "21300", "23600"}
        and field["value_type"] == "decimal"
    ]
    assert {
        (field["printed_identifier"], field["occurrence"])
        for field in main_return_amounts
    } == {
        (line, occurrence)
        for line, occurrences in (("11700", 2), ("21300", 2), ("23600", 3))
        for occurrence in range(occurrences)
    }
    federal_tax_table = [
        field for field in fields
        if field["identifier_kind"] == "line"
        and field["printed_identifier"] in {"70", "71", "72", "73", "74", "75", "76"}
    ]
    assert len(federal_tax_table) == 35
    assert {
        (field["printed_identifier"], field["occurrence"])
        for field in federal_tax_table
    } == {(line, occurrence) for line in map(str, range(70, 77)) for occurrence in range(5)}
    table_readonly = [
        field for field in federal_tax_table
        if field["binding_status"] == "candidate_read_only_calculated"
    ]
    assert len(table_readonly) == 15
    assert {
        (field["printed_identifier"], field["occurrence"])
        for field in table_readonly
    } == {(line, occurrence) for line in ("71", "73", "75") for occurrence in range(5)}
    readonly = [
        field for field in fields
        if field["binding_status"] == "candidate_read_only_calculated"
        or (field["identifier_kind"] == "line" and field["printed_identifier"] == "114")
    ]
    assert len(readonly) == 16
    readonly_rate = [
        field for field in readonly
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "114"
    ]
    assert len(readonly_rate) == 1
    readonly_ids = {field["field_id"] for field in readonly}
    marital_status = next(field for field in fields if field["printed_identifier"] == "marital_status")
    marital_options = sorted(marital_status["options"], key=lambda option: option["option_index"])
    assert [option["option_value"] for option in marital_options] == ["1", "2", "3", "4", "5", "6"]
    assert [option["option_label"] for option in marital_options] == (
        ["Married", "Living common-law", "Widowed", "Divorced", "Separated", "Single"]
        if language == "en"
        else ["Marié", "Conjoint de fait", "Veuf", "Divorcé", "Séparé", "Célibataire"]
    )
    correspondence = next(
        field for field in fields if field["printed_identifier"] == "correspondence_language"
    )
    correspondence_options = sorted(
        correspondence["options"], key=lambda option: option["option_index"]
    )
    assert [(option["option_value"], option["option_label"]) for option in correspondence_options] == [
        ("en", "English"), ("fr", "Français"),
    ]
    for key in (
        "canadian_citizenship", "authorize_elections_canada_sharing", "organ_donor_consent",
    ):
        choice = next(field for field in fields if field["printed_identifier"] == key)
        options = sorted(choice["options"], key=lambda option: option["option_index"])
        assert [(option["option_value"], option["option_label"]) for option in options] == [
            ("yes", "Yes" if language == "en" else "Oui"),
            ("no", "No" if language == "en" else "Non"),
        ]
    foreign_property = next(
        field for field in fields
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "26600"
        and field["value_type"] == "enum"
    )
    foreign_options = sorted(foreign_property["options"], key=lambda option: option["option_index"])
    assert [(option["option_value"], option["option_label"]) for option in foreign_options] == [
        ("yes", "Yes" if language == "en" else "Oui"),
        ("no", "No" if language == "en" else "Non"),
    ]
    preparer_fee = next(
        field for field in fields
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "49000"
    )
    fee_options = sorted(preparer_fee["options"], key=lambda option: option["option_index"])
    assert [(option["option_value"], option["option_label"]) for option in fee_options] == [
        ("yes", "Yes" if language == "en" else "Oui"),
        ("no", "No" if language == "en" else "Non"),
    ]
    writable = [field for field in fields if field["field_id"] not in readonly_ids]
    assert len(writable) == 253

    field_args = [arg for field in fields for arg in ("--field", field["field_id"])]
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database, *field_args)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_result)
    assert blank_result["status"] == "complete_for_selected_fields"
    blank_by_id = {field["field_id"]: field for field in blank_result["fields"]}
    assert set(blank_by_id) == {field["field_id"] for field in fields}
    assert blank_by_id[marital_status["field_id"]]["value_status"] == "blank"
    assert blank_by_id[correspondence["field_id"]]["value_status"] == "blank"

    def value_for(field):
        value_type = field["value_type"]
        if value_type == "decimal":
            return "123.45"
        if value_type == "percentage":
            return "12.34"
        if value_type == "text":
            text_values = {
                "spouse_first_name": "Taylor",
                "taxpayer_city": "Edmonton",
                "taxpayer_date_of_birth": "20010203",
                "taxpayer_date_of_death": "20250301",
                "taxpayer_email": "a@example.ca",
                "taxpayer_first_name": "Avery",
                "taxpayer_last_name": "Sample",
                "taxpayer_mailing_address": "10 Test Avenue",
                "taxpayer_po_box": "P.O. Box 1",
                "taxpayer_postal_code": "T5J1N3",
                "taxpayer_rural_route": "RR 1",
                "taxpayer_telephone": "780-555-0100",
                "13000": "Other income",
                "23200": "Other deduction",
                "25600": "Other deduction",
                "48900": "AB123",
            }
            return text_values.get(field["printed_identifier"], "Example")
        if value_type == "identifier":
            return "012345678"
        if value_type == "date":
            return "2025-03-01"
        if value_type == "month_day":
            return {
                "taxpayer_marital_status_change_date": "0615",
                "taxpayer_canada_residency_entry_date": "0102",
                "taxpayer_canada_residency_departure_date": "1201",
            }[field["printed_identifier"]]
        if value_type == "boolean":
            return True
        if value_type == "enum":
            if field["printed_identifier"] == "correspondence_language":
                return "en" if language == "en" else "fr"
            choices = [
                option["option_value"] for option in field["options"]
                if not option["is_placeholder"] and not option["is_separator"]
            ]
            assert choices, field["field_id"]
            return choices[0]
        raise AssertionError(f"unexpected 5009-R value type {value_type!r}")

    values = {field["field_id"]: value_for(field) for field in writable}
    assert values[preparer_fee["field_id"]] == "yes"
    values_path = tmp_path / f"alberta-all-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / f"alberta-all-filled-{language}.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "5009-R", "--edition", edition, "--language", language,
        "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert set(fill_result["written"]) == set(values)
    assert fill_result["readback"] == values

    populated = cli("read", "--pdf", output_pdf, "--database", database, *field_args)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(read_schema).validate(populated_result)
    populated_by_id = {field["field_id"]: field for field in populated_result["fields"]}
    assert all(populated_by_id[field_id]["value"] == value for field_id, value in values.items())
    for readonly_id in readonly_ids:
        assert populated_by_id[readonly_id]["value"] == blank_by_id[readonly_id]["value"]
        assert populated_by_id[readonly_id]["value_status"] == blank_by_id[readonly_id]["value_status"]

    fee_no_values = tmp_path / f"alberta-fee-no-values-{language}.json"
    fee_no_values.write_text(
        json.dumps({preparer_fee["field_id"]: "no"}), encoding="utf-8"
    )
    fee_no_output = tmp_path / f"alberta-fee-no-filled-{language}.pdf"
    fee_no_fill = cli(
        "fill", "--template", pdf, "--values", fee_no_values, "--output", fee_no_output,
        "--form", "5009-R", "--edition", edition, "--language", language,
        "--database", database,
    )
    assert fee_no_fill.returncode == 0, fee_no_fill.stderr
    assert json.loads(fee_no_fill.stdout)["readback"] == {preparer_fee["field_id"]: "no"}
    fee_no_read = cli(
        "read", "--pdf", fee_no_output, "--database", database,
        "--field", preparer_fee["field_id"],
    )
    assert fee_no_read.returncode == 0, fee_no_read.stderr
    fee_no_read_result = json.loads(fee_no_read.stdout)
    Draft202012Validator(read_schema).validate(fee_no_read_result)
    assert fee_no_read_result["fields"][0]["value"] == "no"

    readonly_values = tmp_path / f"alberta-readonly-{language}.json"
    readonly_values.write_text(
        json.dumps({field["field_id"]: "12.34" for field in readonly}), encoding="utf-8"
    )
    rejected_output = tmp_path / f"alberta-readonly-rejected-{language}.pdf"
    rejected = cli(
        "fill", "--template", pdf, "--values", readonly_values, "--output", rejected_output,
        "--form", "5009-R", "--edition", edition, "--language", language,
        "--database", database,
    )
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert "read-only" in rejected.stderr.casefold()
    assert not rejected_output.exists()
