# Generic CRA PDF intake

## Why the existing pipeline could not accept an arbitrary form

The semantic catalog's `forms` table admits only the T1 and T2 families, and
the ordinary `ingest` command requires a form ID, role, edition, language,
title, landing page, source URL, and manifest before it inspects a PDF. This is
appropriate for making reviewed claims about a form, but it prevents a useful
first pass over a PDF whose identity is not known yet. There was no manifestless
entry point that stored structural evidence separately from reviewed meaning.

## First stage

`cra-forms intake-pdf --pdf PATH --database DB` or
`cra-forms intake-pdf --url HTTPS_CRA_PDF --database DB` is the manifest-free
structural intake path. It creates document/source/page/text/control tables,
raw `intake_xfa_fields`, and review-only `intake_field_candidates`,
`intake_field_localizations`, and `intake_field_widgets` tables in the requested
SQLite DB.
The PDF digest is the document key. It records page text and geometry, raw
AcroForm widget names/types/values/tooltips and widget rectangles, nearby text
span evidence, XFA template paths, input/control types, accessible labels,
format pictures, declared binding/dataset candidates, exact native PDF field
path candidates, and linked widget indices. Index-provided form ID/title/
language/landing-page identity stays separate from PDF-inferred form-ID and
language candidates. Candidate localizations score their own description and
instruction text for clear English/French cues; the method is persisted.
Intake also classifies document signatures and CRA Reader Extensions signatures
and persists the evidence paths. `describe-intake` exposes this status before a
fill is attempted; older catalogs report `not_assessed` until replayed. The
signature-policy version participates in cache freshness so those artifacts
are revisited by the next index replay.
Source-page language and single-language document detection are fallback
evidence only. If a bilingual document has no decisive field-level or source
language cue, the localization language is `und` rather than a guessed
English/French tag. This identifies the language of the extracted source text;
it does not translate a missing counterpart.

Every artifact is `review_required`; every control is `unmapped_candidate`.
For AcroForm-only PDFs, the extractor prefers the native field tooltip; when it
is absent, it proposes a label from the text row aligned with and immediately
left of the widget. It can also propose a nearby printed number and infer a
candidate value type from the widget type or adjacent currency/percent and
localized label cues. These are deterministic, versioned heuristics; the
output preserves the source spans and rectangles, records the method, and keeps
every result `review_required`. The proposed label is not treated as verified
meaning or a safe field mapping.
Widget evidence retains its original crop-relative, unrotated PyMuPDF rectangle
and now also records its exact PDF user-space rectangle plus a display
rectangle with the page rotation applied. Each page retains its PDF media and
crop boxes. The display box uses crop-relative top-left PDF points, so an agent
can align the field with the visible page for rotated templates. Legacy intake
databases expose unavailable geometry as null until reingested; they do not
invent coordinates. The generic AcroForm read/fill result schema describes all
three coordinate spaces.
Image-only pages and pages with fewer than 30 embedded alphanumeric characters
are sent through optional bilingual PyMuPDF/Tesseract OCR when the page also
contains an image. On sparse mixed pages, embedded text is retained and OCR
spans are added only when their geometry does not substantially overlap the
native spans. Results distinguish OCR-only extraction, successful augmentation,
and unavailable augmentation; the latter preserves native text and its
diagnostic. This catches scanned form backgrounds whose page number or short
digital label would otherwise suppress OCR entirely.
For static vector forms, `--include-static-layout` separately records candidate
answer-cell rectangles and nearby printed-number suggestions. These do not
automatically become semantic fields. The intake path does not promote
candidates into the reviewed semantic catalog.
Each normalized field candidate has an artifact-scoped stable ID,
candidate type and its evidence method, observed control role and role-evidence
method, candidate line/box identity and occurrence, localized
description/instruction and language-evidence method, dataset status, PDF
binding status, and linked widget rectangles. An XFA node with no recognized
UI control remains explicitly labeled as such, not silently dropped or
declared non-tax. XFA dataset paths and native PDF field paths remain independent
candidates; path similarity is not proof of semantic mapping. Promotion into
the established schema and a full fill/read gate remain later stages.

