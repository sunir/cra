"""Deterministic, review-only discovery for vector and raster cells in static PDFs."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image
from jsonschema import Draft202012Validator

from .db_writes import SQLITE_WRITE_LOCK
from .pdf_geometry import PageGeometry, read_pdf_geometry
from .pdf_raster import render_pdf_raster


_MONEY_WORDS = re.compile(
    r"\b(amount|income|tax|credit|total|dollar|montants?|revenus?|imp[oô]ts?|cr[eé]dits?|totaux?)\b",
    re.IGNORECASE,
)
_COUNT_WORDS = re.compile(
    r"\b(number|count|months?|years?|days?|nombre|num[eé]ro|mois|ann[eé]es?|jours?)\b",
    re.IGNORECASE,
)
_TEXT_WORDS = re.compile(
    r"\b(name|surname|relationship|address|date|social insurance|sin|nom|prenom|prénom|"
    r"lien|adresse|date|nas)\b",
    re.IGNORECASE,
)
_PERCENT_WORDS = re.compile(r"%|\b(percent(?:age)?|pour cent|pourcentage)\b", re.IGNORECASE)
_PRINTED_ID = re.compile(r"(?<!\w)(\d{4,6})(?!\w)")
_LABELED_SHORT_ID = re.compile(
    r"\b(?:box|case|line|ligne|option)\s*(?:no\.?\s*)?#?\s*(\d{1,3})(?!\w)",
    re.IGNORECASE,
)
EXTRACTOR_VERSION = "static-vector-raster-ocr-labels-v17"
TYPE_CUE_MIGRATION_VERSION = "static-vector-raster-ocr-labels-v13"
_DARK_PIXEL_TRANSLATION = bytes(1 if value < 170 else 0 for value in range(256))
_DARK_PIXEL_RUN = re.compile(b"\x01+")


@dataclass(frozen=True)
class _Box:
    """Small top-left point rectangle shared by permissive PDF backends."""

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def is_valid(self) -> bool:
        return self.x1 >= self.x0 and self.y1 >= self.y0

    @property
    def is_empty(self) -> bool:
        return self.x1 <= self.x0 or self.y1 <= self.y0

    def __iter__(self):
        return iter((self.x0, self.y0, self.x1, self.y1))

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    def intersects(self, other: Any) -> bool:
        return self.x0 < other.x1 and self.x1 > other.x0 and self.y0 < other.y1 and self.y1 > other.y0


@dataclass(frozen=True)
class _RasterPixmap:
    width: int
    height: int
    n: int
    samples: bytes


def _printed_identifiers(text: str) -> list[str]:
    """Find long CRA line IDs and short numbers explicitly labeled as IDs.

    A bare short number is too likely to be a year, amount, or address part to
    treat as a printed field identifier. Slip boxes and choice numbers usually
    have an explicit localized label, so those are accepted separately.
    """
    matches = [
        (match.start(1), match.group(1))
        for pattern in (_PRINTED_ID, _LABELED_SHORT_ID)
        for match in pattern.finditer(text)
    ]
    return list(dict.fromkeys(value for _, value in sorted(matches)))


def _value_type_candidate(label_text: str) -> str:
    """Infer a review-only value type from the localized label cues."""
    if _PERCENT_WORDS.search(label_text):
        return "percentage"
    if _TEXT_WORDS.search(label_text):
        return "text"
    if _COUNT_WORDS.search(label_text):
        return "integer"
    if _MONEY_WORDS.search(label_text):
        return "decimal"
    return "unknown"


def discover_static_layout(
    pdf_bytes: bytes,
    *,
    additional_text_spans_by_page: dict[int, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Return blank cell suggestions without claiming semantic mappings.

    This intentionally conservative first pass recognizes closed vector boxes,
    captures nearby text and printed numeric identifiers, and marks every result
    review-required. It does not infer tax meaning or make fields writable.
    """
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("static layout discovery requires PDF bytes")
    source_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
    pages: list[dict[str, Any]] = []
    try:
        document = read_pdf_geometry(pdf_bytes)
    except Exception as exc:
        raise ValueError(f"static layout discovery could not open PDF: {exc}") from exc
    normalized_additional: dict[int, list[dict[str, Any]]] = {}
    for page_index, items in (additional_text_spans_by_page or {}).items():
        if not isinstance(page_index, int) or page_index < 0 or not isinstance(items, list):
            raise ValueError("additional text spans must map nonnegative page indexes to lists")
        for item in items:
            bbox = item.get("bbox") if isinstance(item, dict) else None
            if (not isinstance(bbox, (list, tuple)) or len(bbox) != 4
                    or not all(isinstance(value, (int, float)) for value in bbox)
                    or not isinstance(item.get("text"), str)
                    or item.get("extraction_method") != "tesseract_ocr"):
                raise ValueError("additional static-layout spans must be positioned Tesseract OCR evidence")
            x0, y0, x1, y1 = (float(value) for value in bbox)
            if x1 <= x0 or y1 <= y0:
                raise ValueError("additional static-layout span has invalid geometry")
            normalized_additional.setdefault(page_index, []).append({
                "text": " ".join(item["text"].split()), "x0": x0, "y0": y0,
                "x1": x1, "y1": y1, "extraction_method": "tesseract_ocr",
            })
    for page_index, page in enumerate(document):
        page_spans = _text_spans(page)
        cells = _vector_cells(page)
        spans = list(page_spans)
        raster_images = _raster_image_rectangles(page)
        raster_backend = None
        raster_only = bool(raster_images) and not page_spans and any(
            (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) >= page.width * page.height * .8
            for bbox in raster_images
        )
        if raster_only and not cells:
            raster_cells, raster_backend = _raster_cells(
                pdf_bytes, page_index, page.width, page.height,
            )
            cells.extend(raster_cells)
        spans.extend(normalized_additional.get(page_index, []))
        candidates: list[dict[str, Any]] = []
        for rect, boundary_status in cells:
            interior = _Box(rect.x0 + 1, rect.y0 + 1, rect.x1 - 1, rect.y1 - 1)
            if not interior.is_valid or interior.is_empty:
                continue
            if _spans_text_in_bbox(spans, interior):
                continue
            nearby = _nearby_spans(spans, rect)
            label_spans = _select_label_spans(
                [span for span in nearby if span["x1"] <= rect.x0 + 1],
            )
            label_text = " ".join(span["text"] for span in label_spans)
            nearby_text = " ".join(span["text"] for span in nearby)
            printed_ids = _printed_identifiers(label_text)
            printed_identifier_bboxes = _printed_identifier_bboxes(
                rect, nearby, printed_ids,
            )
            value_type_guess = _value_type_candidate(label_text)
            if value_type_guess == "unknown":
                value_type_guess = _value_type_candidate(nearby_text)
            bbox = [round(rect.x0, 2), round(rect.y0, 2),
                    round(rect.x1, 2), round(rect.y1, 2)]
            candidates.append({
                "candidate_id": f"p{page_index}:cell:{bbox[0]}:{bbox[1]}:{bbox[2]}:{bbox[3]}",
                "bbox": bbox,
                "boundary_status": boundary_status,
                "coordinate_space": page.coordinate_space,
                "label_text_candidate": label_text,
                "label_bbox_candidate": _union_bbox(label_spans),
                "label_evidence_methods": sorted({
                    span.get("extraction_method", "embedded_text") for span in label_spans
                }),
                "nearby_text": nearby_text,
                "printed_identifier_candidates": printed_ids,
                "printed_identifier_bboxes": printed_identifier_bboxes,
                "value_type_guess": value_type_guess,
                "review_status": "review_required",
                "writable": False,
            })
        suggestions = _suggest_identifier_cell_pairs(page_index, candidates)
        pages.append({
            "page_index": page_index,
            "page_size_points": [round(page.width, 2), round(page.height, 2)],
            "raster_image_count": len(raster_images),
            "raster_image_bboxes": raster_images,
            "raster_layout_status": (
                "raster_cells_detected" if raster_only and cells else
                "full_page_image_requires_ocr" if raster_only else
                "image_content_unprocessed" if raster_images else "no_raster_images"
            ),
            "raster_backend": raster_backend,
            "candidate_count": len(candidates),
            "candidates": candidates,
            "identifier_cell_suggestion_count": len(suggestions),
            "identifier_cell_suggestions": suggestions,
        })
    return {
        "contract_version": "8",
        "operation": "discover_static_layout",
        "extractor_version": EXTRACTOR_VERSION,
        "source_sha256": source_sha256,
        "page_count": len(pages),
        "candidate_count": sum(page["candidate_count"] for page in pages),
        "identifier_cell_suggestion_count": sum(
            page["identifier_cell_suggestion_count"] for page in pages
        ),
        "mapping_status": "review_required",
        "semantic_mapping_created": False,
        "pages": pages,
    }


