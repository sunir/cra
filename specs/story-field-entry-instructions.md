# Story: Preserve explicit field-entry format instructions

As a form consumer, I need machine-readable field entry hints taken from the official accessible labels so that I can format identifiers and dates without guessing.

## Acceptance criteria

- Full accessible labels remain intact as source descriptions.
- Explicit digit/letter count hints are additionally stored as filling-instruction candidates with an extraction method.
- English and French date-format wording is captured without translating labels.
- Instructions are exposed for raw fields and normalized semantic fields when a unique semantic field exists.
- Labels without a recognized explicit format hint do not receive inferred instructions.
- These hints do not make any PDF read/fill-ready by themselves.
