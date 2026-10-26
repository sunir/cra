"""Story: specs/t1-t5-input.md — T5 scope is pinned to reviewed fields."""

import json
from pathlib import Path

import pytest

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "scope_key", "replacement"), [
    ("en", "e", "semantic_field_count", 22),
    ("fr", "f", "excluded_xfa_paths", ["form1.Page2.Guide_EN"]),
])
def test_t5_capability_scope_rejects_drift(
    tmp_path, language, suffix, scope_key, replacement,
):
    pdf = ROOT / f"data/sources/t5/t5-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"][scope_key] = replacement

    with pytest.raises(ValueError, match="capability scope|out-of-scope"):
        ingest_pdf(pdf, manifest, tmp_path / f"t5-scope-drift-{language}.sqlite")
