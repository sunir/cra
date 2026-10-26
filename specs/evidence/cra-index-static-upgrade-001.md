# CRA index static-layout upgrade batch 001

Command: `harvest-cra-index --limit 10 --workers 4 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Upgraded 10 English/French language entries across 5 form IDs: 5000-D1, 5000-R, 5000-S11, 5000-S12, 5000-S13.
Static-layout totals are 10 hash/version runs, 836 cell candidates, and 249 printed-identifier pairing suggestions.
The ten upgraded PDFs contributed 836 cell candidates and 249 identifier suggestions.

| Form ID | Language | Pages | Cell candidates | Identifier suggestions | PDF SHA-256 |
|---|---:|---:|---:|---:|---|
| 5000-D1 | en | 9 | 33 | 0 | `70bc4b41f3e6eea1cf559d6b2e4c0f09b46405c0bb43f2e93c14dc33f5b343f7` |
| 5000-D1 | fr | 9 | 30 | 0 | `5cb7e44abfefe29f883e78e2a1e17d47eef880fd5c298ec7fc2aa2fc3de9299b` |
| 5000-R | en | 8 | 263 | 131 | `7ae0da92bce93773648c3ff52da87e2d37b4aab467503cf9d99ef0034239c591` |
| 5000-R | fr | 8 | 260 | 110 | `092d796526721bf29c30c8c0c9dd7f6a9c01d37f46878d6d59f5a2babf240992` |
| 5000-S11 | en | 2 | 32 | 3 | `60015fc866fcb1f8a4dbf26d8222065eb2da511da525aafa07e45f6de224e727` |
| 5000-S11 | fr | 2 | 32 | 4 | `126e0340f3227209add303c41b90dfad68cb0a4cf633f163787e635d20c5ec59` |
| 5000-S12 | en | 3 | 82 | 1 | `db84f2d6cee57a6c6782982ba5d44af585070ff25a963815e4398fda9179e1a3` |
| 5000-S12 | fr | 3 | 82 | 0 | `78f069d30d5c0a222027d8999791554daaa075eb6452b49391069ddfd3686649` |
| 5000-S13 | en | 2 | 11 | 0 | `f4a9478a64621269d233abbf43e400772fdf7d34217ca9dc1d34b1dc8bbc47e8` |
| 5000-S13 | fr | 2 | 11 | 0 | `9ffbe997aa2814c65b0ae4b204888396642b7111494afeeac42af5372957a1c9` |

SQLite `quick_check`: ok; foreign-key violations: 0.
All extracted geometry remains review-required evidence. No tax semantics or writable mappings were promoted. Machine-readable per-entry output: `cra-index-static-upgrade-001.json`.
