# PDF dependency license audit

Snapshot: dependencies resolved in `uv.lock` on 2026-12-01. This is a repository engineering audit, not legal advice or a final distribution sign-off.

## Runtime dependencies

| Package | Locked version | License | Distribution notes |
| --- | ---: | --- | --- |
| pypdf | 6.19.0 | BSD-3-Clause | Keep the BSD copyright and license text with binary distributions. |
| requests | 2.34.2 | Apache-2.0 | Preserve `LICENSE` and `NOTICE` when bundling. |
| cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause | Preserve its license files; the wheel includes both license texts. |
| fonttools | 4.66.1 | MIT | The distribution also contains `LICENSE.external` for separately sourced material; include it if bundling that material. |
| jsonschema | 4.26.0 | MIT | The lock also brings its MIT-licensed support packages. |
| pdfplumber | 0.11.11 | MIT | Its PDF text engine, `pdfminer.six`, is MIT. |
| pypdfium2 | 5.15.2 | Apache-2.0 OR BSD-3-Clause | Its wheel bundles PDFium and build-specific dependency notices under `dist-info/licenses/BUILD_LICENSES`. Keep those notices with the installed wheel or application bundle. Check the selected wheel/build, especially the musl/libgcc variant, because upstream states the included dependencies vary by build. |
| ReportLab | 5.1.2 | BSD | Preserve its license text when bundling. |

