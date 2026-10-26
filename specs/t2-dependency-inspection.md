# T2 schedule-reference candidates

## Source

The inspected source is the English accessible fillable T2 return PDF, `t2-fill-26e.pdf`, in the 2025-and-later edition. The catalog stores the PDF hash as the source identity and retains the extracted page text as evidence.

## Extraction

The first pass captures numbered schedule references written in the PDF text, including comma/and number lists. Each row stores the source artifact, zero-based page, language, exact source line, candidate target form ID, relationship label, and extraction method. It does not infer whether a corporation must file a schedule from those references; all records retain `logic_status=written_only`.

The current English artifact yields 35 source-line/reference rows across 28 distinct target schedule IDs. The T2 return explicitly says “Financial statement information: Use GIFI schedules 100, 125, and 141.” Those three candidates are recorded from page index 1. `T2SCH100` resolves after its bilingual schedule artifact is ingested; `T2SCH125` and `T2SCH141` remain `target_not_ingested`. Other printed schedule mentions are inventoried the same way, including conditional attachment language where explicit.

Three explicit conditional attachment statements are also stored in `rules`/`rule_localizations`, with their `If yes` condition text and `rule_targets`. They remain `logic_status=written_only`; no applicability logic is executed. The parser recognizes English and French conditional prefixes so French source artifacts can be added without translating evidence.

## Limits

This is an inventory of PDF text references, not a complete CRA package index. Repeated references from different source lines are preserved. No schedule applicability calculation, tax rule, or completeness claim is made. The French T2 main-return PDF has not been acquired, so this dependency inventory currently has English source evidence only.
