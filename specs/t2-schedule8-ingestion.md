# T2 Schedule 8 bilingual ingestion

## Scope and sources

The current 2026 Schedule 8 PDFs are selected from the pinned bilingual T4012 appendix inventory with `manifest-t2-schedule`. The landing pages provide localized titles and purpose statements; the XFA templates provide the printed column headings and repeated row geometry.

| Language | PDF | SHA-256 | Pages | PDF fields | Widgets | XFA fields |
|---|---|---|---:|---:|---:|---:|
| English | `t2sch8-fill-26e.pdf` | `29433bf6901dfee8b86d4154bc05042c4307abface89a63db343f8b22d3be540` | 4 | 263 | 204 | 209 |
| French | `t2sch8-fill-26f.pdf` | `1461b558d19f261c2b0e30a144da5ae1d5f90d88207f984e42e31b19a24933fc` | 4 | 262 | 204 | 209 |

The XFA template splits the wide Part 2 CCA table into three horizontal fragments. Their shared row numbers and column headings identify 22 columns across eight fixed row slots. Header extraction reads the printed column ordinal, optional printed line number, and localized text from each header cell, then joins it to the exact data path for the matching row and cell. This creates 176 bilingual row/cell candidates: eight class-number text inputs, eight CCA percentage fields, and 160 decimal values. The remaining seven candidates are the corporation name, business number, and tax year-end header fields; the line 101 Yes/No choice; and three summary amount fields. The header identity fields use exact localized labels and unique XFA dataset paths. The tax year-end field also has a source-evidenced AcroForm alias: English exposes the child text field, while French stores the value on its parent group and retains a separately named child widget. The alias is explicitly recorded and checked by the writer. A row occurrence is promoted only when all eight localized row labels, distinct exact template paths, explicit XFA no-bind states, and unique AcroForm paths agree.

Calculation wording in the localized table headings is retained as `written_only` rule text and linked to its row field. For example, row 1, column 22 says to compute UCC at year-end as column 10 minus column 21. The pipeline stores this instruction bilingually and does not calculate it.

## Verified input/output slice

`tests/test_t2_schedule8.py::test_t2sch8_all_table_cells_and_outputs_roundtrip_bilingually` checks the sourced title/purpose, all 22 column identifiers, eight occurrences per column, field types, localized descriptions, exact widget geometry, and a bilingual written-only calculation rule. It reads all 183 candidates blank, fills all 183, and checks exact readback with no field issues in both languages. Both SQLite integrity and foreign keys are checked.

The two PDFs contain 209 raw XFA fields. Each language has 183 semantic fields, 184 normalized widgets (the extra widget is the line 101 radio group), 20 excluded action/information widgets, and 25 excluded XFA paths. All fields, widgets, PDF fields, and XFA nodes are accounted for; parent PDF field names are classified through their descendant widget only when every descendant has the same known control reason. Scoped read/fill support is pinned in both manifests, including exact excluded XFA paths. The optional PDF.js batch checks passed for all 182 non-Boolean candidates and the line 101 radio choice in both languages. The run used temporary user-space Ubuntu libraries under `/tmp/cra-pdfjs-libs`; no system packages were changed.

The public CLI end-to-end tests validate complete blank reads against the shared schema, fill all 183 values, and confirm exact populated readback in English and French. They also check that excluded controls have expected reasons and that field-count and exclusion-path drift fails ingestion. The focused suite passes six tests. A fresh replay of all 122 source PDFs supports 47 bilingual editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations.

The current full-tree replay also verified the 2026 manifests against the shared scope validator. Its expected unmapped widget count is 20 per language: four Clear Data buttons and sixteen informational note buttons; the 25 excluded XFA paths additionally include page metadata. The T2SCH8 suite passes all six tests, and the latest 142-artifact replay finishes with database integrity `ok` and no foreign-key violations.

Run `uv run --active pytest -q tests/test_t2_schedule8.py`.
