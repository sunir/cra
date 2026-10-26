# CRA index harvest batch 038

Applied on 2026-10-20 with online intake and static-layout extraction, prioritizing unseen forms. The 100-entry batch processed 50 new form IDs: 99 language entries completed, while French T3BC initially failed because its newest candidate returned an empty body instead of PDF data.

The harvester now validates ranked PDF candidates and falls through only when a candidate response is not a PDF. A targeted replay rejected T3BC's 2024 French PDF (`t3bc-fill-24f.pdf`) and successfully ingested its 2023 candidate (`t3bc-fill-23f.pdf`). The rejected URL and reason are retained in `pdf_candidate_rejections_json`. The original batch had zero text extraction issues. The harvest and generic-intake suites pass (15 tests).

Cumulative ledger: 2150 entries across 1075 of 1267 indexed forms; status counts {'ambiguous_pdf_candidates': 8, 'intake_complete': 2088, 'no_pdf_link': 54}; generic extractor versions {'3': 1350, '4': 800}; static-layout versions {'none': 62, 'static-vector-cells-v8': 2088}. The semantic catalog remains 183 forms.

Machine-readable batch and retry snapshot: `cra-index-harvest-batch-038.json`.