Direct URL mode expects the URL to be the PDF itself. Finding a PDF from a CRA
landing page remains the responsibility of the existing discovery commands.

For a single arbitrary CRA form page, `intake-cra-page --url PAGE
--language en|fr --database DB` performs landing-page discovery, selects a
linked PDF, fetches hash-addressed artifacts, extracts raw form structure, and
stores both page and field evidence in SQLite. If known, pass `--form-id ID`;
otherwise intake creates a stable `CRA-PAGE-<URL-hash-prefix>` key and reports
`identity_method` to distinguish it from an official CRA identifier. If the
caller omits `--title`, the page's first `h1` is used as the localized title
candidate and retained alongside its landing-page hash as review-required
evidence. If the
page has several PDF editions, provide an exact linked `--source-url`; without
one, tied candidates
remain an explicit ambiguous status. This route does not require a T1/T2
family, edition manifest, or semantic mapping. Its JSON result is validated
against `cra_forms/schemas/cra-page-intake-result.schema.json`, while the
resulting document remains review-required. Repeat the same command with
`--offline` to replay its last hash-pinned landing page and PDF; missing or
changed snapshots fail instead of silently reaching the network or selecting
another edition. The end-to-end regression continues from this command through
`describe-intake`, blank `read-intake`, `fill-intake`, and completed-PDF
readback using the same candidate ID and catalog database. Explicit directive
or conditional paragraphs on the landing page are also stored as localized
`intake_landing_rule_candidates`, with their paragraph index and source URL/hash.
They remain `review_required` text with `logic_status=text_only`; the extraction
does not translate the wording or claim a complete rule inventory.

## Index-scale intake

The `harvest-cra-index` command joins that gap for the bilingual forms-by-number
census. It accepts the output of `discover-cra-form-index`, fetches the
official landing page for each indexed language entry, ranks direct PDF links
using the form number and fillable/saveable labels, then uses an explicit year
in link text or the PDF filename to prefer the latest edition among equal
resource types. It structurally intakes a top-ranked candidate when the top
score is unique and nonnegative. It stores
every candidate URL, the index identity/localized title/landing URL, and the
selection status plus selected PDF hash in `intake_discoveries`. A rerun skips
all terminal outcomes (`intake_complete`, `no_pdf_link`, ambiguous, and
low-confidence selection) recorded at the current extractor version; transient
`discovery_failed` entries remain retryable. Repeated `--limit` batches thus
advance through unique unfinished form/language entries rather than repeatedly
revisiting archived forms with no direct PDF. `--workers` defaults to four bounded workers and accepts
values from one to twelve. Ambiguous,
missing, or low-confidence candidates stay visible in the database for review.
Add `--include-static-layout` to also discover and persist blank vector-cell
geometry for selected PDFs. Full-page raster scans without embedded text also
receive conservative closed-cell geometry candidates. When intake has OCR
spans for a page, nearby recognized text and its `tesseract_ocr` provenance are
attached to those candidates; the cells remain unwritable and review-required.
Image-only pages with no detected cells retain an explicit
`full_page_image_requires_ocr` status.
Successful entries record the static extractor version separately, so a run
can upgrade prior raw intakes and later skip those whose static evidence is
already current. Static writes are serialized
within the worker process while PDF fetching and analysis remain parallel.
Artifact bytes are deduplicated by SHA-256; `intake_document_sources` keeps
each form/language/page relationship even when several index rows point at
the same PDF bytes. `intake_index_snapshots` pins the bilingual census used,
and each discovery row links the index hash, landing-page hash, and selected
PDF hash so a record can be traced through all three acquisition stages. It
also stores the localized index title, page-heading candidate, meta description
(or first introductory paragraph as a purpose candidate), and up to twelve
landing-page paragraphs. `describe-intake` exposes these with their hashes,
method/version, and `review_required` status; CRA source wording is preserved,
not asserted as verified purpose. Rule matching scans all extracted page
paragraphs even though the general paragraph evidence summary is capped at
twelve; rule candidates carry a separately versioned extractor method.
The heuristic excludes common Acrobat download, browser-opening, and alternate-
format notices while retaining form-specific conditions and calculation
instructions. Refresh replaces the candidate set for the same landing-page
hash, so removing a false-positive pattern also removes its old rows.
On the 1,267-ID bilingual CRA index, this reduced candidates from 6,645 to 463
after excluding repeated download, Acrobat Reader, and accessible-format
notices. The remaining 463 are still review-required text, not a complete CRA
rule inventory or executable logic.

