from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import subprocess
import sys
from io import BytesIO
from pathlib import Path

from jsonschema import validate
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
import pytest
from PIL import Image

from cra_forms.ingest import ingest_pdf
from cra_forms import generic_intake
from cra_forms import __main__ as cra_cli
from cra_forms import static_discovery as static_discovery_module
from cra_forms.generic_intake import load_intake_ocr_spans
from cra_forms.pdf_raster import render_pdf_raster
from cra_forms.static_discovery import (
    EXTRACTOR_VERSION, _suggest_identifier_cell_pairs, discover_static_layout,
    persist_static_layout_discovery,
)
from cra_forms.static_runtime import _static_mapping_sha256, fill_static_form, read_static_form

ROOT = Path(__file__).resolve().parents[1]
READ_RESULT_SCHEMA = json.loads(
    (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
)
FILL_RESULT_SCHEMA = json.loads(
    (ROOT / "specs/schemas/fill-result.schema.json").read_text(encoding="utf-8")
)


def _vector_fixture_pdf(*, text=(), rectangles=(), lines=()) -> bytes:
    page_width, page_height = 612, 792
    output = BytesIO()
    document = canvas.Canvas(output, pagesize=(page_width, page_height), invariant=1)
    document.setFont("Helvetica", 11)
    for x, top_baseline, value in text:
        for line_number, line in enumerate(value.splitlines()):
            document.drawString(x, page_height - top_baseline - line_number * 14.4, line)
    document.setLineWidth(0.5)
    for x0, top, x1, bottom in rectangles:
        document.rect(x0, page_height - bottom, x1 - x0, bottom - top, stroke=1, fill=0)
    for (x0, y0), (x1, y1) in lines:
        document.line(x0, page_height - y0, x1, page_height - y1)
    document.save()
    return output.getvalue()


def _rasterize_pdf(pdf_bytes: bytes, *, scale: float = 2.0) -> bytes:
    raster = render_pdf_raster(pdf_bytes, 0, scale=scale)
    image = Image.frombytes("L", (raster.pixel_width, raster.pixel_height), raster.grayscale)
    png = BytesIO()
    image.save(png, format="PNG")
    output = BytesIO()
    document = canvas.Canvas(output, pagesize=(raster.width_points, raster.height_points), invariant=1)
    document.drawImage(ImageReader(BytesIO(png.getvalue())), 0, 0,
                       width=raster.width_points, height=raster.height_points)
    document.save()
    return output.getvalue()


def _fixture_pdf() -> bytes:
    return _vector_fixture_pdf(
        text=[(30, 98, "Net income on line 23600"),
              (30, 145, "Tax credit from line 12000"),
              (320, 176, "printed")],
        rectangles=[(200, 83, 280, 107), (300, 160, 380, 184)],
        lines=[((400, 130), (480, 130)), ((480, 130), (480, 154)),
               ((480, 154), (400, 154)), ((400, 154), (400, 130))],
    )


def _three_sided_cell_pdf() -> bytes:
    return _vector_fixture_pdf(
        text=[(30, 98, "Net income on line 23600")],
        lines=[((200, 83), (200, 107)), ((280, 83), (280, 107)), ((200, 83), (280, 83))],
    )


def _full_page_raster_pdf() -> bytes:
    one_pixel_png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
        "pKcAAAAASUVORK5CYII="
    )
    output = BytesIO()
    document = canvas.Canvas(output, pagesize=(612, 792), invariant=1)
    document.drawImage(ImageReader(BytesIO(one_pixel_png)), 0, 0, width=612, height=792)
    document.save()
    return output.getvalue()


def _rasterized_cell_pdf() -> bytes:
    return _rasterize_pdf(_vector_fixture_pdf(
        text=[(30, 98, "Net income on line 23600")],
        rectangles=[(200, 83, 280, 107)],
    ))


def _two_rasterized_cells_pdf() -> bytes:
    return _rasterize_pdf(_vector_fixture_pdf(
        rectangles=[(120, 140, 190, 164), (300, 240, 390, 266)],
    ))


def _rasterized_table_grid_pdf(angle_degrees: float = 0) -> bytes:
    output = BytesIO()
    document = canvas.Canvas(output, pagesize=(612, 792), invariant=1)
    document.setLineWidth(0.5)
    center_x, center_y = 270, 632
    document.translate(center_x, center_y)
    document.rotate(-angle_degrees)
    for x in (120, 220, 320, 420):
        document.line(x - center_x, 20, x - center_x, -20)
    for y in (140, 160, 180):
        document.line(120 - center_x, 792 - y - center_y, 420 - center_x, 792 - y - center_y)
    document.save()
    return _rasterize_pdf(output.getvalue())


def _near_duplicate_open_cell_pdf() -> bytes:
    return _vector_fixture_pdf(
        rectangles=[(200, 83, 280, 107)],
        lines=[((200.2, 83.2), (200.2, 107)), ((280.2, 83.2), (280.2, 107)),
               ((200.2, 83.2), (280.2, 83.2))],
    )


def _percentage_cell_pdf() -> bytes:
    return _vector_fixture_pdf(
        text=[(30, 98, "Tax credit rate 15% on line 12345")],
        rectangles=[(260, 83, 340, 107)],
    )


def _short_box_identifier_pdf(label: str) -> bytes:
    return _vector_fixture_pdf(text=[(30, 98, label)], rectangles=[(250, 83, 340, 107)])


def _address_number_cell_pdf() -> bytes:
    return _vector_fixture_pdf(
        text=[(30, 210, "Mailing address (apartment - number, street)")],
        rectangles=[(315, 201, 450, 212)],
    )


