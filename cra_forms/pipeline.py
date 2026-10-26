"""Automated intake from a discovered official CRA form page to SQLite."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from .batch import ingest_tree
from .discover import manifest_from_discovery_page
from .fetch import fetch_pdf
from .ingest import ingest_pdf


PDF_RESOURCE_KINDS = {"fillable_pdf_candidate", "standard_print_pdf_candidate"}


def ingest_discovered_page(
    page: dict[str, Any],
    *,
    role: str,
    edition: str,
    database: Path | str,
    artifact_dir: Path | str,
    source_url: str | None = None,
    pdf_path: Path | str | None = None,
    manifest_path: Path | str | None = None,
) -> dict[str, Any]:
    """Select an official PDF candidate, derive its manifest, and ingest it.

    When discovery found multiple form editions, callers must supply the exact
    PDF URL. The function never guesses which edition is current.
    """
    resources = [
        resource for resource in page.get("resources", [])
        if isinstance(resource, dict) and resource.get("resource_kind") in PDF_RESOURCE_KINDS
    ]
    if source_url is None:
        if len(resources) != 1:
            candidates = ", ".join(
                str(resource.get("url")) for resource in resources
            ) or "none"
            raise ValueError(
                f"discovery found {len(resources)} fillable/standard-print PDF candidates; "
                f"select --source-url explicitly: {candidates}"
            )
        source_url = resources[0]["url"]

    manifest = manifest_from_discovery_page(page, role, edition, source_url)
    if pdf_path is None:
        acquired_path, digest = fetch_pdf(source_url, artifact_dir)
    else:
        acquired_path = Path(pdf_path)
        digest = hashlib.sha256(acquired_path.read_bytes()).hexdigest()
    manifest["sha256"] = digest

    saved_manifest: str | None = None
    if manifest_path is not None:
        destination = Path(manifest_path)
        payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        if destination.exists() and destination.read_text(encoding="utf-8") != payload:
            raise ValueError(f"refusing to replace a different pinned manifest: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(payload, encoding="utf-8")
        saved_manifest = str(destination)

    result = ingest_pdf(acquired_path, manifest, database)
    return {
        "contract_version": "1",
        "operation": "ingest_discovered_page",
        "manifest": manifest,
        "manifest_path": saved_manifest,
        "pdf_path": str(acquired_path),
        "ingest": result,
    }


def ingest_discovery_crawl(
    crawl: dict[str, Any],
    selections: dict[str, Any],
    source_root: str | Path,
    database: str | Path,
    artifact_dir: str | Path,
    *,
    include_document_coverage: bool = False,
) -> dict[str, Any]:
    """Materialize explicitly selected crawl pages, then atomically ingest them.

    ``selections`` has a ``forms`` object keyed by ``FORM_ID:language``. Each
    value supplies edition and role, and may supply an exact source_url or a
    local pdf_path for deterministic offline operation.
    """
    if not isinstance(crawl, dict) or crawl.get("operation") != "discover_crawl":
        raise ValueError("crawl must be a discover_crawl result")
    if not isinstance(crawl.get("pages"), list):
        raise ValueError("crawl result must contain a pages array")
    if not isinstance(selections, dict) or not isinstance(selections.get("forms"), dict):
        raise ValueError("selection document must contain a forms object")
    selected = selections["forms"]
    pages_by_key: dict[str, list[dict[str, Any]]] = {}
    for record in crawl["pages"]:
        if not isinstance(record, dict) or not isinstance(record.get("discovery"), dict):
            continue
        discovery = record["discovery"]
        seed = discovery.get("seed")
        if not isinstance(seed, dict):
            continue
        key = f"{seed.get('form_id')}:{seed.get('language')}"
        pages_by_key.setdefault(key, []).append(discovery)
    unknown = sorted(set(selected) - set(pages_by_key))
    if unknown:
        raise ValueError(f"selected form pages are absent from crawl: {', '.join(unknown)}")

    root = Path(source_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    artifact_dir = Path(artifact_dir)
    prepared: list[dict[str, Any]] = []
    fetch_urls: dict[str, str] = {}
    for key, selection in selected.items():
        if not isinstance(selection, dict) or selection.get("pdf_path") is not None:
            continue
        pages = pages_by_key[key]
        if len(pages) != 1:
            continue  # The main validation loop reports this with the keyed error.
        resources = [resource for resource in pages[0].get("resources", [])
                     if isinstance(resource, dict) and resource.get("resource_kind") in PDF_RESOURCE_KINDS]
        url = selection.get("source_url")
        if url is None and len(resources) == 1:
            url = resources[0].get("url")
        if isinstance(url, str) and url.startswith("https://") and any(r.get("url") == url for r in resources):
            fetch_urls[key] = url
    fetched: dict[str, tuple[Path, str]] = {}
    fetch_failures: dict[str, str] = {}
    url_keys: dict[str, list[str]] = {}
    for key, url in fetch_urls.items():
        url_keys.setdefault(url, []).append(key)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_pdf, url, artifact_dir): url for url in url_keys}
        try:
            for future in as_completed(futures):
                url = futures[future]
                try:
                    fetched[url] = future.result()
                except Exception as exc:
                    fetch_failures[url] = str(exc)
        except BaseException:
            for future in futures:
                future.cancel()
            raise
    failed_keys = {key for key, url in fetch_urls.items() if url in fetch_failures}
    active_selected = {key: value for key, value in selected.items() if key not in failed_keys}
    failed_documents = [
        {"form_id": key.rpartition(":")[0], "language": key.rpartition(":")[2],
         "source_url": fetch_urls[key], "status": "fetch_failed", "error": fetch_failures[fetch_urls[key]]}
        for key in sorted(failed_keys)
    ]
    for key in sorted(active_selected):
        selection = active_selected[key]
        if not isinstance(selection, dict):
            raise ValueError(f"selection for {key} must be an object")
        pages = pages_by_key[key]
        if len(pages) != 1:
            raise ValueError(f"crawl must contain exactly one page for selected {key}; found {len(pages)}")
        page = pages[0]
        edition = selection.get("edition")
        role = selection.get("role")
        source_url = selection.get("source_url")
        pdf_path = selection.get("pdf_path")
        if not isinstance(edition, str) or not edition.strip():
            raise ValueError(f"selection for {key} requires a non-empty edition")
        if role not in {"return", "supporting_input", "schedule", "instruction"}:
            raise ValueError(f"selection for {key} has an invalid role")
        resources = [
            resource for resource in page.get("resources", [])
            if isinstance(resource, dict)
            and resource.get("resource_kind") in PDF_RESOURCE_KINDS
        ]
        if source_url is None:
            if len(resources) != 1:
                candidates = ", ".join(str(item.get("url")) for item in resources) or "none"
                raise ValueError(
                    f"{key} has {len(resources)} PDF candidates; specify source_url explicitly: {candidates}"
                )
            source_url = resources[0]["url"]
        manifest = manifest_from_discovery_page(page, role, edition, source_url)
        for metadata_key in ("applicability", "edition_identity_method"):
            if metadata_key in selection:
                manifest[metadata_key] = selection[metadata_key]
        form_component = re.sub(r"[^A-Za-z0-9_.-]+", "_", manifest["form_id"])
        edition_component = re.sub(r"[^A-Za-z0-9_.-]+", "_", edition)
        relative_base = Path(form_component) / manifest["language"] / edition_component
        destination_pdf = root / relative_base.with_suffix(".pdf")
        destination_manifest = root / relative_base.with_suffix(".manifest.json")
        if pdf_path is None and source_url in fetched:
            acquired_path, digest = fetched[source_url]
        elif pdf_path is None:
            # Resume a partially materialized, hash-pinned batch without refetching.
            try:
                prior = json.loads(destination_manifest.read_text(encoding="utf-8"))
                prior_digest = prior.get("sha256")
                reusable = (prior.get("form_id") == manifest["form_id"]
                            and prior.get("language") == manifest["language"]
                            and prior.get("edition") == edition
                            and prior.get("source_url") == source_url
                            and isinstance(prior_digest, str)
                            and hashlib.sha256(destination_pdf.read_bytes()).hexdigest() == prior_digest)
            except (OSError, json.JSONDecodeError):
                reusable = False
            if reusable:
                acquired_path, digest = destination_pdf, prior_digest
            else:
                acquired_path, digest = fetch_pdf(source_url, artifact_dir)
        else:
            acquired_path = Path(pdf_path)
            if not acquired_path.is_file():
                raise ValueError(f"local PDF for {key} does not exist: {acquired_path}")
            digest = hashlib.sha256(acquired_path.read_bytes()).hexdigest()
        manifest["sha256"] = digest
        destination_pdf.parent.mkdir(parents=True, exist_ok=True)
        if destination_pdf.exists() and hashlib.sha256(destination_pdf.read_bytes()).hexdigest() != digest:
            raise ValueError(f"refusing to replace a different pinned PDF: {destination_pdf}")
        if not destination_pdf.exists():
            shutil.copyfile(acquired_path, destination_pdf)
        manifest_payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        if destination_manifest.exists() and destination_manifest.read_text(encoding="utf-8") != manifest_payload:
            raise ValueError(f"refusing to replace a different pinned manifest: {destination_manifest}")
        if not destination_manifest.exists():
            destination_manifest.write_text(manifest_payload, encoding="utf-8")
        prepared.append({
            "form_id": manifest["form_id"], "edition_id": edition,
            "language": manifest["language"], "source_url": source_url,
            "sha256": digest, "manifest": destination_manifest.relative_to(root).as_posix(),
        })

    if not prepared:
        return {"contract_version": "1", "operation": "ingest_discovery_crawl",
                "status": "acquisition_incomplete", "prepared_count": 0,
                "documents": [], "download_failures": failed_documents}
    ingestion = ingest_tree(root, database, include_document_coverage=include_document_coverage)
    return {
        "contract_version": "1",
        "operation": "ingest_discovery_crawl",
        "status": "catalogued_review_required",
        "prepared_count": len(prepared),
        "documents": prepared,
        "download_failures": failed_documents,
        "ingest_tree": ingestion,
    }


def ingest_package_crawl(
    crawl: dict[str, Any],
    package: dict[str, Any],
    edition_plan: dict[str, Any] | None,
    source_root: str | Path,
    database: str | Path,
    artifact_dir: str | Path,
    *,
    include_document_coverage: bool = False,
    manifest_root: str | Path | None = None,
) -> dict[str, Any]:
    """Turn sourced linked-form candidates into a batch selection and ingest."""
    if not isinstance(package, dict) or package.get("operation") != "package":
        raise ValueError("package input must be a package result")
    primary = package.get("primary_return")
    if not isinstance(primary, dict) or not isinstance(primary.get("form"), dict):
        raise ValueError("package result is missing its primary return identity")
    family = primary["form"].get("family")
    language = primary.get("language")
    if family not in {"T1", "T2"} or language not in {"en", "fr"}:
        raise ValueError("package result has an invalid family or language")
    if not isinstance(package.get("discovered_package_forms"), list):
        raise ValueError("package result must contain discovered_package_forms")
    plan_resolution = None
    if manifest_root is not None:
        if edition_plan is not None:
            raise ValueError("supply either an edition plan or a manifest root, not both")
        edition_plan, plan_resolution = package_plan_from_manifests(package, manifest_root)
    if not isinstance(edition_plan, dict) or not isinstance(edition_plan.get("forms"), dict):
        raise ValueError("edition plan must contain a forms object")

    candidate_by_id: dict[str, dict[str, Any]] = {}
    for candidate in package["discovered_package_forms"]:
        if not isinstance(candidate, dict):
            raise ValueError("package result contains an invalid linked form candidate")
        form_id = candidate.get("target_form_id_candidate")
        if not isinstance(form_id, str) or not form_id:
            raise ValueError("package candidate is missing target_form_id_candidate")
        if form_id in candidate_by_id:
            raise ValueError(f"package contains duplicate linked form candidates for {form_id}")
        candidate_by_id[form_id] = candidate
    selected_plan = edition_plan["forms"]
    unknown = sorted(set(selected_plan) - set(candidate_by_id))
    if unknown:
        raise ValueError(f"edition plan names forms not linked by this package: {', '.join(unknown)}")
    crawl_pages = crawl.get("pages") if isinstance(crawl, dict) else None
    if not isinstance(crawl_pages, list):
        raise ValueError("crawl result must contain a pages array")
    edges = crawl.get("edges")
    if not isinstance(edges, list):
        raise ValueError("crawl result must contain an edges array")
    roots = []
    for record in crawl_pages:
        discovery = record.get("discovery") if isinstance(record, dict) else None
        seed = discovery.get("seed") if isinstance(discovery, dict) else None
        if isinstance(seed, dict) and record.get("depth") == 0:
            roots.append(seed)
    if len(roots) != 1 or roots[0].get("seed_kind") != "package_landing_page":
        raise ValueError("crawl must contain exactly one package landing page at depth zero")
    root_seed = roots[0]
    root_path = root_seed.get("artifact_path")
    root_hash = root_seed.get("sha256")
    if not isinstance(root_path, str) or not isinstance(root_hash, str):
        raise ValueError("package crawl root is missing snapshot provenance")
    try:
        root_bytes = Path(root_path).read_bytes()
    except OSError as exc:
        raise ValueError(f"package crawl root snapshot is unavailable: {root_path}") from exc
    if hashlib.sha256(root_bytes).hexdigest() != root_hash:
        raise ValueError("package crawl root snapshot hash mismatch")

    selections: dict[str, Any] = {"forms": {}}
    for form_id, plan in sorted(selected_plan.items()):
        if not isinstance(plan, dict):
            raise ValueError(f"edition plan for {form_id} must be an object")
        candidate = candidate_by_id[form_id]
        source_evidence = candidate.get("source_evidence")
        if (
            not isinstance(source_evidence, dict)
            or source_evidence.get("source_url") != root_seed.get("url")
            or source_evidence.get("source_sha256") != root_hash
        ):
            raise ValueError(f"package candidate {form_id} is not sourced to this crawl's root page")
        resources = candidate.get("fillable_pdf_candidates", [])
        if not isinstance(resources, list):
            raise ValueError(f"package candidate {form_id} has invalid fillable_pdf_candidates")
        source_url = plan.get("source_url")
        if source_url is None:
            if len(resources) != 1:
                urls = ", ".join(str(item.get("url")) for item in resources if isinstance(item, dict)) or "none"
                raise ValueError(
                    f"{form_id} has {len(resources)} fillable PDF candidates; specify source_url explicitly: {urls}"
                )
            source_url = resources[0].get("url")
        if not any(isinstance(item, dict) and item.get("url") == source_url for item in resources):
            raise ValueError(f"source_url for {form_id} is not a fillable PDF candidate in package evidence")
        landing_url = candidate.get("landing_url")
        if not any(
            isinstance(edge, dict)
            and edge.get("source_url") == root_seed.get("url")
            and edge.get("target_url") == landing_url
            and edge.get("candidate_form_id") == form_id
            for edge in edges
        ):
            raise ValueError(f"package candidate {form_id} has no matching relationship edge in the crawl")
        matches: list[dict[str, Any]] = []
        for record in crawl_pages:
            discovery = record.get("discovery") if isinstance(record, dict) else None
            seed = discovery.get("seed") if isinstance(discovery, dict) else None
            if (
                isinstance(seed, dict) and seed.get("form_id") == form_id
                and seed.get("language") == language and seed.get("family") == family
                and seed.get("url") == landing_url
            ):
                matches.append(discovery)
        if len(matches) != 1:
            raise ValueError(f"crawl must contain exactly one sourced landing page for {form_id}; found {len(matches)}")
        selections["forms"][f"{form_id}:{language}"] = {
            "edition": plan.get("edition"), "role": plan.get("role"),
            "source_url": source_url,
            **({"pdf_path": plan["pdf_path"]} if "pdf_path" in plan else {}),
        }
    result = ingest_discovery_crawl(
        crawl, selections, source_root, database, artifact_dir,
        include_document_coverage=include_document_coverage,
    )
    return {
        **result,
        "operation": "ingest_package_crawl",
        **({"edition_plan_resolution": plan_resolution} if plan_resolution is not None else {}),
        "package_return": {
            "form_id": primary["form"].get("form_id"),
            "edition_id": primary.get("edition_id"),
            "language": language,
        },
    }


def package_plan_from_manifests(
    package: dict[str, Any], manifest_root: str | Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resolve linked package editions only from exact URL-pinned local manifests."""
    if not isinstance(package, dict) or package.get("operation") != "package":
        raise ValueError("package input must be a package result")
    primary = package.get("primary_return")
    if not isinstance(primary, dict) or not isinstance(primary.get("form"), dict):
        raise ValueError("package result is missing its primary return identity")
    family = primary["form"].get("family")
    language = primary.get("language")
    if family not in {"T1", "T2"} or language not in {"en", "fr"}:
        raise ValueError("package result has an invalid family or language")
    candidates = package.get("discovered_package_forms")
    if not isinstance(candidates, list):
        raise ValueError("package result must contain discovered_package_forms")
    root = Path(manifest_root).resolve()
    if not root.is_dir():
        raise ValueError(f"manifest root is not a directory: {root}")
    manifest_files: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(root.rglob("*.manifest.json")):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(manifest, dict):
            manifest_files.append((path, manifest))

    plan: dict[str, Any] = {"forms": {}}
    resolutions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        form_id = candidate.get("target_form_id_candidate")
        if not isinstance(form_id, str) or not form_id:
            continue
        if form_id in seen:
            resolutions.append({"form_id": form_id, "language": language, "status": "duplicate_package_candidate"})
            continue
        seen.add(form_id)
        resources = candidate.get("fillable_pdf_candidates", [])
        if not isinstance(resources, list):
            resolutions.append({"form_id": form_id, "language": language, "status": "invalid_pdf_candidate_list"})
            continue
        urls = {item.get("url") for item in resources if isinstance(item, dict)}
        if not urls:
            resolutions.append({"form_id": form_id, "language": language, "status": "no_fillable_pdf_candidate"})
            continue
        matches = [
            (path, manifest) for path, manifest in manifest_files
            if manifest.get("form_id") == form_id
            and manifest.get("family") == family
            and manifest.get("language") == language
            and manifest.get("source_url") in urls
        ]
        if len(matches) != 1:
            resolutions.append({
                "form_id": form_id, "language": language,
                "status": "no_exact_manifest_match" if not matches else "ambiguous_manifest_match",
                "match_count": len(matches),
            })
            continue
        manifest_path, manifest = matches[0]
        role = manifest.get("role")
        if role not in {"return", "supporting_input", "schedule", "instruction"}:
            resolutions.append({"form_id": form_id, "language": language, "status": "invalid_manifest_role"})
            continue
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
        if not pdf_path.is_file():
            resolutions.append({"form_id": form_id, "language": language, "status": "pinned_pdf_missing"})
            continue
        digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        if manifest.get("sha256") != digest:
            resolutions.append({"form_id": form_id, "language": language, "status": "pinned_pdf_hash_mismatch"})
            continue
        plan["forms"][form_id] = {
            "edition": manifest.get("edition"), "role": role,
            "source_url": manifest["source_url"], "pdf_path": str(pdf_path),
        }
        resolutions.append({
            "form_id": form_id, "language": language, "status": "exact_pinned_match",
            "edition": manifest.get("edition"), "source_url": manifest["source_url"],
            "manifest_path": str(manifest_path), "sha256": digest,
        })
    summary = {
        "candidates_considered": len(resolutions),
        "selected": sum(item["status"] == "exact_pinned_match" for item in resolutions),
        "excluded": [item for item in resolutions if item["status"] != "exact_pinned_match"],
        "resolutions": resolutions,
    }
    return plan, summary


