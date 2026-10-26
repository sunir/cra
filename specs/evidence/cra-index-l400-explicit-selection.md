# Reviewed bilingual CRA L400 PDF selection

The official [archived L400 page](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/l400.html) exposes two distinct fillable PDFs for 2023. The selected `04-23` PDFs have July 2023 creation/modification metadata and 59 widgets in each language; the `23` alternatives have January 2023 metadata and 55 widgets. The newer revision was selected explicitly after review. The source URLs, landing-page hashes, selected PDF hashes, and metadata are in `cra-index-l400-explicit-selection.json`.

The SQLite discovery rows retain the selected URL and PDF hash and record `pdf_selection_method=explicit_source_selection`. The public index-harvest regression verifies explicit source selection and persistence.

The hash-pinned local page/PDF fixtures also drive the end-to-end generic
`harvest-cra-index` → describe → blank read → fill → readback regression in
`tests/test_generic_runtime.py::test_manifest_free_l400_generic_intake_fill_readback`.
