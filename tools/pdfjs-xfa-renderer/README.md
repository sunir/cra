# PDF.js XFA appearance check

These optional checkers use pinned Mozilla PDF.js and Playwright Chromium to inspect filled PDFs against a blank baseline. They require Node.js 20.16+ and a Playwright Chromium installation. On Linux, use `npx playwright install-deps chromium` to see/install the browser's OS library dependencies.

```sh
npm ci
npx playwright install chromium
npm run render-check -- \
  --baseline-pdf ../../data/sources/t2/t2-fill-26e.pdf \
  --pdf /path/to/filled-t2.pdf \
  --field-name form1.Page1.ID_Sub.Left_sub.Field_011 \
  --expected '123 Example Street' \
  --screenshot ../../specs/evidence/t2-line-011-pdfjs.png
```

The field path is matched after removing PDF.js's occurrence indices (for example `[0]`) and must resolve to exactly one control. Pure XFA controls have no AcroForm name, so use their exact localized accessible label with `--field-label` and include the catalog template path with `--template-path`. The baseline must be blank; the output value must match exactly and its field must be visible in the viewport. The JSON report includes the rendered virtual page, a top-left PDF-point bounding box, page dimensions, renderer version, and both input hashes. Import a successful report with `cra-forms ingest-xfa-geometry --database catalog.sqlite --report report.json`. The checker does not execute XFA JavaScript, establish Adobe Reader parity, or grant whole-form read/fill readiness.

For a full data-field matrix, `render-batch-check` accepts a JSON array sorted by `page_index` (and optionally `widget_index`) so virtualized XFA pages are checked in document order:

```sh
npm run render-batch-check -- \
  --baseline-pdf ../../data/sources/t2-schedules/t2sch1-fill-25e.pdf \
  --pdf /path/to/filled-t2sch1.pdf \
  --fields-json /path/to/expected-fields.json
```

Each entry has `field_name`, an expected state, and integer `page_index`. Use `expected_value` for text/value controls, `expected_checked` for a single checkbox or radio input, `expected_selected_index` for a choice group rendered as checkboxes or radios, or `expected_radio_index` for a radio group. Value controls may specify `expected_initial_value` when the source PDF intentionally prepopulates the field; otherwise the checker requires a blank baseline. The report includes the template/output hashes and a visibility/value/state result for every field, with both viewport CSS-pixel geometry and page-relative top-left PDF-point geometry (`page_index`, `bbox_page_top_left_pdf_points`, and `page_size_pdf_points`). This geometry is renderer evidence for the checked PDF.js control; it does not approve a semantic field mapping by itself.

For pure XFA controls with no native field name, an expected-field entry can select the rendered control by exact localized `field_label`; include its raw XFA `template_path` as provenance. Named controls can keep using `field_name` and add the same path/label identity when it matches one raw XFA instance. If the same accessible label occurs more than once, `field_match_index` selects a zero-based matching occurrence. Run:

```sh
cra-forms ingest-xfa-geometry-batch --database catalog.sqlite --report batch-report.json
```

The importer verifies the source hash, PDF.js appearance status, page-bounded coordinates, and a unique raw XFA path/label pair before atomically saving any records. Entries that omit either XFA identity value remain appearance-checked but are not imported; this is useful for grouped controls whose one semantic value spans multiple raw paths. Imported geometry remains `review_required` and does not promote semantic or fill support.

The same report can be attached to an unclassified generic-intake document (without a catalog manifest):

```sh
cra-forms ingest-intake-xfa-geometry-batch --database intake.sqlite --report batch-report.json
cra-forms describe-intake --database intake.sqlite --sha256 TEMPLATE_SHA256
```

The generic importer requires the report's template hash to identify an XFA document already in the intake database. Every imported XFA path/label must resolve to exactly one generic candidate; it validates the complete report before writing. The boxes then appear as `rendered_geometry_candidates` in generic intake descriptions and XFA read results, with `review_required` status. This batch mode only stores boxes for the fields selected and verified in the render batch; use the discovery mode below to inventory unchecked controls geometrically.

