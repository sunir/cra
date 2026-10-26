# CRA form pipeline

The current pinned tree catalogs 185 T1/T2 forms across 186 editions in 372 English/French PDF artifacts: 43 T1 forms and 142 T2 forms. The T2 inventory expansion added 109 bilingual schedule candidates selected from the first official fillable resource only when localized filenames agree; applicability remains unevaluated. Eight schedules, T2SCH13, T2SCH25, T2SCH50, T2SCH88, T2SCH301, T2SCH348, T2SCH351, and T2SCH16, now have scoped bilingual read/fill support. The first seven have 51, 78, 63, 10, 10, 42, and 42 fields respectively; T2SCH16 has 70 semantic fields, including one read-only preset percentage. Its six page counters and three Clear Data actions are explicitly excluded from the tax-data scope. Additional newly indexed schedules remain structurally catalogued with XFA read/fill unsupported pending semantic mapping. Schedules 25, 88, 301, 348, and 351 declare bilingual semantic fields in manifests and use the generic evidence-checking field mapper; Schedule 25 also uses the generic choice mapper, which rejects option-label drift. It stores PDF fields, widget geometry, page text, XFA labels and binding candidates, edition-scoped semantic fields and localized form metadata, sourced field instructions and written-only rules, and artifact capabilities in SQLite. The catalog report marks 84 editions as read/fill supported in both languages (40 T1 and 44 T2); these are explicit tax-data scopes with classified exclusions, not claims that every control is a taxpayer value. T1135 has scoped read/fill support for 52 writable and 35 read-only fields per language; its 76 unresolved structural, conditional, and unbound XFA paths keep unfiltered reads partial. BC 5010-R has scoped bilingual support for 269 semantic / 253 writable fields, including the Indian Act exemption checkbox and organ-donor consent choice. Yukon 5011-R and Northwest Territories 5012-R now have validated bilingual read/fill capability scopes: 274 semantic / 258 writable fields and 271 / 255 respectively. Their regression tests fill and read back every mapped writable field and verify widget rendering; eight Clear Data actions and page counters are excluded from each scope. BC 5010-R tests fill and read back all mapped writable fields, check both consent states, and verify rendered widget changes; eight Clear Data actions and page counters are excluded. The scoped XFA returns do not execute embedded scripts or tax calculations. Shared T1 normalizers also cover taxpayer, spouse, residence, preparer, marital-status, citizenship, Elections Canada, correspondence-language, and paid-preparer fields on both territorial returns. Non-resident 5013-R has scoped bilingual read/fill support for 280 semantic fields per language after mapping identity, jurisdiction, marital status, correspondence language, repeated amounts, spouse values, residency choices, federal tax-table inputs, and the paid-preparer choice. Tests fill, read, and render-check all 263 writable fields, preserve 17 read-only values, verify all five occurrences of lines 72–78, retain both occurrences of line 23600, and roundtrip both line-49000 fee-choice options. Eight Clear Data actions and page counters are excluded from the scope; tax calculations are not executed. The standard-print T2203 and 5000-R editions remain structure-only at the edition level. T2203 has a tested static overlay/readback slice of 2,152 English / 2,167 French cells through Yukon pages 89–93 and NT pages 94–98; pages 97–98 pass bilingual SQLite fill/readback and independent PDF.js appearance checks. The exhaustive no-LLM all-fields CLI gate passes for all 2,152 / 2,167 mapped cells (2 passed in 21:54). The 2025 standard-print 5000-R has a crosswalk-reviewed slice of 115 English and 97 French fields. Page 76 adds 12 Alberta spouse-transfer cells and 19 bilingual written-only rules; page 77 adds six Alberta tuition-transfer cells and 11 rules; page 78 adds 21 age/dependant worksheet cells and 25 rules; page 79 adds 29 caregiver/disability/medical worksheet cells and 36 rules; page 80 adds ten other-dependant medical worksheet cells and 11 rules; page 81 adds 32 supplemental-credit worksheet cells and 33 rules; page 82 adds 43 British Columbia tax-table and summary cells plus 43 bilingual written-only rules; page 83 adds 22 BC adjustment cells plus 22 rules per language, linked to prior-page values and BC Part 3 sources; page 84 adds 13 BC spouse-transfer cells plus 23 eligibility/source/calculation rules per language, including the BC Part 3 line-58640 destination; page 85 adds 15 BC(S11)MJ tuition cells and 24 eligibility/source/transfer rules per language; page 86 adds 21 BC age, spouse, eligible-dependant, and caregiver cells with 28 written-only rules per language; page 87 adds 26 BC disability and medical worksheet cells with 30 written-only rules per language; page 88 adds six BC dividend-credit cells and seven rules per language, 13 donations cells and 14 rules, and 12 political-contribution cells with 17 rules; page 83 adds three political-source/result cells and two linking rules. Yukon page 89 adds 20 bracket amount cells and 15 localized written-only arithmetic rules; page 90 adds 18 continuation amount cells and 18 localized source/arithmetic/transfer rules; page 91 adds 14 YT(S2)MJ spouse-transfer fields and rules; page 92 adds 17 YT(S11)MJ tuition/education fields and 20 source/arithmetic/transfer rules per language; page 93 adds three YT428MJ medical worksheet fields, its Yukon Part 3 line-ME destination, and four bilingual written-only source/threshold/calculation/transfer rules; page 94 adds NT428MJ political-contribution lines 31–33 and the Part 5 line-11 transfer link; page 95 adds 13 NT(S2)MJ spouse-transfer values, including the line-6 source/result pair, and 13 bilingual written-only source/calculation/transfer rules to the Part 3 line-58640 destination; page 96 adds 20 NT(S11)MJ tuition cells and 22 source/calculation/transfer rules per language; page 97 adds 21 NT428MJ age/dependant worksheet cells and 27 localized written-only rules, and supplies linked NT Part 3 S11 subtotals for Yukon/NT/Nunavut; page 98 adds 26 caregiver/disability worksheet cells and 30 written-only rules linked to NT Part 3 lines 58400/58440/58480. The current 370-artifact/18-guide catalog replay stores 1,915 localized written-only rules per T2203 language and passes SQLite integrity with zero foreign-key violations. Focused bilingual page-89, page-91, page-92, page-93, page-94, and page-95 read/write and rendered-appearance tests pass. The 2025 standard-print 5000-R has a crosswalk-reviewed slice of 115 English and 97 French fields. Both workflows use pinned PDFs and do not require an LLM. T2203's mapped slice includes New Brunswick's page-45 medical, dividend-credit, and political-credit worksheets, Ontario's page-46 tax table, its page-47 surtax/dividend/minimum-tax block, page-48 tax-credit and final-tax cells, pages 49–50 of the ON428–A MJ LIFT schedule, page 51 of the ON(S2)MJ spouse-transfer schedule, page 52 of the ON428MJ worksheet (including its line-58185 Part 3 destination), page 53's line-58440 disability-for-self worksheet, page 54's medical, dividend-credit, and additional-minimum-tax worksheets, page 55's Ontario health-premium worksheet, Manitoba's page-56 tax table and adjustment lines 10–28, page-57 tax-payable lines 29–44, page-59 Family Tax Benefit cells plus the five-row dependent-child identity table, page-60 spouse-transfer worksheet, page-61 tuition and education schedule, page-62 basic-personal and age-amount worksheets, page-63 spouse/dependant/infirmity worksheets, page-64 caregiver amount worksheet, page-65 medical and dividend-credit worksheets, and Saskatchewan's page-66 progressive tax table plus page-67 tax-payable lines 33–46 and two-row dependent-child table, plus page 68's SK(S2)MJ spouse-transfer schedule, page 69's SK(S11)MJ tuition schedule, page 70's SK(S12)MJ home renovation schedule, and page 71's SK428MJ age, spouse, and dependant worksheets, and page 72's caregiver and disability worksheets with Part 3 transfers, plus page 73's medical, dividend-credit, and political-contribution worksheets and their Part 3/4 destinations, Alberta's six-bracket tax-table calculation through line 16 on page 74, page 75's Alberta adjustments, page 76's Alberta spouse-transfer schedule, page 77's Alberta tuition and education transfer schedule, and page 78's Alberta age and dependant worksheets, page 79's caregiver, disability, and medical-expense worksheets, page 80's other-dependant medical-expense worksheet, page 81's supplemental-credit worksheet, page 82's British Columbia tax table and summary, page 83's BC adjustment and tax-reduction continuation, page 84's BC(S2)MJ spouse-transfer schedule, and page 85's BC(S11)MJ tuition and education schedule, plus page 86's BC age, spouse, eligible-dependant, and caregiver worksheet and page 87's disability and medical worksheet sections and page 88's dividend-credit, donations, and political-contribution worksheets, with the latter transferring into page 83's BC lines 51–53. Static discovery is deterministic and LLM-free; it recognizes blank closed and three-sided open vector cells, reports placed image geometry, and detects closed answer-cell geometry in full-page raster scans. After generic intake, persisted OCR spans can label raster candidates with explicit extraction provenance. Static discovery does not run OCR itself or infer field meaning: semantic mapping still requires a known-form crosswalk or review. The bilingual CRA forms-by-number inventory has 1,267 exact identifier matches per language; the generated summary is [available in Markdown](specs/evidence/cra-form-completeness.md), with the [full 1,267-form bilingual table](specs/evidence/cra-form-completeness-forms.md) and [machine-readable CSV](specs/evidence/cra-form-completeness.csv). Reconciliation links 102 T1 package candidates and 141 T2 return/index candidates. Eight catalogued T1 inputs lack direct package links, but each has a separate bilingual relationship edge in the catalog (field references, rule targets, or sourced guide inputs); unpublished Schedule 92 remains visible as a T2 candidate. Full applicability and edition/PDF coverage remain open; see [discovery evidence](specs/story-discovery.md). Tax calculations and validation of written tax rules are not implemented.

