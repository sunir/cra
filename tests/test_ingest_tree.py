"""Reproducible, all-or-nothing catalog construction from pinned PDFs."""

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
import jsonschema

from cra_forms.ingest import ingest_pdf
from cra_forms.batch import ingest_tree


ROOT = Path(__file__).parents[1]


def _copy_fixture(root: Path, relative_pdf: str, target_prefix: str | None = None) -> tuple[Path, Path]:
    source_pdf = ROOT / "data/sources" / relative_pdf
    source_manifest = source_pdf.with_suffix(".manifest.json")
    relative_prefix = Path(target_prefix) if target_prefix else Path(relative_pdf).parent
    destination = root / relative_prefix / source_pdf.name
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_pdf, destination)
    manifest_destination = destination.with_suffix(".manifest.json")
    shutil.copyfile(source_manifest, manifest_destination)
    return destination, manifest_destination


def test_ingest_tree_cli_builds_and_replays_bilingual_family_catalog(tmp_path):
    source_root = tmp_path / "pinned-sources"
    _copy_fixture(source_root, "t1-ontario/5006-r-fill-25e.pdf")
    t2_pdf, _ = _copy_fixture(source_root, "t2/t2-fill-26e.pdf")
    _copy_fixture(source_root, "t2-indexed/T2SCH348/en/T2SCH348-CRA-t2sch348-fill-20.pdf")
    _copy_fixture(source_root, "t2-indexed/T2SCH348/fr/T2SCH348-CRA-t2sch348-fill-20.pdf")
    _copy_fixture(source_root, "t4e/t4e-fill-26e.pdf")
    t2_hash = json.loads(t2_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))["sha256"]
    alias = source_root / "artifacts" / f"{t2_hash}.pdf"
    alias.parent.mkdir(parents=True)
    shutil.copyfile(t2_pdf, alias)
    database = tmp_path / "build/catalog.sqlite"

    command = [
        sys.executable, "-m", "cra_forms", "ingest-tree",
        "--root", str(source_root), "--database", str(database),
    ]
    first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert first.returncode == 0, first.stderr
    first_report = json.loads(first.stdout)
    result_schema = json.loads((ROOT / "cra_forms/schemas/ingest-tree-result.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(result_schema)
    jsonschema.validate(first_report, result_schema)
    assert first_report["operation"] == "ingest_tree"
    assert first_report["status"] == "catalogued_review_required"
    assert first_report["artifact_count"] == 5
    assert first_report["contract_version"] == "2"
    assert first_report["unmanifested_pdf_aliases"] == [{
        "path": f"artifacts/{t2_hash}.pdf",
        "sha256": t2_hash,
        "pinned_by_manifests": ["t2/t2-fill-26e.manifest.json"],
    }]
    assert first_report["integrity_check"] == "ok"
    assert first_report["foreign_key_violations"] == 0
    assert {(item["form_id"], item["language"]) for item in first_report["artifacts"]} == {
        ("5006-R", "en"), ("T2", "en"), ("T2SCH348", "en"),
        ("T2SCH348", "fr"), ("T4E", "en"),
    }
    assert database.is_file()

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        counts = db.execute("SELECT count(*) FROM semantic_fields").fetchone()[0]
        forms = {row[0] for row in db.execute("SELECT form_id FROM forms")}
        assert counts > 0 and forms == {"5006-R", "T2", "T2SCH348", "T4E"}
        localized_rules = db.execute(
            "SELECT l.language, COUNT(*), MIN(json_extract(l.evidence_json, '$.source_quote_verified')) "
            "FROM rules r JOIN rule_localizations l USING(rule_id) "
            "JOIN editions e USING(edition_id) WHERE r.form_id='T2SCH348' "
            "AND r.extraction_method='manifest-reviewed-written-rule-v1' GROUP BY l.language"
        ).fetchall()
        assert localized_rules == [("en", 3, 1), ("fr", 3, 1)]

    second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert second.returncode == 0, second.stderr
    second_report = json.loads(second.stdout)
    assert second_report == first_report
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM semantic_fields").fetchone()[0] == counts


def test_ingest_tree_resolves_manifest_pdf_from_hash_addressed_object_store(tmp_path):
    source_root = tmp_path / "pinned-sources"
    pdf, manifest_path = _copy_fixture(source_root, "t1-nonresident/5013-r-fill-25e.pdf")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf.unlink()
    object_path = source_root / "objects" / f"{manifest['sha256']}.pdf"
    object_path.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "data/sources/t1-nonresident/artifacts/pdfs" / f"{manifest['sha256']}.pdf", object_path)
    database = tmp_path / "catalog.sqlite"

    report = ingest_tree(source_root, database)

    assert report["artifact_count"] == 1
    assert report["unmanifested_pdf_aliases"] == [{
        "path": f"objects/{manifest['sha256']}.pdf",
        "sha256": manifest["sha256"],
        "pinned_by_manifests": ["t1-nonresident/5013-r-fill-25e.manifest.json"],
    }]
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM semantic_fields").fetchone()[0] > 0
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_ingest_tree_failure_preserves_previously_accepted_catalog(tmp_path):
    database = tmp_path / "catalog.sqlite"
    baseline_pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    baseline_manifest = json.loads(
        baseline_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(baseline_pdf, baseline_manifest, database)
    original_database = database.read_bytes()

    source_root = tmp_path / "incoming"
    _copy_fixture(source_root, "t1-ontario/5006-r-fill-25e.pdf", "a-t1")
    corrupt_pdf, corrupt_manifest_path = _copy_fixture(
        source_root, "t4fhsa/t4fhsa-fill-25e.pdf", "z-corrupt"
    )
    corrupt_pdf.write_bytes((ROOT / "data/sources/t4fhsa/t4fhsa-fill-25f.pdf").read_bytes())

    with pytest.raises(ValueError, match="ingestion failed for z-corrupt/"):
        ingest_tree(source_root, database)

    assert database.read_bytes() == original_database
    with sqlite3.connect(database) as db:
        assert {row[0] for row in db.execute("SELECT form_id FROM forms")} == {"T2"}
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert not list(database.parent.glob(f".{database.name}.*.stage"))
    assert corrupt_manifest_path.is_file()


def test_ingest_tree_rejects_unpinned_unmanifested_pdf_atomically(tmp_path):
    database = tmp_path / "catalog.sqlite"
    baseline_pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    baseline_manifest = json.loads(
        baseline_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(baseline_pdf, baseline_manifest, database)
    original_database = database.read_bytes()

    source_root = tmp_path / "incoming"
    _copy_fixture(source_root, "t1-ontario/5006-r-fill-25e.pdf")
    unknown_pdf = source_root / "untracked.pdf"
    unknown_pdf.write_bytes((ROOT / "data/sources/t4e/t4e-fill-26e.pdf").read_bytes())
    unknown_pdf.write_bytes(unknown_pdf.read_bytes() + b"untracked artifact bytes")

    with pytest.raises(ValueError, match="unmanifested PDF not pinned by any manifest: untracked.pdf"):
        ingest_tree(source_root, database)

    assert database.read_bytes() == original_database
    assert not list(database.parent.glob(f".{database.name}.*.stage"))


def test_ingest_tree_indexes_worksheet_destination_after_on479_target(tmp_path):
    source_root = tmp_path / "pinned-sources"
    _copy_fixture(source_root, "t1-ontario/5006-d1-fill-25e.pdf", "a-worksheet")
    _copy_fixture(source_root, "t1-ontario/5006-tc-fill-25e.pdf", "z-on479")
    database = tmp_path / "catalog.sqlite"

    report = ingest_tree(source_root, database)

    assert report["artifact_count"] == 2
    assert report["integrity_check"] == "ok"
    with sqlite3.connect(database) as db:
        reference = db.execute(
            "SELECT r.source_identifier, r.target_form_id, r.target_identifier, r.relationship "
            "FROM field_references r JOIN artifacts a USING(sha256) "
            "JOIN editions e USING(edition_id) WHERE e.form_id='5006-D1'"
        ).fetchall()
        assert ("20.13", "5006-TC", "63300", "writes_to") in reference
        assert all(row[1] == "5006-TC" and row[3] == "writes_to" for row in reference)
        assert sum(row[0] == "16" for row in reference) >= 2


def test_ingest_tree_replays_bilingual_t3_rule_inputs(tmp_path):
    source_root = tmp_path / "pinned-sources"
    _copy_fixture(source_root, "t3/t3-fill-25e.pdf")
    _copy_fixture(source_root, "t3/t3-fill-25f.pdf")
    database = tmp_path / "catalog.sqlite"

    report = ingest_tree(source_root, database)

    assert report["artifact_count"] == 2
    assert report["guide_section_count"] == 2
    assert report["integrity_check"] == "ok"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM rule_localizations").fetchone()[0] == 2
        assert db.execute("SELECT count(*) FROM rule_field_inputs").fetchone()[0] == 8
        assert db.execute("SELECT count(*) FROM rule_targets").fetchone()[0] == 2

    replay = ingest_tree(source_root, database)
    assert replay == report
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM rule_field_inputs").fetchone()[0] == 8


def test_ingest_tree_replays_page_text_geometry_without_duplicate_rows(tmp_path):
    source_root = tmp_path / "pinned-sources"
    _copy_fixture(source_root, "t1-t2203/t2203-25e.pdf")
    database = tmp_path / "catalog.sqlite"

    first = ingest_tree(source_root, database)
    second = ingest_tree(source_root, database)

    assert first == second
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM page_text_spans").fetchone()[0] > 0
        assert db.execute("SELECT count(*) FROM page_vector_items").fetchone()[0] > 0
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_ingest_tree_replays_pinned_pdfjs_xfa_geometry_reports_atomically(tmp_path):
    source_root = tmp_path / "pinned-sources"
    pdf, manifest_path = _copy_fixture(source_root, "t1135/t1135-fill-23e.pdf")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report_relative = Path("pdfjs/geometry-city-en.json")
    report_path = manifest_path.parent / report_relative
    report_path.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "tests/fixtures/xfa-geometry/report-reporting_entity_city-en.json", report_path)
    manifest["xfa_rendered_geometry_reports"] = [report_relative.as_posix()]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    database = tmp_path / "catalog.sqlite"

    first = ingest_tree(source_root, database)
    assert first["xfa_rendered_geometry_report_count"] == 1
    with sqlite3.connect(database) as db:
        geometry = db.execute(
            "SELECT g.template_path, g.x0, g.y0, g.x1, g.y1, g.coordinate_space "
            "FROM xfa_rendered_geometry g JOIN artifacts a USING(sha256) "
            "WHERE a.language='en' AND a.edition_id='T1135-2023-fillable'"
        ).fetchall()
        assert len(geometry) == 1
        assert geometry[0][0] == "form1.Page1.Pos1_Sub.Section1_Sub.Section1_City"
        assert geometry[0][1:5] == pytest.approx((
            27.20313262939453, 330.20313262939453,
            241.96875, 339.07811737060547,
        ))
        assert geometry[0][5] == "xfa_page_top_left_pdf_points"

    replay = ingest_tree(source_root, database)
    assert replay == first
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM xfa_rendered_geometry").fetchone()[0] == 1

    accepted_database = database.read_bytes()
    invalid_report = json.loads(report_path.read_text(encoding="utf-8"))
    invalid_report["template_sha256"] = "0" * 64
    report_path.write_text(json.dumps(invalid_report), encoding="utf-8")
    with pytest.raises(ValueError, match="does not match source artifact"):
        ingest_tree(source_root, database)
    assert database.read_bytes() == accepted_database


def test_ingest_tree_recovers_after_process_exit_during_staging(tmp_path):
    database = tmp_path / "catalog.sqlite"
    baseline_pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    baseline_manifest = json.loads(
        baseline_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(baseline_pdf, baseline_manifest, database)
    accepted_bytes = database.read_bytes()

    source_root = tmp_path / "incoming"
    _copy_fixture(source_root, "t1-ontario/5006-r-fill-25e.pdf", "a-t1")
    _copy_fixture(source_root, "t2/t2-fill-26e.pdf", "b-t2")
    _copy_fixture(source_root, "t4e/t4e-fill-26e.pdf", "c-t4e")
    interrupt_code = """
import os
import sys
from cra_forms import batch

real_ingest = batch.ingest_pdf
count = 0
def interrupt_after_one(pdf_path, manifest, database_path, *args, **kwargs):
    global count
    count += 1
    if count == 2:
        os._exit(86)
    return real_ingest(pdf_path, manifest, database_path, *args, **kwargs)

batch.ingest_pdf = interrupt_after_one
batch.ingest_tree(sys.argv[1], sys.argv[2])
"""
    interrupted = subprocess.run(
        [sys.executable, "-c", interrupt_code, str(source_root), str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert interrupted.returncode == 86
    assert database.read_bytes() == accepted_bytes
    orphaned_stages = list(database.parent.glob(f".{database.name}.*.stage"))
    assert len(orphaned_stages) == 1

    recovered = ingest_tree(source_root, database)
    assert recovered["artifact_count"] == 3
    assert recovered["integrity_check"] == "ok"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert {row[0] for row in db.execute("SELECT form_id FROM forms")} == {"5006-R", "T2", "T4E"}
    # The abandoned stage is isolated; promotion and subsequent ingestion do not
    # mistake it for the accepted catalog or reuse it as writable state.
    assert orphaned_stages[0].is_file()
