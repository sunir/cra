# Try the library with pinned CRA PDFs

These commands use the official local T1 and T2 PDFs in `data/sources/`, with
no network access or LLM. Run them from the repository root. Outputs are
written under `build/manual-test/`.

For a one-command bilingual smoke test that creates fresh catalogs and checks
generic T1, T2201, T2202, T3, T4, T4A, T4E, T4FHSA, T4RIF, T4RSP, T5, and T5008 supporting forms, T1 Schedule 3, the catalog-backed
T2 return, and manifest-free
T2 Schedules 6, 9, 11, 13, 14, 15, 16, 17, 19, 22, 29, 44, 49, 101, 301,
302, 303, 306, 340, 341, 346, 347, 348, 349, 350, 351, 352, 353, 360,
366, 367, 380, 383, 384, 385, 430, 432, 444, 502, 524, and 525, plus T5007
intake/fill/readback.
It also checks the reviewed Schedule 49 line 495 field and ten reviewed T5007
Slip 1 fields, with descriptions, bounding boxes, and SQLite integrity verified.
Run:

```sh
tools/smoke-test-sample-forms.sh
```

The script creates a fresh SQLite catalog and filled PDF for each language/form
case under the printed `build/manual-test/sample-forms.*` directory, so you can
open the generated PDFs or inspect the databases directly. It uses generic,
review-required intake for the T1 samples and reviewed catalog contracts for
T2 and T5007. Expected readbacks include T1 `Codex`,
`Pipeline`, `BC` / `1`, `1234.56`, and certification date `2025-04-21`;
T2201 synthetic identity `Alex Example`, city `Ottawa`; T4 synthetic employer
identity, Box 54, Box 14 income `42000.50`, and Box 22 tax `8200.00`; T2202
student, institution, program, student number, session months, and tuition, read
back through both certificate copies, including filer-account segments, SIN,
and first-session dates;
T4A synthetic payer identity, Box 016 pension income `42000.50`, and Box 022
tax `8200.00`; T4E payer identity, Box 14 benefits `1234.56`, and Box 22
withholding `80.00`; T4FHSA issuer identity, Box 18 contributions `8000.00`, Box 20
qualifying withdrawals `0.00`, and Box 30 tax `123.45`; T4RSP payer identity,
Box 22 withdrawal `1234.56`, and Box 30 tax `80.00`; T4RIF payer identity,
Box 16 taxable amount `1234.56`, and Box 28 tax `180.00`; T5 Box 13 interest
`1234.56`, synthetic recipient ID `123456789`, and payer identity;
T5008 Box 16 quantity, Box 18 synthetic ISIN/CUSIP, Box 20 cost, and Box 21
proceeds values, which read back through all three printed copies;
T3 eligible dividend amounts `1234.56` / `1000.00` and trust identity;
Schedule 3 independent options 2 and 9, shared-choice option 3, year `2024`, decimal `1234.56`, and maturity date
`2025-04-21`; plus
T2 `123 Example Street` / `Rue Exemple 123`; generic T2 Schedule 101 corporation
identity, GIFI field code `1000`, and amount `1234.56`; generic T2 Schedule 49
`Example Associated Corporation`, `Second Associated Corporation`, and amount
`1234.56`; generic Schedule 525 corporation name, business number, and line
190 amount; Schedule 340 page-2/page-3 calculation rows and amounts; Schedule
341 identity, line 400 and line 428 amounts; Schedule 346 corporation
identity and rows 1/3 plus Part 2 totals; Schedule 347 certificate numbers and
amounts in rows 2, 9, and 26; plus
Schedule 348 corporation identity, first/last certificate rows, and total; plus
Schedule 349 certificate rows 1/5, dated prior-year credit carrybacks, and
current-year carryforward total; plus
Schedule 350 venture-capital certificate rows, carryback periods, and
carryforward total; plus
Schedule 360 R&D credit, page-2 and page-3 table values, and recapture total;
plus
Schedule 351 corporation identity, first/last certificate rows, and total; plus
Schedule 352 corporation identity and financial-institution capital tax lines
110, 120, 1A, 130, 2A, and 150; plus
Schedule 353 related-corporation rows 1 and 12 and the line 410 total; plus
Schedule 13 reserve rows 1 and 6, opening/closing balances, totals, and
doubtful-debt reserve values; plus
Schedule 15 deferred-income-plan rows 1 and 11, registration/trust details,
and reconciliation amounts A–C; plus
Schedule 17 credit-union allocation rows and three-page taxable-income and
preferred-rate inputs; plus
Schedule 502 corporation identity and three-page Ontario manufacturing and
processing credit inputs from Parts 1, 2, 3, and 5; plus
Schedule 6 share-disposition row values, acquisition date, and page-4 summary
amounts; plus
Schedule 16 corporation name, business number, and line 101;
generic T2 Schedule 301 corporation name, business number, and line 103 amount;
reviewed Schedule 49 line 495 `234.56`; Schedule 432 certificate rows and
total `1234.56` (with a separate zero row); and T5007
Boxes 10–13, recipient identity/address, payer name/address, and tax year, in
both languages. It prints the run directory when all sample roundtrips pass.

The lower-level commands below are useful when you want to inspect or change
individual steps.

## Optional real bilingual OCR integration

With Tesseract and its `eng` and `fra` language data installed, run the real
OCR integration against a rasterized first page from the pinned Ontario T1
PDFs:

```sh
CRA_REAL_PDF_OCR=1 uv run --active pytest -q \
  tests/test_generic_intake.py::test_real_cra_t1_raster_page_ocr_persists_text_and_geometry
```

The two language cases check recognized form text, stored OCR spans and
bounding boxes, the intake JSON Schema, and SQLite integrity. The test creates
an image-only PDF from CRA form content; it does not test handwriting or every
scanned-form layout.

## Manifest-free bilingual T2 Schedule 444 roundtrip

The regression starts from the official bilingual CRA form index, selects the
current T2SCH444 fillable PDFs automatically, and exercises intake, field
description, blank read, corporation-name/business-number fill, and readback
using local hash-pinned CRA page and PDF fixtures. No semantic manifest or LLM
credentials are needed:

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule444_form_id_fill_readback
```

It verifies the bilingual candidate descriptions, field types, widget boxes,
exact values, CLI result schemas, and SQLite integrity. The CRA page snapshot
has no purpose text, so the pipeline extracts the claim-and-file bullet from
the first PDF page as a localized, review-required purpose candidate pinned to
the PDF hash. Where a pinned supporting CRA page is available, a separate
purpose-source map can add review-required purpose evidence to the same
document without attributing it to the form landing page; T4FHSA is the current
example. Candidate mappings and purpose remain review-required; this does not
implement executable tax rules. Requests and source fixtures are under
`specs/examples/t2sch444-generic-fill.*` and
`data/sources/t2-indexed/T2SCH444/`.

The generic XFA type candidate recognizes a business number only when both its
localized accessible label and exact native format pattern agree. The result
retains the inference method, and the candidate remains review-required.

The edition manifests also carry exact bilingual XFA mappings for corporation
name and business number. These appear in the normalized catalog with localized
labels and widget geometry, but remain mapping candidates; the other schedule
fields keep the overall form review-required. Verify this metadata path with:

```sh
uv run --active pytest -q tests/test_t2sch444_identity_mappings.py
```

## Manifest-free bilingual T2 Schedule 502 roundtrip

Schedule 502 exercises a three-page Ontario manufacturing and processing
credit form through hash-pinned CRA-index intake. The generic CLI regression
checks all 72 localized field candidates and the unfiltered read's exact
coverage: 52 readable fields and 20 explicitly unsupported controls. It
roundtrips all 52 uniquely bound inputs, including corporation identity, the
tax year-end, and decimal inputs from pages 1, 2, and 3, checking
unique widget paths, page geometry, exact readback, and SQLite integrity in
both languages. Values are synthetic inputs; the printed credit calculation
is not run. Date requests use ISO `YYYY-MM-DD`; the runtime converts compact
XFA masks such as `text{99999999}` to the stored `YYYYMMDD` value and returns
dates to callers as ISO text. The source format picture is included in each
candidate description.

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule502_three_page_credit_roundtrip
```

Requests are in `specs/examples/t2sch502-generic-fill.{en,fr}.json`.

T2SCH301 exercises automatic bilingual CRA-index selection on a second real
XFA schedule. The public CLI test runs generic intake, description, blank
read, fill, and exact readback for corporation name, business number, and the
line 103 decimal input, without a semantic form manifest or LLM:

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule301_identity_and_amount_fill_readback
```

The regression also checks the bilingual landing-page purpose and preserves
the written instruction to transfer amount D to Schedule 5 line 520 as
review-required, text-only rule evidence with source geometry. It does not
execute the instruction. It imports the reviewed ten-field semantic manifest
into the same SQLite database and checks that the normalized catalog and
generic candidate view coexist without changing the generic read/fill path.

The pinned fill requests are in `specs/examples/t2sch301-generic-fill.*`.
An opt-in PDF.js test independently verifies visible appearance for all three
values in both language editions:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule301_identity_and_amount_render_bilingually
```

## Generic bilingual T2 Schedule 308 roundtrip

Schedule 308 is an extra sample outside the main operator workflow. This
regression selects its pinned English and French PDFs from the CRA index,
intakes the XFA fields without a reviewed semantic manifest, checks the
localized corporation-name candidate and bounding box, fills and reads it
back, then re-ingests each filled PDF into a fresh SQLite database and reads
the value using the new PDF hash. The candidate remains review-required, and
this test does not claim tax-rule validation:

```sh
uv run --active pytest -q tests/test_generic_runtime.py \
  -k t2_schedule308_unseen_form_roundtrip
```

## Manifest-free bilingual T2 Schedule 525 roundtrip

The sample smoke test uses the pinned CRA PDFs and hash-pinned generic requests
in `specs/examples/t2sch525-generic-fill.{en,fr}.json`. It intakes each PDF,
fills the corporation name, business number, and line 190 amount, then checks
localized descriptions, bounding boxes, exact readback, and SQLite integrity.
These are review-required candidates. The CRA page's description AJAX include
is unavailable, so the pipeline uses the explicitly labeled bilingual usage
bullet on PDF page one as a sourced purpose candidate, linked to the selected
PDF hash. Offline landing-evidence refresh reproduces the same purpose from
the stored page text. The form-ID discovery path and roundtrip are covered by:

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule525_form_id_intake_fill_readback
```

Catalog ingestion is checked separately against both pinned PDFs. The test
confirms that localized purpose text and PDF URL/hash/extraction provenance
appear in `describe_form`, and that the resulting SQLite catalog passes
integrity and foreign-key checks:

```sh
uv run --active pytest -q tests/test_pdf_purpose_extraction.py
```

The current pinned bilingual T2 index contains 109 form families (218 PDFs).
This regression verifies each PDF against its pinned SHA-256 and confirms that
the landing page or deterministic PDF fallback supplies a purpose candidate
for every language edition. It includes Schedule 75, whose English dynamic XFA
PDF exposes its purpose only in template XML; the end-to-end test verifies
that this purpose survives manifest-free form-ID discovery into normalized
SQLite landing evidence:

```sh
uv run --active pytest -q \
  tests/test_pdf_purpose_extraction.py::test_all_pinned_t2_indexed_pdfs_have_hash_verified_purpose_coverage \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule75_recovers_purpose_from_xfa_template
