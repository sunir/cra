from pathlib import Path

import pytest

from cra_forms.pdf_raster import (
    PdfJsRasterBackend, PdfiumRasterBackend, render_pdf_raster,
    use_pdf_raster_backend,
)
from cra_forms.static_discovery import discover_static_layout


ROOT = Path(__file__).parents[1]
T1CSB = ROOT / "tests/fixtures/cra/t1csb"
PDFJS = PdfJsRasterBackend()


def test_raster_backend_context_selects_pdfium_and_restores_default():
    data = (T1CSB / "t1csb-93e.pdf").read_bytes()
    default = render_pdf_raster(data, 0, scale=1)
    with use_pdf_raster_backend(PdfiumRasterBackend()):
        selected = render_pdf_raster(data, 0, scale=1)
    restored = render_pdf_raster(data, 0, scale=1)
    assert selected.backend == "pypdfium2"
    assert (default.pixel_width, default.pixel_height) == (
        restored.pixel_width, restored.pixel_height,
    )


@pytest.mark.skipif(not PDFJS.available, reason="PDF.js Node dependencies are not installed")
@pytest.mark.parametrize(("filename", "expected_count"), [
    ("t1csb-93e.pdf", 116),
    ("t1csb-93f.pdf", 106),
])
def test_pdfjs_raster_backend_is_recorded_in_scan_discovery(filename, expected_count):
    data = (T1CSB / filename).read_bytes()
    raster = render_pdf_raster(data, 0, scale=2, backend=PDFJS)
    assert raster.backend == "pdfjs-dist"
    assert raster.backend_version == "5.4.624"
    assert len(raster.grayscale) == raster.pixel_width * raster.pixel_height

    with use_pdf_raster_backend(PDFJS):
        report = discover_static_layout(data)
    first_page = report["pages"][0]
    assert report["candidate_count"] == expected_count
    assert first_page["raster_backend"] == {"name": "pdfjs-dist", "version": "5.4.624"}

