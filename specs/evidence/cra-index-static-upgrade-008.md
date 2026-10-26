# CRA index static-layout upgrade batch 008

Command: `harvest-cra-index --limit 164 --workers 8 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Processed 164 entries; outcomes: intake_complete=164.
Upgraded 164 English/French language entries across 82 form IDs.
This batch added 7,101 review-only cell candidates and 5 printed-identifier suggestions.
Cumulative totals: 643 hash/version runs, 26,581 candidates, 3,427 identifier suggestions.

Candidates remain review-required and non-writable. The raw CLI output is `build/cra-index-static-upgrade-batch-008.json`; per-entry evidence is `cra-index-static-upgrade-008.json`.

SQLite `quick_check`: ok; foreign-key violations: 0.