The current indexed CRA corpus also has review-only bilingual XFA pair
proposals for 1,191 form IDs across 150,361 candidate relationships. These
records preserve source hashes and candidate evidence; none asserts semantic
equivalence. This includes 144 T1 form IDs and 289 T2 form IDs, with 63,107
candidate relationships across those two families. See the [indexed pairing report](specs/evidence/cra-index-bilingual-xfa-pairing-v1-replay.json)
and the [updated SQLite coverage report](specs/evidence/cra-index-intake-v13-bilingual-xfa-report.json).

The next batch stage has also produced hash-pinned, review-only bilingual
mapping drafts for all 433 indexed T1/T2 form IDs with XFA, totaling 21,222
field proposals and 42,444 localized candidate records. The [batch manifest](specs/evidence/cra-index-t1-t2-xfa-mapping-draft-batch-v1.json)
links to each draft JSON file under `build/`; the [SQLite coverage report](specs/evidence/cra-index-intake-v13-t1-t2-mapping-coverage-report.json)
counts these proposals separately from reviewed mappings.

Extracted English/French PDF rule text can now be paired when each language has
one rule with the same structured printed-reference signature (reference kind,
group relation, source/destination role, and identifiers) and rule kind. The
command stores hash-pinned, review-required pairs in SQLite and emits
the localized source text, source-span provenance, and PDF-point bounding
boxes. It also includes each printed line/box reference and the same-language
field candidates matched by that identifier, plus extracted amount-letter
phrases and source-to-destination relation candidates; target and relation
resolution remain unresolved. It does not assert translation equivalence or
run tax logic. For example, against the indexed T2 return PDFs:

```sh
uv run python -m cra_forms suggest-bilingual-pdf-rule-pairs \
  --database build/cra-index-intake.sqlite \
  --english-sha256 0b242d7ea6f05b532dcb6718d8a7946981b212aa598b679064171a02ba94aaa1 \
  --french-sha256 ce4fd600ec4205a4eaa27ba6862aeaf4279e5796af7e5d6558f34b2d4fc5e591 \
  --output build/t2-bilingual-pdf-rule-pairs-v2.json
```

This produces 16 unique rule-pair suggestions from 39 English and 38 French
candidates. One shared signature is ambiguous and remains unmatched. The
output passes the versioned [pair report schema](specs/schemas/bilingual-pdf-rule-pairs.schema.json);
the real-form report is retained at
[specs/evidence/t2-bilingual-pdf-rule-pairs-v2.json](specs/evidence/t2-bilingual-pdf-rule-pairs-v2.json).

To run the same heuristic across indexed T1 and T2 PDFs, use the batch
selector:

```sh
uv run python -m cra_forms suggest-bilingual-pdf-rule-index-pairs \
  --database build/cra-index-intake.sqlite --form-prefix T1 --form-prefix T2 \
  --output specs/evidence/cra-index-t1-t2-bilingual-pdf-rule-pairs-v2.json
```

The current index has unique English/French PDFs for all 457 selected IDs
(152 T1 and 305 T2). The role- and group-aware batch persists 790 review-only
rule pairs across 242 forms. 499 pairs have field-match candidates in both
languages, with 1,203 English and 1,223 French candidate links retained as
unresolved evidence.
Forms without candidate rules or with unmatched/ambiguous rules remain visible
in the report. See its [schema](specs/schemas/bilingual-pdf-rule-index-pairs.schema.json)
and [validated run](specs/evidence/cra-index-t1-t2-bilingual-pdf-rule-pairs-v2.json).
The normal `report-intake` output separately counts historical v1 pairs and
current v2 pairs/forms, grouped by form ID and review/logic status; the refreshed
[catalog report](specs/evidence/cra-index-intake-v13-t1-t2-mapping-coverage-report.json)
records 942 historical pairs and 790 current pairs across 242 forms.

Review decisions are submitted as hash-pinned JSON and are stored as append-only,
idempotent review events; they cannot change the source pair or make rules
executable. The [review workflow guide](specs/bilingual-pdf-rule-review.md)
documents the request, CLI, and decision statuses. `report-intake` counts these
review events separately from pair candidates, and reports unreviewed pairs and
conflicting reviewer decisions without selecting a winner.

## Setup and test

```sh
uv sync --extra test
uv run python -m pytest
```

To try the no-LLM pipeline with a local CRA PDF, run:

```sh
tools/inspect-local-pdf.sh data/sources/t2/t2-fill-26e.pdf T2 en
```