def static_layout_structure_sha256(pdf_bytes: bytes) -> str | None:
    """Fingerprint static-page geometry and labels while ignoring cell contents."""
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("static layout fingerprint requires PDF bytes")
    try:
        document = read_pdf_geometry(pdf_bytes)
    except Exception as exc:
        raise ValueError(f"static layout fingerprint could not open PDF: {exc}") from exc

    def rounded(value: float) -> float:
        return round(float(value), 2)

    pages: list[dict[str, Any]] = []
    any_cells = False
    for page in document:
        vector_cells = _vector_cells(page)
        any_cells = any_cells or bool(vector_cells)
        cell_rectangles = [rect for rect, _ in vector_cells]
        stable_spans = []
        for span in _text_spans(page):
            center_x = (span["x0"] + span["x1"]) / 2
            center_y = (span["y0"] + span["y1"]) / 2
            if any(rect.contains(center_x, center_y) for rect in cell_rectangles):
                continue
            stable_spans.append([
                span["text"], rounded(span["x0"]), rounded(span["y0"]),
                rounded(span["x1"]), rounded(span["y1"]),
            ])
        pages.append({
            "size": [rounded(page.width), rounded(page.height)],
            "rotation": int(page.rotation or 0) % 360,
            "cells": sorted([
                [rounded(rect.x0), rounded(rect.y0), rounded(rect.x1), rounded(rect.y1), status]
                for rect, status in vector_cells
            ]),
            "text": sorted(stable_spans),
        })
    if not any_cells:
        return None
    payload = json.dumps(pages, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def persist_static_layout_discovery(database: str, report: dict[str, Any]) -> dict[str, int | str]:
    """Load a report while serializing writes across concurrent intake stages."""
    with SQLITE_WRITE_LOCK:
        return _persist_static_layout_discovery(database, report)


def _persist_static_layout_discovery(database: str, report: dict[str, Any]) -> dict[str, int | str]:
    """Load a discovery report idempotently, retaining it as review-only evidence."""
    if report.get("operation") != "discover_static_layout":
        raise ValueError("expected a static layout discovery report")
    if report.get("semantic_mapping_created") is not False:
        raise ValueError("static discovery reports cannot create semantic mappings")
    source_sha256 = report.get("source_sha256")
    version = report.get("extractor_version")
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise ValueError("discovery report has an invalid source SHA-256")
    if not isinstance(version, str) or not version:
        raise ValueError("discovery report is missing extractor_version")
    candidates = [
        (page["page_index"], candidate)
        for page in report["pages"]
        for candidate in page["candidates"]
    ]
    if len(candidates) != report.get("candidate_count"):
        raise ValueError("discovery report candidate count does not match its pages")
    suggestions = [
        (page["page_index"], suggestion)
        for page in report["pages"]
        for suggestion in page["identifier_cell_suggestions"]
    ]
    if len(suggestions) != report.get("identifier_cell_suggestion_count"):
        raise ValueError("discovery report suggestion count does not match its pages")
    connection = sqlite3.connect(database, timeout=90)
    try:
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        connection.executescript(schema)
        intake_table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intake_documents'"
        ).fetchone()
        if intake_table:
            intake_columns = {row[1] for row in connection.execute(
                "PRAGMA table_info(intake_documents)"
            )}
            if "static_layout_structure_sha256" not in intake_columns:
                connection.execute(
                    "ALTER TABLE intake_documents ADD COLUMN static_layout_structure_sha256 TEXT"
                )
            source = connection.execute(
                "SELECT source_path,static_layout_structure_sha256 FROM intake_documents WHERE sha256=?",
                (source_sha256,),
            ).fetchone()
            if source and not source[1]:
                source_path = Path(source[0])
                if source_path.is_file():
                    source_bytes = source_path.read_bytes()
                    if hashlib.sha256(source_bytes).hexdigest() == source_sha256:
                        structure_hash = static_layout_structure_sha256(source_bytes)
                        if structure_hash:
                            connection.execute(
                                "UPDATE intake_documents SET static_layout_structure_sha256=? WHERE sha256=?",
                                (structure_hash, source_sha256),
                            )
            connection.commit()
        serialized_report = json.dumps(report, ensure_ascii=False, sort_keys=True)
        existing_run = connection.execute(
            "SELECT report_json FROM static_layout_runs WHERE source_sha256=? AND extractor_version=?",
            (source_sha256, version),
        ).fetchone()
        if existing_run and existing_run[0] == serialized_report:
            return {"source_sha256": source_sha256, "extractor_version": version,
                    "page_count": report["page_count"], "candidate_count": len(candidates),
                    "identifier_cell_suggestion_count": len(suggestions)}
        active_mappings = connection.execute(
            "SELECT count(*) FROM static_layout_mapping_overrides WHERE source_sha256=? "
            "AND extractor_version=? AND active=1", (source_sha256, version),
        ).fetchone()[0]
        if active_mappings:
            raise ValueError("cannot replace discovered candidates while reviewed mappings depend on them")
        with connection:
            connection.execute(
                "INSERT INTO static_layout_runs(source_sha256, extractor_version, page_count, "
                "candidate_count, mapping_status, report_json) VALUES (?, ?, ?, ?, 'review_required', ?) "
                "ON CONFLICT(source_sha256, extractor_version) DO UPDATE SET "
                "page_count=excluded.page_count, candidate_count=excluded.candidate_count, "
                "mapping_status=excluded.mapping_status, report_json=excluded.report_json, "
                "created_at=CURRENT_TIMESTAMP",
                (source_sha256, version, report["page_count"], len(candidates),
                 serialized_report),
            )
            connection.execute(
                "DELETE FROM static_layout_candidates WHERE source_sha256=? AND extractor_version=?",
                (source_sha256, version),
            )
            connection.executemany(
                "INSERT INTO static_layout_candidates(source_sha256, extractor_version, page_index, "
                "candidate_id, x0, y0, x1, y1, coordinate_space, label_text_candidate, nearby_text, "
                "printed_identifier_candidates_json, value_type_guess, review_status, writable, candidate_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                [(
                    source_sha256, version, page_index, candidate["candidate_id"],
                    *candidate["bbox"], candidate["coordinate_space"],
                    candidate["label_text_candidate"], candidate["nearby_text"],
                    json.dumps(candidate["printed_identifier_candidates"], ensure_ascii=False),
                    candidate["value_type_guess"], "review_required",
                    json.dumps(candidate, ensure_ascii=False, sort_keys=True),
                ) for page_index, candidate in candidates],
            )
            connection.execute(
                "DELETE FROM static_layout_pair_suggestions WHERE source_sha256=? AND extractor_version=?",
                (source_sha256, version),
            )
            connection.executemany(
                "INSERT INTO static_layout_pair_suggestions(source_sha256, extractor_version, page_index, "
                "suggestion_id, candidate_id, printed_identifier, identifier_bbox_json, cell_bbox_json, "
                "horizontal_gap, vertical_delta, pairing_status, review_status, writable) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
                [(
                    source_sha256, version, page_index, suggestion["suggestion_id"],
                    suggestion["candidate_id"], suggestion["printed_identifier"],
                    json.dumps(suggestion["printed_identifier_bbox"]),
                    json.dumps(suggestion["cell_bbox"]), suggestion["horizontal_gap"],
                    suggestion["vertical_delta"], suggestion["pairing_status"], "review_required",
                ) for page_index, suggestion in suggestions],
            )
        return {"source_sha256": source_sha256, "extractor_version": version,
                "page_count": report["page_count"], "candidate_count": len(candidates),
                "identifier_cell_suggestion_count": len(suggestions)}
    finally:
        connection.close()


