# Ontario ON479 worksheet (5006-D1) bilingual ingestion slice

## Sources and structure

The 2025 Ontario package crawl links the English and French CRA landing pages for Worksheet ON479. Its official purpose text says it provides calculations needed to complete Form ON479, Ontario Credits. The crawl-derived manifests `data/sources/t1-ontario/5006-d1-fill-25e.manifest.json` and `5006-d1-fill-25f.manifest.json` pin the accessible fillable PDFs and localized source metadata.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields |
|---|---|---:|---:|---:|---:|---:|
| English | `1afaab06f8aae6c00bd454973c77e0e9fac96671e07d2cb0a258c483cf21025d` | 1 | 85 | 40 | 42 |
| French | `8fa53a05b6895592ef38bf003521130175928ef5063ab746f1616661dccf6e66` | 1 | 85 | 40 | 47 |

The generic printed-identifier heuristic cannot normalize most worksheet controls: parent lines repeat across nested chart columns, and French/English template structures differ. A reviewed exact-path normalizer now maps all 38 tax fields in each language. The line 16 political-contribution chart contains 21 decimal/percentage cells across three threshold columns; contextual IDs retain the chart column and subline, while localized accessible descriptions retain the source instructions and thresholds. Line 20 has 17 amount/rate cells, including repeated occurrences on lines 3, 11, and 12. All exact paths bind to one native PDF widget. Thirteen calculated values remain read-only; 25 values are writable. The manifests pin hashes, field/widget counts, and exact exclusions for the Clear Data control, note button, page metadata, and five French internal stylesheet fields. No tax-data widgets remain unclassified, so scoped read/fill is supported for this bilingual edition. Calculations and eligibility rules remain written-only.

The five French XFA fields under `form1.designer__stylesheet` are now explicitly classified as `internal_layout_metadata`. They are XFA style definitions, not worksheet values. Coverage passes their full template paths to the accounting classifier so nested designer metadata is not mistaken for an unreviewed tax field. The bilingual CLI regression confirms zero unclassified XFA fields in both languages while retaining the five paths in the French exclusion set.

## Transfer to ON479

The worksheet's line 20, line 13 field says to enter the total claimed amount on line 20 of Form ON479. The localized ON479 source identifies line 20 as CRA line 63300. Ingestion stores this cross-document `writes_to` reference from ON(Schedule) line `20.13` to 5006-TC line 63300. `ingest-tree` prioritizes the destination form so it can corroborate the bilingual destination label before it records this reference.

The bilingual package test fills the worksheet with a caller-supplied completed amount, reads it as a supporting document, transfers that amount to generated ON479, and verifies both values by readback alongside a caller-supplied T1 line 10100. It does not calculate the worksheet amount, determine eligibility, or claim whole-form support.

## Verification

`tests/test_t1_ontario_worksheet_d1.py::test_ontario_worksheet_d1_complete_scoped_contract_through_cli` exercises full blank read, schema validation, all 25 writable values, exact populated readback, preservation of 13 read-only values, widget geometry, and rejection of read-only writes in both languages. Scope drift is rejected for changed semantic counts or exclusion paths. The existing bilingual package test still transfers the caller-supplied final amount to ON479 line 63300 and verifies both generated documents. `tests/test_ingest_tree.py::test_ingest_tree_indexes_worksheet_destination_after_on479_target` verifies the atomic catalog build records the reference even when the source directory sorts the worksheet before the target. `tests/test_pdfjs_render.py::test_t1_5006d1_all_writable_fields_render_bilingually` checks all 25 visible writable values per language when the optional Chromium dependencies are available.

A fresh replay ingested all 132 pinned artifacts. The five French `designer__stylesheet` paths are explicitly classified as `internal_layout_metadata`; the English and French artifacts both have zero unclassified XFA fields and complete semantic tax-data coverage. The report marks all 64 supported bilingual form editions complete. SQLite integrity is `ok` with zero foreign-key violations. Verification on 2026-10-14: `tests/test_t1_ontario_worksheet_d1.py` (6 passed), `tests/test_catalog_report.py` (3 passed), and `tests/test_pdfjs_render.py::test_t1_5006d1_all_writable_fields_render_bilingually` (2 passed).
