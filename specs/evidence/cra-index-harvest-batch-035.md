# CRA index harvest batch 035

Applied on 2026-10-20 with online intake and `--include-static-layout`. The online scheduler prioritized forms with no prior intake record ahead of stale extractor refreshes.

- Processed 100 language entries across 50 previously unseen form IDs.
- All results completed structural intake; text extraction issues: 0.
- Cumulative ledger: 1850 entries across 925 of 1267 indexed forms (2534 language entries in the census).
- Cumulative statuses: {'ambiguous_pdf_candidates': 6, 'intake_complete': 1790, 'no_pdf_link': 54}. Extractor versions: {'3': 1350, '4': 500}. Static layout: {'none': 60, 'static-vector-cells-v8': 1790}.
- Semantic catalog remains 183 forms; raw generic intake does not automatically promote semantic mappings.

Machine-readable run and cumulative snapshot: `cra-index-harvest-batch-035.json`.
