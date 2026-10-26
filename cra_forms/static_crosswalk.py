"""Review-only semantic crosswalk suggestions for static PDF layouts."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


_YEAR = re.compile(r"(?<!\d)(20\d{2})(?!\d)")


def suggest_static_semantic_crosswalk(
    database: str | Path,
    source_sha256: str,
    extractor_version: str,
) -> dict[str, Any]:
    """Match discovered printed IDs to same-form/year/language semantic fields.

    Matches are evidence for a reviewer only. This function never creates or
    promotes semantic field mappings.
    """
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    try:
        source = connection.execute(
            "SELECT a.language, a.resource_kind, e.form_id, e.edition_id, r.report_json "
            "FROM static_layout_runs r JOIN artifacts a ON a.sha256=r.source_sha256 "
            "JOIN editions e ON e.edition_id=a.edition_id "
            "WHERE r.source_sha256=? AND r.extractor_version=?",
            (source_sha256, extractor_version),
        ).fetchone()
        if source is None:
            raise ValueError("no stored static-layout run matches source hash and extractor version")
        if source["resource_kind"] != "standard_print_pdf_candidate":
            raise ValueError("semantic crosswalk requires a catalogued standard-print PDF")

        report = json.loads(source["report_json"])
        year_match = _YEAR.search(source["edition_id"])
        source_year = year_match.group(1) if year_match else None
        target_fields = connection.execute(
            "SELECT sf.field_id, sf.edition_id, sf.identifier_kind, sf.printed_identifier, "
            "sf.occurrence, sf.value_type, sf.normalization_status, a.sha256 AS artifact_sha256, "
            "fl.description, fl.filling_instructions, fl.localization_status "
            "FROM semantic_fields sf JOIN editions e ON e.edition_id=sf.edition_id "
            "JOIN artifacts a ON a.edition_id=sf.edition_id AND a.language=? "
            "AND a.resource_kind='fillable_pdf_candidate' "
            "LEFT JOIN field_localizations fl ON fl.field_id=sf.field_id "
            "AND fl.language=a.language AND fl.sha256=a.sha256 "
            "WHERE e.form_id=? AND sf.printed_identifier IS NOT NULL "
            "ORDER BY sf.printed_identifier, sf.edition_id, sf.occurrence, sf.value_type",
            (source["language"], source["form_id"]),
        ).fetchall()
        if source_year:
            target_fields = [
                row for row in target_fields
                if (match := _YEAR.search(row["edition_id"])) is not None
                and match.group(1) == source_year
            ]

        fields_by_identifier: dict[str, list[sqlite3.Row]] = {}
        for field in target_fields:
            fields_by_identifier.setdefault(field["printed_identifier"], []).append(field)

        candidates_by_id = {
            candidate["candidate_id"]: candidate
            for page in report["pages"] for candidate in page["candidates"]
        }
        geometric_suggestions = [
            (page["page_index"], item, candidates_by_id[item["candidate_id"]])
            for page in report["pages"]
            for item in page["identifier_cell_suggestions"]
        ]
        geometric_counts: dict[str, int] = {}
        for _, item, _ in geometric_suggestions:
            key = item["printed_identifier"]
            geometric_counts[key] = geometric_counts.get(key, 0) + 1

        suggestions = []
        for page_index, item, candidate in geometric_suggestions:
            matches = fields_by_identifier.get(item["printed_identifier"], [])
            unique_matches = {(row["field_id"], row["edition_id"]): row for row in matches}
            matches = list(unique_matches.values())
            if not matches:
                status = "no_semantic_match"
            elif len(matches) != 1 or geometric_counts[item["printed_identifier"]] != 1:
                status = "ambiguous"
            elif item["pairing_status"] == "ambiguous":
                status = "ambiguous_geometry"
            elif candidate["value_type_guess"] not in {"unknown", matches[0]["value_type"]}:
                status = "type_conflict_requires_review"
            else:
                status = "unique_identifier_match_requires_review"

            match_records = []
            for field in matches:
                suffix = field["field_id"].split(":", 2)[-1]
                target_field_id = f"{source['form_id']}:{source['edition_id']}:{suffix}"
                match_records.append({
                    "source_field_id": field["field_id"],
                    "source_edition_id": field["edition_id"],
                    "source_artifact_sha256": field["artifact_sha256"],
                    "target_field_id_candidate": target_field_id,
                    "identifier_kind": field["identifier_kind"],
                    "occurrence": field["occurrence"],
                    "value_type": field["value_type"],
                    "normalization_status": field["normalization_status"],
                    "description": field["description"],
                    "filling_instructions": field["filling_instructions"],
                    "localization_status": field["localization_status"],
                })
            suggestions.append({
                "page_index": page_index,
                "suggestion_id": item["suggestion_id"],
                "candidate_id": item["candidate_id"],
                "printed_identifier": item["printed_identifier"],
                "printed_identifier_bbox": item["printed_identifier_bbox"],
                "cell_bbox": item["cell_bbox"],
                "candidate_value_type_guess": candidate["value_type_guess"],
                "candidate_label_text": candidate["label_text_candidate"],
                "pairing_status": item["pairing_status"],
                "crosswalk_status": status,
                "semantic_matches": match_records,
                "review_status": "review_required",
                "writable": False,
            })

        result = {
            "contract_version": "1",
            "operation": "suggest_static_semantic_crosswalk",
            "source_sha256": source_sha256,
            "extractor_version": extractor_version,
            "form_id": source["form_id"],
            "source_edition_id": source["edition_id"],
            "source_year": source_year,
            "language": source["language"],
            "semantic_mapping_created": False,
            "suggestion_count": len(suggestions),
            "unique_identifier_match_count": sum(
                item["crosswalk_status"] == "unique_identifier_match_requires_review"
                for item in suggestions
            ),
            "ambiguous_count": sum(item["crosswalk_status"].startswith("ambiguous") for item in suggestions),
            "type_conflict_count": sum(item["crosswalk_status"] == "type_conflict_requires_review" for item in suggestions),
            "no_semantic_match_count": sum(item["crosswalk_status"] == "no_semantic_match" for item in suggestions),
            "suggestions": suggestions,
        }
        schema = json.loads(
            Path(__file__).with_name("schemas")
            .joinpath("static-semantic-crosswalk.schema.json")
            .read_text(encoding="utf-8")
        )
        Draft202012Validator(schema).validate(result)
        return result
    finally:
        connection.close()


def draft_static_mapping_request(
    crosswalk: dict[str, Any],
    reviewer: str,
    printed_identifiers: list[str] | None = None,
    include_unknown_types: bool = False,
) -> dict[str, Any]:
    """Build a review request from unique crosswalk matches without applying it."""
    if not reviewer.strip():
        raise ValueError("reviewer must not be empty")
    selected = set(printed_identifiers) if printed_identifiers is not None else None
    mappings = []
    for suggestion in crosswalk["suggestions"]:
        if selected is not None and suggestion["printed_identifier"] not in selected:
            continue
        if suggestion["crosswalk_status"] != "unique_identifier_match_requires_review":
            continue
        match = suggestion["semantic_matches"][0]
        candidate_type = suggestion["candidate_value_type_guess"]
        if candidate_type == "unknown" and not include_unknown_types:
            continue
        if candidate_type not in {"unknown", match["value_type"]}:
            continue
        if not match["description"]:
            continue
        if candidate_type == "unknown":
            rationale = (
                "Exact same-form, same-year, same-language printed-identifier match and unique geometry; "
                "local type cue is unknown, so the type comes from the accessible semantic field and "
                "requires reviewer confirmation."
            )
        else:
            rationale = (
                "Drafted from an exact same-form, same-year, same-language printed-identifier match; "
                "geometry and type cue are unique. Reviewer approval is still required."
            )
        mappings.append({
            "candidate_id": suggestion["candidate_id"],
            "field_id": match["target_field_id_candidate"],
            "identifier_kind": match["identifier_kind"],
            "printed_identifier": suggestion["printed_identifier"],
            "occurrence": match["occurrence"],
            "value_type": match["value_type"],
            "description": match["description"],
            "rationale": rationale,
        })
    if not mappings:
        raise ValueError("crosswalk selection contains no unique, reviewable mappings")
    request = {
        "schema_version": "1",
        "source_sha256": crosswalk["source_sha256"],
        "extractor_version": crosswalk["extractor_version"],
        "reviewer": reviewer,
        "mappings": mappings,
    }
    schema = json.loads(
        Path(__file__).with_name("schemas")
        .joinpath("static-layout-mapping-request.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(request)
    return request
