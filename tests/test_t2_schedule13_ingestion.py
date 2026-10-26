"""End-to-end deterministic ingestion and read/fill for T2 Schedule 13."""

from __future__ import annotations

import json
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
FORM_ID = "T2SCH13"
EDITION = "T2SCH13-CRA-t2sch13-fill-22"


def test_schedule13_bilingual_all_fields_read_fill_readback(tmp_path):
    database = tmp_path / "schedule13.sqlite"
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed" / FORM_ID / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")

        ingested = ingest_pdf(pdf_path, manifest, database)
        assert ingested["read_ready"] is True
        assert ingested["fill_ready"] is True

        contract = describe_form(database, FORM_ID, language, EDITION)
        fields = contract["semantic_fields"]
        assert len(fields) == 51
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0

        blank = read_form(pdf_path, database, FORM_ID, EDITION, language)
        assert len(blank["fields"]) == 51
        assert blank["coverage"]["read_capability_status"] == "supported"

        values = {}
        for index, field in enumerate(fields):
            field_id = field["field_id"]
            value_type = field["value_type"]
            if value_type == "decimal":
                value = f"{index + 1}.25"
            elif value_type == "date":
                value = "2026-12-31"
            elif value_type == "identifier":
                value = "123456789RC0001"
            else:
                value = f"P{index + 1}"
            values[field_id] = value
            assert len(field["widgets"]) == 1, field_id
            widget = field["widgets"][0]
            rectangle = [widget[f"canonical_{edge}"] for edge in ("x0", "y0", "x1", "y1")]
            assert all(isinstance(coordinate, (int, float)) for coordinate in rectangle), field_id

        output = tmp_path / f"{language}-schedule13-filled.pdf"
        filled = fill_form(pdf_path, values, output, database, FORM_ID, EDITION, language)
        assert filled["readback"] == values
        observed = read_form(output, database, FORM_ID, EDITION, language)
        assert {field["field_id"]: field["value"] for field in observed["fields"]} == values
        assert observed["coverage"]["fill_capability_status"] == "supported"
        assert len(observed["excluded_controls"]) == 1
        assert observed["excluded_controls"][0]["reason"] == "action_button_not_tax_data"


def test_schedule13_all_writable_values_render_in_pdfjs(tmp_path):
    import os
    import shutil
    import subprocess

    import pytest

    if (os.environ.get("CRA_PDFJS_RENDER") != "1" or shutil.which("node") is None
            or shutil.which("npm") is None):
        pytest.skip("set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser")

    database = tmp_path / "schedule13-render.sqlite"
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed" / FORM_ID / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
        ingest_pdf(pdf_path, manifest, database)
        contract = describe_form(database, FORM_ID, language, EDITION)
        values = {}
        expected_fields = []
        for index, field in enumerate(contract["semantic_fields"]):
            kind = field["value_type"]
            value = (f"{index + 1}.25" if kind == "decimal" else
                     "2026-12-31" if kind == "date" else
                     "123456789RC0001" if kind == "identifier" else f"P{index + 1}")
            values[field["field_id"]] = value
            assert len(field["widgets"]) == 1, field["field_id"]
            widget = field["widgets"][0]
            expected_fields.append({
                "field_name": field["pdf_field_name_candidate"],
                "page_index": widget["page_index"],
                "widget_index": widget["widget_index"],
                "expected_value": value,
            })
        output = tmp_path / f"{language}-schedule13-render.pdf"
        filled = fill_form(pdf_path, values, output, database, FORM_ID, EDITION, language)
        assert filled["readback"] == values
        expected_fields.sort(key=lambda item: (item["page_index"], item["widget_index"]))
        expected_path = tmp_path / f"{language}-schedule13-render.json"
        expected_path.write_text(json.dumps(expected_fields, ensure_ascii=False), encoding="utf-8")
        rendered = subprocess.run(
            [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf_path), "--pdf", str(output), "--fields-json", str(expected_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True, check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        report = json.loads(rendered.stdout)
        assert report["template_sha256"] == manifest["sha256"]
        assert report["checked_field_count"] == len(expected_fields) == 51
        assert report["appearance_status"] == "all_expected_values_visible"
        assert all(item["visible"] for item in report["fields"])
