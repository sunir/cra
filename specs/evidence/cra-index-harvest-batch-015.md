# CRA index harvest batch 015

Batch 015 skipped 400 current-version terminal language entries and processed
the next 50, from CPT137 English through CPT50 French.

All 50 entries produced structurally ingested PDFs. The cumulative ledger
contains 450 unique language entries across 225 form IDs, 402 PDF artifacts
across 201 forms, 46 no-direct-PDF outcomes, two ambiguous entries, and no
failures. It contains 33,435 raw field candidates. SQLite integrity is `ok`
with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-015.json`; durable ledger:
`build/cra-index-intake.sqlite`.
