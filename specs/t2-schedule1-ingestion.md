# Bilingual T2SCH1 line 101 slice

## Source and scope

The current bilingual [CRA Schedule 1 pages](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch1.html) / [French Schedule 1 page](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch1.html) link to the 2025 accessible fillable PDFs. The PDFs and source manifests are stored under `data/sources/t2-schedules/`. Each manifest records the official PDF URL and SHA-256, the localized page title and purpose text, and the landing-page snapshot hash and path.

Schedule 1 now has scoped bilingual read/fill support for its 145 normalized semantic fields. The capability manifests pin each PDF hash, all field/widget counts, and the excluded action/page-metadata XFA paths; the English internal hyphenation property is also accounted for explicitly.

## Extracted structure and field path

| Language | Pages | PDF fields | Widgets | XFA fields | Line 101 rectangle (PDF user-space points) |
|---|---:|---:|---:|---:|---|
| English | 4 | 297 | 149 | 155 | `[361.0, 553.002, 431.0, 563.001]` |
| French | 4 | 297 | 149 | 154 | `[370.0, 547.001, 440.0, 557.0]` |

The catalog extracts 134 decimal candidates in each language: the existing printed-identifier fields plus eight repeated line totals and eight amount cells in the two four-row “other additions/deductions” tables. It also normalizes 11 text candidates: the business number, corporation name, compact `YYYYMMDD` tax year-end string, and eight table description cells. The added fields use occurrence-scoped IDs and exact XFA-to-AcroForm paths; where the PDF inserts a `TY-end` hierarchy absent from the XFA path, the single fiscal-period field uses an explicit path alias. Generic matching may propose an exact same-path XFA dataset candidate for repeated table rows; the Schedule 1 normalizer retains these as AcroForm-only because the source does not establish a supported XFA write binding. Dynamic row descriptions are localized from the printed table context. The fixture test fills all 134 decimal candidates and all 11 text candidates in each language, reads them back, and checks widget geometry evidence. Line 101 separately verifies blank differs from explicit `0.00`; PDF.js independently renders `1234.56` visibly in both PDFs. Ingesting the schedule also resolves the corresponding T2 line 300 schedule reference in each language.

The separate generic intake route drafts 144 hash-pinned review proposals per
language without a Schedule 1 normalizer: 126 printed-identifier fields and 18
path-key fields with no printed identifier. It pairs two language-specific
line paths by unique printed identifier/type, and aligns the sixteen repeated
table controls with the narrowly scoped French `Cellule` / English `Cell`
component alias. The generic test fills and reads all 144 proposals in each
language and the optional PDF.js batch verifies their visible values. The
tax-year-end field remains outside the proposal set because its generic XFA
binding is unsupported. These proposals stay review-required and are distinct
from the 145-field scoped catalog contract above.

These table and line fields remain `candidate_acroform_only`. The supplemental tax-year-end value is kept as text because its source requests year, month, and day components and the runtime date adapter accepts ISO dates. Public CLI tests read all 145 fields, fill and read back all 145 values, validate the JSON Schema, and reject field-count or exclusion-path drift in both languages. The inspected schedule PDFs have no XFA checkbox or radio controls, so the state adapter has no additional T2SCH1 cases to enable. PDF.js batch rendering verifies blank baselines and exact visible values for all 145 mapped tax-data fields in both languages. Tax reconciliation arithmetic remains written-only.

## Verification

`tests/test_t2_discovered_schedules.py` covers bilingual source-backed ingestion, all 134 decimal field roundtrips, the 11 supplemental text field roundtrips, descriptions, blank-versus-zero semantics, exact readback, the full CLI contract, package dependency resolution, and geometry. `tests/test_pdfjs_render.py` covers representative single-field checks and the full 145-field bilingual appearance matrix when the optional renderer is enabled.

```sh
uv run pytest -q tests/test_t2_discovered_schedules.py -k t2sch1_line_101
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py -k t2sch1_line_101_decimal
```
