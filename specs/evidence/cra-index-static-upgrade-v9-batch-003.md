# CRA index static-layout upgrade batch v9-003

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch processed 100 entries: 90 PDF intakes and 10 terminal no-PDF
outcomes. It persisted v9 reports for 90 language editions across 45 forms,
adding 5,934 review-only cell candidates and 648 identifier/cell suggestions.
Per-entry hashes and counts are in
`cra-index-static-upgrade-v9-batch-003.json`; raw CLI output is
`build/cra-index-static-upgrade-v9-batch-003.json`.

The pinned 2,534-entry census now reports 264 current v9 intakes, 44 current
terminal non-PDF outcomes, and 2,226 pending refreshes. Database-wide
integrity remains unverified.
