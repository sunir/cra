# CRA form inventory and pipeline completeness

The official [CRA forms listed by number index](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html) and [French index](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires.html) contain **1,267 unique form IDs**, with **1,267 exact bilingual ID matches**, in the live snapshot acquired 2026-10-18. The detailed inventory includes every ID in those indexes, including uncatalogued, archived, and cancelled entries; it does not enumerate every historical edition or personalized CRA notice. The current T1/T2 pipeline catalogues **185 IDs**. Objective grouping outside catalogued T1/T2 family labels is deterministic title/ID keyword matching and should be reviewed before using it as a filing dependency graph.

| Target objective | CRA index IDs | Catalogued | Raw PDF intake EN/FR | Any edition read-supported EN/FR | Any edition write-supported EN/FR | Partial static mappings EN/FR |
|---|---:|---:|---:|---:|---:|---:|
| T1 | 53 | 43 | 50 | 40 | 40 | 2 |
| T2 | 145 | 142 | 145 | 44 | 44 | 0 |
| NOAs and tax-account records | 0 | 0 | 0 | 0 | 0 | 0 |
| RESP | 3 | 0 | 3 | 0 | 0 | 0 |
| RRSP | 12 | 0 | 12 | 0 | 0 | 0 |
| FHSA | 11 | 0 | 11 | 0 | 0 | 0 |
| TFSA | 6 | 0 | 6 | 0 | 0 | 0 |
| RRIF | 6 | 0 | 6 | 0 | 0 | 0 |
| RDSP | 5 | 0 | 5 | 0 | 0 | 0 |
| Other common financial planning | 313 | 0 | 309 | 0 | 0 | 0 |
| Other CRA / objective unclassified | 713 | 0 | 690 | 0 | 0 | 0 |

‘Raw PDF intake EN/FR’ counts unique form IDs with at least one generic PDF intake in both languages. The detailed table separates index discovery status, generic extraction status, heuristic field candidates, geometry, localized candidate descriptions, and written rule candidates from normalized semantic fields and verified read/fill capability. Generic candidates remain review-required and do not count as approved form mappings.

The full table includes every indexed ID, English/French names and landing pages, archive status, catalog/edition/artifact coverage, raw generic-intake candidates and rules, semantic and static field counts, value-region bounding boxes, scoped read/write capability, OCR status, and written-only rule counts:

[View the objective-grouped table for every indexed form](cra-form-completeness-forms.md)

[Download the full bilingual form inventory CSV](evidence/cra-form-completeness.csv)

No tax calculation rules are executable in this catalog (executable rules: 0); the reported rule counts are sourced written-only instructions. `read_status`/`write_status = supported` means at least one edition artifact has a verified mapped data scope, not that every PDF control or tax rule is supported. `static_pdf_read/write` separately marks partial static-PDF overlay scopes. Static candidate bounding boxes are form-specific value rectangles; widget boxes come from native PDF widgets. OCR status describes tested OCR execution only. NOA is personalized CRA correspondence, not a blank form, so NOA-related forms are classified by explicit title/ID evidence and the count does not cover personalized assessment notices. Blank or not-catalogued entries mark work not yet evaluated.
