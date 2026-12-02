"""Read and overlay explicitly mapped fields on static, standard-print CRA PDFs."""

from __future__ import annotations

import hashlib
import json
import os
import re
import statistics
import subprocess
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
import sqlite3
import tempfile
from typing import Any, Mapping, Sequence

import pdfplumber
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from .pdf_safety import ensure_unsigned_pdf
from .generic_intake import _PDFIUM_LOCK, _tesseract_page_text
from .pdf_geometry import PageGeometry, PdfGeometryBackend, Rect, read_pdf_geometry


def _static_mapping_sha256(database_path: str | Path, source_sha256: str) -> str:
    """Fingerprint the reviewed static fields and source layout versions used by fill."""
    queries = [
        ("static_field_candidates", "SELECT * FROM static_field_candidates WHERE sha256=? ORDER BY field_id"),
        ("static_field_references", "SELECT * FROM static_field_references WHERE sha256=? ORDER BY source_field_id, target_form_id, target_identifier"),
        ("static_layout_runs", "SELECT * FROM static_layout_runs WHERE source_sha256=? ORDER BY extractor_version"),
        ("static_layout_mapping_overrides", "SELECT * FROM static_layout_mapping_overrides WHERE source_sha256=? AND active=1 ORDER BY extractor_version, candidate_id, revision"),
        ("pages", "SELECT * FROM pages WHERE sha256=? ORDER BY page_index"),
    ]
    snapshot = {}
    with sqlite3.connect(database_path) as db:
        for table, query in queries:
            cursor = db.execute(query, (source_sha256,))
            snapshot[table] = {
                "columns": [column[0] for column in cursor.description or []],
                "rows": [list(row) for row in cursor],
            }
    payload = json.dumps(snapshot, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _static_fields(
    database_path: str | Path,
    form_id: str,
    edition_id: str,
    language: str,
    field_ids: Sequence[str] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        artifacts = [dict(row) for row in db.execute(
            "SELECT f.family, a.sha256, a.resource_kind, a.page_count, a.language "
            "FROM forms f JOIN editions e ON e.form_id=f.form_id "
            "JOIN artifacts a ON a.edition_id=e.edition_id "
            "WHERE f.form_id=? AND e.edition_id=? AND a.language=? ORDER BY a.sha256",
            (form_id, edition_id, language),
        )]
        if len(artifacts) != 1:
            raise ValueError("catalog must contain exactly one artifact for the selected static form edition and language")
        artifact = artifacts[0]
        if artifact["resource_kind"] != "standard_print_pdf_candidate":
            raise ValueError("selected artifact is not catalogued as a standard-print PDF")
        query = (
            "SELECT field_id, page_index, identifier_kind, printed_identifier, occurrence, value_type, "
            "description, x0, y0, x1, y1, decimal_divider_x, label_x0, label_y0, label_x1, label_y1, "
            "coordinate_space, extraction_method, evidence_json, status "
            "FROM static_field_candidates WHERE sha256=? AND status='reviewed_static_mapping'"
        )
        params: list[Any] = [artifact["sha256"]]
        if field_ids is not None:
            if not field_ids or any(not isinstance(field_id, str) for field_id in field_ids):
                raise ValueError("field_ids must be a non-empty list of field ID strings")
            placeholders = ",".join("?" for _ in field_ids)
            query += f" AND field_id IN ({placeholders})"
            params.extend(field_ids)
        query += " ORDER BY field_id"
        fields = [dict(row) for row in db.execute(query, params)]
    for field in fields:
        field["evidence"] = json.loads(field.pop("evidence_json") or "{}")
    if field_ids is not None and {field["field_id"] for field in fields} != set(field_ids):
        raise ValueError("one or more requested fields are not mapped on the selected artifact")
    return artifact, fields


def _fingerprint_text(value: str) -> str:
    """Normalize page text for exact, whitespace-insensitive source-anchor matching."""
    return re.sub(r"\s+", "", value).casefold()


def _static_identity_anchors(
    database_path: str | Path, sha256: str, page_count: int,
) -> dict[int, list[str]]:
    with sqlite3.connect(database_path) as db:
        rows = db.execute(
            "SELECT page_index, text FROM page_text_spans WHERE sha256=? ORDER BY page_index, span_index",
            (sha256,),
        ).fetchall()
    by_page: dict[int, list[str]] = {}
    for page_index, text in rows:
        normalized = _fingerprint_text(str(text))
        letters = sum(character.isalpha() for character in normalized)
        if len(normalized) < 36 or letters < 24 or page_index >= page_count:
            continue
        by_page.setdefault(int(page_index), []).append(normalized)
    # Use a small set of long, stable text spans spread across the document. This
    # keeps identification cheap while requiring evidence from distant pages.
    pages = sorted(by_page)
    if not pages:
        return {}
    selected_positions = sorted({round(index * (len(pages) - 1) / min(7, len(pages) - 1))
                                 for index in range(min(7, len(pages)))}) if len(pages) > 1 else [0]
    anchors: dict[int, list[str]] = {}
    for position in selected_positions:
        page_index = pages[position]
        unique = sorted(set(by_page[page_index]), key=len, reverse=True)
        anchors[page_index] = unique[:3]
    return anchors


def resolve_static_identity(
    pdf_path: str | Path,
    database_path: str | Path,
    form_id: str | None = None,
    edition_id: str | None = None,
    language: str | None = None,
    artifact_sha256: str | None = None,
    *, backend: PdfGeometryBackend | None = None,
) -> tuple[str, str, str, str]:
    """Resolve a mapped static PDF using its catalogued text fingerprint, without an LLM."""
    source = Path(pdf_path)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    pages = read_pdf_geometry(source.read_bytes(), backend=backend)
    page_count = len(pages)
    input_text = [_fingerprint_text(page.text) for page in pages]

    clauses = ["a.resource_kind='standard_print_pdf_candidate'",
               "EXISTS (SELECT 1 FROM static_field_candidates s WHERE s.sha256=a.sha256)"]
    params: list[Any] = []
    for column, value in (("f.form_id", form_id), ("e.edition_id", edition_id),
                          ("a.language", language), ("a.sha256", artifact_sha256)):
        if value is not None:
            clauses.append(f"{column}=?")
            params.append(value)
    with sqlite3.connect(database_path) as db:
        rows = db.execute(
            "SELECT f.family, f.form_id, e.edition_id, a.language, a.sha256, a.page_count "
            "FROM forms f JOIN editions e ON e.form_id=f.form_id "
            "JOIN artifacts a ON a.edition_id=e.edition_id WHERE " + " AND ".join(clauses) +
            " ORDER BY f.form_id, e.edition_id, a.language",
            params,
        ).fetchall()

    matches: list[tuple[str, str, str, str, str, float]] = []
    for family, candidate_form, candidate_edition, candidate_language, sha256, candidate_pages in rows:
        if int(candidate_pages) != page_count:
            continue
        if digest == sha256:
            matches.append((family, candidate_form, candidate_edition, candidate_language, sha256, 1.0))
            continue
        anchors = _static_identity_anchors(database_path, sha256, page_count)
        total = sum(len(page_anchors) for page_anchors in anchors.values())
        if total < 6:
            continue
        matched = sum(
            anchor in input_text[page_index]
            for page_index, page_anchors in anchors.items()
            for anchor in page_anchors
        )
        matched_pages = sum(
            any(anchor in input_text[page_index] for anchor in page_anchors)
            for page_index, page_anchors in anchors.items()
        )
        score = matched / total
        required_pages = min(3, len(anchors))
        if score >= 0.90 and matched_pages >= required_pages:
            matches.append((family, candidate_form, candidate_edition, candidate_language, sha256, score))

    if not matches:
        raise ValueError(
            "static PDF identity unresolved by catalogued content fingerprint; "
            "provide --form, --edition, and --language or a catalogued --artifact-sha256"
        )
    if len(matches) != 1:
        choices = sorted({f"{row[1]}/{row[2]}/{row[3]}" for row in matches})
        raise ValueError(
            "static PDF identity is ambiguous across catalogued artifacts: " + ", ".join(choices)
        )
    family, resolved_form, resolved_edition, resolved_language, resolved_sha, _ = matches[0]
    return family, resolved_form, resolved_edition, resolved_language


def _numeric_input(value: Any, value_type: str = "decimal") -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("numeric fields require a string, integer, or Decimal value")
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("numeric field value is invalid") from exc
    if not amount.is_finite() or amount.as_tuple().exponent < -2:
        raise ValueError("numeric field value must be finite and have at most two fractional digits")
    if value_type == "integer":
        if amount != amount.to_integral_value():
            raise ValueError("integer field value must be a whole number")
        return format(amount.quantize(Decimal("1")), "f")
    return format(amount.quantize(Decimal("0.01")), "f")


def _field_anchor_text(field: Mapping[str, Any]) -> str:
    anchor = field.get("evidence", {}).get("runtime_anchor_text")
    if isinstance(anchor, str) and anchor:
        return anchor
    printed_identifier = field.get("printed_identifier")
    if isinstance(printed_identifier, str) and printed_identifier:
        return printed_identifier
    anchor = field.get("evidence", {}).get("anchor_text")
    if isinstance(anchor, str) and anchor:
        return anchor
    raise ValueError(f"static field has no printed identifier or localized text anchor: {field['field_id']}")


def _read_field_value_geometry(
    page: PageGeometry, field: dict[str, Any], *, verify_label: bool = True,
) -> dict[str, Any]:
    """Read an embedded-text field using backend-neutral positioned geometry."""
    geometry_evidence = {
        "page_index": field["page_index"],
        "bbox": [field["x0"], field["y0"], field["x1"], field["y1"]],
        "coordinate_space": field["coordinate_space"],
    }
    if field.get("decimal_divider_x") is not None:
        geometry_evidence["decimal_divider_x"] = field["decimal_divider_x"]
        geometry_evidence["component_bboxes"] = [
            [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]],
            [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]],
        ]
    anchor_text = _field_anchor_text(field)
    label_text = " ".join(page.text_in_rect(Rect(
        field["label_x0"], field["label_y0"], field["label_x1"], field["label_y1"],
    )).split())
    if verify_label and anchor_text not in label_text:
        return {
            "field_id": field["field_id"], "identifier_kind": field["identifier_kind"],
            "printed_identifier": field["printed_identifier"], "occurrence": field["occurrence"],
            "value_type": field["value_type"], "value": None, "raw_value": None,
            "value_status": "unresolved", "description": field["description"],
            "method": "static_pdf_text", "evidence": [geometry_evidence],
        }
    bbox = (field["x0"], field["y0"], field["x1"], field["y1"])
    divider = field.get("decimal_divider_x")
    if divider is not None and field["value_type"] == "decimal":
        whole = " ".join(page.text_in_rect(Rect(bbox[0], bbox[1], divider, bbox[3])).split())
        fraction = " ".join(page.text_in_rect(Rect(divider, bbox[1], bbox[2], bbox[3])).split())
        raw_value = f"{whole}.{fraction}" if whole or fraction else ""
    else:
        raw_value = " ".join(page.text_in_rect(Rect(*bbox)).split())
    if not raw_value:
        value, value_status = None, "blank"
    elif field["value_type"] in {"decimal", "percentage", "integer"}:
        normalized = raw_value.replace(",", "").replace("$", "").replace(" ", "")
        try:
            amount = Decimal(normalized)
            if (not amount.is_finite()
                    or (field["value_type"] == "integer" and amount != amount.to_integral_value())):
                raise InvalidOperation
            value, value_status = format(amount, "f"), "present"
        except InvalidOperation:
            value, value_status = None, "unreadable"
    else:
        value, value_status = raw_value, "present"
    return {
        "field_id": field["field_id"], "identifier_kind": field["identifier_kind"],
        "printed_identifier": field["printed_identifier"], "occurrence": field["occurrence"],
        "value_type": field["value_type"], "value": value, "raw_value": raw_value or None,
        "value_status": value_status, "description": field["description"],
        "method": "static_pdf_text", "evidence": [geometry_evidence],
    }


