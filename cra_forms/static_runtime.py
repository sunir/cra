"""Read and overlay explicitly mapped fields on static, standard-print CRA PDFs."""

from __future__ import annotations

import hashlib
import json
import os
import re
import statistics
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sqlite3
import tempfile
from typing import Any, Mapping, Sequence

import pymupdf
from .pdf_safety import ensure_unsigned_pdf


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
) -> tuple[str, str, str, str]:
    """Resolve a mapped static PDF using its catalogued text fingerprint, without an LLM."""
    source = Path(pdf_path)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with pymupdf.open(source) as document:
        page_count = len(document)
        input_text = [_fingerprint_text(page.get_text()) for page in document]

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


def _read_field_value(page: pymupdf.Page, field: dict[str, Any]) -> dict[str, Any]:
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
    label_rect = pymupdf.Rect(field["label_x0"], field["label_y0"], field["label_x1"], field["label_y1"])
    label_text = " ".join(page.get_textbox(label_rect).split())
    anchor_text = _field_anchor_text(field)
    if anchor_text not in label_text:
        return {
            "field_id": field["field_id"], "identifier_kind": field["identifier_kind"],
            "printed_identifier": field["printed_identifier"], "value_type": field["value_type"],
            "value": None, "raw_value": None, "value_status": "unresolved",
            "description": field["description"],
            "evidence": [geometry_evidence],
        }
    rect = pymupdf.Rect(field["x0"], field["y0"], field["x1"], field["y1"])
    divider = field.get("decimal_divider_x")
    if divider is not None and field["value_type"] == "decimal":
        whole_rect = pymupdf.Rect(rect.x0, rect.y0, divider, rect.y1)
        fraction_rect = pymupdf.Rect(divider, rect.y0, rect.x1, rect.y1)
        whole = " ".join(page.get_textbox(whole_rect).split()).replace(",", "")
        fraction = " ".join(page.get_textbox(fraction_rect).split()).replace(",", "")
        raw_value = f"{whole}.{fraction}" if whole or fraction else ""
    else:
        raw_value = " ".join(page.get_textbox(rect).split())
    if not raw_value:
        value, value_status = None, "blank"
    elif field["value_type"] in {"decimal", "percentage", "integer"}:
        normalized = raw_value.replace(",", "").replace("$", "").replace(" ", "")
        try:
            amount = Decimal(normalized)
            if not amount.is_finite():
                raise InvalidOperation
            if field["value_type"] == "integer" and amount != amount.to_integral_value():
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
        "method": "static_pdf_text",
        "evidence": [geometry_evidence],
    }


def _verify_static_text_alignment(
    document: pymupdf.Document,
    fields: Sequence[dict[str, Any]],
    textpages: Mapping[int, pymupdf.TextPage] | None = None,
    page_refs: Mapping[int, pymupdf.Page] | None = None,
    page_transforms: Mapping[int, Mapping[str, Any]] | None = None,
) -> None:
    """Require one catalogued printed-label anchor on every mapped page."""
    anchors: dict[int, dict[str, Any]] = {}
    for field in fields:
        anchors.setdefault(field["page_index"], field)
    matched_pages = 0
    for page_index, field in anchors.items():
        page = page_refs[page_index] if page_refs is not None else document[page_index]
        if _page_has_static_anchor(
            page, field, textpages[page_index] if textpages is not None else None,
            page_transforms[page_index] if page_transforms is not None else None,
        ):
            matched_pages += 1
    if not anchors or matched_pages != len(anchors):
        raise ValueError(
            "static PDF text does not align with the selected form edition "
            f"({matched_pages}/{len(anchors)} mapped-page anchors matched)"
        )


def _page_has_static_anchor(
    page: pymupdf.Page, field: Mapping[str, Any],
    textpage: pymupdf.TextPage | None,
    transform: Mapping[str, Any] | None,
) -> bool:
    label = pymupdf.Rect(
        field["label_x0"], field["label_y0"],
        field["label_x1"], field["label_y1"],
    )
    if transform is not None:
        label = _transform_rect(label, transform)
    label_text = " ".join(
        page.get_textbox(label, textpage=textpage).split()
        if textpage is not None else page.get_textbox(label).split()
    )
    return _field_anchor_text(field) in label_text