def reclassify_static_layout_types(
    database: str | Path,
    *,
    from_version: str = "static-vector-raster-ocr-labels-v12",
    limit: int | None = None,
) -> dict[str, Any]:
    """Upgrade v12 label-derived types without reparsing pinned PDF geometry.

    The v12-to-v13 change only adds localized label cues. This migration copies
    each hash-pinned report, recalculates candidate value types from its stored
    labels, and persists the result under the v13 type-cue version. It leaves
    geometry, identifiers, pair suggestions, and review status intact.
    """
    if from_version != "static-vector-raster-ocr-labels-v12":
        raise ValueError("only the v12-to-v13 static-layout type-cue migration is supported")
    if limit is not None and (not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0):
        raise ValueError("limit must be a positive integer")

    schema_path = Path(__file__).with_name("schemas").joinpath("static-layout-discovery.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    db = sqlite3.connect(database, timeout=90)
    reclassified = 0
    reclassified_candidates = 0
    changed_type_candidates = 0
    updated_index_entries = 0
    last_sha = ""
    try:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        if "static_layout_runs" not in tables:
            raise ValueError("database has no persisted static-layout reports")
        while limit is None or reclassified < limit:
            row = db.execute(
                "SELECT old.source_sha256,old.report_json FROM static_layout_runs old "
                "LEFT JOIN static_layout_runs current ON current.source_sha256=old.source_sha256 "
                "AND current.extractor_version=? WHERE old.extractor_version=? "
                "AND current.source_sha256 IS NULL AND old.source_sha256>? "
                "ORDER BY old.source_sha256 LIMIT 1",
                (TYPE_CUE_MIGRATION_VERSION, from_version, last_sha),
            ).fetchone()
            db.commit()
            if row is None:
                break
            source_sha256, serialized = row
            last_sha = str(source_sha256)
            report = json.loads(serialized)
            if report.get("source_sha256") != source_sha256 or report.get("extractor_version") != from_version:
                raise ValueError(f"stored static report identity mismatch for {source_sha256}")
            changed_here = 0
            candidate_count = 0
            for page in report["pages"]:
                for candidate in page["candidates"]:
                    candidate_count += 1
                    inferred = _value_type_candidate(candidate["label_text_candidate"])
                    if candidate.get("value_type_guess") != inferred:
                        changed_here += 1
                        candidate["value_type_guess"] = inferred
            if candidate_count != report.get("candidate_count"):
                raise ValueError(f"stored static report candidate count mismatch for {source_sha256}")
            # This is a label/type-only migration. Do not claim the geometry
            # improvements of the current v15 extractor without re-reading PDF.
            report["extractor_version"] = TYPE_CUE_MIGRATION_VERSION
            Draft202012Validator(schema).validate(report)
            persist_static_layout_discovery(str(database), report)
            if "intake_discoveries" in tables:
                updated = db.execute(
                    "UPDATE intake_discoveries SET static_layout_version=? WHERE artifact_sha256=?",
                    (TYPE_CUE_MIGRATION_VERSION, source_sha256),
                )
                updated_index_entries += updated.rowcount
                db.commit()
            reclassified += 1
            reclassified_candidates += candidate_count
            changed_type_candidates += changed_here
        remaining = db.execute(
            "SELECT COUNT(*) FROM static_layout_runs old LEFT JOIN static_layout_runs current "
            "ON current.source_sha256=old.source_sha256 AND current.extractor_version=? "
            "WHERE old.extractor_version=? AND current.source_sha256 IS NULL",
            (TYPE_CUE_MIGRATION_VERSION, from_version),
        ).fetchone()[0]
        current_reports = db.execute(
            "SELECT COUNT(*) FROM static_layout_runs WHERE extractor_version=?",
            (EXTRACTOR_VERSION,),
        ).fetchone()[0]
        return {
            "contract_version": "1", "operation": "reclassify_static_layout_types",
            "from_version": from_version, "extractor_version": TYPE_CUE_MIGRATION_VERSION,
            "reports_reclassified": reclassified,
            "candidate_records_reclassified": reclassified_candidates,
            "candidate_value_types_changed": changed_type_candidates,
            "index_entries_updated": updated_index_entries,
            "current_version_report_count": current_reports,
            "source_version_reports_remaining": remaining,
            "review_status": "review_required", "semantic_mapping_created": False,
        }
    finally:
        db.close()


def apply_static_layout_mappings(database: str, document: dict[str, Any]) -> dict[str, Any]:
    """Apply reviewed, hash-pinned static-field mappings to a catalogued artifact."""
    schema_path = Path(__file__).with_name("schemas").joinpath("static-layout-mapping-request.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(document)
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        source_sha = document["source_sha256"]
        version = document["extractor_version"]
        run = connection.execute(
            "SELECT report_json FROM static_layout_runs WHERE source_sha256=? AND extractor_version=?",
            (source_sha, version),
        ).fetchone()
        if run is None:
            raise ValueError("no stored static-layout discovery matches source hash and extractor version")
        artifact = connection.execute(
            "SELECT a.resource_kind, a.page_count FROM artifacts a WHERE a.sha256=?", (source_sha,)
        ).fetchone()
        if artifact is None:
            raise ValueError("source PDF must be catalogued before reviewed mappings can be applied")
        if artifact["resource_kind"] != "standard_print_pdf_candidate":
            raise ValueError("reviewed static mappings require a catalogued standard-print PDF")
        report = json.loads(run["report_json"])
        candidates = {
            (page["page_index"], candidate["candidate_id"]): candidate
            for page in report["pages"] for candidate in page["candidates"]
        }
        seen: set[str] = set()
        seen_field_ids: set[str] = set()
        prepared: list[tuple[dict[str, Any], dict[str, Any], str, list[float], str]] = []
        for mapping in document["mappings"]:
            candidate_id = mapping["candidate_id"]
            if candidate_id in seen:
                raise ValueError(f"candidate {candidate_id!r} is mapped more than once")
            seen.add(candidate_id)
            if mapping["field_id"] in seen_field_ids:
                raise ValueError(f"field ID {mapping['field_id']!r} is mapped more than once")
            seen_field_ids.add(mapping["field_id"])
            match = next(((page_index, candidate) for (page_index, key), candidate in candidates.items()
                          if key == candidate_id), None)
            if match is None:
                raise ValueError(f"mapping references unknown layout candidate {candidate_id!r}")
            page_index, candidate = match
            if mapping["printed_identifier"] is not None and mapping["printed_identifier"] not in candidate[
                "printed_identifier_candidates"
            ]:
                raise ValueError(f"printed identifier for candidate {candidate_id!r} is not present in its evidence")
            label_bbox, anchor_text = reviewed_static_label_anchor(candidate, mapping["printed_identifier"])
            fingerprint = hashlib.sha256(
                json.dumps(candidate, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            prepared.append((mapping, {**candidate, "page_index": page_index}, fingerprint,
                             label_bbox, anchor_text))
        with connection:
            for mapping, candidate, fingerprint, label_bbox, anchor_text in prepared:
                candidate_id = mapping["candidate_id"]
                existing = connection.execute(
                    "SELECT revision, source_fingerprint, field_id, identifier_kind, printed_identifier, occurrence, value_type, "
                    "description, reviewer, rationale FROM static_layout_mapping_overrides "
                    "WHERE source_sha256=? AND extractor_version=? AND candidate_id=? AND active=1 "
                    "ORDER BY revision DESC LIMIT 1",
                    (source_sha, version, candidate_id),
                ).fetchone()
                values = (
                    mapping["field_id"], mapping["identifier_kind"], mapping["printed_identifier"],
                    mapping["occurrence"], mapping["value_type"], mapping["description"],
                    document["reviewer"], mapping["rationale"],
                )
                if existing and tuple(existing[key] for key in (
                    "field_id", "identifier_kind", "printed_identifier", "occurrence", "value_type",
                    "description", "reviewer", "rationale",
                )) == values and existing["source_fingerprint"] == fingerprint:
                    revision = existing["revision"]
                else:
                    revision = (existing["revision"] + 1) if existing else 1
                    if existing and existing["field_id"] != mapping["field_id"]:
                        connection.execute(
                            "DELETE FROM static_field_candidates WHERE sha256=? AND field_id=? "
                            "AND json_extract(evidence_json, '$.discovery_candidate_id')=?",
                            (source_sha, existing["field_id"], candidate_id),
                        )
                    connection.execute(
                        "UPDATE static_layout_mapping_overrides SET active=0 WHERE source_sha256=? "
                        "AND extractor_version=? AND candidate_id=? AND active=1",
                        (source_sha, version, candidate_id),
                    )
                    connection.execute(
                        "INSERT INTO static_layout_mapping_overrides(source_sha256, extractor_version, "
                        "candidate_id, page_index, revision, source_fingerprint, field_id, identifier_kind, "
                        "printed_identifier, occurrence, value_type, description, reviewer, rationale) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (source_sha, version, candidate_id, candidate["page_index"], revision,
                         fingerprint, *values),
                    )
                x0, y0, x1, y1 = candidate["bbox"]
                lx0, ly0, lx1, ly1 = label_bbox
                evidence = {
                    "anchor_text": anchor_text,
                    "anchor_evidence_methods": candidate.get(
                        "label_evidence_methods", ["embedded_text"],
                    ),
                    "printed_identifier_bbox": label_bbox if mapping["printed_identifier"] else None,
                    "discovery_candidate_id": candidate_id,
                    "discovery_extractor_version": version,
                    "source_fingerprint": fingerprint,
                    "reviewer": document["reviewer"],
                    "rationale": mapping["rationale"],
                }
                prior_field = connection.execute(
                    "SELECT evidence_json FROM static_field_candidates WHERE sha256=? AND field_id=?",
                    (source_sha, mapping["field_id"]),
                ).fetchone()
                if prior_field:
                    prior_evidence = json.loads(prior_field["evidence_json"] or "{}")
                    if prior_evidence.get("discovery_candidate_id") != candidate_id:
                        raise ValueError(
                            f"field ID {mapping['field_id']!r} already belongs to another static mapping"
                        )
                connection.execute(
                    "INSERT INTO static_field_candidates(sha256, field_id, page_index, identifier_kind, "
                    "printed_identifier, occurrence, value_type, description, x0, y0, x1, y1, "
                    "decimal_divider_x, label_x0, label_y0, label_x1, label_y1, coordinate_space, "
                    "extraction_method, evidence_json, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                    "NULL, ?, ?, ?, ?, ?, 'reviewed-static-layout-override-v1', ?, 'reviewed_static_mapping') "
                    "ON CONFLICT(sha256, field_id) DO UPDATE SET page_index=excluded.page_index, "
                    "identifier_kind=excluded.identifier_kind, printed_identifier=excluded.printed_identifier, "
                    "occurrence=excluded.occurrence, value_type=excluded.value_type, "
                    "description=excluded.description, x0=excluded.x0, y0=excluded.y0, x1=excluded.x1, "
                    "y1=excluded.y1, label_x0=excluded.label_x0, label_y0=excluded.label_y0, "
                    "label_x1=excluded.label_x1, label_y1=excluded.label_y1, "
                    "coordinate_space=excluded.coordinate_space, extraction_method=excluded.extraction_method, "
                    "evidence_json=excluded.evidence_json, status=excluded.status",
                    (source_sha, mapping["field_id"], candidate["page_index"], mapping["identifier_kind"],
                     mapping["printed_identifier"], mapping["occurrence"], mapping["value_type"],
                     mapping["description"], x0, y0, x1, y1, lx0, ly0, lx1, ly1,
                     candidate["coordinate_space"], json.dumps(evidence, ensure_ascii=False, sort_keys=True)),
                )
        return {"source_sha256": source_sha, "extractor_version": version,
                "mapping_count": len(prepared), "review_status": "reviewed_static_mapping"}
    finally:
        connection.close()


def review_static_field_candidates(
    database: str | Path,
    source_sha256: str,
    field_ids: list[str],
    reviewer: str,
    rationale: str,
) -> dict[str, Any]:
    """Promote explicitly reviewed, source-pinned static candidates to writable mappings.

    This is the approval step for curated extractors whose exact cells are not
    represented by generic vector-cell discovery. It never guesses IDs or
    geometry: the reviewer names stored field IDs and attests to the evidence.
    """
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
    if not isinstance(field_ids, list) or not field_ids:
        raise ValueError("field_ids must be a non-empty list")
    if any(not isinstance(field_id, str) or not field_id.strip() for field_id in field_ids):
        raise ValueError("field_ids must contain non-empty strings")
    if len(set(field_ids)) != len(field_ids):
        raise ValueError("field_ids must be unique")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer must be non-empty text")
    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("rationale must be non-empty text")

    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        artifact = connection.execute(
            "SELECT resource_kind, page_count FROM artifacts WHERE sha256=?", (source_sha256,),
        ).fetchone()
        if artifact is None:
            raise ValueError("source PDF hash is not catalogued")
        if artifact["resource_kind"] != "standard_print_pdf_candidate":
            raise ValueError("static candidate review requires a standard-print PDF")
        placeholders = ",".join("?" for _ in field_ids)
        rows = connection.execute(
            "SELECT * FROM static_field_candidates WHERE sha256=? "
            f"AND field_id IN ({placeholders}) ORDER BY field_id",
            (source_sha256, *field_ids),
        ).fetchall()
        if {row["field_id"] for row in rows} != set(field_ids):
            raise ValueError("one or more field IDs are not candidates on the selected source PDF")
        if any(row["status"] != "geometry_candidate_review_required" for row in rows):
            raise ValueError("only review-required static candidates can be promoted")
        if any(row["page_index"] < 0 or row["page_index"] >= artifact["page_count"]
               or row["x1"] <= row["x0"] or row["y1"] <= row["y0"]
               for row in rows):
            raise ValueError("a selected candidate has invalid page geometry")

        promoted = []
        with connection:
            for row in rows:
                candidate = dict(row)
                fingerprint = hashlib.sha256(json.dumps(
                    candidate, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                ).encode()).hexdigest()
                evidence = json.loads(candidate["evidence_json"] or "{}")
                evidence["review"] = {
                    "review_status": "reviewed_static_mapping",
                    "reviewer": reviewer.strip(),
                    "rationale": rationale.strip(),
                    "source_sha256": source_sha256,
                    "candidate_fingerprint": fingerprint,
                }
                connection.execute(
                    "INSERT INTO static_field_candidate_reviews(sha256,field_id,candidate_fingerprint,reviewer,rationale) "
                    "VALUES (?,?,?,?,?)",
                    (source_sha256, row["field_id"], fingerprint, reviewer.strip(), rationale.strip()),
                )
                connection.execute(
                    "UPDATE static_field_candidates SET status='reviewed_static_mapping',evidence_json=? "
                    "WHERE sha256=? AND field_id=? AND status='geometry_candidate_review_required'",
                    (json.dumps(evidence, ensure_ascii=False, sort_keys=True), source_sha256, row["field_id"]),
                )
                promoted.append(row["field_id"])
        return {
            "contract_version": "1",
            "operation": "review_static_field_candidates",
            "source_sha256": source_sha256,
            "reviewer": reviewer.strip(),
            "review_status": "reviewed_static_mapping",
            "reviewed_field_ids": promoted,
            "reviewed_count": len(promoted),
        }
    finally:
        connection.close()


def _vector_cells(page: Any) -> list[tuple[Any, str]]:
    """Find compact closed cells and three-sided open cells drawn with vectors."""
    rects: dict[tuple[float, float, float, float], Any] = {}
    explicit_rectangle_keys: set[tuple[float, float, float, float]] = set()
    horizontal: list[tuple[float, float, float]] = []
    vertical: list[tuple[float, float, float]] = []
    if isinstance(page, PageGeometry):
        is_pdfium_geometry = any(
            item.values().get("backend") == "pypdfium2" for item in page.objects
        )
        if not is_pdfium_geometry:
            for item in page.of_kind("curve"):
                path = item.values().get("path", ())
                if path and all(part[0] in {"m", "l", "h"} for part in path):
                    x0, y0, x1, y1 = (item.bbox.left, item.bbox.top, item.bbox.right, item.bbox.bottom)
                    if x1 - x0 <= 420 and y1 - y0 <= 42:
                        _keep_cell(rects, _Box(x0, y0, x1, y1))
                        explicit_rectangle_keys.add(tuple(round(v, 2) for v in (x0, y0, x1, y1)))
                        horizontal.extend(((round(y0, 2), x0, x1), (round(y1, 2), x0, x1)))
                        vertical.extend(((round(x0, 2), y0, y1), (round(x1, 2), y0, y1)))
        for item in page.of_kind("rect"):
            x0, y0, x1, y1 = item.bbox.left, item.bbox.top, item.bbox.right, item.bbox.bottom
            _keep_cell(rects, _Box(x0, y0, x1, y1))
            explicit_rectangle_keys.add(tuple(round(v, 2) for v in (x0, y0, x1, y1)))
            horizontal.extend(((round(y0, 2), x0, x1), (round(y1, 2), x0, x1)))
            vertical.extend(((round(x0, 2), y0, y1), (round(x1, 2), y0, y1)))
        if is_pdfium_geometry:
            geometry_horizontal, geometry_vertical = page.axis_aligned_segments()
        else:
            geometry_horizontal = []
            geometry_vertical = []
            for item in page.of_kind("line"):
                values = item.values()
                x0, y0, x1, y1 = (float(values[key]) for key in ("x0", "top", "x1", "bottom"))
                if abs(y0 - y1) < .15:
                    geometry_horizontal.append((round((y0 + y1) / 2, 2), min(x0, x1), max(x0, x1)))
                elif abs(x0 - x1) < .15:
                    geometry_vertical.append((round((x0 + x1) / 2, 2), min(y0, y1), max(y0, y1)))
        horizontal.extend((round(y, 2), x0, x1) for y, x0, x1 in geometry_horizontal)
        vertical.extend((round(x, 2), y0, y1) for x, y0, y1 in geometry_vertical)
    elif hasattr(page, "get_drawings"):
        for drawing in page.get_drawings():
            for item in drawing["items"]:
                if item[0] == "re":
                    r = item[1]
                    x0, y0, x1, y1 = (float(value) for value in r)
                    _keep_cell(rects, _Box(x0, y0, x1, y1))
                    explicit_rectangle_keys.add(tuple(round(v, 2) for v in (x0, y0, x1, y1)))
                    horizontal.extend(((round(y0, 2), x0, x1), (round(y1, 2), x0, x1)))
                    vertical.extend(((round(x0, 2), y0, y1), (round(x1, 2), y0, y1)))
                elif item[0] == "l":
                    a, b = item[1:3]
                    if abs(a.y - b.y) < .15:
                        horizontal.append((round(float(a.y), 2), min(float(a.x), float(b.x)),
                                           max(float(a.x), float(b.x))))
                    elif abs(a.x - b.x) < .15:
                        vertical.append((round(float(a.x), 2), min(float(a.y), float(b.y)),
                                         max(float(a.y), float(b.y))))
    else:
        for item in page.curves:
            path = item.get("path", [])
            if path and all(part[0] in {"m", "l", "h"} for part in path):
                x0, y0, x1, y1 = (float(item[key]) for key in ("x0", "top", "x1", "bottom"))
                if x1 - x0 <= 420 and y1 - y0 <= 42:
                    _keep_cell(rects, _Box(x0, y0, x1, y1))
                    explicit_rectangle_keys.add(tuple(round(v, 2) for v in (x0, y0, x1, y1)))
                    horizontal.extend(((round(y0, 2), x0, x1), (round(y1, 2), x0, x1)))
                    vertical.extend(((round(x0, 2), y0, y1), (round(x1, 2), y0, y1)))
        for item in page.rects:
            x0, y0, x1, y1 = (float(item[key]) for key in ("x0", "top", "x1", "bottom"))
            _keep_cell(rects, _Box(x0, y0, x1, y1))
            explicit_rectangle_keys.add(tuple(round(v, 2) for v in (x0, y0, x1, y1)))
            horizontal.extend(((round(y0, 2), x0, x1), (round(y1, 2), x0, x1)))
            vertical.extend(((round(x0, 2), y0, y1), (round(x1, 2), y0, y1)))
        for item in page.lines:
            x0, y0, x1, y1 = (float(item[key]) for key in ("x0", "top", "x1", "bottom"))
            if abs(y0 - y1) < .15:
                horizontal.append((round((y0 + y1) / 2, 2), min(x0, x1), max(x0, x1)))
            elif abs(x0 - x1) < .15:
                vertical.append((round((x0 + x1) / 2, 2), min(y0, y1), max(y0, y1)))
    # Line-only box paths occur in CRA templates. Pair matching horizontal edges
    # and require both vertical sides to span the same top/bottom coordinates.
    h_by_y: dict[float, list[tuple[float, float]]] = {}
    for y, x0, x1 in horizontal:
        h_by_y.setdefault(y, []).append((x0, x1))
    v_by_x: dict[float, list[tuple[float, float]]] = {}
    for x, y0, y1 in vertical:
        v_by_x.setdefault(x, []).append((y0, y1))
    ys = sorted(h_by_y)
    for top_index, top in enumerate(ys):
        for bottom in ys[top_index + 1:]:
            height = bottom - top
            if height > 42:
                break
            if height < 7:
                continue
            for left, right in h_by_y[top]:
                width = right - left
                if width < 18 or width > 420:
                    continue
                if not _span_exists(h_by_y[bottom], left, right):
                    continue
                if not _covers(v_by_x, left, top, bottom) or not _covers(v_by_x, right, top, bottom):
                    continue
                _keep_cell(rects, _Box(left, top, right, bottom))
    closed_rects: dict[tuple[float, float, float, float], Any] = {}
    ordered_closed = sorted(
        rects.items(), key=lambda item: (
            item[0] not in explicit_rectangle_keys,
            item[0][1], item[0][0], item[0][3], item[0][2],
        ),
    )


    for key, rect in ordered_closed:
        if not _near_geometry(key, closed_rects):
            closed_rects[key] = rect
    closed_keys = set(closed_rects)
    open_rects: dict[tuple[float, float, float, float], Any] = {}
    for left in sorted(v_by_x):
        for right in sorted(x for x in v_by_x if x > left):
            width = right - left
            if width < 18 or width > 420:
                continue
            for left_y0, left_y1 in v_by_x[left]:
                for right_y0, right_y1 in v_by_x[right]:
                    if abs(left_y0 - right_y0) > .45 or abs(left_y1 - right_y1) > .45:
                        continue
                    top, bottom = round((left_y0 + right_y0) / 2, 2), round((left_y1 + right_y1) / 2, 2)
                    height = bottom - top
                    if height < 7 or height > 42:
                        continue
                    has_top = _span_exists(h_by_y.get(round(top, 2), []), left, right)
                    has_bottom = _span_exists(h_by_y.get(round(bottom, 2), []), left, right)
                    if has_top == has_bottom:
                        continue
                    rect = _Box(left, top, right, bottom)
                    key = tuple(round(float(v), 2) for v in rect)
                    if not _near_geometry(key, closed_keys) and not _near_geometry(key, open_rects):
                        if 18 <= rect.width <= 420 and 7 <= rect.height <= 42:
                            open_rects[key] = rect
    return sorted(
        ((rect, "closed") for rect in closed_rects.values()),
        key=lambda item: (item[0].y0, item[0].x0, item[0].y1, item[0].x1),
    ) + sorted(
        ((rect, "open_three_sided") for rect in open_rects.values()),
        key=lambda item: (item[0].y0, item[0].x0, item[0].y1, item[0].x1),
    )


def _merge_raster_segments(
    segments: list[tuple[int, int, int]],
) -> list[tuple[float, float, float]]:
    """Merge pixel runs for the same printed rule into one stable segment."""
    groups: list[list[tuple[int, int, int]]] = []
    for segment in sorted(segments, key=lambda item: (item[1], item[2], item[0])):
        matching = next((group for group in reversed(groups)
                         if abs(segment[1] - group[0][1]) <= 3
                         and abs(segment[2] - group[0][2]) <= 3
                         and abs(segment[0] - group[-1][0]) <= 3), None)
        if matching is None:
            groups.append([segment])
        else:
            matching.append(segment)
    return [
        (sum(item[0] for item in group) / len(group),
         sum(item[1] for item in group) / len(group),
         sum(item[2] for item in group) / len(group))
        for group in groups
    ]


def _estimate_raster_skew(pdf_bytes: bytes, page_index: int) -> float:
    """Estimate a small page rotation from horizontal ink concentration.

    Nine low-resolution renders avoid requiring an optional image-processing
    dependency. A material gain over the unrotated score is required before
    changing the measured geometry.
    """
    scores: list[tuple[int, float]] = []
    translation = bytes(1 if value < 210 else 0 for value in range(256))
    raster_page = render_pdf_raster(pdf_bytes, page_index, scale=1.0)
    source = Image.frombytes("L", (raster_page.pixel_width, raster_page.pixel_height), raster_page.grayscale)
    for step in range(-8, 9, 2):
        angle = step / 10
        pixmap = source.rotate(
            angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255,
        )
        if pixmap.mode != "L":
            continue
        mask = pixmap.tobytes().translate(translation)
        row_width = pixmap.width
        score = sum(
            count * count
            for count in (
                mask[y * row_width:(y + 1) * row_width].count(1)
                for y in range(pixmap.height)
            )
            if count > 30
        )
        scores.append((score, angle))
    if not scores:
        return 0.0
    best_score, best_angle = max(scores, key=lambda item: (item[0], -abs(item[1])))
    zero_score = next((score for score, angle in scores if angle == 0), 0)
    if best_angle == 0 or best_score <= zero_score * 1.1:
        return 0.0
    return best_angle


def _raster_cells(
    pdf_bytes: bytes, page_index: int, width_points: float, height_points: float,
) -> tuple[list[tuple[_Box, str]], dict[str, str]]:
    """Find review-only raster cells, deskewing only when the score improves."""
    raster_page = render_pdf_raster(pdf_bytes, page_index, scale=2.0)
    backend_info = {"name": raster_page.backend, "version": raster_page.backend_version}
    base_pixmap = Image.frombytes(
        "L", (raster_page.pixel_width, raster_page.pixel_height), raster_page.grayscale,
    )
    base_rect = _Box(0, 0, width_points, height_points)
    scale_x = base_pixmap.width / base_rect.width
    scale_y = base_pixmap.height / base_rect.height
    base_cells = _raster_cells_from_pixmap(base_rect, _RasterPixmap(
        base_pixmap.width, base_pixmap.height, 1, base_pixmap.tobytes(),
    ))
    angle = _estimate_raster_skew(pdf_bytes, page_index)
    if angle == 0:
        return base_cells, backend_info

    rotated_pixmap = base_pixmap.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255)
    rotated_page_rect = _Box(
        base_rect.x0, base_rect.y0,
        base_rect.x0 + rotated_pixmap.width / scale_x,
        base_rect.y0 + rotated_pixmap.height / scale_y,
    )
    rotated_cells = _raster_cells_from_pixmap(rotated_page_rect, _RasterPixmap(
        rotated_pixmap.width, rotated_pixmap.height, 1, rotated_pixmap.tobytes(),
    ))
    if len(rotated_cells) <= len(base_cells):
        return base_cells, backend_info

    mapped: list[tuple[_Box, str]] = []
    for rect, boundary_status in rotated_cells:
        import math
        cx, cy = base_pixmap.width / 2, base_pixmap.height / 2
        rcx, rcy = rotated_pixmap.width / 2, rotated_pixmap.height / 2
        radians = math.radians(angle)
        points = []
        for x, y in ((rect.x0, rect.y0), (rect.x1, rect.y0), (rect.x1, rect.y1), (rect.x0, rect.y1)):
            px, py = x * scale_x - rcx, y * scale_y - rcy
            points.append(((px * math.cos(radians) - py * math.sin(radians) + cx) / scale_x,
                           (px * math.sin(radians) + py * math.cos(radians) + cy) / scale_y))
        original_rect = _Box(max(base_rect.x0, min(p[0] for p in points)),
                             max(base_rect.y0, min(p[1] for p in points)),
                             min(base_rect.x1, max(p[0] for p in points)),
                             min(base_rect.y1, max(p[1] for p in points)))
        if original_rect.is_valid and not original_rect.is_empty:
            mapped.append((original_rect, boundary_status))
    return (mapped if len(mapped) > len(base_cells) else base_cells), backend_info


def _raster_cells_from_pixmap(
    page_rect: _Box, pixmap: _RasterPixmap,
) -> list[tuple[_Box, str]]:
    """Find axis-aligned closed answer cells in a full-page raster scan.

    Pixel geometry is only a review candidate. Labels, types, and semantic
    meanings still require OCR evidence and human review.
    """
    if pixmap.n != 1:
        return []
    width, height = pixmap.width, pixmap.height
    minimum_horizontal = max(1, int(18 / (page_rect.width / width)))
    minimum_vertical = max(1, int(7 / (page_rect.height / height)))
    horizontal_raw: list[tuple[int, int, int]] = []
    vertical_raw: list[tuple[int, int, int]] = []
    # Translate grayscale samples to a compact binary mask in C, then let the
    # regex engine find contiguous dark runs. The former nested Python loops
    # inspected every pixel twice and made full-page scans dominate corpus
    # replay time. Strided byte slices expose columns without a Python pixel
    # loop and preserve the same threshold/run endpoints.
    dark_pixels = pixmap.samples.translate(_DARK_PIXEL_TRANSLATION)
    for y in range(height):
        row_offset = y * width
        row = dark_pixels[row_offset:row_offset + width]
        horizontal_raw.extend(
            (y, match.start(), match.end() - 1)
            for match in _DARK_PIXEL_RUN.finditer(row)
            if match.end() - match.start() >= minimum_horizontal
        )
    for x in range(width):
        column = dark_pixels[x::width]
        vertical_raw.extend(
            (x, match.start(), match.end() - 1)
            for match in _DARK_PIXEL_RUN.finditer(column)
            if match.end() - match.start() >= minimum_vertical
        )

    horizontal = sorted(_merge_raster_segments(horizontal_raw), key=lambda item: item[0])
    vertical = _merge_raster_segments(vertical_raw)
    width_points = page_rect.width / width
    height_points = page_rect.height / height
    result: dict[tuple[float, float, float, float], _Box] = {}
    max_height_pixels = int(42 / height_points)
    for top_index, (top, top_left, top_right) in enumerate(horizontal):
        for bottom, bottom_left, bottom_right in horizontal[top_index + 1:]:
            if bottom - top > max_height_pixels:
                break
            cell_height = (bottom - top) * height_points
            if cell_height < 7 or cell_height > 42:
                continue
            if abs(top_left - bottom_left) > 3 or abs(top_right - bottom_right) > 3:
                continue
            left, right = (top_left + bottom_left) / 2, (top_right + bottom_right) / 2
            cell_width = (right - left) * width_points
            if cell_width < 18 or cell_width > 420:
                continue
            if any(
                left + 3 <= x <= right - 3
                and y0 <= top + 3 and y1 >= bottom - 3
                for x, y0, y1 in vertical
            ):
                # An internal vertical rule divides this outline into cells.
                continue
            if not any(abs(x - left) <= 3 and y0 <= top + 3 and y1 >= bottom - 3
                       for x, y0, y1 in vertical):
                continue
            if not any(abs(x - right) <= 3 and y0 <= top + 3 and y1 >= bottom - 3
                       for x, y0, y1 in vertical):
                continue
            rect = _Box(
                page_rect.x0 + left * width_points, page_rect.y0 + top * height_points,
                page_rect.x0 + right * width_points, page_rect.y0 + bottom * height_points,
            )
            key = tuple(round(float(value), 2) for value in rect)
            if not _near_geometry(key, result, tolerance=1.1):
                result[key] = rect

    # A scanned table uses continuous horizontal rules across adjacent cells,
    # so the row boundaries do not end at each cell's vertical edges. Pair the
    # vertical and horizontal rules to recover cells from that shared grid.
    for top_index, (top, _, _) in enumerate(horizontal):
        for bottom, _, _ in horizontal[top_index + 1:]:
            if bottom - top > max_height_pixels:
                break
            cell_height = (bottom - top) * height_points
            if cell_height < 7 or cell_height > 42:
                continue
            vertical_boundaries = sorted({
                round(x, 2) for x, y0, y1 in vertical
                if y0 <= top + 3 and y1 >= bottom - 3
            })
            adjacent_boundaries: list[float] = []
            for boundary in vertical_boundaries:
                if adjacent_boundaries and boundary - adjacent_boundaries[-1] <= 3:
                    adjacent_boundaries[-1] = (adjacent_boundaries[-1] + boundary) / 2
                else:
                    adjacent_boundaries.append(boundary)
            for left, right in zip(adjacent_boundaries, adjacent_boundaries[1:]):
                cell_width = (right - left) * width_points
                if cell_width < 18 or cell_width > 420:
                    continue
                top_is_printed = any(
                    abs(y - top) <= 3 and x0 <= left + 3 and x1 >= right - 3
                    for y, x0, x1 in horizontal
                )
                bottom_is_printed = any(
                    abs(y - bottom) <= 3 and x0 <= left + 3 and x1 >= right - 3
                    for y, x0, x1 in horizontal
                )
                if not top_is_printed or not bottom_is_printed:
                    continue
                if any(
                    top + 3 < y < bottom - 3
                    and x0 <= left + 3 and x1 >= right - 3
                    for y, x0, x1 in horizontal
                ):
                    continue
                rect = _Box(
                    page_rect.x0 + left * width_points, page_rect.y0 + top * height_points,
                    page_rect.x0 + right * width_points, page_rect.y0 + bottom * height_points,
                )
                key = tuple(round(float(value), 2) for value in rect)
                if not _near_geometry(key, result, tolerance=1.1):
                    result[key] = rect
    # Text strokes inside a scanned answer box can look like a second horizontal
    # rule. They produce partial rectangles with the same vertical sides as the
    # true outer box, so retain only the largest closed rectangle for those
    # sides.
    rectangles = list(result.values())
    outer_rectangles = [
        rect for rect in rectangles
        if not any(
            other is not rect
            and abs(other.x0 - rect.x0) <= 2 * width_points
            and abs(other.x1 - rect.x1) <= 2 * width_points
            and other.y0 <= rect.y0 + 2 * height_points
            and other.y1 >= rect.y1 - 2 * height_points
            and other.height > rect.height + 2 * height_points
            for other in rectangles
        )
    ]
    return [(rect, "raster_closed") for rect in sorted(
        outer_rectangles, key=lambda item: (item.y0, item.x0, item.y1, item.x1),
    )]
def _near_geometry(
    candidate: tuple[float, float, float, float],
    existing: Any,
    tolerance: float = .45,
) -> bool:
    """Treat sub-point coordinate noise as the same candidate geometry."""
    return any(max(abs(a - b) for a, b in zip(candidate, bbox)) <= tolerance for bbox in existing)


def _keep_cell(rects: dict[tuple[float, float, float, float], Any], rect: Any) -> None:
    if 18 <= rect.width <= 420 and 7 <= rect.height <= 42:
        key = tuple(round(float(v), 2) for v in rect)
        rects[key] = rect


def _span_exists(spans: list[tuple[float, float]], x0: float, x1: float) -> bool:
    return any(abs(left - x0) <= .45 and abs(right - x1) <= .45 for left, right in spans)


def _covers(lines: dict[float, list[tuple[float, float]]], x: float,
            top: float, bottom: float) -> bool:
    return any(abs(line_x - x) <= .45 and y0 <= top + .45 and y1 >= bottom - .45
               for line_x, intervals in lines.items() for y0, y1 in intervals)


def _text_spans(page: Any) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    if isinstance(page, PageGeometry):
        source_words = (
            {"text": word.text or "", "x0": word.bbox.left, "top": word.bbox.top,
             "x1": word.bbox.right, "bottom": word.bbox.bottom}
            for row in page.word_rows(y_tolerance=3.0) for word in row
        )
    else:
        source_words = page.extract_words(keep_blank_chars=False, use_text_flow=False,
                                          x_tolerance=1.5, y_tolerance=3)
    for word in source_words:
        text = " ".join(word["text"].split())
        if text:
            words.append({"text": text, "x0": word["x0"], "y0": word["top"],
                          "x1": word["x1"], "y1": word["bottom"],
                          "extraction_method": "embedded_text"})
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda item: ((item["y0"] + item["y1"]) / 2, item["x0"])):
        center = (word["y0"] + word["y1"]) / 2
        line = next((items for items in lines if abs(center - sum(
            (item["y0"] + item["y1"]) / 2 for item in items
        ) / len(items)) <= 2), None)
        if line is None:
            lines.append([word])
        else:
            line.append(word)
    spans: list[dict[str, Any]] = []
    for line in lines:
        run: list[dict[str, Any]] = []
        for word in sorted(line, key=lambda item: item["x0"]):
            if run and word["x0"] - run[-1]["x1"] > 4:
                spans.append(_join_word_run(run))
                run = []
            run.append(word)
        if run:
            spans.append(_join_word_run(run))
    return spans


