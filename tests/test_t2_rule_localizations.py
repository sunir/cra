"""Written rules must reflect tax-form instructions, not incidental French words."""

import json
import sqlite3
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]
EDITION = "T2-2025-and-later-2026-05-04"
FIXTURES = {
    "en": ROOT / "data/sources/t2/t2-fill-26e.pdf",
    "fr": ROOT / "data/sources/t2/t2-fill-26f.pdf",
}


def test_t2_written_rule_extraction_avoids_natural_language_false_arithmetic(tmp_path):
    database = tmp_path / "t2-rule-localizations.sqlite"
    contracts = {}
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        contracts[language] = describe_form(database, "T2", language, EDITION)

    incidental_plus_minus_lines = {"151", "166", "173", "180", "205", "294", "580", "750"}
    bilingual_calculation_fields = {
        f"T2:{EDITION}:amount_code:Q:0:decimal",
        f"T2:{EDITION}:field_key:refundable_dividend_amount_L:0:decimal",
        f"T2:{EDITION}:field_key:refundable_dividend_line_530:0:decimal",
        f"T2:{EDITION}:field_key:refundable_dividend_line_545:0:decimal",
        f"T2:{EDITION}:line:405:0:decimal",
    }
    for language, contract in contracts.items():
        false_calculations = [
            rule
            for rule in contract["rules"]
            if rule["rule_kind"] == "calculation_instruction"
            and any(target["printed_identifier"] in incidental_plus_minus_lines
                    for target in rule["field_targets"])
        ]
        assert false_calculations == []

        calculations = {
            target["field_id"]
            for rule in contract["rules"]
            if rule["rule_kind"] == "calculation_instruction"
            for target in rule["field_targets"]
        }
        assert bilingual_calculation_fields <= calculations

        line_422 = [
            rule
            for rule in contract["rules"]
            if any(target["field_id"] == f"T2:{EDITION}:line:422:0:decimal"
                   for target in rule["field_targets"])
        ]
        selection = next(rule for rule in line_422
                         if rule["rule_kind"] == "conditional_instruction")
        assert selection["logic_status"] == "written_only"
        assert selection["condition_text"] == (
            "The greater of" if language == "en" else "le plus élevé"
        )
        assert not any(rule["rule_kind"] == "calculation_instruction" for rule in line_422)


