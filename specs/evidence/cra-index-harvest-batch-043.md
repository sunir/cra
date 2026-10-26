# CRA index harvest batch 043 (offline extractor refresh)

Applied on 2026-10-20 from hash-pinned HTML/PDF artifacts. One hundred entries were refreshed without recomputing current static geometry. The first pass encountered one Leptonica thread-safety error on the OCR-only English CPT53 page.

OCR calls are now serialized with a process-wide lock; a deterministic threaded regression confirms only one PyMuPDF/Leptonica OCR call runs at once. CPT53 was replayed from its pinned source and both image-only pages now report `ocr_extracted` with no error. The refresh suite passes alongside the harvester tests.

The census remains fully represented: 2534 entries / 1267 forms. Status counts: {'ambiguous_pdf_candidates': 9, 'intake_complete': 2471, 'no_pdf_link': 54}; extractor versions: {'3': 1234, '4': 1300}; static layout: {'none': 63, 'static-vector-cells-v8': 2471}. Semantic catalog: 183 forms.

Machine-readable batch and targeted OCR-recovery snapshot: `cra-index-harvest-batch-043.json`.
