# CRA index harvest batch 003

The third resumable batch ran on 2026-10-19 with four workers and a limit of
50 unfinished form/language entries. It skipped 72 previously completed
entries, then processed the next 50.

| Measure | Result |
|---|---:|
| Intake complete | 24 language artifacts |
| Landing pages with no direct PDF links | 26 language entries |
| Discovery failures | 0 |

The `no_pdf_link` status means no direct official PDF candidate was found on a
landing page, not that CRA publishes no PDF. After this batch the catalog has
96 completed language artifacts across 48 distinct PDF-backed form IDs, 8,967
raw field candidates, and 46 `no_pdf_link` entries. SQLite integrity is `ok`
with zero foreign-key violations. All candidates remain review-required;
they are not semantic mappings or verified fill instructions.

Machine result: `build/cra-index-harvest-batch-003.json`; durable catalog:
`build/cra-index-intake.sqlite`.

Correction (2026-10-20): the no-direct-link figure above was computed by
summing per-run results that replayed earlier `no_pdf_link` entries. It is not
a unique-entry cumulative count. See
`cra-index-harvest-resume-correction-2026-10-20.md`.
