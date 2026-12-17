"""Replay a discovered British Columbia T1 package form through catalog ingestion."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import jsonschema
import pymupdf
import pytest
from cra_forms.catalog import describe_form
from cra_forms.ingest import _validate_declared_capability_scope
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "5010-C-2025-British-Columbia"
PDF_URLS = {
    "en": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/5010-c/5010-c-fill-25e.pdf",
    "fr": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/5010-c/5010-c-fill-25f.pdf",
}
READ_ONLY_VALUES = {
    "en": {"18": "12181", "21": "12181", "48": "3", "55": "5.06", "75": "25020", "77": "3.56"},
    "fr": {"18": "12181", "21": "12181", "48": "3", "55": "5.06", "75": "25020", "77": "3.56"},
}
READ_ONLY_VISIBLE_TEXT = {
    "en": {
        "18": "12,181.00", "21": "12,181.00", "48": "3%",
        "55": "5.06%", "75": "25,020.00", "77": "3.56%",
    },
    "fr": {
        "18": "12 181,00", "21": "12 181,00", "48": "3 %",
        "55": "5,06 %", "75": "25 020,00", "77": "3,56 %",
    },
}


def test_5010_c_discovery_manifests_and_bilingual_catalog_ingestion(tmp_path):
    source_root = ROOT / "data/sources/t1-bc"
    for language, suffix in (("en", "e"), ("fr", "f")):
        discovery = ROOT / f"specs/evidence/discovery-5010-c-{language}.json"
        expected_manifest = json.loads(
            (source_root / f"5010-c-fill-25{suffix}.manifest.json").read_text(encoding="utf-8")
        )
        generated_path = tmp_path / f"5010-c-{language}.manifest.json"
        completed = subprocess.run(
            [sys.executable, "-m", "cra_forms", "manifest-from-discovery",
             "--discovery-page", str(discovery), "--role", "schedule", "--edition", EDITION,
             "--source-url", PDF_URLS[language], "--output", str(generated_path)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert completed.returncode == 0, completed.stderr
        generated = json.loads(completed.stdout)
        expected_manifest.pop("sha256")
        # Capability scope is a reviewed ingest declaration, not generated from
        # landing-page discovery metadata.
        expected_manifest.pop("capability_scope")
        assert generated == expected_manifest

    database = tmp_path / "catalog.sqlite"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-tree", "--root", str(source_root),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    schema = json.loads((ROOT / "cra_forms/schemas/ingest-tree-result.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(result, schema)
    assert result["artifact_count"] == 2
    assert len(result["unmanifested_pdf_aliases"]) == 2
    assert result["integrity_check"] == "ok"
    assert result["foreign_key_violations"] == 0

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT form_id, family, role FROM forms WHERE form_id='5010-C'"
        ).fetchone() == ("5010-C", "T1", "schedule")
        assert db.execute(
            "SELECT edition_id, applicability FROM editions WHERE edition_id=?", (EDITION,)
        ).fetchone() == (EDITION, EDITION)
        artifacts = db.execute(
            "SELECT a.language, a.source_url, a.page_count, a.field_count, a.widget_count, a.has_xfa, "
            "c.status FROM artifacts a JOIN edition_capabilities c USING(edition_id, language) "
            "WHERE a.edition_id=? AND c.capability='read' ORDER BY a.language", (EDITION,),
        ).fetchall()
        assert artifacts == [
            ("en", PDF_URLS["en"], 3, 295, 142, 1, "supported"),
            ("fr", PDF_URLS["fr"], 3, 295, 142, 1, "supported"),
        ]
        localizations = db.execute(
            "SELECT language, title, purpose_status FROM edition_localizations "
            "WHERE edition_id=? ORDER BY language", (EDITION,),
        ).fetchall()
        assert [(row[0], row[2]) for row in localizations] == [
            ("en", "source_text_candidate"), ("fr", "source_text_candidate"),
        ]
        assert db.execute("SELECT count(*) FROM semantic_fields WHERE form_id='5010-C'").fetchone()[0] == 139

    for language, suffix in (("en", "e"), ("fr", "f")):
        template = source_root / f"5010-c-fill-25{suffix}.pdf"
        manifest = json.loads(template.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        drifted = dict(manifest)
        drifted["capability_scope"] = dict(manifest["capability_scope"])
        drifted["capability_scope"]["semantic_field_count"] -= 1
        with sqlite3.connect(database) as db:
            with pytest.raises(ValueError, match="semantic_field_count mismatch"):
                _validate_declared_capability_scope(db, drifted, manifest["sha256"])

    # Exercise every semantic field while keeping non-tax controls excluded.
    read_schema = json.loads(
        (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
    )
    candidate_field_ids_by_language = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        template = source_root / f"5010-c-fill-25{suffix}.pdf"
        manifest = json.loads(
            template.with_suffix(".manifest.json").read_text(encoding="utf-8")
        )
        template_hash = hashlib.sha256(template.read_bytes()).hexdigest()
        contract = describe_form(database, "5010-C", language, EDITION)
        all_fields = contract["semantic_fields"]
        fields = [
            item for item in all_fields
            if item["binding_status"] == "candidate_acroform_only"
            or (item["binding_status"] == "candidate"
                and item.get("access") not in {"readOnly", "protected"})
        ]
        read_only_fields = [
            item for item in all_fields
            if item["binding_status"] == "candidate_read_only_calculated"
            or (item["binding_status"] == "candidate"
                and item.get("access") in {"readOnly", "protected"})
        ]
        assert len(all_fields) == 139
        assert len(fields) == 112
        assert len(read_only_fields) == 27
        assert sum(item["value_type"] == "text" for item in fields) == 2
        assert all(item["value_type"] in {"decimal", "text"} for item in fields)
        assert all(item["dataset_match_status"] in {
            "explicit_no_bind", "unique_name_candidate",
        } for item in fields)
        assert all(item["pdf_match_status"] in {
            "unique_name_candidate", "unique_exact_path",
        } for item in fields)
        assert all(len(item["widgets"]) == 1 for item in fields)
        assert len({item["pdf_field_name_candidate"] for item in fields}) == len(fields)
        assert all(item["description"] for item in fields)
        candidate_field_ids_by_language[language] = {item["field_id"] for item in fields}
        assert all(
            item["widgets"][0]["canonical_coordinate_space"]
            == "crop_relative_top_left_display_points"
            for item in fields
        )
        values = {}
        for index, item in enumerate(fields):
            if item["value_type"] == "text":
                value = "ESOP20-25" if ":line:86:" in item["field_id"] else "EVCC30-25"
            else:
                value = f"{index + 1}.25"
            values[item["field_id"]] = value

        full_read = read_form(template, database, "5010-C", EDITION, language)
        jsonschema.validate(full_read, read_schema)
        with sqlite3.connect(database) as db:
            expected_inventory_ids = {
                row[0] for row in db.execute(
                    "SELECT DISTINCT COALESCE(s.field_id, x.template_path) "
                    "FROM xfa_fields x LEFT JOIN field_bindings b "
                    "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                    "LEFT JOIN semantic_fields s ON s.field_id=b.field_id "
                    "WHERE x.sha256=?",
                    (manifest["sha256"],),
                )
            }
        assert len(expected_inventory_ids) == 146
        returned_inventory_ids = {
            item["field_id"] for item in full_read["fields"]
        } | {item["field_id"] for item in full_read["excluded_controls"]}
        assert returned_inventory_ids == expected_inventory_ids
        assert len(full_read["fields"]) == 139
        assert len(full_read["excluded_controls"]) == 7
        assert full_read["status"] == "complete_for_selected_fields"
        assert full_read["issues"] == []

        original_read = read_form(
            template, database, "5010-C", EDITION, language,
            [item["field_id"] for item in all_fields],
        )
        assert original_read["status"] == "complete_for_selected_fields"
        assert len(original_read["fields"]) == 139
        original_by_id = {item["field_id"]: item for item in original_read["fields"]}
        assert all(
            original_by_id[item["field_id"]]["value_status"] == "blank"
            for item in fields
        )
        assert all(
            original_by_id[item["field_id"]]["value_status"] == "present"
            and original_by_id[item["field_id"]]["method"] == "xfa_dataset_and_acroform"
            for item in read_only_fields
        )
        assert all(
            original_by_id[item["field_id"]]["value"]
            == READ_ONLY_VALUES[language][item["printed_identifier"]]
            for item in read_only_fields
            if item["printed_identifier"] in READ_ONLY_VALUES[language]
        )
        with pymupdf.open(template) as source_doc:
            for item in read_only_fields:
                widget = item["widgets"][0]
                page = source_doc[widget["page_index"]]
                rect = pymupdf.Rect(
                    widget["canonical_x0"], widget["canonical_y0"],
                    widget["canonical_x1"], widget["canonical_y1"],
                )
                visible_words = page.get_text("words", clip=rect)
                visible_text = " ".join(word[4] for word in visible_words)
                assert visible_text
                if item["printed_identifier"] in READ_ONLY_VISIBLE_TEXT[language]:
                    assert READ_ONLY_VISIBLE_TEXT[language][item["printed_identifier"]] == visible_text

        output = tmp_path / f"5010-c-acroform-slice-{language}.pdf"
        filled = fill_form(
            template, values, output, database,
            "5010-C", EDITION, language,
        )
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values
        readback = read_form(
            output, database, "5010-C", EDITION, language, list(values),
        )
        assert readback["status"] == "complete_for_selected_fields"
        read_fields = {item["field_id"]: item for item in readback["fields"]}
        assert set(read_fields) == set(values)
        assert all(read_fields[field_id]["value"] == value
                   for field_id, value in values.items())
        assert all(item["value_status"] == "present" for item in read_fields.values())
        assert all(
            read_fields[field_id]["method"] == (
                "acroform_only" if item["binding_status"] == "candidate_acroform_only"
                else "xfa_dataset_and_acroform"
            )
            for field_id, item in ((item["field_id"], item) for item in fields)
        )
        assert all(
            item["evidence"][0]["canonical_coordinate_space"]
            == "crop_relative_top_left_display_points"
            for item in read_fields.values()
        )
        assert hashlib.sha256(template.read_bytes()).hexdigest() == template_hash

        with pymupdf.open(template) as blank_doc, pymupdf.open(output) as filled_doc:
            for item in fields:
                pdf_name = item["pdf_field_name_candidate"]
                widget = item["widgets"][0]
                page_index = widget["page_index"]
                blank_widget = next(
                    candidate for candidate in blank_doc[page_index].widgets()
                    if candidate.field_name == pdf_name
                )
                filled_widget = next(
                    candidate for candidate in filled_doc[page_index].widgets()
                    if candidate.field_name == pdf_name
                )
                expected = values[item["field_id"]]
                blank_words = blank_doc[page_index].get_text(
                    "words", clip=blank_widget.rect,
                )
                visible_words = filled_doc[page_index].get_text(
                    "words", clip=filled_widget.rect,
                )
                assert expected not in {word[4] for word in blank_words}
                assert expected in {word[4] for word in visible_words}, item["field_id"]
    assert candidate_field_ids_by_language["en"] == candidate_field_ids_by_language["fr"]
