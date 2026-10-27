# T1/T2 inputs, outputs, and form-normalization pipeline

### 2026-10-25: carry persisted OCR labels into raster-cell candidates

Generic intake stores page-indexed OCR text, geometry, and extraction method.
Static discovery now accepts those spans, associates nearby OCR labels with
detected raster cells, and records `label_evidence_methods` so consumers can
distinguish recognized text from embedded PDF text. Both `intake-pdf` and
`discover-static-layout --database` load the stored OCR spans, and the CRA index
harvester passes them through as well. The result still stays
`review_required`/unwritable; OCR text and a printed identifier candidate do
not approve a semantic mapping. Report contract 7 and extractor v12 capture the
new evidence field. A two-stage regression simulates positioned OCR spans at
intake, persists them, then invokes the public static-discovery CLI and verifies
the label, line number, geometry, provenance, and unwritable status. This tests
the OCR handoff deterministically, not Tesseract recognition quality. Three
focused raster/OCR regressions pass. The public offline harvester also replayed
both 5000-D1 language entries at v12 (33 English and 30 French static
candidates, zero pending in that bilingual slice); the real PDFs had no OCR
pages, so this verifies the current bilingual form path, not OCR recognition.
The remaining pinned PDF corpus will need a v12 replay. The first 100-row
offline replay batch completed with 78 PDF intakes, 22 terminal no-PDF
outcomes, zero failures, and 2,432 index rows still pending. The validated
raw report is `build/cra-index-static-v12-batch-001.json`; its summary is
`specs/evidence/cra-index-static-v12-batch-001.md`.
A second 100-row offline batch completed with 88 PDF intakes and 12 terminal
no-PDF outcomes, again with zero failures. Cumulative coverage is 168 current
PDF intakes and 2,332 index rows pending; see
`specs/evidence/cra-index-static-v12-batch-002.md` and
`build/cra-index-static-v12-batch-002.json`.
A third batch completed with 90 PDF intakes and 10 terminal no-PDF
outcomes; cumulative coverage is 258 current PDF intakes and 2,232 pending
rows. Its result is recorded in
`specs/evidence/cra-index-static-v12-batch-003.md` and
`build/cra-index-static-v12-batch-003.json`.
A fourth batch returned 98 PDF intakes and 2 terminal no-PDF outcomes with
zero failures. Cumulative coverage is 356 current PDF intakes and 2,132
pending rows; see `specs/evidence/cra-index-static-v12-batch-004.md` and
`build/cra-index-static-v12-batch-004.json`.
A fifth batch completed with 100 PDF intakes, no terminal no-PDF rows, and
zero failures. Cumulative coverage is 456 current PDF intakes and 2,032
pending rows; see `specs/evidence/cra-index-static-v12-batch-005.md` and
`build/cra-index-static-v12-batch-005.json`.
A sixth batch returned 98 PDF intakes and 2 terminal no-PDF outcomes, with
zero failures. Cumulative coverage is 554 current PDF intakes and 1,932
pending rows; see `specs/evidence/cra-index-static-v12-batch-006.md` and
`build/cra-index-static-v12-batch-006.json`.
A seventh batch returned 96 PDF intakes and 4 terminal no-PDF outcomes,
with zero failures. Cumulative coverage is 650 current PDF intakes and
1,832 pending rows; see `specs/evidence/cra-index-static-v12-batch-007.md`
and `build/cra-index-static-v12-batch-007.json`.
An eighth batch completed with 100 PDF intakes and no terminal no-PDF
outcomes or failures. Cumulative coverage is 750 current PDF intakes and
1,732 pending rows; see `specs/evidence/cra-index-static-v12-batch-008.md`
and `build/cra-index-static-v12-batch-008.json`.
A ninth batch completed with 100 PDF intakes and no terminal no-PDF
outcomes or failures. Cumulative coverage is 850 current PDF intakes and
1,632 pending rows; see `specs/evidence/cra-index-static-v12-batch-009.md`
and `build/cra-index-static-v12-batch-009.json`.
A tenth batch completed with 100 PDF intakes, no terminal no-PDF outcomes,
and zero failures. Cumulative coverage is 950 current PDF intakes and 1,532
pending rows; see `specs/evidence/cra-index-static-v12-batch-010.md` and
`build/cra-index-static-v12-batch-010.json`.
On 2026-10-26, batch 11 returned 98 PDF intakes and 2 terminal no-PDF
outcomes with zero failures. Cumulative coverage is 1,048 current PDF
intakes and 1,432 pending rows; see
`specs/evidence/cra-index-static-v12-batch-011.md` and
`build/cra-index-static-v12-batch-011.json`.
On 2026-10-26, batch 12 returned 100 PDF intakes and no terminal no-PDF
outcomes or failures. Cumulative coverage is 1,148 current PDF intakes and
1,332 pending rows; see
`specs/evidence/cra-index-static-v12-batch-012.md` and
`build/cra-index-static-v12-batch-012.json`.
On 2026-10-26, batch 13 returned 100 PDF intakes and no terminal no-PDF
outcomes or failures. Cumulative coverage is 1,248 current PDF intakes and
1,232 pending rows; see
`specs/evidence/cra-index-static-v12-batch-013.md` and
`build/cra-index-static-v12-batch-013.json`.
On 2026-10-26, batch 14 returned 100 PDF intakes and no terminal no-PDF
outcomes or failures. Cumulative coverage is 1,348 current PDF intakes and
1,132 pending rows; see
`specs/evidence/cra-index-static-v12-batch-014.md` and
`build/cra-index-static-v12-batch-014.json`.
On 2026-10-26, batch 15 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 1,448 current PDF
intakes and 1,032 pending rows; see
`specs/evidence/cra-index-static-v12-batch-015.md` and
`build/cra-index-static-v12-batch-015.json`.
On 2026-10-26, batch 16 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 1,548 current PDF
intakes and 932 pending rows; its 100 results contain 7,384 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-016.md` and
`build/cra-index-static-v12-batch-016.json`.
On 2026-10-26, batch 17 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 1,648 current PDF
intakes and 832 pending rows; its results contain 4,572 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-017.md` and
`build/cra-index-static-v12-batch-017.json`.
On 2026-10-26, batch 18 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 1,748 current PDF
intakes and 732 pending rows; its results contain 14,918 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-018.md` and
`build/cra-index-static-v12-batch-018.json`.
On 2026-10-26, batch 19 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 1,848 current PDF
intakes and 632 pending rows; its results contain 5,464 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-019.md` and
`build/cra-index-static-v12-batch-019.json`.
On 2026-10-26, batch 20 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 1,948 current PDF
intakes and 532 pending rows; its results contain 5,086 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-020.md` and
`build/cra-index-static-v12-batch-020.json`.
On 2026-10-26, batch 21 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 2,048 current PDF
intakes and 432 pending rows; its results contain 9,070 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-021.md` and
`build/cra-index-static-v12-batch-021.json`.
On 2026-10-26, batch 22 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 2,148 current PDF
intakes and 332 pending rows; its results contain 6,747 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-022.md` and
`build/cra-index-static-v12-batch-022.json`.
On 2026-10-26, batch 23 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 2,248 current PDF
intakes and 232 pending rows; its results contain 7,136 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-023.md` and
`build/cra-index-static-v12-batch-023.json`.
On 2026-10-26, batch 24 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 2,348 current PDF
intakes and 132 pending rows; its results contain 10,216 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-024.md` and
`build/cra-index-static-v12-batch-024.json`.
On 2026-10-26, batch 25 returned 100 PDF intakes, no terminal no-PDF
outcomes, and zero failures. Cumulative coverage is 2,448 current PDF
intakes and 32 pending rows; its results contain 1,798 static-layout
candidates. The report passes the harvest schema with zero deferred offline
rows; see `specs/evidence/cra-index-static-v12-batch-025.md` and
`build/cra-index-static-v12-batch-025.json`.
On 2026-10-26, final batch 26 returned 32 PDF intakes, no failures, and no
deferred offline rows. Cumulative coverage is 2,480 current PDF intakes,
54 terminal non-PDF outcomes, and zero pending rows across all 2,534 indexed
form-language entries. The report passes its schema with zero errors; see
`specs/evidence/cra-index-static-v12-batch-026.md` and
`build/cra-index-static-v12-batch-026.json`.

### 2026-10-26: finish the full v12 indexed-PDF replay

All 26 bounded offline batches completed and passed the harvest-result schema.
The final report records 2,480 current PDF intakes and 54 terminal no-PDF
outcomes across all 2,534 indexed form-language entries, with zero pending
rows. The unique-PDF count is 2,477 because several index entries share PDF
bytes. A full `report-intake` run also completed; its 5.1 MB aggregate report
passes `generic-intake-coverage-report.schema.json` and is retained at
`specs/evidence/cra-index-intake-v12-structural-report.json`. It counts 2,477
unique PDF artifacts, 216,334 structural field candidates, 535,907 static
cell candidates, and 30,549 PDF rule-text candidates. These are still
review-required structural evidence, not semantic approvals or tax
validation. `PRAGMA quick_check` returns `ok` and `PRAGMA foreign_key_check`
returns no violations on the refreshed 2 GB catalog. The bilingual T1/T2
roundtrip matrix passes (1 test), as do the bilingual manifest-free T2
intake regression and T2 known-form CLI fill/readback tests (2 tests each).
README corpus totals now match the current report.

### 2026-10-26: publish the local multi-adapter smoke command

The README's no-network smoke command now includes manifest-free T1 5000-R
and T2 XFA intake/read/fill/readback tests alongside CRA page discovery, T4
XFA, native AcroForm, and static-cell paths. Running the exact updated documented
command passes all nine test cases (232.37 seconds); it uses local fixtures
and pinned PDFs and requires no LLM credentials. The bilingual T2 intake
regression selects printed line 001, reads its blank state, fills `012345678`,
and reads the same nine-digit identifier back with its leading zero
preserved. It then ingests the populated PDF into a second, fresh SQLite
catalog and extracts line 001 again by the new PDF hash; both language cases
pass (2 tests, 109.55 seconds).
The same test asserts the localized T2 eligibility instruction for lines
011–018, its bounding box and source spans, and unresolved printed-line and
field-match candidates with `text_only` logic status in English and French
(2 tests, 111.56 seconds).

The bilingual T1 5000-R generic CLI roundtrip now also re-ingests the filled
PDF into an independent SQLite catalog and reads taxpayer name, province,
and line 10100 by the new document hash. Both language cases pass (2 tests,
34.47 seconds), without LLM credentials.

### 2026-10-26: gate real bilingual T2 generic intake

Added a public-CLI regression for both pinned T2 language PDFs. It runs
manifest-free `intake-pdf` with static discovery, validates the intake and
description schemas, checks localized line 001 text and widget geometry, and
asserts discovered static candidates remain review-required and unwritable.
The focused test passes for English and French (2 tests, 109.91 seconds).
Manual reports and fresh SQLite catalogs for both PDFs are under
`build/manual-test/local-pdf.XtXk9gJP/` (English) and
`build/manual-test/local-pdf.nNfijTe4/` (French). The separate bilingual T2
catalog fill/readback test also passes (2 tests, 41.89 seconds), verifying the
reviewed known-form adapter independently of generic candidate discovery.

### 2026-10-25: detect answer-cell geometry in full-page raster scans

Static discovery now finds axis-aligned closed answer boxes in full-page raster
pages without embedded text. Raster candidates retain the same page-point
coordinates as vector candidates, but are marked `raster_closed`, remain
`unknown`, and are unwritable/review-required. A synthetic scan containing a
label and one answer box exposed false partial cells where text strokes shared
the outer vertical edges; discovery now removes vertically contained fragments
when the full outer cell has the same sides. The blank-image case remains
explicitly `full_page_image_requires_ocr`. The static report schema is contract
6 and extractor v11, which invalidates cached static layouts for replay. Also
aligned the schema with the emitted `percentage` type and made the percentage
regression validate the full report contract. The static-discovery and 5000-R
regression suites pass (21 tests, 321.85 seconds); focused checks after the
schema correction pass (3 tests). Offline replay through the public index
harvester completed both English and French 5000-D1 entries, with 33 and 30
static candidates respectively and zero pending rows in the selected bilingual
slice. A SQLite regression also confirms a detected raster candidate persists
with `raster_closed`, `unknown`, `review_required`, and `writable=0`. Both CRA
PDFs contain embedded text, so the bilingual replay validates real-form
pipeline persistence but not raster geometry on a CRA scan. The full index still
has 2,532 stale rows after the two-entry refresh. This does not yet extract
labels from scans: OCR evidence and semantic mapping remain separate follow-on
work; a full-corpus v11 replay has not yet been run.

### 2026-10-25: draft review-only mapping override carryover

Added `draft-override-migration` for source changes. It compares active
source-pinned corrections against a selected target edition in the same
language and proposes a carryover only when both the template path and the
complete raw-field fingerprint match. Changed labels and missing paths receive
no proposed override. The output has its own JSON Schema and is always
`review_required` / `not_approved`; it is not an ingest override and cannot
change the target catalog. The integration test covers an exact match, proves
the new edition remains unmodified, then changes the target label and confirms
the proposal disappears. `tests/test_mapping_overrides.py` passes.

### 2026-10-25: reverify refresh and handoff gates

Re-ran the source-change edition diff, changed-source override rejection,
`ingest-tree` abrupt-process recovery, and bilingual catalog replay regressions
against the current checkout. All four pass. The diff remains
`review_required` with promotion unevaluated; stale overrides fail against a
changed source, and recovery promotes only a fresh staged run. This verifies
the W6 refresh gates; override carryover is available only as a separate
review-only draft as described above.

### 2026-10-25: validate bilingual package completion reports against the contract

The T1/T2 package-level output regression now validates each generated report
against the versioned JSON Schema, including the T1/T2 EN/FR slice. It also
asserts applicability remains `not_evaluated` and tax validation remains
`not_implemented`. The public `fill-package` CLI result is schema-validated as
well. Focused package regressions pass (2 tests); output generation,
readback, dependency evidence, and explicit unknown/invalid request rejection
remain covered.

### 2026-10-25: cover identifiers and partial dates in the bilingual matrix

The matrix now roundtrips the T1 taxpayer and spouse tax-identifier fields in
English and French using values with leading zeroes. This checks the distinct
parent-scoped paths for repeated SIN/TTN/ITN field leaves and proves the read
contract preserves these values as strings. It also roundtrips T1 `MMDD`
month/day values and covers T2 line 082 blank/true/false radio states. Every
populated read asserts the public printed identifier and identifier kind,
localized descriptions, and bounding-box evidence; the temporary JSON report
retains those values. French T1 line 10130 remains included as a
review-required AcroForm-only field, distinct from an XFA dataset binding. The
matrix covers 20 T1/T2/T4 cases and passes `tests/test_roundtrip_matrix.py`.
The separate public-CLI regressions for generic T1, generic T2, and the local
PDF helper also pass together (4 cases), covering real-PDF intake/read/fill/
readback without an LLM.
After tightening date input, the mapped T2 roundtrip and complete writable T1
slice also pass through the public CLI in both languages (4 cases).
The matrix additionally queries each bilingual catalog contract and checks
localized form title/purpose, landing page, and the exact hash-pinned PDF URL.
The report also includes bilingual T1 and T2 rule counts; current runs require
each rule to retain localized source text and `written_only` logic status.
For each roundtrip field it also validates the request against the emitted
JSON Schema and confirms an invalid typed value and an unknown field ID are
rejected by that schema. Tightened date validation in the generated schema to
include the JSON Schema `date` format and constrained partial `MMDD` values to
real month/day combinations (with leap day supported); the matrix checks
`0229` accepted and `0230` rejected. The writer also now rejects compact
`YYYYMMDD` input, matching the documented normalized ISO format and generated
schema; a regression ensures rejection happens before output creation.

### 2026-10-25: roundtrip French T1 line 10130 through its native field

The bilingual type matrix previously omitted French Ontario T1 line 10130
because its XFA template explicitly has `bind match="none"`. The field still
has a localized decimal description, a unique exact AcroForm field path, and
one writable widget. Added it to the bilingual input/readback matrix without
changing its `candidate_acroform_only` review status; the test confirms the
explicit no-bind evidence and exact native path while roundtripping `725.50`.
`tests/test_roundtrip_matrix.py` passes. This is field-level native PDF
support, not an XFA binding or tax-semantic approval. The existing T1
256-writable-field CLI and PDF.js tests continue to provide the whole-slice
read/fill and rendered-appearance gates.

### 2026-10-25: match non-sequential native radio exports in T2

The T2 return's section 149 choice printed as option 4 was missing its widget
binding: XFA names it `Option4`, while the native PDF exposes three ordered
widgets whose `/Opt` values are `1`, `2`, and `4`. Generic intake and the
runtime now bind by a unique exact match between the XFA state value and the
native export value, retaining the verified widget order. The runtime
intersects each requested Boolean option with the possible native selections;
it accepts complete true/false vectors only when they identify exactly one
choice and rejects ambiguous or contradictory requests before writing. Intake
version 38 invalidates earlier candidate results that lacked the widget link.
The bilingual T2 CLI regression now runs intake → describe → blank read → fill
→ readback for all three section 149 choices, checks their widget boxes and
native `/V` plus `/AS` states, and verifies ambiguous requests create no PDF.
Generic intake tests passed (53 passed, 2 optional OCR checks skipped); the
bilingual T1 Schedule 3 binary-radio runtime test also passed.
The optional independent PDF.js gate confirms that options 1, 2, and 4 render
as the selected radio in both languages (2 cases covering all 6 states).
Chromium ran with temporary user-space Ubuntu libraries under `/tmp`; no
system packages were installed.
Fresh English and French T2 ingests now report zero XFA `OptionN` candidates
without a widget binding.
Hash-pinned bilingual fill requests are published at
`specs/examples/t2-section149-radio-fill.{en,fr}.json`; the documented manual
commands were run successfully, with filled PDFs and intake databases retained
under `build/manual-test/t2-radio-{en,fr}*`.
The T2 Schedule 525 CLI roundtrip now checks all returned candidates, ensuring
the requested fields match and the unfilled candidates remain blank; both
languages pass. The offline pinned T2 refresh completed with both language
rows current and zero pending refreshes. A subsequent full-catalog SQLite
`quick_check` stalled in an uninterruptible disk wait, so database-wide
integrity remains unverified in this run.

### 2026-10-25: exercise the local-PDF workflow on a T2 return

The README now gives a short path to inspect a local CRA PDF. Ran
`tools/inspect-local-pdf.sh` against the pinned English T2 return, identified
business-number candidate `xfa:00001` from its localized description and unique
widget binding, then filled `123456789` and read it back through the public
CLI. The generated SQLite catalog passes `quick_check` with no foreign-key
violations. Added a persistent helper-level regression for this intake,
description, geometry, fill, and readback path. The complete helper suite passes
(5 tests). The report and filled PDF from the manual run are under
`build/manual-test/local-pdf.eDd8QY4l/`.
The helper now uses project-local `uv run` rather than targeting whichever
virtualenv happens to be active; the full five-case suite passes after this
change.
The separate bilingual T1/T2 public-CLI gate also passes: the T2 ingest/describe/
fill/readback test and both English/French 5000-R mapped-field roundtrips (3
cases total).

### 2026-10-25: persist mapped purpose sources when reusing current PDFs

An offline T4FHSA replay with the existing bilingual purpose-source map selected
both already-current PDF intakes but failed to save the supporting purpose
rows. The harvester now persists and returns mapped purpose evidence on both
the reused-PDF and fresh-intake paths. Added an offline regression that performs
an initial intake, applies the hash-pinned source map without reprocessing the
PDFs, and checks both language rows through `describe-intake`. The full
`tests/test_harvest_index.py` suite passes (26 tests).
Applied the fix to the indexed SQLite catalog: English and French T4FHSA
supporting-purpose sources are present as review-required evidence; `quick_check`
is `ok` and there are no foreign-key violations.

### 2026-10-25: capture cross-reference directions as written-rule candidates

The generic PDF-rule matcher now recognizes English `See`, `Refer to`, and
`Consult` openings plus French `Voir`, `Consultez`, `Consulter`, and
`Reportez-vous`. These are stored with their source spans and geometry as
`review_required` / `text_only`; no tax meaning or target is approved. Added
bilingual synthetic coverage and a real T2 French privacy-reference case.
The focused rule-extraction, real-Schedule-97 continuation, and cache-version
tests pass (4 passed). Advancing the separately versioned PDF-rule method to
v11 required a pinned-corpus replay; the existing static-layout v10 coverage
snapshot remains valid for its own stage.
Twenty-five v11 replay batches completed all 2,480 pinned PDF intakes; the 54
no-PDF entries remain terminal. The final 80-entry batch reported zero pending
refreshes and zero forms deferred offline. A separate unbounded offline replay
confirmed all 2,480 PDF intakes current, all 54 no-PDF entries terminal, and
zero pending refreshes; the machine-readable result is recorded at
`specs/evidence/cra-index-pdf-rules-v11-coverage.json`. The two v11-specific
regression tests pass, and `PRAGMA integrity_check` returned `ok` for the
1.7 GB corpus database.

### 2026-10-25: align Schedule 349 date assertions in end-to-end checks

After the full offline index refresh, the bilingual operator smoke workflow
generated its complete retained sample artifact set, but the final verifier
still expected the Schedule 349 carryback and year-of-origin fields to be
`text`. Current bilingual extraction correctly classifies XFA candidates
`00027`, `00029`, `00031`, and `00048` as dates. Updated the smoke verifier for
the two represented date fields and corrected the Schedule 349/350 runtime
regression's expected types for all five date fields. The complete retained-
artifact verifier then passed across the bilingual sample set; the focused
Schedule 349/350 roundtrip passed all four form/language cases, and shell
syntax validation passed. The first full shell run exited nonzero at the
stale assertion; the generated PDFs and databases were retained at
`build/manual-test/sample-forms.ZOi4tXhR/` and independently verified after
the correction. A fresh rerun of the corrected
`tools/smoke-test-sample-forms.sh` then passed end to end, including its final
localized value, description, bounding-box, and SQLite integrity checks.
Artifacts are at `build/manual-test/sample-forms.Qazc9cMK/`.

### 2026-10-25: verify a generic static-cell overlay with PDF.js

The no-LLM `intake-pdf` → `fill-intake` path now has bilingual opt-in
text-layer and raster checks against the pinned 2025 English/French 5000-R
standard-print PDFs. It fills one review-only page-3 cell in each edition and
confirms the `100.00` text-layer item falls inside its own candidate rectangle.
Each PDF.js raster comparison found 133 changed pixels inside the target cell
and none outside. The check also matches the rendered output hash to
`fill-intake`'s reported hash. French plural `revenus` was previously typed as
unknown; the static type cue now recognizes it as decimal, with extractor
version v10 and a unit regression. The combined bilingual opt-in test passed
(2 passed); without the opt-in flag it skips as documented (2 skipped). See
`tests/test_pdfjs_render.py::test_manifest_free_5000r_static_cell_is_visible_in_pdfjs`
and `specs/evidence/cra-static-cell-runtime-5000r.md`. This verifies one
static cell per language and does not validate tax semantics or all outputs.

### 2026-10-25: refresh bilingual static intake and index latest-run history

French “Autres revenus” was incorrectly inferred as `unknown` because the
review-only static type cue matched singular `revenu` but not plural
`revenus`. The cue now handles localized plural money words, its extractor
version is v10, and tests cover both the phrase and bilingual public intake,
fill, readback, PDF.js text, and raster checks for 5000-R. The full pinned-index
cache initially contained 2,480 v9 static entries. After twenty-four completed
100-entry offline replay batches and a final 131-entry batch, all 2,480 PDF
sources have current static-layout v10 evidence, all 54 no-PDF index rows have terminal
outcomes, and no pinned index entries remain pending refresh. The final offline
batch processed exactly the 131 pending hashes; an unbounded offline replay
then skipped all 2,480 PDFs current at the time of that replay and reported 54
terminal no-PDF outcomes with zero pending. That pre-v11-rule replay's
machine-readable result is
`specs/evidence/cra-index-static-v10-coverage.json`. Each batch was selected
from the pinned CRA index inventory. The
index preflight also used a correlated latest-run query without an index, which
made reading the large stage history scale poorly. Added a `(sha256,
stage_run_id)` index and grouped latest-run query; a 4,000-row history test
verifies freshness semantics. Offline replay refreshed 5000-D1 English and
both 5000-R editions to v10. The complete indexed corpus refresh is finished.
After the refresh, the generic intake, offline harvester, and static discovery
regression suites passed together (92 passed, 2 optional OCR tests skipped in
377.84 seconds). This verifies pipeline and replay behavior; it does not turn
review-required generic candidates into approved semantic mappings. See
`tests/test_static_discovery.py`, `tests/test_generic_intake.py`,
`tests/test_pdfjs_render.py::test_manifest_free_5000r_static_cell_is_visible_in_pdfjs`,
and `build/cra-index-intake.sqlite`.

### 2026-10-25: bind Schedule 3 XFA radio options to exact widget geometry

Generic intake now maps the two `Line17905.RadioButtonGroup.OptionN` XFA
leaves to their separate native radio widgets when the exact parent path,
native option value, and `/Kids` order all agree. This makes both printed
choices' bounding boxes available in the bilingual Schedule 3 candidate
output. Although their XFA dataset remains unmapped, generic intake now reads
each option as `true`, `false`, or blank from the verified native radio group,
and fills either option while synchronizing `/V` and each widget's `/AS`.
Supplying contradictory Boolean values is rejected before output creation.
The extractor version was bumped to invalidate cached candidate records
without the geometry binding. Bilingual read/fill/readback and native-state
checks pass. See
`tests/test_generic_intake.py::test_real_t1_schedule3_option_numbers_are_separate_from_line_identifiers`.
The public CLI test also combines both radio-option writes with text, decimal,
and date fields in one request, then validates the read/fill result contracts:
`tests/test_generic_runtime.py::test_manifest_free_t1_schedule3_intake_fill_readback`.
The independent PDF.js renderer confirms all four option/state combinations in
English and French (8 cases):
`tests/test_pdfjs_render.py::test_manifest_free_t1_s3_line17905_radio_options_render`.

### 2026-10-25: enforce XFA text maximum lengths during generic fill

The generic XFA runtime now applies `max_length` from the extracted XFA
template to native-only and dataset-path writes, including the strictest
limit when fields share a dataset path. The English and French T2 Schedule 23
regressions each reject an overlength business-number cell before creating
output, then fill and read back a valid 15-character value. The selected XFA
path is chosen from extracted max-length and binding evidence. See
`tests/test_generic_intake.py::test_generic_xfa_max_length_is_enforced_before_writing`.

### 2026-10-25: re-run the four-adapter public intake smoke

The documented no-LLM smoke passes after the native-field constraint and
read-only changes. It covers direct CRA-page discovery into SQLite, XFA
read/fill, native AcroForm read/fill, and static-cell fill/readback (4 passed).
See `specs/testing-the-library.md`'s “Discover and structurally intake
arbitrary indexed PDFs” smoke command and its four referenced tests.

### 2026-10-25: preserve French field localization when source metadata is wrong

A wrong-language fixture now passes `source_language=en` for a French PDF. The
intake preserves both the supplied and detected document languages, while
clear French field labels still localize as French. This protects bilingual
normalization from a mistaken page-language hint without concealing the
metadata conflict. See
`tests/test_generic_intake.py::test_wrong_source_language_does_not_override_clear_french_field_evidence`.

### 2026-10-25: detect and protect read-only AcroForm fields

Generic AcroForm candidates now expose `open` versus `readOnly` status from
the native PDF field flags. The fill runtime independently checks the
hash-pinned PDF flags and rejects read-only fields before creating output.
AcroForm structure fingerprints also include field flags and maximum text
length, so templates with identical visible geometry but different write
constraints do not resolve as the same form.
This prevents callers from treating calculated/display-only controls as
writable merely because they have a text widget. See
`tests/test_generic_intake.py::test_readonly_acroform_candidate_is_described_and_not_filled`.

### 2026-10-25: preserve and enforce native text-field length limits

Generic AcroForm intake now stores each widget's maximum text length in SQLite
and exposes it in the machine-readable candidate description. The fill path
rejects values beyond that limit before creating an output PDF. The regression
also simulates an older database schema, checks the migration, reingests the
same PDF without duplicate catalog rows, and verifies a five-character
accented value roundtrips. The documented local-PDF helper also passes its
English/French T5007 intake/fill/readback cases (2 passed). See
`tests/test_generic_intake.py::test_acroform_max_length_is_exposed_and_checked_before_writing`.

### 2026-10-25: reject corrupt and encrypted generic PDF inputs cleanly

Generic intake now has regression coverage for malformed and password-protected
PDFs. Both are recorded as failed runs with their source hash, without creating
an `intake_documents` row or treating the artifact as current; the database
remains structurally valid. The malformed-PDF case asserts the exact parser
error type, and the encrypted-PDF case asserts the password-protection error.
See `tests/test_generic_intake.py::test_first_pdf_parse_failure_is_recorded_without_a_document_row`
and `tests/test_generic_intake.py::test_encrypted_pdf_is_recorded_as_failed_without_promoting_document`.

### 2026-10-25: recover an intake after a failed transactional rerun

The injected-failure test now retries the same PDF after a failed re-ingest.
It verifies that the prior snapshot survives the failure, the next stage run
restores the requested metadata, no duplicate page or candidate rows appear,
and the latest coverage state returns to review-required rather than failed.
This exercises interrupted-work recovery at the generic intake transaction
boundary. See `tests/test_generic_intake.py::test_failed_same_pdf_reingest_rolls_back_previous_catalog_snapshot`.

### 2026-10-25: invalidate intake results from extractor version 35

The generic intake cache now treats version-35 stage results as stale after
the latest bilingual type-inference and candidate-output changes. A regression
test verifies that the hash cache accepts the current stage result and rejects
the previous extractor version, while existing localization and re-ingest
tests continue to check the affected candidate metadata. See
`tests/test_generic_intake.py::test_prior_generic_intake_version_is_not_reused_as_current`
and `tests/test_harvest_index.py::test_offline_harvest_replays_stale_extractor_from_hash_pinned_artifacts`.

### 2026-10-24: preserve offline purpose replay when a PDF intake is reused

A broad regression run exposed a Schedule 525 failure after invalidating its
landing-evidence cache: the harvester reused the stored PDF intake, then tried
to inspect an unset local `pdf_path` while rebuilding the purpose candidate.
Reused records now recover a SHA-256-verified path from the local artifact
cache or the intake record's source path. The purpose extractor can also
rebuild first-page instructions from persisted page text when the PDF file is
unavailable, while XFA-template extraction still requires the artifact. The
bilingual Schedule 525 offline replay, Schedule 75 XFA-purpose regression,
and all 28 harvester tests pass. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule525_form_id_intake_fill_readback`,
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule75_recovers_purpose_from_xfa_template`,
`tests/test_pdf_purpose_extraction.py::test_page_text_purpose_replay_does_not_require_a_local_pdf_path`,
and `tests/test_harvest_index.py`.

### 2026-10-24: roundtrip Schedule 6 disposition rows and no-bind totals

T2 Schedule 6 now has bilingual, manifest-free intake/fill/readback coverage
for a share-disposition row, including share count, corporation/class names,
acquisition date, proceeds, adjusted cost base, expenses, and gain/loss, plus
the explicit no-bind capital-gain/loss summary fields on page 4. The regression
checks types, localized printed references, widget paths and page boxes, blank
reads, exact PDF readback, and SQLite integrity. It demonstrates that unique
native widget paths can support I/O even where the XFA dataset declares no
binding. Amounts are supplied test data; no capital-gain formula or tax rule
is executed. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule6_disposition_table_and_capital_gain_roundtrip`
and `specs/examples/t2sch6-generic-fill.{en,fr}.json`. Independent PDF.js
appearance checks pass for all 14 selected values in both languages via
`tests/test_pdfjs_render.py::test_manifest_free_t2_schedule6_fields_render_bilingually`.
The generic regression also verifies that the printed use/eligibility
instruction persists as English/French review-required rule text with page and
span geometry, while logic remains `text_only`. It also checks the printed
destination reference from Amount R to Schedule 1 line 113 and its candidate
same-document field match; both relation and target remain explicitly
unresolved and review-required. The expanded full bilingual smoke workflow
passed with Schedule 6 at `build/manual-test/sample-forms.MzayTM5S/`.

### 2026-10-24: roundtrip a repeated reserve table through generic Schedule 13 intake

T2 Schedule 13 now has a bilingual manifest-free CLI regression for its
corporation identity and reserve continuity tables. It fills row 1 and row 6,
their opening and closing balances, total lines 008/010, and the doubtful-debt
reserve lines 110/120. The test asserts review-required type candidates,
localized printed-line descriptions, unique native-widget paths and page
geometry, blank reads, fill/readback, and SQLite integrity. Hash-pinned
requests and the operator smoke workflow cover both editions. This verifies
data I/O only; the schedule's reserve calculations remain text-only. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule13_reserve_table_roundtrip`
and `specs/examples/t2sch13-generic-fill.{en,fr}.json`. The full bilingual
sample smoke workflow passed with this addition at
`build/manual-test/sample-forms.yrad5iIT/`.

### 2026-10-24: verify purpose coverage across the pinned bilingual T2 index

The generic purpose fallback now handles conditional instructions, explicit
“complete this schedule” and “for use by” notices, French equivalents, and
English dynamic XFA forms whose visible page text is only a viewer placeholder.
The pinned-index audit verifies the PDF SHA-256 for all 218 files across 109
bilingual form families and confirms every language edition has a localized
purpose candidate. Schedule 75 exercises the XFA template XML fallback through
manifest-free index discovery, normalized SQLite landing evidence, and the
public CLI. This establishes broad purpose coverage; it does not claim that all
fields or rules in these forms are mapped. See
`tests/test_pdf_purpose_extraction.py::test_all_pinned_t2_indexed_pdfs_have_hash_verified_purpose_coverage`
and `tests/test_generic_runtime.py::test_manifest_free_t2_schedule75_recovers_purpose_from_xfa_template`.

### 2026-10-24: normalize a stale English line prefix in Schedule 385 French

Schedule 385 exposed a bilingual metadata defect: its French XFA tooltip for
line 105 begins with English “Line 105.” even though the printed PDF and the
rest of the tooltip are French. Generic candidate localization now translates
only that leading line prefix when the label is otherwise classified French,
and records `localized_line_prefix_over_xfa_label_v1` as the description
method. A unit assertion and the bilingual Schedule 385 public-CLI test protect
the correction while checking the ten-year credit expiry, unused-credit
rollforward, page geometry, PDF fill/readback, and SQLite integrity. See
`tests/test_generic_intake.py::test_bilingual_pdf_fields_are_localized_from_field_text_without_language_hint`
and `tests/test_generic_runtime.py::test_manifest_free_t2_schedule385_odour_credit_carryforward_roundtrip`.

### 2026-10-24: roundtrip Manitoba Schedule 383's tax calculation

T2 Schedule 383 now has a bilingual no-LLM CLI regression for its one-page
Manitoba calculation: identity, federal T2 income lines, provincial income
apportionment, the higher-rate tax, credit-union deduction, and final
pre-credit tax. The regression checks the localized purpose and selected
descriptions, identifier/date/decimal types, unique widget geometry, blank
reads, PDF fill/readback, and SQLite integrity. As with the other generic
paths, the test confirms data I/O rather than evaluating the printed tax
formulas. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule383_manitoba_tax_calculation_roundtrip`
and `specs/examples/t2sch383-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip the four-page Schedule 384 incentive tables

T2 Schedule 384 now has a bilingual generic CLI regression covering corporation
identity, row 1 and row 5 in several five-row hiring-incentive tables across
four pages, section totals, and final line 622. The slices include youth,
co-op student, apprentice, high-school apprentice, and journeyperson fields.
The test verifies localized labels and purpose provenance, text/decimal
candidate types, explicit no-bind numeric fields, unique widget paths, page
boxes, blank reads, fill/readback, and SQLite integrity. The rule amounts stay
user-provided; this does not calculate the tax credits. Requests and the sample
smoke workflow cover both editions. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule384_four_page_work_experience_tables_roundtrip`
and `specs/examples/t2sch384-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip Schedule 380's three-page R&D credit

T2 Schedule 380 now has a bilingual manifest-free CLI regression covering
corporation identity, current-year eligible expenditures, the renunciation
and non-refundable-credit path, three-year carryback dates and amounts, the
first and twentieth rows of the 20-year carryforward schedule, and refundable
credit calculations on page 3. It verifies localized purpose and selected
field descriptions, types, unique widget paths and page boxes, blank reads,
PDF fill/readback, and SQLite integrity. All numeric candidates remain
review-required, including the explicit no-bind fields; printed tax formulas
are not executed. Requests and the sample smoke workflow cover both languages.
See `tests/test_generic_runtime.py::test_manifest_free_t2_schedule380_three_page_rd_credit_roundtrip`
and `specs/examples/t2sch380-generic-fill.{en,fr}.json`.

### 2026-10-24: read PDF purpose when Schedule 367 landing pages omit it

T2 Schedule 367's CRA index landing pages have no purpose candidate, while its
fillable PDF contains explicit bilingual claim instructions. The generic
harvest path now has a pinned E2E proving it recovers that purpose from page 1,
then maps and roundtrips corporation identity, current and unused credit,
credit claimed, three prior-year carryback entries, and first/oldest-year
carryforward rows across both pages. The test checks localized labels, value
types, widget page/bounding-box evidence, blank reads, fill/readback, and SQLite
integrity. Candidate values remain review-required and no printed arithmetic
is executed. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule367_credit_carryback_and_balance_roundtrip`
and `specs/examples/t2sch367-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip Schedule 366 provincial tax calculation fields

T2 Schedule 366 now has a bilingual manifest-free generic CLI test for its
single-page New Brunswick tax calculation. The selected fields include
corporation identity, T2 return lines 400/405/410/415/515, repeated 1D/1E
instances, intermediate 1F/1G/1H/1J/1K amounts, taxable-income apportionment,
and lower/higher-rate tax through line 2C. The test verifies localized field
descriptions and purpose provenance, candidate types, unique widget bindings,
bounding boxes, blank reads, fill/readback, and SQLite integrity. Numeric
controls with explicit no-bind evidence remain review-required candidates;
this slice does not execute the printed tax formulas. Hash-pinned requests and
the bilingual smoke workflow cover both languages. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule366_tax_calculation_roundtrip`
and `specs/examples/t2sch366-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip a three-page R&D credit schedule

T2 Schedule 360 now has a bilingual generic CLI slice across all three pages:
corporation identity and tax year, current-year R&D amounts, two rows of the
property-acquisition table, the final row of the transferee-credit table, and
the total recapture amount. The test verifies language-specific candidate IDs,
localized source descriptions, no-bind numeric controls, widget page geometry,
blank read, PDF fill/readback, purpose provenance, and SQLite integrity. The
purpose extractor also recognizes French CRA bullets that begin with a
standalone bullet followed by “Remplissez cette annexe.” See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule360_three_page_rd_credit_roundtrip`,
`tests/test_pdf_purpose_extraction.py::test_pdf_purpose_extractor_accepts_standalone_french_schedule_bullet`,
`tests/test_pdf_purpose_extraction.py::test_t2sch360_french_pdf_purpose_fallback_reads_standalone_bullet`,
and `specs/examples/t2sch360-generic-fill.{en,fr}.json`.

### 2026-10-24: reuse carryback/carryforward extraction for Schedule 350

The Schedule 349 bilingual date, credit, and carryforward roundtrip now also
runs against Schedule 350, its adjacent Nova Scotia venture-capital credit
form. Both editions exercise the same 21 selected values across two pages,
while form-specific credit descriptions and transfer line 563 are checked
against their own source labels. The regression also covers Schedule 350's
distinct English carryback and carryforward label wording. Both form families
remain review-required generic candidates. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule349_350_credit_carryback_and_carryforward_roundtrip`
and `specs/examples/t2sch350-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip Schedule 349 credit carryback dates and carryforward years

Schedule 349 now has a bilingual manifest-free CLI regression covering
corporation identity, tax-year dates, certificate rows 1 and 5, current-year
credit, three prior-year carryback dates and amounts, and the current-year
carryforward total on page 2. The test verifies localized descriptions,
identifier/text distinctions, candidate geometry, purpose provenance, blank
read, fill/readback, and SQLite integrity. It also expands purpose extraction
to first-page credit-eligibility bullets beginning “You can claim” and
“Vous pouvez demander.” The pinned requests, sample smoke workflow, and testing
guide cover both languages. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule349_350_credit_carryback_and_carryforward_roundtrip`,
`tests/test_pdf_purpose_extraction.py::test_pdf_purpose_extractor_accepts_leading_credit_eligibility_bullets`,
and `specs/examples/t2sch349-generic-fill.{en,fr}.json`.

### 2026-10-24: map Schedule 353 related-corporation allocation rows

Schedule 353 adds a bilingual generic roundtrip for its 12-row agreement table:
corporation name, business number, and basic-capital-deduction allocation,
plus line 410 total. Row 1 and row 12 exercise header reuse through the full
table; amount controls use explicit no-bind evidence and unique native widgets.
The test checks PDF-derived purpose, localized column descriptions, types,
geometry, blank read, write/readback, and SQLite integrity. Requests and the
sample smoke workflow cover both languages. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule353_related_corporation_table_roundtrip`
and `specs/examples/t2sch353-generic-fill.{en,fr}.json`.

### 2026-10-24: fill no-bind numeric fields on T2 Schedule 352

The bilingual manifest-free Schedule 352 path now covers corporation identity
and six numeric controls whose XFA datasets are explicitly no-bind but whose
native PDF widgets map uniquely. The end-to-end CLI test checks purpose and
localized descriptions, numeric types, review status, geometry, blank read,
PDF fill/readback, and SQLite integrity. Requests and persistent smoke checks
cover both languages. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule352_no_bind_financial_institution_tax_roundtrip`
and `specs/examples/t2sch352-generic-fill.{en,fr}.json`.

### 2026-10-24: extend the generic certificate-table path to Schedule 351

Schedule 351 has a reviewed 42-field catalog mapping; a separate bilingual
no-LLM generic CLI test now exercises raw form-ID selection, blank reads,
filling, readback, and SQLite persistence. It fills corporation identity,
certificate rows 1 and 19, and line 300, and verifies localized descriptions,
identifier/decimal types, leading-zero preservation, bounding boxes, and
purpose evidence. Generic candidates remain review-required. The sample smoke
workflow and testing guide include this path. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule351_certificate_table_roundtrip`
and `specs/examples/t2sch351-generic-fill.{en,fr}.json`.

### 2026-10-24: run Schedule 348 through generic intake without its reviewed manifest

Schedule 348 already had a reviewed catalog-backed 42-field contract. A new
manifest-free public-CLI regression also exercises the generic pipeline from
CRA index selection through blank read, fill, readback, and SQLite persistence.
It fills corporation identity, certificate rows 1 and 19, and line 300 in both
languages, checking localized source descriptions, identifier/decimal types,
leading-zero preservation, widget geometry, and localized purpose evidence.
The generic candidates remain review-required; this adds independent evidence
that the generic path handles a larger repeated certificate table. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule348_certificate_table_roundtrip`
and `specs/examples/t2sch348-generic-fill.{en,fr}.json`.

### 2026-10-24: infer headers when repeated XFA tables start at Row2

Schedule 347's first certificate row is XFA `Row2`; rows 9–26 expose only
generic `Cell1`/`Cell2` controls. The table-header heuristic used to seed only
from `Row1`, leaving most rows without descriptions. Extractor contract v33
now seeds each table column from the first geometrically supported row and
reuses that localized header across later rows. The bilingual no-LLM CLI test
fills certificate identifiers and amounts at rows 2, 9, and 26, verifies the
PDF-sourced purpose bullet and leading-zero readback, and checks widget boxes
and SQLite integrity. The sample smoke workflow includes the schedule. See
`tests/test_generic_intake.py::test_xfa_table_header_map_seeds_from_first_available_row`,
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule347_certificate_rows_roundtrip`,
and `specs/examples/t2sch347-generic-fill.{en,fr}.json`.

### 2026-10-24: fill Schedule 340 calculation tables with explicit no-bind controls

T2 Schedule 340's `tblCalulation1` XFA tables use numeric controls with
explicit no-bind dataset evidence. The v32 generic intake path recognizes the
table subform, reuses localized column headings, and binds each value only to
its unique native PDF widget. A bilingual public-CLI regression now fills
rows 1 and 5 of the page-2 and page-3 tables and verifies localized
descriptions, decimal candidate types, blank reads, exact PDF readback,
bounding boxes, and SQLite integrity. All candidates remain review-required;
this verifies a field-level input/output slice, not whole-form completeness.
The sample smoke workflow and testing guide now include Schedule 340. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule340_no_bind_calculation_tables_roundtrip`
and `specs/examples/t2sch340-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip identity and tax-credit amounts on Schedule 341

The bilingual one-page T2 Schedule 341 now has a manifest-free public-CLI
regression for corporation name, business number, and line 400/428 decimal
inputs. English line 428 uses an explicit no-bind control; French has a
unique-name dataset candidate. Both fill routes complete via unique native
widgets, and the test checks localized title/purpose/descriptions, blank reads,
exact readback, geometry, and SQLite integrity. The smoke workflow and testing
guide include the schedule. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule341_identity_and_amount_roundtrip`
and `specs/examples/t2sch341-generic-fill.{en,fr}.json`.

### 2026-10-24: cover localized repeated-table paths on Schedule 346

T2 Schedule 346 provides a bilingual table layout variation: English paths use
`RowN.CellN`, while French uses `RangéeN.Cellule_N` (with a mixed `Row3`
variant). A manifest-free public-CLI regression fills corporation identity,
rows 1 and 3 of the four-column table, and its Part 2 totals. It verifies
localized descriptions, blank reads, decimal types, exact PDF readback,
bounding boxes, and SQLite integrity. The generic runtime and sample smoke
workflow now include the schedule. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule346_localized_table_roundtrip`
and `specs/examples/t2sch346-generic-fill.{en,fr}.json`.

### 2026-10-24: roundtrip table fields across multiple PDF pages

T2 Schedule 430 has six five-column tables across three PDF pages. Each table
has a separate XFA path and its own localized A1–A6 headings. The bilingual
public-CLI regression fills rows 1 and 4 in the first table and in the final
table on page 3, exercising 20 text/decimal candidates. It checks separate
table descriptions, blank reads, exact fill/readback, widget geometry, and
SQLite integrity (2 focused cases pass). The expanded bilingual smoke
workflow passes with artifacts in `build/manual-test/sample-forms.TvOk9UQW/`;
it checks the new values, localized headings, boxes, and database integrity.
Shell syntax, Python compilation, and `uv lock --check` pass. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule430_multi_page_tables_roundtrip`,
`specs/examples/t2sch430-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: combine table headings with business-number formats

T2 Schedule 306's 12-row related-corporation table combines printed name,
business-number, and capital-allocation headings with XFA fields whose native
format specifies the business-number pattern. Generic intake extracts the
localized description for each column, and the existing label-plus-format
heuristic identifies the business number while retaining decimal allocation
types. The bilingual public-CLI regression fills rows 1 and 12, checks blank
read, exact PDF readback, candidate types, widget geometry, and SQLite
integrity (2 focused cases pass). The expanded bilingual sample smoke
workflow passes with artifacts in `build/manual-test/sample-forms.Xo22IlTX/`;
it verifies the added values, headers, widget geometry, and SQLite integrity.
Shell syntax, Python compilation, and `uv lock --check` pass. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule306_related_group_allocation_roundtrip`,
`specs/examples/t2sch306-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: parse localized French XFA table paths

T2 Schedule 303 exposes an XFA localization variant: its English repeated
fields use `RowN.CellN`, while French uses `RangéeN.CelluleN` and tooltip
labels `Cellule1`/`Cellule2`. The editions also have different table lengths
(English rows 2–6, French rows 1–4), so each language needs its own final-row
candidate IDs. Generic table parsing now accepts both path and label forms.
Printed “tax credit receipt number” / “numéro du reçu” headings classify text
receipt fields as identifiers via `xfa_receipt_number_label_v1`; amounts stay
decimal. Extractor contract is v31. The bilingual public-CLI regression fills
the first and last table rows using each edition's actual row count, checking
purpose, descriptions, type methods, blank read, exact fill/readback, geometry,
and SQLite integrity (2 focused cases pass). The sample smoke workflow and
operator guide now include Schedule 303. The full generic-intake suite passes
(39 passed, 1 skipped), the full generic-runtime suite passes (65 passed), and
the expanded bilingual sample workflow passes with artifacts in
`build/manual-test/sample-forms.ALDBy11N/`. Shell syntax, Python compilation,
and `uv lock --check` also pass. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule303_french_xfa_table_path_roundtrip`,
`specs/examples/t2sch303-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: preserve certificate numbers as identifiers

T2 Schedule 302 has 19 certificate-number and tax-credit amount pairs. Its
printed English heading contains the CRA PDF typo “Certficate number”; the
French heading is “Numéro du certificat.” Generic table extraction already
reused both localized headings, but the text input candidates remained typed
as generic text. Intake now infers identifier type from those specific
certificate-number headings and records the method as
`xfa_certificate_number_label_v1`; the extractor contract is v29. The
bilingual public-CLI regression fills corporation identity, certificate IDs,
and decimal amounts in rows 1 and 19, verifying blank read, exact PDF
readback, geometry, and database integrity (2 focused cases pass). The same
heading-based identifier inference also applies to Schedule 432, so its
generic candidate tests now expect identifier type while its roundtrip still
preserves values (Schedule 302 and Schedule 432 focused cases: 4 passed). The
full generic-intake suite passes (39 passed, 1 skipped). The full generic
runtime run had 61 passes and two stale Schedule 432 type expectations; those
four Schedule 302/432 bilingual cases now pass after correcting the shared
type expectation. The expanded bilingual smoke workflow passes, including
Schedule 302 values, inferred types, headers, widget geometry, and SQLite
integrity; artifacts are in `build/manual-test/sample-forms.Z5SWGTus/`.
Shell syntax, Python compilation, and `uv lock --check` pass. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule302_certificate_table_roundtrip`,
`specs/examples/t2sch302-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: extend generic table roundtrip to a three-column trust schedule

T2 Schedule 22 has a 15-row, three-column table of non-resident discretionary
trusts. Its `Table.RowN.CellN` XFA cells reuse three printed headings across
all rows. The bilingual manifest-free CLI regression fills corporation
identity and rows 1 and 15, then checks localized headers, blank reads, exact
PDF readback, widget geometry, and SQLite integrity. The first and last row
headers are reused accurately in both languages (2 focused cases pass); no
extractor changes were needed. The sample smoke workflow now checks these
values, headers, and databases as well; the complete bilingual workflow passes
with artifacts in `build/manual-test/sample-forms.8ZshEyh9/`. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule22_three_column_trust_table_roundtrip`,
`specs/examples/t2sch22-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: infer wrapped headings in numbered XFA tables

T2 Schedule 19 exposed two assumptions in generic repeated-cell extraction:
table subform names may include a numeric suffix (`Table1`), and a wrapped
second header line can sit closer to the widget than the first. Intake now
accepts numbered table names and retains nearby wrapped text while filtering
standalone numeric line/box numbers from the description. Schedule 19's
percentage fields also use explicit no-bind XFA nodes with unique native PDF
widgets; the constrained native-field reader/writer now supports percentage
values alongside text, decimals, identifiers, and dates. The bilingual
Schedule 19 public-CLI E2E covers the corporation identity, share classes and
percentage fields in rows 1 and 22, blank reads, exact fill/readback, localized
headers, bounding boxes, and SQLite integrity. Candidates remain
review-required. Extractor contract is v28. Validation passes: the focused
Schedule 19/Schedule 44 table roundtrips pass (4 cases), the full generic-intake
suite passes (39 passed, 1 skipped), and the full generic-runtime suite passes
(59 passed). The complete bilingual smoke workflow now asserts Schedule 19's
values, headers, geometry, and SQLite integrity alongside the existing sample
forms; it passes with artifacts in `build/manual-test/sample-forms.I50W43xM/`.
Shell syntax, Python compilation, and `uv lock --check` also pass. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule19_numbered_table_header_roundtrip`,
`specs/examples/t2sch19-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: infer non-resident payment codes from table headings

T2 Schedule 29 exposes a 13-row payments table with generic XFA `CellN`
labels. Generic intake now includes a punctuation-only header span when it is
inside the matched cell, preserving the French payment-code heading's closing
parenthesis. A numeric column labeled “Payment code” / “Code de paiement” is
typed as an identifier; amount columns remain decimals. The extractor
contract is v25. Focused heuristic, Schedule 29, and Schedule 101 regressions
pass (6 passed); the full generic-intake suite passes (41 passed, 1 skipped)
and the full generic-runtime suite passes (57 passed). The bilingual
public-CLI test covers CRA-index discovery,
localized purpose and headers, leading-zero payment-code readback, amounts in
rows 1 and 13, blank reads, geometry, and SQLite integrity. The smoke workflow
and operator guide now include Schedule 29; the complete bilingual sample
workflow passes with artifacts in `build/manual-test/sample-forms.OsXQPv8N/`.
See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule29_payment_codes_and_amounts`,
`specs/examples/t2sch29-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: extend generic table I/O to T2 Schedule 44

T2 Schedule 44 uses a 22-row table whose generic XFA cells represent
transferor names, business numbers, and transfer dates. The bilingual
manifest-free public-CLI regression confirms table-header descriptions and
row numbers for rows 1 and 22, preserves leading-zero business numbers and ISO
dates, and checks blank read, exact fill/readback, widget geometry, and SQLite
integrity. It passes in both languages (2 passed). The smoke workflow and
testing guide now include this schedule. The full bilingual sample workflow
also passes with Schedule 44 included; artifacts are in
`build/manual-test/sample-forms.ZRfgvPIm/`. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule44_repeated_transfer_table_roundtrip`,
`specs/examples/t2sch44-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: preserve full text in inferred table headers

T2 Schedule 9 uses generic cells across 14 rows and has multi-span headers such
as “Business number (see note 1).” Header extraction now retains punctuation-
only spans and joins adjacent positioned text before reusing the first-row
header by table path and column. The intake extractor contract is v24. A
bilingual no-LLM public-CLI regression fills corporation identity, names in
rows 1 and 14, and the row-14 book value; it checks full localized header text,
blank reads, exact fill/readback, widget geometry, and SQLite integrity. The
focused Schedule 9 and table-heuristic tests pass (3 passed); the full
generic-intake suite passes (41 passed, 1 skipped), and the full
generic-runtime suite passes (53 passed). The one-command bilingual sample
workflow passes with Schedule 9 included; artifacts are in
`build/manual-test/sample-forms.pRYS7pTD/`. The testing guide documents the
form. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule9_header_text_preserves_punctuation`,
`specs/examples/t2sch9-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: reuse table headers across long generic XFA schedules

The existing catalog contains generic `CellN` XFA labels in dozens of T2
forms. T2 Schedule 14 exposed a gap in the initial header inference: its
15-row `AllocationTable` only labels the first rows near the printed headers.
Intake now records each first-row header by full table path and column, then
reuses it for generic cells in later rows of that same table, preserving each
row number and localized `row`/`ligne` wording. The extractor contract is v23.
The bilingual no-LLM public-CLI test verifies the corporation identity,
recipient names in rows 1 and 13, a row-13 amount, localized descriptions,
blank reads, exact fill/readback, geometry, and SQLite integrity. The focused
Schedule 11/Schedule 14 regressions and path guards pass (5 passed); the
generic-intake suite passes (43 passed, 1 skipped) and the full generic-runtime
suite passes (51 passed). The one-command bilingual operator workflow passes
with Schedule 14 included; artifacts are in
`build/manual-test/sample-forms.aAMAGK2O/`. The testing guide now documents
both forms. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule14_reuses_headers_across_long_table`,
`specs/examples/t2sch14-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: recover localized table headers for generic XFA cells

T2 Schedule 11 has 90 XFA fields, but its repeated table cells are labeled
only `Cell1`–`Cell5`; the printed column headers supply the missing
descriptions. Generic intake now uses a guarded geometry heuristic for fields
whose XFA path is `Table.RowN.CellN`, requiring a unique native widget and a
nearby preceding header aligned to that widget's horizontal center. It records
the matched localized header plus row number as a description candidate and
leaves the field review-required. The intake extractor contract is v21 so
cached candidate descriptions are refreshed. The bilingual public-CLI
regression covers CRA-index selection, localized purpose/header text,
leading-zero business-number preservation, identity and table-cell typing,
blank read, fill/readback, widget geometry, and SQLite integrity. The focused
regression passes in both languages; generic intake tests pass (41 passed, 1
skipped), and the full generic runtime suite passes (49 passed). The one-command
sample workflow includes both Schedule 11 editions and passes across its full
bilingual set; artifacts are in `build/manual-test/sample-forms.oGRY27ml/`.
No tax meaning or rule logic is inferred from the table header. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule11_table_header_fill_readback`,
`tests/test_generic_intake.py::test_xfa_generic_cell_label_uses_only_aligned_table_header`,
`specs/examples/t2sch11-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: add generic bilingual T2 Schedule 101 field-code I/O

The manifest-free T2 Schedule 101 run now classifies numeric cells under the
printed “Field code” / “Code de zone” column as identifiers, while amount cells
remain decimals. The extractor version is v20 so cached candidates are marked
stale and re-extracted. A bilingual public-CLI regression covers CRA-index
discovery, localized purpose and descriptions, geometry, blank reads, a GIFI
code and amount fill, exact PDF readback, and SQLite integrity. The operator
smoke workflow now includes this form and passed end to end; artifacts are at
`build/manual-test/sample-forms.RVpzRy9i/`. The focused Schedule 101 regression
passes in English and French. The mapped candidates remain review-required;
the schedule's many blank rows do not acquire GIFI semantics without a
specific code mapping. See `tests/test_generic_runtime.py::test_manifest_free_t2_schedule101_field_code_and_amount_roundtrip`,
`tests/test_generic_intake.py::test_xfa_table_code_columns_are_identifiers_in_both_languages`,
and `specs/testing-the-library.md`. Independent PDF.js rendering confirms all
four filled controls are visible (`2 passed`). The extractor suite passes
(`38 passed, 1 skipped`). The runtime suite had 46 passes and one failure from
a stale duplicate JSON Schema under `specs/schemas`; the copies are now synced,
and the failing schema-contract test passes on rerun with the Schedule 101
regressions (`4 passed`).

### 2026-10-24: verify generic Schedule 3 shared-choice rendering in PDF.js

Added an independent PDF.js appearance regression for manifest-free filling of
T1 Schedule 3 line 17900 option 3. It intakes each localized CRA PDF, fills
candidate `xfa:00015`, and checks that the third native widget appears selected.
The bilingual renderer test passes (`2 passed`) with the staged Chromium
libraries. This complements the public-CLI smoke readback and native `/V`/`/AS`
checks; it does not promote the ambiguous enum candidate to reviewed semantics.
See `tests/test_pdfjs_render.py::test_manifest_free_t1_s3_line17900_option3_renders_selected_widget`
and `specs/testing-the-library.md`.

### 2026-10-24: run the shared-choice group through the operator smoke workflow

Added T1 Schedule 3 line 17900 option 3 to both bilingual generic fill
requests and CLI readbacks. This puts a shared XFA selection with three native
checkbox widgets into the same one-command workflow as the independent line
17906 multi-select group. `tools/smoke-test-sample-forms.sh` passed across the
bilingual T1/T2 sample set, including descriptions, bounding boxes, readback,
and SQLite integrity. Artifacts and JSON reports are in
`build/manual-test/sample-forms.Aj7rldne/`. The focused generic Schedule 3
and Schedule 524 regressions also pass (3 cases). Option 1 remains enum/review
only and option 2 remains rejected for its colliding raw XFA state.

### 2026-10-24: disambiguate T2202 Box 15 copies with form-branch evidence

French T2202 duplicates the same tooltip on both certificate copies for the
three filer-account segments. The native-field fallback now preserves the
`Part1_form`/`Part2_form` branch when matching identical leaves and tooltips,
allowing each XFA instance to map to its corresponding PDF widget without
guessing from tooltip text. Bilingual requests now fill all Box 15 segments;
the T2202 runtime and PDF.js regressions pass (`2` cases each). Protected copy
values are verified while independent writes to protected copies remain
rejected. The full sample smoke workflow passes with the added fields; artifacts
are in `build/manual-test/sample-forms.RqShXKg2/`.

### 2026-10-24: roundtrip T2202 first-session dates through both certificates

Extended the bilingual T2202 example requests and end-to-end regression to
fill Boxes 19 and 20 for the first session using the PDF's four-digit YYMM
mask, then read them from both printed certificate copies. The operator smoke
request and expected readback now include the SIN and dates. Shared XFA paths
are now eligible for repeated digit-only identifiers only when each copy has
one exact native field with a matching leaf; the T2202 regression confirms Box
17 and Boxes 19/20 fill and read back through both certificates. A malformed
non-digit mask remains unsupported. T2202 plus shared-path T5008, T5, and T4
focused runtime regressions pass (`5 passed`). The PDF.js value/geometry check
passes for both certificates when run with staged Chromium libraries;
protected-copy form controls remain hidden in the DOM while their values match.
The complete bilingual sample workflow passes after the request and mirror
updates; artifacts are in `build/manual-test/sample-forms.NMjctLc3/`.

### 2026-10-24: bind XFA controls when PDF layout paths add wrapper subforms

Generic intake now uses a constrained fallback when a CRA PDF's native
AcroForm path includes layout wrappers absent from its XFA SOM path. It
requires both a unique final field name and an exact localized accessible
tooltip match before associating native widgets. The bilingual T2202 regression
verifies geometry for the SIN and session-date fields; it also verifies that
duplicated French filer-account tooltips remain ambiguous and unbound. Intake
extractor contract version is v19. The generic-intake suite passes (`37 passed,
1 skipped`) and the full generic-runtime suite passes (`45 passed`).

### 2026-10-24: persist transfer line destinations from T2202 instructions

Generic PDF rule extraction now retains destination references even when the
text begins mid-sentence, such as “on line 32400” and “or line 59090”. The
bilingual T2202 end-to-end test verifies federal lines 32400/36000 and
provincial/territorial lines 58600/59090 in English and French, each with
unresolved destination roles, source spans, and review-required status. These
remain written evidence and do not become calculations or validated tax
relationships. The PDF rule extractor contract is v10. The T2202 regression
passes in both languages, and the generic-intake suite passes (`37 passed,
1 skipped`).

### 2026-10-24: preserve wrapped instructions across bilingual PDF columns

The PDF rule extractor now searches earlier open paragraphs on the same page
when a wrapped line appears after text from the neighboring language column.
This prevents side-by-side French text from interrupting an English paragraph,
and vice versa. It also recognizes English “fill out this area” instructions.
The T2202 regression now verifies complete English/French Schedule 11 guidance
and student enrollment/tuition-transfer conditions with their original PDF
spans, bounding boxes, and review-only status. The extractor contract is v9.
The T2202 E2E test passes in both languages; the generic-intake suite passes
(`37 passed, 1 skipped`).

### 2026-10-24: add the T2202 tuition certificate to generic T1 inputs

Pinned the official English/French CRA T2202 landing pages and 2025 fillable
PDFs using the forms-index titles, localized purpose candidates, and individual
content hashes. The CRA-index-driven generic path now discovers all 85 XFA
candidates and exercises student year, institution, program, student number,
session months, and eligible tuition in both languages. The regression checks
localized labels and box references, widget geometry, blank reads, exact
fill/readback, SQLite integrity, and the second printed certificate copy's
shared values. The complete bilingual sample smoke workflow passed with T2202
included at `build/manual-test/sample-forms.SgXgvGXA/`.
All mappings remain review-required; tuition-credit calculations and XML filing
are not inferred. The PDF.js regression covers both copies and passes when run
with staged Chromium libraries; it verifies the primary controls are visible
and protected-copy values match even though their controls are hidden.
See `data/sources/t1-inputs/t2202/`,
`specs/examples/t2202-generic-fill.{en,fr}.json`, and
`tests/test_generic_runtime.py::test_manifest_free_t2202_bilingual_student_tuition_certificate_roundtrip`.

### 2026-10-24: retain obligation-style PDF instructions as rule evidence

The shared PDF text-rule extractor previously missed obligations phrased as
“you are required to” when the text began mid-sentence, even though CRA form
instructions use this wording. It now starts a review-only rule candidate at
the obligation and keeps visually wrapped continuation spans. The bilingual
T5008 regression confirms the Box 20 cost-basis adjustment language is retained
with source geometry and printed Box 20 reference in both PDFs. Candidates
remain `review_required` and `text_only`; this change does not interpret or
execute tax rules. The T5008 end-to-end regression and existing wrapped-rule
regression pass.

### 2026-10-24: verify T5008 triplicate controls as protected mirrors

The T5008 PDF exposes three printed copies of Boxes 16, 18, 20, and 21, but
Slip 2 and Slip 3 bind to Slip 1's XFA dataset values. Generic fill correctly
rejects attempts to write those protected mirrors. The bilingual regression
now fills the four writable Slip 1 values and reads the matching values from
all twelve printed candidates; the operator smoke request does the same.
An attempted write to Slip 2 is explicitly rejected and produces no PDF.
The PDF.js appearance regression now checks all three copies, though execution
in this environment is blocked by the bundled Chromium's missing
`libatk-1.0.so.0` shared library. No independent securities are inferred or
aggregated from the repeated copies. The focused runtime regression and full
bilingual sample smoke workflow passed; smoke artifacts are in
`build/manual-test/sample-forms.LCXvSVUk/`.

### 2026-10-24: add T5008 securities transactions to manifest-free T1 inputs

Pinned the current bilingual 2026 CRA T5008 landing pages and fillable PDFs
under `data/sources/t1-inputs/t5008/`, retaining the forms-index title, page
heading, localized purpose, and separate SHA-256 values. The index-driven
generic path persists 59 raw XFA candidates per language and exercises
quantity, ISIN/CUSIP, cost/book value, and proceeds for Slip 1. Tests verify
localized box descriptions, printed references, geometry, blank state, exact
fill/readback, and independent PDF.js appearance; they also preserve all three
printed Box 20 copies as separate candidate fields. The operator smoke path
includes both languages and passed at `build/manual-test/sample-forms.yHaYPOQn/`.
All mappings remain review-required. Slip 2 and 3 are verified protected
mirrors of Slip 1, not separate transaction inputs. The input test does not
infer tax treatment from Box 20 or aggregate duplicate slips. See
`specs/examples/t5008-generic-fill.{en,fr}.json`,
`tests/test_generic_runtime.py::test_manifest_free_t5008_bilingual_transaction_slip_fill_readback`,
and `tests/test_pdfjs_render.py::test_manifest_free_t5008_transaction_fields_render_bilingually`.

### 2026-10-24: infer direct CRA page language from localized URLs

`intake-cra-page` no longer requires a redundant `--language` when the official
landing URL has the standard `/en/` or `/fr/` prefix. The resolved language is
passed through discovery and persisted as source metadata. For official CRA
URLs without either prefix, omission fails clearly and the caller must supply
the language explicitly; no English default is guessed. Bilingual T4E
direct-page tests now omit the option while checking PDF selection, SQLite
normalization, blank read, fill/readback, and offline replay. A separate
regression verifies that an unlocalized official URL fails before fetching.
See `cra_forms/harvest_index.py::intake_cra_landing_page`,
`tests/test_harvest_index.py::test_t4e_cra_page_auto_selects_pdf_and_replays_offline`,
and `tests/test_harvest_index.py::test_intake_cra_page_requires_language_when_url_has_no_localized_prefix`.

### 2026-10-23: add T4E employment insurance input to manifest-free intake

Added a bilingual T4E source bundle derived from the already pinned current CRA
landing snapshots and 2026 fillable PDFs. The CRA-index-driven generic path now
stores 59 raw XFA candidates per language, preserving localized purpose,
descriptions, box 14/22 references, and widget geometry without loading the
reviewed semantic manifest. Separate bilingual tests now exercise both
`harvest-cra-index` and direct `intake-cra-page` discovery. Direct page intake
auto-selects the official PDF and replays offline into the same normalized
candidate contract; its page-intake test also reads blank values, fills the
hash-pinned request, and reads the values back from the generated PDF. The
source record retains the index title separately from the prefixed
landing-page heading instead of merging those provenance values.
The public-CLI generic test verifies blank reads and exact fill/readback for
benefits, income tax, and payer identity in both languages. The operator smoke
workflow includes both editions and passed at
`build/manual-test/sample-forms.1YXA3ghT/`; independent PDF.js checks verify the
values render in both languages (two cases passed). The candidates remain
review-required and the six repeated other-information code/amount pairs are
not assigned tax semantics by this generic route. See `data/sources/t1-inputs/t4e/`,
`specs/examples/t4e-generic-fill.{en,fr}.json`,
`tests/test_generic_runtime.py::test_manifest_free_t4e_bilingual_slip_box_fill_readback`,
`tests/test_harvest_index.py::test_t4e_cra_page_auto_selects_pdf_and_replays_offline`,
and `tests/test_pdfjs_render.py::test_manifest_free_t4e_boxes_render_bilingually`.

### 2026-10-23: add T4RIF retirement income as a manifest-free bilingual T1 input

Pinned the English and French CRA landing snapshots and current 2026 fillable
T4RIF PDFs, then exercised CRA-index selection through SQLite intake,
localized descriptions, printed-box references, bounding boxes, blank reads,
fill, and exact readback without reviewed semantic manifests. The focused
generic regression verifies Slip 1 Boxes 16 and 28 plus Box 60 payer identity;
it also keeps the three repeated Box 16 copies separate. Independent PDF.js
render checks pass for the selected values in both languages. The operator
smoke workflow now runs this form in both languages and checks the same values
and candidate references. All candidates remain review-required. See
`data/sources/t1-inputs/t4rif/`,
`specs/examples/t4rif-generic-fill.{en,fr}.json`,
`tests/test_generic_runtime.py::test_manifest_free_t4rif_bilingual_slip_box_fill_readback`,
and `tests/test_pdfjs_render.py::test_manifest_free_t4rif_boxes_render_bilingually`.

### 2026-10-23: add T3 trust income as a manifest-free bilingual T1 input

Pinned the English and French CRA landing snapshots beside the 2025 T3 PDFs
and added an explicit per-language `--select-pdf` override to the reusable
index-harvest test setup. The landing pages link newer resources too, so the
regression verifies the exact pinned 2025 URLs instead of silently switching
editions. Generic harvest, SQLite persistence, localized field descriptions,
Box 49/50 references, trust identity, blank read, fill, and exact readback pass
in both languages. Independent PDF.js checks confirm all three values render;
the complete sample smoke workflow also passes with T3 included at
`build/manual-test/sample-forms.kRHrV6VX/`. The selected fields remain
review-required. See `data/sources/t1-inputs/t3/`,
`specs/examples/t3-generic-fill.{en,fr}.json`,
`tests/test_generic_runtime.py::test_manifest_free_t3_bilingual_slip_box_fill_readback`,
and `tests/test_pdfjs_render.py::test_manifest_free_t3_slip_boxes_render_bilingually`.

### 2026-10-23: add T5 investment income as a manifest-free T1 input

Pinned the bilingual T5 landing snapshots beside the official 2025 PDFs and
added CRA-index-to-SQLite read/fill/readback coverage without semantic
manifests. The generic regression verifies the localized purpose, Box 13
Canadian-source interest, Box 22 recipient identifier, payer name, value-type
candidates, bounding boxes, printed references, blank state, and exact
synthetic readback. It confirms the Box 13 value retains three shared PDF
aliases while the input is selected from Slip 1; the copies are not summed as
separate income. An independent PDF.js check confirms all three selected
values render in English and French, and the operator sample workflow now
includes T5. The focused generic and renderer tests pass (one and two cases,
respectively), and the complete sample workflow passes at
`build/manual-test/sample-forms.1y2JdwyW/`; whole-form mappings remain
review-required. See
`data/sources/t1-inputs/t5/`,
`specs/examples/t5-generic-fill.{en,fr}.json`,
`tests/test_generic_runtime.py::test_manifest_free_t5_bilingual_slip_box_fill_readback`,
and `tests/test_pdfjs_render.py::test_manifest_free_t5_box13_duplicate_copies_render_bilingually`.

### 2026-10-23: add T4RSP as a manifest-free bilingual T1 input

Pinned the existing official English/French T4RSP landing snapshots beside
the current fillable PDFs and added CRA-index-to-SQLite read/fill/readback
coverage without loading the reviewed semantic manifests. The regression
selects Slip 1 payer name and Boxes 22 and 30, checks localized purpose and
descriptions, text/decimal type candidates, printed-box references, geometry,
blank state, exact synthetic readback, and SQLite integrity. The PDF contains
three recipient copies; this test deliberately exercises only Slip 1 and does
not aggregate repeated copies. The focused end-to-end test passes in both
languages, as do independent PDF.js checks for all three filled values. The
complete bilingual operator smoke workflow passes with T4RSP included at
`build/manual-test/sample-forms.tBM6NUZG/`. The generic fields remain
review-required. See
`data/sources/t1-inputs/t4rsp/`,
`specs/examples/t4rsp-generic-fill.{en,fr}.json`,
`tests/test_generic_runtime.py::test_manifest_free_t4rsp_bilingual_slip_box_fill_readback`,
`tests/test_pdfjs_render.py::test_manifest_free_t4rsp_boxes_render_bilingually`,
and the sample workflow in `specs/testing-the-library.md`.

### 2026-10-23: inspect and roundtrip a local PDF without known identity

The local-PDF operator helper now accepts a PDF path by itself; CRA form ID
and language are optional source metadata. This lets an operator start from an
unknown local form and still receive a content-hash-keyed SQLite intake,
candidate descriptions, and geometry without inventing a CRA identifier. The
existing bilingual T5007 helper regression now exercises the English PDF with
no supplied identity or language and the French PDF with language only, then
fills/reads the selected box values in each. The standard-print T1 helper test
continues to supply its known form ID and language and now selects line 10100
from normalized multiple printed references rather than assuming a single
nearby identifier. All four real-PDF helper cases pass.
The resulting fields remain review-required. See
`tools/inspect-local-pdf.sh`, `specs/testing-the-library.md`, and
`tests/test_local_pdf_helper.py`.

### 2026-10-23: extend generic T1 input coverage to T4FHSA

Pinned the official bilingual T4FHSA landing snapshots alongside the existing
fillable PDFs and added a public CRA-index to SQLite to read/fill/readback
regression for issuer name and Boxes 18, 20, and 30. It checks localized
descriptions, decimal/text candidates, normalized printed box references,
widget geometry, blank state, exact synthetic readback, and catalog integrity.
Independent PDF.js checks verify all four values render in both languages.
The landing pages have no purpose metadata. A reusable, hash-pinned CRA
purpose-source map now extracts the reporting-guide purpose separately and
persists it as `supporting_cra_source` evidence in SQLite, without attributing
it to the landing-page record. The generic candidates remain review-required.
The focused generic and two renderer cases pass. The full
bilingual operator smoke workflow also passes at
`build/manual-test/sample-forms.znhlEMRr/`, including catalog integrity and
foreign-key checks. See
`data/sources/t1-inputs/t4fhsa/`,
`specs/examples/t4fhsa-generic-fill.{en,fr}.json`, and
`tests/test_generic_runtime.py::test_manifest_free_t4fhsa_bilingual_contribution_withdrawal_fill_readback`.

### 2026-10-23: normalize multiple printed references per generic field

Generic intake now stores box/case and line mentions from each localized field
label in the child table `intake_field_printed_references`, rather than forcing
a single printed identifier to stand for both a slip box and a tax-return
line. `describe-intake` and XFA/AcroForm read/fill results expose these as
`printed_reference_candidates`, retaining literal identifiers and leading
zeros with a review-required extraction method. An additive schema migration
backfills existing intake databases from already-persisted localized labels,
so no full PDF corpus re-extraction is needed. The bilingual T4A regression
verifies English Box 016 + line 11500, French Case 16 + line 11500, Box 022 +
line 43700, persistence, migration, read output, and exact fill readback.
The full generic intake/runtime suites pass (73 passed, 1 opt-in OCR case
skipped); the bilingual T4A PDF.js render cases also pass (2 passed). These are
printed-reference candidates and do not approve box-to-line relationships or
tax semantics. See `cra_forms/generic_intake.py`,
`cra_forms/generic_runtime.py`, and
`tests/test_generic_runtime.py::test_manifest_free_t4a_bilingual_slip_box_fill_readback`.

### 2026-10-23: add the bilingual T4A supporting slip to generic intake

Pinned the current English/French T4A landing pages and fillable PDFs, then
added an index-driven, manifest-free public-CLI test for payer name, Box 016
pension income, and Box 022 income tax. It verifies localized landing purpose
and labels, value-type candidates, widget geometry, blank reads, synthetic
fill/readback, and SQLite integrity. Independent PDF.js checks confirm all
three filled values render in both languages. T4A is now part of the complete
sample smoke workflow. The SIN control is identified as an identifier, but its
XFA dataset binding is ambiguous/shared and therefore unsupported for runtime
read/write; the regression records that limitation by excluding SIN from the
writable slice. The T4A generic-runtime case and its two renderer cases pass;
the full smoke workflow passed. See `data/sources/t1-inputs/t4a/`,
`specs/examples/t4a-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`. The full bilingual sample smoke workflow
passed at `build/manual-test/sample-forms.vdzp679s/`, including SQLite
integrity and foreign-key checks.

### 2026-10-23: begin cached-corpus replay for generic intake v18

The main CRA-index SQLite catalog had 2,477 PDFs at generic intake extractor
v17 after the bilingual business-number type heuristic landed in v18. Started
an offline, hash-verified replay using the existing pinned artifact cache and
static-layout extraction. Twenty-six bounded batches processed all 2,534 index
entries: 2,480 PDF outcomes were refreshed and all 54 current no-PDF outcomes
were retained. A targeted offline T2SCH301 refresh also completed both
language entries. The main catalog now has 2,477 unique PDFs at v18, with no
inventory rows pending. The new identifier method appears on 65 fields across indexed
AGR, CPT, E-series, RC, and T2SCH301 business-number controls. Batch reports
are in `build/cra-index-intake-v18-batch-001.json` through
`...-026.json`, with the targeted result in
`build/cra-index-intake-v18-target-T2SCH301.json`. `PRAGMA integrity_check`
remains unverified: a read-only scan again stalled in kernel
`folio_wait_bit_common` storage wait after the replay had no active writer,
and the scan process was terminated. The batch reports show zero pending
entries, all 2,534 inventory entries represented as PDF intake or terminal
no-PDF outcomes, and no offline unpinned artifacts.

### 2026-10-23: extend generic intake to the bilingual T2201 supporting form

Added hash-pinned English and French T2201 landing pages and fillable PDFs,
then exercised the form-index selection, SQLite intake, localized purpose,
field descriptions/types/geometry, blank read, synthetic fill, and exact
readback without a semantic manifest or LLM. The regression covers the Part A
name and city fields while leaving the remaining medical and eligibility
controls review-required. Independent PDF.js appearance checks pass for all
three filled fields in both languages; the focused generic/runtime and renderer
run passed three pytest cases. Added reusable hash-pinned requests, the sample
smoke workflow, and user instructions. The complete one-command sample run
passes with T2201 and the existing bilingual form set; artifacts are in
`build/manual-test/sample-forms.Dl669bNv/`. See
`tests/test_generic_runtime.py::test_manifest_free_t2201_bilingual_identity_fill_readback`,
`tests/test_pdfjs_render.py::test_manifest_free_t2201_identity_fields_render_bilingually`,
and `specs/testing-the-library.md`.

### 2026-10-23: extend generic T1 input coverage to the current T4 slip

Added hash-pinned current T4 landing pages and PDFs, and a bilingual CRA-index
selection regression that stores localized purpose and field evidence in
SQLite before filling the employer name, employer account, Box 14 employment
income, and Box 22 income tax. Exact readback and PDF.js appearance checks pass
for all four fields in English and French; the combined T2201/T4 generic and
renderer run passes six pytest cases. The employer-account label has no native
format mask, so its generic value-type candidate remains conservative `text`;
the separate paired-label crosswalk continues to suggest `identifier` for Box
54. All candidates stay review-required. Added reusable requests, the manual
sample workflow, and user documentation. The complete bilingual smoke run
passes with T4 included; artifacts are in
`build/manual-test/sample-forms.X9162psK/`. See
`tests/test_generic_runtime.py::test_manifest_free_t4_bilingual_slip_box_fill_readback`,
`tests/test_pdfjs_render.py::test_manifest_free_t4_slip_boxes_render_bilingually`,
and `specs/testing-the-library.md`.

### 2026-10-23: include T2SCH301 in the manual sample workflow

Extended `tools/smoke-test-sample-forms.sh` with bilingual generic T2SCH301
intake, fill, and readback using the pinned hash-checked requests. Its final
contract checks the corporation name, business number, line 103 amount,
localized descriptions and widget boxes, then verifies SQLite integrity and
foreign keys. Full run passed for the complete bilingual sample set; artifacts
are in `build/manual-test/sample-forms.2Y1dA0kw/`. See
`specs/testing-the-library.md` and `specs/examples/t2sch301-generic-fill.*`.

### 2026-10-23: extend generic XFA read/fill to a second T2 schedule

Added a bilingual, no-LLM public-CLI roundtrip for T2SCH301. Starting from the
pinned official PDFs, it runs generic intake, stores the normalized evidence
in SQLite, describes localized corporation-name and business-number fields,
reads their blank state, fills a hash-pinned request with those values and the
line 103 decimal input, and verifies exact readback and catalog integrity. It
also checks that the shared label-plus-format business-number heuristic
returns an `identifier` candidate while keeping every mapping
review-required. The test also preserves the landing-page purpose and the
bilingual written instruction to transfer amount D to Schedule 5 line 520 as
localized, geometry-backed, review-required text; it does not execute the
instruction. Both language cases pass. The full CRA-index harvest uses
hash-pinned bilingual page/PDF fixtures and selects the official PDFs
automatically. An independent PDF.js test also confirms all three values are
visible in both output PDFs (2 passed with the renderer enabled). The same
SQLite database also contains the reviewed ten-field semantic catalog and the
generic 12-field XFA candidate view; both report their distinct readiness and
review states, and the generic fill/readback succeeds after semantic ingest.
See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule301_identity_and_amount_fill_readback`,
`tests/test_pdfjs_render.py::test_manifest_free_t2_schedule301_identity_and_amount_render_bilingually`,
and `specs/examples/t2sch301-generic-fill.{en,fr}.json`.

### 2026-10-23: infer a business-number type candidate from paired XFA evidence

Generic XFA intake now suggests `identifier` when both the accessible label
identifies a business number (English or French) and the native XFA picture
matches the CRA 9-digit / 2-letter / 4-digit pattern. The type method is
retained in describe/read output and its JSON Schema. This remains a
review-required candidate and does not approve semantic mapping or capability.
The intake extractor version is bumped so prior cached candidate rows refresh.
The bilingual T2SCH444 index-to-database-to-fill/readback regression verifies
the inference without a manifest or LLM; the field-level semantic mapping
regression remains separate. Focused validation: four cases passed. See
`cra_forms/generic_intake.py`, `cra_forms/generic_runtime.py`, and
`tests/test_generic_runtime.py`.

The complete generic intake/runtime regression set subsequently passed:
68 passed, 1 opt-in OCR case skipped. Compilation, JSON Schema parse and mirror
checks, and `git diff --check` also pass.

### 2026-10-23: add exact bilingual T2SCH444 identity-field mappings

Added reviewed XFA-path mappings for corporation name and business number to
the English and French T2SCH444 edition manifests. The mappings preserve the
exact localized accessible labels, input/control types, BN format picture,
and distinct native XFA paths used by the French PDF. Ingestion exposes these
as localized semantic candidates with PDF widget geometry, while the overall
form remains read/fill-ineligible because the other schedule fields are still
unresolved. Added a bilingual regression for mapping provenance, geometry,
candidate status, and catalog integrity; the existing manifest-free CLI test
continues to verify actual generic fill/readback for those same inputs. Focused
validation: four cases passed. See
`tests/test_t2sch444_identity_mappings.py` and
`data/sources/t2-indexed/T2SCH444/`.

### 2026-10-23: extend manifest-free end-to-end coverage to T2SCH444

Added hash-pinned bilingual T2SCH444 landing-page/PDF fixtures and generic
fill requests. The regression starts from the official index and exercises
automatic PDF selection, review-required field extraction, blank read,
corporation-name/business-number fill, and readback. It checks localized
candidate labels and types, widget boxes, result schemas, exact values, and
SQLite integrity in both languages with LLM credentials cleared. Both cases
pass. Because the landing page snapshot has no purpose text, the pipeline also
uses the bilingual claim-and-file bullet on PDF page one as a source-hash-pinned,
review-required purpose candidate. The dedicated purpose suite passes all
nine cases. This preserves written tax instructions as text and does not
execute them as rules. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule444_form_id_fill_readback`,
`specs/examples/t2sch444-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-23: run a new bilingual CRA form through generic read/fill

Added hash-pinned bilingual L400 2023 PDFs and CRA landing snapshots. The
offline public-CLI test now starts from the CRA index, supplies the reviewed
PDF selections, extracts landing purpose and static layout, describes the
fields, reads blank values, fills the legal-name candidate, and reads the
output back. Both languages verify exact values, localized descriptions,
widget geometry, result schemas, and SQLite integrity with LLM credentials
cleared. Focused result: two language cases passed. The field remains review-
required; this does not approve semantic mapping or implement tax rules. See
`tests/test_generic_runtime.py::test_manifest_free_l400_generic_intake_fill_readback`,
`specs/examples/l400-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.


### 2026-10-23: resolve reviewed CRA PDF ambiguity through the index CLI

Added repeatable `--select-pdf FORM_ID:LANGUAGE=official-PDF-URL` overrides to
`harvest-cra-index`. Overrides validate against the pinned index selection and
the live CRA landing page, bypass a saved ambiguity only for the explicitly
selected language row, and persist `pdf_selection_method` in SQLite. The L400
override selected the official 2023 `04-23` fillable PDFs after comparing the
landing-page links, PDF dates, and widget counts; both language intakes now
have source hashes and static-layout evidence. The final full census reports
2,480 current v9 PDF intakes, 54 no-PDF outcomes, zero ambiguity, and zero
pending refreshes. The entire harvest-index suite passes (21 tests). Database-
wide integrity remains unverified. Usage instructions and source-specific evidence are in
`specs/testing-the-library.md`,
`specs/evidence/cra-index-l400-explicit-selection.md`, and
`specs/evidence/cra-index-static-upgrade-v9-final-census.md`.


### 2026-10-23: complete the pinned v9 corpus refresh and retry deferred ambiguity

The full offline census verified all 2,534 indexed language entries: 2,480
current v9 PDF intakes, 54 current no-PDF outcomes, and zero ambiguous or
pending entries. The eight previously unpinned ambiguity rows were retried
online; six completed automatically and both L400 language rows were resolved
with reviewed exact-link selections. Batch evidence is in
`specs/evidence/cra-index-static-upgrade-v9-batch-001.md` through `...-025.md`;
the selection and final census evidence are in `specs/evidence/cra-index-ambiguous-refresh-2026-10.md` and `specs/evidence/cra-index-static-upgrade-v9-final-census.md`. The full harvest-index suite passes
(21 tests). Database-wide SQLite integrity remains unverified.

### 2026-10-23: finish offline v9 batches 024–025

Batch 024 completed 100 PDF intakes and reduced pending refreshes to 28.
Batch 025 processed the final 20 cached PDF entries; eight unpinned L400,
B600, RC728, and T2SCH444 ambiguities were deferred without mutation. The
batch results and per-entry hashes/counts are saved in their evidence ledgers.


### 2026-10-23: continue the pinned CRA index upgrade (batch 023)

Offline batch v9-023 completed all 100 selected language entries as PDF
intakes, added 9,812 review-only static cells and 77 identifier/cell
suggestions across 50 forms, and deferred eight stale entries without pinned
PDFs. The 2,534-entry census now has 2,352 current v9 intakes, 54 current
terminal non-PDF outcomes, and 128 pending refreshes. Database-wide SQLite
integrity remains unverified. See
`specs/evidence/cra-index-static-upgrade-v9-batch-023.md` and its JSON ledger.


### 2026-10-23: continue the pinned CRA index upgrade (batch 022)

Offline batch v9-022 completed all 100 selected language entries as PDF
intakes, added 7,296 review-only static cells and 403 identifier/cell
suggestions across 50 forms, and deferred eight stale entries without pinned
PDFs. The 2,534-entry census now has 2,252 current v9 intakes, 54 current
terminal non-PDF outcomes, and 228 pending refreshes. Database-wide SQLite
integrity remains unverified. See
`specs/evidence/cra-index-static-upgrade-v9-batch-022.md` and its JSON ledger.


### 2026-10-23: continue the pinned CRA index upgrade (batch 021)

Offline batch v9-021 completed all 100 selected language entries as PDF
intakes, added 6,438 review-only static cells and 585 identifier/cell
suggestions across 50 forms, and deferred eight stale entries without pinned
PDFs. The 2,534-entry census now has 2,152 current v9 intakes, 54 current
terminal non-PDF outcomes, and 328 pending refreshes. Database-wide SQLite
integrity remains unverified. See
`specs/evidence/cra-index-static-upgrade-v9-batch-021.md` and its JSON ledger.


### 2026-10-23: verify the operator-facing sample pipeline end to end

Ran `tools/smoke-test-sample-forms.sh` successfully from the current checkout.
It exercised bilingual T1, T1 Schedule 3, T2, T2 Schedules 16, 49, 524, 525,
and 432, plus T5007 generic/reviewed paths. The script verified expected
readbacks, localized descriptions, bounding boxes, and SQLite integrity. Its
PDFs, databases, and machine-readable reports are in
`build/manual-test/sample-forms.DQmHEUBN/`. This demonstrates the documented
sample workflow across these pinned forms; it does not establish full CRA
coverage or tax-rule validation.

### 2026-10-23: continue the pinned CRA index upgrade (batch 020)

Offline batch v9-020 completed all 100 selected language entries as PDF
intakes, added 8,658 review-only static cells and 109 identifier/cell
suggestions across 50 forms, and deferred eight stale entries without pinned
PDFs. The 2,534-entry census now has 2,052 current v9 intakes, 54 current
terminal non-PDF outcomes, and 428 pending refreshes. Database-wide SQLite
integrity remains unverified. See
`specs/evidence/cra-index-static-upgrade-v9-batch-020.md` and its JSON ledger.


### 2026-10-23: continue the pinned CRA index upgrade (batch 019)

Offline batch v9-019 completed all 100 selected language entries as PDF
intakes, added 5,715 review-only static cells and 150 identifier/cell
suggestions across 50 forms, and deferred eight stale entries without pinned
PDFs. The 2,534-entry census now has 1,952 current v9 intakes, 54 current
terminal non-PDF outcomes, and 528 pending refreshes. Database-wide SQLite
integrity remains unverified. See
`specs/evidence/cra-index-static-upgrade-v9-batch-019.md` and its JSON ledger.


### 2026-10-23: continue the pinned CRA index upgrade

Offline batch v9-018 completed all 100 selected language entries as PDF
intakes, added 5,378 review-only static cells and 138 identifier/cell
suggestions across 50 forms, and deferred eight stale entries without pinned
PDFs. The 2,534-entry census now has 1,852 current v9 intakes, 54 current
terminal non-PDF outcomes, and 628 pending refreshes. Database-wide SQLite
integrity remains unverified. See
`specs/evidence/cra-index-static-upgrade-v9-batch-018.md` and its JSON ledger.


### 2026-10-23: apply short-ID discovery to the pinned index corpus

Using the cached CRA index and hash-verified artifact tree, 25 offline batches
returned 2,370 PDF intakes and 50 terminal no-PDF outcomes; the last batch
also deferred the eight unpinned ambiguous rows without mutation. After an
online targeted retry resolved six entries, the full census reports 2,478
current v9 PDF intakes, 54 no-PDF outcomes, two current L400 ambiguities, and
zero pending refreshes. The older B600 ambiguities were safely recovered and
reprocessed. The selected T1 5000-R and T2 return entries were refreshed too:
v9 added three English and two French short-ID suggestions on 5000-R, and one
English / three French on T2. Some short numbers are references embedded in
nearby instructions, so they remain review-only and are not treated as
destination mappings.

The full harvest-index suite passes (19 tests), and the public result schema is
mirrored under `specs/schemas/`. Offline harvest defers unpinned ambiguous or
failure rows so they cannot overwrite saved evidence or prevent later cached
entries from refreshing. A read-only SQLite `quick_check(1)` on the 1.2 GB
database remained in storage wait without producing a result; database-wide
integrity is unverified.

### 2026-10-23: recognize short printed box identifiers in static PDFs

Static-layout discovery previously captured only unprefixed 4–6 digit IDs,
which omitted common slip/control labels such as “Box 10,” “Case 11,” and
“Option 2.” The versioned heuristic now extracts 1–3 digit values only when
they follow an explicit English/French identifier label, records exact text
geometry for those digits, and continues to leave candidates review-required
and unwritable. Unlabeled short values such as “3 months” are not promoted to
identifiers. The bilingual static-pair API and CLI defaults now follow the
current extractor version instead of remaining pinned to v8; callers can
still request a historical version explicitly.

Regression coverage includes English Box 10, French Case 11, Option 2,
unlabeled short-number rejection, CLI/API default pairing, and the existing
real T1 standard-print crosswalk path. Validation:
`uv run --active pytest -q tests/test_static_discovery.py
tests/test_bilingual_static_pairs.py tests/test_static_cra_5000r.py` passes
all 21 cases in 4m 57s; Python compilation passes. No semantic field mapping
is inferred from this heuristic.

### 2026-10-23: re-verify complete mapped T1/T2 return I/O and appearance

The public-CLI writable-slice tests pass on the current checkout for both
languages: 256 mapped writable T1 fields and 317 mapped writable T2 fields
per language (4 cases). The independent PDF.js renderer also passes all four
language/return cases, confirming that each written value and control appears
in the generated PDFs. Commands:

```sh
uv run --active pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu:/tmp/cra-pdfjs-libs/root/usr/lib/x86_64-linux-gnu \
  CRA_PDFJS_RENDER=1 uv run --active pytest -q \
  tests/test_pdfjs_render.py::test_t1_all_writable_semantic_fields_render_bilingually \
  tests/test_pdfjs_render.py::test_t2_all_writable_semantic_fields_render_bilingually
```

The CLI run completed in 46 seconds and the renderer run in 2m 42s. This
verifies exact mapped-value readback and visible appearance for these selected
2025 return editions; excluded controls, other editions, tax calculations,
and full-form semantic coverage remain outside this gate.

### 2026-10-23: re-run the user-facing bilingual sample workflow

From the current checkout, `tools/smoke-test-sample-forms.sh` completed
successfully against the pinned local CRA PDFs. It produced fresh SQLite
catalogs, filled PDFs, and machine-readable reports for the bilingual T1
return, T1 Schedule 3, T2 return, T2 Schedules 16, 49, 524, 525, and 432, and
T5007 generic/reviewed paths. The script's final checks confirmed expected
readbacks, localized descriptions, bounding-box evidence, and SQLite
integrity. Artifacts are in
`build/manual-test/sample-forms.gUH1xXnH/`.

The current generic runtime/intake/identity regression run also passed:
`uv run pytest -q tests/test_generic_runtime.py tests/test_generic_intake.py
tests/test_read_identity.py` reported 65 passed and 1 skipped in 14m 26s. The
skip is an opt-in integration case. Tesseract is not installed in this
environment, so this run does not verify successful OCR with a real engine;
the controlled OCR regression and the explicit unavailable-engine behavior
remain the relevant automated checks. These results verify the existing
representative pipeline, not complete T1/T2 form coverage or executable tax
rules. The documented local-PDF helper regression also passes all four real-
PDF cases (`uv run --active pytest -q tests/test_local_pdf_helper.py`, 4
passed in 2m 26s), covering fillable T5007 and standard-print T1 inputs in both
languages.

### 2026-10-23: read known static-cell inputs with bounded OCR

`read-intake --ocr` and `read-intake-cells --ocr` now OCR blank static-cell
regions from a known, hash-pinned template. Tesseract runs once per page as
needed; returned text is clipped to each stored candidate box, while changed
image-only pages can also use OCR text to verify the stored page anchors.
Results distinguish `tesseract_ocr`, embedded text, and OCR-unavailable states;
unavailable pages produce `unreadable` values and a partial result instead of
being reported as blank. The regression supplies a controlled OCR TextPage and
also forces the unavailable-engine case through the API and CLI. The full
generic-runtime suite passes (27 tests). Tesseract is
not installed in this environment, so a real-engine filled-scan regression is
still unverified. OCR candidates remain review-required and do not interpret
tax meaning.

### 2026-10-23: resolve completed PDFs to unique intake templates

`read-intake` can now omit `--template-sha256` when the input PDF itself is
already hash-pinned, or when a completed PDF has either a unique XFA template
packet or a unique native AcroForm widget-structure fingerprint. The AcroForm
fingerprint covers page dimensions/rotation and each widget's name, type, page,
and rectangle while ignoring field values and appearances. When static-vector
discovery runs, the catalog also stores a fingerprint from page geometry,
vector cell layout, and text outside those cells, so blank/value changes inside
the boxes do not break matching. Every path requires one unique catalog match;
unknown and multiply matched identities fail explicitly. The bilingual T5007
CLI regression resolves blank and filled PDFs by exact hash/XFA packet, the
synthetic AcroForm E2E reads filled fields through the CLI and rejects an
ambiguous duplicate structure, and the static-cell E2E reads a filled overlay
without a hash hint. All pass. Static matching requires successful discovery
and a persisted structure fingerprint.

### 2026-10-23: source T2 Schedule 525 purpose from its fillable PDF

The English and French CRA Schedule 525 landing pages expose an empty AJAX
description section, and the referenced include is unavailable. The fillable
PDFs do contain a leading, localized “Use this schedule” / “Utilisez cette
annexe” bullet. Form-ID intake now reuses the shared catalog-ingestion purpose
extractor when landing metadata has no purpose, records the method and selected
PDF hash in SQLite, and reconstructs it from stored page text during offline
evidence refresh. Both pinned Schedule 525 manifests now retain this purpose
as source text with the PDF URL, hash, and extraction method. Bilingual CLI
roundtrip and offline-replay tests pass; the harvest-index suite passes (19
tests), and both manifests validate. The purpose remains review-required and
the included tax conditions are not executable logic. See
`tests/test_harvest_index.py::test_first_page_usage_purpose_extracts_bilingual_t2_schedule525_instructions`,
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule525_form_id_intake_fill_readback`,
and `specs/testing-the-library.md`.

Catalog ingestion now also has a bilingual Schedule 525 regression: each
manifest's purpose and PDF-backed localization provenance survive into a fresh
SQLite catalog and the public `describe_form` result. The test verifies source
URLs, hashes, extraction method, localization status, and database integrity;
`tests/test_pdf_purpose_extraction.py` passes (7 tests).

### 2026-10-23: normalize bilingual T2 Schedule 524 option candidates

Generic bilingual pairing now handles a localized XFA parent-path difference
on Schedule 524 by aligning the complete checkbutton groups on matching
printed option IDs and candidate value types. The fallback is restricted to
unique IDs, duplicate-bound candidates, and a narrowly normalized component
alias; it rejects partial groups, type drift, and duplicate IDs. All 21 pairs
remain review-required with semantic equivalence unasserted. The draft stage
retains them as unresolved and creates no fill mappings. A real-PDF CLI
regression covers both languages, localized labels, widget boxes, draft
behavior, and duplicate-ID drift. The full bilingual XFA-pair suite passes
(15 tests), and the Schedule 524 regression passes after adding draft-stage
assertions. See
`tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2_schedule524_options_pair_bilingually_by_printed_option_id`
and `specs/testing-the-library.md`.

### 2026-10-23: persist bilingual XFA pair relationships in SQLite

The public `suggest-bilingual-xfa-pairs` command now stores its output in
SQLite as a hash-pinned pair run plus relational pair rows. Each row retains
pairing status/basis, localized candidate foreign keys, review status, and the
full pair evidence needed for grouped controls. Replaying a report replaces
the rows for that same source-hash pair and pairing-method key, keeping the
run id stable. The Schedule 524 E2E verifies all 28 report rows, 21 option
relationships, idempotent replay, and clean SQLite/FK checks. See
`cra_forms/generic_intake.py`, `cra_forms/bilingual_xfa_pairs.py`,
`cra_forms/__main__.py`, and
`tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2_schedule524_options_pair_bilingually_by_printed_option_id`.

### 2026-10-22: extend ID-driven generic intake to a T2 schedule

Converted the bilingual T2 Schedule 49 generic CLI E2E to start from
`harvest-cra-index --form-id T2SCH49`, then run candidate discovery, blank
read, fill of two corporation names and an exact decimal, and populated
readback. The first run exposed that archived links labeled “Fillable PDF”
ranked above the current “Accessible Fillable PDF”; the year was parsed but
applied only after capability score. Candidate ordering now compares edition
year first, then the existing capability score, and both tests assert CRA's
2026 PDFs are selected over the archived 2019/2013 links. Both language cases
pass; PDF.js independently confirms all three generic fields render in both
languages, and the full harvest-index suite passes (18 tests). A live
`harvest-cra-index --form-id T2SCH49` run selects the 2026 English/French
fillables; offline replay reports zero pending refreshes. The resulting
database passes `quick_check` and `foreign_key_check`. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule49_intake_fill_readback`
and `tests/test_pdfjs_render.py::test_manifest_free_t2_schedule49_candidates_render_bilingually`,
and `specs/testing-the-library.md`.

### 2026-10-22: extend form-ID intake to T5's repeated slip copies

Added a second bilingual T1 supporting-slip E2E using form ID `T5` and the
pinned index, landing pages, and fillable 2025 PDFs. The generic path locates
Box 13 by its printed identifier and localized XFA evidence, reads Slip 1 and
its two duplicate-copy mirrors blank, fills only the editable candidate, then
reads the value from all three dataset aliases with bounding boxes. An
independent PDF.js check confirms the edited Slip 1 is visible in both
languages; it does not claim the protected mirrors render visibly. Candidate
mappings remain review-required. Both regression tests pass with clean SQLite
integrity/FK checks. This extends the ID-driven pipeline beyond T5007 and
exercises the shared protected-mirror behavior on a different slip family. See
`tests/test_harvest_index.py::test_cra_index_harvest_t5_duplicate_slip_box13_roundtrips`
and `specs/testing-the-library.md`.

### 2026-10-22: route a CRA form ID through the bilingual index into SQLite

Used `harvest-cra-index --form-id T5007` with the pinned official forms-by-
number inventory. The live run selected both localized T5007 pages and fillable
PDFs automatically, then stored their landing evidence, 41 XFA fields, 33
widgets, and 24 static-layout candidates per artifact in SQLite. It completed
both language entries with no pending refresh. Added a deterministic public-
CLI regression that replays the same ID-to-index-to-page-to-PDF path from
hash-pinned source fixtures without network or LLM credentials. It verifies
selected URLs, bilingual purposes, structural counts, and SQLite integrity/FKs;
then reads, fills, and reads back Boxes 10 and 11 with blank/zero distinction
and bbox evidence in both languages. The focused E2E passes in 69 seconds. See
`tests/test_harvest_index.py::test_cra_index_harvest_selects_bilingual_t5007_by_id`
and `specs/testing-the-library.md`. Live artifacts are in
`build/manual-test/t5007-index-harvest.sqlite` and
`build/manual-test/t5007-index-artifacts/`.

### 2026-10-22: verify automatic CRA-page selection and offline replay on T5007

Ran `intake-cra-page` against the live English T5007 landing page without an
exact PDF URL. The selector chose the fillable PDF over the standard-print
candidate, captured purpose metadata, and persisted 41 XFA fields, 33 widgets,
and 24 static-layout candidates. A subsequent `--offline` run reused the same
landing snapshot, PDF hash, and intake without network calls. Added a
deterministic bilingual public-CLI regression from the pinned T5007 HTML/PDF
fixtures; it checks automatic candidate selection, localized landing evidence,
structural intake, offline replay, and SQLite integrity/foreign keys. Both
language cases pass. Before adding the French parameter, the surrounding
harvest-index suite passed (15 tests) and generic-runtime suite passed (18
tests). Validation:
`tests/test_harvest_index.py::test_real_t5007_page_auto_selects_fillable_pdf_and_replays_offline`
passes 2 cases. Commands are in `specs/testing-the-library.md`; live artifacts are in
`build/manual-test/t5007-live-intake.sqlite` and
`build/manual-test/t5007-live-artifacts/`.

### 2026-10-22: add the new T5007 PDF to the reusable library smoke test

Extended `tools/smoke-test-sample-forms.sh` with the pinned bilingual 2026
T5007 PDFs. The script now covers ten language/form roundtrips across the T1
return, Schedule 3, T2 return, T2 Schedule 49, and T5007. For T5007 it uses
hash-pinned generic candidate requests to write Box 10 as `1234.56` and Box 11
as `0.00`, then verifies descriptions, bounding boxes, readback, and SQLite
integrity. The complete smoke run passes; artifacts are retained in
`build/manual-test/sample-forms.kmn1YL9p/`. It remains candidate-level coverage
and does not promote T5007 semantics or claim complete form-family support.
See `specs/testing-the-library.md` and
`specs/examples/t5007-generic-fill.{en,fr}.json`.

### 2026-10-22: add a new bilingual T1 input through generic intake

Acquired the current bilingual T5007 Statement of Benefits from CRA's official
landing pages and pinned both HTML and fillable-PDF hashes under
`data/sources/t5007/`. Manifest-free intake found 41 XFA fields, 33 widgets,
and localized purpose metadata in each language. Added a CLI E2E that selects
the editable Slip 1 Box 10 and 11 decimal candidates by printed identifier and
localized source evidence, reads both blank, fills `1234.56` and `0.00`, and
reads them back with bbox evidence and SQLite checks. Both language cases pass.
An independent PDF.js regression verifies both values are visible in both
languages (2 more cases pass). The candidates stay review-required; this does
not create a semantic catalog mapping or transfer values into a different
T1 tax-year edition. See `tests/test_generic_runtime.py::test_manifest_free_t5007_box10_box11_intake_fill_readback`,
`tests/test_pdfjs_render.py::test_manifest_free_t5007_boxes_10_and_11_render_bilingually`,
and `specs/testing-the-library.md`.

### 2026-10-22: verify OCR against rasterized CRA return content

Added an opt-in integration test that rasterizes page 1 of the pinned 2025
Ontario T1 return into an image-only PDF, runs the real `eng+fra` Tesseract OCR
path through generic intake, and verifies extracted text, persisted OCR spans
and in-bounds geometry, result-schema validity, and SQLite integrity/foreign
keys. The test passes with Tesseract 5.3.4 and bilingual language data
extracted under `/tmp`; no system packages were installed. The test validates
OCR on CRA-sourced page content after rasterization, not on an original CRA
scan. The entire generic-intake module passes with this integration enabled
(38 tests). See
`tests/test_generic_intake.py::test_real_cra_t1_raster_page_ocr_persists_text_and_geometry`
and `specs/testing-the-library.md`. A read-only integrity scan of the 2,534-
entry intake database remained in uninterruptible storage wait for 50 minutes
and was terminated without a result; full-corpus integrity remains unverified.

### 2026-10-22: validate the complete mapped T1/T2 return slices from the CLI

Ran the documented public-CLI writable-slice gate on the pinned 2025 T1 and
T2 PDFs: `uv run --active pytest -q
tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli
tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli`.
All four language cases passed. The test exercises 256 writable T1 fields and
317 writable T2 fields per language, plus blank reads, exact populated
readback, read-only preservation, coverage accounting, and the result JSON
schemas. It reports appearance as unverified; separate PDF.js tests provide
the independent render check. Chromium's Ubuntu runtime libraries were
downloaded and extracted under `/tmp/cra-pdfjs-libs` without system package
installation; the full-slice PDF.js rerun then passed all four language cases
(169.67s). This verifies visible appearance for all mapped writable fields in
addition to exact PDF readback. This validates the mapped return slices, not
all controls or executable tax logic. See
`specs/testing-the-library.md` for the repeatable command.

### 2026-10-22: exercise repeated and numeric Schedule 49 fields

Expanded the manifest-free T2 Schedule 49 smoke case to fill and read back two
associated-corporation name rows and a decimal amount in English and French.
These generic candidates still require semantic review; the test validates
candidate discovery, localized descriptions, widget geometry, and PDF roundtrip.

### 2026-10-22: expose generic T2 Schedule 49 in the smoke workflow

Expanded the persistent bilingual smoke script from six to eight
language/form cases by adding manifest-free T2 Schedule 49 intake, fill, and
readback. Hash-pinned requests fill associated-corporation names and an amount
from generic candidates in English and French; the fields retain
review-required status and return localized descriptions and bounding boxes.
All eight cases and the SQLite integrity/foreign-key checks pass. The latest
run is retained at `build/manual-test/sample-forms.2OBFxqT3/`. See
`specs/examples/t2sch49-generic-fill.en.json`,
`specs/examples/t2sch49-generic-fill.fr.json`, and
`tools/smoke-test-sample-forms.sh`.

### 2026-10-22: reuse the ISO date writer on the T1 main return

The 2025 bilingual 5000-R PDFs expose the certification date with the same
`text{9999-99-99}` XFA format as Schedule 3's maturity date. The generic T1
return roundtrip now fills and reads the date in both languages alongside
identity, province, and employment income. The checked-in generic fill requests
and persistent smoke script include the date, and the six-case smoke run passes.
See `tests/test_generic_runtime.py::test_generic_t1_xfa_cli_intake_fill_readback`
and `specs/examples/t1-5000-r-generic-fill.en.json` / `.fr.json`. The full
generic runtime suite passes after the extension (16 tests).

### 2026-10-22: include Schedule 3 in the persistent bilingual smoke workflow

Extended `tools/smoke-test-sample-forms.sh` with manifest-free Schedule 3
ingestion and fill/readback in both languages. Checked-in hash-pinned requests
write the acquisition year, line-10699 decimal amount, and line-6 maturity
date. The script validates all three localized values and their bounding-box
evidence, then checks six SQLite databases for integrity and foreign keys.
The expanded script passes; its artifacts are in
`build/manual-test/sample-forms.g8EHMvyR/`. See
`specs/examples/t1-5000-s3-generic-fill.en.json`,
`specs/examples/t1-5000-s3-generic-fill.fr.json`, and
`tools/smoke-test-sample-forms.sh`.

### 2026-10-22: exercise generic read/fill on T1 Schedule 3 without a manifest

The newly acquired Schedule 3 now also has a public-CLI generic runtime E2E.
For each language, the test intakes the pinned PDF into a fresh SQLite DB,
finds the year-acquired text candidate and line-10699 decimal candidate,
and the maturity-date candidate with exact `text{9999-99-99}` format evidence.
It verifies blank reads and bounding-box evidence, fills synthetic values
through the XFA-dataset, unique native-field, and bounded ISO-date routes, and
checks exact readback, localized field types, JSON Schemas, SQLite integrity,
and foreign keys. Invalid non-ISO dates are rejected before output creation;
line 23's read-only percentage field remains unsupported and cannot be filled.
It uses no LLM credentials and does not apply a reviewed semantic manifest.
Both language cases pass. This proves the generic pipeline can use an
unfamiliar fillable XFA form end to end while keeping the fields review-required;
it does not claim whole-schedule coverage. The manually produced English
sample renders `2024`, `1234.56`, and `2025-04-21` in their expected page-three
cells. The full generic runtime suite passes (16 tests). See
`tests/test_generic_runtime.py::test_manifest_free_t1_schedule3_intake_fill_readback`.

### 2026-10-22: acquire T1 Schedule 3 from live CRA pages in both languages

Ran the public `intake-cra-page` command against the English and French CRA
5000-S3 landing pages. Each page listed three PDF candidates; deterministic
selection chose the fillable 2025 PDF for its language. The extracted page
purpose is retained in `intake_discoveries`, alongside the landing-page hash,
PDF URL/hash, language, title, and candidate list. Intake found 120 XFA
fields, 122 widgets, and 437/461 text spans; results remain review-required.
The selected PDFs match the locally pinned bilingual Schedule 3 sources by
SHA-256. Re-running both commands with `--offline` reused the exact evidence
and retained clean SQLite integrity and zero foreign-key violations. See
`build/manual-test/live-t1-s3.sqlite` and the offline commands in
`specs/testing-the-library.md`.

### 2026-10-22: preserve numbered options separately from box/case references

Generic intake now records `Option N` as a first-class
`printed_option_identifier_candidate`, including on T1 Schedule 3's nine
Boolean controls. Its original `printed_identifier` remains independently
available; Schedule 3 labels identify these controls as options 1–9, while
Schedule 97's line-300 boxes retain parent line 300 plus their separate box
numbers. Rule-reference matching explicitly requires a Box/Case label, so a
rule citing Box 1 cannot accidentally match an unrelated Option 1. The
extractor version is 17. Real-PDF regressions cover both forms and verify the
identifier pair in generic XFA read results; Schedule 3 is checked in English
and French. Validation: the full generic-intake suite passes (37 tests), the
Schedule 3 review→manifest→fill/readback E2E passes bilingually, and the sample
T1/T2 manual smoke script passes all four language/return cases. See
`tests/test_generic_intake.py::test_real_t1_schedule3_option_numbers_are_separate_from_line_identifiers`
and the Schedule 97 rule-reference test below.

### 2026-10-22: run online CRA-page intake on a real schedule

Executed `intake-cra-page` against the official T2 Schedule 97 landing page,
selected the exact 2021 fillable PDF from its eight listed candidates, and
stored its extracted evidence in a fresh SQLite database. The downloaded PDF
hash matches the pinned local EN artifact. Intake captured localized source
metadata and purpose text, 141 text spans, 19 widgets, and 23 XFA fields while
keeping the result review-required. The command and output contract are
documented in `specs/testing-the-library.md`; this verifies real online
acquisition without claiming semantic approval or tax-rule execution.
The run also exposed a language-detection false positive: an English form's
French-availability footer and cited French title outweighed its own language
cues. Detection now discounts generic document words and scores more specific
tax-form vocabulary. English and French Schedule 97 fixtures classify
correctly, the bilingual T4 regression still passes, and intake extractor
version 14 forces cached stages to replay the updated detector.
Inspection of the same form found a wrapped eligibility instruction truncated
after “separate tax” because overlapping text-line boxes exceeded the old
continuation tolerance by a fraction of a point. The rule paragraph join now
allows bounded font-box overlap in aligned continuations (rule extractor v7).
A real-PDF regression verifies the complete instruction, all four source text
spans, and the union bounding box while retaining review-required/text-only
status.
The same form's English and French line-300 eligibility rules, printed box
references, source spans, and bounding boxes are now checked as localized raw
intake records. Differing paragraph grouping stays attached to source evidence
instead of being treated as executable logic.
Rule references such as Box 01 / Case 01 also resolve to their checkbox
candidate by exact XFA accessible-label evidence, even though that candidate's
primary printed identifier remains parent line 300. These links are persisted
as unresolved, review-required suggestions with a distinct match method; the
candidate is not silently promoted to a verified semantic target. The option
number is now a first-class `printed_option_identifier_candidate` in SQLite
and the JSON result alongside `printed_identifier=300`. Generic `read-intake`
and fill reports preserve the same pair of identifiers, and both runtime schema
copies now require the nullable option identifier. Extractor version 16 replays
old databases.

### 2026-10-22: execute generic single-choice review and PDF roundtrip

Extended the reviewed generic checkbox-group path to an exclusive T2 Schedule
97 line 300 selection. The bilingual candidate spans two pages and distinct
XFA paths; the proposal preserves all 11 printed options (including the gap in
box numbering), and explicit review binds each localized label to its native
PDF appearance export. Fresh catalog ingestion, fill, and readback now pass in
both languages with all 11 widget bounding boxes and clean SQLite integrity.
An ingestion regression also tampers with one approved widget export and
confirms the native-appearance check rejects the manifest.
This gives a runnable real-PDF test of the library's review-to-runtime path:
`uv run pytest -q
tests/test_bilingual_xfa_pairs.py::test_real_t2_schedule97_single_checkbox_group_review_ingest_fill_readback`.
It proves this form slice works without an LLM; it does not mean arbitrary CRA
forms are fully discoverable or executable without source-specific review.
See `specs/testing-the-library.md` for the runnable test and the earlier T1
Schedule 3 multi-select test.

### 2026-10-22: review and execute a bilingual repeated-checkbox mapping

Completed the Schedule 3 line 17906 slice from manifest-free PDF intake through
bilingual pairing, explicit reviewer approval, hash-pinned manifest generation,
catalog ingestion, multi-selection fill, and readback. Ingestion rechecks the
ordered XFA instances, localized option text, each distinct native button
widget, and its appearance export before storing the normalized `multi_enum`
field and nine option/widget bindings. The real-PDF E2E selects options 2, 5,
and 9 in English and French, reads the same ordered values and all nine
bounding boxes back, and verifies SQLite integrity and foreign keys. Validation:
`uv run pytest -q
tests/test_bilingual_xfa_pairs.py::test_real_t1_schedule3_repeated_checkbox_group_review_ingest_fill_readback`
passes. The reviewed E2E bypasses the older Schedule 3-specific choice adapter,
so it proves that the generic manifest normalizer alone creates the field and
widget bindings; a tampered PDF export is also rejected. The full bilingual-
pair suite passes (13 tests). Compilation, JSON-schema parsing, and
`git diff --check` also pass. This completes this document slice; other form
families still need their own generic discovery/review/runtime coverage.

### 2026-10-22: identify and pair generic repeated checkbox groups

The bilingual generic pipeline now recognizes ordered checkbox option groups
when it finds consecutive option labels, one distinct widget suffix per
option, and a localized direction to select the applicable boxes. It emits
one review-required line-17906 `multi_enum` proposal with all nine localized
labels, candidate IDs, XFA on/off values, and distinct widget geometry per
language. Proposal persistence rereads the SQLite source rows, field
labels, option sequence, XFA states, and widget paths; a tampered widget binding
is rejected before persistence. The public-CLI E2E verifies both languages,
nine options, the non-applicable review status, proposal storage, SQLite
integrity, and foreign keys. It passes alongside the full bilingual-pair suite
(12 tests); the generic intake/runtime suites also pass (48 tests), and the
extractor-v13 association, replay-metadata, and stale-cache regressions pass
(3 tests). This advances discovery into persisted review proposals but does
not yet approve the group into catalog manifests or enable generic multi-select
fill/readback. Evidence is retained under
`build/manual-test/s3-multi-v13.sqlite` and
`build/manual-test/s3-multi-pairs-v13.json`; the earlier v12 DB and draft are
preserved as pre-change evidence.

### 2026-10-22: review bilingual dropdown options against native PDF exports

Generic XFA drafts now retain hash-pinned source option lists. Dropdown review
requires explicit per-language labels and PDF export values, rereads the exact
source PDF by its intake hash, and captures the native `/Opt` display/export
pairs. The reviewed manifests contain both semantic field mappings and
`xfa_option_mappings`; catalog ingestion checks option order, localized labels,
native export pairs, and a one-to-one export assignment before storing the
mapping. The bilingual T1 province test reviews all 14 options, ingests the
generated manifests, and fills/reads `BC` (English) / its source value `1`
(French) through the catalog runtime. It still requires explicit reviewer
decisions and does not infer tax logic. See
`tests/test_bilingual_xfa_pairs.py::test_real_bilingual_t1_province_choice_list_pairs_and_roundtrips`
and `specs/testing-the-library.md`.

### 2026-10-22: review and roundtrip bilingual Yes/No radio groups

Extended generic review and manifest ingestion for a narrowly validated XFA
Boolean radio group. Approval requires a unique XFA dataset path, a two-state
localized Yes/No (Oui/Non) exclusive group, one native button field, and two
verified radio widgets with appearance states. Ingestion now persists both
widget bindings only after the XFA option values match the native button
options; the reviewed-field normalizer is versioned as v2. The Schedule 74
line-102 E2E generates the bilingual proposal, reviews it, ingests both
manifests, fills both Boolean states, reads them back,
and checks localized descriptions, both widget bounding boxes, and SQLite
integrity. Both languages and both states pass; no artifact capability is
promoted by the review stage. The combined bilingual-proposal, XFA-review, and
ingest-tree regression run passed (35 tests); the focused Schedule 74 test
passed again after the normalizer version update. See
`tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2sch74_review_roundtrips_boolean_radio_group`
and `specs/testing-the-library.md`.

### 2026-10-22: review explicit AcroForm-only XFA bindings

Generic bilingual XFA review now rechecks persisted binding metadata instead
of assuming every proposal uses the XFA dataset. It emits an XFA-dataset
mapping only for a unique matching dataset path, or an AcroForm-only mapping
when intake recorded an explicit no-bind result and exactly one native widget
matches. The manifest includes the verified PDF field path/type and keeps the
raw accessible label separate from optional localized reviewer descriptions.
The bilingual T2 Schedule 11 regression reviews the first relationship-code
cell as a field key, ingests the resulting manifests, and fills/reads it in
both languages with localized descriptions and bbox evidence; both SQLite
catalogs pass integrity and foreign-key checks. This extends the generic
review stage to a distinct binding mode while retaining explicit human review.
Validation: `uv run pytest -q
tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2sch11_review_supports_acroform_only_field_keys`
passes. See `cra_forms/bilingual_xfa_review.py` and
`specs/testing-the-library.md`.

### 2026-10-22: make generic bilingual review usable from the command line

Added checked-in Schedule 49 line-495 review and synthetic-value examples and
documented the full manual path: bilingual PDF intake, XFA pairing, proposal
drafting, explicit review, reviewed-manifest output, fresh catalog ingestion,
and catalog-runtime fill/readback. Executed the documented path for both
languages against the pinned PDFs; both returned `234.56`, and both catalogs
passed SQLite integrity and foreign-key checks. Artifacts are retained under
`build/manual-test/sch49-manual.mfU8GqIQ/`. This remains a one-field reviewer-
approved example; it does not promote whole-form capability or execute tax
rules. See `specs/examples/t2sch49-line495-review.json`,
`specs/examples/t2sch49-line495-values.json`, and
`specs/testing-the-library.md`.

### 2026-10-22: approve generic bilingual XFA proposals into catalog manifests

Connected the generic bilingual Schedule 49 proposal flow to explicit review
and ordinary catalog ingestion. The new `review-bilingual-xfa-mappings` CLI
revalidates persisted source evidence and both source-manifest hashes, requires
explicit approve/exclude decisions, emits bilingual reviewed manifests, and
leaves unmentioned proposals review-required. A real-PDF E2E approves line 495,
excludes one candidate with a rationale, leaves 18 unreviewed, ingests each
generated manifest into a fresh catalog, and fills and reads line 495 through
the standard catalog runtime in both languages. A tampered source hash is
rejected before output creation. Review is not catalog application or a
whole-artifact capability promotion; tax rules are still not executed.
Validation: `uv run pytest -q
tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2_schedule49_builds_persisted_bilingual_fill_proposals`
passes. The procedure is recorded in `specs/testing-the-library.md`.

### 2026-10-22: infer bilingual identifier candidates from numeric XFA labels

The generic XFA pairing stage previously copied a numeric PDF control's
structural `decimal` type even when both localized labels clearly named an
identifier. It now proposes `identifier` only when English and French labels
independently match explicit identifier wording (for example, registration /
account number and numéro d'agrément / numéro de compte). The method is
recorded, and proposal persistence verifies both source labels and permits only
this narrow type refinement. T4 Boxes 50 and 54 now produce bilingual
identifier candidates; T2 Schedule 1's Business Number is a field-key
identifier and roundtrips with a leading zero. T4 Box 14 remains decimal.
Every proposal stays review-required and non-applicable to the semantic
catalog. Validation: all nine bilingual-XFA-pair tests and all fourteen
generic-runtime tests pass; compilation and whitespace checks pass. See
`cra_forms/bilingual_xfa_pairs.py`,
`tests/test_bilingual_xfa_pairs.py::test_manifest_free_t4_pairing_refines_numeric_identifiers_with_bilingual_labels`,
and `tests/test_bilingual_xfa_pairs.py::test_manifest_free_t2_schedule49_builds_persisted_bilingual_fill_proposals`.

### 2026-10-22: carry a new bilingual T2 PDF through proposal storage and fill

Extended the manifest-free Schedule 49 example beyond independent language
intakes. The bilingual generic XFA pairer finds 36 outcomes: 19 exact path
matches, one printed-line/type match, and 16 unresolved or unavailable
counterparts. Drafting persists 20 common field proposals and 40 localized
records into the generic intake SQLite database; all remain review-required
and inapplicable to the semantic catalog. The new CLI E2E verifies localized
line 495 descriptions/types and widget geometry, blank reads, proposal-keyed
request generation, fill, and exact readback in both PDFs. It also checks
proposal persistence, SQLite integrity, foreign keys, and coverage reporting.
Validation: the focused new test passes. This extends generic discovery into
persisted bilingual review and execution without claiming semantic approval.

### 2026-10-22: exercise the real-PDF user smoke test bilingually

Added `tools/smoke-test-sample-forms.sh` to make the implemented T1/T2
input/output paths directly testable in both languages. It creates four fresh
SQLite databases, intakes English/French T1 5000-R through the manifest-free
path, ingests English/French T2 through their reviewed manifests, fills all
four with synthetic values, and checks exact readback plus localized
descriptions and bbox evidence for selected fields. Each database passes
SQLite integrity and foreign-key checks. The generated PDFs and JSON reports
are retained in a unique directory under `build/manual-test/`. Added a French
T2 values example and documented the command in `specs/testing-the-library.md`.
The bilingual script passed; this is a selected-field smoke test, not whole-
form semantic completeness or tax validation.

### 2026-10-22: extract bilingual column instructions from generic T2 intake

Schedule 49 generic intake initially omitted all four numbered column
instructions because its directive detector recognized imperative openings
but not `Column 1:` / `Colonne 1 :`. The versioned paragraph extractor now
recognizes those localized prefixes and follows their hanging-indent wrapped
lines. Fresh generic intake returns all four column instructions per language,
including the wrapped exclusion text under column 1 and the limit-allocation
directions under column 4, with source spans and geometry. The results remain
review-required and text-only; this does not execute their tax rules. The
manifest-free bilingual Schedule 49 CLI test asserts the four localized rules
alongside candidate extraction and field roundtrip. The result schema is synced
to extractor v6. Eight focused tests pass; the complete generic-intake and
offline-harvester suites pass (47 tests). The full 2,534-entry discovery
snapshot has now replayed offline with zero failed PDF intakes: 2,472 PDF
intakes are current, 62 entries remain terminal non-PDF outcomes, and zero
entries are pending refresh. A full database integrity scan remains
outstanding. See
`cra_forms/generic_intake.py`, `cra_forms/schemas/generic-intake-result.schema.json`,
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule49_intake_fill_readback`,
and `specs/evidence/cra-index-harvest-v6-refresh-2026-10-22.md`.

### 2026-10-22: exercise manifest-free intake on a new bilingual T2 schedule

Added a no-LLM public-CLI regression for the pinned English and French T2
Schedule 49 PDFs. Each case uses the generic intake path without the schedule's
catalog mappings, extracts more than 24 review-required field candidates with
localized descriptions and widget geometry, reads a blank associated-corporation
name, fills row 1 by hash-pinned candidate ID, and reads the value back from the
output PDF. Both language cases pass. This shows a new document can use the
generic extraction and runtime path before semantic review; it does not promote
the generic candidates to reviewed fields or claim full-form support. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule49_intake_fill_readback`
and `specs/testing-the-library.md`.

### 2026-10-22: map and roundtrip the bilingual T2 Schedule 50 table

The pinned T2SCH50 shareholder schedule now normalizes its three corporation
header controls and the twenty no-bind percentage inputs in addition to the
forty repeated row fields already inferred from accessible printed-line
descriptions. Each language now exposes 63 candidates: 31 text, 11 identifier,
one date, and 20 percentage values, with localized source labels and widget
geometry. Added exact-path manifest mappings and a no-LLM public-CLI test that
reads the blank fields, fills all ten shareholder rows plus the header, and
reads all 63 values back with SQLite integrity and foreign keys checked. Both
language cases pass. Hash-pinned scope accounting promotes read/fill for these
tax fields while excluding the Clear Data action and English internal
hyphenation metadata. The independent PDF.js check sees all 63 filled fields in
both languages. The catalog and 1,267-form inventory show 63 fields and bboxes
per language; applicability is unevaluated and tax logic is not implemented.
See `specs/t2-schedule50-ingestion.md` and `tests/test_t2_schedule50.py`.

### 2026-10-22: assert complete T2 control accounting in both languages

The current bilingual T2 describe contracts report complete accounting and
semantic coverage, with zero unclassified PDF fields, widgets, or XFA fields.
The 14 remaining XFA paths in each language are classified as Clear Data,
warning, or informational-note controls. Strengthened the full writable-slice
CLI test to assert those coverage facts and the exact non-tax classification
set before it fills all 317 writable fields. Both English and French cases
pass (`tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli`,
2 passed). Whole-return tax calculations remain outside the runtime.

### 2026-10-22: make the French generic T1 smoke test directly reusable

The manual T1 guide previously explained that French candidate IDs must be
created from intake output, leaving the test PDF harder to try by hand. Added a
French request pinned to the exact official 2025 PDF hash and expanded the
guide with copyable intake, fill, and readback commands. The bilingual T1
public-CLI regression now checks that both English and French checked-in request
examples exactly match the fields discovered from their pinned PDFs. The T1
generic CLI test passes in both languages (2 cases), and independent SHA-256
checks confirm both request hashes match their PDFs. Generic T1 and T2 intake,
fill, and readback tests also pass across three language cases. The library
still labels generic field mappings `review_required`.

### 2026-10-22: run the documented T1/T2 sample PDFs

Executed the manual public-CLI smoke workflow on the pinned English 2025 T1
5000-R and T2 PDFs without an LLM. T1 generic intake, fill, and readback
returned `Codex`, `Pipeline`, `BC`, and `1234.56`, with field descriptions,
candidate types, and widget bboxes; its semantic mappings remain
`review_required`. T2 catalog ingestion, line-011 fill, and readback returned
`123 Example Street`. PyMuPDF raster outputs were visually inspected and show
the values in the expected regions. Artifacts and JSON results are in
`build/user-validation-now/`, and the repeatable procedure is documented in
`specs/testing-the-library.md`. The optional PDF.js checks were also attempted
but Chromium could not launch because `libatk-1.0.so.0` is absent in this
runtime; no PDF.js appearance pass is claimed. Tax validation remains
unimplemented.

### 2026-10-22: expose bounded intake failure details in the report

`report-intake` now includes the 50 most recent generic-intake failures with
the input PDF hash, run ID, error type/message, and timestamp, plus the count
of older failures whose details were omitted. The result schema is mirrored
under `specs/schemas/`. Tests verify first-attempt parse errors and failed
reingest errors are visible, and that details remain capped at 50. The full
`tests/test_generic_intake.py` suite passes (33 tests).

### 2026-10-22: invalidate cached intake when PDF tools change

The resumable CRA-index harvester now checks the latest generic intake stage
record before skipping a completed form or reusing its PDF intake. A run is
current only when the PDF/rule extractor versions, OCR policy, Python, pypdf,
PyMuPDF, and Tesseract versions match the current runtime; missing or failed stage
records trigger a replay from the hash-pinned artifacts. The offline refresh
regression changes only the recorded pypdf version and confirms the cached
PDF is reprocessed without network access. The full
`tests/test_harvest_index.py` suite passes (14 tests).

### 2026-10-22: persist generic PDF intake stage provenance

The raw intake database now appends a `generic_pdf_intake` stage-result row
inside the same SQLite transaction as each successful extraction snapshot.
Each row records the input PDF hash, extractor and PDF-rule extractor
versions, Python/pypdf/PyMuPDF versions, source/configuration values,
review-required outcome, and page, field, widget, XFA, text, and OCR counts.
The intake result exposes its
`stage_run_id`, required by the mirrored CLI result schema. Failed reingests
are recorded after the replacement transaction rolls back, preserving the
prior snapshot while retaining the error type and message. First-attempt parse
failures are also logged by input hash before any document row exists, and
appear in `report-intake` with zero ingested documents. The report includes
bounded recent error details. A migration removes
the old stage-result foreign key so failure rows can represent such inputs.
Tests cover successful replay, failure rollback/logging, legacy-schema
migration, and the real bilingual T4 XFA CLI contract. `report-intake` surfaces
stage counts by stage/status/extractor version and the latest outcome per
document; its schema is mirrored under `specs/schemas/`. The full
`tests/test_generic_intake.py` suite passes (33 tests).

### 2026-10-22: verify atomic rollback for generic PDF reingest

Added a failure-injection regression that reingests an already catalogued PDF,
raises after the replacement rows have been inserted, and verifies SQLite
retains the previous metadata, pages, controls, candidates, foreign keys, and
integrity. Running the complete intake suite also found that the shipped
intake-result schema rejected `detected_language: "bilingual"` on the real
T4 XFA artifact; both schema copies now accept that observed status.

### 2026-10-22: enforce generic PDF runtime result contracts in the CLI

All generic `read-intake*` and `fill-intake*` commands now validate their
machine-readable result against the shared runtime schema before printing it.
The schema is mirrored under `specs/schemas/`. A CLI regression injects an
invalid read result and confirms the command emits an error without emitting
invalid JSON on stdout. The complete generic runtime suite passes (12 tests),
covering AcroForm, XFA, and static-cell operations against synthetic and real
CRA PDF fixtures.

### 2026-10-22: validate the CRA-wide reconciliation handoff

The `reconcile-cra-form-index` CLI now validates its assembled output against
the shipped reconciliation schema before writing or printing it. The schema
is also mirrored under `specs/schemas/`. A regression confirms invalid
reconciliation output is rejected without creating the requested output file;
the pinned bilingual reconciliation evidence validates with 1,268 entries.
The reconciliation CLI suite passes (2 tests), including schema parity and
the package/index/catalog evidence joins.

### 2026-10-22: enforce CRA-wide index discovery and harvest result contracts

The public `discover-cra-form-index` and `harvest-cra-index` commands now
validate their results against the shipped schemas before emitting JSON. This
gates the broad inventory source and its page/PDF harvest output, including
the per-run pending-refresh coverage used to resume large batches. Offline
bilingual index replay rejects malformed official URLs; harvest CLI coverage
confirms valid batch output is emitted and schema-invalid output is withheld.
The complete index-discovery and harvest suites pass (17 tests), including
extractor refresh, retries, and partial batches.

### 2026-10-22: validate bilingual T2 schedule discovery inventories

The `discover-t2-schedules` CLI now validates its result against the shipped
T2 inventory schema before writing or printing JSON. This protects the
reference/index join used to generate schedule manifests, including explicit
unpublished-by-CRA outcomes. Tests validate the 28-schedule bilingual return
inventory and the 140-entry official-index inventory, exercise offline replay
through the public CLI, and check hash-pinned Schedule 92 publication
evidence. The full `tests/test_document_dependencies.py` suite passes (10
tests); schema mirror, compile, and whitespace checks pass.

### 2026-10-22: validate bounded package crawl results

Added a shipped schema for `discover-crawl` results and made the CLI validate
the complete crawl before writing or printing it. The schema checks each
hash-pinned page record, localized resource candidates, edge status and
provenance, crawl bounds, and partial-run issues. Tests cover a bounded
English crawl, offline replay, page-limit partial output, malformed nested
page hashes, and CLI output. All seven pinned T1 package crawls also validate,
including the 2025 national crawl with 16 pages and 284 sourced edges. The
full discovery suite passes (18 tests); schema mirror, compile, and whitespace
checks pass. A full offline public-CLI replay of that pinned national crawl
also passes the shipped schema and is retained at
`build/manual-test/t1-national-crawl-validated.json`. Candidate semantics
remain review-required.

### 2026-10-22: validate discovery evidence before generating manifests

`manifest-from-discovery` now validates its selected page against the shared
discovery-result schema before deriving edition metadata and a PDF source
link. Invalid evidence returns the stable `INVALID_INPUT` code and leaves no
manifest output behind. The regression generates a valid manifest from the
pinned 2025 English 5000-R landing page, rejects a malformed resource URL,
and then ingests through the existing hash-pinned manifest path. The T1
package-crawl manifest test and the public `intake-cra-page` → PDF → SQLite
test also pass under the shared URL checker (3 focused tests).

### 2026-10-22: validate one-page discovery before manifest generation

Added a shipped schema for the official landing-page discovery contract and
made the `discover` CLI validate its result before writing or printing it.
The contract requires a sourced form/language identity, page hash, localized
metadata candidates, and typed resource links that remain review-required.
The test validates six pinned bilingual T1/T2 discovery snapshots and their
deterministic HTML replays, and rejects a malformed resource URL. The full
`tests/test_discover.py` suite passes (16 tests). This gates the first stage
feeding manifest generation; it does not promote candidates or decide form
applicability. A public-CLI replay of the pinned English T2 landing page also
passes and emits 56 typed resource candidates at
`build/manual-test/discovery-smoke.json`.

### 2026-10-22: enforce URL formats in output-contract validation

The installed `jsonschema` package has no optional RFC URI checker, so merely
enabling `FormatChecker` left `format: uri` as a no-op. Added one shared
contract validator that checks HTTP(S) authorities, whitespace, IPv6 syntax,
and ports without an extra dependency. The agent-facing generic-intake,
intake-page, coverage-report, and package outputs now use that validator.
Package tests prove both missing source hashes and malformed link URLs are
rejected; the full national/regional/bilingual package suite passes (7 tests).
Real bilingual T1 generic intake/fill/readback and static-layout intake also
pass (3 cases total); compile, schema-mirror, and whitespace checks pass.

### 2026-10-22: validate the raw PDF intake result contract

Added a versioned, shipped JSON Schema for the first structural extraction
result and made `intake-pdf` validate against it before returning JSON. It
accounts for empty or failed-to-read XFA as explicit status data, OCR page
counts and diagnostics, source identity, and the optional review-only static
layout report. The bilingual real T1 intake → describe → fill → readback
regression validates both the initial intake and description envelopes. A
separate AcroForm/vector-cell CLI test validates the optional static-layout
result. Both tests pass (3 cases total); the spec and installed schemas match.
Candidates remain review-required through the handoff.

### 2026-10-22: validate generic intake descriptions before CLI output

`describe-intake` now validates its extracted field, geometry, localization,
and written-rule envelope against the shipped generic-intake result schema
before emitting JSON. This closes the gap between a stored structural intake
and the agent-facing contract that consumes it: schema drift now fails during
the actual command run. The bilingual real-PDF 5000-R intake → describe →
fill → readback regression passes (2 language cases); compilation and
whitespace checks pass. Raw candidates remain review-required and this gate
does not promote inferred semantics.

### 2026-10-22: enforce the package inventory contract at the CLI boundary

The public `package` command now validates its result against a shipped JSON
Schema before emitting output. The contract requires the selected return's
identity, localization, and artifact records, and validates both forms of
crawl membership evidence: an exact landing-page link with source-page
hashes, or a selected return page present in the crawl. This makes schema
drift fail in ordinary user runs rather than only in tests. A regression
checks the national T1 crawl output, confirms the shipped and specification
schemas match, and rejects a membership link missing its source hash. The
package integration suite passes (7 tests), covering national, regional, and
bilingual package output through the validated CLI. JSON/schema parity,
Python compile, and `git diff --check` checks also pass.
The updated CLI was also run against the reviewed live 2025 5000-R catalog and
hash-pinned national crawl: it emitted a valid `partial_inventory` with five
source links establishing return membership, 115 discovered form candidates,
and 14 extracted dependencies. The report is retained at
`build/manual-test/t1-live-package.json`.

### 2026-10-22: complete live bilingual 5000-R structural pairing

Ran live `intake-cra-page` for the official English/French 5000-R landing
pages and selected the hash-pinned 2025 fillable PDFs. Each offline replay
returned `intake_complete`. The bilingual `describe-intake` response contains
295 XFA candidates per language, and the validated pair report contains 352
review-only outcomes: 109 exact-path pairs, 105 printed-identifier fallbacks,
11 runtime-unavailable bindings, 126 unmatched paths, and one ambiguous path.
SQLite integrity passes with zero foreign-key violations.

The live pair command exposed that `choice_list_candidate` was emitted by
generic intake but omitted from the bilingual pairing schema and its
writable-binding allow-lists. Added that supported runtime binding to the
pairer, draft persistence, fill-request builder, and schema. The new real-PDF
regression follows the province dropdown from bilingual pairing through draft,
hash-pinned request construction, fill, and readback in both languages. The
full `tests/test_bilingual_xfa_pairs.py` suite passes (7 tests). The mapping
stays review-required and does not promote itself into the semantic catalog.
Artifacts and pair reports are under
`build/manual-validation-2026-10-22/t1-live/`.

The generic raw-intake database is intentionally not accepted by `package`;
it has structural evidence but no normalized `forms` catalog. Ingesting those
same pinned PDFs through the reviewed bilingual 5000-R manifests creates that
catalog, after which `package` returns the T1 inventory in both languages.
`fill-package` writes synthetic line 10100 and reads back `42000.00`; PDF.js
independently confirms the value is visible in the expected widget. The
package report remains partial, leaves applicability unevaluated, and leaves
tax validation unimplemented. Extended the no-LLM `ingest-page` T2 Short
regression through `fill-package`, schema validation, and populated readback;
the focused test passes. This proves page-to-generated-manifest-to-catalog-to-
package execution for a supported return, while keeping raw candidate review
separate from semantic catalog promotion.

### 2026-10-22: exercise bilingual live-page intake and offline replay

Ran `intake-cra-page` against the current official T2 English and French
landing pages, selecting each 2026 fillable PDF explicitly because both pages
also list historical editions. In one SQLite database, discovery retained
the localized title and purpose and ingested 382 field candidates per
language; 321 candidates per language have widget geometry. The PDFs contain
30 English and 31 French rule candidates. Offline replay of each saved
landing page/PDF returned
`intake_complete` without duplicating records. The bilingual XFA-pair report
validates against its schema and contains 421 review-only pair outcomes: 207
exact-path matches, six printed-identifier fallbacks, 127 runtime-unavailable
bindings, 78 unmatched paths, two controls without a recognized UI control,
and one printed-identifier conflict. It creates no semantic mapping.
SQLite `quick_check` passes with zero foreign-key violations. The PDF and
HTML snapshots, reports, database, and earlier selected-field fill/readback
artifacts are retained under `build/manual-validation-2026-10-22/`.

Strengthened `test_intake_cra_page_runs_public_manifest_free_landing_to_sqlite_pipeline`
to remove common LLM credential variables and assert offline replay is
idempotent and leaves SQLite valid; it passes, as does the full
`tests/test_harvest_index.py` suite (14 tests). Candidate descriptions,
printed references, bilingual pairings, and rules remain review-required;
this is automatic official-page-to-structure ingestion, not semantic
approval.

### 2026-10-22: run the generic library against real T1 and T2 PDFs

Ran fresh public-CLI intake, description, fill, and readback sequences against
the pinned 2025 English 5000-R and current English T2 templates, using
synthetic values. T1's first name, last name, province choice, and line 10100
roundtrip exactly; T2's line 011 head-office address roundtrips exactly.
Both fresh SQLite databases pass `quick_check` and have zero foreign-key
violations. The generated PDFs are in
`build/manual-validation-2026-10-22/`, alongside the structured intake,
description, fill, and readback reports.

The manual `fill-intake` report correctly labels appearance as
`not_independently_verified`; a separate PDF.js check against each blank
baseline confirms the first-name field on T1 and line 011 on T2 are visible
with the expected values. The focused bilingual generic T1/T2 renderer tests
also pass (4 cases), using Ubuntu Chromium libraries extracted under `/tmp`
without changing system packages. The CLI roundtrip integration tests pass
(3 cases). These checks verify the generic read/write path for selected
controls and rendered appearance for one control per English PDF; they do
not establish tax-rule validity or complete semantic coverage of either
return.

### 2026-10-22: verify written-rule quotes and transfer identifiers before load

Manifest-declared written rules now have two ingestion gates: normalized rule
text must appear on the cited hash-pinned PDF page, and an explicit line/box
destination identifier must also appear in the localized rule text. The four
Schedule 348/351 English/French filing quotes were corrected against their PDF
wording. Tests reject invented rule text and a transfer targeting line 568
when its source says line 569. The staged bilingual tree-ingestion regression
now includes both Schedule 348 editions, verifies three source-quoted rules
per language, and confirms replay is idempotent. Validation: the schedule
suite passes (8 tests), and the focused batch tree test passes.

### 2026-10-22: detect bullet-prefixed use and claim directions

The manifest-free PDF rule extractor now recognizes common leading bullet
glyphs and English `To claim` / French `Pour demander` directive openings.
This recovers the first-page use condition and filing package from Schedule
348 and Schedule 351, while retaining exact source spans, geometry, printed
line references, and review-required/text-only status. Their generic intake
path now finds all three directions without using the reviewed manifests. The
pinned T2 return remains deterministic and LLM-free; its extracted directives
are now 30 English and 31 French (the prior 28-per-language baseline omitted
five bullet-prefixed instructions). The generic intake contract/schema was
advanced to extractor v12 / PDF rule method v5. The full generic-intake and
harvest suites pass (44 tests); public generic T1 and T2 CLI intake/fill/read
roundtrips pass (3 cases). The complete
offline, hash-verified replay processed all 2,534 inventory rows: 2,472 current
PDF intakes, 62 terminal non-PDF outcomes, and zero pending refreshes. All
2,469 PDFs are at v12. The refreshed report contains 24,813 PDF rule
candidates, 9,137 printed references, 15,998 identifier matches, 427 amount
phrases, and 899 reference-to-reference links; these remain review-required,
unresolved evidence. The report validates against its schema, SQLite
`quick_check` is `ok`, and there are zero foreign-key violations.

### 2026-10-21: persist bilingual written directions for T2 Schedules 348 and 351

Added a reusable manifest-driven `written_rule_candidates` stage for source-
cited prose instructions. It stores localized rule text and page provenance as
`written_only`, links a rule to a semantically mapped source field when the
manifest supplies its XFA path, and records explicit printed destination
references separately from executable behavior. The four bilingual Schedule
348/351 manifests now declare their use conditions, filing-document package,
and line-300 transfer. Ingestion verifies each declared quote is present on
its hash-pinned source page, records the verification method, and rejects
unsubstantiated text before catalog commit. The English/French Schedule 348/351
quotes were corrected against the PDFs. The transfer records connect Schedule
348 line 300 to Schedule 5 line 569 and Schedule 351 line 300 to line 568.
They remain written-only, and target resolution/value transfer are not
performed.

The schedule integration test verifies all three localized rules, their
source page, line-300 field association, printed destination reference, and
idempotent replay into SQLite and confirms that English/French rule keys join
to the same identities in one database. Validation: `uv run pytest -q
tests/test_t2_additional_certificate_schedules.py` (7 passed) and
`uv run pytest -q tests/test_ingest_tree.py` (9 passed); the latter confirms
atomic batch ingestion still works with source-quote validation.

### 2026-10-21: extend certificate-number mapping to T2 Schedules 348 and 351

The pinned Schedule 348 and 351 manifests now contain exact mappings for the
three corporation header fields in addition to the same 39 repeated table
fields: business number, corporation name, tax year-end, 19 certificate
numbers on line 100, 19 credit amounts on line 200, and the supplied total on
line 300. Both forms use the ordinary manifest-driven XFA mapping stage; their
dates join to nested PDF widgets through verified exact aliases. Each
language's first-page purpose is stored with source-PDF hash provenance. All
42 mapped widgets read and fill on both forms; each Clear Data action is the
sole catalogued non-tax exclusion, and no other XFA/PDF/widget items remain
unclassified. These scopes apply only to the pinned 2020 Schedule 348 and 2021
Schedule 351 editions. Their line-300 transfer directions and
eligibility/document instructions are not yet stored as normalized rules or
executed.

`tests/test_t2_additional_certificate_schedules.py` ingests each official
language artifact into a fresh SQLite database, checks localized
descriptions/types and bounding boxes, reads all 42 inputs blank, fills
synthetic corporation data and all 38 table cells plus the total, and verifies
exact readback and SQLite integrity. The independent PDF.js batch check
confirms all 42 values visibly render in both languages for both forms.
Validation: focused integration tests (4 passed), opt-in PDF.js tests (4
passed), and the clean 370-artifact replay followed by successful
hash-pinned Schedule 351 ingests in English and French. The catalog report and
1,267-form inventory are refreshed for all 370 artifacts and show each of
these two forms with 42 mapped fields and supported read/write scope in both
languages. Details are in
`specs/t2-schedule348-ingestion.md` and `specs/t2-schedule351-ingestion.md`.

### 2026-10-21: verify full mapped T1 and T2 return slices through the CLI

Ran the public CLI end to end against the pinned Ontario 5006-R and current
T2 return PDFs in English and French. T1 reads 272 mapped candidates, fills
and reads back all 256 writable values, preserves 16 read-only values, and
accounts for 28 excluded controls per language. T2 reads 318 mapped fields,
fills and reads back all 317 writable values, preserves its read-only RC
component, and accounts for 66 excluded controls per language. Both tests
reject attempted writes to read-only values and validate the complete read
envelopes against the JSON schema, including a page and four-coordinate
bounding box for every returned field. The public CLI reports visual appearance as
unverified. A separate PDF.js run passed all four bilingual renderer cases,
checking all 256 T1 and 317 T2 mapped writable fields for visible values.
Validation:
`tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli` and
`::test_t2_complete_writable_slice_through_cli` (four language cases passed).
These results establish complete mapped slices for these two editions, not
coverage of every CRA return or executable tax logic. Reproduction commands
are in `README.md`.

### 2026-10-21: connect printed source and destination references within rules

PDF rules that contain a source line/box and destination line/box mentions now
produce normalized source-to-destination relation rows, separate from
reference-to-field matches and amount-phrase links. `describe-intake` returns
both endpoint variants with a shared per-rule relation index; their candidate
field IDs remain visible, and every relation stays `review_required` and
`unresolved`. The bilingual 5000-R example links source line 76 to destination
lines 119 and 77 in each language. Backfilling the current v11 corpus yields
847 links across 22,077 rules; T1 5000-R contributes two per language. The
coverage report validates against its schema, SQLite `quick_check` is `ok`,
and there are zero foreign-key violations. The full generic-intake suite plus
the bilingual generic T1 and T2 CLI regressions pass (30 tests); these include
the T1 relation assertions and strict result-schema validation. These links
preserve wording and candidate endpoints; they do not transfer values or
execute tax rules.

### 2026-10-21: match printed rule references to same-document field candidates

Each normalized printed reference now has zero or more same-document field
match suggestions when a field candidate has the same exact printed
identifier and kind. Suggestions retain the source PDF hash, rule candidate,
reference and identifier positions, and target field candidate; they remain
`review_required` and `unresolved`. This preserves duplicate printed lines as
multiple candidates instead of guessing which occurrence a rule means. On the
full v11 corpus, 8,734 references produce 14,962 exact-identifier match
suggestions; none is promoted to a resolved target. The pinned T2 line-430
case demonstrates why: it matches two different XFA paths and both are
returned. An additive migration backfills the existing corpus without PDF
replay. `describe-intake` exposes matches under each reference, and
`report-intake` counts them separately. The updated report validates against
the coverage schema; SQLite `quick_check` and foreign-key checks pass.

References now also carry a conservative bilingual relation-role candidate:
`source`, `destination`, or `unspecified`, with the cue method recorded.
Explicit `from` / `de la ligne` cues produce source candidates; an action verb
paired with `on` / `à la` produces destination candidates. The role is
review-required evidence, not executable logic, and does not resolve a target.
The T2 line-430 instruction is classified as a source mention in both
languages, while its two matching field paths remain unresolved. Across the
8,734 corpus mentions, 2,823 are source, 3,437 destination, and 2,474
unspecified. Synthetic English/French cases cover line ranges and box targets;
an additive migration backfills old reference tables. The full generic-intake
suite passes (26 tests), and the bilingual T1/T2 generic runtime E2E passes
four language cases.

The next rule-to-field layer now extracts explicit lettered amount phrases
such as `amount L` / `montant L` and matches them against exact XFA path-leaf
names in the same PDF. When the directive supplies a page number, the candidate
must also have widget evidence on that page; this narrows T2's page-8 Amount L
to `xfa:00316` in both languages while leaving the printed line-430 source
matches separate. Without a page cue, all exact path-leaf matches are retained
to expose ambiguity. Phrase and match rows are normalized in SQLite and
returned by `describe-intake`; matches remain review-required and unresolved.
An additive migration backfills existing intakes. The full v11 corpus has 411
phrases and 153 field-path suggestions (3 with page hints), all unresolved.
Phrase mentions now also receive bilingual `source`, `destination`, or
`unspecified` role candidates. When a single rule contains both a source
printed reference and a destination field phrase, a normalized
`source_to_destination` relationship candidate links their mention indexes
and exposes both sides' field-match candidate IDs. It remains
review-required/unresolved and performs no transfer. The pinned T2 rule emits
one such candidate per language: line 430 remains two possible source fields,
while page 8 narrows Amount L to one destination field. Corpus replay finds
342 destination and 69 unspecified amount phrases, and three source-to-
destination candidates total; all remain unresolved. The full generic-intake
suite passes (26 tests), as does the bilingual T1/T2 generic runtime E2E (4
cases). The refreshed corpus report validates and SQLite integrity/FK checks
pass.

The generic runtime also has a hands-on T1 CLI recipe using a fresh SQLite
database, a hash-pinned four-field request, and a second read of the filled
PDF. From a fresh database this produced a complete four-field write and
returned the exact supplied first name, last name, province, and line-10100
amount. The focused bilingual generic T1 and T2 E2E tests pass all four
language cases. This exercises one-document use; whole-form tax validation
and independent PDF appearance checks are separate gates.

### 2026-10-21: normalize printed references inside written PDF rules

Each PDF-written rule candidate now has normalized child rows for explicit
English/French `line` / `ligne` and `box` / `case` mentions. Rows preserve the
exact mention, each printed identifier as a string (including leading zeroes),
whether it is a single value, list, or range, and review/resolution status.
They remain `review_required` and `unresolved`; the pipeline does not assume
that a line mentioned in prose is a destination or resolve it to a field.
`describe-intake` exposes these records and `report-intake` counts them by
kind, relation, review state, and unresolved state. An additive SQLite
migration backfills stored rule candidates, so the existing v11 corpus needed
no PDF re-extraction. The bilingual synthetic test covers lines 011–018,
boxes/cases 02, leading-zero preservation, schema migration, and SQLite
integrity; the pinned T2 CLI regression confirms line 430 references are
exposed. On the full corpus this produces 8,734 unresolved mentions (8,492
lines and 242 boxes) across 22,077 rule candidates. The coverage report
`specs/evidence/cra-index-intake-v11-structural-report.json` validates against
the updated schema. Validation: 29 generic-intake and bilingual T1/T2 runtime
tests pass; the bilingual XFA proposal suite adds six passes. Compilation and
full-corpus `quick_check` pass, with zero foreign-key violations.

### 2026-10-21: reconstruct wrapped directive paragraphs from PDF evidence

Generic PDF rule intake now joins a tightly aligned continuation line to an
English or French directive when the prior line has no sentence-ending
punctuation. It stops at punctuation, bullets, page changes, column shifts, or
large vertical gaps, retains every contributing source span, and expands the
bounding box to cover the complete paragraph. Extracted rules remain
`review_required` and `text_only`; no tax logic is inferred. Synthetic tests
cover English and French wrapped directives, geometry, and boundary behavior.
The pinned bilingual T2 CLI E2E still finds 28 directive candidates per
language, including a line reconstructed from three PDF spans. Generic intake
is now extractor v11; the offline replay is complete across 2,534 indexed
form/language entries: 2,472 current PDF intakes, 62 terminal outcomes, and
zero pending refreshes. All 2,469 unique PDFs are at extractor v11. The
coverage reports from the 26 resumable batches are retained under
`build/cra-index-harvest-v11-batch-001.json` through
`build/cra-index-harvest-v11-batch-026.json`; the bilingual T2 return pair was
also explicitly replayed first. The regenerated report at
`specs/evidence/cra-index-intake-v11-structural-report.json` validates against
its schema and records 22,077 bilingual PDF-written rule candidates, all
review-required and text-only. SQLite `quick_check` passes with zero foreign
key violations.
Validation includes the generic intake suite, bilingual T1/T2 generic runtime
roundtrips, schema validation, and compilation.

### 2026-10-21: persist reviewable written-rule candidates from PDF text

Generic PDF intake now identifies a narrow set of explicit English and French
directive openings in extracted text spans (for example, `Enter`,
`Calculate`, `Si`, and `Inscrivez`); fragments shorter than three words are
discarded to avoid records such as the isolated word `If` or the repeated
`when completed` page label. Same-baseline spans with horizontal gaps of at
most eight points are joined into one reading-order text run. Candidates are
stored in `intake_pdf_rule_candidates`, with a normalized child evidence row
for each contributing span, all tied by foreign keys to the hash-pinned PDF.
`describe-intake` returns the source page, spans, extraction methods, and
combined bounding box; `report-intake` separates PDF rule
candidate counts from landing-page rules. Every record remains
`review_required` and `text_only`; this does not reconstruct multi-line
paragraphs or implement tax logic. The generic PDF extractor is now v10 so
cached CRA artifacts are eligible for deterministic replay. A bilingual
synthetic-PDF E2E checks language attribution, rule candidate kinds, geometry,
same-hash replay, schemas, and SQLite integrity. A pinned official T2 return
E2E finds 28 candidates in each language edition; it verifies line-transfer
text reconstructed from three adjacent PDF spans and the resulting combined
bounding box, as well as stable candidate identities. The offline replay has
completed across the 2,534 indexed form/language entries in 10 resumable
batches: 2,472 have current PDF intakes, 62 are terminal non-PDF/ambiguous
outcomes, and none remain pending. All 2,469 unique PDF documents are at
extractor v10; SQLite `quick_check` passes with zero foreign-key violations.

### 2026-10-21: validate generic and mapped T1/T2 input/output paths on real PDFs

Ran the public-CLI mapped T1/T2 tests against the pinned 2025 T1 5000-R and
2026 T2 return PDFs in English and French: three cases passed. The T1 test
filled/read back all 252 mapped writable fields per language and independently
checked visible changes inside their widgets; the T2 test filled/read back its
mapped address and checked its evidence geometry. Then ran the manifest-free
generic T2 XFA intake/read/fill/readback regression and the bilingual generic
Schedule 1 proposal pipeline: three more cases passed. The latter exercises
144 review-required candidate fields per language through SQLite and PDF
readback. This verifies that users can run both the reviewed semantic catalog
path and the evidence-first generic intake path without an LLM. These tests do
not claim whole-form coverage or executable tax validation. Reproduction
commands are documented in `README.md`.

The generic path was also exercised directly on the 2025 bilingual T1 5000-R
accessible PDFs without manifests. Each eight-page PDF produced 295
review-required candidates: 260 English / 259 French candidates have a unique
native widget-path binding, with the rest lacking an exact native path. The
generic bilingual CLI regression fills two localized identity text candidates,
the identification-page province dropdown, and the decimal candidate inferred
as printed line 10100. It checks types, printed identifier, localized options,
bbox evidence, and exact readback by candidate ID. Both language cases pass
with common LLM API keys removed. The dropdown is enabled only when every XFA
option is sourced through the saved-value/label pairing and the ordered exports
and labels match the unique native PDF `/Ch` field; invalid values, editable
choices, and multi-select fields are rejected. An optional independent PDF.js
batch check verifies all four values appear in both language editions at the
expected widgets; both cases pass with PDF.js 5.4.624. Unfiltered generic reads
return all 295 candidates but remain partial in both languages: 242 values are
readable blank fields and 53 candidates are unsupported. The CLI reports this
explicitly rather than calling the return complete. Reproducible four-field
output PDFs, runtime readback reports, and
PDF.js appearance reports for both languages are saved in `build/manual-smoke/`.
Chromium's missing Ubuntu libraries were downloaded and extracted under
`/tmp/cra-pdfjs-libs`, without system package changes. The simpler first-name
fill outputs, SQLite catalogs, renderer reports, and screenshots are in
`build/manual-smoke/`. These checks cover four evidence-first fields per
language and do not promote candidates into semantic mappings or implement
tax logic. The sampled spouse self-employment XFA checkbox exposes raw states
`1`, `0` (default), and `2`, while its native PDF widget declares only `/1`
and `/Off`; the generic reader marks it unsupported and the writer refuses it
instead of coercing those values into a Boolean. Checkboxes remain unsupported
until their state mappings can be verified safely.

### 2026-10-21: report persisted bilingual proposal coverage

`report-intake` now counts hash-pinned bilingual proposal sets, common field
proposal records, localized records, review states, and sets per form. It
reports semantic mapping and ingest applicability separately, so zero approved
sets cannot be confused with a high raw candidate count. The report schema
remains strict, and databases with no proposals report explicit zero counts.
The Schedule 1 regression checks one set, 144 common proposals, 288 localized
records, review-required state, and zero promoted/applicable sets; the generic
intake report regression checks the empty case. See
`cra_forms/intake_coverage.py`,
`cra_forms/schemas/generic-intake-coverage-report.schema.json`,
`tests/test_generic_intake.py`, and `tests/test_bilingual_xfa_pairs.py`.

### 2026-10-21: roundtrip every generic Schedule 1 proposal in both languages

The Schedule 1 bilingual draft contains 144 proposals per language, each with
a runtime-supported XFA binding: 126 printed-identifier decimals and 18
path-key fields without printed identifiers (two identity headers and sixteen
repeated-table cells). The no-LLM CLI integration reads all blank values, fills
them with typed synthetic strings, and checks populated values and geometry in
English and French. Two fields whose XFA paths differ pair by unique printed
identifier/type; sixteen French `Cellule` paths align to English `Cell` paths
through a narrowly scoped component alias. Both remain review-required, and
the original language-specific paths stay in evidence. PDF.js independently
confirms all 144 values visibly in both editions. The existing scoped catalog
has one additional tax-year-end field whose generic XFA binding is unavailable;
this proposal set is not semantic approval or a whole-form readiness claim.
See `tests/test_bilingual_xfa_pairs.py`, `tests/test_pdfjs_render.py`, and
`README.md`.

### 2026-10-21: persist bilingual XFA proposals as normalized SQLite rows

The bilingual XFA crosswalk and mapping draft previously stopped at JSON, so
their candidate field identities and localized evidence were not queryable in
the intake database. `draft-bilingual-xfa-mappings --database` now persists an
immutable, content-hash-addressed proposal set with separate common field
proposals and per-language localizations. The records retain printed
identifier or a stable normalized-path field key when no number is printed,
occurrence, candidate type, source candidate ID/hash, localized description
and filling instruction, control states, XFA path, and widget geometry. A
schema migration permits true SQL NULL for absent printed identifiers.
Foreign keys tie localizations back to both the proposal and raw
intake candidate. Persistence revalidates source form/language/hash, candidate
identity, XFA path, type, UI control, and runtime binding; identical reruns are
idempotent, while edits create a distinct proposal-set version. The rows are
explicitly review-required and non-applicable, not accepted semantic fields.
Schedule 1's bilingual E2E now queries the persisted line-101 rows, verifies
both localized records and geometry, tests rerun stability, and rejects forged
path evidence before continuing through PDF fill/readback. See
`tests/test_bilingual_xfa_pairs.py`, `README.md`, and
`cra_forms/bilingual_xfa_pairs.py`.

### 2026-10-21: extend generic bilingual intake to T2 Schedule 1

Ran the same no-LLM XFA path against the pinned 2025 T2 Schedule 1 PDFs. Generic
intake found 155 XFA fields per language, with 126 exact paths supported by the
generic runtime, nine matched paths unavailable for writing, and 39
language-specific paths. It now drafts 288 localized candidates: two unique
printed-identifier/type fallbacks for lines 226 and 296, plus sixteen
path-aligned repeated-table controls using the French `Cellule`/English `Cell`
component alias and eighteen path-key fields without printed numbers. The
bilingual CLI integration roundtrips all 144 proposals per language, including
the identity headers, and PDF.js independently verifies their visible values.
This verifies a second document
family member without a form-specific normalizer; it does not assert that
Schedule 1 is semantically complete or whole-form ready.

### 2026-10-21: gate XFA proposals on executable runtime bindings

The bilingual crosswalk previously proposed exact-path fields even when the
generic XFA reader/writer classified their dataset or PDF bindings as
unsupported. Pairing now includes the generic runtime's per-candidate binding
status. The official T2 pair has 336 exact-path pairs: 334 have recognized UI
controls and two do not. Of the 334 interactive pairs, 207 have bindings
supported by the generic runtime and 127 are explicitly
`runtime_binding_unavailable`. After also requiring supported types,
identifiers, and bilingual labels, the mapping draft contains 328 localized
candidates. The 127
excluded pairs remain in the review queue and reserve their printed-identifier
occurrence where the bilingual identity agrees. The fill-request builder also
rechecks runtime binding status from each proposal's source evidence. The T2
regression asserts the counts and verifies the selected line-002 proposal has
a supported binding before its fill/readback path.

### 2026-10-21: verify the generic T2 XFA draft in an independent renderer

Extended the T2 line-010, line-002, and line-300 pipeline gates beyond native
dataset readback. The regular no-LLM CLI test now runs in both languages and
checks blank reads, semantic-ID request conversion, fill, and populated reads
for a Boolean radio, text, and exact decimal value. The opt-in PDF.js test runs
both Yes and No radio states plus the text and decimal fields against each
blank PDF. It confirms both radio options and visible values in English and
French; the cases passed with `CRA_PDFJS_RENDER=1`. The parameterized tests
keep the language parameter separate from fixture loading, so the two editions
are independently exercised.
Chromium needed Ubuntu ATK libraries absent from the container; they were
unpacked under `/tmp` and supplied through
`LD_LIBRARY_PATH`, with no system package changes. This closes the independent
appearance gate for these selected T2 fields in English and French; it does not
promote whole-form read/fill readiness.

The fill-request builder now also rejects drafts that no longer declare
themselves review-required/non-applicable, source evidence whose hash differs
from the selected language artifact, and candidates without a recognized XFA
UI control. It validates the generated generic request against the runtime
request schema. Unit regressions cover altered applicability, hash mismatch,
unknown IDs, and non-interactive controls; the real T2 PDF.js appearance gate
passes again after these checks.

### 2026-10-21: build generic fill requests from selected XFA field IDs

The T2 bilingual XFA draft used semantic field IDs for review, while
`fill-intake` accepts hash-pinned intake candidate IDs. Added
`build-bilingual-xfa-fill-request` to resolve explicitly supplied field IDs
for one language into the generic runtime request shape. It rejects IDs absent
from the draft, duplicate/ambiguous mappings, invalid source hashes, and
candidates whose evidence does not match that language's source PDF. The real
T2 line-002 E2E now uses this CLI bridge before fill/readback; a regression
checks an unknown proposed field ID is rejected. This keeps semantic proposals
review-required while making selected proposals directly executable. README
documents the invocation.

### 2026-10-21: retain source geometry in bilingual XFA mapping drafts

Localized mapping proposals previously dropped source-level evidence after
pairing. Each proposal now carries its source PDF hash, XFA field index and
template path, input/control type, observed candidate role and extraction
methods, plus widget bounding boxes with coordinate-space labels. This lets a
reviewer trace a proposed field to its exact source artifact and location, and
gives later deterministic fill tooling the geometry/control evidence without
re-querying the intake database. The real bilingual T2 line-002 roundtrip now
asserts hash, path, control role, and widget bounds survive the draft contract.

### 2026-10-21: keep XFA nodes without UI controls out of field mapping

The bilingual T2 crosswalk counted two exact-path pairs as unique field
candidates even though neither side had a recognized XFA UI control. Pair
reports now classify those pairs as `no_recognized_ui_control`, expose the
observed candidate role, and exclude them from mapping drafts and printed-box
occurrence assignment. This prevents notes and action nodes from shifting
occurrence numbers for actual fields. The official T2 pair now reports 334
unique UI-control path pairs and two no-control pairs (the historical 336
count included both). Regression coverage verifies the no-control pair remains
unresolved and does not reserve an occurrence. Validation:
`uv run pytest -q tests/test_bilingual_xfa_pairs.py` (3 passed), compileall,
and `git diff --check`.

### 2026-10-21: remove ambiguous cues from field-language scoring

The full v8 audit showed that the English word `case` could outweigh a
document's English source-language evidence in labels such as T2201's “Is this
the case all or substantially all of the time?” The same English cue set also
treated shared terms such as “Canada” and “pension” as English-only, causing
French line descriptions to be mislabeled. Extractor v9 removes those shared
terms and counts `Case` as French only when it precedes a printed number. When
the label no longer has decisive evidence, the page language is used as a
fallback. Regressions cover the English T2201 phrase, French `Case 002`, and a
French line label containing `canada.ca`; the pinned T4 EN/FR language tests
also pass.

The offline v9 replay refreshed all 2,469 indexed PDFs and 2,534 form/language
rows. Outcomes stayed at 2,472 complete, 54 no-PDF, and 8 ambiguous. The
T2201 phrase now uses English page-language fallback; French labels in the
English T5013 artifact remain correctly tagged French, and the four English
labels in the French T4 artifact remain tagged English. The refreshed report
is `specs/evidence/cra-index-intake-v9-structural-report.json`; it records
214,904 candidates, with 107,711 English and 107,193 French localizations.
SQLite `quick_check` is `ok` with zero foreign-key violations. The combined
generic intake/runtime/harvest suites pass after corpus refresh (43 tests);
compilation, JSON Schema validation, report validation, and `git diff --check`
are clean.

### 2026-10-21: expose observed field-control role per candidate

The corpus report counted XFA fields with and without recognized UI controls,
but `describe-intake` left them together in the same undifferentiated field
candidate list. Candidate contracts and generic read/fill results now include
`candidate_role` and `candidate_role_method`: AcroForm widget candidate, XFA UI
control candidate, or XFA field with no recognized UI control. These labels
describe only extracted structure; nodes without a recognized UI control stay
present and review-required, since that observation alone does not prove they
are irrelevant. A real T2 Schedule 301 fixture verifies ten UI-control
candidates and two no-control nodes, and the T4 XFA / AcroForm roundtrips
verify the role metadata survives runtime operations. Validation: the combined
generic intake/runtime/harvest suites pass (43 tests), with compilation and
`git diff --check` clean.

### 2026-10-21: carry field-language provenance into read/fill results

Extractor v8 already stored the localization language and its evidence method,
but the generic XFA/AcroForm runtime returned only the language tag. The
agent-facing `read-intake` and `fill-intake` fields now also return
`localization_language_method`, so a consumer can distinguish a field-label
language cue from page-language fallback without querying SQLite separately.
The runtime result schema declares the optional property for compatibility
with older intake databases, whose migration marks provenance as
`legacy_unspecified`. T4 XFA and synthetic AcroForm CLI tests assert the method
survives description → read → fill → readback. Validation: the combined
generic intake/runtime/harvest suites pass (43 tests), plus compile and diff
checks.

### 2026-10-21: localize bilingual PDF field labels individually

The same bilingual T4 PDF content detector returns `bilingual` for both the
English and French fillable PDFs. Intake had used that document-level result
as the language tag for every field localization, so all 85 English labels
and all 85 French labels were stored as `bilingual`. Extractor v8 now scores
candidate description/instruction text against conservative English/French
lexicons, records `localization_language_method`, and uses the supplied CRA
page language or a single-language document result only as a fallback. It
does not translate labels or guess when the available evidence is tied; that
case is tagged `und`. A regression on both pinned T4 PDFs verifies the public
`describe-intake` contract and the localization provenance. The English PDF
produces 85 English labels; the French PDF produces 81 French labels and four
English labels that are in fact English in the French artifact.

The additive SQLite migration preserves older databases. Extractor v8 was
replayed offline across the entire index corpus: all 2,469 unique PDFs and
2,534 form/language rows are current, with unchanged outcomes (2,472 complete,
54 no-PDF, 8 ambiguous). The report at
`specs/evidence/cra-index-intake-v8-structural-report.json` records 214,904
field candidates, of which 146,554 localizations use field-label language cues
and 68,350 use source-page-language fallback. SQLite `quick_check` is `ok`
with zero foreign-key violations. Verification: the combined generic
intake/runtime/harvest suites pass (43 tests); the added bilingual contract
assertions pass (2 tests); compilation, JSON Schema checks, report validation,
and `git diff --check` pass.

### 2026-10-21: document the four-path no-LLM smoke test

Revalidated the operator-facing E2E gates for official-page intake, XFA,
native AcroForm, and static-cell fill/readback. Added one copy/paste pytest
command to the README; its page-discovery fixture pins local HTML/PDF bytes,
and the other cases use pinned or generated PDFs, so the command needs neither
network access nor LLM credentials. It passes all four tests in 26.27 seconds.
This gate verifies pipeline execution across adapters; candidate semantics
remain review-required and tax-rule execution remains unimplemented.

### 2026-10-21: distinguish XFA nodes without recognized input controls

The full corpus report showed 7,672 candidates with `unknown` value type. A
direct XFA-field join confirmed those candidates have no recognized `ui`
control in the source XFA template; the source names include notes and clear
data actions. Added `field_candidates.by_control_declaration` to
`report-intake`, separating AcroForm widget fields, XFA fields with a
recognized UI control, and XFA fields without one. This is structural evidence
only: the candidates remain stored, their value types remain unchanged, and
all remain review-required. On the full 2,469-PDF corpus the new counts are
228 AcroForm widget candidates, 206,998 XFA fields with recognized controls,
and 7,678 XFA fields without recognized controls; the six-record difference
from the unknown-type count reflects fields whose value type is inferred from
other source cues despite lacking a recognized UI control. The report was
regenerated at `specs/evidence/cra-index-intake-v7-structural-report.json`.
Regression coverage uses both a pure AcroForm and a real T2 Schedule 301 XFA
PDF (10 recognized controls and two no-control nodes). Validation:
`uv run pytest -q tests/test_generic_intake.py tests/test_harvest_index.py`
(33 passed), `python -m compileall -q cra_forms tests`, and `git diff --check`.

### 2026-10-21: preserve bilingual PDF language evidence

The live 2026 T4 page identifies its accessible-fillable PDF as English, but
the PDF itself contains strong English and French signals. The old classifier
counted repeated French words and mislabeled it French. Structural extractor
v7 normalizes accents and punctuation, counts distinct language cues, and
returns `bilingual` when both languages have multiple strong signals. Same-hash
replays now refresh document metadata instead of retaining the old guess; a
supplied page language remains the source language used for field localization.
The pinned T4 regression tests English, French, and bilingual classification
and metadata refresh. The live official T4 intake replayed offline at v7, then
passed public read → fill → read for the employer name and both occurrences of
box 14. Validation: 24 generic intake/runtime tests, 14 harvest tests,
`compileall`, and `git diff --check` pass. At the time of this entry, the
CRA-index cache remained version-mixed; the full v7 refresh completed later in
this log. The first offline v7 batch processed 10 indexed form/language rows:
six complete PDFs
and four terminal no-PDF rows. Coverage preserved the 2,472 complete / 54
no-PDF / 8 ambiguous outcomes and reports 2,524 rows pending v7 refresh.
The next offline batch processed 100 rows (82 PDFs and 18 no-PDF outcomes).
The corpus now has 88 unique PDFs at v7, 978 at v6, and 1,403 at v5; saved
discovery outcomes remain unchanged, with 2,424 rows pending refresh.
The subsequent 100-row batch processed 88 PDFs and 12 no-PDF outcomes. It
brings v7 coverage to 176 unique PDFs and 34 current terminal non-PDF rows,
with unchanged saved outcome totals and 2,324 indexed rows pending refresh.
Another offline 100-row batch processed 90 PDFs and 10 no-PDF outcomes; the
corpus now has 266 unique PDFs at v7 and 44 current terminal non-PDF rows, with
the 2,472 / 54 / 8 source outcomes preserved and 2,224 rows pending. Several
legacy PDFs emitted recoverable cross-reference repair warnings; all 100 rows
completed and none were recorded as discovery failures.
The following batch processed 100 rows: 96 complete PDFs, two current
ambiguous-PDF outcomes, and two no-PDF outcomes. It brings v7 coverage to 362
unique PDFs and 48 current terminal non-PDF rows; the 2,472 / 54 / 8 saved
outcome totals are unchanged, with 2,124 rows pending v7 refresh.
One further 100-row batch refreshed 100 PDFs with no failures. The current
cache stands at 462 unique PDFs on v7, 604 on v6, and 1,403 on v5; discovery
outcomes remain 2,472 complete, 54 no-PDF, and 8 ambiguous, with 2,024 rows
pending refresh.
The next 100-row replay refreshed 98 PDFs and two no-PDF rows without
failures. Coverage is now 560 current complete entries, 50 current terminal
non-PDF entries, and 1,924 pending rows; 559 unique PDF documents are on v7.
Another 100-row replay refreshed 94 PDFs and six terminal outcomes (two
ambiguous selections, four no-PDF entries). It completed without failures and
raised current coverage to 654 complete and 56 terminal entries, with 1,824
pending; 653 unique PDFs now use extractor v7.
The following batch refreshed 100 PDFs and had no failures. Current coverage
is 754 complete indexed entries and 56 terminal outcomes; 753 unique PDFs are
at v7 and 1,724 indexed rows remain pending, with source outcome totals still
2,472 complete / 54 no-PDF / 8 ambiguous.
The next batch also refreshed 100 PDFs without failures. The cache now has
853 unique PDFs at v7 and 213 at v6; 854 entries are current-complete, 56 are
terminal, and 1,624 remain pending. The saved 2,472 / 54 / 8 outcome counts
are unchanged.
Another 100-row batch processed 98 PDFs and two no-PDF entries without
failures. Current coverage is 952 complete indexed entries, 58 terminal rows,
and 1,524 pending; 951 unique PDFs are at v7 and 115 remain at v6, with all
source outcomes preserved.
The next 100 rows all completed as PDFs with no failures. Current coverage is
1,052 complete indexed entries, 58 terminal outcomes, and 1,424 pending rows;
1,051 unique documents are now at v7, leaving 15 on v6 and 1,403 on v5.
The next 100-row offline batch refreshed 98 PDFs and made two ambiguous
selection rows current; no rows failed. Coverage is 1,150 current-complete
entries and 60 current terminal outcomes, with 1,324 pending. The cache now
has 1,149 unique PDFs at v7 and 1,320 at v5; no documents remain at v6.
Another 100-row batch refreshed 100 PDFs, again with no failures. This brings
the cache to 1,249 unique v7 PDFs and 1,250 current-complete indexed entries;
60 terminal outcomes remain current and 1,224 entries await refresh.
The next offline batch refreshed 100 PDFs with no failures. The corpus now has
1,349 unique PDFs at v7 and 1,120 at v5, with 1,350 current-complete entries,
60 terminal outcomes, and 1,124 rows pending refresh.
One more 100-PDF batch completed without discovery failures. The corpus is now
at 1,449 unique PDFs on v7 and 1,020 on v5; 1,450 indexed entries are current
complete, 60 terminal, and 1,024 remain pending.
The following offline batch refreshed 100 more PDFs without failures. It
brings v7 to 1,549 unique PDFs and leaves 920 at v5; coverage reports 1,550
current-complete entries, 60 terminal outcomes, and 924 pending rows.
The next offline replay refreshed 100 PDFs without failures, bringing v7 to
1,649 unique PDFs. The inventory now has 1,650 current-complete entries and 60
current terminal outcomes, with 824 rows pending; the 2,472 / 54 / 8 outcome
totals are unchanged.
Another 100 PDFs were replayed offline with no failures. Current coverage is
1,750 complete indexed entries and 60 terminal outcomes; 1,749 unique PDFs
are at v7 and 720 remain at v5, leaving 724 rows pending refresh.
The following 100-row replay also completed all PDFs without failures. The
catalog now holds 1,849 unique PDFs at v7 and 620 at v5; 1,850 indexed entries
are current-complete, 60 terminal, and 624 pending.
The full offline v7 replay then processed all 624 remaining rows: 622
`intake_complete` and two current ambiguous-PDF outcomes, with no
`discovery_failed` rows. Final coverage is 2,472 current complete entries,
62 current terminal outcomes, and zero pending refreshes out of 2,534 indexed
form/language rows. All 2,469 unique PDF documents now use extractor v7; the
saved discovery outcomes remain 2,472 complete, 54 no-PDF, and 8 ambiguous.
An offline one-row no-op confirmed the harvest skips all complete and
terminal entries. `PRAGMA quick_check` returned `ok`, and
`PRAGMA foreign_key_check` returned zero violations. The schema-validated,
offline no-op coverage output is retained at
`specs/evidence/cra-index-intake-v7-coverage.json`.

### 2026-10-21: report structural normalization coverage

Added the public `report-intake` command and a versioned JSON Schema so
structural intake can be measured separately from semantic approval. It
summarizes source-language/extractor counts, pages and OCR status, candidate
types and printed identifiers, bilingual descriptions/instructions, widget
bindings and geometry, static-cell candidates, landing-rule candidates, and
the index outcome ledger. Against the completed v7 corpus it reports 2,469
PDFs, 214,904 raw field candidates, 201,212 candidates with localized
descriptions, 21,432 with explicit fill instructions, 162,188 with widget
geometry, 133,413 static-cell candidates, 5,794 identifier/cell suggestions,
and 463 text-only landing-rule candidates. All 214,904 field candidates
remain `review_required`; this report does not promote them or claim tax
validation. The 29 OCR-unavailable pages are explicit. The schema-validated
full-corpus report is `specs/evidence/cra-index-intake-v7-structural-report.json`.
The public CLI regression uses a synthetic AcroForm and verifies the report
distinguishes extracted candidates from reviewed readiness. Focused
verification: 19 generic-intake tests and 14 harvest tests pass.

### 2026-10-21: return field identity metadata from generic runtime

Generic `read-intake` and `fill-intake` responses now carry the persisted
printed identifier, identifier kind, occurrence, localized description, and
localized fill instruction alongside each AcroForm or XFA value. This makes
runtime key/value pairs useful without a second database lookup and preserves
repeated printed boxes as distinct occurrences. The runtime result schema
requires the metadata. The no-LLM bilingual T4 CLI roundtrip checks both
occurrences of box 14, validates blank/readback/fill responses, and confirms
the metadata survives through the public command path. Focused verification:
`uv run pytest -q tests/test_generic_intake.py::test_t4_shared_xfa_roundtrip_through_public_cli_without_llm`
(1 passed), `python -m compileall -q cra_forms`, and `git diff --check`.
An additional live, no-LLM smoke run used the official 2026 T4 landing page
without supplying a form ID or title. It selected the accessible-fillable PDF,
stored 85 XFA candidates, 86 widgets, 628 text spans, the landing/PDF hashes,
and page-derived purpose evidence. Public `read-intake` → `fill-intake` →
`read-intake` roundtripped the employer name and both occurrences of box 14;
the returned metadata retained box number, kind, and occurrence. This confirms
the manifest-free route on a current CRA source. The PDF itself is bilingual:
the source landing page correctly pins `en`. The live test initially exposed
the bilingual-language classification error fixed in the subsequent v7 entry.

### 2026-10-21: filter landing-page rule boilerplate across the index corpus

The real-corpus audit found the v2 heuristic had retained repeated CRA page
operation/accessibility notices as if they were form rules (the top two EN/FR
notices occurred 1,210 and 1,119 times). The v3 matcher excludes those known
boilerplate patterns but keeps form-specific conditions and calculation
instructions. Persistence now replaces the candidate set for each exact
landing-page hash, so candidates removed by a new heuristic do not linger.
The offline v4 evidence refresh reprocessed all 2,534 language entries from
the pinned bilingual index and reduced 6,645 candidates to 463: 74 EN / 76 FR
calculation candidates, 74 EN / 214 FR eligibility candidates, and 2 EN / 23
FR form instructions. All remain `review_required`, `text_only` evidence; this
is not a complete rule inventory. The outcome counts remain 2,472 complete,
54 no-PDF, and 8 ambiguous; all 2,469 unique PDFs remain at extractor v5.

### 2026-10-21: refresh the pinned CRA-index intake corpus

An offline replay of the 1,267-ID bilingual index refreshed all 2,534
form/language discovery rows to landing-evidence v2 and extracted 6,645
review-required English/French rule-text candidates. It restored the same
explicit corpus outcomes as before the refresh: 2,472 `intake_complete`, 54
`no_pdf_link`, and 8 `ambiguous_pdf_candidates`, with no residual failures.
All 2,469 unique intaken PDF documents now use structural extractor v5. The
refresh also exposed and fixed two idempotency hazards: offline extraction
upgrades must keep a prior hash-verified PDF choice when it is still linked,
and skip decisions must inspect the document's actual extractor version. A
focused regression covers both conditions. The full harvest suite passes
(`uv run pytest -q tests/test_harvest_index.py`: 12 passed); schema validation,
`compileall`, and `git diff --check` also pass.

### 2026-10-21: scan full landing-page text for written rules

Rule candidate extraction now scans every paragraph collected from the CRA
page instead of only the first twelve paragraphs retained in the compact
landing evidence summary. The directive extractor and landing evidence
versions were advanced so existing index entries are eligible for replay.
The bilingual page-to-SQLite E2E places its English condition at paragraph 12,
outside the compact twelve-paragraph slice, and verifies that the candidate is
still returned and persisted.

### 2026-10-21: preserve landing evidence when PDF intake fails

The manifest-free landing-page ETL now stores parsed title/purpose evidence,
paragraphs, source hash, and localized text-only rule candidates even when PDF
fetching or structural extraction fails. The discovery remains
`discovery_failed` and retryable; successful HTML-stage evidence is not thrown
away with the downstream PDF failure. A regression forces an invalid-PDF
fetch and checks both the failure row and persisted rule candidate.

### 2026-10-21: arbitrary-page intake without a known form number

`intake-cra-page` no longer requires the operator to know the CRA identifier
before starting. When omitted, it creates a stable `CRA-PAGE-<URL-hash-prefix>`
database key and reports `identity_method=url_sha256_prefix`; a supplied CRA ID
is reported as `provided_form_id`. The public CLI E2E now omits the identifier
and confirms the synthetic identity is preserved in the generic intake DB.
This lowers the entry cost for an unfamiliar CRA page while keeping synthetic
identity distinct from official form metadata. When `--title` is also omitted,
the first page `h1` supplies a localized title candidate, saved with the
hash-pinned landing evidence. The public CLI E2E omits both hints and verifies
the title is available to `describe-intake` from the page-derived record.

### 2026-10-21: localized, text-only landing-page rule candidates

Generic landing-page intake now extracts a narrow set of explicit English and
French directive/condition paragraphs into `intake_landing_rule_candidates`.
Each row carries the exact source text, language, paragraph index, landing
URL/hash, extraction method, candidate kind, and review/logic status. Only
clear conditional or imperative openings are selected; this is not claimed to
be a complete rule inventory. `describe-intake` and the page-intake result
expose these as `review_required`, `text_only` candidates; no translation,
deduction, or executable rule is produced. Tests cover English/French
eligibility phrasing, source-hash persistence, and the public page-to-SQLite
path.

### 2026-10-20: direct arbitrary CRA landing-page intake

Added the public `intake-cra-page` command to take one official CRA form page
through hash-pinned HTML discovery, linked-PDF selection/fetch, structural
extraction, and generic SQLite storage without requiring a T1/T2 family or
edition manifest. Tied/low-confidence candidates remain visible; callers can
select an exact PDF URL only when it is linked from the supplied page. The
command records a `direct_landing_page` source relationship and validates its
machine-readable response against a dedicated JSON Schema. A public-CLI E2E
uses a bilingual-capable fixture T4 page/PDF and verifies both hashes, landing
purpose evidence, localized field candidate, and SQLite provenance. The same
public-CLI E2E reads the blank document, fills a candidate field, and reads the
completed value back from the PDF using the generated SQLite catalog. This
closes the direct-page-to-read/fill loop for one edition; automated historic
edition census and semantic review remain open.

The same route now supports `--offline`. It reuses the previous landing-page
and selected-PDF hashes, refuses missing or changed cache files, and reuses an
already current structural intake without reparsing. The CLI regression first
ingests a fixture through the public command, then disables both fetch
functions and confirms offline replay returns the same hashes and reports
reuse. This extends one-document intake to reproducible no-network replay.

### 2026-10-20: generic intake geometry for rotated pages

Manifest-free PDF intake now stores and returns both the original unrotated
widget box, its exact PDF user-space box, and a crop-relative top-left display
box with page rotation applied; page media and crop boxes also persist. Generic
AcroForm read results expose all three widget coordinate spaces. A regression
creates a widget on a PDF with a nonzero crop box and 90-degree rotation,
computes the expected visible box from the PDF's native annotation rectangle,
and verifies it in both the SQLite-backed description and read result. It also
simulates a legacy catalog without the new geometry values and verifies that
the schemas represent unavailable coordinates as null. OCR cell geometry
remains separate work.

### 2026-10-20: review-only identity hypotheses from printed page text

XFA mapping proposals now pair nearby exact numeric tokens with short
localized text spans as `page_text_identity_candidates`. Each candidate keeps
both original spans and their distances to the widget; the numeric token is
not classified as a line or box, and the text is not asserted as its label.
Every suggestion stays `review_required`, non-writable, and outside the
normalized semantic catalog. On T2 Schedule 14, the structural-only proposal
surfaces the printed `300` / `Royalties` pair for the unlabeled Cell3 widget.
The regression confirms the candidate while preserving zero semantic fields.
This is deterministic review assistance, not automatic meaning inference.

### 2026-10-20: bilingual identifier type candidates in generic PDF intake

Manifest-free AcroForm intake now recognizes common English and French
identifier labels, including social insurance number, business/account number,
postal code, `numéro d’assurance sociale`, and `numéro d’entreprise`. It
records `identifier` as a string-valued candidate with the specific cue
method, while retaining the existing review-required status. A regression
builds a bilingual, two-page PDF and verifies both localized candidate rows
persist in SQLite; direct heuristic tests cover the English/French cues.
Focused intake tests pass. This improves deterministic normalization without
claiming that an arbitrary field's meaning is approved.

### 2026-10-20: bilingual integer count candidates

Generic AcroForm intake now assigns an `integer` candidate type when nearby
labels explicitly say “number of,” “count of,” “nombre de,” or a matching
quantity phrase. Identifier cues take priority, so business and account
numbers remain strings. A four-page bilingual fixture verifies both
identifier and employee-count typing persists in SQLite; focused heuristic
assertions verify English and French labels. All candidates remain
review-required.

### 2026-10-20: bilingual percentage label candidates

The generic AcroForm type heuristic now prioritizes explicit English/French
rate and percentage labels over the broad monetary cue, so “Tax rate” and
“Taux d’imposition” become percentage candidates rather than decimals. A
bilingual fixture checks persistence alongside identifier and integer
examples, and direct cue tests verify the selected extraction method. The
percentage remains a plain numeric string at fill time and review-required as
to meaning.

### 2026-10-20: describe-time fill-value JSON Schema

Each described artifact now includes `fill_values_schema`, a JSON Schema for
the writable normalized XFA fields accepted by the `fill` command. It types
boolean, scalar-string, and multi-enum-array values; supplies verified enum
options; includes supported maximum lengths and basic scalar patterns; and
rejects unknown field IDs. Each property carries its printed identifier,
localized description, any filling instructions, and localized option labels.
It allows a non-empty partial field set because
fill operations are scoped and need not populate an entire return. The
bilingual T2 Schedule 14 and T1 5000-R CLI E2Es validate every successful fill
payload against the generated schema and verify rejection of unknown IDs and
wrong JSON types. Enum candidates now follow the writer's exact eligibility
rules separately for ordinary enums, checkbox groups, and multi-enums; a unit
regression rejects schema-approved values the writer would reject. Both
end-to-end tests and the focused schema regression pass.

The same `describe` contract now exposes `fill_static_values_schema` for
reviewed standard-print cell mappings. It is separate from the XFA schema and
lists only `reviewed_static_mapping` field IDs, with localized descriptions
and text/numeric input shapes. `fill-static` now reads only reviewed mapping
rows, matching the schema's scope. The bilingual 5000-R static-form E2E
validates all six approved values per language and rejects an unknown field ID
and a malformed amount; it passes. A separate fixture mutates a reviewed row
back to `review_required` and confirms the writer refuses it.

The shared `fill-result.schema.json` now describes both writable XFA/AcroForm
results and reviewed static-cell results. The T1 5000-R, T2 Schedule 14, and
static-form regressions validate their command output against this schema; the
static discovery fixture also validates direct fill/read results against the
published fill and read schemas. The schema is mirrored under `specs/schemas/`
and `cra_forms/schemas/`. Focused regressions pass, and the static schema
fixture confirms reviewed-only writer enforcement.

### 2026-10-20: CLI-only Schedule 14 input/output execution

The bilingual Schedule 14 full-field regression now runs ingestion, contract
discovery, blank read, fill, and output readback through the public CLI. It
removes common LLM credential variables from each subprocess environment and
checks all 108 fields, widget geometry, bilingual IDs, supported scoped
read/fill, and the two excluded controls. The test passes in both languages.
It also renders source and filled PDFs independently and confirms visible
pixel changes inside every mapped writable widget.
The contract test now verifies the localized title and purpose, official
landing page and PDF URLs, and hash-linked source evidence. A drift check found
that the working catalog had omitted both reviewed Schedule 14 mappings;
replaying the two pinned source manifests restored 108 field bindings per
language, and the public ingest results report read/fill ready for both.
Blank and populated CLI read responses are validated against the published
read-result JSON Schema.
An audit of all 12 source manifests that declare reviewed XFA mappings found
no under-bound artifacts after the repair; generated normalizers may add
additional bindings beyond the manifest-declared count.
This verifies that the reviewed form path is executable by an agent using the
documented command interface, without importing Python runtime APIs.

### 2026-10-20: CLI-only T1 main-return execution

The full bilingual 2025 5000-R E2E now also uses public CLI ingest, describe,
read, fill, and readback commands. It clears common LLM credential variables
from subprocess environments while retaining the 252 writable / 16 protected
field checks, exact output readback, and independent pixel-change checks for
all writable widget regions. The focused two-language execution passes in
26.60s. It also validates blank and populated read responses against the
published JSON Schema and checks that `describe` returns the localized title,
purpose, landing page, PDF URL, and pinned source hash. This makes the largest
mapped T1 return slice directly runnable by an agent through the same
interface as Schedule 14.

### 2026-10-20: bilingual T5013SCH52 intake and reviewed XFA execution

The current vertical slice uses the official, hash-pinned 2023 English and
French fillable PDFs under `data/sources/t5013sch52/`. Deterministic extraction
finds 179 PDF field records, 120 widgets, and 124 XFA fields per language. The
persisted review now covers 61 English and 62 French input mappings,
including three three-row expense tables (lines 100–108, 200–206, and
300–312) with identification numbers, effective dates, and amounts. The
catalog exposes 109 semantic candidates per language; every mapped field has
an explicit review. French geometry reuse proposes only unique same-page matches,
with explicit localized review for remaining mappings. Evidence is in
`specs/evidence/t5013sch52-xfa-review-{en,fr}.json` and
`t5013sch52-xfa-reuse-en-fr.json`.

`tests/test_t5013sch52_xfa_roundtrip.py` starts from the pinned PDFs in a fresh
temporary database, runs structural ingestion and proposal/review/reuse, checks
localized descriptions and widget geometry, then uses the public CLI to ingest
the reviewed manifests, fill 61/62 inputs plus the normalized enum, and read
them back without an LLM. The focused roundtrip passes (1 test, 2 renderer
cases deselected; 29.22s). It also verifies that re-ingesting a corrected
mapping replaces the old binding on its source path. The review validator accepts `date` as
the observed XFA input type for reviewed date values; its focused regressions
pass.
The French rendered-page evidence also overrides one incorrect accessible XFA
label: the third provincial ID row is printed line 400, despite the label saying
line 300. This confirms the review gate is necessary.

Added a deterministic normalization for the original/amended radio choice.
It groups the source XFA children only on reviewed ingestion, validates each
localized child label and XFA export, validates the parent's exact PDF `/Opt`
values and both widgets, and records one localized enum bound to both widgets.
The PDF's widget appearances are `/0` and `/1`, so their order is paired with
the parent `/Opt` array rather than incorrectly treating appearance names as
the exported values. The integration test fills and reads back the enum in both
languages. Raw intake remains unchanged for the mapping-review proposal.

An opt-in PDF.js test now checks visible values for the reviewed slice in both
languages. The attempt is currently blocked on this host because Chromium lacks
`libatk-1.0.so.0`; the renderer did not launch, so appearance verification is
not claimed.

The reingested `build/catalog.sqlite` now has 109 semantic fields per language.
Coverage reports 109 normalized PDF fields and 110 normalized widgets; all 120
widgets, all 124 source XFA paths, and all 119 interactive PDF fields are now
accounted for, with zero unclassified widgets, PDF fields, or XFA fields. The
read-only `Account_Number_RT` control is classified as the fixed RZ account
format marker, based on the source PDF rendering and its position between the
two editable account-number segments. Fourteen XFA paths remain unbound but are
classified as page metadata, informational notes, action buttons, or this
format marker. Whole-edition read/fill readiness is still `unsupported_xfa`:
complete structural accounting does not establish support for every XFA runtime
behavior. OCR has not been added; the fillable PDF provides native text and
widget structure. Rule logic and whole-form write/read remain future work. No
capability scope has been added.

### 2026-10-20: hash-verified resolution of tied CRA PDF links

When equally ranked official PDF links point to byte-identical files, the
index harvester now verifies their hashes and safely continues structural
intake. Different valid PDFs remain ambiguous; a test confirms that they are
not ingested. A versioned selection marker allows previously recorded
ambiguities to be reconsidered without reprocessing already completed records.
Applied the resolver to the live bilingual index entries: T5013SCH52 English
advanced from ambiguous to raw intake with 124 XFA fields, 120 widgets, and
55 static-cell candidates. The intake ledger now has 2,472 complete language
entries, eight ambiguous entries, and 54 with no direct PDF (2,534 total).
The other leading ties, including T2SCH444's 2024 PDFs, remain unresolved
because their valid candidates have different hashes. Validation:
`uv run pytest -q tests/test_harvest_index.py` (9 passed).

### 2026-10-20: bilingual static-cell review crosswalk

Added `suggest-bilingual-static-pairs` for two explicitly hash-selected
English/French PDFs already in generic intake. `intake-pdf` now accepts sourced
form ID, localized title, landing page, language, and landing-page hash
metadata, so callers can preserve CRA identity and provenance without calling
Python APIs directly. The bilingual regression now runs both PDFs through the
CLI intake route. The crosswalk pairs only unique printed
identifiers found adjacent to blank vector cells, reports each language's
localized label candidate, geometry, normalized page-position distance, and
type-cue compatibility, and validates the result against a JSON Schema. It
requires a matching sourced/detected form ID and language labels. Duplicate,
missing, or geometrically ambiguous identifiers remain visible as review
outcomes. It never asserts semantic equivalence or creates normalized mappings.
`draft-bilingual-static-mappings` turns unique pairs with matching supported
type cues into separate EN/FR localized mapping candidates and edition-scoped
field-ID suggestions. Its schema marks these as non-applicable to ingestion
and includes no reviewer approval fields; ambiguous, missing, and
type-conflicting pairs remain unresolved. The bilingual test verifies both
localized drafts against their shared printed identifier without promoting
either mapping.
The same path now runs against the official bilingual 2025 5000-R PDFs. Of six
selected lines, 10100, 10105, 10120, and 15000 produce matching decimal drafts;
10130 and 10400 remain unresolved because their local type cues are unknown or
conflicting, and only enter the end-to-end mapping after explicit reviewer
selection. The reviewed six-line slice then fills and reads back in both
languages.
This gives a deterministic, no-LLM cross-language review queue for static
forms, so a reviewer can inspect likely field counterparts before manually
normalizing labels and rules. The combined bilingual-pair and static-mapping
suites pass (5 tests), and the real 5000-R T1 crosswalk/ingest/fill/read test
passes. See
`cra_forms/bilingual_static_pairs.py`,
`cra_forms/schemas/bilingual-static-pairs.schema.json`,
`cra_forms/schemas/bilingual-static-mapping-draft.schema.json`, and
`tests/test_bilingual_static_pairs.py`.

### 2026-10-20: bilingual generic XFA crosswalk and T2 runtime slice

Added `suggest-bilingual-xfa-pairs` to align generic intake candidates using
case-folded exact XFA paths, while surfacing printed-identifier and value-type
conflicts. `draft-bilingual-xfa-mappings` emits localized, non-applicable
review candidates only when the path, identifier, type, and both accessible
labels agree; it retains filling instructions and control-state options. On the
official 2026 bilingual T2 return PDFs, intake extracted 382 XFA fields per
language, yielding 336 unique path pairs, one line-number conflict (English
314 / French 313), and 90 paths without language counterparts. The draft
contains 568 localized field candidates; a real line-002 corporation-name
candidate fills and reads back through the generic CLI. All candidate meaning
remains review-required. Repeated line identifiers retain path-stable
occurrence slots: the two line-001 business-number pieces receive occurrences
0 and 1 in both languages, and unresolved type-conflict paths reserve their
occurrence instead of shifting later fields. Unresolved XFA drafts also retain
both localized printed identifiers when the English/French values disagree.
The regression is
`tests/test_bilingual_xfa_pairs.py`; usage and evidence limits are documented
in `README.md`.

### 2026-10-20: single-command reviewed static-field promotion

`ingest --static-mapping` now closes the reviewed mapping path for standard-print
PDFs: it validates the review request and exact source hash/candidate evidence,
catalogs the artifact, persists deterministic cell geometry, and applies the
reviewed field mapping in one invocation. The resulting static field is
available to the existing `fill-static` and `read-static` commands. The real
bilingual 2025 T1 5000-R PDFs now use this route for six reviewed lines per
language, then fill and read back all 12 mapped values. Reingestion through the
same command preserves the mappings and still reads the completed PDFs. A
mismatched-hash request is rejected before the catalog database is created.
The static crosswalk suite passes (3 tests), and the real bilingual T1
integration test passes. This only promotes reviewer-supplied field meaning;
it does not infer descriptions, rules, or semantic equivalence. See
`cra_forms/__main__.py`,
`tests/test_static_crosswalk.py::test_ingest_cli_discovers_and_loads_reviewed_static_mapping`,
and `tests/test_static_cra_5000r.py::test_5000r_standard_print_generic_discovery_review_fill_read_bilingual`.

### 2026-10-20: CLI-only end-to-end gate for unclassified static forms

The manifest-free static-cell roundtrip test now exercises the full public CLI:
`intake-pdf --include-static-layout`, `describe-intake`, blank `read-intake`,
routed `fill-intake`, and readback. It starts with only a PDF and a temporary
SQLite database; no form manifest, semantic field map, network access, or LLM
is involved. The candidate retains `review_required` semantic status and is not
promoted as a verified CRA field, while the hash-pinned geometric cell can be
filled and read deterministically. The focused end-to-end case passes, and the
generic runtime/intake suites pass together (17 passed). This strengthens the
smallest executable intake-to-PDF path; bilingual semantic descriptions and
rules still require reviewed source evidence.

### 2026-10-20: hash-pinned offline index replay and extractor refresh

`harvest-cra-index --offline` now replays landing pages and PDFs only from
artifacts matching the hashes stored in intake. It preflights a batch before
writing, refuses changed candidate URLs or missing/mismatched snapshots, and
does not call the network. A stale generic extractor can be refreshed while a
current static-layout result is retained; regression coverage monkeypatches
network and geometry extraction to fail, then confirms replay succeeds without
duplicating static-layout runs. The focused harvester suite passes (4 tests).

Offline refresh batches 032–034 were applied to the 875-ID intake ledger. The
latest batch processed 100 bilingual entries across 50 forms: 96 complete and
four ambiguous/no-PDF results, with zero text extraction issues. The
ledger remains 1,750 entries / 875 form IDs; 1,690 entries are complete, 54
have no direct PDF, and six are ambiguous. Generic extractor v4 now covers 400
entries (200 form IDs); v3 remains on 1,350. This refreshes raw discovery
structure, not semantic mappings: the normalized catalog remains 183 forms.
`README.md` documents offline replay. The batch-034 evidence is retained at
`specs/evidence/cra-index-harvest-batch-034.md` and `.json`.

The scheduler now selects previously unseen forms before stale extractor
refreshes for online runs, while offline runs preserve census order. This keeps
bounded batches advancing census coverage rather than spending their limit on
known forms. A regression seeds one stale form and one unseen form and confirms
the unseen one is selected first. The harvest and generic-intake suites pass
(14 tests). Live batch 035 then ingested 100 language entries across 50 new
form IDs, all with structural intake and static layout; there were zero text
extraction issues. Coverage is now 1,850 of 2,534 language entries and 925 of
1,267 form IDs. Status counts are 1,790 complete, 54 no-PDF, and six
ambiguous; extractor v4 covers 500 entries. Semantic catalog coverage remains
183 forms. Evidence: `specs/evidence/cra-index-harvest-batch-034.md` and
`specs/evidence/cra-index-harvest-batch-035.md`.

Live batch 036 continued the census-coverage pass: 100 language entries across
50 more unseen form IDs completed text and static-layout intake with zero text
extraction issues. The ledger now has 1,950 of 2,534 language entries and 975
of 1,267 form IDs; 1,890 entries are complete, 54 have no direct PDF, and six
are ambiguous. Extractor v4 covers 600 entries, and all 1,890 complete entries
have static-layout v8. The semantic catalog remains 183 forms. Evidence:
`specs/evidence/cra-index-harvest-batch-036.md` and `.json`.

Batch 037 added another 50 unseen form IDs (100 language entries). Ninety-eight
entries completed structural and static-layout intake; two were ambiguous
PDF-candidate outcomes. There were no text extraction issues. Coverage is now
2,050 of 2,534 language entries and 1,025 of 1,267 form IDs. The ledger has
1,988 completed entries, 54 no-PDF entries, and eight ambiguous entries;
static-layout v8 is present on every completed row. Generic extractor v4
covers 700 entries. The semantic catalog remains 183 forms. Evidence:
`specs/evidence/cra-index-harvest-batch-037.md` and `.json`.

Batch 038 added 50 more indexed forms. One French T3BC link advertised a PDF
but returned an empty body, so the first run reported that language entry as a
failure. The harvester now retries the next ranked fillable candidate only for
a confirmed missing-PDF (HTTP 404) or invalid-PDF response, and persists rejected URLs/reasons in
`pdf_candidate_rejections_json`; other network/hash errors still fail closed.
The T3BC replay rejected the empty 2024 French link and ingested the valid
2023 PDF. The regression verifies fallback selection and persisted evidence.
The harvest and generic-intake tests pass (15 tests). Coverage now spans 2,150
language entries and 1,075 form IDs: 2,088 complete, 54 no-PDF, and eight
ambiguous. Every complete row has static-layout v8; generic extractor v4
covers 800 entries. The semantic catalog remains 183 forms. Evidence:
`specs/evidence/cra-index-harvest-batch-038.md` and `.json`.

Batch 039 added 50 more indexed forms (100 language entries). One English
T3NU candidate returned HTTP 404; after adding narrowly scoped 404 fallback,
a targeted retry selected its valid 2023 PDF and saved the missing 2024 URL
and response. Regression cases cover both 404 and invalid-PDF fallback. The
ledger now covers 2,250 of 2,534 language entries and 1,125 of 1,267 forms:
2,188 complete, 54 no-PDF, and eight ambiguous. Every complete row has
static-layout v8; generic extractor v4 covers 900 entries. Evidence:
`specs/evidence/cra-index-harvest-batch-039.md` and `.json`.

Batch 040 added 50 more indexed form IDs. Ninety-nine of the 100 language
entries completed text and static-layout intake; English T5013SCH52 remains
ambiguous because its top PDF candidates tie. No text extraction issues were
reported. The ledger now covers 2,350 of 2,534 language entries and 1,175 of
1,267 forms: 2,287 complete, 54 no-PDF, and nine ambiguous. All complete rows
have static-layout v8; generic extractor v4 covers 1,000 entries. Evidence:
`specs/evidence/cra-index-harvest-batch-040.md` and `.json`.

Batch 041 added 50 additional indexed forms: all 100 English/French entries
completed extraction and static layout with no text issues. Coverage is now
2,450 of 2,534 language entries and 1,225 of 1,267 forms. Status counts are
2,387 complete, 54 no-PDF, and nine ambiguous; every complete row has static
layout v8, and generic extractor v4 covers 1,100 entries. The semantic
catalog remains 183 forms. Evidence: `specs/evidence/cra-index-harvest-batch-041.md` and `.json`.

Batch 042 completed census representation. It processed 100 language entries,
including 42 previously unseen bilingual form IDs and eight older extractor
refreshes. All completed structurally with static layout and no text-extraction
issues. The raw ledger now has all 2,534 English/French index entries across
all 1,267 indexed form IDs. Of those, 1,235 forms have both language editions
ingested, 27 have no direct PDF in either language, four have ambiguous PDF
candidates in both languages, and one has an English ambiguity with its
French edition ingested. Entry totals: 2,471 complete, 54 no-PDF, nine
ambiguous. Static-layout v8 is present on every complete entry. Generic
extractor v4 currently covers 1,200 entries; v3 remains on 1,334 entries and
can be refreshed from pinned artifacts. The semantic catalog remains 183
forms. Evidence: `specs/evidence/cra-index-harvest-batch-042.md` and `.json`.

Offline batch 043 refreshed 100 entries using hash-pinned pages and PDFs while
reusing existing static geometry. One image-only CPT53 page encountered a
Leptonica thread-safety error. OCR is now serialized with a process-wide lock;
a threaded regression confirms the lock, and targeted offline replay from the
pinned artifact recovered CPT53's image text. Both raster pages now report
`ocr_extracted`. The census remains 2,534 entries / 1,267 forms with 2,471
complete entries, 54 no-PDF, and nine ambiguous; static-layout v8 is present
on all complete entries. Generic extractor v4 covers 1,300 entries. Evidence:
`specs/evidence/cra-index-harvest-batch-043.md` and `.json`.

Offline batch 044 refreshed another 100 hash-pinned entries, preserving current
static geometry. Ninety-eight PDF entries and two no-PDF entries were handled;
there were no extraction issues. The census remains fully represented with
2,471 PDF-complete entries, 54 no-PDF entries, and nine ambiguous entries.
Generic extractor v4 now covers 1,400 entries, with 1,134 remaining on v3.
Evidence: `specs/evidence/cra-index-harvest-batch-044.md` and `.json`.

Offline batch 045 refreshed 100 more hash-pinned entries; all completed with
no text issues, and static geometry was reused. The full census remains at
2,534 entries / 1,267 forms, with 2,471 complete, 54 no-PDF, and nine
ambiguous. Generic extractor v4 now covers 1,500 entries, with 1,034 on v3.
Evidence: `specs/evidence/cra-index-harvest-batch-045.md` and `.json`.

Offline batch 046 refreshed another 100 pinned entries with no text issues and
reused static geometry. The census remains at 2,534 entries / 1,267 forms;
2,471 are complete, 54 have no PDF, and nine are ambiguous. Generic extractor
v4 now covers 1,600 entries, with 934 remaining on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-046.md` and `.json`.

Offline batch 047 refreshed 100 more pinned entries, all successfully and
without OCR/text issues. Static geometry was reused. The census remains 2,534
entries / 1,267 forms with 2,471 complete PDF entries, 54 no-PDF entries, and
nine ambiguous entries. Generic extractor v4 now covers 1,700 entries; 834
remain on v3. Evidence: `specs/evidence/cra-index-harvest-batch-047.md` and
`.json`.

Offline batch 048 refreshed another 100 pinned entries with no extraction
issues and reused static geometry. All census outcomes remain stable: 2,471
complete, 54 no-PDF, and nine ambiguous. Generic extractor v4 now covers 1,800
entries, leaving 734 on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-048.md` and `.json`.

Offline batch 049 refreshed 100 pinned entries while reusing current static
geometry; 98 completed and two retained no-PDF status, with no text issues.
The census remains at 2,534 entries / 1,267 forms (2,471 complete, 54 no-PDF,
nine ambiguous). Generic extractor v4 now covers 1,900 entries; 634 remain
on v3. Evidence: `specs/evidence/cra-index-harvest-batch-049.md` and `.json`.

Offline batch 050 refreshed 100 pinned entries with no text issues and no static
geometry recomputation. Ninety-eight PDF entries completed and two remained
ambiguous. The census remains fully represented: 2,471 complete entries, 54
no-PDF, and nine ambiguous. Generic extractor v4 now covers 2,000 entries;
534 remain on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-050.md` and `.json`.

Offline batch 051 refreshed 100 more pinned entries with no text issues and
reused static geometry. Census outcomes remain 2,471 complete, 54 no-PDF, and
nine ambiguous. Generic extractor v4 now covers 2,100 entries; 434 remain on
v3. Evidence: `specs/evidence/cra-index-harvest-batch-051.md` and `.json`.

Offline batch 052 refreshed 100 pinned entries with no text issues while
reusing current static geometry. The full census remains 2,534 entries / 1,267
forms; 2,471 have PDFs, 54 have no direct PDF, and nine are ambiguous. Generic
extractor v4 now covers 2,200 entries, leaving 334 on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-052.md` and `.json`.

Offline batch 053 refreshed 100 pinned entries without text issues and reused
current static geometry. The census remains fully represented with 2,471
complete, 54 no-PDF, and nine ambiguous entries. Generic extractor v4 now
covers 2,300 entries; 234 remain on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-053.md` and `.json`.

Offline batch 054 refreshed 100 pinned entries with no text issues and reused
static geometry. The census remains 2,534 entries / 1,267 forms, with 2,471
complete, 54 no-PDF, and nine ambiguous entries. Generic extractor v4 covers
2,400 entries; 134 remain on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-054.md` and `.json`.

Offline batch 055 refreshed 100 pinned entries, all successfully, with static
geometry reused and no extraction issues. Census counts remain 2,471 complete,
54 no-PDF, and nine ambiguous. Generic extractor v4 now covers 2,500 entries;
only 34 remain on v3. Evidence:
`specs/evidence/cra-index-harvest-batch-055.md` and `.json`.

Offline batch 056 refreshed the final 34 stale entries from pinned artifacts.
All completed without text issues and reused static geometry. Every one of the
2,534 bilingual census rows is now at generic extractor v4. The index remains
fully represented: 2,471 PDF-complete entries, 54 no-PDF, and nine ambiguous;
all 2,471 complete entries have static-layout v8. Evidence:
`specs/evidence/cra-index-harvest-batch-056.md` and `.json`.

### 2026-10-20: static-read coverage contract and bilingual OCR verification

`read-static` now returns the shared read-result coverage object, including
artifact capability state, mapped static-field count, returned-field count,
and native/XFA control accounting. This fixes schema-invalid results for OCR
reads and makes their partial whole-form scope explicit. The bilingual
T2203 OCR end-to-end test now runs with temporary user-space Tesseract and
English/French language data: it rasterizes selected pages from the official
2025 CRA form, fills three mapped values, reads them from page images, and
validates both output schema and exact normalized values. The two cases pass.
This does not establish OCR accuracy on independently scanned source PDFs.

### 2026-10-20: CRA-wide index intake extends to 875 form IDs

Resumed the bilingual forms-index harvester and processed the next 50 language
entries across 25 form IDs missing from the earlier intake ledger. All 50
completed structural intake and static-layout extraction, adding 4,486
review-only cell candidates and 124 printed-identifier suggestions. Seven
image-only pages initially reported OCR unavailable; replay with temporary
English/French Tesseract binaries extracted and persisted text spans on all
seven. The combined raw intake ledger now covers 1,750 of 2,534 language
entries and 875 of 1,267 form IDs: 1,690 complete, 54 without direct PDFs, six
ambiguous, and zero failures. This advances raw discovery only; the semantic
catalog remains at 183 IDs. Evidence:
`specs/evidence/cra-index-harvest-batch-031.md` and `.json`.
The generic intake tests now verify same-hash reingestion replaces an earlier
`ocr_unavailable` page with OCR text and spans without leaving stale duplicates.
The focused harvest-resume and OCR persistence/replay suites pass (3 tests
each).

### 2026-10-20: live official-page intake with offline replay

The `ingest-page --url` route was exercised against the live official English
T2 Short page and its explicitly selected PDF. It extracted bilingual-ready
page metadata, fetched and hash-pinned the PDF, generated a manifest, and
loaded 129 mapped fields into SQLite. The public `read`, `fill`, and second
`read` commands blank-read, filled line 002, and independently read back the
exact value. The run was then replayed from its pinned HTML snapshot and
checked-in PDF with matching source hashes. The artifact remains
`catalogued_review_required`; two unresolved XFA paths prevent whole-artifact
read/fill readiness even though the mapped slice roundtrips. Evidence:
`specs/evidence/cra-live-ingest-t2short-2026-10-20.md` and `.json`.

### 2026-10-20: capability router verified against bilingual CRA T1259

The new `read-intake`/`fill-intake` path now passes through the actual English
and French T1259 PDF artifacts, not only generated AcroForm fixtures. The
router selected the native AcroForm adapter, read all 91 candidate fields per
language (retaining four unsupported action controls), filled printed line 1
by its candidate ID, and verified exact value and bbox readback. The test also
uses the same capability router for the official T2 XFA return and for a
static-cell fixture. Evidence for the earlier direct T1259 route is in
`specs/evidence/cra-acroform-runtime-t1259.md`; the routing regression is in
`tests/test_generic_runtime.py`.

### 2026-10-20: capability-routed generic read and fill commands

`read-intake` now selects XFA, native AcroForm, or static-cell reading from
the hash-pinned document capabilities when no candidate IDs are supplied. When
IDs are supplied, the candidate source selects the adapter. `fill-intake`
validates the standard hash-pinned request and routes by its candidate IDs to
the matching writer. Requests spanning multiple adapters are rejected before
output creation because the current writers require the exact blank template;
they are not silently applied as partial fills. CLI end-to-end tests cover
read/fill routing for an AcroForm, the official T2 XFA return, and a static
cell form. The adapter-specific commands remain available. See
`specs/generic-pdf-intake.md`, `cra_forms/generic_runtime.py`,
`cra_forms/__main__.py`, and `tests/test_generic_runtime.py`.

### 2026-10-20: native-only inputs inside hybrid XFA returns

The generic XFA runtime now recognizes an explicit `bind match="none"` field
as a native-only candidate when it is a writable text/decimal/identifier/date
control with one exact PDF text-field path and one linked widget. Reads verify
its geometry and return the native field value. Fills update `/V` through the
AcroForm while leaving the XFA datasets packet unchanged, then read back both
the native value and the unchanged blank state of a separate bound XFA field.
An official T2 return end-to-end test covers this alongside the normal bound
dataset path. Unsupported, ambiguous, read-only, and non-text controls remain
blocked. See `specs/generic-pdf-intake.md`, `cra_forms/generic_runtime.py`,
`cra_forms/xfa_runtime.py`, and `tests/test_generic_runtime.py`.

### 2026-10-20: generic native AcroForm checkbox, choice, and radio roundtrip

The manifest-free AcroForm runtime now reads and writes a single-widget
checkbox only when its widget declares exactly one on-state and `/Off`, and the
field declares both. Inputs and outputs use those literal PDF exports (for
example `/Yes` or `/Off`), preserving the distinction between a missing value
and an explicit off-state without inferring tax meaning. Readback validates the
native `/V`; the CLI regression fills checked and unchecked outputs from the
same hash-pinned blank PDF. Finite, non-editable, single-select AcroForm
dropdowns and lists expose their `/Opt` export/display pairs and accept only
exact declared export values; editable and multi-select variants remain
unsupported. The CLI regression checks an option whose stored value (`BC`)
differs from its display label (`British Columbia`) and verifies invalid
options are rejected before output creation. XFA, hybrid forms, other
ambiguous button groups, and unsupported appearance dictionaries remain
outside this AcroForm adapter. Radio support requires the ordered `/Opt` entries to
align with the child widgets, each child to declare its own unique on-state and
`/Off`, the PDF annotation order to agree with ingested widget order, and a
readback match for the parent `/V` and every child `/AS`. The CLI regression
fills both selections (`/A`, `/B`) and the explicit off state, while retaining
the distinct option exports (`AB`, `BC`) and display labels. See
`specs/generic-pdf-intake.md`,
`cra_forms/generic_runtime.py`, and `tests/test_generic_runtime.py`.

### 2026-10-20: generic XFA dataset roundtrip on T2

Generic intake now fingerprints the XFA template packet and exposes each raw
XFA field's candidate ID, dataset-path proposal, and match status. New
`read-intake-xfa` and `fill-intake-xfa` commands accept candidate IDs and use
unique name-path candidates for supported XFA leaves. Text and decimal leaves
are supported directly; two-state exclusive groups use the extracted raw
option values, with localized labels returned as review evidence. Reads of
filled PDFs verify that the template packet still matches; fills require the
exact blank PDF hash and exact dataset readback. Intake exposes the linked
widget bounding boxes and candidate native field paths. A native PDF field is
updated and read back only when exactly one matching field path was identified.
The runtime also reads and fills two-state XFA exclusive groups by exact raw
dataset export value when two distinct options are extracted; it returns the
localized labels beside those exports. For radio groups, it synchronizes the
native button only when XFA `/Opt` values match the raw exports in order and
each of the two widgets has one distinct, declared on-state; both dataset and
native `/V` are checked on readback. The no-LLM end-to-end test passes on both official 2026 English and
French T2 returns, including their different localized template paths.
These paths remain review-only: candidates are not asserted as tax meaning,
non-exclusive selection controls are not written, tax rules are not run, and
rendered appearance is unverified. The raw radio exports are still not
interpreted as tax meaning; PDF.js appearance verification remains a separate
gate.
Evidence: `specs/evidence/cra-generic-xfa-runtime-t2.md` and `.json`;
implementation: `cra_forms/generic_runtime.py`, `cra_forms/generic_intake.py`,
and `cra_forms/__main__.py`; regression: `tests/test_generic_runtime.py`.

### 2026-10-20: generic static-cell fill and readback

The generic pipeline can now read and emit standard-print PDFs that have no
AcroForm widgets. `read-intake-cells` reads candidate values by page/bbox after
checking page count, geometry, and text anchors against the blank template;
`fill-intake-cells` takes candidate IDs from the hash-pinned static-layout
inventory, writes supplied text into selected page/bounding boxes, rejects
changed templates and widget-bearing PDFs, and requires exact text extraction
readback. It does not promote cell candidates
or infer their tax meaning: labels and types remain review-required, unknown
types are blocked, tax validation is not implemented, and rendering is not
independently verified. A real official 2025 English 5000-R cell roundtrip
passed without an LLM, alongside synthetic CLI and hash-rejection tests.
Evidence: `specs/evidence/cra-static-cell-runtime-5000r.md` and `.json`;
implementation: `cra_forms/generic_runtime.py` and `cra_forms/__main__.py`;
regression: `tests/test_generic_runtime.py`.

### 2026-10-20: AcroForm row labels, printed numbers, and type evidence

Generic intake now proposes a localized AcroForm field label from adjacent
same-row PDF text when no tooltip exists. It groups connected text rows so
wrapped instructions remain together, proposes a printed number immediately to
the right of the widget, and infers a review-only type from widget kind,
currency/percent symbols, or localized date/amount terms. Every type exposes
its evidence method; row spans and bounding boxes remain available in the raw
contract, and all candidates stay `review_required`. Extractor v4 refreshes
these raw-derived records on same-hash replay. A synthetic CLI-independent
intake/replay test passes. On the real bilingual T1259 worksheet, this pass
recovered labels on 85/91 fields, printed identifiers on 66/91, and non-unknown
types on 87/91 in each language; the remaining gaps are retained rather than
guessed. Evidence: `specs/evidence/cra-acroform-row-context-t1259.md` and
`.json`; implementation and regression are in `cra_forms/generic_intake.py`
and `tests/test_generic_intake.py`.

### 2026-10-20: sourced CRA landing-page title and purpose candidates

Index harvesting now stores bilingual source-page heading and descriptive text
beside the index title, PDF URL/hash, and pinned landing/index snapshots. It
preserves the page meta description as a purpose candidate, falling back to
the first introductory paragraph, and retains up to twelve source paragraphs.
The `describe-intake` contract exposes this material with the exact source
hashes, extraction method/version, and `review_required` status. Existing
successful or terminal rows lacking this stage are eligible for a one-time
upgrade; subsequent runs skip current page evidence. The upgrade preserves a
previously current static-layout version. The bilingual T4 end-to-end fixture
checks source text, purpose-method fallback, hashes, schema validation, and
static-layout preservation. `tests/test_harvest_index.py` and
`tests/test_generic_intake.py` pass together (10 tests). No source description
is promoted to verified semantics. A live 5000-R upgrade captured English and
French purpose candidates from their official page meta descriptions; both
`describe-intake` results validate against the generic-intake schema, and the
existing static candidates remain intact. Evidence:
`specs/evidence/cra-landing-evidence-5000-r.md` and `.json`.
All 1,700 harvested language entries now have localized heading and nonempty
purpose candidates. All 1,640 PDF-backed entries have current static geometry;
1,639 hash/version runs cover them because one bilingual pair has identical
PDF bytes. The catalog currently has 1,700 discovery rows (1,640 PDF-backed,
54 no direct PDF, six ambiguous), 72,682 review-only cells, and 4,658 printed-
identifier suggestions. The latest 100-entry batch covered 50 additional form
IDs across T2067–T2203; its one transient timeout (English T2202) succeeded on
retry, leaving zero discovery failures. Batch records include the per-entry
source hashes and the retry evidence. The harvest has reached T1 supporting
publications such as T1135 and T183 in the CRA index. Live English and French NR4
`describe-intake` outputs
validate against the JSON Schema and include page purpose plus static
candidate geometry. Database checks remain clean. Evidence:
`specs/evidence/cra-landing-evidence-index-upgrade.md`,
`specs/evidence/cra-index-harvest-batch-021.md`,
`specs/evidence/cra-index-harvest-batch-022.md`,
`specs/evidence/cra-index-harvest-batch-023.md`,
`specs/evidence/cra-index-harvest-batch-024.md`,
`specs/evidence/cra-index-harvest-batch-025.md`,
`specs/evidence/cra-index-harvest-batch-026.md`,
`specs/evidence/cra-index-harvest-batch-027.md`,
`specs/evidence/cra-index-harvest-batch-028.md`,
`specs/evidence/cra-index-harvest-batch-029.md`,
`specs/evidence/cra-index-harvest-batch-030.md`, and matching JSON files.

### 2026-10-20: live static-layout upgrades across bilingual CRA entries

A resumable eight-batch run of `harvest-cra-index --include-static-layout`
upgraded all 644 earlier PDF language entries; index batches 021–030 added 1,000
more. Every one of the 1,640 selected PDF entries has current static evidence.
The database has 1,639 hash/version runs for 1,640 entries because one
English/French pair shares identical PDF bytes. It contains 72,682
review-only cell candidates and 4,658 printed-identifier pairing suggestions.
Batches 001–008 plus index batches 021–030 include the bilingual
5000-R return and supporting worksheets. On 5000-R, the public
`describe-intake` output returns
263 English and 260 French cell boxes, with 131 and 110 identifier
suggestions, and validates against the generic-intake JSON Schema. Every cell
remains `review_required` and non-writable; this does not promote inferred boxes into
semantic mappings. Each batch has per-entry source hashes and counts under
`specs/evidence/cra-index-static-upgrade-00{1,2,3,4,5,6,7,8}.md`,
`specs/evidence/cra-index-harvest-batch-021.md`,
`specs/evidence/cra-index-harvest-batch-022.md`,
`specs/evidence/cra-index-harvest-batch-023.md`,
`specs/evidence/cra-index-harvest-batch-024.md`,
`specs/evidence/cra-index-harvest-batch-025.md`,
`specs/evidence/cra-index-harvest-batch-026.md`,
`specs/evidence/cra-index-harvest-batch-027.md`,
`specs/evidence/cra-index-harvest-batch-028.md`,
`specs/evidence/cra-index-harvest-batch-029.md`,
`specs/evidence/cra-index-harvest-batch-030.md`, and matching JSON. The
SQLite quick check is `ok` with zero foreign-key violations. This verifies the
versioned static-layout stage against dozens of real PDFs, beyond synthetic
regressions.

### 2026-10-20: static geometry in resumable index batches

`harvest-cra-index --include-static-layout` now runs the static-vector
extractor for each selected PDF and persists its hash-keyed candidates in the
same SQLite database as raw generic intake. A separate per-entry static
extractor version lets the command upgrade already-successful raw intakes
without reacquiring or reinterpreting no-PDF/ambiguous outcomes. Static writes
and generic intake/discovery-ledger transactions share a process-wide SQLite
write guard, while downloads and PDF extraction remain concurrent. This fixes
same-process writer collisions when workers discover entries that share a PDF.
The
parallel batch regression covers a transient retry, a terminal no-PDF row,
two source entries sharing one PDF, static candidate persistence, and the
subsequent skip after the static version is current. Validation:
`tests/test_harvest_index.py`, `tests/test_generic_intake.py`,
`tests/test_static_discovery.py`, and `tests/test_static_cra_5000r.py` pass
together (25 tests).

### 2026-10-20: resumable index outcomes and unique corpus counts

Corrected the index-harvest cursor after finding that prior `no_pdf_link`
outcomes were retried on every batch. Current-version terminal outcomes
(complete, no direct PDF, ambiguous, low-confidence) are now skipped; transient
discovery failures remain retryable. After refreshing old v2 ledger rows to
extractor v3, corrected batches advanced to 700 unique language entries
across 350 form IDs: 644 selected-PDF language entries and 643 unique PDF
artifacts across 322 forms (the GST382 English/French PDFs are byte-identical),
52 no-direct-PDF entries, four ambiguous entries, zero failures, and 50,266 review-only field
candidates, with clean SQLite integrity/FK checks.
Earlier batch notes' summed “cumulative”
no-PDF figures double-counted retries; see
`specs/evidence/cra-index-harvest-resume-correction-2026-10-20.md` for the
correction and machine evidence, plus the per-run records in
`specs/evidence/cra-index-harvest-batch-011.md` through
`specs/evidence/cra-index-harvest-batch-016.md` and
`specs/evidence/cra-index-harvest-batch-017.md` through
`specs/evidence/cra-index-harvest-batch-019.md` and
`specs/evidence/cra-index-harvest-batch-020.md`.
`specs/evidence/cra-index-harvest-batch-016.md`.

### 2026-10-19: deterministic OCR path for image-only CRA PDF pages

Generic intake now attempts bilingual PyMuPDF/Tesseract OCR on image-only
pages, stores recognized text in the normal page record, and persists OCR text
spans with page-coordinate bounding boxes and an explicit `tesseract_ocr`
extraction method. When Tesseract or its language data is unavailable, the
page receives `ocr_unavailable` plus a diagnostic; it is not silently stored
as an empty successful extraction. The versioned extractor replays page text
and span rows on existing PDF hashes so previously ingested scans can benefit
from OCR after the engine is installed. Unit tests cover successful OCR,
missing-engine reporting, and JSON/SQLite persistence. The local environment
does not currently have the Tesseract executable, so real scanned CRA pages
cannot be verified here yet; semantic interpretation still remains review-only.

`intake-pdf --include-static-layout` now runs the existing vector-cell
extractor as part of the same single-document flow, persists its hash-pinned
review evidence in the intake SQLite file, and exposes its candidate boxes in
`describe-intake`. The CLI end-to-end regression verifies a printed line
number, cell bounding box, and non-writable review status from intake through
query. This combines native fields, page text/OCR spans, and static cell
geometry in one machine-readable result; candidate meaning still requires
review.

The combined intake was also run against the official 2025 standard-print
English 5000-R return. With no XFA, AcroForm fields, or widgets, the pipeline
still returned 1,176 text spans, 277 vector-cell candidates, and 136 printed
identifier pairing suggestions across eight pages. Reviewing real candidate
labels exposed a type-priority bug (“number” in a mailing-address label);
static extractor v8 fixes it and the address candidate now has type `text`.
The static-discovery suite passes all 13 tests. Full run details are in
`specs/evidence/generic-intake-standard-print-5000r-2025.md`.
The bilingual 5000-R crosswalk/fill/readback suite also passes under v8,
retaining the 115-English / 97-French exact-identifier roundtrip.

### 2026-10-19: manifest-free CRA index harvest and raw XFA intake

Added `intake-pdf` for raw PDF structure and `harvest-cra-index` to batch from
the bilingual 1,267-ID CRA forms-by-number inventory. The harvester fetches
indexed landing pages, ranks direct PDF links, records candidate/ambiguous/
missing outcomes, and structurally ingests a uniquely ranked direct PDF with
index identity and language provenance. A live 5000-D1 English/French run
selected the fillable edition in both languages; it retained three candidate
PDF links per page and produced source-linked SQLite records without a
form-specific manifest. The generic intake now retains page text spans,
AcroForm widgets and rectangles, XFA template paths, labels, controls, formats,
dataset-path candidates, native-field candidates, and widget links. A pinned
T2 Schedule 301 test verifies XFA candidate persistence and idempotent replay;
the generic intake and harvester tests pass (4 tests). This is an automated
structural intake stage, not reviewed semantic normalization: form role,
printed box identity, robust language detection, tax validation rules, and
safe generic fill remain incomplete. Optional Tesseract OCR for image-only
pages is now implemented as recorded above, but has not yet been exercised on
a real scanned CRA PDF in this environment. A second live run harvested the bilingual
2025 5000-R T1 returns: each has 295 XFA fields and 286 widgets. The public
`describe-intake` command queries those SQLite records by form ID/language and
returned all 295 XFA candidates for English. The current T2 index page exposes
decades of fillable editions plus an accessible variant; initial ranking
correctly refused its tie. Ranking now uses the anchor's own label and year
evidence, and the bilingual live T2 run selected the 2026 fillable PDFs with
382 XFA fields and 368 widgets each. The focused harvest tests now include
newest-edition selection and sibling-link context contamination. The full
2,534 language-entry harvest has not been run. The persisted relations tie the
index snapshot hash, landing-page snapshot hash, selected PDF hash, and
form/language identity together; byte-identical PDFs can retain multiple
source relations. The read contract now includes separately stored,
artifact-scoped normalized field candidates/localizations/widget links. On the
2026 T2 return's French edition, `describe-intake` returns 382 candidates; 381
have an XFA label, 310 have a line/box identifier candidate, and the type
candidates include decimal, text, date, Boolean, enum, and unknown. Those are
review inputs, not verified semantic mappings.
`describe-intake` is checked against a versioned JSON Schema for both generated
AcroForm and pinned XFA fixtures. Index batches now run with bounded workers
(default 4, maximum 12), use collision-safe temporary files for concurrent
identical URL downloads, and skip only entries at the current extractor
version. `--limit` advances past completed entries on the next invocation; the
parallel resumability regression and real bilingual T2 run both pass. This
makes broad acquisition practical, but the 2,534-entry harvest still has not
been executed. The first durable 50-entry batch completed with four workers:
42 PDFs were structurally ingested and eight pages had no direct PDF link.
Those records contain 4,612 XFA candidates and 4,363 linked widget records;
SQLite integrity is `ok` with zero foreign-key violations. `--limit` was
verified to advance over completed entries on the second batch call. Full
counts and outputs are in `specs/evidence/cra-index-harvest-batch-001.md`.
The next 50 unfinished entries were processed in batch 002: 29 completed, 20
had no direct PDF link on the landing page, and one transient SQLite lock for
5003-C English completed on retry. The cumulative catalog now has 72 completed
language artifacts across 36 distinct forms and 6,912 raw field candidates;
integrity and foreign-key checks pass. Batch 003 is underway. See
`specs/evidence/cra-index-harvest-batch-002.md` for the run record.
Batch 003 processed another 50 entries: 24 intake-complete, 26 with no direct
PDF link, and no failures. Cumulative totals are 96 language artifacts across
48 forms, 8,967 candidates, and 46 no-direct-link entries; database checks
remain clean. Details: `specs/evidence/cra-index-harvest-batch-003.md`.
Batch 004 processed another 50 entries: 22 intake-complete, 28 with no direct
PDF link, and no failures. Cumulative totals are 118 language artifacts across
59 forms and 10,663 candidates, with database checks still clean. Details:
`specs/evidence/cra-index-harvest-batch-004.md`.
Batch 005 processed 50 more: 18 intake-complete, 32 with no direct PDF link,
and no failures. The catalog now contains 136 completed language artifacts
across 68 PDF-backed forms and 12,361 candidates; integrity and foreign-key
checks remain clean. See `specs/evidence/cra-index-harvest-batch-005.md`.
Batch 006 processed another 50 entries: 16 intake-complete, 34 with no direct
PDF link, and no failures. Cumulative totals are 152 language artifacts across
76 PDF-backed forms and 13,921 candidates; database integrity remains clean.
See `specs/evidence/cra-index-harvest-batch-006.md`.

### 2026-10-19: catalog-wide XFA read audit and isolated path failures

Ran the runtime against all 364 catalogued XFA PDFs with source-hash checks.
The audit now finds local PDFs by content hash as well as their conventional
manifest-adjacent path, so all 364 were found with matching hashes and read
without an operation-level error. The read response was
`complete_for_selected_fields` for 172 artifacts and `partial` for 192; scoped
read capability is `supported` for 154 and `unsupported_xfa` for 210. These
counts describe whether the runtime can return its selected/catalogued fields,
not whether every taxpayer field is semantically mapped. Two forms had XFA
paths marked unique that were missing or ambiguous in their datasets packets,
which initially aborted each whole read. Reads now capture such lookup errors
per field and continue. CLI regressions for both affected forms verify the bad
field is `dataset_value_unavailable` while valid sibling fields still return.
The generated detailed result is `build/catalog-xfa-read-audit.json`.
This audit is now reproducible through `audit-xfa-reads`, which locates PDFs by
content hash across ordinary and content-addressed source layouts, writes the
per-artifact report, and exits nonzero for missing sources, hash mismatches, or
read failures. Its CLI regression covers content-addressed resolution on a
fresh structural-ingest database; the full command has been rerun successfully
against the 364-artifact catalog.

The full audit took about 15 minutes. Profiling a representative 226-field
read found that `read_form` recomputed the expensive artifact coverage report
inside `_catalog_fields` and again when building its result. It now computes
coverage once and shares that result. The profiled read dropped from 4.48 to
3.03 seconds; the 18 focused XFA mapping, runtime, and audit tests pass. The
full 364-artifact audit was rerun after this optimization and completed in 8
minutes 44 seconds, about 42% faster than the previous 15-minute run. All
capability, partial/complete, missing-source, hash, and runtime-error counts
matched the previous report exactly.

### 2026-10-19: read/fill raw XFA paths before semantic review

Added an end-to-end CLI regression for an initially unmapped T2 Schedule 301
artifact. `fill` accepts the raw template path only because the catalog records
a unique writable XFA dataset binding, writes the business number, and verifies
the value by readback. `read` extracts it with the localized accessible label,
XFA input type, dataset path, and widget bounding box without an LLM. Both
operations work before semantic mapping review, while the read response stays
`partial`, capability stays `unsupported_xfa`, and other fields keep explicit
blank or unbound statuses. This is structural field-path I/O with type and
binding checks, not complete form support or tax validation.

Extended the same public CLI roundtrip to T1 Schedule 3 in English and French.
Each test starts from an unmapped structural ingest, obtains the candidate field
ID and localized description from `describe`, fills the candidate, and reads it
back with its localized description and widget geometry. These tests verify
that raw candidate I/O is not coupled to the Schedule 301-specific XFA shape.

### 2026-10-19: catalog-wide XFA review queue

Added `draft-xfa-mapping-queue`, which runs the existing deterministic XFA
candidate extractor across every XFA artifact in a catalog and writes one
hash-keyed proposal plus a durable index. The queue is review-only and does not
change SQLite mappings or capability statuses. The CLI regression batches both
languages from an initially unmapped Schedule 301 and verifies 20 candidates,
no catalog mutation, and preserved review-required/non-writable statuses. A run
against the current catalog wrote 364 proposals with 38,935 candidates and zero
batch failures; 2,945 candidates still have unresolved PDF bindings. This makes
candidate extraction catalog-wide, but semantic approval and promotion remain
reviewed steps, and the queue does not claim every candidate is tax data.

### 2026-10-19: generic review pipeline on an initially unmapped schedule

Extended review and manifest ingestion to support an explicitly reviewed
`acroform_only` binding when the XFA field declares no dataset path but the PDF
field and widget are unique. The normal XFA dataset binding remains the
default, and protected/read-only fields remain rejected. Printed identifier
kind `amount_code` is supported alongside line and box identifiers so reviewed
mapping IDs can reconcile with existing amount-letter normalization.

The Schedule 301 regression starts from both unmapped bilingual PDFs, drafts
ten field candidates per language, reviews the English meanings and bindings,
reuses those identities on exact French XFA paths, and ingests both manifests
into a fresh catalog. All ten fields fill and read back in both PDFs. This is
followed by a generic `catalog-evidence-v1` capability scope: the catalog
verifies 10 mapped fields/widgets, zero unclassified widgets, and exactly the
Clear Data and Help controls as exclusions. Both artifacts pass read/fill
readiness and the bilingual regression fills and reads every mapped field.
This does not execute embedded tax calculations. The scope remains a reviewed
manifest declaration; the validator checks it against each ingested artifact.

### 2026-10-19: paired-language XFA mapping reuse candidates

Added `suggest-bilingual-xfa-reuse` to transfer source-reviewed semantic
identities as review-decision candidates only when source and target are the
same form edition, input types are compatible, and the target has a unique
dataset and PDF widget binding. Exact XFA paths are preferred; with source PDF
geometry, translated paths can also be suggested when same-page widgets have a
mutual unique-nearest geometry match within 10 PDF points. The Schedule 88 bilingual
test yields three exact-path and seven geometry-based candidates. All remain
review-required and include source and target template paths. The integrated
Schedule 88 regression feeds all ten decisions through the review CLI, merges
the fragment into the French manifest, ingests into a fresh catalog, and fills
and reads back all ten French fields. The suggestion command does not mutate
the catalog or approve mappings.

### 2026-10-19: reviewed XFA proposal to manifest pipeline

Added `review-xfa-mappings`, which requires a reviewer decision for every
candidate and validates the selected value types and unique XFA/PDF bindings.
It emits a manifest-ready mapping fragment while explicitly leaving the
catalog and capability state unchanged. The Schedule 88 regression runs
structural ingest, proposal generation, CLI review, manifest-fragment merge,
and a fresh normal ingest; the resulting catalog exposes all ten semantic
fields and passes the existing read/fill scope gate. The test includes a
printed-box identity in addition to field keys. Generic XFA mappings now
normalize `field_key`, `line`, and `box` identifiers using the catalog's
existing edition-scoped field-ID convention. Existing Schedule 88 roundtrip
coverage verifies actual PDF reads and writes. The review decisions remain
human/agent supplied; automating semantic approval and translating review
output into pinned source updates are still open work.

### 2026-10-19: review-only XFA mapping proposal stage

Added `draft-xfa-mappings` to draft semantic key/type and PDF-binding
candidates from catalogued XFA labels, pictures, paths, and widget geometry.
The JSON proposal is schema-validated, always marked `review_required`, and
cannot create mappings or writable fields. T2 Schedule 301's regression
produces ten data-field candidates and two excluded controls; it identifies
nine exact PDF paths and one nested date path. A label containing “15%” as an
arithmetic factor is not misclassified as a percentage field. English and
French proposals agree on all ten Schedule 301 candidate types, and Schedule 88
proposals match its ten reviewed types. CLI tests prove proposals do not mutate
SQLite. This adds automatic extraction of review evidence, while a person or
agent must still approve field meaning before declarations can pass the
capability gate.

### 2026-10-19: T2 Schedule 88 bilingual read/fill slice

Schedule 88 now has a deterministic ten-field bilingual contract. It maps the
corporation identity and year-end header, the income-earning website count,
Internet revenue percentage, and five localized website-address slots. The
generic field loader requires exact localized XFA descriptions, types/pictures,
unique dataset paths, unique PDF field paths, and one text widget per field. Its
capability scope accounts for all ten data widgets and explicitly excludes
only the Clear Data action and warning-note button. The end-to-end test checks
all descriptions, types, bounding boxes, blank reads, and exact value readback
after filling in both languages, with no LLM. Schedules 13, 25, and 88 are now
verified read/fill slices from the expanded T2 index intake; the other 106 new
candidates remain unsupported for read/fill. All three declare semantic
mappings in their bilingual manifests and use one generic field loader.
Schedule 25 also declares its options in the manifest for generic
reconciliation against XFA labels and native PDF `/Opt` values. These
declarations still require review; proposals for unfamiliar forms do not
automatically establish semantic meaning or fill readiness.

### 2026-10-19: T2 Schedule 25 bilingual read/fill slice

Schedule 25 now has a deterministic 78-field bilingual contract, including 25
foreign-affiliate control choices. The bilingual manifests declare these
options; a generic loader checks their labels against source text, verifies
saved values and native PDF `/Opt` order, and rejects drift. The end-to-end
test reads blanks, checks widget geometry, fills all 78 fields, and reads them
back in both languages without an LLM. A separate regression corrupts an
option label and verifies ingestion rejects it. Schedules 13, 25, and 88 are
the three verified slices from the expanded T2 intake; the other 106 new
candidates remain structurally catalogued and unsupported for read/fill. This
still does not infer semantic mappings for unfamiliar forms. Optional
PDF.js appearance checks remain skipped unless explicitly enabled with the
required browser libraries.

### 2026-10-19: deterministic first-pass T2 index intake

Added `ingest-t2-inventory --candidate-first` to turn the broad bilingual T2
schedule inventory into a reviewable intake plan. It selects only the first
fillable PDF resource from official landing-page evidence, requires the
English/French filenames to agree after removing their language suffix, marks
the edition identity method, and keeps applicability as `not_evaluated`.
`--exclude-pinned-manifest-root` skips exact already-pinned language artifacts.
The crawler downloads with six bounded workers, keeps a persistent URL-to-hash
cache, resumes from matching hash-pinned files in its source tree, and reports
transient failures without discarding successful artifacts. Synthetic
candidate/mismatch/unpublished, resumable fetch-cache, and partial-download
tests pass. Live intake selected 218 new English/French artifacts; 204 were
fetched in the final run and 14 reused from the interrupted attempt. The
staging tree reports 218 artifacts, SQLite integrity `ok`, and zero foreign-key
violations. The full source-tree replay now catalogs 368 artifacts across 183
forms and 184 editions (T1: 41 forms / 42 editions; T2: 142 forms / 142
editions), with SQLite integrity `ok` and zero foreign-key violations. The
109 newly added T2 schedules are present bilingually; Schedules 13, 25, and 88
now have scoped read/fill support, while the other 106 remain `unsupported_xfa`.
Intake extracts structure and does not infer applicability.
`build/catalog-report.json` and the generated CRA completeness inventory were
refreshed from this replay.

### 2026-10-19: T2 Schedule 13 bilingual read/fill slice

The deterministic field normalizer found 48 repeated/table line fields on each
Schedule 13 PDF. Added exact-path, localized XFA header mappings for business
number, corporation name, and tax-year end (including the distinct French
AcroForm date alias). A pinned capability scope accounts for all 51 taxpayer
fields and excludes only the localized Clear Data action. The bilingual
regression ingests without LLMs, asserts field/widget counts and PDF-point
geometry, reads blank PDFs, fills all 51 fields, and reads the outputs back.
Both artifacts validate as read/fill ready. The optional PDF.js appearance
test is present but could not run here because Chromium lacks system libraries
(`libatk-1.0.so.0`, `libatk-bridge-2.0.so.0`, and related X11/AT-SPI libraries).
This does not establish tax calculation or rule execution.

Status: in progress; bilingual T1/T2 package pipeline and selected end-to-end PDF slices implemented.
Date: 2026-10-08.
Owner: cra.
Immediate scope: T1 and T2 return families, English and French.
Long-term objective: a machine-readable, agent-executable SQLite catalog of all public CRA forms.

## 1. Outcome and boundaries

Build repeatable software that discovers official templates and instructions, extracts their structure, normalizes their meaning and PDF bindings, and loads SQLite. Agents develop extraction methods and review exceptions; they do not manually transcribe the PDF corpus into database rows.

A consumer must be able to select a supported form edition, inspect its bilingual field contract, extract completed values, and fill a template from supplied values. A return package is a collection of linked forms, not a single PDF.

Initial work defines T1/T2 inputs and outputs and proves both directions on a small representative corpus. It inventories supporting documents and schedules without assuming every source-document parser or every schedule is implemented immediately.

Written tax rules are preserved with evidence now. Executable tax calculations, eligibility decisions, and tax-rule validation are a later phase. Datatype, mapping, and PDF integrity checks belong in the initial phase. Output PDFs are artifacts; electronic filing payloads, submission, and CRA filing certification are outside this phase.

### User stories

- As a developer or agent, I can query a versioned form contract so that I know which values it accepts and where those values belong.
- As a user, I can provide a completed supported PDF and receive typed values with box/line identifiers and source evidence.
- As a user, I can provide typed values and a supported blank PDF template and receive a populated PDF with a precise completion report.
- As a maintainer, I can rerun ingestion after CRA changes a document without losing previous editions or silently changing existing mappings.

## 2. Working scope and assumptions

Start reconnaissance with the latest published T1 package (initial candidate: 2025, Ontario) and the current T2 edition. These are starting fixtures, not limits on the eventual T1/T2 catalog. Verify availability and applicability from official sources before pinning fixtures. Obtain both official languages; do not generate French by translating English.

Keep tax year/fiscal period, PDF edition, effective dates, province/territory, and residency variant separate. A T2 edition can cover multiple tax periods. Do not infer all applicability from a filename or publication date.

T1 package discovery must cover province/territory and residency variants as scope expands. Record Quebec dependencies explicitly; separate provincial-agency forms are external dependencies rather than silently included CRA forms. T2 provincial dependencies and separately administered returns require explicit inventory and boundaries.

Archived and missing artifacts stay visible in discovery records. No fillable PDF available is a supported catalog state, not a reason to omit a form. Short-return variants, amended returns, older years, scanned submissions, signatures, and dynamic PDFs are inventoried and assigned capability states before support is promised.

## 3. Input and output inventory

| Family | Context inputs | Supporting data/documents to inventory | Output package to inventory |
|---|---|---|---|
| T1 | Tax year; residence/jurisdiction; taxpayer and relevant household context | Slips such as T4/T5/T3; receipts; income and business records; deductions; credits; carryforwards; prior-return amounts | T1 return; applicable federal schedules; provincial/territorial forms; worksheets and related reporting forms |
| T2 | Fiscal-period start/end; corporation identifiers and status; relevant jurisdictions | Financial statements and GIFI-coded balances; tax adjustments; assets and depreciation; losses/carryforwards; ownership/association; credits and elections | T2 return; GIFI schedules; applicable tax schedules and supporting forms |

These are inventory categories, not an authoritative applicability checklist. Each actual document and dependency must have official evidence and a status.

For each input capture document identifier, language, edition, expected fields, repeatability, source authority, and which output fields it may supply. For each output capture identifiers, context, expected fields, upstream dependencies, instructions, and read/fill capabilities.

Differentiate supplied facts, imported values, derived values, and taxpayer choices. A dependency link records that one field contributes to another; it does not claim a verified calculation or selection rule. Many-to-one aggregation (for example multiple slips) remains unresolved until explicit logic exists.

## 4. Three public contracts

### A. Catalog ingestion

Input: discovery manifest containing family, official landing page, source language, candidate edition/applicability, template URLs, instruction/guide URLs, and discovery evidence.

Output: immutable source artifacts; per-stage structured extraction results; normalized SQLite rows; coverage and exception reports. Every normalized assertion has provenance, extraction method, method version, and review status.

A successful fetch does not mean successful normalization. Partial extraction can be stored as evidence but cannot be promoted to a ready-to-fill contract.

### B. Read a completed form

Input: PDF path or bytes, optional form/edition/language hint, and catalog version. Resolve identity through PDF structure and content against catalog fingerprints. Filled-file hashes naturally differ from blank-template hashes. Unknown or ambiguous editions must yield an explicit unresolved result.

Output envelope:

```json
{
  "contract_version": "2",
  "operation": "read",
  "document": {"family": "T1", "form_id": "example", "edition_id": "example", "language": "en", "sha256": "..."},
  "status": "partial",
  "fields": [
    {
      "field_id": "example-field",
      "printed_identifier": "example-line",
      "occurrence": 0,
      "value_type": "decimal",
      "value": "1234.56",
      "raw_value": "1,234.56",
      "value_status": "present",
      "method": "acroform",
      "evidence": [{"page_index": 0, "widget_id": "example-widget", "bbox": [10, 20, 100, 40]}],
      "checks": []
    }
  ],
  "issues": [],
  "tax_validation_status": "not_implemented"
}
```

The identifiers above are illustrative, not extracted CRA facts. Return all expected fields with statuses such as present, blank, unreadable, unsupported, or conflicting; distinguish zero from blank and a missing key from explicit null. Preserve raw strings alongside normalized values. Monetary decimals use exact decimal strings, never binary floating point. Identifiers are strings, preserving leading zeroes. Read unchecked controls according to documented export states rather than guessing their meaning.

### C. Fill a blank form

Input: exact template artifact/edition, language, catalog version, field values keyed by canonical field ID and occurrence, plus an explicit formatting/output policy.

Output: a new populated PDF; a machine-readable report listing written, omitted, rejected, unknown, read-only, and unsupported fields; readback results; appearance-check status; tax-validation status.

Default behavior rejects unknown fields, ambiguous mappings, invalid types, and unsupported writes. Validate the entire request before writing. No silent truncation, overwriting the input template, or unreported partial success. Optional partial mode must be explicit and label its output partial. Requiredness based on unimplemented tax logic is reported as unresolved rather than enforced by guesswork.

Outputs preserve the template fingerprint and catalog/mapping versions used. Signed PDFs require an explicit capability/policy result; do not invalidate signatures silently. Do not execute embedded PDF JavaScript as part of extraction or filling.

## 5. Normalized SQLite model

Implement SQL migrations after reconnaissance confirms cardinalities. Keep source documents immutable on disk; SQLite stores their manifests and structured facts. Keep taxpayer runtime data separate from the public catalog by default.

| Entity | Responsibility and key relationships |
|---|---|
| forms | Stable CRA identifier, return family, document role, lifecycle status |
| form_editions | Edition identity, revision, applicability evidence; belongs to a form |
| edition_contexts | Tax-year ranges, fiscal-period conditions, jurisdiction and residency variants; unknowns explicit |
| form_localizations | Edition + language: official name, purpose, description, landing page; sourced statements |
| form_localization_sources | Localized title/purpose source URL, content hash, source text, extraction method, and review status |
| artifacts / artifact_sources | Content hash, relative storage path, format, PDF capabilities; all source URLs, fetch times and HTTP metadata |
| edition_artifacts | Link editions to language/format-specific artifacts without assuming URL or hash uniqueness identifies an edition |
| pages | Artifact + zero-based page index; dimensions, media/crop boxes, rotation, coordinate transform |
| semantic_fields | Edition-scoped candidate field IDs, printed identifier text/kind, occurrence, value type, normalization/review status |
| field_localizations | Field + language + source artifact: accessible description, written filling instructions and source template path |
| field_options | Enumerated semantic choices and localized labels |
| xfa_field_instances / widgets / field_bindings / field_binding_widgets | Preserve repeated XFA template-path instances and their labels/states; record PDF field and XFA dataset path candidates, widget occurrences, page and rectangles, export states, format and read/write adapter; link raw evidence to semantic candidates |
| rules / rule_localizations | Sourced rule identity, language text, applicability, review status; executable logic absent initially |
| rule_targets | Many-to-many rule links to fields/forms; preserve form-level instructions |
| dependencies | Source-to-output field/form/document relations; written conditions and logic status |
| evidence / assertion_evidence | Artifact or HTML snapshot, text/span/page/rectangle, extraction method/version; attach to individual assertions |
| pipeline_runs / stage_results | Input fingerprints, configuration/tool versions, stage outcome, derivative paths and issues |
| review_items / mapping_overrides | Unresolved assertions, decisions and versioned corrections; no edits to raw evidence |

Uniqueness is edition- and occurrence-aware. Printed line/box numbers are not globally unique, and some fields have none. Preserve section and row context. English and French share canonical semantics only when alignment is evidenced; unmatched translations remain explicit. Do not merge different editions merely because printed numbers match.

Foreign keys and atomic catalog promotion are mandatory. Rule text translations can differ or be unavailable; preserve discrepancy states. Overrides apply to identified artifact/mapping versions and must be reconsidered after source changes.

## 6. Geometry and PDF execution contract

Store original PDF widget rectangles and page geometry plus a canonical top-left coordinate system in PDF points (1/72 inch), with zero-based page indices. Define and test transformations for crop offsets and rotation; label every rectangle with its coordinate space. Raster/OCR coordinates include rendering DPI and transforms back to canonical space.

Keep label rectangles, printed-number rectangles, and writable/value rectangles distinct. Preserve each widget's original PDF user-space rectangle and page geometry, and expose a crop-relative top-left display rectangle after applying page rotation. Preserve multi-widget fields, radio groups, checkbox export values, repeated rows/recipients, split digit/date cells, multiline limits, font/alignment, maximum length, and read-only/calculated states where present.

Adapter selection follows observed capabilities:

1. AcroForm: inspect fields/widgets; write native values and correct appearance states.
2. XFA or dynamic forms: detect explicitly; assess tooling during reconnaissance. No generic AcroForm success claim for XFA.
3. Static text/vector forms: extract native text and drawing geometry; infer candidate value regions, then review mappings before enabling overlay writes.
4. Scanned/flattened inputs: identify and align supported templates, then use bounded OCR; report alignment and field uncertainty. This capability follows the native-field slice.

A writable mapping requires both value readback and rendered appearance verification. Native-value equality alone cannot prove that a viewer displays the value correctly. Store capability states per artifact: discovered, fetched, structurally extracted, normalized, reviewed, read-ready, fill-ready, unsupported.

## 7. Local ETL stages

Use a Python CLI with explicit stages, immutable artifacts, structured intermediate JSON, and SQLite. Select PDF/HTML/OCR libraries through fixture experiments rather than committing to untested support. Start on one machine; add distributed queues only if measured needs justify them.

| Stage | Input → output | Gate |
|---|---|---|
| Discover | Official indexes/packages/linked forms → bilingual manifest and dependency inventory | Every discovered entry accounted for; provenance retained |
| Fetch | Manifest URLs → HTML/PDF snapshots and checksums | Content signature, redirects, status and completeness checked; bounded retries |
| Inspect | PDF bytes → format/capabilities/page/field tree inventory | Unsupported, corrupt, encrypted and dynamic files classified |
| Extract | PDF structure/text/drawings or OCR → raw fields, spans, geometry, instructions | All encountered widgets/pages accounted for; no empty-template success |
| Normalize | Raw extraction + versioned mappings → semantic fields/localizations/rules | Schema, identity, type and mapping checks; uncertainties retained |
| Align | English/French outputs → reviewed semantic links | Evidence-backed alignment; no forced matches |
| Validate | Candidate contracts → readiness/coverage/issues | Field/widget reconciliation and geometry checks |
| Load | Accepted candidate records → transactional SQLite edition promotion | FK checks, idempotency and rollback verified |
| Report | Discovery/run/catalog records → JSON coverage/review report | Counts reconciled by family, edition, language and capability |

Stage outcomes distinguish success, partial/review-required, unsupported, transient fetch error, and fatal/corrupt input. A valid zero-widget static PDF is classified for another adapter, not rejected merely for lacking fields. Reuse a derivative only when source hash, tool version and configuration match. Failed runs leave the last accepted catalog intact.

CLI contract and implementation status:

- Implemented: `python -m cra_forms ingest`, `describe`, `read`, and `fill` for catalogued XFA fields with unique candidate dataset and PDF field paths.
- Implemented: `read-intake` can identify a completed PDF from its catalogued XFA template, value-independent AcroForm structure, or static-layout fingerprint and accepts a template hash as an explicit pin. Each structural fingerprint must uniquely resolve to one intake artifact; duplicate matches fail and require an explicit hash. The real-CRA generic XFA CLI tests exercise automatic completed-file readback, and the synthetic AcroForm CLI regression verifies both automatic completed-file readback and duplicate-structure rejection.
- Implemented: aggregate `report` emits catalogued form/edition/artifact coverage, bilingual localization and artifact gaps, read/fill capability states, and field review queues. It explicitly marks the denominator as catalogued forms and discovery completeness as unassessed.
- Implemented: `discover-cra-form-index` fetches or replays both official CRA forms-by-number indexes and aligns localized rows by exact identifier; the 2026-10-14 pinned snapshot contains 1,267 entries in each language, 1,267 bilingual identifier matches, and no language-only entries. It retains update dates and review-required archived/cancelled title markers, without inferring purpose, family, applicability, or PDF availability. `reconcile-cra-form-index` joins that inventory to bilingual T1 package crawls, the T2 return/index schedule inventory, and the catalog. The pinned reconciliation finds 102 T1 package-linked candidates, 141 T2 return/index candidates (including unpublished Schedule 92), and exact index rows for all 67 catalog forms. Of eight catalogued T1 inputs without direct package links, five (T4, T4A, T4FHSA, T4RSP, T5) have bilingual field-reference evidence, two (T1135, T4E) are bilingual targets of sourced T1 rules, and T3 is the bilingual source of guide-rule inputs routed to T1 lines. All eight have at least one catalog relationship edge, kept distinct from direct package-link discovery; these edges do not establish year applicability. This is a source-evidence reconciliation, not an applicability decision or a complete family census. `discover` fetches or replays one official CRA HTTPS landing-page snapshot; `discover-crawl` follows bounded same-language form pages and can optionally traverse T1 regional package pages; `discover-t2-schedules` joins SQLite T2 return references to pinned bilingual CRA schedule indexes and retrieves matching official form pages. Its `--all-indexed-schedules` mode also discovers every direct T2SCH link in the supplied bilingual T4012 appendix indexes, retaining whether an entry came from the return or the broader official index. Its optional `--publication-evidence` input verifies pinned bilingual CRA guide excerpts and records referenced schedules the CRA does not publish, such as Schedule 92. Each stage stores SHA-256-pinned sources and retains link context and review-required candidates. Full edition/year/PDF reconciliation against the broad index, T1/T2 package/form family census, broader T1 regional package discovery, broad XFA mapping, and whole-form static/flattened PDF support remain open. `read-static --ocr` provides an optional, field-bounded OCR slice for T2203. `describe` includes artifact-level page/widget/field coverage and explicit unresolved field lists.

```text
cra-forms discover --url <official-cra-url> --form-id <candidate-id> --family t1|t2 --language en|fr --output discovery.json
cra-forms discover-cra-form-index [--offline --snapshot-manifest index-inventory.json] --output cra-form-index.json
cra-forms reconcile-cra-form-index --index-inventory cra-form-index.json --t1-crawl-en crawl-en.json --t1-crawl-fr crawl-fr.json --t2-inventory t2-schedules.json --database catalog.sqlite --output reconciliation.json
cra-forms discover-crawl --url <package-url> --form-id <candidate-id> --family t1|t2 --language en|fr --max-pages 25 --output package-discovery.json
cra-forms discover-t2-schedules --database catalog.sqlite --index-en index-en.json --index-fr index-fr.json --publication-evidence schedule-publication-evidence.json --output t2-schedules.json
cra ingest --manifest manifest.json --database catalog.sqlite
cra inspect <pdf>
cra describe --form <id> --edition <id> --language en|fr
cra read <pdf> --database catalog.sqlite [--form ID] [--edition ID] [--language en|fr]
cra fill --template <pdf> --values values.json --output filled.pdf
cra report --database catalog.sqlite --output coverage.json
```

JSON schema versions and stable error codes make these commands agent-executable. Progress goes to stderr; structured results go to files/stdout. Shell prompts and interactive questions are excluded from batch runs.

## Implementation progress (2026-10-08)

- A reproducible bilingual CRA form-index station now snapshots the official forms-by-number index and extracts each identifier, localized title, landing page, update date, and review-required status marker. It aligns entries by exact identifier and refuses duplicate IDs, malformed dates/rows, non-CRA links, or changed snapshot hashes. The 2026-10-14 source replay contains 1,267 entries per language, all 1,267 IDs matching across English/French, 122 archived and five cancelled entries per language; source hashes and the full result are pinned under `data/sources/discovery/html/` and `specs/evidence/discovery-cra-form-index.json`. Offline replay is byte-for-byte deterministic and schema-validated. All 66 identifiers in the current catalog match an index row, though this does not verify titles, edition currency, package dependencies, or PDF completeness. Titles do not supply purpose or family classification; every candidate still needs its purpose, applicability, linked PDF, and edition evidence. See `cra_forms/index_discovery.py`, `cra_forms/schemas/cra-form-index-discovery.schema.json`, and `tests/test_cra_form_index_discovery.py`.
- A reconciliation station now joins the CRA index to bilingual national T1 package crawls, the sourced T2 return/index schedule inventory, and SQLite catalog identities. The pinned output identifies 102 T1 package-linked form candidates and 141 T2 return/index candidates; T2SCH92 remains visible as an intentionally unpublished T2 schedule outside the forms-by-number index. All 67 catalog IDs occur in the index; 28 of 36 catalogued T1-family forms have direct package-link evidence, and the other eight have localized catalog relationship evidence: T4, T4A, T4FHSA, T4RSP, and T5 through field references; T1135 and T4E as T1 rule targets; and T3 as the source of guide-rule inputs routed to T1 lines. All 31 T2 catalog forms match the supplied return/schedule evidence. Candidate family hints retain source links and stay distinct from catalog family labels; applicability is not inferred. The command result is `specs/evidence/cra-form-index-reconciliation.json`; reconciliation tests pass and the replay remains schema-valid. See `cra_forms/reconcile_discovery.py`, `cra_forms/schemas/cra-form-index-reconciliation.schema.json`, and `tests/test_cra_form_index_reconciliation.py`.
- Form names, purposes, landing pages, and their source snapshots are now also stored under `(edition_id, language)`. Ingestion refreshes only the selected edition's provenance; `describe --edition` returns that edition's localization through the existing top-level contract and exposes edition-keyed localization records, while `report` includes localization and source evidence on each edition and counts edition-level language gaps overall and by T1/T2 family. The form-level localization tables remain as a compatibility view for existing consumers. Regressions ingest two distinct T2 editions with different metadata and source evidence, and separately verify that edition localization gaps are detected even when both artifact languages exist and the form-level language coverage is complete. A fresh replay of all 132 pinned artifacts populated 132 edition-language localization rows and 240 source rows with zero missing edition localizations, SQLite integrity `ok`, and zero foreign-key violations; see `tests/test_t2_ingest.py::test_localization_provenance_is_preserved_per_edition` and `tests/test_catalog_report.py::test_catalog_report_summarizes_bilingual_artifacts_and_cli_output`.
- `ingest-tree` now has an abrupt-process-interruption recovery test in addition to ordinary validation-failure rollback coverage. A subprocess exits after staging its first artifact; the accepted catalog remains byte-for-byte unchanged, and a fresh batch run builds and atomically promotes a valid catalog. The interrupted process leaves an isolated `.stage` file, which is not reused by the subsequent run. Stale mapping-override rejection and offline replay are also covered by `tests/test_mapping_overrides.py` and `tests/test_ingest_tree.py`.
- When a CRA schedule landing page omits its purpose, ingestion now extracts only the leading explicit “Use this schedule/form” or French “Utilisez cette annexe” bullet from page one. It stores the exact normalized source text as a review-required localized purpose candidate linked to the official PDF URL and SHA-256; it does not interpret conditions as tax logic. Bilingual T2 Schedules 56, 58, 67, 68, and 78 add ten such records. Rebuilding all 90 pinned artifacts leaves only T4FHSA's two purpose localizations unresolved; its page and slip provide no sourced purpose text. See `tests/test_pdf_purpose_extraction.py` and the affected schedule specs.
- Bilingual T1 package generation now includes the discovered Ontario provincial return 5006-C alongside 5006-R. A package-level test uses the verified CRA crawl to select the catalogued 5006-C artifact, generates both PDFs, and confirms line 10100 on the federal return plus Ontario line 12 by independent package readback. Applicability remains caller-selected rather than inferred from province context. See `tests/test_package_fill.py` and `specs/story-package-fill.md`.
- The offline `ingest-tree` command now builds or updates a catalog from every pinned PDF/manifest pair under a source root. It validates each artifact through normal ingestion, checks foreign keys and SQLite integrity, then atomically replaces the target; failures preserve the prior database. A full run over all 90 local source manifests completed with zero foreign-key violations and `integrity_check: ok`; replay and rollback are covered by tests. The resulting local catalog is `build/catalog.sqlite`. This is a fixture catalog, not proof that the CRA-wide T1/T2 inventory is complete.
- Widget ingestion persists the original PDF user-space rectangle and a canonical crop-relative, top-left display rectangle after clockwise page rotation. `describe` and read results expose both spaces; existing catalogs migrate and backfill canonical coordinates from stored page geometry. Tests cover all four right-angle rotations, non-zero crop offsets, bounds, invalid inputs, legacy catalog migration, and real T2 widget persistence/readback.
- T1 Schedule 6 (Canada Workers Benefit) is acquired from the bilingual 2025 Ontario package crawl, with source-pinned manifests and PDFs. The five-page hybrid PDFs normalize 68 bilingual semantic candidates: 36 line candidates, 22 localized Part A/B chart cells identified by `line_column` IDs and exact AcroForm paths, six verified yes/no groups, and four occurrence-specific Step 2/3 amounts. The chart cells have explicit XFA no-bind declarations and remain AcroForm-only; 63 writable fields roundtrip with the main T1 return in package tests. The English `num.percent{}` XFA picture is recognized as a percentage, aligning line 26's type with French. Whole-form capability remains unsupported XFA, with eight remaining widgets, all clear-data or footnote controls. See `specs/t1-schedule6-ingestion.md` and `tests/test_t1_schedule6.py`.
- T1 Schedule 7 (RRSP, PRPP, SPP, HBP, and LLP) is now acquired from the bilingual 2025 Ontario package crawl with source-pinned manifests and PDFs. Each four-page artifact has 31 localized line candidates (29 decimal, two Boolean) and 36 widgets; all 31 values generate and read back with the T1 return in package tests, including two repeated line 9 amounts. The two unchecked Boolean defaults are reported as explicit false values, preserving false-versus-blank semantics. Five remaining widgets are clear-data or note controls; whole-form capability remains unsupported XFA. See `specs/t1-schedule7-ingestion.md` and `tests/test_t1_schedule7.py`.
- T1 Schedule 11 (Federal Tuition Amount and Canada Training Credit) is now acquired from the same bilingual crawl with source-pinned 2025 PDFs and manifests. Each two-page artifact normalizes 31 candidates (30 decimals, including both line 14 occurrences, and one Boolean box), all of which roundtrip with the T1 return. The unchecked Boolean default reads as explicit false; three remaining widgets are controls and whole-form capability remains unsupported XFA. See `specs/t1-schedule11-ingestion.md` and `tests/test_t1_schedule11.py`.
- T1 Schedule 12 (Multigenerational Home Renovation Tax Credit) is acquired from the bilingual crawl with source-pinned manifests and PDFs. Its 10 line candidates and all 75 cells in the 15-row receipt table now normalize from localized source labels and exact field paths. Eight line values and all 75 receipt cells roundtrip with the T1 return in both languages; line 4 remains read-only and line 9 is a read-only percentage. Three widgets and seven XFA fields remain unresolved, so whole-form capability stays unsupported. See `specs/t1-schedule12-ingestion.md` and `tests/test_t1_schedule12.py`.
- T1 Schedule 13 (Employment Insurance Premiums on Self-Employment and Other Eligible Earnings) is now acquired from the bilingual crawl with source-pinned manifests and PDFs. Each two-page artifact has twelve aligned decimal line candidates, including newly mapped line 8 and repeated intermediate amounts for lines 9 and 10; eleven writable fields roundtrip with the T1 return. Lines 2, 3, and 6 use the explicit `LineN.Amount` XFA hierarchy to avoid mistaking internal label numbers for printed identifiers; their original localized descriptions retain those numbers as evidence. Five widgets and eight XFA fields remain unresolved, so whole-form capability remains unsupported. See `specs/t1-schedule13-ingestion.md` and `tests/test_t1_schedule13.py`.
- T1 Schedule 15 (FHSA Contributions, Transfers, and Activities) is acquired from the bilingual crawl with source-pinned manifests and PDFs. Each four-page artifact now yields 66 localized candidates: 61 writable decimal fields, two writable Boolean controls, and three read-only amounts. All 63 writable candidates roundtrip with the T1 return; unchecked controls remain explicit false values. Six internal label IDs are corrected from exact XFA hierarchy while retained in descriptions. Ten repeated line amount widgets now use occurrence-specific exact-path bindings with aligned bilingual IDs and calculation-rule targets. Four widgets and one XFA field remain unresolved, so whole-form capability remains unsupported. See `specs/t1-schedule15-ingestion.md` and `tests/test_t1_schedule15.py`.
- T4FHSA is now acquired from official bilingual 2025 landing pages with source-pinned PDFs and manifests. Each two-page slip has 16 box candidates, including decimal box 18, while 28 widgets and 27 XFA fields remain unresolved. CRA's landing pages provide no purpose paragraph, retained as unresolved. `fill-package` now supports an explicit generated-schedule target for sourced supporting-input transfers; bilingual T4FHSA box 18 → Schedule 15 line 1 fills and reads back with the T1 package. Six direct box cross-references are retained for Schedule 15 lines 1, 6, 18, 21, and 59; boxes 32 and 34 remain separate inputs to line 18, and conflicting transfer values are rejected rather than summed. See `specs/t4fhsa-input.md` and `tests/test_t4fhsa_package_input.py`.

- Official current T2, T4, T4A, and 2025 Ontario T1 PDF fixtures are acquired and hash-pinned; T1/T2/T4/T4A English and French artifacts are represented. See `specs/t1-t2-fixture-inspection.md`.
- The `discover` stage snapshots one official CRA landing page per invocation and extracts localized page title/purpose plus main-content resource links. `discover-crawl` follows only same-language form pages to one configured depth, detects loops, enforces page bounds, preserves surrounding conditional link text, and replays every page offline from a previous crawl JSON. Both distinguish fillable, standard-print, large-print, accessible-text, package, form-page, and guide candidates in English/French; global navigation/footer links are excluded. Six seed snapshots cover the 2025 Ontario T1 package and return plus the current T2 return in both languages; two package crawls cover 24 pages each and show 22 current fillable PDF candidates plus one linked T2203 page without a fillable PDF in each language. Outputs and checksums are in `specs/evidence/discovery-*.json` and `data/sources/discovery/html/`. Package links remain applicability candidates, not tax decisions. See `specs/story-discovery.md`.
- T2 schedule discovery now joins the current bilingual T2 return's 28 distinct schedule references to English/French T4012 index snapshots, then retrieves 27 matching bilingual CRA schedule landing-page pairs (54 hash-verified HTML pages). Bilingual T4012 chapter snapshots confirm Schedule 92 is not published by the CRA; the inventory now records its localized title, purpose, line 727 destination, source excerpts, and lack of a fillable PDF instead of leaving it as a missing-index case. Seven other schedules have no usable purpose text in either language and remain flagged rather than assigned boilerplate. Output replays exactly offline when the publication-evidence manifest is supplied. Evidence is in `specs/evidence/discovery-t2-schedule-index-*.json`, `specs/evidence/discovery-t2-schedules.json`, `specs/evidence/t2sch92-publication-evidence.json`, and `data/sources/discovery/t2-schedules-html/`. This is a sourced dependency inventory, not a complete CRA T2 schedule list or applicability calculation. See `specs/story-discovery.md`.
- T2 schedule discovery joins the current bilingual return's 28 distinct references to T4012 indexes and has an `--all-indexed-schedules` mode for every direct `T2SCH` landing-page link in those supplied indexes. The pinned 2026-10-08 indexes list 139 matching schedule pages per language; 112 pairs are additional to the 28 return references. The expanded snapshot contains 140 records including Schedule 92's reviewed not-published status, 278 verified HTML snapshots, and fillable-PDF candidates on each published landing page. Eighty-eight page/language purpose-extraction issues remain explicit, and the full inventory replays offline exactly. Evidence is in `specs/evidence/discovery-t2-schedule-index-*.json`, `specs/evidence/discovery-t2-all-indexed-schedules.json`, `specs/evidence/t2sch92-publication-evidence.json`, and `data/sources/discovery/t2-all-indexed-html/`. This covers the supplied T4012 indexes, not the CRA-wide form catalogue or schedule applicability. See `specs/story-discovery.md` and `tests/test_document_dependencies.py::test_pinned_t2_full_index_inventory_accounts_for_all_bilingual_schedule_pages`.
- T2SCH125 and T2SCH141 are now hash-pinned and ingested from the discovered bilingual CRA pages. `form_localization_sources` stores the page-heading title evidence and the bilingual RC4088 purpose evidence; `describe` exposes these source statements. In both languages the T2 return references now resolve. T2SCH125 line 0001 (text) and line 0003 (decimal AcroForm-only) roundtrip with readback and geometry; T2SCH141 line 300 is a Boolean candidate whose XFA states remain unmapped. The four artifacts remain `unsupported_xfa` despite selected-field coverage. See `specs/t2-discovered-schedule-ingestion.md`.
- The T2SCH141 Boolean adapter now covers all uniquely bound two-state checkbuttons whose first XFA item matches the native widget export and whose second item is the declared off value: lines 301–304 and 310 in both languages, plus French lines 312–313. Bilingual true/false read/fill roundtrips cover every such field. PDF.js 5.4.624 verifies checked/unchecked line 301 (`/2`) and checked line 302 (`/3`) in both languages. XFA-only writes did not change widget appearance, so the adapter synchronizes the dataset and native widget state. Three-state lines 300 and 311 remain unsupported. These selected paths do not promote either whole schedule from `unsupported_xfa`; see `specs/story-xfa-checkbox-states.md`.
- The T2SCH141 XFA yes/no groups are now represented as one Boolean field each, with raw child options preserved separately. All 15 group fields have unique dataset paths and matching native radio groups in both languages; true/false read/fill roundtrips pass, and blank remains distinct. PDF.js verifies both radio selections for line 095 in English and French. The source's French numeric states (`1`/`2`) and English caption values (`Yes`/`No`) are mapped through the localized captions and ordered native widget options. See `specs/story-xfa-checkbox-states.md`.
- T2 Schedule 141's corporation name, business number, and fiscal-period-end header fields now map in both languages using exact bilingual labels, the eight-digit date mask, and an exact PDF alias for the nested date widget. The package regression fills and reads back all 39 semantic candidates in each language, including all classified checkboxes/radios, amounts, descriptions, and headers; PDF.js batch checks all candidate appearances, alongside the focused selected checkbox/radio checks. Coverage has 54 normalized widgets and zero unclassified widgets per language, while whole-form XFA support remains unavailable. See `specs/t2-discovered-schedule-ingestion.md`, `tests/test_t2_schedule141.py`, and `tests/test_pdfjs_render.py::test_t2sch141_all_candidates_render_bilingually`.
- The current T2 return's 22 bilingual yes/no radio groups now use the same group adapter. All 22 read/fill as native JSON Booleans in both languages, preserve blank, and pass a batched true/false roundtrip. PDF.js verifies both selected options for line 010 in English and French. Joint T2 semantic candidate coverage is now 221 matching IDs, including four occurrences each for lines 490 and 500 when the source labels explicitly number all rows. The stored group-level control candidates are counted separately from the physical XFA `<field>` nodes; reports exclude group children from the unresolved queue when their group mapping is verified. See `specs/story-t2-bilingual-edition.md`, `tests/test_t2_bilingual.py`, and `cra_forms/ingest.py`.
- The local CLI ingests these PDFs to SQLite with normalized form family/role, localized metadata, page geometry/text, raw PDF field records, widgets, XFA accessible labels/types, and explicit XFA capability limits. The `describe` command emits a machine-readable contract with artifacts, fields, widgets, and source references.
- An evidence-backed crosswalk parser maps the T1 line 10100 label to T4 box 14 in both languages. Tests query this link back to both repeated T4 slip definitions in the same catalog.
- Automated tests cover real-PDF structure and labels, crosswalks, fetch checksum/cache behavior, invalid/corrupt input rejection, idempotency, injected database rollback, CLI ingest/describe/read/fill and versioned error contracts, catalog migrations, typed-value rejection, semantic normalization/localization, T2 Schedule 100 bilingual ingestion/GIFI extraction and row-slot geometry, T2 schedule-reference capture/resolution and index-to-landing-page inventory replay, bilingual field options and condition-prefix recognition, synthetic T1/T2/T4 XFA dataset roundtrips, and an opt-in independent-renderer field check.
- Runtime adapters now read/write either an explicit XFA dataset leaf or a uniquely identified exact AcroForm path for an explicitly unbound XFA field. T1 line 10100 has no dataset bind, but its exact PDF field path reads/fills through AcroForm `/V`; English and French roundtrips pass and PDF.js confirms visible output. Whole-form coverage and Adobe parity remain unverified.
- Ingestion records unique XFA dataset leaf-name candidates and exact PDF field paths. A field with explicit `bind match="none"` can be promoted only to an AcroForm-only candidate when its template path maps to one exact PDF field; this does not claim an XFA dataset binding.
- Catalog-backed `read`/`fill` CLI commands resolve field IDs against the selected edition, verify XFA template identity, reject unproven/ambiguous mappings and unsupported types, and synchronize XFA dataset plus an explicitly resolved AcroForm `/V` field. CLI tests ingest T2, read a blank field, fill it, and read the result back; T1 and T2 direct adapter tests exercise a decimal and a text field.
- A conservative normalization pass gives unique printed identifier/type pairs edition-scoped semantic candidate IDs, preserves EN/FR labels independently, and links candidates to source XFA paths, dataset/PDF path candidates, and widget rectangles. Repeated T4 box 14 values collapse only under the verified shared-global rule; the protected presentation path remains evidence. T1 line 10100 is explicitly AcroForm-only, while T1 French line 10130 remains without a writable path.
- Localized social-insurance-number labels and source digit masks now type T4/T4RSP and T2 Schedule 7 SINs as string identifiers; T4RSP box 61 is a mixed digit/letter identifier validated against its XFA text mask. The T4RSP package path reads all 18 boxes bilingually, and PDF.js checks leading-zero SINs and account-number appearance. Reingestion removes stale automatic type-scoped bindings for the current artifact, including shared-global presentation copies, before writing the revised semantic field IDs. Fresh and existing-catalog rebuild tests cover both normal and shared-global mappings; the complete 90-artifact batch succeeds twice with SQLite integrity and FK checks. See `specs/story-normalized-semantic-fields.md`, `specs/t1-t4rsp-input.md`, `tests/test_semantic_normalization.py`, and `tests/test_t4rsp_package_input.py`.
- Added the official bilingual T2SCH100 Schedule 100 fixtures as a T2 schedule dependency. Ingestion parses its 56 printed common GIFI code descriptions and four required schedule codes with page provenance; the printed list remains explicitly incomplete and no arithmetic checks are inferred. See `specs/t2-schedule-inspection.md`.
- XFA `bind match="none"` is retained as an explicit no-binding state. Repeated template fields with a matching dataset leaf are marked ambiguous instead of receiving a unique name-match candidate unless the template explicitly declares a global binding.
- Schedule 100 layout normalization records 111 bilingual row slots (assets, liabilities, shareholder equity, retained earnings), decimal amount types, code identifier types/fixed total codes and linked widget rectangles. Fixed total amounts (2599, 3499, 3620, 3849) and dynamic code/amount cells receive semantic candidates when their XFA template paths map to unique exact AcroForm paths. Bilingual tests roundtrip all fixed totals and first, middle, and last dynamic rows in each of four statement sections, with four-digit validation and localized code lookup; XFA dataset binding is still explicitly absent and schedule-level completeness is not claimed. `fill-package` can generate a T2 return plus explicitly requested Schedule 100 output, validates the schedule as a catalogued return dependency, stages outputs until all readbacks pass, and reports each generated document. Three Schedule 100 header fields (corporation name, business number, fiscal-period end) now roundtrip bilingually through unique XFA dataset and PDF candidates; the first two use exact paths and fiscal-period end uses a unique PDF leaf-name match beneath a group. `describe` reports per-page coverage: 221 of 227 interactive fields/widgets are normalized, with six controls explicitly unresolved (four footnote toggles and two clear-data buttons). PDF.js verifies total-assets output, dynamic code and amount visibility across all four sections, and the three corporation header fields in both languages. Chromium used temporary user-space Ubuntu libraries; no system packages were installed.
- The bilingual T2 + Schedule 100 package test now fills all 220 writable semantic fields in Schedule 100 and reads them back exactly, leaving its single read-only code field untouched. The catalogued dependency is still checked, and the package reports the generated return and schedule separately. This extends package output verification without asserting schedule-level readiness or executing GIFI rules. See `specs/t2-schedule-inspection.md` and `tests/test_package_fill.py`.
- Each repeatable row's code input names the `gifi_codes` collection/key and edition/language scope in `describe`; `read` enriches a populated code with a localized `gifi_code_lookup`. Fixed total codes include their localized definitions, and out-of-subset four-digit codes remain present with an unmatched status.
- XFA accessible labels that explicitly state digit/letter counts now produce separate filling-instruction candidates and method provenance, exposed on raw and normalized fields. English and French date component hints are tested; other label text remains source description only.
- Exact XFA date picture `text{9999-99-99}` is retained as `format_picture` and promotes a textEdit to the `date` value type. T2 line 060 rejects invalid calendar dates before output creation. Both current T2 languages retain separate source paths but share 221 candidate semantic IDs; the French line 060 date reads/fills and renders with its own binding. See `specs/story-t2-bilingual-edition.md`.
- XFA dropdown display labels and saved values are paired by source order in `field_options` and exposed through `describe`; blank placeholders and separators remain nonselectable. T1 English/French stored values stay independent even where labels match. Catalog-backed fill now accepts verified stored values for uniquely bound enum fields and rejects display labels that differ from stored values. The T1 residence selector roundtrips `ON` and PDF.js visibly renders `Ontario`; unbound T2 dropdowns remain unwritable. See `specs/story-field-options.md`.
- Reingesting an artifact rebuilds its extracted option rows, replacing stale label-only mappings with saved-value pairs while retaining idempotent row counts; a regression test simulates the old mapping and verifies refresh.
- Successful CLI results now identify contract version `1` and operation; command failures emit machine-readable JSON on stderr with stable broad error codes. Shared result/error JSON Schemas and acceptance story are in `specs/schemas/` and `specs/story-cli-contracts.md`, with CLI regression coverage.
- The completed-form `read` result has a dedicated JSON Schema in `specs/schemas/read-result.schema.json`; version 2 records the separation of semantic values and classified exclusions. The packaged copy is tested against bilingual CLI reads plus blank, text, Boolean, date, repeated-choice, and static-PDF values with geometry evidence. This makes the read envelope independently consumable by agents; it does not change whole-form XFA capability.
- The unfiltered T2 read contract now has an inventory reconciliation test: its field IDs must equal every ingested XFA field (normalized and unresolved), unresolved controls retain a stable schema-valid row with nullable value type and empty geometry evidence, and their presence makes the result partial. This exposed and fixed two contract gaps: structural controls lacked `evidence`, and the schema disallowed a null type for controls with no data value. See `specs/story-cli-contracts.md` and `tests/test_read_contract.py`.
- Current T2 whole-return writable-slice coverage fills and reads back all 221 bilingual candidate fields in one operation, with every value compared exactly. This includes 63 checkboxes whose XFA has three items (`1`, default `0`, and `2`) while the native PDF exposes only `/1` and `/Off`; the runtime maps the matching on export and declared default, but leaves `2` unmapped. T2 return lines 040 and 085 are now normalized as bilingual enums by grouping their explicitly labelled XFA option children and validating the native `/Btn` `/Opt` order and widget appearance states. Read/fill uses each native radio widget's selected/off appearance and reads back the selected enum; all eight options roundtrip in both languages. Tests exercise all 63 controls at true and false in both languages and reject the extra state, plus all choices for the new enum groups and their written native widget states. All 16 independent PDF.js cases for these radio choices pass in both languages using temporary Ubuntu shared libraries under `/tmp`; normal system packages were not changed. This improves the writable slice while whole-form readiness remains unsupported. See `specs/story-t2-bilingual-edition.md`, `specs/story-t2-native-radio-groups.md`, and `tests/test_t2_bilingual.py`.
- Unfiltered English/French T1 return reads now reconcile their field IDs and row counts against the complete ingested XFA inventory and validate the full read envelope against the JSON Schema. Unresolved values remain present and force partial status. The T1 catalog has 261 semantic candidates per language: 245 writable fields and 16 read-only fields, including the line 114 percentage. All writable fields fill and read back exactly in both languages, including the three MMDD date fields for marital-status changes and residency entry/departure; the Elections Canada and Ontario organ-donation yes/no enums; certification date and telephone; spouse self-employment and Indian Act exempt-income Booleans; six repeated occurrences for lines 11700, 21300, and 23600; and the federal tax table's 20 writable cells across lines 70–76. The table's 15 fixed/read-only cells are retained as calculated fields. PDF.js confirms 232 mapped scalar/choice controls, including the six repeated amounts and 20 tax-table cells, render in both languages; focused checks verify certification and partial-date fields, both Boolean inputs in both states, and all three yes/no answers for each language, while separate checks verify selected marital-status and correspondence-language radios. This verifies the complete current writable semantic slice and read inventory for the selected T1 edition, while unresolved fields remain. See `specs/story-cli-contracts.md`, `specs/story-t1-main-return.md`, `tests/test_read_contract.py`, `tests/test_t1_identity_fields.py`, and `tests/test_pdfjs_render.py`.
- The fetcher falls back from Python requests transport errors to HTTPS-only HTTP/1.1 curl, applies size/time limits, stores content by SHA-256, and validates the manifest hash. Unit tests cover fallback, cache reuse, mismatches, invalid PDFs and failure cleanup. A clean online CLI ingest of the current French T2 artifact succeeded after the Python request timed out; see `specs/story-t2-catalog-ingest.md`.
- T2 English/French manifests pin their matching official T4012 2025 online guides, chapter pages, SHA-256, and hash-addressed HTML snapshots. Offline `--html` ingestion verifies the manifest snapshot hash. Live fetching stores each response by its actual SHA-256 and records that digest and path in SQLite; CRA's Akamai telemetry changes per request, so the manifest snapshot hash is not used to reject live source refreshes. `ingest-guide` extracts the heading-scoped lines 060/061 section, stores source prose in SQLite, and links both printed identifiers to candidate semantic fields without encoding logic. Unit/CLI tests cover bilingual extraction, query results, snapshot mismatch, dynamic live-response versioning and idempotent refresh. This is one sourced section, not full-guide coverage. See `specs/story-t2-bilingual-edition.md`.
- Schedule 100 now pins bilingual RC4088 Rev. 23 snapshots and extracts two localized sections into SQLite: the GIFI validity checks and reporting-in-dollars instructions. The rules are stored as written-only evidence with source URL/hash; the validity section links fixed totals 2599, 3499, 3620, and conditionally 3849, while the no-cents instruction links all 111 fixed and repeated amount fields. Tests exercise CLI ingestion, bilingual section text, rule targets, idempotency, and migration of existing rule-localization tables. Amount fields remain decimal-typed; reporting precision is preserved as written rule text and is not yet enforced. See `specs/story-gifi-guide-rules.md`.
- Schedule 100 now pins bilingual RC4088 Rev. 23 snapshots and extracts the validity-check heading into SQLite as a written-only rule. The localized source text is linked to the exact amount fields for GIFI 2599, 3499, 3620, and conditionally 3849; the relationship labels preserve which totals are required for corporations and the retained-earnings condition. Tests verify bilingual source text, provenance, rule targets, snapshot hash checks and idempotency. This remains source text, not executable accounting logic. See `specs/story-gifi-guide-rules.md`.
- Opt-in PDF.js 5.4.624 + Playwright checks verify selected T2/T1 text, choice, date and decimal fields, plus the new T2 line 150 and T2SCH141 line 300 three-item checkboxes in checked/unchecked states in both languages. Their XFA default `0` and matching `/Off` export are mapped to false; the extra raw state `2` stays unmapped. The eight new renderer cases pass using temporary user-space Ubuntu libraries. These field-level checks do not make any full form read/fill ready. See `specs/story-rendered-appearance.md` and `specs/story-xfa-checkbox-states.md`.
- Earlier default checkpoint after fetch fallback changes: 45 passed, 6 opt-in renderer tests skipped in 174.89s. The six PDF.js/Playwright appearance checks all pass when enabled. `uv lock --check`, Node syntax check, Python compileall, source checksum verification, evidence JSON parsing, and `git diff --check` pass.
- T2 PDF text now yields source-linked schedule dependency candidates with relationship wording and unresolved/canonical target states. The English current return exposes 35 references across 28 schedule IDs; GIFI Schedules 100/125/141 are captured from page 2. T2SCH100 resolves when ingested, while absent targets remain unresolved and all logic stays written-only. See `specs/t2-dependency-inspection.md`.
- `cra-forms package` now emits a schema-backed T1/T2 return inventory with the selected language/edition, caller-provided context, source evidence, target artifact hashes/capabilities, raw field candidates and unresolved applicability. T1 line 10100 → T4 box 14 and T2 schedule candidates are tested in both English and French; French T2 extraction now recognizes `annexe(s)`, `et` number lists and conditional `joignez` wording. The T4 box 14 dependency explicitly shows two raw fields sharing `form1.Slip1Box14` and `unsupported_xfa`; catalog presence is not treated as usability. See `specs/story-return-package-inventory.md` and `specs/t1-t2-fixture-inspection.md`.
- A bilingual synthetic read/fill/readback matrix now exercises T1 decimal and province enum values plus T2 text and date values. Every supported case is filled from the pinned blank PDF, read back by the runtime adapter, and written into a temporary machine-readable test report. T1 French line 10130 stays outside the writable matrix because its binding is not verified. See `specs/story-t1-t2-roundtrip-matrix.md`.
- `cra-forms fill-package` accepts a versioned JSON request, fills a selected T1/T2 return with the existing verified write path, and emits a package report with output hash, readback values and unresolved dependencies. Seven package-fill cases now cover T1 decimal and province enums plus T2 text and dates across both languages; the report remains explicitly partial. Request/result schemas, a runnable T2 request example and CLI usage are documented in `specs/story-package-fill.md`.
- Package execution now also accepts catalogued supporting-input PDFs, reads caller-selected fields, validates explicitly requested transfers against sourced field cross-references, and copies values into the primary return before catalog-backed fill/readback. Bilingual T4 box 14 → T1 line 10100 package transfers pass; reports preserve source hashes, source readback, transfer rows, and generated-return evidence. No repeated-slip aggregation or tax logic is inferred. Request/result schemas cover this path; see `specs/story-package-fill.md`.
- Current bilingual T4A fixtures are hash-pinned and catalogued. T4/T4A generic repeating “other information” rows normalize into paired code identifiers and decimal amounts; code values preserve leading zeroes. Bilingual T4A package input now reads back all 39 non-enum source fields whose bindings and types are mappable, including the six identity fields and all 12 repeating code/amount rows; box 015 remains excluded because its saved choice values lack labels. Slot-1 code `034` + amount → T1 line 20600 and T4 slot-1 code `42` + amount → T1 line 10120 package transfers pass against sourced field cross-references. A mismatched T4A box code is rejected before output creation. PDF.js verifies both key and amount appear in Slip1 in English and French for both slip families. T4 Box 52 on the exact Slip 1 path fills and reads back in both languages; the French label/field-name mismatch is limited to protected Slip 2 copies, which remain unbound. The bilingual T4A box 034 path supplies the verified French line 20600 transfer. These are field-level paths; the whole T4/T4A forms remain unsupported and are not marked fill-ready.
- Explicit conditional attachment wording is normalized into sourced rule/localization/target rows with condition text; English and French prefixes are recognized. All rule execution remains out of scope.
- Accessible field labels now produce written-only calculation, yes/no condition, and negative-to-zero rule candidates linked to the raw template path and to a semantic field ID only when unique. T1 formula/zero-floor wording is preserved in both official languages; T2 formula text is covered. See `specs/story-written-field-rules.md`.
- Reviewed semantic IDs, sourced filling instructions/rules, coverage beyond the selected Ontario T1 edition, and multi-source live-network reliability remain incomplete.
- `fill-package` accepts an optional hash-verified bounded package crawl as request data. Bilingual integration tests generate the Ontario T1 return and Schedule 3 together, verify line 10100 and seventeen no-line-number identity/household values on the return by package readback, and verify a Schedule 3 transaction field. This adds schedule generation, not schedule applicability or tax calculations. See `specs/story-package-fill.md`, `tests/test_package_fill.py`, and `tests/test_t1_identity_fields.py`.
- T2 Schedule 4 has bilingual pinned 2025 PDFs and 339 English/341 French semantic candidates. Alongside the existing line and amount-code fields, ten repeated line 602/632 dates and 88 Part 6 historical-loss cells are normalized. Part 7 adds 105 bilingual cells, including 30 account-number text segments and 75 amounts; all 115 Part 7 values package-fill and read back in both languages. Forty Part 1–5 decimal fields per language use localized Instance/Cas labels and exact PDF paths; English also has line 1H from the generic printed-identifier mapper, so the package test now covers 41 English and 40 French Part 1–5 amount controls, including repeated line 485. PDF.js confirms visible line 1H and repeated Part 1–5 amounts, first/middle/last Part 6 row values, and representative account-number and amount fields across the three Part 7 tables. Line 130 roundtrips as a decimal through package generation and retains its sourced destination on T2 line 331. Line 190 is a verified single-checkbox Boolean: package readback and four opt-in PDF.js checks cover both states in both languages. Part 6 row 21 totals and fixed RZ program identifiers are excluded as taxpayer inputs. Schedule 4 still has 31 English and 29 French unclassified interactive PDF fields, including remaining total/program-code controls; the full schedule remains unsupported XFA, and the line 331 transfer is not executed. See `specs/t2-schedule4-ingestion.md`, `tests/test_t2_schedule4.py`, and `tests/test_pdfjs_render.py`.
- T2 Schedule 5 uses bilingual, hash-pinned 2025 PDFs selected from the sourced T2 dependency inventory. The catalog retains 322 semantic candidates per language: the earlier 270 line/amount, text, checkbox, table, and corporation-header inputs plus 52 occurrence-specific provincial amount-code cells. All 322 package values roundtrip bilingually and pass independent PDF.js rendered-value/state checks. Formula descriptions are retained as localized written-only rules and are not executed; whole-form XFA support remains unsupported. The French XFA dataset path exposed an ASCII-only validator; Unicode local-name support is fixed and covered by the French integration path. See `specs/t2-schedule5-ingestion.md`, `tests/test_t2_schedule5.py`, and `tests/test_pdfjs_render.py`.
- T2 Schedule 7 now retains 235 bilingual candidates: the earlier 135 line/table fields, 18 occurrence-specific cells across nine repeated amount codes, three corporation headers, 71 Part 4 partnership-table amounts, and eight Part 5–7 amount fields. The repeated XFA amount cells explicitly have no dataset bind, so exact native widgets are mapped as AcroForm-only; the nested tax-year-end alias is matched by its full path. All 235 values roundtrip in a T2 package and pass the PDF.js appearance batch in both languages. The full replay reports 35 unresolved XFA paths, with 18 remaining unclassified widgets in English and one in French. Whole-form XFA support remains unavailable, and formula labels remain written-only. See `specs/t2-schedule7-ingestion.md`, `tests/test_t2_schedule7.py`, and `tests/test_pdfjs_render.py`.
- T2 Schedule 21 has been added from the bilingual dependency inventory with pinned 2026 PDFs. A form-specific normalizer distinguishes printed amount codes and column totals from T2 return line references, corrects stale derived rows on replay, maps three identity/date headers with language-specific exact XFA/PDF paths, maps 20 row-specific country text cells with exact AcroForm-only bindings, maps the page-five foreign-source country and claiming province/territory, normalizes 70 repeated line/column decimal cells across Parts 1–4, maps six province-specific Part 5 cells, normalizes 25 subtotal/line/ratio fields in Parts 6–9 with explicit duplicate occurrences, and types the provincial/territorial tax rate as a percentage. The catalog retains 247 candidates per language: 45 amount-code/total/line fields, 75 explicitly row-numbered decimal fields, three headers, 20 country cells, two page-five text fields, 70 additional line/column cells, six province-specific cells, 25 later-part calculation fields, and one percentage. The bilingual package test fills and reads back every one of the 247 candidates with the T2 return and checks their widget rectangles; “total or a lesser amount” and arithmetic instructions remain written-only. See `specs/t2-schedule21-ingestion.md`, `tests/test_t2_schedule21.py`, and `tests/test_package_fill.py`.
- T2 Schedule 31 has been added from the bilingual dependency inventory with pinned 2026 PDFs. The catalog retains 168 candidates per language, including 24 repeated row text/date fields in addition to the 144 amount-code/line candidates; full-form support remains false. Line 140 roundtrips and generates with the T2 return in both languages, preserving the “from Schedule 74” instruction without computing the credit. The package test now also exercises all seven yes/no groups: blank, true, and false semantics are checked against the localized XFA `1`/`2` states and native PDF `/0`/`/1` radio states in both languages. See `specs/t2-schedule31-ingestion.md`, `tests/test_t2_schedule31.py`, and `tests/test_pdfjs_render.py`.
- T2 Schedule 78 has been added from the bilingual dependency inventory with pinned PDFs. CRA supplies no purpose text on either landing page, so the catalog preserves an explicitly unresolved purpose instead of fabricating one. The catalog retains 201 candidates per language, including 20 annual carbon-use cells, five corporation/date header fields, and 155 explicit repeated-row fields. Seventy mapped or retyped inputs pass bilingual fill/readback, package generation, and independent PDF.js visible-value checks. Forty-five repeated cells with no XFA dataset bind rely on exact localized row labels and one-to-one PDF paths; French header fields also retain explicit AcroForm-only status where appropriate. Pinned-tree replay accounts for all 203 widgets per language with zero unclassified widgets and 28/29 remaining XFA metadata/layout/informational paths. Amount A remains distinct from its destination reference to Schedule 31 line 200. Whole-form XFA support remains false. See `specs/t2-schedule78-ingestion.md`, `tests/test_t2_schedule78.py`, and `tests/test_pdfjs_render.py::test_t2_schedule78_incremental_inputs_render_bilingually`.
- T2 Schedule 56 has scoped bilingual read/fill for all 15 semantic fields. Each one-page artifact has line 200, both instances of lines 205 and 210, amount codes A–G, corporation name, business number, and tax year-end. The header fields use exact AcroForm paths where XFA binding evidence is inconsistent; repeated lines retain exact template paths and occurrence IDs. Scope manifests pin the six tax-excluded widgets (Clear Data and five note controls) and two page metadata paths; no fields or widgets are unclassified. The bilingual T2 package regression fills and reads all 15 fields, and the public CLI regression checks full blank and populated reads, geometry, date normalization, and the read schema. Scope-drift tests reject changed counts or excluded paths. The opt-in PDF.js test checks all 15 values, while localized calculation and zero-floor instructions remain written-only. See `specs/t2-schedule56-ingestion.md` and `tests/test_t2_schedule56.py`.
- T2 Schedule 58 has pinned bilingual 2024 fillable PDFs and now normalizes 128 candidates in each language: 11 original non-table fields, three corporation headers, four Part 3 day-count operands, and all 110 employee-table cells. All 58 writable candidates pass the T2 package roundtrip; the 70 calculated table cells remain explicitly read-only. The day counts are integer inputs with exact AcroForm-only bindings, and the business number/date headers retain identifier/date types. Ambiguous table dataset names remain unclaimed. PDF.js verifies all 57 writable non-Boolean values and both eligibility radio states in both languages. Seven English Endnote fields are accounted as informational non-tax controls; all widgets are accounted for in both languages. Whole-form capability remains `unsupported_xfa`. See `specs/t2-schedule58-ingestion.md`, `tests/test_t2_schedule58.py`, and `cra_forms/catalog.py`.
- T2 Schedule 125 now has a bilingual package slice from pinned 2023 PDFs. Line 0001–0003 and the corporation name, business number, and fiscal period end roundtrip with the T2 return; prepopulated sequence value `01` is reported as present. Its eight main GIFI table groups plus the embedded Schedule 140 area normalize 163 rows into 152 dynamic code/amount pairs and 11 fixed-code amount instances, including occurrence-scoped duplicate 9970 and 9999 fields. A bilingual T2 package test now fills all 314 writable fields and reads them back exactly while leaving seven read-only identifiers untouched. The pinned bilingual RC4088 Appendix A provides 769 localized code definitions, and the written-only reporting-in-dollars rule targets all 163 amount fields. Coverage reconciles 321/337 widgets; 12 footnote warning buttons and four clear-data actions are classified. The balance-sheet validity rule remains scoped to Schedule 100; XFA dataset binding and whole-form support remain false. See `specs/t2-schedule125-ingestion.md`, `tests/test_t2_schedule125.py`, `tests/test_gifi_schedule125.py`, and `tests/test_package_fill.py`.
- T2 Schedule 141 now has a bilingual package-generation slice alongside the T2 return. The package request and JSON Schema accept Boolean values for schedule controls; the integration test generates a checked line 301 checkbox and a false line 095 radio answer, verifies both by catalog readback, and checks the catalogued dependency and SQLite foreign keys. This complements the existing bilingual two-state control roundtrips and PDF.js checks. The schedule remains `unsupported_xfa` as a whole, and three-state controls stay unmapped. See `specs/t2-discovered-schedule-ingestion.md`, `specs/story-xfa-checkbox-states.md`, and `tests/test_t2_schedule141.py`.
- T2 Schedule 3 now also generates with the T2 return in both languages. Its line 100 yes/no radio value is caller-supplied as a Boolean and verified by package readback; existing tests preserve blank, true and false behavior and source-backed dependency evidence. Other fields remain candidates and whole-form XFA support remains unavailable. See `specs/t2-schedule3-ingestion.md` and `tests/test_t2_schedule3.py`.
- T2 Schedule 18 has bilingual 2019 PDFs pinned from CRA landing pages. Each four-page XFA artifact has 258 English / 257 French PDF field records and 173 widgets. The catalog maps 154 values per language: 151 decimals plus business number, corporation name, and fiscal-period end. The bilingual T2-plus-Schedule-18 package test checks blank state and geometry for all 154 candidates, fills caller-provided values, and verifies exact readback; line 101 remains blank/zero distinguished. PDF.js 5.4.624 independently verifies rendered appearance for all 154 mapped values in both languages. The French date PDF path retains its nested wrapper. Calculations, applicability, and whole-form XFA support remain unimplemented. See `specs/t2-schedule18-ingestion.md`, `tests/test_t2_schedule18.py`, and `tests/test_pdfjs_render.py::test_t2_schedule18_all_candidates_render_bilingually`.
- T2 Schedule 24 now has scoped bilingual read/fill for all 56 fields, including 27 text fields, 12 dates, and 17 Boolean options. Exact XFA-path matching handles repeated table leaves; occurrence IDs are assigned only when localized labels enumerate rows. Three corporation headers use localized labels and exact field paths. The manifests pin one Clear Data action and two page-number metadata paths, leaving no unclassified tax fields or widgets. Package tests roundtrip all fields with T2; public CLI tests also verify full blank/populated reads, all writes, Boolean defaults, date values, geometry evidence, and the read schema. Manifest-drift tests reject changed counts or exclusions. PDF.js coverage checks values and states for all fields. Ingestion preserves whether accessible labels came from XFA speak text or exact-path AcroForm tooltips. Applicability and calculations remain unevaluated. See `specs/t2-schedule24-ingestion.md`, `tests/test_t2_schedule24.py`, and `tests/test_xfa_template.py`.
- The primary return `values` request now accepts JSON booleans as well as strings, matching the existing supported Boolean field adapter and the schedule-output contract. A bilingual T2 package test fills return line 010 as `true` while also generating Schedule 141 controls, and verifies both documents by readback; the request schema asserts the type contract for primary and schedule values. See `specs/story-package-fill.md`, `specs/schemas/package-fill-request.schema.json`, and `tests/test_t2_schedule141.py`.
- `fill-package` now validates every request against the Draft 2020-12 request schema before package discovery or PDF writes. The schema is shipped as package data, the published and packaged copies are checked for equality, and wrong typed values fail before an output path is created. See `cra_forms/package_runtime.py`, `cra_forms/schemas/`, and `tests/test_package_fill.py`.
- Package output installation now keeps same-directory backups of existing destination files. If a later return/schedule installation fails, already-installed outputs are rolled back and newly created files are removed; a failure-injection test verifies the T1 return-plus-schedule case. A rollback failure retains a backup and reports its path. See `specs/story-package-fill.md` and `tests/test_package_fill.py`.
- The W6 offline CLI handoff now has a documented bilingual reproduction command. Its end-to-end subprocess test runs ingest → describe → blank read → fill → populated read against the pinned local T2 PDFs, checking localized metadata, typed value, widget bbox evidence, and versioned outputs. See `README.md`, `specs/story-cli-contracts.md`, and `tests/test_cli_runtime.py`.
- A `diff-editions` CLI command now reports source hashes and additions/removals/changes to semantic fields, localized instructions, bindings, widget/page geometry, and sourced rules for one language. Semantic comparisons ignore edition-scoped field IDs so equivalent rule targets do not show false changes. Every result requires review and leaves promotion unevaluated; a schema and a synthetic changed-source integration test cover rule, description, and widget-geometry impact. Stale reviewer-override migration remains open. See `specs/story-edition-diff.md`, `specs/schemas/edition-diff-result.schema.json`, and `tests/test_edition_diff.py`.
- Versioned mapping override requests now support reviewed printed-identifier corrections for one exact XFA field path. Overrides require the PDF hash, reviewer, rationale, and a matching raw-field fingerprint; they stay separate from raw extraction, appear in `describe`, and replay only on the same artifact. The bilingual/edition pipeline rejects an old sidecar against a changed PDF before catalog promotion. Binding-path and value-type overrides remain unsupported. See `specs/story-mapping-overrides.md`, `specs/schemas/mapping-override-request.schema.json`, and `tests/test_mapping_overrides.py`.
- T2 Schedule 2 now has scoped bilingual read/fill for all 114 semantic fields. Its normalized contract includes the 34-cell carryforward table, date/year-end and identity fields, and exact-path AcroForm candidates where XFA bindings are absent. All values roundtrip in a T2 package, and public CLI tests verify full reads, all writes, bounding-box evidence, excluded controls, and the read JSON Schema. The manifests pin four Clear Data controls, five explanatory notes, page-number metadata, and an English internal hyphenation property. No tax-data widgets remain unclassified. Manifest-drift tests reject altered field counts and excluded paths. Calculation instructions remain written-only; line 210's Schedule 1 line 112 destination is not executed. Opt-in PDF.js coverage verifies all 114 values. See `specs/t2-schedule2-ingestion.md` and `tests/test_t2_schedule2.py`.
- T2 Schedule 1's bilingual field-level roundtrip covers all 134 decimal candidates and 11 text candidates per language: repeated line totals, both four-row other-additions/deductions tables, business number, corporation name, and compact text fiscal-period end. All 145 mapped tax-data fields have exact fill/readback and geometry evidence, and the batch PDF.js check verifies blank baselines and exact visible values for every field in both languages. Four clear-data actions and page metadata are accounted separately. Both artifacts remain `unsupported_xfa` pending the broader XFA capability gate. See `specs/t2-schedule1-ingestion.md`, `tests/test_t2_discovered_schedules.py`, and `tests/test_pdfjs_render.py`.
- `fill-package` now generates the bilingual T2 return with T2 Schedule 1 as a sourced schedule output, and roundtrips all 145 Schedule 1 tax-data values while preserving the return's selected field and catalogued dependency evidence. Package applicability remains unevaluated and tax validation unimplemented. See `specs/story-package-fill.md` and `tests/test_package_fill.py`.
- A later generic XFA matcher began proposing exact dataset paths for Schedule 1 table cells, which caused the Schedule 1-specific AcroForm mapper to skip those rows and reduced its catalog from 145 to 129 fields. The mapper now accepts only proposals identical to its exact template path while keeping the runtime binding AcroForm-only; the bilingual 145-field roundtrip and T2-plus-Schedule-1 package tests pass again. See `specs/t2-schedule1-ingestion.md`, `cra_forms/ingest.py`, and `tests/test_t2_discovered_schedules.py`.
- T1 Schedule 5 was derived from the bounded Ontario package crawl and acquired with bilingual checksum-pinned 2025 PDFs. It now has 33 semantic candidates: the amount/choice contract, eight exact-path dependant detail fields, line 51120, status-change checkboxes, two month/day text fields, and an infirmity yes/no group. Twenty-three taxpayer-entered amount, identity, date, and choice values roundtrip through the T1 package; seven dependent/caregiver fixed-base or calculated rows and the two existing spouse calculation rows are read-only. Both Boolean states roundtrip, and the blank yes/no group stays distinct from false checkboxes. Month/day text inputs retain their `text{9999}` picture and reject non-four-digit values. All tax-data widgets are classified; 11 remaining widgets are clear-data, warning, or informational buttons. Bilingual arithmetic/zero-floor rules remain written-only. French “moins de 18 ans” and “18 ans ou plus” wording no longer creates false arithmetic rules. Whole-form XFA support stays false. See `specs/t1-schedule5-ingestion.md` and `tests/test_t1_schedule5.py`.
- T1 Schedule 9 is generated from bilingual crawl evidence and acquired through CLI-generated manifests. Its two-page PDFs now produce 40 aligned semantic candidates: 39 decimal amounts and one class-of-property text field. A path-specific normalizer resolves ten previously unclassified fields, including repeated chart lines with occurrence-aware bilingual IDs. The income-threshold field is read-only; the other 39 values fill and read back alongside T1 with applicability unevaluated. Twenty-three localized calculation/zero-floor instructions remain written-only. The two remaining widgets and five XFA fields are controls; whole-form capability stays `unsupported_xfa`. The expanded PDF.js batch covers all 39 writable values. See `specs/t1-schedule9-ingestion.md` and `tests/test_t1_schedule9.py`.
- T1 Schedule 8 has been acquired through bilingual crawl-derived manifests and pinned locally. Its 11-page PDFs each contain 212 widgets and produce 38 semantic candidates (36 decimal and two month-election text fields); 21 localized written-only rule targets per artifact are linked, including the separate calculation and conditional instructions from line 63. Selected T4-sourced amount and election-month candidates generate with the T1 return and pass package readback in both languages. Whole-form XFA support remains false. PDF.js batch rendering confirms all six selected package inputs appear in both languages; Chromium used temporary user-space Ubuntu libraries without system package changes. See `specs/t1-schedule8-ingestion.md` and `tests/test_t1_schedule8.py`.
- T2 Schedule 27 is acquired through the bilingual schedule inventory with pinned 2022 accessible PDFs. Its current normalizer has 148 semantic candidates per language: 105 amount-code occurrences, 36 line occurrences across nineteen identifiers, three corporation header fields, and four no-box-number fields. Exact XFA/PDF paths preserve repeated amount-code pairs and occurrence-aware lines 125, 130, 140, 150, 160, 170, 205, 206, 305, 306, and 636. The MP/MPA calculation controls use stable field keys and retain their line 200/210 destinations. Package tests fill and read all 148 candidates alongside T2, replay ingestion for idempotency, and verify bilingual binding geometry. The fresh tree catalog maps 148 semantic value widgets and accounts for all 193 widgets per language; 45 unmapped widgets and 55 unresolved XFA paths have classified statuses, with zero unclassified widget/PDF/XFA fields. Rule extraction deduplicates unresolved targets when `field_id` is NULL; all 69 English and 64 French written-rule targets now have semantic field IDs. PDF.js 5.4.624 appearance checks pass for all 148 values in both languages using temporary user-space Chromium libraries. Whole-form capability remains `unsupported_xfa`. See `specs/t2-schedule27-ingestion.md` and `tests/test_t2_schedule27.py`.
- T2 Schedule 23 has scoped bilingual read/fill for all 34 semantic fields: 33 writable values and the read-only filing-date instruction on line 025. The 30 association-table cells use row/column keys with localized sourced instructions; amount A, calendar year, and the amended-agreement radio state are also mapped. The public CLI regression checks a blank read, all writable values, populated readback, bounding-box evidence, the protected instruction, and the read JSON Schema in both languages. The manifests pin the Clear Data and footnote controls and exact localized XFA paths; the radio group’s two widgets are accounted for as one Boolean value. The opt-in PDF.js test covers all 33 writable values and both radio states, but was skipped in the current environment. Sourced eligibility and allocation calculations remain written-only. See `specs/t2-schedule23-ingestion.md`, `tests/test_t2_schedule23.py`, and `tests/test_pdfjs_render.py::test_t2_schedule23_all_writable_fields_and_radio_states_render_bilingually`.
- T2 Schedule 38 is acquired from the bilingual inventory with pinned 2023 PDFs. Its 236 English and 236 French semantic candidates include identity/date headers, fourteen bilingual Part 1/2/4/7 amount fields, four repeated Part 5 line occurrences, two read-only line 501 outputs, two fixed Part 5 constants, the integer tax-year day count, all 147 page-six table fields, French line 190, and the French Part 3 capital-source field key. The tables contain 64 Table 1 row cells, three totals, and 80 Table 2 cells; localized accessible labels account for French's shifted Table 2 cell names. Package and PDF.js tests cover all 232 writable values in both languages, including line 190. The English `Note1_txt` XFA leaf is a numeric line 190 tax field; the separate note button remains classified as a control. The catalog leaves 19 widgets and 27 XFA paths unresolved per language; 69/66 written-only rules all resolve to semantic fields. Whole-form XFA support remains false. See `specs/t2-schedule38-ingestion.md` and `tests/test_t2_schedule38.py`.
- T2 Schedule 43 is acquired from its bilingual 2019 CRA landing pages. Both languages now have 68 candidates (26 amount codes, 38 numbered lines), including the read-only line 116 date area and protected prepopulated amount fields 1A/1C. All 65 writable candidates roundtrip with T2 in package tests; 69/72 widgets are normalized and the three remaining controls are clear-data actions. The catalog retains 26/24 localized written-only rules and whole-form support remains false. Written calculation instructions are not executable tax validation. See `specs/t2-schedule43-ingestion.md` and `tests/test_t2_schedule43.py`.
- T2 Schedule 20 is acquired from its bilingual 2017 CRA landing pages. Each language now has 105 semantic candidates: the original 51 decimal inputs plus all 54 Regulation 808 table cells across columns A–F and nine period rows. The package test fills and reads all 105 alongside T2, preserves the date/decimal types, and verifies idempotent replay. The bilingual renderer checks all 54 repeated table values independently. Coverage normalizes 105 widgets, with 82 unmapped widgets, 75 unclassified tax-data controls, and 76 unresolved XFA fields. The current catalog contains 37 English and 33 French localized written-only rule targets. Whole-form read/fill and executable tax validation remain unavailable. See `specs/t2-schedule20-ingestion.md`, `tests/test_t2_schedule20.py`, and `tests/test_pdfjs_render.py`.
- T2 Schedule 55 now has scoped bilingual read/fill for all 15 fields: amount codes A–D, eight numbered lines, corporation name, business number, and tax year-end. The exact native PDF path alias for the date field's extra field-tree group is retained. Package tests roundtrip all 15 fields with T2 in both languages, and the public CLI tests verify the full blank/read/fill/readback contract and JSON Schema. Six localized written-only rules remain preserved. The manifests pin the Clear Data control and two note controls; no tax fields or widgets remain unclassified. Manifest-drift tests reject changed field counts or excluded paths. The opt-in PDF.js test covers all values. Written tax logic remains unexecuted. See `specs/t2-schedule55-ingestion.md` and `tests/test_t2_schedule55.py`.
- T2 Schedule 63's bilingual 2025 PDFs are explicitly archived by CRA and are retained as a historical edition. Each language now exposes 105 candidates: 102 decimal values, business number, corporation name, and tax-year end. The new headers, both Amount 1C cases, and Amounts 2A–9A roundtrip with T2 and pass independent PDF.js appearance checks; 68 localized calculation-rule targets remain written-only. The 103 unmapped widgets and 113 unresolved XFA paths per language keep whole-form support false. See `specs/t2-schedule63-ingestion.md` and `tests/test_t2_schedule63.py`.
- T2 Schedule 67 is acquired from the bilingual 2022 CRA landing pages. Each language now has 44 candidates: the original ten fields, all 30 cells in the related-group allocation table, corporation name and business number, fiscal-period-end text, and the total allocation amount. Localized table headings map lines 100/105/110 to each row; exact PDF widget paths remain explicitly AcroForm-only where XFA names are ambiguous. All candidates roundtrip with T2, including when both languages share one SQLite catalog. CRA does not provide a purpose statement, so it remains unresolved. Five bilingual written-only rules are retained; 17 widgets and 20 XFA fields remain unresolved. See `specs/t2-schedule67-ingestion.md` and `tests/test_t2_schedule67.py`.
- T2 Schedule 68 is acquired from the bilingual 2022 CRA landing pages; purpose remains unresolved. The contract has 45 writable fields in each language, including all 30 cells in its related-group table, identity fields, both amount 2A occurrences, tax year-end, and the two line 300 day-count inputs. Table paths use exact PDF widget bindings with AcroForm-only status where XFA datasets are ambiguous; both date fields resolve through exact nested PDF aliases. French day-count inputs retain AcroForm-only status where their XFA template has `bind match="none"`. A fresh-ingest regression exposed the amount-code/day-count normalizer nested under the Schedule 8 routine; it now runs as a Schedule 68 stage. All candidates package-roundtrip and pass independent PDF.js appearance checks in both languages; 47/51 widgets are normalized, with four non-tax controls remaining. Whole-form capability remains unsupported. See `specs/t2-schedule68-ingestion.md`, `tests/test_t2_schedule68.py`, and `tests/test_pdfjs_render.py::test_t2_schedule68_all_normalized_candidates_render_bilingually`.
- T2 Schedule 91 is acquired from the bilingual 2021 CRA landing pages with localized purpose text. It has 77 candidates and 77 writable bindings per language, including three header field keys and ten business-activity checkbox keys, repeated corporation-name rows, and mixed identifier, text, decimal, date, Boolean, and enum types. Package tests roundtrip all 77 fields; 15 line dates use unique structural-path candidates, the fiscal-period end header is separately bound, and line 111 is a 14-choice AcroForm-only enum verified across every choice. Only three non-tax widgets remain unmapped. See `specs/t2-schedule91-ingestion.md` and `tests/test_t2_schedule91.py`.
- T2 Schedule 97 is acquired from the bilingual 2021 CRA landing pages with localized purpose text. Six fields now roundtrip with T2 in both languages: line 200 country text, line 210 Boolean, line 300 exclusive enum with all 11 localized options, corporation name, business number, and tax year-end. The date uses its exact PDF path through the `Tax_y-e` field-tree group, and bilingual ingestion in one catalog preserves the mappings. Exact field paths, option labels, and checkbox geometry/order are verified; the two remaining widgets are clear-data controls, and six XFA fields remain unnormalized. Whole-form coverage remains review-required. See `specs/t2-schedule97-ingestion.md` and `tests/test_t2_schedule97.py`.
- T1 Schedule 2 was derived from the bilingual crawl and ingested from its official PDFs. Sixteen line candidates per language include spouse-transfer inputs, two line 11 occurrences, and calculated totals. Lines 6, 36100, and 13 are read-only with written-only bilingual rules; line 13's destination on T1 line 32600 remains an unexecuted relation. Package tests fill and read back all 12 English and 13 French writable candidates. English line 7 remains partial because two visible AcroForm fields share one unbound XFA path; French line 7 is mapped. Read-only calculated fields count as accounted coverage but remain non-writable; whole-form XFA support is still false. See `specs/t1-schedule2-ingestion.md` and `tests/test_t1_schedule2.py`.
- T4RSP was added as a bilingual T1 supporting input through the official CRA landing pages and current 2026 fillable PDFs. All 18 boxes per language now have bilingual description/geometry checks and exact source readback into the T1 package report. Boxes 12 and 36 are typed as digit identifiers and box 61 as a mixed digit/letter identifier from their explicit labels and masks; runtime rejects malformed values and preserves leading zeroes. PDF.js confirms these identifiers render in both languages. The bilingual line 12900 guide is ingested as a source-pinned, written-only rule linked to T1 line 12900 and T4RSP, retaining the boxes 16/18/28/34 instruction and the conditional boxes 20/22/26 instruction. Rule execution is absent, so the package still requires an explicit line total and does not copy or aggregate any one box. See `specs/t1-t4rsp-input.md`, `specs/evidence/t4rsp-line12900-guide-en.json`, `specs/evidence/t4rsp-line12900-guide-fr.json`, and `tests/test_t4rsp_package_input.py`.
- The T1 main return normalizes eighteen page-one identity/household values without printed line numbers, including correspondence language. That control's unbound XFA children are represented by a verified two-widget AcroForm radio enum with canonical `en`/`fr` values. Bilingual direct and package tests cover blank/read/fill/readback and rendered appearance. See `specs/story-t1-main-return.md`, `tests/test_t1_identity_fields.py`, `tests/test_t1_correspondence_language.py`, `tests/test_pdfjs_render.py`, and `tests/test_package_fill.py`.
- The current Ontario T1 return's 210-field candidate set now fills and reads back in both languages: 209 are writable (186 decimals, 14 text fields, seven enums, and two identifiers) and line 114 is a read-only percentage. The scalar writable slice and selected radio groups render in PDF.js in both languages. Line 26600's separate bilingual yes/no checkboxes are grouped into an enum, read and filled as independent native buttons, and verified through all eight checked/cleared cases. Whole-form readiness remains unsupported while unresolved PDF/XFA fields remain. See `specs/story-t1-main-return.md`, `specs/story-t1-independent-checkbox-enum.md`, and `tests/test_t1_identity_fields.py`.
## 8. Delivery waypoints and dependencies

Follow Story → failing behavioral tests → implementation → evidence. Each waypoint ends with a reviewable artifact and recorded limitations. This plan does not authorize implementing the whole corpus in this turn.

### W1 — Source inventory and representative reconnaissance

Dependencies: none.

- Pin official T1/T2 indexes, package pages, guides and French counterparts.
- Create a manifest for the initial contexts and a dependency inventory with candidate source/output forms.
- Download a small bilingual fixture set: T1 return, T2 return, a supporting slip, a GIFI schedule and a repeating/table schedule where available.
- Inspect actual PDF capabilities, field naming, language alignment, version evidence and geometry.
- Write the inventory under `specs/` and report what is demonstrably supported versus unknown.

Done: each fixture has source URL, acquisition time, checksum, edition evidence, language and capability inventory. Tool selection has observed results and no invented field mappings. Static/XFA cases, if encountered, have a defined next experiment or unsupported outcome.

### W2 — Contracts, schema, and ingestion skeleton

Dependencies: W1.

- Write versioned JSON contracts and SQLite migrations.
- Test semantic/widget separation, repeated identifiers, exact values, evidence links and transactions.
- Implement fetch/inspect/extract/load for the smallest suitable native-field fixture.

Done: one real artifact ingests end to end, querying SQLite returns source-linked records, reruns create no duplicates, and injected failures preserve the prior catalog. Normalization can remain review-required without false fill-ready status.

### W3 — One bilingual form in both directions

Dependencies: W2 and reviewed fixture mappings.

- Build deterministic label/identifier/layout associations and versioned exception mappings.
- Normalize English/French fields, value types, descriptions and written instructions.
- Implement native-field reading and filling with synthetic values.

Done: every field/widget on the selected fixture is accounted for, unsupported fields identified, all supported synthetic values round-trip exactly, and renders visibly contain correct text/control states in both languages. Absent values and zero remain distinct.

### W4 — T1 and T2 minimal package slices

Dependencies: W3.

- Extend proven extraction to both main returns and one supporting document/schedule per family.
- Emit package manifests linking forms and context, and data-dependency inventories.
- Demonstrate user-supplied values filling selected outputs; do not auto-compute return totals or schedule applicability from unresolved rules.

Done: a synthetic T1 package and synthetic T2 package each have queryable bilingual contracts, extraction JSON, populated PDFs and completion reports. Every unresolved calculation/dependency is exposed. This proves package mechanics, not complete tax preparation.

### W5 — Broaden supported formats and T1/T2 coverage

Dependencies: W4; proceed adapter by adapter.

- Add static overlays, flattened/scanned read paths, or XFA support only after isolated evidence proves the adapter.
- Expand T1 jurisdictions/residency variants, schedules and years; expand T2 schedules, editions and supported input documents.
- Generate exception queues and coverage reports after each batch.

Done for any declared supported scope: every manifest entry has an outcome; every fill-ready artifact passes the read/write gates; all unresolved fields/rules are counted. A reviewed supported-scope manifest defines the denominator. Discovery alone never counts as semantic completeness.

### W6 — Refresh and agent handoff

Dependencies: W4; W5 coverage may continue incrementally.

- Add source-change detection and edition diffs with field/rule/layout impact.
- Document CLI examples, schema, adapters and review/replay procedure.
- Test changed-source ingestion, stale-override rejection, interrupted-run recovery and offline replay.

Done: another agent can reproduce a pinned fixture run, identify failures, query a field, fill a supported form and verify outputs using documented commands.

## 9. Validation and review gates

Use official blank PDFs and synthetic taxpayer/corporation data. Keep completed personal/corporate documents out of the public fixture repository and catalog. Real runtime inputs stay in user-selected local storage, with explicit retention behavior when implemented.

- Compare extracted structure against an independently inspected fixture inventory; do not derive expected results from the same extractor under test.
- Reconcile every page, raw field and widget with normalized records or explicit exception status.
- Test text, exact decimal money, identifiers with leading zeroes, dates, accents, multiline text, choices, duplicate/repeated fields and blank/zero distinctions.
- Test crop/rotation coordinate transforms and bbox bounds using meaningful geometric fixtures.
- Exercise wrong edition, wrong language, corrupt/encrypted PDF, unsupported XFA, ambiguous identity, unknown field, overflow, read-only field and failed fetch.
- Validate rendered filled PDFs with an independent renderer where available; report appearance verification as unavailable rather than passing when no check ran.
- Test SQLite FK/uniqueness constraints, rollback, idempotency, deterministic exports and offline replay.
- Test source refresh creates retained editions and invalidates mapping readiness appropriately.
- For each declared supported fixture, require 100% expected field accounting and 100% supported-value roundtrip accuracy. Report OCR accuracy separately against independent gold labels; no universal OCR accuracy claim.
- Track discovered/fetched/normalized/read-ready/fill-ready counts, EN/FR alignment, missing descriptions/types/rules/geometry, review counts and unsupported reasons separately.

A catalog can be structurally valid while semantically incomplete. Read/fill capability is granted only for reviewed supported bindings; tax-validation status remains not implemented until later verified logic exists.

## 10. Agent use and handoff

Installed prompts remain in `.claude/agents/`; `.codex/agents/README.md` provides a readable index. They are instruction files, not automatically registered Codex agents. Read the relevant prompt before applying its workflow. No prompt can override the user's established scope or higher-priority instructions.

Suggested roles: requirements/spec writer for contracts; system-design for cardinalities/adapters; planning for waypoint sequencing; spec-reviewer for gaps; coder/tester for implementation increments; test-quality-review and code-reviewer for verification. Do not assign every role to every task or introduce parallelism without need and authorization.

Review this plan against the user's requested properties: identifiers, names, purposes, URLs, types, bilingual descriptions/rules, geometry, fill instructions, normalized SQLite and reproducible programmatic extraction. Each is covered above; actual source completeness and adapter feasibility remain W1 evidence tasks.

- The last full default suite before schedule-targeted supporting-input transfers passed: 200 passed, 147 opt-in PDF.js appearance cases skipped in 1,566 seconds. The full renderer matrix remains outstanding; Chromium checks for T1 Schedules 6 and 8 and T2 Schedule 27 passed with temporary user-space Ubuntu libraries. After the transfer change, the bilingual T4FHSA→Schedule 15 tests, T4RSP input tests, Schedule 15 tests, package-fill tests, and dependency tests passed; the request/result schema consistency check was rerun after syncing both packaged schema copies. `compileall`, `uv lock --check`, and `git diff --check` pass after the package-rollback, XFA path, printed-identifier normalization, and schedule-targeted transfer changes.
- After correcting the radio evidence geometry and stale Schedule 7/Schedule 97 expectations, the full default suite passes: `uv run --active pytest -q` reports 236 passed and 195 opt-in PDF.js renderer cases skipped, with no failures (2,944.40 seconds). The suite includes the bilingual Ontario LIFT package path, which fills the return, transfers the return amount into Schedule ON428-A, transfers the LIFT amount into ON428, and verifies readback across all three outputs. The 177-case opt-in PDF.js matrix also has passing evidence for every case: its full run had 172 passes and five failures from stale French XFA paths and an outdated T1 bulk-slice count; all eight affected/neighboring parameter cases passed after correction. Focused ON(S2), ON479, and CARE PDF.js checks add six passing language cases, bringing combined full-run and focused passing evidence to all 183 current renderer cases. The ON(S2), ON479, ON479-A, and LIFT package tests passed together (8 cases). The full default suite has not been repeated after these additions. See `specs/story-rendered-appearance.md` for the exact failure causes and scoped appearance claims.

## 11. Next action and decisions to revisit

T1 Ontario Schedule ON428-A (5006-A) now has pinned bilingual 2025 artifacts derived from the package crawl. It adds 35 semantic candidates per language while leaving ambiguous spouse line 21 unresolved and both PDFs `unsupported_xfa`. The localized line 1 reference to T1 line 10100 and line 20 instruction to ON428 line 62140 are retained as `supported_by` and `writes_to` field references. `fill-package` can read the primary return as a transfer source and use a completed schedule as another source. The bilingual package test generates the return, Schedule ON428-A, and ON428; it transfers line 10100 into LIFT line 1 and line 20 into ON428 line 62140, then verifies all three outputs by readback without calculating the credit. The optional PDF.js batch test confirms line 1 and line 20 are visible in both languages. See `specs/t1-ontario-lift-ingestion.md` and `tests/test_t1_ontario_lift.py`.

T1 Ontario Schedule ON(S2) (5006-S2) has pinned bilingual 2025 fillable PDFs and ten semantic candidates per language. Each one-page artifact has 30 PDF fields, 15 widgets and 17 XFA fields; 10 exact AcroForm-only amount candidates include geometry and localized descriptions. The line 11 instruction to write to ON428 line 58640 is preserved as bilingual `writes_to` evidence, and calculation/zero-floor text remains written-only. The bilingual package test reads a completed ON(S2), generates the T1 return and ON428, transfers the supplied line 11 amount, and verifies PDF readback without calculating the transfer. PDF.js confirms visible line 11 in both languages. After adding these PDFs, `ingest-tree` rebuilds a 94-artifact catalog with `integrity_check: ok` and zero foreign-key violations. See `specs/t1-ontario-schedule2-ingestion.md`, `tests/test_t1_ontario_schedule2.py`, and `tests/test_pdfjs_render.py`.

T1 Ontario Credits (5006-TC / ON479) now has pinned bilingual 2025 fillable PDFs, 26 semantic candidates per language, and explicit `writes_to` references from line 21 to T1 return line 47900. Calculation instructions remain written-only. The bilingual package test reads a completed ON479, transfers its caller-supplied line 21 amount to a generated return, and verifies exact readback; PDF.js confirms visible line 21 in both languages. See `specs/t1-ontario-credits-ingestion.md`, `tests/test_t1_ontario_credits.py`, and `tests/test_pdfjs_render.py`.

The current rebuilt fixture catalog contains 96 artifacts. `ingest-tree` reports `integrity_check: ok` and zero foreign-key violations after adding ON479.

Ontario Schedule ON479-A (5006-TCA) has pinned bilingual 2025 fillable PDFs and eight localized decimal line candidates per language. Line 8's instruction to enter its supplied credit on ON479 line 63050 is stored as a bilingual `writes_to` reference. The package test generates the T1 return and ON479 from a completed CARE schedule and verifies both outputs without calculating the credit. PDF.js confirms line 8 is visible in both languages. The rebuilt fixture catalog now contains 98 artifacts and passes integrity and foreign-key checks. See `specs/t1-ontario-care-ingestion.md`, `tests/test_t1_ontario_care.py`, and `tests/test_pdfjs_render.py`.

Ontario Schedule ON(S11) (5006-S11) now has scoped bilingual read/fill for all nine decimal tax fields per language. Each one-page artifact has 22 PDF fields, 10 widgets, and 12 XFA fields; the manifests pin the Clear Data action and two page-number metadata paths, with no unclassified tax fields or widgets. Source references to ON428 remain bilingual `supported_by` evidence; package tests transfer supplied supporting-form values into generated ON(S11) and read them back. Calculation instructions remain written-only. The public CLI roundtrip validates all nine blank and populated fields against the JSON Schema; manifest-drift tests reject a changed field count or excluded path. The PDF.js renderer verifies all nine mapped values visibly in both languages. See `specs/t1-ontario-schedule11-ingestion.md`, `tests/test_t1_ontario_schedule.py::test_5006_s11_complete_scoped_contract_through_cli`, `tests/test_t1_schedule11.py`, and `tests/test_pdfjs_render.py`.

Ontario Worksheet ON479 (5006-D1) now has pinned bilingual 2025 fillable PDFs and crawl-derived manifests. Each one-page artifact has 85 PDF fields, 40 widgets, and 38 normalized semantic fields: 25 writable values and 13 calculated read-only values. Exact-path normalization covers all 21 nested line-16 political-contribution chart cells and all 17 line-20 credit-calculation cells, including repeated occurrences; the localized accessible descriptions preserve the source thresholds and instructions. Capability manifests pin 38 normalized widgets and exclude only the Clear Data action, the line 20 note button, page metadata, and five French internal stylesheet fields; all tax widgets are classified. The public CLI tests fill all 25 writable fields, preserve 13 read-only values, validate the read schema, and reject scope drift in English and French. The existing bilingual `fill-package` test transfers caller-supplied line 20.13 to ON479 line 63300, without calculating the worksheet. A fresh replay of all 122 artifacts supports 53 bilingual editions with SQLite integrity `ok` and zero foreign-key violations. The optional PDF.js batch now targets all 25 writable values; execution here is blocked by missing Chromium `libatk-1.0.so.0`. See `specs/t1-ontario-worksheet-d1-ingestion.md`, `tests/test_t1_ontario_worksheet_d1.py`, and `tests/test_ingest_tree.py`.

Ontario Worksheet ON428 (5006-D) now has pinned bilingual 2025 fillable PDFs, each with three pages, 171 PDF fields, 80 widgets, and 84 XFA fields. Generic normalization found one candidate because printed parent lines repeat; six final outputs now have exact-path decimal candidates with localized descriptions and geometry. Their sourced destinations include short numeric lines; the bilingual package test reads a completed worksheet and transfers line 72 to ON428 line 72, then verifies return and ON428 output readbacks without performing worksheet arithmetic. Both artifacts remain unsupported for whole-form read/fill. The renderer matrix has 189 cases, including the bilingual S11 line 3, ON479 line 20, and ON428 line 72 checks, which now pass. The latest fixture catalog contains 104 artifacts across 52 forms, with passing integrity and foreign-key checks. See `specs/t1-ontario-worksheet-d-ingestion.md`, `tests/test_t1_ontario_worksheet_d.py`, and `tests/test_pdfjs_render.py`.

The Ontario ON-BEN application (5006-TG) is now acquired bilingually from the CRA package crawl. Its 2025 PDF edition applies for the 2026 Ontario Trillium Benefit and Ontario Senior Homeowners’ Property Tax Grant; that distinction is preserved in the manifests. Exact-path mappings cover all 24 cells in its four repeated payment rows plus the conditional Part C spouse address. A bilingual standalone test roundtrips a full row, including the six-character postal code, integer month count (text-backed in English, numeric in French), amount, Boolean care-home selection, and payee. It remains `unsupported_xfa` as a whole document; the form is a separate benefit application and no T1 transfer or eligibility logic is inferred. The latest catalog contains 106 artifacts across 53 forms, with integrity and foreign-key checks passing. The renderer matrix now has 191 cases, including the bilingual ON-BEN month-count appearance check, which now passes. See `specs/t1-ontario-onben-ingestion.md`, `tests/test_t1_ontario_onben.py`, and `tests/test_pdfjs_render.py`.

The Federal Worksheet (5000-D1) is acquired bilingually from the Ontario package crawl. Its nine-page PDFs have 237 widgets each and remain `unsupported_xfa` as whole forms; the catalog covers 226 semantic candidates per language out of 228 labelled XFA fields. Selected slices include 23 writable line 23500 values plus its read-only line 16 base amount, and 25 more read-only amount/rate outputs across lines 30000, 30100, 31600, 31800, 34990, 41000, and 45200 (including line 15's 5% rate), 20 writable line 45200 values per language, all 29 line 31285 fields including its five-row invoice table, all 14 line 40425 dividend-credit values, 12 writable line 41000 chart values, 11 page-three line 25000 values (with both occurrences on lines 4 and 8), eight writable line 30000 values, all four line 22100 values, all nine line 31400 values, six writable line 31600 values, and five writable line 30100 values, 11 writable line 31800 values, and ten line 33199 medical-expense chart cells, and five writable line 34990 values. Line 33199 keeps other-dependant return references in sourced descriptions, not executable transfers; line 34990 records sourced dependencies to T1 line 33800 and Schedule 9 line 22 plus its return destination. Line 31800 preserves its localized dependant-eligibility and minimum-amount instructions as written-only rules. Line 30100 row 7 preserves its localized `writes_to` reference to T1 line 30100. Line 31600 row 7 preserves its localized `writes_to` reference to T1 line 31600. Line 22100's fourth row preserves a localized `writes_to` reference to T1 line 22100; line 31400 row 7 preserves the conditional T4RSP box 16 `supported_by` relationship without evaluating its age/death condition. Mappings retain exact AcroForm widget bindings, localized source labels, and XFA no-bind evidence; read-only controls are excluded from fill and are mapped for extraction only when exact paths are verified. The English line 45200 spouse column 2 value is mapped to row 2 from its exact XFA/PDF path, widget alignment with the English row-2 column-1 field, and the French counterpart; its conflicting accessible label is retained verbatim. The bilingual package test reads all mapped values from the completed worksheet while preserving transfers from lines 5 and 10 to T1 lines 12010 and 12000. PDF.js verifies every mapped value in those slices in both languages. Worksheet calculations remain written evidence and are not executed; other sections and dynamic chart alternatives remain unresolved. The full replay contains 116 artifacts across 58 forms, with integrity `ok` and zero foreign-key violations. See `specs/t1-federal-worksheet-ingestion.md`, `tests/test_t1_federal_worksheet.py`, and `tests/test_pdfjs_render.py`.

T2203, linked conditionally from the bilingual Ontario T1 package, is pinned in both languages as a 2025 standard-print-only form; CRA does not advertise a fillable PDF. The schema records `resource_kind` separately from fillable PDFs. These 106-page static artifacts have zero native widgets and remain `structure_only` as whole forms. PyMuPDF text-span and vector evidence support line 59200, Part 5 provincial/territorial amount lines 1–12, and final summary line 13, with localized descriptions, language-specific geometry, and dollars/cents dividers. Bilingual tests overlay and read back all twelve Part 5 inputs. A static-field rule-target relation preserves the bilingual “add lines 1 to 12” instruction as a `written_only` calculation rule, linking its twelve inputs to line 13 without executing arithmetic. A bilingual package test transfers T2203 line 13's supplied amount to the selected Ontario T1 return's line 42800, verifying both source and return by readback; this is a transfer only and does not calculate provincial tax. Handwriting/OCR, other page mappings, whole-form mapping, and independent renderer checks remain open. A fresh catalog rebuild contains 110 artifacts across 55 forms, two localized T2203 rule records, and 26 static rule-field edges, with clean integrity and zero foreign-key violations. See `specs/t1-t2203-printed-inventory.md` and `tests/test_t1_t2203_printed_inventory.py`.

The T2 amount-code normalizer now accepts alphanumeric codes such as `6B`, `8C`, and `1A`; these had been misclassified as destination return lines because the matcher accepted only letter-only codes (plus one hard-coded code). Schedule 21 has 120 candidates per language, including its 38 amount codes, two column totals, five printed lines, and 75 explicitly row-numbered decimal fields. Schedule 31 has 168 candidates per language, Schedule 7 has 135, and Schedule 78 has 201 after exact row-occurrence and calendar-year mapping, including 45 explicit AcroForm-only repeated cells and its corporation/date header fields. Schedule 2 has 51 English and 57 French candidates; Schedule 4 has 106 English and 108 French after adding ten explicitly row-numbered date fields; Schedule 5 has 216 per language. These remain candidates; they do not promote whole-form read/fill status.

T1 Schedule 3 (5000-S3) has now been acquired from the package crawl, with pinned bilingual 2025 PDFs and crawl-derived manifests. Line 17905 exercises another boolean path end to end: localized yes/no labels and descriptions, blank/true/false states, both widget rectangles, SQLite bindings, and PDF readback. The T1 package test now generates Schedule 3 with all 40 taxpayer-entered year/amount cells and verifies exact readback. Its whole-form capability remains unsupported XFA. See `specs/t1-schedule3-ingestion.md`, `tests/test_t1_schedule3.py`, and `tests/test_package_fill.py`. Bilingual T2 Schedule 5 now provides another package slice and exposed/fixed Unicode French XFA path handling. Continue expanding across distinct form structures and validate rendered appearance for selected output states; then cover additional T1 package forms and the still-missing T2 schedule references. Schedules 6, 7, 11, 12, 13, and 15 now add writable-candidate package roundtrips from the Ontario crawl, with localized purpose and PDF provenance preserved. General CRA index coverage, all T1 jurisdictions/years, remaining T2 schedules, T4/T4A whole-form support, and tax validation remain open.

During Schedule 3 inspection, three line 17900 controls and nine line 17906 controls were found to share repeated XFA template paths. `xfa_field_instances` preserves each instance, its language-specific label and export states; `describe` exposes these instances, and repeated paths become `ambiguous_template_instances` rather than inheriting semantics from the first entry. Line 17900 is normalized as a candidate exclusive enum, with three option values and each indexed widget's appearance states and geometry. Line 17906 is normalized as a candidate multi-select only when nine option labels, repeated leaf values, and indexed widget states agree. Reingestion refreshes the instance rows idempotently.

The Schedule 3 line 17900 runtime accepts one of the three stored option values, writes it to the shared XFA dataset, selects the corresponding native PDF checkbox, and clears the other two. Readback checks the XFA value and all three widget states, preserving blank and conflict outcomes. Bilingual tests cover blank and all three selections, reject display labels as inputs, and retain all widget evidence. Six opt-in PDF.js tests call the product fill path and verify the selected option renders. Line 17906 accepts a list of selected option IDs, writes each repeated XFA leaf using that instance's on/off value, and synchronizes all nine native widgets; readback requires the repeated XFA values and widget states to agree. Bilingual tests cover blank and multiple selections, and two opt-in PDF.js tests verify simultaneous visible selections. All columns 1–5 of the ten property sections now receive line-and-column semantic IDs in both languages. Year fields are typed as four-digit years; input amount columns are decimals; column 5 is read-only and its formula text is linked to a written-only calculation rule. Exact dataset hierarchy resolves otherwise ambiguous repeated field names, and one French column 1 label is aligned through its field name plus localized year description. Bilingual tests account for all 50 cells and fill/read back all 40 taxpayer-entered values in one operation; six opt-in PDF.js tests confirm visible proceeds in the first, middle, and last sections in both languages. This models the template's available row slots; arbitrary additional transactions are not supported. Whole artifacts remain `unsupported_xfa`, and Adobe Reader parity remains unverified. The refreshed catalog contains 90 bilingual artifacts with no missing localizations and 5,212 unresolved XFA fields. T2 Schedule 67 has 56/62 normalized widgets per language; all 55 semantic candidates roundtrip through package fill/readback, while six remaining PDF widgets are clear-data or note controls. T2 Schedule 68 has 47/51 widgets normalized (45 semantic fields), with four remaining non-tax controls. T2 Schedule 2 has 114/123 widgets normalized in both languages (114 shared semantic IDs), with all 114 fields package-filled and read back; nine widgets remain outside tax-data scope. Schedule 56 has 15/21 normalized widgets, Schedule 55 has 15/18, and Schedule 97 has 17/19; their remaining widgets are non-tax controls. T2 Schedule 43 now has no unclassified tax-data widgets. T1 Schedule 7 maps both repeated line 9 amounts in English and French, bringing package roundtrip to 31 candidates per language; five remaining widgets are clear-data or informational-note controls. T1 Schedule 11 now maps and roundtrips both line 14 occurrences in English and French; three remaining widgets are controls. T1 Schedule 13 maps line 8 and the intermediate line 9/10 amount boxes, bringing its aligned bilingual contract to 12 candidates and 11 writable package roundtrips; five controls remain. T1 Schedule 15 now maps its ten repeated line-amount widgets in both languages; 66 candidates and 63 writable fields roundtrip through the package test, and calculation instructions target the first occurrence of each repeated line. Four widgets remain as controls. T1 Schedule 2 now maps both line 11 amounts in each language and package-fills all supported writable fields; mapped calculated outputs are counted as accounted without becoming writable. T1 Schedule 2 now resolves English line 7 by its exact PDF path, separately from line 76; both languages roundtrip all 13 writable fields and have zero unclassified widgets. T1 Schedule 9 now maps ten additional exact-path fields, including the main donation total and both capital-property charts; its previously unclassified tax-data widget queue is resolved in both languages. Runtime enum validation also accepts the explicit `verified_repeated_checkbox_enum` evidence for repeated checkbox choices, so invalid display labels fail before any PDF write. T1 Schedule 6 now maps its 22 repeated Part A/B chart amount widgets, six yes/no groups, and four occurrence-specific Step 2/3 amounts. Both languages package-roundtrip all 63 writable candidates, including blank and selected yes/no states. PDF.js 5.4.624 confirms both yes/no answers and all four Step 2/3 repeated amounts are visible in each language; temporary user-space Ubuntu libraries enabled Chromium without system package changes. Eight clear-data and footnote widgets remain outside tax-data scope. Schedule 8 also now passes bilingual selected-input rendering, and T2 Schedule 27 passes the full 89-field PDF.js batch in both languages. Continue extending candidate coverage and appearance gates across the remaining cited T1/T2 forms.

The T1/T2/T4/T4A/T4FHSA acquisition, bilingual normalization, package inventory, and selected field-level read/fill paths are underway. Sourced bilingual cross-document paths run through `fill-package`: T4 box 14 → T1 line 10100, T4 box 42 from a repeated keyed row → T1 line 10120, T4A box 034 from a repeated keyed row → T1 line 20600, and T4FHSA box 18 → T1 Schedule 15 line 1. Schedule-targeted transfers identify the generated schedule and retain exact source and target readbacks. Row codes are checked at runtime and leading zeroes are preserved; no repeated slips are aggregated. The fixed T4 Box 52 Slip 1 field fills and reads back in English and French using its exact source path; the mismatched protected French Slip 2 copies remain unbound. T4A box 034 supplies the verified French line 20600 transfer. Schedule 100 normalizes all fixed total amounts and dynamic row code/amount cells to exact-path AcroForm candidates when uniquely matched; bilingual tests cover all fixed totals and first, middle, and last dynamic rows in all four sections. A bilingual `fill-package` test generates the T2 return plus Schedule 100 with a fixed total and dynamic code/amount row, each with separate readback and hash; unrelated forms are rejected. PDF.js confirms fixed total assets and both dynamic code and amount visibility across all four sections in both languages using temporary user-space Ubuntu libraries. The four bilingual controls previously called footnote checkboxes are XFA warning buttons: they are pushbuttons with no stored value, `bind match="none"`, and localized click scripts that display a reminder about reporting the required total code/amount; coverage classifies them as `warning_button_not_tax_data`. Clear-data controls remain outside tax data. The bilingual RC4088 validity-check section is linked to fixed total amounts, and its reporting-in-dollars instruction is linked to all 111 amount fields; both remain written-only and no-cents is not enforced by runtime validation. RC4088 Appendix A extraction now extends the Schedule 100 common-code list to 769 unique GIFI codes in both languages. Four starred entries are recorded as `required_by_guide`; localized names, detailed explanations, repeated section contexts, source provenance, and runtime lookup are covered by the Appendix A end-to-end test. T4/T4A/T4FHSA remain unsupported as whole forms; full return coverage and tax validation remain open. PDF.js checks prove selected field values only and do not establish Adobe parity. No form is marked read/fill ready until full supported-scope mapping and rendering gates pass. See the T1/T2 fixture, dependency, GIFI rule, checkbox-state, bilingual-edition and rendered-appearance specs.

The catalog-wide `report` command groups records by form, edition, and artifact, counts bilingual coverage gaps, exposes read/fill capability states and unresolved PDF/XFA field queues, and records that CRA-wide discovery completeness has not been assessed. Its CLI and JSON output are covered by the real bilingual T2 fixture test. One-page and bounded-crawl discovery cover current English/French Ontario T1 package pages and T2 return pages. The sourced T2 schedule inventory maps all 27 published IDs among 28 return-referenced IDs to bilingual official landing pages; all 27 published schedules now have pinned bilingual PDF fixtures, and Schedule 92 is explicitly classified as not published by the CRA. Fourteen page-level purpose fields remain unresolved in discovery evidence; ingestion now recovers purpose candidates from the pinned PDFs for five of those bilingual schedule pairs, leaving only the two T4FHSA purpose localizations unresolved in the rebuilt fixture catalog. `manifest-from-discovery` derives T1/T2 ingestion manifests from one verified page or selects one form by ID from a bounded crawl; `manifest-t2-schedule` selects a localized page from the T2 inventory and delegates to the same builder. These feed the fetch-to-SQLite path; a live English T2SCH3 fetch reproduced the pinned PDF hash. T1 5006-R manifests are derived bilingually, and the English manifest generated from the bounded crawl feeds ingestion. The package command now accepts a verified T1 crawl and returns 22 linked form candidates with source context, localization candidates, PDF resources, catalogued roles, and artifact capability. Once ingested, 5006-C (Ontario ON428) appears as a T1 schedule with its fillable PDF and unsupported-XFA capability; applicability remains unresolved. T1 5006-C line 12 roundtrips bilingually with localized descriptions, language-specific coordinates, and PDF.js visibility while whole-form capability remains unsupported. T2SCH125 and T2SCH141 are ingested bilingually and resolve from the return; selected paths cover T2SCH125 lines 0001/0003 and T2SCH141's two-state checkbuttons and yes/no groups, plus 22 T2 return radio groups. T2SCH1's 2025 PDFs now roundtrip all 134 decimal candidates and 11 text candidates in both languages, including repeated totals and dynamic “other” rows; line 101 separately verifies blank versus zero, and the batch PDF.js check confirms all 145 mapped tax-data values render visibly in both languages. A bilingual `fill-package` test generates the T2 return and Schedule 1 with exact readback for every Schedule 1 field and confirms the sourced dependency. Its four clear-data actions remain outside tax-data scope. T2SCH3 adds a bilingual line 100 yes/no group: blank, true, and false roundtrip, the return reference resolves, and PDF.js confirms both selected states. T2SCH100 and T2SCH125 expose no XFA checkbox/radio controls. The acquired schedules now demonstrate state mappings on T2SCH141 and T2SCH3, while remaining schedules still need inspection. Next route more referenced T2 schedules and linked T1 package forms through the manifest bridge. General CRA index coverage, all T1 jurisdictions/years, T4/T4A whole-form support, and tax validation remain open. No form is marked read/fill ready until its supported-scope mapping and rendering gates pass. See the T1/T2 fixture, discovery, dependency, discovered-schedule ingestion, T1 Ontario schedule 5006-C, T2 Schedule 1 and Schedule 3 ingestion, GIFI rule, GIFI Appendix A, checkbox-state, bilingual-edition, rendered-appearance, catalog-report, and return-package-inventory specs.

The bilingual 2025 T5 input PDFs are pinned from CRA landing pages, and 23 first-slip candidate fields now pass selected-field fill/readback tests in both languages: 14 fixed boxes, payer/recipient/year identity, and three dynamic other-information code/amount rows. The three printed slips are duplicate recipient copies, of which only Slip 1 is editable; they are not separate income records. This verifies the mapped T5 slice, not the full form or income aggregation. Federal Worksheet line 12100 normalizes all 11 rows by localized printed labels and maps T5 boxes 13, 14, 15, and 30 to row 2 as `supported_by`; row 11 is linked to T1 line 12100 as `writes_to`. The bilingual integration test reads T5 box 13, supplies the extracted value to worksheet row 2, and transfers a separately supplied worksheet row 11 result to T1 line 12100 with exact readback. No arithmetic or slip aggregation is claimed. The shared catalog contains 55 forms and 110 artifacts; integrity and foreign-key checks pass. See `specs/t1-t5-input.md`, `tests/test_t1_t5_input.py`, and `tests/test_t1_federal_worksheet.py`.

T3 is now acquired through bilingual CRA-page discovery and pinned manifest/PDF ingestion. Its 2025 three-page PDFs each yield 33 first-slip candidates: 13 fixed boxes, six generic code/amount pairs, and eight identity, date, footnote, and account-indicator fields. Box 14 and box 18 are normalized as identifiers, preserving leading zeroes. The bilingual test fills and reads all 33 fields, then transfers T3 box 32 to T1 line 12010 through a sourced `writes_to` reference. Box 32 and box 50 jointly contribute to line 12000, so neither is copied there as a final total; tax aggregation remains unimplemented. The current clean source-tree catalog contains 57 forms and 114 artifacts, has clean integrity and foreign-key checks, and marks no artifact whole-form read/fill ready. See `specs/t1-t3-input.md` and `tests/test_t1_t3_input.py`.

The T3 individual guide is now a first-class pinned guide input in both language manifests. `ingest-guide` extracts the bilingual dividend section, stores its exact written text and source hash, and records box 32/50 inputs to the T1 line 12000 candidate and box 39/51 inputs to line 40425. A dedicated `rule_field_inputs` relation keeps rule inputs distinct from output targets; when a T1 return is present, the catalog binds the destinations to exact line fields for that edition. The Ontario 2025 return is covered bilingually, while unacquired return editions remain unresolved candidates. `ingest-tree` replays declared guide sections while building its staged catalog. The bilingual T3 guide test, full T3 field/transfer test, generic guide tests, and tree-ingestion replay test cover the change; no tax arithmetic is executed. A clean source-tree rebuild contains 57 forms and 114 artifacts, including 14 guide sections, with clean SQLite integrity and no foreign-key violations. See `specs/t1-t3-input.md`, `specs/evidence/t3-individual-guide-{en,fr}.json`, `tests/test_t1_t3_input.py`, and `tests/test_ingest_tree.py`.

T2 Schedule 91's structural PDF/XFA path mapping links 15 row-date fields whose PDF paths contain wrapper nodes absent from XFA paths, and also binds the corporation-name, business-number, and fiscal-period-end header fields. Ten localized business-activity checkboxes now roundtrip both true and false against their XFA and PDF states. The bilingual T2 package test roundtrips all 77 fields; line 111 is a 14-choice AcroForm-only jurisdiction enum, with every selected code and radio widget state checked in both languages. Three non-tax widgets remain outside tax-data bindings. Coverage now accounts for the 14 province-option XFA children through the verified enum, classifies every remaining XFA path, and reports complete structural/semantic accounting with zero unclassified widgets or fields. PDF.js 5.4.624 verifies expected rendered values for all 62 scalar inputs and checked/unchecked states for all 11 single-widget Boolean controls and three Boolean radio groups in both languages; a separate radio check verifies the selected “Multiple jurisdiction” choice. Whole-form XFA read/fill capability remains unsupported. See `specs/t2-schedule91-ingestion.md`, `tests/test_t2_schedule91.py`, and `tests/test_pdfjs_render.py`.

Full-tree replay against the existing catalog exposed duplicate geometry rows for identical content-addressed PDF artifacts. Re-ingestion now ignores already stored page text/vector spans and static layout candidates/references, preserving the original rows while allowing the batch to finish atomically. A T2203 replay regression and the complete tree/T3/guide test set pass (13 tests); the populated 114-artifact catalog also replays successfully with 14 guide sections and clean integrity/FK checks.

The T2 return's page-one corporation identity now adds four bilingual semantic fields: line 001's first nine and last four business-number digits are identifier-typed, and line 002's corporation-name rows are separate text occurrences. Exact English/French XFA-to-PDF paths are candidate AcroForm bindings with localized source labels. The current writable-slice roundtrip test covers these fields and preserves leading zeroes. Exact AcroForm-only paths normalize the page-three Amount B occurrences and Amount C subtotal, plus eight small-business deduction helper inputs with repeated line 410 values and amount-code E/F/G/J fields. Page five's general-tax-reduction block maps amount codes A/B/C/E/F, both G occurrences, H, and I. Their localized source formulas, lesser-amount choices, and zero-floor instruction link to semantic targets as written-only evidence. The final-page output block maps line 784, both line 890 occurrences, federal tax total, balance result, refund amount, balance owing, and the line 894 refund code with localized labels and exact widget evidence. Bilingual result-condition text and calculation instructions attach as written-only rules; the pipeline does not compute totals or enforce those conditions. Tests preserve blank versus zero and leading-zero refund codes, roundtrip all values, and verify PDF.js visibility. The T2 return now has 253 bilingual candidates and all 253 pass the synthetic writable-slice roundtrip; whole-return XFA readiness remains unsupported. See `specs/story-t2-bilingual-edition.md`, `tests/test_t2_bilingual.py`, `tests/test_t2_taxable_income_subtotals.py`, `tests/test_t2_summary_outputs.py`, `tests/test_t2_small_business_deduction.py`, `tests/test_t2_general_tax_reduction.py`, and `tests/test_pdfjs_render.py`.

The 2025 Ontario T1 return now binds the spouse/common-law-partner amounts and taxpayer amounts for lines 11700, 21300, and 23600 as six occurrence-aware decimal fields. English and French use separately verified exact XFA-to-PDF paths and preserve localized accessible descriptions. The full writable slice grows from 209 to 215 values, all of which roundtrip exactly in both languages; PDF.js batch coverage grows to 212 scalar/choice controls per language and includes these repeated amounts. This reduces the T1 main return's unclassified widget and XFA queues. See `specs/story-t1-main-return.md`, `tests/test_t1_identity_fields.py`, and `tests/test_pdfjs_render.py`.

The T1 federal tax table is now normalized across five income columns. Deterministic bilingual paths bind occurrences 0–4 for lines 70–76, preserving each column's localized taxable-income range in the description. Twenty writable cells roundtrip and render; fifteen fields marked `readOnly` are retained as `candidate_read_only_calculated` and read from the PDF without executing the table's arithmetic. Exact bilingual paths also map the taxpayer certification date and telephone, three MMDD partial dates, Indian Act exempt-income Boolean, the two Elections Canada yes/no questions, and Ontario's organ-donation consent question. Partial dates retain the form's MMDD representation and undergo calendar validation; their French XFA names are ambiguous, so both languages use exact AcroForm-only paths. The certification date remains ISO-formatted and the telephone retains its ten-digit instruction. The Elections Canada enums preserve separate citizenship and authorization answers and do not enforce the second question's stated applicability. Together with the repeated spouse/taxpayer amounts and spouse self-employment Boolean, the bilingual return now has 261 candidates (245 writable); its unclassified queues drop to 12 widgets and 19 XFA fields. Both checkboxes' default false values and true/false states, and all three yes/no choices, are verified in both languages, including PDF.js rendering; PDF.js also checks certification and partial-date appearances. No bracket-selection or tax calculation is inferred. See `specs/story-t1-main-return.md`, `tests/test_t1_identity_fields.py`, and `tests/test_pdfjs_render.py`.

The T1 tax-table labels now also produce bilingual written-only conditional rules linking each of the 35 mapped fields to its line-26000 income bracket. Arithmetic instruction detection no longer treats ordinary “or less,” “ou moins,” “plus de,” or “le moins élevé” wording as arithmetic; minimum-selection phrases are captured as conditional instructions while actual line equations remain calculation instructions. T1 federal-table, T1 Schedule 5, T2 Schedule 27/38/43, and other rule-heavy regression suites cover this classification. These rules preserve source wording and do not run tax logic.

The T2203 standard-print adapter now has an optional independent PDF.js text-layer check for its bilingual Part 5 line 1 overlay. The checker confirms the whole-dollar and cents text items occupy their mapped cell regions on page 13 and records the output hash and PDF.js version; both language cases pass. This adds an independent extraction/placement gate, but not pixel-level appearance, OCR, handwriting, or whole-form support. T2203 remains `structure_only`. See `tools/pdfjs-xfa-renderer/check_static_text.mjs`, `tests/test_t1_t2203_printed_inventory.py::test_t2203_static_overlay_is_located_by_independent_pdfjs_text_layer`, and `specs/story-rendered-appearance.md`.

Ontario Schedule ON(S11) now maps all nine tax-data widgets per language. Exact-path evidence separates the ON428 line 8 amount used inside Schedule line 2 from Schedule ON(S11)'s own line 8 carryforward output; their distinct semantic IDs preserve the localized `supported_by` link and written-only line 6 minus line 7 direction. All nine fields read blank, fill, and read back with geometry, and the bilingual PDF.js batch gate verifies every value is visible. Three non-tax XFA controls remain unresolved, so whole-form capability remains unsupported. See `cra_forms/ingest.py`, `tests/test_t1_ontario_schedule11.py::test_ontario_s11_all_nine_mapped_inputs_roundtrip`, `tests/test_pdfjs_render.py::test_t1_ontario_schedule11_all_nine_fields_render_bilingually`, and `specs/t1-ontario-schedule11-ingestion.md`.

T2203 page 70 now maps the bilingual Saskatchewan SK(S12)MJ home-renovation receipt table and credit inputs (English 109 fields; French 124), with nine localized written-only instructions and a Part 3 line-58340 target. The cumulative slice passed the offline public CLI roundtrip and PDF.js gate at 1,595 English / 1,610 French fields. Page 71 now maps 21 SK428MJ age/spouse/dependant worksheet cells in both languages, stores 25 localized written-only rules and Part 3 transfer targets, and passes focused SQLite fill/readback plus PDF.js checks. The combined public CLI roundtrip passes for 1,616 English / 1,631 French fields with common LLM API keys removed. Whole-form T2203 remains structure-only; its tax instructions remain non-executable. See `specs/t1-t2203-printed-inventory.md` and `tests/test_t1_t2203_printed_inventory.py`.

Revisit: first production T1 jurisdictions/tax years; exact supporting slip/schedule coverage; available XFA tooling; acceptable OCR review thresholds; and whether output must be a native interactive PDF or a flattened copy. Record decisions before expanding support promises; preserve sources and intermediate artifacts.

## 12. Evidence and references

Official starting sources, checked during initial orientation:

- [CRA forms listed by number](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html)
- [T1 income tax packages](https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/general-income-tax-benefit-package.html)
- [T2 return landing page](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html)
- [English T4A form and fillable PDF](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4a.html)
- [French T4A form and fillable PDF](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t4a.html)
- [GIFI overview](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/corporations/corporation-income-tax-return/completing-your-corporation-income-tax-t2-return/general-index-financial-information-gifi.html)
- [CRA PDF usage guidance](https://www.canada.ca/en/revenue-agency/services/forms-publications/about-forms-publications.html)

Local design guidance consulted:

- `../heuristics/wiki/data-flow/building-data-extraction-pipeline.md`
- `../heuristics/wiki/data-flow/local-pipeline-execution.md`
- `../heuristics/wiki/patterns/pipeline-station-pattern.md`
- `.claude/agents/planning-mode-agent.md`
- `.claude/agents/system-design-agent.md`
- `.claude/agents/spec-reviewer.md`

The heuristics provide methods, not measured accuracy guarantees for CRA forms. PDF capability and semantic coverage claims require fixture evidence.

Rule extraction now reconciles prior written-only rule records by source PDF path during replay. If a path has since been semantically normalized, obsolete artifact-path rule targets and localizations are removed, including a legacy French “Le moins élevé” calculation classification; the current bilingual conditional rule remains linked to the normalized T2 small-business deduction field. A regression seeds the legacy database state before re-ingestion and verifies cleanup. The T2 small-business, bilingual return, Schedule 43 and Schedule 56 suites pass (12 passed, 2 skipped); full-tree replay completes with 57 forms, 114 artifacts, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations.

The T2 return page-five General Tax Reduction block now maps amount codes A, B, C, E, F, G (two occurrences), H, and I as nine exact-path bilingual decimal inputs. Because those printed amount codes repeat in other T2 sections, their semantic IDs include a `general_tax_reduction` field-key namespace while retaining the printed code in metadata; this prevents page-five E/F/G from replacing page-four fields. The bilingual contract now contains 253 matching fields, and all 253 pass the return roundtrip. The focused slice test verifies blank state, descriptions, geometry, written-only lesser-amount/subtotal/zero-floor/formula rules, and readback. PDF.js confirms all nine values visibly render in English and French (2 checks). The combined T2 return and adjacent-section regressions pass (9 tests); full-tree replay reports 57 forms, 114 artifacts, 14 guide sections, clean integrity/FKs, and whole-form read/fill remains not ready.

Page five's adjacent tax-reduction block now adds seven bilingual exact-path decimal inputs: amount codes J, K, L, N (two occurrences), O, and P. Section-qualified IDs protect identically printed codes in the other return sections. The line 434 amount M remains its separately normalized line field. Tests verify all seven blank states, localized source labels, page/widget geometry, exact fill/readback, and linked written-only lesser-amount, subtotal, zero-floor, and formula instructions. The T2 return candidate total increases from 253 to 260 per language; whole-return fill/readback remains covered by the bilingual return test. PDF.js appearance checks are included for both languages. See `tests/test_t2_tax_reduction.py` and `tests/test_pdfjs_render.py`.

Page six's refundable-portion block now maps 17 bilingual decimal inputs: line 632/636 references, amount codes A/C/D (two occurrences)/E/F/G/H/I/J (two occurrences)/K/L/M. Section-qualified field IDs preserve the printed identifiers where the T2 return reuses amount codes. English/French B and F fields have unique exact XFA dataset candidates and exact PDF paths; the remaining inputs are candidate AcroForm-only bindings. The line 440/445/450 fields were already normalized separately. The focused test checks every blank value, localized label, geometry, binding evidence, written-only lesser-amount/subtotal/zero-floor/formula rules, and exact fill/readback in both languages. PDF.js appearance coverage is added for all 17 fields per language. See `tests/test_t2_refundable_portion.py` and `tests/test_pdfjs_render.py`.

Validation for the current T2 return expansion passes 11 focused/regression tests across the refundable-portion, page-five tax-reduction, small-business deduction, subtotal, summary, and full bilingual return slices. Two PDF.js checks confirm the 17 page-six values are visible in both languages. Full source-tree replay still produces 57 forms / 114 artifacts / 14 guide sections with integrity `ok` and zero foreign-key violations; the current T2 return inventory is 277 matching semantic candidates per language. No artifact is promoted to whole-form read/fill ready.

Page seven's Dividend Refund block now has ten bilingual exact-path decimal inputs for amounts AA through JJ. The accessible labels expose the dividend class, source schedule/line references, least-of instructions, zero floors, and line 784 destination; these remain written-only. The fields use section-qualified IDs because their printed amount codes are repeated elsewhere on the return. Focused tests cover localized descriptions, blank state, geometry, exact fill/readback, and linked rules; PDF.js checks all ten values visibly in each language. The T2 return inventory increases to 287 matching bilingual candidates. See `tests/test_t2_dividend_refund.py` and `tests/test_pdfjs_render.py`.

Validation after adding the page-seven Dividend Refund block passes 12 focused/regression tests, including the all-field bilingual T2 roundtrip. Two PDF.js checks confirm all ten new values render in English and French. Full-tree replay reports 57 forms, 114 artifacts, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations; the T2 return catalog now has 287 matching candidates per language. Whole-form read/fill readiness remains false.

The second page-seven block now maps 14 bilingual exact-path decimal inputs for refundable dividend tax on hand: lines 530/545, amount H, and codes C/D/E (two occurrences)/I/J/K/L (two occurrences)/O/P. The mapped line 520/525/535/540/570/575 and amount Q fields remain their existing independent semantic candidates. Section-qualified line/code kinds preserve printed identifiers while avoiding collisions with the final return summary and dividend-refund block. Tests cover bilingual labels, geometry, blank state, fill/readback, written-only subtotals, and zero-floor rules. PDF.js checks all 14 fields in both languages. The main T2 return now has 301 matching semantic candidates per language; see `tests/test_t2_refundable_dividend.py` and `tests/test_pdfjs_render.py`.

Final verification after the second page-seven block passes 13 focused/regression tests and two PDF.js appearance checks. Full-tree replay remains at 57 forms, 114 artifacts, and 14 guide sections with SQLite integrity `ok` and zero foreign-key violations. The catalog holds 301 matching semantic candidates per language for the selected T2 return; whole-form read/fill remains unsupported.

The T2 return's page-eight Part I tax section now maps 12 bilingual decimal inputs: lines 632/636 and amount codes F/G/H/I (two occurrences)/K/L/M (two occurrences)/N. Amount codes use a Part I namespace to preserve repeated letters across return sections. The French first I subtotal has the distinct path `Amount_I1`, while English uses `Amount_I`; both normalize to the same evidenced occurrence. Tests preserve the path distinction, verify localized labels and widget geometry, exercise blank and filled reads, and assert written-only lesser-amount/subtotal/calculation rules. PDF.js appearance checks cover all 12 values in both languages. The return candidate count increases to 313 per language. See `tests/test_t2_part1_tax_amounts.py` and `tests/test_pdfjs_render.py`.

Validation after the Part I tax additions passes 14 focused/regression tests; two PDF.js checks verify all 12 page-eight values in both languages. Full-tree replay confirms 57 forms, 114 artifacts, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations. The current T2 return inventory is 313 matching bilingual semantic candidates; whole-form readiness remains unsupported.

The T2 return page-nine lines 896 and 957 are normalized as native radio enums with bilingual Yes/No option labels and stored values `1`/`2`. Generic semantic inference now excludes those verified enum parent and child paths, so replaying an existing bilingual catalog cannot recreate them as Boolean fields and collide with their enum bindings. A regression ingests the two return editions twice, and the four radio enums continue to fill/read back each choice in both languages; PDF.js verifies all 24 option/language render cases. Coverage review then identified four unmapped page-five line 505 assigned-business-limit cells. They are now normalized by exact row path as decimal occurrences 0–3, with localized descriptions, widget geometry, and exact AcroForm bindings. The bilingual slice tests pass all four row values through blank/read/fill/readback, and PDF.js confirms their rendered values in both languages. The complete current T2 candidate slice increases to 317 fields per language; the full bilingual return suite passes (7 tests). The latest source-tree replay produces 57 forms, 114 artifacts, and 14 guide sections with SQLite integrity `ok` and zero foreign-key violations. Coverage accounts for all four line 505 cells, with 345 widgets normalized per language. Remaining whole-form XFA read/fill remains unsupported. The latest coverage report leaves 10 English and one French unclassified widgets; nine are English footnote controls, and one read-only `BusinessNumber_RC` field appears in both languages without a semantic binding. Fifteen XFA fields per language remain unresolved. Next, establish evidence-based classifications for those controls and inspect the unresolved XFA paths for additional tax-data fields before broadening rule links.

### Latest end-to-end gate (2026-10-10)

The current bilingual T2 return now has a public-CLI end-to-end regression for the complete mapped writable slice. For each language, the test runs `ingest` → `describe` → unfiltered blank `read` → `fill` with all 317 writable semantic fields → unfiltered populated `read`; it validates both read envelopes against the versioned JSON Schema, checks exact fill readback and every populated value, and verifies the CLI's conservative `appearance_status: unverified` output. The independent opt-in PDF.js test separately checks rendered appearance for the complete 317-field writable slice in each language. This is one return edition with a complete mapped writable slice, not a claim that all PDF controls are semantic tax inputs or that the PDF is whole-form read/fill-ready: 14 informational/action XFA controls remain outside the value contract, unfiltered reads can report partial for unresolved controls, PDF.js is an independent optional check, and tax rules remain written-only. Evidence: `tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli`, `tests/test_t2_bilingual.py::test_all_typed_candidate_fields_roundtrip_bilingually_on_current_t2_return`, and `tests/test_pdfjs_render.py::test_t2_all_writable_semantic_fields_render_bilingually`.

### T1 return CLI expansion (2026-10-10)

The same full public-CLI path now covers the selected Ontario 2025 T1 return in English and French. Each test ingests one language artifact, describes its localized contract, reads the blank PDF without field filters, fills all 256 writable semantic candidates, and reads the generated PDF without field filters. Both read envelopes are checked against the versioned schema; each field's value is checked against the request, including decimals, identifiers with leading zeroes, enums, Booleans, full dates, and MMDD dates. The separate 16 read-only semantic candidates remain read-only and are not submitted in the write request. Evidence: `tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli` and `tests/test_t1_identity_fields.py::test_all_typed_t1_return_candidates_roundtrip_bilingually`.

This extends complete mapped writable-slice CLI E2E from one return family to both selected return editions. It does not promote either PDF to whole-form read/fill-ready: T1 now reports zero unclassified widgets and zero unclassified XFA fields; selected T1 PDF.js coverage verifies the mapped scalar/choice controls and focused cases, not all 256 writable fields. The CLI therefore continues to say `appearance_status: unverified`, and tax rules remain written-only.


### T1 XFA option accounting correction (2026-10-10)

The coverage report previously treated the nested XFA option nodes under mapped T1 exclusive groups as unclassified because the query only recognized a checkButton directly below its group. It now recognizes checkButton descendants beneath a mapped group, including the intermediate `Option1`/`Option2` nodes used by the Elections Canada, foreign-property, and organ-donor choices. A bilingual report regression verifies all eight affected option nodes are accounted for by their four verified enum contracts, while the nine remaining unclassified T1 XFA fields stay in the review queue. The T1 artifact remains incomplete: those remaining entries include date-of-death and amount controls that still require evidence-backed mapping or explicit classification. Evidence: `tests/test_catalog_report.py::test_t1_nested_enum_option_children_are_accounted_bilingually`; the full T1 candidate test now expects nine unclassified XFA fields.


### Paid-preparer fields added to the T1 return (2026-10-10)

The page-eight paid-preparer name and telephone now have bilingual semantic keys, localized descriptions/instructions, unique XFA dataset candidates, exact PDF paths, widget rectangles, and values in the 247-field writable roundtrip. The T1 CLI E2E test automatically includes them through `describe`; the independent PDF.js contact test now renders both in each language. These two additions reduce T1's remaining unclassified widgets from 12 to 10 and unclassified XFA fields from 11 to nine. The date-of-death and line/amount controls still require careful review before mapping.

The full pinned-tree replay after the T1 accounting and paid-preparer updates completed successfully: 114 artifacts across 57 forms, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations. The regenerated `build/catalog.sqlite` reports, for each 5006-R language artifact, 263 semantic candidates (258 normalized XFA paths plus AcroForm-only/group candidates), 10 unclassified widgets, nine unclassified XFA fields, and 26 total unresolved XFA controls. See `/tmp/cra-ingest-tree-preparer.json` for the run result and `build/catalog.sqlite` for the current catalog.


### T1 date-of-death and repeated amount cells (2026-10-10)

Added the bilingual conditional date-of-death text field using its exact nested PDF alias and source 8-digit date mask. Added both source-labelled occurrences for lines 27, 96, and 125 as six decimal semantic fields with exact PDF paths and no invented XFA dataset binding. Existing line labels preserve the written-only sum instructions; the pipeline does not calculate these values or enforce deceased-return applicability. The bilingual T1 contract now has 270 candidates and 254 writable fields; the main catalog reports three unclassified widgets and two unclassified XFA fields per language. The full `ingest-tree` replay still produces 114 artifacts, 14 guide sections, integrity `ok`, and zero FK violations. Tests cover bilingual blank/fill/readback through the public CLI and visible PDF.js output for all seven newly mapped fields.


### T1 paid-preparer fee enum (2026-10-10)

Line 49000's repeated XFA labels and two native checkbox appearances now normalize to a bilingual yes/no enum on a synthetic parent group, preserving the raw repeated source instances. Both answers fill and read back in English and French, and the complete writable-slice CLI test includes the enum. T1 now has 271 semantic candidates and 255 writable fields per language; coverage leaves one unclassified widget and one unclassified XFA field. Focused identity, full candidate roundtrip, catalog report, and CLI E2E tests pass (6 tests). PDF.js independently verifies both selected checkbox states in both languages. Tax rules remain descriptive/written-only, and appearance remains unverified by the CLI.


### T1 medical expense line 108 operands (2026-10-10)

The two editable amounts on line 108 are now mapped in left-to-right order to occurrences 0 and 1 using their exact AcroForm paths. This replaces the generic inference that interpreted Amount1's reference to line 23600 as the destination identifier and assigned Amount2 to occurrence 0. The calculation label and written-only rule remain linked to occurrence 1, and the source instruction is not executed. Line 49000's fee enum remains bilingual and verified. The selected T1 return now has 272 semantic candidates and 256 writable fields per language; its coverage report has zero unclassified widgets and zero unclassified XFA fields. Bilingual identity/readback, complete candidate roundtrip, coverage report, and CLI tests validate the changes; PDF.js checks both line-108 operands in its focused batch and the selected scalar/choice slice.

### T4 supporting-input candidate slice (2026-10-10)

T4 Box 10's saved province/country codes now carry bilingual localized labels from CRA's English and French employer instructions, with the blank choice retained as a placeholder and the official source URL stored in the option extraction method. The T4 CLI regression covers all mapped candidates, 33 English and 31 French, through ingest, describe, unfiltered blank read, fill, and unfiltered populated read. PDF.js confirms visible values for all mapped candidates in both languages. This broadens the T1 supporting-input path while retaining the actual T4 limits: 51 English and 53 French widgets remain unclassified, whole-form XFA read/fill remains unsupported, and the French Box 52 label/path mismatch is confined to protected Slip 2 copies. See `specs/t4-slip-ingestion.md`.

The T4 mapped slice now includes exact editable Slip 1 bindings for French Boxes 22 and 52, the six employee/employer/tax-year identity fields, and the three Box 28 exemption checkboxes in both languages. The exact XFA labels distinguish CPP/QPP, EI, and provincial parental insurance despite their shared printed box number. Each checkbox binds its unique dataset path and exact native appearance; the XFA's third value is left unmapped, while the declared default is used for Boolean false. The year is validated as a four-digit string and identity fields retain source maximum lengths. The expanded CLI test exercises every mapped value through blank/read/fill/read, validates the read schema, and checks reingest inventory stability. PDF.js verifies all 42 English and 42 French candidates, including identity fields and visible checkbox states. T4-to-T1 package transfer still passes. A fresh full source replay leaves 42 T4 widgets unclassified in each language, with catalog integrity `ok` and zero FK violations. Chromium ran with required Ubuntu shared libraries extracted under `/tmp`; no system packages were changed. Label/path mismatches on protected Slip 2 copies remain in review. See `specs/t4-slip-ingestion.md`.

The same renderer run passed the focused T1 date-of-death/repeated-amount slice in both languages and the full 317-writable-field T2 slice in both languages (six PDF.js cases total across T1, T2, and T4). Evidence: `tests/test_pdfjs_render.py::test_t1_date_of_death_and_repeated_line_amounts_render_bilingually`, `::test_t2_all_writable_semantic_fields_render_bilingually`, and `::test_t4_all_mapped_input_candidates_render_bilingually`.

The next T1 source-document slice is the six editable T4A Slip 1 identity fields: recipient first name, initials, last name, address, payer name, and tax year. They now have bilingual field keys, localized accessible descriptions, exact PDF/XFA paths, widget geometry, and their source text limits; the year is typed as a four-digit `year`. The public-CLI test fills and reads all six values with unfiltered schema-validated blank/populated reads; PDF.js verifies all six rendered values in both languages. The existing bilingual T4A package test now fills/readbacks all 39 mappable non-enum values and transfers repeating Box 034 to T1 line 20600, preserving the leading zero; Box 015 stays excluded because its saved options have no labels. Full source replay succeeds for 114 artifacts and 14 guide sections with integrity `ok` and zero FK violations. The T4A report now has 40 normalized widgets and 40 unclassified widgets per language; remaining controls and whole-form XFA support stay open. See `specs/t4a-slip-ingestion.md`.

T4FHSA adds five editable Slip 1 identity fields to its existing 16 box candidates. Recipient name, initials, address, and four-digit tax year have bilingual field keys, exact PDF/XFA bindings, widget rectangles, and source maximum lengths. The bilingual package test reads these fields together with box 18 before transferring the contribution to Schedule 15 line 1; the five values also pass independent PDF.js visibility checks. The full source replay currently processes all 114 artifacts with integrity `ok` and zero FK violations. Whole-form XFA support and the 21 remaining controls/copies are still unresolved. See `specs/t4fhsa-input.md`.

### Replay regression fixed (2026-10-10)

Reingesting the selected T1 return could fail because generic label inference reclaimed the two exact line-108 amount paths using the referenced source line 23600, colliding with the specialized line-108 bindings already stored for that artifact. The generic pass now leaves those two paths to the exact-path, left-to-right line-108 normalizer. The existing choice-option reingestion regression exercises the same T1 artifact twice and now passes, as do the bilingual T1 identity and complete writable-slice roundtrips. A full replay of `data/sources` now completes: 114 artifacts across 57 forms, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations. The bilingual CLI E2E checks pass for T1 (256 writable candidates per language), T2 (317 per language), and T4 (33 English / 31 French mapped candidates). At the time of this replay, the optional PDF.js rerun was blocked because Chromium lacked `libatk-1.0.so.0`; a later renderer run with temporary user-space libraries now verifies the current T1/T2 appearance slices documented below.

### Bilingual T2 written-rule classification correction (2026-10-10)

The shared accessible-label rule detector no longer treats ordinary French phrases such as “au moins un,” “plus d'une,” “n'était plus admissible,” “moins de 18 ans,” or “une somme relative à” as arithmetic instructions. Binary plus/minus recognition now requires line/amount operands (or an explicit numeric right operand), and French “somme” must refer to a sum of lines or amounts. “Addition to tax” is no longer treated as an arithmetic operator. A greatest-of selection pattern records T2 line 422 bilingually as a written-only selection instruction (“The greater of” / “le plus élevé”) instead of a calculation rule. Exact English/French source labels now produce bilingual calculation-rule links for the T2 return's line 405, amount Q, and lines 530 and 545. The new regression confirms these source labels produce matching written-only rules while incidental phrases do not. The catalog currently has no one-language-only field-targeted written rules on either selected main return; no translations are synthesized. Thirteen focused T1/T2 rule, normalization, and return-slice tests pass after the final detector change. An earlier broader rule/return regression batch passed 25 tests. The full suite was started and 84 tests passed before it was interrupted after more than ten minutes; it was not a complete-suite run. The latest full pinned-tree replay succeeds with 114 artifacts, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations. Whole-form XFA read/fill and executable tax validation remain unsupported.

### Complete mapped T1 appearance gate (2026-10-10)

The T1 selected Ontario 2025 return now has the same independent PDF.js gate as T2 for its entire writable semantic slice. The test fills all 256 writable values in each language, verifies runtime readback, and checks 260 rendered field/control appearances, including checkbox states and the six-option marital-status selection. The renderer batch checker now supports separately named checkbox/radio options and shared-name choice groups, rather than assuming every exclusive choice is a same-name HTML radio group. The complete bilingual T1 and T2 PDF.js tests both pass (4 language cases). This confirms the current mapped-slice appearance contract, not whole-form readiness or Adobe Reader parity; unresolved XFA controls and written-only tax rules remain outside that claim. Evidence: `tests/test_pdfjs_render.py::test_t1_all_writable_semantic_fields_render_bilingually` and `::test_t2_all_writable_semantic_fields_render_bilingually`.

### Unfiltered return read contract (2026-10-10)

Unfiltered reads of the selected T1 and T2 returns now separate semantic value rows from classified non-value controls and option children of mapped choice groups. Every raw XFA field remains accounted for: values appear in `fields`; excluded controls appear in `excluded_controls` with their reason and, for choice children, the parent semantic field. Unknown or unresolved data fields stay in `fields` and continue to make the result partial. For the selected artifacts, T1 returns 272 semantic fields and 28 exclusions per language; T2 returns 318 semantic fields and 66 exclusions. Because the read value/exclusion semantics changed, read results now use contract version 2; other successful command envelopes and failures remain version 1. Static geometry-only read evidence also conforms to this schema without inventing widget IDs. Focused read-contract/T1/T2 CLI tests pass (6); static-PDF/schema tests pass (7). `complete_for_selected_fields` describes the returned value set and does not assert whole-form read/fill readiness; both catalog artifacts still retain their unsupported whole-form capability state. See `specs/story-cli-contracts.md`, `tests/test_read_contract.py`, `tests/test_cli_runtime.py`, and `tests/test_t1_t2203_printed_inventory.py`.

### Bilingual T2 attachment rules from field labels (2026-10-10)

The T2 XFA audit found no unclassified non-excluded value fields in the current return: all 318 value rows have candidate semantic bindings, while 66 option/control nodes are separately accounted for. A remaining rule gap was that many yes-answer directions existed only inside accessible field labels. Ingestion now creates source-backed `conditional_document_attachment` rules for explicit “Yes/Oui” attachment clauses, links each rule to its boolean condition field and each mentioned schedule or CRA form, retains the localized source label/path/hash/page, and keeps the logic `written_only`. Numeric schedule alternatives such as 33, 34, or 35 are preserved as separate candidate targets while the original wording retains their alternative semantics. The bilingual regression covers lines 070–072, 150, 166, 167, 232, and 233; line 255 remains English-only because its French label does not state the affirmative attachment condition, so no French rule is synthesized. The latest pinned-tree replay stores 67 English and 66 French field-linked attachment rules for the selected T2 edition; non-catalogued target forms remain unresolved candidates. Replay of all 114 artifacts passes with integrity `ok` and zero foreign-key violations. The focused rule/dependency suite passes (11 tests). See `tests/test_t2_rule_localizations.py` and `tests/test_document_dependencies.py`.

### Bilingual document directions from return labels (2026-10-10)

The T1 Ontario return now records explicit label directions to Schedule 7, Schedule 15, and the Ontario Form 428 as bilingual written-only document rules linked to their semantic source fields and catalog candidate targets. A receipts-only direction is retained as a supporting-document instruction without inventing a CRA form target. T2 return labels also preserve conditional directions for Schedule 97 (line 081) and Schedule 5 (line 750) in both languages, with the source condition and target linked to each field. French condition detection handles the elided “S'il…” construction and avoids treating “même si” as a condition. Fresh-ingestion T1/T2 rule and dependency tests pass (14), as do the T2 ingestion regressions (8). The full offline replay succeeds for 114 artifacts across 57 forms and 14 guide sections; the rebuilt catalog has SQLite integrity `ok` and zero foreign-key violations. It contains 47 bilingual T1 document-instruction rules plus one receipts instruction per language, and 69 English / 68 French conditional document rules for T2 (including the previously counted 67/66 attachment rules). These are source-backed written instructions, not executable applicability or tax logic. See `tests/test_t1_document_rules.py`, `tests/test_t2_rule_localizations.py`, and `tests/test_document_dependencies.py`.

Nested accessible labels on T1 choice options now resolve to the nearest mapped semantic ancestor for rule targets while keeping the exact option path as source evidence. This links the line 26600 “If yes / Si oui” Form T1135 instruction to the normalized bilingual enum and records its relationship as `condition_field`; it previously existed only as an unlinked option-path instruction. Regression coverage verifies target field, form, condition, language, and source path. The expanded rule/dependency suite passes (15 tests), T2 ingestion passes (8), and the full 114-artifact replay remains clean (`integrity_check: ok`, zero foreign-key violations). See `tests/test_t1_document_rules.py`, `cra_forms/ingest.py`, and `build/catalog.sqlite`.

### T1135 supporting-input acquisition (2026-10-10)

The T1 line 26600 target is now an ingested bilingual form dependency. Official CRA landing-page snapshots expose an accessible fillable 2023 edition in English and French; manifests pin both URLs and checksums, and their purpose remains unresolved because the form pages provide no specific purpose statement. The PDFs contain 145 raw XFA field instances per language but no AcroForm fields, widgets, or page text spans. Exact dataset-path normalization exposes eight reporting-entity and taxation-period fields (city, street number, street, province or territory, postal code, country code, and period dates), 14 row-1 text/amount cells, seven country-code choices across the foreign-property tables, the three Part A top-country selectors, the functional currency code, and seven property-type checkboxes. Text/amount fields require an exact structural path, unique dataset binding, localized row label, and supported value type. Country choices become fillable only after PDF.js-rendered labels and values match the extracted XFA choices in exact order. The property checkboxes write XFA state `1` for true and default state `0` for false; unknown third state `2` remains unsupported on read. Bilingual public-CLI tests fill/read back all 48 semantic candidates, with dates retained as ISO strings and serialized as compact `YYYYMMDD` raw values. The XFA writer preserves `/NeedsRendering` and `/Lang`, allowing PDF.js to recognize and render generated pure-XFA output. The renderer targets fields by localized accessible label, normalizing whitespace while retaining source labels as evidence; the previously run bilingual appearance/geometry tests cover the original 40 fields; the expanded opt-in geometry test now includes eight certification/contact fields, but their rendered checks remain unverified in this container because Chromium cannot load `libatk-1.0.so.0`. The current source-tree replay has zero T1135 geometry records until artifact-pinned renderer reports are imported. Source-tree replay preserves geometry when the exact source artifact and field instance remain. The other 97 XFA fields per language remain unresolved, so whole-form capability stays `unsupported_xfa`. Batch ingestion resolves the T1 `T1135` candidate to a catalogued form regardless of source-tree order. The pinned source inventory remains 116 artifacts across 58 forms and 14 guide sections. See `specs/t1135-ingestion.md`, `data/sources/t1135/`, `tools/pdfjs-xfa-renderer/README.md`, and `tests/test_t1135_ingest.py` / `tests/test_pdfjs_render.py`.

### T2 Schedule 55 complete candidate-slice appearance check (2026-10-10)

All 15 Schedule 55 semantic candidates now pass bilingual package fill/readback and independent PDF.js appearance checks. The check exposed a date-mask mismatch: the supplied date remains ISO `YYYY-MM-DD` in the machine contract, but the eight-character PDF field must receive compact `YYYYMMDD`. The writer now serializes the binding value according to that source mask while preserving ISO readback. The three non-tax-data widgets remain excluded and whole-form capability remains `unsupported_xfa`. See `specs/t2-schedule55-ingestion.md` and `tests/test_t2_schedule55.py`.

### T2 Schedule 56 full candidate-slice appearance (2026-10-10)

Expanded Schedule 56's independent renderer check from its eight amount fields to all 15 semantic candidates, including its header fields and fiscal-period-end date. The larger check exposed that the exact AcroForm-only date read path returned compact `YYYYMMDD` raw text without normalizing the typed value to ISO. It now follows the same date contract as XFA-bound fields, while preserving the compact raw value and source-mask write format. PDF.js confirms all 15 values in English and French; whole-form capability remains `unsupported_xfa`. See `specs/t2-schedule56-ingestion.md` and `tests/test_t2_schedule56.py`.

### T2 Schedule 58 table appearance coverage (2026-10-10)

The opt-in Schedule 58 renderer now checks all 57 writable non-Boolean values, including the business-number/date headers and Part 3 integer day counts, while separate focused cases verify both states of the eligibility radio group. The date output follows each source mask. The 70 calculated table cells remain read-only and whole-form XFA support remains unavailable. Seven English Endnote controls are classified as informational non-tax data; coverage has no unclassified widgets in either language. See `specs/t2-schedule58-ingestion.md` and `tests/test_t2_schedule58.py`.

### T2 Schedule 97 mapped-slice appearance (2026-10-10)

Added an opt-in PDF.js batch test for all six Schedule 97 semantic fields in both languages, covering the line 200 text, line 210 yes radio, line 300 choice, corporation name, business number, and compact fiscal-period-end date. The existing package test continues to roundtrip all 11 line 300 choices; the visual gate selects and verifies one representative choice alongside every other field. A previously stale assertion that Schedule 97 had no rules was corrected after current ingestion exposed the localized line 300 condition to provide a T4A-NR copy and attach Schedule 91; the source-backed instruction remains written-only and field-linked. Whole-form support remains unavailable because six XFA fields and other unresolved controls are not normalized. See `specs/t2-schedule97-ingestion.md` and `tests/test_t2_schedule97.py`.

### Fresh bilingual catalog replay (2026-10-10)

Replayed every pinned source into a new temporary SQLite database with `ingest-tree`, then ran the aggregate `report`. The build catalogued 116 PDF artifacts across 58 form families (58 artifacts per language), 14 guide sections, and all form localizations; SQLite integrity passed with zero foreign-key violations. The report retains `discovery_completeness: not_assessed`, reports 5,542 unresolved XFA fields and 112 artifacts with unmapped PDF fields, and does not promote the `catalogued_review_required` results to read/fill readiness. This is evidence that the current offline ETL replay is reproducible, not evidence that the CRA inventory or form mapping is complete.

### T1 Schedule 3 French calculated-column alignment (2026-10-10)

The bilingual source labels for the ten Schedule 3 column-5 calculated outputs were present in French but were not producing semantic bindings because the arithmetic detector did not recognize `Colonne 2 moins colonnes 3 et 4`. The detector now recognizes numbered-column subtraction. Tests verify all ten read-only fields, localized descriptions and exact widget bindings in both languages within one SQLite catalog. A fresh replay still catalogs 116 artifacts across 58 forms and 14 guide sections with integrity `ok` and no foreign-key violations; the aggregate unresolved-XFA count fell from 5,542 to 5,532. The arithmetic remains descriptive and non-executable. See `specs/t1-schedule3-ingestion.md` and `tests/test_t1_schedule3.py`.

### T1 choice-option PDF accounting (2026-10-10)

The T1 Ontario return's 16 separate AcroForm option leaves per language (marital status, Elections Canada, foreign-property, organ-donor, and paid-preparer choices) were reported as unclassified PDF fields despite each option widget already being attached to a mapped semantic enum. Catalog coverage now classifies those leaves as `choice_option_child_of_mapped_enum` through the widget-to-binding-to-enum relationship. The bilingual catalog regression confirms all 16 are buttons and that the selected T1 artifact has zero unclassified PDF fields; existing XFA option-child accounting remains covered. The fresh full-tree replay catalogs 116 artifacts across 58 forms and 14 guide sections with SQLite integrity `ok` and zero foreign-key violations; the selected T1 English and French artifacts each report zero unclassified PDF, widget, and XFA fields. `uv run pytest tests/test_catalog_report.py tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli -q` passes (4 tests), as do `git diff --check` and Python compilation. Whole-form capability remains governed by the XFA policy. See `cra_forms/catalog.py` and `tests/test_catalog_report.py`.

### T2 Schedule 21 bilingual mapping expansion (2026-10-10)

Schedule 21 now maps its business number, corporation name, fiscal-period end, 20 row-specific country cells, page-five country/province inputs, 70 repeated Part 1–4 line/column decimal cells, six province-specific Part 5 cells, 25 calculation/ratio fields in Parts 6–9, and the provincial/territorial tax rate in both languages. English and French PDFs have differing source and AcroForm paths, so the normalizer uses path evidence and only creates bindings when each source and exact PDF path is unique. The package E2E fills and reads back all 247 candidates and checks their widget rectangles; the date is ISO-formatted in the semantic contract and compact `YYYYMMDD` in the PDF. Arithmetic labels remain localized `written_only` rules; tests verify subtraction and subtotal instructions in both languages. Coverage accounts for all 271 XFA fields as 247 value fields plus 24 non-tax controls, with zero unclassified XFA fields, widgets, or PDF fields. Whole-form read/fill remains unsupported because the adapter does not support this XFA artifact. The current full-tree replay catalogs 116 artifacts across 58 forms and 14 guide sections with SQLite integrity `ok`, zero FK violations, and 5,278 unresolved XFA fields. The opt-in PDF.js test now confirms all 247 values are visible in both languages; temporary Ubuntu runtime libraries extracted under `/tmp` enabled Chromium without system package installation, and the test expectation now accounts for compact `YYYYMMDD` rendering from ISO input. See `specs/t2-schedule21-ingestion.md`, `tests/test_t2_schedule21.py`, and `tests/test_pdfjs_render.py`.

### Bilingual T2 schedule visual checks unblocked (2026-10-10)

Using Ubuntu Chromium runtime libraries downloaded and extracted under `/tmp` (without installing system packages), the existing PDF.js checks now pass for Schedule 5 line 103, Schedule 7 line 009, and Schedule 31 line 140 in both languages (six renderer cases). These checks use each product fill path and verify the expected value is visibly rendered; package readback remains a separate assertion. The three schedule specs now record verified appearance rather than the previously documented missing `libatk` blocker. Run with `CRA_PDFJS_RENDER=1` and the renderer dependencies available. See `specs/t2-schedule5-ingestion.md`, `specs/t2-schedule7-ingestion.md`, `specs/t2-schedule31-ingestion.md`, and `tests/test_pdfjs_render.py`.

The same temporary Chromium setup also passes nine bilingual T1 renderer checks (18 cases): 5006-C line 12, ON(S2) line 11, ON(S11) line 3, ON479 line 20, ON428 line 72, ON-BEN month count, federal worksheet line 10, 5006-TC line 21, and 5006-TCA line 8. Each test fills through the catalog-backed writer and checks independent PDF.js appearance in both languages. Their form-specific specs now record the verified result; whole-form XFA capability and tax logic status are unchanged. The renderer subset passes all 18 tests. See the T1 Ontario schedule/worksheet/application specs, `specs/t1-federal-worksheet-ingestion.md`, `specs/t1-ontario-credits-ingestion.md`, `specs/t1-ontario-care-ingestion.md`, and `tests/test_pdfjs_render.py`.

### Full writable-slice T1/T2 appearance (2026-10-10)

The PDF.js full-slice tests now pass for the Ontario T1 return's 256 writable candidates and the T2 return's 317 writable candidates, in both English and French. Each case generates values through the catalog-backed fill path, checks package readback, and independently verifies every mapped writable value's visible rendering. The CLI still reports appearance as unverified because it does not invoke the renderer; this is separate field-level appearance evidence and does not establish Adobe Reader parity or whole-form XFA support. The two focused return tests pass (4 cases). The existing Schedule 8 selected-input renderer also passes in both languages; its bilingual package regression now explicitly expects both calculation and conditional instructions on line 63 (21 written-only targets). See `specs/story-t1-main-return.md`, `specs/story-t2-bilingual-edition.md`, `specs/t1-schedule8-ingestion.md`, and `tests/test_pdfjs_render.py` / `tests/test_t1_schedule8.py`.

### T2 Schedule 20 Regulation 808 table normalization (2026-10-10)

Schedule 20's page-four table had 54 repeated cells labeled only as `Cell1`–`Cell6` in XFA, leaving them outside the 51-field candidate slice. The new form-specific normalizer aligns the exact nine-row XFA/PDF paths with CRA's bilingual column A–F headings, types column A as a date and B–F as decimals, and uses field-key IDs with row occurrences 0–8. It preserves column A's unique dataset binding and records B–F as AcroForm-only because their source bind is explicitly absent. Both languages now package-roundtrip all 105 candidates, including after a repeated ingest; coverage improves to 105 normalized widgets and 105 normalized XFA fields, while 75 unclassified widgets / PDF fields and 72 unclassified XFA fields remain. PDF.js independently confirms all 54 table values are visible in both languages. Schedule 20 tests pass (2), renderer cases pass (2), and adjacent Schedule 21/rule-localization regressions pass (5). Whole-form XFA support remains unavailable. See `specs/t2-schedule20-ingestion.md`, `tests/test_t2_schedule20.py`, and `tests/test_pdfjs_render.py`.

### T2 Schedule 20 identity header fields (2026-10-10)

The bilingual Schedule 20 pass now also maps corporation name, business number, and tax year-end. It requires the exact XFA paths, unique dataset candidates, exact PDF paths, source labels, and the eight-digit date picture; the date is exposed as ISO `YYYY-MM-DD` while PDF.js verifies compact `YYYYMMDD` rendering. The package regression fills and reads back all 108 mapped candidates in both languages and confirms replay idempotency. Coverage rises to 108 normalized widgets and XFA fields, with 79 widgets unmapped (72 unclassified tax-data widgets) and 73 XFA fields unresolved. PDF.js verifies the 54 table cells plus all three header values in both languages (2 cases). Whole-form XFA support remains unavailable. See `specs/t2-schedule20-ingestion.md`, `tests/test_t2_schedule20.py`, and `tests/test_pdfjs_render.py`.

### T2 Schedule 20 repeated line and amount occurrences (2026-10-10)

The bilingual normalizer now preserves 23 repeated line and amount fields whose accessible labels explicitly number occurrences (`Instance` / `Cas`). It only accepts duplicate printed-identifier groups with explicit no-bind XFA state, a unique exact AcroForm path, and exactly one widget. The package test fills and reads back all 131 Schedule 20 semantic candidates in both languages after replay; coverage accounts for 131 widgets/XFA fields, leaving 56 widgets unmapped and 50 XFA fields unresolved. PDF.js confirms all mapped fields visible for each increment. Whole-form XFA support remains unavailable. See `specs/t2-schedule20-ingestion.md`, `tests/test_t2_schedule20.py`, and `tests/test_pdfjs_render.py`.

### T2 Schedule 20 Regulation 808 columns G–K (2026-10-10)



The five remaining columns in the nine-row Regulation 808 table are now mapped from the official bilingual printed headings. The normalizer requires all 45 exact XFA row/cell paths, decimal types, explicit no-bind declarations, unique AcroForm field paths, and one widget per cell; localized descriptions retain each column heading and row occurrence. Both language package tests fill and read back all 176 mapped fields, with replay and SQLite foreign-key checks. Coverage accounts for 176 widgets/XFA fields and leaves 11 unmapped widgets, all clear-data, help, or footnote controls; five button-type XFA controls remain unresolved from value extraction. PDF.js verifies all 176 mapped values are visible in both languages. Whole-form XFA support remains unavailable. See `specs/t2-schedule20-ingestion.md`, `tests/test_t2_schedule20.py`, and `tests/test_pdfjs_render.py`.

### Help-button accounting (2026-10-10)

The catalog now classifies accessible field names beginning with `Help` as non-tax help controls. A Schedule 20 regression verifies all four Help widgets and their shared XFA template path per language artifact receive the explicit `help_button_not_tax_data` status. Together with the Schedule 20 table mapping, the fresh source-tree replay reports zero unclassified widgets, PDF fields, or XFA fields for either language while retaining the eleven controls in the unmapped list and keeping the form `unsupported_xfa`. See `cra_forms/catalog.py`, `tests/test_catalog_report.py`, and `tests/test_t2_schedule20.py`.

### T2 Schedule 20 destination-line evidence (2026-10-10)

Schedule 20 line 126 instructs filers to enter its amount on T2 line 728. Ingestion stores this exact bilingual relation as `writes_to`, including source path, language, and evidence text; `describe` exposes the language so an agent can inspect the localized assertion. The package regression reads a supplied completed Schedule 20, copies line 126 into the selected T2 edition's line 728, generates both PDFs, and checks source and destination readbacks. The transfer copies caller-supplied data; no amount or tax calculation is executed. See `cra_forms/ingest.py`, `cra_forms/catalog.py`, and `tests/test_t2_schedule20.py`.

The fresh pinned-tree replay confirms that both localized references are retained even though the source schedule may be ingested before the T2 destination: the 116-artifact catalog passes SQLite integrity and foreign-key checks, and `describe` exposes the English and French evidence with their respective language tags. The focused Schedule 20, Schedule 21, and catalog-report regressions pass (8 tests).

The Schedule 20 package regression also tries to send line 126 to the valid T2 line 784 field; package validation rejects the unsourced destination before producing a return PDF in either language. The bilingual Schedule 20 suite passes (3 tests).

Package output collision checks now include completed supporting-document PDFs as well as blank return/schedule templates. A T1 package that names its completed T4 input as the output path is rejected before reading or writing, and the original T4 bytes remain unchanged. The package suite also reconfirms that the exact French T4 Box 52 Slip 1 path roundtrips while the protected mismatched Slip 2 copies remain unbound; all 19 `tests/test_package_fill.py` tests pass.

### T1 Schedule 2 direct destination transfer

The bilingual Schedule 2 line 13 accessible labels explicitly direct the calculated amount to T1 line 32600. Ingestion now records this as a localized `writes_to` field reference. The package E2E builds a completed Schedule 2 input with a caller-supplied line 13 amount, reads it, transfers it into line 32600, and verifies the generated T1 value in both languages; Schedule 2 line 13 remains read-only and its formula is not executed. The focused bilingual package cases pass (2 tests).

`fill-package` result contract version 2 now returns the exact localized catalog assertion used to authorize each transfer, including the assertion artifact hash, language, relationship, evidence text, assertion path or static field ID, and printed identifiers/types. Schema validation covers supporting-field `supported_by`, Schedule 20 and Schedule 2 `writes_to`, and static T2203 `writes_to` transfers. The package result schema and its CLI copy remain synchronized.

### T2203 Part 1 printed allocation table

The standard-print T2203 extractor now maps all 28 Part 1 amount cells on page 3 in both official languages. It requires the expected bilingual section and column headings, all 14 unique row codes and localized jurisdiction labels, two adjacent vector-bounded cells per row, and a unique dollars/cents divider in each cell. Two localized `written_only` allocation instructions link the corresponding 14 input cells without calculating allocations. Static overlay now sizes text to fit short printed table cells; bilingual tests fill and read back all 28 values and check visible dollars/cents placement. The complete T2203 remains a 106-page review-required print-only artifact with only a small mapped slice. The focused T2203 inventory suite passes (8 tests). See `cra_forms/static_layout.py`, `cra_forms/static_runtime.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.

### T2203 Part 2 federal surtax and Quebec abatement inputs

The bilingual static layout extractor now maps Part 2's ten entered values: eight amount fields and percentage inputs on lines 7 and 12. It verifies localized Part 2 headings and source descriptions, each printed line number, amount-cell cents dividers, and the percentage symbols; printed rates on lines 9 and 14 stay constants. Six bilingual `written_only` rules preserve the two maximum-of choices and four multiplication directions. Repeated printed line numbers now have occurrence-specific IDs across Parts 2 and 5, so the Part 5 line 13 transfer still resolves to the correct page. Static read/fill supports numeric percentage inputs and preserves their printed percent symbols. The bilingual Part 2 roundtrip verifies all ten values and their visible placement; whole-form capability remains `structure_only`. See `cra_forms/static_layout.py`, `cra_forms/static_runtime.py`, `data/sources/t1-t2203/*.manifest.json`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.

### T2203 Part 3 worksheet rows

The printed Part 3 grid maps 16 worksheet rows across all three jurisdiction columns plus four Newfoundland-only rows (52 bilingual amount fields), and now extracts line 58229 as an integer month count plus line 58230 as two PE/NS integer amount inputs from the localized labels, plus signs, and cell rules. Extraction verifies the localized row text and column heading, row-code anchors, vector boundaries, and cents dividers, and excludes printed plus signs from overlay geometry. Bilingual tests fill, read back, and check visible whole-dollar/cents placement for all 52 cells. The three new integer inputs fill and read back bilingually, reject fractional values, and appear within their inferred cells. A localized written-only rule links the month count to the two amount fields without calculating them. The extractor also maps the line 58360 NL/PE/NS amount cells with their separate maximum descriptions, the PE-only line 58365 children's wellness credit, and line 58500 teacher supplies. All five bilingual exception-row amounts fill/read back with their dollar/cents placement checked. The three final non-refundable credit totals (lines 57890, 57900, and 57910) now have bilingual value geometry, localized line B plus line C descriptions, and fill/readback/appearance tests. Nine lettered A/B/C values are mapped across jurisdictions, along with six subtotal and Schedule 9 input amount cells used in the printed rate calculations. Twelve bilingual written-only rules preserve A-to-C copying, B+C-to-D addition, and the A/B multiplications by their printed jurisdiction rates without executing tax logic. The preceding page adds 30 Saskatchewan/Alberta/British Columbia worksheet cells across ten standard rows, 17 province-specific special-row cells, and 18 additional inputs, including dependant net income line 56120, integer child count, bilingual ME/FM alignment and the Saskatchewan Schedule 9 line 13 cell; the page 10 calculation block adds 17 fields and nine localized written-only rules for printed rate formulas and final-credit sums. Together the reviewed candidates extend the static T2203 slice to 218 fields per language; the rest of the 106-page form remains unmapped and `structure_only`. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.

### T2203 western subtotal outputs (2026-10-10)

Page 9 now adds six localized worksheet-result candidates for the Saskatchewan, Alberta, and British Columbia S11MJ subtotals and final subtotals. Their bilingual amount boxes use jurisdiction-specific printed boundaries, including the taller final row and its distinct Saskatchewan top boundary. Six `written_only` rules retain localized addition directions with linked inputs and outputs; no arithmetic is executed. The bilingual integration tests verify catalog targets, exact fill/readback, and visible dollars/cents placement. The static T2203 slice now contains 218 candidates per language. The focused subtotal roundtrip passes in English and French, and the full 30-test T2203 file passes. A clean catalog replay reports 116 bilingual artifacts across 58 forms, 14 guide sections, SQLite integrity `ok`, zero foreign-key violations, and six subtotal candidates per language; `build/catalog-report.json` is refreshed.

### T2203 rate-base fields and deterministic static reingestion (2026-10-10)

Part 3 now extracts the six localized subtotal and Schedule 9 line 14 amount cells used to calculate A and B, verifies their printed jurisdiction rates and value-cell bounds, and links each input to its corresponding A/B output with a bilingual `written_only` rule. Bilingual roundtrips verify the six NL/PE/NS rate bases, nine A/B/C values, three NL/PE/NS totals, all 17 western-block fields, 17 western special-row cells, and the 18 additional western inputs (including line 56120 dependant net income and the integer child count) by readback and visible placement. The bilingual line 58209 × $7,704 → 58210 direction is retained as a written-only rule with input/output field targets. Static-PDF reingestion now replaces artifact-scoped field candidates, source references, and rule-target links before loading the freshly extracted records, so candidates removed by a newer heuristic do not survive in a reused catalog. A regression seeds an obsolete line 7 candidate and confirms replay returns to 218 fields per language. The expanded T2203 test file now passes all 30 tests, including the bilingual page 9 subtotal roundtrip, in 12 minutes 7 seconds. The earlier broad assertions have been scoped to their intended page/extractor. The additional-input test verifies the localized child-count rule targets and dependant-income amount. A clean pinned-source replay now produces 116 artifacts across 58 forms, 14 guide sections, SQLite integrity `ok`, zero foreign-key violations, and 218 T2203 static candidates per language. See `cra_forms/ingest.py`, `cra_forms/static_layout.py`, `tests/test_t1_t2203_printed_inventory.py`, and `build/catalog.sqlite`.

### T5 mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js test now fills and independently verifies all 23 mapped first-slip T5 fields in English and French. It checks exact product readback before validating each widget's rendered value, covering 14 fixed boxes, the payer/recipient/year fields, and all three repeated other-information code/amount pairs. The focused renderer test passes in both languages with PDF.js; T5 remains a partial candidate slice and the protected duplicate slips are not treated as additional income records. See `tests/test_pdfjs_render.py::test_t5_all_mapped_input_candidates_render_bilingually` and `specs/t1-t5-input.md`.

### T3 mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js test now fills and independently verifies all 33 mapped first-slip T3 fields in English and French. It checks exact readback before validating each source widget, including fixed boxes, leading-zero identifiers, trust identity/year fields, and six repeated other-information code/amount rows. The focused renderer test passes in both languages. This verifies the mapped slice only; duplicate slip copies and whole-form XFA readiness remain outside the supported claim. See `tests/test_pdfjs_render.py::test_t3_all_mapped_input_candidates_render_bilingually` and `specs/t1-t3-input.md`.

### T4A mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js batch test now fills and independently verifies all 39 mappable non-enum T4A fields in English and French, with exact readback before rendering. This includes the twelve repeated code/amount rows, six identity fields, and the recipient account identifier subject to its source 15-character format. Box 015 remains excluded because its saved choice values lack labels. Both language renderer cases pass; protected duplicate copies and whole-form XFA readiness remain outside the claim. See `tests/test_pdfjs_render.py::test_t4a_all_mappable_non_enum_fields_render_bilingually` and `specs/t4a-slip-ingestion.md`.

### T4FHSA mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js batch test independently verifies visible output for all 21 mapped T4FHSA first-slip fields in English and French, with exact product readback before rendering. It covers all 16 box candidates, box 18’s contribution amount, and the five identity fields. Both renderer cases and the bilingual package suite (2 tests) pass, including localized `supported_by` provenance in the transfer result and rejection of the unsupported box 32/34 aggregation. Remaining controls and whole-form XFA support remain unresolved. See `tests/test_pdfjs_render.py::test_t4fhsa_all_mapped_input_candidates_render_bilingually`, `tests/test_t4fhsa_package_input.py`, and `specs/t4fhsa-input.md`.

### T4RSP mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js batch test now independently verifies visible output for all 18 mapped T4RSP boxes in English and French, with exact readback before rendering. The slice includes 15 decimal/text values and the three account identifiers, retaining leading zeroes and enforcing the mixed digit/letter box 61 mask. Both renderer cases pass; the whole form remains unsupported XFA and the T1 line 12900 total remains caller-supplied. See `tests/test_pdfjs_render.py::test_t4rsp_all_mapped_boxes_render_bilingually` and `specs/t1-t4rsp-input.md`.

### T1 Schedule 15 mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js batch test now verifies visible rendering for all 63 writable Schedule 15 fields in both languages, including repeated line occurrences and both Boolean controls, after exact readback. The three calculated fields remain read-only and are excluded. Both renderer cases pass; unresolved controls and whole-form XFA support remain open. See `tests/test_pdfjs_render.py::test_t1_schedule15_all_writable_fields_render_bilingually` and `specs/t1-schedule15-ingestion.md`.

### T1 Schedule 11 mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js test now checks rendered output for all 31 mapped Schedule 11 fields in both languages after exact readback, including both line 14 occurrences and the true Boolean state. Both renderer cases pass. The existing bilingual package suite passes all 3 tests. The three control widgets remain outside the mapped slice, and whole-form XFA support remains unresolved. See `tests/test_pdfjs_render.py::test_t1_schedule11_all_writable_fields_render_bilingually` and `specs/t1-schedule11-ingestion.md`.

### T1 Schedule 8 full mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js test now fills and checks every mapped Schedule 8 candidate (175 English / 183 French) in English and French, including the two month-election text fields. It asserts exact readback before validating every rendered widget against the pinned source PDF. Both language cases pass. The package path now includes all 175 English / 183 French Schedule 8 candidates alongside the T1 return; neither test makes a tax-reportability or applicability decision. Whole-form XFA support remains unresolved. See `tests/test_t1_schedule8.py::test_t1_schedule8_all_mapped_fields_render_bilingually` and `specs/t1-schedule8-ingestion.md`.

### T1 Schedule 7 full mapped-slice appearance gate (2026-10-10)

The opt-in PDF.js batch test now verifies all 31 mapped Schedule 7 fields in both languages after exact readback. It covers the 29 decimal inputs and both Boolean values, including the unchecked line 26400 state. Both renderer cases pass, and the Schedule 7 package suite passes all 3 tests. Five clear-data/informational controls remain outside the mapped slice, and whole-form XFA support remains unavailable. See `tests/test_pdfjs_render.py::test_t1_schedule7_all_mapped_fields_render_bilingually` and `specs/t1-schedule7-ingestion.md`.


### T1 Schedule 6 full writable-slice appearance gate (2026-10-10)

The existing bilingual package E2E fills and reads back all 63 writable Schedule 6 candidates, including its 22 Part A/B chart cells and six yes/no groups. The PDF.js gate now independently checks all 63 values and selected yes/no widgets in each language after exact readback. Both renderer cases pass. The remaining eight widgets are help/clear-data controls; candidate bindings are AcroForm-only and the schedule remains whole-form `unsupported_xfa`. See `tests/test_pdfjs_render.py::test_t1_schedule6_all_writable_candidates_render_bilingually` and `specs/t1-schedule6-ingestion.md`.


### T1 Schedule 5 complete supported-input appearance gate (2026-10-10)

The bilingual Schedule 5 package test already fills and reads back all 23 supported inputs. An independent PDF.js test now verifies every one of those values in English and French, including both selection states for the spouse status, eligible-dependant status-change checkbox, and infirmity radio group. Both renderer cases pass. Calculated rows remain read-only, the SIN candidate is outside the supported input set, 11 action/information buttons are excluded, and whole-form XFA capability remains unsupported. See `tests/test_pdfjs_render.py::test_t1_schedule5_all_writable_candidates_render_bilingually` and `specs/t1-schedule5-ingestion.md`.


### T1 Schedule 12 full writable-slice appearance gate (2026-10-10)

The existing bilingual package path fills and reads all 83 writable Schedule 12 fields, including all 75 row-specific receipt-table cells. PDF.js now independently checks every value in both languages after exact readback, covering date, vendor, GST/HST number, description, and amount columns. Both renderer cases and both package cases pass. The three unresolved widgets remain outside this mapped slice; whole-form XFA capability remains unsupported and no renovation-credit calculations are executed. See `tests/test_pdfjs_render.py::test_t1_schedule12_all_writable_candidates_render_bilingually` and `specs/t1-schedule12-ingestion.md`.


### T1 Schedule 3 complete property-table appearance gate (2026-10-10)

The bilingual package test already fills and reads back all 40 taxpayer-entered cells across Schedule 3's ten property rows. An independent PDF.js batch test now confirms every year and amount is visible in each language after exact readback. Both renderer cases pass. Focused renderer tests continue to cover the three principal-residence choices, the 17905 yes/no control, and simultaneous life-event selections; the mapped table contains fixed template rows and does not support arbitrary added transactions. Whole-form XFA capability remains unsupported. See `tests/test_pdfjs_render.py::test_t1_5000_s3_all_transaction_inputs_render_bilingually` and `specs/t1-schedule3-ingestion.md`.


### T2 Schedule 2 full candidate appearance gate (2026-10-10)

All 114 bilingual Schedule 2 candidates already pass package fill/readback. The new independent PDF.js batch gate verifies every amount, carryforward date, identifier, and corporation field in English and French. Both renderer cases pass, including the distinct source formats: carryforward dates display in ISO form and the fiscal-period-end header displays compact `YYYYMMDD`. Nine action/note widgets remain excluded, and whole-form XFA capability remains unsupported. See `tests/test_pdfjs_render.py::test_t2_schedule2_all_candidates_render_bilingually` and `specs/t2-schedule2-ingestion.md`.


### T2 Schedule 4 full package-input appearance gate (2026-10-10)

The bilingual package path fills and reads back every supplied Schedule 4 value. The independent PDF.js batch gate now checks all 246 caller-supplied fields in English and all 245 in French, including the repeated Part 1–5 amounts, all 88 Part 6 cells, all 105 Part 7 cells, ten origin dates, line 130, and the line 190 election. This includes all segmented account-number widgets. Both language cases pass, as do the two Schedule 4 regression tests. Whole-schedule XFA support remains unsupported; no line 331 transfer or loss calculation is executed. See `tests/test_pdfjs_render.py::test_t2_schedule4_all_package_inputs_render_bilingually` and `specs/t2-schedule4-ingestion.md`.


### T2 Schedule 125 full writable-field appearance audit (2026-10-11)

The package test roundtrips all 314 writable candidates in English and French. The new PDF.js batch test checks all 314 controls, validating the template's existing line 0003 sequence value (`01`) as the baseline and changing it to `12` alongside 313 other changed values. This exposed that PDF.js preferred the stale XFA default despite exact AcroForm readback. The native AcroForm writer now sets `/NeedAppearances`; both bilingual appearance cases and package cases pass with the changed sequence number visible. See `tests/test_pdfjs_render.py::test_t2_schedule125_all_writable_fields_render_bilingually`, `tests/test_package_fill.py::test_t2_package_generates_return_and_all_schedule125_writable_fields`, and `specs/t2-schedule125-ingestion.md`.


### T2 Schedule 18 full candidate appearance gate (2026-10-11)

The bilingual package test already roundtrips all 53 Schedule 18 decimal candidates alongside the T2 return. The new PDF.js batch test checks all 53 rendered values in English and French after exact readback; both language cases pass. Line 101 retains blank-versus-zero coverage. The schedule's calculations, applicability, and remaining XFA fields are still unsupported. See `tests/test_pdfjs_render.py::test_t2_schedule18_all_candidates_render_bilingually` and `specs/t2-schedule18-ingestion.md`.


### T2 Schedule 43 full writable-slice appearance gate (2026-10-11)

The bilingual Schedule 43 package test roundtrips all 65 writable candidates, excluding two protected prepopulated values and the read-only line 116 area. A new PDF.js batch test independently verifies all 65 inputs in both languages after exact readback, including the line 117 radio choice, 26 amount-code and 38 line fields, and header text/date values. Both renderer cases and all three Schedule 43 regressions pass. Whole-form XFA readiness remains unsupported. See `tests/test_pdfjs_render.py::test_t2_schedule43_all_writable_candidates_render_bilingually` and `specs/t2-schedule43-ingestion.md`.

### T2 Schedule 5 mapped decimal/text package slice (2026-10-11)

Schedule 5 now has bilingual package roundtrips for all 322 candidates, including the 52 repeated provincial amount-code cells, 51 Part 1 C/E/F row cells, and corporation name, business number, and tax year-end. The 48 row formulas are retained as localized `written_only` rule text and linked to their semantic fields. The one-item XFA checkboxes are mapped only after exact row-path and native `/1`/`/Off` verification; their implicit blank state is read and written as false. PDF.js independently verifies all 322 rendered values and checkbox states in each language after exact product readback. Other XFA fields, whole-form support, and tax calculations remain unsupported. See `tests/test_t2_schedule5.py::test_t2_schedule5_all_writable_candidates_roundtrip_in_package`, `tests/test_pdfjs_render.py::test_t2_schedule5_all_writable_candidates_render_bilingually`, and `specs/t2-schedule5-ingestion.md`.

After these mappings, a clean pinned-tree replay rebuilt `build/catalog.sqlite` and `build/catalog-report.json`: 116 artifacts across 58 forms, 14 guide sections, SQLite integrity `ok`, and zero foreign-key violations. Each Schedule 5 language contract has 322 semantic candidates, 16 verified checkbox bindings, 48 localized written-only formula rules, and 36 remaining XFA paths for page metadata and note/action controls. All 358 XFA fields and 349 widgets are accounted for, with zero unclassified PDF fields, widgets, or XFA fields; whole-form XFA capability remains unsupported.

### Federal Worksheet repeated dividend inputs (2026-10-11)

The bilingual Federal Worksheet normalizer now maps both occurrences of lines 13 and 16 and the single line 17 output, adding five exact-path AcroForm candidates per language. It validates each occurrence against localized `Instance` / `Cas` labels and the PDF path suffix, retains explicit T1 destination references for the sourced line 16 and 17 outputs, and leaves the arithmetic written-only. The existing Federal Worksheet package E2E now fills and reads back all five added values in both languages; its catalog counts are 200 English / 200 French candidates. An opt-in PDF.js test checks their rendered appearances, but this environment lacks `libatk-1.0.so.0`, so Chromium did not launch here. Whole-worksheet readiness remains unsupported. See `specs/t1-federal-worksheet-ingestion.md`, `tests/test_t1_federal_worksheet.py`, and `tests/test_pdfjs_render.py::test_t1_5000d1_dividend_repeated_instances_render_bilingually`.


### Federal Worksheet line 45200 spouse-row discrepancy (2026-10-11)

The final unresolved writable Federal Worksheet field is now mapped: English line 45200, spouse column 2, row 2. Its accessible label says line 11, while the exact XFA/PDF path says row 2; its widget is vertically aligned to the English row-2 column-1 widget and to the French row-2 counterpart. A narrow path-and-label exception accepts this source discrepancy, keeps the raw English label verbatim, and records row-2 semantics. The bilingual package test reads and fills all 20 mapped line 45200 values per language. The existing PDF.js full-slice test now includes the added English value, but cannot run in this environment because Chromium lacks `libatk-1.0.so.0`. The full worksheet remains `unsupported_xfa` due to unresolved controls and fields elsewhere. See `specs/t1-federal-worksheet-ingestion.md`, `tests/test_t1_federal_worksheet.py`, and `tests/test_pdfjs_render.py::test_t1_5000d1_line45200_mapped_fields_render_bilingually`.


### T1135 certification and representative-contact inputs (2026-10-11)

The T1135 pure-XFA contract now includes eight localized certification and representative-contact fields using exact dataset paths: date, phone, position, printed name, and the optional Other address, phone, postal code, and name. Ingestion retains the source filling instructions and validates XFA input types and date/phone/postal pictures. The amended-return checkbox is also normalized from its exact bilingual caption and unique global dataset binding; true/false roundtrips pass, while raw XFA state `2` remains unsupported. Generic XFA extraction now retains caption text as a localized label when an assist:speak label is absent. T1135 has 70 semantic candidates per language: 49 with mapped dataset paths and 21 explicitly unbound first-row amount candidates; 96 XFA fields remain unresolved. The bilingual PDF.js geometry test passes for 30 values per language, including the checkbox, and imports 60 artifact-pinned rectangles into the fixture catalog. The renderer matches visible XFA captions when controls lack ARIA labels. Chromium uses previously downloaded user-space libraries; no system packages are changed. See `specs/t1135-ingestion.md`, `tests/test_t1135_ingest.py`, and `tests/test_pdfjs_render.py::test_t1135_pure_xfa_geometry_roundtrip_bilingually`.

### Current T2 return full writable-slice appearance gate (2026-10-11)

The bilingual current T2 CLI E2E now ingests, describes, reads the blank PDF without field filters, fills all 317 writable semantic candidates, and reads the generated PDF without filters. Each read returns 318 semantic fields plus 66 classified exclusions, reconciling exactly to 384 raw XFA instances with no read issues. Both read envelopes validate against the public schema and exact value readback passes in both languages. An independent PDF.js batch test checks every writable value and control state against the blank source; both nine-page renderer cases pass. The tested slice includes amounts, identifiers, text, dates, 63 standalone checkboxes, 20 yes/no radio groups, two multi-choice radio groups, and three saved-value dropdowns. Whole-return capability remains `unsupported_xfa` because generic XFA behavior outside this verified contract is not implemented. See `tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli`, `tests/test_pdfjs_render.py::test_current_t2_all_writable_fields_render_bilingually`, and `specs/story-t2-bilingual-edition.md`.

### Ontario T1 return full writable-slice appearance gate (2026-10-11)

The bilingual current Ontario T1 CLI E2E runs ingest, describe, unfiltered blank read, fill of all 256 writable semantic candidates, and unfiltered populated read. Each read returns 272 semantic fields and 28 classified exclusions, reconciling exactly to all 300 raw XFA instances with no read issues. The independent PDF.js batch gate checks all 256 rendered values and control states per language after exact product readback; both eight-page cases pass. This includes the six enum groups without a unique `pdf_field_name_candidate`, whose native checkbox/radio widgets are located by their ordered widget names. The batch renderer deduplicates names after stripping XFA occurrence indices so repeated instances do not double-count one rendered control. Whole-return capability remains `unsupported_xfa` because generic XFA behavior outside this verified contract is not implemented. See `tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli`, `tests/test_pdfjs_render.py::test_ontario_t1_all_writable_fields_render_bilingually`, and `specs/story-t1-main-return.md`.

### T1 bilingual line 30000 calculation instruction (2026-10-11)

The written-only rule extractor now recognizes English “calculate” and French “calculer” instructions. The Ontario T1 line 30000 Federal Worksheet instruction is consequently preserved and linked to the same semantic field in both languages; bilingual ingestion tests verify the localized source text and target without running any tax calculation. See `cra_forms/ingest.py` and `tests/test_t1_identity_fields.py::test_all_typed_t1_return_candidates_roundtrip_bilingually`.

### First expanded-index T2 schedule input/output slice (2026-10-11)

T2 Schedule 130 is now the first bilingual form added from the expanded T4012 appendix-index discovery. Both official fillable PDFs are hash-pinned and ingested; each exposes 105 semantic candidates, and the first-page purpose bullet is extracted bilingually with PDF provenance. A new package test reads blank line 001 (Boolean) and line 027 (decimal), fills both, and verifies exact readback and localized widget geometry in each language. The pinned-tree replay now builds 118 artifacts across 59 forms, including both Schedule 130 editions, with SQLite integrity `ok` and zero foreign-key violations. An optional PDF.js test covers the selected checkbox and amount in both languages, but Chromium cannot launch in this environment because `libatk-1.0.so.0` is missing. The 14-page artifacts each contain about 500 XFA fields and remain `unsupported_xfa`; this is a verified selected-field slice, not whole-schedule completion or a tax-validation claim. See `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, `tests/test_pdfjs_render.py::test_t2sch130_boolean_and_amount_render_bilingually`, and `specs/t2-schedule130-ingestion.md`.

### T2 Schedule 12 full mapped decimal slice (2026-10-11)

Schedule 12 (2026 edition) is now sourced through the expanded bilingual appendix index and its manifest bridge. Ingestion extracts 110 semantic decimal candidates per language with localized purpose provenance and exact widget geometry. The bilingual integration test reads every candidate blank, fills all 110 values, and reads them back exactly; all candidate writes pass runtime readback. An optional PDF.js batch test covers visible appearance for all 110 fields in each language, but Chromium is currently unavailable because `libatk-1.0.so.0` is missing. The latest pinned-tree replay contains 120 artifacts across 60 forms, with SQLite integrity `ok` and zero foreign-key violations. The remaining raw XFA fields keep whole-form capability unsupported. See `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 8 repeated CCA table (2026-10-11)

The current bilingual Schedule 8 PDFs expose 22 column headings split across three XFA table fragments and eight fixed rows. Template heading extraction joins each localized heading and optional printed line number to its matching row-cell path, producing 176 typed table candidates; the mapper also normalizes corporation name, business number, and year-end date headers as named semantic fields. The year-end date keeps its exact XFA dataset path and a verified bilingual PDF alias, including the French parent-group field hierarchy. Together with the line 101 choice and three summary fields, the semantic slice has 183 candidates. The integration test reads, fills, and reads back all 183 candidates in both languages; written-only arithmetic instructions remain bilingual. PDF.js appearance checks pass for all 182 non-Boolean candidates and the line 101 radio choice in both languages, using temporary user-space Ubuntu libraries. The remaining non-tax XFA controls and page metadata keep whole-form readiness unsupported. See `cra_forms/ingest.py`, `cra_forms/runtime.py`, `cra_forms/xfa_runtime.py`, `tests/test_t2_schedule8.py`, `tests/test_pdfjs_render.py::test_t2sch8_all_nonboolean_candidates_render_bilingually`, and `specs/t2-schedule8-ingestion.md`.


### T1 Schedule 8 Part 2 limit inputs (2026-10-11)

Schedule 8 now adds the five Part 2 lettered limit/period inputs (A–E) per language. The mapper requires exact XFA template/PDF path agreement, a decimal source type, explicit no-bind status, and the localized Part 2 line label before creating AcroForm-only bindings. Package input/readback coverage now includes these fields alongside selected Schedule 8 fields; the full appearance gate covers 175 English / 183 French candidates. Each language artifact now has 156 unclassified widgets and 159 unresolved XFA fields; whole-form `unsupported_xfa` remains. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.


### T1 Schedule 8 Part 3 exact-path inputs (2026-10-11)

Schedule 8 now maps 25 additional Part 3 decimal controls per language. The mapper requires the printed identifier, path line number, localized “Part 3 / Partie 3” label, explicit XFA no-bind status, and unique exact PDF path to agree. Repeated lines 2, 4, 19, and 23 use localized Instance/Cas labels to assign bilingual occurrences, even where PDF path suffixes differ. Package readback covers the added controls, and line 10's source calculation instruction remains written-only and attached to its field. The artifact now has 68 semantic candidates per language; full PDF.js appearance checks cover all 68. Whole-form support remains `unsupported_xfa`. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.


### T1 Schedule 8 Part 3a and 3b continuation inputs (2026-10-11)

The exact-path Part 3 mapper now includes 13 additional decimal fields on lines 25–36 in Parts 3a/3b, including both occurrences of line 32. It requires the exact page/section/line path, matching printed identifier, localized Part 3a/3b line label, explicit no-bind status, and unique PDF path. The bilingual package test reads and fills the added values; PDF.js checks every mapped Schedule 8 value. Total mapped candidates are 81 per language, while whole-form support remains unsupported. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.


### T1 Schedule 8 Part 3b continuation (2026-10-11)

Fourteen more decimal controls on lines 37–48 now map in both languages. The continued-page mapping keeps only fields whose page/section/line path, printed identifier, localized label, and unique PDF field path agree. This includes both occurrences of lines 39 and 47. The French line 43 label omits “b” in “Partie 3b”; its printed line and exact continued-section path still agree, so the localized source wording is retained without alteration. Package readback and the 95-field bilingual appearance gate cover these mappings. Schedule 8 still has unresolved widgets and is not whole-form ready. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.


### T1 Schedule 8 Part 4 inputs (2026-10-11)

Eleven Part 4 decimal controls now map bilingually, covering direct lines 1 and 3–9, both occurrences of lines 4 and 6, and the line 50373 employment-election amount. Exact localized labels, printed identifiers, AcroForm paths, and explicit XFA no-bind evidence are required. The current schema requires one occurrence index per printed identifier across the form; Part 4 therefore uses occurrence indexes after earlier sections that share line numbers, while source path and description retain section context. The package roundtrip includes all eleven controls; candidate totals are 106 per language and whole-form support remains unsupported. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.


### T1 Schedule 8 Part 5 exact-path fields (2026-10-11)

Part 5 now adds 56 English and 64 French decimal candidates. Exact XFA path, decimal source type, printed line, localized Part 5 label, explicit no-bind status, and unique PDF field path must agree. Occurrence indexes continue across sections that repeat printed numbers so semantic IDs stay unique under the current schema. Eight French fields have no matching English path/printed-label candidate and are retained as French-only records without invented English localization. The bilingual package test fills and reads back the entire mapped contract: 162 English or 170 French candidates. PDF.js checks the visible value for every candidate in both templates. Whole-form support remains `unsupported_xfa`. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.


### T1 Schedule 8 Part 4 continuation inputs (2026-10-11)

Thirteen additional Part 4 continuation controls now map in each language, including the repeated line 13 amounts and copied source-line values on lines 10, 11, 12, and 15. The mapper checks exact PDF paths, localized labels, source line identifiers, unique widgets, and explicit no-bind status. Where multiple continuation controls cite the same printed source line, the form-wide occurrence index distinguishes the separate controls while their source paths retain destination context. Package fill/readback covers all 175 English / 183 French candidates; the full PDF.js appearance gate verifies each mapped value. Whole-form support remains `unsupported_xfa`. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.

### T1 Schedule 8 Part 3 copied amounts (2026-10-11)

Four previously unclassified Part 3 amount widgets now map bilingually: two occurrences copied from line 7, one copied from line 8, and one copied from line 4. The mapper requires decimal XFA input type, the explicit localized “Amount from line”/“Montant de la ligne” label, matching source-line identifier, explicit no-bind status, and a unique exact AcroForm path. Instance/Cas labels and form-wide occurrence ordering keep these source amounts distinct from destination lines and other occurrences. The package test now fills and reads all 179 English / 187 French Schedule 8 candidates; the full PDF.js appearance test checks the added values with the whole mapped slice. Whole-form XFA support remains unavailable. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.

### T1 Schedule 8 Part 5 copied amounts (2026-10-11)

Ten additional Part 5 amount cells now map per language: copied values from lines 10, 16, 30 (two instances), 42, 24, 49, 43, 44, and 45. The final source line 45 cell has different destination paths in English and French (line 85 versus line 84), while its localized source label and source-line identifier agree; the exact artifact-specific path is retained. Localized “Amount from line”/“Montant de la ligne” labels must agree with the stored source-line identifier, decimal type, exact AcroForm path, and explicit XFA no-bind state. The two line 30 instances use their localized Instance/Cas labels and receive separate form-wide occurrences. Reingestion occurrence calculations exclude both copied-amount mapping versions, preserving stable IDs across sections. The package contract now roundtrips 189 English / 197 French candidates, and PDF.js verifies every mapped value. The report retains 10 English / 2 French unclassified widgets and 13 / 5 unresolved XFA fields; the remaining controls are not promoted without matching evidence. Whole-form XFA support remains unavailable. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.

### T1 Schedule 8 Part 5 line 50373 and Amount A (2026-10-11)

Two additional cells now map in both languages. The Part 5 employment-earnings election at printed line 50373 is assigned the next occurrence after the matching Part 4 input, using its localized caption, exact path, decimal type, and explicit XFA no-bind state. The nested “Amount A” cell is normalized as `amount_code:A` from its named XFA path and localized label rather than treating the source's line-72 reference as its printed identifier. The accessible instruction to enter the lesser of lines 72 and 73 is retained as a localized `written_only` conditional rule. Package readback and PDF.js checks include both cells. The contract now covers 191 English / 199 French candidates; the report has zero unclassified French widgets and eight unclassified English widgets. Remaining unresolved XFA fields and whole-artifact limits still prevent whole-form readiness. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.

### T1 Schedule 8 Part 5 repeated-line path reconciliation (2026-10-11)

Eight remaining English continuation-page widgets now align to the bilingual line 80, 81, 83, and 87 occurrence pairs. English XFA paths are numbered one line higher than the localized accessible line labels; each mapping requires the stored printed identifier, matching line number in the full English label, exact numbered Instance 1/2 evidence, decimal type, explicit no-bind status, and unique exact PDF path. This preserves the shared line/occurrence IDs already established by the French artifact and keeps English source paths verbatim. The package and full appearance gates now cover 199 candidates per language, and the report has zero unclassified widgets in either artifact. Three unresolved XFA fields per language remain, so whole-form read/fill is unsupported. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.

### T1 Schedule 8 unfiltered read and package extraction (2026-10-11)

The package E2E now validates the version-2 unfiltered read contract on both the blank bilingual template and the generated Schedule 8 PDF. It reconciles every raw XFA record to a semantic value or an excluded control, returning 199 value fields plus the clear-data action and two informational note nodes. The blank result reports each candidate as blank; the generated result reads all caller-supplied values back with `complete_for_selected_fields` status and validates against `read-result.schema.json`. This closes the extraction side for the mapped data slice while leaving tax validation and whole-form XFA capability explicitly unsupported. See `tests/test_t1_schedule8.py` and `specs/t1-schedule8-ingestion.md`.

### T1135 combined unfiltered extraction and fill slice (2026-10-11)

A single bilingual CLI regression now ingests Form T1135 and reads blank and populated PDFs without field filters. With renderer option evidence imported, all 49 mapped candidates fill together and read back exactly; both read envelopes validate against the public schema and remain `partial` because other XFA fields are unresolved. Twenty-one additional first-row amount fields now have bilingual semantic IDs, decimal types, exact paths and source labels, but their explicit `bind match="none"` state remains `candidate_unbound_xfa`; unfiltered reads expose `explicit_no_bind`, and fill rejects them before output creation. Reingestion preserves the 70 semantic candidates and binding rows without duplicates. The eight Boolean controls' declared default `0` reads as `false`, while empty data fields remain `blank`. A separate isolated-ingest test confirms that, without renderer evidence, the 12 dropdowns stay unwritten instead of guessing from saved values alone. The bilingual full-slice and PDF.js choice-label test passes (4 cases); the geometry/appearance, property-checkbox, and dropdown suites cover the visible outputs. Catalog replay retains 49 normalized XFA candidates and 96 unresolved fields per language; this proves the mapped T1135 slice, not whole-form readiness. See `tests/test_t1135_ingest.py::test_t1135_all_fields_extract_and_supported_slice_roundtrips_unfiltered`, `tests/test_t1135_ingest.py::test_t1135_unbound_row1_amounts_are_normalized_without_claiming_write_support`, `tests/test_pdfjs_render.py::test_t1135_country_and_currency_choice_labels_render_then_fillable`, and `specs/t1135-ingestion.md`.

### T2 Schedule 7 bilingual control accounting (2026-10-11)

The catalog now classifies suffixed English `Endnote` and French `Notes_de_fin` controls as informational non-tax fields. This resolves the final unclassified widget in the current Schedule 7 artifacts without adding non-tax controls to the semantic field set. Both language artifacts retain 235 semantic candidates, report zero unclassified widgets and 35 unresolved XFA paths. The all-fields bilingual package test reads the blank template and generated PDF without field filters, validates both read envelopes against the schema, reconciles the entire XFA inventory into 235 semantic values plus 35 exclusions, and checks every generated value in the unfiltered result. The four-test Schedule 7 suite passes. The pinned-tree replay remains integrity `ok` with zero foreign-key violations. Whole-schedule XFA read/fill remains unsupported. See `cra_forms/catalog.py::_field_accounting_reason`, `tests/test_t2_schedule7.py`, and `specs/t2-schedule7-ingestion.md`.

### T2 Schedule 3 connected-corporation table inputs (2026-10-11)

Schedule 3 line 205's five bilingual row inputs now use exact AcroForm-only bindings because their XFA templates explicitly declare no dataset binding. The localized source labels identify each row and state that `1` is entered when the payer corporation is connected; the catalog retains the source's decimal type and the five occurrences stay distinct. The bilingual package regression fills/readbacks those rows together with line 100. Other XFA paths remain unresolved and whole-schedule support stays unsupported. See `cra_forms/ingest.py::_normalize_t2_schedule3_connected_corporation_flags`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.

### T2 Schedule 3 repeated dividend amount inputs (2026-10-11)

The second Part 1 table now adds exact, bilingual AcroForm-only bindings for its source-declared unbound decimal amounts: lines 240 and 242 across five rows in both languages, plus lines 230 and 235 across five rows in French. Mappings require matching localized line/column/row labels, decimal numericEdit source types, explicit `bind match="none"`, and exactly one PDF field path/widget. English line 230 remains unmapped because each XFA path has two matching PDF field-name candidates. The bilingual package test reads back all 10 English / 20 French new amounts along with the five line 205 values and line 100 radio. After replay of all 122 artifacts, Schedule 3 reports 145 normalized widgets, 10 unclassified widgets, and 20 unresolved XFA fields in English; French reports 155 normalized, zero unclassified, and 15 unresolved. SQLite integrity is `ok` with zero foreign-key violations. The remaining Schedule 3 field queue is still open. See `cra_forms/ingest.py::_normalize_t2_schedule3_part1_dividend_amounts`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.


### T2 Schedule 3 Part 1 third-table amounts (2026-10-11)

The third Part 1 table now maps 25 repeated decimal inputs in each language across lines 250, 260, 265, 275, and 280. Each candidate requires an explicit XFA no-bind state, a localized line/column/row label match, a unique exact PDF field path, and a single text widget. Formula text on lines 265 and 275 remains sourced written evidence; the pipeline does not calculate those values. The bilingual T2 package regression fills and reads back all 25 alongside the prior Schedule 3 slices. At this increment, full replay reported 131 normalized widgets / 24 unclassified / 34 unresolved XFA fields for English and 127 / 28 / 43 for French. See `cra_forms/ingest.py::_normalize_t2_schedule3_part1_tax_amounts`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.

### T2 Schedule 3 corporation header inputs (2026-10-11)

Schedule 3 now maps business number, corporation name, and tax-year end in both languages. The business number is an identifier, the name is text, and the tax year end is a date; the compact eight-digit source masks are retained. English and French use different XFA paths, and the nested date widget requires an explicit exact PDF alias in each language. The package test fills and reads back all three headers together with the mapped Part 1 rows and line 100. At that increment, replay reported 134 normalized widgets, 21 unclassified, and 31 unresolved XFA fields in English; French had 130 normalized, 25 unclassified, and 40 unresolved. SQLite integrity remains `ok` with no FK violations. See `cra_forms/ingest.py::_normalize_t2_schedule3_header_fields`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.

### T2 Schedule 3 repeated amount-code inputs (2026-10-11)

The two each of amount codes 1H, 1K, and 2B are now normalized as six bilingual decimal inputs. The XFA labels explicitly distinguish Instance/Cas 1 and 2; each field retains its unique dataset path, exact PDF widget, and occurrence-specific ID. Package fill/readback covers both instances alongside the mapped header, line 100 choice, and Part 1 rows. No subtotal formula is executed. At that increment, the 122-artifact replay reported Schedule 3 coverage of 140 normalized / 15 unclassified / 25 unresolved fields in English and 136 / 19 / 34 in French, with database integrity `ok` and zero FK violations. See `cra_forms/ingest.py::_normalize_t2_schedule3_repeated_amount_codes`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.

### T2 Schedule 3 final totals and Part 4 amount 4A (2026-10-11)

The bilingual Schedule 3 contract now includes the Part 1 continuation total transferred to line 2E, Part 3 totals for columns Q/R, and both labeled Part 4 amount-code 4A occurrences. Source values and subtotal directions are preserved; no formulas are executed. These five fields per language have unique XFA dataset paths and exact widgets and are covered by package readback.

### T2 Schedule 3 Part 3 final rows (2026-10-11)

Lines 430 and 440 now map seven row occurrences each in English and French. Localized line, column, and row labels are validated against the exact paths and widgets. The English paths have unique XFA dataset bindings; the French paths are explicit no-bind and use exact AcroForm widgets. After full replay, English reports 145 normalized widgets / 10 unclassified / 20 unresolved, while French reports 155 / 0 / 15. The replay covers all 122 artifacts and database integrity is `ok` with zero FK violations. The remaining English unclassified paths are the unresolved line 230 aliases; whole Schedule 3 remains unsupported for read/fill. See `cra_forms/ingest.py::_normalize_t2_schedule3_final_totals_and_part4_amounts`, `cra_forms/ingest.py::_normalize_t2_schedule3_part3_final_rows`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.

### T2 Schedule 4 corporation header fields (2026-10-11)

Schedule 4 now normalizes business number as an identifier, corporation name as text, and tax-year end as a date in both languages. The compact date mask is retained; EN and FR each use a distinct nested PDF alias recorded by exact path. The package test fills/reads the headers together with its existing mapped values. Pinned-tree replay reports 342 normalized widgets / 28 unclassified / 58 unresolved XFA fields in English and 344 / 26 / 56 in French; the SQLite integrity check is `ok` with zero FK violations. Whole-form support remains unsupported. See `cra_forms/ingest.py::_normalize_t2_schedule4_header_fields`, `tests/test_t2_schedule4.py`, and `specs/t2-schedule4-ingestion.md`.


### T2 Schedule 4 header appearance verification (2026-10-11)

The Schedule 4 all-inputs PDF.js regression now includes business number, corporation name, and tax-year-end values, bringing the independently checked slice to 249 English and 248 French fields. API values retain ISO date form while the PDF displays compact `YYYYMMDD`; the gate also verifies the line 190 checkbox state. Both language cases pass. Whole-schedule XFA support remains unsupported. See `tests/test_pdfjs_render.py::test_t2_schedule4_all_package_inputs_render_bilingually` and `specs/t2-schedule4-ingestion.md`.


### T2 Schedule 4 Part 8 amount 8A inputs (2026-10-11)

The exact-path Schedule 4 no-bind normalizer now covers both taxpayer-entered Part 8 amount 8A values in each language. Each occurrence is identified by its localized Instance/Cas label, a unique template path and one exact PDF widget. Package fill/readback now covers the two added values, and the full PDF.js batch gate grows to 251 English / 250 French fields. Whole Schedule 4 remains unsupported for whole-form XFA read/fill. See `cra_forms/ingest.py::_normalize_t2_schedule4_unbound_amounts`, `tests/test_t2_schedule4.py`, and `specs/t2-schedule4-ingestion.md`.
The rebuilt 122-artifact catalog retains SQLite integrity `ok` with zero foreign-key violations and now reports 5,397 unresolved XFA fields. Schedule 4 coverage is 344 normalized / 26 unclassified / 56 unresolved in English and 346 / 24 / 54 in French.


### T2 Schedule 4 English Part 1 alias reconciliation (2026-10-11)

XFA PDF ingestion now preserves positioned text spans, and Schedule 4 resolves English amount 1F and 1G by aligning their printed amount-code spans to the unique vertically matching widget among duplicate PDF aliases. The method requires one exact label anchor, one candidate widget within two points, and an unrotated zero-origin page; ambiguous cases remain unresolved. French already had unique paths. The bilingual package roundtrip and PDF.js appearance gate cover both added English values. T2 ingestion regressions pass (8 tests); the full 122-artifact replay retains database integrity `ok` and zero foreign-key violations. The current report has 5,395 unresolved XFA fields; Schedule 4 has 346 normalized widgets / 24 unclassified / 54 unresolved in each language. See `cra_forms/ingest.py::_normalize_t2_schedule4_label_aligned_aliases`, `tests/test_t2_schedule4.py`, and `tests/test_pdfjs_render.py::test_t2_schedule4_all_package_inputs_render_bilingually`.

### T2 Schedule 3 English line 230 alias reconciliation (2026-10-11)

The five English second-table column-E line 230 inputs now resolve among duplicate `Cell2` PDF aliases. Each XFA row label specifies column E and its row; the positioned PDF text span for printed identifier 230 selects the unique widget containing its horizontal center. This evidence check requires one printed anchor and an unrotated zero-origin page. French already had unique paths. The bilingual package roundtrip and PDF.js batch gate cover all five occurrences per language. The full 122-artifact replay retains integrity `ok` and zero foreign-key violations, with 5,390 unresolved XFA fields total. Schedule 3 reports 150 normalized / 5 unclassified / 15 unresolved in English and 155 / 0 / 15 in French. See `cra_forms/ingest.py::_normalize_t2_schedule3_english_line230_aliases`, `tests/test_t2_schedule3.py`, and `tests/test_pdfjs_render.py::test_t2sch3_line230_all_rows_render_bilingually`.

### T2 Schedule 3 English line 235 alias review (2026-10-11)

The printed column-F line 235 header and each `Cell2` row path identify five English semantic candidates and their AcroForm widgets. Independent PDF.js testing showed these aliases share the line 230 XFA value: line 235 cannot be written independently, and a combined 230/235 request renders the line 230 value in both columns. The runtime now rejects line 235 writes with an explicit shared-XFA-value error, while retaining the sourced description and geometry as a reviewed candidate. The bilingual package test checks that rejection; line 230 continues to pass the bilingual PDF.js appearance gate. `field_bindings` now permits multiple semantic fields to reference one XFA path, and `_initialize` migrates catalogs created under the previous unique-path constraint. The migration preserves existing bindings and passes `PRAGMA foreign_key_check`; the schema migration, ingest-tree, package-fill, Schedule 3, and bilingual line 230 PDF.js tests pass (29 tests total across these focused runs). The whole-form readiness state remains unsupported. See `cra_forms/ingest.py::_normalize_t2_schedule3_english_line235_aliases`, `cra_forms/runtime.py`, `tests/test_schema_migrations.py`, `tests/test_t2_schedule3.py`, and `specs/t2-schedule3-ingestion.md`.


### T1 Federal Worksheet line 23500 read-only line 16 output (2026-10-11)

The bilingual Federal Worksheet now exposes line 16's old-age-security benefits base amount as a decimal, read-only semantic field. Each language's exact XFA path and single AcroForm widget are verified; the field is available to `read` and is rejected by `fill`. A focused test writes a supplied test value directly to the PDF widget to simulate a completed incoming PDF, reads `789.25` through the catalog runtime in each language, and confirms fill rejection. The Schedule 3 increment remains intact. The previous full 122-artifact replay passed with 5,388 unresolved XFA fields total, SQLite integrity `ok`, and zero foreign-key violations. The subsequent read-only line 16 increment reported 201 normalized widgets, 25 unclassified widgets, and 46 unresolved XFA fields per language. See `cra_forms/ingest.py::_normalize_t1_federal_worksheet_line23500_readonly`, `tests/test_t1_federal_worksheet.py`, and `specs/t1-federal-worksheet-ingestion.md`.


### T1 Federal Worksheet read-only calculation outputs (2026-10-11)

Twenty-five bilingual read-only amounts/rates are now mapped across worksheet lines 30000, 30100, 31600, 31800, 34990, 41000, and 45200, including line 45200 row 15’s 5% rate. Exact XFA path/label agreement and a unique PDF widget are required; entries are exposed for extraction and rejected for fill. The three line 41000 rates revealed a representation difference between XFA ratios and PDF percentage-point strings. Runtime comparison now recognizes equivalence only for matching values or a verified factor of 100 when the displayed PDF value includes `%`; genuine differences remain conflicts. Federal Worksheet tests read all 25 simulated values, verify native rates as 75/50/33.33, and verify rejection of read-only writes. T1 identity-field percentage roundtrips and T2 Schedule 78 percentage raw-value contracts also pass (five focused tests total after the runtime change). The full 122-artifact replay now reports 5,338 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; the worksheet has 226 normalized widgets, zero unclassified widgets, and 21 unresolved XFA fields in each language. See `cra_forms/ingest.py::_normalize_t1_federal_worksheet_readonly_calculations`, `cra_forms/runtime.py::_percentage_representations_equivalent`, and `tests/test_t1_federal_worksheet.py`.

### T2 Schedule 31 repeated-row package roundtrip (2026-10-11)

The bilingual Schedule 31 package test now fills and reads back all 246 semantic candidates, including 64 numbered-row fields on lines 105, 110, 115, 120, 125, 601–605, and 700–750, 26 repeated subtotal amount instances for amount codes 5B, 5C, 5F, 11I, 12B, 12C, 12F, 18B, 20B, 20C, 20F, 22B, and 22C, plus 12 row-scoped Part 16 calculation cells, line 140, and seven yes/no groups. Instance/Cas 1–2 fields require explicit XFA no-bind, localized instance labels, and one exact PDF path per occurrence. The semantic normalizer accepts repeated Schedule 31 no-bind fields only when localized labels explicitly identify every row or instance and each path resolves to one exact PDF field. It checks blank states before filling, exact package readback, and output readback in both languages; dates use ISO input values. The independent PDF.js batch check confirms visible values and selected radio states for all 246 fields in both languages (2 renderer tests passed with temporary Chromium libraries extracted under `/tmp`; no system packages were installed). The full 122-artifact replay reports 5,182 unresolved XFA fields total, integrity `ok`, and zero foreign-key violations; Schedule 31 has 253 normalized widgets, 32 unclassified widgets, and 42 unresolved XFA fields in English / 41 in French. The Schedule 31, Schedule 8, and Schedule 78 regression batch passes (6 tests); 2 PDF.js appearance tests pass. Whole-form support remains `unsupported_xfa`. See `tests/test_t2_schedule31.py`, `tests/test_pdfjs_render.py::test_t2sch31_all_semantic_candidates_render_bilingually`, and `specs/t2-schedule31-ingestion.md`.

### T2 Schedule 31 Part 10 SR&ED limit values (2026-10-11)

The normalizer maps 16 Part 10A/10B decimal inputs in English and French: amounts 10A–10D (including the amount and day components of 10D), and lines 400 and 410 for both limit regimes. Mappings require exact Part 10 XFA paths, numeric edit controls, explicit no-bind metadata, localized accessible descriptions agreeing with the path, and one writable exact-path PDF widget. Package fill/readback now covers 262 Schedule 31 semantic fields per language; the PDF.js batch independently confirms all 262 rendered values/states (2 cases passed). The full 122-artifact replay reports 5,150 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations. Schedule 31 now has 269 normalized widgets, 16 unclassified widgets, and 26 English / 25 French unresolved XFA fields. Formula descriptions are preserved as written; tax calculations are not executed. Whole-form XFA support remains unsupported. See `cra_forms/ingest.py::_normalize_t2_schedule31_part10_amounts`, `tests/test_t2_schedule31.py`, and `tests/test_pdfjs_render.py::test_t2sch31_all_semantic_candidates_render_bilingually`.

### T2 Schedule 31 identity and additional amounts (2026-10-11)

The bilingual Schedule 31 pipeline now includes the corporation business number, corporation name, fiscal-year-end date, and four more decimal inputs: Part 3 line 103 agricultural-organization contributions, Part 5 line 240 qualified property, Part 8 line 370 repayments, and Part 11 repayments from line 370. The date uses an exact nested PDF field path: callers supply ISO `YYYY-MM-DD`, while the PDF displays `YYYYMMDD`. Identity/date fields require localized accessible labels, expected XFA control/format metadata, and unique writable PDF widgets; the four amounts require exact localized no-bind paths and one writable widget each. Package fill/readback and the independent PDF.js batch pass for 269 semantic fields in both languages. Full replay reports 5,136 unresolved XFA fields, database integrity `ok`, and zero foreign-key violations; Schedule 31 has 276 normalized widgets, 9 unclassified widgets, and 19 English / 18 French unresolved XFA fields. Whole-form support remains `unsupported_xfa`. See `cra_forms/ingest.py::_normalize_t2_schedule31_identity_and_additional_amounts`, `tests/test_t2_schedule31.py`, and `tests/test_pdfjs_render.py::test_t2sch31_all_semantic_candidates_render_bilingually`.

### T2 Schedule 31 prior-year date occurrences (2026-10-11)

Parts 6, 13, and 21 each repeat a previous-tax-year date three times. The XFA instance labels explicitly name the first, second, and third previous tax years in both languages; each occurrence is mapped to one exact writable PDF date widget by its section path, numbered date-group path, and widget index. The catalog exposes nine occurrence-aware date fields, accepts ISO dates, and writes compact `YYYYMMDD` values. Package read/write and PDF.js appearance gates pass for all 278 Schedule 31 semantic fields in both languages. The full 122-artifact replay reports 5,130 unresolved XFA fields and SQLite integrity `ok` with zero foreign-key violations; Schedule 31 has 285 normalized widgets, zero unclassified widgets, and 16 English / 15 French unresolved XFA fields. Whole-form support remains `unsupported_xfa`. See `cra_forms/ingest.py::_normalize_t2_schedule31_previous_tax_year_dates`, `tests/test_t2_schedule31.py`, and `tests/test_pdfjs_render.py::test_t2sch31_all_semantic_candidates_render_bilingually`.

### T2 Schedule 12 corporation header fields (2026-10-11)

The Schedule 12 bilingual slice now includes business number, corporation name, and fiscal-year-end date alongside its 110 decimal inputs, for 113 tested semantic fields per language. Each header mapping requires a localized label, matching XFA type/format, unique dataset binding, exact writable AcroForm path, and one widget. The caller supplies the date as ISO `YYYY-MM-DD`; the PDF displays `YYYYMMDD`. Package fill/readback and PDF.js appearance tests pass in both languages. Full replay reports 5,124 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 has 113 normalized widgets and 412 unclassified widgets per language. Whole-form support remains `unsupported_xfa`. See `cra_forms/ingest.py::_normalize_t2_schedule12_header_fields`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 Part 1 regular/successor inputs (2026-10-11)

Four Part 1 values are now normalized separately: regular-expense amount A, successor-expense amount B, line 101 regular-expense opening balance, and line 126 successor-expense opening balance. This avoids conflating calculated available amounts with source lines that share the same printed identifiers. The bilingual mapper requires the expected line identifier, localized Regular/Successor description anchor, decimal numeric picture, explicit XFA no-bind state, and one exact writable PDF widget. Schedule 12 package fill/readback and PDF.js appearance checks now cover 117 fields per language, including 114 decimal values and the three identity/date fields. Full replay reports 5,116 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 has 117 normalized widgets and 408 unclassified widgets per language. See `cra_forms/ingest.py::_normalize_t2_schedule12_part1_opening_and_totals`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 repeated Part 2 amount 2A (2026-10-11)

The generic printed-identifier occurrence normalizer now accepts explicit Instance/Cas labels for Schedule 12 when every repeated no-bind path resolves to one exact PDF field and widget. Part 2 amount code 2A occurrences 1 and 2 are kept separate, with their distinct localized subtotal descriptions preserved. Package fill/readback and PDF.js checks now cover 119 fields per language: 116 decimal values plus the three identity/date fields. The full replay reports 5,112 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 has 119 normalized widgets and 406 unclassified widgets per language. See `_normalize_semantic_fields` in `cra_forms/ingest.py`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 repeated printed-line amounts (2026-10-11)

The Schedule 12 generic occurrence mapper now accepts repeated decimal fields when localized labels cite their printed line and every explicit no-bind XFA path resolves to one writable numeric PDF widget. This adds 36 occurrence-specific amounts in both languages. Exact-path Part 1 fields are normalized before the generic pass so their available-amount and opening-balance identities remain distinct. Package fill/readback and PDF.js appearance checks pass for all 155 fields per language (152 decimals plus three identity/date values). Full replay reports 5,040 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 has 155 normalized widgets and 370 unclassified widgets per language. Whole-form XFA support remains unsupported. See `_normalize_semantic_fields` and `_normalize_t2_schedule12_part1_opening_and_totals` in `cra_forms/ingest.py`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 Part 8 regular-expense table (2026-10-11)

The ten-row Part 8 regular-expense table now contributes 90 bilingual candidates: ten country text fields and 80 decimal cells. The extractor requires the localized section/table heading and printed line-code evidence, exact row/cell XFA paths, the expected localized cell label and type, a unique writable `/Tx` field, and one widget on the table page. The printed column headings become localized field descriptions; the amount-available column remains an entered value, with its formula preserved in the description rather than executed. Package fill/readback and the PDF.js batch pass for all 245 Schedule 12 fields per language. Full replay reports 4,860 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 now has 245 normalized widgets, 280 unclassified widgets, and 331 unresolved XFA fields per language. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule12_part8_regular_table` in `cra_forms/ingest.py`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 Part 8 successor-expense table (2026-10-11)

The second ten-row Part 8 table adds another 90 bilingual candidates: country entries and eight amount columns per row. Its column descriptions preserve the distinct successor-expense transfer labels and printed box identifiers. The mapper checks the localized heading, printed box-number sequence, expected row/cell XFA path and data type, exact writable widget, and the single explicit no-bind cell in each language. Package readback and PDF.js rendering now pass for all 335 Schedule 12 fields per language. The full replay reports 4,680 unresolved XFA fields, integrity `ok`, and zero foreign-key violations; Schedule 12 has 335 normalized widgets, 190 unclassified widgets, and 241 unresolved XFA fields per language. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule12_part8_successor_table` in `cra_forms/ingest.py`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 Part 9 regular-expense table (2026-10-11)

The Part 9 regular-expense table adds 100 bilingual fields over ten rows: ten country entries and 90 amount cells. Localized heading and printed line-code evidence identify the table; its exact row/cell paths, field types, localized cell labels, and unique writable widgets are checked before normalization. The amount-available column is preserved as an entered decimal with its printed formula in the description; no tax calculation is executed. Package readback and PDF.js checks pass for all 435 Schedule 12 candidates in both languages. Full replay reports 4,480 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 has 435 normalized widgets, 90 unclassified widgets, and 141 unresolved XFA fields per language. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule12_part9_regular_table` in `cra_forms/ingest.py`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 12 Part 9 successor-expense table (2026-10-11)

The final ten-row Part 9 table adds 90 bilingual fields: ten country entries and 80 decimal amounts. Its localized table title, printed line identifiers, exact row/cell paths, numeric/text types, and single writable widget per field are checked before normalization. Package fill/readback and PDF.js appearance checks now cover all 525 mapped fields per language. The full replay reports 4,300 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 12 has 525 normalized widgets, zero unclassified widgets, and 51 unresolved XFA fields per language. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule12_part9_successor_table` in `cra_forms/ingest.py`, `tests/test_t2_schedule12.py`, `tests/test_pdfjs_render.py::test_t2sch12_all_semantic_fields_render_bilingually`, and `specs/t2-schedule12-ingestion.md`.

The remaining Schedule 12 XFA queue was inspected after replay: 18 paths are read-only page counters and 33 are note/clear-data controls without tax-value widgets. All 525 tax-value fields now roundtrip, and the coverage report has zero unclassified tax-data widgets. Whole-form capability remains unsupported because the runtime does not implement complete XFA handling. See `specs/t2-schedule12-ingestion.md`.

### T2 Schedule 130 Part 1A received-capacity table (2026-10-11)

Part 1A maps the five-row received-capacity table (20 semantic cells, 15 writable values and five explicitly unbound dates) and its writable Amount A total. Part 1B maps 25 cells across lines 007–011 and three A–C totals; Part 1C maps 20 cells across four relationship rows for lines 012–016 and three totals; Part 1D maps 16 cells across four relationship rows for lines 017–020 and two totals. Part 1E maps 35 controls across five rows (five partnership names, ten account-number segments, and 20 amount cells) plus its total. Each nine-digit/four-digit account-number segment remains a separate text field and widget; no composite transform is claimed. The principal-amount cells in Parts 1C and 1D are source text controls but receive decimal semantics from printed amount-column headings, guarded by bilingual package assertions. Localized headings and row/line labels, explicit no-bind status, exact PDF paths, and widget uniqueness are checked; formula and transfer text remains descriptive. The bilingual package test fills and reads 123 selected writable fields across Parts 1A–1E plus lines 001/027, rejects writes to the five Part 1A date cells, and passes with the full nine-test discovered-schedule suite. PDF.js independently verifies all 16 Part 1A, 28 Part 1B, 23 Part 1C, 18 Part 1D, and 36 Part 1E values in both languages. Full replay reports 4,058 unresolved XFA fields, integrity `ok`, and zero foreign-key violations; Schedule 130 has 228 normalized widgets, 240 unclassified widgets, and 273 unresolved XFA paths per language. Whole Schedule 130 support remains `unsupported_xfa`. See the Schedule 130 normalizers in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and the Schedule 130 render tests in `tests/test_pdfjs_render.py`.

### T2 Schedule 130 Part 2B capitalized IFE table (2026-10-11)

Part 2B now adds 35 five-row cells for lines 046–052 plus the two column totals, bringing Schedule 130 to 268 semantic candidates per language and the selected package roundtrip to 160 writable values. The bilingual normalizer checks the localized section title, printed line identifiers, row marker, exact XFA path, class-number text / amount decimal metadata, explicit no-bind state, exact PDF field name, and a unique page-5 widget. A source label on one cell omits its trailing period, so the end-anchored localized row-label check permits that specific punctuation variation. The focused bilingual package test and independent PDF.js checks for all 37 fields in both languages pass; the complete nine-test discovered-schedule suite passes. A fresh 122-artifact replay reports 3,984 unresolved XFA fields, database integrity `ok`, and zero foreign-key violations; Schedule 130 has 265 normalized widgets, 203 unclassified widgets, and 236 unresolved XFA paths per language. Whole-schedule support remains `unsupported_xfa`. See `specs/t2-schedule130-ingestion.md`, `_normalize_t2_schedule130_part2b_capitalized_ife_table` in `cra_forms/ingest.py`, and `test_t2sch130_part2b_capitalized_ife_table_render_bilingually` in `tests/test_pdfjs_render.py`.

### T2 Schedule 130 Part 2C resource-expense table (2026-10-11)

Part 2C now adds 50 decimal cells across ten resource-expense rows and lines 053–057, plus the column-5 total. Each repeated line number retains row occurrence 0–9 and the full localized accessible label as its description. The bilingual mapper verifies the localized heading, printed line, column/line label, exact XFA path, numeric picture, explicit no-bind state, unique exact PDF field path, and page-5 widget. The package roundtrip now fills and reads 211 writable values across mapped Schedule 130 slices; the independent PDF.js appearance check covers all 51 Part 2C values in both languages. The complete discovered-schedule suite passes (9 tests). A fresh 122-artifact replay reports 3,882 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 316 normalized widgets, 152 unclassified widgets, and 185 unresolved XFA paths per language. Whole-schedule support remains unsupported. See `specs/t2-schedule130-ingestion.md`, `_normalize_t2_schedule130_part2c_resource_deduction_table` in `cra_forms/ingest.py`, and `test_t2sch130_part2c_resource_expense_table_render_bilingually` in `tests/test_pdfjs_render.py`.

### T2 Schedule 130 Part 2D interest and financing revenue totals (2026-10-11)

Part 2D's 15 line inputs (058–072) were already normalized to exact widgets; the two unclassified summary fields are now mapped as localized Amount A and B totals with their source line ranges. The mapper checks the localized section heading, exact template and PDF paths, amount code, decimal format, accessible label, explicit no-bind evidence, and one unique writable widget on page 6. The bilingual package read/fill slice now covers 228 writable values, and PDF.js independently confirms visibility for all 17 Part 2D values. The full discovered-schedule suite passes (9 tests). The fresh 122-artifact replay reports 3,878 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 318 normalized widgets, 150 unclassified widgets, and 183 unresolved XFA paths per language. Whole-schedule support remains unsupported. See `specs/t2-schedule130-ingestion.md`, `_normalize_t2_schedule130_part2d_interest_financing_totals` in `cra_forms/ingest.py`, and `test_t2sch130_part2d_interest_financing_revenue_render_bilingually` in `tests/test_pdfjs_render.py`.

### T2 Schedule 130 Part 2E non-capital-loss table (2026-10-11)

Part 2E now maps all 30 values in its five-row table (lines 073–078) and the Amount A total. The first column records tax year of origin and uses the four-digit `year` contract despite a decimal XFA widget; the remaining cells are decimal. The bilingual mapper validates the localized section heading, column/line and row markers, exact XFA path, numeric picture, no-bind state, exact PDF field path, and a unique writable page-7 widget. The package roundtrip covers all 31 Part 2E values, while PDF.js verifies each visible value in both language templates. The full discovered-schedule suite passes (9 tests). The 122-artifact replay reports 3,816 unresolved XFA fields, database integrity `ok`, and zero foreign-key violations; Schedule 130 has 349 normalized widgets, 119 unclassified widgets, and 152 unresolved XFA paths per language. Its total is now 352 semantic candidates per language and 259 selected writable values in the bilingual package test; whole-schedule support remains unsupported. See `specs/t2-schedule130-ingestion.md`, `_normalize_t2_schedule130_part2e_noncapital_loss_table` in `cra_forms/ingest.py`, and `test_t2sch130_part2e_noncapital_loss_table_render_bilingually` in `tests/test_pdfjs_render.py`.

### T2 Schedule 130 Part 2F adjusted-taxable-income totals (2026-10-11)

Part 2F's four unmapped total widgets now have bilingual candidates: distinct Amount A fields for Instance/Case 1 and 2, plus Amounts B and C. The exact localized accessible labels, amount codes, explicit no-bind evidence, PDF paths, and single writable page-8 widgets are checked. Package read/fill and independent PDF.js checks cover all four values in both languages, including a negative supplied B value to verify signed decimal filling. The full discovered-schedule suite passes (9 tests). A fresh replay contains 122 artifacts across 61 forms, 3,808 unresolved XFA fields, integrity `ok`, and zero foreign-key violations; Schedule 130 has 353 normalized widgets, 115 unclassified widgets, and 148 unresolved XFA paths per language. Schedule 130 now has 356 semantic candidates per language and 263 selected writable values in the package test. Whole-schedule support remains unsupported. See `specs/t2-schedule130-ingestion.md`, `_normalize_t2_schedule130_part2f_adjusted_taxable_income_totals` in `cra_forms/ingest.py`, and `test_t2sch130_part2f_adjusted_taxable_income_totals_render_bilingually` in `tests/test_pdfjs_render.py`.

### T2 Schedule 130 French line 092 label reconciliation (2026-10-11)

The French Part 2F XFA path `Ln092` carries an accessible label beginning “Ligne 101,” which conflicts with the printed 092 beside its exact page-8 text widget. The reconciliation is evidence-gated on the Section 2F page title, printed identifier 092, exact XFA/PDF path, unique writable widget, decimal picture, and source-label phrase tying the value to Part 1B Amount C. The database keeps printed identifier 092 and retains the original French accessible label verbatim, while its method version records the reconciliation. The bilingual package test fills and reads this field, and the PDF.js Part 2F check confirms visibility alongside the four totals. The full discovered-schedule suite passes (9 tests). Replay now reports 3,807 unresolved XFA fields, clean integrity, and zero foreign-key violations; English Schedule 130 has 353 normalized widgets / 115 unclassified / 148 unresolved XFA, while French has 354 / 114 / 147. The package slice covers 264 selected writable values; its localized semantic inventory has 356 English / 357 French values. Whole-schedule support remains unsupported. See `_normalize_t2_schedule130_french_line092_widget_label_reconciliation` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2f_adjusted_taxable_income_totals_render_bilingually`.

### T2 Schedule 130 Part 2F continued-page values (2026-10-11)

On page 9, Part 2F's lines 096–106 are included in the bilingual package slice, and Amount D is newly mapped in both languages. The exact continuation heading, printed line and total labels, no-bind state, decimal picture, unique PDF path, and page-9 widgets are validated. French line 101 uses `form1.Page9.S2F_Suite.Ln101.numInpt`, closing the last unmapped amount on that page while preserving its localized source text. A bilingual renderer check covers all 11 lines plus total D; package fill/readback now covers 266 selected values overall. The full discovered-schedule suite passes (9 tests). The fresh 122-artifact replay reports 3,804 unresolved XFA fields, integrity `ok`, and zero foreign-key violations. Schedule 130 English has 354 normalized widgets / 114 unclassified / 147 unresolved XFA; French has 356 / 112 / 145. Localized semantic inventories are 357 English and 359 French. Whole-schedule support remains unsupported. See `_normalize_t2_schedule130_part2f_continued_line101_and_total_d` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2f_continued_lines_and_total_d_render_bilingually`.

### T2 Schedule 130 Part 2G excess-capacity amounts (2026-10-11)

Part 2G's nine amount controls (A instances 1/2, B, C instances 1/2, D instances 1/2, E, and F) now have bilingual semantic candidates. Each mapping requires the localized section title and exact accessible-label pattern, decimal XFA type and picture, amount code, explicit no-bind evidence, exact PDF path, and one writable widget on page 10. The package test reads and fills all nine in both languages; independent PDF.js checks confirm the rendered appearances. Schedule 130's semantic inventory is 366 English / 368 French and its selected package slice covers 275 writable values. The full discovered-schedule suite passes (9 tests). The full 122-artifact replay reports 3,786 unresolved XFA fields, integrity `ok`, and zero foreign-key violations; Schedule 130 has 363 normalized widgets / 105 unclassified / 138 unresolved XFA in English and 365 / 103 / 136 in French. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule130_part2g_excess_capacity_totals` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2g_amounts_render_bilingually`.

### T2 Schedule 130 Part 2H absorbed-capacity amounts (2026-10-11)

Part 2H's two case-specific Amount A, B, and C fields plus Amount D now have bilingual semantic candidates. The mapper checks the localized section title and full source-label patterns, decimal XFA type/picture, amount code, explicit no-bind state, exact PDF path, and unique writable page-10 widget. Package read/fill covers all seven values in both languages, and PDF.js verifies their visible appearances. Schedule 130's semantic inventory is 373 English / 375 French and the selected package slice covers 282 writable fields. The full discovered-schedule suite passes (9 tests). A fresh replay of all 122 artifacts reports 3,772 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 370 normalized widgets / 98 unclassified / 131 unresolved XFA in English and 372 / 96 / 129 in French. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule130_part2h_absorbed_capacity_amounts` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2h_amounts_render_bilingually`.

### T2 Schedule 130 Part 2I CUEC three-year table and totals (2026-10-11)

The three-year table's 12 decimal cells now retain row occurrences 0–2 for each printed line 122–125. Its two supporting lines (126/127) and four totals (A, B instances 1/2, C) are also mapped. The bilingual normalizer checks the Part 2I title, each localized year/column description, printed identifier, decimal control and picture, explicit no-bind state, exact XFA/PDF path, and one writable page-11 widget. The package test fills and reads all 18 values in both languages; PDF.js confirms their appearance. Schedule 130's semantic inventory is 389 English / 391 French and the selected writable slice covers 300 values. The full discovered-schedule suite passes (9 tests). The fresh 122-artifact replay reports 3,740 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 386 normalized widgets / 82 unclassified / 115 unresolved XFA in English and 388 / 80 / 113 in French. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule130_part2i_cuec_table_and_totals` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2i_cuec_table_and_totals_render_bilingually`.

### T2 Schedule 130 Part 2J RIFE amount outputs (2026-10-11)

Part 2J's two case-specific Amount A fields and Amount B now have bilingual semantic candidates. The mapper validates the Part 2J heading, printed identifiers 128–130, exact localized source labels (including the French source's “Linge 129” accessibility typo for Case 2), decimal XFA metadata, explicit no-bind state, exact PDF path, and one writable page-11 widget. Package read/fill and independent PDF.js checks cover all three outputs in both languages; lines 128–130 were already mapped. Schedule 130's semantic inventory is now 392 English / 394 French and the selected package slice covers 303 writable values. Whole-schedule XFA support remains unsupported. A fresh 122-artifact replay reports 3,734 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 389 normalized widgets / 79 unclassified / 112 unresolved XFA in English and 391 / 77 / 110 in French. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule130_part2j_rife_amounts` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2j_rife_amounts_render_bilingually`.

### T2 Schedule 130 Part 2K proportion outputs (2026-10-11)

Part 2K's two case-specific Amount A fields and Amounts B–F now have bilingual semantic candidates. The English line-131 XFA field reports identifier 045 and label “Amount 131” even though the exact Part 2K page prints line 131; a source-gated reconciliation maps it to printed line 131 and preserves the original accessibility label. The existing Amount G percentage is included in the tested slice. All ten selected values fill, read back, and render visibly in both languages. The mapper validates the localized Part 2K title, printed line sequence, source-label patterns, decimal types/pictures, exact paths, explicit no-bind state, and unique writable page-12 widgets. Schedule 130 now has 401 semantic candidates in English and 402 in French; the selected package slice covers 313 writable values. The full discovered-schedule suite passes (9 tests). A fresh replay reports 3,717 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 398 normalized widgets / 70 unclassified / 103 unresolved XFA in English and 399 / 69 / 102 in French. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule130_part2k_proportion_amounts` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2k_proportion_amounts_render_bilingually`.

### T2 Schedule 130 Part 2L excess-IFE outputs (2026-10-12)

Part 2L's three input lines 141–143 and its two case-specific Amount A fields plus Amount B now roundtrip in both languages. Amount mappings are checked against the localized Part 2L heading and exact labels, decimal XFA metadata, explicit no-bind evidence, exact PDF paths, and unique page-12 widgets. The package slice covers all six values, and PDF.js confirms their rendered appearance. Schedule 130 now has 404 English / 405 French semantic candidates and 319 selected writable values. The full discovered-schedule suite passes (9 tests). The fresh 122-artifact replay reports 3,711 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 401 normalized widgets / 67 unclassified / 100 unresolved XFA in English and 402 / 66 / 99 in French. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule130_part2l_excess_ife_amounts` in `cra_forms/ingest.py`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2l_excess_ife_render_bilingually`.

### T2 Schedule 130 Parts 2M–2O affiliate and closing amounts (2026-10-12)

Part 2M now maps both five-row affiliate tables: 50 typed cells across lines 144–149 and 151–154, plus lines 150 and 155 in the package slice. Part 2N/O maps lines 156–162 and Amount A on page 14. The bilingual mapper validates localized section titles and accessible descriptions, printed identifiers, XFA value types and format pictures, explicit no-bind state, exact PDF paths, and one writable widget per control. Line 157 is typed as a percentage; the other seven fields are decimals. The package test reads blank values, fills and reads back all eight controls in both languages; PDF.js independently confirms their visible appearance. The selected Schedule 130 slice at that stage contained 389 writable fields per language. The full 122-artifact replay reports 3,609 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations. Schedule 130 coverage is 452 normalized / 16 unclassified / 49 unresolved in English and 453 / 15 / 48 in French. Whole-form XFA support remains unsupported and tax calculations remain descriptive. See `cra_forms/ingest.py::_normalize_t2_schedule130_part2n_2o_amounts`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2n_2o_amounts_render_bilingually`.

### T2 Schedule 130 Part 2A IFE input block (2026-10-12)

The bilingual Part 2A normalizer now validates all lines 027–045 and Amounts A/B on page 4. It requires the localized section heading, printed line sequence, line/amount identifiers in the XFA paths, decimal type and format picture, exact localized label prefix, explicit no-bind status, one exact PDF field, and one writable page-4 widget. The package test includes the 20 fields beyond its prior line-027 slice, increasing the bilingual selected read/fill/readback contract from 389 to 409 writable fields. PDF.js independently verifies all 21 Part 2A values per language. The full 122-artifact replay reports 3,604 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 455 normalized widgets, 13 unclassified widgets, and 46 unresolved XFA fields in each language. Whole-form XFA support remains unsupported. See `cra_forms/ingest.py::_normalize_t2_schedule130_part2a_ife_lines`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_part2a_all_ife_lines_render_bilingually`.

### T2 Schedule 130 first-page identity inputs (2026-10-12)

The corporation name, business number, and header tax-year-end date now roundtrip as writable fields in both language editions. The header date and five Part 1A line-004 dates map through the exact `.grp.DateYYYYMMDD_Comb` PDF child path after checking date metadata, labels, writable flags, and one widget on page 1. The business number retains its mask and 15-character limit. Package fill/readback and PDF.js confirm all three header fields and all five repeated dates; the Schedule 130 package slice covers 417 fields per language. Full replay reports 3,600 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 457 normalized widgets, 11 unclassified widgets, and 44 unresolved fields per language. Whole-form XFA support remains unsupported. See `cra_forms/ingest.py::_normalize_t2_schedule130_header_identity`, `tests/test_t2_discovered_schedules.py::test_t2sch130_indexed_schedule_read_fill_slice_bilingually`, and `tests/test_pdfjs_render.py::test_t2sch130_header_identity_render_bilingually`.
### T2 Schedule 130 written notes and date-widget aliases (2026-10-12)

Schedule 130's four printed notes now enter the normalized rule tables directly from page-text spans, with bilingual `source_text_candidate` localizations, source page indexes, exact note XFA paths, source PDF hashes, and catalogued targets to Schedule 130. They remain `written_only`; the ETL stores source guidance without interpreting it as executable tax logic. A path alias guarded by the exact XFA `DateYYYYMMDD_Comb` template path, date metadata, unique writable PDF text field, and single page-1 widget now binds the header date and five Part 1A line-004 date widgets found under a `grp` subform. Package tests roundtrip all six ISO dates, PDF.js verifies their compact appearances in both languages, and invalid dates are rejected before output creation. The selected Schedule 130 writable slice grows from 411 to 417 values. The bilingual package test validates exact note text and provenance.

### T2 Schedule 130 Part 1E fixed account-number markers (2026-10-12)

The five fixed `RZ` markers between the editable account-number segments in Part 1E are now represented as bilingual read-only semantic text. The mapping requires the exact row XFA path, read-only XFA and PDF flags, the source value `RZ`, and one page-3 widget; package reads retain the literal and fill attempts are rejected. The PDF.js form-control test covers the 36 editable Part 1E values per language; `RZ` is printed page text rather than an interactive control. Schedule 130 now has 466 semantic candidates, including 417 writable fields and five read-only literals per language. The latest full replay reports 61 catalogued forms / 122 artifacts, 3,578 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations; Schedule 130 has 468 normalized widgets, zero unclassified widgets, and 33 unresolved XFA fields in each language. All nine discovered-schedule tests and both Part 1E renderer cases pass. Whole-schedule read/fill remains unsupported.


### T1 Schedule 3 transaction detail inputs (2026-10-12)

Schedule 3 now maps all 20 page-3 detail widgets that were previously unclassified: names/descriptions, addresses, province or territory codes, share/unit counts, bond face value and maturity date, and prior-year listed-personal-property losses. The bilingual templates use differing field names for crypto-asset unit count/description and one province field; the normalizer aligns those by exact line scope, localized source label, type, unique PDF text field, and one page-3 widget. It preserves the exact template path and uses the dataset when uniquely bound, otherwise recording `candidate_acroform_only` for explicit no-bind controls. These fields have no printed line or box number, so `semantic_fields.printed_identifier` is now nullable; an initialization migration preserves existing semantic records and their foreign-key relationships. Tests verify null identifiers, bilingual canonical IDs, blank reads, geometry, fill/readback, and PDF.js appearance for all 60 T1 Schedule 3 transaction/detail inputs in each language. The complete focused Schedule 3 and schema migration suites pass (5 tests); the full 122-artifact replay reports 3,538 unresolved XFA fields, SQLite integrity `ok`, and zero foreign-key violations. Schedule 3 has 118 normalized widgets, zero unclassified widgets, and one remaining unresolved XFA control per language. Whole-form XFA support remains unsupported.


### T2 Schedule 4 Part 6 row-21 total cells (2026-10-12)

The four writable Part 6 total cells now have bilingual decimal field candidates. Their mappings require the localized `Row21.Cell2–Cell5` / `rangée21.Cellule2–Cellule5` template path, matching column and total labels, unique dataset path, exact PDF field, writable text flags, and one page-5 widget. Package read/fill/readback now covers 92 Part 6 cells (20 years, 72 amounts including four caller-supplied totals); PDF.js verifies 257 English / 254 French values. The Schedule 4 suite passes (2 tests) and its two language-specific renderer checks pass. Full replay reports 61 forms / 122 artifacts and 3,530 unresolved XFA fields, with SQLite integrity `ok` and zero FK violations; Schedule 4 has 350 normalized / 20 unclassified widgets and 50 unresolved XFA fields per language. Whole-schedule XFA support remains unsupported.

### T2 Schedule 4 English Part 1 line 1I alias (2026-10-12)

English line 1I now has a decimal semantic field and AcroForm candidate binding despite the repeated XFA template path's stale “Amount 1G” label. The normalizer requires the exact printed 1I anchor, the three printed calculation-text fragments on its row, and a unique writable widget aligned within two points. It stores the printed calculation as both description and filling instruction with page-text/widget-alignment provenance. The bilingual package test fills and reads the field with the other Schedule 4 values. PDF.js verifies the second same-named rendered control via `--field-match-index 1`; its value is tested separately because the batch gate rejects multiple entries with the same normalized XFA name. The batch gate verifies 257 English / 254 French distinct-name inputs plus the separate English 1I case. Schedule 4 now has 351 English / 350 French normalized widgets, 19 / 20 unclassified widgets, and 50 unresolved XFA template paths per language. Full replay covers 122 artifacts, passes SQLite integrity, and has zero foreign-key violations; total unresolved XFA fields remain 3,530 because the repeated template path remains unresolved as an XFA instance. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule4_label_aligned_aliases`, `tests/test_t2_schedule4.py`, and `tests/test_pdfjs_render.py::test_t2sch4_english_line_1i_alias_renders_when_filled_alone`.


### T2 Schedule 4 Part 7 fixed account-number markers (2026-10-12)

The 15 fixed `RZ` markers inside Part 7 account-number fields are now explicit read-only semantic text in each language. The normalizer validates the exact table/row XFA path, `textEdit` and read-only XFA metadata, unique source identity, exact PDF path including the language-specific account-number wrapper, read-only `/Tx` flag, literal PDF value `RZ`, and one widget on page 6. English row identity follows exact Row1–Row5 paths; French template row names are incomplete in two tables, so occurrences follow verified widget order within each table. Localizations preserve table/row context and say these values are not taxpayer-entered. The bilingual package test reads all 30 markers and verifies fill rejection. Schedule 4 coverage is now 366 English / 365 French normalized widgets, 4 / 5 unclassified widgets, and 35 unresolved XFA paths per language. Full replay reports 61 forms / 122 artifacts, 3,500 unresolved XFA fields, integrity `ok`, and zero FK violations. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule4_part7_account_markers` and `tests/test_t2_schedule4.py`.


### T2 Schedule 4 Part 7 current-year total and written limit (2026-10-12)

The Part 7 current-year limited-partnership-loss total now has bilingual decimal fields, keyed as `part7_current_year_losses_total`; its accessible descriptions preserve the Column 5 meaning, the line 650 cap, and the T2 line 335 destination. The mapping is guarded by exact language-specific XFA paths, decimal type/picture, explicit no-bind status, unique writable PDF text path, one page-6 widget, and same-row printed Total/line-335 text. Rule extraction now recognizes the English “must be equal to or less than line 650” and French “doivent être égales ou inférieures à celles inscrites à la ligne 650” instructions as bilingual `conditional_instruction` records with `written_only` logic and a field target. Package tests fill/read back the amount and verify both written rules; the PDF.js all-input batch verifies 258 English / 255 French writable values (line 1I remains independently checked because its repeated XFA name shares a normalized path). Schedule 4 has 367 English / 366 French normalized widgets, 3 / 4 unclassified widgets, and 34 unresolved XFA paths per language. Full replay reports 61 forms / 122 artifacts and 3,498 unresolved XFA fields, integrity `ok`, and zero FK violations. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule4_part7_current_year_total`, `_LESSER_AMOUNT_CONDITION`, `tests/test_t2_schedule4.py`, and `tests/test_pdfjs_render.py::test_t2_schedule4_all_package_inputs_render_bilingually`.
### T2 Schedule 4 French repeated Part 4B/4I values and rule-target migration (2026-10-12)

French Part 4B and 4I preserve both Cas 1/2 values and distinct widgets, with rule targets scoped to the instance labels that state each instruction. The rule target primary key includes `field_id` so repeated semantic occurrences can share an XFA source path; initialization migrates existing SQLite catalogs and guide-ingestion upserts use the revised key. Rule cleanup now runs once per source path so a repeated occurrence does not erase another occurrence's target. `tests/test_schema_migrations.py`, `tests/test_t2_schedule4.py`, and `tests/test_gifi_guide_rules.py` pass (7 tests). The complete 122-artifact ingestion replay and report pass with 3,496 unresolved XFA fields, SQLite integrity `ok`, and zero FK violations. Schedule 4 coverage is 367 English / 370 French normalized widgets, 3 / 0 unclassified widgets, and 34 / 32 unresolved XFA paths. Package read/fill/readback checks cover both new values per code, and standalone PDF.js cases verify the repeated appearances. Whole-form readiness remains unsupported.

### T2 Schedule 4 English Part 3F repeated values (2026-10-12)

The English Part 3F subtotal and carryforward amount are now mapped to occurrences 0/1 under the same canonical field IDs as French. The normalizer uses localized instance labels, exact no-bind XFA path, decimal control/picture, distinct writable PDF widgets, and printed-code geometry. Package readback and two standalone PDF.js occurrence checks pass; the existing English/French full-slice appearance batch also passes (4 cases). A fresh replay and report show 369/370 normalized Schedule 4 widgets, 1/0 unclassified widgets, 33/32 unresolved XFA fields, and 3,495 unresolved XFA fields across 61 forms / 122 artifacts. Integrity is `ok` with zero FK violations. One English Schedule 4 widget and broad whole-form XFA readiness remain outstanding.


### T2 Schedule 4 English Part 1H repeated subtotal/result values (2026-10-12)

English Part 1H now maps the subtotal before the transfer arrow to occurrence 0 and the resulting amount after the arrow to occurrence 1, matching the French semantic IDs. The mapper validates the localized instance labels, exact no-bind XFA paths, decimal picture, writable AcroForm fields, and both widgets aligned to the printed 1H row. The existing occurrence-0 semantic ID is rebound to the subtotal; occurrence 1 is added for the second value. Package readback covers both, and a standalone PDF.js check verifies the pre-arrow field by repeated-name index while the full batch includes the distinct-name occurrence-1 field. Seven focused Schedule 4/package/appearance cases pass. The latest 122-artifact replay and report show 370 normalized widgets and zero unclassified widgets in each Schedule 4 language, 33/32 unresolved XFA fields, and 3,495 unresolved XFA fields overall; SQLite integrity is `ok` with zero FK violations. Whole Schedule 4 remains unsupported for general XFA read/fill.


### Instance-aware written-rule extraction (2026-10-12)

For fields mapped to repeated XFA controls, rule extraction now selects the matching `xfa_field_instances` localization when the PDF field index identifies that occurrence. This retains formulas and conditions at the semantic occurrence that states them instead of attributing a shared path label to every sibling field. Schedule 4 tests cover Part 1H and 3F English occurrences and French 4B/4I Case 1/2 scoping; the bilingual T2 rule-localization tests pass. Extracted rules remain written-only.

### Main-return read-only output roundtrips (2026-10-12)

The bilingual CLI E2E gates now verify read-only main-return values as well as writable inputs. T1 reads all 16 calculated/static candidates, fills all 256 writable candidates, then confirms every read-only value and blank/present state is unchanged; explicit writes to a read-only candidate return `INVALID_INPUT` without creating output. T2 reads its fixed `RC` business-number program prefix, fills all 317 writable candidates, verifies the prefix remains `RC`, and rejects attempts to replace it. The four English/French T1 and T2 CLI cases pass. This strengthens read/fill behavior evidence without changing whole-artifact `unsupported_xfa` status.
T2 Schedule 27 now adds bilingual corporation business number, corporation name, and fiscal-period-end inputs; occurrence-aware lines 125, 130, 140, 150, 160, 170, 205, 206, 305, 306, and 636; 24 repeated amount cells; and four stable-key cells without printed box numbers, including calculated MP/MPA amounts sourced to lines 200/210. The slice covers 148 candidates. Exact XFA/PDF matching accounts for a nested native date-field wrapper and French Part 14 leaf-name differences. The package test replays ingestion twice to verify idempotency. That replay check exposed SQLite's NULL-unique-key behavior in unresolved rule targets; extraction now checks target existence explicitly, preventing duplicate rule targets on repeated ingestion. A fresh full-tree replay maps 148 semantic value widgets and accounts for all 193 Schedule 27 widgets per language; 45 unmapped widgets and 55 unresolved XFA paths have classified statuses, with zero unclassified widget/PDF/XFA fields. Total unresolved XFA fields across 61 forms / 122 artifacts are 3,337. SQLite integrity is `ok` with zero foreign-key violations. The bilingual package tests pass (2 passed). All 69 English and 64 French written-rule targets resolve to semantic fields. PDF.js 5.4.624 checks now confirm all 148 values are visible in both languages using temporary user-space Chromium libraries. This remains a mapped slice of an unsupported-XFA artifact.

Schedule 18 Part 1 lines 120 and 1A are mapped in English and French using their localized labels, decimal pictures, exact XFA/PDF paths, and unique writable widgets. Line 160 is an occurrence-aware pair: the Part 1 calculated value and repeated Part 2 control have separate IDs, labels, and widgets. The Part 2 amount-code cells 2B, 2C, 2D, and 2E each map two occurrences; 2F maps four, including its subtotal, repeated displays, and the 2F-plus-line-162 operand. Line 170 is a separate Part 2 output. The package test reads and fills all 141 values, while PDF.js verifies their visible appearance. Manitoba Parts 8–10 include eleven controls, and Part 11 maps 55 controls across all 11 provincial/territorial rows with occurrence-aware line 190/210 fields. Part 3 adds the federal refund output on line 190, retaining its lesser-of instruction and transfer to T2 line 788, plus the repeated Part 3 line 170 control. A fresh full-tree replay reports 61 forms / 122 artifacts and 3,201 unresolved XFA fields; Schedule 18 has 141 normalized widgets, 16 English / 13 French unclassified widgets, and 37 unresolved XFA fields per language. SQLite integrity is `ok` with zero foreign-key violations. Schedule 18 remains whole-form `unsupported_xfa`. See `specs/t2-schedule18-ingestion.md`, `tests/test_t2_schedule18.py`, and `tests/test_pdfjs_render.py::test_t2_schedule18_all_candidates_render_bilingually`.


### T2 Schedule 18 Ontario Parts 4–6 (2026-10-12)

Mapped the 13 remaining Ontario Part 4–6 tax-data controls in each language: three Part 4 taxable-income/ratio keys, allocation-factor amount code 4A occurrences 1–3, basic-rate occurrences 0–2, copied lines 360/120 at their next occurrences, and amount code 6C occurrences 0/1. The bilingual package test verifies all 154 candidates, exact widget geometry, blank/readback behavior, and written-only rule targets for the Part 4 ratio and Part 6 subtotal; PDF.js confirms visible output for all 154 in each language (2 cases passed). Full 122-artifact replay now reports 3,175 unresolved XFA fields; Schedule 18 has 154 normalized widgets, three English / zero French unclassified widgets, and 24 unresolved XFA fields per language. SQLite integrity is `ok` with zero FK violations. Whole-schedule XFA support remains unsupported. See `specs/t2-schedule18-ingestion.md`, `tests/test_t2_schedule18.py`, and `tests/test_pdfjs_render.py::test_t2_schedule18_all_candidates_render_bilingually`.

### T2 Schedule 38 identity and fiscal-period headers (2026-10-12)

Added business number, corporation name, and fiscal-period-end mappings in both languages using localized accessible labels, exact XFA paths, exact AcroForm paths, and one positive-area widget each. The Schedule 38 package and PDF.js tests now exercise 65 English / 64 French values, and the renderer confirms the native date display uses compact `YYYYMMDD`. The English line 190 `Note1_txt` annotation remains in the raw semantic inventory for evidence but the read runtime classifies and excludes it as an informational note control; it is not included in fill values. `fill_form` now rejects writes to any control classified as non-tax data, and the regression confirms no output is created for the note. Written-only rule accounting now has 61 English / 58 French targets and 38 / 40 unresolved semantic targets. Full replay reports 3,169 unresolved XFA fields across 61 forms / 122 artifacts; Schedule 38 has 66 / 64 normalized widgets, 170 / 172 unclassified widgets, and 197 / 199 unresolved XFA fields for EN/FR. SQLite integrity is `ok` with zero foreign-key violations. Whole-form support remains unsupported. See `specs/t2-schedule38-ingestion.md`, `tests/test_t2_schedule38.py`, and `cra_forms/ingest.py::_normalize_t2_schedule38_header_fields`.

### T2 Schedule 38 page-six repeated tables (2026-10-12)

Mapped the 147 bilingual page-six controls: Table 1's eight-by-eight cells plus three totals, and Table 2's eight-by-ten values. Stable field keys encode table, row, and semantic column; localized labels and exact PDF widgets verify each binding. French Table 2 uses `Cell10`/`Cell11` for semantic columns 9/10, so the label supplies column identity. Package readback covers 212 English / 211 French values, and PDF.js verifies all of them; written-only rules include the Table 2 row subtotal and transfer back to Table 1. Rule extraction recognizes multi-column addition instructions. The full 122-artifact replay reports 2,875 unresolved XFA fields. Schedule 38 has 213/211 normalized widgets, 23/25 unclassified widgets, 50/52 unresolved XFA fields, and 42/44 unmapped widgets for EN/FR. Written rule targets are 69/66, with 12/14 still lacking semantic field IDs. SQLite integrity is `ok` with zero foreign-key violations. See `specs/t2-schedule38-ingestion.md`, `tests/test_t2_schedule38.py`, and `cra_forms/ingest.py::_normalize_t2_schedule38_page6_tables`.


### T2 Schedule 38 Part 1 amount totals (2026-10-12)

Mapped the bilingual Amount 1A subtotal (lines 101–106) and Amount 1B deductions (lines 121–122) with exact XFA/PDF paths, decimal format checks, unique widgets, and localized labels naming the component lines. The package test covers 214 English / 213 French values; the new amount keys resolve two additional written-only rule targets, leaving 10/12 without semantic IDs. The same two widgets leave the unmapped inventory, while whole-form support remains `unsupported_xfa`. See `_normalize_t2_schedule38_amount_totals` and `tests/test_t2_schedule38.py`.


### T2 Schedule 38 Amount 1D and 2A totals (2026-10-12)

Mapped the two Amount 1D case fields and the Amount 2A subtotal in both languages. Exact paths, decimal pictures, positive-area PDF widgets, and localized labels verify each mapping; the labels distinguish Amount 1D case 1 (the greater of lines 301 or 302) from case 2 and state the Amount 2A subtotal components (lines 401 and 404). At that point, package and PDF.js appearance coverage rose to 217 English / 216 French values, and the three mappings resolved two further written-only rule targets per language. Whole-form XFA remains unsupported. See `_normalize_t2_schedule38_amount_totals`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.


### T2 Schedule 38 Amount 7B cases (2026-10-12)

Mapped both Amount 7B occurrences in English and French using exact bilingual XFA/PDF paths, decimal format pictures, and unique positive-area widgets. Accessible labels distinguish case 1 (the subtotal of lines 883–888) from case 2. At that point, package and PDF.js appearance coverage included 219 English / 218 French values; the written-only rule queue had seven unresolved English targets and nine French targets without semantic field IDs. The 122-artifact catalog replay reported 2,861 unresolved XFA fields with integrity `ok` and zero foreign-key violations. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule38_amount_totals`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.


### T2 Schedule 38 Amount 4C cases (2026-10-12)

Mapped both Amount 4C occurrences in English and French using exact bilingual XFA/PDF paths, decimal format pictures, and unique positive-area widgets. The source labels identify case 1 as Amount 4B minus line 555 and identify the second occurrence as case 2. At that point, package fill/readback coverage was 221 English / 220 French values; the rule queue had six English and eight French targets without semantic IDs. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule38_amount_totals`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.


### T2 Schedule 38 repeated Part 5 lines 815 and 825 (2026-10-12)

Added both occurrences of lines 815 and 825 in each language as occurrence-aware decimal candidates. Exact bilingual labels distinguish case 1/2 and identify line 815 as the amount 5A less line 805 (zero floor), and line 825 as line 815 multiplied by 0.0125. Each mapping requires the source decimal format, exact XFA-to-PDF path, and a unique positive-area widget. Package readback coverage now includes 225 English / 224 French values; Bilingual PDF.js appearance checks pass for all supported values. The written-rule review queue leaves three English and five French targets without semantic IDs. Whole-form XFA support remains unsupported. See `_normalize_t2_schedule38_part5_repeated_lines`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.


### T2 Schedule 38 read-only line 501 outputs (2026-10-12)

Normalized Part 3 line 501 as the calculated result of Amount 3A minus Amount 3B (zero floor) and Part 4's copied line 501 value as read-only. Both bilingual mappings require the exact printed identifier, source label, explicit no-bind status, decimal picture, and unique exact-path widget. Reads return both occurrences; writes to either are rejected, and filling the supported writable inputs leaves both outputs unchanged. Package and PDF.js value gates continue to cover 225 English / 224 French writable values. At that point, full replay reported 2,845 unresolved XFA fields; Schedule 38 had 228/226 normalized widgets, 8/10 unclassified widgets, 35/37 unresolved XFA fields, and 27/29 unmapped widgets. SQLite integrity was `ok`, with zero foreign-key violations. Whole-form XFA remains unsupported. See `_normalize_t2_schedule38_line501_outputs`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.


### T2 Schedule 38 Part 5 constants and tax-year day count (2026-10-12)

Normalized the protected 365-day denominator and 0.0125 rate as read-only static decimal fields, verifying each exact stored value, protection flag, PDF path, and widget. The number of days in the tax year is a separate integer input from the adjacent line 825 amount occurrences. Tests read both constants in English/French, reject writes to all protected/calculated outputs, and fill/read the day count through the package; PDF.js confirms the supported writable set remains visible. Package and renderer checks cover 226 English / 225 French writable values. The full catalog replay reports 2,839 unresolved XFA fields; Schedule 38 has 231/229 normalized widgets, five/seven unclassified widgets, 32/34 unresolved XFA fields, and 24/26 unmapped widgets. See `_normalize_t2_schedule38_part5_static_and_day_count`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.

### T2 Schedule 38 additional amount cases and French Part 3 capital input (2026-10-12)

Mapped Amount 1A case 2, Amount 1B case 2, both Amount 1C cases, and Amount 2A case 2 in both languages with exact localized labels, decimal pictures, XFA paths, and PDF widgets. Added the French Part 3 capital-source field as a separate `part3_capital_source` key: its source label refers to one of lines 190, 171, 290, or 306, while English presents the equivalent input as Amount 3A. The distinct printed identifiers remain explicit instead of being forced into one line/box identity. Package tests cover the subsequent 232 writable values in both languages, and PDF.js verifies them. The full replay accounts for 2,827 unresolved XFA fields overall; Schedule 38 has 236 normalized widgets, 19 unmapped widgets, and 27 unresolved XFA fields per language, with no unclassified widgets. Whole-schedule XFA support remains unsupported. See `_normalize_t2_schedule38_amount_totals`, `specs/t2-schedule38-ingestion.md`, and `tests/test_t2_schedule38.py`.

### T2 Schedule 38 line 190 control classification (2026-10-12)

Evidence from the bilingual accessible labels, numeric XFA types, `/Tx` widgets, and PDF.js output shows that English `Note1_txt` is the writable line 190 amount, not the separate note button. The generic note-name classifier now leaves `_txt` leaves eligible for semantic mapping; the French line 190 widget is attached to the same `line:190` field ID. Package and PDF.js tests roundtrip line 190 in both languages, while the formula remains written-only. The French Part 3 capital-source field remains a distinct field key because it represents a different source identity. Whole-schedule support remains `unsupported_xfa`. See `cra_forms/catalog.py::_field_accounting_reason`, `_normalize_t2_schedule38_line190_input`, `tests/test_t2_schedule38.py`, and `specs/t2-schedule38-ingestion.md`.

The subsequent full 122-artifact replay reports 2,827 unresolved XFA fields overall. Schedule 38 now has 236 normalized widgets in each language, zero unclassified widgets, 19 unmapped widgets and 27 unresolved XFA paths per language; all 69 English and 66 French written-rule targets link to semantic fields. SQLite integrity is `ok`, with zero foreign-key violations. The artifact itself remains `unsupported_xfa` for whole-form IO.

### T2 Schedule 18 footnote control accounting (2026-10-12)

Classified the three remaining English `Footnote6_Number1/2/3` `/Btn` widgets as warning/footnote controls using the numbered-leaf naming pattern. They do not represent tax values. The bilingual Schedule 18 regression now confirms zero unclassified PDF fields, XFA fields, or widgets; all 154 semantic values remain unchanged. Focused schedule and catalog-report checks pass. The catalog-wide unresolved-XFA total remains 2,827; Schedule 18 retains 24 unresolved note/page-control paths per language and remains `unsupported_xfa` for whole-form IO.

### T2 Schedule 63 identity and Amount 1C inputs (2026-10-12)

Mapped the bilingual business number, corporation name, and fiscal-period-end headers with localized labels, exact XFA dataset paths, exact AcroForm aliases, and positive-area widgets. The date alias preserves the PDF's nested `Tax_y-e` group. Added both Amount 1C occurrences and Amounts 2A–9A per language with exact box labels and explicit no-bind AcroForm-only bindings. The archived Schedule 63 package test now roundtrips 105 fields and retains 68 written-only calculation targets; PDF.js verifies all 13 added values in both languages. The full replay reports 2,801 unresolved XFA fields overall; Schedule 63 has 105 normalized widgets, 103 unmapped widgets, 83/82 unclassified widgets, and 113 unresolved XFA paths per language. SQLite integrity is `ok` with zero foreign-key violations. Whole-schedule support remains unsupported.

### T2 Schedule 63 repeated Amount G inputs (2026-10-12)

Mapped both repeated Amount 2G–9G inputs per language using localized case labels, exact XFA paths, and unique AcroForm widgets. The package test roundtrips 121 values per language and PDF.js confirms all 29 selected fields render; the French Amount 2D case 1 label prints 2C and remains unmapped for review. The full 122-artifact replay reports 2,769 unresolved XFA fields overall. Schedule 63 has 121 normalized widgets, 87 unmapped widgets, 67/66 unclassified widgets, and 97 unresolved XFA paths per language; SQLite integrity is `ok` with zero foreign-key violations. Whole-schedule support remains unsupported.

### T2 Schedule 63 Amount B–F bindings and D ratios (2026-10-12)

Strengthened the existing Amount 2B–9B, 2C–9C, 2E–9E, and 2F–9F candidates with localized source-label checks and unique exact AcroForm paths. Added both repeated Amount 2D–9D ratios; the French Amount 2D first-case field remains unmapped because its label prints 2C. Corrected the French Amount 2D Case 2 binding from occurrence 0 to occurrence 1 while retaining English occurrence 0. Package readback now covers 137 English / 136 French fields; PDF.js verifies 77 / 76 selected visible values. The clean full replay reports 2,738 unresolved XFA fields across 122 artifacts, with SQLite integrity `ok` and no FK violations. Schedule 63 has 137/136 normalized widgets, 71/72 unmapped widgets, 51 unclassified widgets, and 81/82 unresolved XFA fields for English/French. Whole-schedule support remains unsupported.

### T2 Schedule 63 Part 10 calendar-day allocation inputs (2026-10-12)

Mapped the year-specific calendar-day counts and total-period day counts in Amounts 10A–10C as integers, plus their displayed ratio values as decimals. Each mapping requires its localized label, number picture, exact XFA path, and unique positive-area AcroForm widget; rule text remains written-only. Package tests roundtrip all candidates (146 English / 145 French), and PDF.js confirms 86 / 85 selected values render. Full replay reports 2,720 unresolved XFA fields across 122 artifacts. Schedule 63 has 146/145 normalized widgets, 62/63 unmapped widgets, 42 unclassified widgets, and 72/73 unresolved XFA paths for English/French; SQLite integrity is `ok` with zero FK violations. Whole-schedule support remains unsupported.

### T2 Schedule 63 Part 10 repeated source inputs (2026-10-12)

Mapped the repeated percentage and alternate-source amount inputs in Amounts 10D–10W (40 inputs per language) using exact bilingual label patterns and unique AcroForm aliases. The English `Amount_10H.Input1_10E` path is preserved as an explicit alias. Classified the “Notes 11 and 12” buttons as informational controls. Package readback covers 186 English / 185 French candidates, and PDF.js verifies 126 / 125 visible values. Full replay reports 2,640 unresolved XFA fields across 122 artifacts; Schedule 63 has 186/185 normalized widgets, 22/23 unmapped widgets, zero/one unclassified widgets, and 32/33 unresolved XFA paths for English/French. The one French unclassified widget is the Amount 2D label mismatch. SQLite integrity is `ok`, with zero foreign-key violations. Whole-schedule support remains unsupported.

### T2 Schedule 63 French Amount 2D source-label correction (2026-10-12)

Resolved the remaining French unclassified tax widget using two independent source facts: its exact XFA/PDF path is under `Amount_2D.Input1_2D`, and pinned page 2 text labels the printed row 2D with the 2B ÷ 2C instruction. The accessible XFA label still says 2C and is retained verbatim as the field description. The mapper applies the correction only when the pinned page text, full localized XFA label, value picture, no-bind state, and unique exact PDF widget all match. Package roundtrip and PDF.js render tests cover the corrected field. Full replay reports 2,639 unresolved XFA fields; Schedule 63 has 186 normalized widgets in each language, 22 unmapped widgets per language, zero unclassified widgets, and 32 unresolved XFA paths per language. SQLite integrity is `ok`, with zero FK violations. Whole-schedule support remains unsupported.

### T1 ON428 tax-bracket chart (2026-10-12)

Mapped the five-column, 35-cell bilingual ON428 chart (lines 2–8) using exact XFA paths, printed line identifiers, localized labels, unique AcroForm aliases, and one widget per field. The five columns are preserved as occurrences 0–4. Lines 3, 5, and 7 are read-only calculated outputs; the other 20 fields per language are writable. Package tests read all 35 values and boxes, fill and read back all 20 inputs, preserve output values, and reject writes to outputs. PDF.js independently verifies all 20 writable values in both languages. The full 122-artifact replay accounts for 35 additional widgets per language, reducing ON428 unclassified widgets from 72 to 37, and reports 2,569 unresolved XFA fields overall. Written chart instructions remain non-executable, and the whole form stays `unsupported_xfa`. SQLite integrity is `ok` with no foreign-key violations. See `specs/t1-ontario-schedule-5006c.md` and `tests/test_t1_ontario_schedule.py`.

### T1 ON428 health-premium worksheet table (2026-10-12)

Mapped the bilingual 19-cell health-premium table using stable semantic keys, localized bracket/formula labels, decimal format pictures, exact PDF aliases, and unique widgets. The three cells on worksheet line 2 and four cells each on lines 4, 6, 8, and 10 are preserved as user-entered values; written calculations remain non-executable. Package read/fill/readback checks cover all cells and bounding boxes in both languages; PDF.js independently checks appearance. The full replay accounts for these cells: ON428 now has 136 normalized widgets, 18 unclassified widgets, 22 unmapped widgets, and 27 unresolved XFA paths per language; catalog-wide unresolved XFA fields total 2,531. SQLite integrity is `ok` with no foreign-key violations. See `specs/t1-ontario-schedule-5006c.md` and `tests/test_t1_ontario_schedule.py`.

### T1 ON428 page-three repeated tax amounts (2026-10-12)

Mapped nine decimal fields with repeated printed identifiers: line 65 has two case values plus the Ontario surtax amount; lines 68, 77, and 80 each have two occurrences. Every mapping requires the exact path, matching printed identifier, localized label evidence, one AcroForm alias, and unique widget. Bilingual package read/fill/readback and PDF.js checks cover all nine. Written formula text remains non-executable. The full replay accounts for these cells: ON428 has 145 normalized widgets, 9 unclassified widgets, 13 unmapped widgets, and 18 unresolved XFA paths per language; the catalog reports 2,513 unresolved XFA fields overall. SQLite integrity is `ok` with no foreign-key violations. See `specs/t1-ontario-schedule-5006c.md` and `tests/test_t1_ontario_schedule.py`.

### T1 ON428 remaining amount widgets (2026-10-12)

Mapped the final nine unclassified widgets: line 1 in the main form and health worksheet, read-only eligible-dependant line 14, both line 24 cases, the line 13 transfer, two Schedule 9 donation source amounts, and line 89. Source amounts use stable `field_key`s because their identifiers refer to Schedule 9 inputs. Package tests read all nine values and boxes, fill/read back eight writable fields, preserve the read-only amount, and reject writes to it. PDF.js verifies all eight writable fields in both languages. The latest replay has 154 normalized widgets, zero unclassified widgets, four unmapped controls, and nine unresolved XFA paths per language; catalog-wide unresolved XFA fields total 2,495. SQLite integrity is `ok`, with no foreign-key violations. Whole-form XFA support remains unsupported. See `specs/t1-ontario-schedule-5006c.md` and `tests/test_t1_ontario_schedule.py`.

### T1 Ontario Worksheet ON428 age-amount cells (2026-10-12)

Mapped six previously unclassified cells in the bilingual 5006-D age-amount block. Two constants (maximum and income threshold) are read-only; the income source, subtraction, and two repeated calculation inputs are writable. The read-only line-5 percentage and line-7 output remain separately mapped. Tests verify all six descriptions and widget bounds, fill/readback of the four writable cells, unchanged read-only values, rejected writes, and PDF.js appearance. The latest replay increases 5006-D to 13 normalized widgets and reduces unclassified widgets from 70 to 64 per language; 67 unmapped widgets and 71 unresolved XFA paths remain. Catalog-wide unresolved XFA fields total 2,483. SQLite integrity is `ok` with zero foreign-key violations. See `specs/t1-ontario-worksheet-d-ingestion.md` and `tests/test_t1_ontario_worksheet_d.py`.

### T1 Ontario Worksheet ON428 dependant table (2026-10-12)

Mapped 15 bilingual cells for three dependants across worksheet lines 1–5 under parent line 58185. The three line-1 base amounts are read-only; the remaining 12 values are writable. Stable field keys retain the dependant/row identity without treating repeated parent XFA identifier 58185 as the cell identifier. Package tests verify all 15 values and boxes, write/read back all 12 inputs, protect the read-only values, and PDF.js confirms their appearance. The full replay reports 28 normalized widgets, 49 unclassified widgets, 52 unmapped widgets, and 56 unresolved XFA paths per language; catalog-wide unresolved XFA fields total 2,453. SQLite integrity is `ok` with zero foreign-key violations. See `specs/t1-ontario-worksheet-d-ingestion.md` and `tests/test_t1_ontario_worksheet_d.py`.

### T1 Ontario Worksheet ON428 dependant-care calculation (2026-10-12)

Mapped 14 bilingual line-58480 cells across worksheet lines 1–12, retaining both cases on lines 5 and 6. Lines 1, 2, and 4 are read-only; eleven fields are writable. Localized label checks validate line numbers and distinguish repeated cases. Package tests cover all 14 fields, read-only protection, bounding boxes, and read/fill/readback; PDF.js checks all eleven writable cells. The subsequent full replay totals are recorded in the cumulative worksheet update below. See `specs/t1-ontario-worksheet-d-ingestion.md` and `tests/test_t1_ontario_worksheet_d.py`.

### T1 Ontario Worksheet ON428 remaining calculation tables (2026-10-12)

Mapped the eight line-58440 child/attendant-care calculation cells, nine line-58729 medical-expense cells for three dependants, and five editable line-61520 credit source/intermediate cells in both languages. Exact XFA paths, localized row/dependant or amount labels, decimal pictures, unique AcroForm aliases, and one widget per cell are required; read-only constants and the separately mapped worksheet output totals stay distinct. English/French package tests verify field descriptions, bounding boxes, blank reads, fill/readback, and read-only protection where applicable. PDF.js appearance checks pass for all 19 writable calculation cells across the three blocks in each language. This cumulative replay later reaches complete widget accounting as recorded below. See `specs/t1-ontario-worksheet-d-ingestion.md`, `tests/test_t1_ontario_worksheet_d.py`, and `tests/test_pdfjs_render.py`.

### T1 Ontario Worksheet ON428 line-72 additional tax (2026-10-12)

Mapped all 13 intermediate line-72 tax widgets in English and French using exact XFA/PDF paths, decimal pictures, localized line/case/source evidence, and one widget per field. Occurrence-aware semantic keys preserve the two case values and source values without conflating them with the printed parent identifier 72. Package tests cover all 13 fields' descriptions, geometry, blank reads, and fill/readback; PDF.js verifies all 13 rendered values per language. The 122-artifact replay reports 77 normalized widgets and zero unclassified widgets per language on 5006-D; its three unmapped PDF widgets are Clear Data buttons, and its seven unresolved XFA paths are those controls plus page-number metadata. Catalog-wide unresolved XFA is 2,355. SQLite integrity is `ok`, with no FK violations. The declared 5006-D tax-field scope and complete CLI/renderer gates are recorded below.

### T1 ON428 Worksheet ON428 scoped end-to-end support (2026-10-12)

The bilingual scope manifests now define all 77 tax semantic fields on 5006-D: 65 writable values and 12 read-only values. The only excluded controls are the localized Clear Data action and page-number metadata, listed explicitly in each manifest. Ingestion validates the pinned PDF hash, scope counts, mapped widgets, absence of unclassified tax widgets, and exact excluded-control set before publishing `read` and `fill` capability as `supported`. The public CLI test runs ingest → describe → read all 77 fields → fill all 65 writable fields → read all 77 values, verifies the 12 read-only values remain unchanged, and validates the read contract schema in both languages. A separate PDF.js batch renders all 65 writable values in both languages. During this gate, a duplicate semantic binding for line 58440's line-7 output was found and removed; the output remains represented once under its canonical output field. The focused worksheet suite passes 18 tests. Tax calculations remain written-only and tax validation remains unimplemented. See `data/sources/t1-ontario/5006-d-fill-25{e,f}.manifest.json`, `tests/test_cli_runtime.py`, `tests/test_t1_ontario_worksheet_d.py`, and `tests/test_pdfjs_render.py`.

### T1 Ontario main return (5006-R) scoped end-to-end support (2026-10-12)

The 2025 Ontario main-return manifests now declare the tested 272-field tax scope: 256 writable fields and 16 read-only fields, bound to 283 widgets. The only unmatched PDF widgets are eight Clear Data action buttons; all unresolved XFA paths are page metadata and that action. Ingestion validates the pinned hash, semantic and widget counts, zero unclassified widgets, and exact exclusions. The existing public CLI gate performs ingest → describe → blank read of all 272 fields → fill all 256 writable fields → populated read of all fields and verifies all 16 read-only values stay unchanged. PDF.js independently confirms all 260 writable widget appearances and choice states in both languages. The same scoped capability validator now reports `supported` for 5006-R and 5006-D, so **two forms** in the 61-form/122-artifact catalog have tested bilingual read/fill capability. The complete tree replay and catalog report pass with SQLite integrity `ok` and zero foreign-key violations; catalog-wide unresolved XFA is 2,355, all counted across the remaining catalog. Tax rule evaluation remains outside scope. See the bilingual 5006-R manifests, `specs/story-t1-main-return.md`, `tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli`, and `tests/test_pdfjs_render.py::test_t1_all_writable_semantic_fields_render_bilingually`.

### T2 corporation return scoped end-to-end support (2026-10-12)

The current bilingual T2 return manifests declare 318 semantic fields: 317 writable values and the fixed read-only `RC` program prefix, bound to 346 widgets. Ingestion validates both pinned hashes, the field/widget counts, zero unclassified widgets, and 14 classified warning, informational, or action controls before marking read and fill `supported`. The public CLI test performs ingest → describe → full read → fill of all 317 values → full readback in English and French, preserves `RC`, rejects writes to it, and validates the read contract schema. PDF.js independently verifies all 317 writable values and choice states in both languages. T1 Schedule 3 (5000-S3) has scoped read/fill for all 107 bilingual semantic fields: 96 writable and 11 read-only, with 118 of 122 widgets mapped and four Clear Data actions excluded. Its CLI regression reads all 107 fields, fills and reads back all 96 writable values, preserves read-only values, validates the read schema, and rejects read-only writes; manifest drift is tested in both languages. Catalog accounting recognizes child widgets for single- and multi-select enums. Schedule 3 renderer coverage includes all 93 writable scalar fields, with dedicated tests for choice states; PDF.js checks are opt-in. T1 Schedule 8 now has scoped read/fill for all 199 mapped fields per language: 199 writable fields, 199 normalized widgets, zero unclassified controls, and 13 excluded action/note widgets accounted for by three exact XFA paths. Its CLI regression reads and fills all 199 values in each language; package tests exercise the full schedule with the T1 return. The existing PDF.js test checks all 199 values per language. T1 Schedule 13 now has scoped read/fill for all twelve bilingual line fields: eleven writable amounts and read-only line 5. Its CLI regression reads all twelve, fills and reads back the eleven writable values, preserves line 5, rejects writes to line 5, validates the read schema, and rejects manifest drift. The exact exclusions cover five action/note widgets and eight localized note, Clear Data, and page-metadata XFA paths; no tax-data fields or widgets remain unclassified. T1 Schedule 6 now has scoped read/fill for all 68 bilingual semantic candidates: 63 writable and five read-only, bound to 74 widgets. The gate validates five Clear Data and three footnote controls, plus the exact 14 unresolved XFA paths for controls and page metadata; no tax-data widgets or fields are unclassified. Its public CLI test reads all fields, roundtrips the 63 writable values, preserves read-only values, validates the read schema, and rejects read-only writes in both languages. The full focused suite passes 6 tests. T1 Schedule 5 now has scoped read/fill for 33 bilingual semantic fields: 24 writable values and nine calculated read-only values. Its full CLI and package roundtrip now includes the dependant's nine-digit SIN identifier, which earlier tests had normalized but omitted from writes. Eleven Clear Data and note widgets are explicitly excluded; no tax-data widgets are unclassified. The full PDF.js gate includes the SIN but could not run in this environment because Chromium lacks `libatk-1.0.so.0`. Tax calculations and applicability remain unevaluated for these schedules. Together with 5006-R, 5006-D, 5006-C, T2, and T1 Schedules 2, 3, 5, 6, 7, 8, 9, 11, 12, 13, and 15, **fifteen forms** now have tested bilingual scoped read/fill capability. A fresh complete-tree replay and report completed with 61 editions / 122 artifacts, SQLite integrity `ok`, zero foreign-key violations, and 2,355 unresolved XFA paths across the catalog. Tax calculation rules remain written-only; tax validation is unimplemented. See `specs/t2-main-return-scope.md`, `specs/t1-schedule3-ingestion.md`, `specs/t1-schedule5-ingestion.md`, `specs/t1-schedule6-ingestion.md`, `specs/t1-schedule8-ingestion.md`, `specs/t1-schedule9-ingestion.md`, `specs/t1-schedule13-ingestion.md`, the T2 and T1 Schedule 3/5/6/8/9/13 manifests, `tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli`, `tests/test_t1_schedule3.py::test_t1_schedule3_complete_scoped_contract_through_cli`, `tests/test_t1_schedule5.py::test_t1_schedule5_complete_scoped_contract_through_cli`, `tests/test_t1_schedule6.py::test_t1_schedule6_complete_scoped_contract_through_cli`, `tests/test_t1_schedule8.py::test_t1_schedule8_complete_scoped_contract_through_cli`, `tests/test_t1_schedule9.py::test_t1_schedule9_complete_scoped_contract_through_cli`, `tests/test_t1_schedule13.py::test_t1_schedule13_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_5000_s3_all_writable_scalar_fields_render_bilingually`.

### T4 protected-copy audit (2026-10-12)

The bilingual T4 CLI regression now verifies the 42 unclassified controls on the second printed copy against their corresponding Slip 1 fields. Their XFA dataset paths match Slip 1, their XFA access is protected, and their AcroForm widgets are read-only; they are retained as raw evidence and are not treated as independent writable slip inputs. The audit also pins two unresolved French path/label conflicts (the Slip1Box17A path is labelled Box 22; Slip1Box20 is labelled Box 52) and preserves mixed-language accessible labels without correction. This improves source evidence for a major T1 input document without claiming whole-form support: T4 remains `unsupported_xfa`, and its second-copy controls remain unclassified pending an explicit replica mapping model. The focused bilingual test passes (2 cases). See `specs/t4-slip-ingestion.md` and `tests/test_cli_runtime.py::test_t4_complete_mapped_input_slice_through_cli`.


### Protected-copy fill synchronization across slip families (2026-10-13)

The fill runtime now mirrors supplied Slip 1 values into exact protected native aliases across T3, T4, T4A, T4FHSA, and T5. A destination is eligible only when its XFA binding is explicitly global and unique, its dataset path and XFA input/control types match the editable source, its PDF field type matches, and its native field is read-only. T3 verifies every protected Slip 2/3 field whose dataset path matches a mapped semantic field; T5 verifies both additional copies; T4 verifies all 42 mapped values, including checkbox states. Bilingual T4A and T4FHSA tests verify their selected mapped values. These copies stay protected and excluded from independent input semantics, and PDF.js checks remain scoped to visible editable first-copy controls. The T3 end-to-end tests pass in both languages, as do the combined eight-case regression for the other slip families. The catalog count remains 52 supported bilingual editions because this is runtime synchronization for existing scoped inputs, not a new ingestion capability. See `cra_forms/runtime.py::_protected_duplicate_pdf_aliases`, `tests/test_t1_t3_input.py::test_t3_first_slip_roundtrips_and_box32_transfers_to_t1_line12010`, `tests/test_cli_runtime.py::test_t4_complete_mapped_input_slice_through_cli`, `tests/test_cli_runtime.py::test_t4a_identity_fields_through_public_cli`, `tests/test_t4fhsa_package_input.py::test_t4fhsa_box18_flows_into_schedule15_through_t1_package`, `tests/test_t1_t5_input.py::test_t5_editable_slip_fields_roundtrip_bilingually`, and the slip specs.

### T5 dynamic Box 30 to T1 line 12100 package path (2026-10-12)

The bilingual Federal Worksheet integration now sets T5 box 13 to zero and encodes boxes 14, 15, and 30 in the first three T5 other-information slots. Boxes 14 and 15 carry zero amounts; Box 30 carries the only nonzero source, `321.00`. A single T1 `fill-package` request reads the T5 pairs, routes Box 30 to worksheet line-12100 row 2 through the worksheet's sourced `supported_by` reference, generates the worksheet through explicit `document_outputs`, and transfers the caller-supplied worksheet row-11 value to T1 line 12100. Both generated PDFs pass exact readback in English and French. This verifies the input → worksheet → return path without implementing the worksheet calculation. New `document_outputs` support is limited to catalogued schedule/worksheet roles and requires explicit caller selection; applicability remains unevaluated. No dedicated T5 semantic field exists for Boxes 14, 15, or 30 because they are encoded in repeated slots; rule-aware discovery of other possible slot codes remains future work. See `specs/story-package-fill.md`, `specs/t1-t5-input.md`, and `tests/test_t1_federal_worksheet.py::test_t5_box30_through_federal_worksheet_transfers_to_t1_return`.

### T5 protected-copy dataset audit (2026-10-12)

The bilingual T5 ingestion test now checks all 23 controls on Slip 2 and all 23 on Slip 3 against Slip 1 by XFA dataset path. Every duplicate control is marked `protected` and shares its dataset path with a Slip 1 control, including paths whose visual/template hierarchy differs between copies. These controls remain raw evidence, not independent semantic input records. The test passes in both languages. T5 remains outside scoped read/fill support: 47 unresolved semantic XFA controls per language remain, and the Guide control is not a tax field. See `tests/test_t1_t5_input.py::test_t5_editable_slip_fields_roundtrip_bilingually` and `specs/t1-t5-input.md`.

### T1 Schedule 15 scoped end-to-end support (2026-10-12)

Schedule 15 now declares all 66 semantic fields in the bilingual manifests: 63 writable values and three read-only values bound to 66 widgets. The only unmatched controls are four localized Clear Data buttons and their shared XFA action path. Ingestion validates the pinned artifact hash, exact field/widget counts, absence of unclassified widgets, and exact action-control exclusions before setting read/fill to `supported`. The public CLI regression exercises ingest → describe → blank read of all 66 fields → fill all 63 writable values → populated readback, preserves the three read-only outputs, and validates both read contracts against the JSON Schema. The existing PDF.js test covers all 63 writable appearances; it could not be rerun in this environment because Chromium's required system libraries are missing. Fresh full-tree replay covers 122 artifacts, with SQLite integrity `ok`, zero FK violations, and 2,355 catalog-wide unresolved XFA paths. Tax calculations remain written-only. See `specs/t1-schedule15-ingestion.md`, the bilingual manifests, `tests/test_t1_schedule15.py::test_t1_schedule15_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_schedule15_all_writable_fields_render_bilingually`.

### T1 Schedule 11 scoped end-to-end support (2026-10-12)

Schedule 11 now declares all 31 tax fields in its bilingual manifests, with all 31 writable. The only out-of-scope widgets are two Clear Data buttons and the localized Line 9 note button; exact XFA paths and reasons are pinned per language. Ingestion validates the artifact hash, semantic/widget counts, zero unclassified widgets, and exact exclusions before reporting read/fill `supported`. The public CLI regression verifies blank reads, the explicit false default for Boolean box 32005, all 31 writable values, populated readback, and the JSON read schema in English and French. Negative tests confirm the gate rejects a changed semantic count or excluded path. The full Schedule 11 suite passes 7 tests. Existing PDF.js appearance coverage spans all 31 fields but could not be rerun because Chromium's required system libraries are missing. A fresh 122-artifact replay/report confirms 61 forms, SQLite integrity `ok`, zero foreign-key violations, and 2,355 catalog-wide unresolved XFA paths. Credit calculations remain unimplemented. See `specs/t1-schedule11-ingestion.md`, the bilingual manifests, `tests/test_t1_schedule11.py::test_t1_schedule11_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_schedule11_all_writable_fields_render_bilingually`.

### T1 Schedule 7 scoped end-to-end support (2026-10-12)

Schedule 7 now declares all 31 tax fields in the bilingual manifests, with all 31 writable. The only out-of-scope controls are four Clear Data widgets and the localized Line 15 note; the exact two XFA paths and control reasons are pinned per language. Ingestion validates artifact hash, semantic/widget counts, zero unclassified tax widgets, and exact exclusions before publishing read/fill `supported`. The public CLI test reads all 31 fields, checks the two explicit false checkbox defaults, fills every field, and verifies exact populated readback and the JSON schema in both languages. Negative tests reject a changed field count or excluded path. The full Schedule 7 suite passes 7 tests. The existing PDF.js test covers all 31 values but could not be rerun because Chromium's required system libraries are missing. Schedule arithmetic and HBP/LLP eligibility remain unimplemented. See `specs/t1-schedule7-ingestion.md`, the bilingual manifests, `tests/test_t1_schedule7.py::test_t1_schedule7_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_schedule7_all_mapped_fields_render_bilingually`.

### T1 Schedule 12 scoped end-to-end support (2026-10-12)

Schedule 12 now has scoped read/fill support for 85 bilingual semantic fields: 83 writable inputs and two read-only outputs, including the 75 row-specific receipt-table cells. The three unmatched widgets are Clear Data actions; the seven XFA exclusions comprise those actions and six localized page-number metadata fields. The manifests pin the exact exclusions, including language-specific page paths, and ingestion rejects count/path drift. The public CLI test reads all 85 fields, fills all 83 writable values, validates the read schema, and verifies the two read-only outputs remain unchanged in English and French. The focused Schedule 12 suite passes 6 tests. Its PDF.js test covers the 83 writable values but could not be rerun because Chromium's required system libraries are missing. Receipt normalization is field-level only; credit calculations remain unimplemented. See `specs/t1-schedule12-ingestion.md`, the bilingual manifests, `tests/test_t1_schedule12.py::test_t1_schedule12_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py`.

### T1 Schedule 2 scoped end-to-end support (2026-10-12)

Schedule 2 now exposes its full 16-field bilingual tax contract as supported: 13 writable inputs and three calculated read-only outputs (lines 6, 13, and 36100). Ingestion pins the artifact hashes, field/widget counts, three unmatched button controls, and five unresolved XFA paths (action, localized notes, and page metadata). The public CLI test fills and reads back all 13 writable inputs, preserves the three read-only values, validates the read schema, and rejects an attempted write to a calculated line. Negative tests reject changed manifest counts or exclusions. The focused Schedule 2 suite passes 7 tests. An opt-in PDF.js test now independently checks all 13 rendered input appearances after exact readback; current environment dependencies prevent running it. The capability validator now uses read-only binding classifications as well as XFA access flags, which is required for these AcroForm-only calculated fields. Tax arithmetic remains written-only; line 13's sourced transfer to T1 line 32600 copies supplied values and does not compute them. See `specs/t1-schedule2-ingestion.md`, the bilingual manifests, `tests/test_t1_schedule2.py::test_t1_schedule2_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_schedule2_all_writable_fields_render_bilingually`.

### 5006-C complete scoped read/fill and French decimal normalization (2026-10-12)

5006-C now supports its 154-field bilingual contract: 134 writable decimals and 20 read-only calculated/static values, bound one-to-one to 154 widgets. Four Clear Data actions and eight page-number metadata paths are excluded exactly by the source-pinned manifests; no tax widget remains unclassified. The public CLI test reads all 154 fields, fills all 134 inputs, preserves the 20 protected values, validates the read schema, and rejects a write to a calculated output. Its full form suite passes 9 tests; the added decimal-localization unit test also passes. A French blank read initially reported four chart outputs as conflicting because the XFA dataset used canonical `20957.60` while the PDF displayed `20 957,60`; runtime comparison now parses invariant XFA decimals separately from language-localized PDF strings, with direct regression coverage. The opt-in PDF.js test checks all 134 writable appearances but requires missing Chromium system libraries in the current environment. Schedule calculations remain written-only. See `specs/t1-ontario-schedule-5006c.md`, its bilingual manifests, `tests/test_t1_ontario_schedule.py::test_5006c_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_5006c_all_writable_tax_fields_render_bilingually`.

The wider regression also exposed a French Schedule 9 label variant, “montant moins élevé,” that was not recognized by the lesser-amount rule extractor. `_LESSER_AMOUNT_CONDITION` now recognizes that sourced wording, restoring the expected 23 written-only rule targets; the bilingual Schedule 9 package test passes again. Decimal comparison and rule extraction remain non-executable tax logic.

### 5000-D1 Federal Worksheet complete scoped read/fill (2026-10-12)

The Federal Worksheet now has scoped bilingual read/fill for its 226 semantic fields: 195 writable inputs and 31 read-only values, each bound to a normalized widget. The manifests pin the PDF hashes, exact field/widget counts, and exclusions for nine Clear Data actions and two note controls; page metadata remains unresolved but explicitly accounted for. There are no unclassified tax fields or widgets. The public CLI regression reads all 226 fields, fills every writable field, verifies exact populated readback and the read JSON schema, preserves read-only outputs, and rejects read-only writes in English and French. The focused worksheet suite passes all six tests, including package-transfer coverage and scope-drift rejection. An opt-in PDF.js gate now covers the visible appearance of all 195 writable fields in each language; it is skipped in this environment because Chromium lacks `libatk-1.0.so.0`. Tax arithmetic remains written-only. The D1 increment brought the supported bilingual scoped-form count to 16 across the 61 catalogued forms. See `specs/t1-federal-worksheet-ingestion.md`, the bilingual 5000-D1 manifests, `tests/test_t1_federal_worksheet.py::test_federal_worksheet_complete_scoped_contract_through_cli`, and `tests/test_pdfjs_render.py::test_t1_5000d1_all_writable_semantic_fields_render_bilingually`.

### 5006-S11 Ontario tuition schedule scoped end-to-end support (2026-10-12)

Ontario Schedule ON(S11) now has scoped bilingual read/fill for all nine localized decimal fields. Each artifact has 22 PDF fields, 10 widgets, and 12 XFA fields; the manifests pin one Clear Data action and two page-number metadata paths, with zero unclassified widgets or semantic fields. The public CLI regression validates the blank read, all nine writes, populated readback, bounding-box evidence, and JSON Schema in both languages. Scope-drift tests reject altered counts and excluded paths, while the existing ON428 package-transfer regression continues to pass. The refreshed full-tree report supports 17 bilingual forms across 61 catalogued forms / 122 artifacts; SQLite integrity is `ok` with zero foreign-key violations. Calculation instructions remain written-only. See `specs/t1-ontario-schedule11-ingestion.md`, `tests/test_t1_ontario_schedule.py::test_5006_s11_complete_scoped_contract_through_cli`, and `tests/test_t1_schedule11.py`.

### T2 Schedule 23 complete scoped read/fill (2026-10-12)

T2SCH23 now has scoped bilingual read/fill for all 34 semantic fields: 33 writable values and read-only filing-date instruction line 025. Its five-row, six-column allocation table retains row/column identities and sourced bilingual descriptions; line 075's two radio widgets normalize to one Boolean field. Manifest scopes pin the Clear Data and footnote controls and their localized XFA paths. Public CLI tests read all 34 fields, fill all 33 writable values, verify exact readback and bounding-box evidence, preserve line 025, reject writes to it, and validate both read results against JSON Schema. Scope-drift tests reject changed field counts and exclusions. The opt-in PDF.js test covers all writable values and both radio states, but was skipped in this environment. The latest full-tree report supports 18 bilingual scoped forms across 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. Allocation and eligibility rules remain written-only. See `specs/t2-schedule23-ingestion.md`, `tests/test_t2_schedule23.py`, and `tests/test_pdfjs_render.py::test_t2_schedule23_all_writable_fields_and_radio_states_render_bilingually`.

### T2 Schedule 55 complete scoped read/fill (2026-10-12)

T2SCH55 now supports all 15 bilingual semantic fields for scoped reads and writes. The existing package tests fill and read all 15 fields alongside T2; public CLI tests additionally validate the blank and populated full reads against the JSON Schema. Each language accounts for 15 mapped widgets and explicitly excludes only the Clear Data action and two note controls, with no unclassified widgets or fields. The manifest gate pins those three control paths and rejects count/path drift. The existing opt-in PDF.js check covers every field, while written-only tax instructions remain non-executable. Fresh replay/report supports 19 bilingual forms across 61 catalogued forms and 122 artifacts; SQLite integrity is `ok` with zero foreign-key violations. See `specs/t2-schedule55-ingestion.md`, `tests/test_t2_schedule55.py::test_t2_schedule55_complete_scoped_contract_through_cli`, `tests/test_t2_schedule55.py::test_t2_schedule55_all_candidates_roundtrip_in_package`, and `tests/test_t2_schedule55.py::test_t2_schedule55_all_candidates_render_bilingually`.

### T2 Schedule 56 complete scoped read/fill (2026-10-12)

T2SCH56 now supports all 15 bilingual semantic fields for scoped read/fill. Its amount codes A–G, repeated lines 205/210, line 200, corporation name, business number, and tax-year-end fields are covered. The manifests pin the Clear Data action, five informational notes, and two page metadata paths; all tax-data widgets are classified. The existing T2 package tests roundtrip all fields, while the public CLI test verifies unfiltered blank and populated reads, all 15 writes, read-schema validation, geometry evidence, and ISO date readback with compact PDF serialization. Scope-drift checks reject field-count and excluded-path changes. PDF.js appearance coverage exists for all 15 fields but is opt-in. The latest full-tree replay supports 20 bilingual forms across 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. Tax calculations remain written-only. See `specs/t2-schedule56-ingestion.md` and `tests/test_t2_schedule56.py`.

### T2 Schedule 24 complete scoped read/fill (2026-10-12)

T2SCH24 now supports the full 56-field bilingual contract: 27 text fields, 12 dates, and 17 Boolean options. Manifests pin the Clear Data action and two page-number metadata paths; all 56 tax fields and widgets are accounted for. The existing package tests exercise all fields alongside T2, and public CLI tests validate full blank/populated reads, all 56 writes, false defaults, geometry evidence, and the JSON Schema in English and French. Manifest-drift tests reject count/path changes. The opt-in PDF.js batch covers all text, dates, and Boolean states. Tax applicability and calculations remain written-only. Fresh replay/report now supports 21 bilingual forms among 61 catalogued forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule24-ingestion.md`, `tests/test_t2_schedule24.py::test_t2_schedule24_complete_scoped_contract_through_cli`, and `tests/test_t2_schedule24.py::test_t2_schedule24_repeated_row_roundtrips_in_bilingual_package`.

### T2 Schedule 2 complete scoped read/fill (2026-10-12)

T2SCH2 now supports scoped bilingual read/fill for all 114 semantic fields. The full contract covers amount codes, printed lines, the carryforward table, six origin dates, corporation identity, and tax year-end. Four Clear Data widgets and five explanatory notes are excluded; page-number metadata and the English internal hyphenation property are also explicitly accounted for, leaving no unclassified tax data. The existing T2 package test fills and reads all 114 fields. Public CLI tests additionally validate blank/populated reads, exact fill readback, bounding-box evidence, excluded-control records, and the JSON Schema in both languages. Manifest-drift tests reject altered counts and excluded paths. The opt-in PDF.js gate covers all 114 values. Written tax rules remain non-executable. Fresh replay/report supports 22 bilingual forms among 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule2-ingestion.md` and `tests/test_t2_schedule2.py`.

### Ontario ON-BEN (5006-TG) scoped end-to-end read/fill (2026-10-12)

ON-BEN now supports scoped bilingual read/fill for all 35 semantic values: ten existing line fields, 24 repeated payment-row cells, and the conditional spouse address. Both manifests pin exact PDF hashes, 35 semantic/widget mappings, two Clear Data widgets, and five unresolved XFA paths (the localized action plus page metadata); scope-drift tests reject altered counts and paths. Public CLI tests read the full blank form, fill all 35 values, validate JSON Schema, and confirm exact populated readback in English and French. The ON-BEN and ingest-tree regression suites pass (12 tests). The existing PDF.js gate checks the month-count appearance in both languages, not every field. ON-BEN does not transfer values into T1, determine eligibility, or calculate benefits. The refreshed full-tree report supports 23 bilingual forms among 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t1-ontario-onben-ingestion.md` and `tests/test_t1_ontario_onben.py`.

### T2 Schedule 91 scoped end-to-end read/fill (2026-10-12)

Schedule 91 now supports all 77 bilingual semantic fields, with 93 normalized widgets per language because repeated fields and the line 111 jurisdiction enum use multiple widgets. The manifests pin the PDF hashes, three excluded widgets (two Clear Data actions and one warning note), seven English / six French excluded XFA paths, and zero unclassified widgets. Full CLI tests validate blank reads, fill all 77 values, confirm populated readback and JSON Schema, and verify the 19 option nodes are accounted under the line 111 enum. Runtime read accounting now recognizes AcroForm radio-option sibling nodes even when the XFA structure exposes no enum parent, so full reads return the 77 semantic fields rather than option leaves as unmapped fields. The Schedule 91 suite passes all seven tests. The accessible-label rule extractor currently retains two written-only instructions in each language (line 125 sum and line 196 withholding question); tax logic remains non-executable. The refreshed full-tree replay supports 24 bilingual form editions across 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule91-ingestion.md` and `tests/test_t2_schedule91.py`.

### T2 Schedule 43 scoped end-to-end read/fill (2026-10-12)

Schedule 43 now supports all 68 bilingual semantic fields: 65 writable values and three protected values (the instructed line 116 area and two source-prepopulated amounts). The per-language manifests pin source hashes, 69 normalized widgets, three Clear Data actions, seven page metadata paths, and zero unclassified widgets. Full CLI tests read all 68 fields, fill all 65 writable inputs, preserve protected values, validate the read schema, and reject a protected write in English and French. The package/readback and full Schedule 43 test suite pass (7 tests); the opt-in renderer already covers the 65 writable values. Applicability and tax arithmetic remain unevaluated. Fresh full-tree replay supports 25 bilingual form editions across 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule43-ingestion.md` and `tests/test_t2_schedule43.py`.

### T2 Schedule 68 scoped end-to-end read/fill (2026-10-12)

Schedule 68 now supports all 45 bilingual semantic fields, including its 30 related-group table cells and two yes/no groups. The manifests pin the artifact hashes, 47 normalized widgets, four excluded widgets (two Clear Data actions and two informational notes), seven excluded XFA paths, and zero unclassified fields/widgets. Public CLI tests read all 45 fields, fill all writable values, verify exact readback and JSON Schema in English and French, and reject manifest count/path drift. Package tests and the existing opt-in PDF.js gate also cover the full field set; the focused suite passes all seven tests. Formula descriptions remain written-only. A fresh full-tree replay supports 26 bilingual form editions across 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule68-ingestion.md` and `tests/test_t2_schedule68.py`.

### T2 Schedule 67 scoped end-to-end read/fill (2026-10-12)

Schedule 67 now supports all 55 bilingual semantic fields, including the 30-cell related-group table and repeated amount/line occurrences. The manifests pin both artifact hashes, 56 normalized widgets, six excluded widgets (two Clear Data actions and four informational notes), nine excluded XFA paths, and zero unclassified tax controls. Public CLI tests validate full blank reads, all 55 writes, populated readback, and the read JSON Schema in English and French; scope-drift tests reject field-count and excluded-path changes. Existing package roundtrips and five written-only localized rules remain covered; tax calculations are not executed. The Schedule 67 suite passes all seven tests. Fresh full-tree replay now supports 27 bilingual form editions across 61 forms / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule67-ingestion.md` and `tests/test_t2_schedule67.py`.


### T2 Schedule 1 scoped end-to-end read/fill (2026-10-12)

Schedule 1 now has a pinned bilingual capability scope for all 145 semantic fields. The public CLI reads the full blank form, fills all 145 values, validates read results against the shared schema, and verifies exact populated readback in both languages. Four Clear Data widgets and page/internal metadata XFA paths are explicitly excluded; the scope gate rejects field-count and excluded-path drift. The focused tests pass 12 cases (one renderer case deselected); written tax reconciliation remains non-executable. See `specs/t2-schedule1-ingestion.md` and `tests/test_t2_discovered_schedules.py::test_t2sch1_complete_scoped_contract_through_cli`.

### T2 Schedule 20 scoped end-to-end read/fill (2026-10-12)

Schedule 20 now supports all 176 bilingual tax fields through the public CLI. Blank reads, full value writes, exact readback, and JSON Schema checks cover both languages. The manifest pins 11 Clear Data/help/footnote widgets and five XFA control paths as exclusions; scope-drift tests reject changed counts or paths. Its suite passes seven tests. The 37 English and 33 French sourced rules remain written-only. Together with Schedule 1, a full catalog replay supports 29 bilingual form editions across 61 form editions / 122 artifacts with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule20-ingestion.md` and `tests/test_t2_schedule20.py::test_t2_schedule20_complete_scoped_contract_through_cli`.

### T2 Schedule 21 scoped end-to-end read/fill (2026-10-12)

Schedule 21 now supports all 247 bilingual semantic fields. Public CLI tests read all fields from the blank form, fill them, validate the shared read schema, and verify exact populated readback in English and French. The manifests pin the artifact hashes, 18 excluded widgets (five Clear Data actions and thirteen localized note controls), and 24 XFA exclusions including page metadata; no field or widget is unclassified. Both field-count and exclusion-path drift are rejected. The full focused suite passes six tests, while Schedule 21 formulas and package choices remain written-only. A fresh complete-tree replay confirms 30 bilingual supported form editions across 61 editions / 122 artifacts, SQLite integrity `ok`, and zero foreign-key violations. See `specs/t2-schedule21-ingestion.md` and `tests/test_t2_schedule21.py`.


### T2 Schedule 141 scoped end-to-end read/fill (2026-10-12)

Schedule 141 now supports all 39 bilingual semantic fields: 24 Boolean answers, ten amounts, three text values, a business number, and fiscal-year-end. Public CLI tests read all fields from blank PDFs, check the JSON schema and control accounting, fill each value, and confirm exact readback in both languages. The manifests pin 54 normalized widgets, four excluded Clear Data/warning widgets, and seven excluded XFA paths for actions, warnings, and page metadata; no tax fields or widgets are unclassified. The existing T2 package roundtrip remains covered. The complete focused suite passes six tests. A fresh replay of all 122 artifacts supports 31 bilingual form editions, with SQLite integrity `ok` and zero foreign-key violations. Applicability and GIFI calculations remain unevaluated. See `specs/t2-schedule141-ingestion.md` and `tests/test_t2_schedule141.py`.


### T2 Schedule 58 scoped end-to-end read/fill (2026-10-12)

Schedule 58 now supports all 128 bilingual semantic fields: 58 writable inputs and 70 protected calculated outputs. Public CLI tests read every field from blank PDFs, fill the 58 writable values, validate JSON Schema, verify exact input readback, and confirm all 70 read-only values are preserved in English and French. The manifests pin 129 normalized widgets, ten excluded action/endnote widgets, fifteen excluded XFA paths, and zero unclassified controls; drift tests reject changed field counts or exclusions. The focused suite passes six tests, with six optional PDF.js cases skipped. A fresh replay of all 122 artifacts supports 32 bilingual form editions, with SQLite integrity `ok` and zero foreign-key violations. Eligibility, credit arithmetic, and calculated outputs are not executed. See `specs/t2-schedule58-ingestion.md` and `tests/test_t2_schedule58.py`.


### T2 Schedule 18 scoped end-to-end read/fill (2026-10-13)

Schedule 18 now supports all 154 bilingual writable semantic fields. CLI tests read every blank field with geometry evidence, classify the 24 excluded controls, validate the shared read schema, fill all values, and confirm exact populated readback in English and French. The manifests pin 154 normalized widgets, 19 excluded action/warning widgets, and 24 XFA paths for Clear Data actions, warning notes, and page metadata; no tax-data fields or widgets are unclassified. Scope-drift tests reject changes to field counts and excluded paths. The focused test file passes five tests. A fresh 122-artifact catalog replay supports 33 bilingual form editions, with SQLite integrity `ok` and zero foreign-key violations. Written formulas and transfers remain non-executable. See `specs/t2-schedule18-ingestion.md` and `tests/test_t2_schedule18.py`.


### T2 Schedule 3 scoped end-to-end read/fill (2026-10-13)

Schedule 3 now supports reading all 154 semantic fields and filling the verified writable fields in English and French. The public CLI reads every blank field with evidence, validates the shared schema, fills 149 English / 154 French values, and verifies complete readback. The five English line 235 fields are read through their exact printed-label-aligned AcroForm widgets, remain unchanged during fills, and continue to reject independent writes because they share XFA dataset paths with line 230. The bilingual manifests pin those five shared aliases, 155 normalized widgets, nine excluded action/warning widgets, and 15 excluded XFA paths; no other tax data is unclassified. Scope-drift checks reject altered field counts or exclusions. The focused suite passes five tests, including package generation. Fresh replay supports 34 bilingual form editions across all 61 editions / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule3-ingestion.md` and `tests/test_t2_schedule3.py`.


### T2 Schedule 5 scoped end-to-end read/fill (2026-10-13)

Schedule 5 now supports all 322 bilingual tax-data fields through the public CLI. Both language tests validate the full blank-read JSON Schema, fill every semantic field, and verify exact populated readback. The manifests pin 322 writable fields and normalized widgets, 27 excluded action/note widgets, and 36 excluded XFA paths for page metadata, Clear Data actions, warning controls, and informational notes; the capability gate requires zero unclassified fields or widgets and rejects scope drift. Existing package tests continue to roundtrip every candidate and preserve bilingual T2 package generation. The focused suite passes nine tests. A fresh 122-artifact replay now supports 35 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Schedule 5 formulas remain written-only. See `specs/t2-schedule5-ingestion.md` and `tests/test_t2_schedule5.py`.


### T2 Schedule 7 scoped end-to-end read/fill (2026-10-13)

Schedule 7 now supports all 235 bilingual tax-data fields through the public CLI. Both language tests validate the full blank-read JSON Schema, fill every semantic field, and verify exact populated readback. The manifests pin 235 writable fields and normalized widgets, 26 excluded action/note widgets, and 35 excluded XFA paths for page metadata, Clear Data actions, localized notes, and endnotes; the capability gate requires zero unclassified fields or widgets and rejects scope drift. Existing package tests continue to roundtrip every candidate and T2 package generation. The focused suite passes eight tests. A fresh 122-artifact replay now supports 36 bilingual form editions across all 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Formula instructions and calculated totals remain written-only. See `specs/t2-schedule7-ingestion.md` and `tests/test_t2_schedule7.py`.


### T2 Schedule 12 scoped end-to-end read/fill (2026-10-13)

Schedule 12 now supports all 525 bilingual tax-data fields through the public CLI. Both language tests validate the full blank-read JSON Schema, fill every semantic field, and verify exact populated readback. The manifests pin 525 writable fields and normalized widgets, 40 excluded action/note widgets, and 51 excluded XFA paths for page metadata, Clear Data actions, and informational notes; the capability gate requires zero unclassified fields or widgets and rejects scope drift. Existing direct roundtrip coverage checks localized provenance, all value types, exact geometry, and zero-versus-blank behavior. The focused suite passes five tests. A fresh 122-artifact replay now supports 37 bilingual form editions across all 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Tax formulas and validation remain unimplemented. See `specs/t2-schedule12-ingestion.md` and `tests/test_t2_schedule12.py`.


### T2 Schedule 4 scoped end-to-end read/fill (2026-10-13)

Schedule 4 now has a declared bilingual contract for all 370 semantic fields. Public CLI tests read and validate the full read schema, fill 354 writable values, and verify exact readback while preserving 16 read-only values (15 static `RZ` account markers and protected line 4C). Manifests pin 370 normalized widgets, 24 excluded action/note widgets, and 33 English / 32 French excluded XFA paths, including page counters and internal layout metadata; no tax data is unclassified, and drift tests reject changed scope counts or exclusions. The focused suite passes all six tests. Fresh replay of all 122 artifacts supports 38 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Tax calculations and rule execution remain out of scope. See `specs/t2-schedule4-ingestion.md` and `tests/test_t2_schedule4.py`.


### T2 Schedule 38 scoped end-to-end read/fill (2026-10-13)

Schedule 38 now has a declared bilingual contract for all 236 semantic fields. Public CLI tests read and schema-validate every field, fill 232 writable values, and verify exact readback while preserving four read-only static/calculated fields. Manifests pin 236 normalized widgets, 19 excluded action/note widgets, and 27 excluded XFA paths; no tax data is unclassified, and scope-drift tests reject changed field counts or exclusions. The focused suite passes six tests, with two optional PDF.js tests skipped. Fresh replay of all 122 artifacts supports 39 bilingual form editions across all 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Sourced formulas remain written-only. See `specs/t2-schedule38-ingestion.md` and `tests/test_t2_schedule38.py`.


### T2 Schedule 130 scoped end-to-end read/fill (2026-10-13)

Schedule 130 now has a declared bilingual contract for all 466 semantic fields. Public CLI tests read and schema-validate the complete contract, fill 461 writable values, and verify exact readback while preserving five read-only `RZ` account markers. Manifests pin 468 normalized widgets, 18 excluded action/note widgets, and 33 excluded XFA paths; no tax data is unclassified, and scope-drift tests reject changed counts or exclusion paths. The full discovered-schedule suite had one stale Schedule 125/141 capability-status assertion; after correcting it, the rerun passed, alongside the other 16 passing cases. A fresh 122-artifact replay supports 40 bilingual form editions across all 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Notes and tax formulas remain written-only. See `specs/t2-schedule130-ingestion.md` and `tests/test_t2_discovered_schedules.py`.


### T2 Schedule 78 scoped end-to-end read/fill (2026-10-13)

Schedule 78 now supports all 201 bilingual tax-data fields through the public CLI. English and French tests validate full blank reads against the shared schema, verify evidence and geometry, fill every field, and confirm exact readback. The manifests pin 203 normalized widgets, 21 excluded controls, and 28 English / 29 French excluded XFA paths; no tax-data fields or widgets are unclassified, and scope-drift checks reject changed field counts or exclusion paths. Unlabeled XFA enum values are accepted only when their complete saved-value sequence matches the native AcroForm `/Opt` export sequence, recorded as `verified_native_pdf_export_order`. The focused suite passes six tests. Fresh replay of all 122 artifacts supports 41 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Written tax rules remain non-executable. See `specs/t2-schedule78-ingestion.md` and `tests/test_t2_schedule78.py`.


### T2 Schedule 27 scoped end-to-end read/fill (2026-10-13)

Schedule 27 now supports all 148 bilingual semantic fields through the public CLI. English and French tests validate complete blank reads against the shared schema, fill all values, and verify exact readback. The manifests pin 148 normalized widgets, 45 excluded action/note/warning widgets, and 55 excluded XFA paths for controls and page metadata; no tax-data fields or widgets are unclassified, and drift checks reject changed field counts or exclusion paths. Existing bilingual package generation and PDF.js appearance checks remain in place; formulas and thresholds are preserved as written-only rules. Fresh replay of all 122 artifacts supports 42 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule27-ingestion.md` and `tests/test_t2_schedule27.py`.


### T2 Schedule 125 scoped end-to-end read/fill (2026-10-13)

Schedule 125 now supports all 321 bilingual semantic fields through the public CLI: 314 writable inputs and seven protected read-only identifiers. English and French tests validate full blank reads against the shared schema, fill every writable field, verify exact populated readback, and confirm read-only values remain unchanged. The manifests pin 321 normalized widgets, 16 excluded Clear Data/warning controls, and 19 excluded XFA paths; no tax-data fields or widgets are unclassified, and scope-drift tests reject changed counts or paths. GIFI row codes remain strings and tax validation remains unimplemented. Existing T2 package generation and GIFI guide/code lookups remain covered. A fresh full-tree replay supports 43 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule125-ingestion.md` and `tests/test_t2_schedule125.py`.


### T2 Schedule 31 scoped end-to-end read/fill (2026-10-13)

Schedule 31 now supports all 278 bilingual semantic fields through the public CLI. Both language tests validate complete blank reads against the shared schema, fill all values, and verify exact readback, including all seven localized Boolean groups. The manifests pin 285 normalized widgets, 25 excluded controls, and 16 English / 15 French excluded XFA paths; no fields or widgets are unclassified, and drift checks reject changed field counts or exclusion paths. Existing package generation, cross-schedule transfer evidence, and PDF.js appearance coverage remain. The formula and credit applicability rules stay written-only. A fresh full-tree replay supports 44 bilingual form editions across all 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule31-ingestion.md` and `tests/test_t2_schedule31.py`.


### T2 Schedule 63 archived-edition scoped read/fill (2026-10-13)

The archived 2025 Schedule 63 edition now supports all 186 bilingual semantic fields through the public CLI. Tests validate complete blank reads against the shared schema, fill every field, verify exact readback, and reject scope drift in both languages. Manifests pin 186 normalized widgets, 22 excluded action/note controls, and 32 excluded XFA paths per language; no fields or widgets are unclassified. The catalog retains the CRA's archived/no-longer-current metadata. Existing package generation, written-only calculation instructions, and PDF.js appearance tests remain. A fresh 122-artifact replay supports 45 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule63-ingestion.md` and `tests/test_t2_schedule63.py`.


### T2 Schedule 100 scoped end-to-end read/fill (2026-10-13)

Schedule 100 now supports all 221 bilingual semantic fields through the public CLI: 220 writable fields and one protected read-only GIFI identifier. The full read validates against the shared schema; filling all writable values verifies exact readback and preserves the static identifier. The manifests pin 221 normalized widgets, six excluded action/warning widgets, and nine excluded XFA paths per language; no fields or widgets are unclassified, and scope-drift tests reject altered field counts or exclusions. Existing T2 package generation, localized GIFI code lookup, and written-only guidance remain covered. The 56-code lookup is explicitly limited to common codes. A fresh full-tree replay supports 46 bilingual form editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t2-schedule100-ingestion.md`, `tests/test_t2_schedule100.py`, and the GIFI regression suites.


### T2 Schedule 8 scoped end-to-end read/fill (2026-10-13)

Schedule 8 now supports all 183 bilingual semantic fields through the public CLI. English and French tests validate complete blank reads against the shared schema, fill every field, and confirm exact readback. Each manifest pins 184 normalized widgets, 20 excluded action/informational widgets, and 25 excluded XFA paths; no tax-data fields, widgets, PDF fields, or XFA nodes are unclassified. Strict parent-to-widget accounting resolves French AcroForm parent names only when every descendant widget has the same known non-tax-control classification. Scope-drift tests reject changed field counts or exclusion paths. The focused suite and package regression pass eight tests; a fresh 122-artifact replay now supports 47 bilingual editions across all 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Calculation instructions remain written-only. See `specs/t2-schedule8-ingestion.md` and `tests/test_t2_schedule8.py`.


### T2 Schedule 97 scoped end-to-end read/fill (2026-10-13)

Schedule 97 now supports its six normalized bilingual fields through the public CLI. English and French tests validate full blank reads against the shared schema, fill all six values, and confirm exact readback; package roundtrips and the all-11-choice enum checks remain covered. A repeated global XFA checkbox is accounted as the existing line 300 Box 06 option only when its localized label, saved value, line identifier, and verified enum mapping agree; the alias evidence remains in `describe`. Each manifest pins 17 normalized widgets, two excluded Clear Data widgets, and five excluded action/page-metadata XFA paths. All PDF, widget, and XFA records are accounted, and scope-drift tests reject changed fields or exclusions. The focused schedule/catalog tests pass 10 cases (two opt-in renderer cases skipped). A fresh 122-artifact replay supports 48 bilingual editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Written tax instructions remain non-executable. See `specs/t2-schedule97-ingestion.md` and `tests/test_t2_schedule97.py`.


### T1 Ontario Schedule ON(S2) scoped end-to-end read/fill (2026-10-13)

ON(S2) now supports all 14 bilingual tax-data fields through the public CLI. The added fields map the line 5 ON428 operand, line 8, and both explicitly labelled line 9 occurrences through exact no-bind XFA labels and unique AcroForm widgets. Tests validate complete blank reads, fill all 14 amounts, and verify exact readback; the existing package test also transfers line 11 to ON428 without computing it. The manifests pin 14 normalized widgets and exclude one Clear Data action plus page-number metadata; no tax-data PDF fields, widgets, or XFA nodes are unclassified. Both PDF.js renderer cases verify all 14 values are visible. Nine schedule/catalog tests pass. A fresh 122-artifact replay supports 49 bilingual editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Calculation and eligibility rules remain written-only. See `specs/t1-ontario-schedule2-ingestion.md`, `tests/test_t1_ontario_schedule2.py`, and `tests/test_pdfjs_render.py`.


### T1 Ontario CARE Schedule ON479-A scoped end-to-end read/fill (2026-10-13)

CARE now supports all 12 bilingual tax-data fields through the public CLI. The four added family-income chart inputs map lines 1 and 3 in separate You/Supporting persons occurrences; line 1 uses an evidence-checked nested numeric PDF alias, and line 3 uses explicit no-bind XFA paths with exact AcroForm widgets. Tests validate complete blank reads, geometry, fill of every value, exact readback, and manifest scope drift; the existing package test still transfers supplied line 8 to ON479 without calculating the credit. Manifests pin 12 normalized widgets, two excluded Clear Data controls, and five page/control XFA paths; no tax fields or widgets are unclassified. PDF.js confirms all 12 fields render in both languages. The combined catalog/schedule tests pass nine cases and both renderer cases pass. A fresh 122-artifact replay supports 50 bilingual editions across 61 catalogued editions, with SQLite integrity `ok` and zero foreign-key violations. Calculation instructions remain written-only. See `specs/t1-ontario-care-ingestion.md`, `tests/test_t1_ontario_care.py`, and `tests/test_pdfjs_render.py`.


### T1 Ontario Credits (ON479) scoped end-to-end read/fill (2026-10-13)

ON479 now supports all 29 bilingual semantic fields, including 26 writable fields and three protected read-only fields. The two line 12 amounts use distinct occurrences and exact no-bind XFA paths; line 63265 is normalized as one Yes/No enum with verified shared XFA data and both native button widgets. The scope pins 30 normalized widgets and excludes the Clear Data action and four page-counter fields, with no tax-data widgets unclassified. The English and French integration cases each fill and read back all 26 writable fields with widget geometry, reject capability-scope drift, and preserve the caller-supplied line 21 transfer to T1 line 47900. Independent PDF.js line 21 visibility checks pass in both languages. A fresh replay of all 122 artifacts supports 51 bilingual editions across 61 catalogued editions; SQLite integrity is `ok` with zero foreign-key violations. Rule logic remains written-only. See `specs/t1-ontario-credits-ingestion.md`, `tests/test_t1_ontario_credits.py`, and `tests/test_pdfjs_render.py`.


### T1 Ontario LIFT Schedule ON428-A (5006-A) scoped end-to-end read/fill (2026-10-13)

ON428-A now supports all 47 bilingual semantic fields: 41 writable fields and six protected read-only fields. The six repeated amount pairs on lines 9, 12, 19, 24, 27, and 40 map by localized occurrence labels and exact no-bind paths; lines 6 and 21 keep their unique XFA dataset paths and use verified nested numeric PDF aliases. Scope manifests pin 47 normalized widgets and exclude two Clear Data controls plus page metadata, with no tax-data fields or widgets unclassified. English and French tests fill/read back every writable amount with widget geometry, reject scope drift, and preserve the existing package transfer from T1 line 10100 and to ON428 line 62140. PDF.js confirms all 41 writable values are visible in both languages. A fresh replay of all 122 artifacts supports 52 bilingual editions across 61 catalogued editions; SQLite integrity is `ok` with zero foreign-key violations. Rule logic remains written-only. See `specs/t1-ontario-lift-ingestion.md`, `tests/test_t1_ontario_lift.py`, and `tests/test_pdfjs_render.py`.


### T1 supporting input T4 scoped end-to-end read/fill (2026-10-13)

T4 now supports its bilingual 2025 Slip 1 input slice: 42 semantic/writable fields per language, with the second printed copy retained as 42 verified protected aliases rather than duplicate inputs. Both manifests pin 42 normalized widgets, 44 unmapped widgets (the aliases plus two Clear Data controls), zero unclassified widgets, and one excluded XFA action path. Existing CLI tests fill/read every mapped field and verify synchronized protected-copy values; scope-drift tests reject altered field counts and exclusions. The T1 package regression still transfers a supplied T4 box into T1 without aggregation or calculation. A full replay supports 55 bilingual form editions across 61 catalogued editions / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. PDF.js now confirms all 42 mapped Slip 1 values in both languages. Chromium ran with Ubuntu shared libraries extracted under `/tmp`; system packages were not changed. See `specs/t4-slip-ingestion.md`, `tests/test_cli_runtime.py::test_t4_complete_mapped_input_slice_through_cli`, `tests/test_t4_capability_scope.py`, and `tests/test_package_fill.py::test_package_fill_reads_supporting_t4_and_copies_selected_value_into_t1`.


### T1 supporting input T5 scoped end-to-end read/fill (2026-10-13)

T5 now supports its bilingual 2025 Slip 1 input slice: 23 semantic/writable fields per language. Both manifests pin 23 normalized widgets, 49 unmapped widgets (46 verified Slip 2/3 copies, two Clear Data actions, and the Guide button), zero unclassified widgets, and three explicitly excluded XFA controls. The Guide button is classified from its localized accessible label and native pushbutton flag. Tests validate full unfiltered blank and populated reads, exact value roundtrip, protected-copy synchronization, and rejection of field-count or exclusion drift. The T5 → Federal Worksheet → T1 package test passes in both languages without executing worksheet arithmetic. A full replay supports 56 bilingual form editions across 61 catalogued editions / 122 artifacts; SQLite integrity is `ok` with zero foreign-key violations. PDF.js confirms all 23 mapped values in both languages using Chromium and Ubuntu shared libraries extracted under `/tmp`; system packages were not changed. See `specs/t1-t5-input.md`, `tests/test_t1_t5_input.py`, `tests/test_t5_capability_scope.py`, and `tests/test_t1_federal_worksheet.py::test_t5_box30_through_federal_worksheet_transfers_to_t1_return`.


### T1 supporting input T4A scoped end-to-end read/fill (2026-10-13)

T4A Box 015's five saved values now have localized labels extracted from hash-pinned CRA payer-guidance snapshots. The enum field is fillable as a string code, the blank value stays a localized placeholder, and the exact English/French choices pass source-snapshot assertions. Bilingual public CLI tests read the complete blank contract, fill the six identity fields plus Box 015, and read back exact values; the package test fills all 40 semantic fields and still transfers Box 034 to T1 line 20600 with the leading-zero source code preserved. Both manifests pin 40 writable fields/widgets, 42 unmapped widgets (40 protected Slip 2 aliases and two Clear Data controls), zero unclassified widgets, and one localized action exclusion; drift tests reject changed scope counts or paths. A fresh full-tree replay supports 57 bilingual form editions across 61 catalogued editions / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. PDF.js now confirms all 40 mapped values, including Box 015, in both languages using Chromium and Ubuntu shared libraries extracted under `/tmp`; system packages were not changed. See `specs/t4a-slip-ingestion.md`, `specs/evidence/discovery-t4a-box015-{en,fr}.json`, `tests/test_t4a_box015_options.py`, `tests/test_cli_runtime.py::test_t4a_identity_fields_through_public_cli`, and `tests/test_package_fill.py::test_package_fill_resolves_t4a_box034_inside_a_repeating_code_amount_row`.


### T1 supporting input T4RSP expanded bilingual read/fill slice (2026-10-13)

T4RSP now has a pinned bilingual first-slip scope with 24 writable semantic fields: 18 original boxes, five identity fields, and Box 24's Yes/No choice. Box 24's paired XFA instances expose saved values `1`/`2`, localized labels, and matching native appearance states; package read/fill and PDF.js verify both choices in both languages. Public CLI tests read all 24 blank fields, fill them, and read back each value; scope-drift tests reject altered counts and exclusions. The 50 protected Slip 2/3 copies are verified aliases, while the two Clear Data actions and four warning-note widgets remain explicit exclusions. T1 package tests retain identifier validation and require the caller to supply the line 12900 total without automatic aggregation. A fresh full-tree replay supports 58 bilingual editions across 61 catalogued editions / 122 artifacts, with SQLite integrity `ok` and zero foreign-key violations. See `specs/t1-t4rsp-input.md`, `tests/test_t4rsp_capability_scope.py`, `tests/test_t4rsp_package_input.py`, and `tests/test_pdfjs_render.py::test_t4rsp_all_mapped_inputs_render_bilingually`.

### T1 supporting input T4E scoped end-to-end read/fill (2026-10-13)

T4E is discovered from official bilingual CRA landing pages and its bilingual 2026 fillable PDFs are SHA-256 pinned. The first-slip scope normalizes all 24 inputs: nine printed boxes, six repeating code/amount pairs, and three payer/recipient/year fields. Native dropdown box-code values are preserved in exact PDF option order. The 24 protected Slip 2 copies are accounted as global aliases; the two Clear Data widgets and ten bilingual repayment-chart controls are explicitly excluded. Tests validate blank reads, all field types and widget geometry, full fill/readback, box-code choices, and scope-drift rejection in both languages. PDF.js verifies that all 24 values render visibly in English and French. The T1 guidance for box 14 to line 11900 (including the conditional box 18 subtraction) and box 22 to line 43700 is ingested as bilingual, source-linked `written_only` rules from hash-pinned CRA HTML snapshots. The return manifest carries these guide sources, and batch ingestion defers them until all PDFs are catalogued so T4E source fields can resolve. Tests verify both languages’ guidance, source hashes, box inputs, and target-line relationships; no tax calculations or multiple-slip aggregation are executed. Replaying all 124 pinned artifacts supports 59 bilingual editions across 62 catalogued editions and includes 18 guide-section ingestion operations; SQLite integrity is `ok` with zero foreign-key violations. The catalog report was refreshed. See `specs/t1-t4e-input.md`, `tests/test_t4e_capability_scope.py`, `tests/test_t4e_guide_rules.py`, and `tests/test_pdfjs_render.py::test_t4e_all_mapped_slip1_inputs_render_bilingually`.

### Catalog report family reconciliation (2026-10-13)

The aggregate report now includes per-family form, edition, and artifact totals; artifacts are split by language, and read/fill capability statuses are counted by family and language. The mixed T1/T2 report regression verifies these groupings reconcile to catalog details and the global summary, including one-language intermediate states. The refreshed `build/catalog-report.json` uses this grouped summary. See `cra_forms/report.py` and `tests/test_catalog_report.py`.

### T1 Alberta package and return discovery expansion (2026-10-13)

The 2025 Alberta package is now captured through the English/French CRA package pages: 19 official pages and 35 link edges per language, including the federal return (5009-R), Alberta return (5009-C), provincial schedules, and T2203. The bounded crawls replay offline from SHA-256-pinned snapshots. The 5009-R fillable PDFs are generated from their discovery pages, pinned in bilingual manifests, and ingested into the source-tree catalog. At that discovery stage, the normalizer yielded 217 semantic candidates per language and 53 widgets / 52 XFA fields per artifact were unclassified, so whole-form read/fill correctly remains `unsupported_xfa`. Tests cover discovery parity, source hashes, localized metadata, candidate extraction, and capability reporting. Full replay catalogs 126 artifacts across 63 forms, with zero FK violations and `integrity_check: ok`. See `specs/story-discovery.md`, `data/sources/t1-alberta/`, `specs/evidence/discovery-t1-ab-crawl-{en,fr}.json`, and `tests/test_t1_alberta_discovery.py` / `tests/test_discover.py::test_pinned_alberta_package_crawls_reconcile_bilingual_sources_and_replay`.

### T1 Alberta return identity slice read/fill (2026-10-13)

The generic T1 identity normalizer now accepts Form 5009-R when the source label, exact XFA path, value type, and native PDF field path agree. A bilingual public-CLI test covers 19 identity/certification fields through ingest, describe, blank read, fill, and populated read. The French 5009-R certification paths are unwrapped, unlike the French Ontario 5006-R paths; the normalizer keeps that distinction form-specific. Widget geometry is checked for every mapped field; identifier leading zeroes survive; the spouse self-employment checkbox preserves unchecked `false`; and localized province options retain native saved values. Independent PDF.js confirms this subset in both languages. See `specs/t1-alberta-input.md` and `tests/test_t1_alberta_discovery.py::test_alberta_t1_identity_slice_roundtrips_through_public_cli`.

### T1 Alberta complete normalized-field contract (2026-10-13)

The marital-status and correspondence-language choices are joined by line 26600's foreign-property yes/no, Elections Canada questions A and B, and organ-donor consent, all mapped from exact bilingual labels, saved values, and native PDF appearance states. The shared exact-path month/day mapper covers changes in marital status and dates of entry/departure from Canada. The public CLI exercises all 217 normalized semantic fields mapped to 227 widgets in each language. It reads the complete selected-field contract, fills and reads back 216 writable values, and proves line 114's federal credit rate is preserved and rejects writes. Independent PDF.js batch checks verify all 216 values and choice states in English and French. This remains field-scoped: 53 widgets and 52 XFA fields per artifact are unclassified, so whole-form read/fill stays `unsupported_xfa`. No tax calculation is performed. See `specs/t1-alberta-input.md`, `tests/test_t1_alberta_discovery.py::test_alberta_t1_all_normalized_candidates_roundtrip_through_cli`, and `tests/test_pdfjs_render.py::test_alberta_t1_all_normalized_writable_fields_render_bilingually`.

### T1 Alberta federal tax table scoped read/fill (2026-10-13)

The Alberta 2025 T1 now maps its 35 bilingual federal tax table cells: lines 70–76 across the five income brackets. Exact localized labels, XFA paths, native PDF fields, value types, and widget geometry are required; the 15 calculated line 71/73/75 outputs are protected read-only and the other 20 cells are writable. The return also normalizes six repeated amount cells on lines 27, 96, and 125. Public CLI E2E tests now read all 258 semantic fields, fill and read back all 242 writable values, and confirm all 16 read-only outputs remain unchanged; scope is bilingual and schema-validated. Independent PDF.js verifies all 242 writable appearances in both languages. Tax bracket arithmetic remains source text and is not executed. Full-tree replay now reports 126 artifacts across 63 bilingual form editions and 1,774 unresolved XFA fields, with SQLite integrity `ok` and zero foreign-key violations. The Alberta return still has 12 unclassified widgets and 11 unclassified XFA fields per language and remains `unsupported_xfa`. See `specs/t1-alberta-input.md`, `tests/test_t1_alberta_discovery.py`, and `tests/test_pdfjs_render.py::test_alberta_t1_all_normalized_writable_fields_render_bilingually`.

### T1 Alberta remaining value controls accounted (2026-10-13)

The final 11 unclassified value controls on Alberta 5009-R are now normalized with bilingual exact paths: seven spouse/return amount occurrences across lines 11700, 21300, and 23600; the Indian Act exemption checkbox; line 49000's fee-charged Yes/No enum; and paid-preparer name and telephone. The public CLI test covers all 269 semantic fields and all 253 writable values, preserves all 16 calculated outputs, and separately fills/reads both fee-choice answers. PDF.js checks every writable value plus the fee enum's selected “No” state in both languages. A pinned capability scope now accounts for all 280 mapped widgets, excludes eight Clear Data widgets and 17 page-metadata paths, and enables scoped read/fill. The 130-artifact replay reports 62 supported bilingual forms across T1/T2, SQLite integrity `ok`, and zero foreign-key violations. General XFA support remains unimplemented. See `specs/t1-alberta-input.md`, `tests/test_t1_alberta_discovery.py`, and `tests/test_pdfjs_render.py::test_alberta_t1_all_normalized_writable_fields_render_bilingually`.

### T1 Alberta provincial return 5009-C scoped read/fill (2026-10-13)

The official bilingual 2025 Alberta 5009-C PDFs now have discovery-derived, hash-pinned manifests and a public CLI contract covering all 113 tax-value fields per language: 91 writable decimal/percentage values and 22 protected calculated outputs. This includes all 42 exact-path tax-chart cells (24 writable, 18 calculated/read-only) across six brackets, with printed line numbers preserved where internal field paths reuse the first chart's line names. Eight additional fields map line 1, Schedule 9 donation inputs, repeated lines 32 and 65, and the line 67 T691 input. Tests validate manifest parity with the pinned crawl, localized title/purpose, source hashes, geometry, schema-valid blank reads, full writable fill/readback, read-only preservation/rejection, and zero unclassified PDF fields/widgets/XFA fields. Independent PDF.js checks all 91 writable appearances in both languages. A pinned capability scope enables read/fill for all tax fields and excludes three Clear Data widgets plus page metadata; the seven unresolved XFA paths are non-value controls. General XFA support remains unimplemented. See `specs/t1-alberta-provincial-input.md`, `tests/test_t1_alberta_provincial.py`, and `tests/test_pdfjs_render.py::test_alberta_on428_all_mapped_amounts_render_bilingually`.

### T1 Alberta Worksheet AB428 (5009-D) complete semantic mapping and scoped read/fill (2026-10-13)

The official bilingual 2025 worksheet PDFs have discovery-generated, hash-pinned manifests. The exact-path normalizer maps 109 semantic fields: line 58080, the care calculations on lines 58440/58480, both dependant tables, the line 58729 medical-expense table, the line 72 political-contribution chart, and line 61520/61545 calculations. Eighty-two values are writable and 27 reference/calculated values are read-only. Public CLI tests cover localized metadata, PDF geometry, blank reads, full fill/readback, read-only preservation and rejection, plus written-only calculation instructions; PDF.js independently checks every writable appearance in both languages. A pinned per-artifact capability scope now enables read/fill for all tax fields and excludes only Clear Data widgets and page metadata. The 130-artifact replay reports 60 supported bilingual forms across T1/T2, SQLite integrity `ok`, and zero foreign-key violations. General XFA support remains unimplemented. See `specs/t1-alberta-worksheet-input.md`, `tests/test_t1_alberta_worksheet.py`, and `tests/test_pdfjs_render.py::test_alberta_worksheet_scoped_slices_render_bilingually`.

### T3 first-slip input scope and protected-copy accounting (2026-10-13)

The bilingual 2025 T3 first-slip contract now passes scoped read/fill. All 33 writable semantic fields roundtrip; the 63/64 protected fields sharing global dataset paths stay synchronized, and three additional English / two French protected-copy paths are recognized only through exact path, localized label, matching control type, protected XFA access, and read-only native PDF evidence. These values are written to the corresponding XFA dataset nodes. The two manifests pin the 33-field first-slip scope, exclude only eight Clear Data/page-metadata paths, and account for all widgets and PDF/XFA fields. The bilingual package regression transfers box 32 to T1 line 12010 without applying the line 12000 aggregation; PDF.js confirms every writable first-slip value renders. A fresh 130-artifact replay reports 63 supported bilingual forms (32 T1, 31 T2), SQLite integrity `ok`, zero foreign-key violations, and 1,775 unresolved XFA fields overall. See `specs/t1-t3-input.md`, `tests/test_t1_t3_input.py`, and `tests/test_pdfjs_render.py::test_t3_all_mapped_input_candidates_render_bilingually`.

### T1135 protected entity-identity outputs (2026-10-13)

The bilingual T1135 normalizer now exposes fourteen protected identity values as read-only outputs: corporation name, individual SIN and name, partnership name, trust name, and the digit components of the business, partnership, and trust account numbers. Each mapping requires an exact unique XFA dataset path, protected text control, and localized accessible label. Tests read populated values from XFA datasets, confirm localized metadata and blank-template reads, and verify public `fill` rejects writes without creating output. The bilingual T1135 inventory now has 84 semantic candidates (49 mapped writable candidates, fourteen protected read-only outputs, and 21 explicitly unbound candidates); unresolved XFA paths decrease from 96 to 82 per language. A fresh 130-artifact replay retains 63 supported bilingual forms, reports 1,747 unresolved XFA paths overall, and passes SQLite integrity with zero foreign-key violations. Whole-form XFA support remains unsupported. See `cra_forms/ingest.py`, `tests/test_t1135_ingest.py::test_t1135_protected_entity_identity_fields_are_read_only_outputs`, and `specs/t1135-ingestion.md`.

### T2203 central Part 3 worksheet rows (2026-10-13)

The bilingual T2203 static extractor now maps six repeated amount lines (58240, 58280, 58300, 58305, 58440, and 58480) across the New Brunswick, Ontario, and Manitoba columns: 18 review-required decimal cells on printed page 7. It verifies the localized section and row text, jurisdiction headers, connected row rules, and cents dividers before emitting geometry. The bilingual regression fills and reads all 18 values and confirms whole-dollar and cents text appears inside the expected cells. T2203 now has 236 static candidates per language; the 106-page print-only form remains partial and structure-only. See `cra_forms/static_layout.py::extract_t2203_central_table_candidates` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_central_worksheet_rows_roundtrip_bilingually`.

### T2203 territorial Part 3 worksheet rows (2026-10-13)

The shared three-column table detector now also maps 13 rows across Yukon, Northwest Territories, and Nunavut: 39 review-required decimal cells on printed page 11. It supports variable-height cells using each amount column's vector divider as geometry evidence and requires the exact localized row label, jurisdiction heading, and a unique printed plus marker in every mapped cell. The selected rows cover lines 58080, 58120, 58240, 58280, 58300, 58305, 58440, 58480, 58520, 58560, 58600, 58640, and 58729. Bilingual tests fill, read back, and verify visible whole-dollar/cents placement for all cells. Together with the preceding central-page increment, T2203 now contains 275 static candidates per language; its printed-form capability remains partial and structure-only. See `cra_forms/static_layout.py::extract_t2203_territorial_table_candidates` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_territorial_worksheet_rows_roundtrip_bilingually`.

### T2203 territorial-specific Part 3 rows (2026-10-13)

The territorial Part 3 extractor now includes six Yukon-only amount rows (58170, 58180, 58189, 58310, 58326, and 58330) and two NT/NU shared rows (58200 and 58400), adding ten bilingual decimal cells. Each mapping requires a localized row label, verified territorial heading, a vector divider segment at the code row, and its unique printed input marker. Bilingual fill/readback tests verify whole-dollar and cents placement. At that stage T2203 had 285 static field candidates per language; lines 58160 and 58360 remained unmapped pending a verified interpretation of their multi-row regions. See `cra_forms/static_layout.py::extract_t2203_territorial_optional_rows` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_territorial_optional_rows_roundtrip_bilingually`.

### T2203 territorial young-children amount (2026-10-13)

The bilingual static-layout extractor maps territorial line 63710 as an integer count and the Nunavut line 58230 amount in the third jurisdiction column. It verifies the localized child-count label, the young-children row description and printed $1,200 factor, aligned printed identifiers, box edges, Nunavut cents divider, and plus marker before emitting geometry. A localized `written_only` calculation rule links the count input to the Nunavut amount output; the pipeline preserves the printed arithmetic and does not execute it. The public CLI E2E test fills both fields, reads them back, checks visible placement, rejects fractional child counts, and verifies rule targets and bilingual text. T2203 now has 287 static candidates per language; its whole-form capability remains structure-only. See `cra_forms/static_layout.py::extract_t2203_territorial_child_count_candidate` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_territorial_young_children_count_roundtrips_bilingually`.


### T2203 territorial line 58160 tall row (2026-10-13)

The shared territorial extractor now maps line 58160 across YT, NT, and NU as three separate decimal cells. Its localized description contains two jurisdiction-specific instructions: YT uses line 30400 from the return, while NT and NU use line 58160 from the worksheet. The extractor requires both exact localized instructions, the aligned printed row code, the single 36-point vertical cell bounds, jurisdiction headings, plus markers, and cents dividers. Bilingual tests fill and read back every territorial row and verify whole-dollar/cents placement for the three new cells. The T2203 inventory now has 290 candidates per language; line 58360 remains unmapped where the layout does not identify a unique value box. See `cra_forms/static_layout.py::extract_t2203_territorial_table_candidates` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_territorial_worksheet_rows_roundtrip_bilingually`.


### T2203 territorial line 58360 multi-jurisdiction limits (2026-10-13)

The territorial extractor now maps the three line 58360 amount cells for YT, NT, and NU. The tall row has one shared YT/NU maximum of $2,000 and a separate NT maximum of $1,000; each language's full source text and jurisdiction-specific cell geometry are retained. The extractor permits the 48-point row only for this exact line, and verifies the aligned code, all three jurisdiction headings, plus markers, lower cell rules, and cents dividers. Bilingual tests fill/read back all territorial rows and verify the new cells' whole-dollar and cents placement. T2203 now contains 293 static candidates per language; form-wide read/fill remains `structure_only`. See `cra_forms/static_layout.py::extract_t2203_territorial_table_candidates` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_territorial_worksheet_rows_roundtrip_bilingually`.


### T2203 repeated dependant net income occurrence (2026-10-13)

The territorial page's second line 56120 amount is now extracted separately from the western-page occurrence. The new candidate retains occurrence 1, page 11 geometry, decimal divider, and localized dependant-income label; its field ID does not collide with line 56120 occurrence 0. Bilingual public E2E tests give the two occurrences distinct amounts, fill each box, and verify independent readback and whole-dollar/cents placement. The pinned T2203 inventory now has 294 candidates per language. See `cra_forms/static_layout.py::extract_t2203_territorial_dependant_income_candidate` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_repeated_dependant_income_occurrences_roundtrip_bilingually`.


### T2203 line 58200 in-cell identifiers (2026-10-13)

The NT and NU line 58200 candidates now retain printed cell identifiers 56760 and 56770 as localized geometry evidence. Each compact identifier is validated against its column, aligned row, and following plus marker, then attached to the existing line 58200 value candidate as a same-cell alias. The pipeline avoids generating overlapping fields for the two identifiers. The bilingual territorial optional-row E2E tests confirm alias presence in the public contract while filling and reading the canonical amount cells. See `cra_forms/static_layout.py::extract_t2203_territorial_optional_rows` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_territorial_optional_rows_roundtrip_bilingually`.

### T1135 reporting-entity choice group (2026-10-13)

XFA exclusive-choice groups with checkButton children are now retained as enum structures rather than only as unrelated Boolean children. T1135's reporting-entity, simplified/detailed reporting-method, and foreign-property cost-band groups are normalized against exact dataset paths and localized item values/labels. Tests fill and read back all eight choices through the public runtime in both languages. The T1135 inventory is now 87 semantic candidates per language. Opt-in PDF.js tests confirm selected options in all three radio groups in English and French. The full replay keeps 145 ordinary XFA field instances plus five group records per artifact, with 76 unresolved ordinary XFA fields per language; whole-artifact support remains unsupported. Chromium's missing Ubuntu libraries were extracted under `/tmp` for this run without modifying system packages. The whole artifact remains `unsupported_xfa` because the rest of its XFA inventory is incomplete.

### T1135 conditional entity-code groups (2026-10-13)

The individual-code and partnership-code groups remain structural only: the XFA conditionally exposes them based on entity type, and the English source marks both protected. Since the pipeline does not execute XFA scripts, they are excluded from semantic/write candidates. A regression test preserves their raw group and unique-name dataset evidence and verifies they stay out of the fill contract. See `tests/test_t1135_ingest.py::test_t1135_conditional_code_groups_stay_raw_until_access_is_resolved` and `specs/t1135-ingestion.md`.

### T1135 Part A unbound totals (2026-10-13)

The Part A gain/loss and gross-income controls now have bilingual semantic candidate IDs, decimal types, exact XFA paths, source labels, and explicit `candidate_unbound_xfa` bindings. They have no XFA dataset binding in either source PDF, so blank reads report `explicit_no_bind` and fills reject these keys before creating output. The T1135 candidate inventory rises from 87 to 89 per language (52 writable, fourteen read-only, 23 unbound); unresolved XFA fields remain 76 because the new candidates have no source dataset binding. Tests verify bilingual descriptions, stable IDs, refusal behavior, and unfiltered contract coverage. Whole-form capability remains unsupported. See `tests/test_t1135_ingest.py::test_t1135_part_a_unbound_totals_are_explicit_nonwritable_candidates` and `specs/t1135-ingestion.md`.

### T1135 complete writable-slice PDF.js roundtrip (2026-10-13)

The bilingual PDF.js choice-label E2E now fills and reads back all 52 writable semantic candidates in the T1135 contract, including the three source-mapped exclGroups, after importing evidence for all 12 dropdowns. It checks all 89 semantic field IDs in the partial read result, omits fourteen protected outputs from writes, and verifies 23 unbound fields remain explicit no-bind results. The field-slice test also checks rendered values for all eleven country selectors and functional currency; the dedicated radio, checkbox, and 30-field geometry tests provide their corresponding appearance and bounds checks. The full T1135 PDF remains outside a complete-form claim because 76 XFA paths are unresolved or unbound. See `tests/test_pdfjs_render.py::test_t1135_country_and_currency_choice_labels_render_then_fillable`, `tests/test_pdfjs_render.py::test_t1135_reporting_exclusive_group_renders_bilingually`, and `specs/t1135-ingestion.md`.

### Replaying PDF.js evidence during atomic source-tree builds (2026-10-13)

`ingest-tree` now reads optional `xfa_rendered_geometry_reports` entries from an artifact manifest. Each path is confined to the source tree; each report's template hash must match that manifest's PDF, and the standard importer validates its PDF.js provenance, localized XFA path, geometry, and any rendered choice list before insertion. Evidence is loaded into the staging catalog before atomic promotion, replay is idempotent, and a bad report leaves the accepted database unchanged. The T1135 source-tree regression uses a real PDF.js report and verifies the persisted point-space rectangle. Existing T1 guide replay tests now include the referenced T4E source artifact. Validation: `tests/test_ingest_tree.py` (7 passed) and `tests/test_t4e_guide_rules.py` (3 passed). See `cra_forms/batch.py` and `tests/test_ingest_tree.py::test_ingest_tree_replays_pinned_pdfjs_xfa_geometry_reports_atomically`.

### T1135 writable-field appearance evidence replay (2026-10-13)

Both T1135 manifests now pin 52 PDF.js reports per language: 30 scalar/geometry fields, 12 dropdowns with rendered option labels, seven property checkboxes, and three exclusive-choice groups. `ingest-tree` replays all 104 reports into staging and the accepted catalog, yielding 52 persisted rendered-geometry bindings per language and verified labels for the 12 dropdown fields. The full form remains `unsupported_xfa`; the 23 explicitly unbound candidates and other unresolved XFA paths are still represented as unresolved rather than inferred. The bilingual PDF.js suites passed for geometry (2), choices (2), radio groups (6), and property checkboxes (2); source-tree replay passed with 104 reports, SQLite integrity `ok`, and zero foreign-key violations. Reingestion coverage was updated for the expanded source-pinned evidence set; the focused T1135 geometry-retention and atomic source-tree replay regressions pass (2 tests). See `specs/t1135-ingestion.md`, the bilingual manifests under `data/sources/t1135/`, `cra_forms/batch.py`, and `tests/test_ingest_tree.py`.

### T1135 validation/print action accounting (2026-10-13)

The three `ValidatePrint` buttons in each T1135 artifact have no input type or taxpayer value and are now classified as `validation_print_action_not_tax_data` in the review inventory. A bilingual regression checks the classification. The total unresolved XFA count remains 76 per language because these action controls remain visible in the structural inventory; this change clarifies their status without changing form capability. The focused T1135/source-tree suite passes 24 tests, including geometry evidence retention and atomic replay. See `cra_forms/catalog.py::_field_accounting_reason` and `tests/test_t1135_ingest.py::test_t1135_catalogs_bilingually_and_resolves_the_t1_document_target`.

### T1135 explicit no-bind candidate accounting (2026-10-13)

Coverage now labels `candidate_unbound_xfa` records as `explicit_no_bind_semantic_candidate`, rather than the generic `semantic_mapping_unreviewed`. All 23 reviewed no-bind candidates remain in the unresolved path list and continue to reject read/fill operations, but no longer count as unclassified XFA fields. For T1135 this lowers unclassified fields from 73 to 47 per language while preserving 76 unresolved paths and `unsupported_xfa` capability. The bilingual catalog regression asserts the 23 explicit candidates, their accounting status, and the remaining unmapped count. See `cra_forms/catalog.py::_artifact_coverage` and `tests/test_t1135_ingest.py::test_t1135_catalogs_bilingually_and_resolves_the_t1_document_target`.

### Bilingual 2025 national T1 package discovery (2026-10-13)

`discover-crawl --follow-package-pages` now traverses the national T1 package index through recognized provincial/territorial package links, normalizes French package slugs to the same region IDs, avoids same-page fragment recrawls, and retains source link context. The pinned English and French discovery results each contain 16 page snapshots: the index, 13 provincial/territorial packages, the non-resident package, and Form T1248. Both contain 284 edges, no crawl issues, and replay byte-for-byte offline from SHA-256-verified source snapshots. The added discovery regression suite passes 16 tests. These are review-required page and form candidates; this inventory does not claim the linked forms have all been fetched or normalized. See `cra_forms/discover.py::crawl_landing_pages`, `specs/evidence/discovery-t1-national-2025-{en,fr}.json`, and `tests/test_discover.py::test_pinned_national_t1_package_inventory_is_bilingual_and_replayable`.

T1248 Schedule D is now the smallest fully covered bilingual T1 data path: its 2025 English/French PDFs are hash-pinned from official CRA landing pages and included in source discovery evidence. Exact XFA values `1`, `2`, and `5`, localized choice labels, one global dataset node, and three distinct native widget export states establish a single line 17700 enum. The public CLI tests blank reads, all three fill/readback choices, invalid-value rejection, exact geometry, and complete widget/XFA accounting; the PDF.js 5.4.624 matrix verifies all three visible selections in both languages. The Clear Data action and page counters are explicitly classified as non-tax controls. This form implements data-type and mapping validation only; it does not determine residency status or execute tax rules. At that replay, the source-tree report contained 66 forms / 132 artifacts, 64 supported in both languages, and 63 with complete semantic coverage in both artifacts. The 2026-10-14 5006-D1 accounting update below resolves the last incomplete semantic-coverage status. See `specs/t1248-ingestion.md`, `data/sources/t1248/`, and `tests/test_t1248_ingestion.py`.

### French 5006-D1 internal stylesheet accounting (2026-10-14)

The five French-only `form1.designer__stylesheet` XFA entries are internal style definitions, not tax-data fields. Coverage previously passed only their short leaf names to `_field_accounting_reason`, losing the designer packet context; it now passes the full XFA template path and classifies these entries as `internal_layout_metadata`. New assertions in the bilingual 5006-D1 CLI contract verify zero unclassified XFA fields and the exact five French classifications. The full worksheet suite passes six tests, catalog-report regressions pass three, PDF.js 5.4.624 confirms all 25 writable values render in both languages (two renderer cases), and the T1135 accounting/runtime regression passes 14 tests. A full replay now reports 66 forms / 132 artifacts, with all 64 read/fill-supported bilingual forms at complete semantic tax-data coverage; T1135 remains unsupported for XFA with 47 unclassified paths per language, and T2203 remains structure-only. SQLite integrity is `ok`, with zero foreign-key violations. See `cra_forms/catalog.py::_field_accounting_reason`, `specs/t1-ontario-worksheet-d1-ingestion.md`, `tests/test_t1_ontario_worksheet_d1.py`, and `tests/test_pdfjs_render.py::test_t1_5006d1_all_writable_fields_render_bilingually`.

### T1135 dynamic-table action accounting (2026-10-14)

The seven repeated T1135 tables each contain bilingual Add Row and Remove Row controls. Their exact XFA paths have no input type, no dataset binding, and localized action labels; they are now explicitly classified as `dynamic_table_row_action_not_tax_data`. They remain in the unresolved structural inventory, and T1135 remains `unsupported_xfa`; no taxpayer data fields were reclassified as complete. The bilingual catalog regression verifies all fourteen controls and the 33 remaining unclassified paths per language, while preserving 76 unresolved paths. Validation: `tests/test_t1135_ingest.py` (14 passed); full `ingest-tree` replay (132 artifacts, SQLite integrity `ok`, zero foreign-key violations); refreshed `build/catalog-report.json` retains 66 forms, with 33 T1 and 31 T2 supported in both languages. See `cra_forms/catalog.py`, `tests/test_t1135_ingest.py`, and `specs/t1135-ingestion.md`.

### T1135 read-only dynamic-table total accounting (2026-10-14)

Each T1135 table includes explicit no-bind numeric total controls. Twenty-one bilingual totals now become semantic decimal candidates only when their exact table path, numeric control type, localized `Total.` label, language-specific currency picture, `bind match="none"`, and `access="readOnly"` all agree. They remain unbound and unreadable/writable through the taxpayer-data runtime; tests verify `explicit_no_bind` reads and reject fills. The T1135 contract now has 110 candidates per language (52 writable, 14 protected outputs, and 44 unbound candidates). Its unresolved XFA count stays 76, but unclassified paths fall from 33 to 12 per language. Validation: focused public CLI and bilingual normalization regressions pass; the expanded all-fields roundtrip covers all 110 field IDs and the 44 explicit no-bind records. See `cra_forms/ingest.py::_normalize_t1135_unbound_table_totals`, `tests/test_t1135_ingest.py`, and `specs/t1135-ingestion.md`.

### T1135 protected format markers and conditional-code inventory (2026-10-14)

The remaining twelve unclassified paths are now accounted for without promoting them into writable semantics. Five protected account-number format markers are classified as fixed non-tax data; the pinned English and French datasets confirm their values (`RC`, `RZ`, `T`, and two en-dashes). Seven individual/partnership code-group parent and option paths are marked `conditional_entity_code_access_unresolved`, preserving the fact that the source controls are conditional and the runtime does not execute their scripts. Tests assert these status counts alongside the unchanged 110 semantic candidates, 76 unresolved paths, and `unsupported_xfa` capability. Full T1135 suite: 15 passed. A full catalog replay confirms zero unclassified XFA paths for T1135, 66 forms / 132 artifacts overall, SQLite integrity `ok`, and zero foreign-key violations. See `cra_forms/catalog.py::_field_accounting_reason`, `tests/test_t1135_ingest.py`, and `specs/t1135-ingestion.md`.

### T2203 all-candidate bilingual static CLI roundtrip (2026-10-14)

The T2203 standard-print E2E now sends all 294 currently mapped static candidates through one `fill-static` request in each language, then reads the output through the public `read-static` CLI. All decimal, integer, and percentage values roundtrip exactly; the test validates both command and read-result schemas, all 294 field IDs, `present` statuses, and geometry evidence. This verifies the full currently mapped slice, while handwriting/OCR and whole-form capability remain open; T2203 remains `structure_only`. Both language cases pass. See `tests/test_t1_t2203_printed_inventory.py::test_t2203_standard_print_pdf_is_catalogued_without_claiming_fillable_support` and `specs/t1-t2203-printed-inventory.md`.

### Static PDF read identity alignment guard (2026-10-14)

`read-static` no longer accepts page count as the only evidence that a changed PDF matches the selected static edition. Exact-hash blank templates continue directly; for changed PDFs such as overlay-filled outputs, the runtime checks a catalogued printed-label anchor on every page that has mapped fields and rejects the input if any mapped page fails alignment. The bilingual T2203 CLI regression constructs unrelated 106-page PDFs and verifies they fail with an explicit `INVALID_INPUT` error, while both 294-field overlay/readback cases continue to pass. This describes the native-text identity path; optional scanned-image OCR is recorded below. T2203 remains `structure_only`. See `cra_forms/static_runtime.py::_verify_static_text_alignment` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_standard_print_pdf_is_catalogued_without_claiming_fillable_support`.

### Optional bounded OCR for static PDFs (2026-10-14)

`read-static --ocr` now uses PyMuPDF's Tesseract adapter for only pages containing requested static fields: a 300-DPI page OCR pass verifies edition anchors, while integer and percentage value crops are OCRed at 600 DPI; split decimal boxes use the page OCR text layer so the cents divider remains reliable. The language is `eng` or `fra` according to the selected artifact. Results return `method: static_pdf_ocr`, preserve raw OCR strings, and record both resolutions and unavailable confidence (`null`) in evidence. Numeric parsing tolerates OCR border glyphs (`|`, `[`, `]`, `{`, and `}`) while retaining raw text; a percentage with no recognized decimal separator remains `unreadable` rather than being scaled incorrectly. For a large embedded page raster, the reader extracts the underlying pixels into a temporary OCR page in catalog orientation, verifies localized edition anchors there, and records the full affine image transform plus both catalog and input bboxes. This handles independent horizontal/vertical scales, offsets, quarter-turn image placement, and bounded content translations: when at least three compact numeric anchors agree within 24 points, their translation is applied only if the mapped label also verifies. Bilingual E2E tests fill and read mapped decimal, integer, and percentage fields from rasterized T2203 pages, verify 0.97×/0.95× scaling with a (10, 12)-point offset, a 90-degree raster rotation, and a 6×4-point within-image shift, and reject an unrelated 106-page PDF. Skew, content shifts without sufficient anchors, and shifts beyond the bound remain unsupported. OCR requires an external Tesseract installation with matching language data; handwriting accuracy and whole-form OCR readiness remain unclaimed, and T2203 remains `structure_only`. Validation: both raster OCR tests pass in English and French with Tesseract 5.3.4 and PyMuPDF 1.28.2. See `cra_forms/static_runtime.py`, `cra_forms/__main__.py`, and `tests/test_t1_t2203_printed_inventory.py`.

### Edition-diff provenance and readiness impact (2026-10-14)

`diff-editions` now compares edition applicability/publication metadata and artifact source URLs, media/resource type, structural counts, and read/fill capability in addition to semantic fields, rules, bindings, and geometry. Reports classify source-provenance, edition-context, artifact-structure, and capability changes separately from content-hash changes; promotion remains `not_evaluated`. Repeated printed identifiers are paired by stable XFA/PDF binding paths before value-type fallback, so line 040's enum and “Other, specify” text field stay distinct when a type changes. The edition-diff result schema advances to version 2. Its regression uses a synthetic T2 revision to change the URL, edition context, capability declaration, field description, rule text, widget geometry, and the two line-040 value types, then verifies all review categories without promoting the synthetic mapping. Validation: `tests/test_edition_diff.py` passes.

### CRA index versus catalog metadata comparison (2026-10-14)

The CRA forms-by-number reconciliation contract advances to version 2 and now compares each catalogued form's localized title and landing URL to the pinned bilingual index row. Title comparison ignores only case, whitespace differences, and a leading catalog form identifier; raw values and per-language match flags remain in the output. All 67 catalog URLs match the index. Sixty-three forms match in both title and URL; four title differences remain review-required (`5006-D1` French includes an extra `5006-D` prefix; `T2SCH100`, archived `T2SCH63`, and `T4A` add schedule/slip wording). Tests cover exact and mismatched localized titles and URLs. The pinned report remains discovery evidence, not an assertion that either source is authoritative for the other. See `cra_forms/reconcile_discovery.py`, `cra_forms/schemas/cra-form-index-reconciliation.schema.json`, `specs/evidence/cra-form-index-reconciliation.json`, and `tests/test_cra_form_index_reconciliation.py`.

### Source-tree PDF accounting and alias reporting (2026-10-14)

`ingest-tree` now checks every PDF under its source root. PDFs without a sibling manifest are accepted only when their SHA-256 equals a manifest-pinned artifact; these are returned as `unmanifested_pdf_aliases` with the matching manifest paths. An unpinned extra PDF fails before catalog promotion, preserving the previously accepted database. The result contract advances to version 2 and has a JSON Schema. Tests cover both alias reporting and failure atomicity. Full replay of `data/sources` accounts for 132 manifest-backed artifacts and eight hash-matched aliases, ingests 18 guide sections and 104 rendered-geometry reports, and passes SQLite integrity and foreign-key checks. See `cra_forms/batch.py`, `cra_forms/schemas/ingest-tree-result.schema.json`, and `tests/test_ingest_tree.py`.

### T1 British Columbia form 5010-C source-to-catalog slice (2026-10-14)

The bilingual 2025 British Columbia BC428 (5010-C) artifacts now normalize 139 semantic fields per language: 112 writable (110 AcroForm-only decimals plus two bound certificate-number text fields) and 27 read-only calculations/rates. The source-tree E2E reconciles all 146 XFA paths per language into 139 fields and seven excluded controls, then reads, fills, and reads back the full tax-field scope; PyMuPDF confirms all 112 writable values inside their widget bounds. A pinned capability scope guards the 139-field / 112-writable contract, widget accounting, and three excluded Clear Data widgets, and rejects scope drift. Both languages now report scoped read/fill support; tax formulas remain unexecuted. The catalog report has been refreshed: 65 of 67 forms are supported in both languages (34 T1, 31 T2); T1135 remains unsupported and printed T2203 remains structure-only. See `specs/t1-bc-5010c-ingestion.md`, `data/sources/t1-bc/`, `specs/evidence/discovery-5010-c-{en,fr}.json`, and `tests/test_t1_bc_package_discovery.py`.


### T1135 bilingual purpose provenance (2026-10-14)

The T1135 landing pages have no purpose paragraph, but the pinned bilingual CRA foreign-income-verification guides describe the form’s two-tier reporting purpose. Both manifests now retain those exact localized paragraphs as purpose source-text candidates, with guide URL, SHA-256, snapshot path, and a named extraction method. The T1135 catalog regression verifies purpose text and source provenance in both languages. Validation: `tests/test_t1135_ingest.py` passes all 15 tests, including source-tree replay; reingesting the two updated artifacts into the full SQLite catalog preserves 67 forms and unsupported XFA status, with integrity `ok` and zero FK violations. See `specs/t1135-ingestion.md`, the T1135 manifests, and `tests/test_t1135_ingest.py`.

### T4FHSA bilingual purpose provenance (2026-10-14)

The T4FHSA landing pages have no purpose paragraph. The bilingual CRA guidance for reporting FHSA activities states that issuers provide this slip with yearly transaction totals for recipients to report on their income tax returns. Both manifests now retain the exact localized statement and pin the corresponding guide snapshot, URL, SHA-256, and `t4fhsa-reporting-guide-purpose-v1` extraction method. The T4FHSA package E2E asserts the purpose and source provenance alongside the existing 21-field fill/read and Schedule 15 transfer. Validation: all six tests in `tests/test_t4fhsa_package_input.py` pass; full source-tree replay accounts for 134 artifacts, 18 guide sections, and 104 geometry reports, with SQLite integrity `ok` and zero FK violations. See `specs/t4fhsa-input.md`, the T4FHSA manifests, and `tests/test_t4fhsa_package_input.py`.

### Edition purpose-source provenance audit (2026-10-14)

The catalog review found ten localized purpose strings without edition-level source rows: English/French 5006-R, T2, T2SCH100, T4, and T4A. Their manifests now link each text to official CRA landing-page or package-discovery evidence. T2 and T2SCH100 purpose wording was aligned to the exact pinned localized discovery candidate; T4/T4A use the explicit statement on each language's landing page. The new parameterized test validates source metadata, snapshot hashes, extraction text, and `_validated_manifest` acceptance for all ten records. The affected public bilingual CLI E2Es also pass (20 tests including the provenance cases). Full source-tree replay now leaves zero populated-purpose records without a matching edition-level purpose-source row: 134 edition-language purposes and 134 purpose sources, 67 forms, 134 PDF artifacts, 18 guide sections, 104 geometry reports, SQLite integrity `ok`, and zero FK violations. The regenerated catalog report continues to show 65 scoped read/fill-supported forms (34 T1 and 31 T2); T1135 remains XFA-unsupported and T2203 remains structure-only. See `tests/test_purpose_source_provenance.py` and the five forms' bilingual manifests.

### T1135 mapped-field capability scope (2026-10-14)

T1135 now declares an edition-hash-pinned bilingual scope for its 110 semantic candidates: 52 mapped writable fields, 35 read-only values, and 23 unbound semantic candidates that remain outside write support. The scope accounts for exactly 76 unresolved XFA paths per language, including the no-bind fields, conditional entity-code controls, and structural actions; it does not promote those paths. The existing bilingual all-candidate CLI E2E fills and reads back all 52 writable fields, preserves protected outputs, and keeps unbound candidates explicit in the partial read contract. The validator now excludes `candidate_unbound_xfa` bindings from writable counts. Validation: `tests/test_t1135_ingest.py` (15 passed); full source-tree replay (134 artifacts, 18 guide sections, 104 rendered-geometry reports); SQLite integrity `ok`, zero FK violations. The refreshed report has 67 catalogued forms, with scoped read/fill support for 66 (35 T1 and 31 T2); printed T2203 remains `structure_only`. This is a mapped-field capability claim, not a complete-form claim or tax-rule validation. See `specs/t1135-ingestion.md`, the bilingual T1135 manifests, `cra_forms/ingest.py`, and `tests/test_t1135_ingest.py`.

### T1 5000-R return variant acquisition and mapped-field roundtrip (2026-10-14)

The official 2025 5000-R accessible fillable return is now acquired in English and French, with bilingual landing-page discovery snapshots, direct PDF URLs, checksums, title/purpose provenance, and catalog records. The initial generic pass produces 188 aligned semantic candidates in each language. A bilingual E2E fills and reads back all 187 writable candidates, confirms the one read-only percentage is unchanged, validates geometry evidence, and keeps the 84 unclassified XFA paths visible; capability correctly remains `unsupported_xfa` because rendered appearance and full path accounting are not yet verified. `tests/test_t1_5000r_ingestion.py` passes. Full source-tree replay now catalogs 68 forms / 136 artifacts; catalog integrity is `ok` with zero FK violations. The CRA index reconciliation was regenerated: the 5000-R title and landing URL match the bilingual index exactly, and catalog family totals are 37 T1 and 31 T2 forms. The current scoped read/fill totals remain 66 of 68 (35 T1, 31 T2). See `specs/t1-5000-r-ingestion.md`, `data/sources/t1-national/`, `specs/evidence/discovery-5000-r-2025-*.json`, and `tests/test_t1_5000r_ingestion.py`.

### T1 5000-R full mapped-field classification and capability scope (2026-10-14)

The 2025 5000-R return now normalizes 268 bilingual semantic candidates: 252 writable fields and 16 read-only calculations. Exact-path adapters reuse the tested T1 identity, partial-date, repeated-amount, choice-group, spouse amount, and federal-tax-table logic while accounting for this edition's unwrapped French paths and its missing organ-donor group. All 17 remaining XFA paths are page metadata or the Clear Data action; all eight Clear Data widgets are classified and excluded. The manifest capability scope pins 268 fields, 252 writable values, 16 protected values, 278 normalized widgets, eight action widgets, and the exact 17 excluded paths. Its E2E fills the full writable scope in both languages, reads all 268 fields, preserves read-only values, and independently verifies pixel changes inside every writable widget rectangle. Validation: `tests/test_t1_5000r_ingestion.py` (2 passed, including source-tree replay) and `tests/test_t1_identity_fields.py` (2 passed). Full source-tree replay: 136 artifacts, 18 guide sections, 104 rendered-geometry reports, SQLite integrity `ok`, zero FK violations. The catalog now has 68 forms and scoped read/fill support for 67 (36 T1, 31 T2); printed T2203 is the sole `structure_only` form. See `specs/t1-5000-r-ingestion.md`, `cra_forms/ingest.py`, the bilingual 5000-R manifests, and `tests/test_t1_5000r_ingestion.py`.

### T2203 NL428MJ first-page static inputs (2026-10-14)

The bundled NL428MJ Part 4 begins on T2203 PDF page 14. A bilingual extractor adds 15 review-required decimal/percentage candidates on this page: taxable income line 1, amount cells for lines 16–27, and separate repeated occurrences for operand/result cells on lines 21 and 24. It validates localized form/part headings, exact localized line text, the printed line-number position, lower cell rules, and dollars/cents dividers. English and French use distinct measured vertical positions and two French operand-column shifts where the labels change table geometry. Twelve localized `written_only` rules retain the two separate line-16 source-selection instructions, other source-transfer instructions, and the summary-page calculations with explicit input/output field targets; every stored rule-text excerpt appears verbatim on its localized source page, and no tax calculation is executed. Standard-print replay now removes obsolete page-sourced rule localizations when a newer extraction replaces them, while preserving guide and XFA-path rule records; the regression injects the former combined line-16 rule and verifies it disappears. The public CLI test fills and reads back all 309 mapped fields in both languages, validates the new rule targets and text, exercises occurrence/percentage typing and SQLite replay replacement, and validates the result schemas (1 passed per language). The opt-in independent PDF.js gate checks all 300 decimal cells in dollars/cents regions and all nine integer/percentage fields in both languages (2 passed). Full source-tree replay passes for all 136 artifacts, and the refreshed report retains 68 forms (37 T1, 31 T2), with 67 read/fill supported; SQLite integrity is `ok` with zero FK violations. The NL428MJ tax-bracket table and all later provincial package pages remain unmapped; T2203 stays `structure_only`. See `cra_forms/static_layout.py::extract_t2203_nl428_first_page_candidates`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.

### T2203 full mapped-slice independent text-placement gate (2026-10-14)

The opt-in PDF.js text-layer gate now checks the full 294-field T2203 static overlay in both languages instead of one representative amount. It verifies both the whole-dollar and cents text inside each of the 286 decimal cells, plus all six integer and two percentage fields, against their catalogued page rectangles. PDF.js page text is cached during a run so each page is extracted once. Validation: `CRA_PDFJS_RENDER=1 .venv/bin/pytest -q tests/test_t1_t2203_printed_inventory.py -k independent_pdfjs_text_layer` (2 passed, 149.84 seconds). This closes independent placement verification for the currently mapped slice; handwriting, unmapped pages, and whole-form support remain open, so T2203 remains `structure_only`.


### T2203 NL428MJ progressive tax table (2026-10-14)

The page-14 static extractor now adds the 32 writable amount cells in the NL428MJ progressive-tax tables: lines 2, 4, 6, and 8 across four bracket columns, and lines 9, 11, 13, and 15 across the second set of four columns. The printed bracket thresholds (lines 3/10), rates (5/12), and base taxes (7/14) are verified source constants and are not writable candidates. Each localized `written_only` instruction is linked to its bracket-column inputs and output; the existing two conditional line-16 instructions now link all four line-8 or line-15 column outputs to line 16. Together with the existing summary cells, the page has 47 candidates and 44 localized rule records (12 summary/selection plus 32 table-step rules), without executing tax calculations or selecting a bracket. The complete T2203 mapped slice is now 341 fields per language; the bilingual public-CLI fill/readback gate covers the entire slice (4 targeted bilingual tests passed), and the independent PDF.js placement gate passes all 673 text checks per language (2 passed). Full source-tree replay completed for 136 artifacts; the regenerated report retains 68 forms (37 T1, 31 T2), 67 read/fill supported, and T2203 as `structure_only`. SQLite integrity is `ok` with zero foreign-key violations. Later NL428MJ pages and whole-form capability remain open.

### T2203 NL428MJ continuation (2026-10-14)

The next NL428MJ page (PDF page 15) now contributes 21 bilingual review-required cells for lines 28–49. The extractor preserves the separate line 29 input/result and line 34 percentage/operand occurrences, excludes printed constants such as line 32's 100%, and retains the localized calculation/transfer instructions as 20 `written_only` rules with field targets. Lines 39 and 46 contain printed codes 61750 and 61820 in the amount areas; their writable-cell interpretation remains unresolved, so the cells are excluded and line 48's rule carries an explicit review note. Corrected French percentage rectangles stop before the printed percent glyph. All 362 mapped T2203 fields now pass bilingual CLI fill/readback; the opt-in PDF.js text-layer placement gate passes for both languages (2 passed). The expanded extraction has since passed full catalog replay/report refresh; later NL428MJ pages and whole-form capability remain open, and T2203 remains `structure_only`.

### T2203 NL428MJ page-15 catalog replay (2026-10-14)

The expanded T2203 extraction now survives a full `ingest-tree` replay of all 136 pinned artifacts. The refreshed report contains 68 forms / editions (37 T1 and 31 T2); 67 have read/fill support (36 T1 and 31 T2), while T2203 remains `structure_only`. SQLite stores 362 candidates in each T2203 language artifact, with 47 on PDF page 14 and 21 on page 15; the two pages together retain 64 localized rule records and 145 linked field targets per language. SQLite integrity is `ok` with zero foreign-key violations. The bilingual all-field CLI roundtrip and independent PDF.js placement gates both pass. See `specs/t1-t2203-printed-inventory.md` and `tests/test_t1_t2203_printed_inventory.py`.

### T2203 NL428MJ low-income reduction mapping (2026-10-14)

The third NL428MJ page (PDF page 16) now contributes 27 bilingual review-required decimal cells on lines 50–65 and 67–72. The family-income calculation maps both columns separately on lines 52–56 and the combined line 57; lines 66's printed 16% stays a fixed constant. Twenty-one bilingual `written_only` rules preserve the cross-page transfers, two-column arithmetic, conditional line 64 threshold, and onward transfers through line 72; line 50's spouse amount is explicitly external and unmapped. Geometry review caught and corrected the column overlap and excluded printed plus/minus/equality symbols from value boxes. Direct localized source/target tests pass (2); the public bilingual CLI fill/readback gate passes all 389 mapped fields (2 cases). The independent PDF.js placement gate and full source-tree replay are in progress. T2203 remains `structure_only`; subsequent pages remain unmapped.

### T2203 NL428MJ page-16 verification (2026-10-14)

The independent PDF.js text-layer gate passes for the expanded 389-field mapped slice in both languages, checking both amount portions of all 377 decimal fields plus 12 integer/percentage fields (766 checks per language). Full `ingest-tree` replay stores 136 artifacts and 18 guide sections; each T2203 artifact has 389 static candidates, with 47 on page 14, 21 on page 15, and 27 on page 16. The three mapped NL428MJ pages retain 85 localized rules and 197 static field targets per language. The refreshed report remains at 68 forms / editions (37 T1, 31 T2), with read/fill support for 67 (36 T1, 31 T2); T2203 stays `structure_only`. SQLite integrity is `ok` and foreign-key violations are zero. Focused bilingual rule/source tests, full CLI fill/readback, PDF.js placement, Python compilation, and `git diff --check` pass.

### T2203 Schedule NL(S2)MJ spouse-transfer schedule (2026-10-14)

The bilingual extractor now maps all 12 amount cells on PDF page 17: lines 1–12 of Schedule NL(S2)MJ. It verifies the localized schedule heading, exact row text, unique line markers, lower cell rules, and cents dividers, with separate English/French vertical measurements and the taller French line-12 box. Thirteen localized `written_only` rules preserve the four spouse-source inputs, their line-5 subtotal, the conditional line-6 taxable-income calculation (including the printed 8.7% constant), three more spouse-source inputs, the line-10 subtotal, line-11 and line-12 differences, and the final transfer. The last rule links Schedule line 12 to the existing Newfoundland-and-Labrador Part 3 line 58640 field. The direct bilingual source/target tests pass (2); the public CLI roundtrips all 401 mapped fields in both languages, and PDF.js verifies all 790 placements per language (2 cases). Full source-tree replay stores 136 artifacts and 18 guide sections; each T2203 language has 401 candidates, 98 localized rules, and 222 linked targets across mapped pages 14–17. The refreshed report remains at 68 forms / editions, with 67 read/fill supported; SQLite integrity is `ok` with zero foreign-key violations. T2203 remains `structure_only`; later pages remain unmapped.

### T2203 Schedule NL(S11)MJ tuition and education amounts (2026-10-14)

The bilingual extractor now maps 19 writable cells on PDF page 18: one field on lines 1–2, both month-count and amount cells on lines 3–4, and one amount on each line 5–17. Month counts are integers; the corresponding amounts and all remaining cells are decimals. Printed values and conditions ($60, $200, 8.7%, $44,192, $5,000, and federal Schedule 11 box 32005) are represented as source-linked rule text/conditions, not writable cells. Twenty localized `written_only` rules preserve the input provenance, month-factor calculations, line 5/6 totals, conditional line 7 threshold, minimum selections, subtotals, and transfer branches. The result at line 13 links to Part 3 line 58560; line 17 links to both Part 3 line 58600 and Schedule NL(S2)MJ line 4. Direct bilingual source/target tests pass (2). Full 420-field CLI fill/readback passes in both languages, and the independent PDF.js gate verifies 826 placements per language. Full source-tree replay stores 136 artifacts and 18 guide sections; the refreshed report remains 68 forms / editions, with 67 read/fill supported. SQLite integrity is `ok` with zero foreign-key violations. Each T2203 language now has 420 static candidates, 118 localized rules, and 266 linked field targets; T2203 remains `structure_only` while later pages remain unmapped.

### T2203 NL428MJ worksheet page 19 (2026-10-14)

The next bilingual T2203 static slice maps 21 writable decimal cells on PDF page 19 across the NL428MJ worksheet for lines 58080, 58120, 58160, and 58200. It excludes printed base amounts, thresholds, and rates, preserves the three repeated dependant columns with occurrence-specific IDs, and verifies localized worksheet headings, step markers, lower cell rules, and decimal dividers. Twenty-five localized `written_only` rules preserve source directions and arithmetic operands without executing tax calculations. Focused bilingual geometry/source-text tests pass; the public CLI fill/readback gate passes for all 441 mapped candidates in both languages. The independent PDF.js placement gate verifies the entire 441-field slice in both languages (868 placements per language). Full source-tree replay stores 136 artifacts and 18 guide sections; the refreshed report has 68 forms / editions and 67 read/fill-supported forms. Each T2203 language artifact has 441 static candidates, 143 localized rules, and 305 static field-target links. SQLite integrity is `ok` with zero foreign-key violations. T2203 stays `structure_only`; later worksheet and provincial pages remain unmapped.


### T2203 NL428MJ caregiver worksheet line 58400 (2026-10-14)

The bilingual pipeline now maps the 13 writable decimal cells in the caregiver worksheet on PDF page 20: input/calculation steps 2–5 for each of three dependants, plus the combined step-6 amount. The fixed $3,514 base amount remains excluded. Fourteen `written_only` rules preserve source text, arithmetic dependencies, and the transfer to Part 3 line 58400. Direct source-text/geometry tests pass, the full public CLI fills and reads back all 454 mapped fields in both languages, and the independent PDF.js gate verifies all 894 text placements per language. Full replay processes 136 artifacts and 18 guide sections; the catalog report remains at 68 forms / editions and 67 read/fill-supported forms. SQLite integrity is `ok` with zero foreign-key violations. T2203 remains `structure_only`; its disability worksheets and subsequent provincial pages remain unmapped.


### T2203 NL428MJ disability amount for self (2026-10-14)

The bilingual page-20 worksheet slice for line 58440 now maps four writable decimal cells at steps 3, 5, 6, and 7, plus five localized `written_only` rules. Printed base/max amounts, threshold, under-18 condition, and $10,981 cap remain source-linked conditions/constants. Direct bilingual geometry and source-text tests pass; the full public CLI roundtrips all 458 fields in English and French, and PDF.js independently checks all 902 placements per language. Full source-tree replay processes 136 artifacts and 18 guide sections; the catalog report remains 68 forms / editions with 67 read/fill-supported. Each T2203 language artifact now contains 458 candidates, 162 localized rules, and 347 static field-target links. SQLite integrity is `ok` with zero foreign-key violations. T2203 remains `structure_only`; line 58480 and later worksheets/pages remain unmapped.


### T2203 NL428MJ disability amount transferred from a dependant (2026-10-14)

The line 58480 worksheet on PDF page 20 now maps nine writable decimal cells for the one dependant represented in the printed worksheet (steps 3, 5–12); additional dependants use a separate sheet. Ten bilingual `written_only` rules preserve source wording and targets, the under-18/18-or-older line-6 branch, the dependant NL428 line-32 input, and the transfer total to Part 3 line 58480. Focused bilingual source/geometry tests pass. The full public CLI roundtrips all 467 fields in English and French, and PDF.js independently verifies all 920 placements per language. Full source-tree replay processes 136 artifacts and 18 guide sections; catalog totals remain 68 forms / editions and 67 read/fill-supported, with T2203 `structure_only`. Each T2203 language artifact contains 467 candidates, 172 localized rules, and 366 static field-target links. SQLite integrity is `ok` with zero foreign-key violations. Later worksheets and provincial pages remain unmapped.


### T2203 NL428MJ medical-expense worksheets (2026-10-14)

The bilingual page-21 slice now maps the three input/calculation cells for line ME/FM and three steps per dependant for line 58729, plus the combined total: thirteen fields overall. Fifteen localized `written_only` rules preserve input sources, the fixed $2,410-or-3% selections, arithmetic, and Part 3 transfers. The NL Part 3 ME/FM destination was previously absent from the catalog; the Part 3 grid extractor now maps its NL/PE/NS cells, canonicalizing French FM to ME while preserving the localized printed identifier. Direct bilingual geometry/source tests and 12 Part 3 regressions pass. The public CLI roundtrips all 483 fields in English and French; PDF.js verifies all 952 placements per language. Full replay stores 136 artifacts and 18 guide sections; the catalog report remains at 68 forms / editions and 67 read/fill-supported forms, with T2203 `structure_only`. Each T2203 language artifact contains 483 candidates, 187 localized rules, and 394 static field-target links. SQLite integrity is `ok` with zero FK violations. Page-21 dividend/political worksheets and later pages remain open.
### T2203 page-21 dividend-credit worksheet (2026-10-14)

Extended the bilingual T2203 printed-form pipeline to the Newfoundland and Labrador line-20 dividend-credit worksheet. Six amount cells (A/B/C and worksheet steps 1/2/3) now have page-space bounding boxes, decimal split locations, bilingual descriptions, exact localized source directions, and a written-only transfer to the existing NL428MJ Part 4 line-20 field. The printed 3.2% and 6.3% rates remain fixed source constants. The standard-print ingestion test passes in English and French, roundtripping all 489 current static fields through the public fill/read CLI. The independent PDF.js text-layer test passes for all 964 placements per language. Full source-tree replay processes 136 artifacts; each T2203 language contains 489 candidates, 233 localized rules, and 586 static field-target links. SQLite integrity is `ok` with zero foreign-key violations, and the report still marks 67 of 68 editions as read/fill supported. T2203 remains structure-only at the whole-form capability level; the political-contribution worksheet and later pages remain open.

### T2203 PE428MJ taxable-income bracket table (2026-10-14)

Mapped the PE428MJ page-22 taxable-income table in both languages: line 1 and steps 2, 4, 6, and 8 for each of five income brackets, totaling 21 decimal fields. Twenty-two localized `written_only` rules preserve the line-26000 source, bracket-selection instruction, subtraction, rate multiplication, and bracket-base additions. Printed thresholds, percentages, and previous-bracket tax amounts stay fixed. The standard-print CLI gate passes for all 533 mapped fields in English and French; independent PDF.js verifies all 1,052 placements per language. Full source-tree replay covers all 136 artifacts and 18 guide sections; SQLite confirms 533 candidates per T2203 language, 283 localized rules, and 682 field-target links per language with integrity `ok` and zero FK violations. The catalog remains at 68 editions, 67 with scoped read/fill support; T2203 remains structure-only as a whole form. PE428MJ summary lines and following pages remain open.

### T2203 page-21 political-contribution credit worksheet (2026-10-14)

Added twelve bilingual decimal cells for steps 1, 3, 5, and 7 across the three line-61750 contribution bands. The static base amounts, rates, and base credits in steps 2, 4, and 6 remain printed constants. Seventeen localized `written_only` rules preserve the $1,150/$500 cap instruction, external line-61750 source, band conditions, arithmetic directions, and each branch's transfer to NL428MJ Part 4 line 40. Geometry excludes printed operators from writable amount regions and accounts for the taller French final-output boxes. Bilingual source/geometry tests pass; the standard-print ingestion and CLI gate passes in both languages with all 501 fields, including an explicit assertion that the cap and all branch outputs target Part 4 line 40. PDF.js independently verifies 988 placements per language. Full source-tree replay processes 136 artifacts and 18 guide sections; each T2203 language has 501 candidates, 250 localized rules, and 614 static field-target links. The refreshed report still contains 68 editions with 67 read/fill-supported; SQLite integrity is `ok` with no foreign-key violations. T2203 remains structure-only; later pages remain open.

### T2203 PE428MJ family-income worksheet slice (2026-10-14)

Added bilingual mappings for both columns of PE428MJ lines 30–34 and the combined line-35 total on PDF page 23. The 11 decimal candidates retain localized descriptions, line-number and cell geometry evidence, column occurrence, and the French page's measured 33-point vertical shift. Eleven localized `written_only` rules preserve line 23600/21300/11700 input directions, the line 30+31 and line 32−33 calculations, and the line-35 total; the pipeline does not calculate the family income. Focused bilingual source/geometry tests pass, the full public CLI fills and reads back all 533 mapped T2203 fields in both languages (2 passed), and PDF.js verifies 1,052 placements per language (2 passed). Full source-tree replay processes 136 artifacts and 18 guide sections; each T2203 language has 533 candidates, 283 localized rules, and 682 linked static targets. SQLite integrity is `ok` with zero FK violations. The regenerated report retains 68 editions (37 T1, 31 T2), with scoped read/fill support for 67; T2203 remains `structure_only`, and the PE schedule's other rows and child-detail grid remain unmapped. See `cra_forms/static_layout.py::extract_t2203_pe428_family_income_candidates`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 PE428MJ adjustment lines 21–29 (2026-10-14)

Mapped the nine writable decimal/percentage cells on PDF page 23: line 21 has distinct source-amount and 9.5%-result occurrences; lines 22–23 hold the dividend-credit source and subtotal; lines 25–26 hold percentages; lines 27–28 hold adjusted tax amounts; and line 29 accepts an unused spouse amount. Ten localized `written_only` rules preserve source directions, the 9.5% constant, subtotal, percentage adjustment, line-20 subtraction, spouse source, and the conditional transfer to line 50 on the next page. The line-21 subtotal is linked to the four PE Part 3 source fields for lines 58230, 58360, 58365, and 58500; an integration assertion verifies each exact input/output relationship. English/French source-label and vector-geometry tests pass; French corrections include a six-point line-21 cell shift and lower line-28/29 rows. The public CLI fills and reads all 542 mapped fields in both languages (2 passed), and PDF.js verifies 1,068 placements per language (2 passed). Full replay processes 136 artifacts and 18 guide sections; SQLite confirms 542 candidates, 293 localized rules, and 703 static targets per T2203 language, integrity `ok`, and zero FK violations. The catalog report remains 68 editions with scoped read/fill support for 67; T2203 is still `structure_only`. Lines 36 onward and later provincial pages remain unmapped. See `cra_forms/static_layout.py::extract_t2203_pe428_adjustments_candidates`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 PE428MJ young-children detail grid (2026-10-14)

Mapped the 19 bilingual value boxes on PDF page 23: three child names and three relationship text fields without printed line identifiers, nine integer birth-date components, three eligible-month counts, and their integer total. Localized headers anchor each field; the English and French page layouts retain their distinct row and column positions, and the plus/equality symbols stay outside writable cells. Two localized `written_only` rules preserve the three-month sum and transfer of its total to PE Part 3 line 58229. Static candidate storage now permits a NULL printed identifier and migrates existing catalogs while retaining rule links. The focused source/geometry tests pass; bilingual public CLI fill/readback passes for all 561 T2203 candidates, and independent PDF.js verifies 1,087 value placements in each language. Full `ingest-tree` replay processed all 136 artifacts and 18 guide sections; each T2203 language has 561 candidates, 295 localized rules, and 709 linked static targets. SQLite integrity is `ok` with zero foreign-key violations. The catalog still has 68 editions (37 T1 and 31 T2), with scoped read/fill support for 67 (36 T1 and 31 T2); T2203 remains `structure_only` as a whole form. See `cra_forms/static_layout.py::extract_t2203_pe428_young_children_candidates`, `tests/test_t1_t2203_printed_inventory.py`, and `tests/test_schema_migrations.py`.


### T2203 PE428MJ low-income worksheet lines 36–66 (2026-10-14)

Mapped 30 bilingual fields on PDF page 24, including the dependent-child count and amount, Part 4 inputs and outputs, and the two-column lines 52–66 worksheet. Nineteen localized `written_only` rules preserve the printed sources, calculations, conditional transfer, and Part 5 line-2 transfer; no tax arithmetic is executed. Focused geometry/rule tests pass. The previous full standard-print integration roundtripped all 591 fields in both languages, and independent PDF.js checks all 1,145 placements per language. Full source-tree replay completed for 136 artifacts and 18 guide sections; SQLite contains 591 candidates, 313 linked written-only rules, and 760 static rule-target links per T2203 language. Integrity is `ok` with zero foreign-key violations. The catalog remains at 68 editions, with 67 having scoped read/fill support; T2203 remains `structure_only`. PE428MJ page 25 onward and other provincial pages remain unmapped. See `cra_forms/static_layout.py::extract_t2203_pe428_low_income_candidates`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 PE(S2)MJ spouse-transfer schedule (2026-10-14)

Added 12 bilingual decimal fields on PDF page 25, lines 1–12. The extractor checks the localized schedule title and row descriptions, printed line-number positions, vector rules, and cents dividers; it excludes the printed arithmetic operators from the writable cells. Thirteen localized `written_only` rules preserve spouse-return and PE428 inputs, the $33,328 conditional line-6 source and 9.5% calculation, both subtotals, adjusted taxable income, the zero floors, and the transfer from line 12 to PE Part 3 line 58640. Focused source/geometry tests and the full bilingual public CLI fill/readback test pass for all 603 fields; independent PDF.js verifies all 1,169 placements in each language. T2203 remains `structure_only`. See `cra_forms/static_layout.py::extract_t2203_pes2mj_candidates`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 PE(S11)MJ and central Part 3 subtotal slice (2026-10-14)

Mapped the 12 PE(S11)MJ page-26 fields in both languages, including integer month inputs and decimal rate results on lines 3 and 4. Thirteen `written_only` rules preserve external tuition sources, printed rates, the federal box-32005 condition, bracket-dependent PE428MJ line-8 source, subtotal and lesser-of calculations, and transfer to PE line 58560. The line-8 source was previously missing from the normalized catalog, so the central Part 3 subtotal extractor now maps and links all three NL/PE/NS `Subtotal (S11)MJ` outputs to their preceding amount cells; PE(S11)MJ line 8 targets the PE subtotal field. The bilingual full CLI roundtrip passes for all 618 fields, and PDF.js verifies 1,197 placements per language. Focused page/subtotal tests (8), the static identifier migration test, and compilation pass. Full source replay processed 136 artifacts and 18 guide sections; each T2203 language has 618 candidates, 342 linked rules, and 861 target links. SQLite integrity is `ok` with zero foreign-key violations. The current report still shows 67 of 68 editions with scoped read/fill support; T2203 remains `structure_only`. See `cra_forms/static_layout.py::extract_t2203_pes11mj_candidates`, `cra_forms/static_layout.py::extract_t2203_central_s11mj_subtotals`, and `tests/test_t1_t2203_printed_inventory.py`.

### T2203 PE428MJ worksheet age and dependant inputs (2026-10-14)

Added the bilingual page-27 PE428MJ worksheet to the static extraction pipeline. It maps 21 decimal cells for the age, spouse, eligible-dependant, and infirm-dependant calculations, with 25 localized `written_only` instructions. The four final worksheet outputs link to the matching PE Part 3 fields. French geometry records the measured nine-point downward shift across the dependant grid and result cell. Focused English/French extractor, source-text, target-link, ingest, fill, and readback tests pass. The full standard-print regression passes for all 639 fields in both languages; PDF.js independently verifies 1,239 placements per language. Full tree replay processes 136 artifacts and 18 guide sections; each T2203 language artifact contains 639 fields, 368 linked rules, and 904 static field-target links. SQLite integrity is `ok` with zero foreign-key violations. The regenerated report remains at 68 forms (37 T1 and 31 T2), 67 with scoped read/fill support; T2203 remains `structure_only`. See `cra_forms/static_layout.py::extract_t2203_nl428_worksheet_page19_candidates`, `cra_forms/ingest.py`, and `tests/test_t1_t2203_printed_inventory.py`.

### T2203 PE428MJ caregiver and disability worksheet slice (2026-10-14)

Extended PDF page 28 with 13 caregiver cells, four disability-for-self cells, and nine disability-transfer cells. The bilingual extractors verify localized worksheet labels, printed row markers, cell boundaries, and dollars/cents dividers; French geometry accounts for the measured shifted rows. Twenty-nine localized `written_only` rules preserve source instructions, PE428-specific line-30 references, under-18 conditions, the $10,909 cap, and result transfers. The final results link to the PE Part 3 line 58400, 58440, and 58480 fields. Focused tests pass for both languages, including persisted rule-target links and fill/readback of all 26 page fields. The complete standard-print CLI regression passes for all 665 mapped fields per language, and independent PDF.js verifies 1,291 placements in each language. Full source-tree replay processes 136 artifacts and 18 guide sections; each T2203 language has 665 candidates, 397 localized rules, and 960 static field-target links. SQLite integrity is `ok` with zero foreign-key violations. The refreshed report remains at 68 forms (37 T1 and 31 T2), with scoped read/fill support for 67; T2203 stays `structure_only`. See the page-28 extractors and tests in `cra_forms/static_layout.py` and `tests/test_t1_t2203_printed_inventory.py`.

### T2203 PE medical-expense worksheet (2026-10-15)

The first page-29 worksheet is now mapped bilingually: three ME/FM cells and ten line-58729 cells for three dependants and the subtotal. The extractor checks the localized page headings, printed step markers, cell rules, and dollars/cents dividers; it uses the PE column geometry and separately measured French row/divider offsets. Fifteen localized `written_only` rules preserve source directions, the $1,678-or-3% limits, per-dependant subtraction, subtotal, and transfers to PE Part 3 lines ME and 58729. Focused English/French source, geometry, rule, and target-link tests pass. Both PE medical slices fill and read back all 13 fields; the full bilingual public CLI gate also fills and reads all 678 currently mapped T2203 fields. The remaining page-29 dividend and political-contribution worksheets are not mapped yet, so page 29 and T2203 as a whole remain incomplete and `structure_only`.


### T2203 PE page-29 dividend and political worksheets (2026-10-15)

Completed the remaining two PE428MJ worksheets on PDF page 29. The bilingual extractor now maps six dividend-credit amounts and twelve political-contribution amounts, retaining printed rates and fixed credits as source constants; 24 new localized `written_only` rules preserve their inputs, branches, calculations, and transfers to PE Part 4 lines 13 and 57. The tax-table extractor also maps its existing PE Part 4 line-13 result cell, linking the dividend worksheet output to the destination. The page now has 31 mapped cells across medical, dividend, and political worksheets. Focused bilingual tests pass, the full standard-print CLI regression fills and reads all 697 mapped fields in both languages, compilation passes, and independent PDF.js verifies all 1,355 placements in each language. Full source-tree replay processes all 136 artifacts and 18 guide sections; SQLite integrity is `ok` with zero foreign-key violations. The refreshed report retains 68 forms/editions (37 T1 and 31 T2), with scoped read/fill support for 67 (36 T1 and 31 T2). Each T2203 language has 697 candidates, 436 localized rules, and 1,030 static field-target links. T2203 remains `structure_only`; its many other pages and whole-form capability remain open. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 NS428MJ tax-table slice (PDF page 30, 2026-10-15)

Mapped taxable income and the four writable amounts (steps 2, 4, 6, and 8) across all five Nova Scotia tax brackets. The bilingual extractor validates the Part 4 title, exact bracket headings and line-number markers, cell rules, and cents dividers. Printed thresholds, rates, and base taxes are retained as fixed constants, not fillable fields. Twenty-two localized `written_only` rules preserve the income source, bracket selection, subtraction, multiplication, and addition without running tax logic. Focused bilingual tests pass; the full public CLI fills and reads back all 718 mapped fields in each language, and independent PDF.js checks 1,397 text placements per language. Full source-tree replay processes 136 artifacts and 18 guide sections; each T2203 language stores 718 candidates, 458 localized rules, and 1,077 field-target links. SQLite integrity is `ok` with zero foreign-key violations, and the refreshed report retains 68 editions with scoped read/fill support for 67; T2203 remains `structure_only`. The next unmapped page begins NS428MJ adjustments and its low-income reduction worksheet. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 NS428MJ adjusted-family-income worksheet (PDF page 31, 2026-10-15)

Added eleven bilingual fields to the NS428MJ page-31 worksheet: lines 34–38 across both spouse columns and the line-39 family-income total. The extractor validates the localized section/row text, unique printed line anchors, lower cell rules and dollars/cents dividers, excluding the printed plus, equals and minus marks. The French column grid is measured nine points below the English one. Eleven localized `written_only` rules preserve the income sources, per-column subtotals, zero floor and line-39 combination; no calculations execute. Focused source/geometry/target tests pass, as do the full public-CLI fill/readback for 729 mapped fields and independent PDF.js checks for 1,419 placements per language. Full source-tree replay stores 729 candidates, 469 localized rules, and 1,098 static field-target links per T2203 language; SQLite integrity is `ok` with zero foreign-key violations. The refreshed report remains at 68 editions, with scoped read/fill for 67; T2203 remains `structure_only`. The remaining page-31 NS428MJ adjustment and low-income reduction worksheet is still unmapped. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.


### T2203 NS428MJ page-31 adjustment lines 29–33 (2026-10-15)

Mapped five decimal cells in the NS428MJ Part 4 continuation: the amount from line 28 of the prior page, the resident-only Form T2036 credit, line 31's zero-floor difference, box-52480 research-and-development recapture, and line 33's subtotal. The bilingual geometry checks the exact line markers, cell rules and cents dividers, and excludes the printed minus, equals, and plus symbols from the writable boxes. Five `written_only` rules preserve the localized source instructions and link the two calculations. The first full-slice run exposed that lines 31 and 33's equals signs sat inside the initial boxes; shifting both boxes right fixed exact readback and independent placement. Focused tests and isolated fill/readback of the five new cells pass in English and French. The 734-field full CLI regression and 1,429-placement PDF.js gate pass. Full-tree replay stores 734 candidates, 474 localized rules and 1,107 static field-target links per T2203 language; SQLite integrity is `ok` with no FK violations. T2203 remains structure-only, and lines 40–53 of the NS low-income worksheet remain unmapped. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.

The NS428MJ low-income worksheet now maps 13 bilingual fields on page 31 (lines 40–47, 49, and 51–53, including box 60999 as an integer count); the printed $15,000 base and 5% rate remain fixed constants. Fourteen written-only rules preserve the claims, child-count multiplication, source transfer, reductions, and nonresident path, and line 43 links to the Nova Scotia line 58160 input. Bilingual geometry and dependency tests pass, as do the full 747-field CLI fill/readback and 1,452-placement PDF.js gates in both languages. Full-tree replay stores 747 candidates, 488 localized rules, and 1,137 field-target links per language with clean SQLite integrity and foreign keys. T2203 remains structure-only. See `specs/t1-t2203-printed-inventory.md`.

NS428MJ page 32 now has an 18-field bilingual static slice on lines 54–68. The multiplier rows retain separate entered operands and credit outputs, fixed printed rates/maximums, and localized box identifiers; line 68 transfers to Part 5 line 3. Nineteen written-only rules preserve sourcing, credit calculations, reductions, conditions, and the Part 5 transfer; the age-credit rule links taxable income from NS428MJ line 1. Focused geometry/rule tests and 18-field fill/readback pass, as do the full 765-field CLI and 1,488-placement PDF.js gates in both languages. Full-tree replay stores 765 candidates, 507 localized rules, and 1,176 field-target links per language with SQLite integrity `ok` and zero foreign-key violations; the refreshed catalog report retains 67 bilingual read/fill-supported forms and T2203 as structure-only. See `specs/t1-t2203-printed-inventory.md`.

### T2203 NS(S2)MJ spouse-transfer schedule (PDF page 33, 2026-10-15)

Mapped 15 bilingual decimal cells on the Nova Scotia spouse-transfer schedule, including the conditional line-6 taxable-income input/result, line-10 and line-11 carry-forward cells, and final line-12 transfer to Part 3 line 58640. Seventeen localized `written_only` rules preserve spouse-source instructions, the $1,173 pension cap, the $30,507 threshold, the 8.79% divisor, zero-floor calculations and the destination link. Source and geometry extraction, full CLI fill/readback for all 780 mapped cells, and independent PDF.js placement verification (1,518 placements per language) pass in both languages. The first full-slice readback caught an equals sign inside the line-10 sum cell; the writable region now starts after that printed operator. Full source-tree replay stores 780 candidates, 524 localized rules, and 1,208 static field-target links per language; SQLite integrity is `ok` with zero foreign-key violations. The refreshed report still lists 68 forms/editions with 67 scoped read/fill supported; T2203 remains structure-only as a whole form. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, and `tests/test_t1_t2203_printed_inventory.py`.

### T2203 NS(S11)MJ tuition schedule (PDF page 34, 2026-10-15)

Added 21 bilingual fields and 23 `written_only` rules for Nova Scotia tuition and education amounts, including integer month inputs for federal Schedule 11 lines 32010 and 32020, the printed $60/$200 monthly calculations, the taxable-income threshold and NS428MJ line-8 divisor, the student claim to Part 3 line 58560, and designated-individual transfers to line 58600 and NS(S2)MJ line 4. French row shifts are measured per section; exact full-slice fill/readback passes in both languages, and independent PDF.js verifies 1,558 placements per language. The initial readback exposed the printed minus sign in line 8's writable area; the candidate now excludes it. Full source-tree replay processed 136 artifacts and 18 guide sections. Each T2203 language now has 801 candidates, 547 localized rules, and 1,258 target links; SQLite integrity is `ok` with zero foreign-key violations. T2203 remains structure-only overall. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, and `tests/test_t1_t2203_printed_inventory.py`.

Mapped the 21 writable decimal cells in the NS428MJ credit worksheet on PDF page 35: age amount lines 2/4/6/7, spouse and eligible-dependant lines 2/3, three infirm-dependant columns on lines 2–5, and the line-6 total. The bilingual extractor verifies localized source text, line anchors, cell boundaries, dollars/cents dividers, and excludes printed subtraction/addition operators. Twenty-five `written_only` rules preserve income sources, zero-floor calculations, fixed thresholds and rates, and transfers to Part 3 lines 58080, 58120, 58160, and 58200; no tax calculations run. Full-slice public-CLI fill/readback passes for all 822 fields in both languages, and independent PDF.js verifies all 1,600 placements per language. Full source-tree replay processes 136 artifacts and 18 guide sections; each T2203 language has 822 candidates, 572 localized rules, and 1,304 target links. SQLite integrity is `ok` with zero foreign-key violations. T2203 remains `structure_only` as a whole form.

### T2203 NS428MJ caregiver and disability worksheets (PDF page 36, 2026-10-15)

Extended the bilingual NS428MJ worksheet mapping with 26 decimal values: 13 line-58400 caregiver cells, four line-58440 disability-for-self cells, and nine line-58480 dependant-transfer cells. The extractors validate localized headings, cell dividers and row geometry, account for French offsets, and retain the printed $10,790 cap and other fixed amounts as rule evidence. Twenty-nine written-only rules preserve the sources, calculations, age/expense conditions and transfers to the matching Nova Scotia Part 3 lines. Source/geometry and rule-target tests pass in English and French. Full public-CLI fill/readback passes for all 848 fields in both languages; independent PDF.js verifies all 1,652 placements per language. Full source-tree replay processed 136 artifacts and 18 guide sections. Each T2203 language now has 848 candidates, 601 localized rules and 1,360 static field-target links. SQLite integrity is ok with zero foreign-key violations. T2203 remains structure-only overall.

### T2203 NS428MJ medical-expense worksheets (PDF page 37, 2026-10-15)

Added the Nova Scotia medical-expense worksheet slice in English and French: 13 decimal candidates for ME/FM and line 58729, with bilingual cell geometry, cents dividers, and operator-free boxes despite the localized dependant-row heights. Fifteen `written_only` rules preserve the line-33099 source, $1,637-or-3% threshold, zero-floor arithmetic, dependant line-23600 inputs, dependant-column sum, and transfers to Nova Scotia Part 3 lines ME and 58729. Full public-CLI fill/readback passes for all 861 mapped fields in each language, and PDF.js independently verifies 1,678 placements per language. The rule schema now stores evidence at the localized rule-record level so fixed constants and source text remain associated with the correct language and artifact; `describe` exposes the evidence. The focused bilingual extraction and the full two-language catalog/fill/readback gate pass. Whole-form T2203 remains `structure_only`; page 37’s dividend worksheet and following pages are still open.

### T2203 NS428MJ dividend worksheet and line-13 destination (PDF pages 37 and 30, 2026-10-15)

Added six bilingual NS dividend worksheet amount cells on page 37 and the linked NS428MJ line-13 destination amount on page 30. Seven `written_only` rules retain the line-12000 and line-12010 sources, printed 1.5% and 8.85% rates, A-minus-B and result-sum directions, and the worksheet-to-line-13 transfer. The extractor verifies localized heading and step markers, vector cell bounds and cents dividers; the destination box excludes the printed plus sign and accounts for the taller French row. Direct bilingual geometry/source tests and targeted catalog ingest/fill/readback pass. The full public-CLI fill/readback passes for all 868 candidates per language; PDF.js independently verifies 1,692 placements per language. Full source-tree replay processes 136 artifacts and 18 guide sections. Each T2203 language now contains 868 candidates, 623 localized rules and 1,430 linked field targets. SQLite integrity is `ok` with zero FK violations; the refreshed report still shows 67 of 68 catalogued forms with read/fill support, while T2203 remains structure-only overall. See `cra_forms/static_layout.py`, `cra_forms/ingest.py`, `tests/test_t1_t2203_printed_inventory.py`, and `specs/t1-t2203-printed-inventory.md`.

### T2203 NB428MJ taxable-income bracket table (PDF page 38, 2026-10-15)

Added bilingual static mappings for NB428MJ line 1 and the four bracket columns' steps 2, 4, 6, and 8: 17 decimal fields. The extractor checks the localized New Brunswick heading and bracket text, per-cell vector boundaries, marker positions, and cents dividers, including the taller final-result row and the French three-point vertical shift. Eighteen localized `written_only` rules retain the line-26000 source, bracket-selection directions, subtraction, rate multiplication, and base-tax additions, while the printed thresholds, rates, and base taxes remain fixed evidence. Focused bilingual geometry/source tests pass. The full T2203 public-CLI fill/readback gate passes for all 885 candidates in each language; independent PDF.js verifies all 1,726 placements in both language PDFs. Full source-tree replay catalogued all 136 artifacts and 18 guide sections; each T2203 language contains 885 candidates, 641 localized rules and 1,440 rule-to-field target links. SQLite integrity is `ok` with zero foreign-key violations. The catalog remains at 68 editions, with 67 read/fill supported and T2203 structure-only overall; the remainder of NB428MJ page 38 and later pages are unmapped.

### T2203 NB428MJ adjusted-family-income worksheet (PDF page 39, 2026-10-15)

Mapped the two-column NB428MJ family-income worksheet in both languages: line 34–38 values in both columns and the combined line-39 value, for 11 decimal fields. The extractor validates the translated worksheet heading and all row directions, text markers, drawn box rules, dividers, and French vertical offsets against page geometry. Eleven `written_only` rules preserve the line-23600, 21300, 23200, 11700, and 12500 sources, per-column additions and zero-floor subtraction, and the combined result transfer to line 45. Focused bilingual geometry/source tests pass. The full public-CLI fill/readback passes for all 896 candidates in each language, and PDF.js verifies all 1,748 placements per language. Refreshed source-tree replay catalogued all 136 artifacts and 18 guide sections; each T2203 language has 896 candidates, 652 localized rules, and 1,461 rule-to-field links. SQLite integrity is `ok` with zero foreign-key violations. T2203 remains structure-only overall; NB428MJ lines 31–33 and 40 onward on page 39 remain unmapped.

### T2203 NB428MJ low-income reduction inputs (PDF page 39, 2026-10-15)

Added 13 bilingual decimal candidates for NB428MJ lines 31–33 and 40–45, 47, and 49–51. Geometry checks validate source labels, box boundaries, cents dividers, operator-excluding offsets, and the measured 30-point French vertical shift in this lower section. Thirteen `written_only` rules preserve the line-30 and spouse carryover sources, zero-floor subtraction, line 33 transfer, fixed $802 claims and printed box numbers, the line-39-to-45 family-income transfer, the $21,920 base and 3% rate, and the remaining reductions. Focused English/French geometry/source tests pass. Full public-CLI fill/readback passes for all 909 candidates in each language, and PDF.js verifies 1,774 placements per language. Full source-tree replay processed all 136 artifacts and 18 guide sections; each T2203 language contains 909 candidates, 665 localized rules and 1,487 field-target links. SQLite integrity is `ok` with zero foreign-key violations. T2203 remains structure-only at whole-form level; New Brunswick lines after 51 remain open.

### T2203 NB428MJ carryover and tax payable (PDF page 40, 2026-10-15)

Added bilingual mappings for NB428MJ lines 52–62: the previous-page and spouse carryovers, unused-amount subtraction, political contribution amount and credit, venture-capital and small-business investor credits, and final New Brunswick tax. Eleven decimal candidates include measured boxes, dividers, and operator exclusions; localized boundaries account for the French row shifts and taller final output cell. Eleven `written_only` rules retain the $500/$2,000/$125,000 caps and transfer the final line-62 amount to T2203 Part 5 line 4. Focused bilingual geometry/source and transfer-target tests pass. Full public-CLI fill/readback passes for all 920 candidates in each language, and PDF.js verifies all 1,796 placements per language. Full source-tree replay processed all 136 artifacts and 18 guide sections; each T2203 language contains 920 candidates, 676 localized rules and 1,509 field-target links. SQLite integrity is `ok` with zero foreign-key violations. The catalog remains at 68 editions, with T2203 structure-only overall; the later New Brunswick worksheet remains unmapped.


### T2203 NB(S2)MJ spouse-transfer schedule (PDF page 41, 2026-10-15)

Mapped the New Brunswick spouse-transfer worksheet in English and French: 15 decimal cells for lines 1–12, including the line-6 source/result, line-10 and line-11 carry-forward cells, and line-12 output. Seventeen localized `written_only` rules retain spouse-source instructions, the $1,000 pension cap, the $51,306 threshold, the 9.4% divisor, zero-floor calculations, and the transfer to line 58640 in the NB column of Part 3. The central Part 3 table now includes its three jurisdiction-specific line-58640 cells, including the NB destination. Focused geometry and transfer tests pass. Full public-CLI fill/readback passes for all 938 candidates per language; PDF.js independently verifies 1,832 placements per language. Full source-tree replay processes all 136 artifacts; each T2203 language now contains 938 candidates, 693 localized rules, and 1,541 field-target links. SQLite integrity is `ok` with zero foreign-key violations. Whole-form T2203 remains structure-only.


### T2203 NB(S11)MJ tuition schedule and central Part 3 destinations (PDF page 42, 2026-10-15)

Added bilingual geometry mappings for all 15 NB(S11)MJ amount cells and 19 localized `written_only` rules. Line 4 preserves the conditional $51,306 taxable-income branch and 9.4% divisor. The rules keep line 5’s NB Part 3 S11 subtotal input, line 10 transfer to NB line 58560, line 14 transfer to NB line 58600 and NB(S2)MJ line 4, the $5,000 limit, and zero-floor/minimum directions. Expanded the central Part 3 grid to 24 mapped fields, added its NB/ON/MB S11 subtotal row (three fields and rules), and mapped NB/MB line 58600 amounts. Focused bilingual tests pass. Full public-CLI fill/readback passes for 961 candidates per language; independent PDF.js placement passes for 1,878 English and 1,877 French placements. Full source-tree replay processed all 136 artifacts. Each T2203 language contains 961 candidates, 715 localized rules, and 1,602 field-target links. SQLite integrity is `ok` with zero foreign-key violations.

### T2203 NB428MJ age and dependant worksheets (PDF page 43, 2026-10-15)

Mapped 21 bilingual decimal fields for the NB428MJ age, spouse, eligible-dependant, and infirm-dependant worksheet calculations. The extractor validates localized labels and line markers against vector box boundaries and cents dividers, excludes printed operators, and records the 12-point French shift in the infirm-dependant rows. Twenty-five localized `written_only` rules retain income sources, age thresholds and rate, base amounts, maximums, zero floors, and transfers to the NB Part 3 lines 58080, 58120, 58160, and 58200. Central Part 3 now includes lines 58080/58120/58160 across NB/ON/MB and line 58200 for NB/MB. Focused tests and the public CLI fill/readback for all 993 fields per language pass. Source-tree replay processes 136 artifacts; per T2203 language the catalog stores 993 candidates, 740 localized rules, and 1,659 static target links, with SQLite integrity `ok` and no FK violations. Independent PDF.js verifies 1,942 English and 1,941 French placements. T2203 remains structure-only overall.

### T2203 NB428MJ caregiver and disability worksheets (PDF page 44, 2026-10-15)

Mapped 26 bilingual decimal fields: 13 caregiver-amount cells across three dependant columns, four disability-for-self cells, and nine disability-transfer cells. The extractors validate localized worksheet labels and step markers against printed cell rules and cents dividers, exclude printed operators, and preserve the distinct English/French row offsets. Twenty-nine localized `written_only` rules preserve income sources, the $25,781 caregiver base, $5,839 dependant limit, $15,849 disability cap, zero-floor calculations, and transfers to NB Part 3 lines 58400, 58440, and 58480. Central Part 3 adds NB and MB line-58400 destination fields. Focused page-43/page-44 tests pass (4 cases). The public CLI fills and reads all 1,021 mapped candidates in each language; independent PDF.js verifies 1,998 English and 1,997 French placements. The catalog contains 1,021 candidates, 769 localized rules, and 1,717 static target links per language; SQLite integrity is `ok` with zero foreign-key violations. T2203 remains structure-only overall; the next unmapped New Brunswick worksheet begins on PDF page 45.


### T2203 NB428MJ medical-expense worksheet (PDF page 45, 2026-10-15)

Mapped the New Brunswick medical-expense worksheet's 13 bilingual decimal fields: three ME/FM calculation cells, three steps in each of three dependant columns, and the combined line-58729 result. The extractor checks localized headings, step markers, lower rules, cents dividers, and French-specific row offsets; operator symbols stay outside writable rectangles. The 15 localized `written_only` rules preserve the $2,798/3% lesser-of directions, zero-floor subtractions, dependant-column sum, and transfers to NB Part 3. The central Part 3 table now also maps ME/FM and line 58729 cells for NB/ON/MB. Focused geometry/rule and catalog-ingest tests pass in both languages (4 cases); the full public-CLI fill/readback passes for all 1,040 mapped fields in English and French, and PDF.js verifies 2,036 English and 2,035 French placements. Full replay processes all 136 artifacts; each T2203 language stores 1,040 candidates, 784 localized rules, and 1,745 static target links. SQLite integrity is `ok` with zero foreign-key violations. The dividend-credit and political-contribution worksheets on page 45 remain unmapped; T2203 remains structure-only overall.


### T2203 NB428MJ dividend-credit worksheet (PDF page 45, 2026-10-15)

Mapped six bilingual decimal fields (A, B, C, and steps 1–3), the NB428MJ Part 4 line-13 destination on PDF page 38, and seven localized `written_only` rules. The rules retain line-12000/12010 sources, the 2.75% and 14% rates, subtraction, addition, and transfer directions without executing calculations. The extractors verify localized headings, markers, cell boundaries, cents dividers, operator exclusion, and the measured 12-point French shift. Bilingual geometry/rule and catalog-ingest tests pass (4 cases), and the full public-CLI fill/readback passes for all 1,047 mapped fields in both languages. Full replay processes 136 artifacts; each T2203 language contains 1,047 candidates, 791 localized rules, and 1,759 target links. SQLite integrity is `ok` with zero foreign-key violations. Independent PDF.js verifies 2,050 English and 2,049 French placements; the page-45 political-credit worksheet remains unmapped and T2203 remains structure-only overall.

### T2203 NB428MJ political-credit worksheet (PDF page 45, 2026-10-15)

Mapped twelve bilingual decimal cells across the $200-or-less, over-$200-through-$550, and over-$550 branches. The extractor verifies localized worksheet/branch labels, numbered steps, lower rules and cents dividers, preserves the distinct English/French row geometry, and excludes printed operators from the write boxes. Seventeen localized `written_only` rules retain the $1,075 overall cap, branch limits, fixed rates and base credits, and transfers to NB428MJ Part 4 line 57. Bilingual geometry/source/rule and ingestion roundtrip tests pass, as does the complete public-CLI fill/readback for all 1,059 fields in both languages. Independent PDF.js verifies 2,074 English and 2,073 French placements. The full replay processes all 136 artifacts; each T2203 language has 1,059 candidates, 808 localized rules and 1,787 static rule-target links. SQLite integrity is `ok` with zero foreign-key violations. The catalog still reports 68 editions with 67 bilingual read/fill-supported editions; T2203 remains `structure_only` overall.

### T2203 ON428MJ tax table (PDF page 46)

Mapped 21 bilingual decimal fields on Ontario's first Part 4 page: the line-1 taxable-income input and steps 2, 4, 6, and 8 across five bracket columns. The extractor checks the Ontario title and exact bilingual bracket conditions, markers, cell boundaries and cents dividers; operator symbols are excluded from the writable rectangles. Twenty-two localized `written_only` rules preserve the taxable-income source, bracket-selection direction, threshold amounts, rates, base taxes and arithmetic links without executing tax calculations. Focused bilingual geometry/source/rule tests and ingestion roundtrips pass. The page-47 block maps lines 30–46 with 17 bilingual decimal fields and 17 written-only rules for Ontario surtax, including the $5,710/$7,307 thresholds and 20%/36% rates plus the dividend-credit and minimum-tax carryforward lines. Operator signs are excluded from lines 36, 37, 40, 43, 44, 45 and 46. Page 48 maps 12 values across lines 59–69: 11 line cells plus the separate qualifying-donation base amount, with line 63 encoded as a percentage and the line-66 25% credit result separately linked. Thirteen localized written-only rules preserve calculation/source directions and the conditional transfer of line 59 to line 69 for nonresidents. Page 49 maps 17 ON428–A MJ LIFT amount fields; fixed 5.05%/5% rates, the $875 cap, and $32,500 threshold are recorded as constants, and three eligibility instructions retain the single/spouse/deceased-spouse directions. Its line-20 transfer links to the line-62 LIFT destination on page 48. Page 50 adds 18 spouse/family LIFT fields and 22 written-only rules, links prior-page lines 5 and 13, preserves the $32,500/$65,000 thresholds and 5% rate as constants, and transfers its line 41 result to the page-48 line 62 destination. Bilingual geometry/rule/ingestion/fill-readback tests pass; the public CLI fills and reads all 1,144 fields in both languages. PDF.js verifies 2,243 English and 2,242 French placements. Full replay processes all 136 artifacts and reports 1,144 candidates, 906 localized rules, and 1,971 static rule-target links per T2203 language. SQLite integrity is `ok` with zero foreign-key violations; the report retains 68 editions, with 67 bilingual read/fill-supported and T2203 structure-only overall. Page 51 is the next ON428–A MJ page to map.


### T2203 ON(S2)MJ spouse-transfer schedule (PDF page 51)

Mapped 11 bilingual decimal inputs for lines 1–11 and 12 localized `written_only` rules. The extractor checks the localized schedule heading, exact printed markers, vector cell boundaries and cents dividers; line 4's equals sign is excluded from the amount box. Rule evidence preserves the $1,762 pension cap, $52,886 threshold, 5.05% divisor, source fields from the spouse's ON428, calculation directions and transfer of line 11 to T2203 Part 3 Ontario line 58640. No calculation is executed. Bilingual geometry/source/rule and ingestion tests pass; fill/readback succeeds for all 11 values in each language, and ingestion confirms all 11 fields have output links. The full public CLI fills and reads all 1,155 T2203 candidates in both languages; PDF.js independently verifies 2,265 English and 2,264 French placements. Full source-tree replay stores 1,155 candidates, 918 localized rules and 1,994 static rule-target links per language, with SQLite integrity `ok` and zero foreign-key violations. The catalog remains 68 editions with 67 bilingual read/fill-supported; T2203 is still structure-only overall.

### T2203 ON428MJ worksheet (PDF page 52)

Added 21 bilingual decimal inputs across the ON428MJ age, spouse, eligible-dependant, and Ontario caregiver worksheets. The bounded extraction reuses the established worksheet rule model while preserving page-52 Ontario geometry and bilingual French vertical offsets. It validates amount cells, repeated dependant columns, printed marker positions, cents dividers, and excluded operator gutters. Twenty-five localized `written_only` rules retain the worksheet sources, zero-floor/addition/subtraction instructions, branch conditions, fixed amounts and rates, and transfers. The Ontario Part 3 line 58185 amount on PDF page 7 is now separately mapped and receives the caregiver worksheet total through a static target link. Focused bilingual extraction/rule tests and ingestion/fill/readback tests pass for every mapped value. The expanded public CLI gate passes across all 1,177 T2203 candidates per language; PDF.js verifies 2,309 English and 2,308 French placements. Full source-tree replay catalogs all 136 artifacts and reports, per T2203 language, 1,177 static candidates, 943 localized rules, and 2,038 static rule-target links. SQLite integrity is `ok` with zero foreign-key violations. The overall catalog remains 68 editions, of which 67 have scoped bilingual read/fill support; T2203 remains structure-only as a whole form. Continue with the ON428MJ line-58440 disability-for-self worksheet on PDF page 53.

Completed the Ontario ON428MJ disability-for-self worksheet on PDF page 53. It adds four bilingual decimal cells (steps 3, 5, 6, and 7) and five localized `written_only` rules that retain the under-18 condition and printed base, maximum, threshold, and cap values; the final amount links to Ontario's Part 3 line 58440. Corrected the French step-3 geometry so it keeps its same-row position while steps 5–7 use their measured 12-point offset. Bilingual geometry, ingestion, persisted target, and fill/readback tests pass. The full standard-print CLI regression passes across all 1,181 fields per language; independent PDF.js confirms 2,317 English and 2,316 French text placements. Full source-tree replay covers all 136 artifacts; T2203 now has 1,181 candidates, 948 localized rules, and 2,047 static rule-target links per language. SQLite integrity is `ok` with zero foreign-key violations. The catalog remains 68 forms / editions, with 67 scoped read/fill-supported and T2203 structure-only. Continue by inspecting PDF page 54.

### T2203 ON428MJ medical, dividend-credit, and additional-minimum-tax worksheets (PDF page 54, 2026-10-16)

Mapped three Ontario worksheets with bilingual rules and PDF cell geometry: medical-expense worksheet (10 decimal cells, 12 rules), dividend-credit worksheet (six decimal cells, seven rules, plus its Part 4 line-23 destination), and additional-minimum-tax worksheet (16 decimal cells and two percentage cells, 21 rules). Rule evidence retains the medical same-period/not-claimed conditions, lesser-of calculation and per-dependant cap; dividend rates of 2.9863% and 10%; and minimum-tax applicability, T691 source, 24.63% rate, $5,710/$7,307 thresholds, 20%/36% rates, and Part 4 line-37/40 inputs and line-45 destinations. The line-2 percentage write box was moved clear of its printed multiplication symbol after fill/readback exposed the overlap. Six focused tests pass across both languages. The full standard-print CLI reads and fills all 1,216 fields per language; PDF.js verifies 2,385 English and 2,384 French text placements. Full replay processed 136 artifacts and reports 1,216 T2203 candidates, 988 localized rules, and 2,127 static rule-target links per language. SQLite integrity is `ok` with zero foreign-key violations. The catalog remains at 68 forms, with 67 scoped read/fill-supported; T2203 is still structure-only overall. PDF page 55 is the Ontario health-premium worksheet for line 68 and is the next slice to map.


### T2203 ON428MJ Ontario health-premium worksheet (PDF page 55, 2026-10-16)

Mapped 20 bilingual amount fields: the line-1 taxable-income input and 19 amount cells across the five progressive calculation bands. The extractor validates the chart's localized title and six income ranges, the measured English/French row offsets, the line-1 cents divider, and every formula rectangle. Thirty-two localized `written_only` rules preserve the five bracket calculations, fixed premium amounts for the six non-calculation ranges, thresholds/rates and branch transfers to ON428MJ Part 4 line 68; no tax calculation is executed. Bilingual geometry/source/rule, ingestion, persisted-target and fill/readback tests pass. The full standard-print CLI fills and reads all 1,236 fields per language, and PDF.js verifies 2,406 English and 2,405 French placements. Full replay processes all 136 artifacts and stores 1,236 candidates, 1,020 localized rules and 2,189 static rule-target links per T2203 language. SQLite integrity is `ok` with zero foreign-key violations. The catalog remains 68 forms, with 67 scoped read/fill-supported and T2203 structure-only. PDF page 56 begins Manitoba's MB428MJ taxable-income tax table.


### T2203 MB428MJ taxable-income tax table (PDF page 56, 2026-10-16)

Mapped 14 bilingual decimal fields: line 1, the four table inputs/results (steps 2, 4, 6, and 8) in each of three taxable-income brackets, and line 9's selected-bracket destination. Seventeen localized `written_only` rules preserve bracket conditions, $47,000/$100,000 thresholds, $0/$47,000/$100,000 subtractors, 10.8%/12.75%/17.4% rates, $0/$5,076/$11,833.50 base amounts, and conditional transfer links from each column's step 8 to line 9; no tax calculation is executed. Bilingual geometry/source/rule and SQLite ingestion/fill-readback tests pass. The whole-slice public CLI reads and fills all 1,250 fields per language; PDF.js confirms 2,434 English and 2,433 French placements. Full replay processed 136 artifacts, storing 1,250 candidates, 1,037 localized rules, and 2,221 static rule-target links per T2203 language. Integrity is `ok` with zero foreign-key violations. The catalog remains 68 forms (37 T1/31 T2) with 67 scoped read/fill-supported; T2203 remains structure-only overall. Manitoba Part 4 lines 10–28 on page 56 have since been mapped; later Manitoba worksheets and pages remain open.

### T2203 MB428MJ Part 4 adjustment lines 10–28 (PDF page 56, 2026-10-16)

Mapped 21 bilingual amount and percentage cells for lines 10–23 and 25–28, including separate source/result cells for the line-14 carryover calculation, line-17 minimum-tax calculation, and line-21 10.8% calculation. The printed 100% on line 24 remains a fixed constant. Nineteen localized `written_only` rules preserve the T1206 and T691 references, the line-40427/50% and six-line/10.8% calculations, subtotal and zero-floor directions, Manitoba allocation percentage, resident-only adjustment, and line-28 result. The extractor checks localized source text, printed row anchors, lower cell rules, and cents dividers; it accounts for the French page's six-point shift above the resident adjustment section, 24-point shift below it, and distinct left-shifted calculation cells. Focused bilingual SQLite ingest/fill/readback passes for all 21 fields in each language. The full public CLI fills and reads all 1,271 T2203 fields per language. Independent PDF.js checks pass for 2,473 English and 2,472 French placements. Full source-tree replay processed all 136 artifacts and stores 1,271 candidates, 1,056 localized rules, and 2,263 static rule-target links per language; SQLite integrity is `ok` with no foreign-key violations. The refreshed report still lists 68 forms (37 T1/31 T2), 67 with scoped read/fill support; T2203 remains structure-only overall. Later Manitoba worksheets and subsequent pages remain open.

### T2203 Manitoba Family Tax Benefit numeric slice (PDF page 59, 2026-10-16)

Fourteen bilingual numeric cells map the MB428-A MJ amount lines 2–12 and integer claim-count boxes 60720, 60740, and 60760. Twelve localized `written_only` rules retain the MB-column sources for 58120/58160, age/disability claim conditions, fixed $2,065/$2,752 amounts, count multipliers, line-1 constant, 9% net-income reduction, zero floor, and line-61470 destination. The five-row child identity table is now extracted as 30 bilingual text fields for name, relationship, separate birth-date components, and optional SIN. Its geometry is derived from localized column headings and validated five-row vector grids; textual storage preserves leading zeroes. A localized `written_only` instruction records the 2007-or-later condition and separate-sheet direction. Focused bilingual ingestion/fill/readback passes for all 44 page-59 fields in each language. The full public-CLI gate passes all 1,367 fields per language. A focused independent PDF.js text-layer test confirms all 30 new values in their catalogued cells. Full replay processes all 138 artifacts and stores 1,367 candidates, 1,128 localized rules, and 2,435 static rule-target links per T2203 language; SQLite integrity is `ok` with zero foreign-key errors. The 1,367-field slice still does not make T2203 ready as a whole form.

### T2203 Manitoba spouse-transfer Schedule MB(S2)MJ (PDF page 60, 2026-10-16)

Fifteen bilingual decimal amount cells map lines 1–12, with separate occurrences for the line-6 source/direct-entry branches and carried line-10 and line-11 values. Seventeen localized `written_only` instructions preserve the Manitoba-residency condition, $1,000 cap, spouse MB428 source lines, $47,000 threshold, 10.8% divisor, zero-floor steps, and Part 3 Manitoba line-58640 destination. The extractor checks localized content, exact printed markers, vector cell edges, cents dividers, operator gutters, and the French-specific marker offsets and line-11 box height. Focused English/French ingestion and PDF fill/readback pass for the 15 fields per language. T2203 remains structure-only overall.

### T2203 Manitoba tuition Schedule MB(S11)MJ (PDF page 61)

Mapped 21 bilingual fields for lines 1–18, including month counts from federal Schedule 11 lines 32010/32020, $120/$400 calculation destinations, the MB428MJ line-8 branch input, and designated-person transfer values. Twenty-five localized `written_only` rules preserve the box-32005 branch, maximum 12 months, $47,000 threshold, 10.8% divisor, lesser-of and zero-floor directions, $5,000 cap, and line-13/line-18 links to Manitoba Part 3 lines 58560/58600 and MB(S2)MJ line 4. The vector extractor validates localized labels, printed markers, cells/dividers, French-specific offsets, and the operator exclusion on lines 15–16. Focused bilingual ingestion and PDF fill/readback pass for all 21 mapped values per language. The whole-slice public CLI fills and reads all 1,367 fields per language with common LLM API keys removed. Full replay processed all 138 artifacts and stores 1,367 candidates, 1,128 localized rules, and 2,435 static rule-target links per T2203 language; integrity is `ok` with zero foreign-key violations. T2203 remains structure-only overall.

### W5 generic deterministic static discovery — first pass

`cra-forms discover-static-layout --pdf ... --output ... --database ...` runs without an LLM or a form-specific semantic mapping and emits candidate rectangles, label rectangles, nearby text, printed-number candidates, and tentative types for blank closed and three-sided open vector cells. It records placed image rectangles and flags image-only pages that need OCR, but does not OCR them. Near-duplicate geometries within 0.45 points are collapsed, preferring explicit rectangle objects. Every raw result remains `review_required` and `writable: false`. Raw reports and candidates persist in separate `static_layout_runs` / `static_layout_candidates` tables, keyed by source hash and extractor version. `review-static-layout --mapping ... --database ...` accepts a JSON-schema-validated, reviewer-attributed map from candidate IDs to canonical field IDs, types, descriptions, and printed identifiers. It checks the catalogued artifact hash, source fingerprint, printed-ID evidence, and label geometry, then records versioned overrides and promotes only those reviewed candidates to static field mappings. Ingestion replays the active mappings after rebuilding raw static geometry and fails on changed evidence or field-ID conflicts. A synthetic one-document E2E covers both closed and three-sided open cells through ingest, generic discovery, CLI review, fill/readback, and mapping persistence through reingestion. Twelve focused discovery tests, two crosswalk tests, the XFA mapping-override test, and eight ingest-tree regression tests pass. This is a real small read/fill path for reviewed vector cells, not general automatic form understanding. Raster-only OCR and other unclosed geometries remain unsupported; broader field mapping and separate discovery, normalization, and fill-ready counts remain open.

### W5 generic static pipeline on bilingual 2025 T1 5000-R (2026-10-16)

The official CRA page exposes separate 2025 standard-print PDFs in English and French. They are pinned as edition `5000-R-2025-standard-print` with exact SHA-256 hashes, official URLs, and title/purpose provenance from the bilingual landing-page snapshots. Generic discovery finds 275 English and 272 French closed-cell candidates without using the existing 5000-R XFA mappings. Extractor v3 locates individual printed-number rectangles and emits deterministic geometric identifier-to-cell pair suggestions, preserving ambiguous ties. Extractor v4 also finds three-sided open cells; v6 deduplicates near-identical geometry within 0.45 pt, preferring explicit rectangles; v7 adds percentage text cues. The persisted v7 reports contain 277 English candidates (274 closed, 3 open) and 273 French candidates (271 closed, 2 open), with 136 English and 114 French pairing suggestions; two pages per language also report image content that remains unprocessed. A same-form/year/language crosswalk joins identifiers to accessible-edition semantic fields and localized descriptions, preserves the static candidate text/type evidence, and flags type disagreements. Crosswalk status counts are 115/97 unique exact-identifier matches, 8/7 ambiguous matches, 10/7 local type conflicts, and 3/3 unmatched suggestions for English/French. The default draft includes type-cued unique matches (78 EN / 43 FR); `--include-unknown-types` additionally includes unique matches whose type is sourced from the accessible edition and marks them for reviewer confirmation. The bilingual public-CLI E2E exercises all 115 English and 97 French unique matches, fills and reads each value, reingests the source PDFs, and reads the completed outputs again. The checked-in all-unique review requests are `specs/evidence/static-mapping-request-5000-r-2025-en-v7-all-unique.json` and `-fr-v7-all-unique.json`; the strict requests and machine-readable crosswalks are also retained. The working SQLite catalog has 115/97 active mappings. The end-to-end test removes `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and `GOOGLE_API_KEY` before invoking the CLI; a separate working-catalog run confirmed all 115/97 fields roundtrip before and after reingestion, with SQLite integrity `ok` and zero foreign-key violations. This demonstrates LLM-free execution for a pinned, reviewed, known-form crosswalk. It does not provide semantic interpretation for arbitrary PDFs: raw discovery remains review-required, ambiguous/type-conflicting identifiers are excluded, images are unprocessed, and the standard-print edition remains `structure_only` at whole-edition readiness. The accessible fillable 5000-R edition remains separately supported. Full-return mapping, remaining box-by-box descriptions, and rule extraction remain open.

### T2203 MB428MJ basic personal and age amount worksheets (PDF page 62)

Mapped nine bilingual decimal cells: five writable calculation amounts for line 58040 (steps 2, 4, 6, 8 and 9) and four for line 58080 (steps 2, 4, 6 and 7). Printed fixed amounts, thresholds and the 15% rate remain sourced constants rather than fillable values. Fourteen localized `written_only` instructions record the worksheet calculations, fixed thresholds/rates, low- and high-income branches, age eligibility and the age-result transfer to the Manitoba Part 3 line-58080 field. A separate Part 3 extractor maps the Manitoba line-58040 destination, allowing both worksheet results to link to their actual Part 3 cells. Bilingual geometry and fill/readback tests cover the nine worksheet values and the destination cell per language.

### T2203 MB428MJ spouse/dependant worksheets (PDF page 63)

Mapped 17 bilingual decimal cells for spouse, eligible-dependant and three infirm-dependant columns, including the shared total and Part 3 destinations. Twenty localized `written_only` instructions preserve printed fixed amounts and caps, source relationships, zero-floor directions, and the transfers to Manitoba lines 58120, 58160, and 58200. Focused bilingual ingestion/fill/readback passes. The cumulative page-63/64 T2203 slice passes the no-LLM public CLI gate for all 1,407 fields in both languages. Full replay of 138 artifacts and 18 guides stores, per language, 1,407 T2203 candidates, 1,176 localized rules, and 2,522 static rule-target links; SQLite integrity is `ok` with zero foreign-key violations. This mapped slice does not confer whole-form support; T2203 remains structure-only overall.

### T2203 MB428MJ caregiver amount (PDF page 64)

The Manitoba line-58400 worksheet adds 13 bilingual decimal cells across three dependant columns and the total. Fourteen source-linked `written_only` rules preserve the $15,917 base amount, $3,605 cap, calculation steps, and transfer to Manitoba Part 3 line 58400. Focused bilingual ingest/fill/readback passes, and the no-LLM whole-slice CLI gate passes all 1,407 fields per language. Full-tree replay of 138 artifacts and 18 guides verifies 1,407 candidates, 1,176 localized rules, and 2,522 static rule-target links per language, with SQLite integrity `ok` and zero foreign-key violations.

### T2203 Manitoba medical and dividend-credit worksheets (PDF page 65)

Added 13 bilingual medical-expense cells and 15 localized `written_only` rules for the ME and 58729 worksheets, followed by six dividend-credit cells and seven instructions for the 0.7835%/8% calculations and line-13 transfer. Both slices pass focused bilingual SQLite ingest/fill/readback. The no-LLM public CLI gate passes all 1,426 mapped fields per language. Full replay of 138 artifacts and 18 guides stores, per language, 1,426 candidates, 1,198 localized rules, and 2,564 static rule-target links; SQLite integrity is `ok` with zero foreign-key violations. T2203 remains structure-only overall.

### T2203 SK428MJ progressive tax table (PDF page 66)

Added 14 bilingual decimal cells: line 1 taxable income, lines 2/4/6/8 in each of three progressive-tax brackets, and line 9 tax. Seventeen localized `written_only` rules preserve the bracket conditions, $53,463/$152,750 thresholds, 10.5%/12.5%/14.5% rates, printed base amounts, and line-9 result links; tax arithmetic and bracket selection remain unexecuted. The extractor verifies localized source text, branch labels, unique printed anchors, cell boundaries and cents dividers. Bilingual SQLite ingestion and exact PDF fill/readback pass for all 14 fields per language. The cumulative candidate count is 1,440 per language. T2203 remains structure-only overall.

### T2203 SK428MJ tax-payable and dependent-child table (PDF page 67, 2026-10-16)

Completed a deterministic bilingual extractor for 14 decimal cells (lines 33–46), 12 child-table text cells (two rows × six columns), and 16 localized `written_only` rules. The rules preserve the printed source slips/forms, resident-only conditions, credit caps, zero floors, line 46 → Part 5 line 7 transfer, and line-58210 table instruction. Table values remain text, including optional SINs, so leading zeroes survive. The page extractor checks localized labels/anchors and actual horizontal/vertical vector boundaries; the 26 fields pass bilingual SQLite ingest, static PDF fill, and exact readback tests. The full T2203 public-CLI no-LLM gate also passes in English and French for all 1,466 mapped candidates per language. Replaying all 138 pinned artifacts refreshed the catalog with 1,466 static candidates and 1,231 written-only rules per T2203 language; SQLite integrity is `ok`, with zero FK violations. `specs/cra-form-completeness.md` and its 1,267-row CSV were regenerated from this catalog. Tax logic remains written-only and T2203 remains structure-only overall. Next, inspect the next unmapped T2203 page and continue the same source-validated mapping/read-fill cycle; separately keep expanding T1/T2 package completeness and verify the all-indexed-form discovery scope.

### T2203 SK(S2)MJ spouse-transfer schedule (PDF page 68, 2026-10-16)

Mapped 14 bilingual decimal cells for Saskatchewan spouse-transfer lines 1–13, including separate line-7 SK428 line-8 source and result cells for the high-income branch. Nineteen localized `written_only` rules preserve all spouse amount sources, line-6 and line-11 sums, the line-26000 direct-entry threshold branch, the SK428 divisor branch, two zero-floor subtractions, and the line-13 transfer to Saskatchewan Part 3 line 58640. Additional sourced instructions preserve year-end residency, equivalent federal Schedule 2 eligibility, nonresident handling, and filing/nonfiling spouse input sources. Vector-cell rules, decimal dividers, bilingual markers/labels, the $1,000 pension cap, and French offsets are checked. Bilingual SQLite ingest, static PDF fill/readback, and target-link tests pass. This corrected mapping was included in the 1,486-field-per-language no-LLM public CLI gate and the 138-artifact/18-guide source-tree replay. The catalog has 1,486 T2203 candidates, 1,261 localized written-only rules, and 2,741 static rule-target links per language; SQLite integrity is `ok` with zero foreign-key violations. The refreshed bilingual all-indexed-form inventory still has 1,267 IDs. T2203 remains structure-only overall and tax logic is not executable.


### T2203 SK(S11)MJ Saskatchewan tuition schedule (PDF page 69, 2026-10-16)

Added six bilingual decimal amount cells for lines 1–5, retaining separate line-2 occurrences for the SK428MJ line-8 branch amount and calculated taxable-income result. Eleven localized `written_only` instructions preserve resident/nonresident schedule selection, the copy-to-paper-return direction, 2016 federal tuition carryforward minus prior claims, the $53,463/10.5% branch, the central Part 3 (S11)MJ subtotal, zero-floor subtraction, lesser-of selection, and the line-58560 Part 3 transfer. The extractor checks localized text, unique line markers, vector rules, cents dividers, operator-free cells, and measured French y positions. Focused bilingual ingestion and exact fill/readback tests pass, with persisted rule targets linking line 3 to the central subtotal and line 5 to Part 3 line 58560. The no-LLM whole-slice CLI gate passes for all 1,486 fields per language, and the independent PDF.js text-layer test validates the bilingual mapped placements. Full replay processes 138 pinned artifacts and 18 guide sections with clean SQLite integrity and zero foreign-key violations. T2203 remains structure-only as a whole edition; rules remain written-only.


### T2203 SK428MJ caregiver and disability worksheets (PDF page 72, 2026-10-16)

Added 26 bilingual static amount fields across caregiver line 58400, disability-for-self line 58440, and dependant-transfer line 58480. The extractor validates localized section/step text, vector cell edges and decimal dividers, preserving taller French/English wrapped cells and excluding printed operators and constants. Thirty-three bilingual `written_only` rules retain source directions, conditions, calculation steps, and Part 3 destinations. Focused SQLite ingest, persisted rule targets, exact fill/readback, and independent PDF.js text-layer checks pass (52 placements per language). The no-LLM public-CLI gate fills and reads all 1,642 English / 1,657 French mapped fields. Full-tree replay processed 138 artifacts and 18 guide sections; each language has 1,642 T2203 candidates and 1,328 localized written-only rules. SQLite integrity is `ok`, with zero foreign-key violations, and the 1,267-form bilingual completeness inventory has been regenerated. T2203 remains structure-only as a whole form; written tax rules are not executable.

## T2203 page-73 incremental implementation (2026-10-16)

The next deterministic slice maps Saskatchewan's medical worksheet, dividend-credit worksheet, and political-contribution worksheet on PDF page 73, plus the receiving Part 4 line-15 amount cell on PDF page 66. The extractor emits 21 localized page-73 amount fields and one line-15 destination per language. Its 28 localized rules are retained as `written_only`; they describe the medical threshold/zero floor, dividend rates and sum, political-credit branches/cap, and Part 3/4 transfers without calculating tax.

Focused English/French ingestion, SQLite rule-target persistence, and exact fill/readback pass for all 22 added cells per language. The page-73 test checks printed-source evidence, localized headings, vector bounds, operator exclusion, and the separate French FM printed label mapped to the canonical Part 3 ME destination. Independent PDF.js rendered-value checks pass (44 placements per language). The no-LLM public-CLI gate fills and reads all 1,664 English / 1,679 French candidates. Full-tree replay processed 138 artifacts and 18 guide sections; each T2203 language now has 1,664/1,679 mapped candidates and 1,356 written-only rules, with SQLite integrity `ok` and zero FK violations. The regenerated all-form completeness table contains 1,267 rows grouped by target objective.


## T2203 Alberta Part 4 tax table (PDF page 74, 2026-10-17)

This deterministic slice maps the Alberta six-bracket tax table through line 16: 26 localized decimal fields (line 1, four writable cells in each bracket, and line 16) and 27 localized `written_only` rules. Conditions, fixed thresholds, rates, base amounts, zero-floor instructions, and both line-8/line-15 transfer paths are recorded without calculation logic. English/French tests pass for vector geometry, source evidence, SQLite rule-target persistence, full field fill/readback, and independent PDF.js appearance checks (52 placements per language). The no-LLM public-CLI gate passes for all 1,690 English / 1,705 French candidates. Full replay processed 138 artifacts and 18 guide sections, storing 1,690/1,705 T2203 static candidates and 1,383 localized written-only rules per language; SQLite integrity is `ok` with zero FK violations. The all-form objective-grouped inventory contains 1,267 discovered IDs.


## T2203 Alberta adjustments (PDF page 75, 2026-10-17)

Mapped the Alberta adjustment inputs and outputs on page 75 in English and French: 16 cells for lines 28–43, including line 34's distinct calculated and multiplier occurrences, plus prior-page carry-forward fields for lines 20, 26, and 27. Geometry validation checks localized labels, exact printed marker positions, value-region bounds, decimal dividers, and French row shifts; it keeps the printed percent signs, operators, and box labels outside writable cells. Seventeen bilingual `written_only` rules preserve sources, the 8% line-29 computation, fixed 100% rate, zero-floor subtractions, the T2036 entry, Alberta credit sources/cap, and transfer to Part 5 line 8 without executing tax calculations. Focused bilingual ingest/fill/readback and PDF.js checks pass. The full offline public-CLI mapped-slice regression passes for 1,709 English / 1,724 French fields. The catalog remains structure-only for the full T2203 PDF.


### T2203 Alberta spouse-transfer schedule (PDF page 76, 2026-10-17)

Mapped 12 bilingual decimal fields for Alberta spouse-transfer lines 1–11, with separate line-5 source and taxable-income-result occurrences. Nineteen localized `written_only` rules preserve source/eligibility instructions, the $1,719 pension cap, $60,000 branch threshold, 8% calculation path, zero-floor subtractions, and the Alberta Part 3 line-58640 transfer; all remain non-executable. Geometry checks bilingual text anchors, printed markers, vector bounds and cents dividers, excluding printed operators. Focused bilingual ingestion, rule-target persistence, fill/readback, and PDF.js checks pass. The full offline public-CLI gate fills and reads all 1,721 English / 1,736 French candidates. Full replay processes 138 pinned artifacts and 18 guide sections; the catalog stores 1,721 / 1,736 T2203 candidates and 1,419 localized written-only rules in each language, with integrity `ok` and zero FK violations. The objective-grouped inventory was regenerated from the refreshed catalog. Whole-form T2203 remains structure-only.


### T2203 Alberta tuition and education amounts (PDF page 77, 2026-10-17)

Added six bilingual Schedule AB(S11)MJ decimal fields: line 1 unused-amount carryforward; two occurrence-aware line-2 values for the high-income source and resulting taxable-income amount; lines 3 and 4; and line 5. Eleven localized `written_only` rules retain Alberta residency/schedule selection, the prior-year residency restriction, the $60,000/8% branch, the Part 3 (S11)MJ subtotal, zero-floor and lesser-of directions, and the transfer to Alberta Part 3 line 58560. No tax logic executes. The extractor validates localized instruction text, printed markers, vector boundaries, decimal dividers, and French-specific row offsets. Focused bilingual ingest/fill/readback and persisted target checks pass, as do PDF.js appearance checks. The full no-LLM public-CLI gate fills and reads 1,727 English / 1,742 French T2203 fields. The 138-artifact/18-guide replay reports 1,727 / 1,742 candidates, 1,430 written-only rules per language, integrity `ok`, and zero FK violations. T2203 remains structure-only as a whole PDF.


### T2203 Alberta age and dependant worksheet (PDF page 78, 2026-10-17)

Added 21 bilingual decimal fields to Worksheet AB428MJ: age lines 2/4/6/7; spouse lines 2/3; eligible-dependant lines 2/3; infirm-dependant lines 2–5 for three occurrences; and the combined line-6 amount. Twenty-five localized `written_only` rules preserve the printed sources, age/residency conditions, fixed amounts/rates and caps, zero-floor directions, and four Part 3 transfers. Tax calculations remain non-executable. Repeated dependant fields use localized column-header anchors; vector bounds, printed-marker positions, operator exclusions, decimal dividers, and French row shifts are tested. Bilingual SQLite ingest and target persistence, exact fill/readback, and independent PDF.js checks pass. The full offline public-CLI gate fills and reads 1,748 English / 1,763 French candidates. Full replay processes 138 artifacts and 18 guide sections, storing 1,748 / 1,763 T2203 candidates and 1,455 localized written-only rules per language with integrity `ok` and zero FK violations. The objective-grouped form inventory is regenerated. T2203 remains structure-only overall.

### T2203 Alberta caregiver, disability, and medical worksheets (PDF page 79, 2026-10-17)

Added 29 bilingual decimal cells for the caregiver amount, disability amount for self and transferred from a dependant, and medical expenses. Thirty-six localized `written_only` rules retain source instructions, fixed thresholds/caps, age branches, zero-floor/subtraction/sum/lesser-of directions, medical expenses, and transfers to Alberta Part 3. Geometry uses the PDF's vector divider segments, localized step/header anchors, and separately measured French row positions. Focused SQLite ingestion, rule-target persistence, exact field fill/readback, and independent PDF.js appearance checks pass. The no-LLM public-CLI gate fills and reads all 1,777 English / 1,792 French mapped candidates. Full replay covers 138 artifacts and 18 guide sections with 1,777 / 1,792 T2203 candidates, 1,491 written-only rules per language, SQLite integrity `ok`, and zero FK violations. Calculations remain non-executable and the full T2203 remains `structure_only`.


### T2203 Alberta other-dependant medical expenses (PDF page 80)

Added ten bilingual amount fields for the three repeated line-58729 dependant calculations and their total, plus 11 localized `written_only` source, threshold, zero-floor, aggregation and Part 3 transfer instructions. The extractor validates repeated localized headers, cell divider vectors and line anchors. Focused English/French SQLite ingestion, exact fill/readback and persisted transfer-target tests pass. PDF.js rendering passes for the new fields, and the offline public-CLI gate fills and reads all 1,787 English / 1,802 French mapped candidates. Full replay stores 1,787 / 1,802 T2203 candidates and 1,502 written-only rules per language across 138 artifacts and 18 guides; SQLite integrity is `ok` with zero foreign-key violations. T2203 remains `structure_only` as a whole PDF; tax calculations remain non-executable.


### T2203 Alberta supplemental tax credit worksheet (PDF page 81)

Added 32 bilingual static fields for line 61545, including the duplicate line-27 percentage occurrence, plus 33 localized `written_only` source, eligibility, arithmetic and Part 4 transfer instructions. Constants 100%, 8%, $4,800 and 25% remain outside writable fields. The extractor validates source anchors and cell geometry, including French-specific percentage positions and operator exclusion. Focused bilingual SQLite ingestion, transfer-target persistence, exact fill/readback and PDF.js appearance tests pass. The full no-LLM CLI fills and reads all 1,819 EN / 1,834 FR candidates. Replay of 138 artifacts and 18 guide sections stores 1,819 / 1,834 fields and 1,535 written-only rules per language; SQLite integrity is `ok` with zero foreign-key violations. T2203 remains `structure_only` as a whole PDF; tax rules are non-executable.


### T2203 British Columbia tax table and summary (PDF page 82)

Added 43 bilingual BC428MJ inputs and results for taxable income, seven progressive tax brackets, and lines 16–27, including separate source/result occurrences for the line-40427 carryover calculation and line-24 minimum-tax amount. The extractor validates page identity, printed line anchors, vector cents dividers, and distinct French table/summary offsets; fixed thresholds, rates, base amounts, operators, and percent glyphs stay outside writable regions. Forty-three bilingual `written_only` rules retain all page instructions without claiming executable tax calculations. The focused bilingual SQLite ingest/fill/readback test passes for all 43 cells, and PDF.js verifies every rendered value. The full no-LLM public CLI gate passes for 1,862 English / 1,877 French mapped fields. Replaying all 138 artifacts and 18 guide sections stores 1,862 / 1,877 T2203 candidates and 1,578 localized written-only rules per language; SQLite integrity is `ok` with zero foreign-key violations. The completeness inventory contains 1,267 unique bilingual forms-index IDs and 68 catalogued forms. T2203 remains structure-only overall.

### T2203 British Columbia adjustment continuation (PDF page 83)

Added 11 bilingual amount and percentage cells for lines 28–38: prior-page carryforward; line 29 source total and 5.06% result, with links to its four BC Part 3 source amounts; dividend credit and subtotal; allocation percentages and result; zero-floor adjusted tax; and the Form T2036 foreign-tax-credit input/result. The extractor validates the localized section heading, the printed line markers, cell geometry and cents dividers; it excludes the fixed 100% constant and printed arithmetic symbols, and accounts for French wrapping that shifts lines 36–38 down 12 points. Eleven bilingual `written_only` rules preserve the source and arithmetic instructions, including links to page-82 lines 27/20/26 and BC-column Part 3 lines 58315/58316/58330/58360. The focused SQLite ingest/fill/readback test passes for all 11 fields in both languages; independent PDF.js appearance checks pass. The cumulative no-LLM public CLI gate now fills and reads back all 1,884 English / 1,899 French T2203 candidates. The full no-LLM public CLI gate passes for all 1,884 English / 1,899 French mapped candidates, and the 138-artifact/18-guide replay stores 1,600 written-only rules per language with SQLite integrity `ok` and zero foreign-key violations. Whole-form T2203 remains structure-only and tax logic remains non-executable.


### T2203 British Columbia tax-reduction continuation (PDF page 83)

Added 11 bilingual amount and percentage cells for lines 39–50: the $562 reduction claim; net-income input and zero-floored amount above the printed $25,020 threshold; the 3.56% reduction; calculated difference and BC allocation percentage; both repeated line-47 outputs; carry-forward from line 38; and the logged source amount and subtraction on lines 49–50. Candidate geometry excludes printed arithmetic operators, retains both line-47 boxes as linked occurrences, and accounts for French wrapping (12 points on lines 39–48 and 24 points on lines 49–50). Eleven localized `written_only` rules preserve the printed threshold, percentage, source, and copy/subtraction instructions without executing tax logic. SQLite ingestion, fill/readback, and independent PDF.js appearance checks pass in both languages. With the preceding page-83 lines 28–38 slice, page 83 now contributes 22 cells and 22 bilingual rules. The complete T2203 no-LLM CLI gate fills and reads back 1,884 English / 1,899 French candidates; the full pinned-source replay processes 138 PDF artifacts and 18 guide sections, stores 1,600 written-only rules per language, and passes SQLite integrity with zero foreign-key violations.

### T2203 British Columbia spouse-transfer schedule (PDF page 84)

Added 13 bilingual decimal cells for BC(S2)MJ lines 1–12, with separate line-6 direct/result and high-income numerator boxes. Seventeen calculation and line-source rules plus six eligibility, filing, and source-selection rules preserve age/pension/disability/tuition inputs, the $1,000 pension cap, sum and zero-floor directions, the $49,279 / 5.06% taxable-income branch, residency and federal Schedule 2 eligibility, spouse filing status, and the transfer to BC Part 3 line 58640. The line-12 transfer links to its exact BC column destination. The extractor verifies the bilingual title, threshold, rate, printed line markers, and cents dividers while excluding printed arithmetic operators. French line-6 numerator geometry is adjusted to its localized divider. Focused SQLite ingestion, target persistence, exact fill/readback, and independent PDF.js appearance checks pass in both languages. The full no-LLM CLI gate fills and reads all 1,897 English / 1,912 French mapped candidates. The source replay processes 138 artifacts and 18 guide sections, stores 1,623 written-only rules per language, and passes SQLite integrity with zero foreign-key violations. The whole-form T2203 remains structure-only and the rules remain written-only.

### T2203 British Columbia tuition and education schedule (PDF page 85)

Mapped 15 bilingual decimal fields for BC(S11)MJ lines 1–14, including separate line-4 taxable-income source-numerator and result boxes. Twenty-four localized `written_only` instructions preserve unused federal carryforward and Schedule 11 sources; the $49,279/5.06% high-income branch; line-3/6/8/10/13 arithmetic and lesser-of/zero-floor directions; resident-student, nonresident-student, and designated-individual schedule choices; the $5,000 transfer cap; and the student/designated-individual destinations at BC Part 3 lines 58560 and 58600 or BC(S2)MJ line 4. Transfer rules link to the mapped BC Part 3 and spouse-schedule fields where present. The extractor validates source text, printed line markers, cents dividers, operator exclusion, and the measured French shifts across lines 1–14. Bilingual database ingest, persisted source/transfer targets, fill/readback, and independent PDF.js placement tests pass. The full no-LLM CLI gate fills and reads 1,912 English / 1,927 French mapped T2203 cells. The 138-artifact/18-guide replay stores 1,647 written-only rules per language and passes SQLite integrity with zero foreign-key violations. Written tax instructions remain non-executable.

## T2203 British Columbia age and dependant worksheet (PDF page 86, 2026-10-17)

Added bilingual static extraction for 21 BC428MJ amount cells: age steps 2/4/6/7, spouse and eligible-dependant steps 2/3, four repeated caregiver steps across three dependant columns, and the combined caregiver total. Fixed thresholds, base amounts, the 15% rate, operators, and signs remain outside writable boxes. Twenty-eight English and French `written_only` rules retain the age eligibility branches, zero-floor arithmetic, source lines, caregiver column limit, and Part 3 transfers. The extractor validates localized worksheet/threshold text, numbered markers, vector cell edges and cents dividers, including the 12-point French row offset and exclusion of printed equals/minus symbols. Bilingual tests verify SQLite ingestion, persisted Part 3 rule targets, exact fill/readback for all fields, and independent PDF.js appearance for all 42 dollars/cents placements per language. The whole T2203 remains structure-only; tax instructions remain non-executable. The full public-CLI gate passes in both languages, filling and reading all 1,933 English / 1,948 French mapped fields without an LLM. The 138-artifact/18-guide source-tree replay stores 1,675 written-only rules per T2203 language and passes SQLite integrity with zero foreign-key violations.

### T2203 British Columbia disability and medical worksheets (PDF page 87, 2026-10-17)

Page 87 now maps 26 BC worksheet amount cells per language: four disability-for-self fields, nine dependant-disability transfer fields, and 13 medical-expense fields. Thirty localized `written_only` rules preserve eligibility, sources, constants, arithmetic instructions, and transfers to BC Part 3 lines 58440 and 58480. The extractors validate bilingual titles and instruction text, printed step markers, vector cell boundaries, decimal dividers, and language-specific row geometry. They exclude the printed minus/equal operators from value rectangles. The operator overlap initially caused exact-readback failures; shifting steps 2 and 3 past those printed signs resolved both languages. Focused bilingual runtime tests and public `fill-static`/`read-static` CLI roundtrips pass; PDF.js confirms rendered values. The refreshed 138-artifact/18-guide replay stores 1,965 English / 1,980 French static candidates and 1,712 localized written-only rules per language; SQLite integrity is `ok` with zero foreign-key violations. The no-LLM whole-slice public-CLI test passes for all 1,965 / 1,980 fields. Tax rules remain non-executable and whole-edition T2203 capability remains `structure_only`. Page 88 has a separate dividend-credit mapping; its donations and political-contribution worksheets remain unmapped. Next map those page-88 sections, then continue the source-validated mapping cycle and expand T1/T2 package and edition coverage.

### T2203 British Columbia dividend-credit worksheet (PDF page 88, 2026-10-17)

The page-88 dividend worksheet now maps six bilingual amount cells (A/B/C and steps 1/2/3) and seven localized `written_only` rules. The rules preserve line-12000/12010 sources, the 1.96% and 12% rates, the sum, and the transfer to BC Part 4 line 20 on page 82. The extractor validates the bilingual heading, printed markers, vector bounds, decimal dividers, and French result-marker placement. Combined page-87/page-88 tests pass for SQLite ingest and target persistence, exact runtime and no-LLM CLI fill/readback, and PDF.js rendered appearance. BC's donations and political-contribution worksheets on the same page remain unmapped and are the next T2203 slice. The full 138-artifact/18-guide replay now stores 1,965 English / 1,980 French static candidates and 1,712 written-only rules per language, with SQLite integrity `ok` and zero foreign-key violations. The all-fields no-LLM CLI gate passes for 1,965 / 1,980 values. Whole-edition T2203 remains `structure_only`; no tax calculations are executed.


### T2203 British Columbia donations and political-contribution worksheets (pages 83 and 88, 2026-10-17)

Mapped the full BC page-88 donations worksheet (13 writable amount cells) and political-credit worksheet (12 cells across three branches), plus page-83 lines 51–53 to link line 60400, the line-52 credit, and the line-53 subtraction. The donations rules preserve Schedule 9 line 12, line 26000, the printed $259,829 threshold, $200 lesser-of direction, zero floor, 20.5% / 16.8% / 5.06% rates, aggregation, and transfer to the BC Part 3 line 58969 candidate. The political rules preserve the $1,150 cap, $500 maximum, $100/$550 branch thresholds, 75%/50%/33.33% rates, base credits, and outputs to line 52; source rules link line 60400 to each branch. All rules remain `written_only`.

The bilingual extractors validate localized source text, step markers, vector cell boundaries, decimal dividers, and language-specific page geometry. The exact write boxes exclude printed operators, including the minus sign before line 52 on both page-83 editions. The combined bilingual test verifies persisted candidates and localized rules, source/transfer target relationships, exact direct runtime and public `fill-static`/`read-static` roundtrips without LLM credentials, and PDF.js rendered values for all new amount rectangles. Focused run: 2 passed without PDF.js; PDF.js-enabled run: 2 passed. The full 138-artifact/18-guide replay succeeded with SQLite integrity `ok` and zero foreign-key violations; the regenerated T2203 inventory reports 1,993 English / 2,008 French static candidates and 1,745 localized written-only rules per language. The updated whole-slice public-CLI test passed in both languages (2 passed in 20:32), filling and reading back every mapped candidate without LLM credentials. Whole-edition status remains `structure_only`; executable tax logic is not implemented. The next sequential T2203 slice is the Yukon Part 4 tax table on PDF page 89, followed by its page-90 continuation.

### T2203 Yukon Part 4 tax table (PDF page 89)

The bilingual Yukon tax-table extractor maps 20 writable amount cells across five tax brackets and steps 2, 4, 6, and 8. It validates the localized heading and all bracket ranges, line markers, vector cell bounds, cents dividers, and language-specific row positions. Fifteen localized `written_only` rules preserve the subtraction, percentage multiplication, and addition instructions, with each rule carrying its branch condition and applicable printed threshold, rate, or base-tax constant as evidence. The focused bilingual SQLite ingest/fill/readback regression and PDF.js appearance test pass (2 tests each). The no-LLM whole-slice public CLI gate passes for all 2,013 English / 2,028 French mapped cells. Replaying all 138 artifacts and 18 guide sections succeeds with SQLite integrity `ok` and zero foreign-key violations; T2203 now has 2,013 English / 2,028 French static candidates and 1,760 written-only rules per language. The all-forms inventory was regenerated across 1,267 indexed CRA IDs and 68 catalogued forms. Whole-edition T2203 remains `structure_only`; written tax rules remain non-executable.


### T2203 Yukon Part 4 continuation (PDF page 90)

The deterministic bilingual extractor maps 18 amount cells for lines 31–48, including business-investment credit amounts, unused-credit carryforwards, requests to carry back amounts to 2024/2023/2022, the Yukon First Nations credit, political contributions/credit, and the final tax result copied to Part 5 line 10. Eighteen localized `written_only` rules retain source text, arithmetic, lesser-of and zero-floor directions, caps, carryback years, and the final transfer instruction. Geometry checks validate the localized line text, marker and cell positions, decimal dividers, and language-specific row offsets, excluding printed arithmetic operators. Focused bilingual SQLite ingest/fill/readback and PDF.js appearance tests pass (2 each). The full replay covers 138 PDFs and 18 guide sections; it leaves SQLite integrity `ok` with zero foreign-key violations and records 2,031 English / 2,046 French T2203 candidates plus 1,778 localized written-only rules per language. The no-LLM whole-slice public-CLI gate passes for all 2,031 English / 2,046 French mapped fields (2 passed in 19:38). T2203 remains structure-only at whole-edition level and tax rules remain non-executable.


### T2203 Yukon spouse-transfer Schedule YT(S2)MJ (PDF page 91)

The bilingual static extractor maps 14 amount fields, including the YT428 line-8 numerator and taxable-income result, five transfer inputs and subtotal, lines 8–11, spouse adjusted taxable income, and the line-13 amount transferred to T2203 Part 3 line 58640. Fourteen localized `written_only` rules preserve the per-amount sources, under-18/age eligibility wording, $2,000 cap, $57,375 / 6.4% branch, line arithmetic, zero floors, and transfer destination. Vector geometry checks include measured French alignment, decimal dividers, and the exclusion of printed symbols. Focused SQLite persistence, exact fill/readback, Part 3 target-link checks, and PDF.js appearance validation pass in both languages (4 tests each). The page-91 all-fields no-LLM CLI gate passed for 2,045 English / 2,060 French mapped fields; after page 92 was added the updated full gate passes for 2,062 / 2,077 values.

### T2203 Yukon tuition and education Schedule YT(S11)MJ (PDF page 92)

Mapped 17 bilingual decimal cells for unused federal tuition carryforward, federal Schedule 11 amounts, eligible tuition fees and subtotals, the YT428MJ high-income numerator/result, the Part 3 tuition subtotal, student claims, and designated-student transfer calculations. Twenty localized `written_only` rules retain the official sources, $57,375 / 6.4% branch, lesser-of/zero-floor instructions, $5,000 cap, and student/designated-person choices. The student transfer links line 12 to T2203 Part 3 line 58560; the designated-person transfer links line 16 to Part 3 line 58600 and YT(S2)MJ line 5 when those fields are present. Geometry checks validate localized headings, markers, cell boundaries/dividers, French row shifts, and operator-free write boxes. Focused bilingual SQLite ingest, exact fill/readback, target persistence, official source-text matching, and PDF.js appearance tests pass (2 each). The full 138-artifact/18-guide replay records 2,062 English / 2,077 French static candidates and 1,812 written-only rules per language, SQLite integrity `ok`, and zero FK violations. The all-fields no-LLM CLI gate fills and reads every mapped candidate in both languages (2 passed in 20:29). Whole-edition T2203 remains structure-only; tax rules remain non-executable.


### T2203 Yukon medical-expense worksheet (PDF page 93)

Added three bilingual YT428MJ medical worksheet fields and the Yukon Part 3 line-ME value cell, then linked the written transfer instruction to that target. The French source prints the row as `FM`; canonical field identity remains line `ME`, occurrence 10 in the territorial column ordering. Four localized written-only instructions preserve the medical-expense source line, lesser-of threshold and 3% base, zero-floor subtraction, and destination. Tests verify localized PDF text, markers, vector geometry, bilingual database persistence, target linkage, exact fill/readback, and rendered appearance. The replay of all 138 artifacts and 18 guide sections completes with SQLite integrity `ok` and zero FK violations; current T2203 candidate totals are 2,066 EN / 2,081 FR and current written-only rule totals are 1,816 per language. The all-fields no-LLM public-CLI gate passes exact fill/readback for all 2,066 / 2,081 mapped candidates (2 passed in 25:20).


### T2203 Northwest Territories tax page — political-contribution output slice (PDF page 94)

Added page 94 NT428MJ lines 31–33 in English and French, including the line-31 amount box associated with printed box 62550, the line-32 worksheet credit amount, and the line-33 final amount. The transfer instruction links line 33 to the existing Part 5 line-11 NT output field. Four written-only rules retain the box source, $500 cap/worksheet reference, zero-floor subtraction and transfer text. Line 30 is explicitly recorded as an unmapped source because that tax calculation remains outside this increment. Tests verify source text, value rectangles, bilingual SQLite persistence, exact fill/readback and independent PDF.js appearance. The 138-artifact/18-guide replay stores 2,069 English / 2,084 French T2203 candidates and 1,820 written-only rules per language; SQLite integrity is `ok` with zero FK violations. The whole-slice no-LLM public-CLI test passes exact fill/readback for every mapped candidate in both languages (2 passed in 22:35).

### T2203 Northwest Territories spouse-transfer Schedule NT(S2)MJ (PDF page 95)

Added 13 bilingual decimal cells for lines 1–12, including the separate line-6 amount sourced from NT428 line 8 and the line-6 taxable-income result. The extractor validates localized heading/instructions, printed amount anchors, cell rules, cents dividers, and the French-specific row offsets; it moves result boxes for lines 5, 10, 11, and 12 clear of printed arithmetic operators. Thirteen localized `written_only` rules retain lines 58080/58360/58440/58560/58040 and NT428 line 23 sources, the $1,000 pension cap, $51,964/5.9% branch, sums, zero floors, and the transfer to T2203 Part 3 line 58640. Bilingual SQLite persistence, rule-target linkage, exact fill/readback, and PDF.js appearance checks pass for all 13 fields per language. Full source-tree replay stores 2,082 English / 2,097 French T2203 candidates and 1,833 written-only rules per language; SQLite integrity is `ok` with zero FK violations. The updated whole-slice no-LLM public-CLI gate passes exact fill/readback for all 2,082 / 2,097 mapped values (2 passed in 22:35). NT(S11)MJ begins on page 96 and remains the next sequential unmapped schedule.

### T2203 Northwest Territories tuition and education Schedule NT(S11)MJ (PDF page 96, 2026-10-18)

The bilingual extractor maps 20 value cells for lines 1–17, including integer month-count inputs and decimal calculations on lines 3–4, plus the separate NT428MJ line-8 source and line-7 result. Twenty-two localized `written_only` rules retain source instructions, $120/$400 month calculations, the $51,964 and 5.9% income branch, lesser-of/zero-floor directions, the $5,000 cap, and transfers to Part 3 lines 58560/58600 and Schedule NT(S2)MJ line 4. Geometry validates source text anchors, printed line markers, vector cell boundaries, decimal dividers, and French-specific row offsets. Bilingual SQLite persistence, exact fill/readback, and independent PDF.js appearance verification pass for all 20 cells per language. The 138-artifact/18-guide replay stores 2,102 EN / 2,117 FR T2203 candidates and 1,855 localized written-only rules per language; SQLite integrity is `ok` with zero foreign-key violations. The exhaustive no-LLM public-CLI gate passes exact fill/readback for all 2,102 / 2,117 mapped candidates (2 passed in 21:48 with API keys removed). T2203 remains `structure_only` overall and tax logic is non-executable.

### T2203 Northwest Territories NT428MJ age/dependant worksheet (PDF page 97, 2026-10-18)

The bilingual worksheet extractor maps 21 writable amount cells for age, spouse, eligible-dependant, and three infirm-dependant calculations. It omits the preprinted $8,727/$45,522/$17,842/$14,305 values and the 15% rate, while preserving line 23600 source inputs, arithmetic, zero floors, $5,914 per-dependant cap, and the age thresholds in 27 localized `written_only` instructions. Write rectangles exclude printed minus/equal operators. Outputs link to the Northwest Territories Part 3 columns for lines 58080, 58120, 58160, and 58200. The NT column is indexed `.11` (Yukon is `.10`); the page-95 and page-96 transfer relationships were corrected to `.11` and their bilingual regressions pass. Page-97 SQLite fill/readback and independent PDF.js tests pass for both editions. The full 138-artifact/18-guide source replay now stores 2,126 English / 2,141 French T2203 candidates and 1,885 written-only rules per language; SQLite integrity is `ok` with zero foreign-key violations. The expanded no-LLM public-CLI gate passes exact fill/readback for all 2,126 / 2,141 mapped fields (2 passed in 22:43 with API keys removed). Whole-edition T2203 remains `structure_only`; tax rules remain non-executable.


### T2203 Northwest Territories caregiver and disability worksheets (PDF page 98, 2026-10-18)

Mapped 26 bilingual amount cells across the caregiver amount, disability amount for self, and transferred disability amount worksheets. The geometry checks localized worksheet headings, printed step markers, vector row rules, cents dividers, and language-specific row positions; printed operators and preprinted constants are excluded from write boxes. Thirty localized `written_only` rules retain line-23600/26000 sources, age and under-18 conditions, $5,914 dependant cap, zero-floor arithmetic, and transfers to NT Part 3 lines 58400, 58440, and 58480. Bilingual SQLite fill/readback and independent PDF.js appearance tests pass (52 whole/cents placements per language). Full replay of 138 artifacts and 18 guide sections stores 2,152 English / 2,167 French T2203 candidates and 1,915 rules per language; SQLite integrity is `ok` with zero foreign-key violations. The expanded no-LLM whole-slice CLI gate passes for all 2,152 / 2,167 mapped fields (2 passed in 21:54). Whole-edition T2203 remains structure-only and tax calculations remain non-executable.


### Northwest Territories medical, dividend, and political worksheets (T2203 PDF page 99)

Mapped 23 bilingual writable cells on page 99: three medical-expense cells for the taxpayer/spouse/dependent children, nine other-dependant medical cells plus their total, six dividend-credit worksheet amounts, and four political-credit amounts. Added the page-94 NT428MJ line-13 dividend destination. The geometry extractor verifies localized headings, printed step markers, vector bounds, cents dividers, and omits printed arithmetic operators and fixed amounts/rates from writable rectangles. Twenty-nine localized `written_only` rules per language retain line 33099/23600/12000/12010/62550 source references, $2,834 medical thresholds, the $5,000 per-dependant cap, 6%/11.5% dividend rates, political contribution branches at $100/$900, the 50% rate and $500 maximum. Transfer targets link to the NT Part 3 ME/58729 columns and Part 4 lines 13/32. Bilingual SQLite persistence, target linkage, exact fill/readback, and independent PDF.js appearance checks pass; PDF.js verifies all 46 whole/cents placements per language. The full 138-artifact/18-guide replay reports 2,176 English / 2,191 French T2203 candidates and 1,944 rules per language, with SQLite integrity `ok` and zero foreign-key violations. The updated 2,176 / 2,191-field no-LLM public-CLI gate passes exact fill/readback (2 bilingual cases in 26:15). Whole-edition T2203 remains structure-only and tax calculations remain non-executable.

### Nunavut progressive tax table (T2203 PDF page 100, 2026-10-18)

Mapped the four NU428MJ bracket columns for lines 2, 4, 6, and 8, plus the line-9 tax result (17 writable decimal cells per language). Branch labels and printed tax constants are retained as evidence; fixed thresholds, rates, and base taxes stay outside write regions. Twenty-one localized `written_only` rules preserve the taxable-income source, each bracket's subtraction/multiplication/addition directions, selection of the bracket result, and transfer from line 9 to T2203 Part 5 line 12. Geometry checks the bilingual headings/branch text, unique printed line markers, table rules, decimal dividers, and operator exclusion. Bilingual SQLite ingestion, all-17-field fill/readback, persisted rule linkage, and independent PDF.js checks pass (34 whole/cents placements per language). Full replay of 138 artifacts and 18 guide sections completes with SQLite integrity `ok` and zero FK violations; the T2203 inventory contains 2,193 EN / 2,208 FR candidates and 1,965 written-only rules per language. The exhaustive no-LLM public-CLI regression passes exact fill/readback for all 2,193 / 2,208 mapped fields (2 bilingual cases, 20:33). The entire T2203 remains structure-only and tax logic remains non-executable.

### Nunavut spouse-transfer Schedule NU(S2)MJ (T2203 PDF page 101, 2026-10-18)

Mapped 14 bilingual decimal cells: five transferred-credit inputs, line 6 subtotal, the line-7 low/high-income source/calculation pair, lines 8–10 sources, line 11 subtotal, and lines 12–13 results. Fifteen localized `written_only` rules preserve source lines, the $54,707/4% high-income calculation, $2,000 pension cap, subtraction/sum directions, and transfer of line 13 to NU Part 3 line 58640. Geometry checks the localized schedule title and descriptions, unique row markers, cell rules and cents dividers; French line-7 geometry is separately aligned to its shorter result row. Bilingual database ingest, target-link persistence, exact 14-field fill/readback, and independent PDF.js placement checks pass (28 placements per language). The latest replay of 138 artifacts and 18 guide sections stores 2,207 EN / 2,222 FR T2203 candidates and 1,980 rules per language; SQLite integrity is `ok` with zero FK violations. The exhaustive no-LLM public-CLI regression passes exact fill/readback for all 2,207 EN / 2,222 FR mapped fields (2 bilingual cases, 23:45). Whole-form T2203 remains structure-only and tax rules remain non-executable.

### Nunavut tuition and education Schedule NU(S11)MJ (T2203 PDF page 102)

Mapped the first schedule page's 14 bilingual values: the two carryforward/source amounts; four integer month counts from federal Schedule 11 lines 32010/32020; four part-time/full-time education/textbook calculations; their two subtotals; and lines 9–10 totals. The four month-count inputs have no printed box numbers, so they retain a null printed identifier and use the localized “Number of months” / “Nombre de mois” phrase as their runtime text anchor. Eleven bilingual `written_only` rules retain the sourced line instructions, $120/$20/$400/$65 constants, subtotal/total relationships, and the box-32005 branch (skip lines 3–4; use the month counts on 6–7, up to 12 months). The extractor checks the bilingual title, source references, row markers, horizontal rules, decimal dividers, and language-specific offsets (including the taller French line 10). Focused bilingual SQLite fill/readback passes for all 14 values, and PDF.js confirms every integer and whole/cents placement in the expected region (2 tests per language). A full replay of 138 artifacts and 18 guide sections stores 2,221 English / 2,236 French T2203 static candidates and 1,991 written-only rules per language; SQLite integrity is `ok` with zero foreign-key violations. The exhaustive full-catalog no-LLM CLI regression passes exact fill/readback for all 2,221 EN / 2,236 FR mapped values (2 bilingual cases, 22:11). Whole-form T2203 support remains structure-only; tax calculations remain non-executable.

### Nunavut tuition and education Schedule NU(S11)MJ (T2203 PDF page 103)

Mapped 12 bilingual decimal cells: the unnumbered line-8 source amount used in the high-income calculation and NU(S11)MJ lines 11–21. The line-11 rule preserves the $54,707/4% branch; later rows retain source references, subtraction/zero-floor and lesser-of directions, the $5,000 cap, the student transfer to Part 3 line 58560, and the designated-person transfer capped by line 20 to Part 3 line 58600 or NU(S2)MJ line 5. The line-1 and line-9 inputs link to the preceding page's NU(S11)MJ mapped fields. All 11 rules remain `written_only`.

The bilingual extractor validates the printed source anchor, unique row markers, lower cell borders, cents dividers, the boxed line-21 cell, and measured French row heights. It excludes the high-income formula's printed label and arithmetic signs from write/read regions. Focused English/French SQLite ingest, rule persistence and source-link checks, exact 12-field fill/readback, and independent PDF.js checks pass; PDF.js confirms all 24 whole/cents placements in each language. The mapped cells are deterministic and run without an LLM. The exhaustive public-CLI regression now fills and reads every mapped T2203 candidate in both languages (2,233 English / 2,248 French; common LLM API keys removed), with the test validating exact values and rendered appearance through the runtime. Whole-form T2203 remains `structure_only`; tax validation is not executable.

### Nunavut age and dependant worksheet (T2203 PDF page 104)

Mapped the 21 NU428MJ worksheet amount cells in English and French: age amount steps 2, 4, 6, and 7; spouse and eligible-dependant steps 2 and 3; and three infirm-dependant columns for steps 2–5 plus the step-6 total. Geometry checks localized section titles, unique printed step markers, lower cell rules, cents dividers, and French-specific row offsets. Twenty-five `written_only` rules retain line-23600 income sources, zero-floor arithmetic, the $45,522/$127,542 age thresholds, 15% rate, $12,303 age maximum, $19,274 spouse/dependant bases, $14,305 infirm-dependant base, $5,914 per-dependant cap, and transfers to NU Part 3 lines 58080, 58120, 58160, and 58200. The bilingual SQLite tests confirm rule-target persistence and exact fill/readback for all 21 fields per language. The replay now stores 2,254 English / 2,269 French T2203 candidates and 2,027 written-only rules per language, with SQLite integrity `ok` and zero foreign-key violations. The exhaustive no-LLM public-CLI fill/readback gate passes all 2,254 / 2,269 mapped fields in both languages (2 cases in 22:52). Independent PDF.js checks pass all 42 whole/cents placements on page 104 in each language. Whole-form T2203 remains `structure_only`, and tax logic remains non-executable.

### Nunavut caregiver and disability worksheets (T2203 PDF page 105)

Added 26 bilingual decimal cells on the final T2203 page: 13 line-58400 caregiver values, four line-58440 disability-for-self inputs, and nine line-58480 transferred-disability inputs. Twenty-nine localized `written_only` rules retain the income sources, zero-floor directions, under-18 condition, $26,111 base/maximum, $16,405 threshold, $22,319 cap, $14,305 caregiver base, $5,914 per-dependant maximum, and transfers to Nunavut Part 3 lines 58400, 58440, and 58480. Focused bilingual geometry, SQLite persistence, target linkage, and exact fill/readback pass; PDF.js verifies all 52 whole/cents placements per language. A full replay of 138 PDFs and 18 guide sections stores 2,292 EN / 2,307 FR static candidates and 2,066 localized written-only rules per language, with SQLite integrity `ok` and zero foreign-key violations. The exhaustive no-LLM public-CLI gate passes fill/readback of every mapped value in both languages (2 cases in 21:17). T2203 remains structure-only as a whole PDF, and tax logic remains non-executable.

### Catalog-backed static PDF identity (2026-10-18)

`read-static` no longer requires form, edition, or language hints when one mapped standard-print artifact is identifiable. It scores long normalized source-text anchors sampled across separated pages against each catalogued artifact's pinned page text, preserves exact-hash identification, and rejects zero or multiple matches. Hints can narrow candidates and the result identifies `catalogued_content_fingerprint` or `provided_hints`. The bilingual T2203 CLI regression fills one mapped amount, reads the changed-hash PDF with no hints, and confirms the exact value and inferred language; an unrelated PDF returns unresolved. This is deterministic but limited to artifacts with sufficient catalogued text and existing semantic mappings. See `specs/story-static-pdf-identity.md`.

### T2 Short Return bilingual slice (2026-10-18)

Acquired the official English/French T2SHORT-2019 fillable PDFs and added them to the deterministic normalization path. The initial v1 mapped slice exposed 114 semantic candidates per language across decimal, text, Boolean, date, and enum types. CLI/runtime tests filled/read those values, preserved blank versus zero, and resolved form/language from PDF identity without hints. Lines 040 and 085 are explicit radio enums; option records separate canonical printed values from PDF `/Opt` export values, covering the French line-040 export-order swap and line-085's printed choice 4/native value 3. PDF.js verifies all 16 selections across both languages. This initial slice was later expanded as recorded below. No tax calculation, eligibility decision, signature-writing, or OCR support is claimed. See `specs/t2-short-return.md`, `tests/test_t2short.py`, and the optional renderer regression in `tests/test_pdfjs_render.py`.

The line 001 business number is split into two writable identifier occurrences (first nine digits and last four digits) and a read-only `RC` program-account marker. The eight Schedule 1 summary widgets are mapped as two occurrences each for lines 296, 396, 500, and 510. Exact PDF paths, bilingual labels, numeric masks, and geometry are retained; the test fills and reads all 124 writable fields, preserves leading zeroes and blank-versus-zero, reads `RC`, and rejects writes to it. Each of the four calculation instructions is retained as a localized `written_only` rule and linked to both case occurrences, giving 21 rules per language; tests assert all eight targets. The T2SHORT scope is v3 with 125 semantic fields (124 writable), 145 normalized widgets, 9 unmapped widgets, and 6 unresolved XFA paths. The full-tree replay exposed and fixed a stale T2SCH8 validator constant: source evidence and manifests account for 20 excluded widgets (four Clear Data buttons and sixteen informational notes), but the validator expected 17. After correcting it, the complete 142-artifact replay finishes with 70 forms, 71 editions, 18 guide sections, SQLite integrity `ok`, and zero foreign-key violations. The later localized-rule change was reingested for both T2SHORT PDFs and its regenerated catalog report still passes integrity and foreign-key checks. Refreshed completeness reports show 125 semantic/bbox fields and 21 written-only rules per T2SHORT language. The focused `tests/test_t2short.py` suite passes (four tests) and `tests/test_t2_schedule8.py` passes (six tests); whole-form readiness remains unclaimed.

### RC431 T2 credit re-appropriation request (2026-10-18)

Added official bilingual RC431-2021 fillable PDFs from CRA's landing pages to the T2 supporting-input pipeline. Exact-path normalization exposes 43 semantic inputs per language across identity, four repeated credit rows, established-debt destinations, reason/supporting narratives, subsequent-review controls, and certification metadata. All canonical field IDs align across English/French; date fields and program account numbers retain date/string types, and two radio groups preserve their localized Yes/No labels and native exports. Both artifacts have a hash-pinned capability scope with 45 normalized widgets; the five Clear Data actions and eleven action/page-metadata XFA paths remain excluded. The public CLI regression (with LLM keys removed) reads all blank inputs, fills all 43 fields, and reads back every value in both languages, including explicit zero versus blank and both radio choices. Manifest drift is rejected. Three localized conditional instructions per language are stored as `written_only`; no executable tax logic is inferred. The independent PDF.js matrix passes all 43 writable values and checkbox/radio states in both languages. Replaying the complete tree now covers 142 PDF artifacts and 18 guide sections, with 70 catalogued form IDs and 69 bilingual scoped read/fill IDs; SQLite integrity is `ok` with zero foreign-key violations. The printed signature line has no widget and is not treated as a writable input; tax logic, attachment parsing, and OCR remain out of scope. See `specs/rc431-input.md`, `tests/test_rc431.py`, and `tests/test_pdfjs_render.py::test_rc431_all_mapped_inputs_render_bilingually`.

### T2203 Nunavut medical and dividend-credit worksheets (PDF page 106)

The bilingual static extractor maps nine decimal cells on page 106 and the related line-13 amount cell on the NU428MJ Part 4 form page. Part 3 now includes the omitted line-ME amount cells for NT and NU (canonical jurisdiction columns `.11` and `.12`, with French FM as the printed alias). Ten localized `written_only` rules preserve medical source/threshold/net/transfer directions and the dividend worksheet source amounts, 2.61% and 5.51% rates, subtraction/sum, and transfer to NU Part 4 line 13. Geometry is anchored to the exact localized worksheet headings, printed step markers, horizontal cell rules, cents dividers, and operator-free write regions. Focused bilingual SQLite, rule-target, fill/readback checks pass; the optional PDF.js test verifies all 22 whole/cents placements per language across pages 11, 100, and 106. No calculation is executed. Whole-form T2203 remains `structure_only`.

### T2 Short page-two identity repeats (2026-10-18)

The T2 Short normalizer now maps its page-two business-number, corporation-name, and tax-year-end copies as separate bilingual semantic fields with explicit instructions to repeat lines 001, 002, and 060. The date field uses the verified exact AcroForm path because its PDF path contains a localized wrapper absent from the XFA dataset path. The v4 hash-pinned manifests declare 128 fields, 127 writable controls, 148 normalized widgets, 6 unmapped widgets, and 3 unresolved XFA paths per language. The bilingual mapped-slice and CLI suite passes (4 tests), and PDF.js appearance checks pass for all three new copies in English and French; the canonical ISO tax-year-end input appears as compact `YYYYMMDD`. Refreshed SQLite integrity is `ok` with zero foreign-key violations. Equality among copied fields is still not enforced, and whole-form T2 Short support remains review-required. The refreshed 1,267-row inventory and Alex progress report are under `specs/cra-form-completeness-forms.md` and `specs/evidence/progress-report-to-alex-2026-10-18.md`.

### T2 Short protected signing-officer field (2026-10-18)

The remaining signature widget is a protected `/Tx` field (`/Ff` read-only) with XFA access `protected`, so the normalizer maps it for readback only and attaches localized instructions that prohibit writing a signature or certifying the return. Tests verify blank readback and reject supplied writes. Scope v5 now has 129 fields per language (127 writable, 2 read-only), 149 normalized widgets, 5 explicitly non-tax unmapped widgets, 2 unresolved XFA action/warning paths, and zero unclassified widgets or XFA fields. The 70-form catalog and 1,267-row completeness inventory reflect v5. This field-level update does not make novel CRA forms semantically self-mapping: new official form pages and ambiguous field meanings still require discovery evidence and review before agent-executable reads/fills.

### One-command discovered-page intake (2026-10-18)

Added the `ingest-page` CLI path to join saved or live official-page discovery, explicit PDF-candidate selection, PDF acquisition/hash pinning, manifest generation, and SQLite ingestion. It is deterministic and requires no LLM credentials. The offline T2 Short integration test proves the ambiguity guard, generated manifest, SQLite catalog contract, blank PDF read, fill, and readback; the live network route is now also verified against the official page and PDF, then replayed from pinned local evidence (see the 2026-10-20 entry above). The caller still supplies an edition identity, and multiple PDF candidates require an explicit source URL; unknown semantic fields remain review-required structural evidence. README usage and current tree counts were refreshed. The next automation increment is to make discovery selection produce a batch of pinned manifests for a return package, then run the same ingestion path over it and report per-document capability/exception status. This does not replace human review of semantic mappings.

### Live T2 Short intake and runtime roundtrip (2026-10-18)

Exercised the `ingest-page --url` path against the official English T2 Short landing page and its current CRA-linked PDF, with all outputs isolated under `/tmp`. Live discovery extracted the landing-page title/purpose and exact selected PDF candidate; acquisition saved the HTML and PDF by SHA-256 (`df20f5673400c686d8e9d0620325fb9bd4d40e30c397291e9aee9265b54ff39e`); generated-manifest ingestion succeeded. From this newly built catalog, unhinted `read` returned the full 129-field T2 Short semantic contract, `fill` wrote line 002, and a second unhinted `read` returned `Live Intake Test Ltd.` exactly. Ingestion remains `catalogued_review_required` with `read_ready`/`fill_ready` false at artifact level; the runtime roundtrip is verified for the known mapped slice, not a promotion of the new source hash to a reviewed capability. The automatic-intake test now also reconciles the full read field ID set against all 129 catalog semantic fields before its blank/fill/readback checks.

### Batch intake from a bounded package crawl (2026-10-18)

Added `ingest-crawl`, which accepts a saved `discover_crawl` result plus a selection document keyed by `FORM_ID:language`. Edition, role, and ambiguous PDF URL are explicit inputs; optional local PDFs support offline replay. The command materializes hash-pinned PDFs/manifests in a dedicated source tree and delegates catalog promotion to atomic `ingest-tree`, retaining its SQLite integrity and foreign-key gates. The bilingual T2 Short integration test ingests both editions together, confirms catalog contracts for all 129 fields in each language, and verifies the multi-candidate ambiguity error without API credentials. README documents the selection contract and command. Next, extend the selection builder from hand-authored reviewed decisions to sourced package relationship edges, while preserving explicit edition choices and per-document capability reports. Newly encountered forms still require semantic normalization/review.

### Package-evidence-driven batch selection (2026-10-18)

Added `ingest-package` to convert a `package` command result plus explicit edition/role decisions into the existing crawl batch path. It matches linked candidate IDs, landing URLs, family/language, and selected PDF URLs against the package evidence before materializing artifacts; edition selection remains explicit and a URL outside the candidate's fillable-PDF list is rejected. A CLI integration test covers package-to-batch ingestion and resulting catalog contract. README includes the selection format. The crawl batch now supports both an explicit form selection and a package-derived selection; neither infers tax applicability or semantic field meaning. Package-root snapshot hash and source/target/form relationship edges are now rechecked against the supplied crawl; mismatch regression tests ensure forged or stale package evidence cannot select an artifact. Remaining automation work includes richer per-document semantic capability details and full package-scale testing on representative T1/T2 crawls.

The Ontario 2025 T1 bounded crawl has now passed a package-scale offline replay: 21 of 22 linked candidates had an exact official PDF URL match to a locally hash-pinned edition, and those 21 were selected from the actual `package` output, materialized through `ingest-package`, and atomically replayed into an existing catalog containing the T1 return. All 21 artifacts ingested with SQLite integrity `ok` and zero foreign-key violations. A regression builds the edition plan from exact source URL matches (rather than guessed filenames) and asserts the package batch count and catalog checks. The one unselected candidate remains visible because no exact pinned PDF match was available.

### T2 schedule-index batch intake (2026-10-18)

Added `ingest-t2-inventory` for the sourced bilingual T2 schedule inventory. It accepts explicit form/language edition plans, validates each selected URL against that schedule's localized discovered page, converts the selection into the shared immutable-manifest/tree-ingestion path, and atomically updates SQLite. The integration test matches fixture manifests to inventory resources by exact official URL and ingests all 27 published schedules in both languages (54 artifacts); Schedule 92 is explicitly excluded because no localized landing-page PDF exists. SQLite integrity passes with zero foreign-key violations. This verifies broad T2 source intake, not that all schedules have complete semantic field mappings. README documents the command. Next, produce per-document field/capability exception summaries for these 54 artifacts and route selected high-use schedule mappings through independent read/fill/render gates.

### Per-document batch capability summaries (2026-10-18)

Atomic tree ingestion now returns a `document_reports` record for each PDF with edition/language/hash, read/fill capability status and reasons, page/PDF-field/widget counts, and semantic-field count. Detailed `coverage` counts and bounded unmapped PDF/XFA samples are available with `--include-document-coverage`; this uses the full accounting pass and is opt-in because it is substantially slower on large batches. The ordinary catalog-wide `report` remains the source for complete exception queues. The T2 inventory integration test checks all 54 per-document capability/structure rows in fast mode, and a one-artifact T2 Short test verifies detailed totals (154 widgets, 149 normalized, five unmapped, two unresolved XFA). The T2 batch check was rerun successfully after this change. The run remained I/O-bound in this environment, so package-wide timing should be measured on normal storage before setting a CI timeout.

### Exact-manifest automatic T2 edition selection (2026-10-18)

`ingest-t2-inventory` now accepts either a hand-authored edition plan or `--manifest-root`. The latter matches each inventory entry by exact form ID, language, and official fillable-PDF URL against hash-pinned manifests, requires `role=schedule`, verifies the sibling PDF SHA-256, and emits an explicit resolution record for every localized candidate. This removes the need to manually duplicate 54 known edition selections while avoiding filename/current-edition guesses. The bilingual inventory test now uses this auto-resolution mode; the standalone resolver currently selects all 54 published artifacts and reports both Schedule 92 language entries as `no_landing_page`. These source candidates still need field-level review and adapter gates where not already mapped.

The updated manifest-root T2 inventory path passed its opt-in end-to-end regression (`CRA_T2_INVENTORY_INGEST=1 uv run pytest -q tests/test_inventory_intake.py`): 54 artifacts were ingested, the returned edition-resolution report selected the same exact 54 and excluded both unpublished Schedule 92 language entries, each artifact had capability/structure output, and SQLite integrity/FK checks passed. The test is opt-in because complete multi-PDF replay is storage intensive; the default pytest invocation confirms it is skipped unless explicitly enabled. `compileall`, CLI help, and `git diff --check` pass.

### Exact-manifest automatic T1 package selection (2026-10-18)

Generalized exact manifest resolution to `ingest-package`. Given the package result and crawl, it matches each linked candidate by family, form ID, language, and the exact discovered fillable-PDF URL against pinned manifests with local hash-valid PDFs. It records every linked candidate as selected or an explicit exclusion, then sends only exact matches through atomic ingestion. The Ontario T1 package regression now exercises the CLI in auto mode: 21 of 22 linked candidates resolve, while T2203 is explicitly excluded because that crawl page has no fillable PDF. The batch has clean SQLite integrity and zero FK violations. The explicit reviewed edition-plan mode remains available for forms not covered by an existing pinned manifest.

The package resolver has also passed on the bilingual Alberta T1 package evidence. For the English crawl, it selected 13 linked documents from exact pinned manifest matches; the primary 5009-R return is intentionally excluded from `discovered_package_forms`, and T2203 remains excluded for lack of a fillable PDF. `tests/test_package.py::test_alberta_t1_package_automatically_selects_only_pinned_editions` confirms the batch is atomically ingested with clean SQLite integrity and foreign keys. This adds another jurisdiction to automated package intake while leaving provincial applicability itself unevaluated.

The Alberta package auto-selection regression now runs for both English and French crawls. Each language independently resolves 13 linked documents from exact pinned URL matches, reports T2203 as lacking a fillable PDF, and passes the staged SQLite integrity/FK checks. The language parameterization verifies that the resolver keeps source language isolated rather than reusing the English manifest set.

### British Columbia T1 package intake (2026-10-18)

Live-crawled the official BC 2025 package in English and French, persisted all 42 localized HTML snapshots by SHA-256, and verified offline replay returns the same 21 pages, 39 edges, and zero issues per language. The crawl discovered the 5010-R return and exact 2025 fillable PDF URLs. `ingest-page` fetched and hash-pinned both official return PDFs; the structural inspection reports eight pages and 288 widgets in each language (543 English / 582 French raw PDF/XFA fields), with read/fill still review-required. The package pipeline then resolved and ingested 13 linked documents per language from exact source URL and local hash matches; six candidates per language were explicitly excluded, including T2203 (no fillable PDF candidate) and BC schedules without local pinned manifests. Each isolated batch passed SQLite integrity with zero foreign-key violations. `tests/test_package.py::test_bc_t1_package_automatically_selects_only_pinned_editions` verifies both languages (2 passed). This extends deterministic discovery and source intake; it does not imply semantic mapping or read/fill support for the newly acquired 5010-R return.

### Deterministic XFA mapping crosswalk for T1 return variants (2026-10-18)

Added `suggest-xfa-crosswalk` to compare two same-language, already-catalogued PDFs by exact XFA template path, source/target semantic type, printed identifier, and normalized localized description. It is review-only: it creates no target mappings and cannot promote read/fill readiness. The initial reports found 188 exact mapping suggestions per language and 103 target paths without a mapped source counterpart; the expanded 2026-10-19 results are recorded below. Reproducible reports are `specs/evidence/xfa-crosswalk-5000-r-to-5010-r-2025-{en,fr}.json`, with a public CLI regression in `tests/test_xfa_crosswalk.py`.

### BC 5010-R selected-field read/fill/render gate (2026-10-18)

Although the whole BC return remains `unsupported_xfa`, the existing deterministic field candidate for line 10100 (employment income) has an exact AcroForm widget binding in both official language editions. A focused E2E now ingests each pinned PDF, checks that whole-form readiness stays false, reads the blank line with its widget bbox, fills synthetic `1234.56`, reads it back exactly, then independently raster-renders the source and output and confirms pixels changed inside that widget rectangle. The bilingual cases pass (`tests/test_t1_bc_5010r_runtime_slice.py`, 2 passed). This establishes a real selected-field input/output path on the acquired BC document while keeping all other fields outside the supported scope until their own mapping and control accounting are verified.

Both 5010-R artifacts are ingested in `build/catalog.sqlite`; the refreshed catalog report counts 71 forms, 72 editions, and 144 bilingual PDFs, with SQLite integrity `ok` and zero foreign-key violations. The initial all-indexed-form inventory showed 188 semantic candidates and 103 unresolved XFA paths; those counts were superseded by the shared-normalizer update below. Whole-artifact read/write remains `unsupported_xfa`.

### Reuse national T1 normalizers on the BC return (2026-10-19)

The 5010-R intake initially exposed only the older 188-field exact-path crosswalk. Inspection showed that the existing national T1 normalizers also fit BC's XFA paths, labels, types, and native widget bindings. Extending those guarded normalizers to 5010-R produces 267 English and 268 French semantic candidates, including identity fields, dates, choices, and additional return lines. The updated exact crosswalk reports 264 shared semantic suggestions per language, zero conflicts, and 32 English / 33 French target XFA paths without a mapped source counterpart. The remaining target fields were normalized through shared, path-checked T1 adapters rather than added to the source crosswalk.

Expanded bilingual end-to-end tests fill and read back every writable mapped field (251 English / 252 French), verify all 16 read-only calculated fields are unchanged, and independently compare rendered pixels in every writable widget region. The targeted runtime and crosswalk suite passes (6 tests); the whole artifact correctly remains `unsupported_xfa` because remaining raw controls and dynamic-XFA accounting have not passed the readiness gate. `build/catalog.sqlite` has been reingested for both 5010-R PDFs. This is reuse of known-form deterministic adapters, not arbitrary-PDF semantic inference.

The report refresh now records 267 English / 268 French semantic and widget-bound fields. Its metric counts mappings bound to each language's artifact rather than the edition-wide bilingual union; a regression checks the distinction on the two official PDFs. The optional PDF.js check for line 10100 could not run on this host because Chromium lacks `libatk-1.0.so.0`; the new bilingual renderer test skips unless Chromium's system dependencies are installed. PyMuPDF's independent per-widget appearance checks did pass, while PDF.js appearance remains unverified for 5010-R.

### Yukon 2025 T1 return through the generic intake path (2026-10-19)

Live discovery of the official bilingual 5011-R landing pages captured separate English and French title/purpose evidence, exact accessible-fillable PDF URLs, and hash-pinned HTML snapshots. `ingest-page` fetched and ingested each 2025 PDF into the local source tree and working catalog: 8 pages, 294 widgets, 303 XFA paths per edition. No 5011-R-specific normalizer was added. The existing generic printed-identifier/label extraction produced 190 semantic fields per language (185 decimal, four text, and one read-only percentage), each with a mapped widget bbox and localized description.

`tests/test_t1_variant_auto_pipeline.py` runs the new document from its pinned PDFs through ingest, localized `describe`, blank `read`, fill of all 189 writable fields, exact post-fill readback, and independent pixel comparisons in every written widget. Both language cases pass. As with the other XFA editions, the whole-artifact capability remains review-required/unsupported even though this deterministic mapped slice works. The later catalog/inventory refresh covers 73 forms, 74 editions, and 148 artifacts; the bilingual 1,267-ID table reports 190/190 Yukon and 188/188 Northwest Territories semantic and bbox fields. SQLite integrity is `ok` with zero foreign-key violations. This establishes a reusable regional-return path; broader variants and unmapped XFA controls remain open.

### Northwest Territories 2025 T1 return through generic intake (2026-10-19)

Live discovery and exact-URL `ingest-page` intake acquired the current English and French 5012-R PDFs and persisted bilingual title/purpose evidence and source snapshots. The artifacts have 8 pages, 292 widgets, and 301 XFA paths each. No 5012-R-specific normalizer was added. Generic extraction yields 188 localized semantic fields per language (183 decimal, four text, and one read-only percentage), all with localized descriptions and widget bounding boxes.

The regional T1 end-to-end regression now covers both Yukon 5011-R and Northwest Territories 5012-R. For 5012-R, `tests/test_t1_variant_auto_pipeline.py` reads all 188 fields, fills and reads back all 187 writable values, and compares rendered pixels for every writable widget in both English and French. Together with 5011-R (190 fields / 189 writable), the four bilingual test cases pass. The catalog and all-indexed-form inventory now cover 73 forms, 74 editions, and 148 artifacts; each 5012-R language row reports 188 semantic fields and bounding boxes. Whole-artifact XFA capability remains unsupported. SQLite integrity and foreign-key checks are rerun after the catalog refresh.

### 5013-R non-resident T1 return through reusable intake (2026-10-19)

Live `ingest-page` discovery found two PDF candidates on each official landing page and correctly refused to guess. Supplying the exact 2025 accessible-fillable PDF URLs fetched and ingested the bilingual PDFs, capturing localized title, purpose, HTML source hashes, PDF hashes, and source URLs. `describe` initially reported 199 English and 198 French printed-line candidates. Extending shared T1 normalizers for 5013-R’s verified localized paths maps identity/contact/date fields, taxpayer province/state and country of residence, the six-option marital-status group, repeated amount cases for lines 27, 101, and 130, spouse net world income, and spouse UCCB income/repayment lines 11700/21300. The spouse amounts are exact-path AcroForm-only mappings because their XFA datasets explicitly have no binding. The correspondence-language radio group also maps to bilingual English/French choices using the verified native radio field. The four line-17700 residency-status buttons are represented as one enum because their four distinct localized labels share one XFA dataset path; tests roundtrip each option independently. The spouse SIN is mapped to its unique native PDF field as AcroForm-only because taxpayer and spouse controls share an ambiguous XFA leaf; the typed identifier roundtrip preserves leading zeroes. The country field and business-establishment jurisdiction dropdown now map from their exact localized paths; saved province codes and labels remain paired in their original order. Taxpayer lines 11700, 21300, and 23600 are exact-path decimal AcroForm-only inputs with localized CRA descriptions. The bilingual line-14700 total and its line-32 carry-forward map to distinct semantic lines, resolving the French equality/addition path variation by exact localized labels and PDF paths. Line 26600 foreign-property status and both Elections Canada questions use bilingual AcroForm-only yes/no enums whose exact button states match the localized XFA instance labels; tests exercise both options for each group. The resulting semantic inventory at this stage was 240 English / 237 French candidates, including 239 / 236 writable fields; all had localized descriptions and widget geometry. The complete artifact remains `unsupported_xfa`: raw inventories contain 569 English / 567 French PDF fields and 301 widgets per language.

`tests/test_t1_variant_auto_pipeline.py` runs the pinned bilingual 5013-R PDFs through ingestion, localized contract retrieval, blank read, filling every writable mapped candidate, exact readback, and per-widget rendered-pixel comparison. After the initial variant mappings, the detailed tree-ingestion report classified the remaining gap: English had 65 unmapped PDF fields, 41 unclassified PDF fields, and 57 unresolved XFA paths; French had 68, 44, and 60 respectively. The catalog replay reports 74 T1/T2 forms, 75 editions, and 150 PDF artifacts; 5013-R remains review-required/unsupported at whole-artifact capability level. This extends deterministic intake and field-level execution to a non-resident variant; it does not infer arbitrary field meanings or remove the XFA limitation. Current all-field counts and the subsequent tax-table increment are recorded in the Part A entry below.


### 5013-R Part A federal tax table (2026-10-19)

Added exact-path bilingual normalization for the five bracket columns of the 5013-R Part A tax table. The adapter requires each localized bracket label, printed line identifier, expected decimal/percentage type, source binding evidence, unique canonical PDF field path, and exactly one widget. English and French have different first-column path layouts; the adapter handles them separately. It maps 35 fields per language for lines 72–78, including 20 writable values and 15 read-only calculation cells; line 71 remains the existing input. Read-only PDF flags are retained as read-only semantic fields. The subsequent medical-expense source-copy mapping brings the 5013-R contract at that stage to 276 English / 273 French fields; the variant end-to-end test filled, read back, and checked rendered pixels for all 260 / 257 writable fields while confirming 16 read-only outputs stay unchanged. Targeted verification: `uv run pytest -q tests/test_t1_variant_auto_pipeline.py -k 5013-R` (2 passed), `python -m compileall -q cra_forms tests`, and `git diff --check`. The catalog replay keeps whole-artifact XFA readiness unsupported.


### 5013-R medical-expense worksheet source occurrence (2026-10-19)

The printed page-6 medical-expense row labels one input as “Amount from line 23600” and the next as “Line 113. Amount from line 23600 multiplied by 3%.” Generic label extraction had identified both controls by their source reference, obscuring the first control's repeated occurrence. Added a guarded bilingual mapping for the exact page-6 source-copy path as line 23600 occurrence 1; occurrence 0 remains the return's net-income field. The adapter checks localized text, decimal picture, explicit no-bind metadata, unique canonical AcroForm path, exactly one page-6 widget, and writable flags. Existing line 113 result remains a separate semantic field. The E2E test fills and reads back both occurrences independently and checks their rendered appearance. At that stage, 5013-R totals were 276 EN / 273 FR semantic fields, 260 / 257 writable, and 16 read-only per language. Validation: `uv run pytest -q tests/test_t1_variant_auto_pipeline.py -k 5013-R` (2 passed); the refreshed 1,267-ID inventory reports 276/273 fields and the catalog passes SQLite integrity and foreign-key checks. Whole-artifact XFA readiness remains unsupported.


### 5013-R final-page certification and preparer contact fields (2026-10-19)

Fixed language-specific path selection in the shared T1 identity normalizer for 5013-R's page-8 taxpayer certification date/telephone and tax-preparer name/telephone. French uses `Certification.*` and `Efile.*`; English uses `Cert.*` and `Efile.*`. The preparer phone field is `Efile.Telephone` in both editions. Before the fix, three values mapped only in English and the preparer phone was omitted in both. Each adapter now requires the exact localized accessible label, supported type/picture, one exact native field path, and a unique widget. The bilingual E2E case fills, reads, and checks visible placement for all four fields. Catalog inventory at this stage reported 277 English / 277 French semantic fields and 261 writable fields in each language; 16 read-only outputs remained. Validation: `uv run pytest -q tests/test_t1_variant_auto_pipeline.py -k 5013-R` (2 passed), with catalog integrity `ok` and zero foreign-key violations after refresh. Whole-artifact XFA readiness remains unsupported.


### 5013-R French Indian Act exempt-income checkbox (2026-10-19)

Corrected the French path for the existing taxpayer Indian Act exempt-income Boolean. English uses `Page2.Step1.Tax_exempt.Indian-Act-Exempt.Spouse_SelfEmployed`; French uses `Page2.TaxExemptIncome.Spouse_SelfEmployed`. Both localized descriptions, exact native PDF paths, single checkbox widgets, and `/1`/`/Off` appearance states were verified. The adapter now maps the French occurrence to the same semantic field as English. The E2E test reads and writes both true and false in each language; the main fill/render pass checks the selected state. Catalog counts are 277 EN / 278 FR semantic fields and 261 / 262 writable fields, with 16 read-only fields per language. The refreshed 150-artifact catalog has integrity `ok` and zero FK violations. Whole-form XFA readiness remains unsupported.


### 5013-R paid-preparer fee choice (2026-10-19)

Extended the existing shared T1 line-49000 normalizer to 5013-R. The English XFA uses `Line490_CheckBox_EN`; French uses `Line49000_CheckBox_EN`. In both PDFs, the repeated localized “Yes/No” (`Oui/Non`) labels identify distinct native `/Btn` widgets with `/1` and `/2` appearance states. The adapter checks both exact native paths per language and retains the two source instances while exposing a single enum with canonical `yes`/`no` options. The bilingual 5013-R E2E fills and reads back both options. Full pinned-tree replay yields 150 artifacts and 18 guide sections; the refreshed inventory reports 278 English / 279 French semantic fields and 262 / 263 writable fields, with 16 read-only values per language. SQLite integrity is `ok` with zero foreign-key violations. Whole-artifact XFA support remains unavailable.


### Hash-addressed source artifacts in `ingest-tree` (2026-10-19)

`ingest-tree` now resolves a missing manifest-sibling PDF by the manifest SHA-256 against PDFs already present under the source root. Matching object-store aliases remain reported with their manifest provenance, and the hash is checked again by PDF ingestion. The full `data/sources` replay now succeeds for all 150 artifacts and 18 guide sections, including forms stored under `artifacts/<sha>.pdf` or `artifacts/pdfs/<sha>.pdf`. Its result schema now includes the document-level reports already emitted by the command. Focused hash-store resolution and result-schema tests pass, and the full `tests/test_ingest_tree.py` suite passes (9 tests).


### 5013-R bilingual line-71 input (2026-10-19)

The line-71 amount box above the federal tax table was missing in English because its XFA path and accessible label say line 76, while the printed page shows line 71. French uses the same XFA/PDF path but labels it line 71. Added an exact bilingual normalizer that requires the same no-bind decimal control, localized source wording, printed line-71 text on page 5, one writable native text field, and a widget in the line-71 amount region. The normalizer exposes canonical `line:71:0:decimal` in both languages and removes the incorrect English line prefix from the stored description. The 5013-R E2E now fills, reads, and render-checks it with the other writable fields; focused bilingual test: 2 passed. The refreshed catalog reports 279 semantic candidates and 263 writable fields per language; 16 read-only outputs remain. Whole-artifact XFA readiness remains unsupported.


### 5013-R read-only residence category and scoped read/fill capability (2026-10-19)

The first-page “Other/Autre” residence category is fixed text in a read-only native field on the non-resident return, not an applicant-entered value. It is now exposed as a localized read-only semantic field and preserved across fills. With the earlier line-71 repair, both language artifacts now have 280 semantic fields, 263 writable fields, and 17 read-only fields. The coverage report has zero unclassified PDF fields, XFA paths, or widgets; the eight unmapped widgets are Clear Data actions, and the 17 unresolved XFA paths are exactly those actions plus page counters.

Added hash-pinned `capability_scope` records for both PDFs. Ingestion now validates field/widget counts and exact unresolved paths before it sets `read_ready` and `fill_ready`. Both artifacts report scoped `supported` read/fill, while excluding the Clear Data actions and page counters; the scope does not claim executable tax rules. The bilingual E2E runs the public `read` and `fill` CLI with LLM credentials removed, reads all 280 fields, writes the line-71 amount and fee-choice enum, reads the changed-hash output without identity hints, and verifies the fixed residence category remains unchanged. A scope-drift test rejects an incorrect writable-field count. Focused test: `uv run pytest -q tests/test_t1_variant_auto_pipeline.py -k 5013-R` (2 passed). Reingested catalog: 74 forms, 75 editions, 150 artifacts; 70 editions have scoped read/fill support in both languages; SQLite integrity `ok`, zero foreign-key violations.


### Read-result coverage disclosure for partially mapped returns (2026-10-19)

Read responses now include the artifact's read/fill capability status, field count returned, field-accounting state, semantic-coverage state, and counts of unclassified PDF fields, widgets, XFA fields, and unresolved XFA paths. This makes `complete_for_selected_fields` explicitly distinct from whole-artifact coverage. Bilingual 5011-R and 5012-R regressions confirm that all 190/188 mapped fields can be read while the response still reports unsupported whole-artifact capability and the unresolved controls; their unfiltered, no-hint public CLI reads also return raw unresolved fields and validate against the result schema with LLM credentials removed. The 5013-R control case reports supported scoped capability and complete semantic coverage. The read-result schema is mirrored in the package and validated in the regional-return E2E. `uv run pytest -q tests/test_t1_variant_auto_pipeline.py -k '5011-R or 5012-R'`: 4 passed.


### Reuse T1 identity mappings on Yukon and Northwest Territories returns (2026-10-19)

Extended the shared exact-path T1 identity adapter to 5011-R and 5012-R. It maps bilingual taxpayer identity/contact/address controls, birth/death and certification dates, spouse name and identifier, residence/business province selectors, and preparer name/phone where each localized XFA path, label, native PDF field, and widget matches the reviewed contract. Regional French date/address widget paths and 5012-R's English Efile path are handled explicitly. The test fills and reads back every mapped writable candidate and checks rendered widget pixels; all four bilingual cases pass. The catalog now has 212 semantic fields in each 5011-R language (211 writable); 5012-R has 211 English / 210 French fields (210 / 209 writable). Whole-artifact readiness remains unsupported: the report still shows 64–68 unclassified XFA fields per artifact. A clean `ingest-tree` replay completed for all 150 PDFs and 18 guide sections; SQLite integrity is `ok`, with zero FK violations. The 1,267-form completeness inventory was regenerated. This reuses a deterministic adapter and grows mapped coverage without claiming the remaining controls are understood.

### 2026-10-19 — Regional T1 choice groups

Extended the guarded, exact-path T1 normalizers to Yukon 5011-R and Northwest Territories 5012-R for marital status, Canadian citizenship, Elections Canada sharing, correspondence language, and the paid-preparer fee choice. The fee choice required localized PDF path overrides for the extra `Line49000` / `Line49000_Sf` containers. The existing identity adapters remain scoped to reviewed English/French XFA paths and widget contracts.

Fresh bilingual ingests now produce 218 semantic fields / 217 writable fields for 5011-R in each language, and 217 English / 216 French fields (216 / 215 writable) for 5012-R. The regression asserts presence and option labels for the new enum groups, reads and fills every mapped writable field, and checks rendered widget changes. These forms still have many unresolved XFA controls and remain unsupported for whole-artifact read/fill. A clean full replay completed for 150 artifacts and 18 guide sections; SQLite integrity is `ok`, with zero foreign-key violations. The 74-form catalog report and 1,267-row bilingual inventory were regenerated.


### 2026-10-19 — Regional T1 spouse amounts, month/day inputs, and residency choices

Reused the existing exact-path normalizer for taxpayer/spouse lines 11700, 21300, and 23600 on 5011-R and 5012-R. It now maps the spouse-reported amount and the corresponding return value as separate occurrences; line 23600 also includes the repeated medical-expense source input. English and French use verified localized XFA paths, labels, and unique AcroForm widgets. All seven decimal fields per language are tested as independent semantic occurrences. The shared partial-date normalizer now also recognizes the three regional month/day inputs for marital-status change, Canada entry, and Canada departure; the exact bilingual descriptions and month-only widget picture are validated. The regional regression fills, reads back, and render-checks all three date inputs alongside every other mapped writable field.

Added exact-path bilingual enums for five territorial tax-administration questions: Yukon First Nation settlement-land residence and citizenship, plus Tlicho residence, Déline residence, and Déline citizenship on the NT return. English repeated XFA instances and French Yes/No child paths are accepted only when their localized prompts, XFA states, unique native button widgets, and `/1`/`/2` appearances agree. Regression tests roundtrip both answers for every question. Fresh contracts contain 230 fields / 229 writable on both 5011-R editions, and 230 English / 229 French fields (229 / 228 writable) on 5012-R. Whole-artifact support remains unsupported while unrelated XFA controls are unclassified. A clean full replay completed for 150 artifacts and 18 guide sections; SQLite integrity is `ok` with zero foreign-key violations. The 74-form catalog report and 1,267-row bilingual inventory were regenerated.


### 2026-10-19 — Yukon First Nation identity inputs

Mapped the 5011-R bilingual self-governing First Nation name and five-digit identification number. The normalizer requires the exact localized XFA path and accessible label, the “5 digits / 5 chiffres” instruction for the identifier, and one exact native text widget. The name is text; the identifier is typed as an identifier to preserve leading zeroes. The regional E2E fills both fields, reads them back, and checks their rendered widget appearance; the identifier test value is `01234`.

The 5011-R contract now contains 232 semantic fields and 231 writable fields in each language. The 5012-R contract remains 230 English / 229 French fields, with 229 / 228 writable. Whole-return support remains unsupported because other XFA controls are unresolved. A clean full replay completed for 150 artifacts and 18 guide sections; SQLite integrity is `ok`, with zero foreign-key violations. The 74-form catalog report and 1,267-row bilingual inventory were regenerated.


### 2026-10-19 — Regional T1 federal tax table

Reused the exact-path five-column federal tax-table normalizer on 5011-R and 5012-R. Each English and French edition has 35 mapped values across lines 70–76 and five income columns. The adapter checks all expected line/column pairs, localized line labels, decimal/percentage types, explicit no-bind status, a unique exact native PDF field path, and one widget. Each language maps 20 writable amounts and 15 read-only calculation cells; the bilingual E2E checks all 35 types/access states, preserves all read-only values, and exercises fill/readback/rendering on every writable mapped field.

The refreshed contracts report 267 semantic / 251 writable fields per 5011-R language, and 265 English / 264 French semantic fields (249 / 248 writable) for 5012-R. Whole-return readiness remains unsupported because unrelated controls remain unclassified. A clean full replay completed for 150 artifacts and 18 guide sections; SQLite integrity is `ok` with zero foreign-key violations. The 74-form catalog report and 1,267-row bilingual inventory were regenerated.


### 2026-10-19 — Regional T1 repeated return amounts

Extended the shared exact-path repeated-amount adapter to Yukon 5011-R and Northwest Territories 5012-R. It maps the two labelled occurrences each of lines 27, 96, and 125, validating decimal input type/picture, printed line, localized `Instance/Cas 1/2` labels, exact PDF field paths, writable flags, and one widget. Yukon French line 125 uses two distinct native field suffixes and is mapped explicitly. The bilingual regional E2E checks all six occurrences, then reads, fills, and render-checks every mapped writable field and verifies unfiltered CLI coverage.

Contracts now contain 273 fields / 257 writable per 5011-R language; 5012-R has 271 English / 270 French fields and 255 / 254 writable. The English 5012-R response reports complete tax-data semantic coverage and accounting while retaining `unsupported_xfa` runtime capability; the other regional artifacts report partial semantic coverage. Whole-artifact read/fill remains unavailable. A clean full replay completed for 150 artifacts and 18 guide sections; SQLite integrity is `ok` with zero foreign-key violations. The 74-form catalog report and 1,267-row bilingual inventory were regenerated.


### 2026-10-19 — Regional Indian Act exempt-income checkbox

Mapped the previously unclassified taxpayer Indian Act exempt-income checkbox on Yukon 5011-R English/French and Northwest Territories 5012-R French, reusing the existing 5012-R English mapping. Each exact regional XFA path is checked against its localized label, exact native checkbox field, and `/1`/`/Off` widget state. The E2E regression reads the field, fills both checked and unchecked states, reads them back, and includes it in the rendered all-fields fill.

The regional contracts now contain 274 fields / 258 writable per 5011-R language and 271 fields / 255 writable per 5012-R language. All four artifacts report complete semantic tax-data coverage and zero unclassified XFA fields/widgets; whole-artifact read/fill remains unsupported because the XFA runtime is not implemented. A clean full replay completed for 150 artifacts and 18 guide sections; SQLite integrity is `ok` with zero foreign-key violations. The 74-form catalog report and 1,267-row bilingual inventory were regenerated.


### 2026-10-19 — Enable scoped whole-return read/fill for Yukon and Northwest Territories

Added strict capability scopes for the four pinned 2025 Yukon 5011-R and Northwest Territories 5012-R artifacts. The scopes bind each language to its exact PDF hash and expected semantic, writable, read-only, widget, and unresolved-control counts. They account for only the eight Clear Data actions and the documented page-number metadata; any other unresolved path, widget, or count drift rejects promotion. This uses the existing XFA dataset and AcroForm adapters and does not execute embedded XFA scripts or tax calculations.

The bilingual E2E now requires `read` and `fill` capability to be supported, performs unfiltered no-LLM CLI reads, reads every mapped field, fills every mapped writable field, verifies readback, preserves read-only values, and checks rendered widget changes. It also mutates the declared writable count and confirms the scope gate rejects the drift. Focused validation: `uv run pytest -q tests/test_t1_variant_auto_pipeline.py -k '5011-R or 5012-R'` (4 passed). A clean `ingest-tree` replay processed all 150 artifacts and 18 guide sections; SQLite integrity is `ok` with zero foreign-key violations. The refreshed catalog report marks 39 T1 and 33 T2 editions read/fill supported in both languages; 5011-R and 5012-R each report complete accounting and semantic coverage. The bilingual 1,267-form inventory and Markdown summary were regenerated.


### 2026-10-19 — Complete BC 5010-R tax-data mappings and enable scoped read/fill

Mapped the remaining taxpayer Indian Act exemption checkbox on both BC 5010-R language editions using the exact localized XFA path, label, PDF widget, and checkbox states. Fixed the English organ-donor consent adapter to recognize the `Authori` container variant and normalized the Yes/No choice against both localized labels, XFA values, and native `/1` and `/2` appearances. The French organ-donor mapping was already present. Both editions now have 269 semantic fields, 253 writable fields, 16 read-only fields, and 280 mapped widgets; only eight Clear Data actions and 16 page-counter fields remain excluded.

Added a pinned bilingual capability scope to each manifest and a validator branch that requires the exact form/edition pair, PDF hash, all mapping and widget counts, and exact exclusion paths. Unclassified tax-data fields, widgets, or control-path/count drift prevent promotion. The E2E tests cover all-field read, fill, readback, read-only preservation, and rendered changes; they exercise both checkbox values and both organ-donor answers, verify strict rejection of a drifted scope, and run the public CLI read/fill path without LLM credentials. Validation: `uv run pytest -q tests/test_t1_bc_5010r_runtime_slice.py` (4 passed); shared T1 variant tests (6 passed); identity/choice/correspondence tests (5 passed). A clean replay processed all 150 artifacts and 18 guide sections, with SQLite integrity `ok` and zero foreign-key violations. The refreshed report marks 40 T1 and 33 T2 editions supported for read/fill in both languages; 5010-R has complete semantic and accounting coverage in English and French. The 1,267-form inventory was regenerated.

### XFA proposal page-text evidence for unlabeled controls (2026-10-19)

Structural intake of bilingual T2 Schedule 14 found 108 typed XFA candidates
with unique PDF bindings, but generic accessible labels such as `Cell1` do not
identify their printed meaning. The review-only XFA proposal now adds up to
five nearest same-page printed-text spans for each uniquely bound widget,
including span geometry, coordinate space, and point distance. It converts
bottom-left widget coordinates only for full, unrotated pages with matching
media/crop boxes; ambiguous coordinate transforms produce no proximity claims.
These spans are evidence, not inferred field labels, and proposals remain
`review_required` and non-writable. A fresh structural-ingest regression on
Schedule 14 finds the 108 candidates and confirms its unlabeled `Cell3` control
is accompanied by nearby printed `300` and `Royalties` spans. The Schedule 301
proposal regression checks schema validity, coordinate space, distance bounds,
and unchanged catalog state. The two focused regressions pass. This makes the
generic review queue more useful on grid forms, but does not remove semantic
review or automatically promote an unfamiliar form.

### 2026-10-20 — Direct reviewed-manifest generation and replay audit

`review-xfa-mappings --manifest-input` merges approved decisions into a new
manifest without hand-editing JSON. It checks PDF SHA-256, form ID, edition,
and language against the reviewed proposal, merges by exact XFA template path,
and preserves reviewer and decision-count evidence. The Schedule 88 CLI
regression ingests that generated manifest through the public `ingest`
command and confirms normalized fields and read/fill readiness; a mismatched
PDF hash is rejected before writing output. A clean replay to a separate
database processed the full pinned source tree: 183 form IDs, 184 editions,
and 368 PDF artifacts. SQLite integrity passed with zero foreign-key
violations. The existing `build/catalog.sqlite` already has those same totals;
the prior 61-form status came from an older report file, not the database.

### 2026-10-21 — Index source-change refresh

The manifest-free CRA index harvester now compares each completed discovery
row's pinned index-entry fingerprint (title, landing URL, last-updated value,
and listing status) with the current verified entry. A changed entry prevents
the completed-row skip and emits `refresh_reason` plus a run-level
`source_changed_refreshes` count; unrelated changes elsewhere in the index do
not trigger refreshes. Offline replay uses the existing hash-pinned landing
page and PDF, so a source-index change can be reproduced without downloading
or substituting a new artifact. Regression coverage in
`tests/test_harvest_index.py::test_index_harvest_finds_pdf_and_runs_manifest_free_intake`
changes the snapshot without changing the T4 entry and verifies that the row is
skipped; it then changes the T4 update date and verifies offline refresh and
updated provenance. The full `tests/test_harvest_index.py` suite passes
(14 tests).

### 2026-10-21 — OCR sparse mixed pages

Generic PDF intake previously skipped OCR whenever a page contained any
embedded text, including pages with only a page number over a scanned form.
Pages with an image and fewer than 30 embedded alphanumeric characters now
run bilingual OCR. Native text and spans remain; OCR spans overlapping native
geometry are filtered to avoid duplicate evidence. Result statuses distinguish
augmentation success from unavailable OCR, while preserving the native text
and error diagnostic. Focused tests cover mixed-page augmentation, geometry
deduplication, OCR failure preservation, and image-only behavior. The complete
`tests/test_generic_intake.py` suite passes (13 tests).

The generic PDF extractor version advanced from 5 to 6 so existing documents
and CRA-index rows are eligible for offline replay under the new OCR behavior.
The offline harvester regression now marks both the discovery and PDF document
as version 5 and confirms that version 6 reprocesses from cached artifacts.
Combined validation: 13 generic-intake tests and the stale-version replay test
pass. The full 2,534-entry corpus has not yet been replayed under version 6.

An attempted full-census replay was stopped before completion to make the
single-document test path available without waiting on a multi-thousand-PDF
refresh. SQLite reopened successfully afterward with all 2,534 discovery rows
and the original status counts intact; 1,065 of 2,469 PDF documents had reached
extractor v6 and 1,404 remained at v5. The full SQLite integrity scan was
interrupted for runtime and is not claimed. The documented one-page public-CLI
E2E command was rerun successfully (1 passed, 48.82s).

The first one-entry replay attempt exposed that the still-running read-only
scan subprocess held a lock on the corpus DB. After terminating that process,
replay with `--offline --limit 1 --workers 1` completed successfully: RC724
English is now at extractor v6, with its original PDF hash and `intake_complete`
status preserved. The local T4 intake/describe example also ran against a
fresh DB. Its run revealed that `describe-intake --form-id` could not find a
local document lacking a source URL, even when `intake-pdf` had stored the
supplied form ID. Lookup now falls back to the document's source identity, and
the description returns that identity when no source-link row exists. The new
regression `test_local_pdf_can_be_queried_by_supplied_identity_without_source_url`
and its neighboring source-linked query test both pass. The public local
intake/describe CLI was verified on the pinned T4 PDF.

### 2026-10-21: incremental harvest coverage report

`harvest-cra-index` now reports coverage for the selected inventory on every
run, including one-entry batches: saved outcome counts, current complete PDF
intakes, current terminal non-PDF outcomes, and entries still pending refresh.
Failures and entries not yet started both count as pending refresh. The output
is validated by `harvest-cra-index-result.schema.json`. The parallel batch
regression verifies coverage before and after partial work, and passes.
The stale-extractor offline replay regression also passes with network fetches
disabled; it rebuilds from the pinned HTML/PDF, confirms the saved document
version and page rows, and reports one current-complete entry with zero pending
refreshes.

The generic XFA reader now recognizes when one unique dataset leaf feeds
multiple compatible text controls, as on the two printed T4 copies. Full-form
generic T4 reading handles the repeated dataset paths across all 85 field
candidates. The machine-readable result distinguishes the editable candidate
from its protected mirror. Filling through the editable candidate writes the
shared XFA value and its writable PDF field, records all shared field paths,
and refuses direct writes through the protected candidate. English and French
T4 regressions check blank and populated data readback for both aliases and
native PDF readback for the writable control. Independent PDF.js runs confirm
the editable control is visibly filled in both languages; the protected second
copy is not visible in PDF.js and is not claimed as rendered. The real bilingual T2 generic
intake → candidate draft → fill → readback regression passes without LLM
credentials; its command is documented in the README for manual smoke
testing. Focused generic-intake, XFA-runtime, and bilingual-crosswalk suites
pass after the mirror writer update (22 tests). Both opt-in PDF.js T4 language
cases pass and confirm the editable field is visible with the supplied value;
its protected alias is read through the shared dataset but is not visible in
PDF.js. Chromium ran with Ubuntu shared libraries extracted under `/tmp`, with
no system package changes. The appearance test is recorded in
`tests/test_pdfjs_render.py::test_generic_t4_shared_xfa_candidate_renders_editable_field`.
The public `intake-pdf` → `read-intake` → `fill-intake` → `read-intake` CLI
path now has its own T4 smoke regression, with common LLM credential variables
removed and every read/fill result checked against the runtime JSON Schema.
The test verifies the editable value and protected alias both resolve from the
same saved XFA dataset path; its one-command invocation is in the README.

### 2026-10-22: invalidate stale PDF-selection decisions

The CRA landing-page selector now orders candidates by sourced edition year
before comparing fillable/accessibility labels. Incremented
`PDF_SELECTION_VERSION` and added it to the completed-record freshness gate,
so already-harvested forms are reconsidered after a selector change instead
of silently retaining an archived edition. A regression simulates a saved
2025 T4 choice under the former selector and verifies an online refresh picks
the linked 2026 edition and persists the new selector version. Validation:
the regression passed and all 18 `tests/test_harvest_index.py` tests passed;
`compileall` and `git diff --check` also passed.

### 2026-10-22: make generic intake usable on a user's local PDF

Added `tools/inspect-local-pdf.sh PDF FORM_ID [en|fr]` as a small public
workflow for an arbitrary local CRA PDF. It creates a fresh SQLite database,
runs generic intake and static-layout discovery, then writes a full JSON field
description with localized candidate labels, tentative value types, and
widget geometry. `tests/test_local_pdf_helper.py` passes all four real-PDF
language cases with common LLM keys removed: English and French pinned T5007
fillable PDFs fill/read back Boxes 10 and 11 (`1234.56`, `0.00`), and both
standard-print T1 editions fill/read back line 10100. The English standard-
print edition has 277 static candidates. Tests verify localized descriptions,
exact candidate bounding boxes, visible overlay text, SQLite integrity, and
foreign keys using the helper-created catalogs. The helper and manual
next-step instructions are in `specs/testing-the-library.md`; the docs include
a copyable candidate-ID → hash-pinned fill request → readback command sequence.
Semantic candidates remain review-required.

### 2026-10-22: extend manifest-free T2 intake to a 19-row certificate schedule

Added bilingual E2E coverage for T2 Schedule 432 using only its pinned CRA PDF
and the generic intake runtime. The test discovers all 43 XFA fields, pairs
line 100 certificate identifiers with line 200 decimal values by exact row
path, and includes the line 300 total. It reads rows 1 and 19 plus the total
blank, fills synthetic values, and verifies localized descriptions, bounding
boxes, schema-valid readback, and SQLite integrity. Both language cases pass;
the opt-in PDF.js test independently confirms all five values render in both
templates. Added hash-pinned requests and included the form in the no-LLM
bilingual smoke script, which now passes twelve form/language roundtrips. The
fields remain generic review-required candidates; this does not promote the
Schedule 432 semantic catalog capability. See `tests/test_generic_runtime.py`,
`tests/test_pdfjs_render.py`, `specs/examples/t2sch432-generic-fill.{en,fr}.json`,
and `specs/testing-the-library.md`.

### 2026-10-22: promote T2 Schedule 432 from candidates to bilingual catalog I/O

Verified the exact English and French XFA dataset/native-PDF bindings for the
corporation name, business number, and tax-year end, including the differently
named French date control. Added reviewed manifest mappings, source-PDF
localization evidence, and verbatim localized eligibility, filing, and line
300 transfer instructions. The 19 certificate-number/amount rows and total
normalize from the repeated XFA labels and paths. Each language now exposes
42 mapped writable fields; the Clear Data action is explicitly excluded, and
the existing capability-scope gate reports supported read/fill status with
zero unclassified tax controls.

Extended the all-fields bilingual semantic test and PDF.js render test to
Schedule 432. The semantic suite passes (11 tests): blank read, all-field
write/readback, bounding boxes, localized source quotes and Schedule 5 line
685 reference, schema validation, and SQLite integrity/FK checks. Independent
PDF.js confirms all 42 mapped values render in English and French (6 cases for
Schedules 348, 351, and 432 pass). The persistent smoke script now exercises
Schedule 432 through the semantic catalog runtime; localized example requests
are in `specs/examples/t2sch432-fill-values.{en,fr}.json`. Candidate-level
manifest-free E2E remains available separately. These changes make the field
I/O contract explicit; the written instructions remain non-executable and no
tax calculations are claimed.

### 2026-10-22: persist one reviewed Schedule 49 field without promoting the form

Added a reviewed bilingual mapping for Schedule 49 line 495 (`Amount A`) to
the source manifests. Intake evidence shows the field has one exact native PDF
widget and explicitly no XFA dataset binding, so the manifest uses the
AcroForm-only route. A new regression ingests each pinned language edition,
checks the localized descriptions and bbox, reads the blank value, fills
`234.56`, and verifies exact PDF readback plus SQLite integrity. Both cases
pass. The form correctly remains `unsupported_xfa` as a whole; its other fields
are not promoted by this slice. The default smoke workflow now covers both
manifest-free candidate roundtrip and catalog-backed line 495. See
`tests/test_t2_schedule49_reviewed_field.py` and
`specs/testing-the-library.md`.

The focused regression passes in both languages, and a separate PDF.js test
confirms line 495 is visible after writing (`tests/test_pdfjs_render.py::
test_reviewed_t2_schedule49_line495_renders_bilingually`, 2 cases). The full
12-language/form smoke run passes after the change. Reingested both reviewed
manifests into `build/catalog.sqlite`, regenerated its report and the
1,267-form completeness inventory, and confirmed the inventory reports 24
semantic fields per language but still marks Schedule 49 `unsupported_xfa`.
The selected-field runtime can operate under that partial whole-form status;
tax validation remains unimplemented.
### 2026-10-22: verified Schedule 49 shared radio-field read/write

The reviewed line 075 mapping exposed a runtime gap: the native PDF stores both
choices as widgets on one shared AcroForm radio field, while the earlier
AcroForm-only enum path expected independent button names. Ingestion now keeps
the verified shared PDF field name, allowing the existing radio writer to set
the correct widget appearance. The bilingual Schedule 49 regression fills
both Yes/No (Oui/Non) values, reads blank and populated PDFs, verifies both
widget boxes and localized labels, and checks SQLite integrity. Focused tests
pass (4 cases). The persistent sample-form smoke workflow now round-trips line
075 alongside line 495. Four opt-in PDF.js render cases were added, but could
not execute in this container because Chromium lacks the system library
`libatk-1.0.so.0`; this is an environment dependency, so visual verification
remains pending. Schedule 49 is still partially mapped and remains
`unsupported_xfa` as a whole form.

### 2026-10-23: promote the complete Schedule 49 mapped input/output scope

Coverage accounting now recognizes a sourced AcroForm enum's sibling XFA
option children when all localized options are backed by exact native widget
and appearance evidence. This closes the line 075 Option2 accounting gap. The
bilingual manifests declare a catalog-evidence capability scope for all 25
semantic fields: 24 writable fields and filing-date instruction line 025 as
read-only. The scope maps all 26 tax-data widgets and explicitly excludes the
five Clear Data/note controls. Ingestion verifies those counts and exclusions
against the pinned PDFs before marking read and fill supported.

New end-to-end tests read blank PDFs, fill all 24 values, read them back, check
bounding-box evidence and JSON Schema, and verify SQLite integrity in English
and French. The focused suite passes (9 passed, 6 opt-in PDF.js checks skipped),
and the persistent CLI smoke workflow passes with the promoted scope. The
default catalog and 1,267-form inventory have been regenerated; the report
shows supported bilingual read/fill for Schedule 49's 25 semantic fields.
Schedule 49 written rule descriptions remain non-executable. All six
independent PDF.js checks pass using Chromium libraries extracted under
`/tmp/cra-pdfjs-libs`; no system packages were installed. The exact command is
documented in `specs/testing-the-library.md`.

### 2026-10-23: extend reviewed bilingual T5007 I/O to the editable slip

The pinned bilingual 2026 T5007 fillable PDFs now have ten source-reviewed
semantic mappings for editable Slip 1: Boxes 10–13, recipient first name,
initials, last name and address, payer name/address, and tax year. The French
Box 11 control is labeled Box 14 in its XFA/PDF path while the printed slip
label is Case 11; the manifest preserves both identifiers and exact control
evidence. The ten controls use verified global XFA dataset paths that differ
from their visible template paths. Manifest ingestion accepts this binding
only when both paths and the source `bind_match` evidence match the pinned PDF.
Slip 2 and Slip 3 remain protected mirrors, so only editable Slip 1 controls
are mapped as inputs. The remaining 26 XFA fields are unresolved and whole-form
read/fill readiness remains false.

Bilingual semantic tests read all ten fields blank, fill them (including a
leading-zero SIN and an explicit zero amount), and verify exact values,
localized descriptions, exact XFA dataset paths, widget geometry, JSON Schema,
and SQLite integrity. Drift tests alter the declared dataset path or global
bind evidence and verify that none of the reviewed mappings are persisted.
Independent PDF.js tests confirm all ten populated fields are visibly rendered
in both languages. The one-command sample smoke
test exercises generic and reviewed T5007 routes alongside the current T1/T2
fixtures; its verified artifacts are under
`build/manual-test/sample-forms.ulBNAZEv/`. The operator guide is
`specs/testing-the-library.md`. No tax-year transfer into T1 or executable tax
rules are inferred. See `tests/test_t5007_reviewed_fields.py` and
`tests/test_pdfjs_render.py::test_reviewed_t5007_fields_render_bilingually`.

### 2026-10-23: add a current T2 Schedule 16 generic input/output slice

The pinned current bilingual T2 Schedule 16 PDFs now have a no-manifest,
no-LLM public-CLI roundtrip for corporation name, business number, and line
101 amount. Generic intake finds 81 XFA candidates per language; the selected
fields retain localized source descriptions, review-required status, exact
native widgets, and bbox evidence. Tests verify blank reads, hash-pinned
synthetic fills, exact readback, runtime schemas, and SQLite integrity. PDF.js
independently confirms all three values render in both editions. These three
selected fields do not promote the full Schedule 16 artifact, which remains
`unsupported_xfa`.

The persistent sample smoke workflow now covers Schedule 16 alongside the
current T1/T2 test set. Its latest run passed all generic and reviewed
read/fill/readback checks with SQLite integrity and foreign keys verified; the
artifacts are in `build/manual-test/sample-forms.0K9pYjbo/`. Reproduce the
focused tests with
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule16_intake_fill_readback`
and
`tests/test_pdfjs_render.py::test_manifest_free_t2_schedule16_fields_render_bilingually`.
The checked-in fill requests are in `specs/examples/t2sch16-generic-fill.{en,fr}.json`.

### 2026-10-23: expand Schedule 16 mapping and verify all mapped fields

Added source-reviewed manifest mappings for corporation name, business
number, and tax year-end, including the date field's distinct native PDF path.
This extends the field-level contract from 50 to 53 candidates in both
languages: 48 decimals, two Boolean yes/no radio groups, and three identity
fields. The bilingual test verifies blank reads, fills both radio choices and
all amounts/identity fields, then checks exact readback, localized
descriptions, widget geometry, result schemas, and SQLite integrity. PDF.js
confirms all 53 values/states are visible in both editions. Coverage reports
55 normalized widgets, while 17 unclassified widgets remain; whole-form
read/fill readiness correctly stays `unsupported_xfa`. The focused runtime
suite passes (2 language cases), as does the independent renderer suite (2
language cases). See `tests/test_t2_schedule16.py`,
`tests/test_pdfjs_render.py::test_t2_schedule16_all_mapped_fields_render_bilingually`,
and `specs/testing-the-library.md`.

### 2026-10-23: complete bilingual Schedule 16 mapping for writable data controls

Expanded the Schedule 16 reviewed manifests from the three header fields to 70
semantic fields in each language: 61 decimals, four percentages, two Boolean
yes/no groups, and the three corporation header values. Sixty-nine are
writable; the fourth percentage is the preset, read-only line 1E total. The
added mappings cover repeated amount and line occurrences; percentage 1C is
typed explicitly as a percentage. English and French share the same 70 semantic identities,
while each mapping retains its localized description and exact language-
specific XFA/PDF paths. Seven path differences were paired using source labels,
printed identifiers, and native widget evidence. A geometry-only bilingual
suggestion incorrectly crossed three Part 5 labels, so those paths were
resolved from their localized printed identifiers rather than accepted from
the suggestion.

The regression reads all 69 writable values blank, reads the preset 1E value
as 100, fills every writable value (including both choices in each radio
group), and verifies exact readback, localized descriptions, widget geometry,
response schemas, and SQLite integrity in both languages. Attempts to write
the read-only field fail. A drift test changes its declared access and confirms
the manifest mapping is rejected. The bilingual capability scope accounts for
all 75 PDF widgets and all 79 XFA paths: it maps 72 widgets across 70 semantic
fields and explicitly excludes three Clear Data actions plus six page
counters. The normal catalog CLI now reports read/fill supported for this
declared tax-data scope. PDF.js independently confirms all 69 writable values
and states render in both PDFs. See
`tests/test_t2_schedule16.py`,
`tests/test_pdfjs_render.py::test_t2_schedule16_all_mapped_fields_render_bilingually`,
`specs/testing-the-library.md`, and `specs/t2-schedule16-ingestion.md`.

Reingested both editions into `build/catalog.sqlite`, regenerated the catalog
report and 1,267-form bilingual inventory, and verified SQLite integrity with
zero foreign-key violations. The refreshed catalog reports 185 forms, 186
editions, and 372 PDF artifacts. T2SCH16 now reports 70 semantic fields and
bounding-box records per language with scoped read/fill support. The catalog
now reports 84 bilingual supported editions (40 T1 and 44 T2). Hash-pinned
CLI fill examples in both languages exercise corporation identity, a
percentage, and line 101; their generated PDFs read all four values back and
preserve read-only 1E as 100. README catalog totals and the sample-use guide
reflect the refreshed inventory.

### 2026-10-23: exercise generic identity intake on T2 Schedule 524

Added a bilingual public-CLI regression for the pinned one-page Ontario
Specialty Types form. It uses `harvest-cra-index --form-id T2SCH524` with the
pinned CRA index, then selects the localized landing pages and PDFs from
hash-checked fixtures and persists both editions into SQLite. It discovers
corporation-name and business-number candidates without a semantic manifest,
reads both blank, fills synthetic values, and verifies exact readback,
localized landing-page purpose, candidate evidence, widget bounding boxes,
runtime schemas, and SQLite integrity/foreign keys. The test passes for English
and French without network or LLM access. The 21
specialty options remain review-required and are not claimed as supported:
their XFA dataset binding is shared across options, so generic fill rejects the
ambiguous write. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule524_corporation_identity_roundtrip`
and `specs/testing-the-library.md`.

### 2026-10-23: distinguish a globally bound multi-state T2 checkbox candidate

Schedule 524's first specialty option has three declared XFA states (two
non-default values), while the other twenty options have the usual on/off pair.
Generic intake had labeled all 21 as Boolean. It now reports a check button with
more than two states as an enum only when the source also proves a unique global
XFA binding, and preserves the printed option ID for enum candidates. The
bilingual Schedule 524 regression verifies 21 localized option labels, IDs,
and widget boxes, the first option's enum type, and continued fail-closed
read/fill behavior for the shared dataset path. This discriminator is limited
to the binding evidence that triggered it; T1 Schedule 3's different ambiguous
binding remains Boolean and retains its option identifiers. The focused Schedule 524 and Schedule 3 regressions pass (3 cases total); the
full generic-intake suite passes (37 passed, 1 skipped), and Python compilation
is clean. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule524_corporation_identity_roundtrip`,
`tests/test_generic_intake.py::test_real_t1_schedule3_option_numbers_are_separate_from_line_identifiers`,
and `specs/testing-the-library.md`.
### 2026-10-23: add T2 Schedule 525 to the sample-PDF smoke workflow

Extended `tools/smoke-test-sample-forms.sh` with hash-pinned generic requests
for the bilingual CRA Schedule 525 PDFs. The one-command workflow now intakes,
fills, and reads back the corporation name, business number, and printed line
190 amount in each language; it checks descriptions, widget bounding boxes,
and SQLite integrity. The complete sample workflow passes, with filled PDFs
and JSON reports at `build/manual-test/sample-forms.gtKl0axx`. Added the two
requests and documented both this practical smoke path and the form-ID-driven
regression. The latter and the shared landing-page discovery/index suites pass
(`38 passed`). Added an opt-in independent PDF.js check; both languages confirm
the corporation name, business number, and line 190 amount are visible after
fill (`2 passed`).

The same regression found the shared purpose filter had rejected an ordinary
first-paragraph candidate. It now retains sourced paragraphs while filtering
known PDF download instructions; Schedule 525 remains purpose-unresolved
because its official description is in a missing AJAX include. Generic field
candidates remain review-required and this change does not claim tax-rule
validation or whole-form semantic coverage.

### 2026-10-23: read provable T2 Schedule 524 checkbox states without XFA binding

Generic Schedule 524 reads now fall back to a native PDF checkbox appearance
only when one widget is linked to the candidate, the XFA control has exactly
two states, the non-default XFA value matches the PDF on-state, `/V` and `/AS`
agree, and the widget geometry matches the pinned template. The 20 binary
specialty options return their raw XFA state and identify this read
method. The first option remains unsupported because its XFA definition has
three states while the native widget has only one on-state. Writes for all 21
options still fail closed while their shared XFA dataset path is ambiguous.
The bilingual form-ID regression verifies default values, a checked option in
a modified PDF, runtime JSON Schema, and rejected writes; both languages pass.
The complete generic-runtime suite passes (`26 passed`). See
`cra_forms/generic_runtime.py`, `tests/test_generic_runtime.py`, and
`specs/testing-the-library.md`.

### 2026-10-23: include Schedule 524 state extraction in the user smoke command

Extended `tools/smoke-test-sample-forms.sh` with hash-pinned bilingual
Schedule 524 requests. The same generated PDFs now demonstrate the normal
corporation identity fill and extraction of all 21 option IDs: twenty default
binary states are sourced from their matched native checkbox appearances, and
the unsupported three-state option remains explicit. Both cases retain
localized descriptions and bounding boxes; both SQLite databases pass
integrity and foreign-key checks. The complete one-command sample workflow
passes and stores artifacts in
`build/manual-test/sample-forms.MEYIQLWa`. The printed success message and user
guide include Schedule 524. See the two requests in
`specs/examples/t2sch524-generic-fill.{en,fr}.json` and
`specs/testing-the-library.md`.

### 2026-10-23: verify generic Schedule 524 checkbox reads in PDF.js

Added an opt-in independent appearance regression for the raw-state read
fallback. It updates option 02's native widget in a temporary copy, reads raw
XFA state `2` through the generic runtime, and confirms PDF.js renders that
checkbox visibly selected in both English and French. Both cases pass. This
checks read agreement only; it does not enable generic checkbox writes. See
`tests/test_pdfjs_render.py::test_manifest_free_t2_schedule524_native_checkbox_read_matches_pdfjs`
and `specs/testing-the-library.md`.

### 2026-10-24: write uniquely selected Schedule 524 checkbox options

Generic XFA intake now recognizes a narrowly verifiable shared global
checkButton group: every XFA instance must bind globally to the same dataset
leaf, each instance must have one unique native checkbox widget, and its
declared state and widget appearance must agree. A requested Boolean option
can be written only when its selected raw state uniquely identifies one XFA
control. The writer updates the scalar XFA dataset value, synchronizes all
native checkbox `/V` and `/AS` entries, checks every native state, then requires
readback for the selected candidate. The bilingual public-CLI regression
selects Schedule 524 option 03 and verifies all 21 widget states. Option 02
remains rejected because raw state `2` is also a non-default state of option
01; option 01 remains unwritable because its generic candidate is a three-state
enum. Options 03–21 can be selected, and a default-state value clears the
group. Candidate semantics remain review-required. Focused bilingual test:
`uv run pytest -q tests/test_generic_runtime.py::test_manifest_free_t2_schedule524_corporation_identity_roundtrip`
(2 passed). An opt-in PDF.js test also verifies visible option 03 after product
fill in both languages. See `cra_forms/generic_runtime.py`,
`tests/test_generic_runtime.py`, `tests/test_pdfjs_render.py`, and
`specs/testing-the-library.md`. The Schedule 524 CLI test also reads the
completed generated PDF without a template hash, proving unique XFA template
fingerprinting against the ingested blank template.

### 2026-10-24: read and fill independent XFA checkboxes through native widgets

T1 Schedule 3 line 17906 has nine independently selectable XFA checkbuttons,
ambiguous XFA dataset names, and uniquely matched native PDF widgets. Generic
intake now exposes a native-checkbox candidate only when the XFA control is a
Boolean checkbutton, the widget mapping is unique, and the native appearance
has exactly one on-state matching an XFA state. Extra XFA states stay visible
with `xfa_state_not_represented_by_native_widget` and cannot be written. The
generic writer accepts multiple candidate values and writes the corresponding
native `/V` and `/AS` states without inventing a dataset binding. The bilingual
regression reads all nine options, fills options 2 and 9 through the public
CLI into a fresh PDF, and verifies all readbacks, widget states, and SQLite
integrity. It rejects the option-1 extra state before producing an output.
Opt-in PDF.js checks the
reviewed multi-selection 2/5/9 through the generic fill path in both languages.
The one-command user smoke workflow now also fills and reads back options 2 and
9 in both language editions. The candidates remain review-required. See
`cra_forms/generic_runtime.py`,
`cra_forms/xfa_runtime.py`, `tests/test_generic_intake.py`,
`tests/test_pdfjs_render.py::test_t1_5000_s3_line17906_multiselect_renders_selected_options`,
and `specs/testing-the-library.md`.

The same bilingual generic-intake regression now exercises line 17900's three
widgets, which mirror one scalar XFA selection. It fills option 3 and verifies
all three native checkbox `/V` and `/AS` states. Option 2 stays rejected because
its XFA state collides with an extra state on option 1; option 1 stays
review-only because its candidate is an enum. The focused Schedule 3 test
passes in English and French, and the Schedule 524 shared-checkbox regression
continues to pass.

### 2026-10-24: report per-PDF intake coverage gaps

`report-intake` now includes a deterministic `document_coverage` row for every
PDF, keyed by its SHA-256 and annotated with form/source/language metadata,
latest intake state, OCR page counts, English/French descriptions and
instructions, field candidate counts, missing types/descriptions/widget
bindings/geometry, every CRA source/landing-page reference, rule and
purpose-source counts, and explicit
`review_required` whole-document readiness. The mirrored JSON Schema validates
the new additive output. The CLI coverage regression verifies both a fully
discovered synthetic AcroForm field and a simulated incomplete candidate with
missing localization, binding, and geometry. The report continues to treat all
semantic candidates as review-required. See `cra_forms/intake_coverage.py`,
`tests/test_generic_intake.py`, and
`cra_forms/schemas/generic-intake-coverage-report.schema.json`.
The coverage regression also links one PDF hash to two different form/source
records and verifies both references survive in the artifact row.

The per-PDF inventory now also includes static-layout-only catalogs and merges
those SHA-addressed artifacts with generic intake rows when both pipelines have
run. It exposes the latest static extractor, candidate/pair-suggestion counts,
and review state alongside XFA/AcroForm candidates. Synthetic static-only and
real fillable-PDF helper regressions verify both paths. The bilingual standard-
print T1 helper test confirms its static-cell candidates remain visible in
artifact coverage even though the PDF has no generic interactive fields. The
static-only test invokes the public `report-intake` CLI and validates its JSON
output against the versioned contract.

### 2026-10-24: rerun the complete operator sample-form workflow

`tools/smoke-test-sample-forms.sh` passed against fresh bilingual catalogs for
T1, the T2 return, 37 T2 schedules, supporting slips, and reviewed T5007
read/fill. It verified values, localized descriptions, bounding boxes, and
SQLite integrity. Outputs are retained in
`build/manual-test/sample-forms.Dgs0tn4h` for direct inspection.

### 2026-10-24: roundtrip T2 Schedule 15 deferred income plans

The pinned bilingual T2 Schedule 15 PDFs now have a manifest-free generic
roundtrip for corporation identity, the first and eleventh plan rows, and
reconciliation amounts A–C. The regression verifies all 76 candidates per
language, selected bilingual descriptions, candidate types, unique widget
paths and page boxes, blank reads, fill/readback, and SQLite integrity. The
example requests are SHA-pinned, and both editions were added to the operator
smoke workflow. The updated full bilingual smoke workflow passed at
`build/manual-test/sample-forms.KTmfx3Kc`, including Schedule 15 and all
existing samples. The supplied amounts are test values; plan-code validation and
Schedule 1 calculations remain outside generic intake. See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule15_deferred_income_plan_roundtrip`,
`specs/examples/t2sch15-generic-fill.{en,fr}.json`, and
`specs/testing-the-library.md`.

### 2026-10-24: roundtrip T2 Schedule 17 credit-union deductions

The pinned Schedule 17 editions add a three-page bilingual E2E slice through
the generic intake path. It covers corporation identity, first and fifth rows
from repeated credit-union interest/borrowing/allocation tables, and
calculation inputs from pages two and three. The test verifies localized
descriptions, candidate types, unique widget paths and page boxes on all three
pages, blank reads, fill/readback, and SQLite integrity. All 93 English and 92
French candidates remain review-required; the provided values do not execute
tax calculations. Requests and the operator smoke workflow cover both
languages. The opt-in PDF.js regression independently rendered all 19 selected
fields across the three pages in both editions (2 passed). See
`tests/test_generic_runtime.py::test_manifest_free_t2_schedule17_credit_union_deductions_roundtrip`,
`specs/examples/t2sch17-generic-fill.{en,fr}.json`, and
`tests/test_pdfjs_render.py::test_manifest_free_t2_schedule17_three_page_fields_render_bilingually`,
and `specs/testing-the-library.md`.

The expanded full bilingual operator smoke workflow also passed after adding
Schedule 17, covering T1, T2, 39 indexed schedules, supporting slips, and
reviewed T5007 read/fill. It verified values, localized descriptions, boxes,
and SQLite integrity. Outputs are retained at
`build/manual-test/sample-forms.yoaqf4Ff` for direct inspection. This is a
repeatable sample set for exercising the library; whole-form automation and
tax-rule execution remain incomplete.

### 2026-10-24: align the README's manual-test coverage with the executable workflow

The README's smoke-test description had fallen behind the script and omitted
many of its T2 schedules. It now names the complete 39-schedule set and links
to the guide for using the same deterministic intake/read/fill path on a local
PDF. Revalidated `tests/test_local_pdf_helper.py` (4 passed), which exercises
the helper's real-PDF intake, description, fill, and readback behavior, as
well as the Schedule 17 bilingual roundtrip (2 passed). The generic candidates
remain review-required; a successful structural roundtrip does not establish
complete semantic mappings for arbitrary CRA forms.

### 2026-10-24: verify real English and French CRA OCR end to end

The real raster-page OCR regression now covers both English and French T1
editions. It rasterizes a pinned CRA page, runs actual Tesseract recognition,
and verifies the localized title, OCR spans and their bounding boxes in
SQLite, result-schema validity, and database integrity. The test's OCR cases
are opt-in because Tesseract is an operating-system dependency; for this run,
the binary, English/French trained data, and runtime libraries were unpacked
under `/tmp/cra-tesseract` rather than installed system-wide. Both actual OCR
cases pass (2 passed), and with `CRA_REAL_PDF_OCR=1` the complete generic
intake suite passes all 42 tests. Updated `specs/generic-pdf-intake.md` with
the actual bilingual integration coverage and opt-in behavior.

The opt-in gate now skips only when the environment flag is unset. If a caller
sets `CRA_REAL_PDF_OCR=1`, the regression explicitly requires the Tesseract
executable and both `eng`/`fra` trained data, returning a clear prerequisite
failure rather than a misleading skipped test. The bilingual real-OCR cases
still pass (2 passed) with the temporary local Tesseract setup.

### 2026-10-24: add Schedule 444 to the runnable bilingual sample set

The manifest-free Schedule 444 end-to-end test already proved bilingual CRA
index selection, PDF-hash-pinned requests, localized identity fields, blank
read, fill/readback, and SQLite integrity, but users could not exercise this
form from the one-command smoke workflow. Added both Schedule 444 PDFs and
requests to the workflow, including explicit identity readback checks and
SQLite integrity checks. The focused real-PDF regression passes in both
languages (2 passed); shell syntax passes. Updated README and testing guide to
report 40 indexed schedules. Generic candidates remain review-required.
The entire expanded bilingual smoke workflow then passed at
`build/manual-test/sample-forms.cdPfQqOM`; Schedule 444's two stored readbacks,
widget boxes, SQLite integrity, and foreign-key checks were independently
rechecked from those retained artifacts.

### 2026-10-24: roundtrip T2 Schedule 502 through three-page generic intake

Schedule 502 now has a bilingual CRA-index-driven, manifest-free CLI regression
covering 72 localized candidates and all 52 uniquely bound inputs from all
three pages. It checks the landing-page purpose, printed line
references, value-type candidates, review status, unique widget paths, page
boxes, blank reads, exact fill/readback, and SQLite integrity. Hash-pinned
Requests are in `specs/examples/t2sch502-generic-fill.{en,fr}.json`. Independent
PDF.js rendering confirms all 52 inputs are visible in both languages (2
passed). The tax year-end is classified as a date, accepted as ISO
`YYYY-MM-DD`, stored in the PDF's compact `YYYYMMDD` XFA mask, and normalized
back to ISO on read. The full operator smoke workflow passed with Schedule 502 at
`build/manual-test/sample-forms.EW5l2vJ6`; the two readbacks, page coverage, and
SQLite integrity/foreign keys were verified from the retained artifacts. The
README and operator guide now list 41 indexed T2 schedules. The numeric values
are synthetic; Schedule 502's Ontario credit calculation is not executed.
The unfiltered runtime read also accounts for every candidate: it returns all
72 IDs, with 52 readable fields and 20 explicitly unsupported notes or
unbound controls, and marks the overall result partial rather than silently
omitting those controls. The test asserts exact equality among requested,
written, and unfiltered readback values for all 52 mapped candidates.

### 2026-10-25: normalize compact XFA dates at the generic API boundary

Generic date candidates now use ISO `YYYY-MM-DD` as their request and read
format. For CRA XFA fields whose source mask is `text{99999999}`, fill stores
`YYYYMMDD` and read converts it back to ISO; dashed source masks retain their
ISO storage. Candidate descriptions now include `format_picture`, so callers
can inspect the source mask used by the conversion. The date inference covers
the bilingual tax-year-end labels, and Schedule 6/13 sample requests were
updated from ambiguous eight-digit strings to ISO dates. Schedule 349's
bilingual type checks and the sample verifier were updated to reflect the
normalized date type.

The Schedule 6, 13, 349/350, and 502 generic CLI roundtrips pass (10 cases),
including exact readback and SQLite checks. Independent PDF.js rendering passes
for all selected Schedule 6 and 502 fields in both languages (4 cases); this
also confirms compact dates display completely. The full intake suite passes
(41 passed, 2 optional OCR cases skipped). A full sample-form run generated all
retained artifacts under `build/manual-test/sample-forms.eQnruKzw`; its initial
final verifier exposed stale date expectations, which were corrected and then
rechecked successfully against those retained outputs.

### 2026-10-25: align compact date typing across English and French XFA labels

A corpus check found tax-year-end fields that were typed as dates in one
language but text in the other. The label cues now handle “Taxation year end,”
“Tax year end,” French “Fin d'année,” and plural “Années,” while still
requiring the compact eight-digit mask and year/month/day label evidence. This
keeps ambiguous account-number text as text. The bilingual Schedule 11, 14,
15, 29, 341, and 366 roundtrip suite passes all 12 cases, and unit tests cover
the English/French wording variants and the account-number negative case.

### 2026-10-25: report fill outcomes for every catalog field

The T2 fill result now accounts for all catalog fields returned by an
unfiltered read: written and omitted fields, read-only and unsupported subsets,
and excluded controls. Validation failures that identify supplied field IDs
return the rejected or unknown IDs in the CLI error envelope. The success and
error JSON schemas define these inventories, and bilingual end-to-end tests
reconcile them against the blank PDF's complete field inventory and verify
unknown-field rejection leaves no output file. Focused CLI tests pass (4
passed). Tax rules and appearance verification remain separate unresolved
capabilities.

### 2026-10-25: preserve field accounting in package outputs

`fill-package` now carries each generated document's field inventory through
from the shared PDF fill engine. Its result schema requires written, omitted,
rejected, unknown, read-only, unsupported, and excluded-control IDs for every
generated return or schedule. Bilingual T1/T2 package tests and the CLI schema
test assert the inventory is retained and consistent with written values.

### 2026-10-25: pin fill outputs to template and mapping fingerprints

Direct XFA, reviewed static-cell, and package fill reports now include the
exact source PDF SHA-256 and a deterministic mapping SHA-256 over the selected
edition's normalized fields, localized bindings, XFA/static source fields,
options, widgets, and page geometry. The direct report also hashes the
generated PDF. Tests compare the reported hashes to actual template/output
bytes and prove that changing a mapping version or review status changes the
mapping fingerprint. This verification also exposed an outdated 5000-R static
test expectation: current bilingual extraction infers line 10130 as decimal in
both languages. The test now checks that evidence while keeping the mapping
review-required; the full two-file static suite passes after the correction.

### 2026-10-25: report or reject signed PDF fill inputs

All catalog, reviewed-static, and generic intake fill adapters now inspect PDF
signature state before writing. A populated signature field or DocMDP
certification is rejected with the stable `SIGNED_PDF_UNSUPPORTED` error and
signature evidence. CRA Reader Extensions `/UR` and `/UR3` signatures are
reported in successful output as an explicit invalidation policy, since these
are present on otherwise fillable CRA templates and are lost when the PDF is
rewritten. Empty signature placeholders remain fillable. Tests cover detection,
no-output rejection, machine-readable errors, and real signed/unsigned CRA
fixtures. The complete `tools/smoke-test-sample-forms.sh` workflow then passed
across its bilingual T1/T2 returns, supporting slips, and 41 T2 schedules, with
value/readback, description, bounding-box, and SQLite integrity gates. Its
retained artifacts are in `build/manual-test/sample-forms.ze9v2QfC/`; the T2
report explicitly records its `/UR3` invalidation policy.

### 2026-10-25: expose signature capability during generic PDF intake

The manifest-free `intake-pdf` route now records signature status and evidence
in SQLite, its CLI result, and `describe-intake`, so users can see whether a
PDF carries CRA Reader Extensions or a document signature before choosing a
fill operation. Existing intake catalogs migrate with `not_assessed` defaults;
new ingests classify the PDF from its signature dictionaries. The result
schemas are updated in both package and specification copies. Tests cover the
legacy migration, unsigned generated forms, and the real T2 `/UR3` template.
A separate signature-policy version participates in intake cache freshness, so
previously processed PDFs lacking signature assessment are queued for replay
without changing the version of unrelated extraction methods.
An offline hash-pinned harvest regression removes that policy version from a
successful prior run and confirms the harvester reprocesses the PDF and stores
fresh signature metadata before declaring the artifact current.
`report-intake` now includes aggregate signature-status counts and per-artifact
signature evidence; its packaged/specification schema copies validate and the
coverage regression checks unsigned and real T2 `/UR3` results.
The indexed-form summary also counts entries whose latest intake run used the
active signature-policy version. An offline harvester regression verifies this
count drops when a prior run loses that version and returns to current after
replay.
Per-artifact coverage now exposes the same freshness decision for indexed and
locally supplied PDFs; the test checks it before and after an offline
hash-pinned replay.

### 2026-10-26: rerun the operator sample-form workflow

Reran `tools/smoke-test-sample-forms.sh` against the current worktree. The
bilingual workflow passed for T1, T2201, T2202, T3, T4, T4A, T4E, T4FHSA,
T4RIF, T4RSP, T5, T5008, T1 Schedule 3, the T2 return, 41 T2 schedules, and
T5007 generic/reviewed fill-readback paths. Its value, localized description,
bounding-box, and SQLite integrity checks passed. The run generated 674
artifacts under `build/manual-test/sample-forms.Khe1zog0`, including fresh
SQLite catalogs, descriptions, filled PDFs, and readbacks. This verifies the
documented local test workflow remains runnable; semantic mapping coverage is
still limited to the tested fields and rules remain a separate capability.

### 2026-10-26: generic bilingual intake roundtrip for T2 Schedule 308

Added a public-CLI regression for T2 Schedule 308, a bilingual indexed form
outside the operator sample set and without a reviewed semantic manifest. The
test selects its pinned English/French PDFs through the CRA-index harvester,
extracts and validates 46 localized XFA candidates per language, confirms the
corporation-name type, localized description, review status, and widget box,
then reads blank, fills, and reads back the value. It also ingests each filled
PDF into a fresh SQLite catalog and recovers the value using the new file hash,
with SQLite and foreign-key integrity checks. LLM credentials are removed.
Validation: `uv run --active pytest -q tests/test_generic_runtime.py -k
t2_schedule308_unseen_form_roundtrip` (2 passed). This adds evidence that the
generic path extends to a form beyond the curated operator smoke list; the
remaining candidates are still review-required and no tax calculation is
claimed.

### 2026-10-26: generic fill/readback on real standard-print T1 PDFs

Added a bilingual public-CLI regression for the 2025 standard-print 5000-R
PDFs, which contain no AcroForm or XFA fields. Generic intake discovers 277
English and 273 French static-cell candidates; the test selects the localized
tax-professional-name cell directly from its candidate description and
geometry, reads it blank, fills it using the generic candidate-ID API, and
checks exact PDF text readback and SQLite integrity. It also independently
renders the candidate rectangle and confirms that writing the value changes
the PDF pixels. The cell remains review-required and unwritable as a semantic
mapping; explicit operator input to the geometry-only overlay is supported.
Validation: `uv run --active pytest -q tests/test_generic_runtime.py -k
real_t1_standard_print_static_candidate_cli_roundtrip` (2 passed in 72.11s).
The operator guide now includes the command. Tax-rule validation is not
claimed.

### 2026-10-26: type French first-name cells and refresh the full v13 corpus

A real 2025 standard-print T1 exposed a bilingual typing gap: the English
`First name` cell was a text candidate, but French `Prénom` was `unknown`.
Added the accented and unaccented French label cue, bumped the static-layout
extractor version to v13 so cached v12 candidates are not treated as current,
and added both a synthetic unit case and a real bilingual regression. The
combined targeted run passes (3 tests). The first offline v13 batch passed
the harvest schema with 100 current PDF intakes, 6,427 static-cell candidates,
and zero deferred rows. To avoid reopening every PDF for a label-type-only
change, added the guarded `reclassify-static-layout-types` command. It copies
hash-pinned v12 label/geometry reports, recalculates type guesses, persists
v13 rows, updates index freshness, and preserves prior versions and
review-required state. A regression verifies geometry preservation,
index-version updates, and idempotent replay. Full-corpus execution
reclassified 2,377 reports, reusing 127,722 candidate records and changing 70
type guesses; the original 100 batch-one v13 reports were retained. All 2,477
unique PDFs and 2,480 indexed PDF entries are now current at v13, with 54
terminal no-PDF entries and zero pending refreshes. The full structural report
at `specs/evidence/cra-index-intake-v13-structural-report.json` passes its
schema and records 134,149 candidates / 6,918 identifier-cell suggestions in
the current v13 runs. The migration summary is retained at
`build/cra-index-static-v13-reclassification.json`. The aggregate includes
historical versions, which are retained for audit. SQLite `PRAGMA quick_check` returns `ok`, and
`PRAGMA foreign_key_check` returns zero violations. A database comparison on
a pinned T1 PDF confirms the French `Prénom` candidate remains `unknown` in
the historical v12 row and is `text` in the v13 row. The full static-discovery
module passes (24 tests), including the migration/idempotency regression.

### 2026-10-26: batch indexed bilingual XFA pairing

Added `suggest-bilingual-xfa-index-pairs` to build persisted review-only XFA
pair reports from indexed English/French intake rows by CRA form ID. It requires
an explicit form list or bounded limit, skips missing/ambiguous/non-XFA pairs,
and recognizes already-current reports for idempotent replay. Pair evidence
remains `review_required`; it does not create semantic mappings. The
`report-intake` output and both schema copies now report persisted pair-run,
form, and candidate counts, pairing outcomes, review status, and asserted
semantic-equivalence count separately from semantic proposals. Regression on
the pinned T2SCH308 PDFs verifies 50 pair records, 38 exact path matches,
review-only persistence, repeat-run idempotency, and the coverage report.
Validation: `uv run pytest -q
tests/test_generic_runtime.py::test_indexed_bilingual_xfa_pairing_is_persisted_and_idempotent`
(1 passed). This brings pairing to a form-index-driven batch operation; the
candidate relationships still require reviewer decisions before they become
normalized bilingual fields.

The broader `tests/test_bilingual_xfa_pairs.py tests/test_generic_intake.py`
run initially had 66 passes, 2 skips, and 4 failures caused by stale pinned
expectations: current T2/Schedule 1 extraction reports 216/127 exact path
matches, two line-001 business-number occurrences are now draft candidates,
and Schedule 1 includes a date candidate. Updated those assertions and the
roundtrip value fixture. The focused real-T2 pair and Schedule 1 bilingual
roundtrip rerun passes (4 tests across both languages); the Schedule 49
proposal persistence and empty/populated coverage checks pass (2 tests).
Packaged schemas validate, the coverage schema copies match, and Python
compileall succeeds. The broad modules were not rerun in full after correcting
the four stale expectations.

### 2026-10-26: replay bilingual XFA pairing across the indexed catalog

The full index contains 1,240 CRA form IDs with one English and one French
artifact; 1,192 resolve to XFA on both sides. Ran the bounded batch command
across all 1,240 IDs. It persisted 1,191 bilingual pair reports with 150,361
candidate relationships; 48 first-run outcomes were non-XFA and one form,
T5013, exposed that the same French-labeled PDF hash was indexed for both
languages. The first-run result is retained as
`cra-index-bilingual-xfa-pairing-v1-initial.json`. Added the explicit
`shared_pdf_across_languages` status and a regression proving the batch does
not pair a shared artifact to itself. A full idempotent replay now reports
1,191 already-current reports, 46 non-XFA forms, and three shared-artifact
forms, with no pairing failures; its validated output is
`cra-index-bilingual-xfa-pairing-v1-replay.json`. The refreshed
`report-intake` evidence validates against the coverage schema and records
1,191 pair runs, 150,361 pair records, all `review_required`, and zero asserted
semantic equivalences. SQLite `quick_check` returned `ok` and the foreign-key
check returned zero violations after the catalog-wide persistence. The two
batch CLI regressions pass, including repeat-run idempotency and shared-PDF
handling. This extends structural bilingual pairing to the current indexed
catalog; semantic decisions and tax rules still require separate work.
Within the current T1/T2 form-ID families, 144 T1 and 289 T2 forms now have
persisted pair reports, covering 20,436 and 42,671 candidate relationships,
respectively. All remain review-required structural evidence.

### 2026-10-26: draft bilingual mappings from indexed pair reports

Added `draft-bilingual-xfa-index-mappings` as the next reproducible stage after
index intake and bilingual structural pairing. It rebuilds each persisted pair
report from SQLite, checks its stored canonical report hash, drafts localized
field identities and unresolved relationships, writes one draft JSON per form,
and persists source-hash-pinned proposal/localization rows. Callers can provide
known edition IDs through a form-ID map; otherwise the pipeline derives a
stable provisional ID from the form ID and both PDF hashes. It does not create
applicable mappings or claim semantic approval. The Schedule 308 integration
regression exercises the complete index-harvest → pairing → draft → SQLite
path and validates both output schemas. Source-inferred identifier types are
revalidated against their stored XFA value-type method; bilingual label-based
refinements require matching English/French identifier wording.

Ran the batch on all 433 indexed T1/T2 bilingual XFA pairs. It persisted 433
drafts containing 21,222 bilingual field proposals (42,444 localized rows)
and retained 41,885 unresolved pair candidates for review. Every draft passes
the mapping-draft schema; the batch summary and refreshed `report-intake`
coverage pass their schemas. `report-intake` counts 433 review-required sets,
zero applicable sets, and zero semantically created mappings. SQLite
`quick_check` returns `ok` with zero foreign-key violations. Evidence is
`specs/evidence/cra-index-t1-t2-xfa-mapping-draft-batch-v1.json` and
`specs/evidence/cra-index-intake-v13-t1-t2-mapping-coverage-report.json`;
per-form drafts are under `build/cra-index-xfa-mapping-drafts-t1-t2-v1/`.

### 2026-10-26: pair extracted PDF rules across English and French

Added `suggest-bilingual-pdf-rule-pairs` as a deterministic next stage for
localized rule text. It pairs only when the rule kind and complete printed
line/box reference signature match and that signature occurs once per
language. The pair and original localized texts are stored against both PDF
hashes in SQLite; each result remains `review_required` / `text_only`, and
semantic equivalence is explicitly false. Unreferenced and ambiguous rules
remain unmatched. A synthetic test covers unique matches, duplicate-signature
ambiguity, missing references, persistence, repeat-run idempotency, language
guardrails, and the JSON Schema. Against the indexed bilingual T2 return, the
command paired 16 of 39 English and 38 French rule candidates; one common
signature was ambiguous. The validated report is
`specs/evidence/t2-bilingual-pdf-rule-pairs-v1.json`. Rule logic is still not
executable.

Extended the rule pairing command to `suggest-bilingual-pdf-rule-index-pairs`
for bounded or explicitly selected sets of CRA form IDs, with `--form-prefix`
for T1/T2 family batches. It opens the SQLite catalog once, reports missing or
ambiguous language PDFs without silently selecting among them, and persists
unique-signature suggestions with their two source hashes. The indexed T1/T2
run selected 457 form IDs (152 T1 and 305 T2), found a unique English/French
PDF pair for every ID, and persisted 942 rule pairs spanning 248 forms. All
remain `review_required` and `text_only`; no semantic equivalence or executable
tax logic is claimed. Synthetic tests cover selected batch IDs, missing
language artifacts, schema validation, and persistence. The batch output
passes its schema and is retained at
`specs/evidence/cra-index-t1-t2-bilingual-pdf-rule-pairs-v1.json`.

The localized rule pair output also carries each candidate's combined bounding
box and all contributing positioned text spans, including extraction method,
exact span text, page/span indexes, and coordinate-space declaration. The same
942-pair T1/T2 replay validates against the updated output schema, and all 942
pairs have source-span evidence for both languages. This makes paired rule
text traceable to its PDF location without converting it into executable
logic.

Each localized rule now also includes its extracted printed-reference rows and
the same-language field candidates matched to each identifier. The candidates
carry localized descriptions, type and source-binding evidence, match method,
and unresolved review status. Of the 942 bilingual rule pairs, 610 have field
match candidates in both languages; the batch preserves 1,723 English and
1,760 French candidate links without selecting targets. The pair and batch
schemas require this evidence, and the refreshed T2 and T1/T2 reports validate.

The localized records also preserve extracted amount-letter phrases, their
same-language field-match candidates, and source-to-destination relation
suggestions between printed references or amount phrases. These edges retain
the extractor method and stay review-required/unresolved. The selected T1/T2
pair reports contain 417 reference-to-reference links and two
reference-to-phrase links, keeping text, geometry, field candidates, and
relation evidence together for agent-side review.

### 2026-10-26: preserve grouped references and roles in bilingual rule pairing

The initial signature flattened a rule's identifiers, which could equate a
single grouped mention with multiple separate mentions and ignored whether a
reference was classified as a source or destination. Version 2 now matches the
ordered identifier group, printed kind, relation (`single`/`list`/`range`),
reference role, and rule kind. The new SQLite table preserves the earlier
version-1 rows rather than overwriting them. The T1/T2 replay now produces 790
pairs across 242 forms (251 T1 and 539 T2), down from 942 under the looser key;
all candidates remain review-required and no semantic equivalence is asserted.
The v2 output schemas validate all 457 selected form reports. A regression
proves that a role mismatch prevents pairing. Evidence is
`specs/evidence/cra-index-t1-t2-bilingual-pdf-rule-pairs-v2.json` and
`specs/evidence/t2-bilingual-pdf-rule-pairs-v2.json`.

`report-intake` now reports rule-pair persistence separately from XFA field
pairs and mapping drafts. It distinguishes the 942 historical v1 records from
the 790 current role/group-aware v2 records, counts the 242 form IDs with
current pairs, and groups pair counts by form, review status, and logic status.
The synthetic regression checks empty and populated reports. The refreshed
full-catalog report passes the coverage schema and records all 790 v2 pairs as
`review_required` / `text_only`, with zero foreign-key errors in the pair table.
Evidence: `specs/evidence/cra-index-intake-v13-t1-t2-mapping-coverage-report.json`.
Verification after this reporting change: `tests/test_generic_intake.py` passes
all 55 tests with two opt-in skips, and
`tests/test_generic_runtime.py::test_indexed_bilingual_xfa_pairing_is_persisted_and_idempotent`
passes its CLI, SQLite, and report-schema regression.

### 2026-10-26: record explicit bilingual rule-pair review decisions

Added `review-bilingual-pdf-rule-pairs` for hash-pinned reviewer JSON. It
requires a persisted v2 pair and records `confirmed_equivalent`,
`not_equivalent`, or `defer` as an append-only event. Canonical decision hashes
make exact replays idempotent while preserving later disagreement as a second
event. Unknown pairs reject the complete input transaction. Decisions remain
`text_only` and `applicable_to_ingest=false`; no rule target is promoted and no
tax logic executes. Synthetic tests cover output schema, replay, disagreement,
atomic rejection, and the public CLI. The operator workflow is documented in
`specs/bilingual-pdf-rule-review.md`. `report-intake` now counts persisted
review events separately from v2 pair candidates by decision and form, and
reports unreviewed pairs and pairs with conflicting equivalence decisions
without choosing a winner. The focused bilingual-rule suite passes all eight
tests, including a public CLI invocation; the generic coverage regression
passes. The refreshed
full-catalog report validates and currently records zero review events because
no decisions have been supplied, while retaining 942 historical v1 and 790
current v2 pair records across 242 forms.

### 2026-10-26: verify current T1/T2 input-output and appearance slices

Ran the documented bilingual public-CLI tests for the complete currently
mapped writable T1 and T2 return slices: four cases pass, covering 256 T1 and
317 T2 fields per language with exact readback. Ran the independent PDF.js
appearance matrix for those same four language/return cases; all four pass
when Chromium uses the already-downloaded user-space libraries at
`/tmp/cra-pdfjs-libs/usr/lib/x86_64-linux-gnu`. Without that library path,
Chromium fails to launch because the host lacks `libatk-1.0.so.0`.

Also exercised the operator workflow directly against pinned PDFs. The English
T1 generic intake → description → fill → readback sequence returned the
synthetic first name, last name, province, and line 10100 amount exactly; its
fresh SQLite catalog and PDF are under
`build/manual-test/t1-e2e.hAQuWOzM/`. A separate English T2 local-PDF intake
produced 382 XFA field candidates and 39 PDF rule-text candidates, all still
review-required. These are scoped, no-LLM input/output checks, not complete
form coverage or tax-rule validation.

### 2026-10-26: add one-command local PDF roundtrip

Added `tools/roundtrip-local-pdf.sh` for the inspect → intake → fill →
independent readback loop. It accepts caller-selected review-required
candidate IDs and string values, computes the exact source hash, creates a
fresh SQLite intake, and keeps the PDF and machine-readable reports together
under `build/manual-test/`. It verifies both the writer readback and a separate
`read-intake` result against the supplied values; unsupported or ambiguous
candidates fail without promoting mappings. The T1 bilingual regression
passes for English and French (2 tests); it also exposed and preserves the
French province choice value `1` versus English `BC`. The same helper now also
roundtrips T2 printed line 001's nine-digit business-number candidate in a
fresh SQLite catalog (1 test), keeping its localized printed reference and
description in the intake report. The operator workflow is documented in
README and `specs/testing-the-library.md`, with a pinned English T1 request
example. This makes the generic I/O loop easier to try; it does not infer
candidate IDs or implement tax validation.

The documented `tools/smoke-test-sample-forms.sh` workflow then completed
across bilingual T1, T2, T1 Schedule 3, 12 supporting-slip types, 40 indexed
T2 schedule types, and generic/reviewed T5007 paths. Its value, localized
description, bounding-box, readback, and SQLite checks passed. The retained
run directory `build/manual-test/sample-forms.bpgs4aZi/` contains 674 files,
including 116 SQLite catalogs and 442 JSON reports; an independent pass over
all 116 databases found `PRAGMA quick_check = ok` and zero foreign-key
violations. This is broad sampled coverage, not every indexed form or every
field.

### 2026-10-26: roundtrip directly from an official CRA PDF URL

Extended `tools/roundtrip-local-pdf.sh` to accept either a local PDF or an
HTTPS direct-PDF URL on `canada.ca` / `cra-arc.gc.ca`. URL input goes through
the existing `intake-pdf --url` fetch/cache path; the helper reads the returned
artifact hash, uses the content-addressed downloaded PDF for fill, and pins
the request and readback to that hash. A non-CRA URL is rejected before output
directories or network requests are created. The T2 line-001 end-to-end test
uses a locally seeded, hash-verified official URL cache entry, proving the URL
path without relying on live network availability. The helper tests cover:
bilingual T1 local-PDF roundtrips, T2 official-URL roundtrip, non-CRA URL
rejection, and standard-print T1 static-cell fill/readback. The static-cell
case keeps the candidate `writable=false` while the explicit geometry overlay
roundtrip returns the supplied text; the fresh SQLite catalog passes integrity
and foreign-key checks. A synthetic no-manifest native AcroForm widget also
roundtrips through the same helper and preserves its localized candidate label
and review-required status. The complete six-test helper module passes. These
checks cover the XFA, native AcroForm, and static-cell writers; they do not
claim every PDF structure or every CRA field. The run preserves review-required
status and performs no tax-rule validation.

Added a deterministic bilingual T1/T2 real-form regression for the full
landing-page-to-I/O path. It replays hash-pinned official landing-page HTML
and fillable PDFs without network access or LLM credentials, automatically
selects the matching localized PDF, stores localized title and purpose with
each intake in a fresh SQLite catalog, then fills a field through the public
CLI and reads it back from the generated PDF. The assertions cover exact
bilingual candidate descriptions, widget bounding boxes and coordinate space,
the source hash for landing-page purpose evidence, and the JSON Schemas for
the intake, description, fill request, fill result, and readback. It also
checks a localized PDF instruction and its page/span geometry in every case;
rule candidates remain `review_required` / `text_only`. Offline replay reuses
the pinned evidence without network access or duplicate rows. All four
return/language cases pass, with database integrity and foreign keys checked
for each. This proves the source-to-fill path for these pinned T1/T2 editions;
it does not establish whole-form semantic mappings or tax-rule validation.

### 2026-10-26: verify real bilingual CRA raster OCR

Ran the optional real-engine OCR integration for both English and French.
Tesseract 5.3.4 plus `eng`/`fra` trained data were unpacked under `/tmp` and
exposed through command-local `PATH`, `LD_LIBRARY_PATH`, and
`TESSDATA_PREFIX`; no system packages were installed. The test rasterizes page
one of the pinned Ontario T1 return into an image-only PDF, then verifies
recognized localized form text, persisted OCR spans with in-page bounding
boxes, the generic-intake JSON Schema, and SQLite integrity/foreign keys.
`tests/test_generic_intake.py::test_real_cra_t1_raster_page_ocr_persists_text_and_geometry`
passes in both languages (2 tests). This validates OCR on source CRA content
after rasterization, not handwriting recognition or all scanned-form layouts.

### 2026-10-26: verify landing-page fills in PDF.js

Extended the bilingual T1/T2 landing-page integration to optionally render the
exact filled PDF with Mozilla PDF.js. With `CRA_PDFJS_RENDER=1` and the
temporary Chromium library path, all four form/language cases pass the
independent visible-value check in addition to CLI readback and offline
replay. The opt-in test checks the machine-readable renderer report and
captures a screenshot in its temporary test directory. Setup and invocation
are documented in
`specs/testing-the-library.md`. This confirms visible output for the tested
identity fields; it does not verify every writable field or Adobe Reader
behavior. The French T2 case now omits both `--form-id` and `--language`:
the intake derives the language from the official URL and creates its stable
URL-hash form identity. That case passes both default source-to-fill/replay and
the opt-in PDF.js visibility check. The full landing-page/index-harvest
regression module also passes with 30 tests, including hash-pinned cache
replay, the bilingual T1/T2 source-to-fill cases, and failure handling.

### 2026-10-26: run generic T2 page intake against CRA live

Ran `intake-cra-page` against the live official English T2 landing page with no
form ID or language supplied and no LLM credentials. It inferred English,
created `CRA-PAGE-af71e96f17dbd8a0` from the URL, selected the current
`t2-fill-26e.pdf`, and stored its SHA-256
`0b242d7ea6f05b532dcb6718d8a7946981b212aa598b679064171a02ba94aaa1`. The
fresh generic intake contains the page title and purpose, 382 field
candidates, and 39 text-only PDF rule candidates. A candidate for line 002 was
filled and read back exactly as `Live intake test corporation` from the
generated PDF using the same SQLite database. `PRAGMA quick_check` is `ok`,
there are no foreign-key violations, and the catalog contains one document.
An immediate `--offline` page replay reproduced both source hashes, reused the
existing intake, and kept one document/discovery row. Artifacts are under
`build/manual-test/live-t2-page-2026-10-26/`. This verifies the live generic
intake, field-I/O, and replay path for the current T2 edition, not a semantic
approval of its remaining candidates or tax-rule execution.

### 2026-10-26: run the one-command helper from a CRA landing page

Extended `tools/roundtrip-local-pdf.sh` to accept an official CRA landing-page
URL as well as a local PDF or direct PDF URL. The helper delegates discovery
and hash-pinned intake to `intake-cra-page`, then uses its selected PDF for
description, fill, and independent readback. Positional form ID and language
remain optional when the URL identifies them. Added a deterministic routing
test using a fake CLI, and documented local, direct-PDF, and landing-page
invocation in the README and test guide. The complete helper test module passes
seven tests. A live run against the official T2 2026 landing page selected
`t2-fill-26e.pdf`, filled and read back a requested field, and emitted the
SQLite database and all intermediate artifacts under
`build/manual-test/live-t2-page-helper-2026-10-26/`. The live artifact reports
semantic mapping as review-required and tax validation as not implemented;
this makes the pipeline usable for real-form experiments without implying
that heuristic candidates are already approved mappings.

### 2026-10-26: verify the published pipeline from a cache-free checkout

Created a detached worktree from the published `main` commit with no generated
`build/` directory or `data/artifacts/` cache. This exposed two regression
tests that had referred to locally generated inputs: the bilingual T1259
roundtrip expected downloaded PDFs under the artifact cache, and one
tree-ingest test expected a PDF.js geometry report under `build/`. Moved those
small inputs into `tests/fixtures/` and changed both tests to use the fixtures.
From the cache-free checkout, the bilingual T2 catalog-backed CLI fill/read
test, bilingual T1259 generic fill/read test, and PDF.js geometry replay test
pass (5 parametrized cases). The complete local-PDF roundtrip helper suite also
passes there (7 tests), covering local T1 PDFs, direct CRA PDF URL cache,
landing-page routing, native AcroForm and static-cell adapters. No generated
catalog or downloaded-artifact corpus is needed for these checks.

### 2026-10-26: run the one-command helper against live bilingual T1 pages

Ran `tools/roundtrip-local-pdf.sh` with only the official English and French
5000-R landing-page URLs and synthetic value requests; neither form IDs nor
language overrides were needed. Intake inferred each language, captured its
localized title and purpose, and selected the official 2025
`5000-r-fill-25e.pdf` / `5000-r-fill-25f.pdf` URLs. Each edition produced 295
review-required candidates. The helper filled `xfa:00001` and independently
read back the exact English and French synthetic taxpayer names. The English
PDF SHA-256 is `7ae0da92bce93773648c3ff52da87e2d37b4aab467503cf9d99ef0034239c591`;
the French hash is `092d796526721bf29c30c8c0c9dd7f6a9c01d37f46878d6d59f5a2babf240992`.
Both SQLite databases pass `quick_check` and have no foreign-key violations.
Artifacts are under `build/manual-test/live-t1-page-helper-2026-10-26/` and
`build/manual-test/live-t1-fr-page-helper-2026-10-26/`. This complements the
live T2 landing-page helper run and demonstrates the same operator path across
both return families and both languages; it does not approve candidates or
implement tax validation.

The pinned T1/T2 landing-page integration now omits `form_id` on both T1
editions as well as the French T2 case. It asserts language inference and the
stable URL-derived `CRA-PAGE-<sha256-prefix>` identity, then covers localized
purpose/rule evidence, JSON contracts, fill, independent readback, and offline
replay. The four cases pass. README and the testing guide show English and
French T1 plus T2 landing-page examples.

### 2026-10-26: persist a reviewable CRA form-number candidate from page URLs

Generic page intake previously used a URL-hash key when `--form-id` was
omitted, while the likely printed form number was only implicit in the URL
slug. Added a conservative official-URL parser for form-like slugs such as
`5000-r`, `t2sch1`, and `rc151`. It emits a normalized candidate with method,
landing-page URL, landing-page SHA-256, and `review_required` status. SQLite
stores the candidate separately from the stable intake key, and both the
`intake-cra-page` result and `describe-intake` landing evidence expose it.
Non-form-like paths and non-CRA hosts produce no candidate; the slug never
becomes an approved identifier.

The `intake_discoveries` migration adds candidate and method columns and
backfills them from already stored landing URLs. This does not invalidate the
page-text extractor or require a corpus refetch. An offline replay against the
previously captured live T1 English catalog populated `5000-R`, reused the
PDF intake, and retained clean SQLite integrity and foreign keys. The four
bilingual T1/T2 page-to-fill regressions assert candidates and provenance;
legacy-table migration, URL allowlist/pattern cases, and indexed offline
backfill are covered too. The complete `tests/test_harvest_index.py` module
passes (37 tests).

### 2026-10-26: cover segmented CRA identifiers in landing-page slugs

The first URL-slug pattern missed nine official form IDs whose slugs use
letter/digit segments such as `AGR-1`, `DST-T183`, and `UHT-2900`. Expanded the
conservative pattern for those code-like forms and bumped the evidence method
to `cra_landing_url_slug_v2`; generic prose slugs and non-CRA hosts still do not
produce candidates. The existing SQLite migration recomputes candidates from
stored landing URLs, so this change requires no PDF or page refetch.

Evaluating the v2 parser over the 2,534 English/French landing URLs stored for
the pinned CRA index snapshot yields a candidate for all 2,534 rows, with 2,534
exact normalized matches to the inventory form IDs and zero mismatches. The
focused parser and migration cases pass (18 tests), and the public
manifest-free CLI intake pipeline passes (1 test), checking output-schema
validation and SQLite persistence. This measures only URL-based identifier
candidate coverage against that snapshot; the values remain `review_required`
and it does not establish PDF availability or semantic field mappings.

### 2026-10-26: preserve dependency order when replaying extracted PDFs

A full offline refresh of the generated index catalog exposed a re-ingestion
failure: as stale PDF snapshots were regenerated, `discovery_failed` rows grew
from 21 to 71, with SQLite reporting foreign-key failures. The command was
interrupted, then its already-submitted worker tasks drained before exit. A
read-only query found 2,409 `intake_complete`, 54 `no_pdf_link`, and 71
`discovery_failed` rows; all 71 failures have pinned PDFs. Raw candidate
replacement had not first removed derived bilingual
rule pairs/reviews, semantic proposal drafts, and bilingual XFA pairs that
reference those candidates. Re-ingestion now invalidates those dependent rows
in child-to-parent order before replacing the raw snapshot. A regression builds
all four derived layers and re-ingests the same PDF; it passes with no foreign
key violations. The focused refresh, failed-refresh rollback, and OCR-upgrade
tests pass (3 tests). The public offline harvest regression now also seeds
these derived rows before forcing a stale extraction; the replay succeeds,
removes the stale rows, and passes its foreign-key check. The interrupted full
catalog replay still needs to be re-run before claiming refreshed corpus
coverage.


### 2026-10-26: rerun the expanded local multi-form smoke suite

Ran the checked-in `tools/smoke-test-sample-forms.sh` from the current checkout.
The offline, no-LLM smoke covered bilingual T1, T2201, T2202, T3, T4, T4A,
T4E, T4FHSA, T4RIF, T4RSP, T5, T5008, T1 Schedule 3, T2, T2 Schedules
6, 9, 11, 13, 14, 15, 16, 17, 19, 22, 29, 44, 49, 101, 301, 302, 303,
306, 340, 341, 346, 347, 348, 349, 350, 351, 352, 353, 360, 366, 367,
380, 383, 384, 385, 430, 432, 444, 502, 524, and 525, plus generic and
reviewed T5007 paths. Every case passed fill/readback and the script's checks
for values, localized descriptions, bounding boxes, and SQLite integrity.
The generated artifacts and machine-readable reports are in the ignored
`build/manual-test/sample-forms.BiXVj1Bk/` directory. This broadens the current
reproducibility evidence across representative return, schedule, and slip
families; it does not claim complete semantic mappings or executable tax
validation for those forms.

### 2026-10-26: make CRA index identifier coverage a regression gate

Added a regression over the pinned bilingual CRA forms-by-number inventory.
It derives a form-ID candidate from each of the 1,267 English and 1,267 French
official landing-page URLs and requires all 2,534 candidates to exactly match
their inventory IDs. The focused parser gate passes (18 tests), and the full
`tests/test_harvest_index.py` module passes (49 tests). This makes the previous
one-off 2,534-URL coverage check repeatable whenever the URL parser changes.
Candidates remain `review_required`; complete identifier extraction does not
approve form identity or establish PDF availability, semantic field mappings,
or tax validation.

### 2026-10-26: reject accessibility boilerplate as a form purpose

A live manifest-free intake of the previously uncatalogued T1-ADJ page exposed
that the page-purpose heuristic selected “Use your preferred screen reader to
listen to the e-text file” after skipping download instructions. The form page
does not provide a purpose paragraph; its pinned fillable PDF does. The
heuristic now filters common English and French download, screen-reader, and
alternate-format instructions in both metadata and paragraphs, allowing the
existing PDF-first-page purpose extractor to supply sourced purpose evidence.
Landing evidence is versioned as v7 so cached discovery records can be
re-evaluated from pinned page snapshots.

The T1-ADJ page selected the official `t1-adj-fill-23e.pdf` automatically.
After an offline v7 replay, the intake stores its PDF-derived adjustment
purpose, retains the exact PDF hash, and passes SQLite `quick_check` and
`foreign_key_check`. The page heading is preserved as published (“T1-ADJ T1
Adjustment Request”). A bilingual unit regression checks the boilerplate
filters, and a public intake-path regression checks PDF purpose fallback. The
full index-harvest module passes (52 tests). The all-index catalog still needs
a v7 offline evidence refresh; this focused replay does not claim that broad
refresh is complete or promote T1-ADJ structural candidates to reviewed
semantic mappings.

### 2026-10-26: refresh all bilingual landing evidence to v7

The offline landing-evidence-only replay completed over the pinned 2,534-row
English/French index without reopening or re-extracting any PDF. It reparsed 499
hash-pinned landing snapshots and skipped 2,035 rows already on v7. The resulting
database has all 2,534 rows on `cra-landing-evidence-v7`: 2,480 PDF-intake rows
and 54 `no_pdf_link` terminal rows, with zero `discovery_failed` rows. This also
recovered 19 transient lock-failed rows from their persisted PDF intake records.
The replay wrote landing descriptions and candidate rules in one transaction to
avoid the per-row SQLite lock failures seen during the earlier attempt.

Landing evidence freshness is now complete for the pinned index. PDF extraction
stage freshness remains separate: the replay report counts 2,257 current PDF
intakes and 223 pending extractor refreshes. This work does not refresh those
PDF stages, review candidates, or establish complete semantic mappings. The
batch path is covered by the offline hash-pinned replay regression; see
`specs/evidence/cra-index-landing-v7-refresh-2026-10-26.md` for the run details.

### 2026-10-26: report landing and PDF-stage freshness separately

The landing-only run result previously exposed PDF-stage staleness only through
`coverage.pending_refresh`, which could be mistaken for unfinished landing
work. Its coverage now includes `landing_evidence_current` and
`landing_evidence_pending` alongside `pdf_stage_pending_refresh` (with the
existing `pending_refresh` retained for compatibility). The packaged and
specification schemas are synchronized. A schema-validated no-op replay reports
2,534 current landing-evidence rows, zero pending landing refreshes, 2,257
current PDF intakes, and 223 pending PDF-stage refreshes. All 914 indexed form-language entries whose IDs begin with T1 or T2 are current
under the full intake freshness check; the 223 stale PDF-stage entries are
outside that ID-prefix slice. The focused
offline replay regression passes and asserts these two freshness scopes
independently.

### 2026-10-27: expose raw intake separately from semantic coverage

The all-form completeness builder now reads the semantic catalog and generic
intake ledger separately, with the per-document `report-intake` output used for
efficient raw field aggregation. The generated 1,267-row bilingual table now
shows raw discovery/intake status, PDFs, field candidates, geometry, localized
descriptions, PDF/landing rule candidates, and landing purpose alongside
semantic fields and verified read/fill capability. It records bilingual raw
PDF intake for 1,237 IDs; among target objectives, 50/53 T1 IDs and 145/145 T2
IDs have raw PDFs in both languages. T183 remains semantically uncatalogued
while its 31 bilingual raw field candidates, geometry, descriptions, and
written-rule evidence are visible. The regression creates bilingual generic
PDF intakes and verifies language-scoped raw counts stay distinct from zero
semantic catalog fields.

That refreshed inventory exposed another French T1-ADJ accessibility paragraph
that had passed the earlier v7/v8 purpose filters. The bilingual boilerplate
filter now covers CRA's alternate-format ordering wording, versioned as v9.
An offline replay of all 2,534 pinned language entries completed without PDF
re-extraction; all rows use v9, with 2,480 PDF intakes, 54 no-PDF outcomes,
and zero landing-evidence rows pending. T1-ADJ's English purpose remains
PDF-sourced; its French purpose is now unresolved rather than accessibility
text. The v9 run report is retained locally under `build/`; the v7 checked-in
run record remains historical. PDF-stage freshness is separate: 2,257 current
and 223 pending. See `specs/evidence/cra-form-completeness-raw-intake-update-2026-10-27.md`.

The same raw-intake evidence selected T183 as a representative uncatalogued T1
supporting document. Running `tools/roundtrip-local-pdf.sh` on its English 2025
CRA PDF filled raw XFA candidate `xfa:00003` with a synthetic name and
independently read it back; the generated SQLite database passed `quick_check`
and had no foreign-key violations. The helper preserved `review_required`
semantic status and `not_implemented` tax validation. This verifies the generic
pipeline can operate on a document before it has a reviewed semantic catalog
mapping; it does not make the raw candidate an approved field contract.

The T183 path now has checked-in blank English and French 2025 PDF fixtures
with source URLs and SHA-256 values. A manifest-free regression runs each
through local intake, candidate description, fill, independent PDF readback,
and SQLite integrity checks. It verifies document-language detection from PDF
text and localized candidate labels, while keeping semantic mapping
`review_required` and tax validation `not_implemented`. Both language cases
pass; this is a reusable generic-form I/O slice, not a reviewed T183 schema.

### 2026-10-27: retry transient SQLite locks in index harvesting

Index harvesting now retries a per-entry `discovery_failed` result when its
error is specifically `database is locked`, using two short bounded backoffs.
Other failures remain terminal and unchanged. Focused unit tests verify the
retry succeeds after transient contention and that invalid-PDF failures are
not retried (2 passed). `git diff --check` passes. The already-running v13
corpus replay predates this code change; its recorded French RC243 lock failure
will need an offline retry after that process exits.

### 2026-10-27: revalidate generic T1 XFA and static-print I/O

The manifest-free T1 CLI paths pass again for both languages: the 5000-R XFA
PDF and the non-interactive standard-print PDF (4 cases). These tests validate
intake/description contracts, localized field candidates and bounding boxes,
blank reads, fill requests, and readback. The XFA cases explicitly remove LLM
credential environment variables. This confirms both widget-backed and
vector-cell input paths independently of the running full-index replay.

### 2026-10-27: run the published T2 landing-page path end to end

`tools/roundtrip-local-pdf.sh` completed against both live official T2 landing
pages, automatically selecting `t2-fill-26e.pdf` and `t2-fill-26f.pdf`. In
each language it filled raw candidate `xfa:00001` (printed line 001) with
`012345678` and independently read back the same nine-digit value with its
leading zero intact. Both fresh SQLite catalogs pass `quick_check` with zero
foreign-key violations. The reports keep semantic mapping `review_required`
and tax validation `not_implemented`; this proves the bilingual online
discovery/download/intake/fill/readback path without promoting a raw candidate
to an approved semantic mapping.

The same live landing-page roundtrip also passed for bilingual T1 5000-R. The
official pages selected the 2025 English and French fillable PDFs; each run
filled raw XFA candidates `xfa:00001` and `xfa:00002` and read both synthetic
identity values back exactly. Both fresh catalogs pass SQLite integrity
checks. Semantic mapping remains `review_required` and tax validation remains
`not_implemented`.

All four live description reports validate against the generic intake result
schema. They contain 295 structural field candidates and 36 PDF rule-text
candidates for each T1 language; T2 contains 382 structural field candidates
and 39 English / 38 French PDF rule-text candidates. The rules remain
`text_only`, and the fields remain review candidates rather than approved
semantic mappings.

### 2026-10-27: reverify bilingual T1/T2 return and package slices

The public CLI complete-writable-slice tests pass again for both returns
(`tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli` and
`test_t2_complete_writable_slice_through_cli`; 4 language cases). They roundtrip
256 T1 writable fields and 317 T2 writable fields per language. Package tests
also pass for T1 plus Schedule 3 and T2 plus Schedule 1
(`tests/test_package_fill.py::test_t1_package_generates_return_and_schedule3_output`
and `test_t2_package_generates_return_and_all_schedule1_tax_fields`; 4 language
cases). Those cases produce the requested PDFs and verify readback of the
supplied values. The tests confirm these mapped slices and package paths; they
do not establish full-return field coverage or calculate tax.
The bilingual package-report and request/result-schema regressions also pass
(`test_package_fill_reports_bilingual_t1_t2_output_and_unresolved_dependencies`
and `test_fill_package_cli_and_request_result_schemas`; 2 tests), confirming
that unresolved dependencies remain explicit in the machine-readable reports.
The T2 Schedule 125 package regression passes in both languages
(`test_t2_package_generates_return_and_all_schedule125_writable_fields`; 2
cases): it generates the return and schedule, fills all 314 writable fields,
preserves seven read-only values, and verifies exact schedule readback.
The T2 Schedule 100 package regression also passes bilingually
(`test_t2_package_generates_return_and_explicit_schedule_output`; 2 cases),
generating the T2 return and GIFI schedule and verifying exact readback for all
220 writable Schedule 100 fields, including the fixed total and a dynamic
code/amount row.
Package safety regressions pass (3 tests): unsourced schedules are rejected
without replacing an existing return, supporting input PDFs are never
overwritten, and a simulated later-output installation failure restores all
destinations to their prior state.
The T1 package input path also passes
(`test_package_fill_reads_supporting_t4_and_copies_selected_value_into_t1`):
it reads a selected value from a supporting T4 PDF, copies it along the sourced
T4 box 14 → T1 line 10100 relationship, and verifies the generated return by
readback. This exercises an input-to-output transfer without slip aggregation.
The bilingual Ontario package test also passes
(`test_t1_package_generates_ontario_return_and_provincial_schedule`; 2 cases),
using the crawled T1 package evidence to authorize a 5006-C output beside the
5006-R return and checking readback from both generated PDFs.
The bilingual ON428-A LIFT transfer regression
(`tests/test_t1_ontario_lift.py::test_ontario_lift_schedule_roundtrips_and_transfers_to_on428`;
2 cases) passes: it transfers the caller-supplied T1 line 10100 value to LIFT
line 1 and LIFT line 20 to ON428 line 62140, then reads all three generated
documents back. Eligibility and credit arithmetic remain outside the runtime.
The ON(S2) package transfer also passes in both languages
(`tests/test_t1_ontario_schedule2.py::test_ontario_schedule2_roundtrips_and_transfers_to_on428`;
2 cases): it reads the completed Schedule 2, copies line 11 to ON428 line
58640 through sourced dependency evidence, and verifies both generated schedule
and return readbacks without running the written calculation rules.
The bilingual CARE-to-ON479 package regression
(`tests/test_t1_ontario_care.py::test_ontario_care_credit_transfers_to_on479_and_generates_package`;
2 cases) also passes: it reads CARE line 8, transfers the supplied amount to
ON479 line 63050, and verifies readback on the generated return and schedule.
The care-credit calculation remains written-only.
The bilingual ON(S11) package input path passes
(`tests/test_t1_ontario_schedule11.py::test_ontario_tuition_schedule_reads_and_uses_on428_source`;
2 cases): it reads ON428 line 31 as an input to Schedule ON(S11) line 3,
generates the return and schedule, and verifies the copied value by readback.
The schedule's tuition calculations remain written-only.
Repeated code/amount rows also pass through the package path in both languages
(`test_package_fill_resolves_t4_box42_inside_a_repeating_code_amount_row` and
`test_package_fill_resolves_t4a_box034_inside_a_repeating_code_amount_row`):
the runner checks the row's box code before transferring its amount to T1 lines
10120 and 20600, then verifies source and return readbacks. A mismatched T4A
box code is rejected before an output PDF is created.
The bilingual T4RSP input regression also passes
(`tests/test_t4rsp_package_input.py::test_t4rsp_selected_boxes_are_read_into_t1_package_without_implicit_aggregation`;
2 language cases), reading selected slip boxes into the package and preserving
each as a separate sourced input instead of silently summing repeated slips.
The bilingual T4FHSA input path passes as well
(`tests/test_t4fhsa_package_input.py::test_t4fhsa_box18_flows_into_schedule15_through_t1_package`;
2 language cases): T4FHSA box 18 supplies T1 Schedule 15, and the package
report verifies readback from the generated return and schedule without
deriving contribution totals.
The T5-to-Worksheet-to-T1 path passes in both languages
(`tests/test_t1_federal_worksheet.py::test_t5_box30_through_federal_worksheet_transfers_to_t1_return`;
2 cases). It reads T5 box 30, transfers the supplied value into the federal
worksheet, then transfers the worksheet's supplied result to the T1 return;
all three documents are checked by readback without executing worksheet
arithmetic.
The T3 input and guide path passes its bilingual checks
(`tests/test_t1_t3_input.py::test_t3_first_slip_roundtrips_and_box32_transfers_to_t1_line12010`
and `test_t3_dividend_guide_routes_bilingual_boxes_to_distinct_t1_lines`; 3
cases). It roundtrips the selected T3 fields, transfers box 32 to line 12010,
and keeps the guide's box 32/50 inputs to line 12000 distinct from box 39/51
inputs to line 40425; no dividend arithmetic is executed.

The bilingual Federal Worksheet CLI gate passes
(`tests/test_t1_federal_worksheet.py::test_federal_worksheet_complete_scoped_contract_through_cli`;
2 cases): all 226 mapped fields have descriptions and widget geometry, all 195
writable values roundtrip, and 31 read-only values are preserved. It also
rejects a read-only write before creating an output PDF.

### 2026-10-27: accelerate raster answer-cell discovery

`_raster_cells` previously inspected each grayscale pixel in Python once by
row and again by column. It now thresholds the page into a byte mask and uses
regular-expression run detection on rows and strided columns, preserving the
same pixel threshold and run endpoints. The complete static-discovery module
passes (25 tests), including synthetic full-page scans that expect one and two
answer cells at their original bounding boxes. On four full-page image pages
from two indexed CRA PDFs, measured scan time fell from 0.81–1.37 seconds per
page to 0.086–0.103 seconds; these particular real pages contain no detected
answer cells. This is a performance-only change and does not alter the
extractor contract/version. The already-running v13 replay loaded the prior
code and does not receive this speedup; its reports and integrity still need
validation on completion.

### 2026-10-27: verify the complete bilingual T1 Schedule 15 CLI slice

The public CLI contract regression
(`tests/test_t1_schedule15.py::test_t1_schedule15_complete_scoped_contract_through_cli`)
passes for English and French (2 cases). Each edition describes all 66 mapped
fields with supported read/fill status, reads the blank PDF, roundtrips all 63
writable values, preserves all three read-only values, validates the read
result schema, and checks the filled PDF again by readback. This verifies the
mapped Schedule 15 slice and adapter behavior; it does not establish complete
widget coverage or execute the printed calculations. The full offline v13
catalog replay remains active and still requires report and SQLite-integrity
validation after it exits.

The optional independent PDF.js appearance check for all mapped Schedule 15
inputs passes in both languages (2 cases). Chromium's Ubuntu runtime libraries
were missing from the host, so the required packages were extracted into a
temporary directory and supplied through `LD_LIBRARY_PATH`; no system or
repository dependency changed. The renderer confirms all 63 mapped writable
values, including both controls, appear at their expected page and widget
locations.

Using the same temporary Chromium library path, the independent PDF.js gates
for the complete mapped T1 5006-R return and T2 return also pass in both
languages (4 cases): the T1 test checks all 256 writable values, and the T2
test checks all 317. Combined with the Schedule 15 gate above, all six
bilingual mapped-slice appearance cases complete successfully. The tests
verify widget appearance and location for these mapped values; they do not
claim whole-form semantic coverage or tax calculation.
