# Story: Identify a completed mapped standard-print PDF without an LLM

A user provides a completed standard-print CRA PDF and wants the catalog to identify its known form edition and language before reading mapped values.

## Acceptance criteria

- `read-static` accepts a PDF without form, edition, or language arguments when exactly one catalogued static artifact matches.
- Matching uses pinned catalog page text from multiple separated pages and is deterministic; it does not call an LLM.
- Optional form, edition, language, and artifact-SHA hints narrow the candidate set.
- A changed PDF hash is allowed when catalogued text anchors still identify the edition, so filled PDFs can be read.
- Unknown and ambiguous identities fail explicitly rather than selecting the first candidate.
- Read output records whether identity came from supplied hints or a catalogued content fingerprint.

## Current evidence and limits

The bilingual 2025 T2203 test fills a mapped amount, invokes the public `read-static` CLI with no identity hints, and checks the inferred form, edition, language, identity method, and exact readback. An unrelated PDF is rejected as unresolved. The matcher only identifies artifacts with catalogued static field mappings and enough stored text anchors; it does not semantically map arbitrary forms, identify scans without text anchors, or make a whole-form support claim. See `cra_forms/static_runtime.py::resolve_static_identity` and `tests/test_t1_t2203_printed_inventory.py::test_t2203_read_static_infers_identity_for_completed_pdf_without_llm`.
