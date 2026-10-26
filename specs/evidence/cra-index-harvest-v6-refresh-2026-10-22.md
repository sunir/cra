# Generic CRA PDF intake refresh under rule extractor v6

The manifest-free PDF directive extractor moved to
`generic-pdf-directive-paragraph-v6` to recognize wrapped bilingual `Column`
and `Colonne` instructions. The public result schema now requires this version.
The bilingual Schedule 49 regression verifies four source-quoted, geometry-
backed column instructions per language through `intake-pdf` and
`describe-intake`; it also roundtrips a row-1 corporation name using a
hash-pinned generic candidate ID.

The CRA index corpus was already cached under generic extractor v12 but lacked
the current stage-version provenance, so the resumable harvester correctly
marks old rows for `extractor_refresh`. Offline replay against the existing
hash-pinned HTML and PDF artifacts completed twenty-five batches: 24 batches of
100 and one final batch of 69. All 2,469 refreshed entries completed with no
failed outcomes. Including the initial single-row replay and two targeted
Schedule 49 language entries, the final coverage reports 2,472 current PDF
intakes, 62 terminal non-PDF outcomes, and zero rows pending refresh across all
2,534 indexed form-language entries. The outcomes comprise 2,472 PDF intakes,
54 entries without a PDF link, and eight ambiguous PDF-candidate entries. The
xref warnings emitted by some PDFs were corrected by the PDF reader and did not
prevent their successful intake.

Batch result JSON files are retained under `build/cra-index-harvest-v6-batch-001.json`
through `build/cra-index-harvest-v6-batch-025.json`. Replay is resumable with:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --offline --limit 100 --workers 6
```

The index refresh is complete for the current 2,534-entry discovery snapshot.
The 62 terminal outcomes without a single unambiguous PDF remain explicit
discovery results, not successful PDF intakes. No full database integrity scan
is claimed for this large shared intake database.
