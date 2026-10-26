# Story: Preserve T2 schedule references as package dependency candidates

As a package builder, I need schedule references stated in the T2 return stored with their source page and language so that known forms can be linked and missing package inputs remain visible.

## Acceptance criteria

- Deterministic extraction records schedule identifiers, relationship wording, evidence text, page index, source artifact, language, and method.
- References are candidates, not inferred applicability rules; `logic_status` remains `written_only`.
- A reference resolves to a form when that form is ingested later; unresolved targets remain explicit.
- `describe` exposes the dependency candidates with localized target titles where available.
- Tests cover the GIFI schedule list and the later resolution of T2SCH100.
