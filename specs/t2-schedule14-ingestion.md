# T2 Schedule 14 bilingual read/fill slice

Schedule 14, “Miscellaneous Payments to Residents” / “Paiements divers versés à des résidents,” reports payments by a corporation to Canadian residents for royalties, research and development fees, management fees, technical assistance fees, and similar payments. The bilingual CRA landing pages provide the purpose and link to the accessible fillable PDF:

- [English form page](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch14.html) — [fillable PDF](https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2sch14/t2sch14-fill-99e.pdf)
- [French form page](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch14.html) — [fillable PDF](https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2sch14/t2sch14-fill-99f.pdf)

The pinned edition has three header inputs (corporation name, Business Number, and taxation year end) and 15 recipient rows. Each row has printed boxes 100 and 200 for recipient name and address, followed by boxes 300–700 for royalties, research and development fees, management fees, technical assistance fees, and similar payments. The manifests preserve all 108 semantic fields in both languages with exact XFA paths, native PDF bindings, widget geometry, localized descriptions, and occurrence indices. Amount fields whose XFA datasets explicitly declare no binding use their exact AcroForm fields. Clear Data and Help controls are excluded.

`tests/test_t2_schedule14.py` starts from the pinned PDFs and runs ingest,
describe, blank read, fill, and readback through the public CLI for both
languages. It checks scoped read/fill support and all 108 field geometries,
then fills every writable value and verifies complete readback. CLI subprocesses
run with common LLM credential variables removed. Values are synthetic. The
test independently renders source and filled PDFs and checks pixel changes
inside every writable mapped widget. Values are synthetic. The scope covers
field transport only; it does not decide whether filing is applicable or
compute or validate tax amounts.

The artifact contract includes `fill_values_schema`, which enumerates the
108 writable field IDs and their accepted JSON value types. The E2E validates
its complete value payload and confirms that unknown IDs and numeric JSON
values for decimal-string fields are rejected.

The adapter is specific to this reviewed edition and its stable 15-by-7 table. It does not infer meanings from arbitrary nearby text; page-text proximity in the mapping proposal remains review evidence.
