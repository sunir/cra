"""Reviewed bilingual semantic I/O for the fillable T5007 primary slip."""

import json
import sqlite3
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "T5007-2026"
FORM_ID = "T5007"
VALUES_BY_KEY = {
    "box:10": "1234.56",
    "box:11": "0.00",
    "box:12": "012345678",
    "box:13": "R",
    "field_key:recipient_first_name": "Avery",
    "field_key:recipient_initials": "Q",
    "field_key:recipient_last_name": "Example",
    "field_key:recipient_address": "123 Example Rd, Ottawa ON",
    "field_key:payer_name_address": "Example Agency, Ottawa ON",
    "field_key:tax_year": "2025",
}


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t5007_reviewed_fields_catalog_roundtrip(tmp_path, monkeypatch, language, suffix):
    """Read, fill and read back all ten reviewed fields without an LLM."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    pdf = ROOT / f"data/sources/t5007/t5007-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    evidence = manifest["mapping_review_evidence"]
    assert evidence["status"] == "reviewed"
    assert evidence["source_sha256"] == manifest["sha256"]
    assert evidence["approved_mapping_count"] == len(VALUES_BY_KEY)
    assert len(manifest["xfa_field_mappings"]) == len(VALUES_BY_KEY)

    database = tmp_path / f"{language}.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, FORM_ID, language, EDITION)
    fields = {field["field_id"]: field for field in contract["semantic_fields"]}
    # The field-key identity includes the semantic key; box identity includes its number.
    expected_ids = set()
    for key in VALUES_BY_KEY:
        kind, identity = key.split(":", 1)
        value_type = "decimal" if key in {"box:10", "box:11"} else (
            "identifier" if key == "box:12" else "text" if key != "field_key:tax_year" else "year"
        )
        expected_ids.add(f"{FORM_ID}:{EDITION}:{kind}:{identity}:0:{value_type}")
    assert expected_ids == set(fields)
    assert len(fields) == 10

    mappings_by_id = {}
    for mapping in manifest["xfa_field_mappings"]:
        kind = mapping["identifier_kind"]
        identity = mapping.get("printed_identifier", mapping.get("semantic_key"))
        field_id = (
            f"{FORM_ID}:{EDITION}:{kind}:{identity}:{mapping.get('occurrence', 0)}:"
            f"{mapping['value_type']}"
        )
        mappings_by_id[field_id] = mapping
    assert set(mappings_by_id) == expected_ids

    values = {field_id: VALUES_BY_KEY[":".join(field_id.split(":")[2:4])]
              for field_id in expected_ids}
    for field_id, field in fields.items():
        mapping = mappings_by_id[field_id]
        assert field["description"] == mapping["description"]
        assert field["value_type"] == mapping["value_type"]
        assert field["binding_status"] == "candidate"
        assert field["source_template_path"] == mapping["template_path"]
        assert field["dataset_path_candidate"] == mapping["dataset_path"]
        assert field["identifier_kind"] in {"box", "field_key"}
        assert len(field["widgets"]) == 1
        widget = field["widgets"][0]
        assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = read_form(pdf, database, FORM_ID, EDITION, language, sorted(values))
    Draft202012Validator(read_schema).validate(blank)
    assert {field["field_id"]: field["value_status"] for field in blank["fields"]} == {
        field_id: "blank" for field_id in values
    }
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    output = tmp_path / f"{language}-filled.pdf"
    result = fill_form(pdf, values, output, database, FORM_ID, EDITION, language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    populated = read_form(output, database, FORM_ID, EDITION, language, sorted(values))
    Draft202012Validator(read_schema).validate(populated)
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values
    assert all(field["value_status"] == "present" and field["evidence"][0]["bbox"]
               for field in populated["fields"])
    assert populated["tax_validation_status"] == "not_implemented"

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(
    ("evidence_key", "invalid_value"),
    [("dataset_path", "form1.NotTheReviewedDataset"), ("bind_match", "somatic")],
)
def test_t5007_reviewed_global_binding_rejects_manifest_drift(
    tmp_path, evidence_key, invalid_value,
):
    """A wrong dataset path or bind kind must not become a reviewed mapping."""
    pdf = ROOT / "data/sources/t5007/t5007-fill-26e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["xfa_field_mappings"][0][evidence_key] = invalid_value
    database = tmp_path / f"drift-{evidence_key}.sqlite"
    ingest_pdf(pdf, manifest, database)

    reviewed_ids = []
    for mapping in manifest["xfa_field_mappings"]:
        identity = mapping.get("printed_identifier", mapping.get("semantic_key"))
        reviewed_ids.append(
            f"{FORM_ID}:{EDITION}:{mapping['identifier_kind']}:{identity}:"
            f"{mapping.get('occurrence', 0)}:{mapping['value_type']}"
        )
    with sqlite3.connect(database) as db:
        placeholders = ",".join("?" for _ in reviewed_ids)
        count = db.execute(
            f"SELECT COUNT(*) FROM semantic_fields WHERE method_version="
            f"'manifest-xfa-field-mappings-v2' AND field_id IN ({placeholders})",
            reviewed_ids,
        ).fetchone()[0]
        assert count == 0
