# CRA forms pipeline progress report for Alex — 2026-10-17

## Census and objective coverage

The refreshed bilingual CRA forms-by-number census contains **1,267 unique form IDs**, with English and French matches, landing pages, names, listing/archive status, and objective classification. This is the full CRA forms-by-number index snapshot; tax packages, guides/publications, and personalized notices of assessment are separate CRA products. The downloadable and detailed all-ID tables include uncatalogued and archived entries. NOAs are represented as an objective bucket; the index contains no standalone blank NOA form because notices are issued records.

| Target objective | Indexed form IDs | Catalogued IDs | Bilingual read/fill scope | Static PDF fields mapped EN/FR | Written-only rules EN/FR |
|---|---:|---:|---:|---:|---:|
| T1 | 51 | 37 | 36 forms | 2,197 / 2,194 | 3,094 / 3,125 |
| T2 | 36 | 31 | 31 forms | 0 / 0 | 1,404 / 1,423 |
| NOAs and tax-account records | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| RESP | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| RRSP | 12 | 0 | 0 | 0 / 0 | 0 / 0 |
| FHSA | 11 | 0 | 0 | 0 / 0 | 0 / 0 |
| TFSA | 6 | 0 | 0 | 0 / 0 | 0 / 0 |
| RRIF | 6 | 0 | 0 | 0 / 0 | 0 / 0 |
| RDSP | 5 | 0 | 0 | 0 / 0 | 0 / 0 |
| Other common financial planning | 369 | 0 | 0 | 0 / 0 | 0 / 0 |
| Other CRA / objective unclassified | 768 | 0 | 0 | 0 / 0 | 0 / 0 |
| **Total** | **1,267** | **68** | **67** | **2,197 / 2,194** | **4,498 / 4,548** |

The 36 T1 and 31 T2 figures mean at least one edition has a verified bilingual mapped scope that can be read and filled with the CLI. They do not mean all controls or tax logic are covered. T1's 37 catalogued IDs include the standard-print T2203 and 5000-R, which are structure-only at whole-form level and have partial mapped overlays. T2203 currently has 2,082 English / 2,097 French mapped static fields with bounding boxes and 1,833 bilingual written-only rules per language, covering selected pages through Yukon page 93 and NT page 95; it has selected-page OCR experiments and no whole-form OCR. The aggregate includes 8,358 semantic XFA fields per language across catalogued editions, 10,442 / 10,439 value bounding boxes, and 52 rendered-XFA geometry entries per language. These metrics count edition/artifact fields, not unique taxpayer concepts.

**Executable tax calculation/validation rules: 0.** Rules counted above are English/French source instructions retained as written-only evidence. OCR is not broadly implemented: digital XFA fields are extracted directly, while raster/print OCR is unassessed outside selected T2203 page experiments. Objective classification outside T1/T2 uses identifier/title keywords and needs review; the table is a discovery census, not a filing dependency graph.

## Complete per-form table

- [All 1,267 indexed IDs, grouped by target objective, with EN/FR titles and landing pages, catalogued status, edition/artifact counts, fields, bounding boxes, read/write scope, rules, and OCR status](cra-form-completeness.md)
- [Machine-readable bilingual CSV, one row per form ID](cra-form-completeness.csv)
- [Inventory methodology and aggregate summary](../cra-form-completeness.md)

## T1/T2 pipeline progress

The pinned catalog has 69 editions and 138 English/French PDF artifacts, across 68 form IDs. The recent T2203 static mappings cover Yukon pages 89–93 and NT pages 94–95; each implemented slice is extracted and filled through deterministic Python/PDF geometry and verified by readback without an LLM. Mapping selected static pages does not make the whole standard-print form read/fill supported. The latest source-tree replay stores 2,082 English / 2,097 French T2203 candidate fields and 1,833 written-only rules per language, with SQLite integrity `ok` and zero foreign-key violations. The full no-LLM public-CLI gate passes exact fill/readback for all 2,082 / 2,097 values (2 passed in 22:35).

The immediate implementation scope is still T1/T2. RESP, RRSP, FHSA, TFSA, RRIF, RDSP, other financial-planning objectives, and NOA-related records are included in the all-index census but have no ingested form IDs yet. The census is complete for the captured CRA forms-by-number index snapshot; it does not claim to include every CRA publication, package, guide, historical edition, or personalized notice of assessment.
