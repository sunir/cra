# T1248 Schedule D ingestion

Status: bilingual whole-artifact read/fill supported for the pinned 2025 edition; tax-rule logic is not implemented.

## Sources and artifacts

- English CRA landing page: <https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t1248.html>
- French CRA landing page: <https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t1248.html>
- Fillable PDFs: `https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t1248/t1248-fill-25e.pdf` and `https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t1248/t1248-fill-25f.pdf`
- Pinned local copies and discovery evidence: `data/sources/t1248/` and `specs/evidence/discovery-t1248-2025-{en,fr}.json`.
- Landing-page title and purpose are retained verbatim in each manifest's localized source records. The CRA says the schedule is for non-residents, deemed non-residents, and factual residents declaring residency status when filing a provincial or territorial return.

## Normalized contract

The form contains one tax-data answer: line 17700, `T1248:T1248-2025:line:17700:0:enum`. Its three localized choices use saved XFA values `1`, `2`, and `5`:

| Saved value | English label | French label |
|---|---|---|
| `1` | Non-resident of Canada | Non-résident du Canada |
| `2` | Deemed non-resident of Canada | Résident réputé du Canada |
| `5` | Factual resident of Canada | Résident de fait du Canada |

All three XFA controls bind globally to `form1.ResidencyStatus`; each has a distinct native checkbox export state and widget. The normalizer exposes one enum to prevent independent checkbox writes from creating contradictory status values. It preserves the localized instruction to tick the one box that applies, the source accessible labels, saved values, widget paths, appearance states, and both original and canonical bounding boxes. The widgets are on page 0; their 9-by-9 point rectangles are retained in PDF user space and crop-relative top-left display space.

The Clear Data control is an action, while CurrentPage and PageCount are page metadata. These are explicitly excluded from tax-data read/fill. The full inventory has one writable semantic field, three mapped widgets, no unclassified widgets or XFA fields, and three explicitly classified non-data XFA paths per language.

The enum enforces a single supplied choice and rejects any value outside `1`, `2`, or `5`. No residency determination or tax eligibility rule is inferred; the CRA form's wording is preserved as bilingual source evidence only.

## Verification

`tests/test_t1248_ingestion.py` starts from the pinned manifests and PDFs, ingests through the public CLI, describes the normalized schema, reads the blank PDF, fills and reads back each of the three choices, verifies all widget rectangles and native checkbox states, and checks invalid-value rejection without output creation. Its opt-in PDF.js matrix verifies each selected checkbox is visibly rendered and the other two remain unchecked in both languages. Run the renderer matrix with `CRA_PDFJS_RENDER=1 pytest tests/test_t1248_ingestion.py`; it uses the pinned PDF.js and Playwright tooling under `tools/pdfjs-xfa-renderer/`.