def test_discover_static_layout_emits_unwritable_review_candidates():
    report = discover_static_layout(_fixture_pdf())
    schema = Path(__file__).resolve().parents[1] / "cra_forms/schemas/static-layout-discovery.schema.json"
    validate(report, json.loads(schema.read_text(encoding="utf-8")))
    assert report["operation"] == "discover_static_layout"
    assert report["contract_version"] == "8"
    assert report["candidate_count"] == 2
    assert report["identifier_cell_suggestion_count"] >= 1
    assert report["semantic_mapping_created"] is False
    assert any(c["bbox"] == [400.0, 130.0, 480.0, 154.0]
               for c in report["pages"][0]["candidates"])
    candidate = next(c for c in report["pages"][0]["candidates"]
                     if c["bbox"] == [200.0, 83.0, 280.0, 107.0])
    assert candidate["bbox"] == [200.0, 83.0, 280.0, 107.0]
    assert candidate["boundary_status"] == "closed"
    assert candidate["label_text_candidate"] == "Net income on line 23600"
    assert candidate["label_bbox_candidate"] is not None
    assert candidate["label_bbox_candidate"][0] < candidate["label_bbox_candidate"][2]
    assert candidate["printed_identifier_candidates"] == ["23600"]
    assert candidate["value_type_guess"] == "decimal"
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False
    suggestion = next(item for page in report["pages"]
                      for item in page["identifier_cell_suggestions"]
                      if item["printed_identifier"] == "23600")
    assert suggestion["candidate_id"] == candidate["candidate_id"]
    assert suggestion["review_status"] == "review_required"
    assert suggestion["writable"] is False


def test_skew_estimation_is_skipped_for_vector_only_pages(monkeypatch):
    def unexpected_skew_estimation(_page):
        raise AssertionError("skew estimation should be limited to scanned pages")

    monkeypatch.setattr(
        static_discovery_module, "_estimate_raster_skew", unexpected_skew_estimation,
    )

    report = discover_static_layout(_fixture_pdf())

    assert report["candidate_count"] == 2


def test_discovery_finds_three_sided_vector_cell_as_review_only_candidate():
    report = discover_static_layout(_three_sided_cell_pdf())
    schema = Path(__file__).resolve().parents[1] / "cra_forms/schemas/static-layout-discovery.schema.json"
    validate(report, json.loads(schema.read_text(encoding="utf-8")))
    candidate = next(
        item for page in report["pages"] for item in page["candidates"]
        if item["bbox"] == [200.0, 83.0, 280.0, 107.0]
    )
    assert candidate["boundary_status"] == "open_three_sided"
    assert candidate["printed_identifier_candidates"] == ["23600"]
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False


def test_discovery_marks_full_page_raster_as_requiring_ocr():
    report = discover_static_layout(_full_page_raster_pdf())
    page = report["pages"][0]
    assert page["raster_image_count"] == 1
    assert page["raster_image_bboxes"] == [[0.0, 0.0, 612.0, 792.0]]
    assert page["raster_layout_status"] == "full_page_image_requires_ocr"
    assert page["candidate_count"] == 0


def test_discovery_finds_closed_answer_cell_in_full_page_raster():
    report = discover_static_layout(_rasterized_cell_pdf())
    schema = ROOT / "cra_forms/schemas/static-layout-discovery.schema.json"
    validate(report, json.loads(schema.read_text(encoding="utf-8")))
    page = report["pages"][0]
    assert page["raster_layout_status"] == "raster_cells_detected"
    candidates = page["candidates"]
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["boundary_status"] == "raster_closed"
    assert candidate["bbox"] == pytest.approx([200, 83, 280, 107], abs=1)
    assert candidate["label_text_candidate"] == ""
    assert candidate["value_type_guess"] == "unknown"
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False


def test_raster_run_detection_finds_multiple_cells_in_page_order():
    report = discover_static_layout(_two_rasterized_cells_pdf())
    page = report["pages"][0]

    assert page["raster_layout_status"] == "raster_cells_detected"
    assert [candidate["boundary_status"] for candidate in page["candidates"]] == [
        "raster_closed", "raster_closed",
    ]
    assert [candidate["bbox"] for candidate in page["candidates"]] == [
        pytest.approx([120, 140, 190, 164], abs=1),
        pytest.approx([300, 240, 390, 266], abs=1),
    ]
    assert all(candidate["review_status"] == "review_required"
               and candidate["writable"] is False for candidate in page["candidates"])


def test_raster_run_detection_splits_continuous_table_rules_into_cells():
    report = discover_static_layout(_rasterized_table_grid_pdf())
    page = report["pages"][0]

    assert page["raster_layout_status"] == "raster_cells_detected"
    assert [candidate["bbox"] for candidate in page["candidates"]] == [
        pytest.approx([120, 140, 220, 160], abs=1),
        pytest.approx([220, 140, 320, 160], abs=1),
        pytest.approx([320, 140, 420, 160], abs=1),
        pytest.approx([120, 160, 220, 180], abs=1),
        pytest.approx([220, 160, 320, 180], abs=1),
        pytest.approx([320, 160, 420, 180], abs=1),
    ]
    assert all(candidate["boundary_status"] == "raster_closed"
               and candidate["review_status"] == "review_required"
               and candidate["writable"] is False for candidate in page["candidates"])


