# Story: Normalize evidence-backed semantic field candidates

A catalog consumer wants stable field IDs and language-specific descriptions across T1/T2 artifacts, with each candidate linked to its source XFA field, dataset name match and PDF widgets.

## Acceptance criteria

- Unique printed identifiers with a single matching XFA field per artifact produce a deterministic edition-scoped semantic field candidate.
- A candidate carries a value-type hint and normalization status; the pipeline does not claim semantic review or infer tax rules.
- English and French localizations are stored separately and linked only by matching form, edition, identifier, occurrence and value type.
- Repeated printed identifiers, missing identifiers and type mismatches are not force-aligned; raw evidence remains queryable.
- Candidate bindings link to dataset and PDF field candidates and to observed widget rectangles when uniquely addressable.
- `describe` exposes normalized candidates and their localized descriptions alongside the raw fields.
- Explicitly labelled social insurance numbers use identifier type when the source text mask supports digits; account-number labels with digit/letter masks retain their string identifier type and validate against that mask at fill time.
- Reingesting an artifact after an automatic value-type inference changes removes that artifact's obsolete candidate binding before creating the new type-scoped field ID; existing translations and other artifact bindings remain until those artifacts are refreshed.

The T4/T4RSP taxpayer and spouse SINs, T4RSP mixed-format account number, and T2 Schedule 7 member SINs exercise these rules. Regression tests cover ordinary printed-identifier candidates and shared-global presentation copies so type upgrades do not violate the unique artifact/path binding constraint.
