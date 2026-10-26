# T2 Schedule 141 bilingual read/fill

Status: scoped read/fill is supported for all 39 semantic fields in the 2023 bilingual fillable edition. Applicability and GIFI calculations remain unevaluated.

The manifests under `data/sources/t2-schedules/` pin the official English and French CRA pages, PDF URLs, SHA-256 hashes, localized titles, and purposes. Each two-page PDF has 72 PDF fields, 58 widgets, and 46 XFA fields. The semantic contract has 39 writable fields: 24 Boolean answers, ten decimal values, three text entries, the corporation business number, and fiscal-year-end date.

All 54 normalized widgets bind to those semantic fields, including radio groups and checkbox controls with multiple widget appearances. The capability scope accounts for four unmatched widgets: Clear Data actions and two warning-note buttons. Seven unresolved XFA paths are excluded: the localized Clear Data control, two warning notes, and four page-number metadata fields. There are no unclassified fields or widgets. The manifests pin the field, widget, and exclusion counts and exact XFA paths; ingest rejects scope drift.

Public CLI tests in `tests/test_t2_schedule141.py` ingest and describe the bilingual form, read all 39 fields from a blank PDF, validate the read result against the shared schema, fill all values, and confirm exact readback. The test also asserts the 15 radio-option leaves are reported as choice controls separately from semantic fields. The existing package test fills and reads all 39 values alongside the T2 return. The schedule's sourced accounting instructions do not run as executable logic.
