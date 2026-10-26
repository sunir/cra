import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.bilingual_pdf_rules import (
    suggest_bilingual_pdf_rule_index_pairs, suggest_bilingual_pdf_rule_pairs,
)
from cra_forms.bilingual_pdf_rule_review import review_bilingual_pdf_rule_pairs
from cra_forms.generic_intake import _ensure_schema
from cra_forms.intake_coverage import intake_coverage_report


def _database(path):
    en_hash, fr_hash = "a" * 64, "b" * 64
    with sqlite3.connect(path) as db:
        _ensure_schema(db)
        for digest, language in ((en_hash, "en"), (fr_hash, "fr")):
            db.execute(
                "INSERT INTO intake_documents(sha256,source_path,source_form_id,source_language,byte_size,"
                "detected_language,page_count,acroform_field_count,widget_count,has_xfa) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (digest, f"{language}.pdf", "TEST", language, 1, language, 1, 0, 0, 0),
            )
        db.execute(
            "INSERT INTO intake_documents(sha256,source_path,source_form_id,source_language,byte_size,"
            "detected_language,page_count,acroform_field_count,widget_count,has_xfa) "
            "VALUES(?,?,?,'en',1,'en',1,0,0,0)",
            ("c" * 64, "missing-fr.pdf", "MISSING"),
        )
        rows = [
            (en_hash, "en", "en-unique", 0, "Enter amount on line 15000.", ["15000"]),
            (fr_hash, "fr", "fr-unique", 0, "Inscrivez le montant à la ligne 15000.", ["15000"]),
            (en_hash, "en", "en-ambiguous-1", 1, "Use line 23600.", ["23600"]),
            (en_hash, "en", "en-ambiguous-2", 2, "Report line 23600.", ["23600"]),
            (fr_hash, "fr", "fr-ambiguous", 1, "Utilisez la ligne 23600.", ["23600"]),
            (en_hash, "en", "en-unreferenced", 3, "Complete this section.", []),
        ]
        for digest, language, candidate_id, page, text, identifiers in rows:
            db.execute(
                "INSERT INTO intake_text_spans(sha256,page_index,span_index,extraction_method,"
                "x0,y0,x1,y1,text) VALUES(?,?,0,'embedded_text',0,0,1,1,?)",
                (digest, page, text),
            )
            db.execute(
                "INSERT INTO intake_pdf_rule_candidates(sha256,page_index,span_index,candidate_id,"
                "language,text,kind_candidate,extraction_method,review_status,logic_status) "
                "VALUES(?,?,0,?,?,?,'form_instruction','test','review_required','text_only')",
                (digest, page, candidate_id, language, text),
            )
            db.execute(
                "INSERT INTO intake_pdf_rule_candidate_evidence(sha256,candidate_id,source_order,"
                "page_index,span_index) VALUES(?,?,0,?,0)",
                (digest, candidate_id, page),
            )
            target_candidate_id = f"field-{language}"
            if candidate_id.endswith("unique"):
                db.execute(
                    "INSERT INTO intake_field_candidates(sha256,candidate_id,source_kind,source_index,"
                    "source_ref,semantic_key_candidate,occurrence_candidate,value_type_candidate,"
                    "printed_identifier,identifier_kind,pdf_binding_status) "
                    "VALUES(?,?,'xfa',0,'$.Line','line_15000',0,'decimal','15000','line','bound')",
                    (digest, target_candidate_id),
                )
                db.execute(
                    "INSERT INTO intake_field_localizations(sha256,candidate_id,language,"
                    "description_candidate,description_method) VALUES(?,?,?,?,'test')",
                    (digest, target_candidate_id, language, f"Localized line 15000 {language}"),
                )
            if identifiers:
                db.execute(
                    "INSERT INTO intake_pdf_rule_references(sha256,candidate_id,reference_index,"
                    "kind_candidate,mention_text,identifiers_json,relation_candidate,extraction_method,"
                    "review_status,resolution_status,role_candidate,role_method) "
                    "VALUES(?,?,0,'line',?,?, 'single','test','review_required','unresolved',"
                    "'unspecified','test')",
                    (digest, candidate_id, identifiers[0], json.dumps(identifiers)),
                )
                if candidate_id.endswith("unique"):
                    db.execute(
                        "INSERT INTO intake_pdf_rule_reference_matches(sha256,rule_candidate_id,"
                        "reference_index,identifier_index,kind_candidate,identifier,field_candidate_id,"
                        "match_method,review_status,target_status) "
                        "VALUES(?,?,0,0,'line',?,?, 'same_document_exact_printed_identifier_v1',"
                        "'review_required','unresolved')",
                        (digest, candidate_id, identifiers[0], target_candidate_id),
                    )
                    db.execute(
                        "INSERT INTO intake_pdf_rule_references(sha256,candidate_id,reference_index,"
                        "kind_candidate,mention_text,identifiers_json,relation_candidate,extraction_method,"
                        "review_status,resolution_status,role_candidate,role_method) "
                        "VALUES(?,?,1,'line','line 100','[\"100\"]','single','test',"
                        "'review_required','unresolved','source','test')",
                        (digest, candidate_id),
                    )
                    db.execute(
                        "INSERT INTO intake_pdf_rule_reference_source_destination_links(sha256,"
                        "rule_candidate_id,relation_index,source_reference_index,destination_reference_index,"
                        "relation_candidate,relation_method,review_status,resolution_status) "
                        "VALUES(?,?,0,1,0,'source_to_destination','test','review_required','unresolved')",
                        (digest, candidate_id),
                    )
                    db.execute(
                        "INSERT INTO intake_pdf_rule_field_phrases(sha256,rule_candidate_id,phrase_index,"
                        "phrase_text,normalized_phrase,role_candidate,role_method,extraction_method,review_status) "
                        "VALUES(?,?,0,'amount P','amountp','destination','test','test','review_required')",
                        (digest, candidate_id),
                    )
                    db.execute(
                        "INSERT INTO intake_pdf_rule_field_phrase_matches(sha256,rule_candidate_id,"
                        "phrase_index,field_candidate_id,match_method,review_status,target_status) "
                        "VALUES(?,?,0,?,'same_document_exact_amount_letter_path_leaf_v1',"
                        "'review_required','unresolved')",
                        (digest, candidate_id, target_candidate_id),
                    )
                    db.execute(
                        "INSERT INTO intake_pdf_rule_source_destination_links(sha256,rule_candidate_id,"
                        "relation_index,source_reference_index,destination_phrase_index,relation_candidate,"
                        "relation_method,review_status,resolution_status) "
                        "VALUES(?,?,0,0,0,'source_to_destination','test','review_required','unresolved')",
                        (digest, candidate_id),
                    )
    return en_hash, fr_hash


