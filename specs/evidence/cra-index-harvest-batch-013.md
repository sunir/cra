# CRA index harvest batch 013

Batch 013 skipped 300 current-version terminal language entries and processed
the next 50, from B300 English through B600 French.

| Measure | Initial result |
|---|---:|
| PDF intakes | 45 |
| No direct PDF link | 2 (both canceled forms) |
| Ambiguous PDF candidates | 2 (B600 English and French) |
| Transient discovery failures | 1 (B400-6 French timeout) |

The transient B400-6 French timeout was retried through the ledger and then
completed. After retry, the cumulative ledger contains 350 unique language
entries across 175 form IDs, 302 PDF artifacts across 151 forms, 46
no-direct-PDF outcomes (44 archived and two canceled), two ambiguous B600
entries, and no remaining failures. It contains 28,529 raw candidates; SQLite
integrity is `ok` with zero foreign-key violations.

Batch result: `build/cra-index-harvest-batch-013.json`; retry:
`build/cra-index-harvest-B400-6-retry.json`; durable ledger:
`build/cra-index-intake.sqlite`.
