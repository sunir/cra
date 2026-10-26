# CRA static-layout v12 refresh, batch 011

Command:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6 --include-static-layout --offline
```

The output validates against `cra_forms/schemas/harvest-cra-index-result.schema.json`. This batch returned 98 PDF intakes and 2 terminal `no_pdf_link` outcomes, with no failures or deferred offline rows. Coverage now reports 1,048 current PDF intakes, 54 current terminal non-PDF rows, and 1,432 pending rows across the 2,534-row inventory. The raw output is `build/cra-index-static-v12-batch-011.json`.