def test_pairs_unique_exact_reference_signatures_and_persists_review_only(tmp_path):
    database = tmp_path / "intake.sqlite"
    en_hash, fr_hash = _database(database)

    result = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)
    schema = json.loads((Path(__file__).parents[1]
                         / "cra_forms/schemas/bilingual-pdf-rule-pairs.schema.json")
                        .read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(result)

    assert result["counts"] == {
        "english_rule_candidates": 4,
        "french_rule_candidates": 2,
        "paired_candidates": 1,
        "unpaired_english_candidates": 3,
        "unpaired_french_candidates": 1,
        "ambiguous_signatures": 1,
        "english_field_match_candidates": 1,
        "french_field_match_candidates": 1,
        "paired_rules_with_field_candidates_both_languages": 1,
    }
    pair = result["pairs"][0]
    assert pair["english"]["text"] == "Enter amount on line 15000."
    assert pair["french"]["text"] == "Inscrivez le montant à la ligne 15000."
    assert pair["english"]["bbox"] == [0.0, 0.0, 1.0, 1.0]
    assert pair["french"]["source_spans"][0]["text"] == pair["french"]["text"]
    en_reference = pair["english"]["printed_reference_candidates"][0]
    assert en_reference["role_candidate"] == "unspecified"
    assert en_reference["field_match_candidates"][0]["field_candidate_id"] == "field-en"
    assert en_reference["field_match_candidates"][0]["target_status"] == "unresolved"
    assert pair["english"]["field_phrase_candidates"][0]["phrase_text"] == "amount P"
    assert pair["english"]["field_phrase_candidates"][0]["field_match_candidates"][0]["target_status"] == "unresolved"
    assert pair["english"]["source_destination_links"]["reference_to_reference"][0]["resolution_status"] == "unresolved"
    assert pair["english"]["source_destination_links"]["reference_to_phrase"][0]["resolution_status"] == "unresolved"
    assert pair["review_status"] == "review_required"
    assert pair["logic_status"] == "text_only"
    assert pair["semantic_equivalence"] is False
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT english_candidate_id,french_candidate_id,review_status,logic_status "
            "FROM intake_bilingual_pdf_rule_pairs_v2",
        ).fetchall()
    assert rows == [("en-unique", "fr-unique", "review_required", "text_only")]
    with sqlite3.connect(database) as db:
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_pairs(english_sha256,french_sha256,"
            "english_candidate_id,french_candidate_id,reference_signature_json,match_method,"
            "review_status,logic_status) VALUES(?,?, 'en-unique','fr-unique','[]',"
            "'exact_reference_signature_v1','review_required','text_only')",
            (en_hash, fr_hash),
        )

    replay = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)
    assert replay["pairs"] == result["pairs"]
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_bilingual_pdf_rule_pairs_v2").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM intake_bilingual_pdf_rule_pairs").fetchone()[0] == 1
    coverage = intake_coverage_report(database)["bilingual_pdf_rule_pairs"]
    assert coverage == {
        "historical_v1_pair_record_count": 1,
        "v2_pair_record_count": 1,
        "v2_form_count": 1,
        "v2_pairs_by_form": {"TEST": 1},
        "v2_by_review_status": {"review_required": 1},
        "v2_by_logic_status": {"text_only": 1},
        "v2_review_event_count": 0,
        "v2_reviewed_form_count": 0,
        "v2_review_events_by_decision": {},
        "v2_review_events_by_form": {},
        "v2_reviewed_pair_count": 0,
        "v2_pairs_without_review_event_count": 1,
        "v2_conflicting_review_pair_count": 0,
    }