def _join_word_run(words: list[dict[str, Any]]) -> dict[str, Any]:
    return {"text": " ".join(item["text"] for item in words),
            "x0": min(item["x0"] for item in words), "y0": min(item["y0"] for item in words),
            "x1": max(item["x1"] for item in words), "y1": max(item["y1"] for item in words),
            "extraction_method": "embedded_text"}


def _raster_image_rectangles(page: Any) -> list[list[float]]:
    """Return placed image rectangles without treating pixels as extracted fields."""
    rectangles: list[list[float]] = []
    if isinstance(page, PageGeometry):
        for image in page.of_kind("image"):
            rectangles.append([round(image.bbox.left, 2), round(image.bbox.top, 2),
                               round(image.bbox.right, 2), round(image.bbox.bottom, 2)])
    else:
        for image in page.images:
            rectangles.append([round(image["x0"], 2), round(image["top"], 2),
                               round(image["x1"], 2), round(image["bottom"], 2)])
    return sorted(rectangles)


def _spans_text_in_bbox(spans: list[dict[str, Any]], bbox: _Box) -> bool:
    return any(span["x0"] < bbox.x1 and span["x1"] > bbox.x0
               and span["y0"] < bbox.y1 and span["y1"] > bbox.y0 for span in spans)


def _union_bbox(spans: list[dict[str, Any]]) -> list[float] | None:
    if not spans:
        return None
    return [
        round(min(span["x0"] for span in spans), 2),
        round(min(span["y0"] for span in spans), 2),
        round(max(span["x1"] for span in spans), 2),
        round(max(span["y1"] for span in spans), 2),
    ]


