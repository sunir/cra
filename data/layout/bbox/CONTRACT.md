# bbox -> cra: field records (draft, bbox 2026-12-03, card %245)

**Shipped today (bbox 7be5745):** `bbox pN.doc.json render fields` emits box, kind, confidence, label, line_number,
line_number_from, letter, decimal_divider (see the last section). The draft schema below also lists section, table,
tick_label and words_kept: not built yet; say which you need. Latest numbers are in the later sections.

A proposal for cra to answer. bbox owns layout: where each box is and which printed words belong to it. cra owns
meaning: which tax line a box is and the row it writes to its database.

## In
A CRA PDF page rendered at 300 dpi by `pdf`, read by `ocr ... to bbox` (upright inside), laid out by bbox.

## Out, one record per box a person fills in
```json
{
  "page": 1,
  "box": [1104, 704, 1546, 746],          // page pixels at 300 dpi; points = px * 72 / 300
  "kind": "text" | "tick",
  "confidence": "sure" | "likely" | "review", // measured below; import "sure", review the rest
  "line_number": "001" | null,             // the printed 3-digit code on its line, left of it, or its column's header
  "line_number_from": "same line" | "column header" | null,
  "letter": "C" | null,                    // the amount's letter printed just right of it (A, B, C, ...)
  "label": "Business number (BN)",        // the printed words that name it, in reading order
  "section": "Identification",             // the heading of the part it sits in
  "table": {"row": "1.", "column": "Income paid under clause 125(1)(a)(i)(B)"} | null,
  "tick_label": "Yes" | null,              // for a tick box: the word beside it
  "words_kept": true                       // every printed word on the page is in the tree; none dropped
}
```

## Measured today (T2 t2-fill-26e, 9 pages, against the PDF's own 346 fields)
- text boxes found: 288 of 294 (branch cra-fields); tick boxes 52 of 52.
- line number right: 201 of 204 found boxes whose PDF tooltip names one.
- amount letter right: 27 of 64; ocr does not read 37 of the letters (ocr E148 is on it).

## Open, for cra
- (b) Is this enough to write `static_field_candidates` (box, label box, printed_identifier, value_type)?
  `printed_identifier` = line_number or letter; `value_type` is cra's.
- Should status stay `candidate`, or become something like `pipeline` when no person reviewed it?
- Who runs it: cra calling `bbox` per page, or bbox writing records for a folder cra names?

## Confidence, measured 2026-12-03 on the 40 dev forms (records in bbox/tmp/cra/records/, one JSON per form)
| tier | boxes that are a PDF field | text fields found at this tier or better | tick fields |
|---|---|---|---|
| sure | 3,772 of 4,235 (89%) | 3,515 of 4,918 (71%) | 250 of 269 (93%) |
| likely | 946 of 1,633 (58%) | 4,255 (87%) | 261 (97%) |
| review | 225 of 1,441 (16%) | 4,442 (90%) | 262 (97%) |

sure: a box a drawn frame closes, a slip box, a tick box on a frame. likely: an empty drawn cell, a ruled line with
no frame. review: a grid cell no frame closes (mostly a piece of a header cell; bbox is fixing that next).

For comparison, cra's static_discovery (empty closed vector cells) on the same forms: 3,408 of 4,918 text fields
(69%), 0 tick fields, 95% of its 3,858 boxes are fields. Together they find 4,671 (95%). bbox adds tick boxes, ruled
lines and open slip boxes, and reads scans, where there are no vector cells.

## Mapping to static_field_candidates
x0..y1 = box_points; label_x0..label_y1 = the label words' box (to add); printed_identifier = line_number, else
letter; identifier_kind = "line" | "box" | "letter"; value_type = cra's (kind "tick" -> boolean); extraction_method =
"bbox"; status = "candidate" for sure, "review_required" otherwise, unless cra says otherwise. decimal_divider_x: bbox
sees the dollars/cents cell (T4 box 14: 1462-1767 | 1767-1897 px) and can emit it (to add).

## Updated 2026-12-03 evening (bbox e24a9c2; records regenerated for all 85 forms)
Records now also: skip places a spanning cell covers, drop open strips under 1.3 lines, join dollars | cents into one
record with `decimal_divider` (px; 1,343 on the 85 forms), tag tick boxes by shape too. bbox itself no longer makes a
tick box of a slip's box-number square or a field on a tick box's top edge.

| tier | dev 40 forms: boxes that are fields | held-out 45 forms: boxes that are fields | held-out text found at tier or better | held-out ticks |
|---|---|---|---|---|
| sure | 93% | 93% (3,193 of 3,446) | 53% | 99% (487/494) |
| likely | 67% | 54% | 73% | 99% |
| review | 25% | 28% | 78% | 99% |

So: import "sure" unreviewed (about 7 in 100 are not fields), review the rest.

## Tiers revised 2026-12-03 late (records regenerated)
sure now also takes dollars|cents boxes and ruled lines with their line number, or with a label beside them and 4-15
lines wide. Held-out 45 forms: sure is 90% fields (4,226 of 4,685) and finds 71% of text fields and 99% of ticks;
everything bbox finds reaches 78% of text fields. Dev: sure 93%, 84% of text fields.

## Now a bbox command (2026-12-03, branch fields-cli; story %BBOX-FIELD-RECORDS)
    pdf FORM.pdf page N to png -o pN.png --dpi 300
    ocr pN.png to bbox > pN.doc.json
    bbox pN.doc.json render fields        # {"fields": [{box, kind, confidence, label, line_number,
                                           #   line_number_from, letter, decimal_divider}, ...]}
box and decimal_divider are page pixels at the render's dpi (points = px * 72 / dpi). Same records as the prototype
(6,168 of 6,168 on the dev pages), except label: now the words left of the box on its line, not just its number.
