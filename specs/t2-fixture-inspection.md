# T2 fixture reconnaissance

Fixture: English `T2 Corporation Income Tax Return`, 2025 and later tax years, current fillable PDF edition dated 2026-05-04. Source provenance is pinned in `data/sources/t2/t2-fill-26e.manifest.json`; the acquired official PDF is `data/sources/t2/t2-fill-26e.pdf`.

Observed SHA-256: `0b242d7ea6f05b532dcb6718d8a7946981b212aa598b679064171a02ba94aaa1`. Observed structure with pypdf 6.19.0 plus cryptography: 9 pages, 391 field-tree records, 368 widget annotations, and an XFA packet. The T2 landing page says the fillable form should be opened in Acrobat Reader. The return text states it applies to federal, provincial, and territorial corporation income tax except Quebec and Alberta; a shorter T2SHORT variant exists.

The widgets include hierarchical XFA-oriented names and page-space rectangles. The sample widget `form1[0].Page1[0].ID_Sub[0].BusinessNumber_Comb_NoCaption_Adv_EN[0].BusinessNumber_RC1[0]` is on zero-based page 0 with PDF rectangle `[264.999, 613.003, 370.999, 623.002]`. All 368 rectangles fall within their page media boxes in the acquired fixture.

The source is encrypted but opens with an empty password. XFA inspection is available through pypdf's AcroForm view, but a successful field write/readback and rendered appearance have not been demonstrated. The catalog marks both read and fill unsupported. Current ingest extracts the raw field tree and widget rectangles only; it does not assign semantic box numbers, bilingual descriptions, written rules, or reviewed mappings.

A network-backed CLI fetch was attempted after acquisition and timed out. The offline pinned fixture path and the live fetch's hash validation are covered separately; a fresh real-network run remains unverified in this environment. The initial binary itself was acquired from the official CRA URL and verified against the recorded checksum.

Sources:

- [CRA T2 landing page](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html)
- [CRA T2 returns and schedules](https://www.canada.ca/en/revenue-agency/services/forms-publications/t2-returns-schedules.html)
- [CRA official PDF usage guidance](https://www.canada.ca/en/revenue-agency/services/forms-publications/about-forms-publications.html)
