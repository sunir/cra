"""Explicitly unbound XFA fields can use a verified native PDF field path."""

import json
from pathlib import Path

from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]


def test_t1_line10100_roundtrips_through_its_exact_acroform_path_in_both_languages(tmp_path):
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"{language}.sqlite"
        ingest_pdf(pdf, manifest, database)
        field_id = f"5006-R:{manifest['edition']}:line:10100:0:decimal"

        blank = read_form(pdf, database, "5006-R", manifest["edition"], language, [field_id])
        assert blank["fields"][0]["value_status"] == "blank"
        assert blank["fields"][0]["method"] == "acroform_only"

        output = tmp_path / f"t1-{language}-line10100.pdf"
        fill = fill_form(pdf, {field_id: "1234.56"}, output, database, "5006-R", manifest["edition"], language)
        assert fill["readback"] == {field_id: "1234.56"}
        readback = read_form(output, database, "5006-R", manifest["edition"], language, [field_id])
        assert readback["fields"][0]["value"] == "1234.56"
        assert readback["fields"][0]["value_type"] == "decimal"
        assert readback["fields"][0]["method"] == "acroform_only"


def test_t4_box14_readback_can_feed_t1_line10100_in_both_languages(tmp_path):
    for language, suffix in (("en", "e"), ("fr", "f")):
        t4_pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
        t4_manifest = json.loads(t4_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        t1_pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        t1_manifest = json.loads(t1_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"{language}-catalog.sqlite"
        ingest_pdf(t4_pdf, t4_manifest, database)
        ingest_pdf(t1_pdf, t1_manifest, database)

        t4_field_id = f"T4:{t4_manifest['edition']}:box:14:0:decimal"
        t4_output = tmp_path / f"t4-{language}.pdf"
        fill_form(t4_pdf, {t4_field_id: "4321.09"}, t4_output, database, "T4", t4_manifest["edition"], language)
        source_value = read_form(
            t4_output, database, "T4", t4_manifest["edition"], language, [t4_field_id]
        )["fields"][0]["value"]

        t1_field_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
        t1_output = tmp_path / f"t1-{language}.pdf"
        result = fill_form(
            t1_pdf, {t1_field_id: source_value}, t1_output, database,
            "5006-R", t1_manifest["edition"], language,
        )
        assert result["readback"] == {t1_field_id: "4321.09"}
        assert read_form(
            t1_output, database, "5006-R", t1_manifest["edition"], language, [t1_field_id]
        )["fields"][0]["value"] == "4321.09"


def test_one_t1_request_can_mix_xfa_and_acroform_only_fields(tmp_path):
    pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    acroform_id = f"5006-R:{manifest['edition']}:line:10100:0:decimal"
    xfa_id = f"5006-R:{manifest['edition']}:line:10130:0:decimal"
    output = tmp_path / "mixed-fields.pdf"
    result = fill_form(
        pdf,
        {acroform_id: "1234.56", xfa_id: "98.76"},
        output,
        database,
        "5006-R",
        manifest["edition"],
        "en",
    )
    assert result["readback"] == {acroform_id: "1234.56", xfa_id: "98.76"}
