# Story: Extract XFA template field definitions programmatically

A form-catalog maintainer wants the pipeline to extract embedded XFA field labels and input-type hints, so T1 input forms and T2 outputs gain machine-readable field descriptions without manual PDF transcription.

## Acceptance criteria

- Given an official XFA PDF, ingestion stores each named XFA template field with a hierarchical template path, field name, accessible label where present, typed input hint, binding hint, and maximum length where present.
- Repeated field names remain separate by template path and retain their separate labels/access states.
- Field definitions are extracted deterministically from the embedded XFA template; embedded JavaScript is never executed or promoted to tax rules.
- English T4 and T2 fixtures have independent expected field counts and representative labels/types asserted.
- Invalid or absent XFA template data yields an explicit error and no capability claim that implies semantic/read-fill readiness.