When a form's landing page has no purpose text, `harvest-cra-index` accepts an
optional `--purpose-source-map PATH`. The version-1 JSON map pins a separate
official CRA explanatory page by form ID, language, URL, SHA-256, and local
artifact path. The harvester verifies the artifact hash, extracts a candidate
purpose deterministically from its meta description or introductory paragraphs,
and stores it in `intake_document_purpose_sources`; it does not copy that text
onto the landing-page record. `describe-intake` returns a combined
`purpose_evidence_candidates` list with distinct `source_role` values, source
URLs/hashes, extraction/evidence methods, and `review_required` status. For
example, `specs/evidence/cra-purpose-source-map.json` supplies the bilingual
T4FHSA reporting-guide sources. This adds provenance and reviewable text; it
does not claim the heuristic found a complete or authoritative purpose
statement. When the PDF intake is already current, replay still persists a new
mapped purpose source against the reused PDF hash; the bilingual T4FHSA offline
reuse path is covered by `tests/test_harvest_index.py`.

Purpose text extracted directly from the first PDF page is separately marked
with `source_role: "form_pdf"` and links to that PDF's URL and SHA-256. In
addition to purpose bullets and XFA template instructions, the extractor
recognizes explicit first-page wording such as “Use this form to…” and
“Utilisez ce formulaire pour…”. These extracted sentences remain review-required
evidence. Their sentence boundary permits internal punctuation such as the
French reference “partie X.1”. The heuristic also finds such statements after
titles and other first-page text, including “You may use this form…”, “Fill out
this form…”, “You can use this application form…”, “This form is for employers…”,
“Complete this form only if…”, “You are required to complete this form when…”,
and “Remplissez le présent formulaire…”. It does not treat audience prompts
such as “Find out if this form is for you” as purpose statements.

An offline landing-evidence-only extractor upgrade preserves an existing
`pdf-xfa-template-purpose-instruction-v1` candidate when the pinned PDF hash is
unchanged and neither the refreshed landing page nor persisted first-page text
provides a newer purpose candidate. This avoids erasing XFA-template evidence
without reopening every PDF during a landing-only replay.

`report-intake` contract version 3 distinguishes supplemental purpose-source
records from purpose candidates extracted directly from form landing pages.
It reports indexed form/language entries with and without a landing-page
purpose candidate, groups candidates by extraction method, and counts
hash-linked landing-page candidates per PDF artifact. These figures include
review-required candidates, not verified purpose statements; forms without a
fillable PDF remain included in the index-level counts.

For each PDF artifact, the same report also separates XFA control bbox coverage
from native PDF widget rectangles and PDF.js-rendered geometry. It reports the
counts covered by each source, the union covered by either source, and controls
with neither source. The union avoids counting a field twice when both sources
locate it. These are geometry-evidence counts; they do not establish semantic
field mappings or fill readiness.

In `describe-intake`, an XFA numeric control named `CurrentPage` or `PageCount`
under a `Page_number` or `PageNumbers` path, with no accessible label, is
reported as a review-required `bbox_role_candidate=page_counter`. This
identifies likely pagination helpers without treating them as answer areas or
dropping them from the raw XFA inventory.

