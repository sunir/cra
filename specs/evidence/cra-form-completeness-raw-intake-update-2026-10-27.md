# Raw intake added to the CRA form completeness inventory (2026-10-27)

The all-index completeness report previously measured the semantic catalog but
could not show forms present only in the generic intake database. The inventory
builder now accepts the catalog database, generic intake database, and the
per-document `report-intake` report separately. Its generated CSV and
objective-grouped Markdown retain the existing semantic/read/fill columns and
add separate evidence for discovery status, raw intake status, PDF artifact
count, generic field candidates, fields with geometry, static-layout geometry
candidates, localized descriptions, PDF and landing-page rule candidates, and
landing-page purpose candidates. Raw candidates remain review-required and do
not count as approved semantic fields.

The refreshed report covers all 1,267 bilingual CRA index IDs. It identifies
bilingual raw PDF intake for 1,237 IDs. In the target-objective grouping, 50 of
53 T1 IDs and all 145 T2 IDs have raw PDFs in both languages. Those T1 IDs
contain 12,337 raw field candidates (11,388 with geometry) and 4,568 PDF rule
candidates; the T2 IDs contain 32,130 raw field candidates (30,883 with
geometry) and 2,726 PDF rule candidates. The report separately records 43
catalogued T1 IDs and 142 catalogued T2 IDs, rather than treating raw
candidates as semantic mappings.

T183 illustrates the distinction: each language has one raw PDF, 31 field
candidates, 27 candidates with geometry, 27 localized descriptions, and
language-specific written-rule candidates (9 English, 11 French), while it
remains outside the semantic catalog. The corrected v9 landing replay also
clears T1-ADJ's French purpose candidate because its page provides only
accessibility/alternate-format boilerplate; the English purpose remains sourced
from the PDF first page.

The library's local-PDF helper also completed a T183 end-to-end roundtrip from
the English 2025 CRA PDF (`5e02c957ed8819767c5c947fda3a9fdeeb6def39e832da13eaa57d6c11e5badf`).
It filled raw XFA candidate `xfa:00003` with the synthetic name “Synthetic
Tester”, independently read the same value back, and passed SQLite `quick_check`
with no foreign-key violations. The helper correctly reports semantic mapping
as `review_required` and tax validation as `not_implemented`. Artifacts are in
the ignored `build/manual-test/t183-roundtrip/roundtrip.m3SWkkTj/` directory.

The v9 landing-evidence replay processed all 2,534 indexed form-language rows
from pinned snapshots without rerunning PDF extraction. It left 2,480
`intake_complete` and 54 `no_pdf_link` outcomes, with all 2,534 landing records
on v9 and no landing-evidence rows pending. PDF-stage freshness remains a
separate count: 2,257 current and 223 pending under the current runtime. The
report builder uses the checked-in per-document structural report for grouped
raw-field metrics to avoid rescanning every historical intake row per form.

Validation: `tests/test_progress_report.py` and focused landing-purpose/offline
replay regressions pass; generated CSV/Markdown cover 1,267 rows and
`git diff --check` passes.