def test_rejects_same_or_mislabeled_pdf_hash(tmp_path):
    database = tmp_path / "intake.sqlite"
    en_hash, fr_hash = _database(database)
    with pytest.raises(ValueError, match="different"):
        suggest_bilingual_pdf_rule_pairs(database, en_hash, en_hash)
    with pytest.raises(ValueError, match="not catalogued as en"):
        suggest_bilingual_pdf_rule_pairs(database, fr_hash, en_hash)


def test_index_batch_pairs_selected_form_and_reports_missing_language(tmp_path):
    database = tmp_path / "intake.sqlite"
    _database(database)

    result = suggest_bilingual_pdf_rule_index_pairs(
        database, form_ids=["TEST", "MISSING", "ABSENT"],
    )
    batch_schema = json.loads((Path(__file__).parents[1]
                               / "cra_forms/schemas/bilingual-pdf-rule-index-pairs.schema.json")
                              .read_text(encoding="utf-8"))
    Draft202012Validator(batch_schema).validate(result)
    pair_schema = json.loads((Path(__file__).parents[1]
                              / "cra_forms/schemas/bilingual-pdf-rule-pairs.schema.json")
                             .read_text(encoding="utf-8"))
    paired_report = {key: value for key, value in result["forms"][0].items()
                     if key not in {"form_id", "status"}}
    Draft202012Validator(pair_schema).validate(paired_report)

    assert result["counts"] == {
        "forms_selected": 3,
        "forms_paired": 1,
        "forms_missing_language_pdf": 2,
        "forms_ambiguous_language_pdfs": 0,
        "rule_pairs": 1,
        "english_field_match_candidates": 1,
        "french_field_match_candidates": 1,
        "paired_rules_with_field_candidates_both_languages": 1,
    }
    assert [item["status"] for item in result["forms"]] == [
        "paired", "missing_language_pdf", "missing_language_pdf",
    ]
    with pytest.raises(ValueError, match="form-id"):
        suggest_bilingual_pdf_rule_index_pairs(database)


def test_v2_signature_requires_matching_reference_roles_and_grouping(tmp_path):
    database = tmp_path / "intake.sqlite"
    en_hash, fr_hash = _database(database)

    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_pdf_rule_references SET role_candidate='destination' "
            "WHERE sha256=? AND candidate_id='fr-unique' AND reference_index=1",
            (fr_hash,),
        )
    role_mismatch = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)
    assert role_mismatch["counts"]["paired_candidates"] == 0

    with sqlite3.connect(database) as db:
        db.execute(
            "DELETE FROM intake_pdf_rule_reference_source_destination_links "
            "WHERE sha256=? AND rule_candidate_id='fr-unique'",
            (fr_hash,),
        )
        db.execute(
            "UPDATE intake_pdf_rule_references SET role_candidate='unspecified',"
            "relation_candidate='list',identifiers_json='[\"15000\",\"100\"]' "
            "WHERE sha256=? AND candidate_id='fr-unique' AND reference_index=0",
            (fr_hash,),
        )
        db.execute(
            "DELETE FROM intake_pdf_rule_references WHERE sha256=? AND candidate_id='fr-unique' "
            "AND reference_index=1",
            (fr_hash,),
        )
    grouped_mismatch = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)
    assert grouped_mismatch["counts"]["paired_candidates"] == 0