PDF page text also produces a separate, conservative set of written-rule
candidates. The v12 extractor groups same-baseline, horizontally adjacent
embedded-text/OCR spans (maximum eight-point gap), scans English and French
directive openings, including bullet-prefixed instructions and `To claim` /
`Pour demander` filing directions, joins tightly aligned continuation lines,
and rejects fragments shorter than three words. It persists candidates and
every source span. `describe-intake` returns the source spans and union
bounding box; `report-intake` counts these separately from landing-page rules.
They remain `review_required` and `text_only`, and the matcher can miss
instructions split across pages or layouts. Explicit printed line/box mentions are normalized
with identifiers and single/list/range shape. Exact same-document identifier
matches are retained as unresolved field suggestions. A bilingual cue matcher
adds a review-only `source`, `destination`, or `unspecified` role candidate;
it does not resolve a target or encode tax logic. Explicit lettered amount
phrases such as `amount L` / `montant L` are also matched to exact XFA path
leaf names in the same document. A printed page number constrains candidates
to fields with widget evidence on that page; without it, all exact leaf matches
remain candidates. Phrase-to-field links remain review-required and
unresolved. Across the indexed corpus, all 2,469 unique PDFs have been
replayed at v12, producing 24,813 PDF rules, 9,137 printed references, 15,998
exact-identifier suggestions, 427 amount-letter phrases, and 162 path-leaf
suggestions. Amount phrases also carry bilingual direction-role candidates.
When one rule contains a source reference and a destination phrase, intake
stores a `source_to_destination` relationship candidate joining the mention
indices and exposing their field-match candidate IDs. The 3 corpus links
remain review-required and unresolved; no value transfer or rule execution is
inferred. Rules with both a source line/box and one or more destination
line/box mentions are represented in a separate normalized relation table,
with each source-to-destination pair retained as review evidence. The bilingual
5000-R case links source line 76 to destination lines 119 and 77; both links
remain unresolved because printed-line matches can be ambiguous. Across the
v12 corpus, 899 such reference-to-reference links are available. The public
description numbers phrase-target and printed-reference-target links together
within each rule, while SQLite preserves their distinct endpoint tables.
If a T1/T2 rule explicitly names a schedule, `describe-intake` also derives a
candidate target form ID from the source family and schedule number (including
the `50xx-R` T1 return identifiers). It looks
for exact destination line identifiers in other ingested documents of the same
language and returns their document hashes, field candidate IDs, value types,
and localized descriptions. The status distinguishes an un-ingested target
from an ingested target with matching field candidates. These matches are
review-required and unresolved; their field IDs are backed by the existing
normalized intake rows, and they do not transfer values. `describe-intake`
materializes each found link in
`intake_pdf_rule_cross_document_field_matches`; source or target reingestion
invalidates affected links so they can be recomputed from the new snapshot. A
bilingual Schedule 572 regression checks line 106 to Schedule 5 line 474
before and after Schedule 5 is added to the database.
The full v12 snapshot counts and inventory replay outcomes are recorded in
`specs/evidence/cra-index-intake-v12-structural-report.json`.
The PDF-rule matcher is versioned separately from document intake. Its current
method, `generic-pdf-directive-paragraph-v13`, also recognizes English
cross-reference openings (`See`, `Refer to`, and `Consult`) and French
openings (`Voir`, `Consultez`, `Consulter`, and `Reportez-vous`). The new cues
retain source spans and geometry and stay `review_required`/`text_only`; tests
cover synthetic bilingual phrases and a real French T2 privacy-reference
paragraph. New PDFs will be processed with this method on intake or refresh.
The last full pinned-corpus replay used v11:
2,480 PDF intakes are current at v11, with 54 terminal no-PDF
outcomes and zero pending refreshes. The full-replay coverage was confirmed by
an unbounded offline run after the final v11 batch; its machine-readable result
is `specs/evidence/cra-index-pdf-rules-v11-coverage.json`. A full SQLite
integrity scan of the corpus database returned `ok`. A full v12 replay remains
to be run; the Schedule 572 end-to-end fixture and current generic-intake suite
exercise the v12 behavior on pinned PDFs.

The static-layout extractor was later advanced to v10 to improve bilingual
money-type cues. Its compact
machine-readable result is `specs/evidence/cra-index-static-v10-coverage.json`.
That snapshot predates the v11 PDF-rule replay and records static-layout
freshness and index coverage, not semantic review or tax-rule completeness.

