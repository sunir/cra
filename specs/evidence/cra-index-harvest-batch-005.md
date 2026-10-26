# CRA index harvest batch 005

The fifth resumable batch ran on 2026-10-19 with four workers and a limit of
50 unfinished form/language entries. It skipped 118 completed entries and
processed the next 50.

| Measure | Result |
|---|---:|
| Intake complete | 18 language artifacts |
| Landing pages with no direct PDF links | 32 language entries |
| Discovery failures | 0 |

The cumulative catalog now has 136 completed language artifacts across 68
distinct PDF-backed form IDs, 12,361 raw field candidates, and 106
`no_pdf_link` entries. SQLite integrity is `ok`, with zero foreign-key
violations. These remain raw candidates for review.

Machine result: `build/cra-index-harvest-batch-005.json`; durable catalog:
`build/cra-index-intake.sqlite`.

Correction (2026-10-20): the no-direct-link figure above was computed by
summing per-run results that replayed earlier `no_pdf_link` entries. It is not
a unique-entry cumulative count. See
`cra-index-harvest-resume-correction-2026-10-20.md`.
