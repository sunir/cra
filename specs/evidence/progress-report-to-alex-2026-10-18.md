# CRA forms pipeline progress report for Alex — 2026-10-18

## Census and objective coverage

The captured official CRA forms-by-number indexes (English and French, refreshed 2026-10-18) contain **1,267 unique form IDs, all matched across both languages**. The complete per-form table below includes listed, archived, and cancelled index entries, whether or not they have been ingested. The census is all forms in those indexes, not every CRA publication, package, guide, historical edition, or personalized notice of assessment. NOAs are included as a target objective; the forms-by-number indexes contain no standalone blank NOA form.

| Target objective | Indexed form IDs | Catalogued IDs | Read/fill supported in both languages | Mapped static PDF fields EN/FR | Written-only rules EN/FR |
|---|---:|---:|---:|---:|---:|
| T1 | 51 | 37 | 36 | 2,407 / 2,404 | 3,327 / 3,358 |
| T2 | 36 | 33 | 33 | 0 / 0 | 1,428 / 1,447 |
| NOAs and tax-account records | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| RESP | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| RRSP | 12 | 0 | 0 | 0 / 0 | 0 / 0 |
| FHSA | 11 | 0 | 0 | 0 / 0 | 0 / 0 |
| TFSA | 6 | 0 | 0 | 0 / 0 | 0 / 0 |
| RRIF | 6 | 0 | 0 | 0 / 0 | 0 / 0 |
| RDSP | 5 | 0 | 0 | 0 / 0 | 0 / 0 |
| Other common financial planning | 369 | 0 | 0 | 0 / 0 | 0 / 0 |
| Other CRA / objective unclassified | 768 | 0 | 0 | 0 / 0 | 0 / 0 |
| **Total** | **1,267** | **70** | **69** | **2,407 / 2,404** | **4,755 / 4,805** |

“Read/fill supported” means the catalog's artifact capability gate reports a bilingual mapped scope, not that every form control or tax rule is covered. T2 Short has a hash-pinned, drift-checked 129-field scope (127 writable, 2 read-only) in both languages, including split and repeated business-number controls, three page-two identity copies, a protected read-only signing-officer signature, and eight repeated Schedule 1 summary amounts. The page-two copies have explicit bilingual instructions to repeat lines 001, 002, and 060; no automatic copy synchronization is claimed. All 154 widgets are accounted for with zero unclassified widgets; five action/warning widgets and two corresponding XFA paths remain excluded from tax data. RC431 has 43 fields and 45 normalized widgets per language with full bilingual CLI fill/readback and PDF.js appearance checks. RC431 retains five Clear Data widgets and eleven XFA action/page-metadata exclusions per language. Scoped capability does not imply electronic signing or executable tax logic.

## Completeness and automation status

The full source-tree replay processed **70 form IDs, 71 editions, and 142 English/French PDF artifacts**. The refreshed SQLite catalog has integrity `ok` and zero foreign-key violations. T2 Short and RC431 are catalog-supported for their tested mapped scopes in English and French. Across catalogued form artifacts, the refreshed inventory reports 8,530 semantic fields per language, 10,824 / 10,821 field/value bounding boxes, 52 rendered-XFA geometry records per language, and 4,755 / 4,805 bilingual written-only rule localizations. These are edition/artifact-level counts, not unique taxpayer concepts. The v5 T2 Short addition was validated and reingested bilingually; the other artifacts retain the last successful full source-tree replay state.

**Executable tax calculation or validation rules: 0.** The rule counts are source-linked instructions preserved as written-only evidence. The deterministic field extraction, normalization, readback, and filling paths exercised by the T1/T2 tests run without an LLM. OCR is not broadly implemented: digital fields are read from PDF structures; raster/print OCR remains unassessed outside selected T2203 page experiments. PDF text extraction and PDF.js visual checks do not count as OCR.

T2203 is the largest partial scope: 2,292 English / 2,307 French selected-page static fields and 2,066 written-only rules per language, through Nunavut page 106. Its selected mappings have no-LLM CLI fill/readback coverage and independent rendering checks; this does not establish whole-form read/write support. T2 Short roundtrips all 127 writable mapped fields per language, including line 001 business-number segments, page-two repeats for lines 001/002/060, and the two occurrences each for lines 296, 396, 500, and 510; the fixed `RC` component and protected signature read back and reject writes. Twenty-one localized calculation instructions per language remain `written_only` and target both case occurrences for those four lines. PDF.js confirms visible output for all eight summary amounts and all three page-two identity copies in each language; the tax-year-end input is displayed as compact `YYYYMMDD`. Its lines 040 and 085 remain bilingual enums, and all 16 line-choice combinations pass PDF.js appearance checks. The five unmapped widgets and two unresolved XFA paths per language are limited to Clear Data and warning controls, all classified as non-tax; T2 Short still does not implement calculations, eligibility decisions, or electronic signatures. RC431 roundtrips all 43 accessible inputs in both languages, and PDF.js confirms every value and choice state is visible. Its three localized conditional instructions per language remain written-only.

## Complete all-forms table

- [All 1,267 indexed CRA form IDs, grouped by T1, T2, NOAs/tax-account records, RESP, RRSP, FHSA, TFSA, RRIF, RDSP, other common financial planning, and other CRA/unclassified](../cra-form-completeness-forms.md). Each row has bilingual names and landing pages, listing/archive state, catalog status, semantic/static fields, bounding boxes, read/fill status, written-only rules, and OCR status.
- [Machine-readable bilingual CSV, one row per form ID](cra-form-completeness.csv)
- [Inventory definitions and group totals](../cra-form-completeness.md)

Objective classification outside the catalogued T1/T2 family labels uses title and ID evidence, so those buckets are discovery groups and should be reviewed before treating them as filing dependencies. The immediate implementation focus remains T1/T2; the other named financial-planning and NOA groups have no catalogued IDs yet.