Static-layout v13 adds French `Prénom` as a text-type cue. Because this
version change affects only candidate type guesses, the pinned v12 labels and
geometry can be reused instead of reopening every PDF. The one-time migration
is bounded and idempotent; it preserves the v12 rows and all review-required
statuses, and writes v13 candidates only when the source hash matches:

```sh
uv run --active python -m cra_forms reclassify-static-layout-types \
  --database build/cra-index-intake.sqlite
```

Use the offline harvester replay when a static-layout change affects geometry,
label extraction, or identifier pairing. This migration is deliberately
limited to the v12-to-v13 type-cue change.

If PDF acquisition or structural extraction fails after the landing page has
been parsed, the discovery row still retains its hash, title and purpose
candidates, paragraphs, and text-only rule candidates beside the failure
status. This leaves successful upstream evidence available for retry and
review.
Offline refreshes preserve the previous hash-pinned PDF URL when it remains
linked from the pinned landing page, even if current ranking would prefer a
different edition. Skip and reuse decisions check the actual PDF document's
extractor version, not only the discovery row, so stale structural records are
reprocessed.

Example, for a resumable batch of 100 unfinished language entries:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6
```

This automatically processes discovered PDFs, not every CRA publication or
every historical PDF edition. The source census has 1,267 bilingual form IDs;
the harvester makes one current PDF candidate per language entry. The selected
resource and all structural fields remain review-required. Expansion to linked
supporting pages, historical editions, and reviewed semantic promotion is
still required before claiming full CRA coverage or safe generic form filling.

`describe-intake --form-id ID --language en|fr` or `describe-intake --sha256 HASH`
emits generic-intake result contract version 3 containing the linked source
records, pages/text, controls/bounds, raw XFA data, and normalized field candidates.
This is the agent-facing
read contract for the raw intake catalog; its `review_required` status prevents
the output from being mistaken for a validated fill contract. The output is
validated against `cra_forms/schemas/generic-intake-result.schema.json`.
Purpose candidates extracted from a PDF identify the PDF URL and PDF SHA-256
under the `form_pdf` source role; landing-page descriptions retain the landing
URL and landing-page SHA-256. Both remain review-required.
Field labels that explicitly mention a box/case or line are also normalized
into `intake_field_printed_references` rows and exposed as
`printed_reference_candidates` on describe/read output. Each reference keeps
its kind, literal identifier (including leading zeroes), source label text,
extraction method, and review status. A label such as “Box 016 … line 11500”
therefore retains both identifiers without conflating a slip box with a return
line; this does not approve either semantic mapping.

## Validation

`tests/test_generic_intake.py` exercises both a generated AcroForm PDF and a
pinned CRA T2 Schedule 301 XFA PDF. It checks persisted identity candidates,
widget bounds, nearby text, XFA labels/paths/types, path/widget candidates,
idempotent replay, and review-required status. OCR coverage includes image-only
pages, sparse mixed text/image pages, geometry-based duplicate filtering,
unavailable OCR diagnostics, and schema validation for persisted augmented
text. An OCR-enabled run with `CRA_REAL_PDF_OCR=1`, Tesseract, and English/French
language data passed the image-only English and French CRA T1 cases through
OCR, SQLite persistence, recognized title text, and bounding-box checks. In the
current default run, those two real-OCR cases are skipped while deterministic
fallback tests still run. The combined generic-intake, XFA-runtime, and
public-CLI Schedule 3 verification passes 55 tests with two optional tests
skipped. The public-CLI Schedule 3 test fills both radio option candidates
alongside text, decimal, and date fields in one XFA-adapter request and reads
all five back. A separate PDF.js run verifies all four states for each
bilingual line 17905 radio option (8 passed).
Once the OCR flag is explicitly enabled, missing Tesseract or either language
pack fails with a direct prerequisite message instead of silently skipping.
The bilingual T1/T2 runtime CLI regressions also verify generic candidate
fill/readback, mapped field roundtrips, and T1 printed-reference
source/destination links.

## Direct AcroForm read and fill

Agents can use the capability-aware `read-intake` and `fill-intake` commands
instead of choosing an adapter-specific command. Reads without `--field`
select XFA when the pinned PDF has XFA, native AcroForm when it has widgets,
and static cells when current static-layout candidates exist. A fill request
selects from its candidate IDs. One fill operation must use IDs from one
adapter; mixed-adapter writes are rejected instead of emitting a partially
filled PDF. Adapter-specific commands remain available for explicit workflows.

```sh
uv run python -m cra_forms read-intake --pdf completed.pdf \
  --database build/intake.sqlite --template-sha256 <blank-template-sha256>
