# CRA index harvest batch 011

This run used four workers and `--limit 50` after 200 current-version terminal
entries had been recorded.

| Measure | Result |
|---|---:|
| Skipped terminal entries | 200 |
| Skipped completed PDF intakes | 166 |
| New PDF intakes | 40 |
| New no-direct-PDF outcomes | 10 |
| First / last entry | `5012-D` English / `AGR-1-LEGAL` French |
| Discovery failures | 0 |

The cumulative ledger contains 250 unique language entries across 125 form
IDs, including 206 PDF artifacts across 103 forms and 44 no-direct-PDF
entries. Those 44 entries are all archived titles. The catalog contains
18,903 review-required field candidates; SQLite integrity is `ok` with zero
foreign-key violations.

Machine output: `build/cra-index-harvest-batch-011.json`; durable catalog:
`build/cra-index-intake.sqlite`. See
`cra-index-harvest-resume-correction-2026-10-20.md` for the cursor correction.
