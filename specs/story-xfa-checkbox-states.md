# Story: preserve checkbox states without inventing boolean meaning

As a pipeline maintainer, I need the catalog to retain the raw states declared by an XFA checkButton so that future read/fill support can map checked, unchecked, and blank states from evidence.

## Contract

- Ingest records each declared XFA state in source order, including the template's declared default, with its extraction method and an explicitly unmapped status until its meaning is established.
- The catalog exposes those states on the raw XFA field record.
- Read/fill does not coerce an integer state to a boolean without a verified mapping and a writable PDF/XFA path.
- A checkButton may be XFA-only and have no AcroForm `/Btn` field; this is a capability fact, not a reason to infer a replacement mapping.

## Current T2 evidence

In `data/sources/t2/t2-fill-26e.pdf`, `CheckBox_262`, `_277`, and `_278` declare `<items><integer>1</integer><integer>0</integer><integer>2</integer></items>` and default to `0`, but have no matching AcroForm fields in pypdf's field tree. The source does not establish how these three values correspond to a writable native state, so boolean fill remains unsupported.

The bilingual T2SCH141 PDFs provide a narrower supported case. Lines 301, 302–304, and 310 have two ordered XFA items that match their native widget export and off states in both languages. French lines 312–313 also have this pattern. The checked exports are `/2` for 301/310/312/313 and `/3` for 302–304; all use `/Off` when unchecked. Updating only the XFA dataset did not change the visible native widget. Updating both the XFA dataset and widget state produced checked and unchecked output in PDF.js 5.4.624 for line 301 in both languages, and checked output for line 302 in both languages. All supported two-state fields roundtrip JSON Booleans in bilingual integration tests. The runtime reads them as Booleans only when XFA and native widget states agree. String inputs `"true"`/`"false"` are also accepted for the existing string-oriented CLI contract. The form remains `unsupported_xfa` overall.

T2SCH141 lines 300 and 311–313 and the T2 main return's 63 attachment checkboxes expose `1`, `0`, `2` with default `0`. Their native widgets expose `/1` and `/Off`, matching the first XFA item and the declared default. Runtime maps only those two values and leaves `2` unmapped. Tests cover true/false roundtrips for the bilingual T2 return and T2SCH141 controls, plus the unknown `2` read state. PDF.js confirms both checked and unchecked display for T2 line 150 and T2SCH141 line 300 in English and French. This does not claim that the third value means blank or false.

The yes/no questions are XFA `exclGroup` controls with two `checkButton` children and one native two-widget radio group. In both languages, the XFA group has a unique dataset node and the PDF group has two ordered options/widgets. English source states may be `Yes`/`No`; French and some English groups use `1`/`2`, with localized option captions `Oui`/`Non` or `Yes`/`No`. The captions establish Boolean meaning, while AcroForm `/Opt`, export states, and widget order establish the write path. All 15 yes/no groups roundtrip JSON Booleans with blank kept distinct from false. PDF.js confirms the selected Yes/No radio index for line 095 in both languages and both answers.

## Acceptance

- Reingesting the current English T2 fixture retains the exact source state order and labels every state `raw_xfa_state_unmapped`.
- Runtime rejects Boolean fill until the state mapping and output path are verified; a third raw state can remain unsupported while a two-state native mapping is enabled only for evidenced values.
- Future support must test each state against the rendered output, including baseline blank appearance, rather than only checking serialized XFA values.
- T2SCH141 two-state lines roundtrip true/false wherever their dataset path and widget export states match; lines 301 and 302 render in both languages in PDF.js.
- Three-item T2 main-return and T2SCH141 checkboxes roundtrip true/false only when the XFA default and native PDF exports align; value `2` stays unmapped.
