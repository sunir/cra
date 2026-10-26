# T2 Schedule 348 bilingual input pipeline

Schedule 348 is a one-page XFA form for corporations with more than one
certificate number for the Nova Scotia digital animation tax credit. The
English and French source PDFs and form pages are pinned in the manifests under
`data/sources/t2-indexed/T2SCH348/`.

Each language has 42 scoped fields: the corporation business number, name, and
tax year-end, plus 19 certificate-number inputs (line 100), 19 amount inputs
(line 200), and the line 300 total. The header mappings use exact XFA paths and
native PDF widget matches. The tax-year-end field uses a verified PDF widget
alias because its XFA dataset path differs from the nested PDF field path. All
fields have localized descriptions and widget geometry. The single Clear Data
button is catalogued as a non-tax action; all 43 widgets and XFA controls are
accounted for, with no unclassified controls.

The first-page purpose sentence is stored with source-PDF hash provenance in
each language. The three first-page directions are also stored as localized,
source-page-linked written-only rules: when to use the schedule, which
documents to file with the T2 return, and the line-300 transfer to Schedule 5
line 569. The transfer links to the mapped line-300 field and a printed
`writes_to` reference. Ingestion verifies each quoted rule text against its
hash-pinned PDF page before committing it. These rules are not executed and
the destination amount is not transferred automatically.

`tests/test_t2_additional_certificate_schedules.py` ingests each pinned PDF into SQLite, queries the
localized contract, reads all 42 fields blank, fills synthetic identifiers,
dates, text, and amounts, then verifies all values and geometry on readback.
It also checks the three written-only directions and line-300 reference in the
normalized SQLite rule tables, including idempotent source replay.
The public catalog marks this reviewed scope read/fill supported; it does not
claim broader Schedule 348 editions or executable tax rules. Independent
PDF.js checks verify all 42 values are visible for both language PDFs:

```sh
uv run pytest -q tests/test_t2_additional_certificate_schedules.py
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_t2_additional_certificate_schedule_all_mapped_candidates_render_bilingually
```

The same manifest-driven mapping and test contract now cover the closely
related [Schedule 351](t2-schedule351-ingestion.md).
