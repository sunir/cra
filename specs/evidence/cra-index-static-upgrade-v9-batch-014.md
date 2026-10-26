# CRA index static-layout upgrade batch v9-014

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

All 100 selected language entries completed as PDF intakes. Eight stale
entries without pinned PDFs were deferred without mutation. The batch added
5,137 review-only static cells and 325 identifier/cell suggestions across 50
forms. Per-entry hashes and counts are in
`cra-index-static-upgrade-v9-batch-014.json`; raw output is
`build/cra-index-static-upgrade-v9-batch-014.json`.

The 2,534-entry census now reports 1,452 current v9 intakes, 54 current
terminal non-PDF outcomes, and 1,028 pending refreshes. Database-wide
integrity remains unverified.