uv run python -m cra_forms fill-intake --pdf blank.pdf \
  --database build/intake.sqlite --request fill-request.json --output completed.pdf
```

For a non-XFA PDF whose native text widgets were structurally ingested,
`read-intake-fields` and `fill-intake-fields` provide a low-level path keyed by
the stable candidate IDs returned from `describe-intake`. The caller uses the
blank template's exact SHA-256. Reads of a completed PDF also verify its page
count, native field paths, and widget rectangles against that template. Fill
requests are schema-checked before any output is created; direct text widgets
with supported candidate types can be written. A one-widget checkbox is also
supported when its normal appearance declares exactly one on-state plus `/Off`
and the field declares both states. Reads and fills preserve those raw PDF
exports (for example `/Yes` and `/Off`); they do not convert them to Boolean
meaning. A non-editable, single-select dropdown/listbox is supported when the
PDF declares a finite option list with unique export values; paired export and
display strings are preserved as separate raw value and label. Fill accepts
only an exact declared export value and rejects editable dropdowns and
multi-select lists. A radio group is supported when its `/Opt` entries align by
order with its widgets, each widget has one distinct declared on-state plus
`/Off`, and the native annotation order matches the ingested widget order. The
runtime exposes the selected PDF appearance state as the raw value and keeps
the option export/display strings as evidence; it checks `/V` and every widget
`/AS` on readback. Unsupported buttons, other choice controls, XFA, and hybrid
forms fail explicitly. A successful fill writes to a new path and reads every written
value back exactly. Results include source field names, candidate IDs,
localized description candidates, state options where available, and widget
page/bbox evidence:

```sh
uv run python -m cra_forms read-intake-fields \
  --pdf completed.pdf --database build/intake.sqlite \
  --template-sha256 <blank-template-sha256>

uv run python -m cra_forms fill-intake-fields \
  --pdf blank.pdf --database build/intake.sqlite \
  --request fill-request.json --output completed.pdf
```

The request schema is `cra_forms/schemas/generic-intake-fill-request.schema.json`;
read/fill results use `generic-intake-runtime-result.schema.json`. This adapter
fills a precisely identified PDF field, not a semantically reviewed tax value:
every mapping remains `review_required`, tax rules are not run, and rendered
appearance is reported as not independently verified.

## Direct static-cell overlay

For standard-print PDFs with no native widgets, `intake-pdf --include-static-layout`
stores blank vector-cell candidates and full-page raster cell geometry. Raster
candidates remain untyped and unwritable; `read-intake-cells`
extracts text from those cells in a completed PDF, validating page count, page
dimensions, and per-page text anchors against the blank template. `fill-intake-cells`
places supplied text into selected cells using hash-pinned candidate IDs. It
accepts only the exact blank source PDF, rejects widget-bearing forms, checks
that the value fits, and requires exact PDF text-extraction readback before
retaining the output. This permits generic reading and filling of unclassified static PDFs
without a form-specific semantic manifest. Candidate labels and types remain
heuristic, `review_required` evidence: the command does not assign tax meaning,
run tax rules, or independently verify rendered appearance. Unknown candidate
types remain blocked. The shared fill-request schema accepts both native-field
and static-cell candidate IDs. Example:

```sh
uv run python -m cra_forms intake-pdf --pdf blank.pdf --database build/intake.sqlite \
  --include-static-layout
