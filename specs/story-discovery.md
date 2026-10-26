# Official CRA landing-page discovery

## Bilingual CRA form-index inventory

The `discover-cra-form-index` stage fetches or replays the official [English CRA forms-by-number index](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html) and [French CRA forms-by-number index](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires.html). It extracts the form identifier, localized title, landing-page URL, listed update date, and a review-required listed/archived/cancelled title marker. It aligns rows only by exact form identifier; it does not infer family, edition applicability, purpose, or PDF availability.

The pinned 2026-10-14 replay contains 1,267 entries in each language and 1,267 exact bilingual identifier matches, with no language-only IDs. Both indexes expose 122 archived and five cancelled title markers. The HTML snapshots and output are `data/sources/discovery/html/` and `specs/evidence/discovery-cra-form-index.json`. Reproduce without network access using:

```sh
uv run python -m cra_forms discover-cra-form-index \
  --offline --snapshot-manifest specs/evidence/discovery-cra-form-index.json \
  --output build/discovery-cra-form-index.json
```

This is a reproducible index denominator, not proof that every CRA form edition or every form linked from a T1/T2 package is represented there. The listed title is not a purpose statement; each relevant candidate still needs its landing page, applicable PDFs, instructions, and edition context discovered and reconciled.

All 66 form identifiers in the refreshed pinned T1/T2 catalog occur in this index snapshot. This reconciles the current catalog identifiers to the CRA list while leaving title equivalence, edition currency, package dependencies, and completeness of linked PDFs for follow-up review.

Reconcile the broad index with the national T1 package crawl, T2 return/index schedule inventory, and SQLite catalog:

```sh
uv run python -m cra_forms reconcile-cra-form-index \
  --index-inventory specs/evidence/discovery-cra-form-index.json \
  --t1-crawl-en specs/evidence/discovery-t1-national-2025-en.json \
  --t1-crawl-fr specs/evidence/discovery-t1-national-2025-fr.json \
  --t2-inventory specs/evidence/discovery-t2-all-indexed-schedules.json \
  --database build/catalog.sqlite \
  --output build/cra-form-index-reconciliation.json
```

The pinned reconciliation identifies 102 form-page candidates linked by the supplied bilingual 2025 T1 package crawls and 141 T2 return/index candidates (the T2 return plus 140 schedule records). All T1 candidates occur in the general CRA index. T2 Schedule 92 is the one T2 candidate absent from that index; the sourced inventory records that it is intentionally unpublished. All 68 catalog form IDs match an index row. Of the 37 forms catalogued in the T1 family, 29 have direct supplied package-link evidence. The other eight supporting inputs have separately recorded catalog relationship evidence: T4, T4A, T4FHSA, T4RSP, and T5 have bilingual field references tying slip boxes to T1 lines; T1135 and T4E are targets of bilingual T1 instructions; and T3 is the source of bilingual guide rules routing its boxes to T1 lines. All eight remain outside the supplied national-package links, and these relationships do not establish year applicability. The evidence is retained in `catalog_relationship_evidence` without upgrading the forms into package-discovered candidates. All 31 catalogued T2 forms have T2 schedule/return evidence. The report also compares indexed titles and landing URLs with cataloged form localizations, ignoring a leading form ID when comparing titles. Current pinned data has exact bilingual metadata alignment for 64 forms; four title differences stay review-required (`5006-D1`, `T2SCH100`, `T2SCH63`, `T4A`), while all 68 URLs align. The report keeps catalog family values separate from source-derived family candidates and does not infer applicability.

## User story

As an ingestion agent, I can start from one English or French CRA form, package, or guide landing page and emit a hash-pinned inventory of its title, purpose, and linked artifacts/pages. The inventory distinguishes a fillable PDF from print and accessible-text versions while keeping every link as a review-required candidate.

## Command

Fetch and content-address an official landing page:

