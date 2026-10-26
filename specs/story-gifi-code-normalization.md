# Story: Extract Schedule 100 GIFI code descriptions bilingually

A T2 package needs balance-sheet schedule values keyed by GIFI code, with the CRA's English/French descriptions and required schedule-total identifiers available to software.

## Acceptance criteria

- Ingesting official English and French T2SCH100 PDFs records the GIFI codes and descriptions printed on page 2 as localized, source-linked candidates.
- The parser identifies the page-1 GIFI codes marked as required and retains codes as strings.
- Continuation lines in a wrapped description are joined deterministically; the original source page and extraction method are retained.
- The catalog records that the printed list is a commonly-used subset, not the complete GIFI catalogue.
- No arithmetic validation is inferred from the presence of totals or codes.
- The bilingual Schedule 100 layout is represented as sectioned repeatable row slots with identifier/decimal types, PDF widget rectangles and any printed fixed GIFI code; unbound XFA cells remain explicitly not fill-ready.
- Each dynamic row code slot exposes an edition/language-scoped key reference to the GIFI code descriptions, preserving unknown codes rather than rejecting them against the printed common-code subset. Fixed-code rows include the matching localized description where available.
