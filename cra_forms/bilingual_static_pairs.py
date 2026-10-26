"""Review-only pairing of English/French printed-cell candidates."""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .static_discovery import EXTRACTOR_VERSION as STATIC_LAYOUT_EXTRACTOR_VERSION


def suggest_bilingual_static_pairs(
    database: str | Path, english_sha256: str, french_sha256: str,
    extractor_version: str = STATIC_LAYOUT_EXTRACTOR_VERSION,
) -> dict[str, Any]:
    """Pair printed identifiers across explicitly selected bilingual PDFs.

    Exact printed identifiers are useful alignment evidence, but never prove
    that two fields have the same meaning. Results remain review-required.
    """
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        documents = {}
        for language, digest in (("en", english_sha256), ("fr", french_sha256)):
            row = db.execute(
                "SELECT source_form_id,source_language,detected_form_id,page_count "
                "FROM intake_documents WHERE sha256=?", (digest,),
            ).fetchone()
            if row is None:
                raise ValueError(f"{language} PDF hash is not present in generic intake")
            if row["source_language"] != language:
                raise ValueError(f"selected {language} PDF is not source-labeled {language}")
            documents[language] = dict(row)
            run = db.execute(
                "SELECT report_json FROM static_layout_runs WHERE source_sha256=? AND extractor_version=?",
                (digest, extractor_version),
            ).fetchone()
            if run is None:
                raise ValueError(f"{language} PDF has no matching static-layout discovery")
            documents[language]["report"] = json.loads(run["report_json"])

    english_form = documents["en"]["source_form_id"] or documents["en"]["detected_form_id"]
    french_form = documents["fr"]["source_form_id"] or documents["fr"]["detected_form_id"]
    if not english_form or english_form != french_form:
        raise ValueError("selected PDFs must have the same sourced or detected CRA form ID")

    def index(language: str) -> tuple[dict[str, list[dict[str, Any]]], dict[int, list[float]]]:
        by_identifier: dict[str, list[dict[str, Any]]] = {}
        sizes: dict[int, list[float]] = {}
        for page in documents[language]["report"]["pages"]:
            sizes[page["page_index"]] = page["page_size_points"]
            for suggestion in page["identifier_cell_suggestions"]:
                item = {**suggestion, "page_index": page["page_index"]}
                by_identifier.setdefault(suggestion["printed_identifier"], []).append(item)
        return by_identifier, sizes

    english, english_sizes = index("en")
    french, french_sizes = index("fr")
    pairs = []
    for identifier in sorted(set(english) | set(french), key=lambda value: (int(value), value)):
        en_items, fr_items = english.get(identifier, []), french.get(identifier, [])
        en_item = en_items[0] if len(en_items) == 1 else None
        fr_item = fr_items[0] if len(fr_items) == 1 else None
        if not en_items or not fr_items:
            status = "missing_language_counterpart"
        elif len(en_items) != 1 or len(fr_items) != 1:
            status = "ambiguous_identifier_occurrence"
        elif en_item["pairing_status"] == "ambiguous" or fr_item["pairing_status"] == "ambiguous":
            status = "ambiguous_cell_geometry"
        else:
            status = "unique_identifier_pair_requires_review"

        distance = None
        type_status = None
        if en_item and fr_item:
            en_box, fr_box = en_item["cell_bbox"], fr_item["cell_bbox"]
            en_size, fr_size = english_sizes[en_item["page_index"]], french_sizes[fr_item["page_index"]]
            en_center = ((en_box[0] + en_box[2]) / (2 * en_size[0]),
                         (en_box[1] + en_box[3]) / (2 * en_size[1]))
            fr_center = ((fr_box[0] + fr_box[2]) / (2 * fr_size[0]),
                         (fr_box[1] + fr_box[3]) / (2 * fr_size[1]))
            distance = round(math.dist(en_center, fr_center), 6)
            en_candidate = next(
                candidate for page in documents["en"]["report"]["pages"]
                for candidate in page["candidates"] if candidate["candidate_id"] == en_item["candidate_id"]
            )
            fr_candidate = next(
                candidate for page in documents["fr"]["report"]["pages"]
                for candidate in page["candidates"] if candidate["candidate_id"] == fr_item["candidate_id"]
            )
            types = {en_candidate["value_type_guess"], fr_candidate["value_type_guess"]}
            type_status = "compatible_or_unknown" if len(types) == 1 or "unknown" in types else "type_conflict"
            result_item = {
                "language": "en", "candidate_id": en_item["candidate_id"],
                "page_index": en_item["page_index"], "bbox": en_item["cell_bbox"],
                "label_text_candidate": en_candidate["label_text_candidate"],
                "value_type_guess": en_candidate["value_type_guess"],
            }
            french_item = {
                "language": "fr", "candidate_id": fr_item["candidate_id"],
                "page_index": fr_item["page_index"], "bbox": fr_item["cell_bbox"],
                "label_text_candidate": fr_candidate["label_text_candidate"],
                "value_type_guess": fr_candidate["value_type_guess"],
            }
        if not (en_item and fr_item):
            result_item = None
            french_item = None
        pairs.append({
            "printed_identifier": identifier, "pairing_status": status,
            "normalized_center_distance": distance, "value_type_status": type_status,
            "english_candidate": result_item, "french_candidate": french_item,
            "review_status": "review_required", "semantic_equivalence_asserted": False,
        })
    result = {
        "contract_version": "1", "operation": "suggest_bilingual_static_pairs",
        "form_id": english_form, "extractor_version": extractor_version,
        "english_sha256": english_sha256, "french_sha256": french_sha256,
        "semantic_mapping_created": False, "pair_count": len(pairs), "pairs": pairs,
    }
    schema = json.loads(
        Path(__file__).with_name("schemas").joinpath("bilingual-static-pairs.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(result)
    return result


def draft_bilingual_static_mappings(
    crosswalk: dict[str, Any], english_edition_id: str, french_edition_id: str,
    identifier_kind: str = "printed_identifier",
) -> dict[str, Any]:
    """Create non-applicable mapping candidates for unique bilingual pairs.

    The output intentionally has a different shape from the reviewed mapping
    request schema: it has no reviewer or approval fields and cannot be passed
    directly to ``ingest --static-mapping``.
    """
    if crosswalk.get("operation") != "suggest_bilingual_static_pairs":
        raise ValueError("input is not a bilingual static-pair report")
    if not english_edition_id.strip() or not french_edition_id.strip():
        raise ValueError("English and French edition IDs must not be empty")
    if not identifier_kind.strip():
        raise ValueError("identifier kind must not be empty")
    mappings = []
    unresolved = []
    allowed_types = {"decimal", "integer", "percentage", "text"}
    for pair in crosswalk["pairs"]:
        en, fr = pair["english_candidate"], pair["french_candidate"]
        if (pair["pairing_status"] != "unique_identifier_pair_requires_review"
                or en is None or fr is None):
            unresolved.append({
                "printed_identifier": pair["printed_identifier"],
                "status": pair["pairing_status"],
            })
            continue
        en_type, fr_type = en["value_type_guess"], fr["value_type_guess"]
        if en_type not in allowed_types or fr_type != en_type:
            unresolved.append({
                "printed_identifier": pair["printed_identifier"],
                "status": "type_conflict_or_unknown",
                "english_type_candidate": en_type,
                "french_type_candidate": fr_type,
            })
            continue
        for language, edition_id, candidate in (
            ("en", english_edition_id, en), ("fr", french_edition_id, fr),
        ):
            field_id = (
                f"{crosswalk['form_id']}:{edition_id}:{identifier_kind}:"
                f"{pair['printed_identifier']}:0:{en_type}"
            )
            mappings.append({
                "language": language, "edition_id": edition_id,
                "candidate_id": candidate["candidate_id"], "field_id_candidate": field_id,
                "identifier_kind_candidate": identifier_kind,
                "printed_identifier": pair["printed_identifier"], "occurrence_candidate": 0,
                "value_type_candidate": en_type,
                "description_candidate": candidate["label_text_candidate"],
                "rationale_candidate": (
                    "Unique matching printed identifier and same local type cue across the selected "
                    "language pair. Confirm that both localized labels identify the same tax field, "
                    "the canonical field ID, and the type before creating a reviewed mapping."
                ),
                "review_status": "review_required",
            })
    result = {
        "contract_version": "1", "operation": "draft_bilingual_static_mappings",
        "form_id": crosswalk["form_id"], "english_edition_id": english_edition_id,
        "french_edition_id": french_edition_id,
        "source_hashes": {"en": crosswalk["english_sha256"], "fr": crosswalk["french_sha256"]},
        "review_required": True, "semantic_mapping_created": False,
        "applicable_to_ingest": False,
        "mapping_candidate_count": len(mappings), "mapping_candidates": mappings,
        "unresolved_pairs": unresolved,
    }
    schema = json.loads(
        Path(__file__).with_name("schemas").joinpath("bilingual-static-mapping-draft.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(result)
    return result
