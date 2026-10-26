# Story: preserve source-pinned reviewer corrections

As a pipeline reviewer, I need a correction to a detected printed identifier to be recorded separately from raw PDF evidence and tied to the exact PDF and raw field structure, so that stale corrections cannot silently move to a later source.

## Contract

`cra-forms ingest --mapping-overrides overrides.json` accepts the versioned request in `schemas/mapping-override-request.schema.json`. Version 1 supports only exact XFA template-path corrections to `identifier_kind` and `printed_identifier`; it requires reviewer and rationale. The document SHA-256 must match the actual PDF. The path must identify exactly one extracted XFA field.

The correction is stored in `mapping_overrides` with its source SHA-256, a fingerprint of the raw field evidence, reviewer, rationale, and revision. Raw `xfa_fields` and `xfa_field_instances` remain unchanged. Semantic normalization applies the active correction as an overlay. Reingesting the same artifact replays the active correction. A source-hash mismatch or raw-field fingerprint mismatch fails ingestion, and the transaction does not promote the changed edition.

`describe` returns the applied correction provenance on the corresponding semantic field. The correction is an explicit reviewed normalization decision; it does not mark the entire form ready for reading or filling.

## Limits

Version 1 does not override binding paths, value types, widget mappings, or rules. Override files must be regenerated/reviewed for each new artifact hash. A correction cannot be replaced in place for the same source; create a fresh catalog after revising a decision so old semantic candidates cannot linger. Cross-language shared semantics are not inferred from a correction in one language.

To help with edition refreshes, `cra-forms draft-override-migration` compares active source overrides with a selected target edition in the same language. It proposes a re-review candidate only when the template path and complete raw-field fingerprint match exactly. Missing paths and changed raw fields are listed without a proposed correction. The draft is `review_required` and `promotion_status` is `not_approved`; it is not accepted by `ingest --mapping-overrides` and never changes catalog semantics. A reviewer must verify the new PDF and create a fresh source-hash-pinned override request.

```sh
uv run python -m cra_forms draft-override-migration \
  --form T2 \
  --from-edition T2-2025-and-later-2026-05-04 \
  --to-edition T2-next-edition \
  --language en \
  --database build/catalog.sqlite
```

Replace `T2-next-edition` with an edition already ingested into the database.

## Verification

`tests/test_mapping_overrides.py` validates the request schema, exercises the CLI, verifies the correction appears in semantic output while raw extracted identifiers remain unchanged, checks replay, then supplies the old correction with a changed source and verifies rejection before the new edition is inserted. It also checks that an unchanged raw field produces a review-only migration draft without applying it, while a changed label produces no proposed override. SQLite foreign keys remain clean.
