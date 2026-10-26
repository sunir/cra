# CRA index harvest batch 012

Batch 012 skipped 250 current-version terminal language entries and processed
the next 50, from AGR-1SUM English through B285 French.

| Measure | Result |
|---|---:|
| PDF intakes | 50 |
| No-PDF / ambiguous / failed outcomes | 0 / 0 / 0 |

The cumulative ledger reached 300 unique language entries across 150 form IDs,
with 256 PDF artifacts across 128 forms and 22,873 field candidates. SQLite
integrity was `ok` with zero foreign-key violations.

Machine output: `build/cra-index-harvest-batch-012.json`.
