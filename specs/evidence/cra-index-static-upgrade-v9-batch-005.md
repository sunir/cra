# CRA index static-layout upgrade batch v9-005

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch returned 98 successful PDF intakes and two terminal no-PDF outcomes.
Eight stale entries without pinned PDFs were deferred without mutation. The
98 PDF editions produced 2,879 review-only cell candidates and eight
identifier/cell suggestions across 49 forms. Hashes and per-entry counts are
in `cra-index-static-upgrade-v9-batch-005.json`; raw output is
`build/cra-index-static-upgrade-v9-batch-005.json`.

The 2,534-entry census now reports 558 current v9 intakes, 48 current
terminal non-PDF outcomes, and 1,928 pending refreshes. Database-wide
integrity remains unverified.
