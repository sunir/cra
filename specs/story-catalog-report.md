# Catalog-wide coverage report

## User story

As a pipeline maintainer, I can produce one machine-readable report grouped by form, edition, language, and artifact so I can see cataloged coverage, bilingual gaps, supported adapter states, and unresolved field work before expanding the supported scope.

## Contract

Run:

```sh
uv run python -m cra_forms report --database build/catalog.sqlite --output build/coverage.json
```

The report is also emitted as JSON on stdout. Its denominator is explicitly `catalogued_forms_only`; `discovery_completeness` is `not_assessed` until an official-source discovery inventory exists. It reports localized CRA title/purpose/landing page, edition applicability, artifact URL/hash/capability, page/widget/PDF/XFA coverage, and unresolved PDF/XFA review queues. Missing English/French localizations and artifact languages are counted and listed on their form or edition.

Capability states come from the catalog's `edition_capabilities`; the report does not infer readiness from field counts. A report with no cataloged forms is a valid empty inventory only when the database has the current schema. Discovery gaps outside the catalog are not measurable here.

## Acceptance checks

- English-only ingestion reports the missing French localization and artifact language.
- Adding the French artifact removes those gaps without losing per-language capabilities.
- Artifact review queues agree with the artifact coverage audit.
- CLI JSON on stdout and the optional output file match the report API.
- The scope does not claim discovery completeness or CRA-wide coverage.

The fixture test uses the official bilingual T2 return. Run `uv run --extra test pytest -q tests/test_catalog_report.py`.
