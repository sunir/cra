# Review bilingual PDF rule pairs

`review-bilingual-pdf-rule-pairs` stores explicit reviewer decisions for
candidate English/French rule pairs produced by `suggest-bilingual-pdf-rule-pairs`
or its indexed batch command. It records whether a pair is confirmed equivalent,
not equivalent, or deferred. Every decision is pinned to both PDF hashes and
both extracted rule candidate IDs.

Create a JSON request with this shape and source hashes/candidate IDs copied
from the pair report:

```json
{
  "schema_version": "1",
  "source_hashes": {"en": "<English PDF SHA-256>", "fr": "<French PDF SHA-256>"},
  "reviewer_id": "<reviewer or agent identifier>",
  "decisions": [
    {
      "english_candidate_id": "<English rule candidate ID>",
      "french_candidate_id": "<French rule candidate ID>",
      "decision": "defer",
      "rationale": "<optional review note>"
    }
  ]
}
```

Validate and persist it with:

```sh
uv run python -m cra_forms review-bilingual-pdf-rule-pairs \
  --database build/cra-index-intake.sqlite \
  --review review-decisions.json \
  --output build/rule-review-result.json
```

The request must match an existing v2 pair in SQLite. The operation is atomic:
an unknown candidate or source hash rejects the whole request. Exact replay is
idempotent; later or disagreeing decisions are retained as separate events
with content-addressed IDs. Review decisions do not change the original pair
proposal or promote it into an applicable rule. All decisions remain
`text_only`; executable tax logic is not created. The request and result
contracts are in `cra_forms/schemas/bilingual-pdf-rule-review.schema.json` and
`cra_forms/schemas/bilingual-pdf-rule-review-result.schema.json`.
