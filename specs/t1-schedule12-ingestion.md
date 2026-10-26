# T1 Schedule 12 ingestion

## Sources

Schedule 12 is selected from the pinned English/French Ontario T1 package crawl. Its bilingual 2025 landing-page title and purpose evidence are retained in crawl-derived manifests with the exact fillable PDF URLs. PDFs and SHA-256 manifests are in `data/sources/t1-ontario/5000-s12-fill-25{e,f}.*`; the edition is `5000-S12-2025-Ontario`.

## Extracted contract

Each three-page artifact has 88 widgets, 92 XFA field records, and 137 PDF field records. The normalizer now identifies 85 localized candidates: ten line fields (eight writable decimals and two read-only fields: line 4 decimal and line 9 percentage), plus all 75 cells in the 15-row receipt table. The table contains a date, vendor name, GST/HST number, description, and amount per row. Its XFA fields use exact row paths and have individual widget geometry; the four first columns use candidate XFA dataset bindings, while the amount column uses exact-path AcroForm-only bindings. English line 4 is also AcroForm-only; the French counterpart has a candidate XFA binding. These language-specific distinctions are preserved rather than flattened into shared binding claims.

The complete scoped contract covers all 85 semantic fields: 83 writable inputs and two read-only line outputs. The only unmatched widgets are the three localized Clear Data buttons. Seven unresolved XFA paths are exactly those actions plus six page-number metadata fields; their exact English/French paths are pinned in the manifests and checked by ingestion before read/fill is marked `supported`.

## End-to-end verification

`tests/test_t1_schedule12.py` checks source/crawl provenance, exact line identifiers, all 75 row-specific localized table fields and bindings, types, read-only status, language-specific AcroForm-only paths, and the remaining excluded controls. In each language it fills and reads back all 83 writable values while generating the Ontario T1 return in the same `fill-package` request. Its public CLI regression reads all 85 fields, fills all 83 writable inputs, verifies the two read-only outputs remain unchanged, and validates the read schema. Negative tests reject manifest count or exclusion drift. The package report leaves applicability unevaluated and tax validation unimplemented. Synthetic values verify field bindings only; they do not calculate the multigenerational home renovation tax credit. The independent PDF.js batch test covers all 83 writable values in both languages, including the 75 table cells across date, vendor, GST/HST, description, and amount columns; it could not be rerun in the current environment because Chromium's required system libraries are missing. Tax calculations remain unimplemented.
