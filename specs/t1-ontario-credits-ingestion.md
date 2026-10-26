# Ontario Credits (5006-TC / ON479) bilingual ingestion slice

## Sources and scope

The 2025 Ontario T1 package crawl links official English and French CRA pages for ON479. The crawl-derived manifests in `data/sources/t1-ontario/5006-tc-fill-25e.manifest.json` and `5006-tc-fill-25f.manifest.json` pin the accessible fillable PDFs, landing-page title and purpose evidence, language, edition, and SHA-256.

| Language | PDF SHA-256 | Pages | PDF fields | Widgets | XFA fields | Semantic fields |
|---|---|---:|---:|---:|---:|---:|
| English | `220b280ec7accba4e3de9166cfd922624f8892a8e30a3253369f708b3d3aab13` | 2 | 68 | 32 | 35 | 29 |
| French | `52c550038178b42d3726e60c7b331b989ac4f7b7b20678a5107ec259c619e909` | 2 | 69 | 32 | 35 | 29 |

The 29 semantic fields include 26 writable fields and three protected read-only fields. The two line 12 decimal inputs are distinguished by occurrence and validated against their exact bilingual no-bind XFA paths and text widgets. Line 63265 is one bilingual enum (`1` = Yes/Oui, `2` = No/Non) backed by the shared XFA data node and both native button widgets. The manifests pin 30 normalized widgets, exclude the two Clear Data actions and five action/page-metadata XFA paths, and leave no tax-data widgets unclassified. Both language artifacts pass the read/fill capability gate.

## Ontario credit output

Line 21 is the total Ontario credit. Its localized accessible label explicitly says to enter the amount on line 47900 of the T1 return. Ingestion stores this as a bilingual `writes_to` field reference from 5006-TC line 21 to 5006-R line 47900. The package integration test reads a completed 5006-TC as a supporting document, copies the caller-supplied line 21 value into the return, and verifies the generated return through readback. It does not calculate the credit or infer the form's applicability.

Other localized calculation and conditional instructions remain sourced written-only rule candidates. The PDF.js check independently verifies that line 21 is visibly rendered in both language PDFs.

## Verification

`tests/test_t1_ontario_credits.py` verifies source hashes, localized purpose and URLs, field counts and capability states, bilingual line 12 occurrences and partnership choices, line 21 destination reference, written-only instructions, read/fill roundtrips with widget geometry, and package transfer/readback. `tests/test_pdfjs_render.py::test_t1_5006tc_line_21_credit_renders_bilingually` checks independent visible output in both languages.