def _estimate_ocr_content_translation(
    page: pymupdf.Page, fields: Sequence[dict[str, Any]], textpage: pymupdf.TextPage,
) -> dict[str, Any] | None:
    """Estimate a small within-image shift from repeated, tightly located numeric anchors."""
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
        if bbox is None:
            continue
        expected = pymupdf.Rect(*bbox)
        if expected.width > 40 or expected.height > 16:
            continue
        key = identifier, tuple(round(float(value), 2) for value in expected)
        if key in seen:
            continue
        seen.add(key)
        hits = page.search_for(identifier, textpage=textpage)
        nearby = [hit for hit in hits
                  if abs((hit.x0 + hit.x1 - expected.x0 - expected.x1) / 2) <= 40
                  and abs((hit.y0 + hit.y1 - expected.y0 - expected.y1) / 2) <= 40]
        if not nearby:
            continue
        hit = min(nearby, key=lambda rect: (
            (rect.x0 + rect.x1 - expected.x0 - expected.x1) ** 2
            + (rect.y0 + rect.y1 - expected.y0 - expected.y1) ** 2
        ))
        offsets.append((
            (hit.x0 + hit.x1 - expected.x0 - expected.x1) / 2,
            (hit.y0 + hit.y1 - expected.y0 - expected.y1) / 2,
        ))
    if len(offsets) < 3:
        return None
    median_x = statistics.median(value[0] for value in offsets)
    median_y = statistics.median(value[1] for value in offsets)
    if statistics.median(abs(value[0] - median_x) for value in offsets) > 2.0 \
            or statistics.median(abs(value[1] - median_y) for value in offsets) > 2.0:
        return None
    if abs(median_x) > 24 or abs(median_y) > 24:
        return None
    if abs(median_x) <= 2.5 and abs(median_y) <= 2.5:
        return _identity_page_transform()
    return {"scale_x": 1.0, "scale_y": 1.0,
            "offset_x": median_x, "offset_y": median_y,
            "matrix": [1.0, 0.0, median_x, 0.0, 1.0, median_y],
            "content_translation": {"x": median_x, "y": median_y},
            "method": "ocr_anchor_content_translation"}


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
) -> dict[str, Any]:
    """Read mapped values from a standard-print PDF, optionally OCRing mapped pages."""
    inferred_identity = any(value is None for value in (form_id, edition_id, language))
    if inferred_identity or artifact_sha256 is not None:
        family, form_id, edition_id, language = resolve_static_identity(
            pdf_path, database_path, form_id, edition_id, language, artifact_sha256,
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
    with pymupdf.open(source) as document:
        if len(document) != artifact["page_count"]:
            raise ValueError("PDF page count does not match the selected static form edition")
        _, alignment_fields = _static_fields(database_path, form_id, edition_id, language)
        selected_pages = {field["page_index"] for field in fields}
        page_refs = {page_index: document[page_index] for page_index in selected_pages}
        alignment_fields = [field for field in alignment_fields if field["page_index"] in selected_pages]
        textpages: dict[int, pymupdf.TextPage] = {}
        page_transforms: dict[int, dict[str, Any]] = {}
        ocr_transforms: dict[int, dict[str, Any]] = {}
        ocr_documents: list[pymupdf.Document] = []
        if ocr:
            ocr_language = "eng" if language == "en" else "fra"
            tessdata = os.environ.get("TESSDATA_PREFIX")
            if tessdata and (Path(tessdata) / "tessdata").is_dir():
                tessdata = str(Path(tessdata) / "tessdata")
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
                    textpages[page_index] = ocr_page.get_textpage_ocr(
                        language=ocr_language, dpi=300, full=True, tessdata=tessdata,
                    )
                except Exception as exc:
                    raise ValueError(f"OCR could not process mapped page {page_index}: {exc}") from exc
        if ocr:
            for page_index in selected_pages:
                ocr_transforms[page_index] = _identity_page_transform()
                if digest == artifact["sha256"]:
                    continue
                page_fields = [field for field in alignment_fields
                               if field["page_index"] == page_index]
                page = page_refs[page_index]
                textpage = textpages[page_index]
                identity_anchor_matches = _page_has_static_anchor(
                    page, page_fields[0], textpage, ocr_transforms[page_index],
                )
                registered = _estimate_ocr_content_translation(page, page_fields, textpage)
                has_translation = registered is not None and "content_translation" in registered
                if has_translation and _page_has_static_anchor(page, page_fields[0], textpage, registered):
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
                if registered is None or not _page_has_static_anchor(
                    page, page_fields[0], textpage, registered,
                ):
                    raise ValueError(
                        "static PDF text does not align with the selected form edition "
                        f"(page {page_index} anchor not found after bounded OCR registration)"
                    )
                ocr_transforms[page_index] = registered
                page_transforms[page_index] = _compose_page_transforms(
                    page_transforms[page_index], registered,
                )
        if digest != artifact["sha256"] and not ocr:
            _verify_static_text_alignment(
                document, alignment_fields,
            )
        values = []
        for field in fields:
            if field["page_index"] >= len(document):
                raise ValueError(f"static field {field['field_id']} points outside the PDF")
            page = page_refs[field["page_index"]] if ocr else document[field["page_index"]]
            if ocr:
                transform = page_transforms[field["page_index"]]
                ocr_field = _translate_static_field(field, ocr_transforms[field["page_index"]])
                result = _read_field_value_from_textpage(
                    page, ocr_field, textpages[field["page_index"]], language,
                )
                evidence = result["evidence"][0]
                input_bbox = _transform_rect(
                    pymupdf.Rect(field["x0"], field["y0"], field["x1"], field["y1"]), transform,
                )
                evidence["input_bbox"] = list(input_bbox)
                evidence["input_coordinate_space"] = "pymupdf_page_top_left_points"
                evidence["bbox"] = [field["x0"], field["y0"], field["x1"], field["y1"]]
                evidence["coordinate_space"] = field["coordinate_space"]
                if field.get("decimal_divider_x") is not None:
                    evidence["decimal_divider_x"] = field["decimal_divider_x"]
                    evidence["component_bboxes"] = [
                        [field["x0"], field["y0"], field["decimal_divider_x"], field["y1"]],
                        [field["decimal_divider_x"], field["y0"], field["x1"], field["y1"]],
                    ]
                evidence["page_transform"] = transform
                values.append(result)
            else:
                values.append(_read_field_value(page, field))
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
    page: pymupdf.Page, source_width: float, source_height: float,
) -> dict[str, Any]:
    """Map catalog page points through the dominant embedded page image."""
    page_area = max(page.rect.width * page.rect.height, 1.0)
    images = []
    for image in page.get_image_info(xrefs=True):
        rect = pymupdf.Rect(image["bbox"])
        area_ratio = rect.width * rect.height / page_area
        if area_ratio < 0.65:
            continue
        image_matrix = tuple(float(value) for value in image["transform"])
        scale_x = (image_matrix[0] ** 2 + image_matrix[1] ** 2) ** 0.5 / source_width
        scale_y = (image_matrix[2] ** 2 + image_matrix[3] ** 2) ** 0.5 / source_height
        if scale_x <= 0 or scale_y <= 0:
            continue
        images.append((area_ratio, rect, scale_x, scale_y, image_matrix, int(image["xref"])))
    if not images:
        return _identity_page_transform()
    largest_area = max(item[0] for item in images)
    largest = [item for item in images if item[0] >= largest_area * 0.98]
    unique_rects = {tuple(round(value, 3) for value in item[1]) for item in largest}
    if len(unique_rects) != 1:
        raise ValueError(f"static page {page.number} has ambiguous full-page raster placement")
    _, rect, scale_x, scale_y, image_matrix, xref = largest[0]
    a, b, c, d, e, f = image_matrix
    matrix = [a / source_width, c / source_height, e,
              b / source_width, d / source_height, f]
    return {"scale_x": scale_x, "scale_y": scale_y,
            "offset_x": rect.x0, "offset_y": rect.y0,
            "matrix": matrix, "image_xref": xref,
            "method": "embedded_page_image_transform"}


