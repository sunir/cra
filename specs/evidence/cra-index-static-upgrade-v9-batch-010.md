# CRA index static-layout upgrade batch v9-010

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch returned 98 successful PDF intakes and two terminal no-PDF
outcomes. Eight stale entries without pinned PDFs were deferred without
mutation. The 98 PDFs produced 3,848 review-only cell candidates and 19
identifier/cell suggestions across 49 forms. Per-entry hashes and counts are
in `cra-index-static-upgrade-v9-batch-010.json`; raw output is
`build/cra-index-static-upgrade-v9-batch-010.json`.

The 2,534-entry census now reports 1,052 current v9 intakes, 54 current
terminal non-PDF outcomes, and 1,428 pending refreshes. Database-wide
integrity remains unverified.
