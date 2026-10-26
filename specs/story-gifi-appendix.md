# Bilingual RC4088 Appendix A GIFI catalog

## User story

As a T2 GIFI schedule reader or filler, I can look up a GIFI identifier against CRA's full Appendix A listing in English or French, retrieve its localized name and longer explanation with source provenance, and distinguish a code absent from the official list from one in a form's printed subset.

## Source and extraction

- [English RC4088 GIFI guide](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/rc4088/general-index-financial-information-gifi.html)
- [French RC4088 IGRF guide](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/publications/rc4088/general-renseignements-financiers-igrf.html)

The bilingual T2SCH100 and T2SCH125 manifests pin the same hash-addressed RC4088 Rev. 23 HTML snapshots. Deterministic HTML parsing scopes table extraction to Appendix A, associates each code/name/detail with its table caption, and collects the 0001–0003 metadata definition list. Repeated codes retain all observed section contexts. A leading asterisk is retained as `required_by_guide`; it does not imply the code is required on every schedule. No language is machine-translated.

Each language snapshot yields 769 unique four-digit identifiers, and their identifier sets match. Four entries are starred in both sources: 1787, 2920, 8237, and 8242. Full guide localizations are stored separately from PDF-printed labels, with guide source ID/hash and section context. Where available, the PDF label remains available as `printed_schedule_description`.

## Runtime behavior

`describe` exposes localized guide names, longer details, list scope, source provenance, and section contexts. `read` attaches a GIFI lookup to a parsed Schedule 100 or Schedule 125 code value when Appendix A has been ingested for that consumer edition. A code in Appendix A reports `matched_official_gifi_code`; a four-digit code absent from Appendix A remains present and reports `not_found_in_full_gifi_list`. The catalog also retains whether the code was in a smaller PDF-derived common list when present. Category/section alignment is descriptive evidence, not tax validation.

The same SQLite definition/localization schema supports ingestion and query. Re-ingesting a guide section replaces its source-scoped localization rows and is tested for idempotency. Written GIFI validity and reporting-precision instructions remain separate written-only rule records; Appendix A extraction does not turn prose into executable tax logic.

## Acceptance checks

- Both official languages produce 769 entries with identical code sets.
- The four asterisk-marked rows are represented as guide-required and remain distinct from `required_on_schedule`.
- Names, detail text, multi-section context, source hash, and prior PDF label are queryable.
- A catalogued code and an unknown code survive bilingual Schedule 100 fill/readback with distinct lookup statuses; Schedule 125 catalogued-code lookup is also tested.
- Re-ingestion is idempotent and existing Schedule 100 code normalization continues to pass.

Run `uv run --extra test pytest -q tests/test_gifi_appendix.py` for the end-to-end acceptance test.