```sh
uv run python -m cra_forms discover \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html \
  --form-id T2 --family T2 --language en --seed-kind form_landing_page \
  --output build/discovery-t2-en.json
```

Replay the same source offline with `--html <snapshot.html> --sha256 <expected-hash>`. Fetching only accepts HTTPS Canada.ca or CRA hosts. The parser scopes links to the page's main content when present, ignores navigation/footer links and non-CRA destinations, retains section heading and link text, and assigns a typed resource candidate. English and French fillable, standard-print, large-print, and accessible-text labels are recognized.

The output captures the supplied stable `form_id`, family, language, seed type, URL, acquisition date, SHA-256, and artifact path. Page title and purpose are source-text candidates; resource classifications use `discovery_candidate` review status. Single-page discovery does not approve applicability, generate an edition, or load the catalog.

For a package page, follow its same-language linked form pages to a bounded depth:

```sh
uv run python -m cra_forms discover-crawl \
  --url https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/general-income-tax-benefit-package/ontario.html \
  --form-id T1-PACKAGE-ON-2025 --family T1 --language en \
  --max-pages 25 --max-depth 1 --output build/t1-ontario-discovery.json
```

The crawler records each page's parent/depth and every linked form-page edge, including anchor text, section heading, and surrounding paragraph/list context. It detects repeated URLs, skips cross-language links, reports depth/page limits, and does not follow links below the configured depth. Supply a previous crawl JSON through `--snapshot-manifest ... --offline` to reproduce the result and verify every source hash without network access.

Join sourced T2 return references to the bilingual CRA schedule indexes:

```sh
uv run python -m cra_forms discover-t2-schedules \
  --database build/t2-catalog.sqlite \
  --index-en specs/evidence/discovery-t2-schedule-index-en.json \
  --index-fr specs/evidence/discovery-t2-schedule-index-fr.json \
  --output build/t2-schedule-discovery.json
```

The command uses catalogued T2 dependency records as its candidate set, verifies each pinned index snapshot, and fetches only matching official schedule landing pages. It retains source references and index-link evidence per language, then records page titles, purpose text when present, and PDF resource candidates. Missing index entries and page metadata remain explicit issues. Pass a previous inventory as `--snapshot-manifest ... --offline` to replay the pages and verify their hashes.

To broaden the candidate set beyond schedules cited on the current T2 return, add `--all-indexed-schedules`. This includes every bilingual `T2SCH` form landing page linked by the supplied indexes. Entries have `discovery_basis: official_index_entry` and no return source reference unless the current return also cites them; this records index presence, not applicability. The inventory records the CRA's listed forms even if a purpose statement is absent.

For a referenced schedule that the CRA explicitly says it does not publish, supply reviewed bilingual evidence rather than creating a fictional PDF manifest:

```sh
uv run python -m cra_forms discover-t2-schedules \
  --database build/t2-catalog.sqlite \
  --index-en specs/evidence/discovery-t2-schedule-index-en.json \
  --index-fr specs/evidence/discovery-t2-schedule-index-fr.json \
  --publication-evidence specs/evidence/t2sch92-publication-evidence.json \
  --output build/t2-schedule-discovery.json
```

The publication evidence file pins bilingual guide snapshots and excerpts for availability, purpose, and the T2 destination line. The command checks each source URL, checksum, and excerpt against saved CRA HTML, records `not_published_by_cra`, leaves the rule written-only, and rejects a fillable-PDF manifest request. Schedule 92 is a taxpayer-prepared attachment, so it has no CRA field or bounding-box inventory.

Derive a catalog-ingestion manifest from one explicitly selected fillable-PDF candidate and the pinned localized landing-page evidence:

```sh
uv run python -m cra_forms manifest-t2-schedule \
  --inventory build/t2-schedule-discovery.json \
  --form T2SCH3 --language en --edition T2SCH3-2025-fillable \
  --source-url https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2sch3/t2sch3-fill-25e.pdf \
  --output build/T2SCH3-en.manifest.json
uv run python -m cra_forms ingest \
  --manifest build/T2SCH3-en.manifest.json --database build/t2-catalog.sqlite
```

