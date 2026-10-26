# Story: versioned CLI contracts and errors

As an agent invoking the CRA catalog pipeline, I need every successful command result and failure to have a versioned JSON envelope so that I can process outputs without scraping human-oriented stderr text.

## Contract

- Successful `ingest`, `describe`, and `fill` JSON outputs include `contract_version: "1"`; `read` uses contract version `"2"` because its value/exclusion semantics changed. All include their operation name. Failure envelopes remain version `"1"`.
- Application failures preserve exit status 2 and emit no success JSON on stdout.
- Failure JSON is written to stderr with `contract_version`, `operation`, and `error` (`code`, `message`).
- Error codes are stable classifications: `INVALID_JSON`, `DATABASE_ERROR`, `FILE_IO_ERROR`, `INVALID_INPUT`, and `COMMAND_FAILED`. The message is diagnostic text and may change.
- JSON Schemas live in `specs/schemas/`; they are public contract artifacts and must change with an intentional contract version update.
- Version-2 `read` results conform to `schemas/read-result.schema.json`, including typed field values, blank/present status, and page/widget bounding-box evidence. Unfiltered reads account for every field in the artifact's XFA inventory: semantic values are returned in `fields`, while only classified non-value controls and choice-option children are listed in `excluded_controls` with a reason. Unknown or unresolved data controls remain in `fields` and make the result `partial`. `complete_for_selected_fields` means every returned semantic value was readable; it does not certify that the whole form is read/fill ready. The CLI ships the same schema copy under `cra_forms/schemas/`.
- Evidence always includes page, bounding box, and coordinate space; native controls also carry a `widget_id`, while geometry-only static PDF candidates carry source geometry without a widget identifier.

## Acceptance

- Offline end-to-end T2 English/French CLI tests ingest each pinned official PDF, describe a localized field contract, read blank state, fill a synthetic address, and read it back with widget geometry evidence; successful outputs assert the versioned contracts.
- A valid but empty SQLite catalog returns `INVALID_INPUT` for an unknown form, with a parseable error envelope and no stdout.
- Result schemas pin version 1 for non-read commands and version 2 for `read`; the error schema pins version 1. The read schema validates real bilingual T1/T2 CLI output, static-PDF read output, and direct T2 scalar/Boolean/date plus T1 Schedule 3 multi-select results.
- Direct read-contract tests reconcile unfiltered English/French T1 and English T2 value plus exclusion IDs against each artifact's complete XFA inventory, validate results against the read schema, and exercise unresolved data controls remaining visible as partial results.

## Limits

`argparse` syntax errors retain argparse's usage output. Error codes currently classify failure categories rather than individual validation causes; messages distinguish those causes for diagnostics.
