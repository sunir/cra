# CRA index harvest batch 017

Batch 017 skipped 500 current-version terminal language entries and processed
the next 50, from E110 English through GST116 French.

| Measure | Result |
|---|---:|
| PDF intakes | 48 |
| No direct PDF link | 2 |
| Ambiguous / failed outcomes | 0 / 0 |

The cumulative ledger contains 550 unique language entries across 275 form
IDs, 500 PDF artifacts across 250 forms, 48 no-direct-PDF outcomes, two
ambiguous B600 entries, and no failures. There are 37,600 raw field
candidates. SQLite integrity is `ok` with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-017.json`; durable ledger:
`build/cra-index-intake.sqlite`.
