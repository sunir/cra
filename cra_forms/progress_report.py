"""Build an evidence-linked inventory of CRA forms and current pipeline coverage."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any


OBJECTIVES = (
    "T1", "T2", "NOAs and tax-account records", "RESP", "RRSP",
    "FHSA", "TFSA", "RRIF", "RDSP", "Other common financial planning",
    "Other CRA / objective unclassified",
)


def classify_objective(form_id: str, title_en: str, family: str | None = None) -> tuple[str, str]:
    """Classify only from catalog family or explicit ID/title evidence."""
    if family in {"T1", "T2"}:
        return family, "catalogued form family"
    text = f"{form_id} {title_en}".casefold()
    checks = (
        ("RDSP", r"\brdsp\b|registered disability savings"),
        ("RESP", r"\bresp\b|registered education savings"),
        ("FHSA", r"\bfhsa\b|first home savings"),
        ("TFSA", r"\btfsa\b|tax[- ]free savings"),
        ("RRIF", r"\brrif\b|registered retirement income fund"),
        ("RRSP", r"\brrsp\b|registered retirement savings|home buyers' plan|home buyers plan"),
        ("NOAs and tax-account records",
         r"notice of assessment|notice of reassessment|notice of determination|statement of account|proof of income|confirmation of income"),
        ("T2", r"\bt2(?:sch)?\b|corporation income tax return"),
        ("T1", r"\bt1\b|personal income tax and benefit return|income tax and benefit return"),
        ("Other common financial planning",
         r"registered pension|deferred profit sharing|annuity|pension plan|tax-free|savings|retirement|investment|capital gains|benefit|child benefit|disability|education|tuition|tax credit|estate|trust|income splitting|financial planning"),
    )
    for objective, pattern in checks:
        if re.search(pattern, text):
            return objective, "form identifier/title keyword; review suggested"
    return "Other CRA / objective unclassified", "no objective rule matched"


def _query_one(db: sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> int:
    return int(db.execute(sql, params).fetchone()[0])


def _form_metrics(
    db: sqlite3.Connection, form_id: str, catalog_form: dict[str, Any] | None,
) -> dict[str, Any]:
    editions = catalog_form["editions"] if catalog_form else []
    edition_ids = [e["edition_id"] for e in editions]
    qmarks = ",".join("?" for _ in edition_ids)
    if not edition_ids:
        return {
            "catalogued": "no", "family": "", "edition_count": 0,
            "artifact_count_en": 0, "artifact_count_fr": 0,
            "metadata_en": "no", "metadata_fr": "no",
            "semantic_fields_en": 0, "semantic_fields_fr": 0,
            "static_fields_en": 0, "static_fields_fr": 0,
            "bbox_fields_en": 0, "bbox_fields_fr": 0,
            "rendered_xfa_bbox_fields_en": 0, "rendered_xfa_bbox_fields_fr": 0,
            "static_pdf_read_en": "not catalogued", "static_pdf_read_fr": "not catalogued",
            "static_pdf_write_en": "not catalogued", "static_pdf_write_fr": "not catalogued",
            "read_status_en": "not catalogued", "read_status_fr": "not catalogued",
            "write_status_en": "not catalogued", "write_status_fr": "not catalogued",
            "ocr_status": "not assessed",
            "written_rules_en": 0, "written_rules_fr": 0,
        }

    artifacts = [a for e in editions for a in e["artifacts"]]
    languages = {lang: [a for a in artifacts if a["language"] == lang] for lang in ("en", "fr")}
    localizations = catalog_form.get("localizations", {})
    counts: dict[str, Any] = {
        "catalogued": "yes", "family": catalog_form.get("family", ""),
        "edition_count": len(editions),
        "artifact_count_en": len(languages["en"]), "artifact_count_fr": len(languages["fr"]),
        "metadata_en": "yes" if localizations.get("en", {}).get("title") else "no",
        "metadata_fr": "yes" if localizations.get("fr", {}).get("title") else "no",
    }
    for lang in ("en", "fr"):
        shas = [a["sha256"] for a in languages[lang]]
        shashmarks = ",".join("?" for _ in shas)
        if shas:
            counts[f"semantic_fields_{lang}"] = _query_one(
                db, f"SELECT count(DISTINCT sf.field_id) FROM semantic_fields sf "
                    f"JOIN editions e ON e.edition_id=sf.edition_id "
                    f"JOIN field_bindings b ON b.field_id=sf.field_id "
                    f"WHERE e.edition_id IN ({qmarks}) AND b.sha256 IN ({shashmarks})",
                (*edition_ids, *shas),
            )
            counts[f"static_fields_{lang}"] = _query_one(
                db, f"SELECT count(*) FROM static_field_candidates WHERE sha256 IN ({shashmarks})",
                tuple(shas),
            )
            bound = _query_one(
                db, f"SELECT count(DISTINCT fw.field_id) "
                    f"FROM field_binding_widgets fw WHERE fw.sha256 IN ({shashmarks})",
                tuple(shas),
            )
            counts[f"bbox_fields_{lang}"] = counts[f"static_fields_{lang}"] + bound
            counts[f"rendered_xfa_bbox_fields_{lang}"] = sum(
                a.get("coverage", {}).get("counts", {}).get("xfa_fields_with_rendered_geometry", 0)
                for a in languages[lang]
            )
        else:
            counts[f"semantic_fields_{lang}"] = counts[f"static_fields_{lang}"] = 0
            counts[f"bbox_fields_{lang}"] = 0
            counts[f"rendered_xfa_bbox_fields_{lang}"] = 0
        status_values = [a["capabilities"]["read"]["status"] for a in languages[lang]]
        fill_values = [a["capabilities"]["fill"]["status"] for a in languages[lang]]
        counts[f"read_status_{lang}"] = ",".join(sorted(set(status_values))) or "not catalogued"
        counts[f"write_status_{lang}"] = ",".join(sorted(set(fill_values))) or "not catalogued"
        static_count = counts[f"static_fields_{lang}"]
        static_scope = "partial: mapped static fields only" if static_count else "not established"
        counts[f"static_pdf_read_{lang}"] = static_scope
        counts[f"static_pdf_write_{lang}"] = static_scope
        counts[f"written_rules_{lang}"] = _query_one(
            db, "SELECT count(DISTINCT r.rule_id) FROM rules r "
                "JOIN rule_localizations rl ON rl.rule_id=r.rule_id "
                "JOIN editions e ON e.edition_id=r.edition_id "
                "WHERE e.form_id=? AND rl.language=? AND r.logic_status='written_only'",
            (form_id, lang),
        )
    if form_id == "T2203":
        counts["ocr_status"] = (
            "optional field-bounded OCR is implemented; tested coverage not established; "
            "no whole-form OCR"
        )
    elif any(a.get("has_xfa") for a in artifacts):
        counts["ocr_status"] = "not needed for mapped digital fields; raster OCR not established"
    elif any(a["page_count"] for a in artifacts):
        counts["ocr_status"] = "not implemented for unmapped raster/print pages"
    else:
        counts["ocr_status"] = "not assessed"
    return counts


def build_inventory(index_path: Path, report_path: Path, database_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    index = json.loads(index_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    forms = {form["form_id"]: form for form in report["forms"]}
    db = sqlite3.connect(database_path)
    rows: list[dict[str, Any]] = []
    for entry in index["entries"]:
        form_id = entry["form_id"]
        title_en = entry["languages"]["en"]["title"]
        cat = forms.get(form_id)
        objective, basis = classify_objective(form_id, title_en, cat.get("family") if cat else None)
        metrics = _form_metrics(db, form_id, cat)
        rows.append({
            "form_id": form_id, "target_objective": objective, "objective_basis": basis,
            "title_en": title_en, "title_fr": entry["languages"]["fr"]["title"],
            "index_status_en": entry["languages"]["en"]["listed_status"],
            "index_status_fr": entry["languages"]["fr"]["listed_status"],
            "landing_url_en": entry["languages"]["en"]["landing_url"],
            "landing_url_fr": entry["languages"]["fr"]["landing_url"],
            **metrics,
        })
    objective_order = {name: position for position, name in enumerate(OBJECTIVES)}
    rows.sort(key=lambda row: (objective_order[row["target_objective"]], row["form_id"].casefold()))
    summary = {
        "index_form_count": len(rows), "catalogued_form_count": len(forms),
        "bilingual_index_matches": index["summary"]["bilingual_identifier_matches"],
        "index_snapshot_date": max(source["acquired_at"] for source in index["sources"]),
        "executable_tax_rule_count": _query_one(
            db, "SELECT count(DISTINCT rule_id) FROM rules WHERE logic_status='executable'", (),
        ),
        "objectives": {},
    }
    for objective in OBJECTIVES:
        group = [r for r in rows if r["target_objective"] == objective]
        if not group:
            summary["objectives"][objective] = {"indexed": 0, "catalogued": 0}
            continue
        summary["objectives"][objective] = {
            "indexed": len(group), "catalogued": sum(r["catalogued"] == "yes" for r in group),
            "supported_read_both_languages": sum(
                "supported" in r["read_status_en"].split(",")
                and "supported" in r["read_status_fr"].split(",") for r in group
            ),
            "supported_write_both_languages": sum(
                "supported" in r["write_status_en"].split(",")
                and "supported" in r["write_status_fr"].split(",") for r in group
            ),
            "partial_static_both_languages": sum(
                int(r["static_fields_en"]) > 0 and int(r["static_fields_fr"]) > 0 for r in group
            ),
        }
    db.close()
    return rows, summary


def write_inventory(rows: list[dict[str, Any]], summary: dict[str, Any], csv_path: Path, markdown_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# CRA form inventory and pipeline completeness",
        "",
        f"The official [CRA forms listed by number index](https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html) "
        f"and [French index](https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires.html) "
        f"contain **{summary['index_form_count']:,} unique form IDs**, with "
        f"**{summary['bilingual_index_matches']:,} exact bilingual ID matches**, in the live snapshot acquired "
        f"{summary['index_snapshot_date']}. The detailed inventory includes every ID in those indexes, "
        f"including uncatalogued, archived, and cancelled entries; it does not enumerate every historical edition "
        f"or personalized CRA notice. "
        f"The current T1/T2 pipeline catalogues **{summary['catalogued_form_count']} IDs**. "
        "Objective grouping outside catalogued T1/T2 family labels is deterministic title/ID keyword matching "
        "and should be reviewed before using it as a filing dependency graph.",
        "",
        "| Target objective | CRA index IDs | Catalogued | Any edition read-supported EN/FR | Any edition write-supported EN/FR | Partial static mappings EN/FR |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for objective in OBJECTIVES:
        group = summary["objectives"][objective]
        lines.append(
            f"| {objective} | {group['indexed']} | {group['catalogued']} | "
            f"{group.get('supported_read_both_languages', 0)} | {group.get('supported_write_both_languages', 0)} | "
            f"{group.get('partial_static_both_languages', 0)} |"
        )
    detail_path = markdown_path.with_name("cra-form-completeness-forms.md")
    detail_link = detail_path.name
    lines.extend([
        "", "The full table includes every indexed ID, English/French names and landing pages, archive status, "
        "catalog/edition/artifact coverage, semantic and static field counts, value-region bounding boxes, "
        "scoped read/write capability, OCR status, and written-only rule counts:",
        "", f"[View the objective-grouped table for every indexed form]({detail_link})", "",
        "[Download the full bilingual form inventory CSV](evidence/cra-form-completeness.csv)", "",
        f"No tax calculation rules are executable in this catalog (executable rules: {summary['executable_tax_rule_count']}); "
        "the reported rule counts are sourced written-only instructions. `read_status`/`write_status = supported` "
        "means at least one edition artifact has a verified mapped data scope, not that every PDF control or "
        "tax rule is supported. `static_pdf_read/write` separately marks partial static-PDF overlay scopes. "
        "Static candidate bounding boxes are form-specific value rectangles; widget boxes come from native PDF "
        "widgets. OCR status describes tested OCR execution only. NOA is personalized CRA correspondence, not a "
        "blank form, so NOA-related forms are classified by explicit title/ID evidence and the count does not cover "
        "personalized assessment notices. Blank or "
        "not-catalogued entries mark work not yet evaluated.",
    ])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    detail = [
        "# CRA forms by target objective and pipeline completeness", "",
        f"This table has one row for every form number listed in the official English and French CRA forms-by-number "
        f"indexes in the snapshot acquired {summary['index_snapshot_date']}: **{summary['index_form_count']:,} "
        f"unique IDs, all matched across both languages**. It includes forms not yet ingested as well as archived "
        "and cancelled entries. Objective assignment for T1/T2 uses the catalog family; other objectives use form-ID "
        "and title evidence and may need review. NOAs are CRA-issued account records rather than blank forms, so "
        "the NOA objective is shown separately and has no standalone form IDs in this index.", "",
        "Field counts are per language and aggregate all indexed editions currently in the catalog. Semantic fields "
        "are normalized database fields; static fields are mapped fields for noninteractive PDF overlays; bbox "
        "counts include those static rectangles and native widget boxes. Read/fill support applies to at least one "
        "mapped scope in a cataloged edition, not the whole form. Rules are written-only unless a separate logic "
        "status says otherwise. OCR status reports only tested OCR coverage.", "",
        "[Summary and caveats](../cra-form-completeness.md) · "
        "[Detailed bilingual CSV](evidence/cra-form-completeness.csv)", "",
    ]
    for objective in OBJECTIVES:
        group = [row for row in rows if row["target_objective"] == objective]
        detail.extend([
            f"## {objective} ({len(group)} indexed IDs; {sum(r['catalogued'] == 'yes' for r in group)} catalogued)", "",
            "| Form ID | CRA name / stated purpose (EN) | CRA name / stated purpose (FR) | Index status | Catalogued | Semantic fields EN/FR | Static fields EN/FR | Bboxes EN/FR | Read EN/FR | Fill EN/FR | Written rules EN/FR | OCR |",
            "|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|",
        ])
        for row in group:
            name_en = row["title_en"].replace("|", "\\|").replace("\n", " ")
            name_fr = row["title_fr"].replace("|", "\\|").replace("\n", " ")
            form_link = row["form_id"]
            if row["landing_url_en"]:
                form_link = f"[{form_link} · EN]({row['landing_url_en']})"
            if row["landing_url_fr"]:
                form_link += f" / [FR]({row['landing_url_fr']})"
            semantic = f"{row['semantic_fields_en']}/{row['semantic_fields_fr']}"
            static = f"{row['static_fields_en']}/{row['static_fields_fr']}"
            bboxes = f"{row['bbox_fields_en']}/{row['bbox_fields_fr']}"
            read = f"{row['read_status_en']} / {row['read_status_fr']}"
            fill = f"{row['write_status_en']} / {row['write_status_fr']}"
            rules = f"{row['written_rules_en']}/{row['written_rules_fr']}"
            ocr = row["ocr_status"].replace("|", "\\|")
            detail.append(
                f"| {form_link} | {name_en} | {name_fr} | {row['index_status_en']} | {row['catalogued']} | {semantic} | {static} | "
                f"{bboxes} | {read} | {fill} | {rules} | {ocr} |"
            )
        detail.append("")
    detail_path.write_text("\n".join(detail), encoding="utf-8")

