"""Atomic offline ingestion of a tree of pinned PDF fixtures."""

from __future__ import annotations

import json
import hashlib
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from .catalog import _artifact_coverage
from .ingest import ingest_pdf
from .guide_ingest import ingest_guide_html
from .geometry_ingest import ingest_pdfjs_xfa_geometry


def ingest_tree(
    source_root: str | Path,
    database_path: str | Path,
    *,
    include_document_coverage: bool = False,
) -> dict[str, Any]:
    """Ingest every ``*.manifest.json`` and matching PDF below a source root.

    Work is performed against a sibling staging database. The destination is
    replaced only after every artifact ingests and the final catalog passes
    foreign-key and integrity checks.
    """
    root = Path(source_root).resolve()
    if not root.is_dir():
        raise ValueError(f"source root is not a directory: {root}")
    manifests = sorted(
        root.rglob("*.manifest.json"),
        key=lambda path: (
            0 if json.loads(path.read_text(encoding="utf-8")).get("form_id") == "5006-TC" else 1,
            path.relative_to(root).as_posix(),
        ),
    )
    if not manifests:
        raise ValueError(f"source root contains no *.manifest.json files: {root}")

    manifest_data: dict[Path, dict[str, Any]] = {}
    manifest_pdf_paths: set[Path] = set()
    manifest_hashes: dict[str, list[str]] = {}
    for manifest_path in manifests:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError(f"manifest {manifest_path.relative_to(root).as_posix()} must contain a JSON object")
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf").resolve()
        manifest_data[manifest_path] = manifest
        manifest_pdf_paths.add(pdf_path)
        digest = manifest.get("sha256")
        if isinstance(digest, str):
            manifest_hashes.setdefault(digest.lower(), []).append(manifest_path.relative_to(root).as_posix())

    unmanifested_pdf_aliases: list[dict[str, Any]] = []
    pdf_paths_by_hash: dict[str, list[Path]] = {}
    for pdf_path in sorted(root.rglob("*.pdf")):
        resolved_pdf_path = pdf_path.resolve()
        digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        pdf_paths_by_hash.setdefault(digest, []).append(pdf_path)
        if resolved_pdf_path in manifest_pdf_paths:
            continue
        pinned_by = sorted(manifest_hashes.get(digest, []))
        if not pinned_by:
            raise ValueError(
                f"source tree contains an unmanifested PDF not pinned by any manifest: "
                f"{pdf_path.relative_to(root).as_posix()} (sha256 {digest})"
            )
        unmanifested_pdf_aliases.append({
            "path": pdf_path.relative_to(root).as_posix(),
            "sha256": digest,
            "pinned_by_manifests": pinned_by,
        })

    destination = Path(database_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, staging_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".stage", dir=destination.parent
    )
    os.close(descriptor)
    staging = Path(staging_name)
    entries: list[dict[str, str]] = []
    pending_guides: list[tuple[str, dict[str, Any], dict[str, Any], str | None]] = []
    guide_section_count = 0
    geometry_report_count = 0
    document_reports: list[dict[str, Any]] = []
    try:
        if destination.exists():
            with sqlite3.connect(destination) as source_db, sqlite3.connect(staging) as staging_db:
                source_db.backup(staging_db)

        for manifest_path in manifests:
            relative_manifest = manifest_path.relative_to(root).as_posix()
            pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
            manifest = manifest_data[manifest_path]
            if not pdf_path.is_file():
                digest = manifest.get("sha256")
                matches = pdf_paths_by_hash.get(str(digest).lower(), []) if isinstance(digest, str) else []
                if not matches:
                    raise ValueError(
                        f"manifest {relative_manifest} has no sibling PDF {pdf_path.name} "
                        "and no PDF matching its pinned SHA-256"
                    )
                # A matching digest proves the bytes; choose a stable path if
                # the same immutable artifact has more than one alias.
                pdf_path = matches[0]
            try:
                result = ingest_pdf(pdf_path, manifest, staging)
                reports = manifest.get("xfa_rendered_geometry_reports", [])
                if not isinstance(reports, list) or not all(
                    isinstance(item, str) and item for item in reports
                ):
                    raise ValueError("xfa_rendered_geometry_reports must be an array of relative paths")
                for report_relative_path in reports:
                    report_relative = Path(report_relative_path)
                    if report_relative.is_absolute() or ".." in report_relative.parts:
                        raise ValueError("XFA geometry report paths must stay inside the source tree")
                    report_path = (manifest_path.parent / report_relative).resolve()
                    if not report_path.is_relative_to(root) or not report_path.is_file():
                        raise ValueError(f"XFA geometry report is missing or outside source tree: {report_relative_path}")
                    report_document = json.loads(report_path.read_text(encoding="utf-8"))
                    if (not isinstance(report_document, dict)
                            or report_document.get("template_sha256") != result["sha256"]):
                        raise ValueError(
                            f"XFA geometry report does not match source artifact: {report_relative_path}"
                        )
                    ingest_pdfjs_xfa_geometry(staging, report_path)
                    geometry_report_count += 1
                for guide in manifest.get("guide_sources", []):
                    section_keys = guide.get("section_keys")
                    if section_keys is None:
                        section_keys = [guide.get("section_key")]
                    if section_keys == [None] and guide.get("form_id", "T4012") != "T4012":
                        continue
                    for section_key in section_keys:
                        pending_guides.append((relative_manifest, manifest, guide, section_key))
            except Exception as exc:
                raise ValueError(f"ingestion failed for {relative_manifest}: {exc}") from exc
            entries.append({
                "manifest": relative_manifest,
                "form_id": manifest["form_id"],
                "edition_id": manifest["edition"],
                "language": manifest["language"],
                "sha256": result["sha256"],
                "status": result["status"],
            })

        # Guide sections may cite fields on another form, so ingest all PDF
        # artifacts before resolving cross-form inputs and targets.
        for relative_manifest, manifest, guide, section_key in pending_guides:
            guide_path = Path(guide.get("artifact_path", ""))
            if not guide_path.is_file():
                raise ValueError(f"guide snapshot is missing: {guide_path}")
            selected_guide = {**guide, "section_key": section_key}
            try:
                ingest_guide_html(staging, manifest, selected_guide, guide_path)
            except Exception as exc:
                raise ValueError(f"guide ingestion failed for {relative_manifest}: {exc}") from exc
            guide_section_count += 1

        with sqlite3.connect(staging) as db:
            db.execute("PRAGMA foreign_keys = ON")
            db.row_factory = sqlite3.Row
            for entry in entries:
                sha256 = entry["sha256"]
                artifact = db.execute(
                    "SELECT a.page_count, a.field_count, a.widget_count FROM artifacts a WHERE a.sha256=?",
                    (sha256,),
                ).fetchone()
                capabilities = {
                    row["capability"]: {"status": row["status"], "reason": row["reason"]}
                    for row in db.execute(
                        "SELECT capability, status, reason FROM edition_capabilities "
                        "WHERE edition_id=? AND language=? ORDER BY capability",
                        (entry["edition_id"], entry["language"]),
                    )
                }
                semantic_field_count = db.execute(
                    "SELECT count(DISTINCT b.field_id) FROM field_bindings b "
                    "JOIN semantic_fields s USING(field_id) WHERE b.sha256=?",
                    (sha256,),
                ).fetchone()[0]
                document_report = {
                    "form_id": entry["form_id"],
                    "edition_id": entry["edition_id"],
                    "language": entry["language"],
                    "sha256": sha256,
                    "artifact_status": entry["status"],
                    "capabilities": capabilities,
                    "structure": {
                        "pages": artifact["page_count"],
                        "pdf_fields": artifact["field_count"],
                        "widgets": artifact["widget_count"],
                        "semantic_fields": semantic_field_count,
                    },
                    "coverage": {"status": "not_computed"},
                    "review_queue": {"status": "available_from_report"},
                }
                if include_document_coverage:
                    coverage = _artifact_coverage(db, sha256)
                    document_report["coverage"] = {
                        "status": coverage["status"],
                        "accounting_status": coverage["accounting_status"],
                        "semantic_coverage_status": coverage["semantic_coverage_status"],
                        "counts": coverage["counts"],
                    }
                    document_report["review_queue"] = {
                        "unmapped_pdf_fields": {
                            "count": len(coverage["unmapped_pdf_fields"]),
                            "sample": coverage["unmapped_pdf_fields"][:8],
                        },
                        "unresolved_xfa_fields": {
                            "count": len(coverage["unresolved_xfa_fields"]),
                            "sample": coverage["unresolved_xfa_fields"][:8],
                        },
                        "unclassified_xfa_fields": coverage["counts"]["unclassified_xfa_fields"],
                        "unclassified_widgets": coverage["counts"]["unclassified_widgets"],
                    }
                document_reports.append(document_report)
            violations = db.execute("PRAGMA foreign_key_check").fetchall()
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
        if violations:
            raise ValueError(f"staged catalog has foreign-key violations: {violations[:5]}")
        if integrity != "ok":
            raise ValueError(f"staged catalog integrity check failed: {integrity}")

        os.replace(staging, destination)
    except Exception:
        staging.unlink(missing_ok=True)
        Path(f"{staging}-journal").unlink(missing_ok=True)
        raise

    return {
        "contract_version": "2",
        "operation": "ingest_tree",
        "status": "catalogued_review_required",
        "artifact_count": len(entries),
        "guide_section_count": guide_section_count,
        "xfa_rendered_geometry_report_count": geometry_report_count,
        "unmanifested_pdf_aliases": unmanifested_pdf_aliases,
        "artifacts": entries,
        "document_reports": document_reports,
        "document_coverage_included": include_document_coverage,
        "foreign_key_violations": 0,
        "integrity_check": "ok",
    }
