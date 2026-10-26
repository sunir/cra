# CRA index static-layout upgrade batch 006

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Processed 100 entries; outcomes: intake_complete=100.
Upgraded 100 English/French language entries across 50 form IDs.
This batch added 1,318 review-only cell candidates and 0 printed-identifier suggestions.
Cumulative totals: 380 hash/version runs, 18,758 candidates, 3,421 identifier suggestions.

Candidates remain review-required and non-writable. The raw CLI output is `build/cra-index-static-upgrade-batch-006.json`; per-entry evidence is `cra-index-static-upgrade-006.json`.

SQLite `quick_check`: ok; foreign-key violations: 0.