These runtime licenses are permissive and compatible with distributing this project under Apache-2.0, subject to keeping required notices and checking the actual platform-specific PDFium build contents. Primary project sources: [pypdf license](https://github.com/py-pdf/pdf/blob/main/LICENSE), [Requests license](https://github.com/psf/requests/blob/main/LICENSE), [cryptography license declaration](https://github.com/pyca/cryptography/blob/main/src/cryptography/__about__.py), [fontTools license](https://github.com/fonttools/fonttools), [jsonschema license](https://github.com/python-jsonschema/jsonschema/blob/main/pyproject.toml), [pdfplumber repository](https://github.com/jsvine/pdfplumber), [pypdfium2 licensing notes](https://github.com/pypdfium2-team/pypdfium2/blob/main/README.md), and [ReportLab license](https://www.reportlab.com/software/opensource/).

## Test-only dependency

`PyMuPDF` 1.28.2 is declared only in the optional `test` extra. Its upstream project offers AGPL-3.0 or a commercial license; it is not an Apache/MIT/BSD-compatible runtime choice. It remains there because 9 test modules still import it (362 matching reference lines across tests, including PDF construction, text inspection, rendering, and interactive-field operations). The bilingual static-pair fixture now uses ReportLab; its two end-to-end tests pass. The local PDF helper readback test now checks field text through `PageGeometry`; its three relevant cases pass. The full module also has two unrelated standard-print T1 CLI failures because the current dirty schema rejects `text_readback_only`. The 5000-R field-appearance regression now uses the PDFium raster backend with annotations enabled and still detects a pixel change in all 252 writable fields in both language editions; default PDFium rendering omits interactive appearances and is insufficient for that assertion. The bilingual BC 5010-R runtime slice also uses the PDFium adapter and passed all four tests, including appearance changes in all 253 writable fields per language. The Yukon, Northwest Territories, and nonresident T1 variant regression now uses the PDFium adapter and passed all six bilingual cases, detecting changes in all 776 writable fields per language across the three variants. One XFA checkbox test now uses pypdf for native field-state editing; a focused PDFium test confirms the checked appearance changes 153 pixels in the widget crop. PDFium annotation rendering is opt-in so existing scan raster output retains its prior behavior. The optional independent PDF.js check could not complete because this environment's Chromium cannot load `libatk-1.0.so.0`. Do not install the `test` extra into a customer runtime or redistribute it as the application dependency set. If the requirement is that every development and test dependency must also be permissively licensed, the remaining test helpers still need replacement.

Upstream: [PyMuPDF licensing statement](https://github.com/pymupdf/PyMuPDF/blob/main/README.md?plain=1), [license text](https://github.com/pymupdf/PyMuPDF/blob/main/COPYING).

## Adapter and code findings

- `cra_forms/static_layout.py` no longer imports or opens PyMuPDF PDFs. The T2203 migrations recorded under `specs/evidence/*intrinsic-migration.json` were compared against PDFium and PDFPlumber; their per-form results include the remaining geometry drift.
- `cra_forms/pdf_geometry.py` defines the backend-neutral page, word, path, and rectangle model with PDFPlumber and PDFium adapters.
- The manifest-free generic intake path now consumes `PageGeometry` and the raster adapter instead of PDFPlumber/PDFium page objects. Its embedded spans match exactly on 1,623 spans across bilingual T4 and T2 Schedule 97 samples. The PDFium geometry model still lacks parity evidence on the full form corpus.
- The T2203 western credit block extractor now consumes `PageGeometry` and accepts PDFPlumber or PDFium through the public facade. In English and French it returns the same 17 field IDs, 9 rules, descriptions, and exact writable boxes across both backends; PDFium label and rate evidence boxes differ by at most 1.891 and 1.702 points. Its existing bilingual ingest/fill roundtrip passes. The result also uses the normalized `page_top_left_points` coordinate space.
- The T2203 lettered credit block extractor also consumes `PageGeometry` and accepts PDFPlumber or PDFium. Both languages retain all 9 field IDs, 6 rules, and descriptions. The intrinsic version places writable box bottoms on the nearest cell rule, changing their lower edges by at most 0.191 points from the prior text-bound version; PDFium writable boxes differ from the new PDFPlumber result by at most 0.192 points. PDFium label boxes drift by up to 1.863 points and printed operator evidence boxes by up to 4.434 points because the renderers bound glyphs differently. The bilingual ingest/fill roundtrip passes, and the result uses `page_top_left_points`.
- The T2203 rate-base extractor for the NL/PE/NS Schedule 9 inputs now also uses `PageGeometry` with selectable PDFPlumber or PDFium. All 6 field IDs and rules are identical; writable boxes are identical across the new backends, while label/rate boxes differ by at most 1.701 points. The intrinsic implementation moves the legacy text-bound cell edges by at most 0.191 points to the actual divider lines. The bilingual roundtrip fills all six rate-base fields and verifies visible output.
- The central S11 subtotal extractor now reads the intrinsic geometry model for all three supported page groups (pages 5, 7, and 11). English and French retain 18/18 field mappings and identical rule text across PDFPlumber and PDFium. Writable box coordinates are exact across backends (maximum delta 0.000 points); localized label boxes differ by at most 0.648 points. The facade now accepts an alternate backend, so this layout logic is backend-neutral.
- The western S11 and final subtotal extractor now also consumes `PageGeometry` through the selectable-backend facade. Across the bilingual sample it retains all 12 output fields and six rules per language, with identical IDs, descriptions, rule text, and writable boxes; label boxes differ by at most 1.701 points. Its migration reduces the specialized module's direct `pdfplumber.open` calls from 30 to 29.
- The NL/PE/NB/BC political-credit worksheet extractor now consumes `PageGeometry` and accepts a selectable backend. Across four jurisdictions and both official languages, PDFPlumber and PDFium retain all 96 field mappings and identical writable boxes (maximum delta 0.000 points); step-marker boxes differ by at most 1.863 points. The direct-open count is now 28.
- Many other form extractors still call PDFPlumber directly, especially in `static_layout_pdfplumber.py`, which currently contains 31 direct opens. PDFPlumber is permissively licensed, so this does not block Apache-2.0 distribution, but it remains an abstraction gap if the implementation must switch backends without form-level changes.
- The built CRA wheel metadata was checked after the dependency change: PyMuPDF appears only as `Requires-Dist` guarded by `extra == "test"`; the base runtime `Requires-Dist` list has no PyMuPDF entry.

## `%bbox` project fit

The adjacent `%bbox` checkout was fast-forwarded from `origin/main` on 2026-12-01 to `f2868bc`. Its source is MIT-licensed, and its local `data-grammar` dependency also declares MIT. `%bbox` consumes positioned text boxes from OCR or JSON and builds spatial layouts; it does not open or render PDFs. It is therefore not a substitute for the PDF geometry or raster backends and is not currently a CRA runtime dependency. It may be useful downstream of OCR for grouping extracted words and inspecting page structure, provided CRA passes a documented coordinate space and page dimensions with each set of boxes. No CRA integration or quality claim is made yet.

## Optional Node raster comparison tools

The installed `tools/pdfjs-xfa-renderer` development tree was inspected on 2026-12-01. Its direct and transitive packages report permissive licenses: `pdfjs-dist` is Apache-2.0; `@napi-rs/canvas` and its Linux native packages are MIT; `playwright` and `playwright-core` are Apache-2.0; `node-readable-to-web-readable-stream` is MIT. PDF.js is a viable optional raster backend for Node-enabled environments. It is not currently a Python package dependency, and CRA's default scan renderer remains PDFium because the measured output varies by form. Preserve the listed notices if bundling this Node tool tree.

## Release checks still required

1. Include this project's Apache-2.0 `LICENSE`, the applicable third-party license texts, and required notices in every customer bundle.
2. Preserve the pypdfium2 wheel's included PDFium and third-party `BUILD_LICENSES` for each supported platform. The lock contains multiple platform wheels; a release bundle must be checked for its actual selected artifact.
3. Decide whether test-only AGPL tooling is acceptable in the source/test environment. The customer runtime does not depend on it, but the optional extra still installs it.
4. Migrate the remaining PDFPlumber-bound extractors to `PageGeometry` to complete backend interchangeability.
