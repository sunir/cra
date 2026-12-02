# Dependency license audit

**Audited:** 2026-12-02
**Policy requested:** Apache-2.0-compatible or permissive licenses such as MIT.
**Result:** **FAIL** for the complete development/test dependency set. The
application dependency list is currently permissive, but PyMuPDF remains in
the optional test extra under AGPL-3.0 or a commercial license. It must be
removed there before the full package environment can pass this policy.

This is a package-lock audit, not legal advice or a complete audit of every
operating-system library on every deployment target. Python versions come from
`uv.lock`; JavaScript versions come from
`tools/pdfjs-xfa-renderer/package-lock.json`. License metadata was checked
against the version-specific PyPI JSON and npm registry package records on the
audit date. Browser downloads and system-installed OCR tools are listed
separately because neither is pinned in those lockfiles.

## Current finding

`pyproject.toml` lists PyMuPDF only in the optional `test` extra. A source scan
of `cra_forms/` finds no PyMuPDF imports or `pymupdf.open` calls. PDF access is
behind `PageGeometry`, with pypdf, PDFium, PDFPlumber, and ReportLab providing
the operations they support. PDFPlumber remains the selected backend for
high-fidelity text/vector ingestion: on the eight-page 2025 federal T1,
PDFium exposed no line-indexed glyphs or classified line/rectangle vectors.
See [the ingest backend comparison](evidence/ingest-backend-comparison.json).

