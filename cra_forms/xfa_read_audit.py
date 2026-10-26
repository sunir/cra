"""Audit catalogued XFA artifacts through the public read runtime."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from .runtime import read_form


def _index_source_pdfs(source_root: Path) -> tuple[dict[str, list[Path]], dict[str, Path]]:
    """Index exact local PDF bytes and conventional manifest-adjacent paths."""
    if not source_root.is_dir():
        raise ValueError(f"source root is not a directory: {source_root}")
    by_hash: dict[str, list[Path]] = {}
    for path in sorted(source_root.rglob("*.pdf")):
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
        by_hash.setdefault(digest, []).append(path)

    manifest_paths: dict[str, Path] = {}
    for manifest_path in sorted(source_root.rglob("*.manifest.json")):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        digest = manifest.get("sha256") if isinstance(manifest, dict) else None
        if isinstance(digest, str) and len(digest) == 64:
            pdf_path = manifest_path.with_name(
                manifest_path.name.removesuffix(".manifest.json") + ".pdf"
            )
            if pdf_path.is_file():
                manifest_paths.setdefault(digest, pdf_path)
    return by_hash, manifest_paths


def audit_xfa_reads(database_path: str | Path, source_root: str | Path) -> dict[str, Any]:
    """Run the catalog read operation for each XFA artifact with local source evidence."""
    database_path = Path(database_path)
    source_root = Path(source_root)
    pdfs_by_hash, manifest_paths = _index_source_pdfs(source_root)
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        artifacts = [dict(row) for row in db.execute(
            "SELECT f.family, f.form_id, e.edition_id, a.language, a.sha256 "
            "FROM artifacts a JOIN editions e USING(edition_id) JOIN forms f USING(form_id) "
            "WHERE a.has_xfa=1 ORDER BY f.form_id, e.edition_id, a.language, a.sha256"
        )]

    results: list[dict[str, Any]] = []
    for artifact in artifacts:
        sha256 = artifact["sha256"]
        matches = pdfs_by_hash.get(sha256, [])
        if matches:
            pdf_path = matches[0]
        else:
            expected_path = manifest_paths.get(sha256)
            if expected_path is not None:
                actual_sha256 = hashlib.sha256(expected_path.read_bytes()).hexdigest()
                results.append({
                    **artifact,
                    "status": "source_hash_mismatch",
                    "source_path": str(expected_path),
                    "actual_sha256": actual_sha256,
                })
                continue
            results.append({**artifact, "status": "missing_source_pdf"})
            continue

        try:
            read_result = read_form(pdf_path, database_path, artifact_sha256=sha256)
            coverage = read_result["coverage"]
            results.append({
                **artifact,
                "status": read_result["status"],
                "read_capability_status": coverage["read_capability_status"],
                "returned_fields": len(read_result["fields"]),
                "unresolved_xfa_fields": coverage["unresolved_xfa_fields"],
                "unclassified_widgets": coverage["unclassified_widgets"],
                "source_path": str(pdf_path),
            })
        except Exception as exc:
            results.append({
                **artifact,
                "status": "read_error",
                "error": f"{type(exc).__name__}: {exc}",
                "source_path": str(pdf_path),
            })

    statuses = {item["status"] for item in results}
    capability_statuses = sorted({
        item["read_capability_status"] for item in results if item.get("read_capability_status")
    })
    failures = {"read_error", "missing_source_pdf", "source_hash_mismatch"}
    summary = {
        "artifacts": len(artifacts),
        "results": len(results),
        "read_errors": sum(item["status"] == "read_error" for item in results),
        "missing_source_pdf": sum(item["status"] == "missing_source_pdf" for item in results),
        "source_hash_mismatch": sum(item["status"] == "source_hash_mismatch" for item in results),
        "partial": sum(item["status"] == "partial" for item in results),
        "complete_for_selected_fields": sum(
            item["status"] == "complete_for_selected_fields" for item in results
        ),
        "by_read_capability": {
            status: sum(item.get("read_capability_status") == status for item in results)
            for status in capability_statuses
        },
    }
    return {
        "contract_version": "1",
        "operation": "audit_xfa_reads",
        "status": "complete" if not (statuses & failures) else "partial",
        "source_root": str(source_root),
        "database": str(database_path),
        "summary": summary,
        "artifacts": results,
    }
