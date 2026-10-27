"""Build an evidence-linked inventory of CRA forms and current pipeline coverage."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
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


def _empty_generic_intake_metrics() -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    for language in ("en", "fr"):
        metrics[f"raw_intake_status_{language}"] = "not_index_discovered"
        metrics[f"generic_intake_status_{language}"] = "not_intaken"
        metrics[f"raw_pdf_artifacts_{language}"] = 0
        metrics[f"raw_field_candidates_{language}"] = 0
        metrics[f"raw_fields_with_geometry_{language}"] = 0
        metrics[f"raw_static_geometry_candidates_{language}"] = 0
        metrics[f"raw_localized_descriptions_{language}"] = 0
        metrics[f"raw_pdf_rule_candidates_{language}"] = 0
        metrics[f"landing_rule_candidates_{language}"] = 0
        metrics[f"landing_purpose_candidate_{language}"] = ""
    return metrics


def _generic_intake_metrics_by_form(db: sqlite3.Connection) -> dict[tuple[str, str], dict[str, Any]]:
    """Aggregate the raw intake ledger in grouped scans for all indexed forms."""
    tables = {row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    metrics: dict[tuple[str, str], dict[str, Any]] = {}
    hashes_by_key: dict[tuple[str, str], set[str]] = defaultdict(set)

    def for_key(key: tuple[str, str]) -> dict[str, Any]:
        return metrics.setdefault(key, _empty_generic_intake_metrics())

    if "intake_discoveries" in tables:
        for form_id, language, status, digest, purpose in db.execute(
            "SELECT form_id,language,status,artifact_sha256,landing_page_purpose_candidate "
            "FROM intake_discoveries"
        ):
            row = for_key((form_id, language))
            if status:
                row[f"raw_intake_status_{language}"] = status
            if digest:
                hashes_by_key[(form_id, language)].add(digest)
            if purpose and not row[f"landing_purpose_candidate_{language}"]:
                row[f"landing_purpose_candidate_{language}"] = purpose
    if "intake_documents" in tables:
        for form_id, language, digest, status in db.execute(
            "SELECT source_form_id,source_language,sha256,intake_status FROM intake_documents "
            "WHERE source_form_id IS NOT NULL AND source_language IN ('en','fr')"
        ):
            key = (form_id, language)
            row = for_key(key)
            if digest:
                hashes_by_key[key].add(digest)
            if status and row[f"generic_intake_status_{language}"] == "not_intaken":
                row[f"generic_intake_status_{language}"] = status
            elif status and status not in row[f"generic_intake_status_{language}"].split(","):
                row[f"generic_intake_status_{language}"] += f",{status}"

    hash_owners: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for key, hashes in hashes_by_key.items():
        for digest in hashes:
            hash_owners[digest].append(key)
            for_key(key)[f"raw_pdf_artifacts_{key[1]}"] += 1

    all_hashes = sorted(hash_owners)

    def add_digest_count(query: str, target_field: str, extra_language: bool = False) -> None:
        # Restrict each aggregate to source hashes linked to the inventory.
        # Full GROUP BY scans over large historical intake tables are needlessly
        # expensive when the indexed hash is already the leading key.
        for start in range(0, len(all_hashes), 500):
            chunk = all_hashes[start:start + 500]
            marks = ",".join("?" for _ in chunk)
            for digest, *values in db.execute(query.format(marks=marks), chunk):
                for key in hash_owners.get(digest, ()):
                    if extra_language:
                        language, count = values
                        if language == key[1]:
                            for_key(key)[f"{target_field}_{key[1]}"] += count
                    else:
                        for_key(key)[f"{target_field}_{key[1]}"] += values[0]

    if "intake_field_candidates" in tables:
        add_digest_count(
            "SELECT sha256,count(*) FROM intake_field_candidates "
            "WHERE sha256 IN ({marks}) GROUP BY sha256",
            "raw_field_candidates",
        )
    if {"intake_field_widgets", "intake_controls"} <= tables:
        add_digest_count(
            "SELECT w.sha256,count(DISTINCT w.candidate_id) FROM intake_field_widgets w "
            "JOIN intake_controls c ON c.sha256=w.sha256 AND c.control_index=w.control_index "
            "WHERE w.sha256 IN ({marks}) AND c.x0 IS NOT NULL AND c.y0 IS NOT NULL "
            "AND c.x1 IS NOT NULL AND c.y1 IS NOT NULL GROUP BY w.sha256",
            "raw_fields_with_geometry",
        )
    if "static_layout_candidates" in tables:
        add_digest_count(
            "SELECT source_sha256,count(*) FROM static_layout_candidates "
            "WHERE source_sha256 IN ({marks}) GROUP BY source_sha256",
            "raw_static_geometry_candidates",
        )
    if "intake_field_localizations" in tables:
        add_digest_count(
            "SELECT sha256,language,count(*) FROM intake_field_localizations "
            "WHERE sha256 IN ({marks}) AND "
            "description_candidate IS NOT NULL AND trim(description_candidate)<>'' "
            "GROUP BY sha256,language", "raw_localized_descriptions", extra_language=True,
        )
    if "intake_pdf_rule_candidates" in tables:
        add_digest_count(
            "SELECT sha256,language,count(*) FROM intake_pdf_rule_candidates "
            "WHERE sha256 IN ({marks}) GROUP BY sha256,language",
            "raw_pdf_rule_candidates", extra_language=True,
        )
    if "intake_landing_rule_candidates" in tables:
        for form_id, language, count in db.execute(
            "SELECT form_id,language,count(*) FROM intake_landing_rule_candidates GROUP BY form_id,language"
        ):
            for_key((form_id, language))[f"landing_rule_candidates_{language}"] = count
    return metrics


def _generic_intake_metrics(db: sqlite3.Connection, form_id: str) -> dict[str, Any]:
    """Report raw generic-intake evidence separately from reviewed catalog fields."""
    all_metrics = _generic_intake_metrics_by_form(db)
    return _combined_generic_intake_metrics(form_id, all_metrics)


def _generic_intake_metrics_from_report(
    db: sqlite3.Connection, intake_report: dict[str, Any],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Use the generated per-document coverage report for large raw corpora."""
    metrics: dict[tuple[str, str], dict[str, Any]] = {}
    hashes_by_key: dict[tuple[str, str], set[str]] = defaultdict(set)

    def for_key(key: tuple[str, str]) -> dict[str, Any]:
        return metrics.setdefault(key, _empty_generic_intake_metrics())

    for document in intake_report.get("document_coverage", []):
        form_id = document.get("source_form_id")
        language = document.get("source_language")
        digest = document.get("sha256")
        if not form_id or language not in {"en", "fr"}:
            continue
        key = (form_id, language)
        row = for_key(key)
        if digest:
            hashes_by_key[key].add(digest)
        row[f"generic_intake_status_{language}"] = document.get(
            "latest_stage_status", "review_required",
        )
        row[f"raw_field_candidates_{language}"] += int(document.get("field_candidate_count", 0))
        row[f"raw_fields_with_geometry_{language}"] += max(
            0, int(document.get("field_candidate_count", 0))
            - int(document.get("missing_widget_geometry_count", 0)),
        )
        row[f"raw_static_geometry_candidates_{language}"] += int(
            document.get("static_layout_candidate_count", 0)
        )
        row[f"raw_localized_descriptions_{language}"] += int(
            document.get(f"localized_description_{language}_count", 0)
        )
        row[f"raw_pdf_rule_candidates_{language}"] += int(
            document.get("pdf_rule_candidate_count", 0)
        )
    for key, hashes in hashes_by_key.items():
        for_key(key)[f"raw_pdf_artifacts_{key[1]}"] = len(hashes)

    tables = {row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    if "intake_discoveries" in tables:
        for form_id, language, status, purpose in db.execute(
            "SELECT form_id,language,status,landing_page_purpose_candidate "
            "FROM intake_discoveries"
        ):
            row = for_key((form_id, language))
            row[f"raw_intake_status_{language}"] = status or "not_index_discovered"
            if purpose:
                row[f"landing_purpose_candidate_{language}"] = purpose
    if "intake_landing_rule_candidates" in tables:
        for form_id, language, count in db.execute(
            "SELECT form_id,language,count(*) FROM intake_landing_rule_candidates GROUP BY form_id,language"
        ):
            for_key((form_id, language))[f"landing_rule_candidates_{language}"] = count
    return metrics


def _combined_generic_intake_metrics(
    form_id: str, generic_metrics: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, Any]:
    result = _empty_generic_intake_metrics()
    for language in ("en", "fr"):
        values = generic_metrics.get((form_id, language), {})
        result.update({key: value for key, value in values.items() if key.endswith(f"_{language}")})
    return result


def _form_metrics(
    db: sqlite3.Connection, form_id: str, catalog_form: dict[str, Any] | None,
    intake_db: sqlite3.Connection | None = None,
    generic_metrics: dict[tuple[str, str], dict[str, Any]] | None = None,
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
            **_metrics_for_form(intake_db or db, form_id, generic_metrics),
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
    return {**counts, **_metrics_for_form(intake_db or db, form_id, generic_metrics)}


def _metrics_for_form(
    db: sqlite3.Connection, form_id: str,
    generic_metrics: dict[tuple[str, str], dict[str, Any]] | None,
) -> dict[str, Any]:
    if generic_metrics is None:
        return _generic_intake_metrics(db, form_id)
    return _combined_generic_intake_metrics(form_id, generic_metrics)


def build_inventory(
    index_path: Path, report_path: Path, database_path: Path,
    intake_database_path: Path | None = None,
    intake_report_path: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    index = json.loads(index_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    forms = {form["form_id"]: form for form in report["forms"]}
    db = sqlite3.connect(database_path)
    intake_db = db
    close_intake_db = False
    if intake_database_path and intake_database_path.resolve() != database_path.resolve():
        intake_db = sqlite3.connect(intake_database_path)
        close_intake_db = True
    if intake_report_path and intake_report_path.exists():
        generic_metrics = _generic_intake_metrics_from_report(
            intake_db, json.loads(intake_report_path.read_text(encoding="utf-8")),
        )
    else:
        generic_metrics = _generic_intake_metrics_by_form(intake_db)
    rows: list[dict[str, Any]] = []
    for entry in index["entries"]:
        form_id = entry["form_id"]
        title_en = entry["languages"]["en"]["title"]
        cat = forms.get(form_id)
        objective, basis = classify_objective(form_id, title_en, cat.get("family") if cat else None)
        metrics = _form_metrics(db, form_id, cat, intake_db, generic_metrics)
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
            "raw_intake_both_languages": sum(
                int(r["raw_pdf_artifacts_en"]) > 0 and int(r["raw_pdf_artifacts_fr"]) > 0
                for r in group
            ),
        }
    db.close()
    if close_intake_db:
        intake_db.close()
    return rows, summary


def write_inventory(rows: list[dict[str, Any]], summary: dict[str, Any], csv_path: Path, markdown_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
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
        "| Target objective | CRA index IDs | Catalogued | Raw PDF intake EN/FR | Any edition read-supported EN/FR | Any edition write-supported EN/FR | Partial static mappings EN/FR |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for objective in OBJECTIVES:
        group = summary["objectives"][objective]
        lines.append(
            f"| {objective} | {group['indexed']} | {group['catalogued']} | {group.get('raw_intake_both_languages', 0)} | "
            f"{group.get('supported_read_both_languages', 0)} | {group.get('supported_write_both_languages', 0)} | "
            f"{group.get('partial_static_both_languages', 0)} |"
        )
    lines.extend([
        "",
        "‘Raw PDF intake EN/FR’ counts unique form IDs with at least one generic PDF intake in both languages. "
        "The detailed table separates index discovery status, generic extraction status, heuristic field candidates, "
        "geometry, localized candidate descriptions, and written rule candidates from normalized semantic fields "
        "and verified read/fill capability. Generic candidates remain review-required and do not count as approved "
        "form mappings.",
    ])
    detail_path = markdown_path.with_name("cra-form-completeness-forms.md")
    detail_link = detail_path.name
    lines.extend([
        "", "The full table includes every indexed ID, English/French names and landing pages, archive status, "
        "catalog/edition/artifact coverage, raw generic-intake candidates and rules, semantic and static field counts, value-region bounding boxes, "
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
        "Raw intake fields are heuristic candidates and do not imply approved mappings; their counts come from the "
        "generic intake ledger. Field counts are per language and aggregate all indexed editions currently in the catalog. Semantic fields "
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
            "| Form ID | CRA title (EN) | CRA title (FR) | Purpose candidate EN/FR | Index status | Catalogued | Discovery status EN/FR | Generic status EN/FR | Raw PDFs EN/FR | Raw fields EN/FR | Raw fields with geometry EN/FR | Static geometry candidates EN/FR | Semantic fields EN/FR | Static fields EN/FR | Bboxes EN/FR | Read EN/FR | Fill EN/FR | PDF rules EN/FR | Landing rules EN/FR | Written rules EN/FR | OCR |",
            "|---|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|",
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
            raw_status = f"{row['raw_intake_status_en']} / {row['raw_intake_status_fr']}"
            generic_status = f"{row['generic_intake_status_en']} / {row['generic_intake_status_fr']}"
            purposes = " / ".join(
                value.replace("|", "\\|").replace("\n", " ")
                for value in (row["landing_purpose_candidate_en"], row["landing_purpose_candidate_fr"])
            )
            raw_pdfs = f"{row['raw_pdf_artifacts_en']}/{row['raw_pdf_artifacts_fr']}"
            raw_fields = f"{row['raw_field_candidates_en']}/{row['raw_field_candidates_fr']}"
            raw_bbox = f"{row['raw_fields_with_geometry_en']}/{row['raw_fields_with_geometry_fr']}"
            raw_static = f"{row['raw_static_geometry_candidates_en']}/{row['raw_static_geometry_candidates_fr']}"
            pdf_rules = f"{row['raw_pdf_rule_candidates_en']}/{row['raw_pdf_rule_candidates_fr']}"
            landing_rules = f"{row['landing_rule_candidates_en']}/{row['landing_rule_candidates_fr']}"
            ocr = row["ocr_status"].replace("|", "\\|")
            detail.append(
                f"| {form_link} | {name_en} | {name_fr} | {purposes} | {row['index_status_en']} | {row['catalogued']} | {raw_status} | {generic_status} | {raw_pdfs} | {raw_fields} | {raw_bbox} | {raw_static} | {semantic} | {static} | "
                f"{bboxes} | {read} | {fill} | {pdf_rules} | {landing_rules} | {rules} | {ocr} |"
            )
        detail.append("")
    detail_path.write_text("\n".join(detail), encoding="utf-8")

