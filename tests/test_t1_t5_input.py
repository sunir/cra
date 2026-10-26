"""Bilingual T5 input slips roundtrip through the catalog-backed PDF adapter."""

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data/sources/t5"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t5_editable_slip_fields_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"t5-{language}.sqlite"
    pdf = SOURCE / f"t5-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]

    result = ingest_pdf(pdf, manifest, database)
    assert result["page_count"] == 2
    assert result["xfa_field_count"] == 72

    contract = describe_form(database, "T5", language, "T5-2025")
    coverage = contract["artifacts"][0]["coverage"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert coverage["counts"]["normalized_widgets"] == 23
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unmapped_widgets"] == 49
    assert len(coverage["accounted_xfa_aliases"]) == 46
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "box"
    }
    assert set(fields) == {"10", "11", "12", "13", "18", "21", "22", "23", "24", "25", "26", "27", "28", "29"}
    identity_fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field"
    ]
    other_information = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "other_information_slot"
    ]
    assert {field["printed_identifier"] for field in identity_fields} == {
        "payer_name_address", "recipient_name_address", "tax_year",
    }
    assert len(other_information) == 6
    assert {field["value_type"] for field in other_information} == {"identifier", "decimal"}
    assert len(contract["semantic_fields"]) == 23
    blank_read = read_form(pdf, database, "T5", "T5-2025", language)
    assert blank_read["status"] == "complete_for_selected_fields"
    assert blank_read["issues"] == []
    assert len(blank_read["fields"]) == 23
    assert {field["field_id"] for field in blank_read["fields"]} == {
        field["field_id"] for field in contract["semantic_fields"]
    }
    assert {item["field_id"] for item in blank_read["excluded_controls"]} == {
        f"form1.Page1.ClearData_{'EN' if language == 'en' else 'FR'}",
        f"form1.Page2.ClearData_{'EN' if language == 'en' else 'FR'}",
        f"form1.Page2.Guide_{'EN' if language == 'en' else 'FR'}",
    }
    for field in contract["semantic_fields"]:
        assert field["description"]
        assert field["binding_status"] == "candidate"
        assert field["widgets"]
        assert all(widget["canonical_x1"] > widget["canonical_x0"] for widget in field["widgets"])
    assert fields["13"]["value_type"] == "decimal"
    assert fields["13"]["description"]
    assert fields["13"]["widgets"]
    assert fields["13"]["widgets"][0]["canonical_x0"] < fields["13"]["widgets"][0]["canonical_x1"]
    assert fields["13"]["widgets"][0]["canonical_coordinate_space"] == "crop_relative_top_left_display_points"

    values = {}
    for index, field in enumerate(contract["semantic_fields"], start=1):
        if field["value_type"] == "decimal":
            value = f"{index}.00"
        elif field["identifier_kind"] == "other_information_slot":
            value = "001"
        elif field["printed_identifier"] == "tax_year":
            value = "2025"
        elif field["printed_identifier"] == "payer_name_address":
            value = "P"
        elif field["printed_identifier"] == "recipient_name_address":
            value = "R"
        else:
            value = "A"
        values[field["field_id"]] = value
    output = tmp_path / f"filled-t5-{language}.pdf"
    fill_form(pdf, values, output, database, "T5", "T5-2025", language)

    readback = read_form(output, database, "T5", "T5-2025", language)
    assert readback["status"] == "complete_for_selected_fields"
    assert readback["issues"] == []
    assert len(readback["fields"]) == 23
    observed = {
        field["field_id"]: field["value"]
        for field in readback["fields"]
        if field["field_id"] in values
    }
    assert observed == values
    assert readback["document"]["form_id"] == "T5"
    output_fields = PdfReader(output).get_fields()
    with sqlite3.connect(database) as db:
        aliases = db.execute(
            "SELECT x.template_path, x.dataset_path_candidate "
            "FROM xfa_fields x "
            "WHERE x.sha256=? AND x.access='protected' AND x.template_path LIKE 'form1.Page1.Slip%.%'",
            (manifest["sha256"],),
        ).fetchall()
        paths_by_dataset = {}
        for template_path, dataset_path in aliases:
            paths_by_dataset.setdefault(dataset_path, []).append(template_path)
        for field in contract["semantic_fields"]:
            for template_path in paths_by_dataset.get(field["dataset_path_candidate"], []):
                pdf_name = next(
                    name for name in output_fields
                    if name.replace("[0]", "") == template_path
                )
                assert str(output_fields[pdf_name]["/V"]) == values[field["field_id"]]

    # Slip 2 and Slip 3 are retained in raw extraction, but they are not
    # independent income records. Prove each data control is the protected
    # replica of a Slip 1 dataset path before excluding it from semantics.
    with sqlite3.connect(database) as db:
        raw = {
            row[0]: (row[1], row[2])
            for row in db.execute(
                "SELECT template_path, dataset_path_candidate, access "
                "FROM xfa_fields WHERE sha256=?",
                (manifest["sha256"],),
            )
        }
    first_slip = {dataset: path for path, (dataset, _) in raw.items() if ".Slip1." in path}
    assert len(first_slip) == 23
    for copy in ("Slip2", "Slip3"):
        replicas = {path: values for path, values in raw.items() if f".{copy}." in path}
        assert len(replicas) == len(first_slip)
        for path, (dataset_path, access) in replicas.items():
            assert access == "protected"
            assert dataset_path in first_slip
