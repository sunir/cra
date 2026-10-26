# T1/T2 and T4 bilingual synthetic roundtrip matrix

## Story

As a maintainer, I can verify supported typed values by writing them to pinned blank CRA PDFs and reading the same values back from the produced PDFs in both official languages.

## Matrix

The behavioral test `tests/test_roundtrip_matrix.py` ingests the pinned English/French T1 and T2 returns plus the T4 supporting-input fixtures into one SQLite catalog and roundtrips:

| Family | Language | Type | Field | Synthetic value |
|---|---|---|---|---|
| T1 Ontario | English | Decimal | Line 10130 | `725.50` |
| T1 Ontario | French | Decimal | Line 10130 | `725.50` |
| T1 Ontario | English | Identifier | Taxpayer SIN/TTN/ITN | `012345678` |
| T1 Ontario | French | Identifier | Taxpayer SIN/TTN/ITN | `012345678` |
| T1 Ontario | English | Identifier | Spouse SIN/TTN/ITN | `001234567` |
| T1 Ontario | French | Identifier | Spouse SIN/TTN/ITN | `001234567` |
| T1 Ontario | English | Month/day | Marital-status change date | `1231` |
| T1 Ontario | French | Month/day | Date de changement d'état civil | `1231` |
| T1 Ontario | English | Enum | Residence province | `ON` |
| T1 Ontario | French | Enum | Province de résidence | `ON` |
| T2 | English | Text | Line 011 | `123 Example Street` |
| T2 | French | Text | Line 011 | `123 Rue Exemple` |
| T2 | English | Date | Line 060 | `2025-01-01` |
| T2 | French | Date | Line 060 | `2025-01-01` |
| T2 | English | Boolean | Line 082 | `true`, `false` |
| T2 | French | Boolean | Line 082 | `true`, `false` |
| T4 input | English | Decimal | Box 14 | `1234.56` |
| T4 input | French | Decimal | Box 14 | `1234.56` |

For each case, the test requires fill readback and a fresh catalog-backed read to return the exact value and expected type, the requested language, a non-empty localized description, and a four-coordinate widget box. The taxpayer and spouse identifiers roundtrip independently in both languages with leading zeroes intact. The T1 month/day cases verify four-digit `MMDD` values and an explicit blank read; the T2 Boolean cases also require an explicit blank read before filling both answers. It writes and reopens a machine-readable matrix report containing each description and its geometry evidence. French line 10130 is an explicit AcroForm-only candidate: its XFA `bind match="none"` is preserved, and its exact native PDF path and widget are used for the roundtrip without upgrading its review status. Appearance remains `unverified` in this general test; field-level PDF.js evidence is tracked separately in `story-rendered-appearance.md`.

The same test queries each edition's normalized bilingual contract and records its title, purpose, landing page, exact PDF source URL, and SHA-256. Writable values are checked against the contract's JSON Schema before filling. Invalid typed values and unknown field IDs are rejected; calendar dates use the standard `date` format, and `MMDD` accepts leap day while rejecting impossible month/day pairs. The date writer rejects compact `YYYYMMDD` values to match the normalized ISO contract. T1 and T2 rule counts are reported per language, with localized rule text retained as `written_only`; the test does not execute tax logic.

## Known gap

The matrix demonstrates that a missing XFA dataset binding does not prevent a field-level roundtrip when an exact writable native AcroForm path and widget are available. French line 10130 remains `candidate_acroform_only`, not a dataset-backed or tax-reviewed mapping. T4 box 14 is a single editable global value; the protected second copy remains outside this field-level roundtrip and the whole T4 form stays unsupported.
