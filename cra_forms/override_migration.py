"""Draft review-only carryover candidates for source-pinned XFA overrides."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .ingest import _override_fingerprint


def draft_mapping_override_migration(
    database_path: Path | str,
    form_id: str,
    from_edition: str,
    to_edition: str,
    language: str,
) -> dict[str, Any]:
    """Suggest exact raw-field override matches without applying old decisions."""
    if language not in {"en", "fr"}:
        raise ValueError("language must be 'en' or 'fr'")
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        source_artifacts = [dict(row) for row in db.execute(
            "SELECT a.sha256,a.language,e.form_id,e.edition_id "
            "FROM artifacts a JOIN editions e USING(edition_id) "
            "WHERE e.form_id=? AND e.edition_id=? AND a.language=? "
            "ORDER BY a.sha256",
            (form_id, from_edition, language),
        )]
        target_artifacts = [dict(row) for row in db.execute(
            "SELECT a.sha256,a.language,e.form_id,e.edition_id "
            "FROM artifacts a JOIN editions e USING(edition_id) "
            "WHERE e.form_id=? AND e.edition_id=? AND a.language=? "
            "ORDER BY a.sha256",
            (form_id, to_edition, language),
        )]
        if len(source_artifacts) != 1 or len(target_artifacts) != 1:
            raise ValueError(
                "source and target editions must each resolve to exactly one artifact for the language"
            )
        source = source_artifacts[0]
        target = target_artifacts[0]
        if source["sha256"] == target["sha256"]:
            raise ValueError("source and target editions resolve to the same PDF artifact")
        old_overrides = [dict(row) for row in db.execute(
            "SELECT mo.template_path,mo.source_fingerprint,mo.identifier_kind,"
            "mo.printed_identifier,mo.reviewer,mo.rationale,mo.revision "
            "FROM mapping_overrides mo WHERE mo.sha256=? AND mo.active=1 "
            "AND mo.revision=(SELECT MAX(latest.revision) FROM mapping_overrides latest "
            "WHERE latest.sha256=mo.sha256 AND latest.template_path=mo.template_path) "
            "ORDER BY mo.template_path",
            (source["sha256"],),
        )]
        target_fields = [dict(row) for row in db.execute(
            "SELECT template_path,field_name,input_type,control_type,format_picture,"
            "accessible_label,accessible_label_method,fill_instruction_candidate,"
            "bind_match,bind_ref,dataset_path_candidate,dataset_match_status,control_states_json "
            "FROM xfa_fields WHERE sha256=? ORDER BY template_path",
            (target["sha256"],),
        )]

    fields_by_path = {field["template_path"]: field for field in target_fields}
    suggestions = []
    for old in old_overrides:
        path = old["template_path"]
        candidate = fields_by_path.get(path)
        if candidate is None:
            match_status = "path_missing"
            target_fingerprint = None
        else:
            candidate["control_states"] = json.loads(candidate.pop("control_states_json") or "[]")
            target_fingerprint = _override_fingerprint(candidate)
            match_status = (
                "exact_raw_field_match" if target_fingerprint == old["source_fingerprint"]
                else "raw_field_changed"
            )
        suggestion = {
            "source_template_path": path,
            "source_revision": old["revision"],
            "match_status": match_status,
            "target_raw_field_fingerprint": target_fingerprint,
            "review_status": "review_required",
        }
        if match_status == "exact_raw_field_match":
            suggestion["proposed_override"] = {
                "template_path": path,
                "identifier_kind": old["identifier_kind"],
                "printed_identifier": old["printed_identifier"],
                "reviewer": old["reviewer"],
                "rationale": old["rationale"],
            }
        suggestions.append(suggestion)

    exact_count = sum(item["match_status"] == "exact_raw_field_match" for item in suggestions)
    status = "no_prior_overrides" if not old_overrides else "review_required"
    return {
        "contract_version": "1",
        "operation": "draft_mapping_override_migration",
        "status": status,
        "source": {**source, "sha256": source["sha256"]},
        "target": target,
        "suggestions": suggestions,
        "summary": {
            "prior_override_count": len(old_overrides),
            "exact_raw_field_match_count": exact_count,
            "manual_review_count": len(old_overrides) - exact_count,
        },
        "promotion_status": "not_approved",
    }