def _translate_static_field(field: dict[str, Any], transform: Mapping[str, Any]) -> dict[str, Any]:
    translated = dict(field)
    dx, dy = transform["offset_x"], transform["offset_y"]
    for key in ("x0", "x1", "label_x0", "label_x1"):
        translated[key] = field[key] + dx
    for key in ("y0", "y1", "label_y0", "label_y1"):
        translated[key] = field[key] + dy
    if field.get("decimal_divider_x") is not None:
        translated["decimal_divider_x"] = field["decimal_divider_x"] + dx
    return translated


def _compose_page_transforms(
    placement: Mapping[str, Any], content: Mapping[str, Any],
) -> dict[str, Any]:
    a, c, e, b, d, f = placement["matrix"]
    ta, tc, te, tb, td, tf = content["matrix"]
    matrix = [a * ta + c * tb, a * tc + c * td, a * te + c * tf + e,
              b * ta + d * tb, b * tc + d * td, b * te + d * tf + f]
    result = dict(placement)
    result["matrix"] = matrix
    result["offset_x"], result["offset_y"] = matrix[2], matrix[5]
    if "content_translation" in content:
        result["content_translation"] = content["content_translation"]
        result["method"] = f"{placement['method']}+ocr_anchor_content_translation"
    return result


def read_static_form(
    pdf_path: str | Path,
    database_path: str | Path,
    form_id: str | None = None,
    edition_id: str | None = None,
    language: str | None = None,
    field_ids: Sequence[str] | None = None,
    ocr: bool = False,
    artifact_sha256: str | None = None,
    *, backend: PdfGeometryBackend | None = None,
) -> dict[str, Any]:
    """Read mapped values from a standard-print PDF, optionally OCRing mapped pages."""
    inferred_identity = any(value is None for value in (form_id, edition_id, language))
    if inferred_identity or artifact_sha256 is not None:
        family, form_id, edition_id, language = resolve_static_identity(
            pdf_path, database_path, form_id, edition_id, language, artifact_sha256,
            backend=backend,
        )
        identity_method = "catalogued_content_fingerprint"
    else:
        with sqlite3.connect(database_path) as db:
            row = db.execute("SELECT family FROM forms WHERE form_id=?", (form_id,)).fetchone()
        if row is None:
            raise ValueError(f"unknown static form ID: {form_id}")
        family = row[0]
        identity_method = "provided_hints"
    assert form_id is not None and edition_id is not None and language is not None
    artifact, fields = _static_fields(database_path, form_id, edition_id, language, field_ids)
    if artifact_sha256 is not None and artifact["sha256"] != artifact_sha256:
        raise ValueError("artifact SHA-256 hint does not match the selected static form edition and language")
    source = Path(pdf_path)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if not ocr:
        pages = read_pdf_geometry(source.read_bytes(), backend=backend)
        if len(pages) != artifact["page_count"]:
            raise ValueError("PDF page count does not match the selected static form edition")
        _, alignment_fields = _static_fields(database_path, form_id, edition_id, language)
        selected_pages = {int(field["page_index"]) for field in fields}
        if digest != artifact["sha256"]:
            matched_pages = 0
            for page_index in selected_pages:
                page_fields = [field for field in alignment_fields
                               if int(field["page_index"]) == page_index]
                if not page_fields:
                    continue
                anchor = page_fields[0]
                label = " ".join(pages[page_index].text_in_rect(Rect(
                    anchor["label_x0"], anchor["label_y0"],
                    anchor["label_x1"], anchor["label_y1"],
                )).split())
                if _field_anchor_text(anchor) not in label:
                    continue
                matched_pages += 1
            if not selected_pages or matched_pages != len(selected_pages):
                raise ValueError(
                    "static PDF text does not align with the selected form edition "
                    f"({matched_pages}/{len(selected_pages)} mapped-page anchors matched)"
                )
        values = []
        for field in fields:
            if int(field["page_index"]) >= len(pages):
                raise ValueError(f"static field {field['field_id']} points outside the PDF")
            values.append(_read_field_value_geometry(pages[int(field["page_index"])], field))
    else:
        with pdfium.PdfDocument(source.read_bytes()) as document:
            if len(document) != artifact["page_count"]:
                raise ValueError("PDF page count does not match the selected static form edition")
            _, alignment_fields = _static_fields(database_path, form_id, edition_id, language)
            selected_pages = {field["page_index"] for field in fields}
            page_refs = {page_index: document[page_index] for page_index in selected_pages}
            alignment_fields = [field for field in alignment_fields if field["page_index"] in selected_pages]
            ocr_spans: dict[int, list[dict[str, Any]]] = {}
            page_transforms: dict[int, dict[str, Any]] = {}
            ocr_transforms: dict[int, dict[str, Any]] = {}
            ocr_documents: list[Any] = []
            pdfium_pages: dict[int, Any] = {}
            ocr_language = "eng" if language == "en" else "fra"
            page_sizes = _static_page_sizes(database_path, artifact["sha256"], sorted(selected_pages))
            for page_index in sorted(selected_pages):
                try:
                    page_transforms[page_index] = _static_page_transform(
                        page_refs[page_index], *page_sizes[page_index],
                    )
                    ocr_page, ocr_document = _canonical_ocr_page(
                        document, page_refs[page_index], *page_sizes[page_index],
                        page_transforms[page_index],
                    )
                    ocr_documents.append(ocr_document)
                    page_refs[page_index] = ocr_page
                    pdfium_pages[page_index] = ocr_page
                    _, ocr_spans[page_index] = _tesseract_page_text(
                        ocr_page, dpi=300, language=ocr_language,
                    )
                except Exception as exc:
                    raise ValueError(f"OCR could not process mapped page {page_index}: {exc}") from exc
            for page_index in selected_pages:
                ocr_transforms[page_index] = _identity_page_transform()
                if digest == artifact["sha256"]:
                    continue
                page_fields = [field for field in alignment_fields
                               if field["page_index"] == page_index]
                spans = ocr_spans[page_index]
                identity_anchor_matches = _static_anchor_matches_ocr(
                    page_fields[0], spans, pdfium_pages[page_index], ocr_language,
                    ocr_transforms[page_index],
                )
                registered = _estimate_ocr_content_translation_spans(page_fields, spans)
                if registered is None:
                    registered = _estimate_single_anchor_translation(
                        page_fields[0], pdfium_pages[page_index], ocr_language,
                    )
                has_translation = registered is not None and "content_translation" in registered
                if has_translation and _static_anchor_matches_ocr(
                    page_fields[0], spans, pdfium_pages[page_index], ocr_language, registered,
                ):
                    ocr_transforms[page_index] = registered
                    page_transforms[page_index] = _compose_page_transforms(
                        page_transforms[page_index], registered,
                    )
                    continue
                if has_translation:
                    raise ValueError(
                        "static PDF text does not align with the selected form edition "
                        f"(page {page_index} registration conflicts with its label anchor)"
                    )
                if identity_anchor_matches:
                    continue
                if registered is None or not _static_anchor_matches_ocr(
                    page_fields[0], spans, pdfium_pages[page_index], ocr_language, registered,
                ):
                    raise ValueError(
                        "static PDF text does not align with the selected form edition "
                        f"(page {page_index} anchor not found after bounded OCR registration)"
                    )
                ocr_transforms[page_index] = registered
                page_transforms[page_index] = _compose_page_transforms(
                    page_transforms[page_index], registered,
                )
            values = []
            for field in fields:
                if field["page_index"] >= len(document):
                    raise ValueError(f"static field {field['field_id']} points outside the PDF")
                page = page_refs[field["page_index"]]
                transform = page_transforms[field["page_index"]]
                ocr_field = _translate_static_field(field, ocr_transforms[field["page_index"]])
                result = _read_field_value_from_ocr(
                    ocr_field, ocr_spans[field["page_index"]],
                    pdfium_pages[field["page_index"]], language,
                )
                evidence = result["evidence"][0]
                input_bbox = _transform_rect(
                    (field["x0"], field["y0"], field["x1"], field["y1"]), transform,
                )
                evidence["input_bbox"] = list(input_bbox)
                evidence["input_coordinate_space"] = "pdfium_page_top_left_points"
                evidence["bbox"] = [field["x0"], field["y0"], field["x1"], field["y1"]]
                evidence["coordinate_space"] = field["coordinate_space"]
                if field.get("decimal_divider_x") is not None:
                    evidence["decimal_divider_x"] = field["decimal_divider_x"]
                    evidence["component_bboxes"] = [
                        [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]],
                        [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]],
                    ]
                evidence["page_transform"] = {
                    key: value for key, value in transform.items()
                    if key != "image_object_index"
                }
                values.append(result)
            for ocr_document in ocr_documents:
                ocr_document.close()
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        capabilities = {
            row["capability"]: row["status"]
            for row in db.execute(
                "SELECT capability, status FROM edition_capabilities "
                "WHERE edition_id=? AND language=?",
                (edition_id, language),
            )
        }
        static_field_count = db.execute(
            "SELECT count(DISTINCT field_id) FROM static_field_candidates WHERE sha256=?",
            (artifact["sha256"],),
        ).fetchone()[0]
        unclassified_pdf_fields = max(
            0,
            db.execute("SELECT field_count FROM artifacts WHERE sha256=?", (artifact["sha256"],)).fetchone()[0]
            - db.execute("SELECT count(DISTINCT field_name) FROM pdf_fields WHERE sha256=?",
                         (artifact["sha256"],)).fetchone()[0],
        )
        unclassified_widgets = max(
            0,
            db.execute("SELECT widget_count FROM artifacts WHERE sha256=?", (artifact["sha256"],)).fetchone()[0]
            - db.execute("SELECT count(*) FROM widgets WHERE sha256=?", (artifact["sha256"],)).fetchone()[0],
        )
        xfa_counts = db.execute(
            "SELECT count(*) AS total, coalesce(sum(CASE WHEN dataset_match_status='unmapped' "
            "THEN 1 ELSE 0 END), 0) AS unresolved FROM xfa_fields WHERE sha256=?",
            (artifact["sha256"],),
        ).fetchone()
    return {
        "contract_version": "2", "operation": "read", "status": "partial",
        "document": {"family": family, "form_id": form_id,
                     "edition_id": edition_id, "language": language, "sha256": digest,
                     "identity_method": identity_method},
        "coverage": {
            "read_capability_status": capabilities.get("read", "unsupported"),
            "fill_capability_status": capabilities.get("fill", "unsupported"),
            "accounting_status": "complete" if not (
                unclassified_pdf_fields or unclassified_widgets or xfa_counts["unresolved"]
            ) else "partial",
            "semantic_coverage_status": "partial_static",
            "semantic_field_count": static_field_count,
            "returned_field_count": len(fields),
            "unclassified_pdf_fields": unclassified_pdf_fields,
            "unclassified_widgets": unclassified_widgets,
            "unclassified_xfa_fields": xfa_counts["total"],
            "unresolved_xfa_fields": xfa_counts["unresolved"],
        },
        "fields": values, "excluded_controls": [], "issues": [],
        "tax_validation_status": "not_implemented",
    }


