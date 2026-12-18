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

Each entry has `field_name`, an expected state, and integer `page_index`. Use `expected_value` for text/value controls, `expected_checked` for a single checkbox or radio input, `expected_selected_index` for a choice group rendered as checkboxes or radios, or `expected_radio_index` for a radio group. Value controls may specify `expected_initial_value` when the source PDF intentionally prepopulates the field; otherwise the checker requires a blank baseline. The report includes the template/output hashes and a visibility/value/state result with viewport geometry for every field.

To run its pytest integration test from the repository root, set `CRA_PDFJS_RENDER=1` before running `tests/test_pdfjs_render.py`.

`check_static_text.mjs` independently checks inserted text in standard-print PDFs without launching Chromium. Pass `--pdf` and a `--checks-json` array containing `page_index`, exact `text`, and the expected top-left PDF-point `bbox` for each text item. It uses PDF.js `getTextContent` and verifies item placement against each mapped cell. The bilingual T2203 Part 5 line 1 integration test demonstrates this check; it verifies parsed text-layer placement, not pixels or OCR.

`check_static_visual.mjs` renders a blank baseline and filled standard-print PDF with PDF.js and `@napi-rs/canvas`, then checks that raster changes occur inside each supplied cell rectangle and stay within a small tolerance outside it. Its report includes both PDF hashes and the PDF.js version. The generic 5000-R intake regression combines this raster check with text-layer placement and exact CLI output-hash verification.
