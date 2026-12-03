# Individual T1 notice of assessment layout profile

The notice of assessment or reassessment (NOA/NOR) is a CRA-issued output, not
an empty form that a taxpayer fills. CRA's public guidance describes its
sections and links to a partial locator illustration; it does not provide a
blank NOA PDF with stable, page-level geometry. This profile therefore records
bilingual field semantics, value types, optional sections, normalized outcome
options, and qualitative location hints. It deliberately contains no fabricated
PDF bounding boxes and does not claim fill or OCR coverage.

The machine-readable source is
[`data/sources/noa/individual-noa-layout-v1.json`](../data/sources/noa/individual-noa-layout-v1.json).
Its English and French evidence comes from CRA's [NOA/NOR guide](https://www.canada.ca/en/services/taxes/income-tax/personal-income-tax/after-you-file/noa-nor.html)
and [Avis de cotisation guide](https://www.canada.ca/fr/services/impots/impot-sur-le-revenu/impot-sur-le-revenu-des-particuliers/apres-declaration-revenus/adc-adnc.html),
last updated July 9, 2025. The page links to the [English locator illustration](https://www.canada.ca/content/dam/cra-arc/serv-info/eservices/noa-letter-info-en.jpg)
and [French locator illustration](https://www.canada.ca/content/dam/cra-arc/serv-info/eservices/noa-letter-info-fr.jpg),
which show the notice-details block and the eight-character NETFILE code on
the right side.
The code is classified as an authentication secret; profile data contains no
sample code or taxpayer data.

Each source-evidence digest in SQLite covers the normalized, extracted evidence
statements stored in the profile; it is not a hash of the remote HTML response.
The full profile file itself is content-hashed at ingestion.

The profile normalizes nine sections and 24 fields: recipient and processing
information; notice details; NETFILE code; account outcome; assessment line
amounts and change explanation; and optional RRSP, HBP, LLP, and FHSA
statements. Account outcome values are `refund`, `amount_due`, and `nil` with
English and French labels. Repeating assessment rows are objects with a T1 line
identifier and a CAD amount. The CRA guide's labels are identified as guide
concepts where the guide does not establish that wording as an exact printed
PDF label.

Load the profile into a SQLite database and query its normalized contract with:

```sh
uv run python -m cra_forms ingest-layout-profile \
  --profile data/sources/noa/individual-noa-layout-v1.json \
  --database build/t1-priority-inputs.sqlite
uv run python -m cra_forms describe-layout-profile \
  --profile-id T1-NOA-INDIVIDUAL \
  --database build/t1-priority-inputs.sqlite
```

The priority-catalog builder performs the ingestion automatically. In the
database, `document_layout_profiles` records non-fillable output status;
`document_layout_sections` and `document_layout_fields` hold the normalized
structure; separate localization, option, and repeating-item tables preserve
the English/French wording and types. The focused regression checks the public
CLI, reload idempotency, bilingual parity, stable enum values, repeated-row
shape, no invented bounding boxes, and SQLite integrity.

Reading an actual NOA still requires the taxpayer's own CRA-issued document.
The profile does not infer values from the guide illustration, cover all
possible notices, or perform assessment validation. Exact full-document
geometry and OCR remain pending an authorized representative sample PDF whose
sensitive data has been removed.
