#!/usr/bin/env python3
"""Score imported bbox value regions against native widgets for one PDF SHA."""

import argparse
import json
import sqlite3


def _iou(a, b):
    width = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def _maximum_matching(candidates, widgets, threshold):
    edges = []
    for page_index, box, _ in candidates:
        edges.append([
            (widget_index, _iou(box, widget_box))
            for widget_index, (widget_page, widget_box, _) in enumerate(widgets)
            if page_index == widget_page and _iou(box, widget_box) >= threshold
        ])
    for matches in edges:
        matches.sort(key=lambda item: (-item[1], item[0]))
    owner = {}

    def augment(candidate_index, seen):
        for widget_index, _score in edges[candidate_index]:
            if widget_index in seen:
                continue
            seen.add(widget_index)
            if widget_index not in owner or augment(owner[widget_index], seen):
                owner[widget_index] = candidate_index
                return True
        return False

    for candidate_index in range(len(candidates)):
        augment(candidate_index, set())
    return owner


def score(database, sha256, threshold=0.5):
    con = sqlite3.connect(database)
    con.row_factory = sqlite3.Row
    try:
        candidates = []
        for row in con.execute(
            "SELECT page_index,x0,y0,x1,y1,candidate_json FROM static_layout_candidates "
            "WHERE source_sha256=? AND extractor_version='bbox-render-fields-v1' "
            "ORDER BY page_index,candidate_id", (sha256,),
        ):
            evidence = json.loads(row["candidate_json"])
            candidates.append((row["page_index"], (row["x0"], row["y0"], row["x1"], row["y1"]),
                               evidence.get("confidence")))
        widgets = []
        for row in con.execute(
            "SELECT page_index,canonical_x0,canonical_y0,canonical_x1,canonical_y1,field_type "
            "FROM widgets WHERE sha256=? ORDER BY page_index,widget_index", (sha256,),
        ):
            if None in row[1:5]:
                raise ValueError("widget lacks canonical top-left PDF-point geometry")
            widgets.append((row["page_index"], tuple(row[key] for key in (
                "canonical_x0", "canonical_y0", "canonical_x1", "canonical_y1",
            )), row["field_type"]))
    finally:
        con.close()
    if not candidates or not widgets:
        raise ValueError("both bbox candidates and native widgets are required to score this PDF")
    counts = {}
    for tier in ("sure", "likely", "review", "all"):
        selected = [candidate for candidate in candidates if tier == "all" or candidate[2] == tier]
        matches = _maximum_matching(selected, widgets, threshold)
        count = len(matches)
        counts[tier] = {
            "candidate_count": len(selected), "matched_candidates": count,
            "native_widget_count": len(widgets), "matched_native_widgets": count,
            "candidate_precision": round(count / len(selected), 6) if selected else None,
            "widget_recall": round(count / len(widgets), 6),
        }
    return {"schema": "cra.bbox-widget-score/1", "source_sha256": sha256,
            "extractor_version": "bbox-render-fields-v1", "criterion": "same page, maximum one-to-one IoU",
            "iou_threshold": threshold, "counts": counts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--iou", type=float, default=0.5)
    args = parser.parse_args()
    print(json.dumps(score(args.database, args.sha256, args.iou), sort_keys=True))


if __name__ == "__main__":
    main()
