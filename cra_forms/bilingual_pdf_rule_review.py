"""Persist explicit human/agent decisions about bilingual PDF rule pairs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .generic_intake import _ensure_schema


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def review_bilingual_pdf_rule_pairs(
    database_path: str | Path, review_path: str | Path,
) -> dict[str, Any]:
    """Store explicit pair review decisions without promoting executable rules.

    Decisions are append-only and content-addressed. Replaying the exact review
    file is idempotent; a later reviewer decision is stored as another event.
    """
    request_path = Path(review_path)
    request = json.loads(request_path.read_text(encoding="utf-8"))
    schema_path = Path(__file__).parent / "schemas/bilingual-pdf-rule-review.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(request)

    en_hash = request["source_hashes"]["en"]
    fr_hash = request["source_hashes"]["fr"]
    reviewer_id = request["reviewer_id"].strip()
    if not reviewer_id:
        raise ValueError("reviewer_id must not be blank")
    seen_pairs: set[tuple[str, str]] = set()
    decisions = []
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        _ensure_schema(db)
        for item in request["decisions"]:
            pair_key = (item["english_candidate_id"], item["french_candidate_id"])
            if pair_key in seen_pairs:
                raise ValueError("a review request may decide each candidate pair only once")
            seen_pairs.add(pair_key)
            exists = db.execute(
                "SELECT 1 FROM intake_bilingual_pdf_rule_pairs_v2 WHERE english_sha256=? "
                "AND french_sha256=? AND english_candidate_id=? AND french_candidate_id=?",
                (en_hash, fr_hash, *pair_key),
            ).fetchone()
            if exists is None:
                raise ValueError(
                    "review decision does not identify a persisted v2 pair for the supplied source hashes"
                )
            decision_record = {
                "source_hashes": {"en": en_hash, "fr": fr_hash},
                "english_candidate_id": pair_key[0],
                "french_candidate_id": pair_key[1],
                "decision": item["decision"],
                "reviewer_id": reviewer_id,
                "rationale": item.get("rationale", ""),
            }
            decision_sha256 = hashlib.sha256(_canonical_json(decision_record).encode("utf-8")).hexdigest()
            review_id = f"rule-review:{decision_sha256[:24]}"
            cursor = db.execute(
                "INSERT OR IGNORE INTO intake_bilingual_pdf_rule_reviews "
                "(review_id,english_sha256,french_sha256,english_candidate_id,french_candidate_id,"
                "decision,reviewer_id,rationale,decision_sha256,logic_status,applicable_to_ingest) "
                "VALUES(?,?,?,?,?,?,?,?,?,'text_only',0)",
                (review_id, en_hash, fr_hash, *pair_key, item["decision"], reviewer_id,
                 item.get("rationale", ""), decision_sha256),
            )
            decisions.append({
                "review_id": review_id,
                "english_candidate_id": pair_key[0],
                "french_candidate_id": pair_key[1],
                "decision": item["decision"],
                "persisted_now": cursor.rowcount == 1,
                "logic_status": "text_only",
                "applicable_to_ingest": False,
            })
    counts_by_decision: dict[str, int] = {}
    for item in decisions:
        counts_by_decision[item["decision"]] = counts_by_decision.get(item["decision"], 0) + 1
    return {
        "schema_version": "1",
        "operation": "review_bilingual_pdf_rule_pairs",
        "source_hashes": {"en": en_hash, "fr": fr_hash},
        "reviewer_id": reviewer_id,
        "decision_count": len(decisions),
        "persisted_now_count": sum(item["persisted_now"] for item in decisions),
        "already_recorded_count": sum(not item["persisted_now"] for item in decisions),
        "decisions_by_status": counts_by_decision,
        "logic_status": "text_only",
        "applicable_to_ingest": False,
        "decisions": decisions,
    }