def ingest_t2_schedule_inventory(
    inventory: dict[str, Any],
    edition_plan: dict[str, Any],
    source_root: str | Path,
    database: str | Path,
    artifact_dir: str | Path,
    *,
    include_document_coverage: bool = False,
) -> dict[str, Any]:
    """Batch-ingest explicitly selected schedules from the sourced T2 index."""
    if not isinstance(inventory, dict) or inventory.get("operation") != "discover_t2_schedule_inventory":
        raise ValueError("inventory must be a discover_t2_schedule_inventory result")
    schedules = inventory.get("schedules")
    if not isinstance(schedules, list):
        raise ValueError("T2 schedule inventory must contain a schedules array")
    if not isinstance(edition_plan, dict) or not isinstance(edition_plan.get("forms"), dict):
        raise ValueError("edition plan must contain a forms object")
    pages_by_key: dict[str, dict[str, Any]] = {}
    for schedule in schedules:
        if not isinstance(schedule, dict) or not isinstance(schedule.get("languages"), dict):
            continue
        form_id = schedule.get("form_id")
        if not isinstance(form_id, str) or not form_id:
            continue
        for language, localized in schedule["languages"].items():
            page = localized.get("landing_page") if isinstance(localized, dict) else None
            if isinstance(page, dict):
                pages_by_key[f"{form_id}:{language}"] = page
    selected = edition_plan["forms"]
    unknown = sorted(set(selected) - set(pages_by_key))
    if unknown:
        raise ValueError(f"edition plan names schedules without localized landing pages: {', '.join(unknown)}")

    synthetic_crawl = {"operation": "discover_crawl", "pages": [], "edges": []}
    selections: dict[str, Any] = {"forms": {}}
    for key, plan in sorted(selected.items()):
        if not isinstance(plan, dict):
            raise ValueError(f"edition plan for {key} must be an object")
        form_id, separator, language = key.rpartition(":")
        if not separator or language not in {"en", "fr"}:
            raise ValueError(f"invalid schedule selection key {key}; expected FORM_ID:language")
        page = pages_by_key[key]
        seed = page.get("seed")
        if (
            not isinstance(seed, dict) or seed.get("form_id") != form_id
            or seed.get("family") != "T2" or seed.get("language") != language
        ):
            raise ValueError(f"localized schedule page identity does not match {key}")
        if plan.get("role") != "schedule":
            raise ValueError(f"T2 inventory selection {key} must have role schedule")
        resources = [
            item for item in page.get("resources", [])
            if isinstance(item, dict) and item.get("resource_kind") == "fillable_pdf_candidate"
        ]
        source_url = plan.get("source_url")
        if source_url is None:
            if len(resources) != 1:
                urls = ", ".join(str(item.get("url")) for item in resources) or "none"
                raise ValueError(f"{key} has {len(resources)} fillable PDF candidates; specify source_url: {urls}")
            source_url = resources[0].get("url")
        if not any(item.get("url") == source_url for item in resources):
            raise ValueError(f"source_url for {key} is not a fillable PDF in the T2 inventory")
        selections["forms"][key] = {
            "edition": plan.get("edition"), "role": "schedule", "source_url": source_url,
            **{name: plan[name] for name in ("applicability", "edition_identity_method") if name in plan},
            **({"pdf_path": plan["pdf_path"]} if "pdf_path" in plan else {}),
        }
        synthetic_crawl["pages"].append({"depth": 1, "discovery": page})
    result = ingest_discovery_crawl(
        synthetic_crawl, selections, source_root, database, artifact_dir,
        include_document_coverage=include_document_coverage,
    )
    return {**result, "operation": "ingest_t2_schedule_inventory"}


