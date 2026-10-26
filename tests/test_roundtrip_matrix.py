"""Bilingual read/fill/readback matrix for currently writable T1/T2 types."""

import json
import sqlite3
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]


def test_supported_value_types_roundtrip_for_t1_t2_english_and_french(tmp_path):
    documents = {
        ("T1", "en"): ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf",
        ("T1", "fr"): ROOT / "data/sources/t1-ontario/5006-r-fill-25f.pdf",
        ("T2", "en"): ROOT / "data/sources/t2/t2-fill-26e.pdf",
        ("T2", "fr"): ROOT / "data/sources/t2/t2-fill-26f.pdf",
        ("T4", "en"): ROOT / "data/sources/t4/t4-fill-25e.pdf",
        ("T4", "fr"): ROOT / "data/sources/t4/t4-fill-25f.pdf",
    }
    manifests = {
        key: json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        for key, pdf in documents.items()
    }
    database = tmp_path / "catalog.sqlite"
    for key, pdf in documents.items():
        ingest_pdf(pdf, manifests[key], database)

    contracts = {}
    for (family, language), manifest in manifests.items():
        contract = describe_form(
            database, manifest["form_id"], language, manifest["edition"],
        )
        contracts[(family, language)] = contract
        localization = contract["localization"]
        assert localization["language"] == language
        assert localization["title"]
        assert localization["purpose"]
        assert localization["landing_url"] == manifest["landing_url"]
        artifact = next(
            item for item in contract["artifacts"]
            if item["language"] == language and item["sha256"] == manifest["sha256"]
        )
        assert artifact["source_url"] == manifest["source_url"]
        assert artifact["sha256"] == manifest["sha256"]

    cases = [
        ("T1", "en", "decimal", "5006-R:5006-R-2025-Ontario:line:10130:0:decimal", "725.50"),
        ("T1", "fr", "decimal", "5006-R:5006-R-2025-Ontario:line:10130:0:decimal", "725.50"),
        (
            "T1", "en", "identifier",
            "5006-R:5006-R-2025-Ontario:field_key:taxpayer_tax_identifier:0:identifier",
            "012345678",
        ),
        (
            "T1", "fr", "identifier",
            "5006-R:5006-R-2025-Ontario:field_key:taxpayer_tax_identifier:0:identifier",
            "012345678",
        ),
        (
            "T1", "en", "identifier",
            "5006-R:5006-R-2025-Ontario:field_key:spouse_tax_identifier:0:identifier",
            "001234567",
        ),
        (
            "T1", "fr", "identifier",
            "5006-R:5006-R-2025-Ontario:field_key:spouse_tax_identifier:0:identifier",
            "001234567",
        ),
        (
            "T1", "en", "month_day",
            "5006-R:5006-R-2025-Ontario:field_key:taxpayer_marital_status_change_date:0:month_day",
            "1231",
        ),
        (
            "T1", "fr", "month_day",
            "5006-R:5006-R-2025-Ontario:field_key:taxpayer_marital_status_change_date:0:month_day",
            "1231",
        ),
        (
            "T1", "en", "enum",
            "5006-R:5006-R-2025-Ontario:field_key:province_of_residence_dec31:0:enum", "ON",
        ),
        (
            "T1", "fr", "enum",
            "5006-R:5006-R-2025-Ontario:field_key:province_of_residence_dec31:0:enum", "ON",
        ),
        ("T2", "en", "text", "T2:T2-2025-and-later-2026-05-04:line:011:0:text", "123 Example Street"),
        ("T2", "fr", "text", "T2:T2-2025-and-later-2026-05-04:line:011:0:text", "123 Rue Exemple"),
        ("T2", "en", "date", "T2:T2-2025-and-later-2026-05-04:line:060:0:date", "2025-01-01"),
        ("T2", "fr", "date", "T2:T2-2025-and-later-2026-05-04:line:060:0:date", "2025-01-01"),
        ("T2", "en", "boolean", "T2:T2-2025-and-later-2026-05-04:line:082:0:boolean", True),
        ("T2", "en", "boolean", "T2:T2-2025-and-later-2026-05-04:line:082:0:boolean", False),
        ("T2", "fr", "boolean", "T2:T2-2025-and-later-2026-05-04:line:082:0:boolean", True),
        ("T2", "fr", "boolean", "T2:T2-2025-and-later-2026-05-04:line:082:0:boolean", False),
        ("T4", "en", "decimal", "T4:T4-2025:box:14:0:decimal", "1234.56"),
        ("T4", "fr", "decimal", "T4:T4-2025:box:14:0:decimal", "1234.56"),
    ]
    report = {
        "contract_version": "1", "operation": "synthetic_roundtrip_matrix",
        "form_contracts": [], "cases": [],
    }
    for (family, language), contract in contracts.items():
        manifest = manifests[(family, language)]
        artifact = next(
            item for item in contract["artifacts"]
            if item["language"] == language and item["sha256"] == manifest["sha256"]
        )
        rules = contract["rules"]
        if family in {"T1", "T2"}:
            assert rules
            assert all(rule["language"] == language for rule in rules)
            assert all(rule["rule_text"] for rule in rules)
            assert all(rule["logic_status"] == "written_only" for rule in rules)
        report["form_contracts"].append({
            "form": family,
            "language": language,
            "title": contract["localization"]["title"],
            "purpose": contract["localization"]["purpose"],
            "landing_url": contract["localization"]["landing_url"],
            "pdf_source_url": artifact["source_url"],
            "pdf_sha256": artifact["sha256"],
            "rule_count": len(rules),
            "rule_languages": sorted({rule["language"] for rule in rules}),
            "rule_logic_statuses": sorted({rule["logic_status"] for rule in rules}),
        })
    for index, (family, language, value_type, field_id, value) in enumerate(cases):
        key = (family, language)
        manifest = manifests[key]
        artifact = next(
            item for item in contracts[key]["artifacts"]
            if item["language"] == language and item["sha256"] == manifest["sha256"]
        )
        fill_schema = artifact["fill_values_schema"]
        assert field_id in fill_schema["properties"]
        schema_validator = Draft202012Validator(
            fill_schema, format_checker=FormatChecker(),
        )
        schema_validator.validate({field_id: value})
        if value_type == "month_day":
            assert schema_validator.is_valid({field_id: "0229"})
        invalid_values = {
            "text": 123,
            "decimal": "not-money",
            "date": "2025-02-30",
            "boolean": "maybe",
            "enum": "not-a-listed-option",
            "identifier": 123456789,
            "month_day": "0230",
        }
        assert not schema_validator.is_valid({field_id: invalid_values[value_type]})
        assert not schema_validator.is_valid({"unknown-agent-field": "value"})
        if value_type == "date":
            assert not schema_validator.is_valid({field_id: "20250101"})
            if language == "en":
                invalid_output = tmp_path / "invalid-compact-date.pdf"
                with pytest.raises(ValueError, match="ISO date"):
                    fill_form(
                        documents[key], {field_id: "20250101"}, invalid_output, database,
                        manifest["form_id"], manifest["edition"], language,
                    )
                assert not invalid_output.exists()
        if value_type in {"boolean", "month_day"}:
            blank = read_form(
                documents[key], database, manifest["form_id"], manifest["edition"], language,
                [field_id],
            )
            assert blank["fields"][0]["value"] is None
            assert blank["fields"][0]["value_status"] == "blank"
        output = tmp_path / f"roundtrip-{index}.pdf"
        filled = fill_form(
            documents[key], {field_id: value}, output, database,
            manifest["form_id"], manifest["edition"], language,
        )
        readback = read_form(
            output, database, manifest["form_id"], manifest["edition"], language, [field_id],
        )
        observed = readback["fields"][0]
        assert filled["readback"][field_id] == value
        assert observed["value"] == value
        assert observed["value_status"] == "present"
        assert observed["value_type"] == value_type
        assert observed["printed_identifier"]
        assert observed["identifier_kind"] in {"line", "box", "field_key"}
        assert observed["language"] == language
        assert observed["description"]
        assert observed["evidence"]
        assert all(len(item["bbox"]) == 4 and item["coordinate_space"]
                   for item in observed["evidence"])
        report["cases"].append({
            "form": family,
            "language": language,
            "field_id": field_id,
            "identifier_kind": observed["identifier_kind"],
            "printed_identifier": observed["printed_identifier"],
            "value_type": value_type,
            "description": observed["description"],
            "evidence": observed["evidence"],
            "status": "readback_match",
            "appearance_status": filled["appearance_status"],
        })

    report_path = tmp_path / "roundtrip-matrix-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    persisted = json.loads(report_path.read_text(encoding="utf-8"))
    assert len(persisted["cases"]) == len(cases)
    assert len(persisted["form_contracts"]) == len(documents)
    assert all(contract["title"] and contract["purpose"] and contract["landing_url"]
               for contract in persisted["form_contracts"])
    assert all(contract["pdf_source_url"] and len(contract["pdf_sha256"]) == 64
               for contract in persisted["form_contracts"])
    assert all(contract["rule_count"] > 0 for contract in persisted["form_contracts"]
               if contract["form"] in {"T1", "T2"})
    assert {case["value_type"] for case in persisted["cases"]} == {
        "text", "decimal", "date", "enum", "boolean", "identifier", "month_day",
    }
    assert {case["language"] for case in persisted["cases"]} == {"en", "fr"}
    assert all(case["appearance_status"] == "unverified" for case in persisted["cases"])

    # French line 10130 has no XFA dataset binding. Its exact native AcroForm
    # path is still a supported candidate-level read/fill route, and must stay
    # explicitly distinguished from a dataset-backed binding.
    with sqlite3.connect(database) as db:
        french_decimal = db.execute(
            "SELECT b.binding_status,b.dataset_match_status,b.pdf_match_status,"
            "b.pdf_field_name_candidate FROM field_bindings b JOIN artifacts a USING(sha256) "
            "JOIN semantic_fields f USING(field_id) WHERE f.form_id='5006-R' "
            "AND f.printed_identifier='10130' AND a.language='fr'",
        ).fetchall()
    assert french_decimal == [(
        "candidate_acroform_only", "explicit_no_bind", "unique_name_candidate",
        "form1[0].Page3[0].Step2[0].Line10130[0].Line_10130_Amount[0]",
    )]
