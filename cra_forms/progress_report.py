"""Build an evidence-linked inventory of CRA forms and current pipeline coverage."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .report import catalog_report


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
        ("T2", r"\bt2(?:sch\d+|short)?\b|corporation income tax (?:return|schedule)"),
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


def _semantic_fields_with_bbox(
    db: sqlite3.Connection, edition_ids: list[str], artifact_hashes: list[str]
) -> int:
    """Count normalized fields linked to widget, rendered-XFA, or static geometry."""
    if not edition_ids or not artifact_hashes:
        return 0
    edition_marks = ",".join("?" for _ in edition_ids)
    artifact_marks = ",".join("?" for _ in artifact_hashes)
    return _query_one(
        db,
        "SELECT count(DISTINCT sf.field_id) FROM semantic_fields sf "
        "JOIN field_bindings b ON b.field_id=sf.field_id "
        "JOIN editions e ON e.edition_id=sf.edition_id "
        f"WHERE e.edition_id IN ({edition_marks}) AND b.sha256 IN ({artifact_marks}) "
        "AND (EXISTS (SELECT 1 FROM field_binding_widgets fw "
        "JOIN widgets w ON w.sha256=fw.sha256 AND w.widget_index=fw.widget_index "
        "WHERE fw.field_id=sf.field_id AND fw.sha256=b.sha256) "
        "OR EXISTS (SELECT 1 FROM xfa_rendered_geometry xg "
        "WHERE xg.sha256=b.sha256 AND xg.template_path=b.template_path) "
        "OR EXISTS (SELECT 1 FROM static_field_candidates sc "
        "WHERE sc.field_id=sf.field_id AND sc.sha256=b.sha256))",
        (*edition_ids, *artifact_hashes),
    )


def _gifi_metrics(db: sqlite3.Connection, edition_ids: list[str]) -> dict[str, Any]:
    """Count GIFI schedules and localized guide text without conflating them with form fields."""
    tables = {row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    counts: dict[str, Any] = {
        "gifi_code_count": 0,
        "gifi_schedule_labels_en": 0, "gifi_schedule_labels_fr": 0,
        "gifi_guide_descriptions_en": 0, "gifi_guide_descriptions_fr": 0,
    }
    if not edition_ids:
        return counts
    marks = ",".join("?" for _ in edition_ids)
    if "gifi_code_definitions" in tables:
        counts["gifi_code_count"] = _query_one(
            db, f"SELECT count(DISTINCT gifi_code) FROM gifi_code_definitions "
                f"WHERE edition_id IN ({marks})", tuple(edition_ids),
        )
    if "gifi_code_localizations" in tables:
        for language in ("en", "fr"):
            counts[f"gifi_schedule_labels_{language}"] = _query_one(
                db, f"SELECT count(DISTINCT gifi_code) FROM gifi_code_localizations "
                    f"WHERE edition_id IN ({marks}) AND language=? AND trim(description)<>''",
                (*edition_ids, language),
            )
    if "gifi_code_guide_localizations" in tables:
        for language in ("en", "fr"):
            counts[f"gifi_guide_descriptions_{language}"] = _query_one(
                db, f"SELECT count(DISTINCT gifi_code) FROM gifi_code_guide_localizations "
                    f"WHERE edition_id IN ({marks}) AND language=? AND trim(description)<>''",
                (*edition_ids, language),
            )
    return counts


def _empty_generic_intake_metrics() -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    for language in ("en", "fr"):
        metrics[f"raw_intake_status_{language}"] = "not_index_discovered"
        metrics[f"generic_intake_status_{language}"] = "not_intaken"
        metrics[f"raw_pdf_artifacts_{language}"] = 0
        metrics[f"pdf_source_urls_{language}"] = []
        metrics[f"raw_field_candidates_{language}"] = 0
        metrics[f"raw_fields_with_geometry_{language}"] = 0
        metrics[f"raw_static_geometry_candidates_{language}"] = 0
        metrics[f"bbox_layout_candidates_{language}"] = 0
        metrics[f"bbox_page_trees_{language}"] = 0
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
        for form_id, language, digest, status, source_url in db.execute(
            "SELECT source_form_id,source_language,sha256,intake_status,source_url FROM intake_documents "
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
            if source_url and source_url not in row[f"pdf_source_urls_{language}"]:
                row[f"pdf_source_urls_{language}"].append(source_url)

    if "intake_document_sources" in tables:
        for form_id, language, source_url in db.execute(
            "SELECT source_form_id,language,source_url FROM intake_document_sources "
            "WHERE source_form_id<>'' AND language IN ('en','fr')"
        ):
            row = for_key((form_id, language))
            if source_url and source_url not in row[f"pdf_source_urls_{language}"]:
                row[f"pdf_source_urls_{language}"].append(source_url)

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
        if document.get("source_url"):
            if document["source_url"] not in row[f"pdf_source_urls_{language}"]:
                row[f"pdf_source_urls_{language}"].append(document["source_url"])
        for reference in document.get("source_references", []):
            source_url = reference.get("source_url")
            reference_language = reference.get("language", language)
            if not source_url or reference_language not in {"en", "fr"}:
                continue
            reference_row = for_key((form_id, reference_language))
            if source_url not in reference_row[f"pdf_source_urls_{reference_language}"]:
                reference_row[f"pdf_source_urls_{reference_language}"].append(source_url)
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
        result[f"pdf_source_urls_{language}"] = sorted(set(result[f"pdf_source_urls_{language}"]))
    return result


def _bbox_layout_metrics_by_form(
    databases: tuple[sqlite3.Connection, ...],
    manifest_path: Path | None = None,
) -> dict[tuple[str, str], dict[str, int]]:
    """Aggregate bbox imports, including exact-PDF records without catalog rows."""
    seen: dict[tuple[str, str], set[str]] = defaultdict(set)
    metrics: dict[tuple[str, str], dict[str, int]] = {}
    for db in databases:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        if not {"static_layout_runs", "artifacts", "editions"} <= tables:
            continue
        has_trees = "bbox_page_layouts" in tables
        query = (
            "SELECT e.form_id,a.language,a.sha256,r.candidate_count "
            "FROM static_layout_runs r JOIN artifacts a ON a.sha256=r.source_sha256 "
            "JOIN editions e ON e.edition_id=a.edition_id "
            "WHERE r.extractor_version='bbox-render-fields-v1'"
        )
        for form_id, language, sha256, candidate_count in db.execute(query):
            key = (form_id, language)
            if sha256 in seen[key]:
                continue
            seen[key].add(sha256)
            item = metrics.setdefault(key, {"candidates": 0, "page_trees": 0})
            item["candidates"] += int(candidate_count)
            if has_trees:
                item["page_trees"] += int(db.execute(
                    "SELECT count(*) FROM bbox_page_layouts WHERE source_sha256=? "
                    "AND extractor_version='bbox-render-fields-v1'", (sha256,),
                ).fetchone()[0])
    if manifest_path is not None and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for form in manifest.get("forms", []):
            form_id, language, sha256 = form.get("form_id"), form.get("language"), form.get("source_sha256")
            if not form_id or language not in {"en", "fr"} or not sha256:
                continue
            key = (form_id, language)
            if sha256 in seen[key]:
                continue
            seen[key].add(sha256)
            item = metrics.setdefault(key, {"candidates": 0, "page_trees": 0})
            item["candidates"] += int(form.get("imported_candidate_count", form.get("field_count", 0)))
            item["page_trees"] += sum(
                name.endswith(".tree.json") for name in form.get("record_files", [])
            )
    return metrics


def _stage_coverage(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Count indexed form IDs present at each pipeline stage, by language."""
    stages: list[tuple[str, Any]] = [
        ("CRA index entry", lambda row, lang: bool(row[f"index_status_{lang}"])),
        ("Catalogued in SQLite", lambda row, lang: row["catalogued"] == "yes"),
        ("Official landing-page URL", lambda row, lang: bool(row[f"landing_url_{lang}"])),
        ("Landing-page purpose candidate", lambda row, lang: bool(row[f"landing_purpose_candidate_{lang}"])),
        ("Direct PDF source URL", lambda row, lang: bool(row[f"pdf_source_urls_{lang}"])),
        ("PDF artifact fingerprint in generic intake", lambda row, lang: int(row[f"raw_pdf_artifacts_{lang}"]) > 0),
        ("Raw PDF field candidates extracted", lambda row, lang: int(row[f"raw_field_candidates_{lang}"]) > 0),
        ("Raw field candidates with bbox", lambda row, lang: int(row[f"raw_fields_with_geometry_{lang}"]) > 0),
        ("bbox field regions imported", lambda row, lang: int(row[f"bbox_layout_candidates_{lang}"]) > 0),
        ("bbox page trees persisted", lambda row, lang: int(row[f"bbox_page_trees_{lang}"]) > 0),
        ("Localized description candidates", lambda row, lang: int(row[f"raw_localized_descriptions_{lang}"]) > 0),
        ("Written-rule text candidates", lambda row, lang: (
            int(row[f"raw_pdf_rule_candidates_{lang}"]) > 0
            or int(row[f"landing_rule_candidates_{lang}"]) > 0
        )),
        ("Normalized semantic fields persisted", lambda row, lang: int(row[f"semantic_fields_{lang}"]) > 0),
        ("Normalized fields with bbox", lambda row, lang: int(row[f"bbox_fields_{lang}"]) > 0),
        ("Read-supported mapped scope", lambda row, lang: "supported" in row[f"read_status_{lang}"].split(",")),
        ("Fill-supported mapped scope", lambda row, lang: "supported" in row[f"write_status_{lang}"].split(",")),
        ("Generic candidate-roundtrip E2E defined", lambda row, lang: row[f"generic_roundtrip_status_{lang}"] == "test_defined"),
        ("Independent PDF.js appearance gate defined", lambda row, lang: row[f"generic_appearance_status_{lang}"] == "test_defined"),
        ("Static-PDF overlay fields mapped", lambda row, lang: int(row[f"static_fields_{lang}"]) > 0),
        ("Form-specific OCR adapter status recorded", lambda row, lang: row[f"ocr_status_{lang}"].startswith(
            "optional field-bounded OCR is implemented"
        )),
        ("GIFI code set present", lambda row, lang: int(row["gifi_code_count"]) > 0),
        ("Localized GIFI descriptions present", lambda row, lang: (
            int(row[f"gifi_schedule_labels_{lang}"]) > 0
            or int(row[f"gifi_guide_descriptions_{lang}"]) > 0
        )),
        ("Executable tax logic present", lambda row, lang: int(row["executable_rules"]) > 0),
        ("Localized written-only rules persisted", lambda row, lang: int(row[f"written_rules_{lang}"]) > 0),
    ]
    result = []
    for name, predicate in stages:
        en = sum(predicate(row, "en") for row in rows)
        fr = sum(predicate(row, "fr") for row in rows)
        both = sum(predicate(row, "en") and predicate(row, "fr") for row in rows)
        result.append({"stage": name, "en": en, "fr": fr, "both_languages": both})
    return result


