"""Aggregate catalog coverage without implying discovery completeness."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .catalog import _artifact_coverage


def catalog_report(database_path: Path | str) -> dict[str, Any]:
    """Return catalogued form/edition/artifact coverage and review queues."""
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        forms: list[dict[str, Any]] = []
        edition_count = 0
        artifact_count = 0
        languages = {"en": 0, "fr": 0}
        family_coverage: dict[str, dict[str, Any]] = {}
        missing_localizations = 0
        missing_edition_localizations = 0
        missing_edition_artifacts = 0
        artifacts_with_unmapped_fields = 0
        unresolved_xfa_fields = 0

        for form_row in db.execute(
            "SELECT form_id, family, role FROM forms ORDER BY family, form_id"
        ):
            form = dict(form_row)
            family_summary = family_coverage.setdefault(form["family"], {
                "forms_catalogued": 0,
                "editions_catalogued": 0,
                "artifacts_catalogued": 0,
                "artifacts_by_language": {"en": 0, "fr": 0},
                "missing_edition_localizations_by_language": {"en": 0, "fr": 0},
                "capabilities_by_language": {"en": {}, "fr": {}},
            })
            family_summary["forms_catalogued"] += 1
            localizations = {
                row["language"]: {
                    "title": row["title"],
                    "purpose": row["purpose"],
                    "landing_url": row["landing_url"],
                }
                for row in db.execute(
                    "SELECT language, title, purpose, landing_url FROM form_localizations "
                    "WHERE form_id=? ORDER BY language", (form["form_id"],)
                )
            }
            missing = sorted({"en", "fr"} - localizations.keys())
            missing_localizations += len(missing)
            form["localizations"] = localizations
            form["missing_localizations"] = missing
            form["editions"] = []

            for edition_row in db.execute(
                "SELECT edition_id, applicability, published_date FROM editions "
                "WHERE form_id=? ORDER BY edition_id", (form["form_id"],)
            ):
                edition_count += 1
                family_summary["editions_catalogued"] += 1
                edition = dict(edition_row)
                edition["localizations"] = {
                    row["language"]: {
                        "title": row["title"], "purpose": row["purpose"],
                        "purpose_status": row["purpose_status"], "landing_url": row["landing_url"],
                        "sources": [dict(source) for source in db.execute(
                            "SELECT metadata_key, source_url, source_sha256, source_text, extraction_method, review_status "
                            "FROM edition_localization_sources WHERE edition_id=? AND language=? "
                            "ORDER BY metadata_key, source_url",
                            (edition["edition_id"], row["language"]),
                        )],
                    }
                    for row in db.execute(
                        "SELECT language, title, purpose, purpose_status, landing_url "
                        "FROM edition_localizations WHERE edition_id=? ORDER BY language",
                        (edition["edition_id"],),
                    )
                }
                edition["missing_localizations"] = sorted(
                    {"en", "fr"} - edition["localizations"].keys()
                )
                missing_edition_localizations += len(edition["missing_localizations"])
                for missing_language in edition["missing_localizations"]:
                    family_summary["missing_edition_localizations_by_language"][missing_language] += 1
                edition["artifacts"] = []
                artifact_languages: set[str] = set()
                for artifact_row in db.execute(
                    "SELECT sha256, source_url, language, byte_size, media_type, has_xfa, "
                    "page_count, field_count, widget_count FROM artifacts "
                    "WHERE edition_id=? ORDER BY language, sha256", (edition["edition_id"],)
                ):
                    artifact_count += 1
                    family_summary["artifacts_catalogued"] += 1
                    artifact = dict(artifact_row)
                    artifact_languages.add(artifact["language"])
                    languages[artifact["language"]] += 1
                    family_summary["artifacts_by_language"].setdefault(artifact["language"], 0)
                    family_summary["artifacts_by_language"][artifact["language"]] += 1
                    capabilities = {
                        row["capability"]: {"status": row["status"], "reason": row["reason"]}
                        for row in db.execute(
                            "SELECT capability, status, reason FROM edition_capabilities "
                            "WHERE edition_id=? AND language=? ORDER BY capability",
                            (edition["edition_id"], artifact["language"]),
                        )
                    }
                    capability_counts = family_summary["capabilities_by_language"].setdefault(
                        artifact["language"], {}
                    )
                    for capability, value in capabilities.items():
                        status_counts = capability_counts.setdefault(capability, {})
                        status_counts[value["status"]] = status_counts.get(value["status"], 0) + 1
                    artifact["has_xfa"] = bool(artifact["has_xfa"])
                    artifact["capabilities"] = capabilities
                    coverage = _artifact_coverage(db, artifact["sha256"])
                    artifact["coverage"] = coverage
                    artifact["review_queue"] = {
                        "unmapped_pdf_fields": coverage["unmapped_pdf_fields"],
                        "unresolved_xfa_template_paths": coverage["unresolved_xfa_template_paths"],
                    }
                    if coverage["counts"]["unmapped_pdf_fields"]:
                        artifacts_with_unmapped_fields += 1
                    unresolved_xfa_fields += coverage["counts"]["unresolved_xfa_fields"]
                    edition["artifacts"].append(artifact)
                edition["missing_artifact_languages"] = sorted({"en", "fr"} - artifact_languages)
                missing_edition_artifacts += len(edition["missing_artifact_languages"])
                form["editions"].append(edition)
            forms.append(form)

        return {
            "contract_version": "1",
            "operation": "report",
            "scope": {
                "denominator": "catalogued_forms_only",
                "discovery_completeness": "not_assessed",
            },
            "summary": {
                "forms_catalogued": len(forms),
                "editions_catalogued": edition_count,
                "artifacts_catalogued": artifact_count,
                "artifacts_by_language": languages,
                "by_family": {key: family_coverage[key] for key in sorted(family_coverage)},
                "missing_form_localizations": missing_localizations,
                "missing_edition_localizations": missing_edition_localizations,
                "missing_edition_artifact_languages": missing_edition_artifacts,
                "artifacts_with_unmapped_pdf_fields": artifacts_with_unmapped_fields,
                "unresolved_xfa_fields": unresolved_xfa_fields,
            },
            "forms": forms,
        }
