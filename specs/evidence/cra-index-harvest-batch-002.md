# CRA index harvest batch 002

The second resumable batch ran on 2026-10-19 with four workers and a limit of
50 unfinished form/language entries. It skipped the 42 completed entries from
batch 001, then processed the next 50 entries.

| Measure | Result |
|---|---:|
| Intake complete in initial run | 29 language artifacts |
| Landing pages with no direct PDF links | 20 language entries |
| Transient discovery failures | 1 language entry |
| Retry outcome for the failed entry | `5003-C` English completed |

The initial `5003-C` failure was a transient SQLite `database is locked`
error. Retrying the same form/language through the resumable ledger completed
successfully. The `no_pdf_link` result means no direct official PDF candidate
was found on that landing page; it does not claim no CRA PDF exists.

After the retry, the database contains 72 completed language artifacts across
36 distinct PDF-backed form IDs, 6,912 raw field candidates, and 20
`no_pdf_link` entries. SQLite integrity is `ok` and there are no foreign-key
violations. Batch 003 is underway. These are structural candidates awaiting
semantic review, not complete or fill-ready form definitions.

Machine results: `build/cra-index-harvest-batch-002.json`,
`build/cra-index-harvest-5003c-retry.json`; durable catalog:
`build/cra-index-intake.sqlite`.
