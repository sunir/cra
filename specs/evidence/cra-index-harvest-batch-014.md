# CRA index harvest batch 014

Batch 014 skipped 350 current-version terminal language entries and processed
the next 50, from B601 English through CPT136 French.

| Measure | Result |
|---|---:|
| PDF intakes | 50 |
| No-PDF / ambiguous / failed outcomes | 0 / 0 / 0 |

The cumulative ledger contains 400 unique language entries across 200 form
IDs: 352 PDF artifacts across 176 forms, 46 no-direct-PDF outcomes, two
ambiguous B600 entries, and no failures. There are 31,124 review-required
field candidates. SQLite integrity is `ok` with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-014.json`; durable ledger:
`build/cra-index-intake.sqlite`.