def _apply_generic_e2e_coverage(
    rows: list[dict[str, Any]], coverage_path: Path | None,
) -> None:
    """Attach explicit, source-controlled generic E2E test declarations to index rows."""
    by_form = {row["form_id"]: row for row in rows}
    for row in rows:
        row["generic_e2e_test_file"] = ""
        row["generic_e2e_test_name"] = ""
        for language in ("en", "fr"):
            row[f"generic_roundtrip_status_{language}"] = "not_tested"
            row[f"generic_roundtrip_candidate_count_{language}"] = 0
            row[f"generic_appearance_status_{language}"] = "not_tested"
            row[f"generic_appearance_candidate_count_{language}"] = 0
    if coverage_path is None:
        return

    coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
    if coverage.get("schema_version") != "1" or not isinstance(coverage.get("entries"), list):
        raise ValueError("generic E2E coverage must use schema_version 1 and include entries")
    repository_root = Path(__file__).resolve().parents[1]
    seen: set[str] = set()
    for entry in coverage["entries"]:
        form_id = entry.get("form_id")
        test_file = entry.get("test_file")
        test_name = entry.get("test_name")
        if not form_id or form_id in seen:
            raise ValueError(f"generic E2E coverage has a missing or duplicate form_id: {form_id!r}")
        seen.add(form_id)
        if form_id not in by_form:
            raise ValueError(f"generic E2E coverage form {form_id!r} is not in the supplied CRA index")
        source_path = repository_root / test_file
        if not source_path.is_file() or not test_name or test_name not in source_path.read_text(encoding="utf-8"):
            raise ValueError(f"generic E2E coverage references a missing test: {test_file}:{test_name}")
        row = by_form[form_id]
        row["generic_e2e_test_file"] = test_file
        row["generic_e2e_test_name"] = test_name
        languages = entry.get("languages", {})
        if set(languages) != {"en", "fr"}:
            raise ValueError(f"generic E2E coverage for {form_id} must declare en and fr")
        for language in ("en", "fr"):
            language_entry = languages[language]
            candidate_ids = language_entry.get("candidate_ids", [])
            appearance_ids = language_entry.get("appearance_candidate_ids", [])
            if not candidate_ids or len(candidate_ids) != len(set(candidate_ids)):
                raise ValueError(f"generic E2E coverage for {form_id}/{language} needs unique candidate IDs")
            if not set(appearance_ids) <= set(candidate_ids):
                raise ValueError(f"generic appearance candidates must be in roundtrip scope for {form_id}/{language}")
            row[f"generic_roundtrip_status_{language}"] = "test_defined"
            row[f"generic_roundtrip_candidate_count_{language}"] = len(candidate_ids)
            if appearance_ids:
                row[f"generic_appearance_status_{language}"] = "test_defined"
                row[f"generic_appearance_candidate_count_{language}"] = len(appearance_ids)


