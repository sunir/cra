# CRA index harvest batch 019

Batch 019 skipped 600 current-version terminal entries and processed the next
50, from GST322 English through GST59 French.

All 50 language entries produced selected PDFs. The cumulative ledger contains
650 unique language entries across 325 form IDs, 600 successful language
entries, 599 unique PDF byte artifacts across 300 forms, 48 no-direct-PDF
outcomes, two ambiguous entries, and no failures. The English and French
GST382 PDFs have identical bytes and share one content-addressed artifact.
There are 47,536 raw field candidates. SQLite integrity is `ok` with zero
foreign-key violations.

Machine output: `build/cra-index-harvest-batch-019.json`; durable ledger:
`build/cra-index-intake.sqlite`.
