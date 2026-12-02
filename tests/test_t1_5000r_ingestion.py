"""The bilingual current 5000-R variant enters the T1 catalog conservatively."""

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from cra_forms.batch import ingest_tree
from cra_forms.catalog import describe_form
from cra_forms.pdf_raster import render_pdf_raster


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data/sources/t1-national"
EDITION = "5000-R-2025-select-provinces"
PDFS = {
    "en": SOURCE / "5000-r-fill-25e.pdf",
    "fr": SOURCE / "5000-r-fill-25f.pdf",
}
MANIFESTS = {
    "en": SOURCE / "5000-r-fill-25e.manifest.json",
    "fr": SOURCE / "5000-r-fill-25f.manifest.json",
}
DISCOVERY = {
    "en": ROOT / "specs/evidence/discovery-5000-r-2025-en.json",
    "fr": ROOT / "specs/evidence/discovery-5000-r-2025-fr.json",
}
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


def test_5000r_bilingual_manifests_replay_as_a_source_tree(tmp_path):
    source_root = tmp_path / "sources"
    artifact_dir = source_root / "t1-national"
    artifact_dir.mkdir(parents=True)
    for language in ("en", "fr"):
        shutil.copyfile(PDFS[language], artifact_dir / PDFS[language].name)
        shutil.copyfile(MANIFESTS[language], artifact_dir / MANIFESTS[language].name)

    database = tmp_path / "replay.sqlite"
    result = ingest_tree(source_root, database)
    assert result["artifact_count"] == 2
    assert {entry["form_id"] for entry in result["artifacts"]} == {"5000-R"}
    assert {entry["language"] for entry in result["artifacts"]} == {"en", "fr"}
    for language in ("en", "fr"):
        contract = describe_form(database, "5000-R", language, EDITION)
        assert len(contract["semantic_fields"]) == 268
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"


