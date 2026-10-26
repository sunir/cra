# CRA index static-layout upgrade batch v9-022

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

All 100 selected language entries completed as PDF intakes. 8 stale entries without pinned PDFs were deferred without mutation. The batch added 7,296 review-only static cells and 403 identifier/cell suggestions across 50 forms. Per-entry hashes and counts are in `cra-index-static-upgrade-v9-batch-022.json`; raw output is `build/cra-index-static-upgrade-v9-batch-022.json`.

The 2,534-entry census now reports 2,252 current v9 intakes, 54 current terminal non-PDF outcomes, and 228 pending refreshes. Database-wide integrity remains unverified.
