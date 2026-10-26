# CRA static-layout v13 refresh, batch 001

Command:

```sh
uv run --active python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6 --include-static-layout --offline
```

The raw output is `build/cra-index-static-v13-batch-001.json`; it validates
against `cra_forms/schemas/harvest-cra-index-result.schema.json`. This first
v13 batch completed 100 offline PDF intakes with zero deferred rows and
produced 6,427 static-layout candidates. Corpus coverage is now 100 current
PDF intakes, 54 terminal non-PDF outcomes, and 2,380 entries pending the v13
static-layout refresh.
