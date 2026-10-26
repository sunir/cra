# CRA index landing-evidence v7 refresh (2026-10-26)

Command:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --workers 4 --offline --landing-evidence-only
```

The command completed successfully against the pinned bilingual index. It
reparsed 499 hash-pinned landing-page snapshots, skipped 2,035 already-current
rows, and reported 499 successful `intake_complete` outcomes. Coverage included
all 2,534 indexed form-language rows: 2,480 `intake_complete`, 54
`no_pdf_link`, and zero pending landing-evidence refreshes. Its PDF-stage
coverage separately reported 2,257 current intakes and 223 pending PDF-stage
refreshes. No PDFs were downloaded, opened, or re-extracted by this mode.

A direct SQLite count after the run confirmed all 2,534 discovery rows use
`cra-landing-evidence-v7`, split into 2,480 `intake_complete` and 54
`no_pdf_link`, with zero `discovery_failed` rows. The earlier per-row replay
had left 19 transient SQLite lock errors; all were recovered from their
persisted intake state during the batch refresh.

The batch replay test verifies that an offline v7 evidence refresh uses the
hash-pinned landing artifact, does not invoke PDF re-extraction, refreshes the
purpose candidate, and preserves the existing PDF stage records. Focused
purpose regressions and this integration regression pass. PDF-stage freshness
and semantic review remain separate work.

## Freshness report clarification

The landing-only result contract now distinguishes landing evidence from PDF
extraction freshness. A schema-validated no-op replay after the v7 refresh
reported 2,534 current landing-evidence rows and zero landing-evidence rows
pending. It separately reported 2,257 current PDF intakes and 223 pending
PDF-stage refreshes (`pending_refresh` remains as a compatibility alias for the
PDF-stage count). A freshness audit against the same runtime found all 914
indexed T1/T2 form-language entries current; the 223 pending PDF-stage entries
are outside that T1/T2 slice.
