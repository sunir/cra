# CRA static-layout v12 refresh, batch 026

Command:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6 --include-static-layout --offline
```

The output validates against `cra_forms/schemas/harvest-cra-index-result.schema.json` (32 results, zero schema errors). This final partial batch returned 32 PDF intakes across 16 English/French form pairs, no failures, and no deferred offline rows. The results contain 758 static-layout candidates in total. Cumulative coverage reports 2,480 current PDF intakes, 54 current terminal non-PDF rows, and zero pending rows across all 2,534 indexed form-language entries. The raw output is `build/cra-index-static-v12-batch-026.json`.