def _static_page_sizes(
    database_path: str | Path, artifact_sha256: str, page_indices: Sequence[int],
) -> dict[int, tuple[float, float]]:
    placeholders = ",".join("?" for _ in page_indices)
    with sqlite3.connect(database_path) as db:
        rows = db.execute(
            f"SELECT page_index, width, height FROM pages WHERE sha256=? AND page_index IN ({placeholders})",
            [artifact_sha256, *page_indices],
        ).fetchall()
    sizes = {int(index): (float(width), float(height)) for index, width, height in rows}
    if set(sizes) != set(page_indices):
        raise ValueError("catalogued page geometry is incomplete for the selected static fields")
    return sizes


def _static_page_transform(
    page: Any, source_width: float, source_height: float,
) -> dict[str, Any]:
    """Map catalog page points through the dominant embedded page image."""
    page_width, page_height = page.get_size()
    page_area = max(page_width * page_height, 1.0)
    images = []
    with _PDFIUM_LOCK:
        objects = list(page.get_objects())
        for object_index, image in enumerate(objects):
            if image.type != pdfium.raw.FPDF_PAGEOBJ_IMAGE:
                continue
            bounds = tuple(float(value) for value in image.get_bounds())
            x0, y0, x1, y1 = bounds
            rect = (x0, page_height - y1, x1, page_height - y0)
            area_ratio = max(0.0, x1 - x0) * max(0.0, y1 - y0) / page_area
            if area_ratio < 0.65:
                continue
            image_matrix = image.get_matrix()
            a, b, c, d, e, f = (
                float(image_matrix.a), float(image_matrix.b), float(image_matrix.c),
                float(image_matrix.d), float(image_matrix.e), float(image_matrix.f),
            )
            scale_x = (a * a + b * b) ** 0.5 / source_width
            scale_y = (c * c + d * d) ** 0.5 / source_height
            if scale_x <= 0 or scale_y <= 0:
                continue
            # PDFium reports its image matrix in bottom-left coordinates. Convert
            # to the catalog's top-left point space while retaining rotation.
            matrix = [a / source_width, -c / source_height, c + e,
                      -b / source_width, d / source_height,
                      page_height - d - f]
            images.append((area_ratio, rect, scale_x, scale_y, matrix, object_index))
    if not images:
        return _identity_page_transform()
    largest_area = max(item[0] for item in images)
    largest = [item for item in images if item[0] >= largest_area * 0.98]
    unique_rects = {tuple(round(value, 3) for value in item[1]) for item in largest}
    if len(unique_rects) != 1:
        raise ValueError("static page has ambiguous full-page raster placement")
    _, rect, scale_x, scale_y, matrix, object_index = largest[0]
    return {"scale_x": scale_x, "scale_y": scale_y,
            "offset_x": matrix[2], "offset_y": matrix[5],
            "matrix": matrix, "image_object_index": object_index,
            "method": "embedded_page_image_transform"}