@pytest.mark.parametrize("angle", [-0.5, -0.25, 0.25, 0.5])
def test_raster_skew_estimation_recovers_cells_and_maps_boxes_back(angle):
    report = discover_static_layout(_rasterized_table_grid_pdf(angle))
    page = report["pages"][0]

    assert len(page["candidates"]) == 6
    boxes = [candidate["bbox"] for candidate in page["candidates"]]
    assert all(98 <= box[2] - box[0] <= 102 for box in boxes)
    assert all(18 <= box[3] - box[1] <= 22 for box in boxes)
    assert all(candidate["boundary_status"] == "raster_closed"
               and candidate["review_status"] == "review_required"
               and candidate["writable"] is False for candidate in page["candidates"])


@pytest.mark.parametrize(("filename", "expected_count"), [
    ("t1csb-93e.pdf", 118),
    ("t1csb-93f.pdf", 103),
])
def test_archived_bilingual_cra_scan_recovers_real_raster_cells(filename, expected_count):
    pdf_path = ROOT / "tests/fixtures/cra/t1csb" / filename
    payload = pdf_path.read_bytes()
    metadata = json.loads((pdf_path.parent / "metadata.json").read_text(encoding="utf-8"))
    source = next(item for item in metadata["documents"] if item["path"] == filename)
    assert hashlib.sha256(payload).hexdigest() == source["sha256"]

    report = discover_static_layout(payload)

    assert report["extractor_version"] == EXTRACTOR_VERSION
    assert report["page_count"] == 2
    assert report["candidate_count"] == expected_count
    first_page = report["pages"][0]
    assert first_page["candidate_count"] == expected_count
    assert report["pages"][1]["candidate_count"] == 0
    assert all(
        candidate["review_status"] == "review_required"
        and candidate["writable"] is False
        and candidate["boundary_status"] == "raster_closed"
        for candidate in first_page["candidates"]
    )


def test_raster_candidate_uses_persisted_ocr_label_with_explicit_provenance():
    ocr_spans = {
        0: [{
            "bbox": [30, 86, 185, 102],
            "text": "Net income on line 23600",
            "extraction_method": "tesseract_ocr",
        }],
    }
    report = discover_static_layout(
        _rasterized_cell_pdf(), additional_text_spans_by_page=ocr_spans,
    )
    schema = ROOT / "cra_forms/schemas/static-layout-discovery.schema.json"
    validate(report, json.loads(schema.read_text(encoding="utf-8")))
    candidate = report["pages"][0]["candidates"][0]
    assert candidate["boundary_status"] == "raster_closed"
    assert candidate["label_text_candidate"] == "Net income on line 23600"
    assert candidate["label_bbox_candidate"] == [30.0, 86.0, 185.0, 102.0]
    assert candidate["printed_identifier_candidates"] == ["23600"]
    assert candidate["label_evidence_methods"] == ["tesseract_ocr"]
    assert candidate["value_type_guess"] == "decimal"
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False


def test_ocr_bounding_boxes_keep_neighboring_raster_cells_separate():
    ocr_spans = {
        0: [
            {
                "bbox": [20, 145, 110, 160],
                "text": "Net income on line 23600",
                "extraction_method": "tesseract_ocr",
            },
            {
                "bbox": [200, 245, 290, 260],
                "text": "Taxable income on line 15000",
                "extraction_method": "tesseract_ocr",
            },
        ],
    }

    report = discover_static_layout(
        _two_rasterized_cells_pdf(), additional_text_spans_by_page=ocr_spans,
    )

    candidates = report["pages"][0]["candidates"]
    expected_bboxes = ([120, 140, 190, 164], [300, 240, 390, 266])
    assert all(actual == pytest.approx(expected, abs=0.5)
               for actual, expected in zip(
                   (candidate["bbox"] for candidate in candidates), expected_bboxes,
               ))
    assert [candidate["label_text_candidate"] for candidate in candidates] == [
        "Net income on line 23600",
        "Taxable income on line 15000",
    ]
    assert [candidate["label_bbox_candidate"] for candidate in candidates] == [
        [20.0, 145.0, 110.0, 160.0],
        [200.0, 245.0, 290.0, 260.0],
    ]
    assert [candidate["printed_identifier_candidates"] for candidate in candidates] == [
        ["23600"], ["15000"],
    ]
    assert all(candidate["label_evidence_methods"] == ["tesseract_ocr"]
               and candidate["writable"] is False for candidate in candidates)


def test_ocr_bounding_boxes_select_nearest_label_for_same_row_cells():
    pdf_bytes = _rasterize_pdf(_vector_fixture_pdf(
        rectangles=[(120, 140, 190, 164), (350, 140, 420, 164)],
    ))
    ocr_spans = {
        0: [
            {"bbox": [20, 145, 55, 160], "text": "Net income",
             "extraction_method": "tesseract_ocr"},
            {"bbox": [58, 145, 105, 160], "text": "line 23600",
             "extraction_method": "tesseract_ocr"},
            {"bbox": [220, 145, 275, 160], "text": "Taxable income",
             "extraction_method": "tesseract_ocr"},
            {"bbox": [278, 145, 320, 160], "text": "line 15000",
             "extraction_method": "tesseract_ocr"},
        ],
    }

    report = discover_static_layout(pdf_bytes, additional_text_spans_by_page=ocr_spans)

    candidates = report["pages"][0]["candidates"]
    assert len(candidates) == 2
    assert candidates[0]["label_text_candidate"] == "Net income line 23600"
    assert candidates[0]["printed_identifier_candidates"] == ["23600"]
    assert candidates[1]["label_text_candidate"] == "Taxable income line 15000"
    assert candidates[1]["printed_identifier_candidates"] == ["15000"]