```

This is purpose metadata coverage, not full field or tax-rule coverage for all
109 forms. The extracted instructions remain sourced, review-required text.

For an independent PDF.js appearance check of the corporation identity and
line 190 values in both PDFs, use:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule525_candidates_render_bilingually
```

## Inspect a local CRA PDF

To try your own PDF, run the helper with just the file path. If you know the
CRA form ID or language, add either or both as optional metadata:

```sh
tools/inspect-local-pdf.sh /path/to/form.pdf
tools/inspect-local-pdf.sh /path/to/form.pdf T4 en
```

You can also pass only a language as the second argument, such as
`tools/inspect-local-pdf.sh /path/to/form.pdf fr`. The helper creates a fresh SQLite database under
`build/manual-test/local-pdf.*`, extracts interactive fields and review-only
static-layout candidates, then writes `description.json` with candidate IDs,
localized labels, tentative value types, and widget bounding boxes. These are
structural candidates, not approved tax-field mappings. For interactive forms,
the report also includes an AcroForm structure fingerprint used to resolve a
completed PDF only when that structure uniquely matches an intake record. If
static-vector discovery finds cells, its structure fingerprint is also saved;
that can resolve filled overlays when exactly one intake record matches.
Select a candidate from that report, then use `read-intake` to inspect its
current value and `fill-intake` with a hash-pinned request to test a synthetic
value; the sections below show the same commands on pinned CRA examples.

## Roundtrip a PDF

After identifying candidate IDs with `inspect-local-pdf.sh`, place synthetic
values in a JSON object keyed by those IDs:

```json
{"values":{"xfa:00001":"Alex","xfa:00007":"BC","xfa:00044":"1234.56"}}
```

Then run the end-to-end helper:

```sh
tools/roundtrip-local-pdf.sh /path/to/form.pdf values.json T1 en
# Or supply a direct PDF link from an official CRA domain:
tools/roundtrip-local-pdf.sh \
  https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2/t2-fill-26e.pdf \
  values.json T2 en
# Or start from an official CRA form landing page; it selects a linked PDF:
tools/roundtrip-local-pdf.sh \
  https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html \
  values.json
# T1 5000-R landing page:
tools/roundtrip-local-pdf.sh \
  https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/5000-r.html \
  values.json
# French T1 5000-R landing page:
tools/roundtrip-local-pdf.sh \
  https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/5000-r.html \
  values.json
```

The helper computes the PDF hash, creates a fresh SQLite intake, captures the
candidate description, fills the requested values, reads the generated PDF
back independently, and verifies both readbacks match the request. It prints
a machine-readable artifact report; the database, request, filled PDF, and
JSON reports remain under `build/manual-test/roundtrip.*` (or the directory
set by `CRA_FORMS_MANUAL_TEST_DIR`). Candidate IDs must be known in advance
from inspection. A URL must be HTTPS on `canada.ca` or `cra-arc.gc.ca`. Direct
PDF URLs are cached by content hash. For a landing page, the helper runs
`intake-cra-page`, selects an official linked fillable PDF, and uses the
selected PDF's hash for fill/readback. If a page has multiple editions or
PDFs and automatic selection is not the desired one, pass the exact PDF URL.
Set
`CRA_FORMS_ARTIFACT_DIR` to reuse an artifact cache. Unsupported candidate
types, ambiguous bindings, and unreadable fields fail explicitly. The run does
not promote candidates or validate tax rules. A pinned T1 example is
`specs/examples/t1-5000-r-local-roundtrip.en.json`.

`fill-intake` selects the writer from each candidate ID, so the same helper
exercises XFA fields, native AcroForm widgets, and static-cell overlays. The
regression suite covers each adapter without requiring a form manifest.

The same helper also exercises the static-cell adapter on a standard-print
PDF. For the pinned English 2025 T1 print return, the tax-professional-name
cell is currently `p7:cell:429.0:496.5:579.0:507.78`; use
`inspect-local-pdf.sh` to discover the current candidate ID for other PDFs or
extractor versions. The cell stays an unwritable semantic candidate even
though the explicit geometry-only overlay path can write and read the supplied
value.

To exercise the geometry-only path against real bilingual CRA PDFs, run the
standard-print T1 regression. It discovers 277 English / 273 French static
cells, selects a localized tax-professional-name cell, and checks blank read,
overlay fill, exact text readback, and changed rendered pixels in the selected
cell without a semantic crosswalk. It also checks French `Prénom` receives the
same text-type candidate as English `First name`:

```sh
uv run --active pytest -q tests/test_generic_runtime.py \
  -k real_t1_standard_print_static_candidate_cli_roundtrip
```

For independent PDF.js text-layer and rendered-pixel placement checks of a
generic overlay on the 2025 English and French 5000-R standard-print PDFs, run:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_5000r_static_cell_is_visible_in_pdfjs
```

The helper's intake → fill → readback path is covered by real-PDF regressions
for fillable English/French T5007 and both standard-print T1 editions' line
10100:

```sh
uv run --active pytest -q tests/test_local_pdf_helper.py
```

To test a candidate on your PDF, copy the output directory printed by the
helper into `RUN_DIR`, then select the PDF and candidate ID shown in the
description report:

```sh
PDF=/path/to/form.pdf
RUN_DIR=build/manual-test/local-pdf.REPLACE_WITH_PRINTED_SUFFIX
TEMPLATE_SHA256="$(sha256sum "$PDF" | cut -d ' ' -f 1)"
CANDIDATE_ID='xfa:00004'  # Or a static cell ID such as p2:cell:489.0:114.0:570.0:126.0

cat > "$RUN_DIR/fill-request.json" <<EOF
{
  "schema_version": "1",
  "template_sha256": "$TEMPLATE_SHA256",
  "values": {"$CANDIDATE_ID": "123.45"}
}
EOF

uv run --active python -m cra_forms fill-intake \
  --pdf "$PDF" --database "$RUN_DIR/intake.sqlite" \
  --request "$RUN_DIR/fill-request.json" --output "$RUN_DIR/filled.pdf"
uv run --active python -m cra_forms read-intake \
  --pdf "$RUN_DIR/filled.pdf" --database "$RUN_DIR/intake.sqlite" \
  --template-sha256 "$TEMPLATE_SHA256" --field "$CANDIDATE_ID"
```

Replace the example ID and test value with a candidate and a synthetic value
appropriate to it. The fill command verifies PDF readback; the final command
returns the stored description and bounding-box evidence alongside the value.
`read-intake` can resolve an unchanged PDF by its exact hash, or a completed
XFA, AcroForm, or discovered static-cell PDF when its structure matches exactly
one intake record. Unknown and ambiguous matches fail explicitly. Static
matching requires the inspection helper's vector-layout discovery.

For a scanned or flattened copy of a known static form, supply the blank
template hash and request OCR for the selected candidate:

```sh
uv run --active python -m cra_forms read-intake \
  --pdf /path/to/completed-scan.pdf \
  --database "$RUN_DIR/intake.sqlite" \
  --template-sha256 "$TEMPLATE_SHA256" \
  --field 'p1:cell:100:85:200:110' --ocr --ocr-language eng+fra
```

OCR output remains a review-required candidate. When Tesseract or its language
data is unavailable, the result marks the field `unreadable` and reports an
issue. Fully rasterized input cannot be matched by vector-layout fingerprint,
so pass the known template hash explicitly.

## Resolve an ambiguous PDF choice from the CRA index

When a CRA landing page links multiple different fillable PDFs for the same
edition year, the index harvester leaves the row ambiguous. After reviewing the
official page and selecting its exact PDF link, pass an explicit per-language
selection. The URL must be an official CRA URL and must appear on that landing
page; the selected URL, PDF hash, and `explicit_source_selection` method are
saved with the index discovery row:

```sh
uv run --active python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --form-id L400 --include-static-layout \
  --select-pdf 'L400:en=https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/l400/l400-fill-04-23e.pdf' \
  --select-pdf 'L400:fr=https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/l400/l400-fill-04-23f.pdf'
```

This override supplies a reviewed edition choice; field meanings and tax rules
remain separate review work. The L400 bilingual selection and final 2,534-entry
census are recorded in `specs/evidence/cra-index-ambiguous-refresh-2026-10.md`
and `specs/evidence/cra-index-static-upgrade-v9-final-census.md`.

## Manifest-free bilingual L400 roundtrip

The selected archived L400 2023 PDFs and captured CRA landing pages are
hash-pinned under `data/sources/l400/2023/`. The offline regression starts at
`harvest-cra-index`, applies the reviewed official PDF selections, ingests both
language pages and PDFs, then runs describe, blank-read, fill, and readback
without semantic manifests or LLM credentials:

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_l400_generic_intake_fill_readback
```

The test fills the review-required legal-name candidate (`xfa:00004`) in each
language, verifies localized landing-page purpose and candidate description,
checks exact readback and SQLite integrity, and validates the CLI result
schemas. Example
requests are in `specs/examples/l400-generic-fill.{en,fr}.json`. This is a
generic field-candidate roundtrip; it does not claim a reviewed semantic
mapping or tax-rule validation.

## Intake directly from a CRA page

`intake-cra-page` fetches an official landing page, discovers its PDF links,
downloads the explicitly selected edition, and writes review-required fields
and source evidence to SQLite. Many CRA pages list several editions, so pass
the exact PDF URL when the page has more than one candidate:

```sh
uv run python -m cra_forms intake-cra-page \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch97.html \
  --form-id T2SCH97 --language en \
  --title 'T2SCH97 Additional Information on Non-Resident Corporations in Canada' \
  --source-url https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2sch97/t2sch97-fill-21e.pdf \
  --database build/manual-test/live-t2sch97.sqlite \
  --artifact-dir build/manual-test/live-t2sch97 \
  --include-static-layout
```

The verified run stored the PDF with SHA-256
`f848fa1e56fe2dec94ffd1badfd9c143f0ac1664ff95361a213c1cbb267911a9`, matching
the pinned local Schedule 97 source. It returned the page's title and purpose,
eight candidate PDF URLs, 141 text spans, 19 widgets, and 23 XFA fields. The
result remains `review_required`; intake records evidence and does not infer
semantic meanings or tax rules.

