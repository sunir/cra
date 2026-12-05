# CRA Forms

CRA Forms is a Python tool for working with Canada Revenue Agency PDF forms. Give it a CRA form and it can list the fields the PDF exposes, save that information in SQLite, read values already in supported fields, and fill supported fields from JSON. The same steps work from the command line, so you can try the project without writing Python.

## Try a form

Install [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer. From this folder, run:

```sh
uv sync
```

Inspect the included T2 return:

```sh
tools/inspect-local-pdf.sh data/sources/t2/t2-fill-26e.pdf T2 en
```

The command prints the folder containing its results. Open `description.json` to see the fields found in the PDF, their labels, and where they appear. The folder also contains the SQLite database and a report. You can use another local PDF in the same way:

```sh
tools/inspect-local-pdf.sh /path/to/cra-form.pdf T1 en
```

To fill a field, use its ID from `description.json` in a JSON file. For example:

```json
{
  "values": {
    "xfa:00001": "123456789"
  }
}
```

Save this as `values.json`, then run:

```sh
tools/roundtrip-local-pdf.sh data/sources/t2/t2-fill-26e.pdf values.json T2 en
```

The tool writes a new PDF and reads the value back to check it. Your original PDF is left as-is. Field IDs belong to a particular PDF, so inspect the exact form edition before preparing values. Use sample information when trying the fill command.

## What it can do today

For many PDFs, the tool can find built-in fields, their labels, types, and page positions. It can fill and read back supported XFA or AcroForm fields. For standard-print forms, it can also find printed boxes and their page coordinates, then overlay text into reviewed mappings. Those results need review before use.

Finding a field does not tell the tool what the field means for a tax return. Unreviewed fields are recorded as candidates; their labels and box positions may need a person to confirm. Reviewed T1 and T2 mappings provide more meaning for the forms and editions they cover, but coverage varies.

After checking a curated static candidate's printed label and bounding box,
approve the exact candidate IDs before filling them. The review is pinned to the
PDF's SHA-256 and records the reviewer and rationale in SQLite. OCR-derived
labels can be used to map and fill the exact scanned template; reading a
separately completed scan uses `read-static --ocr` and requires Tesseract:

```sh
uv run python -m cra_forms review-static-candidates \
  --source-sha256 PDF_SHA256_FROM_INTAKE \
  --field-id FIELD_ID_FROM_DESCRIPTION \
  --reviewer 'Reviewer name' \
  --rationale 'Verified the localized label and field bounding box.' \
  --database build/forms.sqlite
```

Replace the two uppercase placeholders with values from the intake result and
field description.

Use `review-static-layout` for candidates found by generic vector/raster
discovery; that workflow also binds each cell to a semantic field ID. The
candidate-ID command approves already-described fields from curated extractors
and does not create new semantic identities.

For difficult printed layouts, bbox can supply a page tree and field regions
from its PDF/OCR/layout pipeline. Import its SHA-pinned handoff with:

```sh
uv run python -m cra_forms ingest-bbox-fields \
  --pdf data/sources/t2/t2-fill-26e.pdf \
  --handoff-dir data/layout/bbox/t2-fill-26e \
  --database build/catalog.sqlite
```

The importer keeps the full per-page tree, labels, line numbers, letters,
character-comb dividers, confidence and matches to native PDF controls. It can
read page geometry directly from an exact-hash PDF that is not catalogued yet;
widget matches remain unverified until that PDF has catalogued widget records.
Every imported region stays review-required and non-writable; geometry and OCR
labels do not establish tax meaning. The example handoff and [import contract](specs/bbox-intake-pipeline.md)
are included in the repository.

On pages that contain raster images and little embedded text, intake runs English/French OCR when Tesseract and its language data are installed. OCR words keep their page coordinates and can help label nearby printed boxes; the resulting matches remain review-required. For example, intake a form and request static-box discovery with:

On Ubuntu or Debian, install the OCR engine and both language packs with
`sudo apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra`. Confirm
that `tesseract --list-langs` includes `eng` and `fra`. OCR is optional; PDFs
with embedded text and fillable fields do not need it.

```sh
uv run python -m cra_forms intake-pdf \
  --pdf /path/to/cra-form.pdf \
  --form-id T776 --language en \
  --source-url https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t776/t776-fill-25e.pdf \
  --database build/t776-intake.sqlite \
  --include-static-layout
```

For a locally supplied PDF, `--source-url` records the official PDF link in
the provenance ledger. Use `intake-cra-page` when you want the tool to discover
and download the PDF from its official landing page.

The tool does not decide which forms apply to a person or business, calculate a tax return, or check tax rules. Handwritten entries are not supported. A successful fill/readback confirms that text was written and can be read from the PDF; it does not confirm that the tax information is correct.

## Run the sample checks

To run the bilingual sample-form workflow, including intake, fill, and readback:

```sh
tools/smoke-test-sample-forms.sh
```

To run the focused T1 and T2 command-line checks:

```sh
uv sync --extra test
uv run pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
```

The samples use test data. The smoke test prints where it saved the output PDFs and databases.

To build a bilingual SQLite catalog for the 2025 T1 return variants, rental
and pension-splitting schedules, employer-summary PDFs, and NOA layout notes,
run:

```sh
tools/build-priority-input-catalog.sh
```

This ingests the pinned English and French T776, T1032, 2025 5000-R, Ontario
5006-R, T4 Summary, T4A Summary, and T5 Summary PDFs into
`build/t1-priority-inputs.sqlite`, and loads the `T1-NOA-INDIVIDUAL`
output-layout profile. CRA describes 5000-R for selected provinces and
territories; 5006-R is the Ontario return. The catalog preserves those scopes
separately. Pass a different database path as the first argument to keep
another copy. Coverage and read/fill readiness remain field-scoped; the catalog
records unsupported controls rather than treating a partial mapping as
full-form support.
Inspect it with:

```sh
uv run python -m cra_forms describe-layout-profile \
  --profile-id T1-NOA-INDIVIDUAL \
  --database build/t1-priority-inputs.sqlite
```

CRA publishes layout guidance and a partial locator illustration, not a blank
fillable NOA PDF, so the profile records bilingual fields and location hints
without inventing PDF bounding boxes or fill support.

## Project details

- [Step-by-step guide to testing a form](specs/testing-the-library.md)
- [T1 and T2 development plan](specs/t1-t2-pipeline-plan.md)
- [Individual NOA layout profile](specs/t1-noa-layout-profile.md)
- [Current form coverage](specs/evidence/cra-form-completeness.md)
- [All indexed CRA forms: one row per form with read, fill, OCR, GIFI, rules, and geometry coverage](specs/cra-form-completeness-forms.md)
- [Machine-readable bilingual capability ledger (CSV)](specs/evidence/cra-form-completeness.csv)
- [Machine-readable schemas](specs/schemas/)

For the full command list, run:

```sh
uv run --active python -m cra_forms --help
```

## License

The CRA Forms software and project documentation are available under the
Apache License 2.0; see [LICENSE](LICENSE). Official CRA forms and other source
documents retain their own terms and are not relicensed by this project.
