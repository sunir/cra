# Generic static-cell fill on the CRA 2025 T1 return

The generic static-cell runtime was exercised against the official 2025 English and French 5000-R standard-print returns. It filled one review-only static candidate on page 3 (printed page 3) in each edition, then extracted the exact value back from the same pinned cell with `read-intake-cells`. No LLM or form-specific semantic mapping was used. The candidates are only heuristically labeled “(specify): Other income” and “(précisez) : Autres revenus”; the run demonstrates coordinate-based placement and readback, not that these are the correct fields for any tax concept.

- Template SHA-256: `15c0e42a494d59580da868c6e2c25e98d50caa45b5a5fd8b9816a9c7a2d0d0e4`
- Candidate: `p2:cell:132.0:488.5:459.0:500.3`
- Candidate bbox: `[132.0, 488.5, 459.0, 500.3]` points
- Test value / readback: `100.00` / `100.00`
- Output SHA-256: `068410b4a1f96ea571862dc2a8c2febf96098a90ead7988137f2a1b1ebabf33e`
- Read and fill result schemas valid: yes
- Semantic mapping: review required; tax validation not implemented.

An opt-in regression, `tests/test_pdfjs_render.py::test_manifest_free_5000r_static_cell_is_visible_in_pdfjs`, repeats the public
`intake-pdf` → `describe-intake` → `fill-intake` flow and checks that PDF.js's
text layer places `100.00` inside this candidate's bounding box. The test also
checks the renderer's PDF hash against the CLI's output hash. This verifies
text-layer placement for this one cell. It now also renders baseline and
filled PDFs through PDF.js plus `@napi-rs/canvas`, requiring the changed pixels
to fall inside this cell with only a small outside-cell tolerance. The
text-layer and raster checks passed on 2026-10-25. This is still not evidence
that the heuristic label has the right tax meaning or that every output is
visually correct.