def test_french_ocr_labels_infer_amount_and_count_types_with_geometry():
    ocr_spans = {
        0: [
            {"bbox": [20, 145, 110, 160], "text": "Revenu net ligne 23600",
             "extraction_method": "tesseract_ocr"},
            {"bbox": [200, 245, 290, 260], "text": "Nombre de jours ligne 15000",
             "extraction_method": "tesseract_ocr"},
        ],
    }

    report = discover_static_layout(
        _two_rasterized_cells_pdf(), additional_text_spans_by_page=ocr_spans,
    )

    candidates = report["pages"][0]["candidates"]
    assert [candidate["label_text_candidate"] for candidate in candidates] == [
        "Revenu net ligne 23600",
        "Nombre de jours ligne 15000",
    ]
    assert [candidate["printed_identifier_candidates"] for candidate in candidates] == [
        ["23600"], ["15000"],
    ]
    assert [candidate["value_type_guess"] for candidate in candidates] == [
        "decimal", "integer",
    ]
    assert all(candidate["label_evidence_methods"] == ["tesseract_ocr"]
               and candidate["writable"] is False for candidate in candidates)


def test_intake_ocr_spans_flow_into_database_backed_static_discovery(
    tmp_path, monkeypatch, capsys,
):
    pdf = tmp_path / "scanned-form.pdf"
    database = tmp_path / "intake.sqlite"
    pdf.write_bytes(_rasterized_cell_pdf())
    monkeypatch.setattr(
        generic_intake,
        "_page_text_and_spans",
        lambda page, *, pdf_bytes=None: (
            "Net income on line 23600", "ocr_extracted",
            [{"bbox": [30, 86, 185, 102], "text": "Net income on line 23600",
              "extraction_method": "tesseract_ocr"}], None,
        ),
    )
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "intake-pdf", "--pdf", str(pdf), "--database", str(database),
        "--include-static-layout",
    ])
    cra_cli.main()
    intake = json.loads(capsys.readouterr().out)
    assert intake["static_layout"]["candidate_count"] == 1
    assert load_intake_ocr_spans(database, intake["sha256"])[0][0]["text"] == (
        "Net income on line 23600"
    )

    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "discover-static-layout", "--pdf", str(pdf), "--database", str(database),
    ])
    cra_cli.main()
    report = json.loads(capsys.readouterr().out)
    candidate = report["pages"][0]["candidates"][0]
    assert candidate["label_text_candidate"] == "Net income on line 23600"
    assert candidate["label_evidence_methods"] == ["tesseract_ocr"]
    assert candidate["printed_identifier_candidates"] == ["23600"]
    assert candidate["writable"] is False


def test_ocr_labeled_raster_cell_maps_and_fills_reviewed_candidate(tmp_path, monkeypatch, capsys):
    pdf = tmp_path / "ocr-labeled-cra-style-form.pdf"
    pdf.write_bytes(_rasterized_cell_pdf())
    database = tmp_path / "ocr-static.sqlite"
    manifest = {
        "form_id": "TEST-OCR-STATIC", "family": "T1", "role": "schedule",
        "title": "Synthetic OCR static form", "purpose": "Test OCR field I/O",
        "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/test.html",
        "source_url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/test/test-e.pdf",
        "language": "en", "edition": "TEST-OCR-STATIC-1",
        "resource_kind": "standard_print_pdf_candidate",
    }
    ingest_pdf(pdf, manifest, database)
    monkeypatch.setattr(
        generic_intake, "_page_text_and_spans",
        lambda page, *, pdf_bytes=None: (
            "Net income on line 23600", "ocr_extracted",
            [{"bbox": [30, 86, 185, 102], "text": "Net income on line 23600",
              "extraction_method": "tesseract_ocr"}], None,
        ),
    )
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "intake-pdf", "--pdf", str(pdf),
        "--form-id", "TEST-OCR-STATIC", "--language", "en",
        "--title", "Synthetic OCR static form", "--database", str(database),
        "--include-static-layout",
    ])
    cra_cli.main()
    intake = json.loads(capsys.readouterr().out)
    assert intake["sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert intake["static_layout"]["candidate_count"] == 1

    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "discover-static-layout", "--pdf", str(pdf),
        "--database", str(database),
    ])
    cra_cli.main()
    report = json.loads(capsys.readouterr().out)
    candidate = report["pages"][0]["candidates"][0]
    assert candidate["label_text_candidate"] == "Net income on line 23600"
    assert candidate["label_evidence_methods"] == ["tesseract_ocr"]
    assert candidate["bbox"] == pytest.approx([200, 83, 280, 107], abs=1)
    assert candidate["value_type_guess"] == "decimal"
    assert candidate["review_status"] == "review_required" and not candidate["writable"]

    field_id = "TEST-OCR-STATIC:TEST-OCR-STATIC-1:field_key:net_income_amount:0:decimal"
    mapping_path = tmp_path / "ocr-static-review.json"
    mapping_path.write_text(json.dumps({
        "schema_version": "1",
        "source_sha256": report["source_sha256"],
        "extractor_version": report["extractor_version"],
        "reviewer": "Test reviewer",
        "mappings": [{
            "candidate_id": candidate["candidate_id"],
            "field_id": field_id,
            "identifier_kind": "field_key",
            "printed_identifier": None,
            "occurrence": 0,
            "value_type": "decimal",
            "description": "Net income amount",
            "rationale": "OCR label and raster-cell bounding box reviewed together.",
        }],
    }), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "review-static-layout", "--mapping", str(mapping_path),
        "--database", str(database),
    ])
    cra_cli.main()
    assert json.loads(capsys.readouterr().out)["mapping_count"] == 1

    blank = read_static_form(
        pdf, database, "TEST-OCR-STATIC", "TEST-OCR-STATIC-1", "en", [field_id],
    )
    validate(blank, READ_RESULT_SCHEMA)
    assert blank["fields"][0]["value_status"] == "unresolved"
    assert blank["fields"][0]["method"] == "static_pdf_text"
    assert blank["fields"][0]["evidence"][0]["bbox"] == pytest.approx(
        [200, 83, 280, 107], abs=1,
    )

    output = tmp_path / "ocr-static-filled.pdf"
    fill = fill_static_form(
        pdf, {field_id: "1234.56"}, output, database,
        "TEST-OCR-STATIC", "TEST-OCR-STATIC-1", "en",
    )
    assert fill["fields"][0]["value"] == "1234.56"
    assert "1234.56" in (PdfReader(output, strict=True).pages[0].extract_text() or "")


