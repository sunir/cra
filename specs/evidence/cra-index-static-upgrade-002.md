# CRA index static-layout upgrade batch 002

Command: `harvest-cra-index --limit 20 --workers 6 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Upgraded 20 English/French language entries across 10 form IDs: 5000-S15, 5000-S2, 5000-S3, 5000-S5, 5000-S6, 5000-S7, 5000-S8, 5000-S9, 5001-C, 5001-D.
All live static-layout totals are 30 hash/version runs, 2,103 review-only cell candidates, and 416 printed-identifier pairing suggestions.
This batch added 1,267 cell candidates and 167 identifier suggestions.

| Form ID | Language | Pages | Cell candidates | Identifier suggestions | PDF SHA-256 |
|---|---|---:|---:|---:|---|
| 5000-S15 | en | 4 | 61 | 6 | `e6e094d36ba7624558577c13ec62c6820e2d228788b538604e8947bd467cc24f` |
| 5000-S15 | fr | 4 | 60 | 9 | `37c5e451ae4b87722441ecbb7c6cb1b129caab3fcff64f1c0131352a09e8fc5b` |
| 5000-S2 | en | 1 | 16 | 0 | `e7018dc1f9894c8f15d1b1edf8b6e15470314f9691366163f484155265aeccea` |
| 5000-S2 | fr | 1 | 16 | 0 | `02522b992bdcfcdf07b9ee150929b2f40caa8f25f349b17857fcc228d804b0e2` |
| 5000-S3 | en | 4 | 103 | 22 | `23f3a645303fdc8b070dfbbd9559f0992e37d73d02a7df6fbdc589b832082565` |
| 5000-S3 | fr | 4 | 39 | 22 | `147a6961f21676d60342dbad9172dc514cc07c4dd44535e66df69af836d73bf3` |
| 5000-S5 | en | 6 | 20 | 4 | `b44bd192f2b7938a918dac3ee16722476b63fa288b6a0bf02cbce86cfd9f354c` |
| 5000-S5 | fr | 6 | 24 | 4 | `8ed0b91c95b689524adc9c648d69be7ce73d569f15c38a9eccde0c19bb25e17e` |
| 5000-S6 | en | 5 | 54 | 3 | `a31ecaf0c664485b616c6726ba14b0194891ae81e6297abfd28adcee3da78574` |
| 5000-S6 | fr | 5 | 52 | 1 | `70678ce1463da9e9432d20be2892f3c4db50b40be2f5b69f4961c364bed16454` |
| 5000-S7 | en | 4 | 29 | 8 | `168425cc58e86e4875bfe522ba7064833fa1f242c2c725179724b73a4a00f43f` |
| 5000-S7 | fr | 4 | 29 | 9 | `07aacc0e37a75c7279cd7b2718a049c7fb107ffe573c58923ea1b462eb814f2d` |
| 5000-S8 | en | 11 | 197 | 6 | `32827b2773fce2d4caab493809e2874949c5d5d2c800b7a7b2b2177c91534656` |
| 5000-S8 | fr | 11 | 197 | 5 | `90d55f6e2e992b60ebd58bc5f8dd42375472cd17d3cba871cfe1342a1dbc1786` |
| 5000-S9 | en | 2 | 39 | 6 | `aac16785c69833801b8b4c4d0203b6cfc49f48cd7638dc6e61b69a294ddc5542` |
| 5000-S9 | fr | 2 | 39 | 6 | `67038af12f7321847ef0c8a8be59b8d4f0fa67f96f0308205e81a487c08fb46a` |
| 5001-C | en | 4 | 139 | 31 | `d518f77f9130da820e7c49b54175828ae02e655e59e577b007d856208359af29` |
| 5001-C | fr | 4 | 139 | 25 | `58d2efaf884d124ec0cf701fd840a2ba278c6f20d1e53808e583f6179434d0f4` |
| 5001-D | en | 3 | 4 | 0 | `10273e8481125dab46e2ddd3ced93bbb926bed0626f7003c162752f8fdf37113` |
| 5001-D | fr | 3 | 10 | 0 | `e897ae1495c81650de81070d079ca447416dd67133e27adb3faf7c9fe464c7d4` |

SQLite `quick_check`: ok; foreign-key violations: 0.
All newly extracted geometry remains review-required and non-writable; this does not establish semantic tax mappings. Per-entry evidence is in `cra-index-static-upgrade-002.json`.