def _identity_page_transform() -> dict[str, Any]:
    return {"scale_x": 1.0, "scale_y": 1.0, "offset_x": 0.0, "offset_y": 0.0,
            "matrix": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
            "image_object_index": None, "method": "identity_page_coordinates"}


def _canonical_ocr_page(
    document: Any, source_page: Any,
    source_width: float, source_height: float, transform: Mapping[str, Any],
) -> tuple[Any, Any]:
    """Build a catalog-sized OCR page from a raw PDFium image or page render."""
    from PIL import Image

    image_index = transform.get("image_object_index")
    with _PDFIUM_LOCK:
        if image_index is not None:
            image_object = list(source_page.get_objects())[int(image_index)]
            image = image_object.get_bitmap(render=False).to_pil()
        else:
            image = source_page.render(scale=300 / 72).to_pil()
        image = image.convert("RGB") if image.mode != "RGB" else image.copy()
    image_stream = BytesIO()
    image.save(image_stream, format="PNG")
    image_stream.seek(0)
    output = BytesIO()
    output_canvas = canvas.Canvas(output, pagesize=(source_width, source_height))
    output_canvas.drawImage(ImageReader(image_stream), 0, 0,
                            width=source_width, height=source_height)
    output_canvas.showPage()
    output_canvas.save()
    ocr_document = pdfium.PdfDocument(output.getvalue())
    return ocr_document[0], ocr_document


