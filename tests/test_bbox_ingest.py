import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

from cra_forms.bbox_ingest import _normalize_report, import_bbox_field_report, import_bbox_handoff


def _page(width=612.0, height=792.0, rotation=0):
    return {"page_index": 0, "width": width, "height": height, "rotation": rotation}


def _report():
    return {
        "form": "sample-fill-25e", "dpi": 300,
        "made_with": "bbox pN.doc.json render fields",
        "pages": [{"page": 1, "fields": [{
            "box": [100, 200, 500, 260], "kind": "text", "confidence": "sure",
            "label": "Taxable income", "line_number": "001", "line_number_from": "same line",
            "letter": None, "decimal_divider": 450,
        }, {
            "box": [600, 200, 620, 220], "kind": "tick", "confidence": "review",
            "label": "Yes", "line_number": None, "line_number_from": None,
            "letter": None, "decimal_divider": None,
        }]}],
    }


def _write_pdf(path):
    pdf = canvas.Canvas(str(path), pagesize=(612, 792))
    pdf.drawString(72, 720, "Synthetic CRA layout")
    pdf.showPage()
    pdf.save()


def test_bbox_records_convert_pixels_to_pdf_points_and_preserve_provenance():
    candidates, rejected = _normalize_report(_report(), [_page()])
    assert rejected == []
    assert candidates[0][0] == 0
    field = candidates[0][1]
    assert field["bbox"] == [24.0, 48.0, 120.0, 62.4]
    assert field["decimal_divider_pdf_points"] == 108.0
    assert field["printed_identifier_candidates"] == ["001"]
    assert field["confidence"] == "sure"
    assert field["writable"] is False
    assert candidates[1][1]["value_type_guess"] == "boolean"
    assert candidates[1][1]["status"] == "review_required"


def test_bbox_import_records_degenerate_boxes_as_rejected_evidence():
    report = _report()
    report["pages"][0]["fields"][0]["box"] = [100, 200, 100, 260]
    candidates, rejected = _normalize_report(report, [_page()])
    assert len(candidates) == 1
    assert rejected == [{
        "page": 1, "field_index": 1, "reason": "empty_box",
        "raw_box": [100, 200, 100, 260], "confidence": "sure",
    }]


@pytest.mark.parametrize("mutation", [
    lambda report: report.update(dpi=0),
    lambda report: report["pages"][0]["fields"][0].update(box=[-100, 0, 0, 1]),
    lambda report: report["pages"][0]["fields"][0].update(confidence="approved"),
])
def test_bbox_records_reject_invalid_scale_geometry_or_confidence(mutation):
    report = _report()
    mutation(report)
    with pytest.raises(ValueError):
        _normalize_report(report, [_page()])


def test_bbox_import_persists_candidates_as_non_writable(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.7\nfixture")
    report_path = tmp_path / "fields.json"
    report_path.write_text(json.dumps(_report()), encoding="utf-8")
    database = tmp_path / "catalog.sqlite"
    schema = Path(__file__).parents[1] / "cra_forms" / "schema.sql"
    with sqlite3.connect(database) as con:
        con.executescript(schema.read_text(encoding="utf-8"))
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        con.execute("INSERT INTO forms(form_id,family,role) VALUES ('sample','T2','schedule')")
        con.execute("INSERT INTO editions(edition_id,form_id,applicability) VALUES ('sample-edition','sample','2025')")
        con.execute(
            "INSERT INTO artifacts(sha256,edition_id,source_url,language,byte_size,media_type,"
            "resource_kind,has_xfa,page_count,field_count,widget_count) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (digest, "sample-edition", "https://example.test/sample.pdf", "en", pdf.stat().st_size,
             "application/pdf", "fillable_pdf_candidate", 0, 1, 0, 0),
        )
        con.execute(
            "INSERT INTO pages(sha256,page_index,width,height,rotation,text_content,text_status,"
            "media_x0,media_y0,media_x1,media_y1,crop_x0,crop_y0,crop_x1,crop_y1) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (digest, 0, 612, 792, 0, "", "not_extracted", 0, 0, 612, 792, 0, 0, 612, 792),
        )
        con.execute(
            "INSERT INTO widgets(sha256,widget_index,field_name,field_type,page_index,x0,y0,x1,y1,"
            "canonical_x0,canonical_y0,canonical_x1,canonical_y1) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (digest, 0, "line001", "/Tx", 0, 24, 730, 120, 744, 24, 48, 120, 62),
        )
    result = import_bbox_field_report(database, pdf, report_path)
    assert result["candidate_count"] == 2
    assert result["confidence_counts"] == {"sure": 1, "likely": 0, "review": 1}
    assert result["native_match_counts"]["matched"] == 1
    with sqlite3.connect(database) as con:
        rows = con.execute(
            "SELECT x0,y0,x1,y1,review_status,writable,candidate_json "
            "FROM static_layout_candidates ORDER BY candidate_id",
        ).fetchall()
    assert len(rows) == 2
    assert all(row[4] == "review_required" and row[5] == 0 for row in rows)
    text_candidate = json.loads(rows[0][6])
    assert text_candidate["confidence"] == "sure"
    assert text_candidate["native_controls"][0]["field_name"] == "line001"