def test_t2_yes_answer_schedule_instructions_link_bilingually_to_fields_and_forms(tmp_path):
    database = tmp_path / "t2-conditional-schedule-rules.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
    english_pdf = FIXTURES["en"]
    english_manifest = json.loads(
        english_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(english_pdf, english_manifest, database)

    expected = {
        "070": {"T2SCH24"}, "071": {"T2SCH24"}, "072": {"T2SCH24"},
        "150": {"T2SCH9"}, "166": {"T5004"}, "167": {"T5013"},
        "232": {"T661"}, "233": {"T2SCH33", "T2SCH34", "T2SCH35"},
    }
    rule_ids_by_language = {"en": {}, "fr": {}}
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        for line, target_form_ids in expected.items():
            field_id = f"T2:{EDITION}:line:{line}:0:boolean"
            for language, answer in (("en", "Yes"), ("fr", "Oui")):
                rows = db.execute(
                    "SELECT r.rule_id, r.logic_status, r.extraction_method, rl.rule_text, "
                        "rl.condition_text, rl.source_page_index, rl.source_template_path, "
                        "ft.relationship AS field_relationship, "
                    "rt.target_form_id_candidate, rt.relationship AS form_relationship "
                    "FROM rules r JOIN rule_localizations rl ON rl.rule_id=r.rule_id "
                    "JOIN rule_field_targets ft ON ft.rule_id=r.rule_id "
                    "JOIN rule_targets rt ON rt.rule_id=r.rule_id "
                    "WHERE r.form_id='T2' AND r.edition_id=? "
                        "AND r.rule_kind='conditional_document_attachment' "
                        "AND r.extraction_method='accessible-label-document-attachment-v1' "
                        "AND rl.language=? AND rl.sha256=(SELECT sha256 FROM artifacts "
                        "WHERE edition_id=? AND language=?) "
                        "AND ft.target_sha256=rl.sha256 AND ft.field_id=?",
                    (EDITION, language, EDITION, language, field_id),
                ).fetchall()
                # The same semantic rule can retain evidence from both a
                # parent XFA field and its labeled option child.
                assert len({row["rule_id"] for row in rows}) == len(target_form_ids)
                assert {row["target_form_id_candidate"] for row in rows} == {
                    target_form_id for target_form_id in target_form_ids
                }
                assert all(row["logic_status"] == "written_only" for row in rows)
                assert all(row["field_relationship"] == "condition_field" for row in rows)
                assert all(row["form_relationship"] == "conditional_attachment" for row in rows)
                assert all(row["condition_text"] == answer for row in rows)
                assert all(isinstance(row["source_page_index"], int)
                           and row["source_page_index"] >= 0 for row in rows)
                assert all(row["source_template_path"] for row in rows)
                assert all("attach" in row["rule_text"].lower()
                           or "joignez" in row["rule_text"].lower() for row in rows)
                rule_ids_by_language[language][line] = {row["rule_id"] for row in rows}

        line_255 = db.execute(
            "SELECT rl.language FROM rules r JOIN rule_localizations rl USING(rule_id) "
            "JOIN rule_field_targets ft USING(rule_id) JOIN rule_targets rt USING(rule_id) "
            "WHERE r.form_id='T2' AND r.edition_id=? "
            "AND r.rule_kind='conditional_document_attachment' "
            "AND ft.field_id=? AND rt.target_form_id_candidate='T2SCH92'",
            (EDITION, f"T2:{EDITION}:line:255:0:boolean"),
        ).fetchall()
        assert {row[0] for row in line_255} == {"en"}

    assert rule_ids_by_language["en"] == rule_ids_by_language["fr"]
    for language, expected_answer in (("en", "Yes"), ("fr", "Oui")):
        contract = describe_form(database, "T2", language, EDITION)
        for line, target_form_ids in expected.items():
            field_id = f"T2:{EDITION}:line:{line}:0:boolean"
            rules = [
                rule for rule in contract["rules"]
                if rule["rule_kind"] == "conditional_document_attachment"
                and any(target["field_id"] == field_id
                        and target["relationship"] == "condition_field"
                        for target in rule["field_targets"])
            ]
            assert len(rules) == len(target_form_ids)
            for rule in rules:
                assert rule["condition_text"] == expected_answer
                assert rule["logic_status"] == "written_only"
                assert {
                    target["target_form_id_candidate"] for target in rule["targets"]
                } <= target_form_ids


def test_t2_non_boolean_conditional_document_instructions_keep_bilingual_conditions(tmp_path):
    database = tmp_path / "t2-conditional-document-instructions.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    expected = {
        "081": ("T2SCH97", "If corporation is not a resident of Canada",
                "Si la société n'est pas résidente du Canada"),
        "750": ("T2SCH5", "If more than one jurisdiction", "S'il y en a plus d'une"),
    }
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        for line, (target_form, english_condition, french_condition) in expected.items():
            field_id = f"T2:{EDITION}:line:{line}:0:text"
            for language, expected_condition in (("en", english_condition), ("fr", french_condition)):
                rows = db.execute(
                    "SELECT r.rule_id, r.logic_status, rl.condition_text, rl.rule_text, "
                    "ft.relationship AS field_relationship, rt.target_form_id_candidate "
                    "FROM rules r JOIN rule_localizations rl USING(rule_id) "
                    "JOIN rule_field_targets ft USING(rule_id) JOIN rule_targets rt USING(rule_id) "
                    "WHERE r.form_id='T2' AND r.edition_id=? "
                    "AND r.rule_kind='conditional_document_instruction' "
                    "AND rl.language=? AND ft.target_sha256=rl.sha256 AND ft.field_id=?",
                    (EDITION, language, field_id),
                ).fetchall()
                assert len(rows) == 1
                assert rows[0]["target_form_id_candidate"] == target_form
                assert rows[0]["logic_status"] == "written_only"
                assert rows[0]["field_relationship"] == "applies_to_field"
                assert rows[0]["condition_text"].startswith(expected_condition)
                assert rows[0]["rule_text"]