It creates a fresh SQLite intake and a JSON report of field candidates,
localized labels, and bounding boxes under `build/manual-test/`. Candidates
remain review-required; the [local-PDF guide](specs/testing-the-library.md#inspect-a-local-cra-pdf)
shows how to fill a candidate and read the value back. To test the broader
bilingual sample set, run `tools/smoke-test-sample-forms.sh`.

After inspecting a PDF or its direct CRA PDF URL and choosing candidate IDs,
you can run intake, fill, and independent readback in one command. Supply synthetic values as
`{"values":{"candidate-id":"value"}}`; the helper computes the source hash
and keeps all output under `build/manual-test/`:

```sh
tools/roundtrip-local-pdf.sh data/sources/t1-national/5000-r-fill-25e.pdf \
  specs/examples/t1-5000-r-local-roundtrip.en.json 5000-R en
```

The same command accepts an official CRA form landing page URL. It discovers
and selects a linked fillable PDF before creating the hash-pinned intake:

```sh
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

The [PDF roundtrip guide](specs/testing-the-library.md#roundtrip-a-pdf)
explains the request and reports. This verifies only the chosen fields; it
does not approve semantic mappings or run tax validation. Direct PDF URLs must
use HTTPS on an official CRA domain; intake stores the downloaded PDF by its
content hash before filling.

To reproduce the smallest bilingual command-line pipeline without network access, run:

```sh
uv run pytest -q tests/test_cli_runtime.py::test_t2_cli_ingest_describe_fill_and_read_roundtrip
```

For English and French this ingests the pinned local T2 PDF into a temporary SQLite catalog, queries the localized field contract, reads the blank field, fills a synthetic address, then reads the generated PDF and checks its value and widget bounding box.

T2 Schedules 348 and 351 now have bilingual read/fill scopes for all 42 fields each, including corporation headers and all 19 certificate rows. See the [Schedule 348](specs/t2-schedule348-ingestion.md) and [Schedule 351](specs/t2-schedule351-ingestion.md) ingestion records. Run `uv run pytest -q tests/test_t2_additional_certificate_schedules.py`; the independent PDF.js checks are opt-in as documented in those records.

For manual use against real pinned PDFs, see the [library smoke-test guide](specs/testing-the-library.md). Run `tools/smoke-test-sample-forms.sh` to build fresh bilingual catalogs and exercise T1, T2, T1 Schedule 3, supporting slips T2201, T2202, T3, T4, T4A, T4E, T4FHSA, T4RIF, T4RSP, T5, and T5008, 41 indexed T2 schedules (6, 9, 11, 13, 14, 15, 16, 17, 19, 22, 29, 44, 49, 101, 301, 302, 303, 306, 340, 341, 346, 347, 348, 349, 350, 351, 352, 353, 360, 366, 367, 380, 383, 384, 385, 430, 432, 444, 502, 524, and 525), and T5007 generic and reviewed paths. It checks localized descriptions, bounding boxes, fill/readback, and SQLite integrity. Generic candidates remain review-required; the smoke run demonstrates tested slices rather than complete semantic coverage for each form. Schedule 524 includes raw-state reads for twenty binary options. See the guide for generated artifact locations and commands to run intake against a local PDF. Focused semantic checks run with `uv run --active pytest -q tests/test_t2_schedule49_reviewed_field.py tests/test_t5007_reviewed_fields.py`.

To exercise the complete currently mapped return slices through the public CLI
in both languages, run:

```sh
uv run pytest -q \
  tests/test_cli_runtime.py::test_t1_complete_writable_slice_through_cli \
  tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli
```

These tests use pinned PDFs and temporary catalogs. T1 5006-R roundtrips 256
writable fields and preserves 16 read-only values per language; T2 roundtrips
317 writable fields and preserves its read-only program-account value. Both
tests account for excluded non-tax controls and reject writes to read-only
fields; every returned field must include page and bounding-box evidence. The
CLI reports appearance as unverified; independent rendering checks are
separate. With the renderer dependencies installed, run the independent
PDF.js check for every mapped writable field:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_t1_all_writable_semantic_fields_render_bilingually \
  tests/test_pdfjs_render.py::test_t2_all_writable_semantic_fields_render_bilingually
```

All four language/return cases currently pass. These are mapped scopes, not a
claim that every CRA return field or tax rule is implemented.

To exercise both the bilingual T1 and T2 input/output paths against their
pinned local PDFs, including T1 rendering checks for every mapped writable
field, run:

```sh
uv run pytest -q \
  tests/test_cli_runtime.py::test_t2_cli_ingest_describe_fill_and_read_roundtrip \
  tests/test_t1_5000r_ingestion.py::test_5000r_bilingual_mapped_fields_fill_and_read_back
```

This uses synthetic values and temporary SQLite/PDF outputs. The T1 test
roundtrips 252 mapped writable fields per language; the T2 test roundtrips its
mapped address field per language. These are scoped tests, not proof that every
field on either return is mapped or that tax calculations are implemented.

For a reviewed catalog-backed example, the current T2 Schedule 16 PDFs have
scoped bilingual read/fill support for 70 semantic fields (69 writable, one
read-only). The [manual CLI commands](specs/testing-the-library.md#manifest-free-intake-on-t2-schedule-16)
show ingestion, fill, and readback with the pinned English or French artifact.

To test the manifest-free T1 route, which keeps every field review-required
and uses an intake candidate ID for filling, run:

```sh
uv run pytest -q tests/test_generic_runtime.py::test_generic_t1_xfa_cli_intake_fill_readback
```

This intakes the same pinned bilingual T1 PDFs, checks localized description
and bounding-box evidence in SQLite, fills first-name and last-name text
candidates, the province dropdown, and the decimal candidate for printed line
10100, then reads all four values back through the generic runtime. It runs
with common LLM API keys removed from the child process.

The four-field filled PDFs and the matching fill, readback, and PDF.js reports
are retained in [build/manual-smoke](build/manual-smoke/).

To use the generic library directly on the pinned English T1 PDF, run this
no-LLM intake → describe → fill → readback sequence. It starts a fresh SQLite
database and writes a new output PDF and JSON reports under `build/`:

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t1-national/5000-r-fill-25e.pdf \
  --database build/try-t1.sqlite --form-id 5000-R --language en
uv run python -m cra_forms describe-intake \
  --database build/try-t1.sqlite \
  --sha256 7ae0da92bce93773648c3ff52da87e2d37b4aab467503cf9d99ef0034239c591 \
  > build/try-t1-description.json
uv run python -m cra_forms fill-intake \
  --pdf data/sources/t1-national/5000-r-fill-25e.pdf \
  --database build/try-t1.sqlite \
  --request specs/examples/t1-5000-r-generic-fill.en.json \
  --output build/try-t1-filled.pdf \
  > build/try-t1-fill-report.json
uv run python -m cra_forms read-intake \
  --pdf build/try-t1-filled.pdf --database build/try-t1.sqlite \
  --template-sha256 7ae0da92bce93773648c3ff52da87e2d37b4aab467503cf9d99ef0034239c591 \
  --field xfa:00001 --field xfa:00002 --field xfa:00007 --field xfa:00044 \
  > build/try-t1-readback.json
```

The readback should contain `Codex`, `Pipeline`, `BC`, and `1234.56`. The
request uses hash-pinned review-required candidate IDs; it is a smoke-test
payload, not a tax return. Choose a new database and output filename for each
run because the writer will not overwrite an existing output PDF.

An unfiltered read currently returns 295 T1 candidates but reports partial
coverage: 242 values are readable and 53 candidates are unsupported. The
dropdown is writable because its ordered XFA options match the native PDF
exports exactly in both languages; checkbox candidates still need verified
state mappings.

To additionally verify that the values appear in an independent PDF.js
renderer, install the renderer dependencies described in
`tools/pdfjs-xfa-renderer/README.md` and run:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q \
  tests/test_pdfjs_render.py::test_generic_t1_text_and_line_candidates_are_visible_after_fill
```

The opt-in T2 schedule-index integration replays all 54 published bilingual
schedule PDFs and checks per-document reports plus SQLite integrity. It is
slower than the unit suite:

```sh
CRA_T2_INVENTORY_INGEST=1 uv run pytest -q tests/test_inventory_intake.py
```

For a standard-print PDF with no semantic mapping, generate a deterministic layout review report:

```sh
uv run python -m cra_forms discover-static-layout \
  --pdf candidate.pdf --output candidate-layout-review.json \
  --database build/catalog.sqlite
```

For a completed static PDF that matches a catalogued mapping, `read-static` can infer the form, edition, and language from catalogued text anchors. Identity hints remain optional; supply them to narrow candidate matches when needed:

```sh
uv run python -m cra_forms read-static \
  --pdf completed.pdf --database build/catalog.sqlite \
  --field '<canonical-static-field-id>'
```

Unknown or ambiguous documents fail explicitly. The text fingerprint only identifies already-catalogued static mappings; it does not turn raw layout candidates into semantic fields.

The current report includes blank closed and three-sided open vector cells, placed image rectangles, full-page-raster OCR-required statuses, and closed answer-cell geometry detected in full-page scans without embedded text. Raster geometry is marked `raster_closed`, stays untyped and unwritable, and does not imply that OCR or semantic mapping has run. Reports also include nearby text, printed-number candidates and their individual rectangles, tentative value types (including percentages), candidate label rectangles, and geometric identifier-to-cell pairing suggestions. Type cues prioritize explicit text fields and counts over broad monetary words, so “number” in an address does not make it an integer. Near-duplicate geometries within 0.45 pt are deduplicated, preferring explicit PDF rectangles. Pair suggestions retain ambiguous ties and remain review-required. With `--database`, the pipeline stores the source-hash-pinned report, raw candidates, and pair suggestions in `static_layout_runs`, `static_layout_candidates`, and `static_layout_pair_suggestions`; replay is idempotent and refuses to replace evidence used by reviewed mappings. These records cannot authorize filling until reviewed. A mapping with a printed identifier anchors readback to that identifier's exact rectangle, rather than the full nearby text line. The semantic crosswalk command joins exact printed identifiers to same-form, same-language, same-year fields from the accessible edition and carries over its localized description and value type. It flags duplicate geometry/semantics and disagreements with the local candidate type cue. No crosswalk result is applied automatically:

```sh
uv run python -m cra_forms suggest-static-crosswalk \
  --source-sha256 <standard-print-pdf-sha256> \
  --extractor-version static-vector-raster-ocr-labels-v12 \
  --database build/catalog.sqlite \
  --output static-crosswalk-review.json
```

For two already-catalogued accessible/XFA editions, `suggest-xfa-crosswalk`
surfaces same-language semantic mappings that share an exact XFA template path,
input/semantic type, printed identifier, and normalized localized description.
Conflicts and target-only paths remain separate, and the command never changes
the catalog:

```sh
uv run python -m cra_forms suggest-xfa-crosswalk \
  --source-sha256 <reviewed-source-pdf-sha256> \
  --target-sha256 <candidate-target-pdf-sha256> \
  --database build/catalog.sqlite \
  --output xfa-crosswalk-review.json
```

The bilingual 2025 5000-R → 5010-R evidence contains 264 exact crosswalk
suggestions per language, no conflicts, and 32 English / 33 French target paths without a mapped
source counterpart after applying the shared national-return normalizers. Suggestions remain review-required and do not imply that
the target edition is read/fill-ready.

For 2025 5000-R, the saved crosswalk has 115 English and 97 French unique exact-identifier matches; 8/7 additional suggestions are ambiguous, 10/7 have a local type conflict, and 3 are unmatched in each language. The mapping-draft command includes only type-cued matches by default; matches with an unknown local type cue can be added only with `--include-unknown-types`, which carries over the accessible edition's type and requires reviewer confirmation. The source crosswalks are [English](specs/evidence/static-crosswalk-5000-r-2025-en-v7.json) and [French](specs/evidence/static-crosswalk-5000-r-2025-fr-v7.json). Strict type-cued requests are [English](specs/evidence/static-mapping-request-5000-r-2025-en-v7.json) and [French](specs/evidence/static-mapping-request-5000-r-2025-fr-v7.json), with 78 and 43 mappings. The expanded reviewed requests are [English](specs/evidence/static-mapping-request-5000-r-2025-en-v7-all-unique.json) and [French](specs/evidence/static-mapping-request-5000-r-2025-fr-v7-all-unique.json), with 115 and 97 mappings. The expanded bilingual E2E verifies all 212 fields through fill/readback and source reingestion without LLM credentials. To draft another review request:

```sh
uv run python -m cra_forms draft-static-mapping \
  --crosswalk specs/evidence/static-crosswalk-5000-r-2025-en-v7.json \
  --reviewer "reviewer name" \
  --output static-mapping-review.json
```

After review, apply the mapping sidecar:

```sh
uv run python -m cra_forms review-static-layout \
  --mapping reviewed-static-mappings.json --database build/catalog.sqlite
```

Reviewed mappings are stored as versioned source-fingerprint overrides and promoted to static field candidates. Ingestion replays them after rebuilding extracted geometry. `tests/test_static_discovery.py` covers the synthetic closed/open-cell end-to-end path and replay behavior; `tests/test_static_crosswalk.py` verifies bilingual exact-ID joins, type conflicts, and duplicate occurrences; `tests/test_static_cra_5000r.py` covers the six-field smoke slice and the 115-English/97-French crosswalk-driven roundtrip through review, fill/readback, and reingestion. A real T2203 page also exercises generic discovery. This proves execution without an LLM for mapped artifacts, not autonomous semantic understanding of arbitrary CRA PDFs. OCR is available for image-only pages when Tesseract is installed; unmapped form semantics still require review.

### Bilingual generic XFA crosswalks

For an XFA form that does not yet have a semantic contract, intake both
language PDFs into the same generic database while preserving their official
identity metadata:

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t2/t2-fill-26e.pdf --database build/t2-review.sqlite \
  --form-id T2 --language en --title "T2 Corporation Income Tax Return" \
  --landing-url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t2/t2-fill-26f.pdf --database build/t2-review.sqlite \
  --form-id T2 --language fr --title "T2 – Déclaration de revenus des sociétés" \
  --landing-url https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2.html
```

Use the returned PDF hashes to pair XFA paths and draft localized field
candidates:

```sh
uv run python -m cra_forms suggest-bilingual-xfa-pairs \
  --database build/t2-review.sqlite \
  --english-sha256 <en-pdf-sha256> --french-sha256 <fr-pdf-sha256> \
  --output t2-xfa-crosswalk.json
uv run python -m cra_forms draft-bilingual-xfa-mappings \
  --crosswalk t2-xfa-crosswalk.json --edition T2-2026 --identifier-kind line \
  --database build/t2-review.sqlite --output t2-xfa-mapping-draft.json
```

Pairing uses case-folded exact XFA template paths and reports disagreements in
printed identifiers or candidate value types rather than forcing a match. The
2026 T2 return source pair has 382 extracted XFA fields in each language. Of
336 exact-path pairs, 334 have recognized UI controls and two do not. Among
the 334 interactive pairs, 207 have runtime-supported bindings and 127 have
bindings the generic writer cannot currently execute. One pair has a
printed-identifier conflict, and 90 paths have no counterpart. Unavailable bindings and nodes
without recognized UI controls remain visible as unresolved candidates; they
do not become fill proposals. No-control nodes also do not reserve
printed-box occurrence numbers. The draft retains localized
accessible labels, fill instructions, option/control states, and candidate
types, and carries each candidate's source PDF hash, XFA path, control role, and
widget bounding boxes so the proposal can be traced to its source location.
Repeated printed identifiers retain path-stable occurrence numbers, even
when another occurrence remains unresolved; XFA drafts retain both printed
identifiers on bilingual conflicts. Its output is explicitly review-required
and cannot be passed to
`ingest --static-mapping`. The regular T2 CLI regression runs in both
languages: it reads line 010's blank Yes/No radio, line 002 text, and line 300
decimal; builds a hash-pinned request from the proposed semantic IDs; fills
the PDF; and checks readback for both Yes and No radio values. An opt-in PDF.js
test verifies both rendered radio options and the visible text/decimal values
in both languages.
The line-313/314 mismatch remains
unresolved. This is bilingual structural alignment, not
proof of semantic equivalence or tax-rule validation; see
`tests/test_bilingual_xfa_pairs.py`.

Passing `--database` also stores the draft as hash-pinned rows in
`intake_semantic_proposal_sets`, `intake_semantic_proposals`, and
`intake_semantic_proposal_localizations`. These rows retain identifiers,
occurrences or stable field keys when the form has no printed identifier,
candidate value types, bilingual descriptions and instructions, control
states, source hashes, XFA paths, and widget geometry. They remain
review-required and are not promoted into the executable form catalog.

The same generic path now runs against the 2025 T2 Schedule 1 pair without a
form-specific normalizer. It drafts 144 localized proposals per language: 126
printed-identifier fields plus 18 path-key fields without printed identifiers
(the two identity headers and sixteen repeated-table cells). Two fields with
localized XFA paths pair by unique printed identifier/type; the repeated cells
pair through a conservative French `Cellule`/English `Cell` component alias.
The review-only proposals persist in SQLite, and all 144 fields roundtrip
through blank read, fill, and populated readback in both languages. The focused
CLI regression is:

```sh
uv run pytest -q tests/test_bilingual_xfa_pairs.py::test_generic_bilingual_pipeline_reads_and_fills_t2_schedule1
```

An opt-in PDF.js batch check verifies that all 144 filled candidates are
visible in each language edition:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py::test_generic_t2_schedule1_mapped_candidates_are_visible_in_pdfjs
```

To turn supplied values keyed by a proposed semantic field ID into the generic
runtime request, write a JSON object such as
`{"T2:T2-2026:line:002:0:text":"Example Inc."}` and run:

```sh
uv run python -m cra_forms build-bilingual-xfa-fill-request \
  --draft t2-xfa-mapping-draft.json --language en \
  --values t2-values.json --output t2-fill-request.json
uv run python -m cra_forms fill-intake \
  --pdf data/sources/t2/t2-fill-26e.pdf --database build/t2-review.sqlite \
  --request t2-fill-request.json --output t2-filled.pdf
```

The builder resolves only IDs present in the selected language's draft and
carries the exact source PDF hash into the generic request. The proposals stay
review-required; the caller explicitly selects the proposed field IDs to use.

To run the real bilingual T2 structural-intake and no-LLM fill/readback smoke
test yourself:

```sh
uv run pytest -q tests/test_bilingual_xfa_pairs.py::test_real_bilingual_t2_xfa_pair_draft_and_runtime_roundtrip
```

The independent PDF.js appearance gate for that generic T2 XFA path runs in
both languages and is opt-in:
run this after installing the renderer dependencies and browser:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py::test_bilingual_xfa_draft_fill_is_visible_in_pdfjs
```

The public-CLI T4 smoke test checks generic intake, paired shared-path reading,
editable-alias filling, result-schema validation, and populated readback with
common LLM credentials removed from the test environment:

```sh
uv run pytest -q tests/test_generic_intake.py::test_t4_shared_xfa_roundtrip_through_public_cli_without_llm
```

The test intakes the pinned official English/French T2 PDFs, drafts a localized
field candidate, fills corporation name in English, then reads it back. The
generic T4 path recognizes a shared XFA value, fills through the editable
candidate, and rejects a direct write through the protected copy. The protected
copy is retained as shared-dataset evidence; the reviewed T4 contract remains
the authority for its scoped writable fields.

With the PDF.js renderer and Chromium runtime libraries installed, the generic
T4 visible-field check is available as an opt-in test:

```sh
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py::test_generic_t4_shared_xfa_candidate_renders_editable_field
```

## Discover and structurally intake arbitrary indexed PDFs

To smoke-test the public intake and fill/readback path across a live-page
discovery fixture, XFA, native AcroForm, and static-cell PDFs without network
access or LLM credentials, run:

```sh
uv run pytest -q \
  tests/test_harvest_index.py::test_intake_cra_page_runs_public_manifest_free_landing_to_sqlite_pipeline \
  tests/test_generic_runtime.py::test_generic_t1_xfa_cli_intake_fill_readback \
  tests/test_generic_runtime.py::test_generic_t2_xfa_cli_intake_read_fill_readback \
  tests/test_generic_intake.py::test_real_bilingual_t2_manifest_free_cli_intake_exposes_review_candidates \
  tests/test_generic_intake.py::test_t4_shared_xfa_roundtrip_through_public_cli_without_llm \
  tests/test_generic_runtime.py::test_generic_acroform_cli_intake_read_fill_readback \
  tests/test_generic_runtime.py::test_generic_static_cell_cli_fill_readback_without_semantic_mapping
```

This is a smoke test of structural candidates and adapter execution, not a
claim that arbitrary form fields have reviewed tax meanings or executable tax
rules. The bilingual T1 and T2 cases exercise manifest-free intake, fill,
readback, and re-ingestion of the populated PDFs into fresh databases. The T2
case preserves the leading zero in line 001 and exposes a localized written
eligibility rule with unresolved line references. The page-discovery test
supplies pinned HTML/PDF responses locally; the other tests use pinned or
generated PDFs.

The manifest-free `intake-pdf` command stores raw PDF structure and review
candidates without asserting tax semantics. Pages with embedded text are
extracted directly. Image-only pages and image pages with fewer than 30
embedded alphanumeric characters are OCRed with PyMuPDF/Tesseract when the
local Tesseract engine and English/French language data are installed. OCR
text and page bounding boxes are marked `tesseract_ocr`; if OCR is unavailable,
the page retains an explicit status and diagnostic instead of being treated as
empty. Intake and `describe-intake` also report whether the PDF contains a
document signature or CRA Reader Extensions signature; filled document
signatures are rejected, while Reader Extensions invalidation is reported:

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t4/t4-fill-25e.pdf \
  --database build/intake.sqlite
```

For PDFs that also contain blank vector answer cells, add
`--include-static-layout`. This stores conservative cell/label/printed-number
candidates in the same hash-pinned database, and `describe-intake` returns
the static geometry beside native XFA/AcroForm candidates. The cells remain
review-required and non-writable until explicitly mapped.

To start from a single official CRA form landing page, use
`intake-cra-page`. It discovers direct PDF links, selects the sole/highest
confidence candidate (or accepts an exact `--source-url` when the page lists
several), pins both landing-page and PDF hashes, and stores structural evidence
in SQLite without a T1/T2 manifest. `--form-id` and `--title` are optional: an
omitted ID becomes a stable URL-derived key, and an omitted title uses the
official page's first heading as a localized, review-required candidate.
When the official page URL ends in a form-like slug such as `5000-r` or
`t2sch1`, intake also stores that normalized form-number candidate with its
URL and page-hash evidence. It remains review-required and does not replace
the stable URL-derived key.
`--language` is also optional when the official URL path starts with `/en/` or
`/fr/`; without one of those prefixes, pass `--language en` or `--language fr`
explicitly. The resolved source language is stored with the intake evidence.

```sh
uv run python -m cra_forms intake-cra-page \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html \
  --language en \
  --database build/intake.sqlite
```

The result uses `cra-page-intake-result.schema.json`; all extracted field
meaning remains review-required. Repeat the command with `--offline` to replay
the last hash-pinned landing page and PDF; offline mode fails if either snapshot
is missing or has changed.
PDF language detection is independent of the landing-page edition language;
documents with strong English and French text signals are reported as
`bilingual`. When the source page supplies `--language`, that source language
is retained as source metadata and as a fallback for field descriptions whose
own language is unclear. Clear English/French label cues take precedence per
field; the evidence method is stored with each localization.

To run that over the bilingual forms-by-number index, save the current index
inventory with `discover-cra-form-index`, then run resumable batches:

```sh
uv run python -m cra_forms harvest-cra-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --database build/cra-index-intake.sqlite \
  --artifact-dir data/artifacts/index-harvest \
  --limit 100 --workers 6 --include-static-layout
```

Add `--offline` to replay a batch from previously hash-pinned landing-page and
PDF artifacts. Offline mode preflights all required snapshots and refuses to
fetch from the network or substitute a PDF whose hash/source URL differs from
the intake record. It is useful for extractor upgrades and reproducible runs.
If static geometry is already at the current extractor version, a replay that
only upgrades text extraction preserves that geometry instead of recalculating
it.
To test or resume just one pending entry, add `--offline --limit 1 --workers 1`;
repeat the command to advance through the remaining stale entries.
Each JSON result includes a `coverage` object for the selected inventory rows:
`current_intake_complete`, `current_terminal_nonpdf`, and `pending_refresh`
separate current outcomes from failures and entries not yet attempted. This
makes one-item test runs measurable without querying SQLite. The public result
contract is `harvest-cra-index-result.schema.json`.

When an online PDF candidate returns a non-PDF response or HTTP 404, the
harvester tries the next uniquely ranked fillable candidate and records the
rejected URL and reason in
`intake_discoveries.pdf_candidate_rejections_json`. Other network and hash
errors still fail the entry rather than silently selecting an older edition.
When the highest-ranked links tie, the harvester downloads only those tied
candidates and compares SHA-256. It selects a candidate only when the valid
files are byte-identical, or when all but one candidate fail as non-PDF/404;
different valid PDFs remain `ambiguous_pdf_candidates`. A versioned selection
record makes prior ambiguities eligible for one re-evaluation after this
resolver is introduced.

The optional static-layout stage records vector answer cells and, on full-page
raster scans without embedded text, geometric raster-cell candidates alongside
the generic field candidates. Persisted OCR spans can provide candidate labels
with explicit method provenance; raster candidates still cannot be written
until reviewed and mapped. Existing successful entries are upgraded when this
stage is requested and do not need to be reacquired after the current static
extractor version is stored.

Use `--form-id 5000-R` to exercise one bilingual form or repeat `--form-id`
to select a set of forms from the census.

Online batches prioritize indexed forms with no prior intake row before
refreshing older extractor versions. Use `--offline` to replay pinned data;
offline batches retain census order because unseen forms have no local
artifacts yet.

Each completed discovery row is pinned to both the full CRA index snapshot
hash and a fingerprint of that form's title, landing URL, last-updated value,
and listing status. A changed form entry invalidates its completed-row skip;
unrelated edits elsewhere in the index do not trigger a refresh. Each result
reports `refresh_reason`, and the run reports `source_changed_refreshes`. The
refresh can still run offline when its prior landing-page and PDF snapshots
are available, making the source change reproducible without silently
replacing the pinned artifact.

To summarize how far the generic intake pipeline has progressed, use
`report-intake`. It counts raw documents/pages/widgets, OCR outcomes,
field-candidate types and printed identifiers, localized descriptions and
instructions, widget geometry, static-cell candidates, and both landing-page
and PDF-written rule candidates. PDF candidates point to their source text
spans and combined bounding box and remain `review_required` / `text_only`.
It also reports signature status totals and each PDF's signature evidence, so
older `not_assessed` artifacts are visible during refresh. Its index summary
counts entries whose latest intake run used the active signature-policy
version, and each artifact carries the same current/stale assessment flag,
matching the harvester's replay decision for indexed and local PDFs.
Explicit printed line/box mentions inside those rules are stored separately
with leading-zero-preserving identifiers and unresolved target status. The
last full-corpus v12 snapshot had 30,549 PDF rule candidates and 16,899 such
mentions. Exact same-document printed-identifier or checkbox-option matches
suggest 29,189 field candidates; they remain unresolved because one printed
identifier can match multiple fields and a prose mention may be a source,
destination, or condition. This does not turn tax prose into executable logic
or resolve a mention to a destination field. Reference records also carry
review-only `source`, `destination`, or `unspecified` role candidates from
bilingual preposition and action cues. Current corpus counts are 3,787 source,
9,376 destination, and 3,736 unspecified; every role remains a candidate for
review.
Its result is validated against
`generic-intake-coverage-report.schema.json`; candidate counts are evidence of
extraction coverage, not approved semantic mappings or tax validation. Once
bilingual XFA drafts are persisted, the same report includes proposal-set,
common-field, localized-record, review-status, and per-form counts; it reports
unreviewed proposals separately from raw extracted candidates.

```sh
uv run python -m cra_forms report-intake \
  --database build/cra-index-intake.sqlite \
  --output build/cra-index-intake-coverage.json
```

The latest full-corpus structural snapshot is
`specs/evidence/cra-index-intake-v13-structural-report.json`. PDF-rule extractor
v11 joins tightly aligned wrapped lines after bilingual directive openings,
including bullet-prefixed directions and `To claim` / `Pour demander` filing
instructions, while retaining source spans and combined bounding boxes.
Static-layout v13 adds French `Prénom` as a text cue; the full v12-to-v13
update reused pinned labels and geometry across the corpus. The report confirms
all 2,477 unique PDFs and 2,480 indexed PDF
entries are current at v13, with 54 terminal no-PDF outcomes and zero pending
refreshes. It retains historical runs: 12,379 versioned reports total, with
134,149 candidates and 6,918 pair suggestions in the current v13 runs. The
same corpus contains 30,549
review-required PDF rule candidates, 16,899 unresolved printed line/box
mentions, and 29,189 unresolved same-document field-match suggestions. The
mentions have 3,787 source, 9,376 destination, and 3,736 unspecified role
candidates. The corpus also has 552 explicit amount-letter phrases and 220
same-document field-path suggestions. A page number in the rule constrains
candidate widgets to that page; without one, exact path-leaf matches remain
ambiguous candidates. All phrase-to-field suggestions remain unresolved and
require review. There are 2,415 unresolved source/destination links derived
from printed-reference direction cues and 24 additional same-rule
source-to-destination relationship candidates; their field endpoints remain
candidate lists, and none is resolved.
Candidate localizations carry their own language tag and the evidence method used to
assign it, which can differ from the document's overall `bilingual` status.
The same language tag and method are included in `read-intake` and
`fill-intake` field results. Each field candidate also reports whether it is
an AcroForm widget, an XFA field with a recognized UI control, or an XFA field
without one; that role is structural evidence, not semantic approval.

Query the extracted, review-required field candidates by index identity or PDF
hash:

```sh
uv run python -m cra_forms describe-intake \
  --database build/cra-index-intake.sqlite \
  --form-id 5000-R --language fr
```

This discovers direct PDF links, selects a uniquely ranked candidate, and
stores page text, text-span geometry, AcroForm widgets, nearby text evidence,
XFA template paths/labels/types/binding candidates, and CRA index provenance
in SQLite. It also builds review-only field candidates with localized labels,
printed line/box cues, type candidates, and widget geometry; query them with
`describe-intake`. When a page lists several editions of the same resource type,
explicit link-label or filename years rank newer PDFs ahead of older ones.
Ambiguous or absent PDFs are
recorded. Repeated PDF bytes are deduplicated while retaining each
index-to-document source relationship.
Entries remain review-required. Generic structural intake does not approve
semantic field mappings or provide tax-rule validation; reading and filling
work only for supported native or reviewed static adapters. Details and
limitations are in [the generic intake spec](specs/generic-pdf-intake.md).

To exercise the no-network page-to-SQLite-to-PDF read/fill/readback path:

```sh
uv run pytest -q \
  tests/test_harvest_index.py::test_intake_cra_page_runs_public_manifest_free_landing_to_sqlite_pipeline
```

To inspect one local CRA PDF yourself, use a fresh database and query its
review-required candidates:

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t4/t4-fill-25e.pdf --form-id T4 --language en \
  --database build/my-intake.sqlite
uv run python -m cra_forms describe-intake \
  --database build/my-intake.sqlite --form-id T4 --language en
```

The same no-LLM command works on the pinned T2 return in either official
language. `describe-intake` includes `pdf_rule_candidates` with page/span IDs,
bounding boxes, extraction method, and review-only status:

```sh
uv run python -m cra_forms intake-pdf \
  --pdf data/sources/t2/t2-fill-26e.pdf --form-id T2 --language en \
  --database build/t2-intake.sqlite
uv run python -m cra_forms describe-intake \
  --database build/t2-intake.sqlite --form-id T2 --language en \
  > build/t2-intake-en.json
uv run python -m cra_forms report-intake \
  --database build/t2-intake.sqlite --output build/t2-intake-coverage.json
```

For French, use `t2-fill-26f.pdf` and pass `--language fr` on both intake and
describe commands.

## Ingest the pinned fixture offline

To build one reproducible SQLite catalog from every pinned PDF manifest and
its matching PDF under `data/sources/`, use the batch command:

```sh
uv run python -m cra_forms ingest-tree \
  --root data/sources --database build/catalog.sqlite
```

The command scans manifests in sorted relative-path order, uses a sibling PDF
when present or resolves a hash-addressed PDF elsewhere under the source root,
verifies its pinned SHA-256 through the normal ingestion path, and checks SQLite
foreign keys and integrity. It stages the complete catalog beside the target
and replaces the target only after all artifacts pass. A failed fetch, hash,
parse, or database check leaves an existing catalog untouched. The operation is
offline when every manifest has its matching PDF in the source tree; for live
fetching, use the single-artifact `ingest` command below or acquire the pinned
PDFs first. If a schedule landing page has no purpose text, ingestion recognizes
an explicit English or French use-schedule bullet at the start of the PDF and
stores it as a localized review-required candidate with PDF URL/hash provenance.

To ingest just one artifact, run:

```sh
uv run python -m cra_forms ingest \
  --manifest data/sources/t2/t2-fill-26e.manifest.json \
  --pdf data/sources/t2/t2-fill-26e.pdf \
  --database build/catalog.sqlite
```

The manifest pins the official CRA URL and expected SHA-256. To fetch the pinned artifact from CRA instead, omit `--pdf`; the CLI stores it by content hash under `data/artifacts/` (or `--artifact-dir`). Fetching needs network access. It tries Python `requests` first and falls back to HTTPS-only HTTP/1.1 `curl` if that transport fails; install `curl` when using the fallback. Both paths check the PDF signature, 50 MB size limit, and manifest hash before storing. Ingestion emits a JSON summary on stdout.

For page-to-SQLite intake without writing a manifest by hand, use `ingest-page`:

```sh
uv run python -m cra_forms ingest-page \
  --discovery-page data/sources/t2short/t2short-discovery-19e.json \
  --role return --edition T2SHORT-2019 --source-url '<exact CRA PDF URL>' \
  --manifest-output /tmp/T2SHORT-2019-en.manifest.json \
  --database build/catalog.sqlite
```

The command builds the manifest from saved discovery evidence, fetches and
hash-pins the chosen official PDF, then ingests it into SQLite. `--url` can
replace `--discovery-page` to discover a live landing page; `--form-id`,
`--family`, and `--language` are then required. Select the edition explicitly,
and pass `--source-url` when discovery found multiple PDF candidates. This is
deterministic intake, not automatic semantic understanding: unfamiliar fields
are recorded as structural evidence and review candidates, not silently
promoted into a writable contract.

For a bounded package crawl, `ingest-crawl` batches the selected editions into
one source tree and uses the atomic `ingest-tree` catalog replay. The selection
file makes edition, role, and any ambiguous PDF choice explicit; local `pdf_path`
entries are optional and allow offline replay:

```json
{
  "forms": {
    "T2SHORT:en": {
      "edition": "T2SHORT-2019",
      "role": "return",
      "source_url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2short/t2short-fill-19e.pdf"
    }
  }
}
```

```sh
uv run python -m cra_forms ingest-crawl \
  --crawl package-crawl.json --selection editions.json \
  --source-root data/sources/selected-t2-package \
  --database build/catalog.sqlite
```

The key format is `FORM_ID:language`. Unselected crawl pages are not ingested.
Use a dedicated source tree; conflicting existing PDFs or manifests are
rejected. Database replay commits only after every manifest/PDF and SQLite
integrity check succeeds. The JSON result includes one `document_reports` row
per artifact, with read/fill capability states and semantic/structural counts.
Add `--include-document-coverage` for the detailed accounting status and
bounded samples of unmapped PDF/XFA fields; this is more expensive on large
batches. Use `cra-forms report` for complete catalog-wide exception queues.

Run the XFA runtime against every catalogued artifact in a source tree and
write a hash-verified per-artifact report with:

```sh
uv run python -m cra_forms audit-xfa-reads \
  --database build/catalog.sqlite \
  --source-root data/sources \
  --output build/catalog-xfa-read-audit.json
```

The command indexes local PDFs by content hash, including content-addressed
artifact directories, then records read status, capability, unresolved-field
counts, and per-artifact failures. It exits nonzero when any catalogued XFA
artifact lacks a matching local PDF or fails at runtime. A `partial` read is a
successful audit result, not full-form support.

When a `package` result already lists linked forms, `ingest-package` uses that
sourced inventory to select crawl pages. Supply a reviewed edition plan keyed
only by linked form ID, or use `--manifest-root` to resolve only exact source
URL matches to hash-pinned manifests already in the local tree:

```json
{
  "forms": {
    "5006-C": {
      "edition": "5006-C-2025",
      "role": "schedule",
      "source_url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/5006-c/5006-c-fill-25e.pdf"
    }
  }
}
```

```sh
uv run python -m cra_forms ingest-package \
  --crawl package-crawl.json --package package-result.json \
  --edition-plan editions.json --source-root data/sources/selected-t1-package \
  --database build/catalog.sqlite
```

```sh
uv run python -m cra_forms ingest-package \
  --crawl package-crawl.json --package package-result.json \
  --manifest-root data/sources --source-root data/sources/selected-t1-package \
  --database build/catalog.sqlite
```

Both modes accept only PDF URLs present in the package candidate's sourced
fillable-PDF list and match the exact form/language/landing page in the crawl.
The automatic mode requires exactly one same-form/language/URL pinned manifest
and a local PDF whose hash matches that manifest; unresolved candidates are
reported rather than guessed. The explicit mode requires edition and role
decisions. Include `pdf_path` for an offline local copy in an explicit plan.

For T2's published schedule index, `ingest-t2-inventory` consumes the bilingual
`discover_t2_schedule_inventory` result. Supply an explicit edition plan keyed
by `T2SCH-form:language`, or let it resolve only exact URL matches to pinned
manifests already present in a source tree:

```sh
uv run python -m cra_forms ingest-t2-inventory \
  --inventory specs/evidence/discovery-t2-schedules.json \
  --edition-plan t2-schedule-editions.json \
  --source-root data/sources/selected-t2-schedules \
  --database build/catalog.sqlite
```

```sh
uv run python -m cra_forms ingest-t2-inventory \
  --inventory specs/evidence/discovery-t2-schedules.json \
  --manifest-root data/sources \
  --source-root data/sources/selected-t2-schedules \
  --database build/catalog.sqlite
```

Automatic resolution requires exact form ID, language, and official PDF URL
matches, a hash-valid local PDF, and a schedule role in the pinned manifest.
The command reports unresolved inventory entries (including unpublished
schedules) and uses the same atomic tree ingestion as package batches.

For broad T2 index intake, `--candidate-first` selects the first fillable PDF
resource listed on each localized CRA page only when the English and French
filenames match. The resulting edition identity is explicitly a candidate;
applicability remains `not_evaluated`. Use
`--exclude-pinned-manifest-root data/sources` to avoid ingesting artifacts
already represented by exact URL/hash-pinned manifests. Candidate selections
are reported as review-required. Downloads run with bounded concurrency and
replay can reuse already hash-verified files from a partially materialized
source tree.

Reviewed printed-identifier corrections can be supplied as a JSON file validated against `specs/schemas/mapping-override-request.schema.json`:

```sh
uv run python -m cra_forms ingest --manifest manifest.json --pdf form.pdf \
  --mapping-overrides reviewed-overrides.json --database build/catalog.sqlite
```

The override must name the exact PDF SHA-256 and one unambiguous XFA template path. It is stored separately from raw PDF/XFA evidence and replayed only for that exact artifact and raw field fingerprint. See `specs/story-mapping-overrides.md`.

When a new edition is catalogued, `draft-override-migration` reports exact raw-field fingerprint matches for reviewer re-evaluation. It never applies old corrections; changed fields and missing paths remain manual review items. The draft contract and example are documented in `specs/story-mapping-overrides.md`.

The current fixture has 9 pages, 391 raw PDF field-tree entries, 368 widgets, and an XFA package. Those are structural counts, not semantic field completeness. No taxpayer data or completed returns are included.

The current French counterpart is pinned in `data/sources/t2/t2-fill-26f.manifest.json` and `data/sources/t2/t2-fill-26f.pdf`; ingest it into the same database with the same command and the `26f` paths. Both languages expose 318 semantic fields with language-specific descriptions and PDF/XFA paths. The scoped contract includes 317 writable fields and one protected read-only `RC` program-account component. Public CLI tests read the blank form, fill all 317 writable values, verify exact readback, preserve the read-only value, and reject attempts to overwrite it; PDF.js independently checks all writable values and choice states in both languages. The edition's 14 action, note, and warning controls remain classified exclusions. This scope validates data types and bindings but does not execute tax calculations or attachment conditions. See [the T2 bilingual edition story](specs/story-t2-bilingual-edition.md).

The T2 manifests also pin the official English/French 2025 T4012 guide pages for lines 060/061, with local hash-addressed HTML snapshots under `data/sources/t2/guides/`. Ingest the guide section after the corresponding T2 PDF is catalogued:

```sh
uv run python -m cra_forms ingest-guide \
  --manifest data/sources/t2/t2-fill-26e.manifest.json --language en \
  --html data/sources/t2/guides/488babc631f77c7dd0b796bd20085e4e678c9bc804315938da1ebd723da5b50e.html \
  --database build/catalog.sqlite
```

Omit `--html` to fetch the current guide response. Each response is retained by its SHA-256 and recorded as a source version; CRA's Akamai telemetry varies between requests, so live responses are versioned independently of the checked-in snapshot. Supplying `--html` uses the manifest-pinned local snapshot and verifies its hash. `describe --form T2 --edition T2-2025-and-later-2026-05-04 --language en|fr` returns the extracted section text, its source/hash, and candidate links to lines 060/061. The text remains review-required and `not_encoded`; no tax logic is inferred.

Build an evidence-backed return package inventory after ingesting the main return and any supporting forms you want to resolve:

```sh
uv run python -m cra_forms package --form T2 \
  --edition T2-2025-and-later-2026-05-04 --language en \
  --database build/catalog.sqlite
```

The result preserves supplied context and sourced T1 slip/T2 schedule candidates, indicates whether candidate forms are catalogued, and leaves applicability `not_evaluated`. See `specs/schemas/package-result.schema.json`.

Fill a selected return and produce a package-level readback report with `fill-package`. The request is JSON matching `specs/schemas/package-fill-request.schema.json`; [this synthetic T2 request](specs/examples/t2-fill-request.en.json) shows a runnable example:

```sh
uv run python -m cra_forms fill-package \
  --request specs/examples/t2-fill-request.en.json --database build/catalog.sqlite
```

The command writes the selected return only after the normal fill path validates and reads every supplied value back. Requests may also name catalogued supporting-input PDFs, selected field IDs to read, and explicit field-to-field transfers. Each transfer must match a sourced cross-reference in SQLite; the runner copies values and does not aggregate repeated slips or calculate tax. Its report includes source hashes/readbacks, transfer evidence, sourced package candidates, and unresolved applicability. It does not fill unbound schedules or mark the overall package complete. See `specs/story-package-fill.md` and `specs/schemas/package-fill-result.schema.json`.

To inspect an edition change after cataloguing two editions of the same form, use `diff-editions`:

```sh
uv run python -m cra_forms diff-editions --form T2 \
  --from-edition T2-2025-and-later-2026-05-04 \
  --to-edition T2-next-edition --language en --database build/catalog.sqlite
```

The review-required result compares normalized fields, sourced rules, bindings, widget geometry, and page geometry. It never promotes or invalidates mappings automatically. See `specs/story-edition-diff.md` and `specs/schemas/edition-diff-result.schema.json`.

## T1/T4/T4A bilingual fixture ingest

Run the same CLI once per pinned manifest, using one database to accumulate the catalog:

```sh
uv run python -m cra_forms ingest --manifest data/sources/t4/t4-fill-25e.manifest.json --pdf data/sources/t4/t4-fill-25e.pdf --database build/catalog.sqlite
uv run python -m cra_forms ingest --manifest data/sources/t4/t4-fill-25f.manifest.json --pdf data/sources/t4/t4-fill-25f.pdf --database build/catalog.sqlite
uv run python -m cra_forms ingest --manifest data/sources/t4a/t4a-fill-25e.manifest.json --pdf data/sources/t4a/t4a-fill-25e.pdf --database build/catalog.sqlite
uv run python -m cra_forms ingest --manifest data/sources/t4a/t4a-fill-25f.manifest.json --pdf data/sources/t4a/t4a-fill-25f.pdf --database build/catalog.sqlite
uv run python -m cra_forms ingest --manifest data/sources/t1-ontario/5006-r-fill-25e.manifest.json --pdf data/sources/t1-ontario/5006-r-fill-25e.pdf --database build/catalog.sqlite
uv run python -m cra_forms ingest --manifest data/sources/t1-ontario/5006-r-fill-25f.manifest.json --pdf data/sources/t1-ontario/5006-r-fill-25f.pdf --database build/catalog.sqlite
```

The SQLite catalog extracts evidence-backed references from T1 line 10100 to T4 box 14, line 10120 to T4 box 42, and line 20600 to T4A box 034. T4/T4A generic “other information” inputs are modeled as paired code/amount row slots, so the box code is verified before transfer. A French T4 box 52 label/field-path mismatch stays unresolved; the bilingual T4A box 034 path is available for line 20600. See [fixture inspection](/specs/t1-t2-fixture-inspection.md) for observed capabilities and limitations.

## T2 Schedule 100 and GIFI codes

The bilingual Schedule 100 PDFs are catalogued as T2 schedules:

```sh
uv run python -m cra_forms ingest --manifest data/sources/t2-schedules/t2sch100-fill-20e.manifest.json --pdf data/sources/t2-schedules/t2sch100-fill-20e.pdf --database build/catalog.sqlite
uv run python -m cra_forms ingest --manifest data/sources/t2-schedules/t2sch100-fill-20f.manifest.json --pdf data/sources/t2-schedules/t2sch100-fill-20f.pdf --database build/catalog.sqlite
```

`describe --form T2SCH100 --edition T2SCH100-2020-fillable-1998-and-later --language en|fr` includes the 56 localized GIFI descriptions printed on page 2 and 221 semantic fields with widget geometry. The public CLI reads all fields, fills and reads back 220 writable values through exact AcroForm bindings, and preserves the protected GIFI identifier. Dynamic code inputs include a machine-readable lookup reference to the localized GIFI list. The printed descriptions are a common-code list, not the full GIFI catalogue; GIFI guidance remains evidence and is not accounting validation. See [Schedule 100 scoped ingestion](specs/t2-schedule100-ingestion.md).

`describe --form T2 --edition T2-2025-and-later-2026-05-04 --language en` includes schedule references captured from the return PDF and explicit conditional attachment statements as localized rule candidates. Missing schedule artifacts remain unresolved; all extracted rules are written-only. See [T2 dependency inspection](/specs/t2-dependency-inspection.md).

## Query an agent-executable contract

```sh
uv run python -m cra_forms describe \
  --form 5006-R --edition 5006-R-2025-Ontario --language en \
  --database build/catalog.sqlite
```

The command emits JSON with the form family/role, localized purpose and landing page, edition/artifact hashes and URLs, capability status, page geometry/text status, XFA field descriptions/types, ordered choice values and localized labels, and dataset path candidates, widget rectangles, source-backed field references, dependencies, written-only rules linked to fields when mappings are unambiguous, and explicit digit/letter-count entry hints when the accessible label provides them. Successful `ingest`, `describe`, and `fill` results carry `contract_version: "1"`; `read` uses `contract_version: "2"` for its value/exclusion contract. Every result includes an operation name. Failures return a JSON object on stderr with a stable error code and human-readable message; schemas are in [specs/schemas](specs/schemas).

## Review XFA mapping proposals

`draft-xfa-mappings` builds review-required semantic and PDF-binding candidates from a catalogued XFA artifact. It never writes semantic mappings to SQLite. To convert explicit decisions into manifest-ready mappings, give `review-xfa-mappings` the proposal and a JSON file containing a non-empty reviewer and one decision for every candidate. Each decision has this shape:

```json
{"reviewer":"reviewer-id","decisions":[{"template_path":"form1.Page1.Corp_Nm","decision":"approve","semantic_key":"corporation_name","value_type":"text"}]}
```

For a `field_key` approval, provide the reviewed `semantic_key` and `value_type`. For a printed identifier, provide `identifier_kind: "line"`, `"box"`, or `"amount_code"`, its `printed_identifier`, optional zero-based `occurrence`, and `value_type`. XFA dataset binding is the default. A reviewer may explicitly choose `binding_mode: "acroform_only"` only when the artifact reports no XFA dataset binding and has a unique PDF widget; this writes the AcroForm value without claiming an XFA dataset write. Exclusions require a rationale. By default, the command writes a fragment with `applied_to_catalog: false` and `capability_promoted: false`. Add `--manifest-input path/to/source.manifest.json` to merge approved mappings into a new manifest. The merge requires exact matches on PDF hash, form ID, edition, and language and retains reviewer attribution; the new manifest still passes through normal `ingest` mapping and capability gates. Schedule 88 exercises this reviewer-to-manifest-to-ingest flow, and Schedule 301 exercises both binding modes.

To produce a deterministic review queue for every XFA artifact already in a catalog, run:

```sh
uv run python -m cra_forms draft-xfa-mapping-queue \
  --database build/catalog.sqlite \
  --output-dir build/xfa-review-queue
```

The command writes one proposal per artifact hash and an `index.json` with candidate, binding, and failure counts. Every candidate remains `review_required`; the stage is read-only and cannot create semantic mappings or promote read/fill capability. The queue can be regenerated after each catalog replay.

After every XFA field and widget is mapped or explicitly classified, a manifest may declare `capability_scope.verification_mode: "catalog-evidence-v1"`. Ingestion checks the declared field/widget counts and exact unresolved XFA paths against SQLite; it only accepts recognized non-tax control reasons, not unresolved semantic fields. Schedule 301's bilingual regression uses this gate to promote read/fill support after ten fields roundtrip and the Clear Data and Help controls are accounted for.

For a paired-language edition, `suggest-bilingual-xfa-reuse` can carry reviewed field identities across exact shared template paths. With `--source-proposal`, it can also suggest a translated-path match when same-page widget geometry gives a mutual, unique nearest-neighbor pair within 10 PDF points and the input type agrees. Geometry-based matches are review candidates, not approvals, and report both source and target paths. On Schedule 88 this produces ten candidates: three exact paths and seven geometry matches. The full regression routes those through explicit review, fresh French ingestion, and ten-field PDF fill/readback. The suggestion command itself does not mutate SQLite or approve mappings.

## Read and fill a selected XFA field

`read` requires the catalog and PDF. It resolves form, edition and language from the PDF's XFA template fingerprint; any of these can also be supplied as an identity hint. If the catalog contains multiple matching artifacts, the command reports the candidates and requires a narrowing hint. Each read result reports how many normalized fields it returned alongside the artifact's read/fill capability and any unclassified PDF fields, widgets, or XFA paths. Thus `complete_for_selected_fields` means every requested field was read; consult `coverage` before treating that as complete form coverage. `fill` still requires the form, edition and language explicitly. For fields with unique printed identifiers, field IDs are edition-scoped semantic IDs from `describe`; unnormalized raw fields retain their artifact-specific XFA template path. A fill request is a JSON object mapping those IDs to string values; the CLI rejects unknown, ambiguous, read-only, and unsupported-type fields and writes to a separate output PDF. It permits an exact raw XFA template path when the catalog has a unique writable dataset binding, even before a semantic mapping is reviewed; the result reports readback and `tax_validation_status: not_implemented`.

On an XFA PDF whose semantic mappings are still under review, `read` can return values for structurally bound fields together with their accessible labels, input-type candidates, dataset paths, and widget geometry. `fill` can write a supplied value by exact raw XFA template path under the same unique-binding constraint. Such a result remains `partial` and reports `unsupported_xfa` capability until the full artifact is accounted for; unresolved fields are returned with explicit statuses rather than treated as validated tax values. If a candidate dataset path is missing or ambiguous, that field reports `dataset_value_unavailable` and other fields continue to be read. Bilingual regressions on T1 Schedule 3 and T2 Schedule 301 prove that describe/fill/readback works without an LLM for selected fields on fresh structural ingests, while preserving the unsupported capability state.

```sh
uv run python -m cra_forms read --pdf completed.pdf \
  --database build/catalog.sqlite \
  --field T2:T2-2025-and-later-2026-05-04:line:011:0:text

printf '%s\n' '{"T2:T2-2025-and-later-2026-05-04:line:011:0:text":"123 Example Street"}' > values.json
uv run python -m cra_forms fill --template data/sources/t2/t2-fill-26e.pdf \
  --values values.json --output filled.pdf --form T2 \
  --edition T2-2025-and-later-2026-05-04 --language en \
  --database build/catalog.sqlite
```

The runtime verifies the XFA template fingerprint; `fill` additionally requires the exact catalogued blank-template bytes. If multiple artifacts share an edition and language, pass `--artifact-sha256` from `describe` to select one. It writes the dataset and explicit AcroForm `/V` value and checks both through readback. The fill report includes source-template and generated-output SHA-256 values plus a deterministic `mapping_sha256` for the catalog rows used. It also reports signature handling: completed document signatures are rejected, while CRA Reader Extensions signatures are explicitly reported as invalidated by filling. Package reports preserve these details for every generated document. It does not execute XFA scripts or validate tax rules. An optional independent PDF.js checker verifies a selected field against a blank baseline and can save a screenshot; the current T2 line 011 example is in [render evidence](/specs/story-rendered-appearance.md).

Choice fields require a unique dataset binding and completely paired XFA saved-value/label options. Supply the stored value, not its display label. For example, the T1 Ontario residence selector stores `ON` and displays `Ontario`:

```json
{"form1.Page1.Residence_Info.Prov_DropDown-Residence":"ON"}
```

`describe` returns both `option_value` and `option_label`; blank placeholders and visual separators are excluded from valid choices.

To enable the independent-renderer check, install the pinned optional Node tools and Playwright's Chromium browser (Linux may need the libraries listed by `npx playwright install-deps chromium`):

```sh
cd tools/pdfjs-xfa-renderer
npm ci
npx playwright install chromium
cd ../..
CRA_PDFJS_RENDER=1 uv run python -m pytest -q tests/test_pdfjs_render.py
```

The checker only reports a pass for the selected field/value and renderer. It does not claim Adobe Reader parity or whole-form readiness.
