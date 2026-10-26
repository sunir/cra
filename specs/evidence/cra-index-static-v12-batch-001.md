# CRA static-layout v12 refresh, batch 001

Command:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 4 --include-static-layout --offline
```

The result contract validates against `cra_forms/schemas/harvest-cra-index-result.schema.json`. The batch requested 100 rows: 78 completed PDF intakes and 22 current terminal `no_pdf_link` outcomes; there were no failures or deferred offline rows. Two already-current rows were skipped. Coverage now reports 80 current PDF intakes, 22 current terminal non-PDF rows, and 2,432 rows pending refresh across the 2,534-row inventory. The machine-readable command output is `build/cra-index-static-v12-batch-001.json`.
