# T2 return bilingual supported tax-field scope

## Pinned artifacts

The current T2 return edition `T2-2025-and-later-2026-05-04` has separate official English and French fillable PDFs, SHA-256 pinned in `data/sources/t2/t2-fill-26{e,f}.manifest.json`. Each manifest declares the same scoped semantic contract while retaining the artifact's own localized field paths.

The bilingual purpose statements are the exact localized candidates from the pinned T2 landing-page snapshots and now carry URL/hash provenance in their manifests. The English and French purpose records are covered by `tests/test_purpose_source_provenance.py`.

| Language | Semantic fields | Writable | Read-only | Mapped widgets | Unclassified widgets | Classified non-tax XFA controls |
|---|---:|---:|---:|---:|---:|---:|
| English | 318 | 317 | 1 | 346 | 0 | 14 |
| French | 318 | 317 | 1 | 346 | 0 | 14 |

The single read-only value is the `RC` program-account prefix. The exclusions are Clear Data actions, warning/footnote controls, and informational notes. Their accounting comes from the shared catalog classifier; the exact source artifact hash and expected counts are validated during ingestion. Enum option children remain accounted under their mapped parent enum groups.

## End-to-end evidence

`tests/test_cli_runtime.py::test_t2_complete_writable_slice_through_cli` runs ingest, describe, an unfiltered read of 318 semantic fields, fill of all 317 writable values, and another unfiltered read. It validates both read envelopes against the versioned schema, checks every written value, confirms the `RC` prefix remains unchanged, and rejects an attempted write to that read-only field.

`tests/test_pdfjs_render.py::test_current_t2_all_writable_fields_render_bilingually` verifies all 317 writable values and choice states against the blank PDF in English and French. The public CLI reports its own appearance status as unverified; the independent PDF.js gate provides the rendering evidence. Tax calculations and tax validation are not implemented, and Adobe Reader parity has not been verified.

Ingestion sets `read` and `fill` capability to `supported` only after checking the pinned artifact hash, semantic and widget counts, zero unclassified widgets, and classified non-tax exclusions. The general catalog replay remains structurally valid with SQLite integrity `ok` and no foreign-key violations.
