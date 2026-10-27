"""Real bilingual CRA supporting PDFs exercise the manifest-free intake path."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.schema_validation import validate_contract


ROOT = Path(__file__).parents[1]
EXPECTED = {
    "T776": {
        "pages": 7,
        "widgets": 486,
        "acroform_fields": {"en": 827, "fr": 778},
        "fields": 497,
        "printed_references": {"en": 78, "fr": 78},
        "field_widgets": 493,
        "static_candidates": 350,
    },
    "T1032": {
        "pages": 4,
        "widgets": 65,
        "acroform_fields": {"en": 138, "fr": 127},
        "fields": 70,
        "printed_references": {"en": 114, "fr": 113},
        "field_widgets": {"en": 65, "fr": 67},
        "static_candidates": 0,
    },
}


@pytest.mark.parametrize("form_id", ("T776", "T1032"))
@pytest.mark.parametrize("language", ("en", "fr"))
def test_real_cra_supporting_pdf_intakes_bilingually_without_review_promotion(
    tmp_path: Path, form_id: str, language: str,
) -> None:
    source_path = ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))
    localized = source["languages"][language]
    expected = EXPECTED[form_id]
    pdf_path = ROOT / localized["pdf_path"]
    landing_path = ROOT / localized["landing_snapshot_path"]
    assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == localized["pdf_sha256"]
    assert hashlib.sha256(landing_path.read_bytes()).hexdigest() == localized["landing_sha256"]

    database = tmp_path / "t776-intake.sqlite"
    completed = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "intake-pdf",
            "--pdf", str(pdf_path), "--database", str(database),
            "--form-id", source["form_id"], "--title", localized["title"],
            "--landing-url", localized["landing_url"], "--landing-sha256",
            localized["landing_sha256"], "--language", language,
            "--include-static-layout",
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    result = json.loads(completed.stdout)
    ingest_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(ingest_schema, result)

    assert result["sha256"] == localized["pdf_sha256"]
    assert result["source_form_id"] == form_id
    assert result["static_layout"]["candidate_count"] == expected["static_candidates"]

    with sqlite3.connect(database) as db:
        document = db.execute(
            "SELECT source_language,page_count,widget_count,acroform_field_count,has_xfa "
            "FROM intake_documents WHERE sha256=?", (localized["pdf_sha256"],),
        ).fetchone()
        assert document == (
            language,
            expected["pages"],
            expected["widgets"],
            expected["acroform_fields"][language],
            1,
        )
        assert db.execute(
            "SELECT count(*),sum(review_status='review_required') "
            "FROM intake_field_candidates WHERE sha256=?", (localized["pdf_sha256"],),
        ).fetchone() == (expected["fields"], expected["fields"])
        assert db.execute(
            "SELECT count(*) FROM intake_field_localizations "
            "WHERE sha256=? AND language=?", (localized["pdf_sha256"], language),
        ).fetchone() == (expected["fields"],)
        assert db.execute(
            "SELECT count(*) FROM intake_field_printed_references WHERE sha256=?",
            (localized["pdf_sha256"],),
        ).fetchone() == (expected["printed_references"][language],)
        assert db.execute(
            "SELECT count(*) FROM intake_field_widgets WHERE sha256=?",
            (localized["pdf_sha256"],),
        ).fetchone() == (
            expected["field_widgets"]
            if isinstance(expected["field_widgets"], int)
            else expected["field_widgets"][language],
        )
        assert db.execute(
            "SELECT candidate_count,mapping_status FROM static_layout_runs "
            "WHERE source_sha256=?", (localized["pdf_sha256"],),
        ).fetchone() == (expected["static_candidates"], "review_required")
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t776_and_t1032_manifests_load_into_a_bilingual_review_catalog(
    tmp_path: Path,
) -> None:
    database = tmp_path / "t1-supporting-catalog.sqlite"
    for form_id in ("T776", "T1032"):
        for language in ("en", "fr"):
            source = json.loads(
                (ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json")
                .read_text(encoding="utf-8")
            )
            localized = source["languages"][language]
            suffix = "e" if language == "en" else "f"
            base = ROOT / f"data/sources/t1-inputs/{form_id.lower()}/{language}/{form_id.lower()}-fill-25{suffix}"
            manifest_path = base.with_suffix(".manifest.json")
            completed = subprocess.run(
                [
                    sys.executable, "-m", "cra_forms", "ingest",
                    "--manifest", str(manifest_path), "--pdf", str(base.with_suffix(".pdf")),
                    "--database", str(database),
                ],
                check=True,
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
            result = json.loads(completed.stdout)
            assert result["sha256"] == localized["pdf_sha256"]
            assert result["status"] == "catalogued_review_required"
            assert result["read_ready"] is False
            assert result["fill_ready"] is False

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT form_id,family,role FROM forms ORDER BY form_id"
        ).fetchall() == [
            ("T1032", "T1", "supporting_input"),
            ("T776", "T1", "supporting_input"),
        ]
        assert db.execute(
            "SELECT edition_id,language FROM edition_localizations "
            "ORDER BY edition_id,language"
        ).fetchall() == [
            ("T1032-2025", "en"),
            ("T1032-2025", "fr"),
            ("T776-2025", "en"),
            ("T776-2025", "fr"),
        ]
        assert db.execute(
            "SELECT edition_id,language,capability,status FROM edition_capabilities "
            "WHERE capability IN ('read','fill') ORDER BY edition_id,language,capability"
        ).fetchall() == [
            (edition, language, capability, "unsupported_xfa")
            for edition in ("T1032-2025", "T776-2025")
            for language in ("en", "fr")
            for capability in ("fill", "read")
        ]
        assert db.execute(
            "SELECT form_id,normalization_status,count(*) FROM semantic_fields "
            "GROUP BY form_id,normalization_status ORDER BY form_id,normalization_status"
        ).fetchall() == [
            ("T1032", "candidate", 36),
            ("T776", "candidate", 20),
        ]
        assert db.execute(
            "SELECT s.form_id,l.language,count(*) FROM field_localizations l "
            "JOIN semantic_fields s USING(field_id) "
            "GROUP BY s.form_id,l.language ORDER BY s.form_id,l.language"
        ).fetchall() == [
            ("T1032", "en", 36),
            ("T1032", "fr", 36),
            ("T776", "en", 20),
            ("T776", "fr", 20),
        ]
        assert db.execute(
            "SELECT count(*) FROM field_localizations "
            "WHERE localization_status='source_label_candidate' "
            "AND trim(description)<>''"
        ).fetchone() == (112,)
        assert db.execute(
            "SELECT count(*) FROM semantic_fields "
            "WHERE normalization_status<>'candidate'"
        ).fetchone() == (0,)
