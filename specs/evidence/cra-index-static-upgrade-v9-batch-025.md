# CRA index static-layout upgrade batch v9-025

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

All 20 selected language entries completed as PDF intakes. 8 stale entries without pinned PDFs were deferred without mutation. The batch added 682 review-only static cells and 2 identifier/cell suggestions across 10 forms. Per-entry hashes and counts are in `cra-index-static-upgrade-v9-batch-025.json`; raw output is `build/cra-index-static-upgrade-v9-batch-025.json`.

The 2,534-entry census now reports 2,472 current v9 intakes, 54 current terminal non-PDF outcomes, and 8 pending refreshes. Database-wide integrity remains unverified.
