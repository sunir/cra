# CRA index static-layout upgrade batch v9-006

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch returned 96 successful PDF intakes and four terminal no-PDF
outcomes. Eight stale entries without pinned PDFs were deferred without
mutation. The 96 PDFs produced 4,681 review-only cell candidates and ten
identifier/cell suggestions across 48 forms. Per-entry hashes and counts are
in `cra-index-static-upgrade-v9-batch-006.json`; raw output is
`build/cra-index-static-upgrade-v9-batch-006.json`.

The 2,534-entry census now reports 654 current v9 intakes, 52 current
terminal non-PDF outcomes, and 1,828 pending refreshes. Database-wide
integrity remains unverified.
