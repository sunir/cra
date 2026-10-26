"""Edition diffs expose review impact without promoting changed mappings."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from pypdf import PdfReader, PdfWriter


ROOT = Path(__file__).parents[1]


def test_diff_editions_reports_source_field_and_geometry_changes(tmp_path):
    source = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    manifest = json.loads(source.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    changed_pdf = tmp_path / "t2-revised.pdf"
    reader = PdfReader(source)
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    writer.add_metadata({"/Title": "Synthetic revised edition fixture"})
    with changed_pdf.open("wb") as output:
        writer.write(output)
    changed_manifest = {
        **manifest,
        "edition": "T2-synthetic-revised-for-diff-test",
        "source_url": "https://example.invalid/synthetic-revised-t2.pdf",
        "sha256": hashlib.sha256(changed_pdf.read_bytes()).hexdigest(),
        "published_date": "2026-06-01",
    }
    changed_manifest.pop("capability_scope", None)

    database = tmp_path / "catalog.sqlite"
    from cra_forms.ingest import ingest_pdf

    ingest_pdf(source, manifest, database)
    changed_result = ingest_pdf(changed_pdf, changed_manifest, database)
    field_id = f"T2:{changed_manifest['edition']}:line:011:0:text"
    with sqlite3.connect(database) as db:
        duplicate_fields = db.execute(
            "SELECT field_id, value_type FROM semantic_fields "
            "WHERE edition_id=? AND identifier_kind='line' AND printed_identifier='040' AND occurrence=0",
            (changed_manifest["edition"],),
        ).fetchall()
        assert {value_type for _, value_type in duplicate_fields} == {"enum", "text"}
        enum_field_id = next(field_id for field_id, value_type in duplicate_fields if value_type == "enum")
        text_field_id = next(field_id for field_id, value_type in duplicate_fields if value_type == "text")
        db.execute("UPDATE semantic_fields SET value_type='temporary' WHERE field_id=?", (enum_field_id,))
        db.execute("UPDATE semantic_fields SET value_type='enum' WHERE field_id=?", (text_field_id,))
        db.execute("UPDATE semantic_fields SET value_type='text' WHERE field_id=?", (enum_field_id,))
        db.execute(
            "UPDATE field_localizations SET description='Synthetic revised description' "
            "WHERE field_id=? AND sha256=?",
            (field_id, changed_result["sha256"]),
        )
        widget = db.execute(
            "SELECT w.widget_index, w.x0 FROM field_binding_widgets b JOIN widgets w USING(sha256, widget_index) "
            "WHERE b.field_id=? AND b.sha256=? LIMIT 1",
            (field_id, changed_result["sha256"]),
        ).fetchone()
        assert widget is not None
        db.execute(
            "UPDATE widgets SET x0=x0+1 WHERE sha256=? AND widget_index=?",
            (changed_result["sha256"], widget[0]),
        )
        rule = db.execute(
            "SELECT rule_id FROM rule_localizations WHERE sha256=? ORDER BY rule_id LIMIT 1",
            (changed_result["sha256"],),
        ).fetchone()
        assert rule is not None
        db.execute(
            "UPDATE rule_localizations SET rule_text=rule_text || ' (synthetic revision)' "
            "WHERE rule_id=? AND sha256=?",
            (rule[0], changed_result["sha256"]),
        )

    diff = subprocess.run(
        [sys.executable, "-m", "cra_forms", "diff-editions", "--form", "T2",
         "--from-edition", manifest["edition"], "--to-edition", changed_manifest["edition"],
         "--language", "en", "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert diff.returncode == 0, diff.stderr
    report = json.loads(diff.stdout)
    diff_schema = json.loads((ROOT / "specs/schemas/edition-diff-result.schema.json").read_text())
    Draft202012Validator(diff_schema).validate(report)
    assert (report["contract_version"], report["operation"], report["status"]) == (
        "2", "diff_editions", "review_required",
    )
    assert report["source_changed"] is True
    assert report["edition_context"]["changed"] is True
    assert report["artifact_sources"]["source_locations_changed"] is True
    assert report["artifact_sources"]["before"][0]["source_url"] == manifest["source_url"]
    assert report["artifact_sources"]["after"][0]["source_url"] == changed_manifest["source_url"]
    assert report["fields"]["added"] == report["fields"]["removed"] == []
    changed = next(item for item in report["fields"]["changed"]
                   if item["identifier"] == {"kind": "line", "printed": "011", "occurrence": 0})
    attributes = {item["attribute"] for item in changed["changes"]}
    assert {"description", "widgets"} <= attributes
    duplicate_changes = [item for item in report["fields"]["changed"]
                         if item["identifier"] == {"kind": "line", "printed": "040", "occurrence": 0}]
    assert len(duplicate_changes) == 2
    assert all({change["attribute"] for change in item["changes"]} >= {"value_type"}
               for item in duplicate_changes)
    assert {item["before_field_id"].rsplit(":", 1)[-1] for item in duplicate_changes} == {"enum", "text"}
    assert {item["after_field_id"].rsplit(":", 1)[-1] for item in duplicate_changes} == {"enum", "text"}
    assert report["layout"]["field_geometry_changed"] is True
    assert report["rules"]["changed"]
    assert report["mapping_impact"] == [
        "source_artifact_review", "source_provenance_review", "edition_context_review",
        "capability_review", "semantic_field_review", "rule_review", "layout_and_binding_review",
    ]
    assert report["promotion_status"] == "not_evaluated"
