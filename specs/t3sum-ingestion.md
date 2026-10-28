# T3SUM 2025 bilingual generic intake

The 2025 CRA fillable editions of T3SUM, Summary of Trust Income Allocations
and Designations, are pinned in English and French under
`data/sources/t1-inputs/t3sum/`. CRA describes this summary as required when a
trust allocates income to a resident beneficiary or makes a capital
distribution that adjusts the beneficiary's adjusted cost base. Its other
box totals aggregate amounts from the related T3 slips.

The generic intake path stores 29 field candidates and 20 written-rule
candidates for each edition. An unfiltered public-CLI read returns all 29
candidate IDs in both languages: 20 controls are blank and nine are explicitly
unsupported, so the result stays partial. The CLI regression also reads box 10,
fills the number of accompanying slips, and reads it back in both languages.
The candidate has a localized description, a unique native XFA binding, and a
widget bounding box. Numeric count labels now produce integer candidates; the
runtime accepts integer strings and rejects fractional input before creating
an output PDF. An independent opt-in PDF.js check confirms the filled integer
is visible in box 10's expected widget in both editions (2/2).

The source identity is `T3SUM`, supplied by the CRA landing page and URL. The
PDF itself titles the document “T3 Summary” and its repeated extracted form
identifier is `T3`. Both facts remain visible; the PDF-derived identifier is
not rewritten to T3SUM. All field and rule candidates remain
`review_required`. The tests do not aggregate T3 slips, calculate trust tax, or
approve semantic mappings.

| Language | Landing page | Fillable PDF | PDF SHA-256 |
|---|---|---|---|
| English | https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t3sum.html | https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t3sum/t3sum-fill-25e.pdf | `600e0a93ca4306401fdbd560f10485ebf2ed9784de46850e134ad120d578cea7` |
| French | https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t3sum.html | https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t3sum/t3sum-fill-25f.pdf | `0e4e0bd1b653031b3aeefb6dead0b5b3d4cb116a0828815c4dcd596ec972ce07` |

Run the focused regression with:

```sh
uv run --active pytest -q tests/test_t3sum_intake.py
```

The fixture snapshots and hashes are in `data/sources/t1-inputs/t3sum/source.json`.
