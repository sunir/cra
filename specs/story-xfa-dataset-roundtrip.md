# Story: Read and write one XFA dataset value

A pipeline user wants to extract a populated XFA form or fill a blank one from canonical values, starting with one precisely addressed T4 dataset value.

## Acceptance criteria

- Given an XFA PDF and an explicit dataset path relative to `xfa:data`, reading returns the text value or `null` when the node is absent/empty.
- Given a source PDF and path-to-string values, filling updates only those dataset nodes, preserves the other named XFA packets, and writes a readable PDF.
- The written PDF can be reopened and read back to the exact supplied values. Values are XML text; no XFA JavaScript is run.
- Ambiguous paths, malformed packet arrays/XML, missing packets, and unsupported value types fail explicitly.
- This adapter does not imply that the PDF is visually rendered or safe for filing; capability remains review-required until appearance and interoperability are verified.