def test_raster_cell_candidate_persists_without_becoming_writable(tmp_path):
    database = tmp_path / "raster-layout.sqlite"
    report = discover_static_layout(_rasterized_cell_pdf())

    loaded = persist_static_layout_discovery(str(database), report)

    assert loaded["candidate_count"] == 1
    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT value_type_guess,review_status,writable,candidate_json "
            "FROM static_layout_candidates"
        ).fetchone()
    assert row[:3] == ("unknown", "review_required", 0)
    assert json.loads(row[3])["boundary_status"] == "raster_closed"


def test_raster_table_grid_persists_each_cell_as_review_required(tmp_path):
    database = tmp_path / "raster-table.sqlite"
    report = discover_static_layout(_rasterized_table_grid_pdf())

    loaded = persist_static_layout_discovery(str(database), report)

    assert loaded["candidate_count"] == 6
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT page_index,x0,y0,x1,y1,review_status,writable,candidate_json "
            "FROM static_layout_candidates ORDER BY y0,x0"
        ).fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(rows) == 6
    expected_boxes = [
        (120, 140, 220, 160),
        (220, 140, 320, 160),
        (320, 140, 420, 160),
        (120, 160, 220, 180),
        (220, 160, 320, 180),
        (320, 160, 420, 180),
    ]
    assert all(actual == pytest.approx(expected, abs=1)
               for actual, expected in zip((row[1:5] for row in rows), expected_boxes))
    assert all(row[0] == 0 and row[5:7] == ("review_required", 0)
               and json.loads(row[7])["boundary_status"] == "raster_closed"
               for row in rows)


def test_intake_pdf_cli_persists_each_raster_table_cell(tmp_path, monkeypatch, capsys):
    pdf = tmp_path / "scanned-table.pdf"
    database = tmp_path / "intake.sqlite"
    pdf.write_bytes(_rasterized_table_grid_pdf())
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "intake-pdf", "--pdf", str(pdf), "--database", str(database),
        "--include-static-layout",
    ])

    cra_cli.main()

    intake = json.loads(capsys.readouterr().out)
    assert intake["intake_status"] == "review_required"
    assert intake["static_layout"]["extractor_version"] == (
        EXTRACTOR_VERSION
    )
    assert intake["static_layout"]["candidate_count"] == 6
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT x0,y0,x1,y1,review_status,writable FROM static_layout_candidates "
            "ORDER BY y0,x0"
        ).fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(rows) == 6
    assert all(row[4:] == ("review_required", 0) for row in rows)


def test_open_cell_near_duplicate_of_closed_geometry_is_deduplicated():
    report = discover_static_layout(_near_duplicate_open_cell_pdf())
    candidates = report["pages"][0]["candidates"]
    assert len(candidates) == 1
    assert candidates[0]["boundary_status"] == "closed"


def test_discovery_identifies_percentage_cells_from_localized_label_text():
    report = discover_static_layout(_percentage_cell_pdf())
    schema = ROOT / "cra_forms/schemas/static-layout-discovery.schema.json"
    validate(report, json.loads(schema.read_text(encoding="utf-8")))
    candidate = next(item for page in report["pages"] for item in page["candidates"])
    assert candidate["value_type_guess"] == "percentage"


def test_discovery_identifies_plural_french_revenue_as_decimal():
    payload = _vector_fixture_pdf(
        text=[(30, 98, "Autres revenus de la ligne 13000")],
        rectangles=[(250, 83, 340, 107)],
    )
    report = discover_static_layout(payload)
    candidate = report["pages"][0]["candidates"][0]
    assert candidate["label_text_candidate"] == "Autres revenus de la ligne 13000"
    assert candidate["value_type_guess"] == "decimal"


@pytest.mark.parametrize(("label", "printed_identifier"), [
    ("Box 10 Employment income", "10"),
    ("Case 11 Prestations imposables", "11"),
    ("Option 2 Oui / Non", "2"),
])
def test_discovery_finds_short_explicitly_labeled_printed_identifiers(label, printed_identifier):
    report = discover_static_layout(_short_box_identifier_pdf(label))
    candidate = report["pages"][0]["candidates"][0]
    assert candidate["printed_identifier_candidates"] == [printed_identifier]
    assert len(candidate["printed_identifier_bboxes"]) == 1
    assert candidate["printed_identifier_bboxes"][0]["identifier"] == printed_identifier
    x0, y0, x1, y1 = candidate["printed_identifier_bboxes"][0]["bbox"]
    assert x0 < x1 and y0 < y1
    assert x1 <= candidate["bbox"][0]
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False


def test_discovery_does_not_treat_unlabeled_short_numbers_as_field_ids():
    report = discover_static_layout(_short_box_identifier_pdf("3 months claimed"))
    candidate = report["pages"][0]["candidates"][0]
    assert candidate["printed_identifier_candidates"] == []


