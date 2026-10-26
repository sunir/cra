"""Field labels that name supporting CRA documents remain bilingual written rules."""

import json
import sqlite3
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]
EDITION = "5006-R-2025-Ontario"
FIXTURES = {
    "en": ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-ontario/5006-r-fill-25f.pdf",
}


def test_t1_document_instructions_link_bilingually_to_schedules_and_ontario_return(tmp_path):
    database = tmp_path / "t1-document-rules.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
    english_pdf = FIXTURES["en"]
    english_manifest = json.loads(
        english_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(english_pdf, english_manifest, database)

    expected = {"20800": "5000-S7", "20805": "5000-S15", "42800": "5006-C"}
    rule_ids_by_language = {"en": {}, "fr": {}}
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        for line, target_form_id in expected.items():
            field_id = f"5006-R:{EDITION}:line:{line}:0:decimal"
            for language in ("en", "fr"):
                rows = db.execute(
                    "SELECT r.rule_id, r.rule_kind, r.logic_status, r.extraction_method, "
                    "rl.rule_text, rl.source_page_index, rl.source_template_path, "
                    "ft.relationship AS field_relationship, rt.target_form_id_candidate "
                    "FROM rules r JOIN rule_localizations rl USING(rule_id) "
                    "JOIN rule_field_targets ft USING(rule_id) "
                    "JOIN rule_targets rt USING(rule_id) "
                    "WHERE r.form_id='5006-R' AND r.edition_id=? "
                    "AND r.rule_kind='document_instruction' AND rl.language=? "
                    "AND ft.target_sha256=rl.sha256 AND ft.field_id=?",
                    (EDITION, language, field_id),
                ).fetchall()
                assert rows
                assert {row["target_form_id_candidate"] for row in rows} == {target_form_id}
                assert len({row["rule_id"] for row in rows}) == 1
                assert all(row["logic_status"] == "written_only" for row in rows)
                assert all(row["field_relationship"] == "applies_to_field" for row in rows)
                assert all(row["source_page_index"] is not None for row in rows)
                assert all(row["source_template_path"] for row in rows)
                assert all(row["rule_text"] for row in rows)
                rule_ids_by_language[language][line] = rows[0]["rule_id"]

    assert rule_ids_by_language["en"] == rule_ids_by_language["fr"]
    for language in ("en", "fr"):
        contract = describe_form(database, "5006-R", language, EDITION)
        for line, target_form_id in expected.items():
            field_id = f"5006-R:{EDITION}:line:{line}:0:decimal"
            rule = next(
                rule for rule in contract["rules"]
                if rule["rule_kind"] == "document_instruction"
                and any(target["field_id"] == field_id
                        and target["relationship"] == "applies_to_field"
                        for target in rule["field_targets"])
            )
            assert {item["target_form_id_candidate"] for item in rule["targets"]} == {
                target_form_id
            }


def test_t1_receipt_instruction_is_preserved_without_inventing_a_form_target(tmp_path):
    database = tmp_path / "t1-receipt-instruction.sqlite"
    pdf = FIXTURES["en"]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)

    contract = describe_form(database, "5006-R", "en", EDITION)
    field_id = f"5006-R:{EDITION}:line:40900:0:decimal"
    rule = next(
        rule for rule in contract["rules"]
        if rule["rule_kind"] == "supporting_document_instruction"
        and any(target["field_id"] == field_id for target in rule["field_targets"])
    )
    assert rule["logic_status"] == "written_only"
    assert "Attach receipts" in rule["rule_text"]
    assert rule["targets"] == []


def test_t1_foreign_property_yes_rule_targets_choice_field_and_form_bilingually(tmp_path):
    database = tmp_path / "t1-foreign-property-rule.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    field_id = f"5006-R:{EDITION}:line:26600:0:enum"
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        for language, condition in (("en", "If yes"), ("fr", "Si oui")):
            rows = db.execute(
                "SELECT DISTINCT r.rule_id, r.logic_status, rl.condition_text, "
                "ft.field_id, ft.relationship, rt.target_form_id_candidate, "
                "rt.relationship AS form_relationship, rl.source_template_path "
                "FROM rules r JOIN rule_localizations rl USING(rule_id) "
                "JOIN rule_field_targets ft USING(rule_id) JOIN rule_targets rt USING(rule_id) "
                "WHERE r.form_id='5006-R' AND r.edition_id=? "
                "AND r.rule_kind='conditional_document_instruction' "
                "AND rl.language=? AND ft.field_id=? "
                "AND rt.target_form_id_candidate='T1135'",
                (EDITION, language, field_id),
            ).fetchall()
            assert len(rows) == 1
            assert rows[0]["logic_status"] == "written_only"
            assert rows[0]["condition_text"].startswith(condition)
            assert rows[0]["relationship"] == "condition_field"
            assert rows[0]["form_relationship"] == "document_instruction"
            assert ".Option1." in rows[0]["source_template_path"]
