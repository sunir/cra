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

For many PDFs, the tool can find built-in fields, their labels, types, and page positions. It can fill and read back supported XFA or AcroForm fields. Where there are no built-in fields, it can identify some printed boxes and overlay text, but those results need review.

Finding a field does not tell the tool what the field means for a tax return. Unreviewed fields are recorded as candidates; their labels and box positions may need a person to confirm. Reviewed T1 and T2 mappings provide more meaning for the forms and editions they cover, but coverage varies.

The tool does not decide which forms apply to a person or business, calculate a tax return, or check tax rules. Scanned forms may need OCR, and handwritten entries are not supported. A successful fill/readback confirms that text was written and can be read from the PDF; it does not confirm that the tax information is correct.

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

## Project details

- [Step-by-step guide to testing a form](specs/testing-the-library.md)
- [T1 and T2 development plan](specs/t1-t2-pipeline-plan.md)
- [Current form coverage](specs/evidence/cra-form-completeness.md)
- [Machine-readable schemas](specs/schemas/)

For the full command list, run:

```sh
uv run --active python -m cra_forms --help
```

## License

The CRA Forms software and project documentation are available under the
Apache License 2.0; see [LICENSE](LICENSE). Official CRA forms and other source
documents retain their own terms and are not relicensed by this project.