The pinned bilingual T1/T2 regression runs this same page-discovery path,
selects the current fillable PDF automatically, stores provenance and rule
evidence, fills a field, reads it back, and replays offline. To also check that
the field is visible in Mozilla PDF.js, install the renderer dependencies and
run:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_harvest_index.py::test_pinned_bilingual_t1_t2_landing_page_intake_fills_and_reads_real_pdf
```

The optional renderer check inspects the exact output PDF produced by the
landing-page pipeline in each language. See `tools/pdfjs-xfa-renderer/README.md`
for Node.js and Playwright setup.

The French T2 case deliberately omits both `--form-id` and `--language` to
exercise generic-page intake: the CLI infers French from the localized CRA URL
and assigns a stable `CRA-PAGE-<url-hash>` identity. The test verifies that
identity persists through SQLite description, fill/readback, and offline
replay. A separate review-required form-ID candidate is derived from form-like
official URL slugs (for example `5000-r` → `5000-R`) and stored with its method,
landing-page URL, and source hash. It does not replace the URL-derived intake
key or claim that the slug has been semantically reviewed.

The same online path was exercised against both official T1 Schedule 3 pages:

```sh
uv run python -m cra_forms intake-cra-page \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/5000-s3.html \
  --form-id 5000-S3 --language en \
  --database build/manual-test/live-t1-s3.sqlite \
  --artifact-dir build/manual-test/live-t1-s3-artifacts
uv run python -m cra_forms intake-cra-page \
  --url https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/5000-s3.html \
  --form-id 5000-S3 --language fr \
  --database build/manual-test/live-t1-s3.sqlite \
  --artifact-dir build/manual-test/live-t1-s3-artifacts
```

The pages each list three PDF candidates; the pipeline selects the fillable
2025 English/French editions. It retains the localized page purpose, source
URLs and page/PDF hashes, then records 120 XFA fields and 122 widgets per PDF
with review-required status. Both downloaded PDF hashes match the local
fixtures. Offline replay of the captured evidence uses the same command with
`--offline`; this verified both languages without network access. The
database and JSON replay results are in `build/manual-test/live-t1-s3*`.

The newly acquired form can also be read and filled through the generic
runtime before any semantic manifest is applied. This bilingual regression
fills the localized `Year acquired` text field, line 10699 decimal field, and
ISO-formatted maturity date, then checks readback and PDF geometry. It
exercises XFA dataset, uniquely bound native PDF field, and verified ISO date
format paths. It also confirms malformed dates and attempts to write the
read-only percentage field fail before creating output:

```sh
uv run pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t1_schedule3_intake_fill_readback
```

The field remains review-required; this is a candidate-level fill/readback
check, not full Schedule 3 support or tax validation.

To run the reviewed multi-checkbox path on the pinned English and French T1
Schedule 3 PDFs, run the real-PDF regression:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_real_t1_schedule3_repeated_checkbox_group_review_ingest_fill_readback
```

It performs bilingual generic intake, pairs the nine checkbox options on line
17906, approves their localized labels and native PDF exports, ingests the
reviewed manifests into fresh catalogs, selects options 2, 5, and 9, and checks
the ordered readback and all nine widget bounding boxes in both languages. This
uses synthetic values; it exercises checkbox mechanics and mapping provenance,
not tax-rule validation.

To exercise a single-choice group split across pages and XFA paths on T2
Schedule 97, run:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_real_t2_schedule97_single_checkbox_group_review_ingest_fill_readback
```

This test starts from the two PDFs, creates a fresh intake database, proposes
and reviews the 11 localized Box/Case options on line 300, ingests the reviewed
manifests into separate catalogs, and fills then reads back a selected option
in each language. It also confirms ingestion rejects a forged native export
value, checks every option's bounding box, and verifies SQLite integrity. The
values are synthetic and test PDF mechanics and mapping evidence, not tax logic.

The PDF's generic rule-intake regression also checks that a wrapped line-300
eligibility instruction is stored in full with its four source spans and
combined bounding box. A bilingual rule regression checks that the English
and French instructions retain their localized box references and geometry:
each printed box/case reference also points to exactly one Boolean checkbox
candidate through its accessible label, with the match still review-required.
The raw candidate separately returns `printed_identifier` (`300`) and
`printed_option_identifier_candidate` (`01`, `02`, etc.), so callers do not
need to parse an option number out of the description. The generic XFA read
result returns the same two identifiers; the bilingual rule test validates all
11 option candidates against the runtime result schema.

```sh
uv run pytest -q \
  tests/test_generic_intake.py::test_real_t2_schedule97_bilingual_box_selection_rules_are_retained \
  tests/test_generic_intake.py::test_real_t2_schedule97_rule_paragraph_keeps_wrapped_continuation
```

For T1 Schedule 3, a bilingual generic-intake regression checks its nine
numbered Boolean controls, retains the XFA state that the PDF widget cannot
represent as explicitly unmapped, and fills multiple independent checkboxes
through the public CLI and their unique native widgets. It verifies all nine
readbacks, native `/V`/`/AS` values, and SQLite integrity. That PDF's accessible
labels do not repeat parent line 17906 on each option, so the test validates
the identifiers present in the source rather than inferring a parent line for
every control. It also confirms generic intake attaches the two line 17905
radio options to distinct geometry and reads/fills each choice through the
verified native radio group despite the absent XFA dataset binding. It checks
blank, true, false, exact native `/V` and widget `/AS` readback, and rejects
conflicting option values before creating an output PDF. Supply the option
value as the string `"true"` or `"false"`:

```sh
uv run pytest -q \
  tests/test_generic_intake.py::test_real_t1_schedule3_option_numbers_are_separate_from_line_identifiers
```

The same bilingual regression also checks line 17900, where one scalar XFA
selection drives three native checkboxes. Generic fill selects option 3 and
checks all three native appearances. Option 2 remains rejected because its raw
state collides with an extra state declared by option 1; option 1 remains
review-only because its candidate is inferred as an enum.

The opt-in PDF.js regression also verifies that options 2, 5, and 9 filled by
this manifest-free generic path render as checked in both PDFs:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_t1_5000_s3_line17906_multiselect_renders_selected_options
```

The generic line 17900 option-3 fill also has an independent PDF.js check for
both languages. This exercises the same widget through generic intake and fill,
without relying on the reviewed semantic manifest:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t1_s3_line17900_option3_renders_selected_widget
```

The same independent renderer checks true and false for both line 17905 options
in both languages (8 cases total):

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t1_s3_line17905_radio_options_render
```

```sh
mkdir -p build/manual-test
```

## Generic T1 intake, fill, and readback

This route inspects a PDF without a prebuilt semantic form contract. Its fields
remain review-required candidates. It demonstrates that the library can
extract the form structure, descriptions, candidate types, and widget geometry,
then fill selected values and read them back.

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t1-national/5000-r-fill-25e.pdf \
  --database build/manual-test/t1-en.sqlite --form-id 5000-R --language en
uv run python -m cra_forms fill-intake \
  --pdf data/sources/t1-national/5000-r-fill-25e.pdf \
  --database build/manual-test/t1-en.sqlite \
  --request specs/examples/t1-5000-r-generic-fill.en.json \
  --output build/manual-test/t1-en-filled.pdf
uv run python -m cra_forms read-intake \
  --pdf build/manual-test/t1-en-filled.pdf \
  --database build/manual-test/t1-en.sqlite \
  --template-sha256 7ae0da92bce93773648c3ff52da87e2d37b4aab467503cf9d99ef0034239c591 \
  --field xfa:00001 --field xfa:00002 --field xfa:00007 --field xfa:00044
```

Expected English values are `Codex`, `Pipeline`, `BC`, and `1234.56`. The read
result includes each field's candidate description, value type, and PDF widget
bounding box. For French, use the hash-pinned request in
`specs/examples/t1-5000-r-generic-fill.fr.json`; do not reuse its hash and
candidate IDs for another edition.

When running this path against a local file with pinned CRA source metadata,
also pass `--source-url` with the official PDF link. This preserves that link
and any supplied landing-page URL/hash in the SQLite source ledger. The generic
intake still marks extracted field mappings for review.

The same commands for French are:

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t1-national/5000-r-fill-25f.pdf \
  --database build/manual-test/t1-fr.sqlite --form-id 5000-R --language fr
uv run python -m cra_forms fill-intake \
  --pdf data/sources/t1-national/5000-r-fill-25f.pdf \
  --database build/manual-test/t1-fr.sqlite \
  --request specs/examples/t1-5000-r-generic-fill.fr.json \
  --output build/manual-test/t1-fr-filled.pdf
uv run python -m cra_forms read-intake \
  --pdf build/manual-test/t1-fr-filled.pdf \
  --database build/manual-test/t1-fr.sqlite \
  --template-sha256 092d796526721bf29c30c8c0c9dd7f6a9c01d37f46878d6d59f5a2babf240992 \
  --field xfa:00001 --field xfa:00002 --field xfa:00007 --field xfa:00044
```

The French values are `Codex`, `Pipeline`, province choice `1`, and `1234.56`.

## Generic T776 extraction and full writable-field roundtrip

T776 can also be processed directly from its fillable PDF without importing a
semantic manifest. This regression intakes both CRA editions, reads all 497
XFA candidates, fills every uniquely bound blank field, and reads the values
back. Candidate fields stay review-required because a structural field ID is
not by itself a reviewed box number or tax meaning.

Run the bilingual structural roundtrip:

```sh
uv run --active pytest -q \
  tests/test_t1_supporting_intake.py::test_t776_all_supported_candidates_roundtrip_without_semantic_manifest
```

To also verify that each synthetic value is visible in the intended PDF widget,
install the PDF.js renderer dependencies and run:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_t1_supporting_intake.py::test_t776_all_supported_candidates_roundtrip_without_semantic_manifest
```

The appearance check passed for all 434 English and 446 French writable
candidates. It leaves 61 English and 49 French controls unsupported rather than
guessing how to operate them. The test uses generated sample values only; it
does not calculate or validate tax amounts.

Two parent Yes/No groups have multiple widgets by design. Their separate
regression verifies that the XFA choice order exactly matches the PDF radio
export values, then fills one Yes and one No group in both languages and checks
their appearance with PDF.js:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_t1_supporting_intake.py::test_t776_exclusive_radio_groups_roundtrip_bilingually
```

The parent groups remain separate from their child-option candidates so one
request does not write the same radio group through two different controls.

## Manifest-free T2201 supporting-form roundtrip

The bilingual 2023 T2201 Certificate is a common T1 supporting form. Its
hash-pinned CRA pages and fillable PDFs are under
`data/sources/t1-supporting/t2201/`. The generic regression starts from the
CRA form index, selects each language's PDF, stores the official purpose and
field evidence, and fills the synthetic Part A identity values without a
semantic manifest or LLM:

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2201_bilingual_identity_fill_readback
```

The exact expected PDF hashes and candidate IDs are in
`specs/examples/t2201-generic-fill.{en,fr}.json`. The test checks localized
descriptions, candidate types, widget boxes, blank state, exact fill/readback,
and SQLite integrity. These mappings remain review-required and cover only the
three identity fields shown; they do not map the medical questions or determine
eligibility. To check appearance in the independent renderer:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2201_identity_fields_render_bilingually
```

