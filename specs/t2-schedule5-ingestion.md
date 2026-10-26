# T2 Schedule 5 ingestion slice

## Scope and provenance

Schedule 5 is referenced by the pinned bilingual T2 return. Its 2025 fillable PDFs were selected from the CRA schedule inventory and acquired from the localized official form pages:

- [English T2 Schedule 5](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch5.html), PDF SHA-256 `5ff8358b34b6da5d0477c13a088bb94759052f198266f70327891853985f746d`.
- [French T2 Schedule 5](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch5.html), PDF SHA-256 `9aa1ecc052f63fbfdca949ee9416f0b9adc3b6e9cacafc7b1400cd3cbe708962`.

The bilingual manifests preserve localized titles, purposes, landing pages, PDF URLs, and discovery snapshot hashes in `data/sources/t2-schedules/`. Ingesting each edition alongside its T2 return resolves the source's Schedule 5 dependency with `written_only` logic; the catalog does not infer whether a corporation must file the schedule.

## Extracted structure and selected output

The English PDF has 8 pages, 515 PDF fields, 349 widgets, and 358 XFA template fields. The French PDF has 8 pages, 507 PDF fields, 349 widgets, and 358 XFA template fields. The normalizer retains 216 candidates in each language, including alphanumeric amount codes and printed line fields. Both artifacts remain `unsupported_xfa` for whole-form read and fill.

Line 103 is the decimal value for total salaries and wages paid in Newfoundland and Labrador. Its localized description, single widget, page index, bounding box, XFA dataset path, and PDF field path are retained. The selected field reads blank distinctly from zero and roundtrips `12345.67` into a generated Schedule 5 in both languages. The T2 package test generates the return and Schedule 5 together with readback. It does not calculate jurisdiction allocations or other schedule values.

The supported package slice now covers the earlier 270 candidates plus 52 repeated provincial amount-code cells: 26 codes with two distinct occurrences each, for 322 semantic fields in each language. The new fields preserve their localized `Instance`/`Cas` labels, exact XFA and PDF paths, and individual widget bounds rather than collapsing repeated cells. The previous 270 fields include 188 printed decimal candidates, 12 printed text candidates (including regulation and certificate-number inputs), 16 jurisdiction checkbox candidates, 51 additional Part 1 allocation-table cells, and three corporation header values. The checkboxes have one XFA on value (`1`) and exact native widgets with `/1` and `/Off` appearance states; the catalog maps their implicit unchecked value to false only after verifying each row path and widget. The header includes a business-number identifier, corporation name, and ISO tax-year-end date. The extra C/E/F allocation cells are stored with stable row/column field keys because they have no printed line numbers. Their localized accessible descriptions preserve the printed formulas as `written_only` rules; the pipeline does not calculate them. Bilingual package tests write and read back all 322 values together, including both checkbox states and both occurrences of each amount code. An independent PDF.js batch test checks every rendered value and checkbox state after exact readback. The other XFA fields and whole-form capability remain unsupported.

The French field path contains `Rangée` and `Cellule`. This exposed an ASCII-only XFA path validator; the runtime now accepts Unicode letters in local XML element names, and the French roundtrip covers that behavior. PDF.js independently confirms that line 103 is visible in both languages.

The full pinned-tree rebuild applies the Schedule 5 mappings to the working catalog: both language artifacts retain 322 semantic candidates, including the 52 provincial amount-code occurrences, all 51 allocation-table cells, three corporation header fields, and 16 verified single-checkbox bindings. The 36 remaining XFA paths per artifact are page metadata, clear-data actions, and note/footnote controls; catalog accounting classifies all 358 XFA fields and all 349 widgets, with zero unclassified XFA fields, widgets, or PDF fields. The bilingual catalog stores all 48 Part 1 formula instructions as `written_only`. The 116-artifact SQLite replay passes integrity and foreign-key checks; discovery completeness and whole-form readiness remain unassessed/unsupported.

## Scoped end-to-end read/fill contract

Both pinned 2025 artifacts now declare `T2SCH5-2025-fillable-tax-fields-v1`. The public CLI reads all 322 tax-data fields, validates the read envelope against the shared JSON Schema, fills all 322 values, and verifies exact populated readback in English and French. Each artifact exposes 322 normalized widgets and explicitly accounts for 27 excluded action/note widgets and 36 excluded XFA paths covering page metadata, Clear Data actions, warnings, and informational notes. No widget, PDF field, or XFA field is unclassified. Scope tests reject field-count and excluded-path drift, and the focused Schedule 5 suite passes nine tests. This enables scoped catalog `read` and `fill` support; remaining dynamic XFA controls are still excluded, and the 48 formulas remain written-only.

Run `uv run pytest -q tests/test_t2_schedule5.py`. The optional visual checks are in `tests/test_pdfjs_render.py` and require the renderer setup documented in `tools/pdfjs-xfa-renderer/README.md`.
