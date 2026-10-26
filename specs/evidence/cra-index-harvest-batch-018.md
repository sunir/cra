# CRA index harvest batch 018

Batch 018 skipped 550 current-version terminal entries and processed the next
50, from GST118 English through GST32 French.

All 50 entries produced structurally ingested PDFs. The cumulative ledger
contains 600 unique language entries across 300 form IDs, 550 PDF artifacts
across 275 forms, 48 no-direct-PDF outcomes, two ambiguous entries, and no
failures. It contains 41,969 raw field candidates. SQLite integrity is `ok`
with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-018.json`; durable ledger:
`build/cra-index-intake.sqlite`.
