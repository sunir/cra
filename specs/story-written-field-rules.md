# Story: Preserve written field calculation and condition rules

As a form consumer, I need the written formulas and conditional directions attached to the fields they describe, in the original language, so later validation logic can be implemented against CRA wording rather than reconstructed from memory.

## Acceptance criteria

- Explicit arithmetic instructions, yes/no conditions, and negative-to-zero instructions in XFA accessible labels are stored as rule candidates.
- Rule localizations retain the complete original label, source artifact, page, template path, language, and extraction method.
- Rule targets preserve the raw template path and link a semantic field ID only when the catalog has a unique evidence-backed field mapping.
- English/French T1 formula and negative-result wording is preserved independently; T2 calculation wording is also captured.
- Every extracted rule remains `written_only`; no arithmetic or eligibility logic is executed.