The T2-specific manifest command verifies that the form page and exact PDF URL occur in the inventory, both sources are official HTTPS CRA pages, the landing-page snapshot matches its recorded SHA-256, and localized title and purpose candidates exist. Edition identity and PDF resource selection remain explicit inputs because a landing page can list several years and formats. Ingestion fetches the selected PDF, stores it by content hash, and extracts it into SQLite. A live T2SCH3 English run fetched the selected URL and reproduced the pinned artifact SHA-256. Missing purpose text must be sourced elsewhere before this manifest can be emitted.

For a discovered individual T1/T2 landing page, use the same manifest builder directly:

```sh
uv run python -m cra_forms manifest-from-discovery \
  --crawl specs/evidence/discovery-t1-on-crawl-en.json --form 5006-R \
  --role return --edition 5006-R-2025-Ontario \
  --source-url https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/5006-r/5006-r-fill-25e.pdf \
  --output build/5006-R-en.manifest.json
uv run python -m cra_forms ingest \
  --manifest build/5006-R-en.manifest.json --database build/t1-catalog.sqlite
```

`manifest-from-discovery` derives form ID, family, language, localized metadata, and source evidence from the one-page result; the caller supplies role, edition, and the exact fillable PDF URL. For a bounded crawl, use `--crawl <crawl.json> --form <form-id>` to select one page by its stable ID. The T2 schedule command selects the localized landing page from a multi-form inventory and delegates to this same builder.

## Pinned reconnaissance

Current snapshots and their machine-readable results are retained for:

- 2025 Ontario T1 package landing pages in English and French.
- 2025 Ontario Form 5006-R detail pages in English and French.
- Current T2 return landing pages in English and French.
- T2 guide schedule indexes and 54 matching bilingual schedule landing pages for the 28 distinct IDs cited in the current English and French T2 PDFs.
- The 139 direct T2 schedule landing-page links in each pinned 2026-10-08 bilingual T4012 appendix index, plus the 112 forms not cited by the current T2 return. The expanded inventory contains 140 IDs including Schedule 92's sourced not-published status, 278 hash-pinned landing-page snapshots, and per-page fillable-PDF candidates.
- T2 Schedule 130 is the first index-only candidate promoted from that expanded inventory into the pinned source tree and catalog. Its bilingual PDFs now have selected line 001 / 027 read-fill-read coverage; see `specs/t2-schedule130-ingestion.md`.
- The current bilingual 2026 T2 Schedule 12 PDFs are also promoted from the expanded inventory; all 110 mapped decimal candidates roundtrip in each language, with whole-form XFA support still open. See `specs/t2-schedule12-ingestion.md`.
- The current bilingual T2 Schedule 8 CCA forms are now sourced from that index as well; their 22-column, eight-row XFA table produces 176 bilingual cell candidates that roundtrip with three summary fields and the line 101 choice. See `specs/t2-schedule8-ingestion.md`.
- The 2025 Alberta T1 package is crawled bilingually from its official CRA package pages. Each bounded crawl records 19 source pages and 35 contextual link edges, including 5009-R, 5009-C, 5009-D, Alberta schedules, and T2203. The official 5009-R, 5009-C, and 5009-D fillable PDFs are pinned in both languages and flow through generated manifests into SQLite. The 5009-R has 269 normalized semantic fields (253 writable); 5009-C has 113 normalized fields (91 writable), including all 42 cells in its Alberta tax chart; and the 5009-D worksheet has 109 normalized semantic fields (82 writable) across its care calculations, dependant tables, political-contribution chart, and employment-credit calculations. All three forms now pass scoped read/fill and rendered-appearance gates in both languages. Their pinned scopes account for all value fields and classify page metadata, Clear Data actions, and choice-option child widgets; none claims general XFA support. See `specs/evidence/discovery-t1-ab-crawl-{en,fr}.json`, `data/sources/t1-alberta/`, the Alberta input specs, and the bilingual CLI/PDF.js tests.

