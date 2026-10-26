"""Catalog-backed choice fill uses explicit XFA saved values, not display labels."""

import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
PDF = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
MANIFEST_PATH = PDF.with_suffix(".manifest.json")
FIELD_ID = "5006-R:5006-R-2025-Ontario:field_key:province_of_residence_dec31:0:enum"
PDF_FIELD = "form1[0].Page1[0].Residence_Info[0].Prov_DropDown-Residence[0]"


@pytest.fixture
def t1_catalog(tmp_path):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(PDF, manifest, database)
    return manifest, database


def test_t1_dropdown_fills_saved_code_and_reads_it_back(t1_catalog, tmp_path):
    manifest, database = t1_catalog
    contract = describe_form(database, "5006-R", "en", manifest["edition"])
    province = next(
        field for field in contract["artifacts"][0]["fields"]
        if field["template_path"] == "form1.Page1.Residence_Info.Prov_DropDown-Residence"
    )
    ontario = next(option for option in province["options"] if option["option_label"] == "Ontario")
    assert ontario["option_value"] == "ON"

    output = tmp_path / "t1-ontario.pdf"
    fill = fill_form(PDF, {FIELD_ID: "ON"}, output, database, "5006-R", manifest["edition"], "en")
    assert fill["readback"][FIELD_ID] == "ON"
    read = read_form(output, database, "5006-R", manifest["edition"], "en", [FIELD_ID])
    assert read["fields"][0]["value_type"] == "enum"
    assert read["fields"][0]["value"] == "ON"
    pdf_field = (PdfReader(output).get_fields() or {})[PDF_FIELD]
    assert str(pdf_field["/FT"]) == "/Ch"
    assert str(pdf_field["/V"]) == "ON"


def test_t1_dropdown_rejects_display_label_when_saved_value_is_different(t1_catalog, tmp_path):
    manifest, database = t1_catalog
    output = tmp_path / "invalid-t1.pdf"
    with pytest.raises(ValueError, match="verified choice values"):
        fill_form(
            PDF,
            {FIELD_ID: "Ontario"},
            output,
            database,
            "5006-R",
            manifest["edition"],
            "en",
        )
    assert not output.exists()
