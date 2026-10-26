# T1259 generic AcroForm read/fill/readback end-to-end

Both CRA T1259 language PDFs were structurally ingested into a fresh generic SQLite database. The read pass accounts for every native candidate, marks toolbar controls unsupported, and fills two amount fields per language by candidate ID before exact readback. No LLM was used.

| Language | PDF SHA-256 | Candidates | Read | Unsupported controls | Written | Readback |
|---|---|---:|---:|---:|---:|---|
| en | `1a94cb985e5f42cb2d1de1b74b58717c664698c65000430118742089dbc1ef2d` | 91 | 91 | 4 | 2 | line 1 `1234.56`, line 2 `789.01` |
| fr | `08d4a305536a0aeeb346b036c43ff79d517c47ec88608c2eefcf4806be7da916` | 91 | 91 | 4 | 2 | line 1 `1234.56`, line 2 `789.01` |

The fill request and intake/read/fill result payloads validated against their JSON Schemas. Each write carries page/bbox evidence. Semantic mappings remain `review_required`, tax rules were not run, and appearance rendering is explicitly not independently verified.

SQLite quick check: `ok`; foreign-key violations: 0.
