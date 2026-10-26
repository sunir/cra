# CRA index harvest resumability correction

During corpus expansion, a ledger review found that batches 002–006 repeatedly
selected prior `no_pdf_link` entries. Those outcomes are terminal for a given
extractor version, but the harvester previously skipped only
`intake_complete`. As a result, the earlier batch files' per-run status counts
were valid, while the “cumulative no-direct-link” sums in batch 003–006 notes
were not unique-entry totals.

The selector now skips `intake_complete`, `no_pdf_link`,
`ambiguous_pdf_candidates`, and `low_confidence_pdf_candidate` outcomes when
they were recorded by the current extractor version. `discovery_failed`
remains retryable. A regression covers a no-PDF outcome, a transient failure,
recovery on the next run, and advancement to the following form. Focused
harvest tests pass.

The next run also encountered old v2 ledger entries after the generic intake
extractor advanced to v3 for OCR. Batches 007–010 refreshed those old rows.
Batch 011 confirms progression beyond the old ledger frontier.

## Authoritative ledger after batch 011

| Measure | Result |
|---|---:|
| Distinct form IDs in ledger | 125 |
| Language entries in ledger | 250 |
| Entries with structurally ingested PDFs | 206 |
| Distinct PDF-backed form IDs | 103 |
| Entries with no direct PDF link | 44 |
| No-direct-link entries titled as archived | 44 |
| Raw field candidates | 18,903 |
| Discovery failures | 0 |
| SQLite integrity / foreign-key violations | `ok` / 0 |

Batch 011 skipped 200 current-version terminal entries and processed the next
50, from 5012-D English through AGR-1-LEGAL French. It added 40 PDF intakes
and ten archived no-PDF outcomes. The 44 no-PDF records are unique language
entries, not the sum of the repeated per-run results from earlier batches.

Machine result: `build/cra-index-harvest-batch-011.json`; ledger:
`build/cra-index-intake.sqlite`.

## Continued expansion through batch 013

Batch 012 added 50 PDF artifacts without a failure. Batch 013 added 45 PDF
artifacts, two canceled-form no-PDF outcomes, and two ambiguous B600 editions;
its one B400-6 French timeout completed on retry. The latest authoritative
ledger now contains 350 language entries across 175 form IDs: 302 PDF
artifacts across 151 forms, 46 no-PDF outcomes (44 archived, two canceled),
two ambiguous entries, zero remaining failures, and 28,529 review-required
field candidates. Batch 014 then skipped all 350 terminal entries and added
50 more PDF artifacts. The ledger now contains 400 language entries across
200 form IDs, 352 PDF artifacts across 176 forms, 46 no-PDF outcomes, two
ambiguous entries, zero failures, and 31,124 candidates. Integrity and
foreign-key checks remain clean. Batch 015 skipped all 400 terminal entries
and added 50 more PDFs. The latest catalog has 450 entries across 225 forms,
402 PDF artifacts across 201 forms, 46 no-PDF outcomes, two ambiguous entries,
zero failures, and 33,435 candidates. Batch 016 skipped all 450 terminal
entries and added 50 PDFs. The latest ledger contains 500 entries across 250
forms, 452 PDF artifacts across 226 forms, 46 no-PDF outcomes, two ambiguous
entries, zero failures, and 35,645 candidates. Integrity and foreign-key
checks remain clean. Batch 017 skipped all 500 terminal entries and added 48
PDFs plus two no-direct-PDF outcomes. The latest catalog has 550 language
entries across 275 forms, 500 PDF artifacts across 250 forms, 48 no-PDF
outcomes, two ambiguous entries, zero failures, and 37,600 candidates.
Integrity and foreign-key checks remain clean. See the batch 012–017 evidence
files. Batch 018 skipped all 550 terminal entries and added 50 PDFs. Batch
019 skipped all 600 terminal entries and selected PDFs for the next 50
language entries. The latest catalog has 650 entries across 325 forms, 600
successful language entries, and 599 unique PDF byte artifacts across 300
forms; GST382 English/French share identical bytes. There are 48 no-PDF
outcomes, two ambiguous entries, zero failures, and 47,536 candidates;
database integrity remains clean. Batch 020 skipped all 650 terminal entries
and added 44 PDFs, four no-PDF outcomes, and two ambiguous L400 language
entries. The latest catalog has 700 language entries across 350 forms; 644
selected-PDF language entries map to 643 unique PDF byte artifacts across 322
forms. It has 52 no-PDF outcomes, four ambiguous entries, zero failures, and
50,266 candidates, with clean database checks. See the batch 018–020 evidence
files.
