# Story: Preserve and fill enumerated XFA field choices

As a form consumer, I need dropdown values and labels in source order so agents can validate or fill a choice field using the exact choices published in that PDF edition.

## Acceptance criteria

- XFA `choiceList` display labels and `<items save="1">` stored values are paired by source order and stored separately with artifact, template path, index, extraction method, and mapping status.
- Blank placeholders and visual separators are marked explicitly rather than presented as selectable values.
- `describe` exposes choices on raw fields and normalized fields when one exists.
- English and French option lists are preserved independently; equal labels do not imply equal stored values or complete semantic alignment.
- `fill` accepts only stored values from a fully paired list and rejects labels that differ from their stored values. Unbound or unverified choice fields remain unwritable.
- The T1 residence province selector accepts the stored code `ON`, reads it back exactly, and renders the visible label `Ontario` in PDF.js.
- Choices do not imply that the whole artifact is read/fill-ready.

Rendered T1 dropdown evidence is retained in `specs/evidence/t1-residence-dropdown-pdfjs.json` and `specs/evidence/t1-residence-dropdown-pdfjs.png`.
