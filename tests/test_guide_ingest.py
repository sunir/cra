"""Story: ingest official bilingual guide sections as sourced field guidance."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import extract_line_060_guide_section, ingest_guide_html
from cra_forms.ingest import ingest_pdf
from cra_forms import __main__ as cli

ROOT = Path(__file__).parents[1]
EDITION = "T2-2025-and-later-2026-05-04"
PDFS = {
    "en": ROOT / "data/sources/t2/t2-fill-26e.pdf",
    "fr": ROOT / "data/sources/t2/t2-fill-26f.pdf",
}


def _manifest(language):
    pdf = PDFS[language]
    return json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))


def test_official_t4012_section_extraction_preserves_bilingual_written_guidance():
    cases = {
        "en": ("Lines 060 and 061", "53 weeks", "first day of this tax year"),
        "fr": ("Lignes 060 et 061", "53 semaines", "premier jour de votre année d'imposition"),
    }
    for language, (heading, duration, first_day) in cases.items():
        guide = _manifest(language)["guide_sources"][0]
        html = Path(guide["artifact_path"]).read_text(encoding="utf-8")
        section = extract_line_060_guide_section(html)
        assert section["heading"].startswith(heading)
        assert section["printed_identifiers"] == ["060", "061"]
        assert duration in section["section_text"]
        assert first_day.casefold() in section["section_text"].casefold()
        assert "javascript" not in section["section_text"].casefold()


def test_cli_ingests_bilingual_guide_sections_and_exposes_candidate_field_links(tmp_path):
    database = tmp_path / "t2-guides.sqlite"
    for language, pdf in PDFS.items():
        manifest_path = pdf.with_suffix(".manifest.json")
        manifest = _manifest(language)
        ingest_pdf(pdf, manifest, database)
        guide = manifest["guide_sources"][0]
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "cra_forms",
                "ingest-guide",
                "--manifest",
                str(manifest_path),
                "--language",
                language,
                "--html",
                guide["artifact_path"],
                "--database",
                str(database),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        response = json.loads(result.stdout)
        assert response["operation"] == "ingest_guide"
        assert response["status"] == "catalogued_review_required"
        assert response["printed_identifiers"] == ["060", "061"]
        # Re-running the same source must refresh the same section without duplicates.
        rerun = ingest_guide_html(database, manifest, guide, guide["artifact_path"])
        assert rerun["guide_source_id"] == response["guide_source_id"]

    for language in ("en", "fr"):
        contract = describe_form(database, "T2", language, EDITION)
        sources = contract["guide_sources"]
        assert len(sources) == 1
        source = sources[0]
        assert source["language"] == language
        assert source["sha256"] == _manifest(language)["guide_sources"][0]["sha256"]
        assert source["extraction_status"] == "section_extracted_review_required"
        assert len(source["sections"]) == 1
        section = source["sections"][0]
        assert section["review_status"] == "source_text_candidate"
        assert section["logic_status"] == "not_encoded"
        assert section["printed_identifiers"] == ["060", "061"]
        assert [target["printed_identifier"] for target in section["field_targets"]] == ["060", "061"]
        assert all(target["resolution_status"] == "candidate_by_heading_identifier" for target in section["field_targets"])
        assert all(target["normalization_status"] == "candidate" for target in section["field_targets"])

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM guide_sources").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM guide_sections").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM guide_section_field_targets").fetchone()[0] == 4


def test_guide_ingest_rejects_changed_html_before_catalog_write(tmp_path):
    language = "en"
    pdf = PDFS[language]
    manifest = _manifest(language)
    database = tmp_path / "t2-guides.sqlite"
    ingest_pdf(pdf, manifest, database)
    source = manifest["guide_sources"][0]
    changed = tmp_path / "changed.html"
    changed.write_text(Path(source["artifact_path"]).read_text(encoding="utf-8") + "changed", encoding="utf-8")

    with pytest.raises(ValueError, match="SHA-256"):
        ingest_guide_html(database, manifest, source, changed)

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM guide_sources").fetchone()[0] == 0


def test_online_cli_records_a_new_content_addressed_html_snapshot(tmp_path, monkeypatch, capsys):
    language = "en"
    manifest = _manifest(language)
    database = tmp_path / "t2-guides.sqlite"
    ingest_pdf(PDFS[language], manifest, database)
    original = manifest["guide_sources"][0]
    body = Path(original["artifact_path"]).read_bytes() + b"<!-- response telemetry changed -->"
    refreshed = tmp_path / "artifacts" / "refreshed.html"

    def fake_fetch(url, artifact_dir):
        assert url == original["source_url"]
        refreshed.parent.mkdir(parents=True, exist_ok=True)
        refreshed.write_bytes(body)
        import hashlib
        return refreshed, hashlib.sha256(body).hexdigest()

    monkeypatch.setattr(cli, "fetch_html", fake_fetch)
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "ingest-guide", "--manifest", str(PDFS[language].with_suffix(".manifest.json")),
        "--language", language, "--artifact-dir", str(tmp_path / "artifacts"), "--database", str(database),
    ])
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result["sha256"] != original["sha256"]
    with sqlite3.connect(database) as db:
        stored = db.execute("SELECT sha256, storage_path FROM guide_sources").fetchone()
    assert stored == (result["sha256"], str(refreshed))
