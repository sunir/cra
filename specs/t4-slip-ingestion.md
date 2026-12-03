# T4 slip input ingestion

The 2025 bilingual T4 slip is catalogued as an input to the T1 package. Its manifests retain the CRA landing-page URLs and pinned PDF hashes under `data/sources/t4/`. The localized purpose statements now quote the CRA landing-page descriptions and link to pinned HTML snapshots with SHA-256 provenance.

## Box 10 options

The fillable PDF stores Box 10 as 16 saved values: a blank placeholder and the 15 CRA province, territory, United States, and `ZZ` codes. The raw saved values and order remain unchanged. Ingestion attaches localized display labels from CRA's employer instructions and marks the blank value as a placeholder:

- [CRA T4 slip instructions, English](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/completing-filing-information-returns/t4-information-employers/t4-slip.html)
- [CRA T4 slip instructions, French](https://www.canada.ca/fr/agence-revenu/services/impot/entreprises/sujets/retenues-paie/remplir-produire-declarations-renseignements/t4-information-employeurs/feuillet-t4.html)

The field-option extraction method retains the language-specific CRA URL. Tests check the complete code set, localized labels, blank placeholder, and `ON`, `US`, and `ZZ` values.

## Mapped input slice

Both language artifacts now have 42 semantic candidates. In addition to the French Box 22/52 bindings, ingestion maps the six editable Slip 1 identity fields: employee first name, initial, last name, address, employer name, and tax year. Their bilingual source labels and exact XFA/PDF paths are retained; source maximum lengths remain available, and tax year is validated as a four-digit year. Ingestion also distinguishes the three editable Box 28 exemption checkboxes by their accessible labels: CPP/QPP, EI, and provincial parental insurance. Their native `/1` and `/Off` states are checked against the source's declared on/default/off values; the extra XFA value `2` is preserved as unmapped. Slip 2 fields remain protected and cannot be selected as independent inputs. During fill, the runtime mirrors supplied Slip 1 values into the exact protected Slip 2 AcroForm fields only when the XFA dataset path is explicitly global, the protected field has the corresponding Slip 2 path and type, and its native field is read-only. This keeps the printed duplicate synchronized without turning it into another taxpayer input.

The public-CLI test ingests each artifact, describes it, performs an unfiltered blank read, fills every mapped candidate, and performs an unfiltered populated read validated against the read schema. It checks exact values, including zero, leading-zero identifiers, dropdown choices, repeating other-information code/amount pairs, identity strings, the four-digit tax year, and true/false values for all three Box 28 choices. It also reingests each artifact and verifies that the candidate inventory stays stable. PDF.js independently verifies visible values for all 42 English and 42 French candidates, including identity fields and the checked/unchecked Box 28 states. The renderer used Chromium with Ubuntu shared libraries extracted under `/tmp`; system packages were not changed.

This is complete coverage of the declared 2025 Slip 1 input slice. Both language manifests pin 42 semantic/writable fields, 42 normalized widgets, 44 unmapped widgets (42 verified protected Slip 2 aliases and two Clear Data actions), zero unclassified widgets, and the localized action-control exclusion. The public read/fill capability is `supported` for this slice. This does not claim that every T4 field or every printed slip copy is independently normalized. The French Box 17A/22 and Box 20/52 label/path disagreements remain unresolved as field semantics; structural alias accounting does not turn those protected copies into separate inputs.

### Protected second-copy audit

The 42 protected controls in each language are the second printed copy, not another writable employee slip. For every XFA path under `form1.Page1.Slip2`, the dataset path candidate matches its corresponding `Slip1` path, the XFA access is `protected`, and the matching AcroForm field is read-only. Coverage records them as verified aliases. This includes Box 12 (employee SIN) and Box 10 (province or territory of employment): each is one semantic input backed by a shared XFA dataset node, and filling it updates the corresponding native controls on both printed copies. The bilingual CLI regression verifies this inventory, fills all mapped Slip 1 values, and checks that each protected Slip 2 native value is synchronized. PDF.js verifies the 42 mapped Slip 1 fields in both languages; the protected Slip 2 controls are not independent semantic inputs.

The French second copy has two path/label disagreements that remain unresolved: the `Slip1Box17A` path is labelled Box 22, and the `Slip1Box20` path is labelled Box 52. Those controls remain unclassified; the audit does not infer which label or path is correct. A few French accessible labels also use English text, which is preserved verbatim.

Evidence: `tests/test_cli_runtime.py::test_t4_complete_mapped_input_slice_through_cli`, `tests/test_package_fill.py::test_package_fill_reads_supporting_t4_and_copies_selected_value_into_t1`, `tests/test_pdfjs_render.py::test_t4_all_mapped_input_candidates_render_bilingually`, and `cra_forms/ingest.py::_normalize_t4_box10_province_options`, `_normalize_t4_box22_and_52_decimal_fields`, `_normalize_t4_box28_exemptions`, and `_normalize_t4_slip1_identity_fields`.

### Protected-copy synchronization

The fill runtime now mirrors selected writable Slip 1 values into protected slip copies only when the source and copy have the same globally bound XFA dataset path, XFA input/control type, PDF field type, and the destination PDF field is read-only. The same evidence-gated behavior also covers the exact shared aliases on T3, T4A, T4FHSA, and T5; both T3/T5 additional copies are checked. Tests compare native PDF values after fill while preserving the duplicate controls as protected, non-semantic fields. PDF.js appearance checks continue to cover only the visible editable first-copy inputs.
