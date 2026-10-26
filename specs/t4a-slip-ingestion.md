# T4A slip input ingestion

The 2025 bilingual T4A Statement of Pension, Retirement, Annuity, and Other Income is a T1 supporting input. The pinned English and French manifests retain their CRA landing pages and fillable PDF hashes under `data/sources/t4a/`. The localized purpose statements now quote the CRA landing-page descriptions and link to pinned HTML snapshots with SHA-256 provenance.

## Slip 1 identity fields

The six editable first-slip fields are normalized with bilingual XFA labels, exact dataset/PDF paths, widget rectangles, and source maximum lengths: recipient first name, initials, last name, address, payer name, and tax year. Tax year is exposed as a four-digit `year` value type; the other five are text fields. The generated `field_key` identifiers describe their role instead of inventing printed box numbers.

`tests/test_cli_runtime.py::test_t4a_identity_fields_through_public_cli` ingests both languages, checks the localized field contract and lengths, reads the blank PDF without field filters, fills all six identity fields, then reads the populated PDF and validates both envelopes against the versioned read schema. `tests/test_pdfjs_render.py::test_t4a_identity_fields_render_bilingually` independently checks visible appearance for all six values in both languages.

## Box 015 payer-offered dental benefits

The fillable PDF exposes Box 015 as saved codes `1` through `5` without option labels. The official CRA payer pages provide the bilingual code table, so ingestion now attaches the localized option labels and a hash-pinned extraction method to the field. The blank choice is represented as the localized placeholder (`Select` / `Choisir`); codes 1–5 remain strings. The scope includes the choice because its printed identifier, selected value, binding, and localized source definition are now explicit. This field records payer-reported access coverage; it does not determine eligibility for the Canadian Dental Care Plan.

The English and French source pages are snapshotted under `data/sources/t4a-guidance/html/` and represented by `specs/evidence/discovery-t4a-box015-{en,fr}.json`. `tests/test_t4a_box015_options.py` verifies the source hashes and each code/label pair against those snapshots.

The bilingual T4A package test now fills and reads back all 40 mapped source fields, including Box 015 and the six identity fields, then verifies the repeating Box 034 code/amount transfer into T1 line 20600 while preserving the leading zero in the code. The public CLI E2E fills and reads back the identity fields and a Box 015 choice in both languages. PDF.js verifies all 40 fields, including the dropdown choice and all 12 repeating code/amount pairs, in English and French. The renderer used Chromium with Ubuntu libraries extracted under `/tmp`; system packages were not changed. Both manifests pin 40 semantic/writable fields, 40 normalized widgets, 42 unmapped widgets (40 verified protected Slip 2 aliases and two Clear Data actions), zero unclassified widgets, and the localized action exclusion. Scope-drift tests reject changed counts and paths. This is supported scope for the mapped Slip 1 input contract; it does not claim the form's protected copies as separate inputs.

When writable Slip 1 values are filled, the runtime also synchronizes values to exact protected Slip 2 aliases with matching global XFA dataset paths and control types. The bilingual public CLI test verifies the protected PDF values while keeping Slip 2 outside the semantic input contract.

Official code-table sources: [CRA T4A payer instructions, English](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/completing-filing-information-returns/t4a-information-payers/t4a-slip.html#bx015) and [French](https://www.canada.ca/fr/agence-revenu/services/impot/entreprises/sujets/retenues-paie/remplir-produire-declarations-renseignements/t4a-information-payeurs/feuillet-t4a.html#bx015).
