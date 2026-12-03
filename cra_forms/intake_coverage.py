"""Coverage summaries for the manifest-free CRA intake database."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .generic_intake import (
    INTAKE_EXTRACTOR_VERSION, SIGNATURE_POLICY_VERSION, _ensure_schema,
)
from .static_discovery import EXTRACTOR_VERSION as STATIC_LAYOUT_EXTRACTOR_VERSION


def _table_exists(db: sqlite3.Connection, name: str) -> bool:
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,),
    ).fetchone() is not None


def _grouped_counts(db: sqlite3.Connection, query: str) -> dict[str, int]:
    return {str(key if key is not None else "unknown"): int(count)
            for key, count in db.execute(query)}


def intake_coverage_report(database_path: Path | str) -> dict[str, Any]:
    """Report raw intake, candidate, localization, geometry, and rule coverage.

    The report deliberately separates structural discovery from semantic
    review. A candidate count never implies an approved mapping or a
    read/fill-ready form.
    """
    path = Path(database_path)
    if not path.exists():
        raise ValueError("database does not contain a generic intake catalog")
    probe = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        has_generic_catalog = _table_exists(probe, "intake_documents") and _table_exists(
            probe, "intake_field_candidates",
        )
        has_static_catalog = _table_exists(probe, "static_layout_runs")
        if not has_generic_catalog and not has_static_catalog:
            raise ValueError("database does not contain a generic intake catalog")
    finally:
        probe.close()
    # Apply additive schema migrations before opening the read-only report
    # connection. Existing rule text can be normalized without reopening PDFs.
    with sqlite3.connect(path) as migration_db:
        _ensure_schema(migration_db)
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        if not _table_exists(db, "intake_documents") or not _table_exists(db, "intake_field_candidates"):
            raise ValueError("database does not contain a generic intake catalog")

        document = db.execute("""SELECT count(*) AS document_count,
            coalesce(sum(has_xfa),0) AS xfa_document_count,
            coalesce(sum(page_count),0) AS page_count,
            coalesce(sum(widget_count),0) AS widget_count,
            coalesce(sum(acroform_field_count),0) AS acroform_field_count
            FROM intake_documents""").fetchone()
        # Keep the report actionable at artifact level: a PDF hash identifies
        # one exact edition/language file, while source metadata groups it
        # back to the CRA form when available. Counts are discovery coverage,
        # never evidence that candidate semantics have been approved.
        document_coverage = []
        signature_status_counts = _grouped_counts(
            db, "SELECT signature_status,count(*) FROM intake_documents "
            "GROUP BY signature_status ORDER BY signature_status",
        )
        artifact_hashes = "SELECT sha256 FROM intake_documents"
        has_static_runs = _table_exists(db, "static_layout_runs")
        if has_static_runs:
            artifact_hashes += " UNION SELECT DISTINCT source_sha256 FROM static_layout_runs"
        has_index_discoveries = _table_exists(db, "intake_discoveries")
        if has_index_discoveries:
            discovery_columns = {
                row[1] for row in db.execute("PRAGMA table_info(intake_discoveries)")
            }
        else:
            discovery_columns = set()
        landing_purpose_count_sql = "0"
        if {"artifact_sha256", "landing_page_purpose_candidate"}.issubset(discovery_columns):
            landing_purpose_count_sql = """(SELECT count(*) FROM intake_discoveries ld
                WHERE ld.artifact_sha256=d.sha256
                  AND ld.landing_page_purpose_candidate IS NOT NULL
                  AND trim(ld.landing_page_purpose_candidate)<>'')"""
        static_page_count_sql = ("(SELECT sr.page_count FROM static_layout_runs sr "
                                 "WHERE sr.source_sha256=h.sha256 ORDER BY sr.created_at DESC, "
                                 "sr.extractor_version DESC LIMIT 1)" if has_static_runs else "0")
        for row in db.execute(f"""WITH artifact_hashes(sha256) AS ({artifact_hashes})
            SELECT h.sha256,d.source_form_id,d.source_title,
                d.source_url,d.source_language,coalesce(d.detected_language,'und') AS detected_language,
                coalesce(d.page_count,{static_page_count_sql},0) AS page_count,
                coalesce(d.acroform_field_count,0) AS acroform_field_count,
                coalesce(d.widget_count,0) AS widget_count,coalesce(d.has_xfa,0) AS has_xfa,
                coalesce(d.signature_status,'not_assessed') AS signature_status,
                coalesce(d.signature_evidence_json,'[]') AS signature_evidence_json,
                (SELECT count(*) FROM intake_pages p WHERE p.sha256=d.sha256
                    AND p.text_status IN ('ocr_extracted','ocr_augmented')) AS ocr_text_page_count,
                (SELECT count(*) FROM intake_pages p WHERE p.sha256=d.sha256
                    AND p.text_status IN ('no_embedded_text','ocr_unavailable',
                        'ocr_augmentation_unavailable')) AS ocr_required_page_count,
                coalesce((SELECT r.stage_status FROM intake_stage_results r
                    WHERE r.sha256=d.sha256 ORDER BY r.stage_run_id DESC LIMIT 1),
                    d.intake_status,'not_run') AS latest_stage_status,
                (SELECT r.configuration_json FROM intake_stage_results r
                    WHERE r.sha256=d.sha256 ORDER BY r.stage_run_id DESC LIMIT 1)
                    AS latest_stage_configuration_json,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256) AS field_candidate_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND c.value_type_candidate='unknown')
                    AS unknown_value_type_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND NOT EXISTS (
                      SELECT 1 FROM intake_field_localizations l
                      WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                        AND l.description_candidate IS NOT NULL
                        AND trim(l.description_candidate)<>'')) AS missing_description_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND EXISTS (
                      SELECT 1 FROM intake_field_localizations l
                      WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                        AND l.language='en' AND l.description_candidate IS NOT NULL
                        AND trim(l.description_candidate)<>'')) AS localized_description_en_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND EXISTS (
                      SELECT 1 FROM intake_field_localizations l
                      WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                        AND l.language='fr' AND l.description_candidate IS NOT NULL
                        AND trim(l.description_candidate)<>'')) AS localized_description_fr_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND EXISTS (
                      SELECT 1 FROM intake_field_localizations l
                      WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                        AND l.language='en' AND l.fill_instruction_candidate IS NOT NULL
                        AND trim(l.fill_instruction_candidate)<>'')) AS fill_instruction_en_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND EXISTS (
                      SELECT 1 FROM intake_field_localizations l
                      WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                        AND l.language='fr' AND l.fill_instruction_candidate IS NOT NULL
                        AND trim(l.fill_instruction_candidate)<>'')) AS fill_instruction_fr_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND NOT EXISTS (
                      SELECT 1 FROM intake_field_widgets w
                      WHERE w.sha256=c.sha256 AND w.candidate_id=c.candidate_id))
                    AS missing_widget_binding_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND NOT EXISTS (
                      SELECT 1 FROM intake_field_widgets w
                      JOIN intake_controls ctl ON ctl.sha256=w.sha256
                        AND ctl.control_index=w.control_index
                      WHERE w.sha256=c.sha256 AND w.candidate_id=c.candidate_id
                        AND ctl.x0 IS NOT NULL AND ctl.y0 IS NOT NULL
                        AND ctl.x1 IS NOT NULL AND ctl.y1 IS NOT NULL))
                    AS missing_widget_geometry_count,
                (SELECT count(*) FROM intake_field_candidates c
                    JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index
                    WHERE c.sha256=d.sha256 AND c.source_kind='xfa' AND x.control_type IS NOT NULL)
                    AS xfa_control_candidate_count,
                (SELECT count(*) FROM intake_field_candidates c
                    JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index
                    WHERE c.sha256=d.sha256 AND c.source_kind='xfa' AND x.control_type IS NOT NULL
                      AND EXISTS (SELECT 1 FROM intake_field_widgets fw JOIN intake_controls ctl
                        ON ctl.sha256=fw.sha256 AND ctl.control_index=fw.control_index
                        WHERE fw.sha256=c.sha256 AND fw.candidate_id=c.candidate_id
                          AND ctl.x0 IS NOT NULL AND ctl.y0 IS NOT NULL
                          AND ctl.x1 IS NOT NULL AND ctl.y1 IS NOT NULL))
                    AS xfa_control_with_native_widget_bbox_count,
                (SELECT count(*) FROM intake_field_candidates c
                    JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index
                    WHERE c.sha256=d.sha256 AND c.source_kind='xfa' AND x.control_type IS NOT NULL
                      AND EXISTS (SELECT 1 FROM intake_xfa_rendered_geometry g
                        WHERE g.sha256=c.sha256 AND g.candidate_id=c.candidate_id))
                    AS xfa_control_with_rendered_bbox_count,
                (SELECT count(*) FROM intake_field_candidates c
                    JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index
                    WHERE c.sha256=d.sha256 AND c.source_kind='xfa' AND x.control_type IS NOT NULL
                      AND (EXISTS (SELECT 1 FROM intake_field_widgets fw JOIN intake_controls ctl
                        ON ctl.sha256=fw.sha256 AND ctl.control_index=fw.control_index
                        WHERE fw.sha256=c.sha256 AND fw.candidate_id=c.candidate_id
                          AND ctl.x0 IS NOT NULL AND ctl.y0 IS NOT NULL
                          AND ctl.x1 IS NOT NULL AND ctl.y1 IS NOT NULL)
                        OR EXISTS (SELECT 1 FROM intake_xfa_rendered_geometry g
                          WHERE g.sha256=c.sha256 AND g.candidate_id=c.candidate_id)))
                    AS xfa_control_with_any_bbox_count,
                (SELECT count(*) FROM intake_field_candidates c
                    JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index
                    WHERE c.sha256=d.sha256 AND c.source_kind='xfa' AND x.control_type IS NOT NULL
                      AND NOT EXISTS (SELECT 1 FROM intake_field_widgets fw JOIN intake_controls ctl
                        ON ctl.sha256=fw.sha256 AND ctl.control_index=fw.control_index
                        WHERE fw.sha256=c.sha256 AND fw.candidate_id=c.candidate_id
                          AND ctl.x0 IS NOT NULL AND ctl.y0 IS NOT NULL
                          AND ctl.x1 IS NOT NULL AND ctl.y1 IS NOT NULL)
                      AND NOT EXISTS (SELECT 1 FROM intake_xfa_rendered_geometry g
                        WHERE g.sha256=c.sha256 AND g.candidate_id=c.candidate_id))
                    AS xfa_control_without_bbox_count,
                (SELECT count(*) FROM intake_field_candidates c
                    WHERE c.sha256=d.sha256 AND c.review_status<>'reviewed')
                    AS review_required_candidate_count,
                (SELECT count(*) FROM intake_pdf_rule_candidates r
                    WHERE r.sha256=d.sha256) AS pdf_rule_candidate_count,
                (SELECT count(*) FROM intake_pdf_rule_references r
                    WHERE r.sha256=d.sha256) AS pdf_rule_reference_count,
                (SELECT count(*) FROM intake_document_purpose_sources p
                    WHERE p.sha256=d.sha256) AS purpose_source_count
                ,{landing_purpose_count_sql} AS landing_page_purpose_candidate_count
            FROM artifact_hashes h LEFT JOIN intake_documents d ON d.sha256=h.sha256
            ORDER BY coalesce(d.source_form_id,''),coalesce(d.source_language,''),h.sha256"""):
            artifact = dict(row)
            artifact["has_xfa"] = bool(artifact["has_xfa"])
            try:
                artifact["signature_evidence"] = json.loads(
                    artifact.pop("signature_evidence_json") or "[]"
                )
            except (TypeError, json.JSONDecodeError):
                artifact["signature_evidence"] = []
            try:
                latest_configuration = json.loads(
                    artifact.pop("latest_stage_configuration_json") or "{}"
                )
            except (TypeError, json.JSONDecodeError):
                latest_configuration = {}
            artifact["signature_assessment_current"] = (
                artifact["latest_stage_status"] == "review_required"
                and latest_configuration.get("signature_policy_version") == SIGNATURE_POLICY_VERSION
            )
            artifact["whole_document_readiness"] = "review_required"
            artifact.update(static_layout_run_count=0, latest_static_layout_version=None,
                            static_layout_page_count=0,
                            static_layout_candidate_count=0,
                            static_layout_pair_suggestion_count=0,
                            static_layout_mapping_status="not_run")
            document_coverage.append(artifact)
        if has_static_runs:
            static_by_sha: dict[str, dict[str, Any]] = {}
            for static_row in db.execute("""SELECT source_sha256,extractor_version,page_count,
                    candidate_count,mapping_status FROM static_layout_runs
                    ORDER BY created_at DESC,extractor_version DESC"""):
                digest = str(static_row[0])
                item = static_by_sha.setdefault(digest, {
                    "static_layout_run_count": 0,
                    "latest_static_layout_version": str(static_row[1]),
                    "static_layout_page_count": int(static_row[2]),
                    "static_layout_candidate_count": int(static_row[3]),
                    "static_layout_mapping_status": str(static_row[4]),
                })
                item["static_layout_run_count"] += 1
            if _table_exists(db, "static_layout_pair_suggestions"):
                for digest, version, count in db.execute("""SELECT source_sha256,
                        extractor_version,count(*) FROM static_layout_pair_suggestions
                        GROUP BY source_sha256,extractor_version"""):
                    item = static_by_sha.get(str(digest))
                    if item and item["latest_static_layout_version"] == version:
                        item["static_layout_pair_suggestion_count"] = int(count)
            for artifact in document_coverage:
                static_item = static_by_sha.get(artifact["sha256"])
                if static_item:
                    artifact.update(static_item)
        source_references_by_sha: dict[str, list[dict[str, Any]]] = {}
        if _table_exists(db, "intake_document_sources"):
            for source_row in db.execute("""SELECT sha256,source_url,source_form_id,
                    source_title,landing_url,landing_sha256,language,discovery_method
                    FROM intake_document_sources
                    ORDER BY sha256,source_form_id,language,source_url"""):
                digest = str(source_row[0])
                source_references_by_sha.setdefault(digest, []).append({
                    "source_url": str(source_row[1]),
                    "source_form_id": str(source_row[2]) or None,
                    "source_title": source_row[3],
                    "landing_url": str(source_row[4]) or None,
                    "landing_sha256": str(source_row[5]) or None,
                    "language": str(source_row[6]) or None,
                    "discovery_method": str(source_row[7]),
                })
        for artifact in document_coverage:
            artifact["source_references"] = source_references_by_sha.get(artifact["sha256"], [])
        documents_by_extractor = _grouped_counts(
            db, "SELECT extractor_version,count(*) FROM intake_documents GROUP BY extractor_version ORDER BY extractor_version",
        )
        documents_by_source_language = _grouped_counts(
            db, "SELECT source_language,count(*) FROM intake_documents GROUP BY source_language ORDER BY source_language",
        )
        stage_runs = {"count": 0, "by_stage": {}, "by_status": {}, "by_extractor_version": {},
                      "latest_by_document_status": {}, "recent_failures": [],
                      "omitted_failure_detail_count": 0}
        if _table_exists(db, "intake_stage_results"):
            stage_runs["count"] = int(db.execute(
                "SELECT count(*) FROM intake_stage_results",
            ).fetchone()[0])
            for key, column in (("by_stage", "stage_name"), ("by_status", "stage_status"),
                                ("by_extractor_version", "extractor_version")):
                stage_runs[key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_stage_results "
                        f"GROUP BY {column} ORDER BY {column}",
                )
            stage_runs["latest_by_document_status"] = _grouped_counts(db, """
                SELECT stage_status,count(*) FROM intake_stage_results r
                WHERE stage_run_id=(SELECT max(latest.stage_run_id) FROM intake_stage_results latest
                                    WHERE latest.sha256=r.sha256)
                GROUP BY stage_status ORDER BY stage_status""")
            failure_rows = db.execute(
                "SELECT stage_run_id,sha256,result_summary_json,created_at "
                "FROM intake_stage_results WHERE stage_status='failed' "
                "ORDER BY stage_run_id DESC LIMIT 50",
            ).fetchall()
            for run_id, digest, summary_json, created_at in failure_rows:
                try:
                    failure = json.loads(summary_json)
                except (TypeError, json.JSONDecodeError):
                    failure = {"error_type": "InvalidFailureRecord", "message": str(summary_json)}
                stage_runs["recent_failures"].append({
                    "stage_run_id": int(run_id), "input_sha256": str(digest),
                    "error_type": str(failure.get("error_type", "UnknownError")),
                    "message": str(failure.get("message", "No failure message was recorded")),
                    "created_at": str(created_at),
                })
            stage_runs["omitted_failure_detail_count"] = max(
                0, stage_runs["by_status"].get("failed", 0) - len(failure_rows),
            )
        pages_by_text_status = (_grouped_counts(
            db, "SELECT text_status,count(*) FROM intake_pages GROUP BY text_status ORDER BY text_status",
        ) if _table_exists(db, "intake_pages") else {})
        extraction_methods = (_grouped_counts(
            db, "SELECT extraction_method,count(*) FROM intake_text_spans GROUP BY extraction_method ORDER BY extraction_method",
        ) if _table_exists(db, "intake_text_spans") else {})

        candidate_total = int(db.execute("SELECT count(*) FROM intake_field_candidates").fetchone()[0])
        candidates_by_source = _grouped_counts(
            db, "SELECT source_kind,count(*) FROM intake_field_candidates GROUP BY source_kind ORDER BY source_kind",
        )
        candidates_by_type = _grouped_counts(
            db, "SELECT value_type_candidate,count(*) FROM intake_field_candidates GROUP BY value_type_candidate ORDER BY value_type_candidate",
        )
        candidates_by_review_status = _grouped_counts(
            db, "SELECT review_status,count(*) FROM intake_field_candidates GROUP BY review_status ORDER BY review_status",
        )
        candidates_by_binding_status = _grouped_counts(
            db, "SELECT pdf_binding_status,count(*) FROM intake_field_candidates GROUP BY pdf_binding_status ORDER BY pdf_binding_status",
        )
        candidates_by_control_declaration = _grouped_counts(db, """SELECT
            CASE
              WHEN c.source_kind='acroform' THEN 'acroform_widget'
              WHEN x.control_type IS NULL THEN 'xfa_without_recognized_ui_control'
              ELSE 'xfa_control_declared'
            END AS control_declaration,
            count(*)
            FROM intake_field_candidates c
            LEFT JOIN intake_xfa_fields x
              ON c.source_kind='xfa' AND x.sha256=c.sha256 AND x.field_index=c.source_index
            GROUP BY control_declaration ORDER BY control_declaration""")
        identifiers_by_kind = _grouped_counts(
            db, "SELECT identifier_kind,count(*) FROM intake_field_candidates "
                "WHERE printed_identifier IS NOT NULL GROUP BY identifier_kind ORDER BY identifier_kind",
        )
        described_candidates = int(db.execute("""SELECT count(*) FROM intake_field_candidates c
            WHERE EXISTS (SELECT 1 FROM intake_field_localizations l
              WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                AND l.description_candidate IS NOT NULL AND trim(l.description_candidate)<>'')""").fetchone()[0])
        instructed_candidates = int(db.execute("""SELECT count(*) FROM intake_field_candidates c
            WHERE EXISTS (SELECT 1 FROM intake_field_localizations l
              WHERE l.sha256=c.sha256 AND l.candidate_id=c.candidate_id
                AND l.fill_instruction_candidate IS NOT NULL AND trim(l.fill_instruction_candidate)<>'')""").fetchone()[0])
        candidates_with_widget = int(db.execute("""SELECT count(*) FROM (
            SELECT DISTINCT sha256,candidate_id FROM intake_field_widgets)""").fetchone()[0]
            if _table_exists(db, "intake_field_widgets") else 0)
        candidates_with_geometry = int(db.execute("""SELECT count(*) FROM intake_field_candidates c
            WHERE EXISTS (SELECT 1 FROM intake_field_widgets fw JOIN intake_controls ctl
              ON ctl.sha256=fw.sha256 AND ctl.control_index=fw.control_index
              WHERE fw.sha256=c.sha256 AND fw.candidate_id=c.candidate_id
                AND ctl.x0 IS NOT NULL AND ctl.y0 IS NOT NULL
                AND ctl.x1 IS NOT NULL AND ctl.y1 IS NOT NULL)""").fetchone()[0]
            if _table_exists(db, "intake_field_widgets") and _table_exists(db, "intake_controls") else 0)
        localization_languages = (_grouped_counts(
            db, "SELECT language,count(DISTINCT sha256 || ':' || candidate_id) "
                "FROM intake_field_localizations GROUP BY language ORDER BY language",
        ) if _table_exists(db, "intake_field_localizations") else {})

        static = {"run_count": 0, "artifact_count": 0, "candidate_count": 0,
                  "pair_suggestion_count": 0, "runs_by_extractor": {}}
        if _table_exists(db, "static_layout_runs"):
            row = db.execute("""SELECT count(*) AS runs,count(DISTINCT source_sha256) AS artifacts,
                coalesce(sum(candidate_count),0) AS candidates FROM static_layout_runs""").fetchone()
            static.update(run_count=int(row["runs"]), artifact_count=int(row["artifacts"]),
                          candidate_count=int(row["candidates"]))
            static["runs_by_extractor"] = _grouped_counts(
                db, "SELECT extractor_version,count(*) FROM static_layout_runs GROUP BY extractor_version ORDER BY extractor_version",
            )
            if _table_exists(db, "static_layout_pair_suggestions"):
                static["pair_suggestion_count"] = int(db.execute(
                    "SELECT count(*) FROM static_layout_pair_suggestions",
                ).fetchone()[0])

        index = {"form_language_count": 0, "outcomes": {}, "discovery_versions": {},
                 "entries_with_purpose_candidate": 0,
                 "entries_without_purpose_candidate": 0,
                 "purpose_candidates_by_method": {},
                 "intake_complete_at_current_extractor_version": 0,
                 "intake_complete_at_current_static_version": 0,
                 "intake_complete_at_current_signature_policy": 0}
        if _table_exists(db, "intake_discoveries"):
            row = db.execute("""SELECT count(*) AS total,
                sum(CASE WHEN status='intake_complete' AND extractor_version=? THEN 1 ELSE 0 END) AS current_raw,
                sum(CASE WHEN status='intake_complete' AND extractor_version=?
                    AND static_layout_version=? THEN 1 ELSE 0 END) AS current_static
                FROM intake_discoveries""", (INTAKE_EXTRACTOR_VERSION, INTAKE_EXTRACTOR_VERSION,
                                              STATIC_LAYOUT_EXTRACTOR_VERSION)).fetchone()
            index.update(form_language_count=int(row["total"]),
                         intake_complete_at_current_extractor_version=int(row["current_raw"] or 0),
                         intake_complete_at_current_static_version=int(row["current_static"] or 0))
            index["outcomes"] = _grouped_counts(
                db, "SELECT status,count(*) FROM intake_discoveries GROUP BY status ORDER BY status",
            )
            discovery_columns = {
                row[1] for row in db.execute("PRAGMA table_info(intake_discoveries)")
            }
            if "landing_page_purpose_candidate" in discovery_columns:
                index["entries_with_purpose_candidate"] = int(db.execute(
                    "SELECT count(*) FROM intake_discoveries WHERE "
                    "landing_page_purpose_candidate IS NOT NULL "
                    "AND trim(landing_page_purpose_candidate)<>''",
                ).fetchone()[0])
                index["entries_without_purpose_candidate"] = int(db.execute(
                    "SELECT count(*) FROM intake_discoveries WHERE "
                    "landing_page_purpose_candidate IS NULL "
                    "OR trim(landing_page_purpose_candidate)=''",
                ).fetchone()[0])
                if "landing_page_purpose_method" in discovery_columns:
                    index["purpose_candidates_by_method"] = _grouped_counts(
                        db, "SELECT landing_page_purpose_method,count(*) "
                        "FROM intake_discoveries WHERE landing_page_purpose_candidate IS NOT NULL "
                        "AND trim(landing_page_purpose_candidate)<>'' "
                        "GROUP BY landing_page_purpose_method ORDER BY landing_page_purpose_method",
                    )
            index["discovery_versions"] = _grouped_counts(
                db, "SELECT extractor_version,count(*) FROM intake_discoveries GROUP BY extractor_version ORDER BY extractor_version",
            )
            if _table_exists(db, "intake_stage_results"):
                latest_runs = db.execute("""WITH latest AS (
                    SELECT sha256,MAX(stage_run_id) AS stage_run_id
                    FROM intake_stage_results GROUP BY sha256
                ) SELECT r.sha256,r.stage_status,r.configuration_json
                  FROM latest JOIN intake_stage_results r USING(stage_run_id)""").fetchall()
                current_signature_hashes = set()
                for digest, status, configuration_json in latest_runs:
                    try:
                        configuration = json.loads(configuration_json)
                    except (TypeError, json.JSONDecodeError):
                        continue
                    if (status == "review_required"
                            and configuration.get("signature_policy_version") == SIGNATURE_POLICY_VERSION):
                        current_signature_hashes.add(str(digest))
                index["intake_complete_at_current_signature_policy"] = sum(
                    1 for digest, status in db.execute(
                        "SELECT artifact_sha256,status FROM intake_discoveries"
                    )
                    if status == "intake_complete" and digest in current_signature_hashes
                )

        landing_rules = {"count": 0, "by_language": {}, "by_kind": {},
                         "by_review_status": {}, "by_logic_status": {}}
        if _table_exists(db, "intake_landing_rule_candidates"):
            landing_rules["count"] = int(db.execute(
                "SELECT count(*) FROM intake_landing_rule_candidates",
            ).fetchone()[0])
            for output_key, column in (("by_language", "language"), ("by_kind", "kind_candidate"),
                                       ("by_review_status", "review_status"),
                                       ("by_logic_status", "logic_status")):
                landing_rules[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_landing_rule_candidates "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rules = {"count": 0, "by_language": {}, "by_kind": {},
                     "by_review_status": {}, "by_logic_status": {}}
        if _table_exists(db, "intake_pdf_rule_candidates"):
            pdf_rules["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_candidates",
            ).fetchone()[0])
            for output_key, column in (("by_language", "language"), ("by_kind", "kind_candidate"),
                                       ("by_review_status", "review_status"),
                                       ("by_logic_status", "logic_status")):
                pdf_rules[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_pdf_rule_candidates "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rule_references = {"count": 0, "by_kind": {}, "by_relation": {}, "by_role_candidate": {},
                               "by_review_status": {}, "by_resolution_status": {}}
        if _table_exists(db, "intake_pdf_rule_references"):
            pdf_rule_references["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_references",
            ).fetchone()[0])
            for output_key, column in (
                ("by_kind", "kind_candidate"), ("by_relation", "relation_candidate"),
                ("by_role_candidate", "role_candidate"),
                ("by_review_status", "review_status"),
                ("by_resolution_status", "resolution_status"),
            ):
                pdf_rule_references[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_pdf_rule_references "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rule_reference_matches = {"count": 0, "by_method": {},
                                      "by_review_status": {}, "by_target_status": {}}
        if _table_exists(db, "intake_pdf_rule_reference_matches"):
            pdf_rule_reference_matches["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_reference_matches",
            ).fetchone()[0])
            for output_key, column in (
                ("by_method", "match_method"), ("by_review_status", "review_status"),
                ("by_target_status", "target_status"),
            ):
                pdf_rule_reference_matches[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_pdf_rule_reference_matches "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rule_field_phrases = {
            "count": 0, "by_method": {}, "by_role_candidate": {}, "by_review_status": {},
        }
        if _table_exists(db, "intake_pdf_rule_field_phrases"):
            pdf_rule_field_phrases["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_field_phrases",
            ).fetchone()[0])
            for output_key, column in (("by_method", "extraction_method"),
                                       ("by_role_candidate", "role_candidate"),
                                       ("by_review_status", "review_status")):
                pdf_rule_field_phrases[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_pdf_rule_field_phrases "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rule_field_phrase_matches = {
            "count": 0, "by_method": {}, "by_review_status": {}, "by_target_status": {},
        }
        if _table_exists(db, "intake_pdf_rule_field_phrase_matches"):
            pdf_rule_field_phrase_matches["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_field_phrase_matches",
            ).fetchone()[0])
            for output_key, column in (
                ("by_method", "match_method"), ("by_review_status", "review_status"),
                ("by_target_status", "target_status"),
            ):
                pdf_rule_field_phrase_matches[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_pdf_rule_field_phrase_matches "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rule_source_destination_links = {
            "count": 0, "by_method": {}, "by_review_status": {}, "by_resolution_status": {},
        }
        if _table_exists(db, "intake_pdf_rule_source_destination_links"):
            pdf_rule_source_destination_links["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_source_destination_links",
            ).fetchone()[0])
            for output_key, column in (
                ("by_method", "relation_method"), ("by_review_status", "review_status"),
                ("by_resolution_status", "resolution_status"),
            ):
                pdf_rule_source_destination_links[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_pdf_rule_source_destination_links "
                        f"GROUP BY {column} ORDER BY {column}",
                )

        pdf_rule_reference_source_destination_links = {
            "count": 0, "by_method": {}, "by_review_status": {}, "by_resolution_status": {},
        }
        if _table_exists(db, "intake_pdf_rule_reference_source_destination_links"):
            pdf_rule_reference_source_destination_links["count"] = int(db.execute(
                "SELECT count(*) FROM intake_pdf_rule_reference_source_destination_links",
            ).fetchone()[0])
            for output_key, column in (
                ("by_method", "relation_method"), ("by_review_status", "review_status"),
                ("by_resolution_status", "resolution_status"),
            ):
                pdf_rule_reference_source_destination_links[output_key] = _grouped_counts(
                    db, "SELECT " + column + ",count(*) "
                    "FROM intake_pdf_rule_reference_source_destination_links "
                    "GROUP BY " + column + " ORDER BY " + column,
                )

        bilingual_proposals = {
            "set_count": 0, "proposal_record_count": 0, "localized_record_count": 0,
            "by_review_status": {}, "sets_by_form": {},
            "semantic_mapping_created_set_count": 0, "applicable_set_count": 0,
        }
        if _table_exists(db, "intake_semantic_proposal_sets"):
            set_row = db.execute("""SELECT count(*) AS sets,
                sum(semantic_mapping_created) AS semantic,
                sum(applicable_to_ingest) AS applicable
                FROM intake_semantic_proposal_sets""").fetchone()
            bilingual_proposals.update(
                set_count=int(set_row["sets"] or 0),
                semantic_mapping_created_set_count=int(set_row["semantic"] or 0),
                applicable_set_count=int(set_row["applicable"] or 0),
            )
            bilingual_proposals["sets_by_form"] = _grouped_counts(
                db, "SELECT form_id,count(*) FROM intake_semantic_proposal_sets "
                    "GROUP BY form_id ORDER BY form_id",
            )
            if _table_exists(db, "intake_semantic_proposals"):
                bilingual_proposals["proposal_record_count"] = int(db.execute(
                    "SELECT count(*) FROM intake_semantic_proposals",
                ).fetchone()[0])
                bilingual_proposals["by_review_status"] = _grouped_counts(
                    db, "SELECT review_status,count(*) FROM intake_semantic_proposals "
                        "GROUP BY review_status ORDER BY review_status",
                )
            if _table_exists(db, "intake_semantic_proposal_localizations"):
                bilingual_proposals["localized_record_count"] = int(db.execute(
                    "SELECT count(*) FROM intake_semantic_proposal_localizations",
                ).fetchone()[0])

        bilingual_xfa_pairs = {
            "pair_run_count": 0, "form_count": 0, "pair_record_count": 0,
            "by_pairing_status": {}, "by_review_status": {},
            "semantic_equivalence_asserted_count": 0,
        }
        if _table_exists(db, "intake_bilingual_xfa_pair_runs"):
            bilingual_xfa_pairs["pair_run_count"] = int(db.execute(
                "SELECT count(*) FROM intake_bilingual_xfa_pair_runs",
            ).fetchone()[0])
            bilingual_xfa_pairs["form_count"] = int(db.execute(
                "SELECT count(DISTINCT form_id) FROM intake_bilingual_xfa_pair_runs",
            ).fetchone()[0])
            if _table_exists(db, "intake_bilingual_xfa_pairs"):
                bilingual_xfa_pairs["pair_record_count"] = int(db.execute(
                    "SELECT count(*) FROM intake_bilingual_xfa_pairs",
                ).fetchone()[0])
                bilingual_xfa_pairs["by_pairing_status"] = _grouped_counts(
                    db, "SELECT pairing_status,count(*) FROM intake_bilingual_xfa_pairs "
                        "GROUP BY pairing_status ORDER BY pairing_status",
                )
                bilingual_xfa_pairs["by_review_status"] = _grouped_counts(
                    db, "SELECT review_status,count(*) FROM intake_bilingual_xfa_pairs "
                        "GROUP BY review_status ORDER BY review_status",
                )
                bilingual_xfa_pairs["semantic_equivalence_asserted_count"] = int(db.execute(
                    "SELECT coalesce(sum(semantic_equivalence_asserted),0) "
                    "FROM intake_bilingual_xfa_pairs",
                ).fetchone()[0])

        bilingual_pdf_rule_pairs = {
            "historical_v1_pair_record_count": 0, "v2_pair_record_count": 0,
            "v2_form_count": 0, "v2_pairs_by_form": {},
            "v2_by_review_status": {}, "v2_by_logic_status": {},
            "v2_review_event_count": 0, "v2_reviewed_form_count": 0,
            "v2_review_events_by_decision": {}, "v2_review_events_by_form": {},
            "v2_reviewed_pair_count": 0, "v2_pairs_without_review_event_count": 0,
            "v2_conflicting_review_pair_count": 0,
        }
        if _table_exists(db, "intake_bilingual_pdf_rule_pairs"):
            bilingual_pdf_rule_pairs["historical_v1_pair_record_count"] = int(db.execute(
                "SELECT count(*) FROM intake_bilingual_pdf_rule_pairs",
            ).fetchone()[0])
        if _table_exists(db, "intake_bilingual_pdf_rule_pairs_v2"):
            bilingual_pdf_rule_pairs["v2_pair_record_count"] = int(db.execute(
                "SELECT count(*) FROM intake_bilingual_pdf_rule_pairs_v2",
            ).fetchone()[0])
            bilingual_pdf_rule_pairs["v2_form_count"] = int(db.execute(
                "SELECT count(DISTINCT d.source_form_id) "
                "FROM intake_bilingual_pdf_rule_pairs_v2 p "
                "JOIN intake_documents d ON d.sha256=p.english_sha256 "
                "WHERE d.source_form_id IS NOT NULL",
            ).fetchone()[0])
            bilingual_pdf_rule_pairs["v2_pairs_by_form"] = _grouped_counts(
                db, "SELECT d.source_form_id,count(*) FROM intake_bilingual_pdf_rule_pairs_v2 p "
                    "JOIN intake_documents d ON d.sha256=p.english_sha256 "
                    "WHERE d.source_form_id IS NOT NULL GROUP BY d.source_form_id "
                    "ORDER BY d.source_form_id",
            )
            for output_key, column in (("v2_by_review_status", "review_status"),
                                       ("v2_by_logic_status", "logic_status")):
                bilingual_pdf_rule_pairs[output_key] = _grouped_counts(
                    db, f"SELECT {column},count(*) FROM intake_bilingual_pdf_rule_pairs_v2 "
                        f"GROUP BY {column} ORDER BY {column}",
                )
        if _table_exists(db, "intake_bilingual_pdf_rule_reviews"):
            bilingual_pdf_rule_pairs["v2_review_event_count"] = int(db.execute(
                "SELECT count(*) FROM intake_bilingual_pdf_rule_reviews",
            ).fetchone()[0])
            bilingual_pdf_rule_pairs["v2_reviewed_form_count"] = int(db.execute(
                "SELECT count(DISTINCT d.source_form_id) "
                "FROM intake_bilingual_pdf_rule_reviews r "
                "JOIN intake_documents d ON d.sha256=r.english_sha256 "
                "WHERE d.source_form_id IS NOT NULL",
            ).fetchone()[0])
            bilingual_pdf_rule_pairs["v2_review_events_by_decision"] = _grouped_counts(
                db, "SELECT decision,count(*) FROM intake_bilingual_pdf_rule_reviews "
                    "GROUP BY decision ORDER BY decision",
            )
            bilingual_pdf_rule_pairs["v2_review_events_by_form"] = _grouped_counts(
                db, "SELECT d.source_form_id,count(*) FROM intake_bilingual_pdf_rule_reviews r "
                    "JOIN intake_documents d ON d.sha256=r.english_sha256 "
                    "WHERE d.source_form_id IS NOT NULL GROUP BY d.source_form_id "
                    "ORDER BY d.source_form_id",
            )
            bilingual_pdf_rule_pairs["v2_reviewed_pair_count"] = int(db.execute(
                "SELECT count(*) FROM (SELECT DISTINCT english_sha256,french_sha256,"
                "english_candidate_id,french_candidate_id "
                "FROM intake_bilingual_pdf_rule_reviews)",
            ).fetchone()[0])
            bilingual_pdf_rule_pairs["v2_pairs_without_review_event_count"] = max(
                bilingual_pdf_rule_pairs["v2_pair_record_count"]
                - bilingual_pdf_rule_pairs["v2_reviewed_pair_count"], 0,
            )
            bilingual_pdf_rule_pairs["v2_conflicting_review_pair_count"] = int(db.execute(
                "SELECT count(*) FROM (SELECT english_sha256,french_sha256,"
                "english_candidate_id,french_candidate_id FROM intake_bilingual_pdf_rule_reviews "
                "GROUP BY english_sha256,french_sha256,english_candidate_id,french_candidate_id "
                "HAVING max(decision='confirmed_equivalent')=1 "
                "AND max(decision='not_equivalent')=1)",
            ).fetchone()[0])

        return {
            "contract_version": "3", "operation": "report-intake",
            "database": str(path),
            "documents": {
                "count": int(document["document_count"]),
                "with_xfa": int(document["xfa_document_count"]),
                "pages": int(document["page_count"]),
                "native_fields": int(document["acroform_field_count"]),
                "widgets": int(document["widget_count"]),
                "signature_status_counts": signature_status_counts,
                "by_extractor_version": documents_by_extractor,
                "by_source_language": documents_by_source_language,
            },
            "document_coverage": document_coverage,
            "stage_runs": stage_runs,
            "pages_by_text_status": pages_by_text_status,
            "text_spans_by_method": extraction_methods,
            "field_candidates": {
                "count": candidate_total,
                "by_source_kind": candidates_by_source,
                "by_value_type": candidates_by_type,
                "by_review_status": candidates_by_review_status,
                "by_binding_status": candidates_by_binding_status,
                "by_control_declaration": candidates_by_control_declaration,
                "with_printed_identifier_by_kind": identifiers_by_kind,
                "with_localized_description": described_candidates,
                "with_fill_instruction": instructed_candidates,
                "with_widget_binding": candidates_with_widget,
                "with_widget_geometry": candidates_with_geometry,
                "localized_candidates_by_language": localization_languages,
            },
            "static_layout": static,
            "index_discovery": index,
            "landing_rule_candidates": landing_rules,
            "pdf_rule_candidates": pdf_rules,
            "pdf_rule_references": pdf_rule_references,
            "pdf_rule_reference_matches": pdf_rule_reference_matches,
            "pdf_rule_field_phrases": pdf_rule_field_phrases,
            "pdf_rule_field_phrase_matches": pdf_rule_field_phrase_matches,
            "pdf_rule_source_destination_links": pdf_rule_source_destination_links,
            "pdf_rule_reference_source_destination_links": pdf_rule_reference_source_destination_links,
            "bilingual_mapping_proposals": bilingual_proposals,
            "bilingual_xfa_pairs": bilingual_xfa_pairs,
            "bilingual_pdf_rule_pairs": bilingual_pdf_rule_pairs,
            "readiness": {
                "semantic_review": "required_for_all_unreviewed_candidates",
                "generic_read_fill": "available_by_candidate_id_where_binding_is_supported",
                "tax_validation": "not_implemented",
            },
        }
    except sqlite3.OperationalError as exc:
        raise ValueError("database does not contain a generic intake catalog") from exc
    finally:
        db.close()
