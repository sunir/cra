# Generic intake: 2025 standard-print T1 return

Ran `intake-pdf --include-static-layout` on the local official English
standard-print 5000-R PDF (`data/sources/t1-national/5000-r-25e.pdf`) using the
manifest-free path. The source hash is
`15c0e42a494d59580da868c6e2c25e98d50caa45b5a5fd8b9816a9c7a2d0d0e4`.

| Measure | Result |
|---|---:|
| Pages | 8 |
| Embedded text spans | 1,176 |
| AcroForm fields / widgets | 0 / 0 |
| XFA fields | 0 |
| Static answer-cell candidates | 277 |
| Printed-identifier pairing suggestions | 136 |
| Candidate cells with at least one printed identifier | 229 |
| SQLite integrity / foreign-key violations | `ok` / 0 |

The observed standard-print input shape is text plus vector geometry, rather
than native fillable fields. Manual inspection of the candidate rows exposed a
type-heuristic error: “Mailing address (apartment - number, street)” was
classified as an integer because “number” outranked “address.” Extractor v8
now prioritizes explicit text labels and count terms over broad monetary cues;
that address is now a text candidate. Printed-number matches and all other
detected semantics remain review-required suggestions.

Machine output: `build/standard-print-intake-result-v8.json`; SQLite source:
`build/standard-print-intake.sqlite`.
