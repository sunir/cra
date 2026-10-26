# Bilingual ingestion of T2SCH125 and T2SCH141

## Scope

This increment takes two schedule candidates from the sourced T2 return dependency inventory through official PDF acquisition, metadata provenance, SQLite ingestion, dependency resolution, and a selected field read/fill path. It does not claim that either schedule is fully mapped or ready for general use.

## Sources

The English and French 2023-revision fillable PDFs are linked from the official CRA pages:

- [T2SCH125 English](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch125.html) and [French](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch125.html)
- [T2SCH141 English](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch141.html) and [French](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch141.html)

Each manifest pins its PDF SHA-256 and landing-page URL. The title is sourced from the localized form-page heading. The landing pages do not expose usable purpose text for these two schedules, so the localized purpose comes from the bilingual [RC4088 GIFI guide](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/rc4088/general-index-financial-information-gifi.html) / [French guide](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/publications/rc4088/general-renseignements-financiers-igrf.html). Exact source text, URL, SHA-256, extraction method, and review status are stored in `form_localization_sources` and returned by `describe`.

## Extracted structure

| Form | Language | Pages | PDF fields | Widgets | XFA fields | Read/fill capability |
|---|---|---:|---:|---:|---:|---|
| T2SCH125 | English | 4 | 542 | 337 | 340 | `unsupported_xfa` |
| T2SCH125 | French | 4 | 542 | 337 | 340 | `unsupported_xfa` |
| T2SCH141 | English | 2 | 72 | 58 | 61 | `unsupported_xfa` |
| T2SCH141 | French | 2 | 72 | 58 | 61 | `unsupported_xfa` |

T2SCH125 line 0001 is a text candidate and line 0003 is a decimal candidate mapped through an AcroForm-only path. Both fields roundtrip bilingually with readback. The form still has hundreds of unresolved controls, so this selected path does not change the artifact capability state.

T2SCH141 exposes candidate fields including Boolean lines 300–304 and 310–313. Lines 301–304 and 310 have two XFA states that align with their native widget states in both languages; French lines 312–313 have the same pattern. Lines 300 and 311–313 where present have three XFA states (`1`, `0`, `2`) with default `0`; their native widgets expose `/1` and `/Off`, so runtime maps true/false from the on export and declared default while leaving `2` unreadable as a Boolean. Every candidate Boolean line roundtrips true/false in both languages. PDF.js checks now cover lines 300 (both states), 301 (both states), and 302 (checked) in both languages. Other candidate fields are likewise not promoted to whole-form support.

The corporation name, business number, and tax year-end header are normalized from their exact XFA labels and PDF widget paths in both languages. The fiscal period uses the eight-digit `YYYYMMDD` mask and the runtime date type; the business number is an identifier string that preserves leading zeroes. The package regression fills and reads back all 39 semantic candidates per language, including every classified checkbox/radio, the ten decimal fields, the two “Other” descriptions, and all three headers. Coverage has 54 normalized widgets and zero unclassified widgets. Independent PDF.js checks confirm visible header text and selected checkbox/radio states in both languages, and the new full-slice batch checks every candidate's appearance. Whole-form `unsupported_xfa` status remains unchanged.

The 15 yes/no questions are now normalized as group-level Boolean fields rather than separate yes and no controls. Their unique group dataset paths, localized option captions, native radio choices, and widget geometry are retained. All questions roundtrip true/false in both languages; blank remains distinct. PDF.js verifies the selected line 095 radio option in English and French.

After both languages are ingested, the T2 return's T2SCH125 and T2SCH141 references resolve to the bilingual form titles. Their dependency logic remains `written_only`; catalog presence does not establish applicability.

## Acceptance checks

- All four PDFs match their manifest hashes and produce the stated structure counts.
- Localized title and purpose source rows are available in `describe`, and source artifact hash mismatches fail before catalog writes.
- T2SCH125 line 0001 and 0003 roundtrip in both languages with field IDs, value types, descriptions, and widget rectangles.
- T2SCH141 all candidate Boolean controls and all 15 yes/no groups roundtrip; `/1`, `/2`, and `/3` checkbox exports and line 095 Yes/No radio selections render bilingually. The extra raw XFA value `2` remains unmapped, and each artifact stays `unsupported_xfa`.
- T2 return references resolve in English and French, and SQLite reports no foreign-key violations.

Run `uv run --extra test pytest -q tests/test_t2_discovered_schedules.py`.
