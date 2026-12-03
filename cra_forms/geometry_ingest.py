"""Import pinned PDF.js XFA appearance reports into the catalog."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any


def _unboxed_xfa_role_candidate(candidate: dict[str, Any]) -> tuple[str | None, str | None]:
    """Suggest known non-answer XFA helpers without treating the guess as fact."""
    from .generic_intake import _xfa_bbox_role_candidate

    role, method, _review_status = _xfa_bbox_role_candidate(
        candidate.get("template_path"), candidate.get("control_type"),
        candidate.get("accessible_label"),
    )
    return role, method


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


def ingest_pdfjs_xfa_geometry_batch(database_path: Path | str, report_path: Path | str) -> dict[str, Any]:
    """Import a PDF.js batch-appearance report as review-only XFA geometry."""
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError("XFA batch geometry report must be a JSON object")
    required = {
        "renderer", "renderer_version", "template_sha256", "input_sha256",
        "appearance_status", "checked_field_count", "fields",
        "geometry_coordinate_space", "css_pixels_per_pdf_point",
    }
    missing = sorted(required - report.keys())
    if missing:
        raise ValueError(f"XFA batch geometry report is missing: {', '.join(missing)}")
    if report["renderer"] != "Mozilla PDF.js":
        raise ValueError("XFA batch geometry renderer is not Mozilla PDF.js")
    if report["geometry_coordinate_space"] != "xfa_page_top_left_pdf_points":
        raise ValueError("XFA batch geometry report has an unsupported coordinate space")
    if report["appearance_status"] not in {
        "all_expected_values_visible", "all_expected_values_and_states_visible",
    }:
        raise ValueError("XFA batch report did not verify all expected visible appearances")
    for key in ("template_sha256", "input_sha256"):
        if not isinstance(report[key], str) or not re.fullmatch(r"[0-9a-f]{64}", report[key]):
            raise ValueError(f"{key} must be a lowercase SHA-256 digest")
    fields = report["fields"]
    if (not isinstance(fields, list) or not fields
            or report["checked_field_count"] != len(fields)):
        raise ValueError("checked_field_count must equal the non-empty fields array length")
    scale = report["css_pixels_per_pdf_point"]
    if not isinstance(scale, (int, float)) or scale <= 0:
        raise ValueError("css_pixels_per_pdf_point must be positive")

    digest = report["template_sha256"]
    staged = []
    with sqlite3.connect(database_path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        artifact = db.execute(
            "SELECT language, has_xfa FROM artifacts WHERE sha256=?", (digest,),
        ).fetchone()
        if artifact is None:
            raise ValueError("template_sha256 does not identify a catalogued artifact")
        if not artifact[1]:
            raise ValueError("catalogued artifact does not contain XFA")
        seen: set[tuple[str, int]] = set()
        for index, field in enumerate(fields):
            if not isinstance(field, dict):
                raise ValueError(f"fields[{index}] must be an object")
            if field.get("visible") is not True:
                raise ValueError(f"fields[{index}] did not verify a visible rendered control")
            path = field.get("template_path")
            label = field.get("field_label")
            # Batch appearance reports may also include grouped controls whose
            # single semantic value spans several native XFA instances. Keep
            # their appearance result, but import geometry only for entries
            # with an explicit one-path/one-label identity.
            if path is None and label is None:
                continue
            if not isinstance(path, str) or not path or not isinstance(label, str) or not label:
                raise ValueError(f"fields[{index}] needs template_path and field_label")
            page_index = field.get("page_index")
            if not isinstance(page_index, int) or page_index < 0:
                raise ValueError(f"fields[{index}].page_index must be a non-negative integer")
            bbox = field.get("bbox_page_top_left_pdf_points")
            page_size = field.get("page_size_pdf_points")
            if (not isinstance(bbox, list) or len(bbox) != 4
                    or not all(isinstance(value, (int, float)) for value in bbox)):
                raise ValueError(f"fields[{index}].bbox_page_top_left_pdf_points must be [x,y,width,height]")
            if (not isinstance(page_size, list) or len(page_size) != 2
                    or not all(isinstance(value, (int, float)) and value > 0 for value in page_size)):
                raise ValueError(f"fields[{index}].page_size_pdf_points must be [width,height]")
            x, y, width, height = map(float, bbox)
            page_width, page_height = map(float, page_size)
            if (width <= 0 or height <= 0 or x < 0 or y < 0
                    or x + width > page_width + 0.5 or y + height > page_height + 0.5):
                raise ValueError(f"fields[{index}] bbox is outside its rendered page")
            instances = db.execute(
                "SELECT instance_index FROM xfa_field_instances "
                "WHERE sha256=? AND template_path=? AND accessible_label=? ORDER BY instance_index",
                (digest, path, label),
            ).fetchall()
            if len(instances) != 1:
                raise ValueError(
                    f"fields[{index}] template_path and field_label must resolve to exactly one raw XFA instance"
                )
            instance_index = int(instances[0][0])
            identity = (path, instance_index)
            if identity in seen:
                raise ValueError(f"fields[{index}] duplicates a template_path/instance in this batch")
            seen.add(identity)
            staged.append((field, path, label, instance_index, page_index, x, y,
                           width, height, page_width, page_height))
        if not staged:
            raise ValueError("batch report has no fields with explicit template_path and field_label")

        # All report rows are validated before writes begin, so malformed batches
        # cannot leave a partially imported geometry set.
        source_method = "pdfjs-xfa-batch-dom-bbox-v1"
        for field, path, label, instance_index, page_index, x, y, width, height, page_width, page_height in staged:
            evidence = json.dumps({"batch": report, "field": field}, ensure_ascii=False, sort_keys=True)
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
                 page_index, x, y, x + width, y + height, page_width, page_height,
                 report["geometry_coordinate_space"], float(scale), field.get("xfa_field_id"),
                 label, report["input_sha256"], source_method, evidence),
            )
    return {
        "contract_version": "1",
        "operation": "ingest_xfa_geometry_batch",
        "status": "geometry_candidates_imported",
        "sha256": digest,
        "geometry_count": len(staged),
        "checked_field_count": report["checked_field_count"],
        "coordinate_space": report["geometry_coordinate_space"],
        "renderer": report["renderer"],
        "renderer_version": report["renderer_version"],
        "mapping_status": "review_required",
    }


def ingest_pdfjs_xfa_geometry_batch_generic(
    database_path: Path | str, report_path: Path | str | dict[str, Any],
) -> dict[str, Any]:
    """Attach verified PDF.js batch boxes to generic-intake XFA candidates."""
    from .generic_intake import _ensure_schema

    report = (report_path if isinstance(report_path, dict)
              else json.loads(Path(report_path).read_text(encoding="utf-8")))
    if not isinstance(report, dict):
        raise ValueError("XFA batch geometry report must be a JSON object")
    required = {
        "renderer", "renderer_version", "template_sha256", "input_sha256",
        "fields",
        "geometry_coordinate_space", "css_pixels_per_pdf_point",
    }
    missing = sorted(required - report.keys())
    if missing:
        raise ValueError(f"XFA batch geometry report is missing: {', '.join(missing)}")
    if report["renderer"] != "Mozilla PDF.js":
        raise ValueError("XFA batch geometry renderer is not Mozilla PDF.js")
    if report["geometry_coordinate_space"] != "xfa_page_top_left_pdf_points":
        raise ValueError("XFA batch geometry report has an unsupported coordinate space")
    discovery_mode = report.get("geometry_discovery_status") == "controls_discovered"
    if discovery_mode:
        if report.get("input_sha256") != report.get("template_sha256"):
            raise ValueError("XFA control discovery must be rendered from the hash-pinned blank template")
        if report.get("xfa_mode") not in {"pure_xfa", "hybrid_pdf_with_xfa"}:
            raise ValueError("control discovery report does not identify a PDF.js XFA document")
        if report.get("discovered_control_count") != len(report["fields"]):
            raise ValueError("discovered_control_count must equal the non-empty fields array length")
    elif ("appearance_status" not in report or "checked_field_count" not in report
          or report["appearance_status"] not in {
              "all_expected_values_visible", "all_expected_values_and_states_visible",
          }):
        raise ValueError("XFA batch report did not verify all expected visible appearances")
    for key in ("template_sha256", "input_sha256"):
        if not isinstance(report[key], str) or not re.fullmatch(r"[0-9a-f]{64}", report[key]):
            raise ValueError(f"{key} must be a lowercase SHA-256 digest")
    fields = report["fields"]
    if (not isinstance(fields, list) or not fields
            or (not discovery_mode and report["checked_field_count"] != len(fields))):
        raise ValueError("field count must equal the non-empty report fields array length")
    scale = report["css_pixels_per_pdf_point"]
    if not isinstance(scale, (int, float)) or scale <= 0:
        raise ValueError("css_pixels_per_pdf_point must be positive")

    digest = report["template_sha256"]
    staged = []
    with sqlite3.connect(database_path, timeout=90) as db:
        db.row_factory = sqlite3.Row
        _ensure_schema(db)
        document = db.execute(
            "SELECT has_xfa FROM intake_documents WHERE sha256=?", (digest,),
        ).fetchone()
        if document is None:
            raise ValueError("template_sha256 does not identify a generic-intake document")
        if not document["has_xfa"]:
            raise ValueError("generic-intake document does not contain XFA")
        seen: set[str] = set()
        for index, field in enumerate(fields):
            if not isinstance(field, dict):
                raise ValueError(f"fields[{index}] must be an object")
            if field.get("visible") is not True:
                raise ValueError(f"fields[{index}] did not verify a visible rendered control")
            path, label = field.get("template_path"), field.get("field_label")
            if path is None and label is None:
                continue
            if not isinstance(path, str) or not path:
                raise ValueError(f"fields[{index}] needs template_path and field_label")
            bbox, page_size = field.get("bbox_page_top_left_pdf_points"), field.get("page_size_pdf_points")
            page_index = field.get("page_index")
            if not isinstance(page_index, int) or page_index < 0:
                raise ValueError(f"fields[{index}].page_index must be a non-negative integer")
            if (not isinstance(bbox, list) or len(bbox) != 4
                    or not all(isinstance(value, (int, float)) for value in bbox)):
                raise ValueError(f"fields[{index}].bbox_page_top_left_pdf_points must be [x,y,width,height]")
            if (not isinstance(page_size, list) or len(page_size) != 2
                    or not all(isinstance(value, (int, float)) and value > 0 for value in page_size)):
                raise ValueError(f"fields[{index}].page_size_pdf_points must be [width,height]")
            x, y, width, height = map(float, bbox)
            page_width, page_height = map(float, page_size)
            if (width <= 0 or height <= 0 or x < 0 or y < 0
                    or x + width > page_width + 0.5 or y + height > page_height + 0.5):
                raise ValueError(f"fields[{index}] bbox is outside its rendered page")
            if discovery_mode and isinstance(field.get("candidate_id"), str):
                candidates = db.execute(
                    "SELECT c.candidate_id,x.field_index FROM intake_xfa_fields x "
                    "JOIN intake_field_candidates c ON c.sha256=x.sha256 AND c.source_kind='xfa' "
                    "AND c.source_index=x.field_index WHERE x.sha256=? AND x.template_path=? "
                    "AND c.candidate_id=? ORDER BY x.field_index",
                    (digest, path, field["candidate_id"]),
                ).fetchall()
                label = label if isinstance(label, str) else ""
            else:
                if not isinstance(label, str) or not label:
                    raise ValueError(f"fields[{index}] needs template_path and field_label")
                candidates = db.execute(
                    "SELECT c.candidate_id,x.field_index FROM intake_xfa_fields x "
                    "JOIN intake_field_candidates c ON c.sha256=x.sha256 AND c.source_kind='xfa' "
                    "AND c.source_index=x.field_index WHERE x.sha256=? AND x.template_path=? "
                    "AND x.accessible_label=? ORDER BY x.field_index", (digest, path, label),
                ).fetchall()
            if len(candidates) != 1:
                raise ValueError(
                    f"fields[{index}] template_path and field_label must resolve to exactly one generic XFA candidate"
                )
            candidate_id = str(candidates[0]["candidate_id"])
            if candidate_id in seen:
                raise ValueError(f"fields[{index}] duplicates a generic XFA candidate in this batch")
            seen.add(candidate_id)
            staged.append((field, candidate_id, label, page_index, x, y, width, height,
                           page_width, page_height))
        if not staged:
            raise ValueError("batch report has no fields with explicit template_path and field_label")
        # As in the catalog importer, no row is written until every candidate is
        # hash-, identity-, visibility-, and geometry-validated.
        method = ("pdfjs-xfa-control-discovery-dom-bbox-v1" if discovery_mode
                  else "pdfjs-xfa-batch-dom-bbox-v1")
        for field, candidate_id, label, page_index, x, y, width, height, page_width, page_height in staged:
            db.execute(
                "INSERT INTO intake_xfa_rendered_geometry(sha256,candidate_id,renderer,renderer_version,"
                "page_index,x0,y0,x1,y1,page_width_points,page_height_points,coordinate_space,"
                "css_pixels_per_pdf_point,pdfjs_field_id,source_label,input_pdf_sha256,extraction_method,"
                "review_status,evidence_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(sha256,candidate_id,renderer,renderer_version) DO UPDATE SET "
                "page_index=excluded.page_index,x0=excluded.x0,y0=excluded.y0,x1=excluded.x1,y1=excluded.y1,"
                "page_width_points=excluded.page_width_points,page_height_points=excluded.page_height_points,"
                "coordinate_space=excluded.coordinate_space,css_pixels_per_pdf_point=excluded.css_pixels_per_pdf_point,"
                "pdfjs_field_id=excluded.pdfjs_field_id,source_label=excluded.source_label,"
                "input_pdf_sha256=excluded.input_pdf_sha256,extraction_method=excluded.extraction_method,"
                "review_status=excluded.review_status,evidence_json=excluded.evidence_json",
                (digest, candidate_id, report["renderer"], report["renderer_version"], page_index,
                 x, y, x + width, y + height, page_width, page_height,
                 report["geometry_coordinate_space"], float(scale), field.get("xfa_field_id"),
                 label, report["input_sha256"], method, "review_required",
                 json.dumps({"batch": report, "field": field}, ensure_ascii=False, sort_keys=True)),
            )
    return {
        "contract_version": "1", "operation": "ingest_intake_xfa_geometry_batch",
        "status": "geometry_candidates_imported", "sha256": digest,
        "geometry_count": len(staged),
        "checked_field_count": report.get("checked_field_count", len(staged)),
        "mapping_status": "review_required",
    }


def ingest_pdfjs_xfa_geometry_discovery_generic(
    database_path: Path | str, report_path: Path | str,
) -> dict[str, Any]:
    """Map PDF.js blank-form control discovery to unique raw XFA labels and store boxes."""
    from .generic_intake import _ensure_schema

    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    if not isinstance(report, dict) or report.get("geometry_discovery_status") != "controls_discovered":
        raise ValueError("geometry discovery report must have controls_discovered status")
    if not isinstance(report.get("fields"), list) or not report["fields"]:
        raise ValueError("geometry discovery report fields must be a non-empty array")
    digest = report.get("template_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("template_sha256 must be a lowercase SHA-256 digest")
    resolved_by_candidate: dict[str, dict[str, Any]] = {}
    with sqlite3.connect(database_path, timeout=90) as db:
        db.row_factory = sqlite3.Row
        _ensure_schema(db)
        document = db.execute(
            "SELECT has_xfa FROM intake_documents WHERE sha256=?", (digest,),
        ).fetchone()
        if document is None:
            raise ValueError("template_sha256 does not identify a generic-intake document")
        if not document["has_xfa"]:
            raise ValueError("generic-intake document does not contain XFA")
        raw_candidates = [dict(row) for row in db.execute(
            "SELECT c.candidate_id,x.field_index,x.template_path,x.accessible_label,"
            "x.input_type,x.control_type,x.bind_match,x.dataset_match_status "
            "FROM intake_xfa_fields x JOIN intake_field_candidates c "
            "ON c.sha256=x.sha256 AND c.source_kind='xfa' AND c.source_index=x.field_index "
            "WHERE x.sha256=? AND x.control_type IS NOT NULL ORDER BY x.field_index", (digest,),
        )]
        native_widget_geometry_by_candidate: dict[str, list[dict[str, Any]]] = {}
        for row in db.execute(
            "SELECT w.candidate_id,c.control_index,c.field_name,c.field_type,c.page_index,"
            "c.x0,c.y0,c.x1,c.y1 FROM intake_field_widgets w "
            "JOIN intake_controls c ON c.sha256=w.sha256 AND c.control_index=w.control_index "
            "WHERE w.sha256=? ORDER BY w.candidate_id,c.control_index", (digest,),
        ):
            native_widget_geometry_by_candidate.setdefault(row[0], []).append({
                "control_index": int(row[1]),
                "field_name": row[2],
                "field_type": row[3],
                "page_index": int(row[4]) if row[4] is not None else None,
                "bbox": [row[5], row[6], row[7], row[8]],
                "coordinate_space": "pymupdf_page_top_left_points",
                "binding_status": "raw_xfa_to_native_pdf_widget",
            })
        raw_by_label: dict[str, list[dict[str, Any]]] = {}
        for candidate in raw_candidates:
            if candidate["accessible_label"]:
                raw_by_label.setdefault(candidate["accessible_label"], []).append(candidate)
        dom_by_label: dict[str, list[int]] = {}
        for index, field in enumerate(report["fields"]):
            if not isinstance(field, dict):
                raise ValueError(f"fields[{index}] must be an object")
            label = field.get("field_label")
            if isinstance(label, str) and label.strip():
                dom_by_label.setdefault(label, []).append(index)

        # First anchor controls with exact labels. These anchors also provide a
        # monotonic bridge between PDF.js's generated field IDs and raw XFA
        # field order for blank-label controls between neighboring anchors.
        assignments: dict[int, tuple[dict[str, Any], str]] = {}
        used_candidate_ids: set[str] = set()
        anchors: list[tuple[int, int, str]] = []
        for label, dom_indices in dom_by_label.items():
            candidates = raw_by_label.get(label, [])
            if len(candidates) == 1:
                candidate = candidates[0]
                for dom_index in dom_indices:
                    assignments[dom_index] = (candidate, "unique_accessible_label")
                    used_candidate_ids.add(candidate["candidate_id"])
                if len(dom_indices) == 1:
                    field_id = report["fields"][dom_indices[0]].get("xfa_field_id")
                    match = re.fullmatch(r"field(\d+)", field_id or "")
                    if match:
                        anchors.append((int(match.group(1)), candidate["field_index"], candidate["candidate_id"]))

        def normalized_path(value: str) -> list[str]:
            return re.sub(r"\[\d+\]", "", value).split(".")

        def assign(dom_index: int, candidate: dict[str, Any], method: str) -> None:
            current = assignments.get(dom_index)
            if current is not None and current[0]["candidate_id"] != candidate["candidate_id"]:
                return
            assignments[dom_index] = (candidate, method)
            used_candidate_ids.add(candidate["candidate_id"])

        dom_by_path: dict[str, list[int]] = {}
        for index, field in enumerate(report["fields"]):
            name = field.get("field_name")
            if isinstance(name, str) and name:
                dom_by_path.setdefault(".".join(normalized_path(name)), []).append(index)
        raw_by_path: dict[str, list[dict[str, Any]]] = {}
        for candidate in raw_candidates:
            raw_by_path.setdefault(".".join(normalized_path(candidate["template_path"])), []).append(candidate)

        def is_subsequence(needle: list[str], haystack: list[str]) -> bool:
            position = 0
            for token in haystack:
                if position < len(needle) and needle[position] == token:
                    position += 1
            return position == len(needle)

        # A radio/checkbox group may expose one PDF.js name for several XFA
        # option nodes. Map its visible choices to child OptionN paths only
        # when the complete group cardinality and types agree.
        for dom_path, dom_indices in dom_by_path.items():
            dom_tokens = dom_path.split(".")
            option_candidates = [
                candidate for candidate in raw_candidates
                if len(normalized_path(candidate["template_path"])) == len(dom_tokens) + 1
                and normalized_path(candidate["template_path"])[:-1] == dom_tokens
            ]
            if not option_candidates or len(option_candidates) != len(dom_indices):
                continue
            if not all(candidate["control_type"] == "checkButton" for candidate in option_candidates):
                continue
            if not all(report["fields"][index]["control_type"] in {"radio", "checkbox"}
                       for index in dom_indices):
                continue
            if all(re.fullmatch(r"Option\d+", normalized_path(candidate["template_path"])[-1])
                   for candidate in option_candidates):
                option_candidates.sort(key=lambda candidate: int(
                    re.search(r"\d+$", normalized_path(candidate["template_path"])[-1]).group()
                ))
            else:
                option_candidates.sort(key=lambda candidate: candidate["field_index"])
            dom_indices.sort(key=lambda index: (
                report["fields"][index]["page_index"],
                report["fields"][index]["bbox_page_top_left_pdf_points"][1],
                report["fields"][index]["bbox_page_top_left_pdf_points"][0],
            ))
            for dom_index, candidate in zip(dom_indices, option_candidates):
                assign(dom_index, candidate, "ordered_radio_options_under_exact_template_parent")

        # Some PDFs expose repeated choice options at one template path rather
        # than distinct OptionN children. Map those only as a complete
        # same-path choice set, with matching cardinality and control types.
        if not raw_by_path:
            for candidate in raw_candidates:
                raw_by_path.setdefault(".".join(normalized_path(candidate["template_path"])), []).append(candidate)
        for dom_path, dom_indices in dom_by_path.items():
            remaining_indices = [index for index in dom_indices if index not in assignments]
            if not remaining_indices or not all(
                report["fields"][index]["control_type"] in {"radio", "checkbox"}
                for index in remaining_indices
            ):
                continue
            dom_tokens = dom_path.split(".")
            groups = [
                candidates for path, candidates in raw_by_path.items()
                if len(candidates) == len(remaining_indices)
                and is_subsequence(path.split("."), dom_tokens)
                and all(candidate["control_type"] == "checkButton" for candidate in candidates)
            ]
            if len(groups) != 1:
                continue
            candidates = sorted(groups[0], key=lambda candidate: candidate["field_index"])
            remaining_indices.sort(key=lambda index: (
                report["fields"][index]["page_index"],
                report["fields"][index]["bbox_page_top_left_pdf_points"][1],
                report["fields"][index]["bbox_page_top_left_pdf_points"][0],
            ))
            for dom_index, candidate in zip(remaining_indices, candidates):
                assign(dom_index, candidate, "ordered_choice_controls_for_repeated_template_path")

        for index, field in enumerate(report["fields"]):
            if index in assignments:
                continue
            name = field.get("field_name")
            if not isinstance(name, str) or not name:
                continue
            tokens = normalized_path(name)
            exact = raw_by_path.get(".".join(tokens), [])
            if len(exact) == 1:
                assign(index, exact[0], "unique_normalized_template_path")
                continue
            compatible_paths = [
                candidate for candidate in raw_candidates
                if is_subsequence(normalized_path(candidate["template_path"]), tokens)
            ]
            if len(compatible_paths) == 1:
                assign(index, compatible_paths[0], "unique_template_path_subsequence")

        anchors.sort()
        monotonic_anchors = all(
            anchors[index][1] < anchors[index + 1][1]
            for index in range(len(anchors) - 1)
        )

        def compatible(raw_type: str, dom_type: str) -> bool:
            return (
                (raw_type in {"textEdit", "numericEdit"} and dom_type in {"text", "textarea"})
                or (raw_type == "choiceList" and dom_type == "select")
                or (raw_type == "checkButton" and dom_type in {"checkbox", "radio"})
            )

        if monotonic_anchors:
            for left, right in zip(anchors, anchors[1:]):
                dom_gap = [
                    index for index, field in enumerate(report["fields"])
                    if index not in assignments
                    and re.fullmatch(r"field(\d+)", field.get("xfa_field_id") or "")
                    and left[0] < int(field["xfa_field_id"][5:]) < right[0]
                ]
                raw_gap = [
                    candidate for candidate in raw_candidates
                    if candidate["candidate_id"] not in used_candidate_ids
                    and left[1] < candidate["field_index"] < right[1]
                ]
                dom_gap.sort(key=lambda index: int(report["fields"][index]["xfa_field_id"][5:]))
                raw_gap.sort(key=lambda candidate: candidate["field_index"])
                if len(dom_gap) != len(raw_gap) or not dom_gap:
                    continue
                if not all(compatible(candidate["control_type"], report["fields"][dom_index]["control_type"])
                           for dom_index, candidate in zip(dom_gap, raw_gap)):
                    continue
                for dom_index, candidate in zip(dom_gap, raw_gap):
                    assignments[dom_index] = (
                        candidate, "pdfjs_field_id_order_anchored_by_unique_labels",
                    )
                    used_candidate_ids.add(candidate["candidate_id"])

        for index, field in enumerate(report["fields"]):
            assignment = assignments.get(index)
            if assignment is None:
                continue
            candidate, mapping_method = assignment
            candidate_path = candidate["template_path"] or ""
            candidate_key = candidate["candidate_id"]
            current = resolved_by_candidate.get(candidate_key)
            if current is None:
                resolved_by_candidate[candidate_key] = {
                    **field, "candidate_id": candidate_key,
                    "template_path": candidate_path,
                    "field_label": candidate["accessible_label"] or "",
                    "candidate_mapping_method": mapping_method,
                    "discovered_component_count": 1,
                }
                continue
            if current.get("_ambiguous"):
                continue
            if current["page_index"] != field.get("page_index"):
                skipped["ambiguous_label"] += 1
                current["_ambiguous"] = True
                continue
            old_x, old_y, old_width, old_height = current["bbox_page_top_left_pdf_points"]
            new_x, new_y, new_width, new_height = field["bbox_page_top_left_pdf_points"]
            left, top = min(old_x, new_x), min(old_y, new_y)
            right = max(old_x + old_width, new_x + new_width)
            bottom = max(old_y + old_height, new_y + new_height)
            current["bbox_page_top_left_pdf_points"] = [left, top, right - left, bottom - top]
            current["discovered_component_count"] += 1
            ids = set(current.get("component_xfa_field_ids", [current.get("xfa_field_id")]))
            ids.add(field.get("xfa_field_id"))
            current["component_xfa_field_ids"] = sorted(value for value in ids if value)
            if len(current["component_xfa_field_ids"]) != 1:
                current["xfa_field_id"] = None
    resolved = [field for field in resolved_by_candidate.values() if not field.get("_ambiguous")]
    if not resolved:
        raise ValueError("no discovered PDF.js controls mapped to generic XFA field candidates")
    normalized = dict(report)
    normalized["fields"] = resolved
    normalized["source_discovered_control_count"] = report["discovered_control_count"]
    normalized["discovered_control_count"] = len(normalized["fields"])
    result = ingest_pdfjs_xfa_geometry_batch_generic(database_path, normalized)
    skipped = {"missing_label": 0, "ambiguous_label": 0, "unmatched_label": 0}
    for index, field in enumerate(report["fields"]):
        if index in assignments:
            continue
        label = field.get("field_label")
        if not isinstance(label, str) or not label.strip():
            skipped["missing_label"] += 1
        elif len(raw_by_label.get(label, [])) > 1:
            skipped["ambiguous_label"] += 1
        else:
            skipped["unmatched_label"] += 1
    result["operation"] = "ingest_intake_xfa_geometry_discovery"
    result["discovered_control_count"] = len(report["fields"])
    result["unmatched_control_count"] = sum(skipped.values())
    result["unmatched_by_reason"] = skipped
    result["unmapped_xfa_candidate_count"] = len(raw_candidates) - len(used_candidate_ids)
    # Keep the unmatched inventory inspectable. A count alone cannot tell an
    # operator whether the raw XFA node is a hidden helper, an unrendered
    # answer field, or a control the conservative matcher could not identify.
    # Do not classify these as structural or writable without further evidence.
    result["unmapped_xfa_candidates"] = [
        {
            "candidate_id": candidate["candidate_id"],
            "field_index": candidate["field_index"],
            "template_path": candidate["template_path"],
            "accessible_label": candidate["accessible_label"],
            "input_type": candidate["input_type"],
            "control_type": candidate["control_type"],
            "bind_match": candidate["bind_match"],
            "dataset_match_status": candidate["dataset_match_status"],
            "native_widget_geometry_candidates": native_widget_geometry_by_candidate.get(
                candidate["candidate_id"], [],
            ),
            "status": "unmapped_after_conservative_control_matching",
        }
        for candidate in raw_candidates
        if candidate["candidate_id"] not in used_candidate_ids
    ]
    result["order_anchored_mapping_count"] = sum(
        field["candidate_mapping_method"] == "pdfjs_field_id_order_anchored_by_unique_labels"
        for field in resolved
    )
    pdfjs_geometry_candidate_ids = {field["candidate_id"] for field in resolved}
    raw_xfa_candidate_ids = {candidate["candidate_id"] for candidate in raw_candidates}
    native_geometry_candidate_ids = {
        candidate_id for candidate_id, geometries in native_widget_geometry_by_candidate.items()
        if geometries and candidate_id in raw_xfa_candidate_ids
    }
    candidates_without_any_bbox = [
        candidate for candidate in raw_candidates
        if candidate["candidate_id"] not in pdfjs_geometry_candidate_ids
        and candidate["candidate_id"] not in native_geometry_candidate_ids
    ]
    result["native_widget_geometry_candidate_count"] = len(native_geometry_candidate_ids)
    result["pdfjs_geometry_candidate_count"] = len(pdfjs_geometry_candidate_ids)
    result["raw_xfa_candidate_count"] = len(raw_candidates)
    result["native_and_pdfjs_geometry_candidate_count"] = len(
        native_geometry_candidate_ids & pdfjs_geometry_candidate_ids
    )
    result["combined_geometry_candidate_count"] = len(
        native_geometry_candidate_ids | pdfjs_geometry_candidate_ids
    )
    result["candidates_without_any_bbox"] = []
    for candidate in candidates_without_any_bbox:
        role_candidate, role_method = _unboxed_xfa_role_candidate(candidate)
        result["candidates_without_any_bbox"].append({
            "candidate_id": candidate["candidate_id"],
            "field_index": candidate["field_index"],
            "template_path": candidate["template_path"],
            "accessible_label": candidate["accessible_label"],
            "input_type": candidate["input_type"],
            "control_type": candidate["control_type"],
            "bind_match": candidate["bind_match"],
            "dataset_match_status": candidate["dataset_match_status"],
            "role_candidate": role_candidate,
            "role_method": role_method,
            "role_review_status": "review_required" if role_candidate else None,
            "status": "no_pdfjs_or_native_widget_bbox",
        })
    result["candidates_without_any_bbox_count"] = len(candidates_without_any_bbox)
    result["page_counter_without_bbox_candidate_count"] = sum(
        item["role_candidate"] == "page_counter"
        for item in result["candidates_without_any_bbox"]
    )
    result["unclassified_without_bbox_candidate_count"] = (
        result["candidates_without_any_bbox_count"]
        - result["page_counter_without_bbox_candidate_count"]
    )
    return result


def promote_intake_xfa_geometry(
    intake_database_path: Path | str,
    catalog_database_path: Path | str,
    sha256: str,
) -> dict[str, Any]:
    """Copy hash-matched generic XFA discovery boxes into a catalog artifact.

    Promotion preserves the review-required status and only links geometry by
    exact XFA path, accessible label, and input type. Ambiguous controls are
    reported, never guessed.
    """
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("sha256 must be a lowercase SHA-256 digest")
    intake_uri = f"file:{Path(intake_database_path).resolve()}?mode=ro"
    with sqlite3.connect(intake_uri, uri=True, timeout=90) as intake:
        intake.row_factory = sqlite3.Row
        doc = intake.execute(
            "SELECT has_xfa FROM intake_documents WHERE sha256=?", (sha256,),
        ).fetchone()
        if doc is None or not doc["has_xfa"]:
            raise ValueError("sha256 does not identify a generic-intake XFA document")
        source_rows = [dict(row) for row in intake.execute(
            "SELECT x.field_index,x.template_path,x.input_type,x.accessible_label,"
            "g.renderer,g.renderer_version,g.page_index,g.x0,g.y0,g.x1,g.y1,"
            "g.page_width_points,g.page_height_points,g.coordinate_space,"
            "g.css_pixels_per_pdf_point,g.pdfjs_field_id,g.source_label,"
            "g.input_pdf_sha256,g.extraction_method,g.review_status,g.evidence_json "
            "FROM intake_xfa_rendered_geometry g "
            "JOIN intake_field_candidates c ON c.sha256=g.sha256 "
            "AND c.candidate_id=g.candidate_id AND c.source_kind='xfa' "
            "JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index "
            "WHERE g.sha256=? ORDER BY x.field_index", (sha256,),
        )]
    if not source_rows:
        raise ValueError("generic-intake document has no stored XFA discovery geometry")

    staged: list[tuple[dict[str, Any], int]] = []
    unresolved: list[dict[str, Any]] = []
    with sqlite3.connect(catalog_database_path, timeout=90) as catalog:
        catalog.row_factory = sqlite3.Row
        catalog.execute("PRAGMA foreign_keys=ON")
        artifact = catalog.execute(
            "SELECT has_xfa FROM artifacts WHERE sha256=?", (sha256,),
        ).fetchone()
        if artifact is None or not artifact["has_xfa"]:
            raise ValueError("sha256 does not identify a catalogued XFA artifact")
        for source in source_rows:
            if source["input_pdf_sha256"] != sha256:
                unresolved.append({"template_path": source["template_path"], "reason": "source_hash_mismatch"})
                continue
            if (source["review_status"] != "review_required"
                    or source["extraction_method"] != "pdfjs-xfa-control-discovery-dom-bbox-v1"):
                unresolved.append({"template_path": source["template_path"], "reason": "source_not_review_required"})
                continue
            if source["coordinate_space"] != "xfa_page_top_left_pdf_points":
                unresolved.append({"template_path": source["template_path"], "reason": "unsupported_coordinate_space"})
                continue
            if (source["page_index"] is None or source["page_index"] < 0
                    or source["x1"] <= source["x0"] or source["y1"] <= source["y0"]
                    or source["page_width_points"] <= 0 or source["page_height_points"] <= 0
                    or source["x0"] < 0 or source["y0"] < 0
                    or source["x1"] > source["page_width_points"] + 0.5
                    or source["y1"] > source["page_height_points"] + 0.5
                    or source["css_pixels_per_pdf_point"] <= 0):
                unresolved.append({"template_path": source["template_path"], "reason": "invalid_bbox"})
                continue
            matches = catalog.execute(
                "SELECT instance_index FROM xfa_field_instances WHERE sha256=? "
                "AND template_path=? AND input_type IS ? AND coalesce(accessible_label,'')=? "
                "ORDER BY instance_index",
                (sha256, source["template_path"], source["input_type"],
                 str(source["accessible_label"] or "")),
            ).fetchall()
            if len(matches) != 1:
                unresolved.append({
                    "template_path": source["template_path"],
                    "reason": "catalog_xfa_identity_not_unique",
                    "match_count": len(matches),
                })
                continue
            staged.append((source, int(matches[0]["instance_index"])))
        if not staged:
            raise ValueError("no discovery geometry rows resolve uniquely to catalog XFA instances")
        for source, instance_index in staged:
            catalog.execute(
                "INSERT INTO xfa_rendered_geometry(sha256,template_path,instance_index,renderer,"
                "renderer_version,page_index,x0,y0,x1,y1,page_width_points,page_height_points,"
                "coordinate_space,css_pixels_per_pdf_point,pdfjs_field_id,source_label,"
                "input_pdf_sha256,extraction_method,evidence_json) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(sha256,template_path,instance_index,renderer,renderer_version) "
                "DO UPDATE SET page_index=excluded.page_index,x0=excluded.x0,y0=excluded.y0,"
                "x1=excluded.x1,y1=excluded.y1,page_width_points=excluded.page_width_points,"
                "page_height_points=excluded.page_height_points,coordinate_space=excluded.coordinate_space,"
                "css_pixels_per_pdf_point=excluded.css_pixels_per_pdf_point,"
                "pdfjs_field_id=excluded.pdfjs_field_id,source_label=excluded.source_label,"
                "input_pdf_sha256=excluded.input_pdf_sha256,extraction_method=excluded.extraction_method,"
                "evidence_json=excluded.evidence_json",
                (sha256, source["template_path"], instance_index, source["renderer"],
                 source["renderer_version"], source["page_index"], source["x0"], source["y0"],
                 source["x1"], source["y1"], source["page_width_points"], source["page_height_points"],
                 source["coordinate_space"], source["css_pixels_per_pdf_point"],
                 source["pdfjs_field_id"], source["source_label"], source["input_pdf_sha256"],
                 "pdfjs-xfa-discovery-promoted-v1", json.dumps({
                     "intake_extraction_method": source["extraction_method"],
                     "intake_evidence": json.loads(source["evidence_json"]),
                     "semantic_mapping_status": "review_required",
                 }, ensure_ascii=False, sort_keys=True)),
            )
    return {
        "contract_version": "1",
        "operation": "promote_intake_xfa_geometry",
        "status": "geometry_promoted_review_required",
        "sha256": sha256,
        "promoted_geometry_count": len(staged),
        "unresolved_geometry_count": len(unresolved),
        "unresolved_geometry": unresolved,
        "semantic_mapping_status": "review_required",
    }