def _transform_rect(rect: Sequence[float], transform: Mapping[str, Any]) -> tuple[float, float, float, float]:
    a, c, e, b, d, f = transform.get(
        "matrix", [transform["scale_x"], 0, transform["offset_x"],
                   0, transform["scale_y"], transform["offset_y"]],
    )
    x0, y0, x1, y1 = (float(value) for value in rect)
    points = [
        (a * x + c * y + e, b * x + d * y + f)
        for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))
    ]
    return (min(x for x, _ in points), min(y for _, y in points),
            max(x for x, _ in points), max(y for _, y in points))


def _ocr_spans_text(spans: Sequence[Mapping[str, Any]], bbox: Sequence[float]) -> str:
    x0, y0, x1, y1 = (float(value) for value in bbox)
    selected = []
    for span in spans:
        rect = span.get("bbox")
        if not isinstance(rect, (list, tuple)) or len(rect) != 4:
            continue
        sx0, sy0, sx1, sy1 = (float(value) for value in rect)
        if sx0 < x1 and sx1 > x0 and sy0 < y1 and sy1 > y0:
            selected.append((sy0, sx0, str(span.get("text", ""))))
    return " ".join(text for _, _, text in sorted(selected) if text).strip()


def _tesseract_region_text_pdfium(
    page: Any, bbox: Sequence[float], language: str, *, dpi: int = 600, psm: int = 7,
    padding: float = 0.0,
) -> str:
    """OCR a positioned value crop using PDFium rendering and Tesseract."""
    return " ".join(span["text"] for span in _tesseract_region_spans_pdfium(
        page, bbox, language, dpi=dpi, psm=psm, padding=padding,
    ))


def _tesseract_region_spans_pdfium(
    page: Any, bbox: Sequence[float], language: str, *, dpi: int = 600, psm: int = 7,
    padding: float = 0.0,
) -> list[dict[str, Any]]:
    """Return positioned Tesseract words from a bounded PDFium-rendered crop."""
    from io import BytesIO

    x0, y0, x1, y1 = (float(value) for value in bbox)
    page_width, page_height = page.get_size()
    x0, y0 = max(0.0, x0 - padding), max(0.0, y0 - padding)
    x1, y1 = min(float(page_width), x1 + padding), min(float(page_height), y1 + padding)
    if x1 <= x0 or y1 <= y0:
        return []
    scale = dpi / 72.0
    with _PDFIUM_LOCK:
        image = page.render(scale=scale).to_pil()
    crop = image.crop((round(x0 * scale), round(y0 * scale),
                       round(x1 * scale), round(y1 * scale)))
    encoded = BytesIO()
    crop.save(encoded, format="PNG")
    tess_language = {"en": "eng", "fr": "fra"}.get(language, language)
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", tess_language,
         "--psm", str(psm), "hocr"],
        input=encoded.getvalue(), capture_output=True, timeout=120, check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip() or "Tesseract failed")
    factor = 72 / dpi

    class WordParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.current: tuple[float, float, float, float] | None = None
            self.parts: list[str] = []
            self.words: list[tuple[tuple[float, float, float, float], str]] = []

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            attributes = dict(attrs)
            if tag == "span" and "ocrx_word" in (attributes.get("class") or "").split():
                match = re.search(r"\bbbox\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
                                  attributes.get("title") or "")
                if match:
                    self.current = tuple(float(value) for value in match.groups())
                    self.parts = []

        def handle_data(self, data: str) -> None:
            if self.current is not None:
                self.parts.append(data)

        def handle_endtag(self, tag: str) -> None:
            if tag == "span" and self.current is not None:
                text = " ".join("".join(self.parts).split())
                if text:
                    self.words.append((self.current, text))
                self.current = None
                self.parts = []

    parser = WordParser()
    parser.feed(result.stdout.decode("utf-8", "replace"))
    spans = []
    for (left, top, right, bottom), text in parser.words:
        spans.append({
            "text": text,
            "bbox": [x0 + left * factor, y0 + top * factor,
                     x0 + right * factor, y0 + bottom * factor],
            "extraction_method": "tesseract_ocr_crop",
        })
    return spans


