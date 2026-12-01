from pathlib import Path

from reportlab.pdfgen import canvas

from cra_forms.pdf_geometry import PdfPlumberBackend, PdfiumBackend, Rect, read_pdf_geometry
from cra_forms import pdf_geometry
from cra_forms.static_layout import (
    extract_t2203_mb428mj_page62_candidates,
    extract_t2203_mb428mj_page63_candidates,
    extract_t2203_mbs11mj_page61_candidates,
    extract_t2203_mbs2mj_page60_candidates,
    extract_t2203_nbs11mj_page42_candidates,
    extract_t2203_nbs2mj_page41_candidates,
    extract_t2203_nts2mj_page95_candidates,
    extract_t2203_ab428mj_page78_candidates,
    extract_t2203_yts2mj_candidates,
    extract_t2203_month_count_candidate,
    extract_t2203_territorial_child_count_candidate,
    extract_t2203_territorial_dependant_income_candidate,
    extract_t2203_final_credit_totals,
    extract_t2203_pes2mj_candidates,
    extract_t2203_pes11mj_candidates,
    extract_t2203_part3_exception_candidates,
    extract_t2203_pe428_adjustments_candidates,
    extract_t2203_pe428_family_income_candidates,
    extract_t2203_part3_candidates,
    extract_t2203_pe428_young_children_candidates,
    extract_t2203_pe428_low_income_candidates,
    extract_t2203_western_additional_inputs,
)
from cra_forms.static_layout_pdfplumber import extract_t2203_part1_candidates


def _pdf() -> bytes:
    from io import BytesIO

    output = BytesIO()
    page = canvas.Canvas(output, pagesize=(300, 400))
    page.drawString(30, 350, "CRA field")
    page.line(20, 320, 180, 320)
    page.rect(20, 280, 160, 24)
    page.showPage()
    page.save()
    return output.getvalue()


def test_pdfplumber_adapter_returns_backend_neutral_geometry():
    (page,) = read_pdf_geometry(_pdf(), PdfPlumberBackend())

    assert (page.page_index, page.width, page.height, page.rotation) == (0, 300, 400, 0)
    assert page.coordinate_space == "page_top_left_points"
    assert all(isinstance(obj.bbox, Rect) for obj in page.objects)
    glyphs = page.of_kind("glyph")
    assert "CRA field" == "".join(glyph.text for glyph in glyphs)
    assert glyphs[0].source_order == 0
    assert "CRA field" in page.text
    assert [word.text for word in page.of_kind("word")] == ["CRA", "field"]
    assert len(page.of_kind("line")) == 1
    rect, = page.of_kind("rect")
    assert (rect.bbox.left, rect.bbox.top, rect.bbox.right, rect.bbox.bottom) == (20, 96, 180, 120)
    assert rect.values()["non_stroking_color"] == 0


def test_backend_is_pluggable_and_pdf_input_is_checked():
    class StubBackend:
        name = "stub"
        version = "1"

        def read(self, pdf_bytes, page_indices=None):
            assert pdf_bytes.startswith(b"%PDF-")
            return ()

    assert read_pdf_geometry(b"%PDF-test", StubBackend()) == ()
    try:
        read_pdf_geometry(b"not pdf", StubBackend())
    except ValueError as error:
        assert "PDF document" in str(error)
    else:
        raise AssertionError("invalid input accepted")


def test_pdfium_adapter_maps_same_page_contract():
    (page,) = read_pdf_geometry(_pdf(), PdfiumBackend())

    assert (page.page_index, page.width, page.height, page.rotation) == (0, 300, 400, 0)
    assert "CRA field" in page.text
    assert "CRA field" == "".join(obj.text for obj in page.of_kind("glyph"))
    assert len(page.of_kind("glyph")) == 9
    assert [word.text for word in page.of_kind("word")] == ["CRA", "field"]
    assert len(page.of_kind("curve")) == 2
    assert all(curve.values()["path"] for curve in page.of_kind("curve"))
    assert page.of_kind("glyph")[0].bbox.top < 50


