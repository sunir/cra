# CRA index harvest batch 001

Source census: `specs/evidence/discovery-cra-form-index.json`, whose English
and French snapshots each list 1,267 IDs. This first resumable batch processed
50 unfinished form/language entries (the first 25 IDs) with four workers on
2026-10-19.

| Measure | Result |
|---|---:|
| Intake complete | 42 language artifacts |
| Landing pages with no direct PDF links | 8 language entries |
| Distinct form IDs with selected PDFs | 21 |
| PDF artifacts stored | 42 |
| XFA field candidates | 4,612 |
| Linked widget records | 4,363 |
| SQLite integrity | `ok` |
| Foreign-key violations | 0 |

The eight `no_pdf_link` rows mean the landing-page parser found no direct
official PDF candidate; they do not assert that CRA publishes no PDF. The
remaining rows keep all selected URLs, competing candidates, source-index and
landing-page hashes, and the selected PDF hash in SQLite. Output is raw,
review-required structure. It is not semantic completeness or a fill-ready
catalog.

Artifacts and full machine result: `build/cra-index-intake.sqlite`,
`build/cra-index-harvest-batch-001.json`, and
`data/artifacts/index-harvest/`.
