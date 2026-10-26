"""The reviewed Schedule 49 line 495 mapping is usable without broad promotion."""

import json
import sqlite3
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "T2SCH49-CRA-t2sch49-fill-26"
FORM_ID = "T2SCH49"
FIELD_ID = f"{FORM_ID}:{EDITION}:line:495:0:decimal"
AMENDED_FIELD_ID = f"{FORM_ID}:{EDITION}:line:075:0:enum"


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule49_reviewed_line495_catalog_roundtrip(tmp_path, language):
    pdf = ROOT / f"data/sources/t2-indexed/{FORM_ID}/{language}/{EDITION}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    mapping = next(item for item in manifest["xfa_field_mappings"]
                   if item["printed_identifier"] == "495")
    assert mapping["binding_mode"] == "acroform_only"
    assert manifest["mapping_review_evidence"]["status"] == "reviewed"
    assert manifest["mapping_review_evidence"]["source_sha256"] == manifest["sha256"]

    database = tmp_path / f"{language}.sqlite"
    result = ingest_pdf(pdf, manifest, database)
    assert result["sha256"] == manifest["sha256"]
    contract = describe_form(database, FORM_ID, language, EDITION)
    field = next(item for item in contract["semantic_fields"] if item["field_id"] == FIELD_ID)
    assert field["printed_identifier"] == "495"
    assert field["value_type"] == "decimal"
    assert field["description"] == ("Ligne 495. Montant A." if language == "fr" else "Line 495. Amount A.")
    assert field["dataset_match_status"] == "explicit_no_bind"
    assert field["binding_status"] == "candidate_acroform_only"
    assert len(field["widgets"]) == 1

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = read_form(pdf, database, FORM_ID, EDITION, language, [FIELD_ID])
    Draft202012Validator(read_schema).validate(blank)
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["coverage"]["read_capability_status"] == "supported"

    output = tmp_path / f"{language}-filled.pdf"
    filled = fill_form(pdf, {FIELD_ID: "234.56"}, output, database, FORM_ID, EDITION, language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == {FIELD_ID: "234.56"}
    populated = read_form(output, database, FORM_ID, EDITION, language, [FIELD_ID])
    Draft202012Validator(read_schema).validate(populated)
    assert populated["fields"][0]["value"] == "234.56"
    assert populated["fields"][0]["method"] == "acroform_only"
    assert populated["fields"][0]["evidence"][0]["bbox"]
    assert populated["tax_validation_status"] == "not_implemented"

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule49_amended_agreement_radio_roundtrip(tmp_path, language):
    """The reviewed line 075 enum reads and writes its shared native radio field."""
    pdf = ROOT / f"data/sources/t2-indexed/{FORM_ID}/{language}/{EDITION}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    mapping = manifest["xfa_repeated_checkbox_group_mappings"][0]
    assert mapping["printed_identifier"] == "075"
    assert mapping["native_choice_mode"] == "acroform_radio_group"
    assert manifest["mapping_review_evidence"]["approved_repeated_checkbox_group_count"] == 1

    database = tmp_path / f"{language}-radio.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, FORM_ID, language, EDITION)
    field = next(item for item in contract["semantic_fields"] if item["field_id"] == AMENDED_FIELD_ID)
    assert field["value_type"] == "enum"
    assert field["pdf_field_name_candidate"] == mapping["options"][0]["pdf_field_path"]
    expected_labels = ["Yes", "No"] if language == "en" else ["Oui", "Non"]
    assert [option["option_label"] for option in field["options"]] == expected_labels
    assert [widget["widget_index"] for widget in field["widgets"]] == [3, 4]
    assert all(widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
               for widget in field["widgets"])

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = read_form(pdf, database, FORM_ID, EDITION, language, [AMENDED_FIELD_ID])
    Draft202012Validator(read_schema).validate(blank)
    assert blank["fields"][0]["value_status"] == "blank"

    for choice in ("1", "2"):
        output = tmp_path / f"{language}-radio-{choice}.pdf"
        filled = fill_form(pdf, {AMENDED_FIELD_ID: choice}, output, database,
                           FORM_ID, EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == {AMENDED_FIELD_ID: choice}
        populated = read_form(output, database, FORM_ID, EDITION, language, [AMENDED_FIELD_ID])
        Draft202012Validator(read_schema).validate(populated)
        assert populated["fields"][0]["value"] == choice
        assert populated["fields"][0]["value_status"] == "present"
        assert len(populated["fields"][0]["evidence"]) == 2

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule49_all_mapped_fields_roundtrip(tmp_path, language):
    """Exercise the complete explicitly scoped Schedule 49 input/output slice."""
    pdf = ROOT / f"data/sources/t2-indexed/{FORM_ID}/{language}/{EDITION}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{language}-complete.sqlite"
    ingest_pdf(pdf, manifest, database)

    contract = describe_form(database, FORM_ID, language, EDITION)
    fields = contract["semantic_fields"]
    writable = [field for field in fields if field["binding_status"] != "candidate_read_only_instruction"]
    assert len(fields) == 25
    assert len(writable) == 24

    values = {}
    for field in writable:
        line = field["printed_identifier"]
        occurrence = field["occurrence"]
        if line == "075":
            value = "1"
        elif line == "050":
            value = "2025"
        elif line == "100":
            value = f"Associated Corp {occurrence + 1}"
        elif line == "200":
            value = f"12345678{occurrence}RC0001"
        elif line == "300":
            value = "1"
        elif line == "400":
            value = f"{100 + occurrence}.25"
        elif line == "410":
            value = "501.25"
        elif line == "495":
            value = "234.56"
        else:
            raise AssertionError(f"unhandled Schedule 49 field {field['field_id']}")
        values[field["field_id"]] = value

    field_ids = [field["field_id"] for field in fields]
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = read_form(pdf, database, FORM_ID, EDITION, language, field_ids)
    Draft202012Validator(read_schema).validate(blank)
    assert blank["coverage"]["semantic_field_count"] == 25
    assert blank["coverage"]["read_capability_status"] == "supported"
    assert blank["coverage"]["fill_capability_status"] == "supported"
    assert all(item["value_status"] == "blank" for item in blank["fields"]
               if item["field_id"] in values)

    output = tmp_path / f"{language}-all-fields.pdf"
    result = fill_form(pdf, values, output, database, FORM_ID, EDITION, language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    populated = read_form(output, database, FORM_ID, EDITION, language, field_ids)
    Draft202012Validator(read_schema).validate(populated)
    assert populated["coverage"]["read_capability_status"] == "supported"
    assert {item["field_id"]: item["value"] for item in populated["fields"]
            if item["field_id"] in values} == values
    assert all(field["widgets"] and all(
        widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        for widget in field["widgets"]
    ) for field in fields)

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
