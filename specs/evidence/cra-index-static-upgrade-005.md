# CRA index static-layout upgrade batch 005

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Processed 100 entries; outcomes: intake_complete=100.
Upgraded 100 English/French language entries across 50 form IDs.
This batch added 5,513 review-only cell candidates and 381 printed-identifier suggestions.
Cumulative totals: 280 hash/version runs, 17,440 candidates, 3,421 identifier suggestions.

All mapped geometry remains review-required and non-writable. The raw CLI output is `build/cra-index-static-upgrade-batch-005.json`; per-entry evidence is `cra-index-static-upgrade-005.json`.

SQLite `quick_check`: ok; foreign-key violations: 0.
