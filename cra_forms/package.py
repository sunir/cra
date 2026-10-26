"""Build an evidence-backed package view without deciding tax applicability."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urldefrag

from .catalog import describe_form


def describe_package(
    database_path: Path | str,
    form_id: str,
    edition_id: str,
    language: str,
    context: Mapping[str, Any] | None = None,
    discovery_crawl: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return one selected return and its sourced, unresolved document candidates."""
    contract = describe_form(database_path, form_id, language, edition_id)
    if contract["form"]["role"] != "return":
        raise ValueError(f"form {form_id} is not catalogued as a return")
    dependencies: list[dict[str, Any]] = []
    discovered_package_forms: list[dict[str, Any]] = []
    seen: set[tuple[str, str | None, str | None, str]] = set()
    package_membership_evidence: dict[str, Any] | None = None

    def matching_artifacts(
        target_id: str | None,
        identifier_kind: str | None = None,
        identifier: str | None = None,
    ) -> list[dict[str, Any]]:
        if not target_id:
            return []
        with sqlite3.connect(database_path) as db:
            db.row_factory = sqlite3.Row
            artifacts = []
            for row in db.execute(
                "SELECT e.edition_id, a.sha256, "
                "max(CASE WHEN c.capability='read' THEN c.status END) AS read_status, "
                "max(CASE WHEN c.capability='fill' THEN c.status END) AS fill_status "
                "FROM editions e JOIN artifacts a USING(edition_id) "
                "LEFT JOIN edition_capabilities c ON c.edition_id=e.edition_id AND c.language=a.language "
                "WHERE e.form_id=? AND a.language=? GROUP BY e.edition_id, a.sha256 "
                "ORDER BY e.edition_id, a.sha256",
                (target_id, language),
            ):
                artifact = dict(row)
                candidates = []
                if identifier_kind not in (None, "document") and identifier is not None:
                    candidates = [dict(candidate) for candidate in db.execute(
                        "SELECT x.template_path, x.field_name, x.access, x.bind_match, "
                        "x.dataset_path_candidate, x.dataset_match_status, b.field_id "
                        "FROM xfa_fields x LEFT JOIN field_bindings b "
                        "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
                        "WHERE x.sha256=? "
                        "AND x.identifier_kind=? AND x.printed_identifier=? ORDER BY x.template_path",
                        (artifact["sha256"], identifier_kind, identifier),
                    )]
                    shared_global = (
                        len(candidates) > 1
                        and len({candidate["field_name"] for candidate in candidates}) == 1
                        and len({candidate["dataset_path_candidate"] for candidate in candidates}) == 1
                        and None not in {candidate["dataset_path_candidate"] for candidate in candidates}
                        and all(candidate["bind_match"] == "global" for candidate in candidates)
                        and sum(candidate["field_id"] is not None for candidate in candidates) == 1
                    )
                    artifact["target_field_resolution_status"] = (
                        "unmatched" if not candidates else
                        "shared_global_value" if shared_global else
                        "ambiguous_candidates" if len(candidates) > 1 else
                        "single_candidate_requires_review"
                    )
                    artifact["target_field_candidates"] = candidates
                artifacts.append(artifact)
            return artifacts

    if discovery_crawl is not None:
        if discovery_crawl.get("operation") != "discover_crawl":
            raise ValueError("package discovery input must be a discover_crawl result")
        crawl_pages = discovery_crawl.get("pages")
        edges = discovery_crawl.get("edges")
        if not isinstance(crawl_pages, list) or not isinstance(edges, list):
            raise ValueError("package discovery crawl must contain pages and edges arrays")
        normalized_pages = []
        roots = []
        for item in crawl_pages:
            if not isinstance(item, dict) or not isinstance(item.get("discovery"), dict):
                raise ValueError("package discovery crawl contains an invalid page record")
            page = item["discovery"]
            seed = page.get("seed")
            if not isinstance(seed, dict):
                raise ValueError("package discovery page is missing its source identity")
            if seed.get("language") != language or seed.get("family") != contract["form"]["family"]:
                raise ValueError("package discovery language or family does not match the selected return")
            source_path = seed.get("artifact_path")
            source_hash = seed.get("sha256")
            if not isinstance(source_path, str) or not isinstance(source_hash, str):
                raise ValueError("package discovery page is missing snapshot provenance")
            try:
                source_bytes = Path(source_path).read_bytes()
            except OSError as exc:
                raise ValueError(f"package discovery snapshot is unavailable: {source_path}") from exc
            if hashlib.sha256(source_bytes).hexdigest() != source_hash:
                raise ValueError(f"package discovery snapshot hash mismatch: {source_path}")
            normalized_pages.append((item, page, seed))
            if item.get("depth") == 0:
                roots.append((page, seed))
        if len(roots) != 1:
            raise ValueError("package discovery crawl must contain exactly one root page")
        root_page, root_seed = roots[0]
        if root_seed.get("seed_kind") != "package_landing_page":
            raise ValueError("package discovery root must be a package landing page")
        pages_by_url = {seed["url"]: (item, page, seed)
                        for item, page, seed in normalized_pages}
        return_page_present = any(
            seed.get("form_id") == form_id for _, _, seed in normalized_pages
        )
        return_landing_url = contract["localization"].get("landing_url")
        return_edges = []
        if isinstance(return_landing_url, str):
            for edge in edges:
                if (not isinstance(edge, dict)
                        or edge.get("candidate_form_id") != form_id
                        or not isinstance(edge.get("target_url"), str)
                        or urldefrag(edge["target_url"]).url != urldefrag(return_landing_url).url):
                    continue
                source = pages_by_url.get(edge.get("source_url"))
                if source is None:
                    continue
                source_item, _source_page, source_seed = source
                return_edges.append({
                    "source_url": source_seed["url"],
                    "source_sha256": source_seed["sha256"],
                    "source_page_depth": source_item.get("depth"),
                    "target_url": edge["target_url"],
                    "link_text": edge.get("link_text"),
                    "section_heading": edge.get("section_heading"),
                    "link_context": edge.get("link_context"),
                    "crawl_status": edge.get("status"),
                })
        if not return_page_present and not return_edges:
            raise ValueError("package discovery crawl does not contain the selected return")
        if return_edges:
            package_membership_evidence = {
                "method": "exact_return_landing_url_linked_from_package_crawl",
                "target_url": return_landing_url,
                "source_links": return_edges,
            }
        elif return_page_present:
            return_page = next(
                (seed for _, _, seed in normalized_pages if seed.get("form_id") == form_id),
                None,
            )
            package_membership_evidence = {
                "method": "selected_return_page_present_in_package_crawl",
                "target_url": return_page.get("url") if return_page else None,
                "source_page_sha256": return_page.get("sha256") if return_page else None,
            }

        # Descendant region-package pages are navigation containers, not forms.
        # Their sourced edges below preserve the linked-form inventory without
        # misclassifying those package pages as taxpayer documents.
        for item, page, seed in normalized_pages:
            if (item.get("depth", 0) == 0 or seed.get("form_id") == form_id
                    or seed.get("seed_kind") == "package_landing_page"):
                continue
            candidate_id = seed.get("form_id")
            if not isinstance(candidate_id, str) or not candidate_id.strip():
                raise ValueError("linked package form is missing its candidate form ID")
            page_url = seed.get("url")
            matching_edges = [
                edge for edge in edges if isinstance(edge, dict)
                and edge.get("target_url") == page_url
                and edge.get("candidate_form_id") == candidate_id
            ]
            source_edge = matching_edges[0] if matching_edges else None
            target_artifacts = matching_artifacts(candidate_id)
            with sqlite3.connect(database_path) as db:
                catalogued_form = db.execute(
                    "SELECT family, role FROM forms WHERE form_id=?", (candidate_id,)
                ).fetchone()
            if target_artifacts:
                catalog_status = "catalogued"
            else:
                catalog_status = "form_catalogued" if catalogued_form else "target_not_ingested"
            resources = [
                {
                    "url": resource.get("url"),
                    "link_text": resource.get("link_text", ""),
                    "section_heading": resource.get("section_heading", ""),
                    "resource_kind": resource.get("resource_kind", "unknown_candidate"),
                    "review_status": resource.get("review_status", "discovery_candidate"),
                }
                for resource in page.get("resources", []) if isinstance(resource, dict)
            ]
            discovered_package_forms.append({
                "target_form_id_candidate": candidate_id,
                "title_candidate": page.get("page_metadata", {}).get("title_candidate"),
                "purpose_candidate": page.get("page_metadata", {}).get("purpose_candidate"),
                "landing_url": page_url,
                "relationship": "linked_from_package",
                "source_evidence": {
                    "source_url": root_seed.get("url"),
                    "source_sha256": root_seed.get("sha256"),
                    "source_page_depth": item.get("depth"),
                    "parent_url": item.get("parent_url"),
                    "link_text": source_edge.get("link_text") if source_edge else None,
                    "section_heading": source_edge.get("section_heading") if source_edge else None,
                    "link_context": source_edge.get("link_context") if source_edge else None,
                },
                "resource_candidates": resources,
                "fillable_pdf_candidates": [
                    resource for resource in resources
                    if resource["resource_kind"] == "fillable_pdf_candidate"
                ],
                "catalogued_family": catalogued_form[0] if catalogued_form else None,
                "catalogued_role": catalogued_form[1] if catalogued_form else None,
                "catalog_status": catalog_status,
                "matching_target_artifacts": target_artifacts,
                "applicability_status": "not_evaluated",
            })

        present_form_pages = {
            (seed.get("form_id"), urldefrag(seed["url"]).url)
            for _, _, seed in normalized_pages
            if isinstance(seed.get("url"), str)
        }
        edge_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for edge in edges:
            if not isinstance(edge, dict):
                continue
            candidate_id, target_url = edge.get("candidate_form_id"), edge.get("target_url")
            canonical_target_url = urldefrag(target_url).url if isinstance(target_url, str) else None
            source = pages_by_url.get(edge.get("source_url"))
            if (not isinstance(candidate_id, str) or not candidate_id.strip()
                    or not isinstance(canonical_target_url, str)
                    or (candidate_id, canonical_target_url) in present_form_pages
                    or (candidate_id == form_id and isinstance(return_landing_url, str)
                        and canonical_target_url == urldefrag(return_landing_url).url)
                    or source is None or edge.get("status") == "same_page_fragment_skipped"):
                continue
            edge_groups.setdefault((candidate_id, canonical_target_url), []).append(edge)

        for (candidate_id, target_url), linked_edges in sorted(edge_groups.items()):
            target_artifacts = matching_artifacts(candidate_id)
            with sqlite3.connect(database_path) as db:
                catalogued_form = db.execute(
                    "SELECT family, role FROM forms WHERE form_id=?", (candidate_id,),
                ).fetchone()
            if target_artifacts:
                catalog_status = "catalogued"
            elif catalogued_form:
                catalog_status = "form_catalogued"
            else:
                catalog_status = "target_not_ingested"
            source_links = []
            for edge in linked_edges:
                source_item, _source_page, source_seed = pages_by_url[edge["source_url"]]
                source_links.append({
                    "source_url": source_seed["url"],
                    "source_sha256": source_seed["sha256"],
                    "source_page_depth": source_item.get("depth"),
                    "target_url": target_url,
                    "link_text": edge.get("link_text"),
                    "section_heading": edge.get("section_heading"),
                    "link_context": edge.get("link_context"),
                    "crawl_status": edge.get("status"),
                })
            source_links.sort(key=lambda link: (
                link["source_url"], link["link_text"] or "", link["section_heading"] or "",
            ))
            discovered_package_forms.append({
                "target_form_id_candidate": candidate_id,
                "title_candidate": None,
                "purpose_candidate": None,
                "landing_url": target_url,
                "relationship": "linked_from_package",
                "source_evidence": {
                    "package_root_url": root_seed["url"],
                    "package_root_sha256": root_seed["sha256"],
                    "source_links": source_links,
                    "evidence_scope": "linked_form_landing_page_not_fetched",
                },
                "resource_candidates": [],
                "fillable_pdf_candidates": [],
                "catalogued_family": catalogued_form[0] if catalogued_form else None,
                "catalogued_role": catalogued_form[1] if catalogued_form else None,
                "catalog_status": catalog_status,
                "matching_target_artifacts": target_artifacts,
                "applicability_status": "not_evaluated",
            })

    for source in contract["dependencies"]:
        key = (source["target_form_id_candidate"], None, None, source["relationship"])
        if key in seen:
            continue
        seen.add(key)
        target_id = source["target_form_id"]
        artifacts = matching_artifacts(target_id)
        if artifacts:
            catalog_status = "catalogued"
        elif target_id:
            catalog_status = "form_catalogued"
        else:
            catalog_status = source["resolution_status"]
        dependencies.append({
            "target_form_id": target_id,
            "target_form_id_candidate": source["target_form_id_candidate"],
            "target_identifier": None,
            "target_identifier_kind": "document",
            "relationship": source["relationship"],
            "evidence": {
                "source_sha256": source["source_sha256"],
                "source_page_index": source["source_page_index"],
                "text": source["evidence_text"],
                "method": source["extraction_method"],
            },
            "catalog_status": catalog_status,
            "matching_target_artifacts": artifacts,
            "applicability_status": "not_evaluated",
            "logic_status": source["logic_status"],
        })

    # Field cross-references such as T1 line 10100 -> T4 box 14 identify
    # candidate source documents and values, but do not establish completeness.
    for artifact in contract["artifacts"]:
        for reference in artifact["field_references"]:
            key = (
                reference["target_form_id"], reference["target_identifier"],
                reference["target_identifier_kind"], reference["relationship"],
            )
            if key in seen:
                continue
            seen.add(key)
            artifacts = matching_artifacts(
                reference["target_form_id"],
                reference["target_identifier_kind"],
                reference["target_identifier"],
            )
            with sqlite3.connect(database_path) as db:
                target = db.execute(
                    "SELECT 1 FROM forms WHERE form_id=?", (reference["target_form_id"],)
                ).fetchone()
            catalog_status = "catalogued" if artifacts else (
                "form_catalogued" if target else "target_not_ingested"
            )
            dependencies.append({
                "target_form_id": reference["target_form_id"] if target else None,
                "target_form_id_candidate": reference["target_form_id"],
                "target_identifier": reference["target_identifier"],
                "target_identifier_kind": reference["target_identifier_kind"],
                "relationship": reference["relationship"],
                "evidence": {
                    "source_sha256": artifact["sha256"],
                    "source_template_path": reference["source_template_path"],
                    "source_identifier": reference["source_identifier"],
                    "text": reference["evidence_text"],
                    "method": "accessible_label_cross_reference",
                },
                "catalog_status": catalog_status,
                "matching_target_artifacts": artifacts,
                "applicability_status": "not_evaluated",
                "logic_status": "written_only",
            })

    dependencies.sort(key=lambda item: (
        item["target_form_id_candidate"], item["target_identifier"] or "",
        item["relationship"],
    ))
    return {
        "contract_version": "1",
        "operation": "package",
        "status": "partial_inventory" if dependencies or discovered_package_forms else "return_only",
        "primary_return": {
            "form": contract["form"],
            "edition_id": edition_id,
            "language": language,
            "title": contract["localization"]["title"],
            "purpose": contract["localization"]["purpose"],
            "landing_url": contract["localization"]["landing_url"],
            "artifacts": [
                {key: artifact[key] for key in ("sha256", "source_url", "language", "read_status", "fill_status")}
                for artifact in contract["artifacts"]
            ],
            **({"package_membership_evidence": package_membership_evidence}
               if package_membership_evidence is not None else {}),
        },
        "context": dict(context or {}),
        "dependencies": dependencies,
        "discovered_package_forms": discovered_package_forms,
        "applicability_status": "not_evaluated",
        "tax_validation_status": "not_implemented",
    }
