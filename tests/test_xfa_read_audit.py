"""Repeatable catalog-wide read audit behavior."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]


def test_audit_xfa_reads_resolves_content_addressed_pdf_and_writes_report(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH301/en"
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "audit.sqlite"
    ingest_pdf(pdf_path, manifest, database)

    source_root = tmp_path / "source-root"
    content_addressed_pdf = source_root / "artifacts" / "pdfs" / f"{manifest['sha256']}.pdf"
    content_addressed_pdf.parent.mkdir(parents=True)
    shutil.copyfile(pdf_path, content_addressed_pdf)
    output = tmp_path / "audit" / "result.json"
    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "audit-xfa-reads",
         "--database", str(database), "--source-root", str(source_root),
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )

    assert command.returncode == 0, command.stderr
    summary = json.loads(command.stdout)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert summary["status"] == report["status"] == "complete"
    assert report["operation"] == "audit_xfa_reads"
    assert report["summary"]["artifacts"] == report["summary"]["results"] == 1
    assert report["summary"]["read_errors"] == 0
    assert report["summary"]["missing_source_pdf"] == 0
    artifact = report["artifacts"][0]
    assert artifact["sha256"] == manifest["sha256"]
    assert Path(artifact["source_path"]) == content_addressed_pdf
    assert artifact["status"] == "partial"
    assert artifact["read_capability_status"] == "unsupported_xfa"