def _identity_page_transform() -> dict[str, Any]:
    return {"scale_x": 1.0, "scale_y": 1.0, "offset_x": 0.0, "offset_y": 0.0,
            "matrix": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
            "image_xref": None, "method": "identity_page_coordinates"}


def _canonical_ocr_page(
    document: pymupdf.Document, source_page: pymupdf.Page,
    source_width: float, source_height: float, transform: Mapping[str, Any],
) -> tuple[pymupdf.Page, pymupdf.Document]:
    """Build an OCR page from unrotated raster pixels in catalog coordinates."""
    ocr_document = pymupdf.open()
    page = ocr_document.new_page(width=source_width, height=source_height)
    xref = transform.get("image_xref")
    if xref:
        image_bytes = document.extract_image(int(xref))["image"]
        page.insert_image(page.rect, stream=image_bytes, keep_proportion=False)
    else:
        pixmap = source_page.get_pixmap(dpi=300, alpha=False)
        page.insert_image(page.rect, pixmap=pixmap, keep_proportion=False)
    return page, ocr_document


def _transform_rect(rect: pymupdf.Rect, transform: Mapping[str, Any]) -> pymupdf.Rect:
    a, c, e, b, d, f = transform.get(
        "matrix", [transform["scale_x"], 0, transform["offset_x"],
                   0, transform["scale_y"], transform["offset_y"]],
    )
    points = [
        (a * x + c * y + e, b * x + d * y + f)
        for x, y in ((rect.x0, rect.y0), (rect.x0, rect.y1),
                     (rect.x1, rect.y0), (rect.x1, rect.y1))
    ]
    return pymupdf.Rect(min(x for x, _ in points), min(y for _, y in points),
                        max(x for x, _ in points), max(y for _, y in points))


