# CRA Forms

CRA Forms is a local Python library and command-line tool for inspecting, reading, and filling Canada Revenue Agency PDF forms. It records form fields, labels, and page locations in SQLite, and can write supplied values into supported PDFs and read them back. The workflow runs without an LLM.

## Try a form

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). From this repository, install the project:

```sh
uv sync
```

Inspect a local CRA PDF:

```sh
tools/inspect-local-pdf.sh path/to/form.pdf T2 en
```

The command prints the directory where it saved its results. Open `description.json` there to see the fields the PDF exposes, including candidate IDs, labels, value types, and page locations. The same directory contains the SQLite database and an intake report. You can use the included English T2 sample instead of your own PDF:

```sh
tools/inspect-local-pdf.sh data/sources/t2/t2-fill-26e.pdf T2 en
```

To fill a field, copy its candidate ID from `description.json` into a JSON file. For example:

```json
{
  "values": {
    "xfa:00001": "123456789"
  }
}
```

Pass that file and the same PDF to the roundtrip command:

```sh
tools/roundtrip-local-pdf.sh data/sources/t2/t2-fill-26e.pdf values.json T2 en
```

The command saves a filled copy and checks the requested values by reading them back. It leaves the source PDF untouched. It also accepts a direct PDF URL or an official CRA forms page URL. Candidate IDs depend on the PDF, so inspect a form before preparing its values. Use sample data when trying the workflow.

## What to expect

For a form without reviewed mappings, the tool reports field candidates it can identify from the PDF, such as native field names, labels, types, and bounding boxes. These candidates are evidence for review; they are not guaranteed to identify the tax meaning of each box. Forms with reviewed T1 or T2 mappings have richer descriptions and fill support, but coverage varies by form and edition.

The tool can write values into supported PDF fields and check them by reading the result back. It does not yet determine which forms apply to a taxpayer, calculate a return, or validate tax rules. Scanned forms and fields that have no writable PDF control may need additional OCR or layout mapping.

## Run the examples and tests

Run the sample-form workflow to exercise bilingual intake, filling, and readback across the included T1, T2, and supporting-form samples:

```sh
tools/smoke-test-sample-forms.sh
```

To run the focused T1 and T2 command-line tests:

```sh
uv sync --extra test
uv run pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
```

## More detail

- [Try the library step by step](specs/testing-the-library.md)
- [T1 and T2 development plan](specs/t1-t2-pipeline-plan.md)
- [Form coverage report](specs/evidence/cra-form-completeness.md)
- [Machine-readable schemas](specs/schemas/)

See all available commands with `uv run --active python -m cra_forms --help`.