def _static_anchor_matches_ocr(
    field: Mapping[str, Any], spans: Sequence[Mapping[str, Any]], page: Any,
    language: str, transform: Mapping[str, Any] | None = None,
) -> bool:
    label = (field["label_x0"], field["label_y0"],
             field["label_x1"], field["label_y1"])
    if transform is not None:
        label = _transform_rect(label, transform)
    anchor = _field_anchor_text(field)
    if anchor in _ocr_spans_text(spans, label):
        return True
    # Small printed box numbers can disappear in full-page recognition. Use a
    # tightly bounded crop and a single-line OCR mode before rejecting identity.
    anchor_language = "eng" if anchor.isdigit() else language
    crop_spans = _tesseract_region_spans_pdfium(
        page, tuple(label), anchor_language, dpi=600, psm=6, padding=14.0,
    )
    return anchor in _ocr_spans_text(crop_spans, label)


def _estimate_single_anchor_translation(
    field: Mapping[str, Any], page: Any, language: str,
) -> dict[str, Any] | None:
    """Register a shifted scan from one unique, source-pinned field anchor."""
    label = (field["label_x0"], field["label_y0"], field["label_x1"], field["label_y1"])
    anchor = _field_anchor_text(field)
    anchor_language = "eng" if anchor.isdigit() else language
    spans = _tesseract_region_spans_pdfium(
        page, label, anchor_language, dpi=600, psm=6, padding=14.0,
    )
    expected_x = (label[0] + label[2]) / 2
    expected_y = (label[1] + label[3]) / 2
    hits = []
    for span in spans:
        if anchor not in span["text"]:
            continue
        x0, y0, x1, y1 = span["bbox"]
        dx = (x0 + x1) / 2 - expected_x
        dy = (y0 + y1) / 2 - expected_y
        if abs(dx) <= 24 and abs(dy) <= 24:
            hits.append((dx * dx + dy * dy, dx, dy))
    if not hits:
        return None
    hits.sort()
    if len(hits) > 1 and abs(hits[0][0] - hits[1][0]) < 0.25:
        return None
    _, dx, dy = hits[0]
    if abs(dx) <= 2.5 and abs(dy) <= 2.5:
        return _identity_page_transform()
    return {"scale_x": 1.0, "scale_y": 1.0,
            "offset_x": dx, "offset_y": dy,
            "matrix": [1.0, 0.0, dx, 0.0, 1.0, dy],
            "content_translation": {"x": dx, "y": dy},
            "method": "single_source_pinned_ocr_anchor_translation"}


def _estimate_ocr_content_translation_spans(
    fields: Sequence[dict[str, Any]], spans: Sequence[Mapping[str, Any]],
) -> dict[str, Any] | None:
    """Estimate a small OCR shift from repeated numeric anchor word boxes."""
    offsets: list[tuple[float, float]] = []
    seen: set[tuple[str, tuple[float, ...]]] = set()
    for field in fields:
        identifier = field.get("printed_identifier")
        if not isinstance(identifier, str) or not identifier.isdigit() or len(identifier) < 4:
            continue
        evidence = field.get("evidence", {})
        bbox = next((evidence[key] for key in (
            "printed_identifier_bbox", "row_code_bbox", "label_bbox",
        ) if isinstance(evidence.get(key), (list, tuple)) and len(evidence[key]) == 4), None)
        if bbox is None or bbox[2] - bbox[0] > 40 or bbox[3] - bbox[1] > 16:
            continue
        expected = tuple(float(value) for value in bbox)
        key = identifier, tuple(round(value, 2) for value in expected)
        if key in seen:
            continue
        seen.add(key)
        hits = []
        for span in spans:
            text, rect = str(span.get("text", "")), span.get("bbox")
            if identifier not in text or not isinstance(rect, (list, tuple)) or len(rect) != 4:
                continue
            sx0, sy0, sx1, sy1 = (float(value) for value in rect)
            dx = (sx0 + sx1 - expected[0] - expected[2]) / 2
            dy = (sy0 + sy1 - expected[1] - expected[3]) / 2
            if abs(dx) <= 40 and abs(dy) <= 40:
                hits.append((dx * dx + dy * dy, dx, dy))
        if hits:
            _, dx, dy = min(hits)
            offsets.append((dx, dy))
    if len(offsets) < 3:
        return None
    median_x = statistics.median(value[0] for value in offsets)
    median_y = statistics.median(value[1] for value in offsets)
    if (statistics.median(abs(value[0] - median_x) for value in offsets) > 2.0
            or statistics.median(abs(value[1] - median_y) for value in offsets) > 2.0
            or abs(median_x) > 24 or abs(median_y) > 24):
        return None
    if abs(median_x) <= 2.5 and abs(median_y) <= 2.5:
        return _identity_page_transform()
    return {"scale_x": 1.0, "scale_y": 1.0,
            "offset_x": median_x, "offset_y": median_y,
            "matrix": [1.0, 0.0, median_x, 0.0, 1.0, median_y],
            "content_translation": {"x": median_x, "y": median_y},
            "method": "ocr_anchor_content_translation"}


