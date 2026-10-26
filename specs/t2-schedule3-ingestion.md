# Bilingual T2SCH3 line 100 radio slice

Status: scoped bilingual read/fill is supported for all 154 semantic fields. English has 149 writable fields; five line 235 aliases are readable through their verified PDF widgets but cannot be written independently because they share XFA values with line 230. French has 154 writable fields.

## Source and scope

The current bilingual [CRA Schedule 3 pages](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch3.html) / [French Schedule 3 page](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch3.html) link to the 2025 accessible fillable PDFs. Their official PDF URLs, SHA-256 hashes, localized title and purpose text, and landing-page snapshot provenance are stored in `data/sources/t2-schedules/` manifests.

The initial implementation selected line 100 and the five line 205 connected-corporation flags, then expanded the sourced field mappings across all four pages and four parts.

## Extracted structure and field path

| Language | Pages | PDF fields | Widgets | XFA fields |
|---|---:|---:|---:|---:|
| English | 4 | 261 | 164 | 170 |
| French | 4 | 260 | 164 | 170 |

Line 100 asks whether the corporation is exempt for Part IV tax purposes. The XFA exclusive group has ordered values `1` and `2`, localized Yes/No captions, a unique dataset path, and two matching native radio widgets. The runtime reads blank as `null`, fills native Boolean true/false, and reads each selection back. Its T2 line 100 reference resolves in both localized return catalogs. PDF.js verifies Yes and No selections in both PDFs.

The two child checkButton nodes are retained as raw structure for the group, not normalized as additional independent answers. A package-level bilingual test generates the T2 return and Schedule 3 together, writes a caller-supplied true answer to line 100, and confirms the schedule value by readback.

Line 205 has five row occurrences in Part 1's first table. Each localized XFA accessible label identifies column B, its row, and the instruction to enter `1` when the payer corporation is connected. The source marks all five cells `bind match="none"`; ingestion therefore records the absent XFA binding and uses the unique exact AcroForm path and widget for each writable decimal candidate. The package test fills and reads back all five occurrences in English and French alongside line 100. Other table fields and unresolved XFA paths remain under review.

The second Part 1 table adds repeated decimal inputs from lines 240 and 242 in both languages, plus lines 230 and 235 in French. Localized labels are checked against the printed line, displayed column, and row before each exact AcroForm widget is bound. These cells are explicit XFA no-bind inputs. English line 230 remains unmapped because its XFA path has two PDF field-name candidates. The package regression fills and reads all 10 English and 20 French amount occurrences together with line 205 and line 100. At that replay stage, the English artifact reported 131 normalized widgets, 24 unclassified widgets, and 34 unresolved XFA fields; French reported 127 normalized, 28 unclassified, and 43 unresolved. Further Part 1, Part 2, Part 3, and Part 4 fields remain open.

## Verification

`tests/test_t2_schedule3.py` covers bilingual catalog ingestion, localized metadata, raw option evidence, blank/true/false roundtrips, widget evidence, package reference resolution, T2-plus-schedule generation, and foreign-key integrity. `tests/test_pdfjs_render.py` independently checks rendered radio states.

```sh
uv run pytest -q tests/test_t2_schedule3.py
CRA_PDFJS_RENDER=1 uv run pytest -q tests/test_pdfjs_render.py -k t2sch3_line_100
```


Part 1's third table adds 25 more decimal amounts per language across lines 250, 260, 265, 275, and 280, one occurrence for each of five payer rows. The XFA labels describe source amounts, including formula text for lines 265 and 275; the pipeline stores that wording and accepts caller-provided values without evaluating tax calculations. Every mapped field has an explicit no-bind declaration and a unique exact AcroForm widget. The package test fills/readbacks all 25 in both languages. The cited coverage counts are from an earlier replay before normalization review was completed.

