# CRA index static-layout upgrade batch 003

Command: `harvest-cra-index --limit 50 --workers 6 --include-static-layout`
Database: `build/cra-index-intake.sqlite`

Upgraded 50 English/French language entries across 25 form IDs: 5001-R, 5001-S11, 5001-S2, 5001-TC, 5002-C, 5002-D, 5002-S11, 5002-S2, 5003-C, 5003-D, 5003-S11, 5003-S2, 5003-TC, 5004-C, 5004-D, 5004-S11, 5004-S12, 5004-S2, 5005-R, 5005-S10, 5005-S11, 5005-S2, 5005-S6, 5005-S8, 5006-A.
All live static-layout totals are 80 hash/version runs, 5,355 review-only cell candidates, and 1,102 printed-identifier pairing suggestions.
This batch added 3,252 cell candidates and 686 identifier suggestions.

| Form ID | Language | Pages | Cell candidates | Identifier suggestions | PDF SHA-256 |
|---|---|---:|---:|---:|---|
| 5001-R | en | 8 | 263 | 131 | `db9a50a1da93b7b80b8dae83aa0d2601ecc0635d8cd740f762d4022c6e6dd219` |
| 5001-R | fr | 8 | 260 | 110 | `e3e9485f894bc0218353bf2d433d74cdb6b4bbe4d782ea091cc7ffc4d00df009` |
| 5001-S11 | en | 2 | 26 | 2 | `73600025b2a8065ca80edf195d7c936ed88d83859a5b437f25f4a608223012ec` |
| 5001-S11 | fr | 2 | 25 | 3 | `92414653ef500165c2293439cf7d8fc395fadbd289bbe6ef756c93c3fb72a749` |
| 5001-S2 | en | 1 | 15 | 0 | `9d20591681b6003483476915ea0a66c64c57d181212ed7b41b04a2ee3e45b321` |
| 5001-S2 | fr | 1 | 15 | 0 | `29a2ffa10170404df495980728230ee4e1a99d330bdceca4d1d6aac43e1328ba` |
| 5001-TC | en | 1 | 77 | 1 | `8f606effb99e287d28eeeb33f7c8361ca3549d22bdb13d924f6f05975a543583` |
| 5001-TC | fr | 1 | 64 | 1 | `8dd3eaa53da13403af64ca0e0b5e8ce7c52e7f6c74619afff26b3a6ffc9dfa57` |
| 5002-C | en | 4 | 140 | 32 | `c5b0f98b738ab7dff75164bcb86a86124344bd3c075ddb5a4a5e81a47ab1ce64` |
| 5002-C | fr | 4 | 137 | 27 | `70ca20be2b8110efcbaa7216332597ce4c20e44cce2ef248111158904d445d21` |
| 5002-D | en | 3 | 4 | 0 | `54758cb19510724245dc1c3f7d004791eaffec348c7353fc173b0882160e1576` |
| 5002-D | fr | 3 | 4 | 0 | `a84a19841e4e1096b7d1f736cfa8f97586174616abdc07e04c9bd762c4ff6b1d` |
| 5002-S11 | en | 2 | 26 | 2 | `dc464b1d4fd99247fc97de7ab9d4433d71ed87250b52d7b77748e620744951b2` |
| 5002-S11 | fr | 2 | 26 | 3 | `f5edaab8957fc429285eacffb100b202103ad8835d37688957c73e21a798bd65` |
| 5002-S2 | en | 1 | 15 | 0 | `176b8079c3abf3e852f96d0f83f0aaa9e441fd322f57ab3b4bffdb29e5266f92` |
| 5002-S2 | fr | 1 | 15 | 0 | `a5e587641404d49076487f1e1b2ee9e3dc7d7f6a6b5a864d00c9ab826c9b35fc` |
| 5003-C | en | 4 | 137 | 31 | `57e31014a790c1da92f35930dcc20111f501267d1e042607a6bca2bf34e5179e` |
| 5003-C | fr | 4 | 137 | 23 | `3ed0ee4cbd46824ef5557d56b9ef403def486307a20e2492413234c472f8eef1` |
| 5003-D | en | 3 | 4 | 0 | `b0bdd602acbb63e761049b243c0e2988006fccc1d6820c90a83d7bde1d92d389` |
| 5003-D | fr | 3 | 5 | 0 | `5503ca672a9a3dcff0b3fac1fddcc5809af3d8420dbbf1ae124c16b7ca212b86` |
| 5003-S11 | en | 2 | 26 | 2 | `a5c698ddc1dbd1c49ea0ca30864b9ad341166a9dfe60874fe0fa7ef811aba2a0` |
| 5003-S11 | fr | 2 | 26 | 3 | `a5ad85b08662ebe0d08814a3fc73b7b83dd3b1e856bccc9996922bda9fde7638` |
| 5003-S2 | en | 1 | 15 | 0 | `d2b8faf03edac765dd17329435260117df51abfd5648da0a9f6e7cfb7e7e7621` |
| 5003-S2 | fr | 1 | 15 | 0 | `315239e6428a0a8579226787832586e0f8f5155742cbe7b9c24d6a46b8ba43e3` |
| 5003-TC | en | 1 | 35 | 1 | `73cc758808ab5fdf2eafc3062ab7c74fdd1b7daf4de0eeeea3c482680fbdbde1` |
| 5003-TC | fr | 1 | 35 | 0 | `f4cc75945fe3a9e7852544dd1a5e253e1dc84b7b2bc0888fac572c70e433d02d` |
| 5004-C | en | 4 | 119 | 28 | `72fe52059de80316b9e8bcc448187f0ea6b4b88de0b344378c2a2c24367a33e3` |
| 5004-C | fr | 4 | 117 | 23 | `db76b8d21922b88bd7fe13906df138d4a8c65f3c63d25079f5e048d4c93633f9` |
| 5004-D | en | 3 | 4 | 0 | `6ffcabc7daa752d5d116d0166dafbdde0cbf1c354771685a66c1d6a985382a45` |
| 5004-D | fr | 3 | 4 | 0 | `5615ab36aca1894e79e724a90743c58f7552d66c659a19b39cb178b13b7dc228` |
| 5004-S11 | en | 2 | 20 | 2 | `7e2dd9d833b4741ca2639275054a6d7fdff91a37414b3b5c391eb6fd7860020d` |
| 5004-S11 | fr | 2 | 20 | 2 | `85069f3776c5cf45850ff1a16d35595bd442ba614d5935ed2c5312e2bad6f09b` |
| 5004-S12 | en | 1 | 92 | 2 | `086a27265be9ab73480ec81686ae28c06e4f76f59a66c5071e07ddc84840b052` |
| 5004-S12 | fr | 1 | 87 | 2 | `c4e9ed4aeff543a2e60fe6c28c15402e0a2099eadc9dc32544444be796809a92` |
| 5004-S2 | en | 1 | 15 | 0 | `66a1a1c5da0d18fbc5cbd597a8e75827dec666e57e7405a3e970a82f051fd835` |
| 5004-S2 | fr | 1 | 15 | 0 | `a50ac9dc918e00fff8ff4aeaa301a694c01250a0bdc8d22c67ede20c04e1a86d` |
| 5005-R | en | 8 | 262 | 130 | `2415f451e309fdf605d938ebbb859805a34d7e3ac1118faf1fa230c1503b19d3` |
| 5005-R | fr | 8 | 258 | 110 | `e09d6f7d7344253ebf01c223bc84a99a4825f3277607843aa96bca234832bd1c` |
| 5005-S10 | en | 2 | 18 | 0 | `6ba7d729a7d9f138a09a7ead27f0e490cfc5784ee3ff5976e4b5614a0fef1c51` |
| 5005-S10 | fr | 2 | 17 | 0 | `11c23920f45f9de64e08f3f7d06afd9a351d0b3d220648ab73a865cf6e6646cc` |
| 5005-S11 | en | 2 | 32 | 3 | `49d0a61ba9cf2b5fec6145131779a794e62eed005060b537028a1388f17e170f` |
| 5005-S11 | fr | 2 | 32 | 4 | `347e897dc697bb9e0b5d5cadf86711c0c419b1bc83a84ec95c37c2af46a2f874` |
| 5005-S2 | en | 1 | 16 | 0 | `08dadf9e792f08a0b717448eb20bb6a8b401a06e22d767227e0866b16ce43262` |
| 5005-S2 | fr | 1 | 16 | 0 | `ab60d8317a5ef7df45b64142da08cd2d7132febac0aa3b4788f2f8719e0521b8` |
| 5005-S6 | en | 6 | 53 | 3 | `72f049ac202e00db6a457018712a933537c2817fce00258d1a7003973bf91b37` |
| 5005-S6 | fr | 6 | 50 | 1 | `d7fce021ca38f69d0834ea4e7741819b16c7e27f29d3d8b6a0e6a1d2f10c883d` |
| 5005-S8 | en | 10 | 190 | 2 | `197c13f40efcf6921a10d78ad06459bbbf31b1aea173d4a8013ef26514fb8065` |
| 5005-S8 | fr | 10 | 190 | 1 | `f5e66091f9b89241554de89b1cb4732e546033a7f93698a8902b2ef491459989` |
| 5006-A | en | 2 | 39 | 0 | `5364f60648f8a8c4d77a10655bc46731579060d775c2151268b894a012409e19` |
| 5006-A | fr | 2 | 39 | 1 | `1f5cd36ea1e4df6a3582ad05af07a5b7e36dc1cc91ad7007d4e34276a62cdf69` |

SQLite `quick_check`: ok; foreign-key violations: 0.
Candidates remain review-required and non-writable. Per-entry evidence is in `cra-index-static-upgrade-003.json`.