## Manifest-free T4 slip roundtrip

The current bilingual T4 PDFs and source pages are pinned in
`data/sources/t1-inputs/t4/`. The public-CLI regression starts from the CRA
forms index and exercises automatic PDF selection, localized purpose and field
description extraction, geometry, blank reads, and fill/readback for employer
identity and Slip 1 Boxes 54, 14, and 22:

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t4_bilingual_slip_box_fill_readback
```

Boxes 14 and 22 are decimal candidates. Box 54's accessible label identifies
the employer account, but the generic candidate remains conservative `text`
because this edition declares no native format mask; the separate bilingual
crosswalk test checks identifier inference from paired localized labels. All
fields remain review-required. The requests in
`specs/examples/t4-generic-fill.{en,fr}.json` use synthetic data. For visible
appearance checks in both PDFs:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t4_slip_boxes_render_bilingually
```

## Manifest-free T4A slip roundtrip

The current bilingual T4A PDFs and landing pages are pinned in
`data/sources/t1-inputs/t4a/`. The public-CLI regression starts from the CRA
forms index and checks localized purpose and field labels, widget geometry,
blank reads, and fill/readback for payer name, Box 016 pension income, and Box
022 income tax. The normalized database and read responses retain tax-return
line references (11500 and 43700) alongside slip-box references (016/022 in
English, 16/022 in French), preserving leading zeroes where printed. Every
generic mapping remains review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t4a_bilingual_slip_box_fill_readback
```

T4A's SIN is discovered and typed as an identifier, but its XFA dataset path
is shared ambiguously in this edition, so the runtime marks it unsupported
for reading and writing. It is excluded from the writable sample until a safe
binding is established. Independent PDF.js appearance checks:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t4a_slip_boxes_render_bilingually
```

## Manifest-free T4E slip roundtrip

The bilingual T4E landing snapshots and 2026 fillable PDFs are pinned in
`data/sources/t1-inputs/t4e/`. The CRA-index-driven generic path persists 59
raw XFA candidates per language, then reads blank values and fills/reads back
Box 14 benefits, Box 22 tax withheld, and payer identity. Printed box
references, localized descriptions, bounding boxes, and SQLite integrity are
checked while all candidate mappings remain review-required.

The direct-page intake route separately auto-selects the pinned PDF from each
official landing page, stores the generic candidate database, reads blank
fields, fills and reads back the same request, and replays offline. Its source
record keeps the forms index title distinct from the landing-page heading.
The page-intake CLI infers source language from an official `/en/` or `/fr/`
path; other URL layouts require an explicit language.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t4e_bilingual_slip_box_fill_readback
uv run --active pytest -q \
  tests/test_harvest_index.py::test_t4e_cra_page_auto_selects_pdf_and_replays_offline
```

Independent PDF.js appearance checks:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t4e_boxes_render_bilingually
```

## Manifest-free T5008 securities slip roundtrip

The bilingual current T5008 landing pages and 2026 fillable PDFs are pinned
in `data/sources/t1-inputs/t5008/`. The generic path checks 59 XFA candidates
per language and roundtrips writable Slip 1 fields for Box 16 quantity, Box 18
ISIN/CUSIP, Box 20 cost/book value, and Box 21 proceeds. It then reads and
checks those same values through the Slip 2 and Slip 3 printed copies, whose
controls are protected mirrors bound to the same XFA data. Printed references,
localized descriptions, geometry, exact values, and SQLite integrity are
verified. Mirrors remain separate candidates; the generic path does not
aggregate them or interpret the tax treatment of cost/proceeds.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t5008_bilingual_transaction_slip_fill_readback
```

Independent PDF.js appearance checks:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t5008_transaction_fields_render_bilingually
```

## Manifest-free T2202 tuition certificate roundtrip

The official bilingual 2025 landing pages and fillable PDFs are pinned in
`data/sources/t1-inputs/t2202/`. The generic CRA-index path discovers 85 XFA
candidates per language and roundtrips student year, institution, program,
student number, the three Box 15 filer-account segments, first-session
part-time and full-time months, and eligible tuition. It also fills the Box 17
SIN and Box 19/20 first-session start/end
dates, then reads them from both certificate copies. Dates use the PDF's
four-digit YYMM representation. The regression checks localized descriptions,
printed Boxes 13–17 and 19–23, widget geometry, blank read, exact
fill/readback, and SQLite integrity. Shared SIN paths are accepted only for
digit-only fixed-length text masks with a unique matching native field per XFA
entry. The regression also retains the full English/French Schedule 11 guidance
and tuition-transfer conditions, including destination line references
32400/36000 and 58600/59090, as source-linked, review-only PDF rule candidates.
All extracted mappings remain review-required; tax-credit calculations and
XML-return generation are outside this generic PDF path.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2202_bilingual_student_tuition_certificate_roundtrip
```

Independent PDF.js value and appearance check (this host needs the staged
Chromium libraries; it checks visible primary controls and exact values for the
protected certificate copy):

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2202_certificate_fields_render_bilingually
```

## Manifest-free T4FHSA slip roundtrip

The bilingual T4FHSA landing-page snapshots and fillable PDFs are pinned in
`data/sources/t1-inputs/t4fhsa/`. The index-driven generic test fills and reads
back the issuer name and Boxes 18, 20, and 30, checking localized descriptions,
typed printed references, widget geometry, and SQLite integrity. The landing
pages contain no purpose text; the separate official reporting-guide purpose
and its provenance remain available in the reviewed T4FHSA manifests and are
not attributed to the landing-page intake result. Generic mappings remain
review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t4fhsa_bilingual_contribution_withdrawal_fill_readback
```

Independent PDF.js appearance checks:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t4fhsa_boxes_render_bilingually
```

## New T1 input: manifest-free T5007 roundtrip

The pinned 2026 [T5007 Statement of Benefits](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t5007.html)
fixture now runs through generic intake without a form-specific semantic
manifest. Its English/French source pages and fillable PDFs are hash-pinned in
`data/sources/t5007/source.json`. The regression discovers Boxes 10 and 11
from each PDF's localized XFA labels, reads them blank, fills `1234.56` and
`0.00`, and reads both values back with bounding-box evidence. Candidates
remain review-required; the test does not promote tax semantics or transfer
2026 values to a different T1 tax-year edition.

```sh
uv run pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t5007_box10_box11_intake_fill_readback
```

The same pinned PDFs also have reviewed bilingual catalog mappings for ten
editable Slip 1 fields: Boxes 10–13, recipient name/address, payer name and
address, and tax year. Their localized labels, value types, exact native
widgets and XFA dataset paths are source-pinned in the manifests. Slip 2 and
Slip 3 are protected presentation copies of those same dataset values; the
semantic input mapping targets the editable Slip 1 fields. This does not infer
a transfer into a particular T1 edition.

```sh
uv run --active pytest -q tests/test_t5007_reviewed_fields.py
```

The bilingual test reads all ten fields blank, fills them (including a leading-
zero SIN and an explicit zero amount), then verifies exact readback, geometry,
response schema and SQLite integrity. Independent PDF.js checks confirm the
values render visibly in both languages.

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/extract/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_reviewed_t5007_fields_render_bilingually
```

The CRA-page stage also selects T5007's fillable PDF automatically when given
the landing page without `--source-url`, records the localized purpose and
field inventory, and replays the pinned page/PDF offline in both official
languages. The deterministic fixture regression is:

```sh
uv run pytest -q \
  tests/test_harvest_index.py::test_real_t5007_page_auto_selects_fillable_pdf_and_replays_offline
```

To exercise the same selection against the live CRA page, then replay the
saved evidence without network access:

```sh
uv run python -m cra_forms intake-cra-page \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t5007.html \
  --form-id T5007 --language en \
  --database build/manual-test/t5007-live-intake.sqlite \
  --artifact-dir build/manual-test/t5007-live-artifacts --include-static-layout
uv run python -m cra_forms intake-cra-page \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t5007.html \
  --form-id T5007 --language en \
  --database build/manual-test/t5007-live-intake.sqlite \
  --artifact-dir build/manual-test/t5007-live-artifacts --include-static-layout --offline
```

For the form-ID route, use the pinned bilingual CRA forms-by-number index as
the locator. This selects T5007's English and French pages automatically and
stores both intakes and review-only static geometry in one SQLite database:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/manual-test/t5007-index-harvest.sqlite \
  --artifact-dir build/manual-test/t5007-index-artifacts \
  --form-id T5007 --include-static-layout
```

The test `tests/test_harvest_index.py::test_cra_index_harvest_selects_bilingual_t5007_by_id`
replays this public-CLI path using the hash-pinned English/French index,
landing pages, and fillable PDFs; it checks the selected URLs, localized
purpose candidates, 41 XFA fields, 33 widgets, static candidates, and SQLite
integrity without requiring network access or LLM credentials. It then resolves
Slip 1 Boxes 10 and 11 from each database entry, confirms blank reads, fills
`1234.56` and `0.00`, and verifies typed PDF readback with bounding boxes.

T5 is another ID-driven supporting-slip example, with a different structure:
three duplicate recipient copies share Box 13's XFA dataset, while only Slip 1
is editable. Its regression reads all three candidates blank, writes the
review-required Slip 1 candidate, then reads the same value through Slip 1 and
the two protected mirrors in both languages. Its independent PDF.js check
confirms the value renders in the editable Slip 1; the mirror readback does not
claim that the duplicate copies render visibly:

```sh
uv run pytest -q \
  tests/test_harvest_index.py::test_cra_index_harvest_t5_duplicate_slip_box13_roundtrips
```

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t5_box13_duplicate_copies_render_bilingually
```

To independently check that both values appear in PDF.js:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t5007_boxes_10_and_11_render_bilingually
```

## Catalog-backed T2 fill and readback

This route uses reviewed semantic field IDs from the pinned bilingual T2
catalog. It fills the head-office address field and reads it from the output.

```sh
uv run python -m cra_forms ingest \
  --manifest data/sources/t2/t2-fill-26e.manifest.json \
  --pdf data/sources/t2/t2-fill-26e.pdf \
  --database build/manual-test/t2-en.sqlite
uv run python -m cra_forms fill \
  --template data/sources/t2/t2-fill-26e.pdf \
  --values specs/examples/t2-fill-values.en.json \
  --output build/manual-test/t2-en-filled.pdf \
  --form T2 --edition T2-2025-and-later-2026-05-04 --language en \
  --database build/manual-test/t2-en.sqlite
uv run python -m cra_forms read \
  --pdf build/manual-test/t2-en-filled.pdf \
  --database build/manual-test/t2-en.sqlite \
  --field T2:T2-2025-and-later-2026-05-04:line:011:0:text
```

Expected readback is `123 Example Street`. The PDF output is written with
catalog readback verification; appearance in another PDF viewer can be checked
by opening the generated PDF. Tax calculations and tax-rule validation are
outside this smoke test.

