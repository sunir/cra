"""Story: specs/story-normalized-semantic-fields.md — evidence-backed IDs."""

import json
import sqlite3
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


def _ingest(database: Path, manifest_path: Path, pdf_path: Path):
    return ingest_pdf(pdf_path, json.loads(manifest_path.read_text(encoding="utf-8")), database)


def test_unique_t1_identifiers_normalize_bilingually_and_keep_localized_evidence(tmp_path):
    database = tmp_path / "catalog.sqlite"
    artifacts = {}
    for suffix in ("e", "f"):
        artifacts[suffix] = _ingest(
            database,
            ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json",
            ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf",
        )

    with sqlite3.connect(database) as db:
        semantic = db.execute(
            "SELECT field_id, identifier_kind, printed_identifier, occurrence, value_type, "
            "normalization_status FROM semantic_fields "
            "WHERE form_id='5006-R' AND printed_identifier='10100'"
        ).fetchall()
        localizations = db.execute(
            "SELECT l.language, l.description, l.source_template_path "
            "FROM field_localizations l JOIN semantic_fields f USING(field_id) "
            "WHERE f.form_id='5006-R' AND f.printed_identifier='10100' ORDER BY l.language"
        ).fetchall()
        bindings = db.execute(
            "SELECT a.language, b.dataset_path_candidate, b.dataset_match_status, "
            "b.pdf_field_name_candidate, b.pdf_match_status, COUNT(w.widget_index) "
            "FROM field_bindings b JOIN artifacts a USING(sha256) "
            "LEFT JOIN field_binding_widgets w USING(field_id, sha256) "
            "JOIN semantic_fields f USING(field_id) "
            "WHERE f.form_id='5006-R' AND f.printed_identifier='10100' "
            "GROUP BY a.language, b.dataset_path_candidate, b.dataset_match_status, "
            "b.pdf_field_name_candidate, b.pdf_match_status ORDER BY a.language"
        ).fetchall()

    expected_id = "5006-R:5006-R-2025-Ontario:line:10100:0:decimal"
    assert semantic == [(expected_id, "line", "10100", 0, "decimal", "candidate")]
    assert localizations == [
        ("en", "Line 10100. Line 1. Employment income. Box 14 of all T4 slips.", "form1.Page3.Line1.Line_10100_Amount"),
        ("fr", "Ligne 10100. Ligne 1. Revenus d'emploi. Case 14 de tous les feuillets T4.", "form1.Page3.Step2.Line10100.Line_10100_Amount"),
    ]
    assert [(row[0], row[2], row[4], row[5]) for row in bindings] == [
        ("en", "explicit_no_bind", "unique_name_candidate", 1),
        ("fr", "explicit_no_bind", "unique_name_candidate", 1),
    ]
    assert all(row[1] is None and row[3] is not None for row in bindings)

    contract = describe_form(database, "5006-R", "fr", "5006-R-2025-Ontario")
    normalized = [row for row in contract["semantic_fields"] if row["printed_identifier"] == "10100"]
    assert len(normalized) == 1
    assert normalized[0]["field_id"] == expected_id
    assert normalized[0]["description"].startswith("Ligne 10100.")
    assert normalized[0]["localization_status"] == "source_label_candidate"
    assert len(normalized[0]["widgets"]) == 1
    widget = normalized[0]["widgets"][0]
    assert all(isinstance(widget[key], (int, float)) for key in ("x0", "y0", "x1", "y1"))
    assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"

    expected_date_instruction = (
        "Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres."
    )
    raw_instruction = next(
        field
        for artifact in contract["artifacts"]
        for field in artifact["fields"]
        if field["fill_instruction_candidate"] == expected_date_instruction
    )
    assert raw_instruction["instruction_extraction_method"] == "accessible-label-explicit-digit-format-v1"
    english = describe_form(database, "5006-R", "en", "5006-R-2025-Ontario")
    assert any(
        field["fill_instruction_candidate"] == "Year 4 digits. Month 2 digits. Day 2 digits."
        for artifact in english["artifacts"] for field in artifact["fields"]
    )
    for localized_contract, expected_fragment, expected_formula in (
        (contract, "Si négatif, inscrivez 0", "Ligne 54 moins ligne 55"),
        (english, "If negative, enter 0", "Line 54 minus line 55"),
    ):
        zero_floor = [
            rule for rule in localized_contract["rules"]
            if rule["rule_kind"] == "zero_floor_instruction"
            and any(target["printed_identifier"] == "23600" for target in rule["field_targets"])
        ]
        assert len(zero_floor) == 1
        assert expected_fragment in zero_floor[0]["rule_text"]
        assert zero_floor[0]["logic_status"] == "written_only"
        assert zero_floor[0]["field_targets"][0]["field_id"] == (
            "5006-R:5006-R-2025-Ontario:line:23600:1:decimal"
        )
        assert zero_floor[0]["field_targets"][0]["target_template_path"]
        calculation = [
            rule for rule in localized_contract["rules"]
            if rule["rule_kind"] == "calculation_instruction"
            and expected_formula in rule["rule_text"]
        ]
        assert len(calculation) == 1
        assert calculation[0]["logic_status"] == "written_only"


