"""Deterministic, review-only semantic mapping proposals for catalogued XFA PDFs."""

from __future__ import annotations

import re
import json
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any


def _canonical_xfa_path(name: str) -> str:
    return ".".join(part.split("[")[0] for part in name.split("."))


def _slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    words = re.findall(r"[a-z0-9]+", value.casefold())
    return "_".join(words[:8]).strip("_") or "unlabeled_field"


def _candidate_value_type(field: sqlite3.Row) -> tuple[str | None, str]:
    input_type = field["input_type"]
    label = (field["accessible_label"] or "").casefold()
    picture = (field["format_picture"] or "").casefold()
    if re.search(
        r"\b(?:business number|num[eé]ro d'entreprise|num[eé]ro de compte|"
        r"social insurance number|num[eé]ro d['’]assurance sociale|sin|nas|"
        r"tax shelter identification number|num[eé]ro d'inscription de l'abri fiscal)\b",
        label,
    ):
        return "identifier", "localized_label_identifier_cue"
    if input_type == "enum":
        return "enum", "xfa_input_type"
    if input_type == "boolean":
        return "boolean", "xfa_input_type"
    if input_type == "percentage":
        return "percentage", "xfa_input_type"
    if input_type == "decimal":
        if re.search(r"\bpercent(?:age)?\b|\bpour cent\b|\bpourcentage\b", label):
            return "percentage", "localized_label_percent_cue"
        if re.search(r"\bquote[- ]part de la soci[eé]t[eé] de personnes\b", label):
            return "percentage", "localized_label_quote_part_cue"
        if re.search(r"\b(how many|number of|count|combien|nombre de)\b", label):
            return "integer", "localized_label_count_cue"
        # The common CRA money picture ends in .99. A suffix-only digit
        # heuristic mistakes those cents placeholders for integer masks.
        # Keep XFA numeric values decimal unless localized wording establishes
        # a count; the picture remains source evidence, not semantic meaning.
        return "decimal", "xfa_numeric_input"
    if input_type == "text":
        has_year = re.search(r"\b(?:year|année|annee)\b", label)
        has_four_digit_year = re.search(r"\b(?:4 digits|4 chiffres)\b", label)
        has_month_or_day = re.search(r"\b(?:month|mois|day|jour)\b", label)
        if has_year and has_four_digit_year and not has_month_or_day:
            return "year", "localized_label_four_digit_year_cue"
        if (re.search(r"\bdate\b", label) and has_year
                and re.search(r"\b(?:month|mois)\b", label)
                and re.search(r"\b(?:day|jour)\b", label)):
            return "date", "localized_label_calendar_date_components"
        if re.search(r"\b(date|year|année|annee|mois|month|jour|day)\b", label) and "text{" in picture:
            return "date", "localized_label_date_cue_and_text_picture"
        if re.search(r"\b(business number|numéro d'entreprise|numero d'entreprise|sin|nas)\b", label):
            return "identifier", "localized_label_identifier_cue"
        return "text", "xfa_text_input"
    return None, "unknown_xfa_input_type"


