# bbox layout intake

The CRA package now has a deterministic adapter from bbox's machine-readable
layout output to the SQLite review queue. It does not ask an LLM to inspect the
PDF. bbox's PDF/OCR/upright/layout tools detect regions and preserve page words;
the CRA importer checks the output against the pinned PDF and stores it.

## Handoff and import

A bbox handoff contains `PROVENANCE.json`, `match.json`, one `pN.fields.json`
and `pN.tree.json` per page. Provenance pins the source SHA-256, DPI coordinate
convention, bbox/OCR revisions and invocation. `match.json` links detected
regions to native XFA or AcroForm controls by same-page intersection-over-union
(IoU). These native widget links remain the fill/read targets for interactive
PDFs. If a handoff lacks `match.json`, CRA generates a deterministic maximum
one-to-one same-page IoU link from its already-catalogued widget geometry.

Run the CRA importer after producing the handoff:

```sh
uv run python -m cra_forms ingest-bbox-fields \
  --pdf /path/to/official-cra-form.pdf \
  --handoff-dir /path/to/bbox/handoff \
  --database build/catalog.sqlite
```

The importer rejects a source-hash mismatch, missing page geometry, incomplete
page coverage, unsupported page rotations, out-of-page boxes, invalid match
links, and unknown detector statuses. If the exact PDF is not yet in the CRA
artifact catalog, it derives page geometry from the pinned PDF. bbox-reported
native-widget matches are retained as unverified evidence and are not attached
as verified native controls until the catalog has matching widget rows. Coordinates convert from pixels at the
reported DPI to top-left page points. Degenerate boxes are retained as
rejection evidence in the run report but do not enter the field-candidate table.

The SQLite records are deliberately separate from approved semantic fields:

- `static_layout_runs` stores the source, detector summary, full provenance and
  native-control match report.
- `bbox_page_layouts` stores each full layout tree and its coordinate space.
- `static_layout_candidates` stores the flattened candidate regions, labels,
  section/table/tick context, confidence and matched native widget details.
  Candidate JSON also preserves bbox record IDs, line-number provenance, decimal
  dividers, and character-comb divider positions in source pixels and PDF points.
  Comb geometry remains review evidence; it does not map a PDF internal data node.

All records have `review_required` status and `writable = 0`. The detector's
`sure` tier is a higher-confidence geometry candidate; it does not mean a tax
line, bilingual semantic field, validation rule or fill mapping was verified.
`likely` and `review` records are retained for triage. A form with controls that
are invisible on the printed page will need native-PDF extraction to recover
them; bbox cannot see invisible controls.

## Current evidence

The focused evidence table below shows five representative handoffs: English T2
2026, T2 Schedule 1 2025, T1 General 5000-R 2025, print-only T2203 2025, and
checkbox-heavy T1 Schedule 6 2025. The separate 40-form development batch also
uses bbox revision `e6da6b7` and OCR build `fd111d4` on every page. Field regions,
full page trees, PDF widget matches, and provenance are tracked under
`data/layout/bbox/`.

| Form edition | bbox split | Regions (sure / total) | Fillable native controls | Matched controls | Sure-tier linked regions | Matches with correct kind |
|---|---|---:|---:|---:|---:|---:|
| T2 2026 | dev/tuned | 369 / 442 | 346 | 334 (96.5%) | 333 / 369 (90.2%) | 330 / 334 |
| T2 Schedule 1 2025 | dev/tuned | 147 / 160 | 145 | 143 (98.6%) | 143 / 147 (97.3%) | 143 / 143 |
| T1 General 5000-R 2025, original blind handoff | held-out check at first score; now retired | 205 / 406 | 278 | 186 (66.9%) | 137 / 205 (66.8%) | 186 / 186 |
| T1 Schedule 6 5000-S6 2025 | dev/tuned | 62 / 104 | 74 text + 8 checkbox | 65 (all 12 checkboxes; 53/62 text) | 56 / 62 (90.3%) | 65 / 65 |
| T2 Schedule 91 2021 | dev/tuned | 95 / 110 | 93 | 92 (98.9%) | 92 / 95 (96.8%) | 92 / 92 |

T2, Schedule 1, and T1 Schedule 6 are development data; they do not count as
blind validation. Correction: T1 General was in bbox's held-out check split at
its first score: 186 of 278 fillable controls matched and 137 of 205 `sure`
regions matched. bbox retired it from held-out use after that score. bbox then examined a blank T1 and tuned the detector. The current package has 388 regions (144 sure, 144 likely, 100 review) and
matches 258 of 278 controls; 129 of 144 sure regions link. Comb runs such as
SIN/date cells are now grouped into one text record with internal character
boundaries, so run capacity can be compared with a PDF field MaxLen. All previously
prioritized T1 fields now match. The Schedule 6 sample matched every checkbox
and 53 of 62 text controls. The remaining misses are mostly printed tax
chart constants and the province dropdown; day-cell geometry still needs OCR review. Treat the current score as a tuned
diagnostic, not a blind result or general performance estimate. Package history
and the independent original blind score are recorded in the evidence JSON.

