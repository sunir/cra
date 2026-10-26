# CRA index static-layout upgrade batch 004

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Processed 100 entries; outcomes: intake_complete=100.
Upgraded 100 English/French language entries across 50 form IDs.
This batch added 6,572 review-only cell candidates and 1,938 printed-identifier suggestions.
Cumulative static-layout totals: 180 hash/version runs, 11,927 candidates, 3,040 identifier suggestions.
Successful language entries by static extractor version: [(None, 464), ('static-vector-cells-v8', 180)].

All results remain review-required; no semantic mapping or writable status was inferred. The raw CLI output is `build/cra-index-static-upgrade-batch-004.json`; normalized evidence is `cra-index-static-upgrade-004.json`.

SQLite `quick_check`: ok; foreign-key violations: 0.