The package pages identify the federal return and other potentially applicable federal/provincial schedules; the 5006-R pages expose accessible fillable PDFs and other output formats. T2 landing pages expose fillable PDFs and prior editions. Of the 28 schedule IDs cited in both T2 returns, 27 have landing-page links in both selected CRA guide indexes. Bilingual T4012 pages confirm Schedule 92 is intentionally unpublished; its title, purpose, tax instruction, and destination line are retained with source hashes and it is recorded as a taxpayer-prepared attachment. Fourteen purpose fields remain unresolved because seven bilingual schedule landing-page pairs contain no usable purpose text. These are discovery candidates, not applicability decisions. See `specs/evidence/discovery-*.json`, `specs/evidence/t2sch92-publication-evidence.json`, and `data/sources/discovery/`.
The package pages identify the federal return and other potentially applicable federal/provincial schedules; the 5006-R pages expose accessible fillable PDFs and other output formats. T2 landing pages expose fillable PDFs and prior editions. Of the 28 schedule IDs cited in both T2 returns, 27 have landing-page links in both selected CRA guide indexes. The broader appendix-index replay found all 139 direct bilingual `T2SCH` landing-page pairs; 112 are not cited by this current return. All 278 page snapshots contain at least one fillable-PDF candidate, while 88 page/language purpose-extraction issues across the full indexed scope remain review items. Bilingual T4012 pages confirm Schedule 92 is intentionally unpublished; its title, purpose, tax instruction, and destination line are retained with source hashes and it is recorded as a taxpayer-prepared attachment. These are discovery candidates, not applicability decisions or a claim of a CRA-wide forms denominator. See `specs/evidence/discovery-*.json`, `specs/evidence/t2sch92-publication-evidence.json`, and `data/sources/discovery/`.

## Acceptance checks

- Non-CRA or non-HTTPS seeds are rejected before fetch.
- Main-page content excludes global navigation/footer links when a main container exists.
- Resource types are localized and standard-print links do not become fillable candidates because their section heading says “fill”.
- Output JSON is deterministic from a hash-pinned snapshot, and a mismatched expected hash fails with a stable CLI error.
- Pinned English/French T1 and T2 source snapshots replay to the recorded title/purpose and complete resource-kind counts.
- T2 schedule discovery joins dependency evidence to official bilingual index links, reports missing entries/metadata, and replays landing-page hashes offline.
- Selected T1/T2 landing-page candidates yield source-backed ingestion manifests and can be passed to the PDF-to-SQLite ingest command; unrelated or stale candidates fail explicitly.

The schedule-inventory output contract is in `specs/schemas/t2-schedule-discovery.schema.json`.

Run `uv run --extra test pytest -q tests/test_discover.py tests/test_document_dependencies.py`.

## Next discovery expansion

