# T2 Schedule 23 ingestion slice

Status: scoped bilingual read/fill is supported for all 34 semantic fields: 33 writable values and one read-only instruction field. The CLI roundtrip passes for both languages. An opt-in PDF.js gate covers all 33 writable values and both amended-agreement radio states; it is skipped in environments without the renderer dependencies.

The sourced T2 schedule inventory points to the CRA's accessible fillable PDFs and localized purpose statements for T2 Schedule 23, Agreement Among Associated Canadian-Controlled Private Corporations to Allocate the Business Limit.

| Language | PDF SHA-256 | Landing page |
|---|---|---|
| English | `a16ab7cf49424a53bcc865c985aa26f030a7a72172eeaa45dffa8d1654a4babc` | [T2SCH23](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch23.html) |
| French | `75aefb99c10cf4a2a032b95ab71830525175e654f04a1635aa325f8f4912db83` | [T2SCH23](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch23.html) |

Each one-page PDF has 37 widgets and 37 XFA fields. Ingestion creates 34 semantic candidates: amount A, filing-date line 025, calendar-year line 050, amended-agreement yes/no line 075, and 30 allocation-table cells. The table normalizer pairs each of five rows and six columns using the exact localized XFA/PDF path and stores localized descriptions and source instructions; row/column keys are used because the cells have no printed line numbers. The amendment control has two widget rectangles with observed radio states. The manifests pin two excluded controls (Clear Data and the footnote) and their exact XFA paths; the two radio widgets are represented as one Boolean semantic field, leaving zero unclassified widgets.

Line 025's localized accessible label says “Do not use this area” / “N'inscrivez rien ici.” The ETL now preserves that as a `read_only_instruction` rule and marks the binding `candidate_read_only_instruction`; fill requests for the field are rejected, while blank readback retains its widget evidence. The rule extractor also uses verified field-to-widget bindings when XFA and PDF field paths differ, so it can preserve this instruction from its nested PDF widget.

The public CLI regression fills and reads back all 33 writable candidates (amount A, all 30 table cells, line 050, and a true amendment choice). Blank and populated unfiltered reads return all 34 semantic fields, preserve line 025 as blank/read-only, and separately account for the two form controls and the two radio-choice options. Values use the declared types; this gate checks data mapping and read/write behavior, not business-limit eligibility or the schedule's table arithmetic. Those sourced allocation rules remain instructions and are not executed by the runtime.

Tests: `tests/test_t2_schedule23.py`. The bilingual CLI contract and manifest-drift tests pass. The opt-in PDF.js gate fills all 33 writable candidates and checks values and both Yes and No amendment-radio states; it has not been run in this environment.
