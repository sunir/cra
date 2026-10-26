# Story: Run a catalog-backed XFA read/fill operation

A user supplies a known T1 or T2 edition and values keyed by the catalog's XFA template path, and wants the CLI to read or fill the corresponding PDF reproducibly.

## Acceptance criteria

- `cra-forms read` takes a PDF plus form, edition, language and catalog; it emits versioned JSON with values and explicit blank/unmapped/conflicting statuses.
- `cra-forms fill` takes a blank template and JSON object keyed by exact catalog `template_path`; it validates every requested field before writing, rejects unknown/ambiguous/unmapped/read-only fields, writes a separate output, and emits readback plus appearance status.
- Dataset paths and PDF field names come from catalog evidence; field paths must resolve uniquely before a value is written.
- A test ingests an official fixture, fills one field through the CLI, then reads the output through the CLI and confirms both the XFA dataset and PDF field value.
- Tax rules remain unimplemented and visual appearance remains unverified; the CLI does not report either as successful.
