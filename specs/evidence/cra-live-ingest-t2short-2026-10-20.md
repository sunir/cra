# Live T2 Short page-to-SQLite pipeline check

On 2026-10-20, the public `ingest-page --url` command fetched the official
English T2 Short landing page and the explicitly selected CRA-linked PDF. It
extracted the title and purpose, wrote a generated manifest, and ingested the
PDF into a temporary SQLite catalog. The resulting catalog contains 129
semantic fields, 265 PDF fields, 154 widgets, 151 non-exclusive XFA fields,
16 XFA exclusive groups, and 504 text spans. SQLite retains all 167 XFA
records; the ingestion summary's field count excludes the group records.
Ingestion correctly remained `catalogued_review_required`.

The public CLI then read the blank corporation-name field on line 002, filled
it with `Live ingestion roundtrip`, and read that exact value from the output
PDF. The completed file has SHA-256
`5bcb41f3b69a22b78efe52d6e59bae2cd5b55e5764e9099633bbdfd88b48b241`. Whole-
artifact readiness remains false: the read coverage reports two unresolved
XFA paths, while all 129 mapped semantic fields are accounted for.

The same intake was replayed offline using the checked-in 2019 PDF and the
captured landing-page snapshot. Both hashes and the extracted title/purpose
matched the live run. The snapshot is
`data/artifacts/discovery/570b215eeb2556b96c42e524b385320510c89b34fd7a32f72f8c6b81f7fb5f06.html`;
the machine-readable discovery result and run evidence are
[`cra-t2short-live-discovery-2026-10-20.json`](cra-t2short-live-discovery-2026-10-20.json)
and [`cra-live-ingest-t2short-2026-10-20.json`](cra-live-ingest-t2short-2026-10-20.json).

This verifies official-page acquisition through selected-field read/fill/readback
without an LLM. It does not promote unreviewed semantic fields or grant
whole-form readiness.