To run automated bilingual return-slice tests instead of the manual commands:

```sh
uv run pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
```

## Bilingual T2 Schedule 50 table test

This regression uses the pinned English and French CRA Schedule 50 PDFs. It
ingests all 63 corporation and shareholder fields, confirms the localized
labels and bounding boxes, reads blank fields, fills all ten rows, and reads
the values back. It also runs the independent PDF.js appearance check for every
field when the optional renderer dependencies are available. No LLM or network
access is used.

```sh
uv run pytest -q tests/test_t2_schedule50.py
```

To include the optional bilingual PDF.js rendering check:

```sh
LD_LIBRARY_PATH=/tmp/cra-browser-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-browser-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_t2_schedule50_all_mapped_fields_render_bilingually
```

## Manifest-free identity roundtrip on T2 Schedule 524

The one-page bilingual Schedule 524 exercises ID-driven generic intake without
a semantic manifest. `harvest-cra-index --form-id T2SCH524` selects both
localized landing pages and fillable PDFs from the pinned CRA index evidence;
the regression replays the landing-page and PDF downloads from hash-checked
fixtures. It discovers corporation name and business-number candidates, reads
them blank, fills synthetic values, and verifies readback plus widget bounding
boxes in fresh SQLite databases. Candidates remain review-required. It also
extracts all 21 specialty-option labels,
printed option IDs, and widget boxes. One source control has three states and
is typed as an enum; the other 20 are Boolean candidates. Their shared XFA
dataset binding is ambiguous, so generic writes remain rejected. Reads recover
the raw XFA state for the 20 Boolean options from matching unique PDF checkbox
appearances; the three-state option remains unsupported because the PDF widget
exposes only one on-state. A regression checks default and checked state reads
while keeping the candidates review-required.

The generic writer can also handle a shared global checkbox path when the
requested raw value identifies exactly one option and every option has a
unique native checkbox widget. The bilingual end-to-end regression selects
option 03, verifies the scalar XFA dataset value and every checkbox `/V` and
`/AS` state, and reads the selected value back. Option 02 remains rejected
because raw state `2` is also declared as a non-default state by option 01; the
three-state option is not writable. Options 03–21 are supported as selections,
and a default-state request clears the group. Candidates remain
review-required because semantic approval remains separate from deterministic
PDF writing. The same regression reads the generated filled PDF through the
public CLI without supplying a template hash; the unique XFA template
fingerprint resolves it to the ingested blank template.

The one-command sample workflow also runs the bilingual Schedule 524 identity
fill and checkbox read against pinned PDFs. Its hash-pinned requests are in
`specs/examples/t2sch524-generic-fill.{en,fr}.json`; the workflow checks all
21 option IDs, geometry, and raw-state extraction while preserving the
unsupported three-state case.

An independent PDF.js test confirms both that a checked native state reads
correctly and that a Schedule 524 option written through the generic runtime
is visibly checked in both PDFs:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule524_native_checkbox_read_matches_pdfjs
```

To exercise bilingual normalization of the 21 repeated option controls, run:

```sh
uv run --active pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2_schedule524_options_pair_bilingually_by_printed_option_id
```

The pairer aligns the complete English/French option groups by printed option
ID and matching candidate type even though the localized parent XFA paths
differ. Pairs remain review-required with semantic equivalence unasserted; the
draft stage leaves them unresolved and does not make them fillable. Duplicate
option IDs invalidate the fallback for that group. The CLI stores the full
pair report in `intake_bilingual_xfa_pair_runs` and each relationship in
`intake_bilingual_xfa_pairs`, linked to the source hashes and candidate IDs;
replaying the same report is idempotent.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule524_corporation_identity_roundtrip
```

## Manifest-free intake on T2 Schedule 49

This uses Schedule 49 as a new document for the generic route: it does not
load the schedule's catalog mappings. The CLI harvests the bilingual pages
from the pinned CRA form index by ID, selects the 2026 PDFs over the archived
2019/2013 fillable links, and intakes their structure. The test extracts
review-required candidates from both PDFs, reads two blank corporation-name
rows and a decimal amount, fills them by candidate ID, and reads them all back.
It also checks the four localized column instructions, including wrapped text
and source geometry; these remain review-required, text-only rule candidates.

To run the CRA form-ID harvest directly, including the review-only static
geometry stage, then verify cached replay:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/manual-test/t2sch49-index-harvest.sqlite \
  --artifact-dir build/manual-test/t2sch49-index-artifacts \
  --form-id T2SCH49 --include-static-layout
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/manual-test/t2sch49-index-harvest.sqlite \
  --artifact-dir build/manual-test/t2sch49-index-artifacts \
  --form-id T2SCH49 --include-static-layout --offline
```

```sh
uv run pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule49_intake_fill_readback
```

The independent PDF.js check confirms the two associated-corporation names and
the decimal amount are visible after generic fill in both languages:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule49_candidates_render_bilingually
```

To also test the next generic stage—bilingual XFA pairing, persisted
review-required proposals, proposal-keyed fill requests, and readback—run:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2_schedule49_builds_persisted_bilingual_fill_proposals
```

That Schedule 49 end-to-end test now also applies an explicit bilingual review
to line 495, emits separate hash-pinned English/French manifests, ingests each
manifest into the normal catalog, then fills and reads line 495 through the
catalog runtime. It excludes one other candidate with a reviewer rationale,
leaves the rest unreviewed, and rejects a tampered source-manifest hash before
writing outputs. Review does not promote whole-form capability.

## T2 Schedule 49: candidate intake and reviewed fields

The generic Schedule 49 workflow discovers localized candidates without
applying semantic mappings. Separately, the source manifests carry reviewed
bilingual semantic mappings for 25 fields: line 495, line 075, the agreement
header, and all five rows of the four-column corporation allocation
table. Line 495 has one exact native PDF widget and no XFA dataset binding.
Line 075 is a two-choice enum backed by one shared native radio field; its two
widgets are matched to the localized XFA Yes/No or Oui/Non labels and PDF
appearance states. The manifest accounts for all 26 data widgets and excludes
five non-tax Clear Data and note controls. The persistent smoke test and
focused regressions exercise the complete mapped scope:

```sh
uv run --active pytest -q tests/test_t2_schedule49_reviewed_field.py
```

To verify independent rendering in this container, use the extracted
user-space Chromium libraries (no system package install):

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/extract/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_reviewed_t2_schedule49_line075_radio_renders_selected_option \
  tests/test_pdfjs_render.py::test_reviewed_t2_schedule49_all_writable_fields_render_bilingually
```

The bilingual end-to-end test reads blank values, fills all 24 writable fields,
reads them back, validates response schemas and widget boxes, and checks
SQLite integrity. The opt-in PDF.js regressions independently check the full
filled form and both selected radio choices. Read/fill are supported for the
reviewed 25-field scope; tax rules remain non-executable.

## Manifest-free intake on T2 Schedule 432

The bilingual T2 Schedule 432 regression intakes the 19-row certificate
number/credit table without a semantic manifest. It locates line 100
certificate-number identifiers and line 200 decimal candidates by their
printed identifiers and exact XFA row paths, plus the line 300 total. It checks localized descriptions and widget
geometry, reads selected rows blank, fills rows 1 and 19 and the total, and
reads all five values back. Values are synthetic and candidates remain
review-required; no tax-rule validation is inferred.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule432_certificate_rows_roundtrip
```

The persistent smoke test exercises catalog-backed Schedule 432 mappings,
including its corporation identity, tax-year end, certificate rows, and
transfer total. Its values are synthetic. To check all 42 mapped fields in
both language editions through blank read, fill, exact readback, bounding-box
evidence, and SQLite integrity, run:

```sh
uv run --active pytest -q tests/test_t2_additional_certificate_schedules.py
```

That suite also verifies the localized, source-quoted eligibility, filing,
and transfer instructions. The fields are mapped for I/O; written tax
instructions are retained as source text and are not executable tax logic.
The separate manifest-free regression below still exercises candidate-level
intake without relying on the semantic manifest. An optional independent
PDF.js appearance check for the mapped fields is available with the renderer
dependencies installed:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_t2_additional_certificate_schedule_all_mapped_candidates_render_bilingually
```

## Manifest-free intake on T2 Schedule 101

The bilingual [T2 Schedule 101](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch101.html)
roundtrip runs without a semantic manifest or LLM. It reads corporation
identity and the opening-balance table, distinguishes the numeric GIFI field
code from its decimal amount using the localized column label, and accounts
for all 230 generic field candidates. It roundtrips all 220 writable data
fields, checks the visible read-only code and non-data controls, verifies exact
PDF readback and bounding boxes, and checks SQLite integrity. The fields
remain review-required, and blank rows are not assigned GIFI meanings.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule101_field_code_and_amount_roundtrip
```

The checked-in requests are
`specs/examples/t2sch101-generic-fill.en.json` and
`specs/examples/t2sch101-generic-fill.fr.json`. They show a small sample
request; the regression builds synthetic values for every writable field.

An optional PDF.js test independently checks that all 220 values are visible
in the filled PDFs in both languages:

```sh
CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule101_all_writable_fields_render_bilingually
```

## Manifest-free intake on T2 Schedule 11

The bilingual [T2 Schedule 11](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch11.html)
roundtrip tests XFA forms whose repeated table controls expose only generic
`CellN` labels. When the XFA path identifies a table row and the native widget
geometry aligns with one printed column header, intake records that header
and row as a localized description candidate. The test fills corporation
identity, a leading-zero business number, the relationship code, and a payment
amount, then checks blank reads, exact PDF readback, geometry, and SQLite
integrity in both languages. These inferred descriptions remain
review-required candidates.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule11_table_header_fill_readback
```

The hash-pinned requests are
`specs/examples/t2sch11-generic-fill.en.json` and
`specs/examples/t2sch11-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 14

The bilingual [T2 Schedule 14](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch14.html)
fixture uses an `AllocationTable` with 15 rows. Its first row exposes the
printed column headings; later rows revert to generic `CellN` labels. Generic
intake reuses a header only for the same XFA table path and column, so row 13
gets the same localized description as row 1 while retaining its own row
number. The no-LLM public-CLI regression fills recipient names in rows 1 and
13 plus a row-13 royalty amount, then verifies exact readback, bounding boxes,
and SQLite integrity in both languages.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule14_reuses_headers_across_long_table
```

The hash-pinned requests are
`specs/examples/t2sch14-generic-fill.en.json` and
`specs/examples/t2sch14-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 9

The bilingual [T2 Schedule 9](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch9.html)
fixture has 14 rows of corporation relationships. Its XFA exposes generic
`CellN` labels, so intake uses the printed column headings for names, business
numbers, relationship codes, ownership, and book values. The header text is
assembled from its positioned spans, including punctuation-only spans such as
closing parentheses, and reused across the table's rows. The public-CLI test
fills names in rows 1 and 14 plus a book value, and checks exact bilingual
readback, geometry, and SQLite integrity.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule9_header_text_preserves_punctuation
```

