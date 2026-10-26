# Return package inventory contract

## Story

As a preparer or agent, I need a versioned view of a selected T1/T2 return and its sourced supporting-form candidates so I can see what is known, what is missing from the catalog, and what still requires an applicability decision.

## Contract

`cra-forms package --form T1|T2 --edition EDITION --language en|fr --database DB [--context JSON] [--discovery-crawl JSON]` emits the `package-result.schema.json` envelope. The primary return includes edition, language-specific title/purpose/landing page, artifact fingerprints and current read/fill capability states. Context is retained as caller-provided JSON and is not interpreted as tax logic. When a bounded package crawl is supplied, `discovered_package_forms` lists every linked page candidate except the selected primary return, with localized metadata candidates, link context, resource URLs, fillable PDF candidates, and any catalogued artifact capability. The crawl language and form family must match the selected return, and page snapshot hashes are rechecked.

Dependencies come from two evidence sources: T1 accessible-label references from a return line to a supporting slip box, and T2 printed schedule references extracted from return page text. Each dependency records the target candidate, source artifact/location/text/method, catalog status, matching target artifact hashes and read/fill capability states, relationship and logic status. When a printed target identifier exists, raw target field candidates and their binding statuses are also included. `applicability_status` is always `not_evaluated`; `written_only` never implies an executable rule. A target's presence in SQLite proves catalog availability only, not that it belongs in an individual taxpayer's package.

## Verified fixture cases

- English and French Ontario 2025 T1 contracts expose line 10100 to T4 box 14 when the matching T4 language artifact is catalogued.
- English and French current-edition T2 contracts expose schedule candidates while keeping missing targets such as T2SCH100 in `target_not_ingested` until the caller ingests them.
- T1-to-T4 box 14 candidates point to catalogued T4 artifacts and expose the artifact-level `unsupported_xfa` status. The two raw template paths share one explicitly global `Slip1Box14` value; the package identifies the editable Slip1 path as one semantic candidate and retains the protected Slip2 copy separately.
- Supplying the bilingual Ontario T1 package crawls exposes 22 linked form candidates. After ingestion, 5006-C and 5000-S3 appear as catalogued T1 schedules with their localized official landing-page metadata, fillable PDF URLs, artifact hashes, and `unsupported_xfa` capability; T2203 remains an un-ingested conditional candidate without a fillable PDF resource in the selected crawl. The package test verifies 5000-S3 discovery and catalog resolution in both languages.
- Both language paths keep applicability unresolved and output `tax_validation_status: not_implemented`.

## Limits

This is a candidate inventory, not a package-completeness or tax-preparation engine. Discovered crawl candidates are included in the package response rather than persisted as taxpayer-specific package selections. It does not select schedules, aggregate slips, map all return fields, fill multiple documents atomically, or assert that the current fixture set covers all jurisdictions, years, schedules or supporting inputs.
