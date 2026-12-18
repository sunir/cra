"""Import pinned PDF.js XFA appearance reports into the catalog."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any


def ingest_pdfjs_xfa_geometry(database_path: Path | str, report_path: Path | str) -> dict[str, Any]:
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError("XFA geometry report must be a JSON object")
    required = {
        "renderer", "renderer_version", "template_sha256", "input_sha256", "template_path",
        "field_label", "page_index", "bbox_page_top_left_pdf_points", "page_size_pdf_points",
        "geometry_coordinate_space", "css_pixels_per_pdf_point", "appearance_status",
    }
    missing = sorted(required - report.keys())
    if missing:
        raise ValueError(f"XFA geometry report is missing: {', '.join(missing)}")
    if report["renderer"] != "Mozilla PDF.js":
        raise ValueError("XFA geometry report renderer is not Mozilla PDF.js")
    if report["geometry_coordinate_space"] != "xfa_page_top_left_pdf_points":
        raise ValueError("XFA geometry report has an unsupported coordinate space")
    if not str(report["appearance_status"]).startswith("visible_"):
        raise ValueError("XFA geometry report did not verify a visible appearance")
    for key in ("template_sha256", "input_sha256"):
        if not isinstance(report[key], str) or not re.fullmatch(r"[0-9a-f]{64}", report[key]):
            raise ValueError(f"{key} must be a lowercase SHA-256 digest")
    if not isinstance(report["template_path"], str) or not report["template_path"]:
        raise ValueError("template_path must be a non-empty XFA path")
    if not isinstance(report["field_label"], str) or not report["field_label"]:
        raise ValueError("field_label must be a non-empty localized accessible label")
    if not isinstance(report["page_index"], int) or report["page_index"] < 0:
        raise ValueError("page_index must be a non-negative integer")
    bbox = report["bbox_page_top_left_pdf_points"]
    page_size = report["page_size_pdf_points"]
    if (not isinstance(bbox, list) or len(bbox) != 4
            or not all(isinstance(value, (int, float)) for value in bbox)):
        raise ValueError("bbox_page_top_left_pdf_points must be [x, y, width, height]")
    if (not isinstance(page_size, list) or len(page_size) != 2
            or not all(isinstance(value, (int, float)) and value > 0 for value in page_size)):
        raise ValueError("page_size_pdf_points must be [width, height]")
    x0, y0, width, height = map(float, bbox)
    page_width, page_height = map(float, page_size)
    if (width <= 0 or height <= 0 or x0 < 0 or y0 < 0
            or x0 + width > page_width + 0.5 or y0 + height > page_height + 0.5):
        raise ValueError("rendered field bbox is outside its XFA page")
    scale = report["css_pixels_per_pdf_point"]
    if not isinstance(scale, (int, float)) or scale <= 0:
        raise ValueError("css_pixels_per_pdf_point must be positive")

    digest = report["template_sha256"]
    path = report["template_path"]
    with sqlite3.connect(database_path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        artifact = db.execute(
            "SELECT a.language, a.has_xfa FROM artifacts a WHERE a.sha256=?", (digest,),
        ).fetchone()
        if artifact is None:
            raise ValueError("template_sha256 does not identify a catalogued artifact")
        if not artifact[1]:
            raise ValueError("catalogued artifact does not contain XFA")
        instances = db.execute(
            "SELECT instance_index, accessible_label, input_type FROM xfa_field_instances "
            "WHERE sha256=? AND template_path=? ORDER BY instance_index", (digest, path),
        ).fetchall()
        matches = [row for row in instances if row[1] == report["field_label"]]
        if len(matches) != 1:
            raise ValueError("template_path and field_label must resolve to exactly one raw XFA instance")
        instance_index = matches[0][0]
        verified_option_count = 0
        rendered_options = report.get("rendered_options")
        if rendered_options is not None:
            if matches[0][2] != "enum" or not isinstance(rendered_options, list):
                raise ValueError("rendered_options can only verify an XFA choice field")
            source_options = db.execute(
                "SELECT option_index, option_value FROM field_options "
                "WHERE sha256=? AND template_path=? ORDER BY option_index",
                (digest, path),
            ).fetchall()
            if len(rendered_options) != len(source_options) or not source_options:
                # PDF.js can emit a second, whitespace-valued empty option for
                # a single blank XFA placeholder. Collapse only that unselected
                # empty DOM artifact before comparing source order.
                collapsed_options = []
                saw_empty_placeholder = False
                for option in rendered_options:
                    value = option.get("value") if isinstance(option, dict) else None
                    label = option.get("label") if isinstance(option, dict) else None
                    if (
                        isinstance(value, str) and not value.strip()
                        and isinstance(label, str) and not label.strip()
                        and option.get("selected") is False and option.get("disabled") is False
                        and saw_empty_placeholder
                    ):
                        continue
                    if isinstance(value, str) and not value.strip() and isinstance(label, str) and not label.strip():
                        saw_empty_placeholder = True
                    collapsed_options.append(option)
                rendered_options = collapsed_options
            if len(rendered_options) != len(source_options) or not source_options:
                raise ValueError("rendered option list does not match the extracted XFA option count")
            for source, rendered_option in zip(source_options, rendered_options, strict=True):
                if (
                    not isinstance(rendered_option, dict)
                    or not isinstance(rendered_option.get("value"), str)
                    or rendered_option["value"].strip() != source[1]
                    or not isinstance(rendered_option.get("label"), str)
                    or not isinstance(rendered_option.get("disabled"), bool)
                    or not isinstance(rendered_option.get("selected"), bool)
                ):
                    raise ValueError("rendered option order or values differ from the extracted XFA choices")
                value = source[1]
                label = rendered_option["label"].strip()
                if value and not label:
                    raise ValueError("a non-placeholder XFA choice has no rendered label")
                separator = len(label) >= 3 and set(label) == {"-"}
                db.execute(
                    "UPDATE field_options SET option_label=?, is_placeholder=?, is_separator=?, "
                    "mapping_status='verified_pdfjs_rendered_option', "
                    "extraction_method='pdfjs-xfa-rendered-option-label-v1' "
                    "WHERE sha256=? AND template_path=? AND option_index=?",
                    (label, int(not value), int(separator), digest, path, source[0]),
                )
                if value and not separator:
                    verified_option_count += 1
        source_method = "pdfjs-xfa-dom-bbox-v1"
        evidence = json.dumps(report, ensure_ascii=False, sort_keys=True)
        db.execute(
            "INSERT INTO xfa_rendered_geometry(sha256, template_path, instance_index, renderer, "
            "renderer_version, page_index, x0, y0, x1, y1, page_width_points, page_height_points, "
            "coordinate_space, css_pixels_per_pdf_point, pdfjs_field_id, source_label, "
            "input_pdf_sha256, extraction_method, evidence_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(sha256, template_path, instance_index, renderer, renderer_version) "
            "DO UPDATE SET page_index=excluded.page_index, x0=excluded.x0, y0=excluded.y0, "
            "x1=excluded.x1, y1=excluded.y1, page_width_points=excluded.page_width_points, "
            "page_height_points=excluded.page_height_points, coordinate_space=excluded.coordinate_space, "
            "css_pixels_per_pdf_point=excluded.css_pixels_per_pdf_point, "
            "pdfjs_field_id=excluded.pdfjs_field_id, source_label=excluded.source_label, "
            "input_pdf_sha256=excluded.input_pdf_sha256, extraction_method=excluded.extraction_method, "
            "evidence_json=excluded.evidence_json",
            (digest, path, instance_index, report["renderer"], report["renderer_version"],
             report["page_index"], x0, y0, x0 + width, y0 + height, page_width, page_height,
             report["geometry_coordinate_space"], float(scale), report.get("xfa_field_id"),
             report["field_label"], report["input_sha256"], source_method, evidence),
        )
    return {
        "contract_version": "1",
        "operation": "ingest_xfa_geometry",
        "status": "geometry_candidate_imported",
        "sha256": digest,
        "template_path": path,
        "instance_index": instance_index,
        "page_index": report["page_index"],
        "bbox": [x0, y0, x0 + width, y0 + height],
        "coordinate_space": report["geometry_coordinate_space"],
        "renderer": report["renderer"],
        "renderer_version": report["renderer_version"],
        "verified_option_count": verified_option_count,
    }