def test_address_with_word_number_is_not_mistyped_as_integer():
    report = discover_static_layout(_address_number_cell_pdf())
    candidate = next(item for page in report["pages"] for item in page["candidates"])

    assert candidate["label_text_candidate"] == "Mailing address (apartment - number, street)"
    assert candidate["value_type_guess"] == "text"


def test_french_prenom_label_is_typed_as_text():
    payload = _vector_fixture_pdf(text=[(30, 98, "Prénom")], rectangles=[(200, 83, 280, 107)])
    report = discover_static_layout(payload)
    candidate = next(item for page in report["pages"] for item in page["candidates"])
    assert candidate["label_text_candidate"] == "Prénom"
    assert candidate["value_type_guess"] == "text"
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False


def test_static_type_cue_migration_reuses_pinned_geometry(tmp_path):
    pdf = tmp_path / "french-name.pdf"
    pdf.write_bytes(_vector_fixture_pdf(
        text=[(30, 98, "Prénom")], rectangles=[(200, 83, 280, 107)],
    ))

    database = tmp_path / "intake.sqlite"
    intake = generic_intake.ingest_unclassified_pdf(pdf, database)
    old_report = discover_static_layout(pdf.read_bytes())
    old_report["extractor_version"] = "static-vector-raster-ocr-labels-v12"
    old_candidate = old_report["pages"][0]["candidates"][0]
    old_candidate["value_type_guess"] = "unknown"
    persist_static_layout_discovery(str(database), old_report)
    with sqlite3.connect(database) as db:
        db.execute(
            "CREATE TABLE intake_discoveries(artifact_sha256 TEXT, static_layout_version TEXT)"
        )
        db.execute("INSERT INTO intake_discoveries VALUES (?,?)",
                   (intake["sha256"], "static-vector-raster-ocr-labels-v12"))

    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "reclassify-static-layout-types",
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    migrated = json.loads(result.stdout)
    assert migrated["reports_reclassified"] == 1
    assert migrated["candidate_records_reclassified"] == 1
    assert migrated["candidate_value_types_changed"] == 1
    assert migrated["index_entries_updated"] == 1
    assert migrated["extractor_version"] == "static-vector-raster-ocr-labels-v13"
    assert migrated["current_version_report_count"] == 0
    assert migrated["source_version_reports_remaining"] == 0
    assert migrated["review_status"] == "review_required"
    assert migrated["semantic_mapping_created"] is False

    with sqlite3.connect(database) as db:
        previous = db.execute(
            "SELECT value_type_guess,candidate_json FROM static_layout_candidates "
            "WHERE source_sha256=? AND extractor_version=?",
            (intake["sha256"], "static-vector-raster-ocr-labels-v12"),
        ).fetchone()
        current = db.execute(
            "SELECT value_type_guess,candidate_json,x0,y0,x1,y1 FROM static_layout_candidates "
            "WHERE source_sha256=? AND extractor_version=?",
            (intake["sha256"], "static-vector-raster-ocr-labels-v13"),
        ).fetchone()
        assert previous[0] == "unknown"
        assert json.loads(previous[1])["review_status"] == "review_required"
        assert current[0] == "text"
        assert json.loads(current[1])["label_text_candidate"] == "Prénom"
        assert current[2:] == (200.0, 83.0, 280.0, 107.0)
        assert db.execute(
            "SELECT static_layout_version FROM intake_discoveries WHERE artifact_sha256=?",
            (intake["sha256"],),
        ).fetchone() == ("static-vector-raster-ocr-labels-v13",)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    repeated = subprocess.run(
        [sys.executable, "-m", "cra_forms", "reclassify-static-layout-types",
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(repeated.stdout)["reports_reclassified"] == 0


def test_identifier_pairing_preserves_ambiguous_geometric_ties():
    identifier_bbox = [100.0, 50.0, 125.0, 60.0]
    candidates = [
        {
            "candidate_id": f"candidate-{index}",
            "bbox": [126.0, 49.0, 206.0, 61.0],
            "printed_identifier_bboxes": [{
                "identifier": "23600", "bbox": identifier_bbox,
            }],
        }
        for index in (1, 2)
    ]
    suggestions = _suggest_identifier_cell_pairs(0, candidates)
    assert len(suggestions) == 2
    assert {item["pairing_status"] for item in suggestions} == {"ambiguous"}
    assert all(item["review_status"] == "review_required" for item in suggestions)
    assert all(item["writable"] is False for item in suggestions)


def test_discover_static_layout_cli_writes_the_same_report(tmp_path):
    pdf = tmp_path / "unseen-cra-static.pdf"
    output = tmp_path / "report.json"
    database = tmp_path / "discovery.sqlite"
    pdf.write_bytes(_fixture_pdf())
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover-static-layout",
         "--pdf", str(pdf), "--output", str(output), "--database", str(database)],
        capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    stdout = json.loads(completed.stdout)
    persisted = json.loads(output.read_text(encoding="utf-8"))
    assert {key: value for key, value in stdout.items() if key != "database_load"} == {
        key: value for key, value in persisted.items() if key != "database_load"
    }
    assert stdout["candidate_count"] == 2
    assert stdout["semantic_mapping_created"] is False
    assert stdout["database_load"]["candidate_count"] == 2
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM static_layout_runs").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM static_layout_candidates").fetchone()[0] == 2
        assert db.execute("SELECT count(*) FROM static_layout_pair_suggestions").fetchone()[0] == stdout[
            "identifier_cell_suggestion_count"
        ]
        assert {row[0] for row in db.execute(
            "SELECT DISTINCT pairing_status FROM static_layout_pair_suggestions"
        )} <= {"review_required", "ambiguous"}
        assert db.execute("SELECT count(*) FROM static_field_candidates").fetchone()[0] == 0
        assert db.execute("SELECT DISTINCT writable FROM static_layout_candidates").fetchall() == [(0,)]
    coverage_result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "report-intake", "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert coverage_result.returncode == 0, coverage_result.stderr
    coverage_report = json.loads(coverage_result.stdout)
    validate(coverage_report, json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-coverage-report.schema.json").read_text()
    ))
    artifact = coverage_report["document_coverage"]
    assert len(artifact) == 1
    assert artifact[0]["sha256"] == stdout["source_sha256"]
    assert artifact[0]["page_count"] == stdout["page_count"]
    assert artifact[0]["field_candidate_count"] == 0
    assert artifact[0]["static_layout_run_count"] == 1
    assert artifact[0]["latest_static_layout_version"] == stdout["extractor_version"]
    assert artifact[0]["static_layout_candidate_count"] == 2
    assert artifact[0]["static_layout_pair_suggestion_count"] == stdout[
        "identifier_cell_suggestion_count"
    ]
    assert artifact[0]["static_layout_mapping_status"] == "review_required"
    assert artifact[0]["whole_document_readiness"] == "review_required"