### Forty-form development batch

bbox supplied a reproducible development batch covering 40 forms. CRA imported
all **6,442 handoff records and 153 page trees**; bbox removed three zero-width
T4 page-edge slivers before delivery, so there were no rejected records. The current
confidence totals are 4,722 sure, 567 likely, and 1,153 review. Comb-run merging
reduced the count from 6,472, then boundary refinement changed it to 6,442,
without changing the page count. bbox reports development comb fields with MaxLen
2–30 matched increasing from 163 to 174 and correct character-count matches
increasing from 31 to 41; widget-match totals stayed unchanged. The batch reports 4,685 of
5,187 fillable controls matched; 36 PDFs had exact catalog artifact/widget
records, allowing CRA to verify 4,487 matches. Four PDFs had no catalog artifact
rows, and their original bbox manifest lacked form identity. Their exact hashes
were checked and page geometry was read directly from the PDFs; CRA linked form
IDs and available URLs from the bilingual index snapshot in the aggregate
manifest. Their 198 bbox-reported widget matches remain unverified. The imported
PDFs are T5008, T5SUM, the 2026 T4 edition, and a local 2025 T2202 edition; the
2025 T2202 PDF is not among the index snapshot's direct PDF URLs. All candidates remain
review-required and non-writable. These are development/tuning forms, not held-out
validation. The per-form SHA, source metadata, split and counts are recorded in
[`manifest.json`](../data/layout/bbox/manifest.json) and the original
[`DEV40_MANIFEST.json`](../data/layout/bbox/DEV40_MANIFEST.json). The all-form
ledger joins manifest entries by form ID, language, and PDF hash, so uncatalogued
source PDFs appear without double-counting catalogued editions.

### Sealed held-out check aggregate

bbox reports a one-time score on **44 sealed check forms** (T1 General excluded
because its check split was breached by the original blind read and later tuning).
Comparing bbox `7561055` with `e98e731` (then confidence-only `53c4619`), review-or-better text-field detection
rose from **3,801/4,791 (79.3%)** to **3,934/4,791 (82.1%)**. Before confidence
recalibration, sure-tier text field detection rose from **3,497/4,791 (73.0%)**
to **3,531/4,791 (73.7%)**. Across that geometry update, records on no PDF
field fell from 1,729 to 1,474. Confidence-only revisions on the earlier OCR build raised reported sure precision
from **91.5%** to **93.8%**, then **95.5%**; the latter moved 81 non-field records
and 71 real fields from sure to review. bbox then rebuilt all 42 handoffs with OCR `61eb97d` / bbox `4e99411`, reporting
94.2% to 94.9% sure precision. The latest sealed-score rebuild uses OCR `f73ebff` / bbox
`e6da6b7` and adds comb-run detection. A later OCR-only boundary refinement uses
`fd111d4` with bbox unchanged and has no new held-out score. On the same 44 sealed check forms, bbox
reports sure precision rising from **94.9% to 95.6%**, 66 fewer junk records (28
remain sure), and no real field lost. Review-or-better detections increased from
**4,024 to 4,038 of 4,791**. Because OCR and record grouping changed, this result
is not directly comparable to earlier builds. bbox reports misses remain in T2202
two-character boxes, one-divider two-character cells, T3 Summary `1|2|4|2` combs,
and two-row-tall dates; top-rule ticks may also be missed. The packages remain sealed, so CRA cannot independently inspect or
reproduce per-form scores. These are geometry results, not semantic-field or
tax-rule accuracy. The report and limitations are recorded in the evidence JSON.

An independent CRA-side maximum one-to-one IoU scorer is also recorded in the
evidence file. For T1 General, it matches 138/205 `sure` regions when scoring
that tier alone, and 186/406 regions across all tiers. The tier-only count can
differ by one from bbox's whole-form assignment because the two scoring passes
make different assignments around overlapping regions.

T2203 has no native widget fields to score. The current frozen-OCR package has
2,948 candidates across 106 pages, with no rejected geometry. The package is
unseen by bbox tuning, but has no native controls for an accuracy comparison.

The experiment details, native PDF hashes, independent scores and reported
handoff counts are in
[`bbox-native-widget-overlap-2026-12-05.json`](evidence/bbox-native-widget-overlap-2026-12-05.json).

## Remaining work

The import stage works without an LLM, but full-form readiness still needs
bilingual descriptions, semantic identity mapping, reviewer approval, and
field-level read/fill tests. Current bbox handoffs cover T2, T2 Schedule 1, T1 General, T1 Schedule 6, and
T2203 in English; there are no French counterparts yet. The complete `pdf -> OCR/upright -> bbox
-> SQLite` workflow also depends on the external rendering and layout tools;
the CRA command consumes their handoff and does not launch those tools itself.