def _read_field_value_from_textpage(
    page: pymupdf.Page, field: dict[str, Any], textpage: pymupdf.TextPage, language: str,
) -> dict[str, Any]:
    """OCR a mapped value crop after the whole page passes the edition anchor."""
    rect = pymupdf.Rect(field["x0"], field["y0"], field["x1"], field["y1"])
    divider = field.get("decimal_divider_x")
    if divider is not None and field["value_type"] == "decimal":
        whole_raw = " ".join(page.get_textbox(
            pymupdf.Rect(rect.x0, rect.y0, divider, rect.y1), textpage=textpage,
        ).split())
        fraction_raw = " ".join(page.get_textbox(
            pymupdf.Rect(divider, rect.y0, rect.x1, rect.y1), textpage=textpage,
        ).split())
        raw_value = f"{whole_raw}.{fraction_raw}" if whole_raw or fraction_raw else ""
        normalized = f"{_normalize_ocr_numeric_part(whole_raw)}.{_normalize_ocr_numeric_part(fraction_raw)}"
    else:
        raw_value = _ocr_region_text(page, rect, language)
        normalized = (raw_value if field["value_type"] == "text"
                      else _normalize_ocr_numeric_part(raw_value))
    if not raw_value:
        value, value_status = None, "blank"
    else:
        try:
            # Tesseract can omit a small decimal point: "12.50" has appeared
            # as "1250" on the T2203 scan. Preserve that raw string as
            # unreadable instead of silently changing the percentage by 100x.
            if field["value_type"] == "percentage" and "." not in normalized:
                raise InvalidOperation
            if field["value_type"] == "text":
                value, value_status = raw_value, "present"
            else:
                amount = Decimal(normalized)
                if not amount.is_finite() or (field["value_type"] == "integer" and amount != amount.to_integral_value()):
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
            "extraction_method": (
                "pymupdf-get-textpage-ocr"
                if divider is not None and field["value_type"] == "decimal"
                else "pymupdf-pixmap-pdfocr"
            ),
            "ocr_dpi": 300,
            "ocr_value_dpi": 300 if divider is not None and field["value_type"] == "decimal" else 600,
            "ocr_confidence": None,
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


