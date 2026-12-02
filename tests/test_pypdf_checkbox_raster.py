"""Check permissive PDF writing and rendering of a native checkbox widget."""

from pathlib import Path

from pypdf import PdfReader, PdfWriter

from cra_forms.pdf_raster import render_pdf_raster


ROOT = Path(__file__).parents[1]
FIXTURE = ROOT / "data/sources/t2-indexed/T2SCH524/en/T2SCH524-CRA-t2sch524-fill-08.pdf"


def test_pypdf_checkbox_state_is_visible_in_pdfium_raster(tmp_path):
    source_bytes = FIXTURE.read_bytes()
    reader = PdfReader(FIXTURE)
    field_name = next(name for name in reader.get_fields()
                      if name.endswith("TypesBox_1[1]"))
    writer = PdfWriter(clone_from=reader)
    page_index = None
    widget_rect = None
    for index, page in enumerate(writer.pages):
        annotations = page.get("/Annots", [])
        for annotation in annotations:
            widget = annotation.get_object()
            if str(widget.get("/T", "")).endswith("TypesBox_1[1]"):
                page_index = index
                widget_rect = [float(value) for value in widget["/Rect"]]
                writer.update_page_form_field_values(
                    page, {field_name: "/2"}, auto_regenerate=False,
                )
                break
        if page_index is not None:
            break
    assert page_index is not None and widget_rect is not None
    output = tmp_path / "checked.pdf"
    with output.open("wb") as stream:
        writer.write(stream)
    assert PdfReader(output).get_fields()[field_name].get("/V") == "/2"

    baseline = render_pdf_raster(source_bytes, page_index, scale=2, include_annotations=True)
    checked = render_pdf_raster(output.read_bytes(), page_index, scale=2, include_annotations=True)
    x0, y0, x1, y1 = widget_rect
    crop_left, crop_right = int(x0 * 2), int(x1 * 2)
    crop_top = baseline.pixel_height - int(y1 * 2)
    crop_bottom = baseline.pixel_height - int(y0 * 2)

    def crop_pixels(page):
        return [page.grayscale[y * page.pixel_width + x]
                for y in range(crop_top, crop_bottom)
                for x in range(crop_left, crop_right)]

    before, after = crop_pixels(baseline), crop_pixels(checked)
    assert len(before) == len(after) == 24 * 24
    changed_pixels = sum(left != right for left, right in zip(before, after, strict=True))
    assert changed_pixels >= 24
