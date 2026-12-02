from __future__ import annotations

import json
import sqlite3
import subprocess
import sys

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import pytest

from cra_forms.ingest import ingest_pdf
from cra_forms.static_discovery import discover_static_layout, persist_static_layout_discovery
from cra_forms.static_crosswalk import (
    draft_static_mapping_request, suggest_static_semantic_crosswalk,
)


def _form_pdf(label: str, footer: str = "") -> bytes:
    output = BytesIO()
    document = canvas.Canvas(output, pagesize=letter)
    page_height = float(letter[1])
    document.setFont("Helvetica", 11)
    document.drawString(30, page_height - 98, label)
    document.setLineWidth(.5)
    document.rect(200, page_height - 107, 80, 24, stroke=1, fill=0)
    if footer:
        document.drawString(30, page_height - 300, footer)
    document.save()
    return output.getvalue()


def _manifest(language: str, edition: str, resource_kind: str) -> dict[str, str]:
    return {
        "form_id": "TEST-STATIC", "family": "T1", "role": "schedule",
        "title": "Synthetic static form", "purpose": "Crosswalk integration test",
        "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/test.html",
        "source_url": f"https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/test/{edition}.pdf",
        "language": language, "edition": edition, "resource_kind": resource_kind,
    }


@pytest.mark.parametrize(
    ("language", "label", "description"),
    [
        ("en", "Net income on line 23600", "Net income amount"),
        ("fr", "Revenu net à la ligne 23600", "Montant du revenu net"),
    ],
)
def test_static_crosswalk_cli_matches_same_year_localized_semantics_for_review(
    tmp_path, language, label, description,
):
    database = tmp_path / "catalog.sqlite"
    source_edition = f"TEST-STATIC-2025-standard-print-{language}"
    target_edition = f"TEST-STATIC-2025-accessible-{language}"
    source_pdf = tmp_path / f"source-{language}.pdf"
    target_pdf = tmp_path / f"target-{language}.pdf"
    source_pdf.write_bytes(_form_pdf(label))
    target_pdf.write_bytes(_form_pdf(label, "accessible edition"))

    ingest_pdf(source_pdf, _manifest(language, source_edition, "standard_print_pdf_candidate"), database)
    report = discover_static_layout(source_pdf.read_bytes())
    persist_static_layout_discovery(str(database), report)
    target = ingest_pdf(target_pdf, _manifest(language, target_edition, "fillable_pdf_candidate"), database)

    source_field_id = f"TEST-STATIC:{target_edition}:line:23600:0:decimal"
    target_path = "form1[0].#subform[0].line23600[0]"
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO semantic_fields(field_id, form_id, edition_id, identifier_kind, "
            "printed_identifier, occurrence, value_type, normalization_status, method_version) "
            "VALUES (?, 'TEST-STATIC', ?, 'line', '23600', 0, 'decimal', 'candidate', 'test-v1')",
            (source_field_id, target_edition),
        )
        connection.execute(
            "INSERT INTO xfa_fields(sha256, template_path, field_name) VALUES (?, ?, ?)",
            (target["sha256"], target_path, "line23600"),
        )
        connection.execute(
            "INSERT INTO field_localizations(field_id, language, sha256, source_template_path, "
            "description, filling_instructions, localization_status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'source_label_candidate')",
            (source_field_id, language, target["sha256"], target_path, description, None),
        )
        connection.commit()

    output = tmp_path / f"crosswalk-{language}.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-static-crosswalk",
         "--source-sha256", report["source_sha256"],
         "--extractor-version", report["extractor_version"],
         "--database", str(database), "--output", str(output)],
        capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["language"] == language
    assert result["source_year"] == "2025"
    assert result["semantic_mapping_created"] is False
    match = next(item for item in result["suggestions"]
                 if item["printed_identifier"] == "23600")
    assert match["crosswalk_status"] == "unique_identifier_match_requires_review"
    assert match["review_status"] == "review_required"
    assert match["writable"] is False
    assert match["semantic_matches"][0]["target_field_id_candidate"] == (
        f"TEST-STATIC:{source_edition}:line:23600:0:decimal"
    )
    assert match["semantic_matches"][0]["description"] == description
    assert match["candidate_value_type_guess"] == "decimal"
    assert "23600" in match["candidate_label_text"]
    draft_path = tmp_path / f"mapping-draft-{language}.json"
    draft_command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-static-mapping",
         "--crosswalk", str(output), "--reviewer", "test reviewer",
         "--printed-identifier", "23600", "--output", str(draft_path)],
        capture_output=True, text=True, check=False,
    )
    assert draft_command.returncode == 0, draft_command.stderr
    draft_summary = json.loads(draft_command.stdout)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    assert draft_summary["mapping_count"] == 1
    assert draft["mappings"][0]["field_id"] == match["semantic_matches"][0]["target_field_id_candidate"]
    assert draft["reviewer"] == "test reviewer"
    unknown_cue_report = json.loads(json.dumps(json.loads(output.read_text(encoding="utf-8"))))
    unknown_cue = next(item for item in unknown_cue_report["suggestions"]
                       if item["printed_identifier"] == "23600")
    unknown_cue["candidate_value_type_guess"] = "unknown"
    with pytest.raises(ValueError, match="no unique, reviewable mappings"):
        draft_static_mapping_request(unknown_cue_report, "test reviewer", ["23600"])
    unknown_draft = draft_static_mapping_request(
        unknown_cue_report, "test reviewer", ["23600"], include_unknown_types=True,
    )
    assert "local type cue is unknown" in unknown_draft["mappings"][0]["rationale"]
    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='TEST-STATIC'"
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT count(*) FROM static_field_candidates WHERE sha256=?",
            (report["source_sha256"],),
        ).fetchone()[0] == 0
        duplicate_field_id = f"TEST-STATIC:{target_edition}:line:23600:1:decimal"
        connection.execute(
            "INSERT INTO semantic_fields(field_id, form_id, edition_id, identifier_kind, "
            "printed_identifier, occurrence, value_type, normalization_status, method_version) "
            "VALUES (?, 'TEST-STATIC', ?, 'line', '23600', 1, 'decimal', 'candidate', 'test-v1')",
            (duplicate_field_id, target_edition),
        )
        connection.commit()
    ambiguous = suggest_static_semantic_crosswalk(
        database, report["source_sha256"], report["extractor_version"],
    )
    ambiguous_match = next(item for item in ambiguous["suggestions"]
                           if item["printed_identifier"] == "23600")
    assert ambiguous_match["crosswalk_status"] == "ambiguous"
    assert len(ambiguous_match["semantic_matches"]) == 2
    assert ambiguous["semantic_mapping_created"] is False
    with pytest.raises(ValueError, match="no unique, reviewable mappings"):
        draft_static_mapping_request(ambiguous, "test reviewer", ["23600"])
    with sqlite3.connect(database) as connection:
        connection.execute(
            "DELETE FROM field_localizations WHERE field_id=?", (source_field_id,),
        )
        connection.execute("DELETE FROM semantic_fields WHERE field_id=?", (source_field_id,))
        connection.execute("DELETE FROM semantic_fields WHERE field_id=?", (duplicate_field_id,))
        mismatched_field_id = f"TEST-STATIC:{target_edition}:line:23600:0:text"
        connection.execute(
            "INSERT INTO semantic_fields(field_id, form_id, edition_id, identifier_kind, "
            "printed_identifier, occurrence, value_type, normalization_status, method_version) "
            "VALUES (?, 'TEST-STATIC', ?, 'line', '23600', 0, 'text', 'candidate', 'test-v1')",
            (mismatched_field_id, target_edition),
        )
        connection.execute(
            "INSERT INTO field_localizations(field_id, language, sha256, source_template_path, "
            "description, filling_instructions, localization_status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'source_label_candidate')",
            (mismatched_field_id, language, target["sha256"], target_path, description, None),
        )
        connection.commit()
    type_conflict = suggest_static_semantic_crosswalk(
        database, report["source_sha256"], report["extractor_version"],
    )
    conflict_match = next(item for item in type_conflict["suggestions"]
                          if item["printed_identifier"] == "23600")
    assert conflict_match["crosswalk_status"] == "type_conflict_requires_review"
    assert type_conflict["type_conflict_count"] == 1
    assert type_conflict["semantic_mapping_created"] is False
    with pytest.raises(ValueError, match="no unique, reviewable mappings"):
        draft_static_mapping_request(type_conflict, "test reviewer", ["23600"])


