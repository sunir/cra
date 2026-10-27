# CRA Forms

CRA Forms is a local, no-LLM toolkit for inspecting, reading, and filling Canada Revenue Agency PDFs. It turns a PDF into a SQLite record of its structure—fields, labels, page locations, and source evidence—then lets you read or write selected values and verify them against the resulting PDF.

The pipeline can start from a local PDF, a direct CRA PDF URL, or a CRA form page. It handles fillable XFA and AcroForm PDFs, and can identify answer-cell geometry on standard-print PDFs. What it can do with a particular field depends on the PDF: structural candidates can be inspected immediately, while semantic names and tax meaning require a reviewed mapping. It does not calculate tax or decide whether a form or schedule applies.

## Try a CRA form

You need Python 3.11 or later and [`uv`](https://docs.astral.sh/uv/). From the repository root:

```sh
uv sync
```

Inspect a local PDF or an official CRA form page:

```sh
tools/inspect-local-pdf.sh data/sources/t2/t2-fill-26e.pdf T2 en
```

The command creates a fresh SQLite database and JSON reports under `build/manual-test/`. The description lists candidate IDs, labels, candidate value types, and PDF bounding boxes. These are extracted observations; they may need review before you can treat a field as a tax value.

To fill chosen candidates and check the values by reading the generated PDF back, prepare a JSON file with the candidate IDs from the inspection report:

```json
{
  "values": {
    "xfa:00001": "012345678"
  }
}
```

Then run:

```sh
tools/roundtrip-local-pdf.sh data/sources/t2/t2-fill-26e.pdf values.json T2 en
```

The helper also accepts an official CRA form landing-page URL in place of a local PDF. It selects a linked PDF, records it by content hash, fills the requested candidates, and checks independent readback. Outputs are written to a new run directory under `build/manual-test/`. Candidate IDs and supported write types vary by PDF; use the inspection report rather than assuming IDs from this example apply to another form.

For a direct CLI workflow or more examples, see the [library guide](specs/testing-the-library.md).

## T1 and T2

The repository includes pinned English and French T1 and T2 PDFs, example requests, and end-to-end tests. The mapped T1 5006-R and T2 return slices can be filled through the public CLI and read back without an LLM:

```sh
uv run pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
```

These tests exercise the currently mapped writable fields, not every field in every T1 or T2 edition. The [coverage report](specs/evidence/cra-form-completeness.md) describes indexed form coverage; [the pipeline plan](specs/t1-t2-pipeline-plan.md) tracks remaining work.

## How the pipeline works

1. **Intake** records the source PDF, its hash, and structural evidence in SQLite. For a CRA landing page, `intake-cra-page` also records the page and discovers its PDF links.
2. **Describe** returns localized text, field and control candidates, bounding boxes, and extraction provenance as JSON.
3. **Review and map** connects PDF controls to stable form fields. Suggestions are kept separate from approved mappings so uncertain extraction does not silently become tax meaning.
4. **Read or fill** operates on selected, supported fields. Readback checks what the generated PDF contains; an optional PDF.js test can also check whether values appear when rendered.

The stages are deterministic and run locally. OCR can extract text from image-based pages when Tesseract and its language data are installed. Geometry or OCR alone cannot identify the meaning of an unknown answer box; that requires a known-form crosswalk or review.

## Development

Install test dependencies and run the suite:

```sh
uv sync --extra test
uv run pytest
```

The opt-in PDF.js rendering checks require the dependencies documented in [`tools/pdfjs-xfa-renderer/README.md`](tools/pdfjs-xfa-renderer/README.md). Additional CLI commands are available with `uv run python -m cra_forms --help`.

## Project documents

- [T1/T2 pipeline plan](specs/t1-t2-pipeline-plan.md): project scope and next steps.
- [Library guide](specs/testing-the-library.md): hands-on intake, fill, and readback workflows.
- [Form coverage](specs/evidence/cra-form-completeness.md): indexed CRA forms and current completeness evidence.
- [Schema definitions](specs/schemas/): machine-readable command result and request formats.
- [Discovery notes](specs/story-discovery.md): source inventory, matching limits, and unresolved coverage.
