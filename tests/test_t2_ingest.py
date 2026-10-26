"""Story: specs/story-t2-catalog-ingest.md — official T2 catalog ingest."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]
PDF = ROOT / "data/sources/t2/t2-fill-26e.pdf"
MANIFEST = {
    "form_id": "T2",
    "family": "T2",
    "role": "return",
    "title": "T2 Corporation Income Tax Return",
    "purpose": "Corporation income tax return",
    "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html",
    "source_url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2/t2-fill-26e.pdf",
    "language": "en",
    "edition": "2025-and-later",
    "published_date": "2026-05-04",
    "sha256": "0b242d7ea6f05b532dcb6718d8a7946981b212aa598b679064171a02ba94aaa1",
}


def test_official_t2_pdf_ingests_source_linked_structure_and_xfa_capability(tmp_path):
    database = tmp_path / "catalog.sqlite"
    result = ingest_pdf(PDF, MANIFEST, database)

    assert result["status"] == "catalogued_review_required"
    assert result["sha256"] == "0b242d7ea6f05b532dcb6718d8a7946981b212aa598b679064171a02ba94aaa1"
    assert result["page_count"] == 9
    assert result["field_count"] == 391
    assert result["widget_count"] == 368
    assert result["has_xfa"] is True
    assert result["read_ready"] is False
    assert result["fill_ready"] is False

    with sqlite3.connect(database) as db:
        form = db.execute(
            "SELECT f.form_id, f.family, f.role, l.title, l.landing_url FROM forms f JOIN form_localizations l USING(form_id) WHERE l.language='en'"
        ).fetchone()
        assert form == (
            "T2",
            "T2",
            "return",
            "T2 Corporation Income Tax Return",
            MANIFEST["landing_url"],
        )
        artifact = db.execute(
            "SELECT source_url, language, sha256, byte_size FROM artifacts"
        ).fetchone()
        assert artifact == (
            MANIFEST["source_url"],
            "en",
            result["sha256"],
            PDF.stat().st_size,
        )
        assert db.execute("SELECT COUNT(*) FROM pages").fetchone()[0] == 9
        assert db.execute("SELECT COUNT(*) FROM pdf_fields").fetchone()[0] == 391
        assert db.execute("SELECT COUNT(*) FROM widgets").fetchone()[0] == 368
        assert db.execute(
            "SELECT capability, status FROM edition_capabilities ORDER BY capability"
        ).fetchall() == [
            ("fill", "unsupported_xfa"),
            ("read", "unsupported_xfa"),
        ]
        widget = db.execute(
            "SELECT page_index, x0, y0, x1, y1, coordinate_space FROM widgets WHERE field_name = ? LIMIT 1",
            ("form1[0].Page1[0].ID_Sub[0].BusinessNumber_Comb_NoCaption_Adv_EN[0].BusinessNumber_RC1[0]",),
        ).fetchone()
        assert widget is not None
        assert widget[0] == 0
        assert widget[1:5] == pytest.approx((264.999, 613.003, 370.999, 623.002))
        assert widget[5] == "pdf_user_space_bottom_left_points"

    contract = describe_form(database, "T2", "en", MANIFEST["edition"])
    line_060 = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "060"
    )
    assert line_060["filling_instructions"] == "Year 4 digits. Month 2 digits. Day 2 digits."
    raw_line_060 = next(
        field for field in contract["artifacts"][0]["fields"]
        if (field["accessible_label"] or "").startswith("Line 060.")
    )
    assert raw_line_060["fill_instruction_candidate"] == line_060["filling_instructions"]
    assert raw_line_060["instruction_extraction_method"] == "accessible-label-explicit-digit-format-v1"
    date_start = next(
        field for field in contract["artifacts"][0]["fields"]
        if field["template_path"] == "form1.Page1.ID_Sub.Right_sun.FromDate"
    )
    assert date_start["input_type"] == "date"
    assert date_start["control_type"] == "textEdit"
    assert date_start["format_picture"] == "text{9999-99-99}"
    from cra_forms.runtime import fill_form

    with pytest.raises(ValueError, match="ISO date string"):
        fill_form(
            PDF,
            {f"T2:{MANIFEST['edition']}:line:060:0:date": "2025-02-30"},
            tmp_path / "invalid-date.pdf",
            database,
            "T2",
            MANIFEST["edition"],
            "en",
        )
    assert not (tmp_path / "invalid-date.pdf").exists()
    checkbox = next(
        field for field in contract["artifacts"][0]["fields"]
        if field["field_name"] == "CheckBox_262"
    )
    assert checkbox["control_states"] == [
        {
            "value": value,
            "is_default": value == "0",
            "mapping_status": "raw_xfa_state_unmapped",
            "extraction_method": "xfa-checkbutton-items-v3",
        }
        for value in ("1", "0", "2")
    ]
    arithmetic_rule = next(
        rule for rule in contract["rules"]
        if rule["rule_kind"] == "calculation_instruction"
        and any(target["printed_identifier"] == "360" for target in rule["field_targets"])
    )
    assert "Amount C plus amount D" in arithmetic_rule["rule_text"]
    assert arithmetic_rule["logic_status"] == "written_only"
    conditional_rule = next(
        rule for rule in contract["rules"]
        if rule["rule_kind"] == "conditional_instruction"
        and any(target["printed_identifier"] == "065" for target in rule["field_targets"])
    )
    assert conditional_rule["condition_text"] == "If yes"
    assert conditional_rule["logic_status"] == "written_only"


def test_reingesting_identical_artifact_is_idempotent(tmp_path):
    database = tmp_path / "catalog.sqlite"
    first = ingest_pdf(PDF, MANIFEST, database)
    second = ingest_pdf(PDF, MANIFEST, database)

    assert first["sha256"] == second["sha256"]
    with sqlite3.connect(database) as db:
        expected_counts = {
            "forms": 1,
            "editions": 1,
            "artifacts": 1,
            "pages": 9,
            "pdf_fields": 391,
            "widgets": 368,
            "edition_capabilities": 2,
        }
        for table, expected in expected_counts.items():
            assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == expected
        assert db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM widgets").fetchone()[0] == 368


def test_invalid_input_does_not_promote_any_catalog_rows(tmp_path):
    database = tmp_path / "catalog.sqlite"
    invalid = tmp_path / "not-a-pdf.pdf"
    invalid.write_text("not a PDF")

    with pytest.raises(ValueError, match="valid PDF"):
        ingest_pdf(invalid, MANIFEST, database)

    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='forms'"
        ).fetchone() is None


def test_manifest_requires_provenance_fields(tmp_path):
    with pytest.raises(ValueError, match="source_url"):
        ingest_pdf(PDF, {**MANIFEST, "source_url": ""}, tmp_path / "catalog.sqlite")


def test_manifest_hash_mismatch_does_not_promote_catalog(tmp_path):
    with pytest.raises(ValueError, match="SHA-256"):
        ingest_pdf(PDF, {**MANIFEST, "sha256": "0" * 64}, tmp_path / "catalog.sqlite")

    assert not (tmp_path / "catalog.sqlite").exists()


def test_database_failure_rolls_back_new_edition_and_artifact(tmp_path):
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(PDF, MANIFEST, database)
    with sqlite3.connect(database) as db:
        db.execute(
            "CREATE TRIGGER reject_pages BEFORE INSERT ON pages "
            "BEGIN SELECT RAISE(ABORT, 'injected failure'); END"
        )

    with pytest.raises(sqlite3.IntegrityError, match="injected failure"):
        ingest_pdf(PDF, {**MANIFEST, "edition": "T2-next-edition"}, database)

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM editions").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM pages").fetchone()[0] == 9
        assert db.execute("SELECT COUNT(*) FROM pipeline_runs").fetchone()[0] == 1


def test_corrupt_pdf_structure_does_not_promote_catalog(tmp_path):
    database = tmp_path / "catalog.sqlite"
    corrupt = tmp_path / "truncated.pdf"
    corrupt.write_bytes(b"%PDF-1.7\nthis is truncated")

    with pytest.raises(ValueError, match="valid PDF"):
        ingest_pdf(corrupt, MANIFEST, database)

    assert not database.exists()


def test_cli_fetches_hash_verified_cache_and_ingests_one_document(tmp_path):
    import shutil

    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()
    shutil.copyfile(PDF, artifact_dir / f"{MANIFEST['sha256']}.pdf")
    database = tmp_path / "catalog.sqlite"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "cra_forms",
            "ingest",
            "--manifest",
            str(ROOT / "data/sources/t2/t2-fill-26e.manifest.json"),
            "--artifact-dir",
            str(artifact_dir),
            "--database",
            str(database),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == ""
    response = json.loads(completed.stdout)
    assert response.pop("text_span_count") > 0
    assert response == {
        "contract_version": "1",
        "operation": "ingest",
        "field_count": 391,
        "fill_ready": False,
        "has_xfa": True,
        "page_count": 9,
        "page_text_failures": 0,
        "read_ready": False,
        "sha256": MANIFEST["sha256"],
        "status": "catalogued_review_required",
        "vector_item_count": 0,
        "widget_count": 368,
        "xfa_field_count": 360,
    }
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT role FROM forms WHERE form_id='T2'").fetchone() == ("return",)
        assert db.execute("SELECT COUNT(*) FROM xfa_fields WHERE control_type IS NULL OR control_type!='exclusiveGroup'").fetchone()[0] == 360
        radio_groups = db.execute(
            "SELECT printed_identifier, accessible_label, control_states_json FROM xfa_fields "
            "WHERE control_type='exclusiveGroup' AND sha256=?",
            (MANIFEST["sha256"],),
        ).fetchall()
        assert len(radio_groups) == 24
        assert {identifier for identifier, _, _ in radio_groups if identifier in {"040", "085"}} == {
            "040", "085",
        }
        assert sum("Yes." in label for _, label, _ in radio_groups) == 20
        assert sum(
            {"Yes", "No"} <= {option.get("label") for option in json.loads(states or "[]")}
            for _, _, states in radio_groups
        ) == 22


def test_localization_provenance_is_preserved_per_edition(tmp_path):
    from cra_forms.report import catalog_report

    database = tmp_path / "catalog.sqlite"
    old = {
        **MANIFEST,
        "edition": "T2-old-edition",
        "title": "Old T2 title",
        "purpose": "Old purpose",
        "landing_url": "https://example.test/old",
        "localization_sources": [{
            "metadata_key": "title", "source_url": "https://www.canada.ca/old",
            "source_sha256": "a" * 64, "source_text": "Old T2 title",
            "extraction_method": "fixture", "review_status": "source_text_candidate",
            "artifact_path": "fixture/old.html",
        }],
    }
    new = {
        **MANIFEST,
        "edition": "T2-new-edition",
        "title": "New T2 title",
        "purpose": "New purpose",
        "landing_url": "https://example.test/new",
        "localization_sources": [{
            "metadata_key": "title", "source_url": "https://www.canada.ca/new",
            "source_sha256": "b" * 64, "source_text": "New T2 title",
            "extraction_method": "fixture", "review_status": "source_text_candidate",
            "artifact_path": "fixture/new.html",
        }],
    }
    import hashlib
    for manifest, snapshot_name, snapshot_text in (
        (old, "old.html", "Old T2 title"), (new, "new.html", "New T2 title"),
    ):
        snapshot = tmp_path / snapshot_name
        snapshot.write_text(snapshot_text, encoding="utf-8")
        source = manifest["localization_sources"][0]
        source["artifact_path"] = str(snapshot)
        source["source_sha256"] = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    second_pdf = tmp_path / "t2-new-edition.pdf"
    second_bytes = PDF.read_bytes() + b"\n% edition fixture\n"
    second_pdf.write_bytes(second_bytes)
    new["sha256"] = hashlib.sha256(second_bytes).hexdigest()
    ingest_pdf(PDF, old, database)
    ingest_pdf(second_pdf, new, database)

    old_contract = describe_form(database, "T2", "en", old["edition"])
    new_contract = describe_form(database, "T2", "en", new["edition"])
    assert old_contract["edition_localizations"][old["edition"]]["title"] == "Old T2 title"
    assert new_contract["edition_localizations"][new["edition"]]["title"] == "New T2 title"
    assert old_contract["localization"]["title"] == "Old T2 title"
    assert new_contract["localization"]["title"] == "New T2 title"
    assert old_contract["edition_localization_sources"][old["edition"]][0]["source_sha256"] == old["localization_sources"][0]["source_sha256"]
    assert new_contract["edition_localization_sources"][new["edition"]][0]["source_sha256"] == new["localization_sources"][0]["source_sha256"]
    report = catalog_report(database)
    by_edition = {item["edition_id"]: item for item in report["forms"][0]["editions"]}
    assert by_edition[old["edition"]]["localizations"]["en"]["purpose"] == "Old purpose"
    assert by_edition[new["edition"]]["localizations"]["en"]["purpose"] == "New purpose"
