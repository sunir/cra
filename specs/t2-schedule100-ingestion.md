# T2 Schedule 100 scoped ingestion

## Source and edition

The catalog pins the bilingual T2 Schedule 100 fillable PDFs, edition `T2SCH100-2020-fillable-1998-and-later`. The manifests retain CRA landing-page metadata, source URLs, SHA-256 digests, and the artifact-specific capability scope. Their localized purposes match the pinned bilingual schedule-inventory page candidates and include the discovery snapshot URL/hash provenance. The form is the GIFI balance sheet schedule; its exact supported values are paired with the localized GIFI definitions extracted from the official RC4088 guide.

## Normalized contract

Each language has 221 semantic fields: 220 writable values and one protected read-only GIFI identifier. The writable fields include corporation identity and fiscal period, four fixed GIFI amounts, 107 dynamic GIFI code/amount row pairs, and the associated entered values. GIFI codes remain strings so leading zeroes and exact code identity are preserved; monetary amounts remain decimal strings. The source XFA does not bind the dynamic row cells, so the adapter reads and writes them through exact AcroForm paths and widgets.

The capability manifests pin 221 normalized widgets, six excluded action/warning widgets, and nine excluded XFA paths per language for Clear Data, warning, and page metadata controls. All fields and widgets are classified. Public CLI tests read all fields from the blank template, validate the shared read schema, fill the 220 writable values, verify exact readback, and preserve the read-only identifier. Scope-drift tests reject changed field counts or excluded paths.

The GIFI list currently contains 56 bilingual definitions with `common_codes_only` scope; that list is not represented as a complete GIFI catalogue. Code lookup and validity guidance are evidence only. GIFI reporting instructions remain written-only; the pipeline does not calculate the balance sheet or validate accounting totals.

Run `uv run --active pytest -q tests/test_t2_schedule100.py tests/test_package_fill.py::test_t2_package_generates_return_and_explicit_schedule_output tests/test_gifi_appendix.py tests/test_gifi_codes.py tests/test_gifi_guide_rules.py` for the scoped runtime and GIFI regressions. The full public contract test is `tests/test_t2_schedule100.py`.
