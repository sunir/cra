# T1 Ontario schedule 5006-C (ON428) slice

## Source and scope

The bilingual package crawl discovers 5006-C as the Ontario tax form. Its English and French landing pages identify it as the form used to calculate Ontario tax and link to the 2025 accessible fillable PDFs. The ingestion manifests were generated from the corresponding crawl pages with `manifest-from-discovery --crawl ... --form 5006-C --role schedule` and include source-page hashes and exact PDF URLs.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields |
|---|---|---:|---:|---:|---:|
| English | `13902084cf55966ca3cccb103190e49991d1f44d50991e29613f82b06dbd551e` | 4 | 313 | 158 | 163 |
| French | `6062e76699e23cfdf9d0ea15268d5971f86008207093090daef535e2f8663a16` | 4 | 310 | 158 | 163 |

The complete scoped contract now maps all 154 tax fields in each language to 154 widgets: 134 writable values and 20 read-only calculated or static outputs. The four remaining PDF widgets are Clear Data actions. Nine unresolved XFA paths are those actions plus eight page-number metadata fields; manifests pin the exact paths, counts, and reasons before ingestion publishes scoped read/fill support.

## Line 12 decimal path

Line 12 accepts a decimal for the spouse or common-law partner amount. Both language editions have a unique AcroForm-only binding, a localized accessible description, and one writable widget. The runtime reads blank as null, fills `1234.56`, reads it back, and returns the language-specific widget rectangle:

- English: `[393.001, 351.717, 462.002, 374.998]`
- French: `[393.001, 342.72, 462.002, 366.001]`

PDF.js confirms the value is visible in both PDFs.

## Tax-bracket chart, lines 2–8

The bilingual chart has five bracket columns and seven repeated fields per column (35 fields total). The mapper binds each exact XFA path to one exact AcroForm field and widget, checks the printed line and localized accessible label, and uses the bracket column as the occurrence (0–4). Line 5 is a percentage; all other lines are decimals. Lines 3, 5, and 7 are retained as read-only calculated outputs. The other 20 cells are writable inputs.

The package test reads all 35 values and bounding boxes, fills the 20 writable values, verifies readback, confirms calculated outputs are unchanged, and rejects a write to a read-only field in both languages. PDF.js independently checks all 20 writable values in each language. Calculation and bracket-selection instructions remain sourced text; no tax logic is executed.

## Ontario health-premium worksheet table

The page-four worksheet has 19 decimal cells in both editions: three cells for taxable-income line 2, then four cells for each of lines 4, 6, 8, and 10. The mapper uses stable `field_key` identifiers for these cells because the printed 89 identifier only labels some result cells and is absent or misleading for other cells. Each mapping checks the localized bracket/formula label, decimal format picture, explicit no-bind state, exact PDF alias, and unique widget. The formulas are preserved as written descriptions only.

Package tests read all 19 values and bounding boxes, fill them, and verify readback in both languages. PDF.js appearance checks cover all 19 cells per language. These checks confirm the cells are writable; they do not perform the health-premium calculation.

## Page-three repeated tax amounts

Nine additional decimal fields are mapped bilingually: three occurrences of printed line 65 (two case inputs and the Ontario surtax amount), two occurrences each of lines 68, 77, and 80. The mapper keys each occurrence against its exact bilingual XFA label and template path, including the line 77 transfer field stored under the line 78 subform. Package tests cover all nine fields, widget boxes, fill, and readback; PDF.js checks their rendered values in both languages. The associated written calculations remain non-executable.

After replay of the page-three mappings, ON428 had 145 normalized widgets and 9 unclassified widgets per language. The final nine fields (line 1 in two contexts, line 14, repeated line 24, line 13 transfer, two Schedule 9 source amounts, and line 89) are now mapped. Current coverage has 154 normalized widgets, zero unclassified widgets, four unmapped controls, and nine excluded XFA paths per language. The catalog-wide unresolved-XFA count is reported in the current catalog report.

After the first full 122-artifact replay, each ON428 language had 117 normalized widgets and 37 unclassified widgets. The chart accounted for 35 additional widgets. The later health-premium table mapping adds 19 more per language; after replay, ON428 has 136 normalized widgets, 18 unclassified widgets, 22 unmapped widgets, and 27 unresolved XFA paths per language. Catalog-wide unresolved XFA fields: 2,531. SQLite integrity is `ok` with no foreign-key violations.

## Verification

`tests/test_t1_ontario_schedule.py` verifies source hashes, bilingual metadata provenance, all 154 semantic fields, line 12 and chart paths, page-three repeats, health-premium cells, calculated-field protection, geometry, and public-CLI full read/fill/readback. The CLI test validates the read schema, fills all 134 writable fields, preserves all 20 read-only values, and rejects writes to a calculated output. Negative cases reject manifest count or exclusion drift. The opt-in `test_t1_5006c_all_writable_tax_fields_render_bilingually` independently checks visible output for all 134 writable values after exact readback; it requires the PDF.js/Playwright system dependencies.

```sh
uv run pytest -q tests/test_t1_ontario_schedule.py
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py -k t1_5006c_line_12
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py -k t1_5006c_tax_chart_writable_cells
```
