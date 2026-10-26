"""Story: specs/story-xfa-template-fields.md — extract template metadata."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from cra_forms.ingest import _apply_exact_pdf_tooltips, ingest_pdf

ROOT = Path(__file__).parents[1]


def test_exact_path_pdf_tooltip_fills_missing_xfa_label_but_skips_ambiguous_names():
    xfa_fields = [
        {
            "template_path": "form1.Page1.Row1.Cell1",
            "accessible_label": None,
            "accessible_label_method": "none",
            "input_type": "text",
            "fill_instruction_candidate": None,
            "instruction_extraction_method": None,
            "printed_identifier": None,
            "identifier_kind": None,
        },
        {
            "template_path": "form1.Page1.Row2.Cell1",
            "accessible_label": None,
            "accessible_label_method": "none",
            "input_type": "text",
            "fill_instruction_candidate": None,
            "instruction_extraction_method": None,
            "printed_identifier": None,
            "identifier_kind": None,
        },
    ]
    pdf_fields = {
        "form1[0].Page1[0].Row1[0].Cell1[0]": {"/TU": "Line 101. Amount. 4 digits."},
        "form1[0].Page1[0].Row2[0].Cell1[0]": {"/TU": "Line 102. Amount."},
        "form1[1].Page1[0].Row2[1].Cell1[2]": {"/TU": "Conflicting tooltip."},
    }
    _apply_exact_pdf_tooltips(xfa_fields, pdf_fields)

    assert xfa_fields[0]["accessible_label"] == "Line 101. Amount. 4 digits."
    assert xfa_fields[0]["accessible_label_method"] == "acroform-tooltip-exact-canonical-path-v1"
    assert xfa_fields[0]["printed_identifier"] == "101"
    assert xfa_fields[0]["fill_instruction_candidate"] == "4 digits."
    assert xfa_fields[1]["accessible_label"] is None
    assert xfa_fields[1]["accessible_label_method"] == "none"
    assert xfa_fields[1]["printed_identifier"] is None


def test_bilingual_t4_template_metadata_keeps_repeated_fields_localized(tmp_path):
    english_pdf = ROOT / "data/sources/t4/t4-fill-25e.pdf"
    french_pdf = ROOT / "data/sources/t4/t4-fill-25f.pdf"
    english_manifest = json.loads((ROOT / "data/sources/t4/t4-fill-25e.manifest.json").read_text())
    french_manifest = json.loads((ROOT / "data/sources/t4/t4-fill-25f.manifest.json").read_text())
    database = tmp_path / "catalog.sqlite"

    english = ingest_pdf(english_pdf, english_manifest, database)
    french = ingest_pdf(french_pdf, french_manifest, database)

    assert english["xfa_field_count"] == french["xfa_field_count"] == 85
    with sqlite3.connect(database) as db:
        english_labels = db.execute(
            "SELECT template_path, input_type, accessible_label FROM xfa_fields "
            "WHERE sha256 = ? AND field_name = 'Slip1Box14' ORDER BY template_path",
            (english["sha256"],),
        ).fetchall()
        french_labels = db.execute(
            "SELECT template_path, input_type, accessible_label FROM xfa_fields "
            "WHERE sha256 = ? AND field_name = 'Slip1Box14' ORDER BY template_path",
            (french["sha256"],),
        ).fetchall()
        assert db.execute("SELECT language FROM artifacts ORDER BY language").fetchall() == [("en",), ("fr",)]
        assert db.execute(
            "SELECT language, title FROM form_localizations WHERE form_id='T4' ORDER BY language"
        ).fetchall() == [
            ("en", "T4 Statement of Remuneration Paid (slip)"),
            ("fr", "T4 État de la rémunération payée (feuillet)"),
        ]
        page_text = db.execute(
            "SELECT text_content FROM pages WHERE sha256=? AND page_index=0", (english["sha256"],)
        ).fetchone()[0]
        assert "Statement of Remuneration Paid" in page_text
        assert "État de la rémunération payée" in page_text

    assert len(english_labels) == len(french_labels) == 2
    assert "Slip1" in english_labels[0][0] and "Slip2" in english_labels[1][0]
    assert english_labels[0][1:] == ("decimal", "Slip 1. Box 14. Employment income.")
    assert english_labels[1][1:] == ("decimal", "Slip 2. Box 14. Employment income.")
    assert french_labels[0][1:] == ("decimal", "Feuillet 1. Case 14. Revenus d'emploi.")
    assert french_labels[1][1:] == ("decimal", "Feuillet 2. Case 14. Revenus d'emploi.")
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT printed_identifier, identifier_kind FROM xfa_fields "
            "WHERE sha256=? AND field_name='Slip1Box14' ORDER BY template_path",
            (english["sha256"],),
        ).fetchall() == [("14", "box"), ("14", "box")]


def test_t2_template_line_label_and_type_are_captured(tmp_path):
    from test_t2_ingest import MANIFEST, PDF

    database = tmp_path / "catalog.sqlite"
    result = ingest_pdf(PDF, MANIFEST, database)
    assert result["xfa_field_count"] == 360

    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT input_type, printed_identifier, identifier_kind, accessible_label "
            "FROM xfa_fields WHERE field_name = 'Field_011' LIMIT 1"
        ).fetchone()
    assert row == ("text", "011", "line", "Line 011. Address of head office.")


def test_t1_and_t2_store_dataset_path_candidates_without_claiming_binding(tmp_path):
    from test_t2_ingest import MANIFEST, PDF

    database = tmp_path / "catalog.sqlite"
    t2_result = ingest_pdf(PDF, MANIFEST, database)
    t1_manifest = json.loads(
        (ROOT / "data/sources/t1-ontario/5006-r-fill-25e.manifest.json").read_text()
    )
    t1_result = ingest_pdf(
        ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf", t1_manifest, database
    )
    t1_fr_manifest = json.loads(
        (ROOT / "data/sources/t1-ontario/5006-r-fill-25f.manifest.json").read_text()
    )
    t1_fr_result = ingest_pdf(
        ROOT / "data/sources/t1-ontario/5006-r-fill-25f.pdf", t1_fr_manifest, database
    )
    with sqlite3.connect(database) as db:
        t2_binding = db.execute(
            "SELECT dataset_path_candidate, dataset_match_status FROM xfa_fields "
            "WHERE sha256=? AND field_name='Field_011'",
            (t2_result["sha256"],),
        ).fetchone()
        t1_present = db.execute(
            "SELECT dataset_path_candidate, dataset_match_status FROM xfa_fields "
            "WHERE sha256=? AND field_name='Line_10130_Amount'",
            (t1_result["sha256"],),
        ).fetchone()
        t1_absent = db.execute(
            "SELECT dataset_path_candidate, dataset_match_status FROM xfa_fields "
            "WHERE sha256=? AND field_name='Line_10100_Amount'",
            (t1_result["sha256"],),
        ).fetchone()
        t1_fr_mapping = db.execute(
            "SELECT dataset_path_candidate, dataset_match_status FROM xfa_fields "
            "WHERE sha256=? AND field_name='Line_10130_Amount'",
            (t1_fr_result["sha256"],),
        ).fetchone()

    assert t2_binding == (
        "form1.Page1.ID_Sub.Left_sub.Field_011",
        "unique_name_candidate",
    )
    assert t1_present == ("form1.Line10130.Line_10130_Amount", "unique_name_candidate")
    assert t1_absent == (None, "explicit_no_bind")
    assert t1_fr_mapping == (None, "explicit_no_bind")


def test_catalog_initialization_adds_dataset_candidate_columns_to_existing_schema(tmp_path):
    database = tmp_path / "existing.sqlite"
    with sqlite3.connect(database) as db:
        db.execute(
            "CREATE TABLE xfa_fields (sha256 TEXT, template_path TEXT, field_name TEXT, "
            "input_type TEXT, printed_identifier TEXT, identifier_kind TEXT, accessible_label TEXT, "
            "max_length INTEGER, bind_match TEXT, bind_ref TEXT, access TEXT, "
            "PRIMARY KEY(sha256, template_path))"
        )
        db.execute("CREATE TABLE artifacts (sha256 TEXT PRIMARY KEY, source_url TEXT)")
        db.execute(
            "CREATE TABLE rule_localizations (rule_id TEXT, language TEXT, sha256 TEXT, "
            "source_page_index INTEGER NOT NULL, rule_text TEXT NOT NULL, condition_text TEXT, "
            "localization_status TEXT NOT NULL, PRIMARY KEY(rule_id, language, sha256))"
        )
        from cra_forms.ingest import _initialize

        _initialize(db)
        columns = {row[1] for row in db.execute("PRAGMA table_info(xfa_fields)")}
        artifact_columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
        rule_localization_columns = {
            row[1] for row in db.execute("PRAGMA table_info(rule_localizations)")
        }

    assert {"dataset_path_candidate", "dataset_match_status", "accessible_label_method"} <= columns
    assert {"fill_instruction_candidate", "instruction_extraction_method"} <= columns
    assert "xfa_template_sha256" in artifact_columns
    assert "source_template_path" in rule_localization_columns


def test_ontario_t1_return_line_descriptions_are_localized_and_typed(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for suffix in ("e", "f"):
        t4_manifest = json.loads((ROOT / f"data/sources/t4/t4-fill-25{suffix}.manifest.json").read_text())
        t4_pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
        ingest_pdf(t4_pdf, t4_manifest, database)

    manifests = []
    for suffix in ("e", "f"):
        manifest_path = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json"
        manifest = json.loads(manifest_path.read_text())
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        result = ingest_pdf(pdf, manifest, database)
        assert result["page_count"] == 8
        assert result["xfa_field_count"] == 300
        manifests.append((manifest["language"], result["sha256"]))

    with sqlite3.connect(database) as db:
        labels = {
            language: (input_type, label)
            for language, input_type, label in db.execute(
                "SELECT a.language, x.input_type, x.accessible_label "
                "FROM xfa_fields x JOIN artifacts a USING(sha256) "
                "WHERE x.field_name='Line_10100_Amount'"
            )
        }
        assert db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 4
        assert db.execute("SELECT language FROM form_localizations WHERE form_id='5006-R' ORDER BY language").fetchall() == [("en",), ("fr",)]
        assert db.execute(
            "SELECT form_id, family, role FROM forms ORDER BY form_id"
        ).fetchall() == [
            ("5006-R", "T1", "return"),
            ("T4", "T1", "supporting_input"),
        ]
        line_fields = db.execute(
            "SELECT field_name, printed_identifier, identifier_kind FROM xfa_fields "
            "WHERE sha256 IN (?, ?) AND field_name IN ('Line_10100_Amount', 'Line_10100_Amount')",
            tuple(digest for _, digest in manifests),
        ).fetchall()
        assert line_fields == [
            ("Line_10100_Amount", "10100", "line"),
            ("Line_10100_Amount", "10100", "line"),
        ]
        crosswalks = db.execute(
            "SELECT r.language, r.source_identifier, r.target_form_id, r.target_identifier, "
            "r.evidence_text, tf.accessible_label FROM field_references r "
            "JOIN artifacts ta ON ta.language=r.language "
            "JOIN editions te ON te.edition_id=ta.edition_id AND te.form_id=r.target_form_id "
            "JOIN xfa_fields tf ON tf.sha256=ta.sha256 AND tf.printed_identifier=r.target_identifier "
            "AND tf.identifier_kind='box' WHERE r.source_identifier='10100' "
            "ORDER BY r.language, tf.accessible_label"
        ).fetchall()
        assert [(r[0], r[1], r[2], r[3]) for r in crosswalks] == [
            ("en", "10100", "T4", "14"),
            ("en", "10100", "T4", "14"),
            ("fr", "10100", "T4", "14"),
            ("fr", "10100", "T4", "14"),
        ]
        assert all("T4" in r[4] for r in crosswalks)
        assert [r[5] for r in crosswalks] == [
            "Slip 1. Box 14. Employment income.",
            "Slip 2. Box 14. Employment income.",
            "Feuillet 1. Case 14. Revenus d'emploi.",
            "Feuillet 2. Case 14. Revenus d'emploi.",
        ]
    described = subprocess.run(
        [
            sys.executable,
            "-m",
            "cra_forms",
            "describe",
            "--form",
            "5006-R",
            "--edition",
            "5006-R-2025-Ontario",
            "--language",
            "en",
            "--database",
            str(database),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert described.returncode == 0, described.stderr
    catalog_view = json.loads(described.stdout)
    assert catalog_view["form"]["role"] == "return"
    assert catalog_view["artifacts"][0]["read_status"] == "supported"
    assert catalog_view["artifacts"][0]["fill_status"] == "supported"
    assert any(
        field["printed_identifier"] == "10100"
        and field["input_type"] == "decimal"
        and "Box 14 of all T4 slips" in field["accessible_label"]
        for field in catalog_view["artifacts"][0]["fields"]
    )
    assert any(
        field["field_name"] == "Line_10130_Amount"
        and field["dataset_path_candidate"] == "form1.Line10130.Line_10130_Amount"
        and field["dataset_match_status"] == "unique_name_candidate"
        for field in catalog_view["artifacts"][0]["fields"]
    )
    assert any(
        ref["target_form_id"] == "T4" and ref["target_identifier"] == "14"
        for ref in catalog_view["artifacts"][0]["field_references"]
    )

    assert labels["en"] == ("decimal", "Line 10100. Line 1. Employment income. Box 14 of all T4 slips.")
    assert labels["fr"] == ("decimal", "Ligne 10100. Ligne 1. Revenus d'emploi. Case 14 de tous les feuillets T4.")
    assert len({digest for _, digest in manifests}) == 2
