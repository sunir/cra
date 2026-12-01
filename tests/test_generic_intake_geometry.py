from io import BytesIO
from pathlib import Path

import pdfplumber

from cra_forms.generic_intake import _geometry_text_spans, _pdfplumber_text_spans
from cra_forms.pdf_geometry import read_pdf_geometry


FIXTURES = Path(__file__).parents[1] / "data/sources"


def test_intrinsic_text_spans_match_reader_output_for_bilingual_t4_and_t2():
    documents = (
        FIXTURES / "t4/t4-fill-25e.pdf",
        FIXTURES / "t4/t4-fill-25f.pdf",
        FIXTURES / "t2-schedules/t2sch97-fill-21e.pdf",
        FIXTURES / "t2-schedules/t2sch97-fill-21f.pdf",
    )
    page_count = span_count = 0

    for path in documents:
        pdf_bytes = path.read_bytes()
        intrinsic_pages = read_pdf_geometry(pdf_bytes)
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            assert len(intrinsic_pages) == len(pdf.pages)
            for page_index, (raw_page, intrinsic_page) in enumerate(
                zip(pdf.pages, intrinsic_pages, strict=True),
            ):
                expected = _pdfplumber_text_spans(raw_page, "embedded_text")
                actual = _geometry_text_spans(intrinsic_page, "embedded_text")
                assert actual == expected, f"{path.name}, page {page_index}"
                page_count += 1
                span_count += len(expected)

    assert page_count == 8
    assert span_count == 1_623