def test_5000r_bilingual_mapped_fields_fill_and_read_back(tmp_path):
    database = tmp_path / "5000-r.sqlite"
    for language in ("en", "fr"):
        manifest = json.loads(MANIFESTS[language].read_text(encoding="utf-8"))
        discovery = json.loads(DISCOVERY[language].read_text(encoding="utf-8"))
        assert manifest["form_id"] == "5000-R"
        assert manifest["family"] == "T1"
        assert manifest["role"] == "return"
        assert manifest["edition"] == EDITION
        assert manifest["source_url"].endswith(f"5000-r-fill-25{'e' if language == 'en' else 'f'}.pdf")
        assert hashlib.sha256(PDFS[language].read_bytes()).hexdigest() == manifest["sha256"]
        assert manifest["purpose"] == discovery["page_metadata"]["purpose_candidate"]
        source = next(s for s in manifest["localization_sources"] if s["metadata_key"] == "purpose")
        assert source["source_url"] == manifest["landing_url"]
        assert source["source_sha256"] == discovery["seed"]["sha256"]
        assert source["source_text"] == manifest["purpose"]
        assert hashlib.sha256((ROOT / source["artifact_path"]).read_bytes()).hexdigest() == source["source_sha256"]
        ingested = _cli("ingest", "--manifest", MANIFESTS[language],
                        "--pdf", PDFS[language], "--database", database)
        assert ingested.returncode == 0, ingested.stderr
        ingest_result = json.loads(ingested.stdout)
        assert ingest_result["read_ready"] is True
        assert ingest_result["fill_ready"] is True

    contracts = {}
    for language in ("en", "fr"):
        described = _cli("describe", "--form", "5000-R", "--language", language,
                         "--edition", EDITION, "--database", database)
        assert described.returncode == 0, described.stderr
        contracts[language] = json.loads(described.stdout)
    fields_by_language = {
        language: {field["field_id"]: field for field in contract["semantic_fields"]}
        for language, contract in contracts.items()
    }
    assert len(fields_by_language["en"]) == 268
    assert fields_by_language["en"].keys() == fields_by_language["fr"].keys()

    for language in ("en", "fr"):
        manifest = json.loads(MANIFESTS[language].read_text(encoding="utf-8"))
        fields = list(fields_by_language[language].values())
        artifact = contracts[language]["artifacts"][0]
        localization = contracts[language]["localization"]
        assert localization["language"] == language
        assert localization["title"] == manifest["title"]
        assert localization["purpose"] == manifest["purpose"]
        assert localization["landing_url"] == manifest["landing_url"]
        assert artifact["sha256"] == manifest["sha256"]
        assert artifact["source_url"] == manifest["source_url"]
        assert artifact["read_status"] == "supported"
        assert artifact["fill_status"] == "supported"
        fill_schema = artifact["fill_values_schema"]
        fill_validator = Draft202012Validator(fill_schema)
        for field in fields:
            if field.get("field_id") in fill_schema["properties"] and field.get("description"):
                assert fill_schema["properties"][field["field_id"]]["description"] == field["description"]
        assert manifest["capability_scope"]["scope_id"] == (
            "5000-R-2025-select-provinces-mapped-tax-fields-v1"
        )
        assert manifest["capability_scope"]["semantic_field_count"] == 268
        assert manifest["capability_scope"]["writable_field_count"] == 252
        assert manifest["capability_scope"]["read_only_field_count"] == 16
        assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        assert artifact["coverage"]["counts"]["unresolved_xfa_fields"] == 17
        assert all(field["widgets"] for field in fields)

        values = {}
        for index, field in enumerate(fields):
            if field.get("access") == "readOnly":
                continue
            value_type = field["value_type"]
            if value_type == "decimal":
                value = "0.00" if index % 2 == 0 else "1234.56"
            elif value_type == "percentage":
                value = "12.3"
            elif value_type == "text":
                value = "20251231" if field.get("format_picture") == "text{99999999}" else f"Example {index:03d}"
            elif value_type == "identifier":
                value = "012345678"
            elif value_type == "enum":
                value = next(
                    option["option_value"] for option in field["options"]
                    if option["mapping_status"] in {
                        "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                    }
                    and not option["is_placeholder"] and not option["is_separator"]
                )
            elif value_type == "boolean":
                value = True
            elif value_type == "date":
                value = "2025-12-31"
            elif value_type == "month_day":
                value = "1231"
            else:
                raise AssertionError(f"unexpected writable value type: {value_type}")
            values[field["field_id"]] = value
        assert len(values) == 252
        assert len(fill_schema["properties"]) == 252
        assert fill_validator.is_valid(values)
        assert not fill_validator.is_valid({**values, "unknown-field-id": "value"})

        before_result = _cli("read", "--pdf", PDFS[language], "--form", "5000-R",
                             "--edition", EDITION, "--language", language,
                             "--database", database)
        assert before_result.returncode == 0, before_result.stderr
        before = json.loads(before_result.stdout)
        Draft202012Validator(READ_RESULT_SCHEMA).validate(before)
        assert len(before["fields"]) == 268
        protected_before = {
            field["field_id"]: field["value"]
            for field in before["fields"]
            if fields_by_language[language][field["field_id"]].get("access") == "readOnly"
        }
        assert len(protected_before) == 16

        output = tmp_path / f"5000-r-filled-{language}.pdf"
        values_path = tmp_path / f"5000-r-values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        result_cli = _cli(
            "fill", "--template", PDFS[language], "--values", values_path,
            "--output", output, "--database", database, "--form", "5000-R",
            "--edition", EDITION, "--language", language,
        )
        assert result_cli.returncode == 0, result_cli.stderr
        result = json.loads(result_cli.stdout)
        Draft202012Validator(FILL_RESULT_SCHEMA).validate(result)
        assert result["status"] == "written_with_readback"
        assert result["appearance_status"] == "unverified"
        assert result["readback"] == values

        after_result = _cli("read", "--pdf", output, "--form", "5000-R",
                            "--edition", EDITION, "--language", language,
                            "--database", database)
        assert after_result.returncode == 0, after_result.stderr
        after = json.loads(after_result.stdout)
        Draft202012Validator(READ_RESULT_SCHEMA).validate(after)
        assert after["status"] == "complete_for_selected_fields"
        assert len(after["fields"]) == 268
        after_by_id = {field["field_id"]: field for field in after["fields"]}
        assert {key: after_by_id[key]["value"] for key in values} == values
        assert {
            key: after_by_id[key]["value"] for key in protected_before
        } == protected_before
        assert all(field["evidence"] for field in after["fields"])

        # Independently render the blank and filled PDFs, then require every
        # writable semantic field to change pixels inside one of its catalogued
        # widget rectangles. Native readback alone does not prove appearance.
        scale = 2.0
        writable_widgets = [
            widget for field in fields if field.get("access") != "readOnly"
            for widget in field["widgets"]
        ]
        page_indices = sorted({widget["page_index"] for widget in writable_widgets})
        blank_bytes = PDFS[language].read_bytes()
        filled_bytes = output.read_bytes()
        blank_pages = {
            page_index: render_pdf_raster(
                blank_bytes, page_index, scale=scale, include_annotations=True,
            )
            for page_index in page_indices
        }
        filled_pages = {
            page_index: render_pdf_raster(
                filled_bytes, page_index, scale=scale, include_annotations=True,
            )
            for page_index in page_indices
        }

        def widget_pixels(raster, widget):
            x0 = max(0, round(widget["canonical_x0"] * scale))
            y0 = max(0, round(widget["canonical_y0"] * scale))
            x1 = min(raster.pixel_width, round(widget["canonical_x1"] * scale))
            y1 = min(raster.pixel_height, round(widget["canonical_y1"] * scale))
            stride = raster.pixel_width
            return b"".join(
                raster.grayscale[y * stride + x0:y * stride + x1]
                for y in range(y0, y1)
            )

        unchanged = []
        for field in fields:
            if field.get("access") == "readOnly":
                continue
            changed = any(
                widget_pixels(blank_pages[widget["page_index"]], widget)
                != widget_pixels(filled_pages[widget["page_index"]], widget)
                for widget in field["widgets"]
            )
            if not changed:
                unchanged.append(field["field_id"])
        assert unchanged == []

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
