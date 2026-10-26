# Bilingual GIFI written-rule ingestion for T2 schedules

## User story

As a caller inspecting or populating a T2 GIFI schedule, I can retrieve CRA's English or French written GIFI instructions with source provenance and see which amount fields they address. These instructions remain written-only evidence; the pipeline does not calculate, reject, or rewrite taxpayer values from them.

## Sources

- [RC4088, General Index of Financial Information (GIFI), English](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/rc4088/general-index-financial-information-gifi.html)
- [RC4088, Index général des renseignements financiers (IGRF), French](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/publications/rc4088/general-renseignements-financiers-igrf.html)

The bilingual T2SCH100 and T2SCH125 manifests pin hash-addressed local HTML snapshots. Re-fetching live CRA HTML stores its actual response hash because page telemetry can vary; offline ingestion checks the pinned snapshot hash. The balance-sheet validity section is applied to Schedule 100 only. The general reporting-in-dollars section is linked to all normalized GIFI amount fields on each ingested consumer schedule.

## Normalized result

`ingest-guide --guide-form RC4088 --guide-section ...` extracts language-specific heading-scoped sections and stores them in `guide_sources` and `guide_sections`. The `gifi_validity_check` section creates a localized `gifi_validity_check_items` rule; `gifi_reporting_in_dollars` creates a localized `gifi_reporting_in_dollars` rule. Both have `logic_status=written_only`, source text, source URL/hash, and `source_text_candidate` review status.

On Schedule 100, the validity rule links to the exact amount fields for GIFI codes 2599 (total assets), 3499 (total liabilities), 3620 (corporate total shareholder equity), and 3849 (end retained earnings/deficit when reporting a retained-earnings breakdown). The full bilingual source section also records the equality relationship and that required values may be zero. The reporting-in-dollars rule links to 111 fixed/repeated Schedule 100 amount fields and 163 Schedule 125 table amount instances, including occurrence-scoped duplicate codes. It preserves CRA's instruction to report actual dollars without cents. Rule execution is not implemented; amount fields remain typed as decimals because PDF adapter type and CRA reporting constraints are separate assertions.

## Acceptance checks

- English and French source snapshots are hash-checked and identify their expected localized section headings.
- Extracted text contains the localized balance-sheet equality and zero-amount instruction.
- The rule retains the RC4088 source citation and is marked written-only.
- The four fixed amount fields are linked with separate required/conditional relationships.
- The reporting-in-dollars section links all 111 Schedule 100 and 163 Schedule 125 fixed/repeated amount instances.
- Re-ingesting the same guide hash creates no duplicate rule localizations or targets.
- Existing T4012 lines 060/061 guide ingestion continues to pass unchanged.

## Reproduce

```sh
uv run python -m cra_forms ingest \
  --manifest data/sources/t2-schedules/t2sch100-fill-20e.manifest.json \
  --pdf data/sources/t2-schedules/t2sch100-fill-20e.pdf \
  --database build/catalog.sqlite
uv run python -m cra_forms ingest-guide \
  --manifest data/sources/t2-schedules/t2sch100-fill-20e.manifest.json \
  --language en --guide-form RC4088 --guide-section gifi_validity_check \
  --html data/sources/t2-schedules/guides/76b8787fd09cd6efa62b55cc5a9ed82d07d153db89af0b52d7b15d5cacfa5d30.html \
  --database build/catalog.sqlite
```

Repeat with the `20f` manifest, `--language fr`, and the French snapshot to populate the second localization.
Run the same command with `--guide-section gifi_reporting_in_dollars` to ingest the whole-dollar instruction for every amount field.

The Schedule 125 bilingual RC4088 appendix and whole-dollar rule ingestion is covered by `uv run pytest -q tests/test_gifi_schedule125.py`.