def _suggest_identifier_cell_pairs(
    page_index: int, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Suggest cells aligned immediately to the right of printed numeric IDs.

    This is geometry evidence only. Suggestions never imply field semantics or
    write authorization and remain review-required, including tied alignments.
    """
    options_by_identifier: dict[tuple[str, tuple[float, ...]], list[tuple[tuple[float, float], dict[str, Any], list[float]]]] = {}
    for candidate in candidates:
        cell = candidate["bbox"]
        for evidence in candidate["printed_identifier_bboxes"]:
            identifier = evidence["identifier"]
            label = evidence["bbox"]
            horizontal_gap = round(cell[0] - label[2], 2)
            vertical_delta = round(abs((cell[1] + cell[3] - label[1] - label[3]) / 2), 2)
            if not -1 <= horizontal_gap <= 100 or vertical_delta > 5:
                continue
            key = (identifier, tuple(label))
            options_by_identifier.setdefault(key, []).append(
                ((vertical_delta, horizontal_gap), candidate, label)
            )
    suggestions: list[dict[str, Any]] = []
    for (identifier, label_key), options in sorted(options_by_identifier.items()):
        options.sort(key=lambda item: (item[0], item[1]["bbox"], item[1]["candidate_id"]))
        best_score = options[0][0]
        best_options = [item for item in options if item[0] == best_score]
        status = "ambiguous" if len(best_options) > 1 else "review_required"
        for score, candidate, label in best_options:
            coords = ":".join(f"{value:g}" for value in label_key)
            suggestions.append({
                "suggestion_id": f"p{page_index}:identifier:{identifier}:{coords}",
                "candidate_id": candidate["candidate_id"],
                "printed_identifier": identifier,
                "printed_identifier_bbox": label,
                "cell_bbox": candidate["bbox"],
                "horizontal_gap": score[1],
                "vertical_delta": score[0],
                "pairing_status": status,
                "review_status": "review_required",
                "writable": False,
            })
    return sorted(suggestions, key=lambda item: (
        item["printed_identifier"], item["printed_identifier_bbox"],
        item["candidate_id"],
    ))


def _printed_identifier_bboxes(
    cell: _Box, nearby: list[dict[str, Any]], identifiers: list[str],
) -> list[dict[str, Any]]:
    """Locate printed identifiers precisely instead of using the whole label line."""
    results: list[dict[str, Any]] = []
    for identifier in identifiers:
        hits: list[tuple[float, dict[str, Any]]] = []
        for hit in nearby:
            if identifier not in _printed_identifiers(hit["text"]):
                continue
            vertical_gap = max(cell.y0 - hit["y1"], hit["y0"] - cell.y1, 0)
            horizontal_gap = max(cell.x0 - hit["x1"], hit["x0"] - cell.x1, 0)
            if vertical_gap > max(4., cell.height * .75) or horizontal_gap > 320:
                continue
            hits.append((vertical_gap * 3 + horizontal_gap, hit))
        for _, hit in sorted(hits, key=lambda item: (item[0], item[1]["y0"], item[1]["x0"])):
            results.append({
                "identifier": identifier,
                "bbox": [round(hit["x0"], 2), round(hit["y0"], 2),
                         round(hit["x1"], 2), round(hit["y1"], 2)],
            })
    return results


def reviewed_static_label_anchor(
    candidate: dict[str, Any], printed_identifier: str | None,
) -> tuple[list[float], str]:
    """Choose the exact printed-ID rectangle as the reviewed field's anchor."""
    if printed_identifier is not None:
        matches = [item for item in candidate.get("printed_identifier_bboxes", [])
                   if item.get("identifier") == printed_identifier]
        if not matches:
            raise ValueError(
                f"candidate {candidate.get('candidate_id')!r} has no exact rectangle "
                f"for printed identifier {printed_identifier!r}"
            )
        x0, y0, x1, y1 = candidate["bbox"]

        def distance(item: dict[str, Any]) -> tuple[float, float, float]:
            bx0, by0, bx1, by1 = item["bbox"]
            dx = max(x0 - bx1, bx0 - x1, 0)
            dy = max(y0 - by1, by0 - y1, 0)
            return dy * 3 + dx, by0, bx0

        selected = min(matches, key=distance)
        return selected["bbox"], printed_identifier
    label_bbox = candidate.get("label_bbox_candidate")
    label_text = candidate.get("label_text_candidate", "")
    if not label_bbox or not label_text:
        raise ValueError(f"candidate {candidate.get('candidate_id')!r} has no text label rectangle")
    return label_bbox, label_text


def _nearby_spans(spans: list[dict[str, Any]], rect: _Box) -> list[dict[str, Any]]:
    found = []
    for span in spans:
        vertical_gap = max(rect.y0 - span["y1"], span["y0"] - rect.y1, 0)
        horizontal_gap = max(rect.x0 - span["x1"], span["x0"] - rect.x1, 0)
        if vertical_gap <= max(2., rect.height * .25) and horizontal_gap <= 320:
            found.append((vertical_gap * 3 + horizontal_gap, span))
    return [span for _, span in sorted(found, key=lambda pair: (pair[0], pair[1]["y0"], pair[1]["x0"]))]


def _select_label_spans(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Select the nearest left-label cluster on each text line.

    OCR commonly puts adjacent field labels on the same baseline. A broad
    nearby-text radius is useful for discovery, but treating every span to the
    left of a cell as its label leaks neighboring line numbers. Group spans by
    baseline, join contiguous runs, and retain the run nearest the cell.
    """
    if not spans:
        return []
    lines: list[list[dict[str, Any]]] = []
    for span in sorted(spans, key=lambda item: ((item["y0"] + item["y1"]) / 2, item["x0"])):
        center = (span["y0"] + span["y1"]) / 2
        line = next((items for items in lines if abs(
            center - sum((item["y0"] + item["y1"]) / 2 for item in items) / len(items)
        ) <= max(2.0, min(span["y1"] - span["y0"], items[0]["y1"] - items[0]["y0"]) * .35)), None)
        if line is None:
            lines.append([span])
        else:
            line.append(span)

    selected: list[dict[str, Any]] = []
    for line in lines:
        clusters: list[list[dict[str, Any]]] = []
        for span in sorted(line, key=lambda item: item["x0"]):
            if clusters and span["x0"] - max(item["x1"] for item in clusters[-1]) <= 16:
                clusters[-1].append(span)
            else:
                clusters.append([span])
        nearest = max(clusters, key=lambda items: max(item["x1"] for item in items))
        selected.extend(nearest)
    return sorted(selected, key=lambda item: (item["y0"], item["x0"]))
