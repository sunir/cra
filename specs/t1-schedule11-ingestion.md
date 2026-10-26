# T1 Schedule 11 ingestion

## Sources

Schedule 11 is selected from the pinned English/French Ontario T1 package crawl. Its bilingual 2025 landing-page title and purpose evidence are retained in crawl-derived manifests with the exact fillable PDF URLs. PDFs and SHA-256 manifests are in `data/sources/t1-ontario/5000-s11-fill-25{e,f}.*`; the edition is `5000-S11-2025-Ontario`.

## Extracted contract

Each two-page PDF has 34 widgets, 33 XFA field records, and 72 English / 71 French PDF field records. The normalizer identifies 31 localized fields: 30 decimals (including two line 14 occurrences) and Boolean box 32005. The two line 14 amounts use localized accessible labels and unique XFA/PDF paths. Scoped read/fill support now covers all 31 tax fields. The remaining three widgets are the Clear Data buttons and a localized Line 9 note; the two unresolved XFA paths per language are exactly those action/information controls. Ingestion validates the artifact hash, all field/widget counts, zero unclassified widgets, and the exact localized exclusions before publishing capability as `supported`.

The unchecked line/box 32005 control reads as explicit `false` (present) in both languages. The runtime preserves that value distinctly from blank; the end-to-end package test changes it to `true` while roundtripping all 30 numeric candidates.

## End-to-end verification

`tests/test_t1_schedule11.py` checks field identifiers and types, source and crawl provenance, localized descriptions, widget coverage, the explicit Boolean default and blank decimal fields. In each language it fills and reads back all 31 fields and generates the Ontario T1 return in the same `fill-package` request. A public-CLI test additionally verifies ingest → describe → blank read → fill → populated readback for all fields and validates read envelopes against the schema. The report leaves applicability unevaluated and tax validation unimplemented. Synthetic values verify bindings only; they do not calculate tuition credits, transfers, or training credits.

The opt-in PDF.js batch test fills and independently checks visible rendering for all 31 mapped fields in English and French, including both line 14 occurrences and the true Boolean state, after exact product readback. It could not be rerun in the current environment because Chromium's required system libraries are missing. Tax calculations remain written-only; this gate does not evaluate tuition-credit applicability or arithmetic. See `tests/test_pdfjs_render.py::test_t1_schedule11_all_writable_fields_render_bilingually`.
