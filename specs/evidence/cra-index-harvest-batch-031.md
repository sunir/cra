# CRA index harvest batch 031

The resumable index harvester processed 50 English/French language entries
across 25 form IDs that were absent from the previous raw intake database.
All 50 landed as `intake_complete`. Review-only static geometry added 4,486
cells and 124 identifier-to-cell suggestions. Selected forms were T2203A,
T2204, T2205, T2209, T2210, T2214, T2217, T2220, T2222–T2229, T224, T225,
T2311, T244, T24EOT, T25QCC, T2A, T2FTC-SUPP, and T2FTCSCH1SUP.

Four acquired PDFs contained seven image-only pages. The initial run correctly
recorded those pages as `ocr_unavailable` because Tesseract was absent from the
process environment. Replaying those four PDFs with temporary user-space
English/French Tesseract data extracted and persisted OCR text for all seven
pages; each page now has `ocr_extracted` status, nonempty `tesseract_ocr` spans,
and zero remaining OCR-required pages. A new same-hash reingestion regression
proves that enabling an OCR engine upgrades unavailable page rows and replaces
stale spans without duplicates. The harvest-resume tests pass (3), and the
focused OCR persistence/replay tests pass (3).

The 1,750 indexed language entries in the combined intake ledger now cover
875 of 1,267 form IDs. Outcomes are 1,690 complete, 54 with no direct PDF,
and six ambiguous; there are no failed entries. The remaining index scope is
392 IDs (784 language entries). The database also has 1,689 static-layout
runs, 77,168 review-only candidates, and 4,782 identifier suggestions.
SQLite `quick_check` is `ok`, with zero foreign-key violations.

The 50-entry generic-extractor refresh at the start of the run updated old
records to extractor v4 (42 complete, eight no-PDF); the remaining old records
are still on v3. This raw intake does not add reviewed semantic mappings to the
183-ID T1/T2 catalog. Full machine evidence is in
[`cra-index-harvest-batch-031.json`](cra-index-harvest-batch-031.json); the raw
CLI batch report is retained at `build/cra-index-harvest-batch-031.json`.