def _read_field_value_from_ocr(
    field: dict[str, Any], spans: Sequence[Mapping[str, Any]], page: Any, language: str,
) -> dict[str, Any]:
    """Read a mapped static value through positioned PDFium/Tesseract output."""
    divider = field.get("decimal_divider_x")
    dpi = 600
    if divider is not None and field["value_type"] == "decimal":
        whole_raw = _tesseract_region_text_pdfium(
            page, (field["x0"], field["y0"], divider, field["y1"]),
            language, dpi=dpi, psm=7,
        )
        fraction_raw = _tesseract_region_text_pdfium(
            page, (divider, field["y0"], field["x1"], field["y1"]),
            language, dpi=dpi, psm=7,
        )
        raw_value = f"{whole_raw}.{fraction_raw}" if whole_raw or fraction_raw else ""
        normalized = (f"{_normalize_ocr_numeric_part(whole_raw)}."
                      f"{_normalize_ocr_numeric_part(fraction_raw)}")
    else:
        psm = 6 if field["value_type"] == "text" else 7
        raw_value = _tesseract_region_text_pdfium(
            page, (field["x0"], field["y0"], field["x1"], field["y1"]),
            language, dpi=dpi, psm=psm,
        )
        normalized = (raw_value if field["value_type"] == "text"
                      else _normalize_ocr_numeric_part(raw_value))
    if not raw_value:
        value, value_status = None, "blank"
    else:
        try:
            if field["value_type"] == "percentage" and "." not in normalized:
                raise InvalidOperation
            if field["value_type"] == "text":
                value, value_status = raw_value, "present"
            else:
                amount = Decimal(normalized)
                if (not amount.is_finite()
                        or (field["value_type"] == "integer"
                            and amount != amount.to_integral_value())):
                    raise InvalidOperation
                value, value_status = format(amount, "f"), "present"
        except InvalidOperation:
            value, value_status = None, "unreadable"
    return {
        "field_id": field["field_id"], "identifier_kind": field["identifier_kind"],
        "printed_identifier": field["printed_identifier"], "occurrence": field["occurrence"],
        "value_type": field["value_type"], "value": value, "raw_value": raw_value or None,
        "value_status": value_status, "description": field["description"],
        "method": "static_pdf_ocr", "evidence": [{
            "page_index": field["page_index"],
            "bbox": [field["x0"], field["y0"], field["x1"], field["y1"]],
            "coordinate_space": field["coordinate_space"],
            "extraction_method": "pdfium_tesseract_crop",
            "ocr_dpi": 300, "ocr_value_dpi": dpi, "ocr_confidence": None,
        }],
    }


def _normalize_ocr_numeric_part(raw_value: str) -> str:
    normalized = (raw_value.replace(",", "").replace("$", "").replace("|", "")
                  .replace("[", "").replace("]", "").replace("{", "")
                  .replace("}", "").replace(" ", ""))
    if normalized.startswith("(") and normalized.endswith(")"):
        return f"-{normalized[1:-1]}"
    if not normalized.startswith("("):
        normalized = normalized.replace(")", "")
    if not normalized.endswith(")"):
        normalized = normalized.replace("(", "")
    return normalized


