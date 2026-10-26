# CRA static-layout v12 refresh, batch 003

Command:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6 --include-static-layout --offline
```

The output validates against `cra_forms/schemas/harvest-cra-index-result.schema.json`. This batch returned 90 PDF intakes and 10 terminal `no_pdf_link` outcomes, with no failures or deferred offline rows. Coverage now reports 258 current PDF intakes, 44 current terminal non-PDF rows, and 2,232 pending rows across the 2,534-row inventory. The raw output is `build/cra-index-static-v12-batch-003.json`.
