# CRA index static-layout upgrade batch v9-021

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

All 100 selected language entries completed as PDF intakes. 8 stale entries without pinned PDFs were deferred without mutation. The batch added 6,438 review-only static cells and 585 identifier/cell suggestions across 50 forms. Per-entry hashes and counts are in `cra-index-static-upgrade-v9-batch-021.json`; raw output is `build/cra-index-static-upgrade-v9-batch-021.json`.

The 2,534-entry census now reports 2,152 current v9 intakes, 54 current terminal non-PDF outcomes, and 328 pending refreshes. Database-wide integrity remains unverified.
