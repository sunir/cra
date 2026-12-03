"""Model-free intake and a hash-pinned field roundtrip for the CRA T3-RCA."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.generic_intake import describe_intake
from cra_forms.schema_validation import validate_contract


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("language", ("en", "fr"))
def test_pdf_only_t3rca_line_6021_reads_fills_and_reads_back(tmp_path: Path, language: str) -> None:
    pdf = ROOT / f"data/sources/t1-inputs/t3rca/{language}/t3-rca-fill-25{language[0]}.pdf"
    original_sha256 = hashlib.sha256(pdf.read_bytes()).hexdigest()
    database = tmp_path / f"t3rca-{language}.sqlite"

    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    assert intake_result["detected_form_id"] == "T3-RCA"
    assert intake_result["detected_language"] == language
    assert intake_result["source_form_id"] is None
    assert intake_result["intake_status"] == "review_required"

    digest = intake_result["sha256"]
    document = describe_intake(database, sha256=digest)["documents"][0]
    all_fields = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_fields_result = json.loads(all_fields.stdout)
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(runtime_schema, all_fields_result)
    expected_status_counts = {
        "en": {"blank": 199, "present": 15, "unsupported": 40},
        "fr": {"blank": 199, "present": 14, "unsupported": 41},
    }
    all_fields_by_id = {
        field["candidate_id"]: field for field in all_fields_result["fields"]
    }
    assert all_fields_result["status"] == "partial"
    assert set(all_fields_by_id) == {
        field["candidate_id"] for field in document["field_candidates"]
    }
    assert len(all_fields_by_id) == 254
    assert Counter(
        field["value_status"] for field in all_fields_result["fields"]
    ) == expected_status_counts[language]
    assert len(all_fields_result["issues"]) == expected_status_counts[language]["unsupported"]
    candidate = next(
        item for item in document["field_candidates"]
        if item["printed_identifier"] == "6021"
        and item["value_type_candidate"] == "decimal"
        and item["pdf_binding_status"] == "unique_widget_path_candidate"
    )
    assert candidate["dataset_status"] == "explicit_no_bind"
    assert candidate["review_status"] == "review_required"
    assert candidate["localization"]["language"] == language
    assert candidate["localization"]["description_candidate"]
    assert candidate["widget_candidates"][0]["display_bbox"]
    candidate_id = candidate["candidate_id"]
    year_candidate = next(
        item for item in document["field_candidates"]
        if item["value_type_candidate"] == "year"
        and item["localization"]["description_candidate"].startswith(
            ("Retirement compensation arrangement trust", "Année d'imposition")
        )
    )
    assert year_candidate["value_type_method"] == "xfa_four_digit_tax_year_label_v1"

    Draft202012Validator.check_schema(runtime_schema)

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", candidate_id],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    blank_field = blank_result["fields"][0]
    assert blank_field["candidate_id"] == candidate_id
    assert blank_field["printed_identifier_candidate"] == "6021"
    assert blank_field["value_type_candidate"] == "decimal"
    assert blank_field["value_status"] == "blank"
    assert blank_field["evidence"][0]["bbox"]

    value = "1234.56"
    request = tmp_path / f"t3rca-fill-{language}.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {candidate_id: value},
    }), encoding="utf-8")
    output = tmp_path / f"t3rca-filled-{language}.pdf"
    fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(fill.stdout)
    validate_contract(runtime_schema, fill_result)
    assert fill_result["status"] == "complete"
    assert fill_result["written"][0]["candidate_id"] == candidate_id
    assert fill_result["written"][0]["readback_value"] == value
    assert fill_result["written"][0]["evidence"][0]["bbox"] == blank_field["evidence"][0]["bbox"]
    assert fill_result["written"][0]["mapping_review_status"] == "review_required"

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         "--field", candidate_id],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    readback_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, readback_result)
    assert readback_result["fields"][0]["value"] == value
    assert readback_result["fields"][0]["evidence"][0]["bbox"] == blank_field["evidence"][0]["bbox"]

    year_blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", year_candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    year_blank_result = json.loads(year_blank.stdout)
    validate_contract(runtime_schema, year_blank_result)
    assert year_blank_result["fields"][0]["value_type_candidate"] == "year"
    assert year_blank_result["fields"][0]["value_status"] == "blank"
    year_request = tmp_path / f"t3rca-year-fill-{language}.json"
    year_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {year_candidate["candidate_id"]: "2025"},
    }), encoding="utf-8")
    year_output = tmp_path / f"t3rca-year-filled-{language}.pdf"
    year_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(year_request),
         "--output", str(year_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    year_fill_result = json.loads(year_fill.stdout)
    validate_contract(runtime_schema, year_fill_result)
    assert year_fill_result["written"][0]["readback_value"] == "2025"
    year_readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(year_output),
         "--database", str(database), "--template-sha256", digest,
         "--field", year_candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    year_readback_result = json.loads(year_readback.stdout)
    validate_contract(runtime_schema, year_readback_result)
    assert year_readback_result["fields"][0]["value"] == "2025"
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == original_sha256
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t3rca_intake_attaches_official_source_identity(tmp_path: Path, language: str) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t3rca/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    database = tmp_path / f"t3rca-source-{language}.sqlite"
    intake = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
            "--database", str(database), "--source-url", localized["pdf_url"],
            "--form-id", source["form_id"],
            "--title", localized["title"], "--landing-url", localized["landing_url"],
            "--language", language, "--landing-sha256", localized["landing_sha256"],
        ],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(intake.stdout)
    assert result["source_form_id"] == "T3-RCA"
    assert result["source_language"] == language
    report = describe_intake(database, sha256=result["sha256"])
    document = report["documents"][0]
    assert document["identity"]["source_form_id"] == "T3-RCA"
    assert document["identity"]["source_title"] == localized["title"]
    assert document["identity"]["source_language"] == language
    assert document["identity"]["landing_url"] == localized["landing_url"]
    assert document["sources"] == [{
        "source_url": localized["pdf_url"],
        "source_form_id": "T3-RCA",
        "source_title": localized["title"],
        "landing_url": localized["landing_url"],
        "landing_sha256": localized["landing_sha256"],
        "language": language,
        "discovery_method": "cra_index",
    }]