def _form_metrics(
    db: sqlite3.Connection, form_id: str, catalog_form: dict[str, Any] | None,
    intake_db: sqlite3.Connection | None = None,
    generic_metrics: dict[tuple[str, str], dict[str, Any]] | None = None,
    catalog_db: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    # A form can be present in a focused, freshly rebuilt catalog even when
    # the broad corpus catalog predates it. Keep all queries for that form on
    # the database that supplied its catalog report.
    db = catalog_db or db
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
            "gifi_code_count": 0,
            "gifi_schedule_labels_en": 0, "gifi_schedule_labels_fr": 0,
            "gifi_guide_descriptions_en": 0, "gifi_guide_descriptions_fr": 0,
            "executable_rules": 0,
            "static_pdf_read_en": "not catalogued", "static_pdf_read_fr": "not catalogued",
            "static_pdf_write_en": "not catalogued", "static_pdf_write_fr": "not catalogued",
            "read_status_en": "not catalogued", "read_status_fr": "not catalogued",
            "write_status_en": "not catalogued", "write_status_fr": "not catalogued",
            "ocr_status": "not assessed", "ocr_status_en": "not assessed", "ocr_status_fr": "not assessed",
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
        "pdf_source_urls_en": sorted({
            a["source_url"] for a in languages["en"] if a.get("source_url")
        }),
        "pdf_source_urls_fr": sorted({
            a["source_url"] for a in languages["fr"] if a.get("source_url")
        }),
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
            counts[f"bbox_fields_{lang}"] = _semantic_fields_with_bbox(db, edition_ids, shas)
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
    counts.update(_gifi_metrics(db, edition_ids))
    counts["executable_rules"] = _query_one(
        db, "SELECT count(DISTINCT r.rule_id) FROM rules r "
            "JOIN editions e ON e.edition_id=r.edition_id "
            "WHERE e.form_id=? AND r.logic_status='executable'", (form_id,),
    )
    for lang in ("en", "fr"):
        if form_id == "T2203":
            counts[f"ocr_status_{lang}"] = (
            "optional field-bounded OCR is implemented; tested coverage not established; "
            "no whole-form OCR"
            )
        elif any(a.get("has_xfa") for a in languages[lang]):
            counts[f"ocr_status_{lang}"] = "not needed for mapped digital fields; raster OCR not established"
        elif any(a["page_count"] for a in languages[lang]):
            counts[f"ocr_status_{lang}"] = "not implemented for unmapped raster/print pages"
        else:
            counts[f"ocr_status_{lang}"] = "not assessed"
    counts["ocr_status"] = " / ".join(
        counts[f"ocr_status_{lang}"] for lang in ("en", "fr")
    )
    intake_metrics = _metrics_for_form(intake_db or db, form_id, generic_metrics)
    for lang in ("en", "fr"):
        counts[f"pdf_source_urls_{lang}"] = sorted({
            *counts[f"pdf_source_urls_{lang}"],
            *intake_metrics.get(f"pdf_source_urls_{lang}", []),
        })
    result = {**counts, **intake_metrics}
    for lang in ("en", "fr"):
        result[f"pdf_source_urls_{lang}"] = counts[f"pdf_source_urls_{lang}"]
    return result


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
    supplemental_database_paths: tuple[Path, ...] = (),
    generic_e2e_coverage_path: Path | None = None,
    bbox_manifest_path: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    index = json.loads(index_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    forms = {form["form_id"]: form for form in report["forms"]}
    db = sqlite3.connect(database_path)
    catalog_dbs: dict[str, sqlite3.Connection] = {form_id: db for form_id in forms}
    supplemental_dbs: list[sqlite3.Connection] = []
    for path in supplemental_database_paths:
        supplement_db = sqlite3.connect(path)
        supplemental_dbs.append(supplement_db)
        for form in catalog_report(path)["forms"]:
            forms[form["form_id"]] = form
            catalog_dbs[form["form_id"]] = supplement_db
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
    bbox_metrics = _bbox_layout_metrics_by_form((db, *supplemental_dbs), bbox_manifest_path)
    for entry in index["entries"]:
        form_id = entry["form_id"]
        title_en = entry["languages"]["en"]["title"]
        cat = forms.get(form_id)
        objective, basis = classify_objective(form_id, title_en, cat.get("family") if cat else None)
        metrics = _form_metrics(
            db, form_id, cat, intake_db, generic_metrics,
            catalog_dbs.get(form_id),
        )
        for language in ("en", "fr"):
            imported = bbox_metrics.get((form_id, language), {})
            candidate_count = imported.get("candidates", 0)
            metrics[f"bbox_layout_candidates_{language}"] = candidate_count
            metrics[f"bbox_page_trees_{language}"] = imported.get("page_trees", 0)
            metrics[f"raw_static_geometry_candidates_{language}"] += candidate_count
        rows.append({
            "form_id": form_id, "target_objective": objective, "objective_basis": basis,
            "title_en": title_en, "title_fr": entry["languages"]["fr"]["title"],
            "index_status_en": entry["languages"]["en"]["listed_status"],
            "index_status_fr": entry["languages"]["fr"]["listed_status"],
            "landing_url_en": entry["languages"]["en"]["landing_url"],
            "landing_url_fr": entry["languages"]["fr"]["landing_url"],
            **metrics,
        })
    _apply_generic_e2e_coverage(rows, generic_e2e_coverage_path)
    objective_order = {name: position for position, name in enumerate(OBJECTIVES)}
    rows.sort(key=lambda row: (objective_order[row["target_objective"]], row["form_id"].casefold()))
    indexed_form_ids = {row["form_id"] for row in rows}
    summary = {
        "index_form_count": len(rows),
        "catalogued_form_count": sum(row["catalogued"] == "yes" for row in rows),
        "bilingual_index_matches": index["summary"]["bilingual_identifier_matches"],
        "index_snapshot_date": max(source["acquired_at"] for source in index["sources"]),
        "catalog_sources": [str(database_path), *(str(path) for path in supplemental_database_paths)],
        "executable_tax_rule_count": sum(
            _query_one(
                source_db,
                "SELECT count(DISTINCT r.rule_id) FROM rules r "
                "JOIN editions e ON e.edition_id=r.edition_id "
                "WHERE e.form_id=? AND r.logic_status='executable'", (form_id,),
            )
            for form_id, source_db in catalog_dbs.items() if form_id in indexed_form_ids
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
    summary["supported_write_both_languages"] = sum(
        group.get("supported_write_both_languages", 0) for group in summary["objectives"].values()
    )
    summary["partial_static_both_languages"] = sum(
        group.get("partial_static_both_languages", 0) for group in summary["objectives"].values()
    )
    summary["stage_coverage"] = _stage_coverage(rows)
    db.close()
    for supplement_db in supplemental_dbs:
        supplement_db.close()
    if close_intake_db:
        intake_db.close()
    return rows, summary


def write_inventory(rows: list[dict[str, Any]], summary: dict[str, Any], csv_path: Path, markdown_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        csv_rows = []
        for row in rows:
            csv_row = dict(row)
            for language in ("en", "fr"):
                key = f"pdf_source_urls_{language}"
                csv_row[key] = json.dumps(row[key], ensure_ascii=False, separators=(",", ":"))
            csv_rows.append(csv_row)
        writer.writerows(csv_rows)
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
        f"Catalog sources: {', '.join(summary.get('catalog_sources', []))}. "
        "Objective grouping outside catalogued T1/T2 family labels is deterministic title/ID keyword matching "
        "and should be reviewed before using it as a filing dependency graph.",
        "",
        "| Target objective | CRA index IDs | Catalogued | Raw PDF intake EN/FR | Read-supported in both languages | Fill-supported in both languages | Partial static mappings in both languages |",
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
        "", "## Forms reaching each pipeline stage", "",
        "Each count is a unique CRA index form ID with evidence for that stage in the indicated language. "
        "‘Both’ is the intersection of the English and French form IDs. Raw candidates are unreviewed; "
        "read/fill counts mean a verified mapped scope exists for at least one edition, not whole-form support.",
        "", "| Pipeline stage | English | French | Both languages |", "|---|---:|---:|---:|",
    ])
    for stage in summary["stage_coverage"]:
        lines.append(
            f"| {stage['stage']} | {stage['en']} | {stage['fr']} | {stage['both_languages']} |"
        )
    lines.extend([
        "",
        f"This snapshot has **{summary['supported_write_both_languages']} form IDs** with verified read/fill "
        f"scopes in both languages and **{summary['partial_static_both_languages']} additional form "
        f"ID{'s' if summary['partial_static_both_languages'] != 1 else ''}** with "
        "partial static-PDF mappings in both languages. These are field-scope counts, not whole-form coverage; "
        "the T2203 static mapping is one of those partial scopes.",
        "",
        "‘Raw PDF intake EN/FR’ counts unique form IDs with at least one generic PDF intake in both languages. "
        "The detailed table separates index discovery status, generic extraction status, heuristic field candidates, "
        "geometry, localized candidate descriptions, written rule candidates, and selected-candidate generic E2E "
        "test declarations from normalized semantic fields and verified read/fill capability. Generic candidates "
        "remain review-required and do not count as approved form mappings; test declarations do not certify the "
        "latest test run passed.",
    ])
    detail_path = markdown_path.with_name(f"{markdown_path.stem}-forms.md")
    detail_link = detail_path.name
    lines.extend([
        "", "The full table includes every indexed ID, English/French names and landing pages, direct PDF download URLs by language, archive status, "
        "catalog/edition/artifact coverage, raw generic-intake candidates and rules, semantic and static field counts, value-region bounding boxes, "
        "read/fill status by language, OCR status by language, GIFI code and localized-description coverage, executable logic, and written-only rules:",
        "", f"[View the objective-grouped table for every indexed form]({detail_link})", "",
        "[Download the full bilingual form inventory CSV](evidence/cra-form-completeness.csv) · "
        "[Generic E2E test coverage evidence](evidence/generic-intake-e2e-coverage.json)", "",
        f"No tax calculation rules are executable in this catalog (executable rules: {summary['executable_tax_rule_count']}); "
        "the reported rule counts are sourced written-only instructions. `read_status`/`write_status = supported` "
        "means at least one edition artifact has a verified mapped data scope, not that every PDF control or "
        "tax rule is supported. `static_pdf_read/write` separately marks partial static-PDF overlay scopes. "
        "Static candidate bounding boxes are form-specific value rectangles; widget boxes come from native PDF "
        "widgets. The OCR stage count reports a form-specific adapter status, not the number of OCR runs or "
        "whole-form OCR coverage. NOA is personalized CRA correspondence, not a "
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
        "mapped scope in a cataloged edition, not the whole form. Generic E2E counts refer to test-defined selected "
        "candidate slices; they do not certify the latest run passed or promote semantic or whole-form capability. "
        "Rules are written-only unless a separate logic "
        "status says otherwise. OCR status reports the recorded adapter state, not completed OCR runs.", "",
        "[Summary and caveats](../cra-form-completeness.md) · "
        "[Detailed bilingual CSV](evidence/cra-form-completeness.csv) · "
        "[Generic E2E test declarations](evidence/generic-intake-e2e-coverage.json)", "",
    ]
    for objective in OBJECTIVES:
        group = [row for row in rows if row["target_objective"] == objective]
        detail.extend([
            f"## {objective} ({len(group)} indexed IDs; {sum(r['catalogued'] == 'yes' for r in group)} catalogued)", "",
            "| Form ID | PDF downloads EN | PDF downloads FR | CRA title (EN) | CRA title (FR) | Purpose candidate EN/FR | Index status | Catalogued | Discovery status EN/FR | Generic status EN/FR | Generic candidate E2E test | Generic E2E fields EN/FR | PDF.js E2E fields EN/FR | Raw PDFs EN/FR | Raw fields EN/FR | Raw fields with geometry EN/FR | Static geometry candidates EN/FR | bbox proposals EN/FR | bbox page trees EN/FR | Semantic fields EN/FR | Static fields EN/FR | Bboxes EN/FR | Read EN/FR | Fill EN/FR | OCR EN | OCR FR | GIFI codes | GIFI schedule labels EN/FR | GIFI guide descriptions EN/FR | Executable logic | PDF rules EN/FR | Landing rules EN/FR | Written rules EN/FR |",
            "|---|---|---|---|---|---|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for row in group:
            name_en = row["title_en"].replace("|", "\\|").replace("\n", " ")
            name_fr = row["title_fr"].replace("|", "\\|").replace("\n", " ")
            form_link = row["form_id"]
            if row["landing_url_en"]:
                form_link = f"[{form_link} · EN]({row['landing_url_en']})"
            if row["landing_url_fr"]:
                form_link += f" / [FR]({row['landing_url_fr']})"
            pdf_links = {
                language: "<br>".join(
                    f"[PDF {index}]({url})"
                    for index, url in enumerate(row[f"pdf_source_urls_{language}"], start=1)
                )
                for language in ("en", "fr")
            }
            semantic = f"{row['semantic_fields_en']}/{row['semantic_fields_fr']}"
            static = f"{row['static_fields_en']}/{row['static_fields_fr']}"
            bboxes = f"{row['bbox_fields_en']}/{row['bbox_fields_fr']}"
            read = f"{row['read_status_en']} / {row['read_status_fr']}"
            fill = f"{row['write_status_en']} / {row['write_status_fr']}"
            rules = f"{row['written_rules_en']}/{row['written_rules_fr']}"
            raw_status = f"{row['raw_intake_status_en']} / {row['raw_intake_status_fr']}"
            generic_status = f"{row['generic_intake_status_en']} / {row['generic_intake_status_fr']}"
            generic_roundtrip = "/".join(
                str(row[f"generic_roundtrip_candidate_count_{language}"])
                if row[f"generic_roundtrip_status_{language}"] == "test_defined" else "—"
                for language in ("en", "fr")
            )
            generic_appearance = "/".join(
                str(row[f"generic_appearance_candidate_count_{language}"])
                if row[f"generic_appearance_status_{language}"] == "test_defined" else "—"
                for language in ("en", "fr")
            )
            generic_test = row["generic_e2e_test_name"] or "not tested"
            purposes = " / ".join(
                value.replace("|", "\\|").replace("\n", " ")
                for value in (row["landing_purpose_candidate_en"], row["landing_purpose_candidate_fr"])
            )
            raw_pdfs = f"{row['raw_pdf_artifacts_en']}/{row['raw_pdf_artifacts_fr']}"
            raw_fields = f"{row['raw_field_candidates_en']}/{row['raw_field_candidates_fr']}"
            raw_bbox = f"{row['raw_fields_with_geometry_en']}/{row['raw_fields_with_geometry_fr']}"
            raw_static = f"{row['raw_static_geometry_candidates_en']}/{row['raw_static_geometry_candidates_fr']}"
            bbox_candidates = f"{row['bbox_layout_candidates_en']}/{row['bbox_layout_candidates_fr']}"
            bbox_trees = f"{row['bbox_page_trees_en']}/{row['bbox_page_trees_fr']}"
            pdf_rules = f"{row['raw_pdf_rule_candidates_en']}/{row['raw_pdf_rule_candidates_fr']}"
            landing_rules = f"{row['landing_rule_candidates_en']}/{row['landing_rule_candidates_fr']}"
            ocr_en = row["ocr_status_en"].replace("|", "\\|")
            ocr_fr = row["ocr_status_fr"].replace("|", "\\|")
            gifi_labels = f"{row['gifi_schedule_labels_en']}/{row['gifi_schedule_labels_fr']}"
            gifi_guide = f"{row['gifi_guide_descriptions_en']}/{row['gifi_guide_descriptions_fr']}"
            detail.append(
                f"| {form_link} | {pdf_links['en']} | {pdf_links['fr']} | {name_en} | {name_fr} | {purposes} | {row['index_status_en']} | {row['catalogued']} | {raw_status} | {generic_status} | {generic_test} | {generic_roundtrip} | {generic_appearance} | {raw_pdfs} | {raw_fields} | {raw_bbox} | {raw_static} | {bbox_candidates} | {bbox_trees} | {semantic} | {static} | "
                f"{bboxes} | {read} | {fill} | {ocr_en} | {ocr_fr} | {row['gifi_code_count']} | {gifi_labels} | {gifi_guide} | {row['executable_rules']} | {pdf_rules} | {landing_rules} | {rules} |"
            )
        detail.append("")
    detail_path.write_text("\n".join(detail), encoding="utf-8")