def t2_inventory_plan_from_manifests(
    inventory: dict[str, Any], manifest_root: str | Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resolve inventory editions only by exact URL matches to pinned manifests."""
    if not isinstance(inventory, dict) or inventory.get("operation") != "discover_t2_schedule_inventory":
        raise ValueError("inventory must be a discover_t2_schedule_inventory result")
    root = Path(manifest_root).resolve()
    if not root.is_dir():
        raise ValueError(f"manifest root is not a directory: {root}")
    manifest_files: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(root.rglob("*.manifest.json")):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(manifest, dict):
            manifest_files.append((path, manifest))

    plan: dict[str, Any] = {"forms": {}}
    resolutions: list[dict[str, Any]] = []
    for schedule in inventory.get("schedules", []):
        if not isinstance(schedule, dict) or not isinstance(schedule.get("languages"), dict):
            continue
        form_id = schedule.get("form_id")
        if not isinstance(form_id, str) or not form_id:
            continue
        for language in ("en", "fr"):
            localized = schedule["languages"].get(language)
            page = localized.get("landing_page") if isinstance(localized, dict) else None
            if not isinstance(page, dict):
                resolutions.append({"form_id": form_id, "language": language, "status": "no_landing_page"})
                continue
            pdf_urls = {
                item.get("url") for item in page.get("resources", [])
                if isinstance(item, dict) and item.get("resource_kind") == "fillable_pdf_candidate"
            }
            matches = [
                (path, manifest) for path, manifest in manifest_files
                if manifest.get("form_id") == form_id
                and manifest.get("language") == language
                and manifest.get("source_url") in pdf_urls
            ]
            key = f"{form_id}:{language}"
            if len(matches) != 1:
                resolutions.append({
                    "form_id": form_id, "language": language,
                    "status": "no_exact_manifest_match" if not matches else "ambiguous_manifest_match",
                    "match_count": len(matches),
                })
                continue
            manifest_path, manifest = matches[0]
            pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
            if manifest.get("role") != "schedule":
                resolutions.append({"form_id": form_id, "language": language, "status": "manifest_role_mismatch"})
                continue
            if not pdf_path.is_file():
                resolutions.append({"form_id": form_id, "language": language, "status": "pinned_pdf_missing"})
                continue
            digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
            if manifest.get("sha256") != digest:
                resolutions.append({"form_id": form_id, "language": language, "status": "pinned_pdf_hash_mismatch"})
                continue
            plan["forms"][key] = {
                "edition": manifest["edition"], "role": manifest["role"],
                "source_url": manifest["source_url"], "pdf_path": str(pdf_path),
            }
            resolutions.append({
                "form_id": form_id, "language": language, "status": "exact_pinned_match",
                "edition": manifest["edition"], "source_url": manifest["source_url"],
                "manifest_path": str(manifest_path), "sha256": digest,
            })
    summary = {
        "candidates_considered": len(resolutions),
        "selected": sum(item["status"] == "exact_pinned_match" for item in resolutions),
        "excluded": [item for item in resolutions if item["status"] != "exact_pinned_match"],
        "resolutions": resolutions,
    }
    return plan, summary


def t2_inventory_candidate_plan(
    inventory: dict[str, Any], manifest_root: str | Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a reviewable deterministic plan from the first localized fillable PDF.

    CRA landing pages list the current fillable PDF before archived editions.
    We select that first resource only when English and French filenames agree
    after removing their language suffix. This is a candidate edition identity,
    not an assertion about tax-period applicability.
    """
    if not isinstance(inventory, dict) or inventory.get("operation") != "discover_t2_schedule_inventory":
        raise ValueError("inventory must be a discover_t2_schedule_inventory result")
    plan: dict[str, Any] = {"forms": {}}
    resolutions: list[dict[str, Any]] = []
    pinned_plan: dict[str, Any] = {"forms": {}}
    if manifest_root is not None:
        pinned_plan, _ = t2_inventory_plan_from_manifests(inventory, manifest_root)

    def first_candidate(schedule: dict[str, Any], language: str) -> dict[str, Any] | None:
        localized = schedule.get("languages", {}).get(language)
        page = localized.get("landing_page") if isinstance(localized, dict) else None
        if not isinstance(page, dict):
            return None
        return next((item for item in page.get("resources", [])
                     if isinstance(item, dict) and item.get("resource_kind") == "fillable_pdf_candidate"
                     and isinstance(item.get("url"), str)), None)

    for schedule in inventory.get("schedules", []):
        if not isinstance(schedule, dict) or not isinstance(schedule.get("form_id"), str):
            continue
        form_id = schedule["form_id"]
        candidates = {language: first_candidate(schedule, language) for language in ("en", "fr")}
        if not candidates["en"] or not candidates["fr"]:
            for language in ("en", "fr"):
                resolutions.append({"form_id": form_id, "language": language,
                                   "status": "no_fillable_candidate" if candidates[language] is None else "candidate_pair_incomplete"})
            continue
        stems: dict[str, str] = {}
        for language, candidate in candidates.items():
            filename = Path(candidate["url"].split("?", 1)[0]).name
            stem = filename[:-4] if filename.casefold().endswith(".pdf") else filename
            if stem.endswith(language[0]):
                stem = stem[:-1]
            stems[language] = stem
        if stems["en"].casefold() != stems["fr"].casefold():
            for language in ("en", "fr"):
                resolutions.append({"form_id": form_id, "language": language,
                                   "status": "bilingual_filename_mismatch",
                                   "candidate_url": candidates[language]["url"],
                                   "normalized_stem": stems[language]})
            continue
        edition = f"{form_id}-CRA-{stems['en']}"
        for language in ("en", "fr"):
            key = f"{form_id}:{language}"
            if key in pinned_plan["forms"]:
                resolutions.append({"form_id": form_id, "language": language,
                                   "status": "exact_pinned_match", **pinned_plan["forms"][key]})
                continue
            candidate = candidates[language]
            plan["forms"][key] = {
                "edition": edition, "role": "schedule", "source_url": candidate["url"],
                "edition_identity_method": "first_official_fillable_resource_bilingual_filename_match",
                "applicability": "not_evaluated",
            }
            resolutions.append({"form_id": form_id, "language": language,
                               "status": "candidate_selected_review_required", "edition": edition,
                               "source_url": candidate["url"],
                               "selection_method": "first_official_fillable_resource_bilingual_filename_match"})
    return plan, {"selected": sum(r["status"] == "candidate_selected_review_required" for r in resolutions),
                  "excluded": [r for r in resolutions if r["status"] != "candidate_selected_review_required"],
                  "resolutions": resolutions}
