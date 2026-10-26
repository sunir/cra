"""Review-only bilingual pairing for extracted PDF rule text."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from .generic_intake import _ensure_schema


def _load_rules(db: sqlite3.Connection, digest: str, expected_language: str) -> list[dict[str, Any]]:
    document = db.execute(
        "SELECT source_language FROM intake_documents WHERE sha256=?", (digest,),
    ).fetchone()
    if document is None:
        raise ValueError(f"unknown intake PDF hash: {digest}")
    if document[0] != expected_language:
        raise ValueError(f"PDF {digest} is not catalogued as {expected_language}")
    rules = []
    for row in db.execute(
        "SELECT candidate_id,page_index,language,text,kind_candidate "
        "FROM intake_pdf_rule_candidates WHERE sha256=? ORDER BY page_index,candidate_id",
        (digest,),
    ):
        references = []
        reference_signature = []
        for ref in db.execute(
            "SELECT reference_index,kind_candidate,mention_text,identifiers_json,relation_candidate,"
            "role_candidate,role_method,extraction_method,review_status,resolution_status "
            "FROM intake_pdf_rule_references "
            "WHERE sha256=? AND candidate_id=? ORDER BY reference_index",
            (digest, row[0]),
        ):
            identifiers = json.loads(ref[3])
            if not isinstance(identifiers, list):
                continue
            reference_signature.append((
                str(ref[1]), str(ref[4]), str(ref[5]), tuple(str(identifier) for identifier in identifiers),
            ))
            matches = []
            for match in db.execute(
                "SELECT m.identifier,m.field_candidate_id,m.match_method,m.review_status,"
                "m.target_status,c.source_kind,c.source_index,c.source_ref,c.semantic_key_candidate,"
                "c.occurrence_candidate,c.value_type_candidate,c.access_candidate,c.printed_identifier,"
                "l.description_candidate FROM intake_pdf_rule_reference_matches m "
                "JOIN intake_field_candidates c ON c.sha256=m.sha256 "
                "AND c.candidate_id=m.field_candidate_id "
                "LEFT JOIN intake_field_localizations l ON l.sha256=c.sha256 "
                "AND l.candidate_id=c.candidate_id AND l.language=? "
                "WHERE m.sha256=? AND m.rule_candidate_id=? AND m.reference_index=? "
                "ORDER BY m.identifier_index,m.field_candidate_id",
                (expected_language, digest, row[0], ref[0]),
            ):
                matches.append({
                    "identifier": match[0], "field_candidate_id": match[1],
                    "match_method": match[2], "review_status": match[3],
                    "target_status": match[4], "source_kind": match[5],
                    "source_index": match[6], "source_ref": match[7],
                    "semantic_key_candidate": match[8],
                    "occurrence_candidate": match[9], "value_type_candidate": match[10],
                    "access_candidate": match[11], "printed_identifier": match[12],
                    "description_candidate": match[13],
                })
            references.append({
                "reference_index": int(ref[0]), "kind_candidate": ref[1],
                "mention_text": ref[2], "identifiers": identifiers,
                "relation_candidate": ref[4], "role_candidate": ref[5],
                "role_method": ref[6], "extraction_method": ref[7],
                "review_status": ref[8], "resolution_status": ref[9],
                "field_match_candidates": matches,
            })
        field_phrases = []
        for phrase in db.execute(
            "SELECT phrase_index,phrase_text,normalized_phrase,page_index_hint,extraction_method,"
            "review_status,role_candidate,role_method FROM intake_pdf_rule_field_phrases "
            "WHERE sha256=? AND rule_candidate_id=? ORDER BY phrase_index",
            (digest, row[0]),
        ):
            matches = []
            for match in db.execute(
                "SELECT m.field_candidate_id,m.match_method,m.review_status,m.target_status,"
                "c.source_kind,c.source_index,c.source_ref,c.semantic_key_candidate,"
                "c.occurrence_candidate,c.value_type_candidate,c.access_candidate,c.printed_identifier,"
                "l.description_candidate FROM intake_pdf_rule_field_phrase_matches m "
                "JOIN intake_field_candidates c ON c.sha256=m.sha256 AND c.candidate_id=m.field_candidate_id "
                "LEFT JOIN intake_field_localizations l ON l.sha256=c.sha256 "
                "AND l.candidate_id=c.candidate_id AND l.language=? "
                "WHERE m.sha256=? AND m.rule_candidate_id=? AND m.phrase_index=? "
                "ORDER BY m.field_candidate_id",
                (expected_language, digest, row[0], phrase[0]),
            ):
                matches.append({
                    "field_candidate_id": match[0], "match_method": match[1],
                    "review_status": match[2], "target_status": match[3],
                    "source_kind": match[4], "source_index": match[5],
                    "source_ref": match[6], "semantic_key_candidate": match[7],
                    "occurrence_candidate": match[8], "value_type_candidate": match[9],
                    "access_candidate": match[10], "printed_identifier": match[11],
                    "description_candidate": match[12],
                })
            field_phrases.append({
                "phrase_index": int(phrase[0]), "phrase_text": phrase[1],
                "normalized_phrase": phrase[2], "page_index_hint": phrase[3],
                "extraction_method": phrase[4], "review_status": phrase[5],
                "role_candidate": phrase[6], "role_method": phrase[7],
                "field_match_candidates": matches,
            })
        phrase_source_destination_links = [{
            "relation_index": int(link[0]), "source_reference_index": int(link[1]),
            "destination_phrase_index": int(link[2]), "relation_candidate": link[3],
            "relation_method": link[4], "review_status": link[5],
            "resolution_status": link[6],
        } for link in db.execute(
            "SELECT relation_index,source_reference_index,destination_phrase_index,"
            "relation_candidate,relation_method,review_status,resolution_status "
            "FROM intake_pdf_rule_source_destination_links WHERE sha256=? AND rule_candidate_id=? "
            "ORDER BY relation_index", (digest, row[0]),
        )]
        reference_source_destination_links = [{
            "relation_index": int(link[0]), "source_reference_index": int(link[1]),
            "destination_reference_index": int(link[2]), "relation_candidate": link[3],
            "relation_method": link[4], "review_status": link[5],
            "resolution_status": link[6],
        } for link in db.execute(
            "SELECT relation_index,source_reference_index,destination_reference_index,"
            "relation_candidate,relation_method,review_status,resolution_status "
            "FROM intake_pdf_rule_reference_source_destination_links "
            "WHERE sha256=? AND rule_candidate_id=? ORDER BY relation_index", (digest, row[0]),
        )]
        # A signature is useful only when it contains at least one printed
        # identifier. Text similarity and page position are deliberately ignored.
        # Preserve reference grouping, list/range shape, duplicates, and the
        # extracted source/destination role. Flattening identifiers loses
        # distinctions such as "lines 100 and 150" vs two separate mentions.
        signature = tuple(sorted(reference_signature))
        source_spans = [{
            "source_order": int(span[0]), "page_index": int(span[1]),
            "span_index": int(span[2]), "extraction_method": str(span[3]),
            "bbox": [float(span[index]) for index in range(4, 8)], "text": str(span[8]),
        } for span in db.execute(
            "SELECT e.source_order,s.page_index,s.span_index,s.extraction_method,"
            "s.x0,s.y0,s.x1,s.y1,s.text FROM intake_pdf_rule_candidate_evidence e "
            "JOIN intake_text_spans s USING(sha256,page_index,span_index) "
            "WHERE e.sha256=? AND e.candidate_id=? ORDER BY e.source_order",
            (digest, row[0]),
        )]
        boxes = [span["bbox"] for span in source_spans]
        bbox = ([min(box[0] for box in boxes), min(box[1] for box in boxes),
                 max(box[2] for box in boxes), max(box[3] for box in boxes)] if boxes else None)
        rules.append({
            "candidate_id": row[0], "page_index": row[1], "language": row[2],
            "text": row[3], "kind_candidate": row[4], "signature": signature,
            "bbox": bbox, "source_spans": source_spans,
            "printed_reference_candidates": references,
            "field_phrase_candidates": field_phrases,
            "source_destination_links": {
                "reference_to_phrase": phrase_source_destination_links,
                "reference_to_reference": reference_source_destination_links,
            },
        })
    return rules


def suggest_bilingual_pdf_rule_pairs(
    database_path: str | Path, english_sha256: str, french_sha256: str,
) -> dict[str, Any]:
    """Pair rules only on unique, exact printed-reference signatures.

    The result preserves localized source text and is always review-required;
    it does not assert translation equivalence or create executable logic.
    """
    if english_sha256 == french_sha256:
        raise ValueError("English and French PDF hashes must be different")
    path = Path(database_path)
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        _ensure_schema(db)
        result = _build_and_persist_rule_pairs(db, english_sha256, french_sha256)
        db.commit()
    return result


def _build_and_persist_rule_pairs(
    db: sqlite3.Connection, english_sha256: str, french_sha256: str,
) -> dict[str, Any]:
    english = _load_rules(db, english_sha256, "en")
    french = _load_rules(db, french_sha256, "fr")
    db.execute(
        "DELETE FROM intake_bilingual_pdf_rule_pairs_v2 WHERE english_sha256=? AND french_sha256=?",
        (english_sha256, french_sha256),
    )

    def grouped(rules: list[dict[str, Any]]) -> dict[
        tuple[str, tuple[tuple[str, str, str, tuple[str, ...]], ...]], list[dict[str, Any]]
    ]:
        result: dict[
            tuple[str, tuple[tuple[str, str, str, tuple[str, ...]], ...]], list[dict[str, Any]]
        ] = defaultdict(list)
        for rule in rules:
            if rule["signature"]:
                result[(rule["kind_candidate"], rule["signature"])].append(rule)
        return result

    en_groups, fr_groups = grouped(english), grouped(french)
    pairs = []
    ambiguous_signatures = 0
    for key in sorted(set(en_groups) & set(fr_groups)):
        en_items, fr_items = en_groups[key], fr_groups[key]
        if len(en_items) != 1 or len(fr_items) != 1:
            ambiguous_signatures += 1
            continue
        en_rule, fr_rule = en_items[0], fr_items[0]
        signature = [{"kind_candidate": kind, "relation_candidate": relation,
                      "role_candidate": role, "identifiers": list(identifiers)}
                     for kind, relation, role, identifiers in key[1]]
        pair = {
            "english_candidate_id": en_rule["candidate_id"],
            "french_candidate_id": fr_rule["candidate_id"],
            "kind_candidate": key[0],
            "reference_signature": signature,
            "english": {"page_index": en_rule["page_index"], "text": en_rule["text"],
                        "bbox": en_rule["bbox"], "bbox_coordinate_space": "crop_relative_top_left_rotated_pdf_points",
                        "source_spans": en_rule["source_spans"],
                        "printed_reference_candidates": en_rule["printed_reference_candidates"],
                        "field_phrase_candidates": en_rule["field_phrase_candidates"],
                        "source_destination_links": en_rule["source_destination_links"]},
            "french": {"page_index": fr_rule["page_index"], "text": fr_rule["text"],
                       "bbox": fr_rule["bbox"], "bbox_coordinate_space": "crop_relative_top_left_rotated_pdf_points",
                       "source_spans": fr_rule["source_spans"],
                       "printed_reference_candidates": fr_rule["printed_reference_candidates"],
                       "field_phrase_candidates": fr_rule["field_phrase_candidates"],
                       "source_destination_links": fr_rule["source_destination_links"]},
            "match_method": "exact_reference_signature_v2",
            "review_status": "review_required",
            "logic_status": "text_only",
            "semantic_equivalence": False,
        }
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_pairs_v2 "
            "(english_sha256,french_sha256,english_candidate_id,french_candidate_id,"
            "reference_signature_json,match_method,review_status,logic_status) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (english_sha256, french_sha256, en_rule["candidate_id"], fr_rule["candidate_id"],
             json.dumps(signature, ensure_ascii=False, separators=(",", ":")),
             pair["match_method"], pair["review_status"], pair["logic_status"]),
        )
        pairs.append(pair)
    paired_en = {item["english_candidate_id"] for item in pairs}
    paired_fr = {item["french_candidate_id"] for item in pairs}
    english_field_match_count = sum(
        len(reference["field_match_candidates"])
        for pair in pairs for reference in pair["english"]["printed_reference_candidates"]
    )
    french_field_match_count = sum(
        len(reference["field_match_candidates"])
        for pair in pairs for reference in pair["french"]["printed_reference_candidates"]
    )
    paired_with_targets_both_languages = sum(
        any(reference["field_match_candidates"] for reference in pair["english"]["printed_reference_candidates"])
        and any(reference["field_match_candidates"] for reference in pair["french"]["printed_reference_candidates"])
        for pair in pairs
    )
    return {
        "schema_version": "2",
        "operation": "suggest_bilingual_pdf_rule_pairs",
        "source_hashes": {"en": english_sha256, "fr": french_sha256},
        "pairing_method": "exact_reference_signature_v2",
        "review_status": "review_required",
        "logic_status": "text_only",
        "semantic_equivalence_asserted": False,
        "counts": {
            "english_rule_candidates": len(english), "french_rule_candidates": len(french),
            "paired_candidates": len(pairs),
            "unpaired_english_candidates": len(english) - len(paired_en),
            "unpaired_french_candidates": len(french) - len(paired_fr),
            "ambiguous_signatures": ambiguous_signatures,
            "english_field_match_candidates": english_field_match_count,
            "french_field_match_candidates": french_field_match_count,
            "paired_rules_with_field_candidates_both_languages": paired_with_targets_both_languages,
        },
        "pairs": pairs,
    }


def suggest_bilingual_pdf_rule_index_pairs(
    database_path: str | Path, *, form_ids: list[str] | None = None,
    limit: int | None = None, form_prefixes: list[str] | None = None,
) -> dict[str, Any]:
    """Batch review-only rule pairing for selected indexed CRA form IDs."""
    if not form_ids and limit is None and not form_prefixes:
        raise ValueError("provide --form-id, --form-prefix, or a bounded --limit")
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    path = Path(database_path)
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        _ensure_schema(db)
        all_ids = [row[0] for row in db.execute(
            "SELECT DISTINCT source_form_id FROM intake_documents "
            "WHERE source_form_id IS NOT NULL ORDER BY source_form_id",
        )]
        if form_ids:
            requested = list(dict.fromkeys(form_ids))
        elif form_prefixes:
            requested = [form_id for form_id in all_ids
                         if any(form_id.upper().startswith(prefix.upper()) for prefix in form_prefixes)]
        else:
            requested = all_ids
        selected = requested[:limit] if limit is not None else requested
        reports = []
        for form_id in selected:
            rows = db.execute(
                "SELECT sha256,source_language FROM intake_documents "
                "WHERE source_form_id=? AND source_language IN ('en','fr') ORDER BY source_language,sha256",
                (form_id,),
            ).fetchall()
            by_language: dict[str, list[str]] = {"en": [], "fr": []}
            for row in rows:
                by_language[str(row["source_language"])].append(str(row["sha256"]))
            if not by_language["en"] or not by_language["fr"]:
                reports.append({"form_id": form_id, "status": "missing_language_pdf",
                                "document_counts": {key: len(value) for key, value in by_language.items()}})
            elif len(by_language["en"]) != 1 or len(by_language["fr"]) != 1:
                reports.append({"form_id": form_id, "status": "ambiguous_language_pdfs",
                                "document_counts": {key: len(value) for key, value in by_language.items()}})
            else:
                report = _build_and_persist_rule_pairs(db, by_language["en"][0], by_language["fr"][0])
                reports.append({"form_id": form_id, "status": "paired", **report})
        db.commit()
    return {
        "schema_version": "1",
        "operation": "suggest_bilingual_pdf_rule_index_pairs",
        "selection": {"form_ids": selected},
        "counts": {
            "forms_selected": len(reports),
            "forms_paired": sum(item["status"] == "paired" for item in reports),
            "forms_missing_language_pdf": sum(item["status"] == "missing_language_pdf" for item in reports),
            "forms_ambiguous_language_pdfs": sum(item["status"] == "ambiguous_language_pdfs" for item in reports),
            "rule_pairs": sum(item.get("counts", {}).get("paired_candidates", 0) for item in reports),
            "english_field_match_candidates": sum(item.get("counts", {}).get("english_field_match_candidates", 0) for item in reports),
            "french_field_match_candidates": sum(item.get("counts", {}).get("french_field_match_candidates", 0) for item in reports),
            "paired_rules_with_field_candidates_both_languages": sum(item.get("counts", {}).get("paired_rules_with_field_candidates_both_languages", 0) for item in reports),
        },
        "forms": reports,
    }
