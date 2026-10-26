"""Bilingual full mapped-slice read/fill for T2 Schedule 16."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
FORM_ID = "T2SCH16"
EDITION = "T2SCH16-CRA-t2sch16-fill-26"


def _values(fields: list[dict]) -> dict[str, str | bool]:
    values: dict[str, str | bool] = {}
    decimal_index = 0
    for field in fields:
        if field.get("access") == "readOnly":
            continue
        if field["value_type"] == "decimal":
            decimal_index += 1
            values[field["field_id"]] = "0.00" if decimal_index % 2 == 0 else "1234.56"
        elif field["value_type"] == "percentage":
            values[field["field_id"]] = "45.67"
        elif field["value_type"] == "boolean":
            # Exercise both stored yes/no states in the same full-slice write.
            values[field["field_id"]] = field["printed_identifier"] == "150"
        elif field["value_type"] == "text":
            values[field["field_id"]] = "Example Cooperative"
        elif field["value_type"] == "identifier":
            values[field["field_id"]] = "123456789RC0001"
        elif field["value_type"] == "date":
            values[field["field_id"]] = "2025-12-31"
        else:
            raise AssertionError(f"unexpected Schedule 16 value type: {field['value_type']!r}")
    assert decimal_index == 61
    return values


def test_schedule16_reviewed_manifests_share_bilingual_field_identities():
    identities = {}
    for language in ("en", "fr"):
        manifest_path = (
            ROOT / f"data/sources/t2-indexed/{FORM_ID}/{language}/"
            f"{EDITION}.manifest.json"
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        identities[language] = {
            (
                mapping["identifier_kind"],
                mapping.get("semantic_key") or mapping.get("printed_identifier"),
                mapping.get("occurrence", 0),
                mapping["value_type"],
            )
            for mapping in manifest["xfa_field_mappings"]
        }
    assert len(identities["en"]) == len(identities["fr"]) == 70
    assert identities["en"] == identities["fr"]


def test_schedule16_read_only_mapping_rejects_access_drift(tmp_path):
    language = "en"
    source_dir = ROOT / f"data/sources/t2-indexed/{FORM_ID}/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    readonly = next(mapping for mapping in manifest["xfa_field_mappings"]
                    if mapping.get("read_only"))
    readonly["read_only"] = False
    database = tmp_path / f"{language}-drift.sqlite"
    with pytest.raises(ValueError, match="out-of-scope unresolved XFA fields"):
        ingest_pdf(manifest_path.with_suffix("").with_suffix(".pdf"), manifest, database)


@pytest.mark.parametrize("language", ("en", "fr"))
def test_schedule16_all_mapped_fields_read_fill_readback(tmp_path, monkeypatch, language):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source_dir = ROOT / f"data/sources/t2-indexed/{FORM_ID}/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["mapping_review_evidence"]["status"] == "reviewed"
    assert manifest["mapping_review_evidence"]["source_sha256"] == manifest["sha256"]
    assert manifest["mapping_review_evidence"]["approved_mapping_count"] == 70
    reviewed = {
        (mapping["semantic_key"] if mapping["identifier_kind"] == "field_key"
         else mapping["printed_identifier"], mapping.get("occurrence", 0), mapping["value_type"]): mapping
        for mapping in manifest["xfa_field_mappings"]
    }
    assert len(reviewed) == 70
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    database = tmp_path / f"{language}.sqlite"

    ingest = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(manifest_path),
         "--pdf", str(pdf), "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ingest.returncode == 0, ingest.stderr
    ingested = json.loads(ingest.stdout)
    assert ingested["read_ready"] is True
    assert ingested["fill_ready"] is True
    contract = describe_form(database, FORM_ID, language, EDITION)
    fields = contract["semantic_fields"]
    assert len(fields) == 70
    assert {kind: sum(field["value_type"] == kind for field in fields)
            for kind in ("decimal", "percentage", "boolean", "text", "identifier", "date")} == {
                "decimal": 61, "percentage": 4, "boolean": 2,
                "text": 1, "identifier": 1, "date": 1,
            }
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 72
    assert contract["artifacts"][0]["coverage"]["counts"]["unmapped_widgets"] == 3
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert contract["artifacts"][0]["coverage"]["counts"]["unresolved_xfa_fields"] == 7
    for (identity, occurrence, value_type), mapping in reviewed.items():
        field_id = (
            f"{FORM_ID}:{EDITION}:{mapping['identifier_kind']}:{identity}:{occurrence}:{value_type}"
        )
        field = next(field for field in fields if field["field_id"] == field_id)
        assert field["method_version"] == "manifest-xfa-field-mappings-v2"
        assert field["source_template_path"] == mapping["template_path"]
        assert field["description"] == mapping["description"]
        if mapping.get("read_only"):
            assert field["access"] == "readOnly"
            assert field["binding_status"] == "candidate_read_only_calculated"

    values = _values(fields)
    for field in fields:
        assert field["description"]
        assert field["binding_status"] in {"candidate", "candidate_read_only_calculated"}
        assert len(field["widgets"]) == (2 if field["value_type"] == "boolean" else 1)
        for widget in field["widgets"]:
            assert widget["x1"] > widget["x0"]
            assert widget["y1"] > widget["y0"]

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    field_ids = [field["field_id"] for field in fields]
    blank = read_form(pdf, database, FORM_ID, EDITION, language, field_ids)
    Draft202012Validator(read_schema).validate(blank)
    assert len(blank["fields"]) == 70
    assert all(field["value_status"] == "blank" for field in blank["fields"]
               if field["access"] != "readOnly")
    readonly_id = f"{FORM_ID}:{EDITION}:amount_code:1E:1:percentage"
    readonly_blank = next(field for field in blank["fields"] if field["field_id"] == readonly_id)
    assert readonly_blank["access"] == "readOnly"
    assert readonly_blank["value"] == "100"
    assert readonly_blank["value_status"] == "present"
    assert all(field["evidence"] for field in blank["fields"])

    output = tmp_path / f"{language}-filled.pdf"
    fill = fill_form(pdf, values, output, database, FORM_ID, EDITION, language)
    assert fill["status"] == "written_with_readback"
    assert fill["readback"] == values
    populated = read_form(output, database, FORM_ID, EDITION, language, field_ids)
    Draft202012Validator(read_schema).validate(populated)
    populated_values = {field["field_id"]: field["value"] for field in populated["fields"]}
    assert {field_id: populated_values[field_id] for field_id in values} == values
    assert populated_values[readonly_id] == "100"
    assert all(field["value_status"] == "present" and field["evidence"]
               for field in populated["fields"])
    assert populated["tax_validation_status"] == "not_implemented"

    with pytest.raises(ValueError, match="read-only"):
        fill_form(pdf, {readonly_id: "12.34"}, tmp_path / f"{language}-readonly.pdf",
                  database, FORM_ID, EDITION, language)

    cli_values = ROOT / f"specs/examples/t2sch16-catalog-fill.{language}.json"
    cli_expected = json.loads(cli_values.read_text(encoding="utf-8"))
    cli_output = tmp_path / f"{language}-cli-filled.pdf"
    cli_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(cli_values), "--output", str(cli_output),
         "--form", FORM_ID, "--edition", EDITION, "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert cli_fill.returncode == 0, cli_fill.stderr
    assert json.loads(cli_fill.stdout)["readback"] == cli_expected
    cli_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(cli_output),
         "--database", str(database),
         *(arg for field_id in [*cli_expected, readonly_id]
           for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert cli_read.returncode == 0, cli_read.stderr
    cli_read_fields = {field["field_id"]: field["value"]
                       for field in json.loads(cli_read.stdout)["fields"]}
    assert {field_id: cli_read_fields[field_id] for field_id in cli_expected} == cli_expected
    assert cli_read_fields[readonly_id] == "100"

    cli_readonly_values = tmp_path / f"{language}-cli-readonly-values.json"
    cli_readonly_values.write_text(json.dumps({readonly_id: "12.34"}), encoding="utf-8")
    cli_rejected_output = tmp_path / f"{language}-cli-readonly-rejected.pdf"
    cli_rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(cli_readonly_values), "--output", str(cli_rejected_output),
         "--form", FORM_ID, "--edition", EDITION, "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert cli_rejected.returncode == 2
    assert json.loads(cli_rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not cli_rejected_output.exists()

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