def _ocr_region_text(page: pymupdf.Page, rect: pymupdf.Rect, language: str) -> str:
    """OCR a clipped value region at higher resolution than the page identity pass."""
    clip = pymupdf.Rect(
        max(page.rect.x0, rect.x0 - 1), max(page.rect.y0, rect.y0 - 1),
        min(page.rect.x1, rect.x1 + 1), min(page.rect.y1, rect.y1 + 1),
    )
    pixmap = page.get_pixmap(dpi=600, clip=clip, alpha=False)
    tessdata = os.environ.get("TESSDATA_PREFIX")
    if tessdata and (Path(tessdata) / "tessdata").is_dir():
        tessdata = str(Path(tessdata) / "tessdata")
    try:
        ocr_pdf = pixmap.pdfocr_tobytes(
            language="eng" if language == "en" else "fra", tessdata=tessdata,
        )
        with pymupdf.open(stream=ocr_pdf, filetype="pdf") as ocr_document:
            return " ".join(ocr_document[0].get_text().split())
    except Exception as exc:
        raise ValueError(f"OCR could not read mapped value region on page {page.number}: {exc}") from exc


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
        with pymupdf.open(template) as document:
            if len(document) != artifact["page_count"]:
                raise ValueError("PDF page count does not match the selected static form edition")
            for field in fields:
                page = document[field["page_index"]]
                label_text = " ".join(page.get_textbox(pymupdf.Rect(
                    field["label_x0"], field["label_y0"], field["label_x1"], field["label_y1"],
                )).split())
                if _field_anchor_text(field) not in label_text:
                    raise ValueError(f"static field label evidence does not match {field['field_id']}")
                rect = pymupdf.Rect(
                    field["x0"] + 1, field["y0"] + 1,
                    (field.get("decimal_divider_x") or field["x1"]) - 1, field["y1"] - 1,
                )
                amount = normalized_values[field["field_id"]]
                if field["value_type"] == "text":
                    if not amount:
                        continue
                    fontsize = min(8.0, rect.height * .75)
                    remaining = -1
                    while fontsize >= 4.0 and remaining < 0:
                        remaining = page.insert_textbox(
                            rect, amount, fontname="helv", fontsize=fontsize,
                            color=(0, 0, 0), align=pymupdf.TEXT_ALIGN_LEFT, overlay=True,
                        )
                        if remaining < 0:
                            fontsize -= .5
                    if remaining < 0:
                        raise ValueError(f"text does not fit static field region {field['field_id']}")
                    continue
                entries = [(rect, amount)]
                if field.get("decimal_divider_x") is not None and field["value_type"] == "decimal":
                    whole, fraction = amount.split(".", 1)
                    fraction_rect = pymupdf.Rect(
                        field["decimal_divider_x"] + 1, field["y0"] + 1,
                        field["x1"] - 1, field["y1"] - 1,
                    )
                    entries = [(rect, whole), (fraction_rect, fraction)]
                for entry_rect, entry_text in entries:
                    if field["value_type"] == "integer":
                        fontsize = min(7.0, entry_rect.height * 0.72)
                        font = pymupdf.Font("helv")
                        if font.text_length(entry_text, fontsize=fontsize) > entry_rect.width:
                            raise ValueError(f"value does not fit static field region {field['field_id']}")
                        page.insert_text(
                            (entry_rect.x1 - font.text_length(entry_text, fontsize=fontsize),
                             entry_rect.y1 - 1), entry_text,
                            fontname="helv", fontsize=fontsize, color=(0, 0, 0),
                            overlay=True,
                        )
                        continue
                    # Printed tables can have cells only a few points taller than the
                    # text itself. Fit the value to the evidenced cell and reduce the
                    # font further if the exact text width still exceeds that cell.
                    remaining = -1
                    fontsize = min(9.0, entry_rect.height * 0.75)
                    while fontsize >= 5.0 and remaining < 0:
                        remaining = page.insert_textbox(
                            entry_rect, entry_text, fontname="helv", fontsize=fontsize,
                            color=(0, 0, 0), align=pymupdf.TEXT_ALIGN_RIGHT, overlay=True,
                        )
                        if remaining < 0:
                            fontsize -= 0.5
                    if remaining < 0:
                        raise ValueError(f"value does not fit static field region {field['field_id']}")
            document.save(temporary, garbage=3, deflate=True)
        readback = read_static_form(
            temporary, database_path, form_id, edition_id, language, list(values),
        )
        observed = {field["field_id"]: field["value"] for field in readback["fields"]}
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
        "fields": readback["fields"], "issues": [],
        "tax_validation_status": "not_implemented",
    }
