# CRA Forms

This project is a Python library and command-line tool for working with Canada Revenue Agency PDF forms. It can inspect a form, save what it finds in SQLite, read values from supported PDFs, and fill supported fields. It runs locally and does not use an LLM.

The project is still under development. A form can be inspected without prior setup, but inspection does not always tell us what a field means for tax purposes. The tool reports what it can find in the PDF—such as field names, printed labels, and page locations—and marks uncertain matches for review. Reviewed T1 and T2 fields have broader support. Tax calculations and deciding which forms apply are outside the current scope.

## Try it on a PDF

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). In the repository directory, install the project:

```sh
uv sync
```

Give the tool a CRA PDF you have downloaded:

```sh
tools/inspect-local-pdf.sh /path/to/form.pdf
```

It creates a new run folder under `build/manual-test/`. Open `description.json` in that folder to see the fields and locations found in the PDF. The SQLite database and `intake.json` are saved beside it. This first step only inspects the PDF; it does not change it.

You can also give it an official CRA form page URL or a direct PDF URL to inspect and fill a downloaded form in one run. To do that, prepare a JSON file containing the field IDs from `description.json` and the values you want written:

```json
{
  "values": {
    "FIELD_ID_FROM_DESCRIPTION": "Example value"
  }
}
```

Then run:

```sh
tools/roundtrip-local-pdf.sh /path/to/form.pdf values.json T1 en
```

The command writes a new PDF under `build/manual-test/` and reads the requested values back to check that they were saved. It does not overwrite your original PDF. Field IDs and fields the tool can write vary by form, so use the IDs in that form's `description.json`. Use test data first.

## What works today

- **Unfamiliar forms:** inspect local CRA PDFs or PDFs linked from CRA form pages; record the PDF, its source, and extracted field and layout information in SQLite.
- **Reading and filling:** read or write supported PDF fields using the command line, then check the written values by reading the PDF again.
- **Known T1 and T2 fields:** use reviewed mappings for the implemented portions of T1 and T2 forms. This is not complete coverage of every field, schedule, or edition.
- **English and French:** many supported forms have bilingual field descriptions and tests. Coverage differs by form.

It cannot reliably assign tax meaning to every box on an unfamiliar PDF, validate tax rules, calculate a return, or fill every kind of printed or scanned form automatically. Those capabilities require more form mappings and validation work.

## Check the T1 and T2 examples

The repository includes sample CRA PDFs and automated tests for the currently mapped T1 and T2 fields. To run the tests for the main return slices:

```sh
uv sync --extra test
uv run pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
```

For a broader sample of bilingual return and supporting forms, run:

```sh
tools/smoke-test-sample-forms.sh
```

The test results show which fields and forms are covered; a passing test does not mean every field on that form is implemented.

## More information

- [Hands-on library guide](specs/testing-the-library.md): more commands and sample PDFs.
- [T1 and T2 work plan](specs/t1-t2-pipeline-plan.md): current project plan and progress.
- [Form coverage report](specs/evidence/cra-form-completeness.md): what has been inventoried and how complete the records are.
- [Schemas](specs/schemas/): formats for machine-readable requests and results.

## Development

Run the full test suite with:

```sh
uv sync --extra test
uv run pytest
```

See available commands with `uv run python -m cra_forms --help`.
