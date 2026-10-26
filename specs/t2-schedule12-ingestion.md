# T2 Schedule 12 bilingual ingestion

## Scope and sources

Schedule 12 is a current edition found through the expanded bilingual T4012 appendix index. Its 2026 accessible fillable PDFs are selected from the pinned inventory by `manifest-t2-schedule`; each manifest retains the exact PDF URL and source-page title and purpose evidence. The purpose comes from each CRA landing page and remains marked `source_text_candidate`.

| Language | PDF | SHA-256 | Pages | PDF fields | Widgets | XFA fields | Semantic candidates |
|---|---|---|---:|---:|---:|---:|---:|
| English | `t2sch12-fill-26e.pdf` | `15f17ad70ea1eec7f4ba69fd451ea91b89a5ae7ec88f830b2a175e9f767972f6` | 9 | 793 | 565 | 576 | 525 |
| French | `t2sch12-fill-26f.pdf` | `17bb67e224d454a75fceb1d3fe238740f1d8bc235bda9c9e0598f8f19db13d04` | 9 | 785 | 565 | 576 | 525 |

The 525 candidates per language comprise 482 decimal amounts, 40 country text entries, the corporation name, business number, and fiscal-year-end date. The Part 8 regular- and successor-expense tables and Part 9 regular- and successor-expense tables add ten rows across their country and amount columns, tied to localized printed headings, visible box numbers, exact XFA paths, and widgets. In English, 375 bindings use candidate XFA data paths and 150 use AcroForm-only paths with explicit no-bind evidence; French has 374 and 151 respectively, reflecting language-specific explicit no-bind XFA fields. Each candidate has one widget and crop-relative top-left geometry. The date API uses ISO `YYYY-MM-DD`, while the PDF displays compact `YYYYMMDD`. The remaining XFA paths are page counters, note fields, and clear-data controls without tax-value widgets; scoped support is described below, while dynamic XFA behavior remains unimplemented.

## Verified input/output slice

`tests/test_t2_schedule12.py::test_t2sch12_all_semantic_fields_roundtrip_bilingually` loads both pinned PDFs, verifies title/purpose provenance, checks all 525 value types, binding states, and widget rectangles, reads every field as blank, fills all 482 decimal values, 40 country values, and valid identity/date examples, and reads back the exact value map with no field-level issues. It also checks SQLite integrity and foreign keys. Tax validation remains unimplemented.

`tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually` independently checks that all 525 values display in PDF.js. This optional browser test is skipped in the default suite; both language cases pass with Chromium runtime dependencies extracted into temporary user-space libraries.

Run `uv run pytest -q tests/test_t2_schedule12.py`.

The latest full 122-artifact replay reports 4,300 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations. Schedule 12 has 525 normalized PDF fields and widgets per language, zero unclassified tax-data widgets, and 51 unresolved XFA paths per language: 18 page metadata fields, two Clear Data actions, and 31 informational notes. The widget-order mapper adds 36 decimal occurrences from repeated printed line identifiers; it requires explicit localized line labels, explicit no-bind metadata, writable numeric controls, and one exact PDF widget per source path. Exact-path Part 1 fields run first and retain their distinct field-key identities. The four Part 8/9 tables are mapped only when the source page contains the matching section, localized table heading, printed amount codes, cell sequence, and a unique writable widget on the expected page.

The Part 1 increment maps the regular and successor available amounts plus each corresponding opening balance as separate semantic decimal fields. The Part 2 increment maps amount code 2A occurrences 1 and 2 using localized Instance/Cas labels and one exact widget per occurrence. Each mapping requires the expected printed line, localized Regular/Successor and Amount/Balance description, explicit no-bind state, numeric picture, and exactly one writable PDF widget; tests verify their field keys and separate values.

## Scoped end-to-end read/fill contract

The English and French 2026 artifacts now declare `T2SCH12-2026-fillable-tax-fields-v1`. The public CLI reads all 525 tax-data fields, validates the complete read envelope against the shared JSON Schema, fills all 525 values, and verifies exact populated readback in both languages. Each manifest pins 525 writable fields/widgets, 40 excluded action/note widgets, and all 51 excluded XFA paths; no tax data is unclassified. Tests reject field-count and excluded-path drift. The focused suite passes five tests, including direct catalog roundtrip and bilingual CLI coverage. The 482 sourced arithmetic values and formula instructions remain written-only; tax validation is not implemented.

The latest full source-tree replay rebuilt all 122 artifacts across 61 catalogued editions. The refreshed report marks 37 editions as bilingual scoped read/fill supported; Schedule 12 is supported in both languages. SQLite reports `integrity_check: ok` and zero foreign-key violations.