def test_pdfium_preserves_recent_t2203_field_maps(monkeypatch):
    """PDFium and pdfplumber should agree on IDs and writable boxes for migrated pages."""
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    extractors = (
        extract_t2203_nts2mj_page95_candidates,
        extract_t2203_nbs2mj_page41_candidates,
        extract_t2203_mbs2mj_page60_candidates,
        extract_t2203_mb428mj_page62_candidates,
        extract_t2203_mb428mj_page63_candidates,
        extract_t2203_mbs11mj_page61_candidates,
        extract_t2203_nbs11mj_page42_candidates,
        extract_t2203_ab428mj_page78_candidates,
        extract_t2203_yts2mj_candidates,
        extract_t2203_pe428_adjustments_candidates,
        extract_t2203_pe428_family_income_candidates,
        extract_t2203_part3_candidates,
        extract_t2203_pe428_young_children_candidates,
        extract_t2203_pe428_low_income_candidates,
        extract_t2203_western_additional_inputs,
    )
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        for extractor in extractors:
            baseline = extractor(pdf_bytes, "T2203-2025-printed", language)
            if isinstance(baseline, tuple):
                baseline = baseline[0]
            with monkeypatch.context() as patcher:
                patcher.setattr(
                    pdf_geometry,
                    "read_pdf_geometry",
                    lambda data, backend=None, *, page_indices=None: previous_reader(
                        data, backend=backend or pdfium_backend, page_indices=page_indices,
                    ),
                )
                alternate = extractor(pdf_bytes, "T2203-2025-printed", language)
            if isinstance(alternate, tuple):
                alternate = alternate[0]
            assert [field["field_id"] for field in alternate] == [
                field["field_id"] for field in baseline
            ]
            for expected, actual in zip(baseline, alternate, strict=True):
                assert max(abs(a - b) for a, b in zip(
                    expected["bbox"], actual["bbox"], strict=True,
                )) <= 0.001
                assert max(abs(a - b) for a, b in zip(
                    expected["label_bbox"], actual["label_bbox"], strict=True,
                )) <= 2.1


def test_t2203_part1_pdfium_matches_pdfplumber_intrinsic_model():
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    for language, edition_file in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / edition_file).read_bytes()
        baseline = extract_t2203_part1_candidates(pdf_bytes, "t2203-2025", language)
        pdfium = extract_t2203_part1_candidates(
            pdf_bytes, "t2203-2025", language, backend=PdfiumBackend(),
        )

        assert len(pdfium[0]) == len(baseline[0]) == 28
        assert pdfium[1] == baseline[1]
        for expected, actual in zip(baseline[0], pdfium[0], strict=True):
            assert actual["field_id"] == expected["field_id"]
            assert actual["description"] == expected["description"]
            assert max(abs(a - b) for a, b in zip(expected["bbox"], actual["bbox"], strict=True)) <= 0.001
            assert max(
                abs(a - b) for a, b in zip(expected["label_bbox"], actual["label_bbox"], strict=True)
            ) <= 2.0


