# CRA form inventory and pipeline completeness

The official [CRA forms listed by number index](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html) and [French index](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires.html) contain **1,265 unique form IDs**, with **1,265 exact bilingual ID matches**, in the live snapshot acquired 2026-10-31. The detailed inventory includes every ID in those indexes, including uncatalogued, archived, and cancelled entries; it does not enumerate every historical edition or personalized CRA notice. The current T1/T2 pipeline catalogues **190 IDs**. Catalog sources: build/catalog.sqlite, build/t1-priority-inputs.sqlite. Objective grouping outside catalogued T1/T2 family labels is deterministic title/ID keyword matching and should be reviewed before using it as a filing dependency graph.

| Target objective | CRA index IDs | Catalogued | Raw PDF intake EN/FR | Read-supported in both languages | Fill-supported in both languages | Partial static mappings in both languages |
|---|---:|---:|---:|---:|---:|---:|
| T1 | 58 | 48 | 55 | 45 | 45 | 1 |
| T2 | 184 | 142 | 184 | 44 | 44 | 0 |
| NOAs and tax-account records | 0 | 0 | 0 | 0 | 0 | 0 |
| RESP | 3 | 0 | 3 | 0 | 0 | 0 |
| RRSP | 12 | 0 | 12 | 0 | 0 | 0 |
| FHSA | 11 | 0 | 11 | 0 | 0 | 0 |
| TFSA | 6 | 0 | 6 | 0 | 0 | 0 |
| RRIF | 6 | 0 | 6 | 0 | 0 | 0 |
| RDSP | 5 | 0 | 5 | 0 | 0 | 0 |
| Other common financial planning | 286 | 0 | 282 | 0 | 0 | 0 |
| Other CRA / objective unclassified | 694 | 0 | 674 | 0 | 0 | 0 |

## Forms reaching each pipeline stage

Each count is a unique CRA index form ID with evidence for that stage in the indicated language. ‘Both’ is the intersection of the English and French form IDs. Raw candidates are unreviewed; read/fill counts mean a verified mapped scope exists for at least one edition, not whole-form support.

| Pipeline stage | English | French | Both languages |
|---|---:|---:|---:|
| CRA index entry | 1265 | 1265 | 1265 |
| Catalogued in SQLite | 190 | 190 | 190 |
| Official landing-page URL | 1265 | 1265 | 1265 |
| Landing-page purpose candidate | 1044 | 1003 | 990 |
| Direct PDF source URL | 1241 | 1241 | 1241 |
| PDF artifact fingerprint in generic intake | 1238 | 1241 | 1238 |
| Raw PDF field candidates extracted | 1194 | 1195 | 1194 |
| Raw field candidates with bbox | 1104 | 1106 | 1104 |
| bbox field regions imported | 4 | 0 | 0 |
| bbox page trees persisted | 3 | 0 | 0 |
| Localized description candidates | 1194 | 1195 | 1194 |
| Written-rule text candidates | 1206 | 1198 | 1182 |
| Normalized semantic fields persisted | 182 | 182 | 182 |
| Normalized fields with bbox | 181 | 182 | 181 |
| Read-supported mapped scope | 89 | 89 | 89 |
| Fill-supported mapped scope | 89 | 89 | 89 |
| Generic candidate-roundtrip E2E defined | 2 | 2 | 2 |
| Independent PDF.js appearance gate defined | 1 | 1 | 1 |
| Static-PDF overlay fields mapped | 1 | 1 | 1 |
| Form-specific OCR adapter status recorded | 1 | 1 | 1 |
| GIFI code set present | 2 | 2 | 2 |
| Localized GIFI descriptions present | 2 | 2 | 2 |
| Executable tax logic present | 0 | 0 | 0 |
| Localized written-only rules persisted | 158 | 156 | 155 |

The bbox rows count English source forms with imported regions (4) and stored
page trees (3); there are no French bbox handoffs yet. The four imports include
one T2203 mixed-OCR starter marked provisional in
[`data/layout/bbox/manifest.json`](../data/layout/bbox/manifest.json). Per-form
rows show the bbox and tree counts separately. Static geometry candidate totals
can overlap across independent detectors and are not deduplicated by field.

This snapshot has **89 form IDs** with verified read/fill scopes in both languages and **1 additional form ID** with partial static-PDF mappings in both languages. These are field-scope counts, not whole-form coverage; the T2203 static mapping is one of those partial scopes.

‘Raw PDF intake EN/FR’ counts unique form IDs with at least one generic PDF intake in both languages. The detailed table separates index discovery status, generic extraction status, heuristic field candidates, geometry, localized candidate descriptions, written rule candidates, and selected-candidate generic E2E test declarations from normalized semantic fields and verified read/fill capability. Generic candidates remain review-required and do not count as approved form mappings; test declarations do not certify the latest test run passed.

The full table includes every indexed ID, English/French names and landing pages, direct PDF download URLs by language, archive status, catalog/edition/artifact coverage, raw generic-intake candidates and rules, semantic and static field counts, value-region bounding boxes, read/fill status by language, OCR status by language, GIFI code and localized-description coverage, executable logic, and written-only rules:

[View the objective-grouped table for every indexed form](cra-form-completeness-forms.md)

[Download the full bilingual form inventory CSV](evidence/cra-form-completeness.csv) · [Generic E2E test coverage evidence](evidence/generic-intake-e2e-coverage.json)

No tax calculation rules are executable in this catalog (executable rules: 0); the reported rule counts are sourced written-only instructions. `read_status`/`write_status = supported` means at least one edition artifact has a verified mapped data scope, not that every PDF control or tax rule is supported. `static_pdf_read/write` separately marks partial static-PDF overlay scopes. Static candidate bounding boxes are form-specific value rectangles; widget boxes come from native PDF widgets. The OCR stage count reports a form-specific adapter status, not the number of OCR runs or whole-form OCR coverage. NOA is personalized CRA correspondence, not a blank form, so NOA-related forms are classified by explicit title/ID evidence and the count does not cover personalized assessment notices. Blank or not-catalogued entries mark work not yet evaluated.
