# CRA index harvest batch 039

Applied on 2026-10-20 with online intake and static-layout extraction, prioritizing unseen forms. The 100-entry batch covered 50 new form IDs. It initially completed 99 entries; English T3NU failed because its newest PDF candidate returned HTTP 404.

Candidate fallback now handles only a verified HTTP 404 or a response that is not a PDF. A targeted retry rejected T3NU's missing 2024 English file and ingested the 2023 English PDF, recording the rejected URL and HTTP response in SQLite. All other error classes continue to fail the entry.

Cumulative ledger: 2250 language entries across 1125 of 1267 indexed forms. Status counts: {'ambiguous_pdf_candidates': 8, 'intake_complete': 2188, 'no_pdf_link': 54}. Generic extractor versions: {'3': 1350, '4': 900}; static-layout versions: {'none': 62, 'static-vector-cells-v8': 2188}. Semantic catalog remains 183 forms.

Machine-readable batch and retry snapshot: `cra-index-harvest-batch-039.json`.
