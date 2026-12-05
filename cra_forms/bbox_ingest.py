"""Import bbox's machine-detected page fields as non-writable CRA candidates."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path
from typing import Any

from .db_writes import SQLITE_WRITE_LOCK
from .pdf_geometry import read_pdf_geometry


def _normalize_report(
    report: dict[str, Any], page_rows: list[sqlite3.Row],
    native_matches: dict[str, list[dict[str, Any]]] | None = None,
) -> tuple[list[tuple[int, dict[str, Any]]], list[dict[str, Any]]]:
    if not isinstance(report, dict) or not isinstance(report.get("pages"), list):
        raise ValueError("bbox field report must contain a pages array")
    dpi = report.get("dpi")
    if not isinstance(dpi, (int, float)) or not math.isfinite(dpi) or dpi <= 0:
        raise ValueError("bbox field report dpi must be a positive number")
    if len(report["pages"]) != len(page_rows):
        raise ValueError("bbox report page count does not match the pinned PDF")
    scale = 72.0 / float(dpi)
    normalized: list[tuple[int, dict[str, Any]]] = []
    rejected: list[dict[str, Any]] = []
    seen_pages: set[int] = set()
    for page_data in report["pages"]:
        if not isinstance(page_data, dict) or not isinstance(page_data.get("page"), int):
            raise ValueError("bbox pages must have a 1-based integer page number")
        page_no = page_data["page"]
        page_index = page_no - 1
        if page_index < 0 or page_index >= len(page_rows) or page_index in seen_pages:
            raise ValueError("bbox page numbers must be unique and cover the PDF")
        seen_pages.add(page_index)
        page = page_rows[page_index]
        if int(page["rotation"]) % 360:
            raise ValueError(f"page {page_no} is rotated; bbox upright coordinates need a rotation transform")
        fields = page_data.get("fields")
        if not isinstance(fields, list):
            raise ValueError(f"bbox page {page_no} fields must be an array")
        for field_index, field in enumerate(fields):
            if not isinstance(field, dict):
                raise ValueError(f"bbox page {page_no} field {field_index + 1} must be an object")
            box = field.get("box")
            if (not isinstance(box, list) or len(box) != 4
                    or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in box)):
                raise ValueError(f"bbox page {page_no} field {field_index + 1} has an invalid box")
            x0, y0, x1, y1 = (float(value) * scale for value in box)
            if x1 <= x0 or y1 <= y0:
                rejected.append({
                    "page": page_no, "field_index": field_index + 1,
                    "reason": "empty_box", "raw_box": box,
                    "confidence": field.get("confidence"),
                })
                continue
            if x0 < -1 or y0 < -1 or x1 > float(page["width"]) + 1 or y1 > float(page["height"]) + 1:
                raise ValueError(f"bbox page {page_no} field {field_index + 1} is outside the PDF page")
            kind = field.get("kind")
            confidence = field.get("confidence")
            if kind not in {"text", "tick"} or confidence not in {"sure", "likely", "review"}:
                raise ValueError(f"bbox page {page_no} field {field_index + 1} has unknown kind/confidence")
            label = field.get("label", "")
            if not isinstance(label, str):
                raise ValueError(f"bbox page {page_no} field {field_index + 1} label must be text")
            line_number, letter = field.get("line_number"), field.get("letter")
            if line_number is not None and not isinstance(line_number, str):
                raise ValueError("bbox line_number must be text or null")
            if letter is not None and not isinstance(letter, str):
                raise ValueError("bbox letter must be text or null")
            divider = field.get("decimal_divider")
            if divider is not None and (not isinstance(divider, (int, float)) or not math.isfinite(divider)):
                raise ValueError("bbox decimal_divider must be a finite number or null")
            comb = field.get("comb", [])
            if (not isinstance(comb, list)
                    or any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in comb)):
                raise ValueError("bbox comb dividers must be a list of finite numbers")
            if any(right <= left for left, right in zip(comb, comb[1:])):
                raise ValueError("bbox comb dividers must be strictly increasing")
            if any(value < float(box[0]) or value > float(box[2]) for value in comb):
                raise ValueError("bbox comb dividers must lie within the field's horizontal box")
            record = {
                "candidate_id": f"bbox:p{page_no:03d}:f{field_index + 1:04d}",
                "bbox_record_id": field.get("id"),
                "bbox": [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)],
                "coordinate_space": "page_top_left_pdf_points",
                "label": label,
                "nearby_text": label,
                "printed_identifier_candidates": [v for v in (line_number, letter) if v is not None],
                "value_type_guess": "boolean" if kind == "tick" else "unknown",
                "confidence": confidence,
                "kind": kind,
                "line_number": line_number,
                "line_number_from": field.get("line_number_from"),
                "letter": letter,
                "section": field.get("section"),
                "table": field.get("table"),
                "tick_label": field.get("tick_label"),
                "native_controls": (native_matches or {}).get(field.get("id"), []),
                "decimal_divider_px": divider,
                "decimal_divider_pdf_points": round(float(divider) * scale, 3) if divider is not None else None,
                "comb_dividers_px": comb,
                "comb_dividers_pdf_points": [round(float(value) * scale, 3) for value in comb],
                "bbox_dpi": float(dpi),
                "page_number": page_no,
                "status": "review_required",
                "writable": False,
            }
            normalized.append((page_index, record))
    if seen_pages != set(range(len(page_rows))):
        raise ValueError("bbox report must include every page, including pages with no detected fields")
    return normalized, rejected


def _link_native_widgets(
    connection: sqlite3.Connection,
    source_sha: str,
    candidates: list[tuple[int, dict[str, Any]]],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any] | None]:
    """Create a deterministic one-to-one geometry link when bbox supplied none."""
    widget_rows = connection.execute(
        "SELECT widget_index,field_name,field_type,page_index,canonical_x0,canonical_y0,"
        "canonical_x1,canonical_y1 FROM widgets WHERE sha256=? ORDER BY widget_index", (source_sha,),
    ).fetchall()
    if not widget_rows:
        return {}, None
    widgets = [{
        "widget_index": row["widget_index"], "field_name": row["field_name"],
        "field_type": row["field_type"], "page_index": row["page_index"],
        "bbox": tuple(row[key] for key in ("canonical_x0", "canonical_y0", "canonical_x1", "canonical_y1")),
    } for row in widget_rows]
    edges: list[list[tuple[int, float]]] = []
    for page_index, candidate in candidates:
        box = candidate["bbox"]
        matches = []
        for widget_index, widget in enumerate(widgets):
            if widget["page_index"] != page_index:
                continue
            target = widget["bbox"]
            width = max(0.0, min(box[2], target[2]) - max(box[0], target[0]))
            height = max(0.0, min(box[3], target[3]) - max(box[1], target[1]))
            intersection = width * height
            area_a = (box[2] - box[0]) * (box[3] - box[1])
            area_b = (target[2] - target[0]) * (target[3] - target[1])
            union = area_a + area_b - intersection
            iou = intersection / union if union > 0 else 0.0
            if iou >= 0.5:
                matches.append((widget_index, iou))
        edges.append(sorted(matches, key=lambda item: (-item[1], item[0])))
    owner: dict[int, int] = {}

    def augment(candidate_index: int, seen: set[int]) -> bool:
        for widget_index, _iou in edges[candidate_index]:
            if widget_index in seen:
                continue
            seen.add(widget_index)
            if widget_index not in owner or augment(owner[widget_index], seen):
                owner[widget_index] = candidate_index
                return True
        return False

    for candidate_index in range(len(candidates)):
        augment(candidate_index, set())
    by_candidate: dict[str, list[dict[str, Any]]] = {}
    controls: list[dict[str, Any]] = []
    taken: set[int] = set()
    for widget_index, candidate_index in sorted(owner.items()):
        widget, (page_index, candidate) = widgets[widget_index], candidates[candidate_index]
        iou = next(value for index, value in edges[candidate_index] if index == widget_index)
        link = {"widget_index": widget["widget_index"], "field_name": widget["field_name"],
                "field_type": widget["field_type"], "iou": round(iou, 4), "method": "same-page-iou>=0.5"}
        key = candidate.get("bbox_record_id") or candidate["candidate_id"]
        by_candidate.setdefault(key, []).append(link)
        controls.append({"control_index": widget["widget_index"], "field_name": widget["field_name"],
                         "field_type": widget["field_type"], "page": page_index + 1,
                         "match": "matched", "record": key, "iou": round(iou, 4)})
        taken.add(candidate_index)
    for widget_index, widget in enumerate(widgets):
        if widget_index not in owner:
            controls.append({"control_index": widget["widget_index"], "field_name": widget["field_name"],
                             "field_type": widget["field_type"], "page": widget["page_index"] + 1,
                             "match": "unmatched"})
    counts = {"controls": len(widgets), "matched": len(owner), "unmatched": len(widgets) - len(owner),
              "records": len(candidates), "records_with_no_control": len(candidates) - len(taken)}
    return by_candidate, {"counts": counts, "controls": controls}


def import_bbox_field_report(
    database: str | Path,
    pdf_path: str | Path,
    report_path: str | Path,
) -> dict[str, Any]:
    """Persist bbox output to ``static_layout_candidates`` without approving it.

    The report is tied to the exact PDF by SHA-256. All confidence tiers are
    retained for review; no candidate is made writable or promoted to a semantic
    field. Coordinates are converted from bbox's pixel space to page points.
    """
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    return _import_bbox_report(database, pdf_path, report)


def import_bbox_handoff(
    database: str | Path,
    pdf_path: str | Path,
    handoff_dir: str | Path,
) -> dict[str, Any]:
    """Import bbox's fields, trees, native-control links, and provenance bundle."""
    directory = Path(handoff_dir)
    provenance = json.loads((directory / "PROVENANCE.json").read_text(encoding="utf-8"))
    match_report = json.loads((directory / "match.json").read_text(encoding="utf-8"))
    pdf_bytes = Path(pdf_path).read_bytes()
    source_sha = hashlib.sha256(pdf_bytes).hexdigest()
    if provenance.get("source_sha256") != source_sha:
        raise ValueError("bbox handoff source SHA-256 does not match the supplied PDF")
    if "300 dpi" not in provenance.get("coordinates", ""):
        raise ValueError("bbox handoff coordinate scale is not identified as 300 DPI")
    files = sorted(directory.glob("p*.fields.json"),
                   key=lambda path: int(re.search(r"p(\d+)\.fields\.json$", path.name).group(1)))
    if not files:
        raise ValueError("bbox handoff has no pN.fields.json files")
    pages: list[dict[str, Any]] = []
    trees: dict[int, dict[str, Any]] = {}
    record_ids: set[str] = set()
    for field_file in files:
        page_no = int(re.search(r"p(\d+)\.fields\.json$", field_file.name).group(1))
        page_data = json.loads(field_file.read_text(encoding="utf-8"))
        if page_data.get("page") != page_no:
            raise ValueError(f"bbox handoff page mismatch in {field_file.name}")
        for field in page_data.get("fields", []):
            record_id = field.get("id") if isinstance(field, dict) else None
            if not isinstance(record_id, str) or record_id in record_ids:
                raise ValueError("bbox handoff field IDs must be present and unique")
            record_ids.add(record_id)
        pages.append(page_data)
        tree_path = directory / f"p{page_no}.tree.json"
        if tree_path.exists():
            trees[page_no] = json.loads(tree_path.read_text(encoding="utf-8"))
    report = {"form": Path(provenance.get("source_pdf", Path(pdf_path).name)).stem,
              "dpi": 300, "made_with": "bbox pN.doc.json render fields", "pages": pages}
    native_matches: dict[str, list[dict[str, Any]]] = {}
    for control in match_report.get("controls", []):
        if control.get("match") != "matched":
            continue
        record_id = control.get("record")
        if not isinstance(record_id, str) or record_id not in record_ids:
            raise ValueError("bbox native-control match is missing its bbox record ID")
        native_matches.setdefault(record_id, []).append({
            "widget_index": control.get("control_index"), "field_name": control.get("field_name"),
            "field_type": control.get("field_type"), "tooltip": control.get("tooltip"),
            "iou": control.get("iou"), "kind_agrees": control.get("kind_agrees"),
        })
    return _import_bbox_report(database, pdf_path, report, provenance=provenance,
                              trees=trees, native_matches=native_matches,
                              match_report=match_report)