def test_static_layout_discovery_sqlite_replay_is_idempotent(tmp_path):
    database = tmp_path / "catalog.sqlite"
    report = discover_static_layout(_fixture_pdf())
    first = persist_static_layout_discovery(str(database), report)
    second = persist_static_layout_discovery(str(database), report)
    assert first == second
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM static_layout_runs").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM static_layout_candidates").fetchone()[0] == 2


def test_static_layout_loader_rejects_semantic_promotion(tmp_path):
    report = discover_static_layout(_fixture_pdf())
    report["semantic_mapping_created"] = True
    try:
        persist_static_layout_discovery(str(tmp_path / "bad.sqlite"), report)
    except ValueError as exc:
        assert "cannot create semantic mappings" in str(exc)
    else:
        raise AssertionError("unsafe static-layout report was accepted")


@pytest.mark.parametrize("pdf_bytes", [_fixture_pdf(), _three_sided_cell_pdf()],
                         ids=["closed-cell", "three-sided-open-cell"])
def test_reviewed_generic_static_mapping_survives_ingest_and_fills_roundtrip(tmp_path, pdf_bytes):
    pdf = tmp_path / "reviewable-form.pdf"
    pdf.write_bytes(pdf_bytes)
    database = tmp_path / "catalog.sqlite"
    manifest = {
        "form_id": "TEST-STATIC", "family": "T1", "role": "schedule",
        "title": "Synthetic static test form", "purpose": "Testing static PDF mappings",
        "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/test.html",
        "source_url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/test/test-e.pdf",
        "language": "en", "edition": "TEST-STATIC-1",
        "resource_kind": "standard_print_pdf_candidate",
    }
    ingest_pdf(pdf, manifest, database)
    report = discover_static_layout(pdf.read_bytes())
    persist_static_layout_discovery(str(database), report)
    candidate = next(item for page in report["pages"] for item in page["candidates"]
                     if item["printed_identifier_candidates"] == ["23600"])
    mapping = {
        "schema_version": "1", "source_sha256": report["source_sha256"],
        "extractor_version": report["extractor_version"], "reviewer": "test reviewer",
        "mappings": [{
            "candidate_id": candidate["candidate_id"],
            "field_id": "TEST-STATIC:TEST-STATIC-1:line:23600:0:decimal",
            "identifier_kind": "line", "printed_identifier": "23600", "occurrence": 0,
            "value_type": "decimal", "description": "Synthetic net income amount",
            "rationale": "The adjacent printed label identifies the income amount field.",
        }],
    }
    mapping_path = tmp_path / "review.json"
    mapping_path.write_text(json.dumps(mapping), encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-static-layout",
         "--mapping", str(mapping_path), "--database", str(database)],
        capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    loaded = json.loads(completed.stdout)
    assert loaded["mapping_count"] == 1
    replayed_review = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-static-layout",
         "--mapping", str(mapping_path), "--database", str(database)],
        capture_output=True, text=True, check=False,
    )
    assert replayed_review.returncode == 0, replayed_review.stderr
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM static_layout_mapping_overrides WHERE active=1"
        ).fetchone()[0] == 1
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT max(revision) FROM static_layout_mapping_overrides"
        ).fetchone()[0] == 1
    field_id = mapping["mappings"][0]["field_id"]
    output = tmp_path / "completed.pdf"
    fill_result = fill_static_form(
        pdf, {field_id: "1234.56"}, output, database,
        "TEST-STATIC", "TEST-STATIC-1", "en",
    )
    validate(fill_result, FILL_RESULT_SCHEMA)
    assert fill_result["document"]["template_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert fill_result["document"]["output_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert len(fill_result["document"]["mapping_sha256"]) == 64
    assert fill_result["fields"][0]["value_status"] == "present"
    read_result = read_static_form(
        output, database, "TEST-STATIC", "TEST-STATIC-1", "en", [field_id],
    )
    validate(read_result, READ_RESULT_SCHEMA)
    assert read_result["fields"][0]["value"] == "1234.56"
    assert read_result["fields"][0]["value_status"] == "present"
    # Replaying the discovery is idempotent and leaves its reviewed override intact.
    assert persist_static_layout_discovery(str(database), report)["candidate_count"] == report["candidate_count"]

    # Re-ingestion rebuilds extracted static candidates and must replay the
    # source-pinned reviewed override rather than discard the mapping.
    ingest_pdf(pdf, manifest, database)
    with sqlite3.connect(database) as db:
        stored = db.execute(
            "SELECT status, evidence_json FROM static_field_candidates WHERE sha256=? AND field_id=?",
            (report["source_sha256"], field_id),
        ).fetchone()
        assert stored[0] == "reviewed_static_mapping"
        evidence = json.loads(stored[1])
        assert evidence["reviewer"] == "test reviewer"
        assert db.execute(
            "SELECT count(*) FROM static_layout_mapping_overrides WHERE active=1"
        ).fetchone()[0] == 1
    replayed = read_static_form(
        output, database, "TEST-STATIC", "TEST-STATIC-1", "en", [field_id],
    )
    assert replayed["fields"][0]["value"] == "1234.56"
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE static_field_candidates SET status='review_required' "
            "WHERE sha256=? AND field_id=?",
            (report["source_sha256"], field_id),
        )
    assert _static_mapping_sha256(database, report["source_sha256"]) != fill_result["document"]["mapping_sha256"]
    with pytest.raises(ValueError, match="not mapped on the selected artifact"):
        fill_static_form(
            pdf, {field_id: "99.00"}, tmp_path / "unreviewed.pdf", database,
            "TEST-STATIC", "TEST-STATIC-1", "en",
        )


