# Ontario ON-BEN application (5006-TG) bilingual ingestion slice

## Source and applicability context

The Ontario 2025 T1 package crawl links the CRA's English and French ON-BEN pages. The selected accessible fillable PDFs are the 2025 versions used to apply for the 2026 Ontario Trillium Benefit and Ontario Senior Homeowners' Property Tax Grant. The manifests `data/sources/t1-ontario/5006-tg-fill-25e.manifest.json` and `5006-tg-fill-25f.manifest.json` preserve that distinction: the PDF/filing context is 2025 while the benefit period is 2026.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields | Semantic candidates |
|---|---|---:|---:|---:|---:|---:|
| English | `1a20ce57e5fc7d99f09cec284b29413229aed11b893df57fc99c214d4bda3d5a` | 2 | 68 | 37 | 40 | 35 |
| French | `42ab28a3b3514a04225281fe27da45183faac08c9c5b91731523d9ce0f77bc50` | 2 | 68 | 37 | 40 | 35 |

The semantic contract includes ten existing line candidates, 24 Part B payment-row cells, and the Part C spouse-address field. Table cells use stable row/column identifiers, localized descriptions, exact PDF field paths, and widget geometry. The month-count column has semantic type `integer` in both languages although its underlying control differs: English is a text field and French is a numeric field. Runtime validation accepts digit-only strings and distinguishes invalid integer representations from blank values. The other row fields are address text, six-character postal-code text, decimal payment amounts, a Boolean long-term-care-home choice, and payee text.

The form now has scoped bilingual read/fill support for all 35 semantic values. This includes 35 mapped widgets, zero unclassified widgets, two excluded Clear Data widgets, and five unresolved XFA paths (the localized Clear Data action plus four page-number metadata fields). The manifests pin the source hashes, field/widget counts, and exact excluded XFA paths; ingestion rejects count or path drift. The application is a separate Ontario benefit application, not a value transfer into the T1 return. Eligibility conditions are preserved in localized field descriptions; the pipeline does not decide eligibility or calculate benefits.

## Verification

`tests/test_t1_ontario_onben.py` verifies pinned hashes, bilingual metadata, all four rows' field identifiers and types, geometry, integer validation, the full blank and populated CLI contracts, JSON Schema validity, all-field readback, and rejection of manifest scope drift. The PDF.js check independently confirms the month count is visible in both localized field paths; it is a focused appearance check rather than full-field visual coverage.
