"""Story: specs/t4-slip-ingestion.md — scope is evidence-pinned."""

import json
from pathlib import Path

import pytest

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "scope_key", "replacement"), [
    ("en", "e", "semantic_field_count", 41),
    ("fr", "f", "excluded_xfa_paths", ["form1.Page1.PageNumbers.CurrentPage"]),
])
def test_t4_capability_scope_rejects_drift(
    tmp_path, language, suffix, scope_key, replacement,
):
    manifest_path = ROOT / f"data/sources/t4/t4-fill-25{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["capability_scope"][scope_key] = replacement

    with pytest.raises(ValueError, match="capability scope|out-of-scope"):
        ingest_pdf(pdf, manifest, tmp_path / f"t4-scope-drift-{language}.sqlite")