def _nearby_page_text_candidates(
    spans_by_page: dict[int, list[dict[str, Any]]], widgets: list[dict[str, Any]],
    page_geometry: dict[int, dict[str, Any]],
    *, limit: int = 5, max_distance: float = 48.0,
) -> list[dict[str, Any]]:
    """Return close, same-page printed text as review evidence for a widget.

    Distance is the Euclidean gap between the two rectangles in canonical PDF
    points. The result is deliberately evidence only: proximity cannot establish
    that a text span is the field's semantic label.
    """
    ranked: list[tuple[float, int, dict[str, Any]]] = []
    for widget in widgets:
        bbox = widget.get("canonical_bbox", widget["bbox"])
        if len(bbox) != 4 or any(value is None for value in bbox):
            continue
        wx0, wy0, wx1, wy1 = bbox
        for span in spans_by_page.get(widget["page_index"], []):
            span_space = span["coordinate_space"]
            widget_space = widget.get("canonical_coordinate_space", widget["coordinate_space"])
            if span_space != widget_space:
                page = page_geometry.get(widget["page_index"], {})
                display_space_pair = (
                    widget_space in {
                        "crop_relative_top_left_display_points",
                        "pymupdf_page_top_left_points",
                    }
                    and span_space in {
                        "crop_relative_top_left_display_points",
                        "pymupdf_page_top_left_points",
                    }
                )
                full_unrotated_page = (
                    page.get("rotation") == 0
                    and page.get("crop_x0") == 0
                    and page.get("crop_y0") == 0
                    and page.get("crop_x1") == page.get("width")
                    and page.get("crop_y1") == page.get("height")
                )
                if not (display_space_pair or (full_unrotated_page
                        and widget_space == "pdf_user_space_bottom_left_points"
                        and span_space == "pymupdf_page_top_left_points")):
                    continue
                if not display_space_pair:
                    wx0, widget_y0, wx1, widget_y1 = bbox
                    wy0 = page["height"] - widget_y1
                    wy1 = page["height"] - widget_y0
            sx0, sy0, sx1, sy1 = span["bbox"]
            dx = max(sx0 - wx1, wx0 - sx1, 0.0)
            dy = max(sy0 - wy1, wy0 - sy1, 0.0)
            distance = (dx * dx + dy * dy) ** 0.5
            if distance <= max_distance:
                ranked.append((distance, span["span_index"], {
                    "page_index": widget["page_index"],
                    "text": span["text"],
                    "bbox": span["bbox"],
                    "coordinate_space": span["coordinate_space"],
                    "distance_points": round(distance, 3),
                }))
    ranked.sort(key=lambda item: (item[0], item[1], item[2]["page_index"]))
    seen: set[tuple[int, str, tuple[float, float, float, float]]] = set()
    result = []
    for _, _, candidate in ranked:
        identity = (candidate["page_index"], candidate["text"], tuple(candidate["bbox"]))
        if identity in seen:
            continue
        seen.add(identity)
        result.append(candidate)
        if len(result) == limit:
            break
    return result


def _aligned_above_page_text_candidates(
    spans_by_page: dict[int, list[dict[str, Any]]], widgets: list[dict[str, Any]],
    *, limit: int = 8, max_vertical_gap: float = 90.0,
) -> list[dict[str, Any]]:
    """Return horizontally aligned text above a widget as review-only evidence.

    Stacked column headings often consist of several short PDF text spans. Keep
    those spans separate and expose their geometry; proximity never approves a
    label or semantic mapping.
    """
    candidates: list[tuple[float, float, int, dict[str, Any]]] = []
    display_spaces = {
        "crop_relative_top_left_display_points",
        "pymupdf_page_top_left_points",
    }
    for widget in widgets:
        bbox = widget.get("canonical_bbox", widget["bbox"])
        if len(bbox) != 4 or any(value is None for value in bbox):
            continue
        wx0, wy0, wx1, _ = bbox
        widget_width = wx1 - wx0
        if widget_width <= 0:
            continue
        widget_space = widget.get("canonical_coordinate_space", widget["coordinate_space"])
        for span in spans_by_page.get(widget["page_index"], []):
            span_space = span["coordinate_space"]
            if span_space != widget_space and not (
                span_space in display_spaces and widget_space in display_spaces
            ):
                continue
            sx0, _, sx1, sy1 = span["bbox"]
            vertical_gap = wy0 - sy1
            if vertical_gap < 0 or vertical_gap > max_vertical_gap:
                continue
            overlap = max(0.0, min(wx1, sx1) - max(wx0, sx0))
            span_width = sx1 - sx0
            denominator = min(widget_width, span_width)
            overlap_ratio = overlap / denominator if denominator > 0 else 0.0
            if overlap_ratio < 0.5:
                continue
            candidates.append((vertical_gap, -overlap_ratio, span["span_index"], {
                "page_index": widget["page_index"],
                "text": span["text"],
                "bbox": span["bbox"],
                "coordinate_space": span_space,
                "vertical_gap_points": round(vertical_gap, 3),
                "horizontal_overlap_ratio": round(overlap_ratio, 3),
            }))
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item for _, _, _, item in candidates[:limit]]


