# T2 Schedule 351 bilingual input pipeline

Schedule 351 is the Nova Scotia capital investment tax credit certificate
schedule. The 2021 fillable edition has the same one-page, 19-row certificate
layout as Schedule 348, but different header paths and localized descriptions.
The English and French source PDFs and manifest provenance are under
`data/sources/t2-indexed/T2SCH351/`.

The mapped scope is 42 fields in each language: three corporation header
fields (business number, corporation name, and tax year-end), 19 certificate
numbers on line 100, 19 credit amounts on line 200, and the supplied line 300
total. The year-end binds through a verified nested PDF widget alias. The Clear
Data button is the only excluded widget; all other XFA/PDF/widget records are
accounted for. Purpose text is stored bilingually with source-PDF hash
provenance.

The English and French PDFs provide three localized, source-page-linked
written-only rules: when to use the schedule, which documents to file with the
T2 return, and the line-300 transfer to Schedule 5 line 568. The transfer
links to the mapped line-300 field and a printed `writes_to` reference. Each
quoted rule is verified against the hash-pinned source page before catalog
commit. The runtime does not execute these rules or transfer the amount
automatically.

`tests/test_t2_additional_certificate_schedules.py` tests both this form and
Schedule 348. It ingests each artifact into SQLite, verifies localized fields
and bounding boxes, reads all fields blank, fills all 42 with synthetic values,
and checks exact readback, SQLite integrity, the normalized written-rule rows,
the transfer target, and idempotent replay. PDF.js independently confirms
all 42 values render in both Schedule 351 language editions:

```sh
uv run pytest -q tests/test_t2_additional_certificate_schedules.py
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_t2_additional_certificate_schedule_all_mapped_candidates_render_bilingually
```