The one-page command, bounded package crawl, sourced T2 schedule inventory, and selected-candidate manifest bridge are pipeline stations, not a CRA-wide crawler. Current English/French Ontario package crawls each contain 24 pages (the package and 23 linked form pages), with 22 pages exposing a fillable PDF candidate. The linked T2203 page has no fillable PDF candidate in these snapshots, and its conditional package-link context is retained. Thirteen linked T1 forms (5006-R, 5006-C, and federal Schedules 2, 3, 5, 6, 7, 8, 9, 11, 12, 13, and 15) now have pinned bilingual PDFs. The separately discovered T4FHSA supporting input has pinned bilingual 2025 fillable PDFs; its landing pages contain no purpose paragraph, so purpose stays unresolved. Schedule 9's 29 writable candidate amounts roundtrip and render in each language; Schedule 8's selected input candidates generate with the T1 package and pass readback, while its PDF.js check awaits a working Chromium runtime. Schedule 5 now exposes 21 semantic candidates across spouse, eligible-dependant, and caregiver amounts; nine writable amount rows roundtrip with the T1 package; seven new dependent/caregiver fixed-base or calculated rows and the two spouse calculation rows remain read-only. Schedule 6 generates with the T1 package and roundtrips all 31 writable candidates per language; five read-only controls and whole-form unsupported status remain explicit. Schedule 7 generates with the T1 package and roundtrips all 29 candidates per language, including two Boolean controls whose explicit false defaults remain distinct from blank; seven unmapped widgets remain visible. Schedule 11 generates with the T1 package and roundtrips 28 decimal candidates plus its Boolean control in each language; five unmapped widgets remain visible. Schedule 12 generates with the T1 package and roundtrips eight writable line candidates plus all 75 receipt-table cells per language, preserving its English/French line 4 binding difference; three widgets remain unmapped. Schedule 13 generates with the T1 package and roundtrips eight writable candidates per language; line 2, 3, and 6 identifiers are normalized from exact XFA hierarchy while eight widgets remain unmapped. Schedule 15 generates with the T1 package and roundtrips all 53 writable candidates per language (51 amounts and two Boolean controls), with 14 widgets remaining unmapped. The T2 schedule inventory covers 28 return-referenced IDs and 27 bilingual landing-page pairs; Schedule 92 is explicitly recorded as not published by the CRA. All 27 published schedules now have pinned bilingual PDF fixtures; seven bilingual landing-page pairs lack page-level purpose text. For five pairs, PDF ingestion captures the opening explicit use-schedule bullet as localized purpose candidates with source hash and extraction method in SQLite. The generic page-to-manifest path now covers the bilingual 5006-R return, while the T2 inventory wrapper covers schedule inputs. Selected T2 schedules have bilingual field roundtrips for all SCH1 decimal lines and the SCH3 line 100 yes/no group; Schedules 56, 58, 27, 23, 38, 43, 20, 55, 63, 67, 68, 91, and 97 now generate with the T2 return and roundtrip normalized candidate slices. Schedule 27 now covers 148 candidates per language, including occurrence-aware lines 130, 150, 160, 170, 205, 206, 305, and 306 plus stable field keys for the MP/MPA calculations directed to lines 200/210; fresh tree ingestion maps 148 semantic value widgets and accounts for all 193 widgets; 45 unmapped widgets and 55 unresolved XFA paths have classified statuses, with no unclassified widget/PDF/XFA fields. Schedule 23 now normalizes and package-roundtrips all 30 cells of its six-column, five-row table alongside the year and amended-agreement choice, retaining its read-only filing-date instruction and two non-tax controls. Schedule 38 covers all 63/61 candidates, Schedule 43 covers its 56/54 writable candidates while retaining a read-only line 116 and its remaining widget/XFA gaps, Schedule 20 covers all 51 candidates per language while retaining 136 unmapped widgets and 130 unresolved XFA fields, Schedule 55 covers all 12 candidates per language with six remaining unmapped widgets, archived Schedule 63 covers all 92 candidates per language while retaining 116 unmapped widgets and 126 unresolved XFA fields, Schedule 67 covers its nine decimal candidates and line 050 yes/no control while preserving its PDF-derived localized purpose and 51 unmapped widgets, Schedule 68 covers seven English/eight French writable candidates while leaving English line 025 unresolved due to ambiguous PDF names, Schedule 91 roundtrips all 77 semantic fields per language, including three header field keys, ten business-activity checkboxes, 14 line 111 jurisdiction choices, and 15 structurally mapped row dates, leaving only three non-tax widgets unmapped, and Schedule 97 roundtrips its two recognized candidates per language while retaining 16 unmapped widgets. Next connect bounded package crawl entries directly to manifest generation and continue ingesting referenced schedules and T1 dependencies. Keep conditional text as evidence; do not turn package inclusion or T2 yes/no prompts into automatic tax decisions.
