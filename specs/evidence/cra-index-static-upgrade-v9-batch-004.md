# CRA index static-layout upgrade batch v9-004

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout --offline`
Database: `build/cra-index-intake.sqlite`
Artifacts: `data/artifacts/index-harvest`

The batch upgraded 100 hash-pinned language entries to v9, adding 458
review-only cell candidates and one identifier/cell suggestion. Eight stale
entries had no pinned PDF hash and were deferred without changing their saved
discovery state. Every processed entry completed successfully. Per-entry
hashes and counts are in `cra-index-static-upgrade-v9-batch-004.json`; raw CLI
output is `build/cra-index-static-upgrade-v9-batch-004.json`.

The 2,534-entry census now reports 460 current v9 intakes, 46 current
terminal non-PDF outcomes, and 2,028 pending refreshes. The full database
integrity check remains unverified.