def fill_static_form(
    template_path: str | Path,
    values: Mapping[str, Any],
    output_path: str | Path,
    database_path: str | Path,
    form_id: str,
    edition_id: str,
    language: str,
) -> dict[str, Any]:
    """Overlay selected values in catalogued candidate regions and verify by readback."""
    if not isinstance(values, Mapping) or not values:
        raise ValueError("values must be a non-empty object keyed by static field ID")
    artifact, fields = _static_fields(database_path, form_id, edition_id, language, list(values))
    template = Path(template_path)
    template_sha256 = hashlib.sha256(template.read_bytes()).hexdigest()
    if template_sha256 != artifact["sha256"]:
        raise ValueError("template SHA-256 does not match the selected static form artifact")
    signature_policy, signature_evidence = ensure_unsigned_pdf(template)
    mapping_sha256 = _static_mapping_sha256(database_path, artifact["sha256"])
    normalized_values: dict[str, str] = {}
    for field in fields:
        if field["value_type"] == "text":
            value = values[field["field_id"]]
            if not isinstance(value, str) or "\n" in value or "\r" in value:
                raise ValueError("text field value must be a single-line string")
            normalized_values[field["field_id"]] = value
            continue
        if field["value_type"] not in {"decimal", "percentage", "integer"}:
            raise ValueError(f"unsupported static field value type: {field['value_type']}")
        normalized_values[field["field_id"]] = _numeric_input(
            values[field["field_id"]], field["value_type"],
        )

    output = Path(output_path)
    if output.resolve() == template.resolve():
        raise ValueError("output path must not overwrite the source template")
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{output.stem}.", suffix=".pdf", dir=output.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with pdfplumber.open(template) as source_document:
            reader = PdfReader(template, strict=True)
            if len(reader.pages) != artifact["page_count"] or len(source_document.pages) != artifact["page_count"]:
                raise ValueError("PDF page count does not match the selected static form edition")
            page_sizes: list[tuple[float, float]] = []
            for page in reader.pages:
                media, crop = page.mediabox, page.cropbox
                if (int(page.get("/Rotate", 0) or 0) % 360
                        or any(abs(float(a) - float(b)) > 0.01 for a, b in zip(media, crop))
                        or abs(float(media.left)) > 0.01 or abs(float(media.bottom)) > 0.01):
                    raise ValueError(
                        "static form overlay requires unrotated pages with origin-aligned full-page boxes"
                    )
                page_sizes.append((float(media.width), float(media.height)))
            for field in fields:
                page = source_document.pages[field["page_index"]]
                label_text = " ".join((page.crop((
                    field["label_x0"], field["label_y0"], field["label_x1"], field["label_y1"],
                )).extract_text() or "").split())
                if _field_anchor_text(field) not in label_text:
                    evidence_methods = field.get("evidence", {}).get("anchor_evidence_methods", [])
                    if "tesseract_ocr" not in evidence_methods:
                        raise ValueError(f"static field label evidence does not match {field['field_id']}")
                if not 0 <= int(field["page_index"]) < len(page_sizes):
                    raise ValueError(f"static field {field['field_id']} points outside the PDF")
                page_width, page_height = page_sizes[int(field["page_index"])]
                if (field["x0"] < 0 or field["y0"] < 0
                        or field["x1"] > page_width or field["y1"] > page_height):
                    raise ValueError(f"static field geometry is outside the PDF for {field['field_id']}")
            overlay_stream = BytesIO()
            overlay = canvas.Canvas(overlay_stream, pageCompression=1)
            values_by_page: dict[int, list[dict[str, Any]]] = {}
            for field in fields:
                values_by_page.setdefault(int(field["page_index"]), []).append(field)
            for page_index, (page_width, page_height) in enumerate(page_sizes):
                overlay.setPageSize((page_width, page_height))
                for field in values_by_page.get(page_index, []):
                    rect_x0, rect_y0 = float(field["x0"]) + 1, float(field["y0"]) + 1
                    rect_x1 = float(field.get("decimal_divider_x") or field["x1"]) - 1
                    rect_y1 = float(field["y1"]) - 1
                    rect_width, rect_height = rect_x1 - rect_x0, rect_y1 - rect_y0
                    if rect_width <= 0 or rect_height <= 0:
                        raise ValueError(f"static field region is too small for {field['field_id']}")
                    amount = normalized_values[field["field_id"]]
                    if not amount:
                        continue
                    if field["value_type"] == "text":
                        fontsize = min(8.0, rect_height * 0.75)
                        lines: list[str] = []
                        while fontsize >= 4.0:
                            lines = simpleSplit(amount, "Helvetica", fontsize, rect_width)
                            if len(lines) * fontsize * 1.2 <= rect_height:
                                break
                            fontsize -= 0.5
                        if fontsize < 4.0 or not lines:
                            raise ValueError(f"text does not fit static field region {field['field_id']}")
                        leading = fontsize * 1.2
                        block_height = len(lines) * leading
                        first_baseline = page_height - (
                            float(field["y0"]) + 1 + (rect_height - block_height) / 2 + fontsize * 0.85
                        )
                        overlay.setFont("Helvetica", fontsize)
                        overlay.setFillColorRGB(0, 0, 0)
                        for line_index, line in enumerate(lines):
                            overlay.drawString(rect_x0, first_baseline - line_index * leading, line)
                        continue

                    entries = [(rect_x0, rect_y0, rect_x1, rect_y1, amount)]
                    if field.get("decimal_divider_x") is not None and field["value_type"] == "decimal":
                        whole, fraction = amount.split(".", 1)
                        divider = float(field["decimal_divider_x"])
                        entries = [
                            (rect_x0, rect_y0, divider - 1, rect_y1, whole),
                            (divider + 1, rect_y0, float(field["x1"]) - 1, rect_y1, fraction),
                        ]
                    for entry_x0, entry_y0, entry_x1, entry_y1, entry_text in entries:
                        entry_width, entry_height = entry_x1 - entry_x0, entry_y1 - entry_y0
                        if entry_width <= 0 or entry_height <= 0:
                            raise ValueError(f"static field region is too small for {field['field_id']}")
                        if field["value_type"] == "integer":
                            fontsize, minimum = min(7.0, entry_height * 0.72), 3.0
                        else:
                            fontsize, minimum = min(9.0, entry_height * 0.75), 5.0
                        while fontsize >= minimum and stringWidth(entry_text, "Helvetica", fontsize) > entry_width:
                            fontsize -= 0.5
                        if fontsize < minimum:
                            raise ValueError(f"value does not fit static field region {field['field_id']}")
                        baseline = page_height - (entry_y0 + entry_y1) / 2 - fontsize * 0.275
                        overlay.setFont("Helvetica", fontsize)
                        overlay.setFillColorRGB(0, 0, 0)
                        overlay.drawRightString(entry_x1, baseline, entry_text)
                overlay.showPage()
            overlay.save()
            overlay_reader = PdfReader(BytesIO(overlay_stream.getvalue()), strict=True)
            writer = PdfWriter()
            writer.clone_document_from_reader(reader)
            for page_index, overlay_page in enumerate(overlay_reader.pages):
                writer.pages[page_index].merge_page(overlay_page, over=True)
            with temporary.open("wb") as output_stream:
                writer.write(output_stream)

        # Reopen the finished PDF with an independent text engine. Validate
        # each value in its exact mapped region before installing the output.
        with pdfplumber.open(temporary) as filled_document:
            observed: dict[str, str | None] = {}
            readback_fields: list[dict[str, Any]] = []
            for field in fields:
                page = filled_document.pages[int(field["page_index"])]
                bbox = (field["x0"], field["y0"], field["x1"], field["y1"])
                if field.get("decimal_divider_x") is not None and field["value_type"] == "decimal":
                    divider = float(field["decimal_divider_x"])
                    whole = " ".join((page.crop((bbox[0], bbox[1], divider, bbox[3])).extract_text() or "").split())
                    fraction = " ".join((page.crop((divider, bbox[1], bbox[2], bbox[3])).extract_text() or "").split())
                    raw_value = f"{whole}.{fraction}" if whole or fraction else ""
                else:
                    raw_value = " ".join((page.crop(bbox).extract_text() or "").split())
                if not raw_value:
                    value = "" if field["value_type"] == "text" else None
                    value_status = "blank"
                elif field["value_type"] == "text":
                    value, value_status = raw_value, "present"
                else:
                    normalized = raw_value.replace(",", "").replace("$", "").replace(" ", "")
                    try:
                        number = Decimal(normalized)
                        if (not number.is_finite()
                                or (field["value_type"] == "integer" and number != number.to_integral_value())):
                            raise InvalidOperation
                        value, value_status = format(number, "f"), "present"
                    except InvalidOperation:
                        value, value_status = None, "unreadable"
                observed[field["field_id"]] = value
                geometry_evidence = {
                    "page_index": field["page_index"],
                    "bbox": [field["x0"], field["y0"], field["x1"], field["y1"]],
                    "coordinate_space": field["coordinate_space"],
                }
                if field.get("decimal_divider_x") is not None:
                    geometry_evidence["decimal_divider_x"] = field["decimal_divider_x"]
                    geometry_evidence["component_bboxes"] = [
                        [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]],
                        [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]],
                    ]
                readback_fields.append({
                    "field_id": field["field_id"],
                    "identifier_kind": field["identifier_kind"],
                    "printed_identifier": field["printed_identifier"],
                    "occurrence": field["occurrence"], "value_type": field["value_type"],
                    "value": value, "raw_value": raw_value or None,
                    "value_status": value_status, "description": field["description"],
                    "method": "static_pdf_text", "evidence": [geometry_evidence],
                })
        if observed != normalized_values:
            mismatched_field_ids = [
                field_id for field_id in normalized_values.keys() | observed.keys()
                if normalized_values.get(field_id) != observed.get(field_id)
            ]
            raise ValueError(
                "static PDF overlay failed exact value readback for field IDs: "
                + ", ".join(mismatched_field_ids)
            )
        os.replace(temporary, output)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    output_sha256 = hashlib.sha256(output.read_bytes()).hexdigest()
    return {
        "contract_version": "1", "operation": "fill", "status": "partial",
        "document": {"family": artifact["family"], "form_id": form_id,
                     "edition_id": edition_id, "language": language,
                     "template_sha256": artifact["sha256"], "mapping_sha256": mapping_sha256,
                     "output_sha256": output_sha256, "signature_policy": signature_policy,
                     "signature_evidence": signature_evidence,
                     "output_path": str(output)},
        "fields": readback_fields, "issues": [],
        "tax_validation_status": "not_implemented",
    }