PyMuPDF remains an AGPL-3.0-or-commercial test dependency. The current test
tree currently has 181 PyMuPDF/fitz references across source, tests, and lock
files. Six test modules contain 153 references (including legacy coordinate
space labels); only `test_t1_t2203_printed_inventory.py` imports PyMuPDF. The
full development/test environment is therefore not yet clear. The complete
generic-intake test module now passes without importing PyMuPDF (89 passed,
2 opt-in OCR skips), and its bilingual real-OCR checks passed separately. The
harvest module reported 68 passed and one unrelated
inventory-count failure; static discovery reported 38 passed and two known
T1CSB candidate-count mismatches. The remaining tests need equivalent coverage
before removing the extra. The bilingual 5010-C end-to-end test now uses pypdf
appearance-stream inspection plus PDFium raster comparison and passes for both
languages. Exact readback remains checked through the CRA runtime; raster
comparison covers XFA widgets whose filled text is painted from XFA data
without an AcroForm appearance stream. This does not prove exact visible text
for those XFA widgets: Tesseract recognized only 136 of 220 numeric widget
values exactly (61.8%) at the tested settings. That quality gap remains open.
See [the 5010-C test migration evidence](evidence/test-5010-c-pypdf-pdfium-replacement.json),
[the XFA widget geometry comparison](evidence/xfa-widget-pagegeometry-test.json),
[the harvest fixture migration](evidence/harvest-reportlab-fixture-migration.json),
and [the static-discovery fixture migration](evidence/static-discovery-reportlab-pdfium-fixtures.json).
Five T2203 worksheet assertions now use the intrinsic `PageGeometry`
text-in-rectangle API. Ten English/French cases passed across 92 field boxes
and the printed line 13 label; PyMuPDF remains imported elsewhere in that test
module. A further PE low-income rule-text assertion did not migrate: pdfplumber
places widget values and overlapping labels in visual reading order, breaking
contiguous source-phrase checks in both languages, so that assertion retains
PyMuPDF until an equivalent ordered-text check is available. See [the T2203
geometry test migration](evidence/test-t2203-pagegeometry-migration.json) and
[the NS worksheet follow-up](evidence/test-t2203-ns-pagegeometry-migration.json).
Five generic-intake tests now create their text-only and AcroForm fixtures
with ReportLab rather than PyMuPDF; all five focused cases pass, including
maximum-length enforcement, read-only handling, editable-layout fingerprint
comparison, and preservation of the manifest-free widget bbox and label. This
removes fixture dependence only; the module still has other PyMuPDF-backed
tests. See [the generic-intake fixture migration](evidence/test-generic-intake-reportlab-fixtures.json)
and [the ReportLab metadata follow-up](evidence/test-generic-intake-reportlab-metadata.json).
Four additional generic-intake cases now use ReportLab or pypdf fixtures for
rollback, stage-schema, reingest, and bilingual wrapped-rule coverage; all four
focused cases pass. The wrapped-rule fixture uses the supported ASCII hyphen
marker because ReportLab's built-in Helvetica encoded the bullet as an
unrecognized glyph. See [the intake regression fixture follow-up](evidence/test-generic-intake-regression-fixtures.json).
PyMuPDF's licensing terms are described in its
[licensing statement](https://pymupdf.io/licensing) and
[PyPI release metadata](https://pypi.org/project/PyMuPDF/1.28.2/).

## Locked Python dependency inventory

| Package | Locked version | Declared license | Assessment |
|---|---:|---|---|
| attrs | 26.1.0 | MIT | Acceptable |
| certifi | 2026.7.22 | MPL-2.0 | Apache-compatible per Mozilla's [MPL 2.0 FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/); retain notice |
| cffi | 2.1.1 | MIT-0 | Acceptable |
| charset-normalizer | 3.5.2 | MIT | Acceptable |
| colorama | 0.4.6 | BSD | Acceptable |
| cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause | Acceptable |
| fonttools | 4.66.1 | MIT | Acceptable |
| idna | 3.20 | BSD-3-Clause | Acceptable |
| iniconfig | 2.3.1 | MIT | Acceptable (test dependency) |
| jsonschema | 4.26.0 | MIT | Acceptable |
| jsonschema-specifications | 2025.9.1 | MIT | Acceptable |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | Acceptable |
| pdfminer.six | 20260107 | MIT | Acceptable; transitive through pdfplumber |
| pdfplumber | 0.11.11 | MIT | Acceptable; used by generic intake |
| pluggy | 1.6.0 | MIT | Acceptable (test dependency) |
| pycparser | 3.0 | BSD-3-Clause | Acceptable |
| Pillow | 13.0.0 | MIT-CMU | Acceptable; image support |
| Pygments | 2.21.0 | BSD-2-Clause | Acceptable (test dependency) |
| PyMuPDF | 1.28.2 | AGPL-3.0 OR Artifex Commercial | **Test-extra blocker; not imported by application code** |
| pypdf | 6.19.0 | BSD-3-Clause | Acceptable |
| pypdfium2 | 5.15.2 | Apache-2.0 OR BSD-3-Clause | Acceptable; include PDFium and third-party notices |
| pytest | 9.1.1 | MIT | Acceptable (test dependency) |
| ReportLab | 5.1.2 | BSD | Acceptable; static overlay candidate |
| referencing | 0.37.0 | MIT | Acceptable |
| requests | 2.34.2 | Apache-2.0 | Acceptable |
| rpds-py | 2026.9.1 | MIT | Acceptable |
| typing-extensions | 4.16.0 | PSF-2.0 | Acceptable |
| urllib3 | 2.8.0 | MIT | Acceptable |

The `cra-form-pipeline` entry in the lock is this project, licensed Apache-2.0,
not a third-party dependency.

## Locked PDF.js renderer dependency inventory

All 16 third-party package entries in the npm lock use MIT or Apache-2.0:

| Package(s) | Locked version | License |
|---|---:|---|
| `@napi-rs/canvas` and its 11 platform packages | 0.1.100 | MIT |
| `node-readable-to-web-readable-stream` | 0.4.2 | MIT |
| `pdfjs-dist` | 5.4.624 | Apache-2.0 |
| `playwright`, `playwright-core` | 1.64.0 | Apache-2.0 |

These are renderer/test dependencies, not the Python library's runtime PDF
engine. Playwright's separately downloaded Chromium and host shared libraries
are not in `package-lock.json`; a deployment that redistributes them needs its
own binary and operating-system notice review.

## External tools and data

- Tesseract is an optional system executable documented by the project, not a
  locked Python dependency. Upstream Tesseract is Apache-2.0; the installed
  binary version and its Leptonica/system-library build were not verified in
  this audit. See the [upstream Tesseract license](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE).
  Treat OS package contents as deployment-specific.
- The PDF.js/Playwright instructions may download Chromium. Its source license
  and bundled third-party notices must be reviewed for any redistributed
  browser image; no such image is pinned or shipped by the Python package.
- CRA PDFs and CRA HTML snapshots are input data, not software dependencies;
  this package audit does not determine their reuse terms.

## Replacement direction

Do not replace PyMuPDF with another engine based only on its top-level license.
The current best candidate stack is `pdfplumber`/`pdfminer.six` for positioned
text and vector layout, `pypdfium2` for raster rendering and independent text
checks, `pypdf` for PDF structure and AcroForm/XFA data I/O, and ReportLab plus
pypdf page merging for static text overlays. Their pinned versions in
`../pdf/uv.lock` are MIT, BSD, or Apache-2.0; pypdfium2's binary distribution
also requires its bundled PDFium third-party notices. See the
[pypdfium2 licensing notes](https://github.com/pypdfium2-team/pypdfium2#licensing)
and [API](https://pypdfium2.readthedocs.io/en/stable/python_api.html).

A static overlay prototype also matched horizontal text bounds exactly on the CRA T1-M fixture at Helvetica sizes 5–9 pt; maximum glyph-box drift was 0.30 pt after calibrating ReportLab's baseline to the current top-left point coordinates. PDFium rendered both output pages at 1700×2200 RGB at 200 DPI. This supports ReportLab+pypdf for text placement but covers only one page and simple right-aligned text, not the production writer's fit checks or broader PDF preservation behavior. See [overlay evidence](evidence/reportlab-static-overlay-t1m.json).

The first comparisons support this division: on the pinned six-page T1-M PDF,
pypdfium2 and pdfplumber each reached 99.79% macro token F1 against PyMuPDF
text; on bilingual 106-page T2203, a pdfplumber `rects`/`lines` adapter
reproduced all 641 English and 653 French PyMuPDF vector-cell boxes within 0.5
points, with maximum observed coordinate drift of 0.01 points. These are
cross-engine comparisons, not independent gold accuracy, and the adapter is
not yet integrated into production.

Kreuzberg is not selected for the CRA migration: its pinned v4 package is
permissively licensed, but duplicates the proposed readers and is at the end
of its best-effort support period. Xberg is a possible later evaluation, not a
current dependency choice. Static discovery/layout, rotated/cropped geometry,
form-data handling, and the rest of the existing discovery corpus still need
parity tests before PyMuPDF can be removed. See [Kreuzberg on PyPI](https://pypi.org/project/kreuzberg/),
the [Kreuzberg LTS policy](https://docs.kreuzberg.dev/), and [Xberg](https://github.com/xberg-io/xberg).

## CRA migration progress

The candidate versions now selected in CRA's own `uv.lock` are pdfplumber
0.11.11 (MIT), pdfminer.six 20260107 (MIT), Pillow 13.0.0 (MIT-CMU),
pypdfium2 5.15.2 (Apache-2.0 OR BSD-3-Clause, plus PDFium notices), and
ReportLab 5.1.2 (BSD). License declarations are published by
[pdfplumber](https://pypi.org/project/pdfplumber/0.11.11/),
[pdfminer.six](https://pypi.org/project/pdfminer.six/20260107/),
[Pillow](https://pypi.org/project/Pillow/13.0.0/),
[pypdfium2](https://pypi.org/project/pypdfium2/5.15.2/), and
[ReportLab](https://pypi.org/project/reportlab/5.1.2/). As of 2026-12-02,
PyMuPDF is no longer imported by application modules; it remains only in the
optional test extra and test fixtures. The full development/test environment
still fails the requested license policy until those are migrated and the lock
is regenerated.

Generic intake has been ported in the working tree: pdfplumber supplies
positioned text and page geometry, PDFium renders pages for OCR, Tesseract TSV
provides positioned OCR words, and pypdf reads AcroForm widget dictionaries and
maps their rectangles into display coordinates. Its full test module passed
88 tests with 2 real-OCR integration tests skipped; one new mocked TSV test
also passed. No real bilingual Tesseract run was available in this environment.
Layout order follows page reading order rather than PyMuPDF content-stream
order, so source span indexes differ. On the T2SCH97 wrapped rule, wording is
preserved and the combined bbox differs by at most 2.3 points; tests now check
source wording and a 3-point geometry tolerance instead of engine-specific span
indexes. See [migration evidence](evidence/generic-intake-pdf-backend-migration.json).

Manifest-based ingest no longer imports PyMuPDF in the working tree:
pdfplumber provides positioned text spans and rectangle/line vectors while
pypdf supplies the PDF structure and form data. Five focused CLI and bilingual
T1 General/provincial integration cases passed. Differences include changed
span grouping/order, unavailable PyMuPDF font-flag bits (stored as null), and
vector item indexes that no longer preserve drawing groups. See
[ingest migration evidence](evidence/ingest-pdfplumber-migration.json).

The generic runtime also no longer imports PyMuPDF in the working tree.
ReportLab+pypdf writes static-cell overlays, pdfplumber verifies and reads them,
and PDFium+Tesseract TSV supplies OCR words. A focused four-case static-cell
suite passes, including crop-box translation and glyph bounds. A full
131-case runtime run reported 126 passed and 5 failed; follow-up fixes made all
five affected cases pass individually, but the full suite has not been rerun.
Current limitations are one-line static values, rejection of rotated static
pages, and no real OCR integration run. See
[generic-runtime migration evidence](evidence/generic-runtime-pdf-backend-migration.json).

Static-form filling and embedded-text reads are also migrated in the worktree:
ReportLab+pypdf handles the overlay, while pdfplumber handles label checks,
value readback, and content-fingerprint identity. Five focused synthetic and
CRA integration cases passed, including bilingual 5000-R and T2203 roundtrips.
Static OCR reads now use PDFium and Tesseract; a focused four-case bilingual
T2203 raster/scaled/rotated/shifted test passed. Fill currently rejects rotated,
cropped, or non-origin-aligned pages because the specialized static discovery geometry
is not yet canonical for those layouts. Text readback passed; pixel-level
render parity and preservation of unusual annotations/resources remain
unverified. See
[static runtime migration evidence](evidence/static-runtime-pdf-backend-migration.json).

## Colony `../pdf` tool assessment

The sibling tool's locked Python dependency tree (`uv tree --locked`, 22
resolved entries including the local project) contains no PyMuPDF/AGPL package.
Its PDF stack is pypdf 6.16.2 (BSD-3-Clause), pdfplumber 0.11.10 (MIT),
pdfminer.six 20260107 (MIT), Pillow 12.3.0 (permissive MIT-CMU), ReportLab
5.0.1 (BSD), pypdfium2 5.13.0 (Apache-2.0 OR BSD-3-Clause plus PDFium notices),
and Kreuzberg 4.10.3 (MIT). The local `data-grammar` dependency declares MIT.
This makes its **Python dependency set compatible with the requested
permissive policy**, based on the pinned versions and their package metadata.

There are two qualifications before calling the *whole tool* cleared for
redistribution or copying its source into CRA:

1. `../pdf/README.md` says MIT, but the repository has no tracked LICENSE file
   and `pyproject.toml` has no license metadata. The declared intent is
   permissive, but the repository should add the canonical MIT text and
   copyright notice before redistributing or copying its source.
2. Several operations shell out to Poppler utilities (`pdfinfo`, `pdffonts`,
   `pdfseparate`, `pdfunite`, `pdftoppm`, and related commands). Poppler's
   licensing includes GPL components; those executables are system
   prerequisites, not Python lock entries. Do not bundle them into an
   Apache-only distribution without a separate packaging/license review. The
   [Poppler project](https://poppler.freedesktop.org/) and distribution
   manifests (for example [Fedora's Poppler license inventory](https://packages.fedoraproject.org/pkgs/poppler/poppler/))
   describe the relevant GPL/LGPL components. Poppler's [upstream README](https://gitlab.freedesktop.org/poppler/poppler/-/blob/master/README.md)
   explicitly says Poppler is GPL, not LGPL, and says programs calling it must
   also be GPL. Because `../pdf` invokes these utilities as external processes,
   Apache redistribution remains uncleared; remove those calls or obtain a
   qualified review of that process boundary before claiming compatibility.

The practical reuse direction is to depend on or adapt the already-used
permissive libraries (`pypdf`, `pdfplumber`, `pdfminer.six`, `pypdfium2`, and
ReportLab), rather than shelling out to Poppler. The `../pdf` executable is a
useful reference implementation, but is not currently a drop-in, fully
cleared dependency for CRA: its source grant needs a canonical license file,
and the Poppler-backed operations need to stay external or be replaced.

A static-layout compatibility adapter was also tested against the 301-case bilingual T2203 inventory: the first full run had 192 failures, 71 passes, and 38 skips. Float32 coordinate emulation fixed direct Part 1 extraction on both languages, but after text-order tuning 6 of 8 representative integration cases still failed. The adapter was removed from production; this path needs extractor-specific migration rather than a drop-in shim. See [static-layout experiment evidence](evidence/static-layout-pyread-adapter-t2203.json).

The remaining compatibility gate is: remove PyMuPDF from the optional test
dependency, remove all remaining test imports and fixture calls, regenerate
the lock, pass fixture-based text/layout/OCR/fill/readback/render tests on
representative CRA PDFs, run actual Tesseract OCR integration tests, and audit
all selected engine binary notices. Generic intake, manifest-based
ingest, generic runtime, and the full static runtime (fill, embedded-text read,
static OCR, image placement inspection, and canonical OCR page construction)
are now PyMuPDF-import-free in the worktree. Four bilingual T2203 OCR cases
passed after migration: raster/scaled/rotated pages and shifted content with
bounded registration. The same selected values were read; the shifted content
translation was recovered within 2 pt and an overbound shift was rejected.
Static discovery is PyMuPDF-import-free in the working tree, but its
bilingual raster-cell regression currently differs by 10 English and 2 French
candidates on the pinned T1CSB-93 scans. Treat that as a quality regression to
resolve independently of license compliance; specialized static-layout
extractors now use the permissively licensed PDFPlumber adapter.
T2203 Parts 1 and 2 and the NL428MJ summary extractor use PDFPlumber. Their
bilingual fill/readback roundtrips passed; maximum bbox drift was 0.000061,
0.000031, and 0.1511 points respectively. The NL428MJ progressive-tax table
matches 32 fields in each language with 0.0-point bbox drift and exact IDs,
descriptions, and dividers; its localized rule test passed 2/2. It has no
fill/readback evidence yet.

The NL428MJ continuation page, low-income page, and Schedules NL(S2)MJ and
NL(S11)MJ also use PDFPlumber. Each matches its PyMuPDF baseline exactly for
21, 27, 12, and 19 fields per language, respectively, with 0.0-point bbox
drift. The focused bilingual localized-source test passed 2/2. These pages
check localized label vocabulary without imposing page-wide word order, then
use positioned line markers and vector geometry to locate fields. This is
weaker than exact phrase-to-row validation; current fixture assertions still
use PyMuPDF for localized rule wording. No fill/readback tests cover these
latest page extractors.

The shared NL/PE/NU worksheet extractor matches all 21 fields in each
jurisdiction and language (126 comparisons total), with 0.0-point bbox drift;
six focused tests passed, including bilingual PE and NU fill/readback. The
ON428MJ worksheet on page 52 also matches all 21 fields per language exactly,
and its bilingual fill/readback test passed 2/2. The PE428MJ, NS428MJ, and ON428MJ bracket tables match 22, 21, and 21 fields per language respectively, with 0.0-point bbox drift and exact IDs/descriptions. Their localized-rule tests passed 2/2 for PE and 4/4 combined for NS and ON. MB428MJ and SK428MJ each match 14 fields per language exactly and each passed 2/2 bilingual fill/readback tests. NB428MJ matches 18 fields per language exactly and passed 2 bilingual rule tests; YT428MJ matches 20 per language and passed 2 bilingual fill/readback tests. These tables use unordered label-token validation plus marker/vector geometry; text-to-row association is weaker than ordered phrase validation. PE/NS/ON and NB still lack fill/readback tests.

The NB428MJ adjusted-family-income worksheet on page 39 now also uses PDFPlumber. It matches all 11 English and 11 French fields with exact IDs/descriptions and 0.0-point bbox drift. Four focused tests passed, including full-package SQLite ingest and bilingual fill/readback. Label matching uses unordered token coverage plus exact line markers and vector geometry, weaker than ordered phrase-to-row validation; source wording is still checked in the existing PyMuPDF-based test. See [NB428MJ family-income evidence](evidence/static-layout-t2203-nb428-family-income-pdfplumber-migration.json). The NB428MJ low-income worksheet on page 39 now also uses PDFPlumber. It matches all 13 English and 13 French fields with exact IDs/descriptions and 0.0-point bbox drift. Six focused tests passed, including full-package SQLite ingest and combined bilingual fill/readback of all 24 family-income and low-income fields per language. The unordered-token label check with line markers/vector geometry is weaker than ordered phrase-to-row validation. See [NB428MJ low-income evidence](evidence/static-layout-t2203-nb428-low-income-pdfplumber-migration.json).

The NB428MJ tax-payable worksheet on page 40 now also uses PDFPlumber. Its 11 English and 11 French fields match IDs, descriptions, and bounding boxes exactly (0.0-point drift). Eight focused tests passed, including the written transfer from line 62 to T2203 Part 5 and full-package bilingual fill/readback of 35 mapped fields across pages 39–40. Label checks use unordered token coverage plus printed line positions and vector geometry, weaker than phrase-to-row validation. See [NB428MJ tax-payable evidence](evidence/static-layout-t2203-nb428-tax-payable-pdfplumber-migration.json).
The NS428MJ adjusted-family-income worksheet on page 31 now also uses PDFPlumber. Its 11 English and 11 French fields match the PyMuPDF baseline exactly for IDs, descriptions, and bboxes (0.0-point drift). Four focused tests passed, including full-package SQLite ingest and bilingual fill/readback. Labels are checked using unordered tokens with row markers and vector geometry, weaker than phrase-to-row verification. See [NS428MJ family-income evidence](evidence/static-layout-t2203-ns428-family-income-pdfplumber-migration.json).
The NS428MJ adjustments on page 31 now use PDFPlumber. All five English and French fields match the PyMuPDF baseline exactly for IDs, descriptions, and bboxes (0.0-point drift). Four focused tests passed, including the written foreign-tax-credit condition and bilingual SQLite fill/readback. The source-label check uses unordered tokens plus printed-line positions and vector geometry, weaker than ordered phrase-to-row validation. See [NS428MJ adjustments evidence](evidence/static-layout-t2203-ns428-adjustments-pdfplumber-migration.json).
The NS428MJ low-income worksheet on page 31 now also uses PDFPlumber. Its 13 English and 13 French fields match the PyMuPDF baseline exactly for IDs, descriptions, and bboxes (0.0-point drift). Four focused tests passed, including rule-link checks and full-package bilingual fill/readback of all 29 mapped fields across the page 31 sections. Labels are checked as unordered page tokens with row markers and vector geometry, weaker than ordered phrase-to-row validation. See [NS428MJ low-income evidence](evidence/static-layout-t2203-ns428-low-income-pdfplumber-migration.json).
NS428MJ Part 4 on page 32 now uses PDFPlumber. All 18 English and 18 French fields match the PyMuPDF baseline exactly for IDs, descriptions, and bboxes (0.0-point drift). Four focused tests passed, including the full package ingest/fill/readback path in both languages and the line 68 transfer to Part 5. Localized-text presence is checked as unordered tokens together with printed-line markers and cell vectors, weaker than ordered phrase-to-row validation; source wording tests still use PyMuPDF. See [NS428MJ page 32 evidence](evidence/static-layout-t2203-ns428-page32-pdfplumber-migration.json).
Schedule NS(S2)MJ on page 33 now uses PDFPlumber. Its 15 English and 15 French fields match the PyMuPDF baseline exactly for IDs, descriptions, and bboxes (0.0-point drift). Two focused tests passed, including bilingual full-package ingest, fill/readback, the line 6 calculation, and the line 12 Part 3 transfer. Localized labels are checked as unordered tokens with exact line markers and vector geometry, weaker than phrase-to-row validation. See [NS(S2)MJ evidence](evidence/static-layout-t2203-nss2mj-page33-pdfplumber-migration.json).
Schedule NS(S11)MJ on page 34 now also uses PDFPlumber. Its 21 English and 21 French fields preserve IDs and descriptions with 0.0-point bbox drift. Two focused tests passed for full-package bilingual SQLite ingest, all 21 fields and 23 written rules, fill, and readback; the two month-count fields remain integers. Localized source validation uses unordered cue tokens plus exact row markers and vector geometry, weaker than phrase-order matching. The broad 106-page catalogue test still stops later on a separate 0.1678-point label-bbox mismatch at line 59200. See [NS(S11)MJ evidence](evidence/static-layout-t2203-nss11mj-page34-pdfplumber-migration.json).
The NS428MJ worksheet on page 35 now uses PDFPlumber as well. Its 21 English and 21 French fields preserve IDs, descriptions, and bboxes exactly (0.0-point drift). Two focused tests passed for bilingual full-package ingest, all 25 written rules, and fill/readback across seven worksheet groups. Its localized cue-token check with positioned markers and vector geometry validates row locations but is weaker on phrase ordering. See [NS428MJ page 35 evidence](evidence/static-layout-t2203-ns428mj-page35-pdfplumber-migration.json).
The NB428MJ age, spouse, eligible-dependant, and infirm-dependant worksheet on page 43 now uses PDFPlumber. It preserves 21 English and 21 French fields with exact IDs/descriptions and 0.0-point bbox drift. Two focused bilingual full-package ingest/fill/readback cases passed, retaining all 25 written rules. Localized cue checks use unordered tokens with marker/vector geometry, so they validate cell locations more strictly than phrase order. See [NB428MJ page 43 evidence](evidence/static-layout-t2203-nb428mj-page43-pdfplumber-migration.json).
The shared line-58400 caregiver worksheet extractor is now PDFPlumber-backed for NL, PE, NS, NB, MB, and NU. Across both languages, 156 field comparisons preserved IDs/descriptions exactly with 0.0-point bbox drift. New Brunswick full-package ingest/fill/readback passed 2/2 with all 14 written rules. Source checks use unordered localized cues plus positioned line markers and vector geometry. See [caregiver worksheet evidence](evidence/static-layout-t2203-caregiver-worksheet-pdfplumber-migration.json).
The shared line-58440 disability-for-self extractor now uses PDFPlumber across NL, PE, NS, NB, ON, BC, and NU. Fifty-six bilingual field comparisons preserved IDs/descriptions exactly with 0.0-point bbox drift. New Brunswick package ingest/fill/readback passed 2/2 with all five written rules. It checks localized heading/date cues without enforcing phrase order, and uses positioned markers plus vector geometry for the cells. See [disability-for-self evidence](evidence/static-layout-t2203-disability-self-pdfplumber-migration.json).
The shared line-58480 disability-transfer extractor now uses PDFPlumber across NL, PE, NS, NB, BC, and NU. Across both languages, 108 field comparisons retained IDs/descriptions exactly with 0.0-point bbox drift. New Brunswick package ingest/fill/readback passed 2/2 with all ten written rules. Its source checks use unordered localized cue tokens with positioned markers and vector geometry. See [disability-transfer evidence](evidence/static-layout-t2203-disability-transfer-pdfplumber-migration.json).
The shared medical-expense worksheet extractor also now uses PDFPlumber across NL, PE, NS, NB, ON, MB, and BC. The 176 bilingual candidate comparisons preserve IDs/descriptions with 0.0-point bbox drift (10 fields per ON case; 13 for other jurisdictions). New Brunswick package ingest/fill/readback passed 2/2 with all 15 written rules. Heading checks use unordered tokens with positioned markers and cell geometry. See [medical worksheet evidence](evidence/static-layout-t2203-medical-worksheet-pdfplumber-migration.json).
The shared dividend-credit worksheet extractor now uses PDFPlumber across NL, PE, NS, NB, ON, MB, and BC. The 84 English/French field comparisons preserve IDs/descriptions exactly with 0.0-point bbox drift. New Brunswick full-package ingest/fill/readback passed 2/2 with all seven written rules. Heading checks use unordered tokens with positioned markers and vector cell geometry. See [dividend worksheet evidence](evidence/static-layout-t2203-dividend-worksheet-pdfplumber-migration.json).
The separate NS428MJ line-13 dividend destination now uses PDFPlumber too. Its English and French field IDs/descriptions match exactly with 0.0-point bbox drift; the focused package fill/readback test passed 2/2. See [destination-cell evidence](evidence/static-layout-t2203-ns-dividend-destination-pdfplumber-migration.json).
The BC donations worksheet on T2203 page 88 now also uses PDFPlumber. Its 13 English and 13 French cells retain exact IDs/descriptions and 0.0-point bbox drift. The existing bilingual page 87–88 package fill/readback test passed 2/2, including all 14 donation rules. Its source-text check uses unordered localized tokens plus positioned markers/vector boundaries. See [BC donations evidence](evidence/static-layout-t2203-bc-donations-pdfplumber-migration.json).
The complete 106-page catalogue check remains independently red at a separate line 59200 label_bbox
label_bbox assertion (0.1679-point y shift). See the [Part 1](evidence/static-layout-t2203-part1-pdfplumber-migration.json),
[Part 2](evidence/static-layout-t2203-part2-pdfplumber-migration.json),
[NL428MJ summary](evidence/static-layout-t2203-nl428-summary-pdfplumber-migration.json),
[NL428MJ tax table](evidence/static-layout-t2203-nl428-tax-table-pdfplumber-migration.json),
[NL428MJ continuation](evidence/static-layout-t2203-nl428-second-page-pdfplumber-migration.json),
[NL428MJ low-income page](evidence/static-layout-t2203-nl428-third-page-pdfplumber-migration.json),
[NL(S2)MJ](evidence/static-layout-t2203-nls2mj-pdfplumber-migration.json),
[NL(S11)MJ](evidence/static-layout-t2203-nls11mj-pdfplumber-migration.json),
[NL/PE/NU worksheet](evidence/static-layout-t2203-nl428-worksheet-page19-pdfplumber-migration.json),
[ON428MJ worksheet](evidence/static-layout-t2203-on428mj-worksheet-page52-pdfplumber-migration.json),
[PE428MJ tax table](evidence/static-layout-t2203-pe428mj-tax-table-pdfplumber-migration.json), and
[NS/ON tax tables](evidence/static-layout-t2203-ns-on-tax-tables-pdfplumber-migration.json), and
[MB428MJ tax table](evidence/static-layout-t2203-mb428mj-tax-table-pdfplumber-migration.json), and
[SK428MJ tax table](evidence/static-layout-t2203-sk428mj-tax-table-pdfplumber-migration.json), and
[NB/YT tax tables](evidence/static-layout-t2203-nb-yt-tax-tables-pdfplumber-migration.json).
Generic intake retains a legacy duck-typed PyMuPDF OCR seam; the locked
dependency and many test imports remain. See [static discovery migration
evidence](evidence/static-discovery-pdfium-migration.json).
Reading the original 1-bit T1CSB images directly measured 116/118 English
and 72/103 French cells before deskew; the PDFium matrix deskew prototype
also failed to preserve geometry. See [raw-image raster evidence](evidence/static-discovery-raw-image-raster-test.json)
and [matrix deskew evidence](evidence/pdfium-matrix-deskew-prototype.json). See [static OCR replacement
evidence](evidence/static-ocr-pdfium-tesseract-transform-regression.json) and
[PDFium image canonicalization evidence](evidence/static-runtime-pdfium-image-canonicalization.json).

The shared T2203 central and territorial Part 3 table helper now uses
PDFPlumber instead of PyMuPDF. Across English and French central rows,
territorial rows, and optional rows, all 194 field IDs match the saved
PyMuPDF baseline. Maximum combined cell/label bbox drift is 0.168 points;
cell destinations remain within this bound. Six bilingual package ingest,
fill, and embedded-text readback cases passed. Twelve line-58160 destination
descriptions differ only in the ordering of a neighboring printed 56120
marker; the field IDs and cell geometry are unchanged. The localized text
checks use unordered token coverage, with vector boundaries and row markers
binding the cells. See [central and territorial migration
evidence](evidence/static-layout-t2203-central-territorial-pdfplumber-migration.json).
The territorial optional-row secondary-identifier check for line 58200 has
also moved to PDFPlumber. Both languages preserve the NT/NU aliases 56760
and 56770 across 13 candidate fields per language; maximum alias-bbox drift
is 0.168 points. The bilingual optional-row package roundtrip passed 2/2
after the alias-check port.
The separate central line-58600 extractor now uses PDFPlumber as well. Its
four bilingual candidate fields preserve IDs and descriptions exactly, with
0.168-point maximum cell/label bbox drift; central package fill/readback
passed 2/2.
The shared SK/AB/BC western Part 3 special-row extractor is PDFPlumber-backed
now. Across English and French, all 34 field IDs and descriptions match the
PyMuPDF baseline; maximum cell/row-label bbox drift is 0.168 points. The
bilingual full-package fill/readback check passed 2/2. Labels use unordered
token coverage plus exact printed row markers and vector cell boundaries.
See [western special-row migration
evidence](evidence/static-layout-t2203-western-special-rows-pdfplumber-migration.json).
The 10-row SK/AB/BC western Part 3 table now uses the shared PDFPlumber
extractor too. Across English and French, all 60 field IDs and descriptions
match the PyMuPDF baseline; maximum bbox drift is 0.168 points. Bilingual
full-package ingest, fill, and embedded-text readback passed 2/2. The table
path also validates plus markers, cell height, cents dividers, and lower
rules. See [western table migration
evidence](evidence/static-layout-t2203-western-table-pdfplumber-migration.json).
The western Part 3 calculation block on page 10 now uses PDFPlumber. Across
the two languages, all 34 field IDs/descriptions and all 18 written rules
match the PyMuPDF baseline; maximum cell/label bbox drift is 0.168 points.
Both end-to-end package fill/readback cases passed. PDFPlumber exposes
coincident overlapping strokes for a BC total border, so the extractor
collapses matching rule coordinates while retaining row, divider, and
printed-rate checks. See [western credit-block
evidence](evidence/static-layout-t2203-western-credit-pdfplumber-migration.json).
The NL/PE/NS lettered A/B/C credit extractor on Part 3 page 5 is PDFPlumber
now. Across English and French, all 18 field IDs/descriptions and all 12
copy/sum rules match the PyMuPDF baseline; maximum cell/label bbox drift is
0.151 points. Both package fill/readback cases passed. This extractor checks
localized instruction tokens and confirms each row's operator, marker,
divider, and vector cell bounds. See [lettered-credit migration
evidence](evidence/static-layout-t2203-lettered-credit-pdfplumber-migration.json).
The six NL/PE/NS rate-base inputs and their formulas on Part 3 page 5 now
use PDFPlumber. All bilingual field IDs, descriptions, rates, and six written
rules per language match the PyMuPDF baseline. Maximum bbox drift is
0.221 points. The existing bilingual package fill/readback test passed 2/2,
including all rate-base and lettered destinations. See [credit rate-base
evidence](evidence/static-layout-t2203-credit-rate-bases-pdfplumber-migration.json).
The shared central Part 3 S11 subtotal extractor for NL/PE/NS, NB/ON/MB,
and YT/NT/NU is PDFPlumber-backed now. Across English and French, all 18
field IDs, descriptions, and written calculation rules match the PyMuPDF
baseline; maximum cell/label bbox drift is 0.221 points. The focused
downstream tests passed 6/6, including package fill and PDF text readback.
See [central S11 subtotal migration
evidence](evidence/static-layout-t2203-central-s11-subtotals-pdfplumber-migration.json).
The western Part 3 grid's two subtotal rows now use PDFPlumber too. Across
English and French, all 12 field IDs, descriptions, and rules match the
PyMuPDF baseline; maximum cell/label bbox drift is 0.151 points. The bilingual
package fill and PDF readback test passed 2/2. See [western subtotal migration
evidence](evidence/static-layout-t2203-western-subtotals-pdfplumber-migration.json).
The Manitoba central line 58040 destination has moved to PDFPlumber. Its
English and French field IDs and descriptions match the old extractor, with
0.168-point maximum bbox drift; bilingual package ingest, fill, and readback
passed 2/2. The evidence row places the 58040 marker at the end rather than
the beginning of extracted row text. See [line 58040 migration
evidence](evidence/static-layout-t2203-central-58040-pdfplumber-migration.json).
The NL/PE/NB/BC political-contribution worksheets now share a PDFPlumber
extractor. Across all four jurisdictions and both languages, all 96 field
IDs and descriptions match the PyMuPDF baseline; maximum cell/marker bbox
drift is 0.151 points. The existing NL/PE/NB rule and geometry tests passed
6/6, and direct baseline checks passed for BC in both languages. BC still
lacks an equivalent focused repository test. See [political worksheet
migration evidence](evidence/static-layout-t2203-political-worksheets-pdfplumber-migration.json).
The ON428MJ page 46 line 23 dividend destination is PDFPlumber-backed now.
Its bilingual field ID and description match the PyMuPDF baseline with
0.151-point maximum bbox drift; the package ingest, fill, and readback test
passed 2/2. See [Ontario line 23 migration evidence](evidence/static-layout-t2203-on428-line23-pdfplumber-migration.json).
The ON428MJ page 47 Ontario surtax grid now uses PDFPlumber. Its 34 bilingual
field IDs and descriptions match the prior extractor, with maximum cell or
label bbox drift of 0.151 points. The existing bilingual rule and geometry
tests passed 2/2. See [page 47 migration evidence](evidence/static-layout-t2203-on428-page47-pdfplumber-migration.json).
The ON428MJ line 45 minimum-tax worksheet now uses PDFPlumber. Across both
languages, all 36 field IDs and descriptions match the PyMuPDF baseline; bbox
drift is at most 0.151 points. The bilingual package ingest, fill, and
readback tests passed 2/2, covering its linked written rules. See [minimum-tax
migration evidence](evidence/static-layout-t2203-on428-minimum-tax-pdfplumber-migration.json).
The ON428MJ line 68 progressive health-premium chart is PDFPlumber-backed.
All 40 bilingual field mappings and their cell/label boxes match the PyMuPDF
baseline exactly (0.000-point drift). The package ingest, fill, and readback
tests passed 2/2, covering the 64 linked written rules. See [health-premium
migration evidence](evidence/static-layout-t2203-on428-health-premium-pdfplumber-migration.json).
The SK428MJ page 67 tax-payable fields are PDFPlumber-backed now. All 28
bilingual field IDs and descriptions match the baseline; maximum cell/marker
bbox drift is 0.151 points. The bilingual package ingest, fill, and readback
test passed 2/2 alongside the existing dependent-child mapping; the following
migration also moved that table to PDFPlumber. See [SK tax-payable migration
evidence](evidence/static-layout-t2203-sk428-tax-payable-pdfplumber-migration.json).
The adjacent SK428MJ dependent-child table now also uses PDFPlumber. Its 24
bilingual field IDs and descriptions match the baseline, and the paired page
67 package test passed 2/2. The optional SIN remains a text field. Maximum
bbox drift is 0.328 points in French and 0.151 points in English. See
[dependent-child migration evidence](evidence/static-layout-t2203-sk428-dependent-children-pdfplumber-migration.json).
Schedule SK(S2)MJ spouse-transfer page 68 is PDFPlumber-backed. Its 28
bilingual fields retain exact IDs and descriptions, including both line 7
occurrences for source and calculated result. The package roundtrip passed
2/2 with all linked rules preserved. Maximum bbox drift is 0.168 points in
French and 0.151 points in English. See [SK(S2)MJ migration evidence](evidence/static-layout-t2203-sks2mj-page68-pdfplumber-migration.json).
The SK(S12)MJ receipt grid and summary cells also moved to PDFPlumber. All
233 bilingual field IDs and descriptions match the baseline, with maximum
cell/header bbox drift of 0.151 points. The package tests passed 2/2 after
filling and reading back all 109 English or 124 French cells. See [receipt grid migration evidence](evidence/static-layout-t2203-sks12mj-receipts-pdfplumber-migration.json).
The SK428MJ page 71 worksheets now use PDFPlumber for age, spouse,
eligible-dependant, and infirm-dependant cells. All 42 bilingual field IDs
and descriptions match the PyMuPDF baseline, with maximum bbox drift of
0.151 points. Package ingest, fill, and readback passed 2/2; all three
infirm-dependant occurrences and linked written rules remain. See [page 71
migration evidence](evidence/static-layout-t2203-sk428-page71-pdfplumber-migration.json).
The SK428MJ page 72 caregiver and disability worksheet cells now use
PDFPlumber. All 52 bilingual field IDs and descriptions match the baseline,
with maximum bbox drift of 0.151 points. The package ingest, fill, and
readback tests passed 2/2, preserving 33 written rules across lines 58400,
58440, and 58480. See [page 72 migration evidence](evidence/static-layout-t2203-sk428-page72-pdfplumber-migration.json).
The SK428MJ page 73 medical, dividend, and political worksheet cells now use
PDFPlumber. All 42 bilingual field IDs and descriptions match the baseline,
with maximum bbox drift of 0.151 points. The package ingest, fill, and
readback tests passed 2/2; the three sections and 28 written rules per
language remain. The separate page 66 dividend destination is not part of
this migration. See [page 73 migration evidence](evidence/static-layout-t2203-sk428-page73-pdfplumber-migration.json).
The SK(S11)MJ tuition worksheet on page 69 also now uses PDFPlumber. All 12
bilingual field IDs and descriptions match the PyMuPDF baseline; maximum
field or label bbox drift is 0.152 points. The bilingual package ingest,
fill, and readback tests passed 2/2, retaining all 11 written rules in each
language. See [page 69 migration evidence](evidence/static-layout-t2203-sks11mj-page69-pdfplumber-migration.json).
The SK428MJ Part 4 dividend destination on page 66 now uses PDFPlumber as
well. Both bilingual field IDs and descriptions are unchanged, with maximum
bbox drift of 0.152 points; the page 73 package ingest/fill/readback test
passed 2/2 with this destination in the rule graph. See [page 66 migration
evidence](evidence/static-layout-t2203-sk428mj-page66-dividend-pdfplumber-migration.json).
The Alberta Part 4 carry-forward inputs on page 74 also moved to PDFPlumber.
All six bilingual field IDs and descriptions are exact; maximum bbox drift is
0.152 points. The page 75 bilingual package ingest/fill/readback test passed
2/2 with all 17 written rules per language preserved. See [Alberta carry-forward
migration evidence](evidence/static-layout-t2203-ab428mj-prior-page-pdfplumber-migration.json).
The NU428MJ page 100 Part 4 dividend destination now uses PDFPlumber. Both
bilingual field IDs, descriptions, and writable cell boxes match exactly; the
label bbox moves by at most 0.152 points. The page 106 package ingest/fill/
readback test passed 2/2 with its dividend-transfer rule intact. See [Nunavut
destination migration evidence](evidence/static-layout-t2203-nu428mj-page100-dividend-pdfplumber-migration.json).
The NT428MJ page 94 dividend destination also now uses PDFPlumber. Bilingual
field IDs, descriptions, and writable cell boxes match exactly; marker-label
drift is at most 0.152 points. The page 99 ingest/fill/readback test passed
2/2 and preserved the dividend-transfer rule. See [Northwest Territories
migration evidence](evidence/static-layout-t2203-nt428mj-page94-dividend-pdfplumber-migration.json).
The BC428MJ page 83 political-contribution summary is now extracted with
PDFPlumber. All six bilingual field IDs and descriptions match; maximum cell
or label bbox drift is 0.152 points. The page 87–88 package roundtrip passed
2/2 with both linked political rules preserved. See [BC political-summary
migration evidence](evidence/static-layout-t2203-bc428mj-page83-political-pdfplumber-migration.json).
The NU428MJ page 100 progressive-tax table also uses PDFPlumber now. All 34
bilingual field IDs and descriptions match the PyMuPDF baseline with maximum
bbox drift of 0.152 points. The page 100 bilingual package ingest/fill/
readback test passed 2/2, preserving all 21 written rules per language. See
[Nunavut page 100 migration evidence](evidence/static-layout-t2203-nu428mj-page100-pdfplumber-migration.json).
The AB428MJ page 80 other-dependant medical worksheet now uses PDFPlumber.
All 20 bilingual field IDs and descriptions match exactly; maximum bbox drift
is 0.152 points after a small French header-anchor calibration. The package
ingest/fill/readback test passed 2/2, preserving 11 written rules per language
and all 10 filled values. See [Alberta page 80 migration evidence](evidence/static-layout-t2203-ab428mj-page80-medical-pdfplumber-migration.json).
The adjacent AB428MJ page 81 supplemental-credit worksheet is also on
PDFPlumber. All 64 bilingual field IDs and descriptions match the baseline;
maximum bbox drift is 0.152 points. The package ingest/fill/readback test
passed 2/2, preserving 33 written rules per language and all 32 filled values.
See [Alberta page 81 migration evidence](evidence/static-layout-t2203-ab428mj-page81-supplemental-pdfplumber-migration.json).
The adjacent NT428MJ page 94 political-credit and tax-output rows now use
PDFPlumber. All six bilingual field IDs and descriptions match, with maximum
bbox drift of 0.152 points. The page 99 package roundtrip passed 2/2 and kept
the credit and transfer targets intact. See [NT political-row migration
evidence](evidence/static-layout-t2203-nt428mj-page94-political-pdfplumber-migration.json).
The YT428MJ page 93 medical worksheet now uses PDFPlumber. All six bilingual
field IDs and descriptions match the baseline with maximum bbox drift of 0.152
points. The page 93 package fill/readback test passed 2/2, preserving four
written rules per language and the line ME transfer target. See [Yukon page
93 migration evidence](evidence/static-layout-t2203-yt428mj-page93-medical-pdfplumber-migration.json).

A further three generic-intake checks now create fixtures with ReportLab and read
actual T4/T2 Schedule 97 PDFs through `PageGeometry`; all three focused tests
passed. The fixtures cover bilingual printed-reference extraction and a local
AcroForm identity. This removes two more PyMuPDF fixture-generation sites and
three backend-specific real-PDF text reads. See [the generic-intake fixture and
geometry migration evidence](evidence/test-generic-intake-reportlab-and-geometry-migration.json).

The bilingual rule-classifier regression fixture was also migrated from
PyMuPDF to ReportLab; its focused check passed 1/1 for English and French rule
classification. See [rule-classifier fixture migration evidence](evidence/test-generic-intake-reportlab-rule-classifier.json).

A further generic-intake rule-geometry fixture now uses ReportLab and passes its
focused test. English/French rule candidates, printed-reference destinations,
source geometry, replay idempotence, and two-span merging remain covered. The
synthetic continuation was moved to the next visual line because PDFPlumber
and PyMuPDF group adjacent same-baseline text objects differently; same-line
fragment joining is no longer covered by this fixture. See [rule geometry
migration evidence](evidence/test-generic-intake-reportlab-rule-geometry.json).

The wrong-source-language French AcroForm regression also now uses ReportLab;
its focused test passed 1/1 while preserving all language-precedence
assertions. See [language override fixture migration
evidence](evidence/test-generic-intake-reportlab-language-override.json).

Two generic-intake OCR persistence fixtures now use pypdf blank pages; the
text/span persistence, unavailable diagnostic, and same-hash OCR replay checks
passed 3/3. The replay case retains its image-only fixture. See [pypdf OCR state
fixture migration evidence](evidence/test-generic-intake-pypdf-ocr-state-fixtures.json).

The aligned-row AcroForm regression fixture was migrated to ReportLab with the
same `[300, 100, 390, 114]` widget rectangle and aligned text; its focused
replay/type/description test passed 1/1. ReportLab supplies the accessible
label as a tooltip rather than PyMuPDF's widget-label property. See [aligned
row geometry migration evidence](evidence/test-generic-intake-reportlab-acroform-row-geometry.json).

The image-only same-hash OCR replay fixture has now also moved to a Pillow PNG
embedded by ReportLab. Its state-transition test passed 1/1. This supersedes
the earlier statement that the image-only replay fixture remained on
PyMuPDF. See [image-only OCR fixture migration
evidence](evidence/test-generic-intake-reportlab-image-only-ocr-fixture.json).

The generic-runtime rotated/cropped AcroForm test now creates its widget with
ReportLab while retaining pypdf crop/rotation transforms. The raw widget and
canonical display geometry assertions passed 1/1. See [crop/rotation geometry
migration evidence](evidence/test-generic-runtime-reportlab-crop-rotation-geometry.json).

The real bilingual T1 OCR integration now rasterizes with PDFium at 200 dpi and
wraps the raster with ReportLab; both English and French T1 cases passed with
actual Tesseract `eng+fra` data (2/2). OCR titles, word bbox bounds, schema,
and SQLite integrity checks remain covered. See [PDFium/ReportLab real OCR
evidence](evidence/test-generic-intake-pdfium-reportlab-real-ocr.json).

The generic-intake test module no longer imports PyMuPDF. Its complete current
worktree run passed 89 tests with 2 opt-in real-OCR cases skipped (469.86 s).
The bilingual real T1 OCR cases have separate PDFium/ReportLab evidence above.
ReportLab now creates the six-page bilingual AcroForm fixture and the static
layout fixture; their typing and exact rectangle assertions pass. See [full
generic-intake module migration evidence](evidence/test-generic-intake-reportlab-pypdf-suite.json).

A static-cell CLI roundtrip test in `test_generic_runtime.py` now uses a
ReportLab vector fixture and verifies the filled value with
`PageGeometry.text_in_rect`; the exact candidate-bbox and CLI readback
assertions passed 1/1. See [PageGeometry static-cell roundtrip evidence](evidence/test-generic-runtime-pagegeometry-static-cell-roundtrip.json).

Three more generic-runtime static-cell tests now use a shared ReportLab vector
fixture with pypdf metadata and crop transforms. Hash rejection, cropped-cell
fill/readback, and OCR candidate-box tests passed 3/3. See [static-cell fixture
migration evidence](evidence/test-generic-runtime-reportlab-static-cell-fixtures.json).

The generic-runtime invalid-decimal/hash-pinning test now uses pypdf to alter
metadata; its expected rejection and no-output assertions passed 1/1. See
[pypdf hash-mismatch evidence](evidence/test-generic-runtime-pypdf-metadata-hash-rejection.json).

The shared generic-runtime AcroForm fixture no longer uses PyMuPDF. ReportLab
creates text, checkbox, combo, and grouped radio controls; pypdf supplies radio
export labels and blank defaults. Both tests using the fixture passed 2/2,
including field state, `/A` and `/B` options, filling, readback, and hash
rejection. The removed manual checkbox-to-radio tree rewrite was fixture setup,
not runtime behavior. See [shared AcroForm fixture migration
evidence](evidence/test-generic-runtime-reportlab-shared-acroform.json).

Runtime visual checks now use PDFium raster crops for the standard T1 printed
overlay cases (2/2); pypdf also replaces PyMuPDF for changing a T2 XFA
checkbox widget used by its readback test (2/2). PDFium was tested for the T2
XFA visual check and failed 2/2 because both before/after crops were blank and
identical in the installed build. PyMuPDF is retained for that XFA appearance
check until an XFA-capable replacement is verified. Final selected-path tests
passed 4/4. See [PDFium/XFA visual trade-off evidence](evidence/test-generic-runtime-pdfium-xfa-visual-tradeoff.json).

The T2 Schedule 572 XFA visual check has now moved from PyMuPDF pixel-difference
crops to the existing PDF.js renderer. Both languages passed (2/2), checking
expected values and visibility for 23 selected controls per language, including
repeated native-fallback fields and a populated zero. PDFium still cannot render
these dynamic appearances. On this Ubuntu host Chromium initially lacked ATK
and related shared libraries; unpacking those packages under `/tmp` enabled the
validation without changing system or repository dependencies. CI and developer
hosts running this check need Chromium's OS shared libraries. See [PDF.js XFA
replacement evidence](evidence/test-generic-runtime-pdfjs-xfa-visual-environment.json).

The T2203 PE young-children worksheet test now reads source text from
`PageGeometry` rather than PyMuPDF. The exact source-phrase assertion remains
in place, and both language cases passed (2/2). See [young-children
PageGeometry migration evidence](evidence/test-t2203-pagegeometry-young-children.json).

The first PES2MJ page 25 probe using the default PDFPlumber backend failed to
preserve every full-rule phrase. Comparing both selectable adapters showed
PDFium retained all 13 phrases in English and French, while PDFPlumber retained
12/13 and 11/13. The test now selects PDFium through `PageGeometry`; exact phrase
and arithmetic-symbol-in-cell assertions pass in both languages (2/2). See the
[ordering probe](evidence/test-t2203-pes2mj-pagegeometry-text-order.json) and
[PDFium-backed migration](evidence/test-t2203-pes2mj-pdfium-pagegeometry.json).
The adjacent PES11MJ page 26 test also now uses PDFium-backed `PageGeometry`;
its 13 exact rule phrases and operator-box checks passed in both languages
(2/2). See [PES11MJ migration evidence](evidence/test-t2203-pes11mj-pdfium-pagegeometry.json).
The NT428MJ page 98 roundtrip likewise migrated successfully in both languages,
preserving all 30 rule phrases and operator-box checks. The adjacent page 99
probe failed the exact phrase check in both languages and was reverted; no
assertion was relaxed. See [NT428MJ backend comparison](evidence/test-t2203-nt428mj-pdfium-pagegeometry.json).
An NB428 backend probe was mixed: only one of four language/page cases passed
its unchanged exact phrase assertion under PDFium. All four migrations were
reverted; source-order behavior depends on the individual layout. See [NB428
PDFium probe](evidence/test-t2203-nb428-pdfium-pagegeometry.json).
An NL428 probe also failed the unchanged first-page localized-phrase assertion
in both languages before later-page or percent-box checks ran. The attempted
migration was reverted. See [NL428 PDFium probe](evidence/test-t2203-nl428-pagegeometry-pdfium.json).
The Nova Scotia NS428 page 31 adjustment and low-income tests now read source
text and positioned operator words through PDFium-backed `PageGeometry`. Their
exact rule-text and operator-box assertions passed in English and French
(4/4). See [NS428 page 31 migration evidence](evidence/test-t2203-ns428-page31-pdfium-pagegeometry.json).
The bilingual T2203 Part 5 fill test also checks rendered whole-number and
cents placement through PDFium `PageGeometry.find_word_pattern`: 12 fields per
language and both sides of each decimal divider passed (2/2). PDFium splits
1,100 and 1,200 across adjacent tokens, so the query accepts whitespace between
the leading thousands digit and last three digits while retaining exact digits
and bbox checks. See [Part 5 overlay evidence](evidence/test-t2203-part5-overlay-pagegeometry.json).
The Part 1 allocation roundtrip was migrated the same way: all 28 fields per
language had whole and cents fragments checked against the correct side of the
divider, and English/French passed (2/2). See [Part 1 overlay
evidence](evidence/test-t2203-part1-allocation-overlay-pagegeometry.json).
The Part 2 overlay roundtrip now uses the same intrinsic digit-sequence helper
for decimal and percentage values. All 10 fields per language passed their
whole/cents or full-percent bbox assertions, in addition to read/fill/readback
(2/2). Part 1 and Part 5 were also rerun after adding digit-token-boundary
handling; both passed both languages (4/4). See [Part 2 overlay evidence](evidence/test-t2203-part2-overlay-pagegeometry.json).
Six further post-fill checks now use the shared helper: Part 3 rows, month
count, territorial child count, repeated dependant income, exception credits,
and final credit totals. All 12 English/French cases passed with exact digit
and candidate-bbox checks, including integer validation. See [Part 3 overlay
helper evidence](evidence/test-t2203-part3-overlay-helper-pagegeometry.json).
The helper now also covers lettered credit rows, Western, central, and
territorial worksheets. All eight bilingual cases passed, checking 132 fields
per language (528 whole/cents bbox assertions total). See [table overlay helper
evidence](evidence/test-t2203-table-overlay-helper-pagegeometry.json).
