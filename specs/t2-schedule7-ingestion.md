# T2 Schedule 7 ingestion slice

## Scope and provenance

Schedule 7 is listed in the pinned bilingual T2 dependency inventory. This increment selects the official 2025 fillable PDFs from the English and French CRA form pages:

- [English T2 Schedule 7](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch7.html), PDF SHA-256 `eae7afd6e3d736ac3c4db3b3506f53e9399fdce43de347eef37cbd840be85b9c`.
- [French T2 Schedule 7](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch7.html), PDF SHA-256 `a4c69b6d437a802095be513f67e9d76e12ad52a8d3e9e40901fe66e4e5d03268`.

The manifests under `data/sources/t2-schedules/` preserve bilingual titles, purposes, source URLs, and the hash-addressed CRA discovery snapshots. When ingested with the corresponding T2 return, the Schedule 7 references resolve to the catalogued form with `written_only` dependency logic; package output does not infer whether the corporation must file it.

## Extracted structure and selected output

The English PDF has 7 pages, 406 PDF fields, 261 widgets, and 270 XFA template fields. The French PDF has 7 pages, 411 PDF fields, 261 widgets, and 270 XFA template fields. The catalog retains 235 semantic candidates per language. This includes the earlier 135 candidates (55 unique-label decimal fields and 80 repeated table fields), 18 occurrence-specific cells for amount codes A, C, D, G, H, K, L, U, and X, three corporation header values, 71 Part 4 partnership-table amounts, and eight Part 5–7 amounts: AA, both BB occurrences, CC, DD, and lines 530, 615, and 625. The Part 4 slice covers 61 printed-line values, including line 400 and five rows for each of lines 300, 310, 311, 315, 320, 325, 330, 335, 336, 340, 420, and 440, plus ten row-specific K1/L1 column values. The repeated table candidates span lines 200, 405, 406, 410, 411, 412, 415, 416, 425, 426, 430, 435, 436, 600, 610, and 620. Schedule 7 explicitly marks these amount cells as unbound in XFA; the catalog preserves that evidence and binds their exact AcroForm widgets as `candidate_acroform_only`. The nested tax-year-end PDF alias is recorded as an exact path. Dynamic XFA handling remains out of scope; the scoped tax-data contract is described below.

Line 009 is the eligible portion of allowable capital losses. Its bilingual description, decimal type, unique PDF path, widget rectangle on page index 1, and blank state are verified. It roundtrips with an exact decimal string and can be generated alongside the T2 return. A separate zero-value fill confirms zero remains distinct from blank. These are selected output fields, not a calculation of Schedule 7 or the T2 return.

The bilingual package test roundtrips all 235 mapped values together with the T2 return. It also reads both the blank template and generated Schedule 7 without field filters, validates both versioned read envelopes, reconciles every XFA template field to a semantic value or classified exclusion, and verifies all 235 values in the populated unfiltered read. An opt-in PDF.js batch test independently checks every mapped value in both languages after exact readback; calculated totals remain supplied values and their formula text is retained as `written_only` evidence rather than executed. The focused line 009 test also verifies blank-versus-zero behavior and package generation.

The full pinned-tree replay retains 235 normalized fields/widgets per language and reports 35 unresolved XFA paths per language. All tax-data widgets are accounted for; informational `Endnote2_3` / `Notes_de_fin2_3` controls are classified as non-tax controls in English and French, and page counters, notes, and other controls remain excluded from tax-data fields. Discovery completeness remains unassessed, and dynamic XFA behavior outside the scoped tax-data contract is not implemented.

Run `uv run pytest -q tests/test_t2_schedule7.py`. Optional rendering checks are in `tests/test_pdfjs_render.py`.

## Scoped end-to-end read/fill contract

Both pinned 2025 artifacts now declare `T2SCH7-2025-fillable-tax-fields-v1`. The public CLI reads all 235 tax-data fields, validates the full read envelope against the shared JSON Schema, fills all 235 values, and confirms exact populated readback in English and French. Each artifact exposes 235 normalized widgets and accounts for 26 excluded action/note widgets and 35 excluded XFA paths covering Clear Data actions, localized notes/endnotes, and page metadata. No widget or field is unclassified. Scope-drift tests reject field-count and excluded-path changes; the focused Schedule 7 suite passes eight tests. Formula instructions and calculated totals remain written-only.