def test_curated_static_candidate_requires_explicit_review_before_fill(tmp_path):
    pdf = tmp_path / "curated-static.pdf"
    pdf.write_bytes(_fixture_pdf())
    database = tmp_path / "curated-static.sqlite"
    field_id = "TEST-CURATED:TEST-CURATED-1:line:23600:0:decimal"
    manifest = {
        "form_id": "TEST-CURATED", "family": "T1", "role": "schedule",
        "title": "Synthetic curated static form", "purpose": "Test explicit candidate review",
        "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/test.html",
        "source_url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/test/test-e.pdf",
        "language": "en", "edition": "TEST-CURATED-1",
        "resource_kind": "standard_print_pdf_candidate",
        "static_field_candidates": [{
            "field_id": field_id, "identifier_kind": "line", "printed_identifier": "23600",
            "occurrence": 0, "value_type": "decimal", "description": "Net income amount",
            "page_index": 0, "bbox": [200.0, 83.0, 280.0, 107.0],
            "label_bbox": [30.0, 84.0, 170.0, 100.0],
            "coordinate_space": "page_top_left_points",
            "extraction_method": "synthetic-curated-cell-v1",
            "evidence": {"localized_label": "Net income on line 23600"},
            "status": "geometry_candidate_review_required",
        }],
    }
    ingest_pdf(pdf, manifest, database)
    with pytest.raises(ValueError, match="not mapped on the selected artifact"):
        fill_static_form(
            pdf, {field_id: "1234.56"}, tmp_path / "premature.pdf", database,
            "TEST-CURATED", "TEST-CURATED-1", "en",
        )

    source_sha256 = hashlib.sha256(pdf.read_bytes()).hexdigest()
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-static-candidates",
         "--source-sha256", source_sha256, "--field-id", field_id,
         "--field-id", "not-on-this-pdf", "--reviewer", "Test reviewer",
         "--rationale", "This request includes an unknown candidate.",
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT status FROM static_field_candidates WHERE sha256=? AND field_id=?",
            (source_sha256, field_id),
        ).fetchone() == ("geometry_candidate_review_required",)
        assert db.execute("SELECT count(*) FROM static_field_candidate_reviews").fetchone() == (0,)

    reviewed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-static-candidates",
         "--source-sha256", source_sha256, "--field-id", field_id,
         "--reviewer", "Test reviewer", "--rationale",
         "Verified the localized line label and the selected cell bounding box.",
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reviewed.returncode == 0, reviewed.stderr
    result = json.loads(reviewed.stdout)
    assert result["review_status"] == "reviewed_static_mapping"
    assert result["reviewed_field_ids"] == [field_id]
    with sqlite3.connect(database) as db:
        status, evidence_json = db.execute(
            "SELECT status,evidence_json FROM static_field_candidates WHERE sha256=? AND field_id=?",
            (source_sha256, field_id),
        ).fetchone()
        assert status == "reviewed_static_mapping"
        assert db.execute(
            "SELECT reviewer,rationale FROM static_field_candidate_reviews WHERE sha256=? AND field_id=?",
            (source_sha256, field_id),
        ).fetchone() == (
            "Test reviewer", "Verified the localized line label and the selected cell bounding box.",
        )
        assert json.loads(evidence_json)["review"]["source_sha256"] == source_sha256
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    output = tmp_path / "reviewed.pdf"
    fill_static_form(
        pdf, {field_id: "1234.56"}, output, database,
        "TEST-CURATED", "TEST-CURATED-1", "en",
    )
    read = read_static_form(
        output, database, "TEST-CURATED", "TEST-CURATED-1", "en", [field_id],
    )
    assert read["fields"][0]["value"] == "1234.56"


def test_discover_static_layout_finds_real_cra_cells_without_a_form_mapping():
    source = Path(__file__).resolve().parents[1] / "data/sources/t1-t2203/t2203-25e.pdf"
    full = PdfReader(source, strict=True)
    single_page = PdfWriter()
    single_page.add_page(full.pages[58])
    page_bytes = BytesIO()
    single_page.write(page_bytes)
    report = discover_static_layout(page_bytes.getvalue())
    candidates = report["pages"][0]["candidates"]
    count_cell = next(candidate for candidate in candidates
                      if candidate["bbox"][0] == 381.0
                      and 203 <= candidate["bbox"][1] <= 205)
    assert count_cell["printed_identifier_candidates"] == ["60720"]
    assert count_cell["value_type_guess"] == "integer"
    assert count_cell["writable"] is False
    assert report["semantic_mapping_created"] is False
