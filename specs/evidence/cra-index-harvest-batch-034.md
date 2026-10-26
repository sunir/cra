# CRA index harvest batch 034 (offline)

Applied on 2026-10-20 using `harvest-cra-index --offline --include-static-layout`. Offline preflight required SHA-256-matching landing-page and PDF artifacts; no network fallback was enabled.

- Requested: 100 language entries; 50 distinct form IDs represented.
- Results: {'ambiguous_pdf_candidates': 2, 'intake_complete': 96, 'no_pdf_link': 2}. Text extraction issues: 0.
- Cumulative ledger: 1750 bilingual entries across 875 form IDs.
- Cumulative status: {'ambiguous_pdf_candidates': 6, 'intake_complete': 1690, 'no_pdf_link': 54}.
- Generic extractor versions: {'3': 1350, '4': 400}. Static-layout extractor: version 8.
- Semantic catalog: 183 forms; this batch refreshed generic intake and did not add semantic mappings.

Machine-readable snapshot: `cra-index-harvest-batch-034.json`.