def test_reingest_replaces_automatic_field_candidate_when_value_type_changes(tmp_path):
    database = tmp_path / "catalog.sqlite"
    manifest_path = ROOT / "data/sources/t2-schedules/t2sch7-fill-25e.manifest.json"
    pdf = ROOT / "data/sources/t2-schedules/t2sch7-fill-25e.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)

    # Simulate the prior generic extractor's text classification for line 411.
    # The new label-and-mask rule now classifies these repeated SINs as IDs.
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE semantic_fields SET value_type='text' "
            "WHERE form_id='T2SCH7' AND printed_identifier='411' "
            "AND value_type='identifier' AND method_version LIKE 'printed-identifier-%'"
        )
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T2SCH7' "
            "AND printed_identifier='411' AND value_type='text'"
        ).fetchone()[0] == 5

    # Reingesting the same pinned artifact must remove the obsolete path
    # bindings before creating the new type-scoped candidates.
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T2SCH7", "en", manifest["edition"])
    line_411 = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "411"
    ]
    assert len(line_411) == 5
    assert {field["value_type"] for field in line_411} == {"identifier"}
    assert all(field["binding_status"] == "candidate" for field in line_411)
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T2SCH7' "
            "AND printed_identifier='411' AND value_type='text'"
        ).fetchone()[0] == 0
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_reingest_retypes_shared_global_copy_candidate_without_binding_collision(tmp_path):
    database = tmp_path / "catalog.sqlite"
    manifest_path = ROOT / "data/sources/t4/t4-fill-25e.manifest.json"
    pdf = ROOT / "data/sources/t4/t4-fill-25e.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)

    # T4's two box-12 presentation widgets collapse into one shared-global
    # candidate, so include that normalization method in the stale-type path.
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE semantic_fields SET value_type='text' "
            "WHERE form_id='T4' AND printed_identifier='12' AND value_type='identifier'"
        )
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T4' "
            "AND printed_identifier='12' AND value_type='text'"
        ).fetchone()[0] == 1

    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T4", "en", manifest["edition"])
    box_12 = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "box" and field["printed_identifier"] == "12"
    ]
    assert len(box_12) == 1
    assert box_12[0]["value_type"] == "identifier"
    assert box_12[0]["binding_status"] == "candidate"
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T4' "
            "AND printed_identifier='12' AND value_type='text'"
        ).fetchone()[0] == 0
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_shared_global_t4_box14_copy_fields_normalize_to_one_candidate(tmp_path):
    database = tmp_path / "catalog.sqlite"
    manifest = ROOT / "data/sources/t4/t4-fill-25e.manifest.json"
    pdf = ROOT / "data/sources/t4/t4-fill-25e.pdf"
    result = _ingest(database, manifest, pdf)
    with sqlite3.connect(database) as db:
        normalized = db.execute(
            "SELECT field_id, value_type FROM semantic_fields "
            "WHERE form_id='T4' AND printed_identifier='14'"
        ).fetchall()
        raw_count = db.execute(
            "SELECT COUNT(*) FROM xfa_fields WHERE sha256=? AND identifier_kind='box' AND printed_identifier='14'",
            (result["sha256"],),
        ).fetchone()[0]
    assert raw_count == 2
    assert normalized == [("T4:T4-2025:box:14:0:decimal", "decimal")]


def test_shared_global_t4_box14_reads_fills_and_reads_back_as_one_value(tmp_path):
    database = tmp_path / "catalog.sqlite"
    manifest_path = ROOT / "data/sources/t4/t4-fill-25e.manifest.json"
    pdf = ROOT / "data/sources/t4/t4-fill-25e.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)
    field_id = f"T4:{manifest['edition']}:box:14:0:decimal"
    blank = read_form(pdf, database, "T4", manifest["edition"], "en", [field_id])
    assert blank["fields"][0]["value_status"] == "blank"

    filled_pdf = tmp_path / "global-bound-t4.pdf"
    fill = fill_form(pdf, {field_id: "102.00"}, filled_pdf, database, "T4", manifest["edition"], "en")
    assert fill["readback"] == {field_id: "102.00"}
    report = read_form(filled_pdf, database, "T4", manifest["edition"], "en", [field_id])
    assert report["fields"][0]["value"] == "102.00"
    assert report["fields"][0]["value_status"] == "present"
    assert len(report["fields"][0]["evidence"]) == 1
