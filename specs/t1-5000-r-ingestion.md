# T1 5000-R return ingestion

The bilingual 2025 5000-R accessible fillable PDFs are acquired from the official CRA landing pages. CRA identifies this return for residents of Saskatchewan, Manitoba, New Brunswick, Nova Scotia, and Prince Edward Island for the current year. The landing page snapshots, localized title/purpose candidates, direct PDF URLs, and SHA-256 hashes are retained in the manifests and discovery evidence under `data/sources/t1-national/` and `specs/evidence/discovery-5000-r-2025-*.json`.

Exact-path normalization now produces 268 aligned semantic candidates per language: 252 writable fields and 16 read-only calculations. The mappings cover identity, tax identifiers, province choices, certification, elections, repeated amounts, line 26600's foreign-property choice, the five-column federal tax table, and line 49000's preparer-fee choice. The form uses its own layout paths where they differ from the Ontario/Alberta return variants. All 17 remaining XFA paths are page metadata or the Clear Data action; all eight Clear Data widgets are excluded explicitly.

The bilingual E2E uses public CLI ingest, describe, read, fill, and readback
commands, clearing common LLM credential variables from subprocesses. It fills
the entire 252-field writable scope, reads back all 268 fields, confirms the
16 protected values remain unchanged, and renders both the blank and
populated pages with PyMuPDF to verify every writable value changes pixels
inside a catalogued widget rectangle. It also verifies CRA landing-page
purpose provenance and source-tree replay. `describe` exposes a
field-specific `fill_values_schema`; the E2E validates all 252 supplied values
and confirms unknown field IDs are rejected by that schema. Ingestion declares
`5000-R-2025-select-provinces-mapped-tax-fields-v1` as supported for this
mapped scope; it does not evaluate tax rules. Tests:
`tests/test_t1_5000r_ingestion.py` and the shared regression
`tests/test_t1_identity_fields.py`.
