# Story: compare catalogued form editions

As a maintainer updating a CRA source artifact, I need a machine-readable comparison of two catalogued editions so I can review field, instruction, rule, binding, and layout changes before trusting prior mappings.

## Contract

`cra-forms diff-editions --form FORM --from-edition OLD --to-edition NEW --language en|fr --database catalog.sqlite` compares two editions of the same form in one language. Field identity starts with printed identifier kind/value and occurrence, then pairs repeated identifiers by stable XFA/PDF binding paths before falling back to value type and field ID. This keeps distinct fields that reuse a printed line number aligned without treating edition-scoped field IDs as globally stable. The report includes added/removed/changed semantic candidates, rule changes, source hashes and URLs, edition applicability/publication metadata, artifact structure and capability status, page geometry, field/widget geometry, and review-impact categories. Source URL, edition-context, structural, and capability changes have separate review-impact markers.

Every result has status `review_required` and `promotion_status: not_evaluated`. A changed source hash adds `source_artifact_review`; it is evidence that the artifact differs, not proof the extraction changed or a mapping is stale. The diff never approves, migrates, or invalidates mappings. English and French are compared separately because labels, paths, and geometry can differ by language.

## Limits

The current report compares the facts retained in SQLite. It does not compute visual page-image diffs, identify changed prose outside extracted rules/field descriptions, migrate reviewer overrides, or determine whether a changed field is legally equivalent. Those results require human review and, for layout, rendered comparisons.

## Verification

`tests/test_edition_diff.py` ingests an official T2 PDF and a synthetic metadata-revised copy under a second edition ID, changes its source URL and applicability/publication context, removes its prior capability declaration, and introduces controlled description, rule-text, and widget-coordinate changes in that test catalog. It asserts that each produces the expected review category without promotion. The synthetic edits test diff classification only; they are not CRA source changes.
