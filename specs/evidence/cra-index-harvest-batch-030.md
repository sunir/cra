# CRA index harvest batch 030

Command: `harvest-cra-index --limit 100 --workers 8 --include-static-layout`

Requested 100 entries; initial outcomes: `{'discovery_failed': 1, 'intake_complete': 99}`. The one transient discovery timeout was English T2202; an immediate single-form retry succeeded (`{'intake_complete': 1}`).
Selected form IDs: T2067, T2069, T2073, T2075, T2076, T2078, T2079, T2081, T2091IND, T2091IND-WS, T2092, T2093, T2094, T2095, T2096, T2100, T2101, T2107, T2121, T2123, T2124, T2125, T2140, T2141, T2142, T2143, T2145, T2146, T215, T2151, T2152, T2152-SCH1, T2152-SCH2, T2152A, T2153, T2154, T2155, T2156, T2157, T215SEG, T215SUM, T217, T2183, T2184, T2185, T2200, T2200S, T2201, T2202, T2203.
PDF language entries with static evidence: 99; new cell candidates: 4,533; new printed-identifier suggestions: 64. Text extraction issues in this batch: 0.

Cumulative database: 1,700 discovery entries (1,640 complete, 54 no direct PDF, 6 ambiguous, 0 transient failures); 850 distinct form IDs. 1,640 entries have static-layout evidence and 1,700 have landing-page evidence.
Static totals: 1,639 hash/version runs, 72,682 review-only candidates, 4,658 identifier suggestions.

SQLite quick check: `ok`; foreign-key violations: 0.
Raw per-entry output: `build/cra-index-harvest-batch-030.json`.
