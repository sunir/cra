# CRA index static-layout upgrade batch v9-001

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch processed 100 indexed language entries: 80 PDF intakes and 20
terminal no-PDF outcomes. It persisted v9 static-layout reports for 80
language editions across 50 forms, adding 5,047 review-only cell candidates
and 1,082 printed-identifier pairing suggestions. No semantic mappings were
promoted. Per-entry hashes, counts, and batch coverage are in
`cra-index-static-upgrade-v9-batch-001.json`; the raw CLI result is
`build/cra-index-static-upgrade-v9-batch-001.json`.

After the batch, the pinned 2,534 language-entry census reports 86 current
intakes, 22 current terminal non-PDF outcomes, and 2,426 entries pending
refresh. The prior 1,267-form corpus has not been fully upgraded to v9.

SQLite integrity is unverified. A read-only `PRAGMA quick_check(1)` against
the 1.2 GB database entered a storage wait and produced no result, matching a
previously recorded limitation for full integrity scans of this database.
