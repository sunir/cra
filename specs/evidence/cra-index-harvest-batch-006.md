# CRA index harvest batch 006

The sixth resumable batch ran on 2026-10-19 with four workers and a limit of
50 unfinished form/language entries. It skipped 136 completed entries and
processed the next 50.

| Measure | Result |
|---|---:|
| Intake complete | 16 language artifacts |
| Landing pages with no direct PDF links | 34 language entries |
| Discovery failures | 0 |

The cumulative catalog now has 152 completed language artifacts across 76
distinct PDF-backed form IDs, 13,921 raw field candidates, and 140
`no_pdf_link` entries. SQLite integrity is `ok`, with zero foreign-key
violations. Candidate meaning and fill readiness still require review.

Machine result: `build/cra-index-harvest-batch-006.json`; durable catalog:
`build/cra-index-intake.sqlite`.

Correction (2026-10-20): the no-direct-link figure above was computed by
summing per-run results that replayed earlier `no_pdf_link` entries. It is not
a unique-entry cumulative count. See
`cra-index-harvest-resume-correction-2026-10-20.md` for the corrected ledger
counts.
