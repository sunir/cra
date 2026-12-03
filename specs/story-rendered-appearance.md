# Story: independently check rendered field appearance

The priority tax and employer-summary PDFs now have appearance evidence for
all supported generic writable candidates: the English and French 2025 T776
and T1032 PDFs, 2026 T4 and T5 summaries, and 2025 T4A summary all passed the
PDF.js blank-baseline/output comparison. The run covered 10 form-language
cases and every candidate written by the corresponding full-roundtrip test.
This does not make heuristic semantic labels reviewed, establish Adobe Reader
parity, or verify tax calculations. Reproduce it with:

```sh
CRA_PDFJS_RENDER=1 LD_LIBRARY_PATH=/tmp/cra-pdfjs-libs/extract/usr/lib/x86_64-linux-gnu \
  uv run --active pytest -q \
  tests/test_t1_supporting_intake.py::test_t4sum_all_supported_candidates_roundtrip_without_semantic_manifest \
  tests/test_t1_supporting_intake.py::test_t5sum_all_supported_candidates_roundtrip_without_semantic_manifest \
  tests/test_t1_supporting_intake.py::test_t4asum_all_supported_candidates_roundtrip_without_semantic_manifest \
  tests/test_t1_supporting_intake.py::test_t776_all_supported_candidates_roundtrip_without_semantic_manifest \
  tests/test_t1_supporting_intake.py::test_t1032_all_supported_candidates_roundtrip_without_semantic_manifest
```

The opt-in renderer matrix also covers every choice for T2 return radio enum lines 040 and 085 in English and French, using the product fill path and asserting the selected radio index against the blank PDF baseline. All 16 cases passed with PDF.js 5.4.624 and Chromium 156.0.8078.4. Chromium's Ubuntu shared libraries were downloaded and extracted under `/tmp/cra-pdfjs-libs` for this run; no system packages changed. Their underlying native AcroForm widget states also have a default test independent of Chromium.

As a maintainer, I need a renderer to inspect a filled PDF independently of the writer's value readback so that a successful serialization cannot be mistaken for visible output.

## Contract

- The checker renders a blank source and a filled output with Mozilla PDF.js with XFA enabled.
- It resolves one named field, requires the baseline's displayed value to be blank (XFA choice controls may carry whitespace in their internal blank-selection state), and requires the output's stored value and optional displayed label to match exactly.
- It records renderer/version, both artifact hashes, page count, field name/value, visibility, viewport rectangle, appearance status, and an optional field screenshot.
- Passing this check is artifact + field evidence only. It does not verify tax calculations, Adobe Reader parity, every field, or filing readiness.
- `render-batch-check` accepts a page-ordered JSON list of field names and expected values, checks every field against a blank baseline and the filled PDF in one browser session per document, and returns per-field visibility and viewport geometry with artifact hashes.

## Acceptance

- The official current English T2 fixture's line 011 reads blank in the baseline and visibly shows `123 Example Street` after `cra_forms fill`.
- The official 2025 Ontario English T1 residence province field displays blank in the baseline, then shows `Ontario` after writing its stored value `ON`.
- The official 2025 Ontario French T1 residence province field displays blank in the baseline, then shows `Ontario` after writing its French template's stored value `ON`.
- The official 2025 Ontario English T1 line 10130 decimal field displays blank in the baseline, then shows `725.50` after fill.
- The official current English T2 line 060 start-date field is catalogued as a date from its exact XFA picture `text{9999-99-99}` and visibly displays `2025-01-01` after fill.
- The corresponding French current T2 line 060 field uses its own French artifact paths and visibly displays `2025-01-01` after fill.
- T2 current-return line 150 and T2SCH141 line 300 three-item checkboxes render both checked and unchecked in English and French after writing the XFA on value or the declared default, respectively; the extra item remains unsupported.
- All 145 normalized tax-data fields on bilingual 2025 T2 Schedule 1 PDFs remain blank in the baseline and display their exact synthetic values visibly after fill.
- English and French T1 line 10100 fields display a decimal value after writing through their exact AcroForm paths.
- English and French T1 line 20600 fields display a decimal value after writing through their exact AcroForm paths.
- English and French T4 box 14 fields display the value in the editable Slip1 path.
- English and French T4A other-information slot 1 display both the identifier `034` and its amount in Slip1.
- English and French T4 other-information slot 1 display both the identifier `42` and its amount in Slip1.
- The consistent English T4 box 52 path displays its decimal value in Slip1; the French source-label mismatch remains unresolved.
- The renderer report identifies the exact official template hash and the filled output hash.
- The optional test is reproducible after installing the pinned Node dependencies and Playwright Chromium browser.

Evidence for T2 line 011, English line 060, and French line 060 is in the matching `specs/evidence/t2-line-011-pdfjs.*`, `t2-line-060-date-pdfjs.*`, and `t2-fr-line-060-date-pdfjs.*` files. Evidence for the English and French T1 residence dropdowns and line 10130 decimal field is in `specs/evidence/t1-residence-dropdown-pdfjs.*`, `t1-fr-residence-dropdown-pdfjs.*`, and `t1-line-10130-pdfjs.*`.

The 2026-10-09 renderer run also passed the eight checked/unchecked cases for T2 line 150 and T2SCH141 line 300 in both languages. `tests/test_pdfjs_render.py::test_three_item_t2_checkbuttons_render_from_verified_default_mapping` checks the blank baseline and visible output state. Chromium used temporary user-space Ubuntu libraries; no system packages were installed. These field checks do not change either artifact's whole-form capability.

The renderer file now has 183 cases. Its 177-case full run reported 172 passed and five failures caused by stale French XFA paths for T2 Schedule 4 line 130 and T2 Schedule 125 Schedule 140, plus an outdated expected field count that included the separately tested correspondence-language choice. The test paths now match each French artifact's actual XFA tree, and the bulk T1 scalar render excludes that dedicated choice. A focused rerun of all eight affected and neighboring parameter cases passes; combined with the 172 unchanged passes, every case in that 177-case run has passing evidence. Six new focused PDF.js checks for ON(S2) line 11, ON479 line 21, and ON479-A line 8 also pass, giving passing evidence for all 183 current cases. The matrix is field-appearance evidence only and does not establish whole-form readiness.

The standard-print T2203 overlay now has an optional independent PDF.js text-layer gate for the bilingual Part 5 line 1 amount. It verifies the separately placed whole-dollar and cents text items on page 13 against the mapped sub-cell bounds and records the filled PDF hash and PDF.js version. Both language cases pass with PDF.js 5.4.624. This checks parsed text-layer placement, not OCR, pixel-level rendering, handwriting, or whole-form support; the 106-page document remains `structure_only`.

The T2 Short summary additions now have a bilingual batch appearance check for all eight writable Schedule 1 values on lines 296, 396, 500, and 510. It fills each case occurrence through the public runtime and independently checks exact visible values and widget geometry through PDF.js. Both language cases pass with PDF.js 5.4.624 after loading the temporary Chromium libraries from `/tmp/cra-pdfjs-libs`; this verifies the selected controls only and does not change the whole-form capability.
