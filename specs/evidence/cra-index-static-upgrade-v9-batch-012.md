# CRA index static-layout upgrade batch v9-012

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

All 100 selected language entries completed as PDF intakes. Eight stale
entries without pinned PDFs were deferred without mutation. The batch added
4,986 review-only static cells and 157 identifier/cell suggestions across 50
forms. Per-entry hashes and counts are in
`cra-index-static-upgrade-v9-batch-012.json`; raw output is
`build/cra-index-static-upgrade-v9-batch-012.json`.

The 2,534-entry census now reports 1,252 current v9 intakes, 54 current
terminal non-PDF outcomes, and 1,228 pending refreshes. Database-wide
integrity remains unverified.
