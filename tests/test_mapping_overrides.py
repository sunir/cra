"""Reviewed field identifier overrides stay pinned to exact source evidence."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
import pytest
from pypdf import PdfReader, PdfWriter

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]


def test_mapping_override_is_audited_replayed_and_rejected_for_changed_source(tmp_path):
    source = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    manifest = json.loads(source.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    probe_db = tmp_path / "probe.sqlite"
    ingest_pdf(source, manifest, probe_db)
    source_field = next(field for field in describe_form(
        probe_db, "T2", "en", manifest["edition"]
    )["semantic_fields"] if field["printed_identifier"] == "011")
    override_doc = {
        "schema_version": "1",
        "source_sha256": manifest["sha256"],
        "overrides": [{
            "template_path": source_field["source_template_path"],
            "identifier_kind": "line",
            "printed_identifier": "99999",
            "reviewer": "test reviewer",
            "rationale": "Synthetic correction used to verify source-pinned override handling.",
        }],
    }
    override_schema = json.loads(
        (ROOT / "specs/schemas/mapping-override-request.schema.json").read_text(encoding="utf-8")
    )
    packaged_override_schema = json.loads(
        (ROOT / "cra_forms/schemas/mapping-override-request.schema.json").read_text(encoding="utf-8")
    )
    assert override_schema == packaged_override_schema
    Draft202012Validator(override_schema).validate(override_doc)

    database = tmp_path / "catalog.sqlite"
    override_path = tmp_path / "overrides.json"
    override_path.write_text(json.dumps(override_doc), encoding="utf-8")
    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(source.with_suffix(".manifest.json")),
         "--pdf", str(source), "--mapping-overrides", str(override_path), "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    assert json.loads(command.stdout)["operation"] == "ingest"
    contract = describe_form(database, "T2", "en", manifest["edition"])
    overridden = next(field for field in contract["semantic_fields"]
                      if field["printed_identifier"] == "99999")
    assert overridden["mapping_override"]["reviewer"] == "test reviewer"
    assert overridden["mapping_override"]["rationale"].startswith("Synthetic correction")
    raw = next(field for field in contract["artifacts"][0]["fields"]
               if field["template_path"] == source_field["source_template_path"])
    assert raw["printed_identifier"] == "011"

    # Replaying the same source reapplies the stored decision without requiring a sidecar.
    ingest_pdf(source, manifest, database)
    replayed = describe_form(database, "T2", "en", manifest["edition"])
    assert any(field["printed_identifier"] == "99999" for field in replayed["semantic_fields"])

    with sqlite3.connect(database) as db:
        prior_runs = db.execute("SELECT COUNT(*) FROM pipeline_runs").fetchone()[0]
        original_fingerprint = db.execute(
            "SELECT source_fingerprint FROM mapping_overrides WHERE sha256=? AND template_path=?",
            (manifest["sha256"], source_field["source_template_path"]),
        ).fetchone()[0]
        db.execute("UPDATE mapping_overrides SET source_fingerprint=?", ("0" * 64,))
    with pytest.raises(ValueError, match="stale mapping override.*raw field fingerprint changed"):
        ingest_pdf(source, manifest, database)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM pipeline_runs").fetchone()[0] == prior_runs
        db.execute(
            "UPDATE mapping_overrides SET source_fingerprint=? WHERE sha256=? AND template_path=?",
            (original_fingerprint, manifest["sha256"], source_field["source_template_path"]),
        )

    changed_pdf = tmp_path / "changed-source.pdf"
    writer = PdfWriter()
    writer.clone_document_from_reader(PdfReader(source))
    writer.add_metadata({"/Title": "Synthetic changed source"})
    with changed_pdf.open("wb") as output:
        writer.write(output)
    changed_manifest = {
        **manifest, "edition": "T2-changed-source-override-test",
        "sha256": hashlib.sha256(changed_pdf.read_bytes()).hexdigest(),
    }
    changed_manifest.pop("capability_scope", None)
    stale_doc = {**override_doc, "source_sha256": manifest["sha256"]}
    before = sqlite3.connect(database)
    try:
        with pytest.raises(ValueError, match="stale mapping override: source SHA-256"):
            ingest_pdf(changed_pdf, changed_manifest, database, stale_doc)
        assert before.execute(
            "SELECT COUNT(*) FROM editions WHERE edition_id=?", (changed_manifest["edition"],)
        ).fetchone()[0] == 0
    finally:
        before.close()

    # A hash-pinned draft can identify unchanged raw evidence, but it is not an
    # ingest override and must not alter the new edition's semantics.
    ingest_pdf(changed_pdf, changed_manifest, database)
    migration_schema = json.loads(
        (ROOT / "specs/schemas/mapping-override-migration-draft.schema.json").read_text(encoding="utf-8")
    )
    assert migration_schema == json.loads(
        (ROOT / "cra_forms/schemas/mapping-override-migration-draft.schema.json").read_text(encoding="utf-8")
    )
    migration_command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-override-migration", "--form", "T2",
         "--from-edition", manifest["edition"], "--to-edition", changed_manifest["edition"],
         "--language", "en", "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert migration_command.returncode == 0, migration_command.stderr
    migration = json.loads(migration_command.stdout)
    Draft202012Validator(migration_schema).validate(migration)
    assert migration["status"] == "review_required"
    assert migration["promotion_status"] == "not_approved"
    assert migration["summary"] == {
        "prior_override_count": 1,
        "exact_raw_field_match_count": 1,
        "manual_review_count": 0,
    }
    suggestion = migration["suggestions"][0]
    assert suggestion["match_status"] == "exact_raw_field_match"
    assert suggestion["proposed_override"]["printed_identifier"] == "99999"
    new_contract = describe_form(database, "T2", "en", changed_manifest["edition"])
    assert any(field["printed_identifier"] == "011" and field["mapping_override"] is None
               for field in new_contract["semantic_fields"])
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE xfa_fields SET accessible_label=accessible_label || ' revised' "
            "WHERE sha256=? AND template_path=?",
            (migration["target"]["sha256"], source_field["source_template_path"]),
        )
    changed_field_draft = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-override-migration", "--form", "T2",
         "--from-edition", manifest["edition"], "--to-edition", changed_manifest["edition"],
         "--language", "en", "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert changed_field_draft.returncode == 0, changed_field_draft.stderr
    changed_report = json.loads(changed_field_draft.stdout)
    Draft202012Validator(migration_schema).validate(changed_report)
    assert changed_report["summary"]["manual_review_count"] == 1
    changed_suggestion = changed_report["suggestions"][0]
    assert changed_suggestion["match_status"] == "raw_field_changed"
    assert "proposed_override" not in changed_suggestion

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT COUNT(*) FROM mapping_overrides WHERE active=1").fetchone()[0] == 1