def test_t2203_month_count_pdfium_preserves_fields_and_rules(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_month_count_candidate(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_month_count_candidate(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate[0]] == [
            field["field_id"] for field in baseline[0]
        ]
        for expected, actual in zip(baseline[0], alternate[0], strict=True):
            assert max(abs(a - b) for a, b in zip(
                expected["bbox"], actual["bbox"], strict=True,
            )) <= 0.84
            assert actual["description"] == expected["description"]
        assert [rule["rule_id"] for rule in alternate[1]] == [
            rule["rule_id"] for rule in baseline[1]
        ]
        assert [rule["rule_text"] for rule in alternate[1]] == [
            rule["rule_text"] for rule in baseline[1]
        ]
        assert [rule["input_field_ids"] for rule in alternate[1]] == [
            rule["input_field_ids"] for rule in baseline[1]
        ]
        assert [rule["output_field_ids"] for rule in alternate[1]] == [
            rule["output_field_ids"] for rule in baseline[1]
        ]


def test_t2203_territorial_child_count_pdfium_preserves_fields_and_rules(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_territorial_child_count_candidate(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_territorial_child_count_candidate(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate[0]] == [
            field["field_id"] for field in baseline[0]
        ]
        for expected, actual in zip(baseline[0], alternate[0], strict=True):
            assert max(abs(a - b) for a, b in zip(
                expected["bbox"], actual["bbox"], strict=True,
            )) <= 0.43
            assert actual["description"] == expected["description"]
        assert [rule["rule_id"] for rule in alternate[1]] == [
            rule["rule_id"] for rule in baseline[1]
        ]
        assert [rule["rule_text"] for rule in alternate[1]] == [
            rule["rule_text"] for rule in baseline[1]
        ]
        assert alternate[1][0]["input_field_ids"] == baseline[1][0]["input_field_ids"]
        assert alternate[1][0]["output_field_ids"] == baseline[1][0]["output_field_ids"]


def test_t2203_territorial_dependant_income_pdfium_preserves_field_box(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_territorial_dependant_income_candidate(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_territorial_dependant_income_candidate(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate] == [
            field["field_id"] for field in baseline
        ]
        assert alternate[0]["bbox"] == baseline[0]["bbox"]
        assert alternate[0]["description"] == baseline[0]["description"]


def test_t2203_final_credit_totals_pdfium_preserves_field_boxes(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_final_credit_totals(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_final_credit_totals(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate] == [
            field["field_id"] for field in baseline
        ]
        assert [field["bbox"] for field in alternate] == [
            field["bbox"] for field in baseline
        ]
        assert [field["description"] for field in alternate] == [
            field["description"] for field in baseline
        ]


def test_t2203_pes2mj_pdfium_preserves_twelve_field_boxes(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_pes2mj_candidates(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_pes2mj_candidates(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate] == [
            field["field_id"] for field in baseline
        ]
        assert [field["bbox"] for field in alternate] == [
            field["bbox"] for field in baseline
        ]
        assert [field["description"] for field in alternate] == [
            field["description"] for field in baseline
        ]


def test_t2203_pes11mj_pdfium_preserves_twelve_field_boxes(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_pes11mj_candidates(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_pes11mj_candidates(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate] == [
            field["field_id"] for field in baseline
        ]
        assert [field["bbox"] for field in alternate] == [
            field["bbox"] for field in baseline
        ]
        assert [field["description"] for field in alternate] == [
            field["description"] for field in baseline
        ]


def test_t2203_part3_exception_pdfium_preserves_five_writable_boxes(monkeypatch):
    data_dir = Path(__file__).parents[1] / "data/sources/t1-t2203"
    previous_reader = pdf_geometry.read_pdf_geometry
    pdfium_backend = PdfiumBackend()
    for language, filename in (("en", "t2203-25e.pdf"), ("fr", "t2203-25f.pdf")):
        pdf_bytes = (data_dir / filename).read_bytes()
        baseline = extract_t2203_part3_exception_candidates(
            pdf_bytes, "T2203-2025-printed", language,
        )
        with monkeypatch.context() as patcher:
            patcher.setattr(
                pdf_geometry,
                "read_pdf_geometry",
                lambda data, backend=None, *, page_indices=None: previous_reader(
                    data, backend=backend or pdfium_backend, page_indices=page_indices,
                ),
            )
            alternate = extract_t2203_part3_exception_candidates(
                pdf_bytes, "T2203-2025-printed", language,
            )
        assert [field["field_id"] for field in alternate] == [
            field["field_id"] for field in baseline
        ]
        for expected, actual in zip(baseline, alternate, strict=True):
            assert max(abs(a - b) for a, b in zip(
                expected["bbox"], actual["bbox"], strict=True,
            )) <= 0.91
            assert max(abs(a - b) for a, b in zip(
                expected["label_bbox"], actual["label_bbox"], strict=True,
            )) <= 1.90
            assert actual["description"] == expected["description"]
