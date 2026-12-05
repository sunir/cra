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
links, and unknown detector statuses. Coordinates convert from pixels at the
reported DPI to top-left page points. Degenerate boxes are retained as
rejection evidence in the run report but do not enter the field-candidate table.

The SQLite records are deliberately separate from approved semantic fields:

- `static_layout_runs` stores the source, detector summary, full provenance and
  native-control match report.
- `bbox_page_layouts` stores each full layout tree and its coordinate space.
- `static_layout_candidates` stores the flattened candidate regions, labels,
  section/table/tick context, confidence and matched native widget details.

All records have `review_required` status and `writable = 0`. The detector's
`sure` tier is a higher-confidence geometry candidate; it does not mean a tax
line, bilingual semantic field, validation rule or fill mapping was verified.
`likely` and `review` records are retained for triage. A form with controls that
are invisible on the printed page will need native-PDF extraction to recover
them; bbox cannot see invisible controls.

## Current evidence

The tracked sample handoff is for English T2 2026. It contains 9 full page
trees and 442 regions (397 `sure`, 45 `review`). bbox classifies 368 PDF controls:
22 push buttons, 346 fillable controls. Its handoff matches 334 of the 346
fillable controls at IoU >= 0.5, and 330 matches agree on text-versus-tick kind.
T2 was in bbox's tuning split, so these are development results, not blind
validation.

The CRA-side maximum one-to-one geometry scorer independently compares imported
regions to the catalog's native widget rectangles:

| Form edition | Confidence tier | Candidate regions | Matched at IoU >= 0.5 | Native widgets | Candidate precision | Widget recall |
|---|---|---:|---:|---:|---:|---:|
| T2 2026 | sure | 397 | 334 | 368 | 84.1% | 90.8% |
| T2 Schedule 1 2025 | sure | 148 | 143 | 149 | 96.6% | 96.0% |

The T2 native-widget denominator includes 22 push buttons, which are not
fillable. Among the 346 fillable controls, the bbox handoff matches 334 (96.5%).
The Schedule 1 result uses bbox's starter field records; its provenance does not
declare a blind split. The experiment details and PDF hashes are in
[`bbox-native-widget-overlap-2026-12-05.json`](evidence/bbox-native-widget-overlap-2026-12-05.json).

T2203 has no native widget fields to score. Its starter output yields 3,117
valid candidates from 3,120 records across 106 pages; three zero-width records
are recorded as rejected. This count is not an accuracy measure. The T2203
starter does not yet include the full page-tree/control-match handoff.

## Remaining work

The import stage works without an LLM, but full-form readiness still needs
bilingual descriptions, semantic identity mapping, reviewer approval, and
field-level read/fill tests. The bbox handoff currently covers T2 English; it
does not provide French counterparts. The complete `pdf -> OCR/upright -> bbox
-> SQLite` workflow also depends on the external rendering and layout tools;
the CRA command consumes their handoff and does not launch those tools itself.