For XFA PDFs, `--discover-controls true` inventories visible controls directly from a blank baseline, without a field list or values:

```sh
npm run render-batch-check -- \
  --baseline-pdf /path/to/blank-xfa.pdf \
  --discover-controls true \
  --output-json discovered-controls.json
cra-forms ingest-intake-xfa-geometry-discovery \
  --database intake.sqlite --report discovered-controls.json
```

The discovery importer first joins exact accessible labels to unique raw XFA candidates. For unlabeled or repeated-label controls between two such matches, it can also use PDF.js's generated XFA field-ID order when the anchor order is monotonic, raw candidates and rendered controls in the gap match one-for-one, and control types agree. Any gap that fails these checks remains unresolved and is counted; no positional guess is written. Discovery is geometry evidence only: it does not verify field values, assign printed box/line semantics, or promote fill readiness. The bilingual T1135 geometry-only regression discovers and stores all 125 raw XFA UI candidates in both editions: English maps five by anchored order and French maps eight; the rest map by exact labels.

To carry discovered boxes from generic intake into an already-ingested catalog artifact, run `promote-intake-xfa-geometry --intake-database intake.sqlite --catalog-database catalog.sqlite --sha256 <blank-pdf-sha256>`. The command validates the same PDF hash, then requires an exact XFA path, accessible-label, and input-type match to a unique catalog instance. Ambiguous rows stay in the unresolved report. Promoted boxes remain review-required geometry evidence and do not approve semantic mappings or fill behavior. Browser-backed E2Es verify promotion of all 125 T1135, 338 T2, and 262 federal T1 controls per exercised language into their catalog databases without a second renderer pass.

Hybrid T2 PDFs can expose native XFA field names instead of accessible labels. Discovery also normalizes XFA occurrence indices to match exact raw template paths, accepts a unique ordered path subsequence for renderer-added wrapper subforms, and maps radio groups to `OptionN` children only when group size and control types agree. The federal T2 integration discovers and stores 338 control boxes; 30 additional raw nodes have no separate rendered widget and remain unboxed. These geometry matches remain review-required.

The bilingual 2025 federal T1 5000-R PDFs expose no accessible labels in PDF.js. Their 262 visible controls map through normalized raw XFA paths and complete checkbox/radio option groups. The discovery renderer allows XFA layers additional time to populate after page scrolling; this prevents late controls from being missed on these 8-page returns. Thirty-two raw XFA candidates per edition have no separate visible widget and remain unboxed.

When repeated XFA instances have native names that differ only by `[n]` indices,
the checker normally treats them as one group after removing those indices. To
verify one instance at a time, provide `widget_occurrence` with the zero-based
position among controls with that normalized name. This selector is for scalar
value fields; choice groups continue to use their ordered group checks.

To run its pytest integration test from the repository root, set `CRA_PDFJS_RENDER=1` before running `tests/test_pdfjs_render.py`.

`check_static_text.mjs` independently checks inserted text in standard-print PDFs without launching Chromium. Pass `--pdf` and a `--checks-json` array containing `page_index`, exact `text`, and the expected top-left PDF-point `bbox` for each text item. It uses PDF.js `getTextContent` and verifies item placement against each mapped cell. The bilingual T2203 Part 5 line 1 integration test demonstrates this check; it verifies parsed text-layer placement, not pixels or OCR.

`check_static_visual.mjs` renders a blank baseline and filled standard-print PDF with PDF.js and `@napi-rs/canvas`, then checks that raster changes occur inside each supplied cell rectangle and stay within a small tolerance outside it. Its report includes both PDF hashes and the PDF.js version. The generic 5000-R intake regression combines this raster check with text-layer placement and exact CLI output-hash verification.