def test_review_decisions_are_hash_pinned_append_only_and_never_executable(tmp_path):
    database = tmp_path / "intake.sqlite"
    en_hash, fr_hash = _database(database)
    pair = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)["pairs"][0]
    request = {
        "schema_version": "1",
        "source_hashes": {"en": en_hash, "fr": fr_hash},
        "reviewer_id": "test-agent",
        "decisions": [{
            "english_candidate_id": pair["english_candidate_id"],
            "french_candidate_id": pair["french_candidate_id"],
            "decision": "confirmed_equivalent",
            "rationale": "Reviewed localized text and matching printed references.",
        }],
    }
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps(request), encoding="utf-8")

    result = review_bilingual_pdf_rule_pairs(database, review_path)
    result_schema = json.loads((Path(__file__).parents[1]
                                / "cra_forms/schemas/bilingual-pdf-rule-review-result.schema.json")
                               .read_text(encoding="utf-8"))
    Draft202012Validator(result_schema).validate(result)
    assert result["persisted_now_count"] == 1
    assert result["logic_status"] == "text_only"
    assert result["applicable_to_ingest"] is False
    assert result["decisions"][0]["decision"] == "confirmed_equivalent"
    replay = review_bilingual_pdf_rule_pairs(database, review_path)
    assert replay["persisted_now_count"] == 0
    assert replay["already_recorded_count"] == 1

    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT decision,reviewer_id,logic_status,applicable_to_ingest "
            "FROM intake_bilingual_pdf_rule_reviews",
        ).fetchone()
    assert row == ("confirmed_equivalent", "test-agent", "text_only", 0)
    reviewed_once = intake_coverage_report(database)["bilingual_pdf_rule_pairs"]
    assert reviewed_once["v2_reviewed_pair_count"] == 1
    assert reviewed_once["v2_pairs_without_review_event_count"] == 0
    assert reviewed_once["v2_conflicting_review_pair_count"] == 0

    # A later, disagreeing reviewer decision is retained as a second event.
    request["reviewer_id"] = "second-agent"
    request["decisions"][0]["decision"] = "not_equivalent"
    review_path.write_text(json.dumps(request), encoding="utf-8")
    later = review_bilingual_pdf_rule_pairs(database, review_path)
    assert later["persisted_now_count"] == 1
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_bilingual_pdf_rule_reviews").fetchone()[0] == 2
    coverage = intake_coverage_report(database)["bilingual_pdf_rule_pairs"]
    assert coverage["v2_review_event_count"] == 2
    assert coverage["v2_reviewed_form_count"] == 1
    assert coverage["v2_review_events_by_decision"] == {
        "confirmed_equivalent": 1, "not_equivalent": 1,
    }
    assert coverage["v2_review_events_by_form"] == {"TEST": 2}
    assert coverage["v2_reviewed_pair_count"] == 1
    assert coverage["v2_pairs_without_review_event_count"] == 0
    assert coverage["v2_conflicting_review_pair_count"] == 1


def test_review_request_rejects_unknown_pair_atomically(tmp_path):
    database = tmp_path / "intake.sqlite"
    en_hash, fr_hash = _database(database)
    pair = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)["pairs"][0]
    request = {
        "schema_version": "1", "source_hashes": {"en": en_hash, "fr": fr_hash},
        "reviewer_id": "test-agent", "decisions": [
            {"english_candidate_id": pair["english_candidate_id"],
             "french_candidate_id": pair["french_candidate_id"], "decision": "defer"},
            {"english_candidate_id": "unknown", "french_candidate_id": "unknown",
             "decision": "confirmed_equivalent"},
        ],
    }
    review_path = tmp_path / "bad-review.json"
    review_path.write_text(json.dumps(request), encoding="utf-8")
    with pytest.raises(ValueError, match="does not identify a persisted"):
        review_bilingual_pdf_rule_pairs(database, review_path)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_bilingual_pdf_rule_reviews").fetchone()[0] == 0


def test_public_cli_persists_bilingual_rule_review(tmp_path):
    database = tmp_path / "intake.sqlite"
    en_hash, fr_hash = _database(database)
    pair = suggest_bilingual_pdf_rule_pairs(database, en_hash, fr_hash)["pairs"][0]
    review = tmp_path / "review.json"
    review.write_text(json.dumps({
        "schema_version": "1",
        "source_hashes": {"en": en_hash, "fr": fr_hash},
        "reviewer_id": "cli-reviewer",
        "decisions": [{
            "english_candidate_id": pair["english_candidate_id"],
            "french_candidate_id": pair["french_candidate_id"],
            "decision": "defer",
            "rationale": "Needs human comparison.",
        }],
    }), encoding="utf-8")
    output = tmp_path / "result.json"
    root = Path(__file__).parents[1]
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-bilingual-pdf-rule-pairs",
         "--database", str(database), "--review", str(review), "--output", str(output)],
        cwd=root, capture_output=True, text=True,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(output.read_text(encoding="utf-8"))
    schema = json.loads((root / "cra_forms/schemas/bilingual-pdf-rule-review-result.schema.json")
                        .read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(result)
    assert result["persisted_now_count"] == 1
    assert result["decisions_by_status"] == {"defer": 1}
