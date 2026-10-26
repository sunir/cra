# CRA landing-page metadata upgrade across harvested index entries

The metadata-only upgrade enriched the rows already present in `build/cra-index-intake.sqlite`. The batch commands are recorded in `build/cra-landing-evidence-upgrade-batch-001.json` and `...-002.json`. Unchanged PDF hashes were reused; 562 successful entries in batch 002 took the `landing_evidence_only` path. The landing-page SHA-256 must still match the stored snapshot for PDF reuse; a changed page triggers normal candidate reselection and intake.

- Indexed language entries already harvested: 700
- Discovery outcomes: `{'ambiguous_pdf_candidates': 4, 'intake_complete': 644, 'no_pdf_link': 52}`
- Current landing evidence version: `{'cra-landing-evidence-v1': 700}`
- Purpose candidates with source text: 700; empty: 0
- Evidence methods: `{'intro_paragraphs': 71, 'meta_description': 629}`
- Current static-layout entries: `{'static-vector-cells-v8': 644}`
- Static layout runs/candidates/identifier suggestions: 643/26,581/3,427
- SQLite quick check: `ok`; foreign-key violations: 0

Every title and purpose remains an unapproved source candidate. The summaries are localized by the CRA index language, retain landing and index snapshot hashes, and remain review-required.