The bilingual header now includes corporation business number (identifier), corporation name (text), and tax-year end (date). The date masks use compact `YYYYMMDD`; its PDF field is nested under the English `Tax_y-e` group and French `Info_TaxYear` group, so ingestion stores the exact alias instead of inferring it from leaf-name matching. The package regression fills and reads the three header values in both languages. The cited coverage counts are from an earlier replay before normalization review was completed.

Repeated amount codes 1H, 1K, and 2B each have two bilingual decimal inputs. The XFA accessible labels explicitly number the instances in English and the cases in French. These six candidates retain their unique XFA dataset paths and exact PDF widgets; subtotal instructions remain written evidence and are not executed. The package test fills/reads both instances for all three codes in both languages. At this stage, replay reported 140 normalized / 15 unclassified / 25 unresolved XFA fields in English and 136 / 19 / 34 in French.

The last verified Part 1/3 totals are line 2E (Part 1 continuation) and Part 3 total columns Q and R; Part 4 amount code 4A has two labeled occurrences. All five per-language fields have unique XFA dataset paths and exact widgets. The package test fills and reads back these totals and amount-code values as supplied amounts; written subtotal instructions remain non-executable.

Part 3 lines 430 and 440 now have seven row occurrences in both languages. English uses unique XFA dataset paths; the French cells declare no dataset binding and are written through their exact AcroForm widgets. The localized row/column labels establish the same occurrence IDs in both contracts. The package test fills and reads all 14 values in both languages. The cited coverage counts are from an earlier replay, before the English line 230 PDF aliases were resolved.

## English line 230 column-E widget alias resolution

The English second Part 1 table exposes two PDF widgets for each XFA `Cell2` row path: column E (line 230) and the adjacent column F (line 235). The XFA label identifies the intended line, column, and row, while the PDF's exact printed `230` label identifies column E geometrically. Ingestion retains positioned text spans for XFA PDFs and maps each row only when exactly one of its two widgets contains the printed-number span's horizontal center on an unrotated, zero-origin page. French line 230 was already bound through unique paths, and both languages share the canonical line 230 occurrence IDs.

The bilingual package test fills and reads all five English line 230 aliases and the corresponding French values. An independent PDF.js batch check verifies all five rendered values in both languages. A later full replay reports 155 normalized / 0 unclassified / 15 unresolved XFA fields in each language. SQLite integrity is `ok` with zero foreign-key violations; the scoped read/fill contract is documented below.

## English line 235 alias and write limitation

The English second Part 1 table's five line 235 column-F cells have no separate XFA data path: the source XFA labels line 230, while the PDF exposes a second AcroForm alias for each row. Ingestion identifies column F from the printed `235` header and positioned PDF text, and records the localized line description, row occurrence, widget geometry, and exact PDF alias. The binding is marked `candidate_shared_xfa_alias_unwritable`; the runtime rejects writes to these values because the PDF.js/XFA check shows the line 230 and line 235 aliases share one XFA value. French line 235 retains its distinct XFA paths and remains writable.

The bilingual package test continues to roundtrip the writable Schedule 3 slice and explicitly asserts that an English line 235 write is rejected. PDF.js independently verifies the English and French line 230 rows. English line 235 is recorded as a reviewed semantic candidate, not as an independent fill input. The catalog schema allows multiple semantic bindings to reference one XFA path, with an initialization migration for existing SQLite catalogs.

## Scoped end-to-end read/fill contract

The pinned manifests now gate all 154 semantic fields in both languages. Public CLI tests read every field from blank PDFs, validate the shared read JSON Schema, fill all writable fields, and verify complete populated readback. English line 235 fields use their exact, text-aligned AcroForm widgets for reading while their writes remain rejected; the five values remain unchanged through filling. French line 235 has distinct XFA paths and supports writes. The manifests pin the language-specific writable count, five English shared-XFA aliases, 155 normalized widgets, nine excluded action/warning widgets, and 15 excluded XFA paths (Clear Data, warning notes, page counters, and internal layout metadata). No tax-data field or widget is unclassified. Drift tests reject changes to semantic counts or excluded paths. Written tax calculations remain non-executable.