uv run python -m cra_forms fill-intake-cells --pdf blank.pdf \
  --database build/intake.sqlite --request fill-request.json --output filled.pdf
uv run python -m cra_forms read-intake-cells --pdf filled.pdf \
  --database build/intake.sqlite --template-sha256 <blank-template-sha256>
```

The CLI passed real English and French 2025 5000-R roundtrips on one
review-only cell per edition:
`specs/evidence/cra-static-cell-runtime-5000r.md` and `.json`. This validates
generic placement and readback on both CRA standard-print editions, not the
heuristic field meaning. The opt-in PDF.js checks confirm both that the
`100.00` text-layer item is inside the page-3 candidate rectangle and that
rendered pixels change inside that rectangle when comparing the blank template
with the filled output. It rejects meaningful pixel changes outside the cell
and verifies the rendered output hash against the fill result. This validates
one cell per language only; they do not independently validate every static output or the
tax meaning of the candidate:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_manifest_free_5000r_static_cell_is_visible_in_pdfjs
```

## Direct generic XFA dataset access

`read-intake-xfa` and `fill-intake-xfa` operate on XFA dataset paths exposed by
the generic intake candidate IDs. Fill is limited to explicitly selected text
and decimal candidates whose dataset path is a unique name candidate and
resolves to a writable leaf in the PDF's datasets packet. The blank PDF hash
is checked before writes; intake stores a SHA-256 fingerprint of the XFA
template packet, which must match on subsequent reads. This lets an agent read
and fill a T2 XFA return without a form-specific manifest or LLM. Two-state
XFA exclusive groups are also readable and fillable by their exact raw dataset
export values when intake extracts two distinct states. Results preserve the
state labels and their raw exports; the agent supplies the raw value rather
than having the runtime translate a label into a choice. Results carry
the linked widget rectangles. When exactly one candidate native PDF field path
matches the selected dataset path, filling also updates that PDF field and
checks its `/V` readback; ambiguous or missing field paths are left untouched.
The adapter also supports explicit XFA `bind match="none"` leaves as
native-only candidates when one PDF text widget and one exact native field
path are linked to a writable text, decimal, identifier, or date field. These
values are read and filled through the native AcroForm `/V`; the datasets
packet is left unchanged. The runtime verifies widget geometry and exact native
readback without promoting the structural candidate to a tax semantic.
Dataset-path and widget proposals remain `review_required`; checkboxes and
non-exclusive choice groups are not written. For a two-option radio group, a
native mapping is accepted only when the raw XFA option values match the native
`/Opt` array in order and each widget has one distinct declared on-state. In
that case both the XFA dataset and native button state are updated and checked
on readback. Tax rules are not evaluated, and rendered appearance still needs
independent verification. The generic description links each XFA field to its candidate ID,
dataset-path proposal, native field paths, and widgets.

One XFA dataset node can drive more than one visible control. For example, the
T4 Slip 1 and Slip 2 SIN controls both bind to `form1.Slip1Box12`, and both
province-of-employment controls bind to `form1.Slip1Box10`. Intake keeps the
separate candidate IDs, labels, printed box numbers, and widget rectangles,
while exposing the shared dataset path and classifying one control as the
writable alias and the other as a protected mirror. Fill the writable
candidate once; the runtime writes the shared dataset value and synchronizes
both native PDF field mirrors. Read returns the same value for both candidate
IDs. Supplying a value through the protected mirror is rejected. This shared
path is enabled only when repeated controls have compatible native bindings
and, for choice lists, matching saved/native option exports; the runtime does
not assume that every repeated-looking control shares a value. The bilingual
T4 regression checks this behavior through the public CLI without an LLM.
The opt-in PDF.js regression checks the three logical XFA inputs (employer
name, SIN, and province) in both languages, while an independent native-field
read verifies that each value is synchronized to both AcroForm mirrors. The
PDF.js XFA form exposes the shared dataset input once; its DOM does not provide
separate controls for inspecting each native mirror independently.

