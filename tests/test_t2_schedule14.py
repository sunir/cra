"""Bilingual structural-ingest and read/fill slice for T2 Schedule 14."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from importlib.metadata import version

import pypdfium2 as pdfium

from cra_forms.pdf_raster import RasterPage
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parents[1]
FORM_ID = "T2SCH14"
EDITION = "T2SCH14-CRA-t2sch14-fill-99"
READ_RESULT_SCHEMA = json.loads(
    (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
)
FILL_RESULT_SCHEMA = json.loads(
    (ROOT / "specs/schemas/fill-result.schema.json").read_text(encoding="utf-8")
)


def _cli(*args):
    environment = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        environment.pop(key, None)
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *map(str, args)],
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )


def _render_form_pages(pdf_bytes: bytes, page_indices: set[int], scale: int) -> dict[int, RasterPage]:
    document = pdfium.PdfDocument(pdf_bytes)
    document.init_forms()
    rendered = {}
    try:
        for page_index in sorted(page_indices):
            page = document[page_index]
            try:
                bitmap = page.render(scale=scale, grayscale=True, draw_annots=True)
                try:
                    image = bitmap.to_pil().convert("L")
                    width_points, height_points = page.get_size()
                    rendered[page_index] = RasterPage(
                        page_index, float(width_points), float(height_points),
                        image.width, image.height, image.tobytes(), float(scale),
                        "pypdfium2", version("pypdfium2"),
                    )
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        document.close()
    return rendered


def _value(field: dict, index: int) -> str:
    value_type = field["value_type"]
    if value_type == "decimal":
        return f"{index + 1}.25"
    if value_type == "date":
        return "2026-12-31"
    if value_type == "identifier":
        return "012345678RC0001"
    if field["identifier_kind"] == "box" and field["printed_identifier"] == "100":
        return f"Recipient {field['occurrence'] + 1}"
    if field["identifier_kind"] == "box" and field["printed_identifier"] == "200":
        return f"{field['occurrence'] + 1} Main St"
    return f"Corporation {index + 1}"


def _widget_pixels(raster, widget: dict, scale: int) -> bytes:
    x0 = max(0, round(widget["canonical_x0"] * scale))
    y0 = max(0, round(widget["canonical_y0"] * scale))
    x1 = min(raster.pixel_width, round(widget["canonical_x1"] * scale))
    y1 = min(raster.pixel_height, round(widget["canonical_y1"] * scale))
    stride = raster.pixel_width
    return b"".join(raster.grayscale[y * stride + x0:y * stride + x1]
                    for y in range(y0, y1))


def test_schedule14_bilingual_full_field_roundtrip(tmp_path):
    database = tmp_path / "schedule14.sqlite"
    contracts = {}

    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed" / FORM_ID / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(
            manifest_path.name.removesuffix(".manifest.json") + ".pdf"
        )

        ingested = _cli("ingest", "--manifest", manifest_path, "--pdf", pdf_path,
                        "--database", database)
        assert ingested.returncode == 0, ingested.stderr
        assert json.loads(ingested.stdout)["read_ready"] is True
        assert json.loads(ingested.stdout)["fill_ready"] is True

        described = _cli("describe", "--form", FORM_ID, "--language", language,
                         "--edition", EDITION, "--database", database)
        assert described.returncode == 0, described.stderr
        contract = json.loads(described.stdout)
        fields = contract["semantic_fields"]
        contracts[language] = contract
        localization = contract["localization"]
        assert localization["language"] == language
        assert localization["title"]
        assert localization["purpose"]
        assert localization["landing_url"].startswith(
            "https://www.canada.ca/"
        )
        artifact = contract["artifacts"][0]
        fill_schema = artifact["fill_values_schema"]
        fill_validator = Draft202012Validator(fill_schema)
        assert len(fill_schema["properties"]) == 108
        for field in fields:
            property_schema = fill_schema["properties"][field["field_id"]]
            assert property_schema["description"] == field["description"]
            if field["printed_identifier"] == "300":
                assert property_schema["title"].startswith("Box 300")
        assert artifact["sha256"] == manifest["sha256"]
        assert artifact["source_url"] == manifest["source_url"]
        source_metadata = contract["localization_sources"]
        assert {item["metadata_key"] for item in source_metadata} >= {"title", "purpose"}
        assert all(item["source_sha256"] for item in source_metadata)
        assert len(fields) == 108
        box_counts = Counter(
            (field["printed_identifier"], field["value_type"])
            for field in fields if field["identifier_kind"] == "box"
        )
        assert box_counts == Counter({
            ("100", "text"): 15, ("200", "text"): 15,
            ("300", "decimal"): 15, ("400", "decimal"): 15,
            ("500", "decimal"): 15, ("600", "decimal"): 15,
            ("700", "decimal"): 15,
        })
        category_word = "Royalties" if language == "en" else "Redevances"
        assert any(category_word in field["description"] for field in fields)
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0

        blank_result = _cli("read", "--pdf", pdf_path, "--form", FORM_ID,
                            "--edition", EDITION, "--language", language,
                            "--database", database)
        assert blank_result.returncode == 0, blank_result.stderr
        blank = json.loads(blank_result.stdout)
        Draft202012Validator(READ_RESULT_SCHEMA).validate(blank)
        assert len(blank["fields"]) == 108
        assert blank["coverage"]["read_capability_status"] == "supported"

        values = {}
        for index, field in enumerate(fields):
            field_id = field["field_id"]
            values[field_id] = _value(field, index)
            assert field["description"]
            assert len(field["widgets"]) == 1, field_id
            widget = field["widgets"][0]
            bbox = [widget[f"canonical_{edge}"] for edge in ("x0", "y0", "x1", "y1")]
            assert all(isinstance(value, (int, float)) for value in bbox), field_id
        assert fill_validator.is_valid(values)
        assert not fill_validator.is_valid({**values, "unrecognized-field": "value"})
        decimal_id = next(field["field_id"] for field in fields if field["value_type"] == "decimal")
        assert not fill_validator.is_valid({decimal_id: 12.5})

        output = tmp_path / f"{language}-schedule14-filled.pdf"
        values_path = tmp_path / f"{language}-schedule14-values.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        filled_result = _cli(
            "fill", "--template", pdf_path, "--values", values_path,
            "--output", output, "--database", database, "--form", FORM_ID,
            "--edition", EDITION, "--language", language,
        )
        assert filled_result.returncode == 0, filled_result.stderr
        filled = json.loads(filled_result.stdout)
        Draft202012Validator(FILL_RESULT_SCHEMA).validate(filled)
        assert filled["readback"] == values
        observed_result = _cli("read", "--pdf", output, "--form", FORM_ID,
                               "--edition", EDITION, "--language", language,
                               "--database", database)
        assert observed_result.returncode == 0, observed_result.stderr
        observed = json.loads(observed_result.stdout)
        Draft202012Validator(READ_RESULT_SCHEMA).validate(observed)
        assert {field["field_id"]: field["value"] for field in observed["fields"]} == values
        assert observed["coverage"]["fill_capability_status"] == "supported"
        assert len(observed["excluded_controls"]) == 2

        scale = 2
        page_indices = {widget["page_index"] for field in fields for widget in field["widgets"]}
        blank_pages = _render_form_pages(pdf_path.read_bytes(), page_indices, scale)
        filled_pages = _render_form_pages(output.read_bytes(), page_indices, scale)
        unchanged = [
            field["field_id"] for field in fields
            if not any(
                _widget_pixels(blank_pages[widget["page_index"]], widget, scale)
                != _widget_pixels(filled_pages[widget["page_index"]], widget, scale)
                for widget in field["widgets"]
            )
        ]
        assert unchanged == [], f"values did not render in widgets: {unchanged}"

    en_ids = {field["field_id"] for field in contracts["en"]["semantic_fields"]}
    fr_ids = {field["field_id"] for field in contracts["fr"]["semantic_fields"]}
    assert en_ids == fr_ids