The pinned requests are
`specs/examples/t2sch9-generic-fill.en.json` and
`specs/examples/t2sch9-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 44

The bilingual [T2 Schedule 44](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch44.html)
fixture exercises a 22-row transferor table with corporation names, business
numbers, and transfer dates. Generic intake recovers each localized column
header and the row number, then the no-LLM CLI roundtrip fills rows 1 and 22,
preserving leading zeroes and ISO dates. It checks blank reads, exact PDF
readback, bounding boxes, and SQLite integrity.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule44_repeated_transfer_table_roundtrip
```

The pinned requests are
`specs/examples/t2sch44-generic-fill.en.json` and
`specs/examples/t2sch44-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 29

The bilingual [T2 Schedule 29](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch29.html)
fixture lists payments to non-residents in a 13-row table. Generic intake
recovers the payee, payment-code, and amount headers. It uses the printed
“Payment code” / “Code de paiement” cue to preserve payment codes as
identifiers, including leading zeroes, while amounts remain decimals. The
CLI regression fills names, codes, and amounts in rows 1 and 13, then checks
blank reads, exact PDF readback, geometry, and SQLite integrity in both
languages.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule29_payment_codes_and_amounts
```

The pinned requests are
`specs/examples/t2sch29-generic-fill.en.json` and
`specs/examples/t2sch29-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 19

The bilingual [T2 Schedule 19](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch19.html)
fixture has 22 generic XFA rows under a numbered `Table1` subform. Intake
recovers the printed share-class and non-resident ownership-percentage headers,
including the wrapped French percentage heading, and carries the header and
row number into each candidate. The public-CLI regression fills corporation
identity and the first and last table rows, then checks blank reads, exact PDF
readback, bounding boxes, and SQLite integrity. Candidates remain
review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule19_numbered_table_header_roundtrip
```

The pinned requests are
`specs/examples/t2sch19-generic-fill.en.json` and
`specs/examples/t2sch19-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 22

The bilingual [T2 Schedule 22](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch22.html)
fixture exercises a 15-row trust table with three text columns. The generic
XFA `CellN` candidates reuse the printed localized headings for trust name,
mailing address, and trustee name, including row numbers 1 and 15. Its
public-CLI regression fills corporation identity and the first and last rows,
then verifies blank reads, exact readback, bounding boxes, and SQLite
integrity. The mappings remain review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule22_three_column_trust_table_roundtrip
```

The pinned requests are
`specs/examples/t2sch22-generic-fill.en.json` and
`specs/examples/t2sch22-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 302

The bilingual [T2 Schedule 302](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch302.html)
fixture lists 19 Newfoundland and Labrador film and video tax-credit
certificate numbers with corresponding amounts. Generic intake reuses the
printed headings through row 19 and classifies certificate numbers as
identifiers, including the source PDF's English heading typo “Certficate
number.” The public-CLI regression fills corporation identity, certificate
numbers, and decimal amounts in rows 1 and 19; it checks blank reads, exact
readback, bounding boxes, and SQLite integrity. Both languages remain
review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule302_certificate_table_roundtrip
```

The pinned requests are
`specs/examples/t2sch302-generic-fill.en.json` and
`specs/examples/t2sch302-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 303

The bilingual [T2 Schedule 303](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch303.html)
fixture checks an English/French XFA path difference: English uses
`RowN.CellN`, while French uses `RangéeN.CelluleN`, and the two editions have
different numbers of receipt rows. Generic intake recovers each edition's
localized headings, types tax-credit receipt numbers as identifiers, and
keeps the corresponding amounts decimal. The public-CLI test fills the first
and last row in each PDF and verifies blank reads, exact readback, geometry,
and SQLite integrity.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule303_french_xfa_table_path_roundtrip
```

The pinned requests are
`specs/examples/t2sch303-generic-fill.en.json` and
`specs/examples/t2sch303-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 306

The bilingual [T2 Schedule 306](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch306.html)
fixture has 12 related-corporation allocation rows. Its printed headings
describe corporation names, business numbers, and allocated capital
deductions. Generic intake combines those headings with the native business
number input format, classifies the business-number cells as identifiers, and
keeps allocation values decimal. The public-CLI test fills rows 1 and 12 and
checks blank reads, exact readback, localized descriptions, widget geometry,
and SQLite integrity.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule306_related_group_allocation_roundtrip
```

The pinned requests are
`specs/examples/t2sch306-generic-fill.en.json` and
`specs/examples/t2sch306-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 430

The bilingual [T2 Schedule 430](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch430.html)
fixture has six five-column tables across three PDF pages. The public-CLI
regression fills rows 1 and 4 in the first and last tables, checking that
table-specific A1/A6 headings stay separate across page boundaries. It
verifies all 20 selected values, localized descriptions, text/decimal types,
blank reads, exact PDF readback, bounding boxes, and SQLite integrity.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule430_multi_page_tables_roundtrip
```

The pinned requests are
`specs/examples/t2sch430-generic-fill.en.json` and
`specs/examples/t2sch430-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 340

The bilingual [T2 Schedule 340](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch340.html)
uses numeric XFA controls under a misspelled `tblCalulation1` subform. These
controls have explicit no-bind dataset status, so the writer uses their unique
native PDF widget paths. The bilingual public-CLI regression fills rows 1 and
5 of the page-2 and page-3 calculation tables. It verifies localized column
descriptions, decimal types, blank reads, exact readback, widget bounding
boxes, and SQLite integrity; the extracted candidates remain review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule340_no_bind_calculation_tables_roundtrip
```

Requests are pinned in `specs/examples/t2sch340-generic-fill.en.json` and
`specs/examples/t2sch340-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 341

The bilingual [T2 Schedule 341](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch341.html)
provides a compact one-page test of generic identity and decimal inputs. Its
CLI regression verifies the localized form title and purpose, corporation
name, business number, and two amount controls including a control with
explicit no-bind evidence in English. It checks blank reads, exact fill and
readback, widget geometry, and SQLite integrity; candidates remain
review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule341_identity_and_amount_roundtrip
```

Requests are pinned in `specs/examples/t2sch341-generic-fill.en.json` and
`specs/examples/t2sch341-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 346

The bilingual [T2 Schedule 346](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch346.html)
exercises an English `RowN.CellN` table and the French `RangéeN.Cellule_N`
layout. The public-CLI regression fills the corporation identity, rows 1 and 3
of the four-column Part 2 table, and its two totals. It checks localized
descriptions, decimal types, blank reads, exact PDF readback, widget geometry,
and SQLite integrity. Candidate semantics remain review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule346_localized_table_roundtrip
```

Requests are pinned in `specs/examples/t2sch346-generic-fill.en.json` and
`specs/examples/t2sch346-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 347

The bilingual [T2 Schedule 347](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch347.html)
has 25 certificate rows. Its first populated row is XFA `Row2`, and later
controls revert to generic `Cell1`/`Cell2` labels. Intake now seeds each
column's description from its first geometrically supported printed heading,
then reuses that heading for later rows, including the final row 26. Candidate
types identify certificate numbers while keeping credit amounts decimal. The
public-CLI test also verifies the purpose bullet extracted from the PDF,
leading-zero certificate values, readback, bounding boxes, and SQLite
integrity; fields remain review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule347_certificate_rows_roundtrip
```

Requests are pinned in `specs/examples/t2sch347-generic-fill.en.json` and
`specs/examples/t2sch347-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 348

The bilingual [T2 Schedule 348](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch348.html)
now has a generic intake/fill/readback path alongside its reviewed catalog
contract. It fills corporation identity, the first and nineteenth certificate
rows, and the line 300 total directly from candidate IDs without loading the
semantic manifest. The test checks the PDF landing purpose, localized row
descriptions and types, leading-zero certificate values, blank reads, exact
readback, widget geometry, and SQLite integrity. These candidates remain
review-required on the generic route.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule348_certificate_table_roundtrip
```

Requests are pinned in `specs/examples/t2sch348-generic-fill.en.json` and
`specs/examples/t2sch348-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 349

The bilingual [T2 Schedule 349](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch349.html)
exercises a two-page investment-credit form with certificate rows, split date
controls, three prior-year carryback periods, and a seven-year carryforward
table. The generic CLI test fills corporation identity, tax-year dates,
certificate rows 1 and 5, current-year credit, all three carryback dates and
amounts, and the current-year carryforward value and total. It verifies
localized descriptions, PDF purpose evidence, candidate types and boxes,
blank reads, PDF fill/readback, and SQLite integrity. The first eligibility
bullet is recovered deterministically from each PDF; generic candidates remain
review-required.

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule349_350_credit_carryback_and_carryforward_roundtrip
```

Requests are pinned in `specs/examples/t2sch349-generic-fill.en.json` and
`specs/examples/t2sch349-generic-fill.fr.json`.

The same regression runs the related [T2 Schedule 350](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch350.html)
venture-capital credit form. It checks form-specific credit labels and transfer
line 563 alongside the shared date, carryback, and carryforward paths. Its
requests are `specs/examples/t2sch350-generic-fill.en.json` and
`specs/examples/t2sch350-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 351

The bilingual [T2 Schedule 351](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch351.html)
has a 19-row Nova Scotia capital-investment credit table. The generic public
CLI test fills corporation identity, certificate rows 1 and 19, and line 300
without using its existing reviewed semantic manifest. It verifies localized
purpose and row descriptions, identifier/decimal types, leading-zero values,
blank reads, exact readback, widget geometry, and SQLite integrity. The generic
candidates stay review-required.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule351_certificate_table_roundtrip
```

Requests are pinned in `specs/examples/t2sch351-generic-fill.en.json` and
`specs/examples/t2sch351-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 352

The bilingual [T2 Schedule 352](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch352.html)
exercises numeric fields whose XFA datasets are explicitly no-bind while each
has a unique native PDF widget candidate. The generic CLI test fills
corporation identity and capital-tax lines 110, 120, 1A, 130, 2A, and 150. It
checks localized descriptions and purpose evidence, numeric types, candidate
review status, widget boxes, blank reads, PDF fill/readback, and SQLite
integrity. These remain review-required generic candidates.

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule352_no_bind_financial_institution_tax_roundtrip
```

Requests are pinned in `specs/examples/t2sch352-generic-fill.en.json` and
`specs/examples/t2sch352-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 353

The bilingual [T2 Schedule 353](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch353.html)
contains a 12-row related-corporation agreement table. The generic CLI test
fills the name, business number, and capital-deduction allocation in rows 1
and 12, plus the line 410 total. It checks the localized column descriptions,
PDF-derived purpose bullet, decimal no-bind controls with unique widgets,
blank reads, PDF fill/readback, bounding boxes, and SQLite integrity. Generic
candidates remain review-required.

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule353_related_corporation_table_roundtrip
```

