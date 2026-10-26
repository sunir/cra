# Generic bilingual XFA read/fill/readback on the CRA T2 return

The candidate-ID generic runtime was exercised against CRA’s official 2026 English and French T2 returns. In each language it read a blank address candidate, wrote a test address into the unique proposed XFA dataset leaf, synchronized the one matching native PDF field, and read both values back. The results include the linked page/widget bbox. No form-specific manifest or LLM was used. Dataset-path and widget proposals remain review-required; this verifies data mutation and readback, not tax meaning or rendered appearance.

| Language | Candidate and label | Dataset path status | Widget bbox (points) | Native field | Test value / readback |
|---|---|---|---|---|---|
| en | `xfa:00009` · Line 011. Address of head office. | `form1.Page1.ID_Sub.Left_sub.Field_011` · `unique_name_candidate` | `[48.999000549316406, 270.99700927734375, 287.0, 281.9960021972656]` | `form1[0].Page1[0].ID_Sub[0].Left_sub[0].Field_011[0]` | `123 Example Street` / `123 Example Street` |
| fr | `xfa:00009` · Ligne 011. Adresse du siège social. | `form1.Page1.ID_sub.Left_sub.Field_011` · `unique_name_candidate` | `[49.007999420166016, 270.99700927734375, 287.0090026855469, 281.9960021972656]` | `form1[0].Page1[0].ID_sub[0].Left_sub[0].Field_011[0]` | `123 rue Exemple` / `123 rue Exemple` |

The English and French template and output hashes are retained in the companion JSON. Intake, read, and fill payloads validated against their schemas in both languages. Semantic mapping remains review-required; tax validation and rendered appearance are not implemented/verified.

The English T2 return also passed both choices in a two-state radio roundtrip. The raw option exports are preserved (`1` / Yes, `2` / No). Structural evidence links those ordered exports to native `/Opt` values and the two widgets' distinct declared appearance states, so the runtime updates and reads back both XFA dataset values and native `/V` values (`/0` for `1`, `/1` for `2`). The radio field has two linked widget boxes and remains review-required; rendered appearance is not independently verified.

- Radio candidate: `xfa:00006`
- State options: `[('1', 'Yes'), ('2', 'No')]`
- Selected raw export / readback: `1` / `1`
- Native PDF field: `form1[0].Page1[0].ID_Sub[0].Left_sub[0].RadioButtonGroup_010[0]`; raw state `1` maps to `/0` and raw state `2` maps to `/1`, with exact readback asserted by the regression.
