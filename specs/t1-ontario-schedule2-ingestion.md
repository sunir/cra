# Ontario Schedule ON(S2) (5006-S2) bilingual ingestion slice

## Sources and scope

The 2025 Ontario T1 package crawl links the English and French CRA landing pages for Schedule ON(S2), which transfers unused provincial amounts from a spouse or common-law partner. The manifests in `data/sources/t1-ontario/5006-s2-fill-25e.manifest.json` and `5006-s2-fill-25f.manifest.json` are derived with `manifest-from-discovery` from those crawl pages. They pin the official accessible-fillable PDFs, landing-page title and purpose evidence, language, edition, and SHA-256.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields | Semantic candidates |
|---|---|---:|---:|---:|---:|---:|
| English | `68f31464aa25c9a450e940f403fe94ece384a3d5310bda34e360abbb205e2642` | 1 | 30 | 15 | 17 | 14 |
| French | `071e2a13484affeb2b252fdd8bf126ab6cc9616c03dd6362ccb2c4a08e9d6ca3` | 1 | 30 | 15 | 17 | 14 |

The scoped 2025 Ontario edition is supported for read and fill in both languages. Four additional no-bind amount fields are mapped through exact localized XFA labels and exact AcroForm paths: the line 5 ON428 line 8 operand, line 8, and line 9 occurrences 1 and 2. Line 5's operand uses a `field_key` because the input has no separate printed line number; both line 9 instances retain distinct occurrences. All 14 tax-data fields have one writable widget and localized descriptions. One Clear Data widget and two page-number XFA fields are excluded and pinned in each manifest; no PDF fields, widgets, or XFA fields remain unclassified.

## Sourced transfer and written instructions

Line 11's localized accessible description says the provincial amounts transferred from the spouse are entered on line 58640 of Form ON428. Ingestion stores this as a bilingual `writes_to` reference from 5006-S2 line 11 to 5006-C line 58640. A package test reads a completed ON(S2), generates a T1 return and ON428, transfers the exact source value to the referenced target field, and verifies all generated values through independent catalog readback. The test supplies the ON(S2) line value; it does not calculate the transfer or infer its applicability.

Localized descriptions also retain calculations and conditions such as adding lines 1–3, subtracting lines 4 and 10, and entering zero when a result is negative. The catalog records these as written-only calculation and zero-floor rule candidates. No arithmetic or eligibility logic is executed. PDF.js independently confirms the line 11 amount is visible in the English and French outputs.

## Verification

`tests/test_t1_ontario_schedule2.py` verifies pinned hashes, bilingual localized purpose, all 14 candidate types and exact bindings, blank/present semantics, bounding-box evidence, written-only rules, sourced transfer evidence, package readback, the 5006-S2-to-5006-C transfer, full CLI blank/fill/readback, and manifest scope-drift rejection. The focused suite passes six tests. `tests/test_pdfjs_render.py::test_t1_5006s2_all_writable_fields_render_bilingually` independently checks visible output for all 14 fields in both languages; both renderer cases pass. The earlier line-11-only appearance check remains as a focused transfer regression.