def _import_bbox_report(
    database: str | Path,
    pdf_path: str | Path,
    report: dict[str, Any],
    *, provenance: dict[str, Any] | None = None,
    trees: dict[int, dict[str, Any]] | None = None,
    native_matches: dict[str, list[dict[str, Any]]] | None = None,
    match_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    pdf_bytes = Path(pdf_path).read_bytes()
    if not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("bbox import source must be a PDF")
    source_sha = hashlib.sha256(pdf_bytes).hexdigest()
    if not isinstance(report, dict) or not isinstance(report.get("form"), str):
        raise ValueError("bbox report must identify its form")
    if report.get("made_with") != "bbox pN.doc.json render fields":
        raise ValueError("unrecognized bbox field report producer")
    version = "bbox-render-fields-v1"
    con = sqlite3.connect(database, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        artifact = con.execute("SELECT page_count FROM artifacts WHERE sha256=?", (source_sha,)).fetchone()
        catalogued_source = artifact is not None
        if catalogued_source:
            page_rows = con.execute(
                "SELECT page_index,width,height,rotation FROM pages WHERE sha256=? ORDER BY page_index", (source_sha,),
            ).fetchall()
            if len(page_rows) != artifact["page_count"]:
                raise ValueError("catalog page geometry is incomplete for this PDF")
        else:
            page_rows = [{
                "page_index": page.page_index, "width": page.width,
                "height": page.height, "rotation": page.rotation,
            } for page in read_pdf_geometry(pdf_bytes)]
            # bbox's widget assignments cannot be verified against the CRA
            # catalog until this exact PDF has native-widget catalog data.
            native_matches = {}
        candidates, rejected = _normalize_report(report, page_rows, native_matches)
        if catalogued_source and match_report is None and native_matches is None:
            native_matches, match_report = _link_native_widgets(con, source_sha, candidates)
            for _page_index, candidate in candidates:
                key = candidate.get("bbox_record_id") or candidate["candidate_id"]
                candidate["native_controls"] = native_matches.get(key, [])
        if trees and len(trees) != len(page_rows):
            raise ValueError("bbox handoff page trees do not cover every source page")
        native_matches_verified = catalogued_source
        if provenance is not None and provenance.get("source_sha256") != source_sha:
            raise ValueError("bbox handoff provenance is not pinned to the supplied PDF")
        for page_no, tree in (trees or {}).items():
            if not isinstance(tree, dict):
                raise ValueError(f"bbox page {page_no} tree must be an object")
        if match_report and catalogued_source:
            for control in match_report.get("controls", []):
                if control.get("match") != "matched":
                    continue
                widget = con.execute(
                    "SELECT page_index,field_name FROM widgets WHERE sha256=? AND widget_index=?",
                    (source_sha, control.get("control_index")),
                ).fetchone()
                if (widget is None or widget["page_index"] != control.get("page", 0) - 1
                        or widget["field_name"] != control.get("field_name")):
                    raise ValueError("bbox native-control link does not resolve to the pinned PDF widget")
        elif match_report:
            for control in match_report.get("controls", []):
                if control.get("match") != "matched":
                    continue
                record_id = control.get("record")
                if not isinstance(record_id, str) or record_id not in {
                    candidate.get("bbox_record_id") for _, candidate in candidates
                }:
                    raise ValueError("bbox native-control match is missing its bbox record ID")
        rendered_pages = [dict(row) for row in page_rows]
        summary = {
            "schema": "cra.bbox-import/1", "form": report["form"], "source_sha256": source_sha,
            "source_file": Path(pdf_path).name, "bbox_producer": report["made_with"],
            "dpi": report["dpi"], "page_count": len(page_rows),
            "confidence_counts": {tier: sum(row["confidence"] == tier for _, row in candidates)
                                  for tier in ("sure", "likely", "review")},
            "rejected_candidates": rejected,
            "rejected_candidate_count": len(rejected),
            "bbox_provenance": provenance,
            "native_match_counts": (match_report or {}).get("counts") if native_matches_verified else None,
            "bbox_reported_native_match_counts_unverified": (
                (match_report or {}).get("counts") if not native_matches_verified else None
            ),
            "native_match_report": match_report,
            "import_status": "review_required", "writable": False,
            "source_pages": rendered_pages,
        }
        serialized = json.dumps(summary, ensure_ascii=False, sort_keys=True)
        with SQLITE_WRITE_LOCK, con:
            active = con.execute(
                "SELECT count(*) FROM static_layout_mapping_overrides "
                "WHERE source_sha256=? AND extractor_version=? AND active=1", (source_sha, version),
            ).fetchone()[0]
            if active:
                raise ValueError("cannot replace bbox candidates while reviewed mappings depend on them")
            con.execute(
                "INSERT INTO static_layout_runs(source_sha256,extractor_version,page_count,candidate_count,"
                "mapping_status,report_json) VALUES (?,?,?,?,'review_required',?) "
                "ON CONFLICT(source_sha256,extractor_version) DO UPDATE SET page_count=excluded.page_count,"
                "candidate_count=excluded.candidate_count,mapping_status=excluded.mapping_status,"
                "report_json=excluded.report_json,created_at=CURRENT_TIMESTAMP",
                (source_sha, version, len(page_rows), len(candidates), serialized),
            )
            con.execute(
                "CREATE TABLE IF NOT EXISTS bbox_page_layouts ("
                "source_sha256 TEXT NOT NULL, extractor_version TEXT NOT NULL, "
                "page_index INTEGER NOT NULL CHECK(page_index >= 0), coordinate_space TEXT NOT NULL, "
                "layout_json TEXT NOT NULL, provenance_json TEXT NOT NULL, "
                "PRIMARY KEY(source_sha256,extractor_version,page_index), "
                "FOREIGN KEY(source_sha256,extractor_version) REFERENCES "
                "static_layout_runs(source_sha256,extractor_version) ON DELETE CASCADE)"
            )
            con.execute(
                "DELETE FROM bbox_page_layouts WHERE source_sha256=? AND extractor_version=?",
                (source_sha, version),
            )
            con.executemany(
                "INSERT INTO bbox_page_layouts(source_sha256,extractor_version,page_index,coordinate_space,"
                "layout_json,provenance_json) VALUES (?,?,?,?,?,?)",
                [(source_sha, version, page_no - 1, "page_top_left_pixels_300dpi",
                  json.dumps(tree, ensure_ascii=False, sort_keys=True),
                  json.dumps(provenance or {}, ensure_ascii=False, sort_keys=True))
                 for page_no, tree in sorted((trees or {}).items())],
            )
            con.execute(
                "DELETE FROM static_layout_candidates WHERE source_sha256=? AND extractor_version=?",
                (source_sha, version),
            )
            con.executemany(
                "INSERT INTO static_layout_candidates(source_sha256,extractor_version,page_index,candidate_id,"
                "x0,y0,x1,y1,coordinate_space,label_text_candidate,nearby_text,"
                "printed_identifier_candidates_json,value_type_guess,review_status,writable,candidate_json) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'review_required',0,?)",
                [(source_sha, version, page_index, item["candidate_id"], *item["bbox"],
                  item["coordinate_space"], item["label"], item["nearby_text"],
                  json.dumps(item["printed_identifier_candidates"], ensure_ascii=False),
                  item["value_type_guess"], json.dumps(item, ensure_ascii=False, sort_keys=True))
                 for page_index, item in candidates],
            )
        return {"source_sha256": source_sha, "extractor_version": version,
                "page_count": len(page_rows), "candidate_count": len(candidates),
                "rejected_candidate_count": len(rejected),
                "page_layout_count": len(trees or {}),
                "native_match_counts": (match_report or {}).get("counts") if native_matches_verified else None,
                "bbox_reported_native_match_counts_unverified": (
                    (match_report or {}).get("counts") if not native_matches_verified else None
                ),
                "confidence_counts": summary["confidence_counts"], "review_status": "review_required",
                "writable": False}
    finally:
        con.close()
