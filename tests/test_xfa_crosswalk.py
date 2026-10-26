"""Crosswalk suggestions reuse exact bilingual XFA evidence without editing mappings."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_xfa_crosswalk_suggests_exact_shared_t1_return_fields(tmp_path, language, suffix):
    database = tmp_path / "catalog.sqlite"
    source_manifest_path = ROOT / f"data/sources/t1-national/5000-r-fill-25{suffix}.manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    source_pdf = source_manifest_path.with_name(source_manifest_path.name.replace(".manifest.json", ".pdf"))
    ingest_pdf(source_pdf, source_manifest, database)

    target_manifest_path = ROOT / f"data/sources/t1-bc/5010-r-fill-25{suffix}.manifest.json"
    target_manifest = json.loads(target_manifest_path.read_text(encoding="utf-8"))
    target_pdf = ROOT / "data/sources/t1-bc/artifacts/pdfs" / f"{target_manifest['sha256']}.pdf"
    ingest_pdf(target_pdf, target_manifest, database)

    output = tmp_path / "crosswalk.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-xfa-crosswalk",
         "--source-sha256", source_manifest["sha256"],
         "--target-sha256", target_manifest["sha256"],
         "--database", str(database), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert json.loads(output.read_text(encoding="utf-8")) == result
    assert result["status"] == "review_required"
    assert result["semantic_mappings_created"] is False
    assert result["source"]["form_id"] == "5000-R"
    assert result["target"]["form_id"] == "5010-R"
    assert result["source"]["language"] == result["target"]["language"] == language
    assert result["counts"]["match_suggestions"] == 264
    assert result["counts"]["conflict_suggestions"] == 0
    assert all(
        pair["status"] == "exact_path_type_identifier_label_match"
        for match in result["matches"] for pair in match["pairings"]
    )
    assert any(
        item["reason"] != "no_exact_path_source_mapping"
        for item in result["unmatched_target_paths"]
    )
