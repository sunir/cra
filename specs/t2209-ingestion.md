# T2209 bilingual generic intake

The 2024 Federal Foreign Tax Credits form is archived as blank English and
French PDFs with pinned CRA landing-page snapshots, official PDF URLs, SHA-256
hashes, localized titles, and purpose text in
`data/sources/t1-inputs/t2209/source.json`.

The public `intake-pdf` pipeline recognizes both official PDFs as T2209 and
stores 41 review-required XFA field candidates per language. The English PDF
has 65 AcroForm fields, the French PDF has 61, and each edition has 35 widgets
across five pages. The generic intake stage also captures 31 English and 21
French written-rule candidates. It performs no OCR on these PDFs because their
instructions and fields contain embedded text.

A bilingual public-CLI regression checks the pinned source hashes, intake and
runtime schemas, localized title and language, candidate and rule inventories,
blank read, one decimal-field fill/readback, bounding-box evidence, and SQLite
integrity. API-key environment variables are removed for the subprocesses. The
field and written-rule candidates remain review-required; this does not claim
whole-form semantic mapping, tax-credit calculation, or filing readiness.

The PDF title contains no form number and its first cross-reference is to
T1032. Form identity detection now scans all extracted page text and selects
the most frequent CRA form identifier, preserving first occurrence on ties;
an identifier in PDF metadata remains higher-confidence evidence. Extractor
version 41 records this correction. The already-running full-corpus v40 replay
uses its original loaded code; a complete v41 offline replay is still required
after v40 completes.
