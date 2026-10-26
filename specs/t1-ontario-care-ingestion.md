# Ontario CARE Schedule ON479-A (5006-TCA) bilingual ingestion slice

## Sources and scope

The 2025 Ontario T1 package crawl links official English and French CRA pages for the Ontario Childcare Access and Relief from Expenses (CARE) tax credit. The manifests in `data/sources/t1-ontario/5006-tca-fill-25e.manifest.json` and `5006-tca-fill-25f.manifest.json` are derived from those pages and pin each accessible fillable PDF, localized title and purpose, source URL, edition, and SHA-256.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields | Semantic candidates |
|---|---|---:|---:|---:|---:|---:|
| English | `e4b91dd5f55e76396fe1b875f5dd9a1d4de37bb16c7da8d29b07a8af5f86bc1f` | 2 | 39 | 14 | 17 | 12 |
| French | `450ffc7b2afe4f1851a625a2f7efeb9c146dfba75270805d61abd6c5d2993fb1` | 2 | 39 | 14 | 17 | 12 |

The scoped bilingual edition now supports all 12 tax-data fields for read and fill. The four added family-income chart values are line 1 and line 3, each with distinct You/Supporting persons occurrences. Line 1 uses the verified nested PDF numeric-field alias; line 3 uses explicit XFA no-bind plus its exact PDF path. Every field has a localized description, positive-area widget geometry, and verified value roundtrip. The manifests pin the 12 fields and exclude two Clear Data widgets plus page-number metadata; no data fields or controls are unclassified.

## Transfer to Ontario Credits (ON479)

Line 8's official localized description states that the supplied credit amount is entered on line 63050 of Form ON479. Ingestion retains a bilingual `writes_to` reference from 5006-TCA line 8 to 5006-TC line 63050. A package test reads a completed CARE schedule, transfers its supplied line 8 amount into a generated ON479 alongside the T1 return, and verifies exact PDF readback. It does not calculate the credit, infer eligibility, or decide whether the form applies.

Other calculations and zero-floor instructions remain sourced as written-only rule candidates. PDF.js independently confirms all 12 field values are visible in both language PDFs.

## Verification

`tests/test_t1_ontario_care.py` checks source hashes, localized metadata, all 12 field types and bindings, geometry, complete blank reads, full CLI fill/readback, written-only instructions, destination reference, package transfer, and manifest drift rejection. The focused suite passes eight tests. `tests/test_pdfjs_render.py::test_t1_5006tca_all_writable_fields_render_bilingually` verifies all 12 values in both languages; both renderer cases pass. A fresh replay of all 122 source PDFs supports 50 bilingual editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. The line 8 transfer appearance test remains as a focused regression.
