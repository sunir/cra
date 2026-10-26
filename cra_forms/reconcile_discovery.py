"""Reconcile the broad CRA form index with sourced T1/T2 inventories."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any


def _require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def _index_title_key(form_id: str, title: str) -> str:
    """Compare titles while ignoring the catalog's standard leading form ID."""
    normalized = " ".join(title.split()).casefold()
    return re.sub(rf"^{re.escape(form_id.casefold())}(?:\s*[-–—:]\s*|\s+)?", "", normalized)


def reconcile_cra_form_index(
    index_inventory: dict[str, Any],
    t1_crawls: dict[str, dict[str, Any]],
    t2_inventory: dict[str, Any],
    database_path: Path | str,
) -> dict[str, Any]:
    """Join CRA index IDs to package evidence and catalogued form families.

    Family hints in this result come only from the supplied package/index
    evidence. Catalog identity is reported independently as a cross-check.
    """
    if index_inventory.get("operation") != "discover_cra_form_index":
        raise ValueError("index inventory has the wrong discovery operation")
    index_entries = index_inventory.get("entries")
    if not isinstance(index_entries, list):
        raise ValueError("index inventory entries must be an array")
    by_id: dict[str, dict[str, Any]] = {}
    for row in index_entries:
        row = _require_object(row, "index entry")
        form_id = row.get("form_id")
        if not isinstance(form_id, str) or not form_id.strip() or form_id in by_id:
            raise ValueError("index inventory contains an invalid or duplicate form identifier")
        by_id[form_id] = row

    if set(t1_crawls) != {"en", "fr"}:
        raise ValueError("English and French T1 package crawls are required")
    t1_evidence: dict[str, list[dict[str, Any]]] = {}
    t1_sources: list[dict[str, Any]] = []
    for language in ("en", "fr"):
        crawl = _require_object(t1_crawls[language], f"{language} T1 crawl")
        if crawl.get("operation") != "discover_crawl":
            raise ValueError(f"{language} T1 source is not a discovery crawl")
        seeds = []
        form_page_urls: set[str] = set()
        for page in crawl.get("pages", []):
            discovery = _require_object(page.get("discovery"), "T1 crawl page discovery")
            seed = _require_object(discovery.get("seed"), "T1 crawl page seed")
            if seed.get("family") != "T1" or seed.get("language") != language:
                raise ValueError(f"{language} T1 crawl contains a page with the wrong family or language")
            seeds.append({
                "url": seed.get("url"), "sha256": seed.get("sha256"),
                "form_id": seed.get("form_id"),
            })
            for resource in discovery.get("resources", []):
                _add_t1_resource_evidence(t1_evidence, resource, language, seed.get("url"))
                if (isinstance(resource, dict)
                        and resource.get("resource_kind") == "form_landing_page_candidate"
                        and isinstance(resource.get("url"), str)):
                    form_page_urls.add(resource["url"])
        for edge in crawl.get("edges", []):
            form_id = edge.get("candidate_form_id")
            target_url = edge.get("target_url")
            if (isinstance(form_id, str) and isinstance(target_url, str)
                    and target_url in form_page_urls):
                t1_evidence.setdefault(form_id, []).append({
                    "language": language,
                    "basis": "t1_package_link",
                    "source_url": edge.get("source_url"),
                    "target_url": target_url,
                    "link_text": edge.get("link_text", ""),
                    "link_context": edge.get("link_context", ""),
                    "section_heading": edge.get("section_heading", ""),
                })
        t1_sources.append({"language": language, "pages": seeds})

    if t2_inventory.get("operation") != "discover_t2_schedule_inventory":
        raise ValueError("T2 inventory has the wrong discovery operation")
    schedules = t2_inventory.get("schedules")
    if not isinstance(schedules, list):
        raise ValueError("T2 inventory schedules must be an array")
    t2_evidence: dict[str, list[dict[str, Any]]] = {}
    for schedule in schedules:
        schedule = _require_object(schedule, "T2 schedule candidate")
        form_id = schedule.get("form_id")
        if not isinstance(form_id, str) or not form_id.strip():
            raise ValueError("T2 inventory contains a candidate without a form identifier")
        languages = schedule.get("languages", {})
        if not isinstance(languages, dict):
            raise ValueError(f"T2 inventory language evidence is invalid for {form_id}")
        evidence = {
            "basis": schedule.get("discovery_basis", "t2_return_reference"),
            "source_references": schedule.get("source_references", []),
            "language_evidence": {},
        }
        for language, record in languages.items():
            if language not in {"en", "fr"} or not isinstance(record, dict):
                continue
            landing = record.get("landing_page", {})
            seed = landing.get("seed", {}) if isinstance(landing, dict) else {}
            publication = record.get("publication_sources", {})
            evidence["language_evidence"][language] = {
                "status": record.get("status"),
                "url": seed.get("url") if seed else record.get("url"),
                "sha256": seed.get("sha256") if seed else None,
                "fillable_pdf_available": record.get("fillable_pdf_available"),
                "publication_sources": publication,
            }
        t2_evidence.setdefault(form_id, []).append(evidence)

    for evidence_by_id in (t1_evidence, t2_evidence):
        for form_id, records in evidence_by_id.items():
            unique = {json.dumps(record, ensure_ascii=False, sort_keys=True): record for record in records}
            evidence_by_id[form_id] = [unique[key] for key in sorted(unique)]

    with sqlite3.connect(database_path) as db:
        catalog_rows = db.execute(
            "SELECT form_id, family, role FROM forms ORDER BY form_id"
        ).fetchall()
        catalog_localizations: dict[str, dict[str, dict[str, str]]] = {}
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "form_localizations" in tables:
            for form_id, language, title, landing_url in db.execute(
                "SELECT form_id, language, title, landing_url FROM form_localizations "
                "ORDER BY form_id, language"
            ):
                catalog_localizations.setdefault(form_id, {})[language] = {
                    "title": title, "landing_url": landing_url,
                }
    catalog = {form_id: {"family": family, "role": role} for form_id, family, role in catalog_rows}

    # Keep direct package discovery distinct from catalogued cross-form
    # references. A field/rule reference can establish that a form participates
    # in the T1 package without pretending it was linked from a return index.
    catalog_relationship_evidence: dict[str, list[dict[str, Any]]] = {}
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if {"field_references", "artifacts", "editions", "forms"} <= tables:
            for record in db.execute(
                "SELECT DISTINCT r.target_form_id, r.target_identifier, r.target_identifier_kind, "
                "r.language, r.relationship, r.evidence_text, r.sha256 "
                "FROM field_references r JOIN artifacts a ON a.sha256=r.sha256 "
                "JOIN editions e ON e.edition_id=a.edition_id JOIN forms source_form ON source_form.form_id=e.form_id "
                "WHERE source_form.family='T1' ORDER BY r.target_form_id, r.language, r.target_identifier"
            ):
                catalog_relationship_evidence.setdefault(record["target_form_id"], []).append({
                    "basis": "catalogued_t1_field_reference",
                    "language": record["language"],
                    "target_identifier": record["target_identifier"],
                    "target_identifier_kind": record["target_identifier_kind"],
                    "relationship": record["relationship"],
                    "evidence_text": record["evidence_text"],
                    "source_sha256": record["sha256"],
                })
        if {"rules", "rule_targets", "rule_localizations", "forms"} <= tables:
            for record in db.execute(
                "SELECT DISTINCT t.target_form_id_candidate, l.language, t.relationship, "
                "l.rule_text, l.sha256 FROM rule_targets t JOIN rules r ON r.rule_id=t.rule_id "
                "JOIN rule_localizations l ON l.rule_id=r.rule_id "
                "JOIN forms source_form ON source_form.form_id=r.form_id "
                "WHERE source_form.family='T1' "
                "ORDER BY t.target_form_id_candidate, l.language, l.sha256"
            ):
                catalog_relationship_evidence.setdefault(record["target_form_id_candidate"], []).append({
                    "basis": "catalogued_t1_rule_target",
                    "language": record["language"],
                    "relationship": record["relationship"],
                    "evidence_text": record["rule_text"],
                    "source_sha256": record["sha256"],
                })
        if {"rule_field_inputs", "rules", "rule_targets", "rule_localizations", "artifacts", "editions", "forms"} <= tables:
            for record in db.execute(
                "SELECT DISTINCT source_form.form_id AS source_form_id, ri.printed_identifier, "
                "ri.identifier_kind, ri.relationship AS input_relationship, t.target_form_id_candidate, "
                "t.relationship AS output_relationship, l.language, l.rule_text, l.sha256 "
                "FROM rule_field_inputs ri JOIN artifacts a ON a.sha256=ri.source_sha256 "
                "JOIN editions source_edition ON source_edition.edition_id=a.edition_id "
                "JOIN forms source_form ON source_form.form_id=source_edition.form_id "
                "JOIN rules r ON r.rule_id=ri.rule_id "
                "JOIN rule_targets t ON t.rule_id=r.rule_id "
                "JOIN rule_localizations l ON l.rule_id=r.rule_id "
                "WHERE source_form.family='T1' AND t.target_form_id_candidate LIKE 'T1:%' "
                "ORDER BY source_form.form_id, ri.printed_identifier, l.language, t.target_form_id_candidate"
            ):
                catalog_relationship_evidence.setdefault(record["source_form_id"], []).append({
                    "basis": "catalogued_t1_rule_input_source",
                    "language": record["language"],
                    "source_identifier": record["printed_identifier"],
                    "source_identifier_kind": record["identifier_kind"],
                    "input_relationship": record["input_relationship"],
                    "target_form_id_candidate": record["target_form_id_candidate"],
                    "output_relationship": record["output_relationship"],
                    "evidence_text": record["rule_text"],
                    "source_sha256": record["sha256"],
                })
    for form_id, records in catalog_relationship_evidence.items():
        unique = {json.dumps(record, ensure_ascii=False, sort_keys=True): record for record in records}
        catalog_relationship_evidence[form_id] = [unique[key] for key in sorted(unique)]
    if "T2" in catalog and catalog["T2"]["family"] == "T2" and "T2" in by_id:
        t2_evidence.setdefault("T2", []).append({
            "basis": "t2_return_index_entry",
            "source_references": [],
            "language_evidence": {
                language: {
                    "status": "listed_candidate",
                    "url": by_id["T2"].get("languages", {}).get(language, {}).get("landing_url"),
                    "sha256": None,
                    "fillable_pdf_available": None,
                    "publication_sources": {},
                }
                for language in ("en", "fr")
                if language in by_id["T2"].get("languages", {})
            },
        })

    all_ids = sorted(by_id.keys() | t1_evidence.keys() | t2_evidence.keys() | catalog.keys())
    entries: list[dict[str, Any]] = []
    for form_id in all_ids:
        row = by_id.get(form_id)
        source_comparison = None
        if row is not None and form_id in catalog:
            language_comparisons = {}
            for language in ("en", "fr"):
                index_localization = row.get("languages", {}).get(language)
                catalog_localization = catalog_localizations.get(form_id, {}).get(language)
                if not isinstance(index_localization, dict) or not catalog_localization:
                    language_comparisons[language] = {"status": "localization_missing"}
                    continue
                index_title = index_localization.get("title")
                catalog_title = catalog_localization["title"]
                title_matches = (
                    isinstance(index_title, str)
                    and _index_title_key(form_id, index_title) == _index_title_key(form_id, catalog_title)
                )
                url_matches = index_localization.get("landing_url") == catalog_localization["landing_url"]
                language_comparisons[language] = {
                    "status": "exact_match" if title_matches and url_matches else "difference_review_required",
                    "comparison_method": "casefold_whitespace_and_optional_form_id_prefix",
                    "title_matches": title_matches,
                    "landing_url_matches": url_matches,
                    "index_title": index_localization.get("title"),
                    "catalog_title": catalog_localization["title"],
                    "index_landing_url": index_localization.get("landing_url"),
                    "catalog_landing_url": catalog_localization["landing_url"],
                }
            source_comparison = language_comparisons
        families = [family for family, mapping in (("T1", t1_evidence), ("T2", t2_evidence)) if form_id in mapping]
        if len(families) == 1:
            family_status = "source_evidence_candidate"
        elif len(families) > 1:
            family_status = "conflicting_source_evidence"
        else:
            family_status = "no_supplied_package_evidence"
        entries.append({
            "form_id": form_id,
            "index_entry": row,
            "index_status": "listed" if row else "not_listed_in_forms_by_number_index",
            "family_candidates": families,
            "family_evidence_status": family_status,
            "t1_package_evidence": t1_evidence.get(form_id, []),
            "catalog_relationship_evidence": catalog_relationship_evidence.get(form_id, []),
            "t2_schedule_evidence": t2_evidence.get(form_id, []),
            "catalog": catalog.get(form_id),
            "catalog_index_metadata_comparison": source_comparison,
            "catalog_family_matches_source_evidence": (
                catalog[form_id]["family"] in families if form_id in catalog and families else None
            ),
        })

    t1_ids, t2_ids = set(t1_evidence), set(t2_evidence)
    catalog_t1 = {form_id for form_id, record in catalog.items() if record["family"] == "T1"}
    catalog_t2 = {form_id for form_id, record in catalog.items() if record["family"] == "T2"}
    metadata_comparisons = {
        entry["form_id"]: entry["catalog_index_metadata_comparison"]
        for entry in entries if entry["catalog_index_metadata_comparison"] is not None
    }
    metadata_differences = sorted(
        form_id for form_id, comparison in metadata_comparisons.items()
        if any(value.get("status") == "difference_review_required" for value in comparison.values())
    )
    metadata_exact_matches = sorted(
        form_id for form_id, comparison in metadata_comparisons.items()
        if all(value.get("status") == "exact_match" for value in comparison.values())
    )
    metadata_incomplete = sorted(
        catalog.keys() & by_id.keys() - metadata_comparisons.keys()
        | {
            form_id for form_id, comparison in metadata_comparisons.items()
            if any(value.get("status") == "localization_missing" for value in comparison.values())
        }
    )
    return {
        "contract_version": "2",
        "operation": "reconcile_cra_form_index",
        "status": "catalogued_review_required",
        "scope": "cra_forms_by_number_index_with_supplied_t1_packages_t2_schedule_index_and_catalog",
        "sources": {
            "cra_form_index": index_inventory.get("sources", []),
            "t1_package_crawls": t1_sources,
            "t2_schedule_indexes": t2_inventory.get("index_sources", {}),
            "catalog_forms": str(database_path),
        },
        "summary": {
            "index_form_identifiers": len(by_id),
            "t1_package_candidate_identifiers": len(t1_ids),
            "t1_package_candidates_not_in_index": sorted(t1_ids - by_id.keys()),
            "t2_return_or_index_candidate_identifiers": len(t2_ids),
            "t2_candidates_not_in_index": sorted(t2_ids - by_id.keys()),
            "catalog_forms": len(catalog),
            "catalog_forms_not_in_index": sorted(catalog.keys() - by_id.keys()),
            "catalog_forms_with_exact_index_metadata": metadata_exact_matches,
            "catalog_forms_with_index_metadata_differences": metadata_differences,
            "catalog_forms_with_incomplete_index_metadata_comparison": metadata_incomplete,
            "catalog_t1_forms": len(catalog_t1),
            "catalog_t1_forms_with_package_evidence": len(catalog_t1 & t1_ids),
            "catalog_t1_forms_without_package_evidence": sorted(catalog_t1 - t1_ids),
            "catalog_t1_forms_with_relationship_evidence": sorted(
                catalog_t1 & catalog_relationship_evidence.keys()
            ),
            "catalog_t1_forms_without_package_or_relationship_evidence": sorted(
                catalog_t1 - t1_ids - catalog_relationship_evidence.keys()
            ),
            "catalog_t2_forms": len(catalog_t2),
            "catalog_t2_forms_with_schedule_evidence": len(catalog_t2 & t2_ids),
            "catalog_t2_forms_without_schedule_evidence": sorted(catalog_t2 - t2_ids),
            "conflicting_family_evidence": sorted(
                form_id for form_id in all_ids if form_id in t1_ids and form_id in t2_ids
            ),
        },
        "entries": entries,
    }


def _add_t1_resource_evidence(
    evidence: dict[str, list[dict[str, Any]]], resource: Any, language: str, source_url: str | None,
) -> None:
    if not isinstance(resource, dict):
        return
    form_id = resource.get("candidate_form_id")
    if not isinstance(form_id, str) or resource.get("resource_kind") != "form_landing_page_candidate":
        return
    evidence.setdefault(form_id, []).append({
        "language": language,
        "basis": "t1_package_link",
        "source_url": source_url,
        "target_url": resource.get("url"),
        "link_text": resource.get("link_text", ""),
        "link_context": resource.get("link_context", ""),
        "section_heading": resource.get("section_heading", ""),
    })
