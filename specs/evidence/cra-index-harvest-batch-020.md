# CRA index harvest batch 020

Batch 020 skipped 650 current-version terminal entries and processed the next
50, from GST60 English through L402 French.

| Measure | Result |
|---|---:|
| PDF intakes | 44 |
| No direct PDF link | 4 (L100-2 and L100-3, both languages) |
| Ambiguous PDF candidates | 2 (L400 English and French) |
| Discovery failures | 0 |

The cumulative ledger contains 700 unique language entries across 350 form
IDs. Of these, 644 entries selected PDFs, represented by 643 unique PDF byte
artifacts across 322 forms because the GST382 English/French PDFs are
identical. There are 52 no-direct-PDF entries and four ambiguous entries
(B600 and L400 in both languages). The catalog contains 50,266 raw field
candidates. SQLite integrity is `ok` with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-020.json`; durable ledger:
`build/cra-index-intake.sqlite`.
