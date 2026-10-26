# T1259 bilingual AcroForm row-context extraction

Generic intake was run against CRA index-selected English and French T1259 PDFs using extractor v4 in a clean isolated SQLite database. The deterministic proposals remain review-required; this is evidence coverage, not semantic approval.

| Language | PDF SHA-256 | Fields | Row-label candidates | Printed-number candidates | Non-unknown value types |
|---|---|---:|---:|---:|---:|
| en | `1a94cb985e5f42cb2d1de1b74b58717c664698c65000430118742089dbc1ef2d` | 91 | 85 | 66 | 87 |
| fr | `08d4a305536a0aeeb346b036c43ff79d517c47ec88608c2eefcf4806be7da916` | 91 | 85 | 66 | 87 |

Both `describe-intake` responses passed `generic-intake-result.schema.json`. Candidate descriptions cite `adjacent_pdf_text_row`; type candidates expose methods including `adjacent_currency_symbol`, `row_label_keyword`, and `pdf_widget_type`. Wrapped instruction lines are grouped and their text-span rectangles remain in the widget evidence. No OCR or LLM was needed for these digital PDFs.

Isolated SQLite quick check: `ok`; foreign-key violations: 0.
The 600 MB corpus database had previously passed `quick_check` with zero FK violations after batch 030. A new full scan during this turn was stopped after host I/O pressure left it waiting at 322 MB read; no failure was reported.
