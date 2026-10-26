"""The versioned read result stays machine-valid across supported value shapes."""

import json
import sqlite3
from pathlib import Path

from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


def _ingest(database, relative):
    pdf = ROOT / relative
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)
    return pdf, manifest


def test_read_result_schema_covers_blank_scalar_boolean_and_repeated_choices(tmp_path):
    published_schema = ROOT / "specs/schemas/read-result.schema.json"
    packaged_schema = ROOT / "cra_forms/schemas/read-result.schema.json"
    schema = json.loads(published_schema.read_text(encoding="utf-8"))
    assert json.loads(packaged_schema.read_text(encoding="utf-8")) == schema
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    database = tmp_path / "catalog.sqlite"
    t2, t2_manifest = _ingest(database, "data/sources/t2/t2-fill-26e.pdf")
    with sqlite3.connect(database) as db:
        persisted_geometry = db.execute(
            "SELECT x0, y0, x1, y1, canonical_x0, canonical_y0, canonical_x1, canonical_y1 "
            "FROM widgets WHERE sha256=? ORDER BY widget_index LIMIT 1",
            (t2_manifest["sha256"],),
        ).fetchone()
    assert persisted_geometry is not None and all(value is not None for value in persisted_geometry)
    catalog_contract = describe_form(database, "T2", "en", t2_manifest["edition"])
    first_catalog_widget = catalog_contract["artifacts"][0]["widgets"][0]
    assert first_catalog_widget["canonical_x0"] == persisted_geometry[4]
    assert first_catalog_widget["canonical_y0"] == persisted_geometry[5]
    assert first_catalog_widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert first_catalog_widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
    # An unfiltered read separates semantic value fields from grouped choice
    # options and source-classified non-tax controls.
    with sqlite3.connect(database) as db:
        expected_field_ids = {
            row[0] for row in db.execute(
                "SELECT DISTINCT COALESCE(s.field_id, x.template_path) "
                "FROM xfa_fields x LEFT JOIN field_bindings b "
                "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                "LEFT JOIN semantic_fields s ON s.field_id=b.field_id "
                "WHERE x.sha256=?",
                (t2_manifest["sha256"],),
            )
        }
    full_inventory = read_form(t2, database, "T2", t2_manifest["edition"], "en")
    validator.validate(full_inventory)
    excluded_ids = {field["field_id"] for field in full_inventory["excluded_controls"]}
    assert {field["field_id"] for field in full_inventory["fields"]} | excluded_ids == expected_field_ids
    assert len(full_inventory["fields"]) == 318
    assert full_inventory["status"] == "complete_for_selected_fields"
    assert full_inventory["issues"] == []
    assert all(field["value_status"] in {"present", "blank"}
               for field in full_inventory["fields"])

    t2_fields = catalog_contract["semantic_fields"]
    t2_ids = {
        field["printed_identifier"]: field["field_id"]
        for field in t2_fields if field["printed_identifier"] in {"010", "011", "060"}
    }
    blank = read_form(t2, database, "T2", t2_manifest["edition"], "en", list(t2_ids.values()))
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(evidence["bbox"] and len(evidence["bbox"]) == 4
               for field in blank["fields"] for evidence in field["evidence"])
    assert all(
        evidence["canonical_bbox"]
        and evidence["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
        for field in blank["fields"] for evidence in field["evidence"]
    )

    t2_output = tmp_path / "t2-read-schema-filled.pdf"
    fill_form(t2, {
        t2_ids["010"]: True,
        t2_ids["011"]: "123 Example Street",
        t2_ids["060"]: "2025-01-01",
    }, t2_output, database, "T2", t2_manifest["edition"], "en")
    populated = read_form(t2_output, database, "T2", t2_manifest["edition"], "en", list(t2_ids.values()))
    validator.validate(populated)
    assert {field["printed_identifier"]: field["value"] for field in populated["fields"]} == {
        "010": True, "011": "123 Example Street", "060": "2025-01-01",
    }

    schedule, schedule_manifest = _ingest(
        database, "data/sources/t1-ontario/5000-s3-fill-25e.pdf"
    )
    schedule_field = next(
        field for field in describe_form(
            database, "5000-S3", "en", schedule_manifest["edition"]
        )["semantic_fields"] if field["printed_identifier"] == "17906"
    )
    schedule_id = schedule_field["field_id"]
    schedule_blank = read_form(
        schedule, database, "5000-S3", schedule_manifest["edition"], "en", [schedule_id]
    )
    validator.validate(schedule_blank)
    assert schedule_blank["fields"][0]["value"] == []
    schedule_output = tmp_path / "schedule3-read-schema-filled.pdf"
    fill_form(
        schedule, {schedule_id: ["2", "5"]}, schedule_output, database,
        "5000-S3", schedule_manifest["edition"], "en",
    )
    repeated = read_form(
        schedule_output, database, "5000-S3", schedule_manifest["edition"], "en", [schedule_id]
    )
    validator.validate(repeated)
    assert repeated["fields"][0]["value"] == ["2", "5"]

    invalid = dict(repeated)
    invalid["contract_version"] = "3"
    assert not validator.is_valid(invalid)


def test_unfiltered_t1_reads_reconcile_to_complete_bilingual_xfa_inventory(tmp_path):
    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    database = tmp_path / "t1-read-inventory.sqlite"

    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf, manifest = _ingest(
            database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        )
        with sqlite3.connect(database) as db:
            expected_field_ids = {
                row[0] for row in db.execute(
                    "SELECT DISTINCT COALESCE(s.field_id, x.template_path) "
                    "FROM xfa_fields x LEFT JOIN field_bindings b "
                    "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                    "LEFT JOIN semantic_fields s ON s.field_id=b.field_id "
                    "WHERE x.sha256=?",
                    (manifest["sha256"],),
                )
            }

        report = read_form(pdf, database, "5006-R", manifest["edition"], language)
        validator.validate(report)
        excluded_ids = {field["field_id"] for field in report["excluded_controls"]}
        assert {field["field_id"] for field in report["fields"]} | excluded_ids == expected_field_ids
        assert len(report["fields"]) == 272
        assert len(report["excluded_controls"]) == 28
        assert report["status"] == "complete_for_selected_fields"
        assert report["issues"] == []
        assert all(field["value_status"] in {"present", "blank"}
                   for field in report["fields"])
