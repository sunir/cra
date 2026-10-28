# T1 Schedule 7 ingestion

## Sources

Schedule 7 is selected from the pinned English/French Ontario T1 package crawl. Its bilingual 2025 landing-page title and purpose evidence are retained in the crawl-derived manifests, alongside the exact fillable PDF URLs. PDFs and SHA-256 manifests are in `data/sources/t1-ontario/5000-s7-fill-25{e,f}.*`; the edition is `5000-S7-2025-Ontario`.

## Extracted contract

Each four-page PDF has 36 widgets, 33 XFA field records, and 79 PDF field records. The normalizer identifies 31 localized line fields in both languages: 29 decimal values and two Boolean controls (lines 25900 and 26400), each with one widget. Two exact-path AcroForm-only mappings cover repeated line 9 amounts (occurrences 0 and 1); bilingual source labels identify the total repayments of the Home Buyers’ Plan and Lifelong Learning Plan. Scoped read/fill now covers all 31 tax fields. Five remaining widgets are four Clear Data actions and one localized Line 15 note; their two XFA paths and control reasons are pinned per language. Ingestion validates the artifact hash, semantic/widget counts, zero unclassified tax widgets, and exact exclusions before publishing `supported` capability.

The native/XFA control defaults for lines 25900 and 26400 read as `false` (present), not blank. This distinction is preserved and tested; the package roundtrip selects line 25900 and clears line 26400.

## End-to-end verification

`tests/test_t1_schedule7.py` checks the exact line set, source and crawl provenance, localized descriptions, types, widget coverage, default Boolean state, and blank decimal values. For each language it fills and reads back all 31 fields and generates the selected Ontario T1 return in the same `fill-package` request. The public-CLI regression also tests ingest → describe → blank read → fill → populated readback of all fields, validates read schemas, and confirms both default false checkbox values. Negative tests reject manifest count or exclusion drift. The package report leaves schedule applicability unevaluated and tax validation unimplemented. Synthetic values verify bindings and state handling only; they do not calculate RRSP deductions, HBP/LLP activity, or tax outcomes.

The opt-in PDF.js batch test independently verifies all 31 mapped values in both languages after exact readback. It checks all decimal fields and both Boolean states, including the explicit unchecked state on line 26400. It passes in both languages using Ubuntu Chromium libraries already extracted under `/tmp/cra-pdfjs-libs`; no system packages or repository dependencies changed. Tax calculations remain written-only; Schedule 7 HBP/LLP eligibility and amounts are not derived. See `tests/test_pdfjs_render.py::test_t1_schedule7_all_mapped_fields_render_bilingually`.
