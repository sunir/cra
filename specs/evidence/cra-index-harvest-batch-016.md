# CRA index harvest batch 016

Batch 016 skipped 450 current-version terminal language entries and processed
the next 50, from CPT51 English through DST-T183 French.

All 50 entries produced structurally ingested PDFs. The cumulative ledger
contains 500 unique language entries across 250 form IDs, 452 PDF artifacts
across 226 forms, 46 no-direct-PDF outcomes, two ambiguous entries, and no
failures. It contains 35,645 raw field candidates. SQLite integrity is `ok`
with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-016.json`; durable ledger:
`build/cra-index-intake.sqlite`.
