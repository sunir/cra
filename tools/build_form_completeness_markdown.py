#!/usr/bin/env python3
"""Render the reconciled CRA form inventory as a grouped, human-readable table."""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "specs/evidence/cra-form-completeness.csv"
OUTPUT = ROOT / "specs/evidence/cra-form-completeness.md"
GROUP_ORDER = [
    "T1", "T2", "NOAS", "RESP", "RRSP", "FHSA", "TFSA", "RRIF", "RDSP",
    "Other common financial planning", "Other CRA / objective unclassified",
]


def esc(value: str) -> str:
    return (value or "").replace("|", "\\|").replace("\n", " ").strip()


def read_rows() -> list[dict[str, str]]:
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def render(rows: list[dict[str, str]]) -> str:
    counts = Counter(row["target_objective"] for row in rows)
    catalogued = [row for row in rows if row["catalogued"] == "yes"]
    lines = [
        "# CRA form completeness inventory",
        "",
        f"This table contains **{len(rows):,} unique form identifiers** from the bilingual CRA forms-by-number index snapshot, grouped by the current target-objective classification. It includes catalogued and not-yet-catalogued candidates. The index snapshot is a discovery census, not proof that every CRA publication or historical edition is represented. T2 Schedule 92 is tracked separately as an unpublished worksheet dependency, not counted as a CRA-published form.",
        "",
        f"Current catalog: **{len(catalogued)} of {len(rows):,}** forms have ingested artifacts. Catalogued rows have per-language counts below; `—`/zero means no mapped count is recorded, not that a form has no fields. OCR is reported independently from digital PDF field extraction.",
        "",
        "| Objective | Form IDs | Catalogued |",
        "|---|---:|---:|",
    ]
    for group in GROUP_ORDER:
        group_rows = [r for r in rows if r["target_objective"] == group]
        lines.append(f"| {group} | {len(group_rows):,} | {sum(r['catalogued'] == 'yes' for r in group_rows):,} |")
    known = set(GROUP_ORDER)
    for group in sorted(counts.keys() - known):
        group_rows = [r for r in rows if r["target_objective"] == group]
        lines.append(f"| {group} | {len(group_rows):,} | {sum(r['catalogued'] == 'yes' for r in group_rows):,} |")
    lines += ["", "`NOAS` is an explicit objective bucket. No standalone CRA form candidate in this snapshot is classified as an NOA-generation form; notices of assessment are CRA outputs, while adjustment/objection forms remain classified by their own purpose.", ""]

    columns = ["Form", "English title", "French title", "Official EN/FR pages", "Index EN/FR", "Catalogued", "Artifacts EN/FR", "Fields EN/FR (semantic; static)", "Bounding boxes EN/FR (static; XFA rendered)", "Read EN/FR", "Write EN/FR", "Written rules EN/FR", "OCR"]
    for group in GROUP_ORDER + sorted(counts.keys() - set(GROUP_ORDER)):
        group_rows = sorted((r for r in rows if r["target_objective"] == group), key=lambda r: r["form_id"].casefold())
        lines += [f"## {group} ({len(group_rows):,})", "", "| " + " | ".join(columns) + " |", "|" + "|".join(["---"] * len(columns)) + "|"]
        for r in group_rows:
            pages = f"[EN]({r['landing_url_en']}) / [FR]({r['landing_url_fr']})"
            artifacts = f"{r['artifact_count_en']}/{r['artifact_count_fr']}"
            fields = f"{r['semantic_fields_en']}/{r['semantic_fields_fr']}; {r['static_fields_en']}/{r['static_fields_fr']}"
            boxes = f"{r['bbox_fields_en']}/{r['bbox_fields_fr']}; {r['rendered_xfa_bbox_fields_en']}/{r['rendered_xfa_bbox_fields_fr']}"
            rules = f"{r['written_rules_en']}/{r['written_rules_fr']}"
            values = [r["form_id"], r["title_en"], r["title_fr"], pages,
                      f"{r['index_status_en']}/{r['index_status_fr']}", r["catalogued"], artifacts, fields, boxes,
                      f"{r['read_status_en']}/{r['read_status_fr']}", f"{r['write_status_en']}/{r['write_status_fr']}", rules,
                      r["ocr_status"]]
            lines.append("| " + " | ".join(esc(v) for v in values) + " |")
        lines.append("")
    lines += [
        "## How to read completeness",
        "",
        "- Static field and bounding-box counts are programmatically mapped semantic candidates with geometry; semantic totals can also include interactive XFA fields without static geometry.",
        "- `supported` applies only to the recorded artifact scope. `structure_only` means the artifact is catalogued but is not certified for whole-form reading/filling. The T2203 mapped static pages remain structure-only as a whole form.",
        "- Written rules are bilingual source instructions stored as evidence; they are not executable tax validation logic.",
        "- OCR is not needed for mapped digital fields. Raster OCR is not established generally; the T2203 row notes its selected-page experimental OCR scope.",
        "- The CSV beside this report is the machine-readable source and includes per-language detail and classification basis.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    rows = read_rows()
    assert len(rows) == len({row["form_id"] for row in rows}), "duplicate form IDs in inventory"
    OUTPUT.write_text(render(rows), encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}: {len(rows)} form rows")
