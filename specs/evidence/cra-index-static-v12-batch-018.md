# CRA static-layout v12 refresh, batch 018

Command:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6 --include-static-layout --offline
```

The output validates against `cra_forms/schemas/harvest-cra-index-result.schema.json` (100 results, zero schema errors). This batch returned 100 PDF intakes across 50 English/French form pairs, no terminal `no_pdf_link` outcomes, no failures, and no deferred offline rows. The results contain 14,918 static-layout candidates in total. Cumulative coverage now reports 1,748 current PDF intakes, 54 current terminal non-PDF rows, and 732 pending rows across the 2,534-row inventory. The raw output is `build/cra-index-static-v12-batch-018.json`.
