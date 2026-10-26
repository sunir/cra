# T2 Schedule 50 shareholder information

The pinned CRA T2SCH50 PDFs are the English and French fillable resources
linked from their official landing pages. The current pinned resource is the
2019 edition; corporate-year applicability is not evaluated. The bilingual
manifests retain each landing-page title, purpose, URL, source PDF hash, and
resource context.

The normalized slice has 63 fields per language: three corporation header
values and six values for each of ten shareholder rows. The row fields are
line 100 shareholder name/type, line 200 business or partnership account
number, line 300 SIN, line 350 trust number, line 400 common-share percentage,
and line 500 preferred-share percentage. Line 300 is an identifier, preserving
leading zeroes; percentages remain exact decimal strings. English and French
labels come directly from the accessible XFA descriptions. The three header
fields and the twenty percentage fields use explicit mappings in the source
manifests, including the verified AcroForm-only bindings for the percentage
controls. The other forty row values are discovered from unique printed line
identifiers and exact XFA paths.

`tests/test_t2_schedule50.py` ingests each language through the public CLI,
checks all 63 localized descriptions and widget geometries, reads the blank
fields, fills synthetic values across all rows, and reads every value back.
The tests confirm all PDF/XFA fields and widgets are classified without an
LLM. A hash-pinned `catalog-evidence-v1` scope excludes only the Clear Data
action and, in English, the internal hyphenation metadata. Ingest now promotes
both language artifacts to `read_ready` and `fill_ready`; PDF.js independently
checks the filled appearance of all 63 fields in both PDFs. This scoped result
covers the mapped table, not tax calculations or schedule applicability, and
does not establish Adobe Reader parity.
