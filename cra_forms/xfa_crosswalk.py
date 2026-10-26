"""Deterministic, review-only reuse suggestions between catalogued XFA artifacts."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any


def _normalized_label(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"\w+", text, flags=re.UNICODE))


def suggest_xfa_crosswalk(
    database_path: Path | str, source_sha256: str, target_sha256: str,
) -> dict[str, Any]:
    """Compare same-language artifacts by exact XFA path, type, identifier, and label.

    Suggestions never alter the catalog or promote target mappings. The caller must
    review the evidence and use the normal mapping/capability gates before runtime use.
    """
    if source_sha256 == target_sha256:
        raise ValueError("source and target artifacts must be different")
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        artifacts = {}
        for digest in (source_sha256, target_sha256):
            row = db.execute(
                "SELECT a.sha256, a.language, a.source_url, e.edition_id, f.form_id "
                "FROM artifacts a JOIN editions e USING(edition_id) JOIN forms f USING(form_id) "
                "WHERE a.sha256=?", (digest,),
            ).fetchone()
            if row is None:
                raise ValueError(f"artifact {digest} is not catalogued")
            artifacts[digest] = dict(row)
        source = artifacts[source_sha256]
        target = artifacts[target_sha256]
        if source["language"] != target["language"]:
            raise ValueError("source and target artifacts must have the same language")

        def fields(digest: str) -> dict[str, dict[str, Any]]:
            rows = db.execute(
                "SELECT x.template_path, x.input_type, x.printed_identifier, x.identifier_kind, "
                "x.accessible_label, x.dataset_path_candidate, "
                "s.field_id, s.value_type, s.identifier_kind AS semantic_identifier_kind, "
                "s.printed_identifier AS semantic_printed_identifier, l.description "
                "FROM xfa_fields x "
                "LEFT JOIN field_bindings b ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                "LEFT JOIN semantic_fields s ON s.field_id=b.field_id "
                "LEFT JOIN field_localizations l ON l.field_id=s.field_id AND l.sha256=x.sha256 "
                "AND l.language=? WHERE x.sha256=? ORDER BY x.template_path, s.field_id",
                (source["language"], digest),
            ).fetchall()
            result: dict[str, dict[str, Any]] = {}
            for row in rows:
                item = result.setdefault(row["template_path"], {
                    "template_path": row["template_path"],
                    "input_type": row["input_type"],
                    "printed_identifier": row["printed_identifier"],
                    "identifier_kind": row["identifier_kind"],
                    "accessible_label": row["accessible_label"],
                    "dataset_path_candidate": row["dataset_path_candidate"],
                    "semantic_fields": [],
                    "descriptions": [],
                })
                if row["field_id"]:
                    item["semantic_fields"].append({
                        "field_id": row["field_id"], "value_type": row["value_type"],
                        "identifier_kind": row["semantic_identifier_kind"],
                        "printed_identifier": row["semantic_printed_identifier"],
                    })
                    if row["description"] is not None:
                        item["descriptions"].append(row["description"])
            return result

        source_fields = fields(source_sha256)
        target_fields = fields(target_sha256)
        matches: list[dict[str, Any]] = []
        conflicts: list[dict[str, Any]] = []
        unmatched: list[dict[str, Any]] = []
        for path, target_field in target_fields.items():
            source_field = source_fields.get(path)
            if source_field is None or not source_field["semantic_fields"] or not target_field["semantic_fields"]:
                unmatched.append({
                    "template_path": path,
                    "reason": (
                        "no_exact_path_source_mapping" if source_field is None else
                        "source_path_unmapped" if not source_field["semantic_fields"] else
                        "target_path_unmapped"
                    ),
                    "target_input_type": target_field["input_type"],
                    "target_accessible_label": target_field["accessible_label"],
                })
                continue
            pairings = []
            target_semantics = target_field["semantic_fields"]
            for source_semantic in source_field["semantic_fields"]:
                for target_semantic in target_semantics:
                    source_description = next(iter(source_field["descriptions"]), source_field["accessible_label"])
                    target_description = next(iter(target_field["descriptions"]), target_field["accessible_label"])
                    reasons = []
                    if source_semantic["value_type"] != target_semantic["value_type"]:
                        reasons.append("semantic_type_mismatch")
                    if source_field["input_type"] != target_field["input_type"]:
                        reasons.append("xfa_input_type_mismatch")
                    source_id = source_semantic["printed_identifier"]
                    target_id = target_semantic["printed_identifier"]
                    if source_id != target_id:
                        reasons.append("printed_identifier_mismatch")
                    source_kind = source_semantic["identifier_kind"]
                    target_kind = target_semantic["identifier_kind"]
                    if source_kind != target_kind:
                        reasons.append("identifier_kind_mismatch")
                    labels_match = (
                        bool(_normalized_label(source_description))
                        and _normalized_label(source_description) == _normalized_label(target_description)
                    )
                    if not labels_match:
                        reasons.append("localized_description_mismatch")
                    pairings.append({
                        "source_field": source_semantic,
                        "target_field": target_semantic,
                        "source_description": source_description,
                        "target_description": target_description,
                        "normalized_description_match": labels_match,
                        "status": "exact_path_type_identifier_label_match" if not reasons else "review_conflict",
                        "conflicts": reasons,
                    })
            entry = {
                "template_path": path,
                "source_dataset_path": source_field["dataset_path_candidate"],
                "target_dataset_path": target_field["dataset_path_candidate"],
                "source_accessible_label": source_field["accessible_label"],
                "target_accessible_label": target_field["accessible_label"],
                "pairings": pairings,
            }
            (matches if all(p["status"] == "exact_path_type_identifier_label_match" for p in pairings)
             else conflicts).append(entry)
    return {
        "contract_version": "1",
        "operation": "suggest_xfa_crosswalk",
        "status": "review_required",
        "source": source,
        "target": target,
        "counts": {
            "source_xfa_paths": len(source_fields),
            "target_xfa_paths": len(target_fields),
            "match_suggestions": len(matches),
            "conflict_suggestions": len(conflicts),
            "unmatched_target_paths": len(unmatched),
        },
        "matches": matches,
        "conflicts": conflicts,
        "unmatched_target_paths": unmatched,
        "semantic_mappings_created": False,
    }