Requests are pinned in `specs/examples/t2sch353-generic-fill.en.json` and
`specs/examples/t2sch353-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 360

The bilingual [T2 Schedule 360](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch360.html)
exercises a three-page New Brunswick R&D credit form. The no-LLM CLI test
fills identity and year-end fields, current-year credit amounts, rows 1 and 5
from the page-2 property table, the final row and subtotal of the page-3
transferee table, and the recapture total. Candidate IDs differ between the
two language editions, so the regression verifies the localized ID mapping,
field descriptions and types, page-specific widget boxes, blank reads, exact
PDF readback, and SQLite integrity. Purpose extraction for the French
standalone bullet is checked both on synthetic text and against the pinned
Schedule 360 PDF.

```sh
uv run --active pytest -q \\
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule360_three_page_rd_credit_roundtrip \\
  tests/test_pdf_purpose_extraction.py::test_pdf_purpose_extractor_accepts_standalone_french_schedule_bullet \\
  tests/test_pdf_purpose_extraction.py::test_t2sch360_french_pdf_purpose_fallback_reads_standalone_bullet
```

Requests are pinned in `specs/examples/t2sch360-generic-fill.en.json` and
`specs/examples/t2sch360-generic-fill.fr.json`.

## Manifest-free intake on T2 Schedule 366

The bilingual [T2 Schedule 366](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch366.html)
roundtrip covers the New Brunswick corporation tax calculation, including
identity, T2 line references, repeated 1D/1E amounts, the intermediate
calculation amounts, taxable-income apportionment, and final lower-rate,
higher-rate, and pre-credit tax values. It verifies localized descriptions,
purpose provenance, field types, widget geometry, blank reads, fill/readback,
and SQLite integrity. The generic runtime writes the supplied values; it does
not calculate Schedule 366 formulas.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule366_tax_calculation_roundtrip
```

Requests are pinned in `specs/examples/t2sch366-generic-fill.en.json` and
`specs/examples/t2sch366-generic-fill.fr.json`. The full
`tools/smoke-test-sample-forms.sh` workflow also runs both editions.

## Manifest-free intake on T2 Schedule 367

The bilingual [T2 Schedule 367](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch367.html)
landing pages omit the purpose description. Generic harvest recovers its
localized purpose instruction from page 1 of the PDF, then the roundtrip
covers current-year credit balances, carryback amounts for previous years,
and representative rows from the seven-year carryforward schedule on page 2.
It verifies the purpose provenance, selected localized descriptions and types,
page geometry, blank reads, PDF fill/readback, and SQLite integrity. The
runtime writes supplied values and does not calculate the printed formulas.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule367_credit_carryback_and_balance_roundtrip
```

Requests are pinned in `specs/examples/t2sch367-generic-fill.en.json` and
`specs/examples/t2sch367-generic-fill.fr.json`. The full
`tools/smoke-test-sample-forms.sh` workflow runs both editions.

## Manifest-free intake on T2 Schedule 380

The bilingual [T2 Schedule 380](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch380.html)
roundtrip covers selected values across all three pages: eligible R&D
expenditures, current and expired credits, credit renunciation, current-year
non-refundable credit, three-year carryback, the first and twentieth rows of
the 20-year carryforward table, and the refundable-credit calculation. It
checks localized purpose and field descriptions, types, widget geometry,
blank reads, exact PDF readback, and SQLite integrity. The runtime writes
provided amounts but does not execute the printed credit formulas.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule380_three_page_rd_credit_roundtrip
```

Requests are pinned in `specs/examples/t2sch380-generic-fill.en.json` and
`specs/examples/t2sch380-generic-fill.fr.json`. The full
`tools/smoke-test-sample-forms.sh` workflow runs both editions.

## Manifest-free intake on T2 Schedule 384

The bilingual [T2 Schedule 384](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch384.html)
is a four-page set of seven hiring-incentive tables. Its E2E test fills
identity, first and last rows from the youth and co-op student tables, rows
from the apprentice, high-school apprentice, and journeyperson tables, and
their section and overall totals. It checks localized descriptions, field
types, no-bind numeric fields, page-specific widget boxes, blank reads, PDF
fill/readback, and SQLite integrity. The test supplies the amounts; generic
intake does not apply the credit-rate formulas.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule384_four_page_work_experience_tables_roundtrip
```

Requests are pinned in `specs/examples/t2sch384-generic-fill.en.json` and
`specs/examples/t2sch384-generic-fill.fr.json`. The full
`tools/smoke-test-sample-forms.sh` workflow runs both editions.

## Manifest-free intake on T2 Schedule 383

The bilingual [T2 Schedule 383](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch383.html)
roundtrip covers Manitoba taxable income, T2 line inputs, income apportionment,
and tax before credits. It checks localized purpose and calculation labels,
field types, widget geometry, blank reads, PDF fill/readback, and SQLite
integrity. The generic runtime writes the supplied values; it does not
evaluate Schedule 383's arithmetic.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule383_manitoba_tax_calculation_roundtrip
```

Requests are pinned in `specs/examples/t2sch383-generic-fill.en.json` and
`specs/examples/t2sch383-generic-fill.fr.json`. The full
`tools/smoke-test-sample-forms.sh` workflow runs both editions.

## Manifest-free bilingual T2 Schedule 6 roundtrip

Schedule 6 tests a four-page capital-disposition form without using its
reviewed semantic mappings. The selected slice covers the first share row,
including its acquisition date and money fields, and page-4 capital-gain/loss
summary values whose XFA datasets are explicitly no-bind but resolve to unique
native PDF widgets. The test verifies bilingual labels, typed candidates,
geometry, blank and populated reads, and SQLite integrity. It does not perform
the printed gain/loss calculations. It also verifies that the bilingual
eligibility instruction persists as review-required rule text with source
geometry and no executable logic, and that Amount R's printed destination to
Schedule 1 line 113 is retained as an unresolved, review-required reference:

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule6_disposition_table_and_capital_gain_roundtrip
```

Hash-pinned requests are in `specs/examples/t2sch6-generic-fill.{en,fr}.json`.
For independent visible-appearance checks of all 14 selected values in both
PDF.js editions, run:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule6_fields_render_bilingually
```

## Manifest-free bilingual T2 Schedule 13 roundtrip

The Schedule 13 regression follows the CRA form index into SQLite without
using its reviewed semantic field mappings. It reads and fills corporation
identity, rows 1 and 6 of the reserve table, opening/closing balances, total
lines, and selected reserve balances. Candidate types and bilingual labels,
unique widget boxes, blank reads, PDF readback, and database integrity are
checked. The amounts are supplied test values; printed reserve calculations
are not executed:

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule13_reserve_table_roundtrip
```

The hash-pinned fill requests are in
`specs/examples/t2sch13-generic-fill.{en,fr}.json`. Both editions also run in
`tools/smoke-test-sample-forms.sh`.

## Manifest-free bilingual T2 Schedule 15 roundtrip

Schedule 15 tests corporation identity, the first and eleventh deferred-plan
table rows, and amounts A–C. The generic pipeline extracts 76 candidates per
language; the selected fields verify bilingual column descriptions, candidate
types, unique widget bindings, page geometry, blank reads, fill/readback, and
SQLite integrity. Amounts are supplied examples; the runtime does not execute
the reconciliation or validate plan eligibility.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule15_deferred_income_plan_roundtrip
```

Hash-pinned requests are in
`specs/examples/t2sch15-generic-fill.{en,fr}.json`. Both language editions
also run in `tools/smoke-test-sample-forms.sh`.

## Manifest-free bilingual T2 Schedule 17 roundtrip

Schedule 17 exercises a three-page credit-union deduction form. Its selected
slice covers rows 1 and 5 of repeated interest/borrowing/allocation tables,
the line-305 total, and calculation inputs on pages two and three. The test
checks all extracted candidate counts, bilingual descriptions, candidate
types, unique widget bindings, page geometry across all three pages, blank
reads, PDF fill/readback, and SQLite integrity. Supplied values do not execute
the printed tax calculations.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule17_credit_union_deductions_roundtrip
```

Hash-pinned requests are in
`specs/examples/t2sch17-generic-fill.{en,fr}.json`. Both editions also run in
`tools/smoke-test-sample-forms.sh`.

For an independent PDF.js appearance check of all 19 filled fields across the
three pages in both languages, run:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule17_three_page_fields_render_bilingually
```

## Manifest-free intake on T2 Schedule 385

The bilingual [T2 Schedule 385](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch385.html)
roundtrip covers the unused-credit rollforward, the line 160 claim, and the
oldest and current-year entries in the ten-year carryforward schedule. Its
French line 105 XFA tooltip begins with an English “Line” prefix; generic
candidate localization corrects that leading prefix to “Ligne” and records
the normalization method. The test verifies localized descriptions, types,
widget boxes, blank reads, PDF fill/readback, and SQLite integrity.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule385_odour_credit_carryforward_roundtrip \
  tests/test_generic_intake.py::test_bilingual_pdf_fields_are_localized_from_field_text_without_language_hint
```

Requests are pinned in `specs/examples/t2sch385-generic-fill.en.json` and
`specs/examples/t2sch385-generic-fill.fr.json`. The full
`tools/smoke-test-sample-forms.sh` workflow runs both editions.

An opt-in PDF.js regression independently checks that the corporation name,
business number, GIFI field code, and amount are visibly filled in both
languages:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule101_identity_code_and_amount_render
```

## Manifest-free intake on T2 Schedule 16

The current bilingual [T2 Schedule 16](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch16.html)
PDFs exercise a different generic-XFA layout. The no-LLM CLI test discovers
the corporation name, business number, and line 101 amount from raw intake,
reads them blank, fills synthetic values, and checks exact readback, localized
description candidates, bounding boxes, schemas, and SQLite integrity. These
fields remain review-required candidates; the whole schedule remains
`unsupported_xfa`.

```sh
uv run --active pytest -q \
  tests/test_generic_runtime.py::test_manifest_free_t2_schedule16_intake_fill_readback
```

The checked-in hash-pinned requests are
`specs/examples/t2sch16-generic-fill.en.json` and
`specs/examples/t2sch16-generic-fill.fr.json`. The persistent smoke script
creates filled PDFs and SQLite catalogs for both languages. To verify their
appearance independently in PDF.js:

```sh
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/extract/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_t2_schedule16_fields_render_bilingually
```

The catalog-backed scope covers 70 semantic fields: 61 decimal values, four
percentages, two yes/no radio groups, corporation name, business number, and
tax year-end. Sixty-nine are writable. The remaining percentage is a preset,
read-only 1E total; the catalog exposes its value and rejects writes to it.
Three Clear Data buttons and six page counters are explicitly excluded as
non-tax controls. A hash-pinned capability scope validates the 70 field
identities, 72 mapped widgets, seven excluded XFA paths, and three excluded
buttons before enabling read/fill. Tests fill every writable value, verify
readback and geometry, preserve the read-only value, validate schemas, and
check SQLite integrity.

