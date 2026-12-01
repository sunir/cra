from reportlab.pdfgen import canvas

from cra_forms.pdf_geometry import PdfPlumberBackend, PdfiumBackend, Rect, read_pdf_geometry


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
    assert len(page.of_kind("path")) == 2
    assert page.of_kind("glyph")[0].bbox.top < 50
