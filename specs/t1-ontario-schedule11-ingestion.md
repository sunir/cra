# Ontario Schedule ON(S11) (5006-S11) bilingual ingestion slice

## Sources and scope

The 2025 Ontario T1 package crawl links English and French CRA landing pages for Schedule ON(S11), which calculates Ontario tuition and education amounts and amounts to transfer or carry forward. The manifests `data/sources/t1-ontario/5006-s11-fill-25e.manifest.json` and `5006-s11-fill-25f.manifest.json` derive from those crawl pages and pin the accessible fillable PDFs, localized names and purposes, exact URLs, and SHA-256 values.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields | Semantic candidates |
|---|---|---:|---:|---:|---:|---:|
| English | `4a570c703631cf479546c8e634b2e6651f36f0c124a18b1685daf174bb56fe72` | 1 | 22 | 10 | 12 | 9 |
| French | `e4d6e0820d6eea94fda76e7533cb43bf255eef15b5cc6051a70451cf5a9459c4` | 1 | 22 | 10 | 12 | 9 |

Seven printed line candidates already had localized accessible descriptions, decimal types, candidate AcroForm bindings, and widget geometry. The remaining two mapped inputs are line 8's carryforward amount and the line 8 amount from ON428 used as a line 2 operand. The latter uses a `field_key` identity rather than misusing the referenced line number as its own printed identifier; it retains a bilingual `supported_by` reference to ON428 line 8. Scoped read/fill now covers all nine semantic decimal fields in each language. The manifests pin the one Clear Data action and two page-number metadata paths; no tax field or widget is unclassified.

## Source reference and written instructions

Line 3 cites line 31 of Form ON428. Ingestion recognizes this localized accessible-label pattern and stores a bilingual `supported_by` reference from 5006-S11 line 3 to 5006-C line 31. The package test reads a completed ON428 as supporting input, transfers its supplied amount into the generated ON(S11), and verifies the return and schedule outputs by readback. The return’s line 10100 and ON(S11)’s line 1 are caller-supplied. The pipeline does not calculate amounts or determine eligibility.

The line 4 subtraction and zero-floor instruction and line 8's line 6 minus line 7 calculation remain written-only rules. Other descriptions preserve the schedule's amount sources and calculation text without executing tax logic.

## Verification

`tests/test_t1_ontario_schedule11.py` verifies source hashes, bilingual metadata, all nine candidate types and geometry, both ON428 source references, written-only rules, blank reads, all-nine-field fill/readback, and ON428-to-schedule package transfer/readback. `tests/test_t1_ontario_schedule.py::test_5006_s11_complete_scoped_contract_through_cli` verifies public CLI ingest → describe → full blank read → fill → populated readback and JSON Schema conformance in English and French. Manifest drift tests reject a changed count or excluded path. The opt-in PDF.js test independently confirms that all nine mapped values render visibly in both languages.
