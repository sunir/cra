# CRA index static-layout upgrade batch v9-002

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch processed 100 indexed language entries: 88 PDF intakes and 12
terminal no-PDF outcomes. It persisted v9 reports for 88 language editions
across 44 forms, adding 5,633 review-only cell candidates and 1,762
identifier/cell suggestions. Per-entry source hashes and counts are recorded
in `cra-index-static-upgrade-v9-batch-002.json`; the raw CLI output is
`build/cra-index-static-upgrade-v9-batch-002.json`.

The pinned census now reports 174 current v9 intakes, 34 current terminal
non-PDF outcomes, and 2,326 entries pending refresh out of 2,534. The prior
1,267-form corpus remains mixed-version and is not fully upgraded. The
database-wide integrity check remains unverified.