To run the reviewed public CLI route on the pinned English PDF, run:

```sh
mkdir -p build/manual-test/t2sch16
uv run --active python -m cra_forms ingest \
  --manifest data/sources/t2-indexed/T2SCH16/en/T2SCH16-CRA-t2sch16-fill-26.manifest.json \
  --pdf data/sources/t2-indexed/T2SCH16/en/T2SCH16-CRA-t2sch16-fill-26.pdf \
  --database build/manual-test/t2sch16/en.sqlite
uv run --active python -m cra_forms fill \
  --template data/sources/t2-indexed/T2SCH16/en/T2SCH16-CRA-t2sch16-fill-26.pdf \
  --values specs/examples/t2sch16-catalog-fill.en.json \
  --output build/manual-test/t2sch16/en-filled.pdf \
  --form T2SCH16 --edition T2SCH16-CRA-t2sch16-fill-26 --language en \
  --database build/manual-test/t2sch16/en.sqlite
uv run --active python -m cra_forms read \
  --pdf build/manual-test/t2sch16/en-filled.pdf \
  --database build/manual-test/t2sch16/en.sqlite \
  --field T2SCH16:T2SCH16-CRA-t2sch16-fill-26:field_key:corporation_name:0:text \
  --field T2SCH16:T2SCH16-CRA-t2sch16-fill-26:field_key:business_number:0:identifier \
  --field T2SCH16:T2SCH16-CRA-t2sch16-fill-26:line:101:0:decimal \
  --field T2SCH16:T2SCH16-CRA-t2sch16-fill-26:amount_code:1C:0:percentage \
  --field T2SCH16:T2SCH16-CRA-t2sch16-fill-26:amount_code:1E:1:percentage
```

For French, use the `fr/` manifest and PDF, `t2sch16-catalog-fill.fr.json`,
and `--language fr`; write to a separate French database and output PDF. The
readback includes the preset 1E value `100`. The focused roundtrip and
independent PDF.js checks for all 69 writable fields are:

```sh
uv run --active pytest -q tests/test_t2_schedule16.py
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/extract/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_t2_schedule16_all_mapped_fields_render_bilingually
```

## Manually review and fill a new Schedule 49 field

Replace the reviewer name in `specs/examples/t2sch49-line495-review.json`,
then run these commands from the repository root. They create a generic intake
database and two fresh catalog databases under `build/manual-test/sch49/`.

```sh
mkdir -p build/manual-test/sch49
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t2-indexed/T2SCH49/en/T2SCH49-CRA-t2sch49-fill-26.pdf \
  --database build/manual-test/sch49/intake.sqlite --form-id T2SCH49 --language en
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t2-indexed/T2SCH49/fr/T2SCH49-CRA-t2sch49-fill-26.pdf \
  --database build/manual-test/sch49/intake.sqlite --form-id T2SCH49 --language fr
uv run python -m cra_forms suggest-bilingual-xfa-pairs \
  --database build/manual-test/sch49/intake.sqlite \
  --english-sha256 4530c89ed8024964e5d9d7b12926399a0dd56e58ad597d9046998ec54182639a \
  --french-sha256 2ba6df09c1d5683853eb1e93874806028cb08a809dc5912fc053b5be601c5be3 \
  --output build/manual-test/sch49/pairs.json
uv run python -m cra_forms draft-bilingual-xfa-mappings \
  --crosswalk build/manual-test/sch49/pairs.json \
  --edition T2SCH49-CRA-t2sch49-fill-26 --identifier-kind line \
  --database build/manual-test/sch49/intake.sqlite \
  --output build/manual-test/sch49/draft.json
uv run python -m cra_forms review-bilingual-xfa-mappings \
  --draft build/manual-test/sch49/draft.json \
  --review specs/examples/t2sch49-line495-review.json \
  --database build/manual-test/sch49/intake.sqlite \
  --manifest-en data/sources/t2-indexed/T2SCH49/en/T2SCH49-CRA-t2sch49-fill-26.manifest.json \
  --manifest-fr data/sources/t2-indexed/T2SCH49/fr/T2SCH49-CRA-t2sch49-fill-26.manifest.json \
  --output-dir build/manual-test/sch49/reviewed
```

The decision file approves only line 495; other candidates stay unreviewed.

For indexed bilingual XFA forms, the index-driven command can resolve and pair
selected form IDs from the existing CRA index harvest. It requires exactly one
indexed English and French PDF, records review-only structural pair candidates,
and skips already-current reports. For example:

```sh
uv run python -m cra_forms suggest-bilingual-xfa-index-pairs \
  --database build/manual-test/sch49/intake.sqlite --form-id T2SCH49
uv run python -m cra_forms report-intake \
  --database build/manual-test/sch49/intake.sqlite
```

The coverage report exposes persisted bilingual XFA pair counts separately
from semantic mapping proposals. A path match is evidence for reviewer
inspection; it does not assert that two localized fields mean the same thing
or make either field writable through a semantic manifest. When both index
languages point to the same PDF hash, the result is
`shared_pdf_across_languages`; the tool does not pair the artifact to itself.

To replay the whole indexed catalog in bounded form-ID batches, pass a limit
and save the machine-readable result:

```sh
uv run python -m cra_forms suggest-bilingual-xfa-index-pairs \
  --database build/cra-index-intake.sqlite --limit 1240 \
  --output build/cra-index-bilingual-xfa-pairing.json
uv run python -m cra_forms report-intake \
  --database build/cra-index-intake.sqlite \
  --output build/cra-index-intake-coverage.json
```

The current 1,240-form replay persisted 1,191 XFA pair reports containing
150,361 review-required relationships. Forty-six forms have no XFA fields;
three form IDs share one PDF hash across languages. There are zero asserted
semantic equivalences. The report artifacts are retained at
`specs/evidence/cra-index-bilingual-xfa-pairing-v1-replay.json` and
`specs/evidence/cra-index-intake-v13-bilingual-xfa-report.json`.

To turn selected persisted pairs into source-pinned, review-only mapping drafts,
run:

```sh
uv run python -m cra_forms draft-bilingual-xfa-index-mappings \
  --database build/cra-index-intake.sqlite --form-id T2SCH308 \
  --output-dir build/manual-test/xfa-mapping-drafts \
  --output build/manual-test/xfa-mapping-drafts-summary.json
```

Draft JSON files are written once per form ID, and proposals are persisted in
SQLite. Pass `--edition-map` with a JSON object such as
`{"T2SCH308":"T2SCH308-CRA-t2sch308-fill-17"}` when a known manifest edition
is available. Without a map, the command derives a stable edition ID from the
form ID and both source hashes. These drafts remain non-applicable until a
reviewer approves fields against matching source manifests.

Ingest the reviewed English manifest and exercise the catalog runtime:

```sh
uv run python -m cra_forms ingest \
  --manifest build/manual-test/sch49/reviewed/en.reviewed.manifest.json \
  --pdf data/sources/t2-indexed/T2SCH49/en/T2SCH49-CRA-t2sch49-fill-26.pdf \
  --database build/manual-test/sch49/catalog-en.sqlite
uv run python -m cra_forms fill \
  --template data/sources/t2-indexed/T2SCH49/en/T2SCH49-CRA-t2sch49-fill-26.pdf \
  --values specs/examples/t2sch49-line495-values.json \
  --output build/manual-test/sch49/filled-en.pdf \
  --form T2SCH49 --edition T2SCH49-CRA-t2sch49-fill-26 --language en \
  --database build/manual-test/sch49/catalog-en.sqlite
uv run python -m cra_forms read \
  --pdf build/manual-test/sch49/filled-en.pdf \
  --database build/manual-test/sch49/catalog-en.sqlite \
  --field T2SCH49:T2SCH49-CRA-t2sch49-fill-26:line:495:0:decimal
```

Repeat the last three commands with French paths and `catalog-fr.sqlite` to
exercise the French artifact. Expected readback is `234.56`. The value is
synthetic and validates mapping and PDF roundtrip, not tax calculations.

The same generic path also covers XFA forms whose uniquely bound widgets have
no dataset binding. T2 Schedule 11's first relationship-code table cell is
reviewed as an AcroForm-only, text-valued field key with localized reviewer
descriptions. The test ingests both reviewed manifests, fills the cell, reads
it back, checks the localized description and bounding box, and verifies both
catalog databases:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2sch11_review_supports_acroform_only_field_keys
```

The reviewed mapping path also supports bilingual Yes/No radio groups when
the source records a two-state XFA exclusive group and two uniquely associated
native button widgets. The Schedule 74 test approves line 102, fills both
states in both languages, reads them back, and checks each widget's geometry:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2sch74_review_roundtrips_boolean_radio_group
```

The T1 province dropdown E2E now reviews all 14 source options per language,
checks their PDF-native export pairs, ingests the reviewed manifests, and
fills/reads the province through the catalog runtime. The same test continues
to check localized identifier typing for T4 Boxes 50/54 and Box 14 decimal
readback:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_manifest_free_t4_pairing_refines_numeric_identifiers_with_bilingual_labels
```

The generic path now also recognizes repeated checkbox groups by their ordered
option labels and distinct widget suffixes. The bilingual T1 Schedule 3 test
intakes both PDFs, proposes line 17906 as one review-required nine-option
`multi_enum`, persists the source-pinned evidence, and rejects a tampered widget
binding. This stage does not approve the proposal into catalog manifests or
fill it yet:

```sh
uv run pytest -q \
  tests/test_bilingual_xfa_pairs.py::test_real_t1_schedule3_drafts_and_persists_bilingual_checkbox_group
```

### Optional real OCR integration test

With Tesseract installed and both English/French language data available, run:

```sh
CRA_REAL_PDF_OCR=1 uv run --active pytest -q \
  tests/test_generic_intake.py::test_real_cra_t1_raster_page_ocr_persists_text_and_geometry
```

The test rasterizes page 1 of the pinned 2025 CRA T1 return into an image-only
PDF, intakes that derivative through generic PDF intake, and verifies actual
Tesseract text, OCR bounding boxes, SQLite persistence, and the output schema.
This checks OCR on real CRA form content; it does not claim testing on an
original CRA-scanned PDF.

## Verified local run (2026-10-22)

The commands above were run against the pinned English CRA PDFs without an
LLM. T1 intake found 538 AcroForm fields, 295 XFA fields, and 286 widgets;
the four selected fields round-tripped as `Codex`, `Pipeline`, `BC`, and
`1234.56`. T2 line 011 round-tripped as `123 Example Street`. Both output
PDFs were rasterized with PyMuPDF and visually inspected; the values appeared
in their expected page regions. The rendered pages and command JSON are kept
under `build/user-validation-now/`.

The optional PDF.js/Chromium check passed for all 63 Schedule 50 fields in
both languages using the extracted browser libraries shown above. It verifies
rendered field values independently of catalog readback, but does not establish
full parity with Adobe Reader or execute tax calculations.