Some PDFs expose an XFA `RadioButtonGroup.OptionN` leaf for each choice while
leaving those leaves unbound to the XFA dataset. When the exact parent path,
ordered native `/Opt` exports, radio kids, widget order, and appearance states
all agree, generic intake classifies each leaf as
`native_radio_option_candidate`. Read returns the option as the string
`"true"`, `"false"`, or `null` when the native group is blank. Fill accepts
`"true"` or `"false"` for each requested option: true selects that option and
false rules it out. The runtime intersects those constraints and writes only
when exactly one native choice remains. This supports a single true option or
a complete Boolean vector for a multi-option group; an under-specified or
contradictory vector is rejected before creating output. The adapter
synchronizes native `/V` and widget `/AS`, then validates each requested value
and the native state. It does not invent an XFA dataset binding, and the
candidate remains review-required. T1 Schedule 3 line 17905 exercises the
two-choice path bilingually; the T2 section 149 group exercises the three
non-sequential choices (1, 2, 4) through public CLI intake/read/fill/readback
in English and French.

```sh
uv run python -m cra_forms read-intake-xfa --pdf completed.pdf \
  --database build/intake.sqlite --template-sha256 <blank-template-sha256> \
  --field xfa:00009
uv run python -m cra_forms fill-intake-xfa --pdf blank.pdf \
  --database build/intake.sqlite --request fill-request.json --output completed.pdf
```

The official 2026 English and French T2 returns passed generic intake,
blank-value read, candidate-ID fill, and exact XFA dataset/native-field
readback without an LLM. The English return also passed both radio choices
(`1` and `2`), synchronizing the native PDF field to `/0` and `/1` respectively
and checking both values on readback. Extraction labels remain review evidence.
The bilingual section 149 group also verifies options `1`, `2`, and `4`,
including complete Boolean vectors and exact native radio state. Its optional
PDF.js integration independently confirms all three selected choices render
in both languages: `tests/test_pdfjs_render.py::test_manifest_free_t2_section149_boolean_vectors_render_bilingually`.
The separate T2 address/XFA example is documented in
`specs/evidence/cra-generic-xfa-runtime-t2.md` and `.json`.

To try the same review-only fill locally, first create an intake database and
then pass the matching language's hash-pinned request. The example selects
option 4 by setting options 1 and 2 false and option 4 true:

```sh
mkdir -p build/manual-test
uv run python -m cra_forms intake-pdf --pdf data/sources/t2/t2-fill-26e.pdf \
  --database build/manual-test/t2-radio-en.sqlite --form-id T2 --language en
uv run python -m cra_forms fill-intake --pdf data/sources/t2/t2-fill-26e.pdf \
  --database build/manual-test/t2-radio-en.sqlite \
  --request specs/examples/t2-section149-radio-fill.en.json \
  --output build/manual-test/t2-radio-en-filled.pdf
uv run python -m cra_forms read-intake --pdf build/manual-test/t2-radio-en-filled.pdf \
  --database build/manual-test/t2-radio-en.sqlite \
  --template-sha256 0b242d7ea6f05b532dcb6718d8a7946981b212aa598b679064171a02ba94aaa1 \
  --field xfa:00076 --field xfa:00077 --field xfa:00078

uv run python -m cra_forms intake-pdf --pdf data/sources/t2/t2-fill-26f.pdf \
  --database build/manual-test/t2-radio-fr.sqlite --form-id T2 --language fr
uv run python -m cra_forms fill-intake --pdf data/sources/t2/t2-fill-26f.pdf \
  --database build/manual-test/t2-radio-fr.sqlite \
  --request specs/examples/t2-section149-radio-fill.fr.json \
  --output build/manual-test/t2-radio-fr-filled.pdf
uv run python -m cra_forms read-intake --pdf build/manual-test/t2-radio-fr-filled.pdf \
  --database build/manual-test/t2-radio-fr.sqlite \
  --template-sha256 ce4fd600ec4205a4eaa27ba6862aeaf4279e5796af7e5d6558f34b2d4fc5e591 \
  --field xfa:00076 --field xfa:00077 --field xfa:00078
```