def test_ingest_cli_discovers_and_loads_reviewed_static_mapping(tmp_path):
    pdf = tmp_path / "static-return.pdf"
    output = BytesIO()
    page_height = float(letter[1])
    document = canvas.Canvas(output, pagesize=letter)
    document.setFont("Helvetica", 11)
    document.drawString(30, page_height - 98, "Line 23600 Net income")
    document.setLineWidth(.5)
    document.rect(175, page_height - 107, 80, 24, stroke=1, fill=0)
    document.save()
    pdf.write_bytes(output.getvalue())
    manifest = _manifest("en", "TEST-STATIC-2025-standard-print-en", "standard_print_pdf_candidate")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    report = discover_static_layout(pdf.read_bytes())
    suggestion = next(item for page in report["pages"] for item in page["identifier_cell_suggestions"]
                      if item["printed_identifier"] == "23600")
    field_id = "TEST-STATIC:TEST-STATIC-2025-standard-print-en:line:23600:0:decimal"
    mapping = {
        "schema_version": "1", "source_sha256": report["source_sha256"],
        "extractor_version": report["extractor_version"], "reviewer": "test reviewer",
        "mappings": [{
            "candidate_id": suggestion["candidate_id"], "field_id": field_id,
            "identifier_kind": "line", "printed_identifier": "23600", "occurrence": 0,
            "value_type": "decimal", "description": "Net income amount",
            "rationale": "Reviewed against the printed line label.",
        }],
    }
    mapping_path = tmp_path / "mapping.json"
    mapping_path.write_text(json.dumps(mapping), encoding="utf-8")
    mismatched_mapping = json.loads(json.dumps(mapping))
    mismatched_mapping["source_sha256"] = "0" * 64
    mismatched_path = tmp_path / "mismatched-mapping.json"
    mismatched_path.write_text(json.dumps(mismatched_mapping), encoding="utf-8")
    rejected_database = tmp_path / "rejected.sqlite"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(manifest_path),
         "--pdf", str(pdf), "--database", str(rejected_database),
         "--static-mapping", str(mismatched_path)],
        capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert "source hash does not match" in json.loads(rejected.stderr)["error"]["message"]
    assert not rejected_database.exists()

    database = tmp_path / "catalog.sqlite"
    ingested = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(manifest_path),
         "--pdf", str(pdf), "--database", str(database), "--static-mapping", str(mapping_path)],
        capture_output=True, text=True, check=False,
    )
    assert ingested.returncode == 0, ingested.stderr
    result = json.loads(ingested.stdout)
    assert result["static_layout"]["candidate_count"] == 1
    assert result["reviewed_static_mapping"]["mapping_count"] == 1
    assert result["reviewed_static_mapping"]["review_status"] == "reviewed_static_mapping"

    values = tmp_path / "values.json"
    values.write_text(json.dumps({field_id: "2468.50"}), encoding="utf-8")
    filled_pdf = tmp_path / "filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-static", "--template", str(pdf),
         "--values", str(values), "--output", str(filled_pdf), "--form", "TEST-STATIC",
         "--edition", manifest["edition"], "--language", "en", "--database", str(database)],
        capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    assert json.loads(filled.stdout)["fields"][0]["value"] == "2468.50"
    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-static", "--pdf", str(filled_pdf),
         "--form", "TEST-STATIC", "--edition", manifest["edition"], "--language", "en",
         "--database", str(database), "--field", field_id],
        capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    assert json.loads(read.stdout)["fields"][0]["value"] == "2468.50"
