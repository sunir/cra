# Story: Ingest one official T2 PDF into a queryable catalog

A maintainer wants to ingest the official current T2 fillable PDF as a versioned, source-linked catalog record, so downstream agents can inspect its PDF structure and know whether it is ready for reading or filling.

## Acceptance criteria

- Given the pinned official CRA source manifest and PDF, ingestion records its canonical form ID, official title and landing page, source URL, language, edition applicability, byte size, and SHA-256.
- Ingestion inspects the PDF without modifying the source and stores page dimensions, raw form field metadata, widget names/types, page indices, and PDF-space rectangles in SQLite.
- The catalog reports XFA/dynamic capability and does not claim read/fill readiness without a compatible implementation and verification.
- Re-running ingestion for unchanged bytes is idempotent.
- Corrupt or non-PDF input fails before a catalog edition is promoted.
- Network acquisition uses a bounded HTTPS transport; on requests connection/timeout failure, an HTTPS-only HTTP/1.1 curl fallback can retrieve the official artifact.
- Both transport paths enforce the same PDF signature, size limit and optional manifest SHA-256 before persisting content-addressed bytes.
- Integration tests use the acquired official PDF offline and assert evidence-backed structural counts and known source facts.