def _page_text_identity_candidates(nearby: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pair nearby numeric identifiers and short labels as review evidence.

    The numeric token is deliberately not classified as a line or box number,
    and the text is not asserted to label the widget. This gives a reviewer a
    compact deterministic hypothesis while preserving the source spans.
    """
    identifiers = [
        span for span in nearby
        if re.fullmatch(r"\d{1,5}[A-Za-z]?", span["text"].strip())
    ]
    labels = [
        span for span in nearby
        if 2 <= len(span["text"].strip()) <= 48
        and re.search(r"[A-Za-zÀ-ÿ]", span["text"])
        and not re.search(r"[.!?]$", span["text"].strip())
    ]
    pairs = []
    for identifier in identifiers:
        for label in labels:
            if identifier is label:
                continue
            pairs.append({
                "printed_identifier_text_candidate": identifier["text"].strip(),
                "localized_label_text_candidate": label["text"].strip(),
                "identifier_widget_distance_points": identifier["distance_points"],
                "label_widget_distance_points": label["distance_points"],
                "evidence_spans": [identifier, label],
                "review_status": "review_required",
            })
    pairs.sort(key=lambda item: (
        item["identifier_widget_distance_points"] + item["label_widget_distance_points"],
        item["printed_identifier_text_candidate"],
        item["localized_label_text_candidate"].casefold(),
    ))
    return pairs[:8]


def draft_xfa_mapping_proposal(database_path: str | Path, sha256: str) -> dict[str, Any]:
    """Draft candidates from XFA labels and native PDF bindings without mutating SQLite."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("sha256 must be a lowercase 64-character hexadecimal digest")
    db = sqlite3.connect(database_path)
    db.row_factory = sqlite3.Row
    try:
        artifact = db.execute(
            "SELECT a.sha256, a.language, a.source_url, a.resource_kind, a.has_xfa, "
            "a.page_count, e.form_id, e.edition_id FROM artifacts a "
            "JOIN editions e USING(edition_id) WHERE a.sha256=?", (sha256,),
        ).fetchone()
        if artifact is None:
            raise ValueError("artifact is not catalogued")
        if not artifact["has_xfa"]:
            raise ValueError("artifact has no XFA structure to propose mappings from")
        xfa_fields = db.execute(
            "SELECT template_path, input_type, control_type, format_picture, printed_identifier, "
            "identifier_kind, accessible_label, dataset_path_candidate, dataset_match_status, access, bind_match "
            "FROM xfa_fields WHERE sha256=? ORDER BY template_path", (sha256,),
        ).fetchall()
        pdf_fields = db.execute(
            "SELECT field_name, field_type, options_json FROM pdf_fields "
            "WHERE sha256=? AND field_name IS NOT NULL ORDER BY field_name", (sha256,),
        ).fetchall()
        widgets_by_name: dict[str, list[dict[str, Any]]] = {}
        widget_rows = db.execute(
            "SELECT widget_index, field_name, field_type, page_index, x0, y0, x1, y1, "
            "coordinate_space, canonical_x0, canonical_y0, canonical_x1, canonical_y1 FROM widgets "
            "WHERE sha256=? AND field_name IS NOT NULL ORDER BY widget_index", (sha256,),
        ).fetchall()
        controls: list[dict[str, Any]] = []
        for widget in widget_rows:
            while len(controls) <= widget["widget_index"]:
                controls.append({})
            controls[widget["widget_index"]] = {
                "page_index": widget["page_index"],
                "bbox": [widget["canonical_x0"], widget["canonical_y0"],
                         widget["canonical_x1"], widget["canonical_y1"]],
            }
            widgets_by_name.setdefault(widget["field_name"], []).append({
                "widget_index": widget["widget_index"],
                "page_index": widget["page_index"],
                "bbox": [widget["x0"], widget["y0"], widget["x1"], widget["y1"]],
                "coordinate_space": widget["coordinate_space"],
                "canonical_bbox": [widget["canonical_x0"], widget["canonical_y0"],
                                   widget["canonical_x1"], widget["canonical_y1"]],
                "canonical_coordinate_space": "crop_relative_top_left_display_points",
                "field_type": widget["field_type"],
            })
        spans_by_page: dict[int, list[dict[str, Any]]] = {}
        for span in db.execute(
            "SELECT page_index, span_index, x0, y0, x1, y1, text, coordinate_space "
            "FROM page_text_spans WHERE sha256=? ORDER BY page_index, span_index", (sha256,),
        ):
            spans_by_page.setdefault(span["page_index"], []).append({
                "span_index": span["span_index"], "text": span["text"],
                "bbox": [span["x0"], span["y0"], span["x1"], span["y1"]],
                "coordinate_space": span["coordinate_space"],
            })
        page_geometry = {
            row["page_index"]: dict(row)
            for row in db.execute(
                "SELECT page_index,width,height,rotation,crop_x0,crop_y0,crop_x1,crop_y1 "
                "FROM pages WHERE sha256=?", (sha256,),
            )
        }
        span_rows = [
            {"page_index": page_index, **span}
            for page_index, page_spans in spans_by_page.items()
            for span in page_spans
        ]
        # Share generic intake's vetted table-header matcher so candidate
        # descriptions use the same bilingual geometry and row-label policy.
        from .generic_intake import _xfa_table_header_candidate

        by_canonical_path: dict[str, list[sqlite3.Row]] = {}
        for pdf in pdf_fields:
            by_canonical_path.setdefault(_canonical_xfa_path(pdf["field_name"]), []).append(pdf)

        proposals: list[dict[str, Any]] = []
        excluded: list[dict[str, Any]] = []
        keys: dict[str, int] = {}
        for field in xfa_fields:
            if not field["input_type"]:
                excluded.append({
                    "template_path": field["template_path"],
                    "accessible_label": field["accessible_label"],
                    "dataset_match_status": field["dataset_match_status"],
                    "review_status": "non_data_or_untyped_control_review_required",
                })
                continue
            value_type, type_method = _candidate_value_type(field)
            base_key = _slug(field["accessible_label"] or field["template_path"])
            occurrence = keys.get(base_key, 0)
            keys[base_key] = occurrence + 1
            key = base_key if occurrence == 0 else f"{base_key}_{occurrence + 1}"
            matches = by_canonical_path.get(field["template_path"], [])
            match_method = "unique_canonical_path_candidate"
            if not matches:
                path_parts = field["template_path"].split(".")
                parent_path = ".".join(path_parts[:-1])
                leaf_name = path_parts[-1]
                nested = [
                    pdf for canonical_path, candidates in by_canonical_path.items()
                    if (canonical_path.startswith(field["template_path"] + ".")
                        or canonical_path.startswith(field["template_path"] + "_BordersAll.")
                        or (canonical_path.startswith(parent_path + ".")
                            and canonical_path.split(".")[-1] == leaf_name))
                    for pdf in candidates
                ]
                if nested:
                    matches = nested
                    match_method = (
                        "unique_nested_path_candidate" if len(nested) == 1
                        else "ambiguous_nested_path_candidates"
                    )
            if len(matches) == 1:
                binding_status = match_method
            elif len(matches) > 1:
                binding_status = "ambiguous_canonical_path_review_required"
            else:
                binding_status = "no_canonical_pdf_field_review_required"
            binding_candidates = []
            for pdf in matches:
                binding_candidates.append({
                    "pdf_field_name": pdf["field_name"],
                    "match_method": match_method,
                    "pdf_field_type": pdf["field_type"],
                    "options_json": pdf["options_json"],
                    "widgets": widgets_by_name.get(pdf["field_name"], []),
                })
            nearby_page_text = _nearby_page_text_candidates(
                spans_by_page, [w for candidate in binding_candidates
                                for w in candidate["widgets"]], page_geometry,
            )
            aligned_above_page_text = _aligned_above_page_text_candidates(
                spans_by_page, [w for candidate in binding_candidates
                                for w in candidate["widgets"]],
            )
            header_description = _xfa_table_header_candidate(
                dict(field),
                [w["widget_index"] for candidate in binding_candidates
                 for w in candidate["widgets"]],
                controls,
                span_rows,
                language=artifact["language"],
            )
            description_candidate = header_description or field["accessible_label"]
            description_method = (
                "xfa_table_column_header_v1" if header_description
                else "xfa_accessible_label" if field["accessible_label"]
                else "none"
            )
            # Repeated short-term-rental chart rows may clip their geometric
            # headers, but the stable XFA column slots still identify day counts.
            chart_cell = re.search(
                r"\.Chrt([AB])_Frm_table_row\d+\.(?:cell|cellule)(\d+)(?:\.|$)",
                field["template_path"],
            )
            day_count_columns = {"A": {4, 5}, "B": {5, 6}}
            if (value_type == "decimal" and chart_cell
                    and int(chart_cell.group(2)) in day_count_columns[chart_cell.group(1)]):
                value_type = "integer"
                type_method = "xfa_table_short_term_rental_day_count_column"
            if (value_type == "decimal" and description_candidate
                    and re.search(r"\b(?:number of days|nombre de jours)\b",
                                  description_candidate, re.IGNORECASE)):
                value_type = "integer"
                type_method = "xfa_table_column_header_day_count_cue"
            # Some XFA tables expose only generic CellN accessible labels, so
            # the value-type pass above cannot see a printed percent sign in
            # the localized column header. Use only the geometric header here:
            # a formula label can mention a percentage while its field stores
            # a dollar amount (for example, current-year credit times 15%).
            if (value_type == "decimal" and header_description
                    and re.search(r"%|\bpercent(?:age)?\b|\bpourcentage\b|\bpour cent\b",
                                  header_description, re.IGNORECASE)):
                value_type = "percentage"
                type_method = "xfa_table_column_header_percentage_cue"
            # Area G line iii is a dollar limit even though its instructions
            # mention the percentage used to calculate that amount.
            if "AreaG_Frm_Lniii_sf.AreaG_Frm_Lniii_inpt" in field["template_path"]:
                value_type = "decimal"
                type_method = "xfa_area_g_allocated_limit_amount_cue"
            proposals.append({
                "template_path": field["template_path"],
                "semantic_key_candidate": key,
                "identifier_kind_candidate": field["identifier_kind"] or "field_key",
                "printed_identifier_candidate": field["printed_identifier"],
                "value_type_candidate": value_type,
                "value_type_method": type_method,
                "input_type": field["input_type"],
                "control_type": field["control_type"],
                "format_picture": field["format_picture"],
                "accessible_label": field["accessible_label"],
                "description_candidate": description_candidate,
                "description_method": description_method,
                "dataset_path_candidate": field["dataset_path_candidate"],
                "dataset_match_status": field["dataset_match_status"],
                "access": field["access"],
                "bind_match": field["bind_match"],
                "pdf_binding_status": binding_status,
                "pdf_binding_candidates": binding_candidates,
                "nearby_page_text_candidates": nearby_page_text,
                "aligned_above_page_text_candidates": aligned_above_page_text,
                "page_text_identity_candidates": _page_text_identity_candidates(
                    nearby_page_text,
                ),
                "review_status": "review_required",
                "writable": False,
            })
    finally:
        db.close()
    return {
        "contract_version": "2",
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "artifact": dict(artifact),
        "counts": {
            "xfa_fields": len(xfa_fields),
            "mapping_candidates": len(proposals),
            "excluded_controls": len(excluded),
            "unique_pdf_binding_candidates": sum(
                item["pdf_binding_status"].startswith("unique_") for item in proposals
            ),
            "exact_path_pdf_bindings": sum(
                item["pdf_binding_status"] == "unique_canonical_path_candidate" for item in proposals
            ),
            "nested_path_pdf_bindings": sum(
                item["pdf_binding_status"] == "unique_nested_path_candidate" for item in proposals
            ),
            "unresolved_pdf_binding_candidates": sum(
                not item["pdf_binding_status"].startswith("unique_") for item in proposals
            ),
        },
        "mappings": proposals,
        "excluded_controls": excluded,
        "semantic_mappings_created": False,
        "writable": False,
        "source_sha256": sha256,
    }


def draft_xfa_mapping_queue(
    database_path: str | Path, output_dir: str | Path,
) -> dict[str, Any]:
    """Draft review-only proposals for every XFA artifact and persist a queue index.

    The catalog remains read-only. Each proposal is keyed by its immutable artifact
    hash, so reruns replace the same proposal and the index is the authoritative
    list for a particular run.
    """
    database_path = Path(database_path)
    output_dir = Path(output_dir)
    db = sqlite3.connect(database_path)
    try:
        hashes = [row[0] for row in db.execute(
            "SELECT sha256 FROM artifacts WHERE has_xfa=1 ORDER BY sha256"
        )]
    finally:
        db.close()

    output_dir.mkdir(parents=True, exist_ok=True)
    artifacts: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for sha256 in hashes:
        try:
            proposal = draft_xfa_mapping_proposal(database_path, sha256)
            filename = f"{sha256}.json"
            destination = output_dir / filename
            temporary = destination.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(proposal, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary.replace(destination)
            artifacts.append({
                "sha256": sha256,
                "form_id": proposal["artifact"]["form_id"],
                "edition_id": proposal["artifact"]["edition_id"],
                "language": proposal["artifact"]["language"],
                "proposal": filename,
                "counts": proposal["counts"],
                "status": "review_required",
            })
        except Exception as exc:
            failures.append({"sha256": sha256, "error": f"{type(exc).__name__}: {exc}"})

    index = {
        "contract_version": "1",
        "operation": "draft_xfa_mapping_queue",
        "status": "review_required" if not failures else "partial",
        "source_database": str(database_path),
        "counts": {
            "xfa_artifacts": len(hashes),
            "proposals_written": len(artifacts),
            "failed": len(failures),
            "mapping_candidates": sum(item["counts"]["mapping_candidates"] for item in artifacts),
            "unresolved_pdf_binding_candidates": sum(
                item["counts"]["unresolved_pdf_binding_candidates"] for item in artifacts
            ),
        },
        "artifacts": artifacts,
        "failures": failures,
        "semantic_mappings_created": False,
        "capabilities_promoted": False,
    }
    index_path = output_dir / "index.json"
    temporary_index = index_path.with_suffix(".json.tmp")
    temporary_index.write_text(
        json.dumps(index, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_index.replace(index_path)
    return index