def test_bbox_import_reads_geometry_for_unpinned_source(tmp_path):
    pdf = tmp_path / "sample.pdf"
    _write_pdf(pdf)
    report = tmp_path / "fields.json"
    report.write_text(json.dumps(_report()), encoding="utf-8")
    database = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database) as con:
        con.executescript((Path(__file__).parents[1] / "cra_forms" / "schema.sql").read_text())
    result = import_bbox_field_report(database, pdf, report)
    assert result["candidate_count"] == 2
    assert result["native_match_counts"] is None
    assert result["bbox_reported_native_match_counts_unverified"] is None


def test_bbox_handoff_persists_page_tree_and_exact_native_widget_link(tmp_path):
    pdf = tmp_path / "t2-fill-26e.pdf"
    pdf.write_bytes(b"%PDF-1.7\nfixture")
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    handoff = tmp_path / "handoff"
    handoff.mkdir()
    record = _report()["pages"][0]["fields"][0]
    record.update({"id": "p1-0", "section": "Income", "table": {"row": "1", "column": "A"}})
    (handoff / "PROVENANCE.json").write_text(json.dumps({
        "source_pdf": pdf.name, "source_sha256": digest,
        "coordinates": "page pixels at 300 dpi, top-left origin",
    }), encoding="utf-8")
    (handoff / "match.json").write_text(json.dumps({
        "counts": {"controls": 1, "matched": 1},
        "controls": [{"control_index": 0, "field_name": "field1", "field_type": "Text",
                      "tooltip": "Line 001", "page": 1, "match": "matched", "record": "p1-0",
                      "iou": 0.9, "confidence": "sure", "kind_agrees": True}],
    }), encoding="utf-8")
    (handoff / "p1.fields.json").write_text(json.dumps({"page": 1, "fields": [record]}), encoding="utf-8")
    (handoff / "p1.tree.json").write_text(json.dumps({"role": "document", "children": []}), encoding="utf-8")
    database = tmp_path / "catalog.sqlite"
    schema = Path(__file__).parents[1] / "cra_forms" / "schema.sql"
    with sqlite3.connect(database) as con:
        con.executescript(schema.read_text(encoding="utf-8"))
        con.execute("INSERT INTO forms(form_id,family,role) VALUES ('sample','T2','schedule')")
        con.execute("INSERT INTO editions(edition_id,form_id,applicability) VALUES ('sample-edition','sample','2025')")
        con.execute(
            "INSERT INTO artifacts(sha256,edition_id,source_url,language,byte_size,media_type,"
            "resource_kind,has_xfa,page_count,field_count,widget_count) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (digest, "sample-edition", "https://example.test/sample.pdf", "en", pdf.stat().st_size,
             "application/pdf", "fillable_pdf_candidate", 0, 1, 1, 1),
        )
        con.execute(
            "INSERT INTO pages(sha256,page_index,width,height,rotation,text_content,text_status,"
            "media_x0,media_y0,media_x1,media_y1,crop_x0,crop_y0,crop_x1,crop_y1) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (digest, 0, 612, 792, 0, "", "not_extracted", 0, 0, 612, 792, 0, 0, 612, 792),
        )
        con.execute(
            "INSERT INTO widgets(sha256,widget_index,field_name,field_type,page_index,x0,y0,x1,y1,"
            "coordinate_space,canonical_x0,canonical_y0,canonical_x1,canonical_y1) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (digest, 0, "field1", "Text", 0, 24, 730, 120, 744, "pdf_user_space_bottom_left_points",
             24, 48, 120, 62),
        )
    result = import_bbox_handoff(database, pdf, handoff)
    assert result["candidate_count"] == 1
    assert result["page_layout_count"] == 1
    assert result["native_match_counts"] == {"controls": 1, "matched": 1}
    with sqlite3.connect(database) as con:
        tree = con.execute("SELECT layout_json FROM bbox_page_layouts").fetchone()[0]
        candidate = json.loads(con.execute("SELECT candidate_json FROM static_layout_candidates").fetchone()[0])
    assert json.loads(tree) == {"role": "document", "children": []}
    assert candidate["section"] == "Income"
    assert candidate["native_controls"][0]["field_name"] == "field1"
